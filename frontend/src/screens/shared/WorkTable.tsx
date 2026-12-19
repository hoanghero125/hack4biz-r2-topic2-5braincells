import { useCallback, type MouseEvent } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import type { ApiClient } from '../../api/client'
import type { Finding, Proposal, RootCause } from '../../api/types'
import { Button } from '../../components/Button'
import { Money } from '../../components/Money'
import { TableScroll, Td, Th } from '../../components/Table'
import { useNarrow } from '../../focus'
import { interpolate, useT, type Dictionary, type Language } from '../../i18n'
import { pick } from '../../i18n/lookup'
import { causeLabel } from './causeLabel'
import { KindBadge } from './KindBadge'
import { leadAction } from './actionVerb'
import { useLoad } from './useLoad'

/** The cause's name in the language shown; the code when the catalogue lists it but nothing names it, `fallback` when it is not listed. */
export function causeName(t: Dictionary, lang: Language, code: string, cause: RootCause | undefined, fallback: string): string {
  return causeLabel(t, lang, code, cause) ?? (cause ? code : fallback)
}

/** A cause shown in a narrow cell: a code may wrap only after an underscore, never inside a word. */
export function BreakableCause({ text }: { text: string }) {
  const parts = text.split('_')
  return (
    <>
      {parts.map((part, i) => (
        <span key={i}>
          {part}
          {i < parts.length - 1 && (
            <>
              _<wbr />
            </>
          )}
        </span>
      ))}
    </>
  )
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
 */
export function WorkTable({
  merchantId,
  rows,
  proposals,
  causes,
  lang,
  compact = false,
}: {
  merchantId: string
  rows: Finding[]
  proposals: Proposal[]
  causes: RootCause[]
  lang: Language
  /** In a narrow card (the Overview): the kind and the cause share one cell. A full-width page gives each its column. */
  compact?: boolean
}) {
  const { t } = useT()
  const navigate = useNavigate()
  const narrow = useNarrow()
  const w = t.overview.work
  const base = `/merchants/${encodeURIComponent(merchantId)}`

  const items = rows.map((f) => {
    const awaiting = f.state === 'AWAITING_DETERMINATION'
    const action = awaiting
      ? w.decide
      : (() => {
          const lead = leadAction(proposals.find((p) => p.proposalId === f.proposalId))
          return lead ? pick(t.common.actions, lead, w.openCase) : w.openCase
        })()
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
    // In the narrow Overview card a tag may go under its amount, leaving the cause its room.
    const money = amount === null ? t.common.emptyValue : <Money vnd={amount} labels={f.labels} wrap={compact} />
    const button =
      orderId === null ? null : (
        <Button
          variant="outline"
          aria-label={interpolate(w.actionFor, { action, orderId })}
          onClick={() => navigate(`${base}/orders/${encodeURIComponent(orderId)}${awaiting ? '' : '?tab=proposal'}`)}
        >
          {action}
        </Button>
      )
    const target = orderId === null ? null : `${base}/orders/${encodeURIComponent(orderId)}${awaiting ? '' : '?tab=proposal'}`
    return { f, cause, link, money, button, target }
  })

  /** A click on the row, not on a link or button inside it, opens the case like the button does. */
  const openRow = (target: string | null) => (e: MouseEvent<HTMLElement>) => {
    if (target && !(e.target as HTMLElement).closest('a, button')) navigate(target)
  }

  if (narrow) {
    return (
      <ul aria-label={w.tableLabel} className="m-0 list-none p-0">
        {items.map(({ f, cause, link, money, button, target }) => (
          <li key={f.findingId} onClick={openRow(target)} className="flex cursor-pointer flex-col gap-1 border-b border-rule py-2.5 last:border-b-0">
            <div className="flex items-center justify-between gap-2">
              <span className="font-semibold">{link}</span>
              <KindBadge kind={f.differenceType} />
            </div>
            <span className="text-[0.8125rem] leading-4 text-muted">{cause}</span>
            <div className="flex items-center justify-between gap-2">
              <span className="font-medium">{money}</span>
              {button}
            </div>
          </li>
        ))}
      </ul>
    )
  }

  return (
    <TableScroll plain label={w.tableLabel}>
      <table className="w-full border-collapse text-sm">
        <thead>
          <tr>
            <Th>{w.columns.orderId}</Th>
            {!compact && <Th>{w.columns.kind}</Th>}
            <Th>{w.columns.cause}</Th>
            <Th align="right">{w.columns.amount}</Th>
            <Th align="right">{w.columns.action}</Th>
          </tr>
        </thead>
        <tbody>
          {items.map(({ f, cause, link, money, button, target }) => (
            <tr key={f.findingId} onClick={openRow(target)} className="cursor-pointer hover:bg-tint">
              <Td className="whitespace-nowrap font-semibold">{link}</Td>
              {compact ? (
                // The kind of work and its cause are one fact: what this item is. One cell, the badge then the cause.
                <Td className="w-full min-w-[12rem] text-[0.8125rem] leading-4">
                  <span className="flex items-center gap-2.5">
                    <span className="flex-none">
                      <KindBadge kind={f.differenceType} />
                    </span>
                    <span className="min-w-0">
                      <BreakableCause text={cause} />
                    </span>
                  </span>
                </Td>
              ) : (
                <>
                  <Td className="whitespace-nowrap">
                    <KindBadge kind={f.differenceType} />
                  </Td>
                  <Td className="w-full min-w-[10rem] text-[0.8125rem] leading-4">
                    <BreakableCause text={cause} />
                  </Td>
                </>
              )}
              <Td num className="font-medium">
                {money}
              </Td>
              <Td num className="whitespace-nowrap">
                {button}
              </Td>
            </tr>
          ))}
        </tbody>
      </table>
    </TableScroll>
  )
}
