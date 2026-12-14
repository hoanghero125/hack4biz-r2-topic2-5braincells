import {
  ERROR_CODES,
  type DataList,
  type DemoUser,
  type ErrorBody,
  type ErrorCode,
  type Merchant,
  type Meta,
  type OrderDetail,
  type OrdersQuery,
  type OrderSummary,
  type Paginated,
} from './types'

/** Every non-2xx answer, a network failure and an unreadable body end up as this. */
export class ApiError extends Error {
  readonly status: number
  readonly code: ErrorCode
  readonly details: unknown

  constructor(status: number, code: ErrorCode, message: string, details: unknown = null) {
    super(message)
    this.name = 'ApiError'
    this.status = status
    this.code = code
    this.details = details
  }
}

export interface ApiClient {
  getMeta(): Promise<Meta>
  getDemoUsers(): Promise<DataList<DemoUser>>
  getSession(): Promise<DemoUser>
  signIn(userId: string): Promise<DemoUser>
  signOut(): Promise<void>
  getMerchants(): Promise<DataList<Merchant>>
  getOrders(merchantId: string, query: OrdersQuery): Promise<Paginated<OrderSummary>>
  getOrder(merchantId: string, orderId: string): Promise<OrderDetail>
}

function isErrorBody(value: unknown): value is ErrorBody {
  if (typeof value !== 'object' || value === null || !('error' in value)) return false
  const error = (value as { error: unknown }).error
  return (
    typeof error === 'object' &&
    error !== null &&
    typeof (error as { code?: unknown }).code === 'string' &&
    typeof (error as { message?: unknown }).message === 'string'
  )
}

const seg = encodeURIComponent

/** The only module that calls `fetch`. */
export function createApiClient(fetchImpl: typeof fetch = fetch): ApiClient {
  async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
    let response: Response
    try {
      response = await fetchImpl(`/api${path}`, { ...init, credentials: 'same-origin' })
    } catch {
      throw new ApiError(0, 'INTERNAL', 'Network request failed')
    }

    if (response.status === 204) return undefined as T

    const text = await response.text()
    let body: unknown
    try {
      body = JSON.parse(text)
    } catch {
      body = undefined
    }

    if (!response.ok) {
      if (isErrorBody(body)) {
        const { code, message, details } = body.error
        const known = (ERROR_CODES as readonly string[]).includes(code)
        throw new ApiError(response.status, known ? code : 'INTERNAL', message, details ?? null)
      }
      throw new ApiError(response.status, 'INTERNAL', 'Unexpected response from the server')
    }
    if (body === undefined) {
      throw new ApiError(response.status, 'INTERNAL', 'Unreadable response from the server')
    }
    return body as T
  }

  return {
    getMeta: () => request<Meta>('/meta'),
    getDemoUsers: () => request<DataList<DemoUser>>('/demo-users'),
    getSession: () => request<DemoUser>('/session'),
    signIn: (userId) =>
      request<DemoUser>('/session', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ userId }),
      }),
    signOut: () => request<void>('/session', { method: 'DELETE' }),
    getMerchants: () => request<DataList<Merchant>>('/merchants'),
    getOrders: (merchantId, query) => {
      const params = new URLSearchParams()
      for (const [key, value] of Object.entries(query)) {
        if (value !== undefined) params.set(key, String(value))
      }
      const qs = params.toString()
      return request<Paginated<OrderSummary>>(
        `/merchants/${seg(merchantId)}/orders${qs ? `?${qs}` : ''}`,
      )
    },
    getOrder: (merchantId, orderId) =>
      request<OrderDetail>(`/merchants/${seg(merchantId)}/orders/${seg(orderId)}`),
  }
}
