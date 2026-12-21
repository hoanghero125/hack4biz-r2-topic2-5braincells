import { useState, type ReactNode } from 'react'
import { Link } from 'react-router-dom'
import { ApiError } from '../../api/client'
import type { CreditDecisionKind, CreditStatus, CreditSuggestion, UnmatchedCredit } from '../../api/types'
import { Badge, type Tone } from '../../components/Badge'
import { Button, IconButton } from '../../components/Button'
import { Code } from '../../components/Code'
import { CheckCircleIcon, CrossCircleIcon, NoMatchIcon, UndoIcon } from '../../components/Icons'
import { Money, moneyText } from '../../components/Money'
import { TableScroll, Td, Th, actionColumn, fillColumn, share, tableClass } from '../../components/Table'
import { formatDate, formatDateTime } from '../../format'
import { useNarrow } from '../../focus'
import { interpolate, useT } from '../../i18n'
import { useSession } from '../../session'
import { ACTION_ICON_CLASS } from '../shared/actionIcon'
import { KIND_COLUMN } from '../shared/KindBadge'
import { partyName } from '../shared/partyName'

/** A row as the person left it: the credit the API answered with, and the sentence that says what was done. */
export interface Patch {
  credit: UnmatchedCredit
  message: string
}

const TONES: Record<CreditStatus, Tone> = { OPEN: 'action', CONFIRMED: 'ok', NO_MATCH: 'neutral' }
const DECIDERS = ['MERCHANT_OWNER', 'MERCHANT_ACCOUNTANT', 'SECOND_APPROVER']
/** Suggestions shown for one credit; the rest are counted. */
const SHOWN = 3


/** One action: an icon with its words in a tooltip, or, on a phone where nothing can be rested on, the icon with its words beside it. */
function Act({
  narrow,
  label,
  short,
  name,
  icon,
  primary = false,
  unavailable,
  onClick,
}: {
  narrow: boolean
  label: string
  short: string
  name: string
  icon: ReactNode
  primary?: boolean
  unavailable: string | undefined
  onClick: () => void
}) {
  if (!narrow) return <IconButton label={label} aria-label={name} primary={primary} unavailable={unavailable} icon={icon} onClick={onClick} />
  return (
    <Button variant={primary ? 'primary' : 'outline'} disabled={unavailable !== undefined} title={unavailable} aria-label={name} onClick={onClick}>
      {icon}
      {short}
    </Button>
  )
}

function Suggestion({
  merchantId,
  credit,
  suggestion,
  busy,
  unavailable,
  narrow,
  onDecide,
}: {
  merchantId: string
  credit: UnmatchedCredit
  suggestion: CreditSuggestion
  busy: boolean
  unavailable: string | undefined
  narrow: boolean
  onDecide: (kind: CreditDecisionKind, orderId: string) => void
}) {
  const { t } = useT()
  const c = t.credits
  const s = c.suggestion
  const days = interpolate(suggestion.daysBeforeCredit === 1 ? s.daysOne : s.days, { n: suggestion.daysBeforeCredit })
  const difference = suggestion.amountDifferenceVnd === 0 ? s.exact : interpolate(s.difference, { amount: moneyText(suggestion.amountDifferenceVnd) })
  const reason = unavailable ?? (busy ? '…' : undefined)
  return (
    <li className="flex flex-wrap items-center justify-between gap-x-3 gap-y-1.5 py-1" data-suggestion={suggestion.orderId}>
      <span className="flex min-w-[12rem] flex-1 flex-col">
        <span className="flex flex-wrap items-baseline gap-x-2">
          <span className="text-xs text-muted">{interpolate(s.rank, { n: suggestion.rank })}</span>
          <Link to={`/merchants/${encodeURIComponent(merchantId)}/orders/${encodeURIComponent(suggestion.orderId)}`} className="font-semibold text-brand underline-offset-2 hover:underline">
            {suggestion.orderId}
          </Link>
          <span className="text-xs text-muted">
            <Code value={partyName(t, suggestion.channel)} />
          </span>
        </span>
        <span className="text-xs text-muted">
          {difference} · {days}
        </span>
      </span>
      <span className="inline-flex flex-none items-center gap-1.5">
        <Act
          narrow={narrow}
          label={c.actions.confirm}
          short={c.actions.confirmShort}
          name={interpolate(c.actions.confirmFor, { line: credit.statementLineId, orderId: suggestion.orderId })}
          primary={suggestion.rank === 1}
          unavailable={reason}
          icon={<CheckCircleIcon className={ACTION_ICON_CLASS} />}
          onClick={() => onDecide('CONFIRM', suggestion.orderId)}
        />
        <Act
          narrow={narrow}
          label={c.actions.reject}
          short={c.actions.rejectShort}
          name={interpolate(c.actions.rejectFor, { line: credit.statementLineId, orderId: suggestion.orderId })}
          unavailable={reason}
          icon={<CrossCircleIcon className={ACTION_ICON_CLASS} />}
          onClick={() => onDecide('REJECT', suggestion.orderId)}
        />
      </span>
    </li>
  )
}

/**
 * One row for each credit: the date and amount, the orders that may fit it with an icon to confirm or reject each, the
 * status as a chip, and the row-level actions (no order fits, undo). A decided row keeps its place and shows who decided.
 */
export function CreditsTable({
  merchantId,
  rows,
  patches,
  onChanged,
}: {
  merchantId: string
  rows: UnmatchedCredit[]
  patches: Record<string, Patch>
  onChanged: (patch: Patch) => void
}) {
  const { t } = useT()
  const { client, user } = useSession()
  const c = t.credits
  const [busy, setBusy] = useState<string | null>(null)
  const [announce, setAnnounce] = useState<{ text: string; failed: boolean } | null>(null)
  const narrow = useNarrow()
  const may = user !== null && DECIDERS.includes(user.role)
  const unavailable = may ? undefined : c.unavailable.role
  const base = `/merchants/${encodeURIComponent(merchantId)}`

  async function run(credit: UnmatchedCredit, call: () => Promise<UnmatchedCredit>, message: string) {
    setBusy(credit.statementLineId)
    try {
      const next = await call()
      onChanged({ credit: next, message })
      setAnnounce({ text: message, failed: false })
    } catch (e) {
      setAnnounce({ text: `${c.failed} ${t.common.errors[e instanceof ApiError ? e.code : 'INTERNAL']}`, failed: true })
    } finally {
      setBusy(null)
    }
  }
  const decide = (credit: UnmatchedCredit, kind: CreditDecisionKind, orderId: string | null) =>
    run(
      credit,
      () => client.postCreditDecision(merchantId, credit.statementLineId, { decision: kind, orderId }),
      interpolate(c.done[kind], { line: credit.statementLineId, orderId: orderId ?? '' }),
    )
  const undo = (credit: UnmatchedCredit) =>
    run(credit, () => client.deleteCreditDecision(merchantId, credit.statementLineId), interpolate(c.done.undone, { line: credit.statementLineId }))

  const current = (original: UnmatchedCredit) => patches[original.statementLineId]?.credit ?? original

  /** What stands in the suggestions column: the orders that may fit, or what was decided. */
  function detail(credit: UnmatchedCredit) {
    const open = credit.status === 'OPEN'
    const shown = credit.suggestions.slice(0, SHOWN)
    const hidden = credit.candidateCount - credit.rejectedOrderIds.length - shown.length
    return (
      <>
        {open ? (
          shown.length > 0 ? (
            <ul className="m-0 list-none p-0">
              {shown.map((s) => (
                <Suggestion
                  key={s.orderId}
                  merchantId={merchantId}
                  credit={credit}
                  suggestion={s}
                  busy={busy === credit.statementLineId}
                  unavailable={unavailable}
                  narrow={narrow}
                  onDecide={(kind, orderId) => decide(credit, kind, orderId)}
                />
              ))}
            </ul>
          ) : (
            <span className="text-muted">{c.noSuggestions}</span>
          )
        ) : credit.confirmedOrderId ? (
          <Link to={`${base}/orders/${encodeURIComponent(credit.confirmedOrderId)}`} className="font-semibold text-brand underline-offset-2 hover:underline">
            {interpolate(c.confirmedOrder, { orderId: credit.confirmedOrderId })}
          </Link>
        ) : (
          <span className="text-muted">{t.common.emptyValue}</span>
        )}
        {open && hidden > 0 && <span className="block pt-0.5 text-xs text-muted">{interpolate(c.moreCandidates, { n: hidden })}</span>}
        {credit.rejectedOrderIds.length > 0 && (
          <span className="block pt-0.5 text-xs text-muted">{interpolate(c.rejected, { orders: credit.rejectedOrderIds.join(', ') })}</span>
        )}
        {!open && credit.decision && (
          <span className="block pt-0.5 text-xs text-muted">
            {interpolate(c.decidedBy, { name: credit.decision.decidedByName, time: formatDateTime(credit.decision.decidedAt) })}
          </span>
        )}
      </>
    )
  }

  /** The action of the whole credit: none fits while it is open, undo once it is decided. */
  function rowAction(credit: UnmatchedCredit) {
    const reason = unavailable ?? (busy === credit.statementLineId ? '…' : undefined)
    return credit.status === 'OPEN' ? (
      <Act
        narrow={narrow}
        label={c.actions.noneFits}
        short={c.actions.noneFitsShort}
        name={interpolate(c.actions.noneFitsFor, { line: credit.statementLineId })}
        unavailable={reason}
        icon={<NoMatchIcon className={ACTION_ICON_CLASS} />}
        onClick={() => decide(credit, 'NONE_FITS', null)}
      />
    ) : (
      <Act
        narrow={narrow}
        label={c.actions.undo}
        short={c.actions.undoShort}
        name={interpolate(c.actions.undoFor, { line: credit.statementLineId })}
        unavailable={reason}
        icon={<UndoIcon className={ACTION_ICON_CLASS} />}
        onClick={() => undo(credit)}
      />
    )
  }

  return (
    <>
      {narrow ? (
        // On a phone each credit is a card: the date and the status on top, the amount, the orders, the action.
        <ul aria-label={c.tableLabel} className="m-0 list-none p-0">
          {rows.map((original) => {
            const credit = current(original)
            return (
              <li key={credit.statementLineId} data-credit={credit.statementLineId} className="flex flex-col gap-2 border-b border-rule py-3 last:border-b-0">
                <div className="flex items-center justify-between gap-2">
                  <span>
                    <span className="tnum block font-semibold">{formatDate(credit.bookingDate)}</span>
                    <span className="block text-xs text-muted">
                      <Code value={credit.statementLineId} />
                    </span>
                  </span>
                  <Badge tone={TONES[credit.status]} dot={credit.status === 'OPEN'}>
                    {c.status[credit.status]}
                  </Badge>
                </div>
                <span className="font-medium">
                  <Money vnd={credit.amountVnd} />
                </span>
                <div>{detail(credit)}</div>
                <div className="flex flex-wrap gap-1.5">{rowAction(credit)}</div>
              </li>
            )
          })}
        </ul>
      ) : (
        <TableScroll plain label={c.tableLabel}>
          <table className={tableClass}>
            <thead>
              <tr>
                <Th className={`${share.m} whitespace-nowrap`}>{c.columns.date}</Th>
                <Th align="right" className={`${share.l} whitespace-nowrap`}>{c.columns.amount}</Th>
                <Th className={`${fillColumn} min-w-[22rem]`}>{c.columns.suggestions}</Th>
                <Th className={KIND_COLUMN}>{c.columns.status}</Th>
                <Th className={actionColumn}>{c.columns.action}</Th>
              </tr>
            </thead>
            <tbody>
              {rows.map((original) => {
                const credit = current(original)
                return (
                  <tr key={credit.statementLineId} data-credit={credit.statementLineId} className="align-top">
                    <Td className="whitespace-nowrap">
                      <span className="tnum block">{formatDate(credit.bookingDate)}</span>
                      <span className="block text-xs text-muted">
                        <Code value={credit.statementLineId} />
                      </span>
                    </Td>
                    <Td num className="font-medium">
                      <Money vnd={credit.amountVnd} />
                    </Td>
                    <Td className={`${fillColumn} min-w-[22rem] max-w-none`}>{detail(credit)}</Td>
                    <Td className={KIND_COLUMN}>
                      <Badge tone={TONES[credit.status]} dot={credit.status === 'OPEN'}>
                        {c.status[credit.status]}
                      </Badge>
                    </Td>
                    <Td className={actionColumn}>{rowAction(credit)}</Td>
                  </tr>
                )
              })}
            </tbody>
          </table>
        </TableScroll>
      )}
      {/* The result of the last action is read out; a failure also stays on the page. */}
      <p data-credits-result role={announce?.failed ? 'alert' : 'status'} className={`m-0 min-h-5 text-[0.8125rem] ${announce?.failed ? 'text-danger' : 'text-muted'}`}>
        {announce?.text}
      </p>
    </>
  )
}
