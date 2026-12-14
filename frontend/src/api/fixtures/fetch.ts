import { fixtureMerchants, fixtureMeta, fixtureOrderDetails, fixtureRootCauses, fixtureUsers, toSummary } from './data'
import type { DemoUser, ErrorCode, ErrorResponse, OrderSortBy, OrderSummary, SortOrder } from '../types'

// Typed against the contract, so a sort value the contract adds or drops fails the type check.
const SORT_KEYS: Record<OrderSortBy, true> = { orderTime: true, expectedPayoutDate: true, contractualNetVnd: true, exposureVnd: true }
const SORT_ORDERS: Record<SortOrder, true> = { ASC: true, DESC: true }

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

    if (method !== 'GET') return fail(404, 'NOT_FOUND', 'No such route')

    const parts = path.split('/').filter(Boolean).map(decodeURIComponent)
    if (path === '/api/reference/root-causes') {
      return signedIn ? json({ data: fixtureRootCauses }) : fail(401, 'NOT_SIGNED_IN', 'Not signed in')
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
      const key = sortBy as OrderSortBy
      const sign = sortOrder === 'ASC' ? 1 : -1
      const rows: OrderSummary[] = orders
        .map(toSummary)
        .filter((o) => channel === null || o.channel === channel)
        .filter((o) => provider === null || o.provider === provider)
        .filter((o) => isException === null || o.isException === (isException === 'true'))
        .sort((a, b) => {
          const av = a[key]
          const bv = b[key]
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

    if (parts.length === 5 && parts[3] === 'orders') {
      const order = orders.find((o) => o.orderId === parts[4])
      return order ? json(order) : fail(404, 'NOT_FOUND', 'No such order')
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
