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

/** Orders still inside their payout window, one compact button per expected date; the pressed day lists its orders, one line each. */
export function PayoutDays({
  client,
  merchantId,
  cutoffDate,
  plain = false,
}: {
  client: ApiClient
  merchantId: string
  cutoffDate: string | undefined
  /** Inside a frame shared with another block: no frame of its own. */
  plain?: boolean
}) {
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
          {/* One row of equal day tiles that scrolls sideways when there are more days than room; it never wraps. */}
          <div role="group" aria-label={c.daysLabel} className="-mx-1 grid auto-cols-[minmax(3.25rem,1fr)] grid-flow-col gap-1.5 overflow-x-auto px-1 pb-1.5 pt-0.5 [scrollbar-width:thin]">
            {days.map((day) => {
              const on = day.date === pressed.date
              const cutoff = day.date === cutoffDate
              return (
                <button
                  key={day.date}
                  type="button"
                  aria-pressed={on}
                  onClick={() => setChosen(day.date)}
                  className={`relative flex min-w-0 flex-col items-center rounded-control border px-1 py-1 text-center transition-colors duration-150 ${
                    on ? 'border-accent bg-accent-soft text-brand' : 'border-rule bg-sheet text-text hover:border-rule-strong hover:bg-tint'
                  }`}
                >
                  {cutoff && <span aria-hidden="true" className="absolute right-1 top-1 size-1.5 rounded-full bg-amber" />}
                  <span className="flex items-baseline gap-1 leading-5">
                    <span className={`text-[0.6875rem] font-medium ${on ? '' : 'text-muted'}`}>{c.weekdays[weekdayOf(day.date)]}</span>{' '}
                    <span className="tnum font-display text-base font-semibold">{day.date.slice(8, 10)}</span>
                  </span>{' '}
                  <span className={`whitespace-nowrap text-[0.6875rem] leading-4 ${on ? 'font-medium' : 'text-muted'}`}>
                    {counted(day.orders.length, c.ordersCountOne, c.ordersCount)}
                  </span>
                  {cutoff && <span className="sr-only"> {c.cutoffDay}</span>}
                </button>
              )
            })}
          </div>
          {/* The pressed day's orders, one line each, two on a phone (the dates under the code and amount); past three
              orders the list scrolls inside its own box. */}
          <ul aria-label={c.listLabel} className="m-0 mt-2 max-h-[7.25rem] max-sm:max-h-[9.25rem] list-none overflow-y-auto border-t border-rule p-0 [scrollbar-width:thin]">
            {pressed.orders.map((order) => (
              <li key={order.orderId} className="grid grid-cols-[auto_minmax(0,1fr)_auto] items-baseline gap-x-3 border-b border-rule px-1 py-1.5 last:border-b-0">
                <Link
                  to={`/merchants/${encodeURIComponent(merchantId)}/orders/${encodeURIComponent(order.orderId)}`}
                  className="w-fit font-semibold text-text hover:text-accent hover:underline"
                >
                  {order.orderId}
                </Link>{' '}
                <span className="text-xs leading-4 text-muted max-sm:order-last max-sm:col-span-3">
                  {interpolate(c.rowDates, {
                    expected: dayAndMonth(order.expectedPayoutDate, dash),
                    grace: dayAndMonth(order.graceEnds, dash),
                  })}
                </span>{' '}
                <span className="whitespace-nowrap text-right font-semibold max-sm:col-start-3">
                  {order.contractualNetVnd === null ? dash : <Money vnd={order.contractualNetVnd} labels={order.labels} />}
                </span>
              </li>
            ))}
          </ul>
          {undatedNote}
        </>
      )
    }
  }

  // The amber dot on a tile is explained once, beside the title, so it costs no line of its own.
  const cutoffShown = state.status === 'ready' && cutoffDate !== undefined && state.data.some((o) => o.expectedPayoutDate === cutoffDate)
  const meta = cutoffShown ? (
    <span aria-hidden="true" className="flex items-center gap-1.5 text-xs leading-4">
      <span className="size-1.5 rounded-full bg-amber" />
      {c.cutoffDay.charAt(0).toUpperCase() + c.cutoffDay.slice(1)} · {dayAndMonth(cutoffDate ?? null, dash)}
    </span>
  ) : undefined

  return (
    <SectionCard title={c.title} meta={meta} plain={plain}>
      {body}
    </SectionCard>
  )
}
