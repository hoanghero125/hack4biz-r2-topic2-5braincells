import { fixtureBankSummary, fixtureConsents, fixtureRecommendation } from './channelsData'
import { createCreditsFixture } from './creditsData'
import { fixtureAuditEvents, fixtureCaseOrder, fixtureInvestigation, fixtureProposal } from './caseData'
import { fixtureMerchants, fixtureMeta, fixtureOrderDetails, fixtureRootCauses, fixtureUsers, toSummary } from './data'
import { holdersOf } from './holdersData'
import { fixtureFindings, fixtureMeasures, fixtureOverview, fixtureProposals } from './overviewData'
import { fixturePeriodRevenue } from './periodData'
import type { DemoUser, DifferenceType, ErrorCode, HolderKind, ErrorResponse, OrderSortBy, OrderSummary, SortOrder } from '../types'

// Typed against the contract, so a sort value the contract adds or drops fails the type check.
const SORT_KEYS: Record<OrderSortBy, true> = { orderTime: true, expectedPayoutDate: true, contractualNetVnd: true, amountDueVnd: true, exposureVnd: true, differenceType: true }
// Most urgent first, the same order as the API's status sort.
const STATUS_PRIORITY: Record<DifferenceType, number> = { LOSS: 0, EXCESS: 1, BOOKKEEPING: 2, DELAY: 3, NONE: 4, NOT_ASSESSED: 5 }
const SORT_ORDERS: Record<SortOrder, true> = { ASC: true, DESC: true }
// The kind of holder of each sample provider; the API derives it from the payment method codes.
const SAMPLE_HOLDER: Record<string, HolderKind> = { WALLET_TWO: 'WALLET' }
const holderKindOf = (provider: string | null): HolderKind => (provider === null ? 'UNKNOWN' : (SAMPLE_HOLDER[provider] ?? 'GATEWAY'))

function json(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { 'Content-Type': 'application/json' },
  })
}

function fail(status: number, code: ErrorCode, message: string, details: unknown = null): Response {
  const body: ErrorResponse = { error: { code, message, details } }
  return json(body, status)
}

function positiveInt(value: string | null, fallback: number): number | null {
  if (value === null) return fallback
  if (!/^\d+$/.test(value)) return null
  const n = Number(value)
  return n >= 1 ? n : null
}

function compare(a: unknown, b: unknown): number {
  if (a === b) return 0
  return (a as string | number) < (b as string | number) ? -1 : 1
}

/** A `fetch` that answers the API's routes from the sample data, with an in-memory session. */
export function createFixtureFetch(): typeof fetch {
  let signedIn: DemoUser | null = null
  const credits = createCreditsFixture()

  const handle = async (request: Request): Promise<Response> => {
    const url = new URL(request.url, 'http://fixtures.local')
    const path = url.pathname
    const method = request.method.toUpperCase()

    if (method === 'GET' && path === '/api/meta') return json(fixtureMeta)
    if (method === 'GET' && path === '/api/demo-users') return json({ data: fixtureUsers })

    if (path === '/api/session') {
      if (method === 'GET') {
        return signedIn ? json(signedIn) : fail(401, 'NOT_SIGNED_IN', 'Not signed in')
      }
      if (method === 'DELETE') {
        signedIn = null
        return new Response(null, { status: 204 })
      }
      if (method === 'POST') {
        let userId: unknown
        try {
          userId = ((await request.json()) as { userId?: unknown }).userId
        } catch {
          userId = undefined
        }
        if (typeof userId !== 'string' || userId === '') {
          return fail(422, 'VALIDATION_ERROR', 'userId is required', { field: 'userId' })
        }
        const user = fixtureUsers.find((u) => u.userId === userId)
        if (!user) return fail(404, 'NOT_FOUND', 'No such demo user')
        signedIn = user
        return json(user)
      }
    }

    const creditRoute = /^\/api\/merchants\/([^/]+)\/unmatched-credits\/([^/]+)\/decision$/.exec(path)
    if (creditRoute && (method === 'POST' || method === 'DELETE')) {
      if (!signedIn) return fail(401, 'NOT_SIGNED_IN', 'Not signed in')
      const [, merchant, line] = creditRoute.map((part) => (part === undefined ? '' : decodeURIComponent(part))) as [string, string, string]
      if (signedIn.merchantId !== merchant) return fail(403, 'FORBIDDEN_MERCHANT', 'This merchant is not open to you')
      if (signedIn.role === 'BANK_STAFF') return fail(403, 'ROLE_NOT_ALLOWED', 'This role may not decide')
      if (method === 'DELETE') {
        const undone = credits.undo(merchant, line)
        if (undone === 'not-found') return fail(404, 'NOT_FOUND', 'No such credit')
        return undone === 'conflict' ? fail(409, 'INVALID_STATE', 'No decision to undo') : json(undone)
      }
      let body: { decision?: unknown; orderId?: unknown } = {}
      try {
        body = (await request.json()) as typeof body
      } catch {
        body = {}
      }
      const kind = body.decision
      if (kind !== 'CONFIRM' && kind !== 'REJECT' && kind !== 'NONE_FITS') return fail(422, 'VALIDATION_ERROR', 'decision is required', { field: 'decision' })
      const decided = credits.decide(merchant, line, kind, typeof body.orderId === 'string' ? body.orderId : null, signedIn)
      if (decided === 'not-found') return fail(404, 'NOT_FOUND', 'No such credit')
      if (decided === 'conflict') return fail(409, 'INVALID_STATE', 'The credit is already decided')
      if (decided === 'invalid') return fail(422, 'VALIDATION_ERROR', 'The order is not a candidate', { field: 'orderId' })
      return json(decided, 201)
    }

    // The sample data keeps no decision, so a decision on a proposal or a finding is answered as not yet available.
    if (method === 'POST' && /^\/api\/merchants\/[^/]+\/(proposals\/[^/]+\/(approvals|export|sent|replies|legs|close|resubmit)|findings\/[^/]+\/determinations)$|^\/api\/merchants\/[^/]+\/consents$/.test(path)) {
      return signedIn ? fail(501, 'NOT_AVAILABLE_YET', 'The sample data keeps no decisions') : fail(401, 'NOT_SIGNED_IN', 'Not signed in')
    }
    if (method !== 'GET') return fail(404, 'NOT_FOUND', 'No such route')

    const parts = path.split('/').filter(Boolean).map(decodeURIComponent)
    if (path === '/api/reference/root-causes') {
      return signedIn ? json({ data: fixtureRootCauses }) : fail(401, 'NOT_SIGNED_IN', 'Not signed in')
    }
    if (parts.length === 5 && parts[0] === 'api' && parts[1] === 'bank' && parts[2] === 'merchants' && parts[4] === 'summary') {
      if (!signedIn) return fail(401, 'NOT_SIGNED_IN', 'Not signed in')
      if (signedIn.role !== 'BANK_STAFF') return fail(403, 'FORBIDDEN_MERCHANT', 'This summary is not open to you')
      const summary = fixtureBankSummary(parts[3] as string)
      return summary ? json(summary) : fail(403, 'CONSENT_REQUIRED', 'The business has not agreed to share')
    }
    const isMerchants = parts[0] === 'api' && parts[1] === 'merchants'
    if (!isMerchants) return fail(404, 'NOT_FOUND', 'No such route')

    if (!signedIn) return fail(401, 'NOT_SIGNED_IN', 'Not signed in')

    if (parts.length === 2) {
      // A bank user sees the merchants that have shared with the bank; a merchant user sees their own.
      const mine = signedIn.merchantId
      const data =
        mine === null ? fixtureMerchants.filter((m) => m.sharedWithBank) : fixtureMerchants.filter((m) => m.merchantId === mine)
      return json({ data })
    }

    const merchantId = parts[2] as string
    if (signedIn.merchantId !== merchantId) {
      return fail(403, 'FORBIDDEN_MERCHANT', 'This merchant is not open to you')
    }
    const orders = fixtureOrderDetails(merchantId)

    if (parts.length === 4 && parts[3] === 'orders') {
      const q = url.searchParams
      const page = positiveInt(q.get('page'), 1)
      const pageSize = positiveInt(q.get('pageSize'), 25)
      const sortBy = q.get('sortBy') ?? 'orderTime'
      const sortOrder = q.get('sortOrder') ?? 'ASC'
      const isException = q.get('isException')
      const differenceType = q.get('differenceType')

      if (page === null) return fail(422, 'VALIDATION_ERROR', 'page must be 1 or more', { field: 'page' })
      if (pageSize === null || pageSize > 100) {
        return fail(422, 'VALIDATION_ERROR', 'pageSize must be from 1 to 100', { field: 'pageSize' })
      }
      if (!Object.hasOwn(SORT_KEYS, sortBy)) {
        return fail(422, 'VALIDATION_ERROR', 'Unknown sortBy', { field: 'sortBy' })
      }
      if (!Object.hasOwn(SORT_ORDERS, sortOrder)) {
        return fail(422, 'VALIDATION_ERROR', 'sortOrder must be ASC or DESC', { field: 'sortOrder' })
      }
      if (isException !== null && isException !== 'true' && isException !== 'false') {
        return fail(422, 'VALIDATION_ERROR', 'isException must be true or false', { field: 'isException' })
      }

      const channel = q.get('channel')
      const provider = q.get('provider')
      const code = q.get('orderId')?.toLowerCase() ?? null
      const key = sortBy as OrderSortBy
      const sign = sortOrder === 'ASC' ? 1 : -1
      const rows: OrderSummary[] = orders
        .map(toSummary)
        .filter((o) => channel === null || o.channel === channel)
        .filter((o) => provider === null || o.provider === provider)
        .filter((o) => code === null || o.orderId.toLowerCase().includes(code))
        .filter((o) => isException === null || o.isException === (isException === 'true'))
        .filter((o) => differenceType === null || o.differenceType === differenceType)
        .sort((a, b) => {
          const av = key === 'differenceType' ? (a.differenceType === null ? null : STATUS_PRIORITY[a.differenceType]) : a[key]
          const bv = key === 'differenceType' ? (b.differenceType === null ? null : STATUS_PRIORITY[b.differenceType]) : b[key]
          if (av === null && bv === null) return compare(a.orderId, b.orderId)
          if (av === null) return 1
          if (bv === null) return -1
          return sign * compare(av, bv) || compare(a.orderId, b.orderId)
        })

      const totalItems = rows.length
      return json({
        data: rows.slice((page - 1) * pageSize, page * pageSize),
        pagination: { page, pageSize, totalItems, totalPages: Math.ceil(totalItems / pageSize) },
      })
    }

    if (parts.length === 4 && parts[3] === 'unmatched-credits') {
      const q = url.searchParams
      const page = positiveInt(q.get('page'), 1)
      const pageSize = positiveInt(q.get('pageSize'), 25)
      if (page === null) return fail(422, 'VALIDATION_ERROR', 'page must be 1 or more', { field: 'page' })
      if (pageSize === null || pageSize > 100) return fail(422, 'VALIDATION_ERROR', 'pageSize must be from 1 to 100', { field: 'pageSize' })
      const { data, summary, all } = credits.list(merchantId, q)
      return json({
        data: data.slice((page - 1) * pageSize, page * pageSize),
        pagination: { page, pageSize, totalItems: all, totalPages: Math.ceil(all / pageSize) },
        summary,
      })
    }
    if (parts.length === 4 && parts[3] === 'books-without-credit') return json({ data: credits.booked(merchantId) })
    if (parts.length === 5 && parts[3] === 'receivables' && parts[4] === 'holders') {
      return json(holdersOf(merchantId, fixtureMeta.cutoffDate, orders.map(toSummary), fixtureFindings(merchantId), holderKindOf))
    }
    if (parts.length === 4 && parts[3] === 'overview') return json(fixtureOverview(merchantId))
    if (parts.length === 4 && parts[3] === 'recommendation') return json(fixtureRecommendation(merchantId))
    if (parts.length === 4 && parts[3] === 'consents') return json({ data: fixtureConsents(merchantId) })
    if (parts.length === 4 && parts[3] === 'period-revenue') return json(fixturePeriodRevenue(merchantId))

    if (parts.length === 4 && parts[3] === 'measures') {
      const groupBy = url.searchParams.get('groupBy') ?? 'CHANNEL'
      if (groupBy !== 'CHANNEL' && groupBy !== 'PROVIDER') {
        return fail(422, 'VALIDATION_ERROR', 'groupBy must be CHANNEL or PROVIDER', { field: 'groupBy' })
      }
      return json(fixtureMeasures(merchantId, groupBy))
    }

    if (parts.length === 4 && (parts[3] === 'findings' || parts[3] === 'proposals')) {
      const q = url.searchParams
      const page = positiveInt(q.get('page'), 1)
      const pageSize = positiveInt(q.get('pageSize'), 25)
      if (page === null) return fail(422, 'VALIDATION_ERROR', 'page must be 1 or more', { field: 'page' })
      if (pageSize === null || pageSize > 100) {
        return fail(422, 'VALIDATION_ERROR', 'pageSize must be from 1 to 100', { field: 'pageSize' })
      }
      const state = q.get('state')
      const kind = q.get('differenceType')
      // A proposal waits for the signed-in user when they may approve it and it is open for them.
      const mayApprove = signedIn.role !== 'BANK_STAFF'
      const all: { data: unknown[] } =
        parts[3] === 'proposals'
          ? {
              data: fixtureProposals(merchantId)
                .filter((p) => state === null || p.state === state)
                .filter((p) => q.get('awaitingMe') !== 'true' || (mayApprove && p.state === 'PROPOSED'))
                .filter((p) => q.get('open') !== 'true' || (p.lifecycle != null && p.lifecycle !== 'CLOSED'))
                .sort((x, y) => (q.get('sortBy') === 'daysOpen' ? (q.get('sortOrder') === 'ASC' ? x.daysOpen - y.daysOpen : y.daysOpen - x.daysOpen) : 0)),
            }
          : {
              data: fixtureFindings(merchantId)
                .filter((f) => state === null || f.state === state)
                .filter((f) => kind === null || f.differenceType === kind),
            }
      const totalItems = all.data.length
      return json({
        data: all.data.slice((page - 1) * pageSize, page * pageSize),
        pagination: { page, pageSize, totalItems, totalPages: Math.ceil(totalItems / pageSize) },
      })
    }

    if (parts.length === 5 && parts[3] === 'orders') {
      const order = orders.find((o) => o.orderId === parts[4])
      if (!order) return fail(404, 'NOT_FOUND', 'No such order')
      const warning = credits.booked(merchantId).find((b) => b.orderId === order.orderId) ?? null
      return json({ ...fixtureCaseOrder(merchantId, order), bookedWithoutCredit: warning, creditMatch: credits.matchOfOrder(merchantId, order.orderId) })
    }

    if (parts.length === 5 && parts[3] === 'investigations') {
      const investigation = fixtureInvestigation(merchantId, parts[4] as string)
      return investigation ? json(investigation) : fail(404, 'NOT_FOUND', 'No such investigation')
    }

    if (parts.length === 5 && parts[3] === 'proposals') {
      const proposal = fixtureProposal(merchantId, parts[4] as string)
      return proposal ? json(proposal) : fail(404, 'NOT_FOUND', 'No such proposal')
    }

    if (parts.length === 4 && parts[3] === 'audit-events') {
      const data = fixtureAuditEvents(merchantId, url.searchParams.get('subjectId') ?? '')
      return json({ data, pagination: { page: 1, pageSize: 100, totalItems: data.length, totalPages: data.length === 0 ? 0 : 1 } })
    }

    return fail(404, 'NOT_FOUND', 'No such route')
  }

  return (input, init) =>
    handle(
      input instanceof Request
        ? input
        : new Request(new URL(String(input), 'http://fixtures.local'), init),
    )
}
