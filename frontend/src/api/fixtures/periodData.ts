// Sample data of the period revenue, derived from the sample orders so its figures agree with the overview's: money
// received is the net of the matched orders, money on the way the net of the orders inside their window, the shortfall
// the exposure of the exceptions, and the overpayment the overview's held amount. Every column adds up to its gross.
import type { CreditReconcilingLine, NonSalesCredit, OrderDetail, OrderRevenue, PeriodRevenue, RevenueBridge, RevenueBridgeLine } from '../types'
import { fixtureMeta, fixtureOrderDetails } from './data'

const LINES: RevenueBridgeLine[] = [
  'SALES_RECEIVED',
  'PAYMENT_FEE',
  'COMMISSION',
  'CONTRACT_DEDUCTION',
  'SELLER_SHIPPING',
  'LATE_DELIVERY_PENALTY',
  'PLATFORM_SUBSIDY',
  'BUYER_SHIPPING',
  'RETURNS_AND_CANCELLATIONS',
  'ON_THE_WAY',
  'OPEN_OWED',
  'OPEN_HELD',
  'CASH_DAY_CONVENTION',
  'NOT_ASSESSED',
]

/** The overpayment the overview shows, put on the first order of the first channel. */
const HELD_VND = 120_000

const net = (o: OrderDetail) => o.contractualNetVnd ?? 0

/** One order's share of every line. */
function share(o: OrderDetail, held: number): OrderRevenue {
  const lines: OrderRevenue['lines'] = []
  const add = (line: RevenueBridgeLine, amountVnd: number, labelled = false) => {
    if (amountVnd !== 0) lines.push({ line, amountVnd, labels: labelled ? [...o.labels] : [] })
  }
  if (o.isException === null) add('NOT_ASSESSED', 100_000)
  else {
    add('PAYMENT_FEE', o.fees?.processingFeeVnd ?? 0, true)
    add('COMMISSION', o.fees?.commissionVnd ?? 0)
    add('CONTRACT_DEDUCTION', o.fees?.payoutDeductionVnd ?? 0)
    if (o.channel !== 'WEBSITE') add('PLATFORM_SUBSIDY', -Math.floor((o.fees?.commissionVnd ?? 0) / 5))
    if (o.isException) add('OPEN_OWED', Math.abs(o.exposureVnd ?? 0), true)
    else if (o.insideWindow === true) add('ON_THE_WAY', net(o), true)
    else add('SALES_RECEIVED', net(o))
  }
  add('OPEN_HELD', -held)
  lines.sort((a, b) => LINES.indexOf(a.line) - LINES.indexOf(b.line))
  return {
    orderId: o.orderId,
    channel: o.channel,
    orderDate: o.orderTime.slice(0, 10),
    standing: true,
    lines,
    grossRevenueVnd: lines.reduce((total, l) => total + l.amountVnd, 0),
  }
}

/** The bridge of a channel: the sum of its orders. */
function bridge(key: string, orders: OrderRevenue[]): RevenueBridge {
  const lines = LINES.map((line) => {
    const shares = orders.flatMap((o) => o.lines.filter((l) => l.line === line))
    return { line, amountVnd: shares.reduce((total, l) => total + l.amountVnd, 0), labels: [...new Set(shares.flatMap((l) => l.labels))] }
  })
  return { key, orders: orders.length, standingOrders: orders.length, lines, grossRevenueVnd: lines.reduce((total, l) => total + l.amountVnd, 0) }
}

function sum(key: string, columns: RevenueBridge[]): RevenueBridge {
  const lines = LINES.map((line, index) => ({
    line,
    amountVnd: columns.reduce((total, c) => total + (c.lines[index]?.amountVnd ?? 0), 0),
    labels: [...new Set(columns.flatMap((c) => c.lines[index]?.labels ?? []))],
  }))
  return {
    key,
    orders: columns.reduce((total, c) => total + c.orders, 0),
    standingOrders: columns.reduce((total, c) => total + c.standingOrders, 0),
    lines,
    grossRevenueVnd: lines.reduce((total, line) => total + line.amountVnd, 0),
  }
}

/** The credits that are not sales: an owner's top-up, the interest, and one credit of unknown origin to check. */
function credits(merchantId: string, count: number): NonSalesCredit[] {
  if (count < 10) return []
  return [
    { statementLineId: `FXT-BNK-${merchantId}-01`, kind: 'OWNER_TOPUP', amountVnd: 5_000_000, bookingDate: '2026-11-03', needsVerification: false, candidateOrderIds: [] },
    { statementLineId: `FXT-BNK-${merchantId}-02`, kind: 'UNKNOWN_ORIGIN', amountVnd: 350_000, bookingDate: '2026-11-18', needsVerification: true, candidateOrderIds: [] },
    { statementLineId: `FXT-BNK-${merchantId}-03`, kind: 'BANK_INTEREST', amountVnd: 18_420, bookingDate: '2026-11-30', needsVerification: false, candidateOrderIds: [] },
  ]
}

/** Why the statement's sales credits differ from the money received order by order; none for a small sample. */
function reconciling(count: number): { line: CreditReconcilingLine; amountVnd: number }[] {
  const amounts: [CreditReconcilingLine, number][] = [
    ['CASH_AT_COUNTER', 1_250_000],
    ['REFUND_BATCHES', -180_000],
    ['CHARGEBACKS', -95_000],
    ['COSTS_NETTED_IN_PAYOUTS', 60_000],
    ['PAYOUT_DIFFERENCES', 0],
    ['NOT_RECONCILED_BY_LINE', 0],
  ]
  return amounts.map(([line, amount]) => ({ line, amountVnd: count < 10 ? 0 : amount }))
}

export function fixturePeriodRevenue(merchantId: string): PeriodRevenue {
  const details = fixtureOrderDetails(merchantId)
  const keys = [...new Set(details.map((o) => o.channel))].sort()
  const holding = details.find((o) => o.channel === keys[0])
  const orders = details
    .map((o) => share(o, o === holding ? HELD_VND : 0))
    .sort((a, b) => a.orderDate.localeCompare(b.orderDate) || a.orderId.localeCompare(b.orderId))
  const channels = keys.map((key) => bridge(key, orders.filter((o) => o.channel === key)))
  const total = sum('ALL', channels)
  const items = credits(merchantId, orders.length)
  const nonSales = items.reduce((t, c) => t + c.amountVnd, 0)
  const received = total.lines[0]?.amountVnd ?? 0
  const lines = reconciling(orders.length)
  const sales = received - lines.reduce((t, l) => t + l.amountVnd, 0)
  return {
    merchantId,
    periodFrom: orders[0]?.orderDate ?? null,
    periodTo: fixtureMeta.cutoffDate,
    channels,
    total,
    orders,
    bankCredits: {
      totalCreditsVnd: sales + nonSales,
      salesCreditsVnd: sales,
      salesCreditLines: orders.length,
      nonSalesCreditsVnd: nonSales,
      items,
      reconciling: lines,
      salesReceivedVnd: received,
    },
  }
}
