import { useCallback, useState } from 'react'
import { Link } from 'react-router-dom'
import type { ApiClient } from '../../api/client'
import type { OrderSummary } from '../../api/types'
import { SectionCard } from '../../components/Card'
import { Money } from '../../components/Money'
import { formatDate } from '../../format'
import { counted, interpolate, useT } from '../../i18n'
import { Failed, Loading } from '../shared/states'
import { useLoad } from '../shared/useLoad'

interface Day {
  date: string
  orders: OrderSummary[]
}

/** The orders grouped by the expected payout date they carry, in the order the API listed them; an order with no date has no day. */
function daysOf(orders: OrderSummary[]): Day[] {
  const days: Day[] = []
  for (const order of orders) {
    if (order.expectedPayoutDate === null) continue
    const last = days.at(-1)
    if (last?.date === order.expectedPayoutDate) last.orders.push(order)
    else days.push({ date: order.expectedPayoutDate, orders: [order] })
  }
  return days
}

/** `dd/MM` of an ISO date, the year being the one of the data's cut-off. */
const dayAndMonth = (iso: string | null, dash: string): string => (iso === null ? dash : formatDate(iso).slice(0, 5))

/** The weekday of an ISO date as an index 0 (Sunday) to 6, read in UTC so the time zone cannot move it. */
const weekdayOf = (iso: string): number => new Date(`${iso}T00:00:00Z`).getUTCDay()

/** Orders still inside their payout window, one button per expected date; the pressed day lists its orders. */
export function PayoutDays({ client, merchantId, cutoffDate }: { client: ApiClient; merchantId: string; cutoffDate: string | undefined }) {
  const { t } = useT()
  const c = t.overview.calendar
  const dash = t.common.emptyValue
  const [chosen, setChosen] = useState<string | null>(null)
  // Every page of the waiting orders, so no day is lost past the first hundred.
  const load = useCallback(async () => {
    const orders: OrderSummary[] = []
    for (let page = 1; ; page += 1) {
      const result = await client.getOrders(merchantId, { differenceType: 'DELAY', sortBy: 'expectedPayoutDate', sortOrder: 'ASC', page, pageSize: 100 })
      orders.push(...result.data)
      if (page >= result.pagination.totalPages) return orders
    }
  }, [client, merchantId])
  const { state, retry } = useLoad(load, `payout-days:${merchantId}`)

  let body
  if (state.status === 'loading') body = <Loading shape="tiles" />
  else if (state.status === 'error') body = <Failed message={c.error} code={state.code} onRetry={retry} />
  else {
    const days = daysOf(state.data)
    const undated = state.data.length - days.reduce((sum, d) => sum + d.orders.length, 0)
    const undatedNote = undated > 0 && <p className="m-0 mt-2 text-[0.8125rem] text-muted">{counted(undated, c.undatedOne, c.undated)}</p>
    if (days.length === 0) body = undated > 0 ? <p className="m-0 py-3 text-muted">{counted(undated, c.undatedOne, c.undated)}</p> : <p className="m-0 py-3 text-muted">{c.empty}</p>
    else {
      // The cut-off day is pressed first when it has an order; otherwise the first day.
      const pressed = days.find((d) => d.date === chosen) ?? days.find((d) => d.date === cutoffDate) ?? days[0]!
      body = (
        <>
          <div role="group" aria-label={c.daysLabel} className="mb-1 flex flex-wrap items-stretch gap-2">
            {days.map((day) => (
              <button
                key={day.date}
                type="button"
                aria-pressed={day.date === pressed.date}
                onClick={() => setChosen(day.date)}
                className={`min-w-24 flex-1 rounded-control border px-2 py-1.5 text-left transition-colors duration-150 ${
                  day.date === pressed.date
                    ? 'border-accent-edge bg-accent-soft text-brand'
                    : 'border-rule-strong bg-sheet text-text hover:bg-tint'
                }`}
              >
                <span className={`block text-xs font-medium leading-4 ${day.date === pressed.date ? '' : 'text-muted'}`}>
                  {c.weekdays[weekdayOf(day.date)]}
                </span>{' '}
                <span className="block text-xl font-semibold leading-[1.625rem]">{day.date.slice(8, 10)}</span>{' '}
                <span className={`block text-xs leading-4 ${day.date === pressed.date ? '' : 'text-muted'}`}>
                  {counted(day.orders.length, c.ordersCountOne, c.ordersCount)}
                </span>
                {day.date === cutoffDate && (
                  <>
                    {' '}
                    <span className="mt-0.5 block text-xs font-semibold leading-4">{c.cutoffDay}</span>
                  </>
                )}
              </button>
            ))}
          </div>
          <ul aria-label={c.listLabel} className="m-0 mt-2 list-none p-0">
            {pressed.orders.map((order) => (
              <li key={order.orderId} className="flex min-h-10 items-center gap-3 border-b border-rule px-1 py-1 last:border-b-0">
                <Link
                  to={`/merchants/${encodeURIComponent(merchantId)}/orders/${encodeURIComponent(order.orderId)}`}
                  className="font-semibold text-text hover:text-accent hover:underline"
                >
                  {order.orderId}
                </Link>
                <span className="min-w-0 flex-1 text-[0.8125rem] leading-4 text-muted">
                  {interpolate(c.rowDates, {
                    expected: dayAndMonth(order.expectedPayoutDate, dash),
                    grace: dayAndMonth(order.graceEnds, dash),
                  })}
                </span>{' '}
                <span className="font-semibold">
                  {order.contractualNetVnd === null ? dash : <Money vnd={order.contractualNetVnd} labels={order.labels} />}
                </span>
              </li>
            ))}
          </ul>
          <p className="m-0 mt-2 text-[0.8125rem] text-muted">{c.hint}</p>
          {undatedNote}
        </>
      )
    }
  }

  return <SectionCard title={c.title}>{body}</SectionCard>
}
