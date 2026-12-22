import { useCallback, type MouseEvent } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import type { ApiClient } from '../../api/client'
import type { Finding, Proposal, RootCause } from '../../api/types'
import { Button, IconButton } from '../../components/Button'
import { Money, moneyText } from '../../components/Money'
import { TableScroll, Td, Th, actionColumn, compactTable, share, tableClass } from '../../components/Table'
import { Tooltip } from '../../components/Tooltip'
import { useNarrow } from '../../focus'
import { interpolate, useT, type Dictionary, type Language } from '../../i18n'
import { pick } from '../../i18n/lookup'
import { causeLabel } from './causeLabel'
import { KIND_COLUMN, KindBadge } from './KindBadge'
import { ProposalStateBadge } from './StateBadge'
import { ACTION_ICON_CLASS, STEP_ICONS } from './actionIcon'
import { leadAction } from './actionVerb'
import { internalWords } from './internalWork'
import { useLoad } from './useLoad'

/** The cause's name in the language shown; the code when the catalogue lists it but nothing names it, `fallback` when it is not listed. */
export function causeName(t: Dictionary, lang: Language, code: string, cause: RootCause | undefined, fallback: string): string {
  return causeLabel(t, lang, code, cause) ?? (cause ? code : fallback)
}

/** What each work row needs to name its action and its cause: the proposals and the catalogue of causes. */
export function useWorkReferences(client: ApiClient, merchantId: string) {
  const load = useCallback(
    () =>
      Promise.all([
        client.getProposals(merchantId, { pageSize: 100 }),
        // Without the catalogue the rows show a neutral cause text; the list itself still works.
        client.getRootCauses().then((list) => list.data, () => [] as RootCause[]),
      ]).then(([proposals, causes]) => ({ proposals: proposals.data, causes })),
    [client, merchantId],
  )
  return useLoad(load, `work-refs:${merchantId}`)
}

/** The cause takes the width the other columns leave, and about a third of a wide table. */
const CAUSE_COLUMN = 'w-full min-w-28 @max-[44rem]/table:min-w-24 @min-[48rem]/table:w-[30%]'

/** In the table a long step ("waiting for the second approver") takes two lines, so the actions stay in view. */
const STEP_CELL = '[&_[data-tone]]:h-auto [&_[data-tone]]:min-h-6 [&_[data-tone]]:whitespace-normal [&_[data-tone]]:rounded-[0.75rem] [&_[data-tone]]:py-0.5'

/**
 * Findings that wait for a person, one row each, with the one action that opens the case. Below 560 px the
 * rows stack: the code and kind on top, the cause under them, the amount and the action at the bottom.
 *
 * The same columns on the Overview and on the To do page: the kind chip has a column of its own at one width, so
 * every cause starts at the same edge; the cause takes the rest of the width, on two lines when it is long; then the
 * step the proposal has reached; the amount is right-aligned; the action is an icon button. The rows keep the order of
 * the queue (R-26), so a row already approved or sent stays in its place and says so.
 */
export function WorkTable({
  merchantId,
  rows,
  proposals,
  causes,
  lang,
  showKind = true,
}: {
  merchantId: string
  rows: Finding[]
  proposals: Proposal[]
  causes: RootCause[]
  lang: Language
  /** False when the list is already narrowed to one kind by a tab: the kind column would only repeat the tab. */
  showKind?: boolean
}) {
  const { t } = useT()
  const navigate = useNavigate()
  const narrow = useNarrow()
  const w = t.overview.work
  const base = `/merchants/${encodeURIComponent(merchantId)}`

  const items = rows.map((f) => {
    const awaiting = f.state === 'AWAITING_DETERMINATION'
    const proposal = proposals.find((p) => p.proposalId === f.proposalId)
    const lead = awaiting ? null : leadAction(proposal)
    const action = awaiting ? w.decide : lead ? pick(t.common.actions, lead, w.openCase) : w.openCase
    // Customer money and losses show their size without a sign; the books show what is to be corrected in them: the gap
    // between the books and the money, or, for a case that has no such gap (a refund the books never reversed, a credit
    // the books never recorded), the amount of the proposal.
    const amount = f.differenceType === 'BOOKKEEPING' ? (f.bookGapVnd ?? proposal?.actionAmountVnd ?? null) : Math.abs(f.exposureVnd)
    // A refund gives the customer back the whole payment, so it can be more than the money that arrived: both show.
    const refund = f.differenceType === 'EXCESS' && proposal?.components.includes('REFUND_CUSTOMER') && proposal.actionAmountVnd !== amount ? proposal.actionAmountVnd : null
    // The step the case has reached: a decision put off, else the state of the proposal; a row with no proposal yet that
    // waits for a decision says so.
    const step = f.deferred ? 'DEFERRED' : (proposal?.state ?? (awaiting ? 'NEEDS_DETERMINATION' : null))
    const badge = step === null ? null : <ProposalStateBadge state={step} internal={proposal && internalWords(t, proposal)} />
    const cause = causeName(t, lang, f.rootCause, causes.find((c) => c.code === f.rootCause), w.unknownCause)
    const orderId = f.orderId
    const link =
      orderId === null ? (
        t.common.emptyValue
      ) : (
        <Link to={`${base}/orders/${encodeURIComponent(orderId)}`} className="font-semibold text-brand underline-offset-2 hover:underline">
          {orderId}
        </Link>
      )
    const money = (
      <>
        {amount === null ? t.common.emptyValue : <Money vnd={amount} labels={f.labels} />}
        {refund !== null && (
          <Tooltip label={w.refundHint} className="flex justify-end">
            <span tabIndex={0} aria-description={w.refundHint} className="cursor-help whitespace-nowrap rounded-sm text-xs font-normal text-muted underline decoration-dotted underline-offset-4">
              {interpolate(w.refund, { amount: moneyText(refund) })}
            </span>
          </Tooltip>
        )}
      </>
    )
    const target = orderId === null ? null : `${base}/orders/${encodeURIComponent(orderId)}${awaiting ? '' : '?tab=proposal'}`
    const caseTo = orderId === null ? null : `${base}/orders/${encodeURIComponent(orderId)}`
    const proposalLabel = lead ? interpolate(w.viewProposalOf, { action }) : w.viewProposal
    // The same three actions on every row and in every tab, in the same places: open the case, decide, view the
    // proposal. One that does not apply to this row stays in its place, dimmed, and says why; a decision waiting on
    // this person is the filled button.
    const steps = [
      { key: 'case', label: w.openCase, Icon: STEP_ICONS.openCase, primary: false, reason: caseTo ? undefined : w.unavailable.proposal, to: caseTo },
      { key: 'decide', label: w.decide, Icon: STEP_ICONS.decide, primary: awaiting, reason: awaiting && caseTo ? undefined : w.unavailable.decision, to: caseTo },
      { key: 'proposal', label: proposalLabel, Icon: STEP_ICONS.review, primary: false, reason: lead && caseTo ? undefined : w.unavailable.proposal, to: caseTo && `${caseTo}?tab=proposal` },
    ]
    const nameOf = (label: string) => (orderId === null ? label : interpolate(w.actionFor, { action: label, orderId }))
    const button = (
      <span className="inline-flex items-center gap-1.5 @max-[44rem]/table:gap-0.5">
        {steps.map(({ key, label, Icon, primary, reason, to }) => (
          <IconButton key={key} label={label} aria-label={nameOf(label)} primary={primary} unavailable={reason} icon={<Icon className={ACTION_ICON_CLASS} />} onClick={() => to && navigate(to)} />
        ))}
      </span>
    )
    // On a phone there is no pointer to rest on an icon, so the card shows the words beside each icon.
    const cardButton = (
      <span className="flex flex-wrap gap-1.5">
        {steps.map(({ key, label, Icon, primary, reason, to }) => (
          <Button key={key} variant={primary ? 'primary' : 'outline'} disabled={reason !== undefined} title={reason} aria-label={nameOf(label)} onClick={() => to && navigate(to)}>
            <Icon className={ACTION_ICON_CLASS} />
            {key === 'proposal' ? w.viewProposal : label}
          </Button>
        ))}
      </span>
    )
    return { f, cause, link, money, badge, button, cardButton, target }
  })

  /** A click on the row, not on a link or button inside it, opens the case like the button does. */
  const openRow = (target: string | null) => (e: MouseEvent<HTMLElement>) => {
    if (target && !(e.target as HTMLElement).closest('a, button')) navigate(target)
  }

  if (narrow) {
    return (
      <ul aria-label={w.tableLabel} className="m-0 list-none p-0">
        {items.map(({ f, cause, link, money, badge, cardButton, target }) => (
          <li key={f.findingId} onClick={openRow(target)} className="flex cursor-pointer flex-col gap-1.5 border-b border-rule py-3 last:border-b-0">
            <div className="flex items-center justify-between gap-2">
              <span className="shrink-0 whitespace-nowrap font-semibold">{link}</span>
              <span className="flex min-w-0 flex-wrap justify-end gap-1">
                {showKind && <KindBadge kind={f.differenceType} />}
                {badge}
              </span>
            </div>
            <span className="text-[0.8125rem] leading-5 text-muted">{cause}</span>
            <span className="flex flex-wrap items-baseline justify-between gap-x-2 text-[0.8125rem]">
              <span className="text-muted">{w.columns.amount}</span>
              <span className="ml-auto text-right font-medium">{money}</span>
            </span>
            {cardButton}
          </li>
        ))}
      </ul>
    )
  }

  return (
    <TableScroll plain label={w.tableLabel}>
      <table className={`${tableClass} ${compactTable}`}>
        <thead>
          <tr>
            {/* Each column has its share of the width, so the columns spread evenly across the table. */}
            <Th className={`${share.s} whitespace-nowrap`}>{w.columns.orderId}</Th>
            {showKind && <Th className={`${KIND_COLUMN} ${share.l}`}>{w.columns.kind}</Th>}
            <Th className={CAUSE_COLUMN}>{w.columns.cause}</Th>
            <Th className={`${share.m} whitespace-nowrap`}>{w.columns.step}</Th>
            <Th align="right" className={`${share.m} whitespace-nowrap`}>{w.columns.amount}</Th>
            <Th className={actionColumn}>{w.columns.action}</Th>
          </tr>
        </thead>
        <tbody>
          {items.map(({ f, cause, link, money, badge, button, target }) => (
            <tr key={f.findingId} onClick={openRow(target)} className="cursor-pointer hover:bg-tint">
              <Td className="whitespace-nowrap">{link}</Td>
              {showKind && (
                <Td className="whitespace-nowrap">
                  <KindBadge kind={f.differenceType} />
                </Td>
              )}
              {/* A long cause takes a second line rather than being cut. */}
              <Td className={CAUSE_COLUMN}>{cause}</Td>
              <Td className={STEP_CELL}>
                <span className="block min-w-[8.25rem] @max-[44rem]/table:min-w-[7.25rem]">{badge ?? <span className="text-muted">{t.common.emptyValue}</span>}</span>
              </Td>
              <Td num className="font-medium">
                {money}
              </Td>
              <Td className={actionColumn}>{button}</Td>
            </tr>
          ))}
        </tbody>
      </table>
    </TableScroll>
  )
}
