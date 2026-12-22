import { Fragment, useEffect, useId, useRef, useState, type ReactNode } from 'react'
import { Link } from 'react-router-dom'
import { ApiError } from '../../api/client'
import type { ApprovalRecord, ErrorCode, ExportPack, Label, Proposal } from '../../api/types'
import { Button } from '../../components/Button'
import { Dialog } from '../../components/Dialog'
import { Money } from '../../components/Money'
import { formatDateTime } from '../../format'
import { interpolate, useT } from '../../i18n'
import { pick } from '../../i18n/lookup'
import { useSwap } from '../../motion'
import { useSession } from '../../session'
import { actionSentence } from './actionSentence'
import { internalWords } from './internalWork'
import { keepWordsWhole } from './keepWordsWhole'
import { nextStep } from './nextStep'
import { ProposalStateBadge } from './StateBadge'
import { partyName } from './partyName'

const DECIDERS = ['MERCHANT_OWNER', 'MERCHANT_ACCOUNTANT', 'SECOND_APPROVER']

type Asking = null | 'approve' | 'reject'

/** Why a person cannot approve or reject a proposal now, or null when they can. The rail and the lists use this one rule. */
export type DecisionBlock = 'role' | 'mine' | 'alone' | 'decided' | 'noWrites'
export function decisionBlock(proposal: Proposal, user: { userId: string; role: string } | null, writesStored: boolean): DecisionBlock | null {
  if (user === null || !DECIDERS.includes(user.role)) return 'role'
  const mine = proposal.approvalsGiven.some((a) => a.userId === user.userId && a.decision === 'APPROVE')
  if (proposal.state === 'AWAITING_SECOND' && mine) return proposal.secondApproverMissing ? 'alone' : 'mine'
  if (proposal.state !== 'PROPOSED' && proposal.state !== 'AWAITING_SECOND') return 'decided'
  return writesStored ? null : 'noWrites'
}

function errorCode(e: unknown): ErrorCode {
  return e instanceof ApiError ? e.code : 'INTERNAL'
}

/**
 * The proposal in the rail: what is asked and for how much, who has decided, and the buttons that
 * approve, reject or export it. The buttons show only to a person who may use them right now.
 */
export function ProposalDecision({
  proposal,
  orderId,
  orderIds = orderId === null ? [] : [orderId],
  labels = [],
  merchantId,
  onChanged,
  draftTo = '?tab=proposal',
  ask,
  question,
}: {
  proposal: Proposal
  /** The order the proposal is about; null while the list has not found it. */
  orderId: string | null
  /** Every order it covers, in the finding's own order: two when it corrects which order a payment is linked to. */
  orderIds?: string[]
  /** The labels of the finding the amount rests on. */
  labels?: Label[]
  merchantId: string
  onChanged: (next: Proposal) => void
  /** Where the link to the draft goes; by default the proposal tab of the case being shown. */
  draftTo?: string
  /** Opened from a list's Approve or Reject: the confirmation asks at once. */
  ask?: 'approve' | 'reject'
  /** What the AI asks the person to confirm before anything is sent; shown while they may still decide. */
  question?: ReactNode
}) {
  const { t, lang } = useT()
  const { client, user, meta } = useSession()
  const run = useSwap()
  const r = t.caseFile.rail
  const noteId = useId()
  const status = useRef<HTMLDivElement>(null)
  const opener = useRef<HTMLElement | null>(null)
  const exporting = useRef(false)
  const [asking, setAsking] = useState<Asking>(null)
  const [note, setNote] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<ErrorCode | null>(null)
  // Set when the refusal came from someone else's decision: the card then shows that decision.
  const [overtaken, setOvertaken] = useState(false)
  const [pack, setPack] = useState<ExportPack | null>(null)
  // Set after an export so focus moves to the status line once it shows the new state.
  const [focusStatus, setFocusStatus] = useState(0)

  useEffect(() => {
    if (focusStatus > 0) status.current?.focus()
  }, [focusStatus])

  // An exported proposal shows its notice again; the API gives the same pack back for it.
  useEffect(() => {
    if (proposal.state !== 'EXPORTED' || pack !== null || exporting.current) return
    exporting.current = true
    client
      .postExport(merchantId, proposal.proposalId)
      .then(setPack)
      .catch((e: unknown) => setError(errorCode(e)))
  }, [client, merchantId, pack, proposal.proposalId, proposal.state])

  const mayDecide = user !== null && DECIDERS.includes(user.role)
  const mine = proposal.approvalsGiven.some((a) => a.userId === user?.userId && a.decision === 'APPROVE')
  const canDecide = mayDecide && (proposal.state === 'PROPOSED' || (proposal.state === 'AWAITING_SECOND' && !mine))
  // A case marked sent before its pack was taken can still take it; the export leaves its state as it is.
  const sent = proposal.state === 'SENT' || proposal.state === 'CLOSED'
  const canExport = mayDecide && pack === null && (proposal.state === 'APPROVED' || sent)
  const writes = meta?.availability.writesStored !== false
  // A proposal addressed outside the company has a letter to print or copy; the export pack is then the second way out.
  const internal = internalWords(t, proposal)
  const hasLetter = !internal && proposal.recipientKind !== 'BANK'
  const waitingForOther = proposal.state === 'AWAITING_SECOND' && mine

  function open(kind: Exclude<Asking, null>) {
    opener.current = document.activeElement instanceof HTMLElement ? document.activeElement : null
    setNote('')
    setAsking(kind)
  }

  // A list's Approve or Reject opens the confirmation straight away, once, when the person may decide.
  const askedOnce = useRef(false)
  useEffect(() => {
    if (!ask || askedOnce.current || !canDecide || !writes) return
    askedOnce.current = true
    open(ask)
  })

  // The page is inert until the modal dialog has left it, so focus moves only then: back to the opener, or to the status
  // line once decided, as the buttons that opened the dialog are gone.
  const decided = useRef(false)
  function focusAfterDialog() {
    if (decided.current) status.current?.focus()
    else opener.current?.focus()
    decided.current = false
  }

  function close() {
    setAsking(null)
  }

  async function decide(decision: 'APPROVE' | 'REJECT') {
    setBusy(true)
    setError(null)
    setOvertaken(false)
    try {
      const result = await client.postApproval(merchantId, proposal.proposalId, decision === 'REJECT' ? { decision, note: note.trim() } : { decision })
      const approvalsGiven: ApprovalRecord[] = [...proposal.approvalsGiven, result.approval]
      // The case is read again, so everything that follows from the decision (the stage on the step bar, its date) moves
      // with it; if that read fails, the answer to the decision still changes the card.
      const next = await client
        .getProposal(merchantId, proposal.proposalId)
        .catch((): Proposal => ({ ...proposal, state: result.state, approvalsGiven }))
      // The card changes in place: its new state cross-fades in as the dialog leaves.
      decided.current = true
      run(() => {
        setAsking(null)
        onChanged(next)
      })
    } catch (e) {
      // Someone else may have decided first: the case is read again, so the card shows who did and when.
      const next =
        e instanceof ApiError && e.status === 409 ? await client.getProposal(merchantId, proposal.proposalId).catch(() => null) : null
      decided.current = next !== null
      setAsking(null)
      run(() => {
        setError(errorCode(e))
        setOvertaken(next !== null && next.approvalsGiven.some((a) => a.userId !== user?.userId && !proposal.approvalsGiven.some((b) => b.userId === a.userId)))
        if (next) onChanged(next)
      })
    } finally {
      setBusy(false)
    }
  }

  async function exportPack() {
    setBusy(true)
    setError(null)
    try {
      exporting.current = true
      const next = await client.postExport(merchantId, proposal.proposalId)
      run(() => {
        setPack(next)
        if (proposal.state === 'APPROVED') onChanged({ ...proposal, state: 'EXPORTED' })
        setFocusStatus((n) => n + 1)
      })
    } catch (e) {
      run(() => setError(errorCode(e)))
    } finally {
      setBusy(false)
    }
  }

  const rejection = asking === 'reject'
  const to = proposal.recipientRef ? partyName(t, proposal.recipientRef) : pick(t.caseFile.proposal.recipientKinds, proposal.recipientKind, t.common.emptyValue)
  const facts: [string, ReactNode][] = [
    [orderIds.length > 1 ? r.facts.orders : r.facts.order, orderIds.length > 0 ? keepWordsWhole(orderIds.join(', ')) : t.common.emptyValue],
    [r.facts.action, actionSentence(t, proposal)],
    [r.facts.recipient, to.charAt(0).toLocaleUpperCase(lang) + to.slice(1)],
    [r.facts.amount, <Money key="amount" start vnd={proposal.actionAmountVnd} labels={labels} />],
  ]
  const steps = t.caseFile.lifecycle
  const step = mayDecide ? nextStep(proposal) : null
  const next =
    step === null ? null : step === 'legs' ? steps.legsTitle : step === 'credit' ? steps.waitsForCredit : step === 'send' && internal ? internal.confirm : steps.actions[step]
  const titled = (file: ExportPack) => (orderId ? { ...file, title: interpolate(r.packTitle, { orderId }) } : file)
  return (
    <div className="flex flex-col gap-3">
      <div>
        <p className="m-0 text-[0.9375rem] font-semibold leading-6">{actionSentence(t, proposal)}</p>
        {proposal.recipientRef && <p className="m-0 text-[0.8125rem] text-muted">{partyName(t, proposal.recipientRef)}</p>}
      </div>
      <div>
        <p className="m-0 text-xs text-muted">{r.amount}</p>
        <p className="m-0 font-display text-[1.375rem] font-semibold leading-8">
          <Money start vnd={proposal.actionAmountVnd} labels={labels} />
        </p>
      </div>
      {proposal.approvalRuleText && <p className="m-0 text-[0.8125rem] text-muted">{proposal.approvalRuleText[lang]}</p>}

      <div ref={status} role="status" tabIndex={-1} className="focus-target flex flex-col gap-1 text-[0.8125rem]">
        <p className="m-0">
          <ProposalStateBadge state={proposal.state} internal={internal} />
        </p>
        {proposal.approvalsGiven.length === 0 ? (
          // A proposal that waits for its first approval is already named by its badge; saying so again adds nothing.
          proposal.state === 'PROPOSED' ? null : (
            <p className="m-0 text-muted">{r.noApprovals}</p>
          )
        ) : (
          <ul className="m-0 list-none p-0">
            {proposal.approvalsGiven.map((a, i) => (
              <li key={`${a.userId}-${i}`}>
                <span className="font-medium">{a.displayName}</span>
                {' · '}
                {a.role ? pick(t.common.roles, a.role, t.common.unknownRole) : t.common.unknownRole}
                {/* The time has a line of its own: in the narrow rail it would otherwise wrap and leave a dot at a line's end. */}
                <span className="tnum block">{formatDateTime(a.decidedAt)}</span>
                {a.decision === 'REJECT' && a.note && <span className="block text-muted">{interpolate(r.rejectedNote, { note: a.note })}</span>}
                {a.decision === 'APPROVE' && a.note && <span className="block text-muted">{a.note}</span>}
              </li>
            ))}
          </ul>
        )}
        {waitingForOther && <p className="m-0">{proposal.secondApproverMissing ? r.noSecondApprover : r.approvedByMe}</p>}
        {pack && (
          <>
            {/* "Nothing was sent" speaks of the export; it is not true of a case someone has confirmed as sent. */}
            {!sent && <p className="m-0">{pack.notice[lang]}</p>}
            <p className="m-0 text-muted">{interpolate(r.exported, { time: formatDateTime(pack.exportedAt) })}</p>
            <a
              className={hasLetter ? 'text-muted underline' : 'text-brand underline'}
              download={`REVIA-${orderId ?? pack.proposalId}.json`}
              href={`data:application/json;charset=utf-8,${encodeURIComponent(JSON.stringify(titled(pack), null, 2))}`}
            >
              {r.download}
            </a>
          </>
        )}
      </div>

      {error && (
        <p role="alert" className="m-0 rounded-control bg-danger-bg px-3 py-2 text-[0.8125rem] text-danger">
          {overtaken ? r.decidedElsewhere : t.common.errors[error]}
        </p>
      )}

      {canDecide && question && (
        <div className="rounded-control bg-flag-bg px-3 py-2 text-[0.8125rem] leading-5">
          <p className="m-0 font-semibold">{t.caseFile.investigation.question}</p>
          <p className="m-0 mt-0.5">{question}</p>
        </div>
      )}

      {(canDecide || canExport) && (
        <div className="flex flex-col gap-2">
          <div className="flex gap-2">
            {canDecide && (
              <>
                <Button size="block" variant="ghost" className="flex-1 border-rule-strong!" disabled={!writes || busy} onClick={() => open('reject')}>
                  {r.reject}
                </Button>
                <Button size="block" variant="primary" className="flex-[2]" disabled={!writes || busy} onClick={() => open('approve')}>
                  {r.approve}
                </Button>
              </>
            )}
            {canExport && (
              <Button size="block" variant={hasLetter ? 'secondary' : 'primary'} disabled={!writes || busy} onClick={() => void exportPack()}>
                {r.exportPack}
              </Button>
            )}
          </div>
          {!writes && <p className="m-0 text-[0.8125rem] text-muted">{r.sample}</p>}
        </div>
      )}

      {/* "After approval you export" is only true while approval or export is still ahead. */}
      {(proposal.state === 'PROPOSED' || proposal.state === 'AWAITING_SECOND' || proposal.state === 'APPROVED') && (
        <p className="m-0 text-xs leading-5 text-muted">
          {internal ? internal.note : hasLetter ? r.nothingSentLetter : r.nothingSent}{' '}
          <Link to={draftTo} className="text-brand underline">
            {hasLetter ? r.viewLetter : r.viewDraft}
          </Link>
        </p>
      )}

      {/* What the case waits for once approved is done in its Proposal tab. */}
      {next && (
        <p className="m-0 text-[0.8125rem]">
          {r.nextStep}
          <Link to={draftTo} className="font-medium text-brand underline">
            {next}
          </Link>
        </p>
      )}

      <Dialog
        title={rejection ? r.rejectTitle : r.approveTitle}
        open={asking !== null}
        onClose={close}
        onClosed={focusAfterDialog}
        actions={
          <>
            <Button onClick={close}>{r.cancel}</Button>
            <Button
              variant="primary"
              disabled={busy || (rejection && note.trim() === '')}
              onClick={() => void decide(rejection ? 'REJECT' : 'APPROVE')}
            >
              {rejection ? r.rejectConfirm : r.approveConfirm}
            </Button>
          </>
        }
      >
        <dl className="m-0 grid grid-cols-[auto_minmax(0,1fr)] gap-x-4 gap-y-1 rounded-control bg-band px-3 py-2 text-[0.8125rem] leading-5">
          {facts.map(([name, value]) => (
            <Fragment key={name}>
              <dt className="text-muted">{name}</dt>
              <dd className="m-0 break-words font-medium">{value}</dd>
            </Fragment>
          ))}
        </dl>
        {rejection ? (
          <div className="flex flex-col gap-1">
            <label htmlFor={noteId} className="text-[0.8125rem] font-semibold">
              {r.rejectNote}
            </label>
            <textarea
              id={noteId}
              rows={3}
              value={note}
              onChange={(e) => setNote(e.target.value)}
              aria-describedby={`${noteId}-hint`}
              className="w-full rounded-control border border-rule-strong bg-sheet p-2 text-[0.8125rem]"
            />
            <p id={`${noteId}-hint`} className="m-0 text-xs text-muted">
              {r.rejectHint}
            </p>
          </div>
        ) : (
          <p className="m-0 text-[0.8125rem] text-muted">{r.approveBody}</p>
        )}
      </Dialog>
    </div>
  )
}
