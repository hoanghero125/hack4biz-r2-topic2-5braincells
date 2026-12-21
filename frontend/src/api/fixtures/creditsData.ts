// Sample data of the credits no order is tied to. Unlike the other sample data it keeps the person's decisions in memory
// for as long as the page stays open, so confirming, rejecting and undoing can be tried; reloading the page starts over.
import type {
  BookedWithoutCredit,
  CreditDecisionKind,
  CreditStatus,
  CreditSuggestion,
  DemoUser,
  OrderCreditMatch,
  UnmatchedCredit,
  UnmatchedCreditSummary,
} from '../types'
import { FIXTURE_IDS, fixtureMeta, fixtureOrderDetails } from './data'

interface Seed {
  statementLineId: string
  bookingDate: string
  amountVnd: number
  /** Index into the merchant's orders and the amount that order is due, for each suggestion in rank order. */
  suggestions: { n: number; dueVnd: number; days: number }[]
}

const SEEDS: Seed[] = [
  { statementLineId: 'FXT-BANK-0101', bookingDate: '2026-12-02', amountVnd: 1_250_000, suggestions: [{ n: 18, dueVnd: 1_250_000, days: 2 }] },
  {
    statementLineId: 'FXT-BANK-0102',
    bookingDate: '2026-12-04',
    amountVnd: 2_340_000,
    suggestions: [
      { n: 20, dueVnd: 2_340_000, days: 1 },
      { n: 22, dueVnd: 2_340_500, days: 3 },
      { n: 24, dueVnd: 2_339_500, days: 5 },
    ],
  },
  { statementLineId: 'FXT-BANK-0103', bookingDate: '2026-12-05', amountVnd: 780_000, suggestions: [] },
  { statementLineId: 'FXT-BANK-0104', bookingDate: '2026-12-07', amountVnd: 560_000, suggestions: [{ n: 26, dueVnd: 560_000, days: 1 }] },
]

interface Decision {
  kind: CreditDecisionKind
  orderId: string | null
  by: DemoUser
  at: string
}

/** The decisions of one session, by credit. */
export interface CreditsFixture {
  list(merchantId: string, query: URLSearchParams): { data: UnmatchedCredit[]; summary: UnmatchedCreditSummary; all: number }
  decide(merchantId: string, lineId: string, kind: CreditDecisionKind, orderId: string | null, by: DemoUser): UnmatchedCredit | 'not-found' | 'conflict' | 'invalid'
  undo(merchantId: string, lineId: string): UnmatchedCredit | 'not-found' | 'conflict'
  booked(merchantId: string): BookedWithoutCredit[]
  matchOfOrder(merchantId: string, orderId: string): OrderCreditMatch | null
}

function suggestionsOf(seed: Seed, merchantId: string): CreditSuggestion[] {
  const orders = fixtureOrderDetails(merchantId)
  return seed.suggestions.flatMap((s, i) => {
    const order = orders[s.n - 1]
    if (!order) return []
    return [
      {
        orderId: order.orderId,
        rank: i + 1,
        orderTime: order.orderTime,
        channel: order.channel,
        dueVnd: s.dueVnd,
        amountDifferenceVnd: Math.abs(s.dueVnd - seed.amountVnd),
        daysBeforeCredit: s.days,
      },
    ]
  })
}

export function createCreditsFixture(): CreditsFixture {
  const decisions = new Map<string, Decision[]>()
  const key = (merchantId: string, lineId: string) => `${merchantId}/${lineId}`
  const seedsOf = (merchantId: string) => (merchantId === FIXTURE_IDS.merchant1 ? SEEDS : [])

  const current = (merchantId: string, seed: Seed): UnmatchedCredit => {
    const all = suggestionsOf(seed, merchantId)
    const history = decisions.get(key(merchantId, seed.statementLineId)) ?? []
    const rejected = history.filter((d) => d.kind === 'REJECT').map((d) => d.orderId as string)
    const closing = history.find((d) => d.kind !== 'REJECT') ?? null
    const taken = new Set(
      seedsOf(merchantId)
        .filter((s) => s.statementLineId !== seed.statementLineId)
        .flatMap((s) => (decisions.get(key(merchantId, s.statementLineId)) ?? []).filter((d) => d.kind === 'CONFIRM').map((d) => d.orderId)),
    )
    const open = all.filter((s) => !rejected.includes(s.orderId) && !taken.has(s.orderId))
    const status: CreditStatus = closing === null ? 'OPEN' : closing.kind === 'CONFIRM' ? 'CONFIRMED' : 'NO_MATCH'
    const last = closing ?? history[history.length - 1] ?? null
    return {
      statementLineId: seed.statementLineId,
      bookingDate: seed.bookingDate,
      amountVnd: seed.amountVnd,
      status,
      confirmedOrderId: closing?.kind === 'CONFIRM' ? closing.orderId : null,
      suggestions: status === 'OPEN' ? open.map((s, i) => ({ ...s, rank: i + 1 })) : [],
      candidateCount: all.filter((s) => !taken.has(s.orderId)).length,
      rejectedOrderIds: rejected,
      decision: last ? { decidedById: last.by.userId, decidedByName: last.by.displayName, decidedAt: last.at } : null,
    }
  }

  return {
    list(merchantId, query) {
      const status = query.get('status')
      const all = seedsOf(merchantId).map((s) => current(merchantId, s))
      const summary: UnmatchedCreditSummary = {
        openCount: all.filter((c) => c.status === 'OPEN').length,
        openAmountVnd: all.filter((c) => c.status === 'OPEN').reduce((sum, c) => sum + c.amountVnd, 0),
        confirmedCount: all.filter((c) => c.status === 'CONFIRMED').length,
        noMatchCount: all.filter((c) => c.status === 'NO_MATCH').length,
        bookedWithoutCreditCount: merchantId === FIXTURE_IDS.merchant1 && fixtureOrderDetails(merchantId)[29] ? 1 : 0,
      }
      const byAmount = query.get('sortBy') === 'amountVnd'
      const sign = query.get('sortOrder') === 'DESC' ? -1 : 1
      const data = all
        .filter((c) => status === null || c.status === status)
        .sort((a, b) => sign * (byAmount ? a.amountVnd - b.amountVnd : a.bookingDate.localeCompare(b.bookingDate)) || a.statementLineId.localeCompare(b.statementLineId))
      return { data, summary, all: data.length }
    },
    decide(merchantId, lineId, kind, orderId, by) {
      const seed = seedsOf(merchantId).find((s) => s.statementLineId === lineId)
      if (!seed) return 'not-found'
      const now = current(merchantId, seed)
      if (now.status !== 'OPEN') return 'conflict'
      if (kind === 'NONE_FITS' ? orderId !== null : orderId === null) return 'invalid'
      if (orderId !== null && !now.suggestions.some((s) => s.orderId === orderId)) return 'invalid'
      const history = decisions.get(key(merchantId, lineId)) ?? []
      history.push({ kind, orderId, by, at: new Date().toISOString().replace('Z', '+00:00') })
      decisions.set(key(merchantId, lineId), history)
      return current(merchantId, seed)
    },
    undo(merchantId, lineId) {
      const seed = seedsOf(merchantId).find((s) => s.statementLineId === lineId)
      if (!seed) return 'not-found'
      const history = decisions.get(key(merchantId, lineId)) ?? []
      if (history.length === 0) return 'conflict'
      history.pop()
      return current(merchantId, seed)
    },
    booked(merchantId) {
      if (merchantId !== FIXTURE_IDS.merchant1) return []
      const order = fixtureOrderDetails(merchantId)[29]
      return order
        ? [{ orderId: order.orderId, channel: order.channel, bookedVnd: 620_000, lastPostedOn: fixtureMeta.cutoffDate, rootCause: 'FALSE_PAYMENT_SUCCESS' }]
        : []
    },
    matchOfOrder(merchantId, orderId) {
      for (const seed of seedsOf(merchantId)) {
        const credit = current(merchantId, seed)
        if (credit.confirmedOrderId === orderId && credit.decision) {
          return { statementLineId: credit.statementLineId, bookingDate: credit.bookingDate, amountVnd: credit.amountVnd, ...credit.decision }
        }
      }
      return null
    },
  }
}
