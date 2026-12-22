import { useCallback, useState, type ReactNode } from 'react'
import { Link } from 'react-router-dom'
import type { MeasureGroupBy, MeasureRow, Rate } from '../../api/types'
import { Tag } from '../../components/Badge'
import { Code } from '../../components/Code'
import { LabelChip, Money, labelsOfParts } from '../../components/Money'
import { NativeSelect } from '../../components/Select'
import { TableScroll, Td, Th, tableClass } from '../../components/Table'
import { OneLine } from '../../components/Tooltip'
import { interpolate, useT } from '../../i18n'
import { useNarrow } from '../../focus'
import { useSession } from '../../session'
import { EmptyToOrders, Failed, Loading } from '../shared/states'
import { useLoad } from '../shared/useLoad'
import { useSwap } from '../../motion'
import { formatBps, formatDecimal } from '../shared/formatRate'
import { ordersPath, type OrdersStatus } from '../shared/ordersPath'
import { partyName } from '../shared/partyName'

type Group = NonNullable<MeasureGroupBy>
/** On a phone the figure columns pad a little less, so the name and both money columns are seen together. */
const PHONE_PADDING = '[&_td:not(:first-child)]:px-1 [&_th:not(:first-child)]:px-1 [&_th:first-child]:pl-3!'
const GROUPS: Group[] = ['CHANNEL', 'PROVIDER']
/** The provider rows that gather orders with no provider or several: the Orders list has no filter for them. */
const NOT_A_PROVIDER = new Set(['NO_PAYMENT', 'SEVERAL_PROVIDERS'])
/** The kinds of difference that are exceptions, in the order of urgency the Orders list uses. */
const EXCEPTION_KINDS = ['LOSS', 'EXCESS', 'BOOKKEEPING'] as const
/** The heading line of the two lower tables, one height with or without a control, so their headers line up. */
const HEADING = 'mb-1.5 flex min-h-8 flex-wrap items-center justify-between gap-x-3 gap-y-1'
type ExceptionKind = (typeof EXCEPTION_KINDS)[number]
const linkClass = 'text-brand underline-offset-2 hover:underline'

/** The orders a figure of a row is counted on: the unresolved exceptions of one kind, or the due orders for a match rate. */
const behind = (kind: OrdersStatus) => ({ status: kind, exceptions: kind !== 'DUE' })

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
          className={`inline-flex items-center px-3 text-[0.8125rem] first:rounded-l-[7px] last:rounded-r-[7px] transition-colors duration-150 ${value === group ? 'bg-brand font-semibold text-on-brand' : 'bg-sheet font-medium text-muted hover:bg-tint'}`}
        >
          <span className="cap-centre">{t.channels.measures.group[group]}</span>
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

function Row({
  row,
  first,
  sticky,
  narrow,
  ordersOf,
  name,
}: {
  row: MeasureRow
  first: ReactNode
  sticky: string
  narrow: boolean
  /** The Orders list behind a figure of this row; null when the list cannot show the row's orders. */
  ordersOf: ((kind: OrdersStatus) => string) | null
  name: string
}) {
  const { t, lang } = useT()
  const c = t.channels.measures.columns
  const dash = t.common.emptyValue
  const bps = (value: number | null) => (value === null ? dash : formatBps(value, lang))
  // An amount owed or held leads to the orders it is made of, a match rate to the due orders it is counted over; a zero has nothing behind it.
  const open = (count: number, shown: ReactNode, kind: OrdersStatus, figure: string) =>
    ordersOf && count !== 0 ? (
      // The figure is the link's name; what it opens is said after it for a screen reader.
      <Link to={ordersOf(kind)} className={linkClass}>
        {shown}
        <span className="sr-only">{` ${interpolate(t.channels.measures.seeOrders, { figure, row: name })}`}</span>
      </Link>
    ) : (
      shown
    )
  return (
    <tr className="group hover:bg-tint">
      <Td tight={narrow} className={`${sticky} ${narrow ? 'first:pl-3!' : ''}`}>{first}</Td>
      <Td num>
        {open(row.openOwed.totalVnd, <Money vnd={row.openOwed.totalVnd} labels={labelsOfParts(row.openOwed)} />, 'LOSS', c.owed)}
      </Td>
      <Td num>
        {open(row.openHeld.totalVnd, <Money vnd={row.openHeld.totalVnd} labels={labelsOfParts(row.openHeld)} />, 'EXCESS', c.held)}
      </Td>
      <Td num className="whitespace-nowrap">
        {open(row.moneyMatched.denominator, <RateCell rate={row.moneyMatched} />, 'DUE', c.money)}
      </Td>
      <Td num className="whitespace-nowrap">
        {open(row.fullyMatched.denominator, <RateCell rate={row.fullyMatched} />, 'DUE', c.full)}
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
        <table className={`${tableClass} ${narrow ? PHONE_PADDING : '[&_td:not(:first-child)]:px-1 [&_th:not(:first-child)]:px-1'} [&_th]:align-middle [&_th]:text-balance [&_th:not(:first-child)]:min-w-[3.5rem] [&_th]:leading-4 @max-[64rem]/table:[&_[data-tone=label]]:max-w-[6.5rem] @max-[64rem]/table:[&_[data-tone=label]]:whitespace-normal`}>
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
            {state.data.rows.map((row) => {
              const filter = group === 'PROVIDER' && NOT_A_PROVIDER.has(row.key) ? null : { group, key: row.key }
              const toOrders = filter && ordersPath(merchantId, filter)
              return (
              <Row
                key={row.key}
                row={row}
                sticky={sticky}
                narrow={narrow}
                name={partyName(t, row.key)}
                ordersOf={filter && ((kind) => ordersPath(merchantId, { ...filter, ...behind(kind) }))}
                first={
                  narrow ? (
                    // On a phone the name and the two money columns must be seen together, so here, and only here, the
                    // name wraps after an underscore with its tag under it, and a tag goes above its amount.
                    <span className="flex flex-col items-start gap-0.5">
                      <span className="font-semibold">
                        {toOrders ? (
                          <Link to={toOrders} className={linkClass}>
                            <Code value={partyName(t, row.key)} />
                          </Link>
                        ) : (
                          <Code value={partyName(t, row.key)} />
                        )}
                      </span>
                      {row.lowVolume && <Tag title={m.lowVolumeHint}>{m.lowVolume}</Tag>}
                    </span>
                  ) : (
                    // One line: the name, cut with an ellipsis when long (whole in a tooltip), then its low-data tag.
                    <span className="flex max-w-40 min-w-0 items-center gap-2">
                      {toOrders ? (
                        <Link to={toOrders} className={`${linkClass} min-w-0`}>
                          <OneLine text={partyName(t, row.key)} className="font-semibold" />
                        </Link>
                      ) : (
                        <OneLine text={partyName(t, row.key)} className="font-semibold" />
                      )}
                      {row.lowVolume && <Tag title={m.lowVolumeHint}>{m.lowVolume}</Tag>}
                    </span>
                  )
                }
              />
              )
            })}
            <Row
              row={state.data.total}
              sticky={sticky}
              narrow={narrow}
              name={m.total}
              ordersOf={(kind) => ordersPath(merchantId, behind(kind))}
              first={<span className={`font-semibold ${narrow ? '' : '@min-[64rem]/table:whitespace-nowrap'}`}>{m.total}</span>} />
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
      {state.status === 'ready' && state.data.rows.length > 0 && <Ageing key={group} rows={state.data.rows} total={state.data.total} group={group} merchantId={merchantId} />}
    </div>
  )
}

/**
 * The open differences of the whole business, or of the channel or provider picked, by age, owed and held apart, with
 * the oldest of each; beside them the
 * unresolved exceptions of each channel or provider by kind, each count leading to its orders. Money still inside its
 * payment term is in neither.
 */
function Ageing({ rows, total, group, merchantId }: { rows: MeasureRow[]; total: MeasureRow; group: Group; merchantId: string }) {
  const { t } = useT()
  const m = t.channels.measures
  const a = m.ageing
  const dash = t.common.emptyValue
  const [picked, setPicked] = useState('')
  const aged = rows.find((row) => row.key === picked) ?? total
  const agedName = aged === total ? m.total : partyName(t, aged.key)
  // On a phone both tables show every column: the figures pad less, and a long kind breaks into two lines.
  const narrow = useNarrow()
  const table = `${tableClass} ${narrow ? '[&_td]:px-1! [&_th]:px-1! [&_td:first-child]:pl-2! [&_th:first-child]:pl-2! [&_td:last-child]:pr-2! [&_th:last-child]:pr-2!' : ''}`
  const days = (n: number | null) => (n === null ? dash : interpolate(a.days, { n }))
  const countOf = (row: MeasureRow, kind: ExceptionKind) => row.unresolved.find((u) => u.differenceType === kind)?.count ?? 0
  /** One line of the exceptions table; `filter` is null when the Orders list cannot show the row's orders. */
  const counts = (row: MeasureRow, name: string, filter: { group?: Group; key?: string } | null) => {
    const strong = row === total ? 'font-semibold' : ''
    return (
      <tr key={row.key} className={row === total ? '' : 'hover:bg-tint'}>
        <Td className={`h-10! ${strong}`}>{name}</Td>
        {EXCEPTION_KINDS.map((kind) => {
          const count = countOf(row, kind)
          return (
            <Td key={kind} num className={`h-10! ${count === 0 ? 'text-muted' : strong}`}>
              {filter && count > 0 ? (
                <Link to={ordersPath(merchantId, { ...filter, ...behind(kind) })} className={linkClass}>
                  {count}
                  <span className="sr-only">{` ${interpolate(m.seeOrders, { figure: t.common.kinds[kind], row: name })}`}</span>
                </Link>
              ) : (
                count
              )}
            </Td>
          )
        })}
      </tr>
    )
  }
  return (
    <div className="grid gap-4 @min-[56rem]:grid-cols-2">
      <div className="min-w-0">
        <div className={HEADING}>
          <h3 className="m-0 text-[0.8125rem] font-semibold">{a.title}</h3>
          <NativeSelect aria-label={m.group[group]} value={picked} onChange={(e) => setPicked(e.target.value)}>
            <option value="">{m.total}</option>
            {rows.map((row) => (
              <option key={row.key} value={row.key}>
                {partyName(t, row.key)}
              </option>
            ))}
          </NativeSelect>
        </div>
        <TableScroll plain label={interpolate(a.tableLabel, { row: agedName })}>
          <table className={table}>
            <thead>
              <tr>
                <Th>{a.bucket}</Th>
                <Th align="right">{a.owed}</Th>
                <Th align="right">{a.held}</Th>
              </tr>
            </thead>
            <tbody>
              {aged.ageing.map((bucket) => (
                <tr key={bucket.fromDays} className="hover:bg-tint">
                  <Td className={`h-10! ${narrow ? '' : 'whitespace-nowrap'}`}>
                    {bucket.toDays === null ? interpolate(a.over, { from: bucket.fromDays }) : interpolate(a.range, { from: bucket.fromDays, to: bucket.toDays })}
                  </Td>
                  <Td num className={`h-10! ${bucket.owedVnd === 0 ? 'text-muted' : ''}`}>
                    <Money vnd={bucket.owedVnd} />
                  </Td>
                  <Td num className={`h-10! ${bucket.heldVnd === 0 ? 'text-muted' : ''}`}>
                    <Money vnd={bucket.heldVnd} />
                  </Td>
                </tr>
              ))}
            </tbody>
            <tfoot>
              <tr>
                <Td className="h-10! font-semibold">{a.total}</Td>
                <Td num className="h-10! font-semibold">
                  <Money vnd={aged.openOwed.totalVnd} labels={labelsOfParts(aged.openOwed)} />
                </Td>
                <Td num className="h-10! font-semibold">
                  <Money vnd={aged.openHeld.totalVnd} labels={labelsOfParts(aged.openHeld)} />
                </Td>
              </tr>
            </tfoot>
          </table>
        </TableScroll>
        <p className="m-0 mt-1.5 text-xs text-muted">{interpolate(a.oldest, { owed: days(aged.oldestOwedDays), held: days(aged.oldestHeldDays) })}</p>
      </div>
      <div className="min-w-0">
        <div className={HEADING}>
          <h3 className="m-0 text-[0.8125rem] font-semibold">{a.unresolvedTitle}</h3>
        </div>
        {EXCEPTION_KINDS.every((kind) => countOf(total, kind) === 0) ? (
          <p className="m-0 text-[0.8125rem] text-muted">{a.unresolvedNone}</p>
        ) : (
          <TableScroll plain label={a.unresolvedLabel[group]}>
            <table className={table}>
              <thead>
                <tr>
                  <Th>{m.group[group]}</Th>
                  {EXCEPTION_KINDS.map((kind) => (
                    <Th key={kind} align="right">{t.common.kinds[kind]}</Th>
                  ))}
                </tr>
              </thead>
              <tbody>{rows.map((row) => counts(row, partyName(t, row.key), group === 'PROVIDER' && NOT_A_PROVIDER.has(row.key) ? null : { group, key: row.key }))}</tbody>
              <tfoot>{counts(total, m.total, {})}</tfoot>
            </table>
          </TableScroll>
        )}
      </div>
    </div>
  )
}
