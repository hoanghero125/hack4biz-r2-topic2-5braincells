import { describe, expect, it, vi } from 'vitest'
import { ApiError, createApiClient } from './client'

function jsonResponse(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { 'Content-Type': 'application/json' },
  })
}

describe('createApiClient requests', () => {
  it('calls same-origin relative URLs with credentials and parses the body', async () => {
    const fetchImpl = vi.fn(async () => jsonResponse({ data: [] }))
    const client = createApiClient(fetchImpl as unknown as typeof fetch)

    expect(await client.getDemoUsers()).toEqual({ data: [] })

    const [url, init] = fetchImpl.mock.calls[0] as unknown as [string, RequestInit]
    expect(url).toBe('/api/demo-users')
    expect(init.credentials).toBe('same-origin')
  })

  it('encodes path segments', async () => {
    const fetchImpl = vi.fn(async () => jsonResponse({}))
    const client = createApiClient(fetchImpl as unknown as typeof fetch)

    await client.getOrder('a/b c', 'x?y#z')

    const [url] = fetchImpl.mock.calls[0] as unknown as [string]
    expect(url).toBe('/api/merchants/a%2Fb%20c/orders/x%3Fy%23z')
  })

  it('puts only the given order filters in the query string', async () => {
    const fetchImpl = vi.fn(async () => jsonResponse({ data: [], pagination: {} }))
    const client = createApiClient(fetchImpl as unknown as typeof fetch)

    await client.getOrders('m1', {
      channel: 'WEB',
      isException: false,
      page: 2,
      pageSize: 50,
      sortBy: 'contractualNetVnd',
      sortOrder: 'desc',
    })

    const [url] = fetchImpl.mock.calls[0] as unknown as [string]
    const parsed = new URL(url, 'http://x')
    expect(parsed.pathname).toBe('/api/merchants/m1/orders')
    expect(Object.fromEntries(parsed.searchParams)).toEqual({
      channel: 'WEB',
      isException: 'false',
      page: '2',
      pageSize: '50',
      sortBy: 'contractualNetVnd',
      sortOrder: 'desc',
    })
  })

  it('sends no query string for an empty query', async () => {
    const fetchImpl = vi.fn(async () => jsonResponse({ data: [], pagination: {} }))
    const client = createApiClient(fetchImpl as unknown as typeof fetch)

    await client.getOrders('m1', {})

    const [url] = fetchImpl.mock.calls[0] as unknown as [string]
    expect(url).toBe('/api/merchants/m1/orders')
  })

  it('signs in with a JSON body and signs out with DELETE', async () => {
    const fetchImpl = vi.fn(async (_url: string, init?: RequestInit) =>
      init?.method === 'DELETE' ? new Response(null, { status: 204 }) : jsonResponse({ userId: 'u' }),
    )
    const client = createApiClient(fetchImpl as unknown as typeof fetch)

    await client.signIn('u')
    await expect(client.signOut()).resolves.toBeUndefined()

    const [signInUrl, signInInit] = fetchImpl.mock.calls[0] as unknown as [string, RequestInit]
    expect(signInUrl).toBe('/api/session')
    expect(signInInit.method).toBe('POST')
    expect(JSON.parse(signInInit.body as string)).toEqual({ userId: 'u' })
    const [, signOutInit] = fetchImpl.mock.calls[1] as unknown as [string, RequestInit]
    expect(signOutInit.method).toBe('DELETE')
  })
})

describe('createApiClient errors', () => {
  it('throws ApiError with the fields of the error shape', async () => {
    const fetchImpl = async () =>
      jsonResponse({ error: { code: 'NOT_FOUND', message: 'No such order', details: { id: 1 } } }, 404)
    const client = createApiClient(fetchImpl as unknown as typeof fetch)

    const error = await client.getOrder('m', 'o').catch((e: unknown) => e)

    expect(error).toBeInstanceOf(ApiError)
    expect(error).toMatchObject({
      status: 404,
      code: 'NOT_FOUND',
      message: 'No such order',
      details: { id: 1 },
    })
  })

  it('throws ApiError INTERNAL for a non-JSON error body', async () => {
    const fetchImpl = async () => new Response('<html>Bad gateway</html>', { status: 502 })
    const client = createApiClient(fetchImpl as unknown as typeof fetch)

    const error = await client.getMeta().catch((e: unknown) => e)

    expect(error).toBeInstanceOf(ApiError)
    expect(error).toMatchObject({ status: 502, code: 'INTERNAL' })
  })

  it('throws ApiError INTERNAL for a JSON error body of the wrong shape', async () => {
    const fetchImpl = async () => jsonResponse({ detail: 'oops' }, 500)
    const client = createApiClient(fetchImpl as unknown as typeof fetch)

    await expect(client.getMeta()).rejects.toMatchObject({ status: 500, code: 'INTERNAL' })
  })

  it('maps an error code it does not know to INTERNAL, including prototype names', async () => {
    for (const code of ['NEW_CODE', '__proto__', 'toString']) {
      const fetchImpl = async () => jsonResponse({ error: { code, message: 'x', details: null } }, 500)
      const client = createApiClient(fetchImpl as unknown as typeof fetch)
      await expect(client.getMeta()).rejects.toMatchObject({ status: 500, code: 'INTERNAL' })
    }
  })

  it('throws ApiError INTERNAL with status 0 on a network failure', async () => {
    const fetchImpl = async () => {
      throw new TypeError('Failed to fetch')
    }
    const client = createApiClient(fetchImpl as unknown as typeof fetch)

    const error = await client.getMeta().catch((e: unknown) => e)

    expect(error).toBeInstanceOf(ApiError)
    expect(error).toMatchObject({ status: 0, code: 'INTERNAL' })
  })

  it('throws ApiError INTERNAL when a 2xx body is not JSON', async () => {
    const fetchImpl = async () => new Response('not json', { status: 200 })
    const client = createApiClient(fetchImpl as unknown as typeof fetch)

    await expect(client.getMeta()).rejects.toMatchObject({ code: 'INTERNAL' })
  })
})
