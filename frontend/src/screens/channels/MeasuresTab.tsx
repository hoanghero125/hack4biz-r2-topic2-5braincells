import { useCallback, useState, type ReactNode } from 'react'
import type { MeasureGroupBy, MeasureRow, Rate } from '../../api/types'
import { Tag } from '../../components/Badge'
import { Code } from '../../components/Code'
import { LabelChip, Money, labelsOfParts } from '../../components/Money'
import { TableScroll, Td, Th, tableClass } from '../../components/Table'
import { OneLine } from '../../components/Tooltip'
import { interpolate, useT } from '../../i18n'
import { useNarrow } from '../../focus'
import { useSession } from '../../session'
import { EmptyToOrders, Failed, Loading } from '../shared/states'
import { useLoad } from '../shared/useLoad'
import { useSwap } from '../../motion'
import { formatBps, formatDecimal } from '../shared/formatRate'

type Group = NonNullable<MeasureGroupBy>
/** On a phone the figure columns pad a little less, so the name and both money columns are seen together. */
const PHONE_PADDING = '[&_td:not(:first-child)]:px-1 [&_th:not(:first-child)]:px-1 [&_th:first-child]:pl-3!'
const GROUPS: Group[] = ['CHANNEL', 'PROVIDER']

/** The grouping toggle: two buttons, the pressed one is the current view. */
function GroupToggle({ value, onChange }: { value: Group; onChange: (group: Group) => void }) {
  const { t } = useT()
  return (
    <div role="group" aria-label={t.channels.measures.groupLabel} className="inline-flex h-8 rounded-control border border-rule-strong bg-sheet">
      {GROUPS.map((group) => (
        <button
          key={group}
          type="button"
          aria-pressed={value === group}
          onClick={() => onChange(group)}
          className={`px-3 text-[0.8125rem] first:rounded-l-[7px] last:rounded-r-[7px] transition-colors duration-150 ${value === group ? 'bg-brand font-semibold text-on-brand' : 'bg-sheet font-medium text-muted hover:bg-tint'}`}
        >
          {t.channels.measures.group[group]}
        </button>
      ))}
    </div>
  )
}

/** `n/m` on one line, so every row keeps one height; the percentage the API computed is read out and shown on hover. */
function RateCell({ rate }: { rate: Rate }) {
  const { t, lang } = useT()
  if (rate.denominator === 0) return <>{t.common.emptyValue}</>
  const percent = rate.bps !== null ? formatBps(rate.bps, lang) : null
  return (
    <span title={percent ?? undefined}>
      {interpolate(t.channels.measures.ratioOf, { n: rate.numerator, m: rate.denominator })}
      {percent && <span className="sr-only"> ({percent})</span>}
    </span>
  )
}

function Row({ row, first, sticky, narrow }: { row: MeasureRow; first: ReactNode; sticky: string; narrow: boolean }) {
  const { t, lang } = useT()
  const dash = t.common.emptyValue
  const bps = (value: number | null) => (value === null ? dash : formatBps(value, lang))
  return (
    <tr className="group hover:bg-tint">
      <Td tight={narrow} className={`${sticky} ${narrow ? 'first:pl-3!' : ''}`}>{first}</Td>
      <Td num>
        <Money vnd={row.openOwed.totalVnd} labels={labelsOfParts(row.openOwed)} wrap={narrow} />
      </Td>
      <Td num>
        <Money vnd={row.openHeld.totalVnd} labels={labelsOfParts(row.openHeld)} wrap={narrow} />
      </Td>
      <Td num className="whitespace-nowrap">
        <RateCell rate={row.moneyMatched} />
      </Td>
      <Td num className="whitespace-nowrap">
        <RateCell rate={row.fullyMatched} />
      </Td>
      <Td num className="whitespace-nowrap">
        {bps(row.effectiveFeeBps)}
      </Td>
      <Td num className="whitespace-nowrap">
        {bps(row.settlement.onTimeRateBps)}
      </Td>
      <Td num className="whitespace-nowrap">
        {row.settlement.medianDays === null ? dash : formatDecimal(row.settlement.medianDays, lang)}
      </Td>
      <Td num className="whitespace-nowrap">
        {/* As with an amount, the label tags come before the figure, which keeps the column's right edge. */}
        <span className="inline-flex items-center gap-x-1.5">
          {[...new Set(row.contractFeeLabels)].map((label) => (
            <LabelChip key={label} label={label} />
          ))}{' '}
          {bps(row.contractFeeBps)}
        </span>
      </Td>
      <Td num className="whitespace-nowrap">
        {bps(row.totalDeductionRateBps)}
      </Td>
      {/* The orders over how many of them were due: two short lines in every row, so the rows stay even. */}
      <Td num className="leading-4">
        {row.orders}{' '}
        <span className="block text-xs text-muted">{interpolate(t.channels.measures.columns.dueOf, { n: row.dueOrders })}</span>
      </Td>
    </tr>
  )
}

/** The measures of the merchant for each channel or each provider; the merchant's own row is the one the API calls `total`. */
export function MeasuresTab({ merchantId }: { merchantId: string }) {
  const { t } = useT()
  const { client } = useSession()
  const m = t.channels.measures
  const narrow = useNarrow()
  const [group, setGroup] = useState<Group>('CHANNEL')
  const load = useCallback(() => client.getMeasures(merchantId, group), [client, merchantId, group])
  // Channels or providers: the table on show stays until the other one is there, then cross-fades to it.
  const run = useSwap()
  const { state, retry, stale } = useLoad(load, `measures:${merchantId}:${group}`, { keepPrevious: true })

  const sticky = 'sticky left-0 z-[1] bg-sheet group-hover:bg-tint'
  let body
  if (state.status === 'loading') body = <Loading shape="table" columns={8} rows={3} />
  else if (state.status === 'error') body = <Failed message={m.error} code={state.code} onRetry={retry} />
  else if (state.data.rows.length === 0) body = <EmptyToOrders message={m.empty} merchantId={merchantId} />
  else {
    const c = m.columns
    body = (
      <TableScroll plain shadow label={m.tableLabel[group]}>
        <table className={`${tableClass} ${narrow ? PHONE_PADDING : '[&_td:not(:first-child)]:px-1.5 [&_th:not(:first-child)]:px-1.5'} [&_th]:align-middle [&_th]:text-balance [&_th:not(:first-child)]:min-w-[3.75rem] [&_th]:leading-4`}>
          <thead>
            <tr>
              <Th className={`left-0 z-20 ${'@min-[48rem]/table:w-[15%]'}`}>{m.group[group]}</Th>
              <Th align="right" className="@min-[48rem]/table:w-[11%]">{c.owed}</Th>
              <Th align="right" className="@min-[48rem]/table:w-[8%]">{c.held}</Th>
              <Th align="right" className="min-w-[4.25rem]! @min-[48rem]/table:w-[8%]">{c.money}</Th>
              <Th align="right" className="@min-[48rem]/table:w-[8%]">{c.full}</Th>
              <Th align="right" className="@min-[48rem]/table:w-[8%]">{c.effectiveFee}</Th>
              <Th align="right" className="@min-[48rem]/table:w-[8%]">{c.onTime}</Th>
              <Th align="right" className="min-w-[4.25rem]! @min-[48rem]/table:w-[9%]">{c.medianDays}</Th>
              <Th align="right" className="@min-[48rem]/table:w-[8%]">{c.contractFee}</Th>
              <Th align="right" className="@min-[48rem]/table:w-[9%]">{c.deduction}</Th>
              <Th align="right" className="@min-[48rem]/table:w-[8%]">{c.orders}</Th>
            </tr>
          </thead>
          <tbody>
            {state.data.rows.map((row) => (
              <Row
                key={row.key}
                row={row}
                sticky={sticky}
                narrow={narrow}
                first={
                  narrow ? (
                    // On a phone the name and the two money columns must be seen together, so here, and only here, the
                    // name wraps after an underscore with its tag under it, and a tag goes above its amount.
                    <span className="flex flex-col items-start gap-0.5">
                      <span className="font-semibold">
                        <Code value={row.key} />
                      </span>
                      {row.lowVolume && <Tag title={m.lowVolumeHint}>{m.lowVolume}</Tag>}
                    </span>
                  ) : (
                    // One line: the name, cut with an ellipsis when long (whole in a tooltip), then its low-data tag.
                    <span className="flex max-w-40 min-w-0 items-center gap-2">
                      <OneLine text={row.key} className="font-semibold" />
                      {row.lowVolume && <Tag title={m.lowVolumeHint}>{m.lowVolume}</Tag>}
                    </span>
                  )
                }
              />
            ))}
            <Row row={state.data.total} sticky={sticky} narrow={narrow} first={<span className={`font-semibold ${narrow ? '' : 'whitespace-nowrap'}`}>{m.total}</span>} />
          </tbody>
        </table>
      </TableScroll>
    )
  }

  return (
    <div className="flex flex-col gap-3">
      <div>
        <GroupToggle value={group} onChange={(next) => run(() => setGroup(next))} />
      </div>
      <div aria-busy={stale} className="busy-dim">
        {body}
      </div>
    </div>
  )
}
