import { useCallback, useMemo, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import type { ApiClient } from '../../api/client'
import type { Finding, Label, OrderSummary } from '../../api/types'
import { Badge } from '../../components/Badge'
import { SummaryCard } from '../../components/Card'
import { Money } from '../../components/Money'
import { Bar } from '../../components/Skeleton'
import { TableScroll, Td, Th, tableClass } from '../../components/Table'
import { OneLine } from '../../components/Tooltip'
import { formatDate } from '../../format'
import { counted, useT } from '../../i18n'
import { useSession } from '../../session'
import { EmptyToOrders, Failed, Loading } from '../shared/states'
import { useLoad } from '../shared/useLoad'

type Status = 'OVERDUE' | 'IN_TERM'

/** One receivable: an order inside its payment term (with its watched finding), or a shortfall past it. */
export interface Row {
  key: string
  orderId: string | null
  status: Status
  order: OrderSummary | undefined
  /** The amount still to receive: what the watched finding still waits for, or the size of the shortfall. */
  amountVnd: number | null
  labels: Label[]
  finding: Finding | undefined
}

type SortKey = 'status' | 'amount' | 'expected' | 'grace'
type Direction = 'asc' | 'desc'

/** The channel and provider column, as on Orders: the width the figures leave, at least 8 rem; below `md` it gives way. */
const CHANNEL_COLUMN = 'hidden w-full min-w-32 max-w-0 md:table-cell @min-[48rem]/table:w-[22%]'

export const watchingKey = (merchantId: string) => `watching:${merchantId}`

/** Every receivable of the merchant: the orders inside their payment term, then the shortfalls past it. */
export async function loadWatching(client: ApiClient, merchantId: string): Promise<Row[]> {
  // Every page of each list, so no row is lost past the first hundred.
  const everyPage = async <T,>(page: (n: number) => Promise<{ data: T[]; pagination: { totalPages: number } }>): Promise<T[]> => {
    const all: T[] = []
    for (let n = 1; ; n += 1) {
      const result = await page(n)
      all.push(...result.data)
      if (n >= result.pagination.totalPages) return all
    }
  }
  const [findings, waiting, short] = await Promise.all([
    everyPage((page) => client.getFindings(merchantId, { state: 'WATCHING', page, pageSize: 100 })),
    everyPage((page) => client.getOrders(merchantId, { differenceType: 'DELAY', sortBy: 'expectedPayoutDate', sortOrder: 'ASC', page, pageSize: 100 })),
    everyPage((page) => client.getOrders(merchantId, { differenceType: 'LOSS', sortBy: 'expectedPayoutDate', sortOrder: 'ASC', page, pageSize: 100 })),
  ])
  const byId = new Map(waiting.map((o) => [o.orderId, o]))
  const inTerm: Row[] = findings.map((finding) => {
    const order = finding.orderId === null ? undefined : byId.get(finding.orderId)
    return {
      key: finding.findingId,
      orderId: finding.orderId,
      status: 'IN_TERM',
      order,
      amountVnd: finding.waiting?.stillDueVnd ?? null,
      labels: finding.labels,
      finding,
    }
  })
  const overdue: Row[] = short.map((order) => ({
    key: `order:${order.orderId}`,
    orderId: order.orderId,
    status: 'OVERDUE',
    order,
    amountVnd: order.exposureVnd === null ? null : Math.abs(order.exposureVnd),
    labels: order.labels,
    finding: undefined,
  }))
  return [...overdue, ...inTerm]
}

/** A date compared as text (ISO), an absent one after every date whichever way the column is sorted. */
function compareNullable<T extends string | number>(x: T | null, y: T | null, sign: number): number {
  if (x === y) return 0
  if (x === null) return 1
  if (y === null) return -1
  return (x < y ? -1 : 1) * sign
}

/** Rows in the chosen order; ties fall back to the expected day, then the order id, so the order never jumps. */
export function sortRows(rows: Row[], key: SortKey, direction: Direction): Row[] {
  const sign = direction === 'asc' ? 1 : -1
  const rank = (r: Row) => (r.status === 'OVERDUE' ? 0 : 1)
  return [...rows].sort((a, b) => {
    const first =
      key === 'status'
        ? (rank(a) - rank(b)) * sign
        : key === 'amount'
          ? compareNullable(a.amountVnd, b.amountVnd, sign)
          : key === 'expected'
            ? compareNullable(a.order?.expectedPayoutDate ?? null, b.order?.expectedPayoutDate ?? null, sign)
            : compareNullable(a.order?.graceEnds ?? null, b.order?.graceEnds ?? null, sign)
    if (first !== 0) return first
    const day = compareNullable(a.order?.expectedPayoutDate ?? null, b.order?.expectedPayoutDate ?? null, 1)
    return day !== 0 ? day : (a.orderId ?? '').localeCompare(b.orderId ?? '')
  })
}

/** The receivables of the business: totals inside and past the payment term on top, then one row each, sortable. */
export function WatchingScreen() {
  const { t } = useT()
  const { client } = useSession()
  const { merchantId = '' } = useParams()
  const w = t.watching
  const dash = t.common.emptyValue
  const [sort, setSort] = useState<{ key: SortKey; direction: Direction }>({ key: 'status', direction: 'asc' })

  const load = useCallback(() => loadWatching(client, merchantId), [client, merchantId])
  const { state, retry } = useLoad(load, watchingKey(merchantId))
  const rows = useMemo(() => (state.status === 'ready' ? sortRows(state.data, sort.key, sort.direction) : []), [state, sort])

  // A first press sorts the amount largest first and the rest ascending; a second press turns it round.
  const sortBy = (key: SortKey) =>
    setSort((s) => (s.key === key ? { key, direction: s.direction === 'asc' ? 'desc' : 'asc' } : { key, direction: key === 'amount' ? 'desc' : 'asc' }))
  const sortState = (key: SortKey) => (sort.key === key ? sort.direction : null)

  const titles = [w.summary.total, w.summary.inTerm, w.summary.overdue]
  // While the rows load, the three totals keep their place with bars of the same size, so nothing below them moves.
  let summary = (
    <div className="grid gap-3 sm:grid-cols-3">
      {titles.map((title) => (
        <SummaryCard key={title} title={title} value={<Bar className="h-7 w-32" />} sub={<Bar className="my-[3px] h-3 w-12" />} />
      ))}
    </div>
  )
  let body
  if (state.status === 'loading') body = <Loading shape="table" columns={6} rows={6} />
  else if (state.status === 'error') {
    summary = <></>
    body = <Failed message={w.error} code={state.code} onRetry={retry} />
  } else {
    const all = state.data
    const total = (list: Row[]) => (
      <Money vnd={list.reduce((sum, r) => sum + (r.amountVnd ?? 0), 0)} labels={list.flatMap((r) => (r.amountVnd === null ? [] : r.labels))} />
    )
    const inTerm = all.filter((r) => r.status === 'IN_TERM')
    const overdue = all.filter((r) => r.status === 'OVERDUE')
    summary = (
      <div className="grid gap-3 sm:grid-cols-3">
        <SummaryCard title={w.summary.total} value={total(all)} sub={counted(all.length, w.summary.countOne, w.summary.count)} />
        <SummaryCard title={w.summary.inTerm} value={total(inTerm)} sub={counted(inTerm.length, w.summary.countOne, w.summary.count)} />
        <SummaryCard title={w.summary.overdue} value={total(overdue)} sub={counted(overdue.length, w.summary.countOne, w.summary.count)} />
      </div>
    )
    if (all.length === 0) body = <EmptyToOrders message={w.empty} merchantId={merchantId} />
    else {
      body = (
        <TableScroll plain label={w.tableLabel}>
          <table className={tableClass}>
            <thead>
              <tr>
                <Th className="whitespace-nowrap @min-[48rem]/table:w-[11%]">{w.columns.orderId}</Th>
                <Th className="whitespace-nowrap @min-[48rem]/table:w-[12%]" sort={sortState('status')} onSort={() => sortBy('status')}>
                  {w.columns.status}
                </Th>
                <Th className={CHANNEL_COLUMN}>{t.orders.table.columns.channelProvider}</Th>
                <Th align="right" className="whitespace-nowrap @min-[48rem]/table:w-[14%]" sort={sortState('amount')} onSort={() => sortBy('amount')}>
                  {w.columns.stillDue}
                </Th>
                <Th className="whitespace-nowrap @min-[48rem]/table:w-[13%]" sort={sortState('expected')} onSort={() => sortBy('expected')}>
                  {w.columns.expected}
                </Th>
                <Th className="whitespace-nowrap @min-[48rem]/table:w-[13%]" sort={sortState('grace')} onSort={() => sortBy('grace')}>
                  {w.columns.grace}
                </Th>
                <Th className="whitespace-nowrap @min-[48rem]/table:w-[15%]">{w.columns.recheck}</Th>
              </tr>
            </thead>
            <tbody>
              {rows.map(({ key, orderId, status, order, amountVnd, labels, finding }) => {
                const waiting = finding?.waiting
                const noRecheck = waiting?.noRecheckReason ? t.caseFile.rail.noRecheck[waiting.noRecheckReason] : null
                return (
                  <tr key={key} className="hover:bg-tint">
                    <Td className="whitespace-nowrap">
                      {orderId === null ? (
                        dash
                      ) : (
                        <Link to={`/merchants/${encodeURIComponent(merchantId)}/orders/${encodeURIComponent(orderId)}`} className="font-semibold text-brand underline-offset-2 hover:underline">
                          {orderId}
                        </Link>
                      )}
                    </Td>
                    <Td className="whitespace-nowrap">
                      {status === 'OVERDUE' ? (
                        <Badge tone="action" dot>
                          {w.status.overdue}
                        </Badge>
                      ) : (
                        <Badge tone="neutral">{w.status.inTerm}</Badge>
                      )}
                    </Td>
                    {/* As on Orders: one line, the channel then the provider in a quieter tone, the whole pair in a tooltip when cut. */}
                    <Td className={CHANNEL_COLUMN}>
                      {order ? (
                        <OneLine text={order.provider ? `${order.channel} · ${order.provider}` : order.channel}>
                          {order.channel}
                          {order.provider && <span className="text-muted"> · {order.provider}</span>}
                        </OneLine>
                      ) : (
                        dash
                      )}
                    </Td>
                    <Td num className="font-medium">
                      {amountVnd === null ? dash : <Money vnd={amountVnd} labels={labels} />}
                    </Td>
                    <Td className="tnum whitespace-nowrap">{order && !order.expectedPayoutDate ? w.noDate : formatDate(order?.expectedPayoutDate)}</Td>
                    <Td className="tnum whitespace-nowrap">{order && !order.graceEnds ? w.noDate : formatDate(order?.graceEnds)}</Td>
                    {/* Only a receivable inside its term has a day to look again; the reason for a missing one is its tooltip. */}
                    <Td className="tnum">
                      {waiting?.recheckDate ? (
                        <span className="whitespace-nowrap">{formatDate(waiting.recheckDate)}</span>
                      ) : noRecheck ? (
                        <span title={noRecheck} className="cursor-help whitespace-nowrap text-muted underline decoration-dotted underline-offset-4">
                          {w.noDate}
                          <span className="sr-only">: {noRecheck}</span>
                        </span>
                      ) : (
                        dash
                      )}
                    </Td>
                  </tr>
                )
              })}
            </tbody>
          </table>
        </TableScroll>
      )
    }
  }

  return (
    <div className="flex flex-col gap-4">
      {summary}
      <section className="rounded-card border border-rule bg-sheet px-[1.125rem] py-3.5">
        <p className="mb-3 mt-0 text-sm">{w.note}</p>
        {body}
      </section>
    </div>
  )
}
