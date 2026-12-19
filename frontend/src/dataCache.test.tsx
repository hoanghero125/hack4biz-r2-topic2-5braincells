// A return visit shows what was fetched before, at once, and refreshes it quietly; the cache never outlives
// the person, the business or the language it was filled for, nor a change the person made.
import { act, renderHook, waitFor } from '@testing-library/react'
import { createElement, type ReactNode } from 'react'
import { describe, expect, it, vi } from 'vitest'
import { ApiError, type ApiClient } from './api/client'
import { guardSession } from './api/guard'
import { DataCache, DataCacheContext, useCacheScope } from './dataCache'
import { useLoad } from './screens/shared/useLoad'

const withCache = (cache: DataCache | null) => ({ children }: { children: ReactNode }) =>
  createElement(DataCacheContext.Provider, { value: cache }, children)

describe('DataCache', () => {
  it('keeps what was stored under a key, and forgets everything on clear', () => {
    const cache = new DataCache()
    cache.set('a', 1)
    expect(cache.get<number>('a')).toBe(1)
    expect(cache.get('b')).toBeUndefined()
    cache.clear()
    expect(cache.get('a')).toBeUndefined()
  })
})

describe('useCacheScope', () => {
  const scope = (over: Partial<{ userId: string | null; merchantId: string | undefined; lang: string }> = {}) => ({
    userId: 'u1',
    merchantId: 'm1',
    lang: 'vi',
    ...over,
  })

  it('keeps the cache while person, business and language stay the same', () => {
    const cache = new DataCache()
    const { rerender } = renderHook((s) => useCacheScope(cache, s), { initialProps: scope() })
    cache.set('k', 1)
    rerender(scope())
    expect(cache.get('k')).toBe(1)
  })

  it.each([
    ['the person signs out', { userId: null }],
    ['another person signs in', { userId: 'u2' }],
    ['the business changes', { merchantId: 'm2' }],
    ['the language changes', { lang: 'en' }],
  ])('empties the cache when %s', (_name, change) => {
    const cache = new DataCache()
    const { rerender } = renderHook((s) => useCacheScope(cache, s), { initialProps: scope() })
    cache.set('k', 1)
    rerender(scope(change))
    expect(cache.get('k')).toBeUndefined()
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
    const cache = new DataCache()
    const wrapper = withCache(cache)
    let n = 0
    const load = () => Promise.resolve(++n)
    const first = renderHook(() => useLoad(load, 'k'), { wrapper })
    expect(first.result.current.state.status).toBe('loading')
    await waitFor(() => expect(first.result.current.state).toEqual({ status: 'ready', data: 1 }))
    first.unmount()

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

  it('keeps the earlier result when the quiet refresh fails', async () => {
    const cache = new DataCache()
    cache.set('k', 'old')
    const load = vi.fn(() => Promise.reject(new ApiError(500, 'INTERNAL', 'x')))
    const r = renderHook(() => useLoad(load, 'k'), { wrapper: withCache(cache) })
    await act(async () => undefined)
    expect(load).toHaveBeenCalled()
    expect(r.result.current.state).toEqual({ status: 'ready', data: 'old' })
  })

  it('without a key, or without a cache, every visit starts with loading as before', async () => {
    const cache = new DataCache()
    cache.set('k', 'old')
    const load = () => Promise.resolve('new')
    const noKey = renderHook(() => useLoad(load), { wrapper: withCache(cache) })
    expect(noKey.result.current.state.status).toBe('loading')
    const noCache = renderHook(() => useLoad(load, 'k'), { wrapper: withCache(null) })
    expect(noCache.result.current.state.status).toBe('loading')
    await waitFor(() => expect(noKey.result.current.state.status).toBe('ready'))
  })
})
