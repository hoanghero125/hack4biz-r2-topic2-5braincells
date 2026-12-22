// Sample data of the overview, the work list and the channel table, derived from the sample orders so the figures agree with them.
import type {
  ExposureBreakdown,
  Finding,
  MeasureRow,
  MeasureSheet,
  MerchantOverview,
  OrderDetail,
  Pile,
  Proposal,
  Rate,
} from '../types'
import { fixtureMeta, fixtureOrderDetails } from './data'

const NO_PARTS: ExposureBreakdown = {
  totalVnd: 0,
  contractualVnd: 0,
  projectedVnd: 0,
  assumedCardRailVnd: 0,
  conflictingEvidenceVnd: 0,
  reportingConventionVnd: 0,
}

/** A figure whose parts are the contract's share and, when the orders carry the label, the assumed-card-rail share. */
function breakdown(orders: OrderDetail[], amountOf: (o: OrderDetail) => number): ExposureBreakdown {
  let contractual = 0
  let assumed = 0
  for (const o of orders) {
    if (o.labels.includes('ASSUMED_CARD_RAIL')) assumed += amountOf(o)
    else contractual += amountOf(o)
  }
  return { ...NO_PARTS, totalVnd: contractual + assumed, contractualVnd: contractual, assumedCardRailVnd: assumed }
}

function pile(orders: OrderDetail[]): Pile {
  const parts = breakdown(orders, (o) => o.contractualNetVnd ?? 0)
  return { orderCount: orders.length, amountVnd: parts.totalVnd, parts }
}

const net = (o: OrderDetail) => o.contractualNetVnd ?? 0
const exposure = (o: OrderDetail) => Math.abs(o.exposureVnd ?? 0)

export function fixtureOverview(merchantId: string): MerchantOverview {
  const orders = fixtureOrderDetails(merchantId)
  const notAssessed = orders.filter((o) => o.isException === null)
  const needsAction = orders.filter((o) => o.isException === true)
  const onTheWay = orders.filter((o) => o.isException === false && o.insideWindow === true)
  const matched = orders.filter((o) => o.isException === false && o.insideWindow !== true)
  const earned = breakdown([...matched, ...onTheWay], net)
  const received = breakdown(matched, net).totalVnd
  const owed = breakdown(needsAction, exposure)
  const held = { ...NO_PARTS, totalVnd: 120_000, contractualVnd: 120_000 }
  const way = pile(onTheWay)
  return {
    merchantId,
    cutoffDate: fixtureMeta.cutoffDate,
    earnedVnd: earned.totalVnd,
    earnedParts: earned,
    receivedVnd: received,
    piles: { matched: pile(matched), onTheWay: way, needsAction: pile(needsAction), notAssessed: pile(notAssessed) },
    owed,
    held,
    tiesOut: earned.totalVnd - received === owed.totalVnd + way.amountVnd - held.totalVnd,
    priorities: [],
  }
}

const KINDS = ['EXCESS', 'LOSS', 'BOOKKEEPING'] as const
const CAUSES = ['FEE_OVERCHARGE', 'SETTLEMENT_LATE', 'FEE_NOT_ACCRUED']

/** One finding per exception order; they take turns being customer money, money owed and a books gap, awaiting and proposed. */
export function fixtureFindings(merchantId: string): Finding[] {
  return [...exceptionFindings(merchantId), ...watchingFindings(merchantId)]
}

/** One finding per order that is inside its window: it waits, and the day to look again is its deadline when the order is delivered. */
function watchingFindings(merchantId: string): Finding[] {
  return fixtureOrderDetails(merchantId)
    .filter((o) => o.isException === false && o.insideWindow === true && o.differenceType === 'DELAY')
    .map((o, i): Finding => ({
      findingId: `FXT-FND-W${String(i + 1).padStart(3, '0')}`,
      orderId: o.orderId,
      rootCause: o.rootCause ?? 'IN_TRANSIT',
      isPrimary: true,
      state: 'WATCHING',
      differenceType: 'DELAY',
      priority: 'LOW',
      exposureVnd: 0,
      explainedAmountVnd: null,
      bookGapVnd: null,
      tie: 'STRUCTURAL',
      relatedOrderIds: [],
      labels: o.labels,
      referenceDates: [],
      proposalId: null,
      waiting: i % 3 === 2 ? { stillDueVnd: o.contractualNetVnd ?? 0, recheckDate: null, noRecheckReason: 'AWAITING_DELIVERY' } : { stillDueVnd: o.contractualNetVnd ?? 0, recheckDate: o.graceEnds, noRecheckReason: null },
      uncovered: [],
      needsPerson: false,
      deferred: false,
    }))
}

function exceptionFindings(merchantId: string): Finding[] {
  return fixtureOrderDetails(merchantId)
    .filter((o) => o.isException === true)
    .map((o, i): Finding => {
      const kind = KINDS[i % KINDS.length] as (typeof KINDS)[number]
      const proposed = i % 2 === 1
      return {
        findingId: `FXT-FND-${String(i + 1).padStart(3, '0')}`,
        orderId: o.orderId,
        rootCause: CAUSES[i % CAUSES.length] as string,
        isPrimary: true,
        state: proposed ? 'PROPOSED' : 'AWAITING_DETERMINATION',
        differenceType: kind,
        priority: 'MEDIUM',
        exposureVnd: kind === 'EXCESS' ? -(o.exposureVnd ?? 0) : (o.exposureVnd ?? 0),
        explainedAmountVnd: null,
        bookGapVnd: kind === 'BOOKKEEPING' ? (o.exposureVnd ?? 0) : null,
        tie: 'STRUCTURAL',
        relatedOrderIds: [],
        labels: o.labels,
        referenceDates: [],
        proposalId: proposed ? `FXT-PRP-${String(i + 1).padStart(3, '0')}` : null,
        uncovered: [],
        needsPerson: !proposed,
        deferred: false,
      }
    })
}

const COMPONENT_BY_KIND = { EXCESS: 'REFUND_CUSTOMER', LOSS: 'CLAIM', BOOKKEEPING: 'BOOK_CORRECTION' } as const

// The sample "today" is 21/12/2026; each case was opened on its own day in December, so its days open differ.
const SAMPLE_TODAY = 21
const OPENED_ON = [7, 10, 12, 15, 18]
const at = (day: number, time: string) => `2026-12-${String(day).padStart(2, '0')}T${time}:00+07:00`

// Sample people who took the steps after approval: the accountant prepares and sends, the owner approves.
const ACCOUNTANT_STEP = { displayName: 'Trần Văn Minh', role: 'MERCHANT_ACCOUNTANT' as const }
const OWNER_APPROVAL = { userId: 'FXT-USR-OWNER', displayName: 'Nguyễn Thị Lan', role: 'MERCHANT_OWNER' as const, decision: 'APPROVE' as const }

/**
 * The case after its proposal, by turn: the first case was sent and its partner's reply recorded, the second is a
 * sent reversal with two of its four steps marked, the third is approved and not yet sent, the rest await approval.
 * Every step is a sample; nothing here came from a partner or a bank.
 */
function lifecycleOf(i: number, kind: (typeof COMPONENT_BY_KIND)[keyof typeof COMPONENT_BY_KIND]): Partial<Proposal> {
  const day = OPENED_ON[i] ?? 18
  const approved = { approvalsGiven: [{ ...OWNER_APPROVAL, decidedAt: at(day + 1, '09:30'), note: null }] }
  const sent = { sentAt: at(day + 2, '10:00'), sentBy: ACCOUNTANT_STEP.displayName }
  if (i === 0) {
    return {
      ...approved,
      ...sent,
      state: 'SENT',
      lifecycle: 'SENT',
      replies: [
        {
          outcome: 'DISPUTED',
          note: 'Đối tác đề nghị gửi thêm biên bản giao hàng trước khi chuyển tiền.',
          ...ACCOUNTANT_STEP,
          recordedAt: at(day + 5, '14:20'),
        },
      ],
    }
  }
  if (i === 1 && kind === 'REFUND_CUSTOMER') {
    return {
      ...approved,
      ...sent,
      state: 'SENT',
      lifecycle: 'SENT',
      closureKind: 'REVERSAL',
      legs: [
        { leg: 'CUSTOMER_REFUND', status: 'DONE', note: null, ...ACCOUNTANT_STEP, recordedAt: at(day + 3, '08:45') },
        { leg: 'FEES', status: 'NOT_APPLICABLE', note: 'Cổng thanh toán không thu phí cho giao dịch hoàn.', ...ACCOUNTANT_STEP, recordedAt: at(day + 3, '08:50') },
        { leg: 'BOOKS', status: 'OPEN' },
        { leg: 'CHARGEBACK', status: 'OPEN' },
      ],
    }
  }
  if (i === 2) return { ...approved, state: 'APPROVED', lifecycle: 'APPROVED' }
  return {}
}

export function fixtureProposals(merchantId: string): Proposal[] {
  return fixtureFindings(merchantId)
    .filter((f) => f.proposalId !== null)
    .map(
      (f, i): Proposal => ({
        proposalId: f.proposalId as string,
        state: 'PROPOSED',
        findingIds: [f.findingId],
        components: [COMPONENT_BY_KIND[f.differenceType as keyof typeof COMPONENT_BY_KIND]],
        recipientKind: 'PROVIDER',
        recipientRef: null,
        ownerTeam: 'payment_ops',
        actionAmountVnd: Math.abs(f.exposureVnd),
        changesBooks: f.differenceType === 'BOOKKEEPING',
        approvalsRequired: 1,
        approvalRule: 'SINGLE_APPROVAL',
        approvalsGiven: [],
        secondApproverMissing: false,
        findingChangedSinceSnapshot: false,
        explanation: '',
        journalLines: [],
        draft: { vi: '', en: '' },
        referenceDates: [],
        source: 'DETERMINISTIC',
        createdAt: at(OPENED_ON[i] ?? 18, '08:00'),
        lifecycle: 'AWAITING_APPROVAL',
        closureKind: f.differenceType === 'LOSS' ? 'CLAIM' : f.differenceType === 'EXCESS' ? 'REVERSAL' : 'ACTION',
        daysOpen: SAMPLE_TODAY - (OPENED_ON[i] ?? 18),
        legs: f.differenceType === 'EXCESS' ? (['CUSTOMER_REFUND', 'FEES', 'BOOKS', 'CHARGEBACK'] as const).map((leg) => ({ leg, status: 'OPEN' as const })) : [],
        replies: [],
        ...lifecycleOf(i, COMPONENT_BY_KIND[f.differenceType as keyof typeof COMPONENT_BY_KIND]),
      }),
    )
}

function rate(numerator: number, denominator: number): Rate {
  return { numerator, denominator, sampleOrders: denominator, bps: null, lowVolume: false }
}

function measureRow(key: string, orders: OrderDetail[], lowVolume = false): MeasureRow {
  const inTransit = orders.filter((o) => o.isException === false && o.insideWindow === true)
  const owing = orders.filter((o) => o.isException === true)
  const due = orders.length - inTransit.length
  const matched = orders.filter((o) => o.isException === false && o.insideWindow !== true).length
  const owed = breakdown(owing, exposure)
  const deductions = { paymentFeeVnd: 0, commissionVnd: 0, withholdingVnd: 0, shippingMerchantVnd: 0, penaltiesVnd: 0, totalVnd: 0, assumedCardRailVnd: 0 }
  return {
    key,
    orders: orders.length,
    inTransitOrders: inTransit.length,
    notAssessedOrders: orders.filter((o) => o.isException === null).length,
    dueOrders: due,
    moneyMatchedBps: null,
    fullyMatchedBps: null,
    moneyMatched: rate(matched, due),
    fullyMatched: rate(matched, due),
    deductionsAsTaken: deductions,
    deductionsByContract: deductions,
    secondCaptureFeesVnd: 0,
    otherDeductionsVnd: 0,
    periodCostsVnd: null,
    settledOrders: matched,
    grossReceivableVnd: 0,
    effectiveFeeBps: null,
    contractFeeBps: null,
    totalDeductionRateBps: null,
    effectiveFee: rate(0, 0),
    contractFee: rate(0, 0),
    contractFeeLabels: [],
    totalDeductionRate: rate(0, 0),
    settlement: { medianDays: null, paidCount: 0, maxDays: null, onTimeRateBps: null, onTime: rate(0, 0), unpaidPastGrace: 0 },
    // As the engine counts them: an exception of each kind; money still inside its window is not one.
    unresolved: (['LOSS', 'EXCESS', 'BOOKKEEPING', 'DELAY'] as const).map((kind) => ({
      differenceType: kind,
      count: owing.filter((o) => o.differenceType === kind).length,
    })),
    openOwed: owed,
    openHeld: NO_PARTS,
    // Every open amount of the sample is between 31 and 60 days old.
    ageing: [
      { fromDays: 0, toDays: 30, owedVnd: 0, heldVnd: 0 },
      { fromDays: 31, toDays: 60, owedVnd: owed.totalVnd, heldVnd: 0 },
      { fromDays: 61, toDays: 90, owedVnd: 0, heldVnd: 0 },
      { fromDays: 91, toDays: null, owedVnd: 0, heldVnd: 0 },
    ],
    oldestOwedDays: owed.totalVnd === 0 ? null : 45,
    oldestHeldDays: null,
    lowVolume,
  }
}

export function fixtureMeasures(merchantId: string, groupBy: 'CHANNEL' | 'PROVIDER'): MeasureSheet {
  const orders = fixtureOrderDetails(merchantId)
  const keys = [...new Set(orders.map((o) => (groupBy === 'CHANNEL' ? o.channel : o.provider)).filter((k): k is string => k !== null))]
  const fewest = Math.min(...keys.map((k) => orders.filter((o) => (groupBy === 'CHANNEL' ? o.channel : o.provider) === k).length))
  return {
    merchantId,
    groupBy,
    // The group with the fewest orders is the one with too little data to judge.
    rows: keys.map((k) => {
      const own = orders.filter((o) => (groupBy === 'CHANNEL' ? o.channel : o.provider) === k)
      return measureRow(k, own, own.length === fewest)
    }),
    total: measureRow('TOTAL', orders),
    credits: { salesCreditsVnd: 0, refundBatchesVnd: 0, chargebacksVnd: 0, bankInterestVnd: 0, ownerTopupsVnd: 0, otherCreditsVnd: 0 },
  }
}
