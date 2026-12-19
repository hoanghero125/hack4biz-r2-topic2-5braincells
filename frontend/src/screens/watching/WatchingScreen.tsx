import { useCallback } from 'react'
import { Link, useParams } from 'react-router-dom'
import type { ApiClient } from '../../api/client'
import type { Finding, OrderSummary } from '../../api/types'
import { Code } from '../../components/Code'
import { Money } from '../../components/Money'
import { TableScroll, Td, Th } from '../../components/Table'
import { formatDate } from '../../format'
import { useT } from '../../i18n'
import { useSession } from '../../session'
import { EmptyToOrders, Failed, Loading } from '../shared/states'
import { useLoad } from '../shared/useLoad'

interface Row {
  finding: Finding
  order: OrderSummary | undefined
}

export const watchingKey = (merchantId: string) => `watching:${merchantId}`

/** Every watched finding with the order it belongs to, the nearest expected payout day first. */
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
  const [findings, orders] = await Promise.all([
    everyPage((page) => client.getFindings(merchantId, { state: 'WATCHING', page, pageSize: 100 })),
    everyPage((page) => client.getOrders(merchantId, { differenceType: 'DELAY', sortBy: 'expectedPayoutDate', sortOrder: 'ASC', page, pageSize: 100 })),
  ])
  const byId = new Map(orders.map((o) => [o.orderId, o]))
  const rows = findings.map((finding) => ({ finding, order: finding.orderId === null ? undefined : byId.get(finding.orderId) }))
  // The API does not sort findings, so the expected day of the joined order decides; an order without one goes last.
  return rows.sort((a, b) => {
    const x = a.order?.expectedPayoutDate ?? null
    const y = b.order?.expectedPayoutDate ?? null
    if (x === y) return (a.finding.orderId ?? '').localeCompare(b.finding.orderId ?? '')
    if (x === null) return 1
    if (y === null) return -1
    return x < y ? -1 : 1
  })
}

/** Orders still inside their contract window, by the day the money is expected, with the day to look again. */
export function WatchingScreen() {
  const { t } = useT()
  const { client } = useSession()
  const { merchantId = '' } = useParams()
  const w = t.watching
  const dash = t.common.emptyValue

  const load = useCallback(() => loadWatching(client, merchantId), [client, merchantId])
  const { state, retry } = useLoad(load, watchingKey(merchantId))

  let body
  if (state.status === 'loading') body = <Loading shape="table" columns={5} rows={5} />
  else if (state.status === 'error') body = <Failed message={w.error} code={state.code} onRetry={retry} />
  else if (state.data.length === 0) body = <EmptyToOrders message={w.empty} merchantId={merchantId} />
  else {
    body = (
      <TableScroll plain label={w.tableLabel}>
        <table className="w-full border-collapse text-sm">
          <thead>
            <tr>
              <Th>{w.columns.orderId}</Th>
              <Th className="hidden md:table-cell">{w.columns.channel}</Th>
              <Th className="hidden md:table-cell">{w.columns.provider}</Th>
              <Th align="right">{w.columns.stillDue}</Th>
              <Th>{w.columns.expected}</Th>
              <Th>{w.columns.grace}</Th>
              <Th>{w.columns.recheck}</Th>
            </tr>
          </thead>
          <tbody>
            {state.data.map(({ finding, order }) => {
              const orderId = finding.orderId
              const waiting = finding.waiting
              return (
                <tr key={finding.findingId} className="hover:bg-tint">
                  <Td className="whitespace-nowrap font-semibold">
                    {orderId === null ? (
                      dash
                    ) : (
                      <Link to={`/merchants/${encodeURIComponent(merchantId)}/orders/${encodeURIComponent(orderId)}`} className="font-semibold text-brand underline-offset-2 hover:underline">
                        {orderId}
                      </Link>
                    )}
                  </Td>
                  <Td className="hidden md:table-cell">{order ? <Code value={order.channel} /> : dash}</Td>
                  <Td className="hidden md:table-cell">{order?.provider ? <Code value={order.provider} /> : dash}</Td>
                  <Td num className="whitespace-nowrap font-medium">
                    {waiting ? <Money vnd={waiting.stillDueVnd} labels={finding.labels} /> : dash}
                  </Td>
                  <Td className="tnum whitespace-nowrap">{order && !order.expectedPayoutDate ? w.noDate : formatDate(order?.expectedPayoutDate)}</Td>
                  <Td className="tnum whitespace-nowrap">{order && !order.graceEnds ? w.noDate : formatDate(order?.graceEnds)}</Td>
                  {/* A date reads like the two dates before it; a reason in its place is a quieter note. */}
                  <Td className="tnum">
                    {waiting?.recheckDate ? (
                      <span className="whitespace-nowrap">{formatDate(waiting.recheckDate)}</span>
                    ) : waiting?.noRecheckReason ? (
                      <span className="text-[0.8125rem] text-muted">{t.caseFile.rail.noRecheck[waiting.noRecheckReason]}</span>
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

  return (
    <section className="rounded-card border border-rule bg-sheet px-[1.125rem] py-3.5">
      <p className="mb-3 mt-0 text-sm">{w.note}</p>
      {body}
    </section>
  )
}
