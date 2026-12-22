import type { DifferenceType, PeriodRevenue, RevenueBridge, RevenueBridgeLine } from '../../api/types'
import { formatDate } from '../../format'
import { interpolate, type Dictionary } from '../../i18n'
import { pick } from '../../i18n/lookup'
import { partyName } from '../shared/partyName'

/** The lines of the reconciliation in the order they are read, under the heading of their group. */
export const GROUPS: { key: 'start' | 'addBack' | 'outside' | 'adjust'; lines: RevenueBridgeLine[] }[] = [
  { key: 'start', lines: ['SALES_RECEIVED'] },
  { key: 'addBack', lines: ['PAYMENT_FEE', 'COMMISSION', 'CONTRACT_DEDUCTION', 'SELLER_SHIPPING', 'LATE_DELIVERY_PENALTY'] },
  { key: 'outside', lines: ['PLATFORM_SUBSIDY', 'BUYER_SHIPPING'] },
  { key: 'adjust', lines: ['RETURNS_AND_CANCELLATIONS', 'ON_THE_WAY', 'OPEN_OWED', 'OPEN_HELD', 'CASH_DAY_CONVENTION', 'NOT_ASSESSED'] },
]

/** Lines that only some businesses have: shown when a column holds an amount, left out when every column is zero. */
const WHEN_PRESENT = new Set<RevenueBridgeLine>(['LATE_DELIVERY_PENALTY', 'CASH_DAY_CONVENTION', 'NOT_ASSESSED'])

/** The lines made of whole orders of one status, which the Orders list can show; the other lines are parts of orders. */
export const LINE_STATUS: Partial<Record<RevenueBridgeLine, DifferenceType>> = {
  ON_THE_WAY: 'DELAY',
  OPEN_OWED: 'LOSS',
  OPEN_HELD: 'EXCESS',
}

/** The Orders list of a channel (or of every channel), with a status when one is given. */
export function ordersPath(merchantId: string, channel: string | null, status?: DifferenceType): string {
  const params = new URLSearchParams()
  if (channel !== null) params.set('channel', channel)
  if (status) params.set('status', status)
  const query = params.toString()
  return `/merchants/${encodeURIComponent(merchantId)}/orders${query ? `?${query}` : ''}`
}

export const amountOf = (bridge: RevenueBridge, line: RevenueBridgeLine) => bridge.lines.find((l) => l.line === line)

export function lineShown(data: PeriodRevenue, line: RevenueBridgeLine): boolean {
  return !WHEN_PRESENT.has(line) || [...data.channels, data.total].some((c) => (amountOf(c, line)?.amountVnd ?? 0) !== 0)
}

type Cell = string | number

/**
 * What the screen shows, as the rows of a spreadsheet: the reconciliation with one column per channel, the same lines
 * order by order, then the bank credits that are not sales. Amounts are whole VND as numbers. An amount that rests on something other than the
 * contract keeps its label, in the last column.
 */
export function revenueRows(t: Dictionary, data: PeriodRevenue): Cell[][] {
  const p = t.period
  const columns = [...data.channels.map((c) => ({ bridge: c, name: partyName(t, c.key) })), { bridge: data.total, name: p.bridge.total }]
  const rows: Cell[][] = [[p.title, data.merchantId]]
  if (data.periodFrom !== null) rows.push([interpolate(p.context, { from: formatDate(data.periodFrom), to: formatDate(data.periodTo) })])
  rows.push([p.reviewNote], [], [p.bridge.item, ...columns.map((c) => c.name), p.sheet.notes], [p.sheet.orders, ...columns.map((c) => c.bridge.orders)])
  for (const line of GROUPS.flatMap((g) => g.lines).filter((l) => lineShown(data, l))) {
    const notes = columns.flatMap(({ bridge, name }) => {
      const labels = amountOf(bridge, line)?.labels ?? []
      return labels.length === 0 ? [] : [`${name}: ${labels.map((l) => pick(t.orders.labels, l, t.orders.unknownLabel).label).join(', ')}`]
    })
    rows.push([p.bridge.lines[line].label, ...columns.map((c) => amountOf(c.bridge, line)?.amountVnd ?? 0), notes.join('; ')])
  }
  rows.push([p.bridge.gross, ...columns.map((c) => c.bridge.grossRevenueVnd)])

  if (data.orders.length > 0) {
    // One row per order under the table, so that every line can be traced and added up again.
    const lines = GROUPS.flatMap((g) => g.lines).filter((l) => lineShown(data, l))
    rows.push([], [p.sheet.byOrder], [p.behind.columns.order, p.behind.columns.date, p.behind.columns.channel, p.sheet.sale, ...lines.map((l) => p.bridge.lines[l].label), p.bridge.gross, p.sheet.notes])
    for (const o of data.orders) {
      const labels = [...new Set(o.lines.flatMap((l) => l.labels))].map((l) => pick(t.orders.labels, l, t.orders.unknownLabel).label)
      rows.push([
        o.orderId,
        formatDate(o.orderDate),
        partyName(t, o.channel),
        o.standing ? p.sheet.standing : p.sheet.notStanding,
        ...lines.map((l) => o.lines.find((x) => x.line === l)?.amountVnd ?? 0),
        o.grossRevenueVnd,
        labels.join(', '),
      ])
    }
  }

  const c = p.credits
  const bank = data.bankCredits
  rows.push(
    [],
    [c.summaryLabel],
    [c.total, bank.totalCreditsVnd],
    [c.nonSales, -bank.nonSalesCreditsVnd],
    [c.sales, bank.salesCreditsVnd],
    ...bank.reconciling.filter((step) => step.amountVnd !== 0).map((step) => [c.reconciling[step.line], step.amountVnd]),
    [c.received, bank.salesReceivedVnd],
  )
  if (bank.items.length > 0) {
    rows.push([], [c.title], [c.columns.line, c.columns.date, c.columns.kind, c.columns.status, c.columns.amount])
    for (const item of bank.items) {
      rows.push([item.statementLineId, formatDate(item.bookingDate), c.kinds[item.kind], item.needsVerification ? c.toCheck : c.classified, item.amountVnd])
    }
  }
  return rows
}

/**
 * The rows as a link to a file Excel opens in columns whatever the computer's list separator is: UTF-16 text with tabs,
 * which Excel calls Unicode text. A comma file would open in one column where the separator is a semicolon, as on a
 * computer set to Vietnamese.
 */
export function sheetHref(rows: Cell[][]): string {
  const text = `\uFEFF${rows.map((row) => row.map((cell) => String(cell).replace(/[\t\r\n]+/g, ' ')).join('\t')).join('\r\n')}\r\n`
  let bytes = ''
  for (let i = 0; i < text.length; i++) {
    const unit = text.charCodeAt(i)
    bytes += String.fromCharCode(unit & 0xff, unit >> 8)
  }
  return `data:text/csv;charset=utf-16le;base64,${btoa(bytes)}`
}
