import { Link } from 'react-router-dom'
import type { PeriodRevenue, RevenueBridgeLine } from '../../api/types'
import { Dialog } from '../../components/Dialog'
import { Money } from '../../components/Money'
import { TableScroll, Td, Th, tableClass } from '../../components/Table'
import { formatDate } from '../../format'
import { counted, interpolate, useT } from '../../i18n'
import { partyName } from '../shared/partyName'
import { LINE_STATUS, ordersPath } from './revenueSheet'

/** An amount of the reconciliation: a line or the revenue at its foot, for one channel or for all of them. */
export interface Picked {
  line: RevenueBridgeLine | 'GROSS'
  channel: string | null
}

/** The orders that make up an amount of the reconciliation, and their sum: the same amount. */
export function OrdersBehind({ data, merchantId, picked, open, onClose }: { data: PeriodRevenue; merchantId: string; picked: Picked; open: boolean; onClose: () => void }) {
  const { t } = useT()
  const p = t.period
  const c = p.behind
  const { line, channel } = picked
  const rows = data.orders
    .filter((o) => channel === null || o.channel === channel)
    .map((o) => {
      const share = line === 'GROSS' ? undefined : o.lines.find((l) => l.line === line)
      return { ...o, amountVnd: line === 'GROSS' ? o.grossRevenueVnd : (share?.amountVnd ?? 0), labels: share?.labels ?? [] }
    })
    .filter((o) => o.amountVnd !== 0)
  const status = line === 'GROSS' ? undefined : LINE_STATUS[line]
  const title = interpolate(c.title, {
    line: line === 'GROSS' ? p.bridge.gross : p.bridge.lines[line].label,
    column: channel === null ? p.bridge.total : partyName(t, channel),
  })

  const foot = 'sticky bottom-0 border-t border-rule-strong bg-sheet'

  return (
    <Dialog title={title} open={open} onClose={onClose} large={{ closeLabel: c.close }}>
      <div className="flex min-h-0 flex-1 flex-col gap-3 px-5 pt-3 pb-5 max-sm:px-4">
        <div className="flex flex-wrap items-baseline justify-between gap-x-4 gap-y-1 text-[0.8125rem]">
          <p className="m-0 text-muted">{counted(rows.length, c.summaryOne, c.summary)}</p>
          {status && (
            <Link to={ordersPath(merchantId, channel, status)} className="font-medium text-accent underline-offset-2 hover:underline">
              {c.inOrders}
            </Link>
          )}
        </div>
        <div className="flex min-h-0 flex-col overflow-hidden rounded-card border border-rule">
          <TableScroll plain label={c.tableLabel}>
            <table className={tableClass}>
              <thead>
                <tr>
                  <Th>{c.columns.order}</Th>
                  <Th className="whitespace-nowrap max-sm:hidden">{c.columns.date}</Th>
                  {channel === null && <Th className="max-sm:hidden">{c.columns.channel}</Th>}
                  <Th align="right">{c.columns.amount}</Th>
                </tr>
              </thead>
              <tbody>
                {rows.map((o) => (
                  <tr key={o.orderId} className="hover:bg-tint">
                    <Td className="whitespace-nowrap">
                      <Link to={`/merchants/${encodeURIComponent(merchantId)}/orders/${encodeURIComponent(o.orderId)}`} className="text-brand underline-offset-2 hover:underline">
                        {o.orderId}
                      </Link>
                      {/* On a phone the date and the channel stand under the order, so the amounts stay in view. */}
                      <span className="block text-xs leading-5 text-muted sm:hidden">{[formatDate(o.orderDate), channel === null && partyName(t, o.channel)].filter(Boolean).join(' · ')}</span>
                    </Td>
                    <Td className="tnum whitespace-nowrap max-sm:hidden">{formatDate(o.orderDate)}</Td>
                    {channel === null && <Td className="max-sm:hidden">{partyName(t, o.channel)}</Td>}
                    <Td num>
                      <Money vnd={o.amountVnd} labels={o.labels} />
                    </Td>
                  </tr>
                ))}
              </tbody>
              <tfoot>
                <tr>
                  <th scope="row" className={`${foot} h-11 pr-3 pl-4 text-left font-semibold`}>
                    {c.total}
                  </th>
                  <td className={`${foot} max-sm:hidden`} />
                  {channel === null && <td className={`${foot} max-sm:hidden`} />}
                  <td className={`tnum ${foot} h-11 whitespace-nowrap px-3 text-right font-semibold last:pr-4`}>
                    <Money vnd={rows.reduce((sum, o) => sum + o.amountVnd, 0)} />
                  </td>
                </tr>
              </tfoot>
            </table>
          </TableScroll>
        </div>
      </div>
    </Dialog>
  )
}
