import { useCallback, type MouseEvent } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import type { ApiClient } from '../../api/client'
import type { Finding, Proposal, RootCause } from '../../api/types'
import { Button, IconButton } from '../../components/Button'
import { Money } from '../../components/Money'
import { TableScroll, Td, Th, actionColumn, fillColumn, tableClass } from '../../components/Table'
import { OneLine } from '../../components/Tooltip'
import { useNarrow } from '../../focus'
import { interpolate, useT, type Dictionary, type Language } from '../../i18n'
import { pick } from '../../i18n/lookup'
import { causeLabel } from './causeLabel'
import { KIND_COLUMN, KindBadge } from './KindBadge'
import { ACTION_ICONS, ACTION_ICON_CLASS, STEP_ICONS } from './actionIcon'
import { leadAction } from './actionVerb'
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

/**
 * Findings that wait for a person, one row each, with the one action that opens the case. Below 560 px the
 * rows stack: the code and kind on top, the cause under them, the amount and the action at the bottom.
 *
 * The same columns on the Overview and on the To do page: the kind chip has a column of its own at one width, so
 * every cause starts at the same edge; the cause takes the rest of the width on one line (the whole cause in a
 * tooltip when it is cut); the amount is right-aligned with its label tags before it; the action is an icon button.
 */
export function WorkTable({
  merchantId,
  rows,
  proposals,
  causes,
  lang,
}: {
  merchantId: string
  rows: Finding[]
  proposals: Proposal[]
  causes: RootCause[]
  lang: Language
}) {
  const { t } = useT()
  const navigate = useNavigate()
  const narrow = useNarrow()
  const w = t.overview.work
  const base = `/merchants/${encodeURIComponent(merchantId)}`

  const items = rows.map((f) => {
    const awaiting = f.state === 'AWAITING_DETERMINATION'
    const lead = awaiting ? null : leadAction(proposals.find((p) => p.proposalId === f.proposalId))
    const action = awaiting ? w.decide : lead ? pick(t.common.actions, lead, w.openCase) : w.openCase
    const Icon = awaiting ? STEP_ICONS.decide : lead && lead in ACTION_ICONS ? ACTION_ICONS[lead] : STEP_ICONS.openCase
    // customer money and losses show their size without a sign; the books show the gap
    const amount = f.differenceType === 'BOOKKEEPING' ? f.bookGapVnd : Math.abs(f.exposureVnd)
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
    const money = amount === null ? t.common.emptyValue : <Money vnd={amount} labels={f.labels} />
    const target = orderId === null ? null : `${base}/orders/${encodeURIComponent(orderId)}${awaiting ? '' : '?tab=proposal'}`
    const name = orderId === null ? action : interpolate(w.actionFor, { action, orderId })
    // A decision waits on this person: the filled button. A proposed step only opens its case: the outlined one.
    const button =
      target === null ? null : (
        <IconButton label={action} aria-label={name} primary={awaiting} icon={<Icon className={ACTION_ICON_CLASS} />} onClick={() => navigate(target)} />
      )
    // On a phone there is no pointer to rest on an icon, so the card keeps the words beside it.
    const cardButton =
      target === null ? null : (
        <Button variant={awaiting ? 'primary' : 'outline'} aria-label={name} onClick={() => navigate(target)}>
          <Icon className={ACTION_ICON_CLASS} />
          {action}
        </Button>
      )
    return { f, cause, link, money, button, cardButton, target }
  })

  /** A click on the row, not on a link or button inside it, opens the case like the button does. */
  const openRow = (target: string | null) => (e: MouseEvent<HTMLElement>) => {
    if (target && !(e.target as HTMLElement).closest('a, button')) navigate(target)
  }

  if (narrow) {
    return (
      <ul aria-label={w.tableLabel} className="m-0 list-none p-0">
        {items.map(({ f, cause, link, money, cardButton, target }) => (
          <li key={f.findingId} onClick={openRow(target)} className="flex cursor-pointer flex-col gap-1.5 border-b border-rule py-3 last:border-b-0">
            <div className="flex items-center justify-between gap-2">
              <span className="font-semibold">{link}</span>
              <KindBadge kind={f.differenceType} />
            </div>
            <span className="text-[0.8125rem] leading-5 text-muted">{cause}</span>
            <div className="flex items-center justify-between gap-2">
              <span className="font-medium">{money}</span>
              {cardButton}
            </div>
          </li>
        ))}
      </ul>
    )
  }

  return (
    <TableScroll plain label={w.tableLabel}>
      <table className={tableClass}>
        <thead>
          <tr>
            <Th className="w-px whitespace-nowrap">{w.columns.orderId}</Th>
            <Th className={KIND_COLUMN}>{w.columns.kind}</Th>
            <Th className={fillColumn}>{w.columns.cause}</Th>
            <Th align="right" className="whitespace-nowrap">{w.columns.amount}</Th>
            <Th className={actionColumn}>{w.columns.action}</Th>
          </tr>
        </thead>
        <tbody>
          {items.map(({ f, cause, link, money, button, target }) => (
            <tr key={f.findingId} onClick={openRow(target)} className="cursor-pointer hover:bg-tint">
              <Td className="whitespace-nowrap">{link}</Td>
              <Td className="whitespace-nowrap">
                <KindBadge kind={f.differenceType} />
              </Td>
              <Td className={fillColumn}>
                <OneLine text={cause} />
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
