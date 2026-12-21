// Sample data of the period revenue, derived from the sample orders so its figures agree with the overview's: money
// received is the net of the matched orders, money on the way the net of the orders inside their window, the shortfall
// the exposure of the exceptions, and the overpayment the overview's held amount. Every column adds up to its gross.
import type { CreditReconcilingLine, Label, NonSalesCredit, OrderDetail, PeriodRevenue, RevenueBridge, RevenueBridgeLine } from '../types'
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

/** The overpayment the overview shows, put on the first channel. */
const HELD_VND = 120_000

type Amounts = Record<RevenueBridgeLine, number>
type Labels = Record<RevenueBridgeLine, Label[]>

const net = (o: OrderDetail) => o.contractualNetVnd ?? 0

function bridge(key: string, orders: OrderDetail[], held: number): RevenueBridge {
  const amounts = Object.fromEntries(LINES.map((line) => [line, 0])) as Amounts
  const labels = Object.fromEntries(LINES.map((line) => [line, [] as Label[]])) as Labels
  const tag = (line: RevenueBridgeLine, order: OrderDetail) => {
    for (const label of order.labels) if (!labels[line].includes(label)) labels[line].push(label)
  }
  for (const o of orders) {
    if (o.isException === null) {
      amounts.NOT_ASSESSED += 100_000
      continue
    }
    if (o.fees) {
      amounts.PAYMENT_FEE += o.fees.processingFeeVnd
      amounts.COMMISSION += o.fees.commissionVnd
      amounts.CONTRACT_DEDUCTION += o.fees.payoutDeductionVnd
      if (o.fees.processingFeeVnd > 0) tag('PAYMENT_FEE', o)
    }
    if (o.channel !== 'WEBSITE' && o.fees) amounts.PLATFORM_SUBSIDY -= Math.floor(o.fees.commissionVnd / 5)
    if (o.isException) {
      amounts.OPEN_OWED += Math.abs(o.exposureVnd ?? 0)
      tag('OPEN_OWED', o)
    } else if (o.insideWindow === true) {
      amounts.ON_THE_WAY += net(o)
      tag('ON_THE_WAY', o)
    } else {
      amounts.SALES_RECEIVED += net(o)
    }
  }
  amounts.OPEN_HELD = -held
  return {
    key,
    orders: orders.length,
    standingOrders: orders.length,
    lines: LINES.map((line) => ({ line, amountVnd: amounts[line], labels: labels[line] })),
    grossRevenueVnd: LINES.reduce((sum, line) => sum + amounts[line], 0),
  }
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
  const orders = fixtureOrderDetails(merchantId)
  const keys = [...new Set(orders.map((o) => o.channel))].sort()
  const channels = keys.map((key, index) => bridge(key, orders.filter((o) => o.channel === key), index === 0 ? HELD_VND : 0))
  const total = sum('ALL', channels)
  const items = credits(merchantId, orders.length)
  const nonSales = items.reduce((t, c) => t + c.amountVnd, 0)
  const received = total.lines[0]?.amountVnd ?? 0
  const lines = reconciling(orders.length)
  const sales = received - lines.reduce((t, l) => t + l.amountVnd, 0)
  const dates = orders.map((o) => o.orderTime.slice(0, 10)).sort()
  return {
    merchantId,
    periodFrom: dates[0] ?? null,
    periodTo: fixtureMeta.cutoffDate,
    channels,
    total,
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
