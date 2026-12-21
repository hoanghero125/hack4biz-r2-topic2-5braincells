// A return visit shows what was fetched before, at once, and refreshes it quietly; the cache never outlives
// the person, the business or the language it was filled for, nor a change the person made, and a late
// answer cannot write into a cache that has been emptied since the request left.
import { act, renderHook, waitFor } from '@testing-library/react'
import { createElement, type ReactNode } from 'react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { ApiError, type ApiClient } from './api/client'
import { guardSession } from './api/guard'
import { DataCache, DataCacheContext, FRESH_MS, useScopedCache } from './dataCache'
import { warm } from './screens/prefetch'
import { useLoad } from './screens/shared/useLoad'

const withCache = (cache: DataCache | null) => ({ children }: { children: ReactNode }) =>
  createElement(DataCacheContext.Provider, { value: cache }, children)

afterEach(() => vi.restoreAllMocks())

/** Moves the clock the cache reads forward, so an entry counts as older than the fresh window. */
const later = (ms: number) => {
  const now = Date.now()
  vi.spyOn(Date, 'now').mockReturnValue(now + ms)
}

describe('DataCache', () => {
  it('keeps what was stored under a key, and forgets everything on clear', () => {
    const cache = new DataCache('u1')
    cache.set('a', 1)
    expect(cache.get<number>('a')).toBe(1)
    expect(cache.get('b')).toBeUndefined()
    cache.clear()
    expect(cache.get('a')).toBeUndefined()
  })

  it('names every entry with the person it was read for', () => {
    expect(new DataCache('u1').keyOf('work:m1')).toContain('u1')
    expect(new DataCache('u1').keyOf('work:m1')).not.toBe(new DataCache('u2').keyOf('work:m1'))
  })

  it('counts a new generation at every clear, and drops a write that was started in an older one', () => {
    const cache = new DataCache('u1')
    const started = cache.generation
    cache.clear()
    expect(cache.generation).toBe(started + 1)
    expect(cache.set('a', 1, started)).toBe(false)
    expect(cache.get('a')).toBeUndefined()
    expect(cache.set('a', 2, cache.generation)).toBe(true)
  })

  it('tells the age of an entry, and forgets what is being read when it is cleared', () => {
    const cache = new DataCache('u1')
    const clock = vi.spyOn(Date, 'now').mockReturnValue(1_000)
    cache.set('a', 1)
    clock.mockReturnValue(4_000)
    expect(cache.age('a')).toBe(3000)
    expect(cache.age('b')).toBeUndefined()
    cache.inflight.add('a')
    cache.clear()
    expect(cache.inflight.size).toBe(0)
  })
})

describe('useScopedCache', () => {
  const scope = (over: Partial<{ userId: string | null; merchantId: string | undefined; lang: string }> = {}) => ({
    userId: 'u1',
    merchantId: 'm1',
    lang: 'vi',
    ...over,
  })

  it('keeps one cache while person, business and language stay the same', () => {
    const { result, rerender } = renderHook((s) => useScopedCache(s), { initialProps: scope() })
    const first = result.current
    first.set('k', 1)
    rerender(scope())
    expect(result.current).toBe(first)
    expect(result.current.get('k')).toBe(1)
  })

  it.each([
    ['the person signs out', { userId: null }],
    ['another person signs in', { userId: 'u2' }],
    ['the business changes', { merchantId: 'm2' }],
    ['the language changes', { lang: 'en' }],
  ])('gives an empty cache in the same render when %s', (_name, change) => {
    const seen: (string | undefined)[] = []
    const { rerender } = renderHook(
      (s) => {
        const cache = useScopedCache(s)
        seen.push(cache.get('k'))
        return cache
      },
      { initialProps: scope() },
    )
    // fill what the first scope holds, then change the scope: no render may read it
    const { result } = renderHook(() => useScopedCache(scope()))
    result.current.set('k', 'old')
    seen.length = 0
    rerender(scope(change))
    expect(seen.every((v) => v === undefined)).toBe(true)
  })

  it('empties the old cache when the scope changes, so a late answer cannot fill it', () => {
    const { result, rerender } = renderHook((s) => useScopedCache(s), { initialProps: scope() })
    const old = result.current
    const started = old.generation
    old.set('k', 1)
    rerender(scope({ lang: 'en' }))
    expect(result.current).not.toBe(old)
    expect(old.get('k')).toBeUndefined()
    expect(old.set('k', 2, started)).toBe(false)
  })
})

describe('guardSession tells when the person changed something', () => {
  const failing = () => Promise.reject(new ApiError(409, 'INVALID_STATE', 'no'))
  const client = {
    getOrders: () => Promise.resolve({}),
    postDetermination: () => Promise.resolve({}),
    postApproval: failing,
  } as unknown as ApiClient

  it('calls onWrite after a write went through, not after a read and not after a failed write', async () => {
    const onWrite = vi.fn()
    const guarded = guardSession(client, () => undefined, onWrite)
    await guarded.getOrders('m', {} as never)
    expect(onWrite).not.toHaveBeenCalled()
    await expect(guarded.postApproval('m', 'p', {} as never)).rejects.toThrow()
    expect(onWrite).not.toHaveBeenCalled()
    await guarded.postDetermination('m', 'f', {} as never)
    expect(onWrite).toHaveBeenCalledTimes(1)
  })
})

describe('useLoad with a cache key', () => {
  it('shows the earlier result on the first render of a return visit, then the fresh one, with no loading in between', async () => {
    const cache = new DataCache('u1')
    const wrapper = withCache(cache)
    let n = 0
    const load = () => Promise.resolve(++n)
    const first = renderHook(() => useLoad(load, 'k'), { wrapper })
    expect(first.result.current.state.status).toBe('loading')
    await waitFor(() => expect(first.result.current.state).toEqual({ status: 'ready', data: 1 }))
    first.unmount()

    later(FRESH_MS + 1000)
    const seen: string[] = []
    const second = renderHook(
      () => {
        const r = useLoad(load, 'k')
        seen.push(r.state.status === 'ready' ? `ready:${r.state.data}` : r.state.status)
        return r
      },
      { wrapper },
    )
    expect(second.result.current.state).toEqual({ status: 'ready', data: 1 })
    await waitFor(() => expect(second.result.current.state).toEqual({ status: 'ready', data: 2 }))
    expect(seen).not.toContain('loading')
    expect(cache.get('k')).toBe(2)
  })

  it('does not read again while the earlier result is younger than ten seconds', async () => {
    const cache = new DataCache('u1')
    cache.set('k', 'recent')
    const load = vi.fn(() => Promise.resolve('new'))
    const r = renderHook(() => useLoad(load, 'k'), { wrapper: withCache(cache) })
    await act(async () => undefined)
    expect(load).not.toHaveBeenCalled()
    expect(r.result.current.state).toEqual({ status: 'ready', data: 'recent' })
    // asking again by hand still reads
    act(() => r.result.current.retry())
    await waitFor(() => expect(load).toHaveBeenCalledTimes(1))
  })

  it('keeps the earlier result and notes the failure when the quiet refresh fails on the network or the server', async () => {
    for (const failure of [new ApiError(500, 'INTERNAL', 'x'), new TypeError('offline')]) {
      const cache = new DataCache('u1')
      cache.set('k', 'old')
      later(FRESH_MS + 1000)
      const load = vi.fn(() => Promise.reject(failure))
      const r = renderHook(() => useLoad(load, 'k'), { wrapper: withCache(cache) })
      await waitFor(() => expect(load).toHaveBeenCalled())
      await act(async () => undefined)
      expect(r.result.current.state).toEqual({ status: 'ready', data: 'old' })
      expect(cache.failed.size).toBe(1)
      vi.restoreAllMocks()
    }
  })

  it('drops the entry and shows the error when the refresh finds the page gone or forbidden (404, consent)', async () => {
    for (const failure of [new ApiError(404, 'NOT_FOUND', 'x'), new ApiError(403, 'CONSENT_REQUIRED', 'x')]) {
      const cache = new DataCache('u1')
      cache.set('k', 'old')
      cache.set('other', 'kept-unless-403')
      later(FRESH_MS + 1000)
      const load = () => Promise.reject(failure)
      const r = renderHook(() => useLoad(load, 'k'), { wrapper: withCache(cache) })
      await waitFor(() => expect(r.result.current.state.status).toBe('error'))
      expect(cache.get('k')).toBeUndefined()
      vi.restoreAllMocks()
    }
  })

  it('clears the whole cache on a 403 and shows the error', async () => {
    const cache = new DataCache('u1')
    cache.set('k', 'old')
    cache.set('other', 'also gone')
    later(FRESH_MS + 1000)
    const load = () => Promise.reject(new ApiError(403, 'FORBIDDEN_MERCHANT', 'x'))
    const r = renderHook(() => useLoad(load, 'k'), { wrapper: withCache(cache) })
    await waitFor(() => expect(r.result.current.state.status).toBe('error'))
    expect(cache.get('k')).toBeUndefined()
    expect(cache.get('other')).toBeUndefined()
  })

  it('a 404 leaves the other entries alone', async () => {
    const cache = new DataCache('u1')
    cache.set('k', 'old')
    cache.set('other', 'stays')
    later(FRESH_MS + 1000)
    const load = () => Promise.reject(new ApiError(404, 'NOT_FOUND', 'x'))
    const r = renderHook(() => useLoad(load, 'k'), { wrapper: withCache(cache) })
    await waitFor(() => expect(r.result.current.state.status).toBe('error'))
    expect(cache.get('other')).toBe('stays')
  })

  it('a refusal that arrives after the person left the page still removes the entry (404) or empties the cache (403)', async () => {
    for (const [status, code, otherStays] of [[404, 'NOT_FOUND', true], [403, 'FORBIDDEN_MERCHANT', false]] as const) {
      const cache = new DataCache('u1')
      cache.set('k', 'old')
      cache.set('other', 'x')
      later(FRESH_MS + 1000)
      let reject: (e: unknown) => void = () => undefined
      const load = () => new Promise<string>((_, r) => (reject = r))
      const r = renderHook(() => useLoad(load, 'k'), { wrapper: withCache(cache) })
      r.unmount()
      reject(new ApiError(status, code, 'x'))
      await act(async () => undefined)
      expect(cache.get('k'), `entry after ${status}`).toBeUndefined()
      expect(cache.get('other') !== undefined, `other entry after ${status}`).toBe(otherStays)
      vi.restoreAllMocks()
    }
  })

  it('a load that resolves after the screen left and the cache was cleared leaves the cache empty', async () => {
    const cache = new DataCache('u1')
    let resolve: (v: string) => void = () => undefined
    const load = () => new Promise<string>((r) => (resolve = r))
    const r = renderHook(() => useLoad(load, 'k'), { wrapper: withCache(cache) })
    r.unmount()
    cache.clear()
    resolve('late')
    await act(async () => undefined)
    expect(cache.get('k')).toBeUndefined()
  })

  it('a load that resolves after a clear, with its screen still there, does not fill the cache either', async () => {
    const cache = new DataCache('u1')
    let resolve: (v: string) => void = () => undefined
    const load = () => new Promise<string>((r) => (resolve = r))
    renderHook(() => useLoad(load, 'k'), { wrapper: withCache(cache) })
    cache.clear()
    resolve('late')
    await act(async () => undefined)
    expect(cache.get('k')).toBeUndefined()
  })

  it('without a key, or without a cache, every visit starts with loading as before', async () => {
    const cache = new DataCache('u1')
    cache.set('k', 'old')
    const load = () => Promise.resolve('new')
    const noKey = renderHook(() => useLoad(load), { wrapper: withCache(cache) })
    expect(noKey.result.current.state.status).toBe('loading')
    const noCache = renderHook(() => useLoad(load, 'k'), { wrapper: withCache(null) })
    expect(noCache.result.current.state.status).toBe('loading')
    await waitFor(() => expect(noKey.result.current.state.status).toBe('ready'))
  })
})

describe('warm (a hover on a side bar entry)', () => {
  const page = { data: [], pagination: { page: 1, pageSize: 25, totalItems: 0, totalPages: 1 } }
  const fakeClient = () => {
    const fns = {
      getOverview: vi.fn((): Promise<unknown> => Promise.resolve({ merchantId: 'm1' })),
      getFindings: vi.fn((): Promise<unknown> => Promise.resolve(page)),
      getMeasures: vi.fn((): Promise<unknown> => Promise.resolve({ rows: [] })),
      getProposals: vi.fn((): Promise<unknown> => Promise.resolve(page)),
      getOrders: vi.fn((): Promise<unknown> => Promise.resolve(page)),
      getRootCauses: vi.fn((): Promise<unknown> => Promise.resolve({ data: [] })),
    }
    return { client: fns as unknown as ApiClient, fns }
  }

  it('reads only the first data of Overview, To do and Channel analysis', async () => {
    const { client, fns } = fakeClient()
    const cache = new DataCache('u1')
    warm(client, cache, 'm1', 'overview')
    warm(client, cache, 'm1', 'work')
    warm(client, cache, 'm1', 'channels')
    await act(async () => undefined)
    expect(fns.getOverview).toHaveBeenCalledTimes(1)
    expect(fns.getMeasures).toHaveBeenCalledTimes(1)
    for (const [, query] of fns.getFindings.mock.calls as unknown as [string, { page?: number }][]) expect(query.page ?? 1).toBe(1)
    expect(cache.get('overview:m1')).toBeDefined()
  })

  it('never starts the long walks: Proposals and On the way read nothing', async () => {
    const { client, fns } = fakeClient()
    warm(client, new DataCache('u1'), 'm1', 'proposals')
    warm(client, new DataCache('u1'), 'm1', 'watching')
    await act(async () => undefined)
    expect(fns.getProposals).not.toHaveBeenCalled()
    expect(fns.getOrders).not.toHaveBeenCalled()
    expect(fns.getFindings).not.toHaveBeenCalled()
  })

  it('skips a page whose entry is younger than ten seconds', async () => {
    const { client, fns } = fakeClient()
    const cache = new DataCache('u1')
    cache.set('overview:m1', { merchantId: 'm1' })
    warm(client, cache, 'm1', 'overview')
    await act(async () => undefined)
    expect(fns.getOverview).not.toHaveBeenCalled()
  })

  it('reads a page once at a time', async () => {
    const { client, fns } = fakeClient()
    const cache = new DataCache('u1')
    warm(client, cache, 'm1', 'overview')
    warm(client, cache, 'm1', 'overview')
    await act(async () => undefined)
    expect(fns.getOverview).toHaveBeenCalledTimes(1)
  })

  it('writes nothing when the cache was emptied while the read was out', async () => {
    const { client, fns } = fakeClient()
    let resolve: (v: unknown) => void = () => undefined
    fns.getOverview.mockImplementation(() => new Promise((r) => (resolve = r)))
    const cache = new DataCache('u1')
    warm(client, cache, 'm1', 'overview')
    cache.clear()
    resolve({ merchantId: 'm1', old: true })
    await act(async () => undefined)
    expect(cache.get('overview:m1')).toBeUndefined()
  })

  it('does not bring an old list back after a write by the person', async () => {
    const { client, fns } = fakeClient()
    let resolve: (v: unknown) => void = () => undefined
    fns.getFindings.mockImplementation(() => new Promise((r) => (resolve = r)))
    const cache = new DataCache('u1')
    warm(client, cache, 'm1', 'work')
    cache.clear() // what a successful determination or approval does
    resolve(page)
    await act(async () => undefined)
    expect(cache.get('work:m1:ALL:1')).toBeUndefined()
  })
})
