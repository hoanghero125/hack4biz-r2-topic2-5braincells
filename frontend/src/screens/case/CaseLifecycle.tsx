import { useId, useRef, useState, type ReactNode } from 'react'
import { ApiError } from '../../api/client'
import type { CaseLeg, CaseStage, ErrorCode, LegStatus, Proposal, ReplyOutcome } from '../../api/types'
import { Button } from '../../components/Button'
import { Dialog } from '../../components/Dialog'
import { CheckCircleIcon, CloseCaseIcon, MinusCircleIcon, RedraftIcon, ReplyIcon } from '../../components/Icons'
import { Tooltip } from '../../components/Tooltip'
import { formatDateTime, formatTimestampDate } from '../../format'
import { counted, interpolate, useT } from '../../i18n'
import { useSwap } from '../../motion'
import { useSession } from '../../session'
import { ACTION_ICON_CLASS } from '../shared/actionIcon'
import { internalWords } from '../shared/internalWork'
import { nextStep } from '../shared/nextStep'
import { CaseStageBadge, LegStatusBadge } from '../shared/StateBadge'
import { SectionTitle } from './SectionTitle'

const STAGES: CaseStage[] = ['DRAFT', 'AWAITING_APPROVAL', 'APPROVED', 'SENT', 'CLOSED']
// Who takes each step; the store checks the same roles (backend/src/mra/workflow/store.py).
const PREPARERS = ['MERCHANT_OWNER', 'MERCHANT_ACCOUNTANT']
const DECIDERS = [...PREPARERS, 'SECOND_APPROVER']

export type CaseAction = 'send' | 'reply' | 'close' | 'resubmit'
export type CaseBlock = 'role' | 'legsOpen' | 'noWrites'

/** Whether a step of the case belongs to the stage the case is at; a step of another stage is not offered at all. */
export function atItsStage(action: CaseAction | 'leg', p: Proposal): boolean {
  if (action === 'send') return p.state === 'APPROVED' || p.state === 'EXPORTED'
  if (action === 'resubmit') return p.state === 'REJECTED'
  // Work inside the business went to no partner, so no one replies to it.
  if (action === 'reply' && p.recipientKind === 'INTERNAL') return false
  return p.state === 'SENT' && (action !== 'leg' || p.closureKind === 'REVERSAL')
}

/** Why a person cannot take a step that belongs to the case's stage now, or null when they can. */
export function caseBlock(action: CaseAction | 'leg', p: Proposal, role: string | null, writesStored: boolean, leg?: CaseLeg['leg']): CaseBlock | null {
  // The books leg is also the second approver's: with one approval, the approver cannot mark it.
  const allowed = action === 'close' || leg === 'BOOKS' ? DECIDERS : PREPARERS
  if (role === null || !allowed.includes(role)) return 'role'
  if (action === 'close' && p.closureKind === 'REVERSAL' && (p.legs ?? []).some((l) => l.status === 'OPEN')) return 'legsOpen'
  return writesStored ? null : 'noWrites'
}

type Asking =
  | null
  | { kind: CaseAction }
  | { kind: 'leg'; leg: CaseLeg; status: LegStatus }

/** The date under each step of the stepper: when the case reached it, where the case says so. */
function reachedOn(p: Proposal, stage: CaseStage): string | null {
  if (stage === 'DRAFT') return p.createdAt
  if (stage === 'APPROVED') {
    const approvals = p.approvalsGiven.filter((a) => a.decision === 'APPROVE')
    return p.state === 'REJECTED' || approvals.length < p.approvalsRequired ? null : (approvals.at(-1)?.decidedAt ?? null)
  }
  if (stage === 'SENT') return p.sentAt ?? null
  if (stage === 'CLOSED') return p.closedAt ?? null
  return null
}

function Stepper({ p }: { p: Proposal }) {
  const { t } = useT()
  const l = t.caseFile.lifecycle
  const at = STAGES.indexOf(p.lifecycle as CaseStage)
  const nameOf = (stage: CaseStage) => (stage === 'SENT' && internalWords(t, p)?.step) || l.stages[stage]
  return (
    <ol aria-label={l.stepsLabel} className="m-0 grid list-none grid-cols-5 p-0">
      {STAGES.map((stage, i) => {
        const done = i < at || (i === at && stage === 'CLOSED')
        const current = i === at && stage !== 'CLOSED'
        const reached = i <= at ? reachedOn(p, stage) : null
        const date = reached ? formatTimestampDate(reached) : ''
        return (
          <li key={stage} aria-current={current ? 'step' : undefined} className="relative flex min-w-0 flex-col items-center gap-1 text-center">
            {/* The rule to the next step fills once this step is behind the case. */}
            {i < STAGES.length - 1 && (
              <span aria-hidden="true" className="absolute left-1/2 top-[0.6875rem] h-0.5 w-full bg-rule">
                <span className={`block h-full origin-left bg-accent transition-transform duration-500 ease-out ${i < at ? 'scale-x-100' : 'scale-x-0'}`} />
              </span>
            )}
            <span
              aria-hidden="true"
              className={`relative z-[1] flex size-6 items-center justify-center rounded-full border-2 text-xs font-semibold transition-colors duration-300 ${
                done ? 'border-accent bg-accent text-on-brand' : current ? 'border-accent bg-sheet text-accent' : 'border-rule-strong bg-sheet text-muted'
              }`}
            >
              {done ? <CheckCircleIcon className="size-3.5" /> : <span className="cap-centre tnum">{i + 1}</span>}
            </span>
            {/* On a phone a name may take two lines, so every name keeps room for two and the dates stand in one row. */}
            <span className={`text-xs leading-4 max-sm:min-h-8 max-sm:text-[0.6875rem] ${current ? 'font-semibold text-text' : done ? 'text-text' : 'text-muted'}`}>{nameOf(stage)}</span>
            {/* The line is kept when empty, so a step that gains its date does not push the row down. A phone has no room for the year. */}
            <span className="tnum min-h-4 text-[0.6875rem] leading-4 text-muted">
              {date.slice(0, 5)}
              <span className="max-sm:hidden">{date.slice(5)}</span>
            </span>
          </li>
        )
      })}
    </ol>
  )
}

/** A step of the case as a button with its words; a dimmed one stays reachable, so its name and its tip can say why. */
function StepButton({
  label,
  name = label,
  icon,
  primary = false,
  unavailable,
  onClick,
}: {
  label: string
  /** The accessible name, where the words alone do not say what the step acts on. */
  name?: string
  icon: ReactNode
  primary?: boolean
  unavailable?: string
  onClick: () => void
}) {
  const button = (
    <Button
      variant={primary && !unavailable ? 'primary' : 'secondary'}
      aria-label={unavailable ? `${name}. ${unavailable}` : name}
      aria-disabled={unavailable ? true : undefined}
      className={unavailable ? 'cursor-default opacity-50 hover:bg-sheet!' : ''}
      onClick={unavailable ? undefined : onClick}
    >
      {icon}
      {label}
    </Button>
  )
  return unavailable ? <Tooltip label={unavailable.charAt(0).toUpperCase() + unavailable.slice(1)}>{button}</Tooltip> : button
}

function errorCode(e: unknown): ErrorCode {
  return e instanceof ApiError ? e.code : 'INTERNAL'
}

/**
 * The case after its proposal: where it stands from draft to closed, how it closes, the four steps of a reversal,
 * the partner's replies a person recorded, and the steps the signed-in person may take now. Nothing here sends
 * anything: "sent" is a person's confirmation that they sent the case themselves.
 */
export function CaseLifecycle({ proposal: p, merchantId, onChanged }: { proposal: Proposal; merchantId: string; onChanged: (next: Proposal) => void }) {
  const { t } = useT()
  const { client, user, meta } = useSession()
  const run = useSwap()
  const l = t.caseFile.lifecycle
  const noteId = useId()
  const outcomeName = useId()
  const opener = useRef<HTMLElement | null>(null)
  const status = useRef<HTMLDivElement>(null)
  const stepped = useRef(false)
  const [asking, setAsking] = useState<Asking>(null)
  // The dialog keeps its words while it fades out after a step, instead of turning into the empty dialog.
  const lastAsked = useRef<Asking>(null)
  if (asking !== null) lastAsked.current = asking
  const shown = asking ?? lastAsked.current
  const [note, setNote] = useState('')
  const [outcome, setOutcome] = useState<ReplyOutcome>('ACCEPTED')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<ErrorCode | null>(null)
  const writes = meta?.availability.writesStored !== false
  const role = user?.role ?? null
  const block = (action: CaseAction | 'leg') => caseBlock(action, p, role, writes)

  if (p.lifecycle == null) {
    return <p className="m-0 text-[0.8125rem] text-muted">{p.state === 'DEFERRED' ? t.caseFile.determination.introDeferred : l.ended}</p>
  }

  function open(next: Exclude<Asking, null>) {
    opener.current = document.activeElement instanceof HTMLElement ? document.activeElement : null
    setNote('')
    setOutcome('ACCEPTED')
    setAsking(next)
  }
  function close() {
    setAsking(null)
  }
  // The page is inert until the dialog has left it, so focus moves only then: back to the opener, or to where the case
  // now stands once a step was taken, as the button that opened the dialog may be gone.
  function focusAfterDialog() {
    if (stepped.current) status.current?.focus()
    else opener.current?.focus()
    stepped.current = false
  }

  async function confirm() {
    if (asking === null) return
    setBusy(true)
    setError(null)
    const text = note.trim() === '' ? undefined : note.trim()
    try {
      const id = p.proposalId
      const next =
        asking.kind === 'leg'
          ? await client.postLeg(merchantId, id, { leg: asking.leg.leg, status: asking.status, note: text })
          : asking.kind === 'send'
            ? await client.postSent(merchantId, id, { note: text })
            : asking.kind === 'reply'
              ? await client.postReply(merchantId, id, { outcome, note: note.trim() })
              : asking.kind === 'close'
                ? await client.postClose(merchantId, id, { reason: text })
                : await client.postResubmit(merchantId, id, { note: text })
      // The case changes in place: the stepper fills, the badges and the buttons cross-fade as the dialog leaves.
      stepped.current = true
      run(() => {
        setAsking(null)
        onChanged(next)
      })
    } catch (e) {
      setAsking(null)
      run(() => setError(errorCode(e)))
    } finally {
      setBusy(false)
    }
  }

  const reversal = p.closureKind === 'REVERSAL'
  const internal = internalWords(t, p)
  const replies = p.replies ?? []
  // Only the steps of the stage the case is at are offered, the next one first; a step of another stage is not shown at all.
  const allActions: { key: CaseAction; label: string; icon: ReactNode }[] = [
    { key: 'resubmit', label: l.actions.resubmit, icon: <RedraftIcon className={ACTION_ICON_CLASS} /> },
    { key: 'send', label: internal ? internal.confirm : l.actions.send, icon: <CheckCircleIcon className={ACTION_ICON_CLASS} /> },
    { key: 'reply', label: l.actions.reply, icon: <ReplyIcon className={ACTION_ICON_CLASS} /> },
    { key: 'close', label: l.actions.close, icon: <CloseCaseIcon className={ACTION_ICON_CLASS} /> },
  ]
  const main = nextStep(p)
  const actions = allActions.filter(({ key }) => atItsStage(key, p)).sort((a, b) => Number(b.key === main) - Number(a.key === main))
  const legsMarkable = atItsStage('leg', p)
  const firstOpenLeg = main === 'legs' ? (p.legs ?? []).find((leg) => leg.status === 'OPEN')?.leg : undefined
  const days = p.daysOpen ?? 0
  // With one approval on record, the person who gave it cannot also confirm the change to the books.
  const approvers = new Set(p.approvalsGiven.filter((a) => a.decision === 'APPROVE').map((a) => a.userId))
  const oneApprover = approvers.size < 2
  const closedHow =
    p.closeBasis === 'BANK_CREDIT'
      ? interpolate(l.closeBasis.BANK_CREDIT, { credit: p.closingCreditId ?? t.common.emptyValue })
      : p.closeBasis === 'APPROVER'
        ? interpolate(l.closeBasis.APPROVER, { reason: p.closeReason ?? t.common.emptyValue })
        : p.closeBasis === 'LEGS'
          ? l.closeBasis.LEGS
          : null

  // What the dialog asks for: a reply and a close by reason need text, "not applicable" needs a reason too.
  const needsText = shown !== null && (shown.kind === 'reply' || (shown.kind === 'close' && !reversal) || (shown.kind === 'leg' && shown.status === 'NOT_APPLICABLE'))
  const noteLabel =
    shown?.kind === 'reply' ? l.dialogs.replyNote : shown?.kind === 'close' ? l.dialogs.reason : needsText ? l.dialogs.noteRequired : l.dialogs.note
  const dialogTitle =
    shown === null
      ? ''
      : shown.kind === 'leg'
        ? interpolate(l.actions.legFor, {
            action: shown.status === 'DONE' ? l.actions.legDone : shown.status === 'NOT_APPLICABLE' ? l.actions.legNotApplicable : l.actions.legReopen,
            leg: l.legs[shown.leg.leg],
          })
        : shown.kind === 'send' && internal
          ? internal.dialogTitle
          : l.dialogs[shown.kind].title
  const confirmLabel =
    shown === null ? '' : shown.kind === 'leg' ? l.dialogs.leg.confirm : shown.kind === 'send' && internal ? internal.confirm : l.dialogs[shown.kind].confirm

  return (
    <section aria-label={l.title} className="flex flex-col gap-3">
      <div className="flex flex-wrap items-center justify-between gap-x-3 gap-y-1">
        <SectionTitle>{l.title}</SectionTitle>
        <span className="flex items-center gap-2 text-[0.8125rem] text-muted">
          <span className="tnum">{p.lifecycle === 'CLOSED' ? counted(days, l.closedAfterOne, l.closedAfter) : counted(days, l.openForOne, l.openFor)}</span>
          <CaseStageBadge stage={p.lifecycle} internal={internal} />
        </span>
      </div>

      <Stepper p={p} />

      <div ref={status} role="status" tabIndex={-1} className="focus-target flex flex-col gap-1 text-[0.8125rem]">
        {p.state === 'REJECTED' && <p className="m-0">{l.returned}</p>}
        {p.sentAt && p.sentBy && <p className="m-0 text-muted">{interpolate(internal ? internal.done : l.sent, { name: p.sentBy, time: formatDateTime(p.sentAt) })}</p>}
        {p.closedAt && p.closedBy && <p className="m-0 text-muted">{interpolate(l.closed, { name: p.closedBy, time: formatDateTime(p.closedAt) })}</p>}
        {closedHow ? <p className="m-0">{closedHow}</p> : <p className="m-0 text-muted">{l.howCloses[p.closureKind ?? 'ACTION']}</p>}
      </div>

      {actions.length > 0 && (
        <div role="group" aria-label={l.actionsLabel} className="flex flex-wrap items-center gap-2">
          {actions.map(({ key, label, icon }) => {
            const why = block(key)
            return (
              <StepButton
                key={key}
                label={label}
                icon={icon}
                primary={key === main}
                unavailable={why === null ? undefined : l.unavailable[why]}
                onClick={() => open({ kind: key })}
              />
            )
          })}
        </div>
      )}

      {error && (
        <p role="alert" className="m-0 rounded-control bg-danger-bg px-3 py-2 text-[0.8125rem] text-danger">
          {t.common.errors[error]}
        </p>
      )}

      {reversal && (
        <div className="flex flex-col gap-1">
          <h3 className="m-0 text-[0.8125rem] font-semibold">{l.legsTitle}</h3>
          <ul className="m-0 list-none p-0">
            {(p.legs ?? []).map((leg) => {
              const why = caseBlock('leg', p, role, writes, leg.leg)
              const reason = why === null ? undefined : l.unavailable[why]
              const secondPerson = leg.leg === 'BOOKS' && leg.status === 'OPEN' && legsMarkable && oneApprover
              const markReason = reason ?? (secondPerson && approvers.has(user?.userId ?? '') ? t.common.errors.BOOKS_NEED_SECOND_PERSON : undefined)
              // The plan pays the customer nothing: the money already went back, so the open step must not be read as a payment to make.
              const refunded =
                leg.leg === 'CUSTOMER_REFUND' && leg.status === 'OPEN' && !p.components.includes('REFUND_CUSTOMER')
                  ? p.components.includes('DISPUTE_CHARGEBACK')
                    ? l.refundedByBank
                    : l.refundedAlready
                  : null
              const name = (action: string) => interpolate(l.actions.legFor, { action, leg: l.legs[leg.leg] })
              return (
                <li key={leg.leg} className="flex flex-wrap items-center gap-x-3 gap-y-1.5 border-b border-rule py-2 last:border-b-0">
                  <span className="min-w-0 flex-[1_1_12rem] text-[0.8125rem]">
                    {l.legs[leg.leg]}
                    {leg.displayName && leg.recordedAt && (
                      <span className="block text-xs text-muted">
                        {interpolate(l.legBy, { name: leg.displayName, time: formatDateTime(leg.recordedAt) })}
                        {leg.note ? `. ${leg.note}` : ''}
                      </span>
                    )}
                    {refunded && <span className="block text-xs font-medium text-text">{refunded}</span>}
                    {secondPerson && <span className="block text-xs text-muted">{t.common.errors.BOOKS_NEED_SECOND_PERSON}</span>}
                  </span>
                  <LegStatusBadge status={leg.status} />
                  {legsMarkable && (
                    <span className="flex basis-full flex-wrap gap-2">
                      {leg.status === 'OPEN' ? (
                        <>
                          <StepButton label={l.actions.legDone} primary={leg.leg === firstOpenLeg} name={name(l.actions.legDone)} unavailable={markReason} icon={<CheckCircleIcon className={ACTION_ICON_CLASS} />} onClick={() => open({ kind: 'leg', leg, status: 'DONE' })} />
                          <StepButton label={l.actions.legNotApplicable} name={name(l.actions.legNotApplicable)} unavailable={markReason} icon={<MinusCircleIcon className={ACTION_ICON_CLASS} />} onClick={() => open({ kind: 'leg', leg, status: 'NOT_APPLICABLE' })} />
                        </>
                      ) : (
                        <StepButton label={l.actions.legReopen} name={name(l.actions.legReopen)} unavailable={reason} icon={<RedraftIcon className={ACTION_ICON_CLASS} />} onClick={() => open({ kind: 'leg', leg, status: 'OPEN' })} />
                      )}
                    </span>
                  )}
                </li>
              )
            })}
          </ul>
        </div>
      )}

      {((!internal && (p.lifecycle === 'SENT' || p.lifecycle === 'CLOSED')) || replies.length > 0) && (
        <div className="flex flex-col gap-1">
          <h3 className="m-0 text-[0.8125rem] font-semibold">{l.repliesTitle}</h3>
          <p className="m-0 text-xs text-muted">{l.repliesNote}</p>
          {replies.length === 0 ? (
            <p className="m-0 text-[0.8125rem] text-muted">{l.noReplies}</p>
          ) : (
            <ul className="m-0 list-none p-0">
              {replies.map((reply, i) => (
                <li key={`${reply.recordedAt}-${i}`} className="border-b border-rule py-1.5 text-[0.8125rem] last:border-b-0">
                  <span className="font-medium">{l.outcomes[reply.outcome]}</span>
                  <span className="block">{reply.note}</span>
                  <span className="block text-xs text-muted">{interpolate(l.legBy, { name: reply.displayName, time: formatDateTime(reply.recordedAt) })}</span>
                </li>
              ))}
            </ul>
          )}
        </div>
      )}

      <Dialog
        title={dialogTitle}
        open={asking !== null}
        onClose={close}
        onClosed={focusAfterDialog}
        actions={
          <>
            <Button onClick={close}>{t.caseFile.rail.cancel}</Button>
            <Button variant="primary" disabled={busy || (needsText && note.trim() === '')} onClick={() => void confirm()}>
              {confirmLabel}
            </Button>
          </>
        }
      >
        <div className="flex flex-col gap-3">
          {shown?.kind === 'send' && <p className="m-0 text-[0.8125rem] text-muted">{internal ? internal.dialogBody : l.dialogs.send.body}</p>}
          {shown?.kind === 'resubmit' && <p className="m-0 text-[0.8125rem] text-muted">{l.dialogs.resubmit.body}</p>}
          {shown?.kind === 'close' && reversal && <p className="m-0 text-[0.8125rem] text-muted">{l.dialogs.close.legsDone}</p>}
          {shown?.kind === 'reply' && (
            <fieldset className="m-0 flex flex-col gap-1 border-0 p-0">
              <legend className="mb-1 text-[0.8125rem] font-semibold">{l.dialogs.reply.outcome}</legend>
              {(['ACCEPTED', 'DISPUTED'] as const).map((value) => (
                <label key={value} className="flex items-center gap-2 text-[0.8125rem]">
                  <input type="radio" name={outcomeName} value={value} checked={outcome === value} onChange={() => setOutcome(value)} />
                  {l.outcomes[value]}
                </label>
              ))}
            </fieldset>
          )}
          {!(shown?.kind === 'close' && reversal) && (
            <div className="flex flex-col gap-1">
              <label htmlFor={noteId} className="text-[0.8125rem] font-semibold">
                {noteLabel}
              </label>
              <textarea
                id={noteId}
                rows={3}
                maxLength={2000}
                value={note}
                onChange={(e) => setNote(e.target.value)}
                className="w-full rounded-control border border-rule-strong bg-sheet p-2 text-[0.8125rem]"
              />
            </div>
          )}
        </div>
      </Dialog>
    </section>
  )
}
