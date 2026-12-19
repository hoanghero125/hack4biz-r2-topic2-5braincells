import { createContext, useContext, useEffect, useMemo, useSyncExternalStore } from 'react'

/** An entry younger than this is shown as it is and not read again when its screen opens. */
export const FRESH_MS = 10_000

/**
 * What the screens read before, kept by key so that a return visit can show it at once while it is read again.
 * Every entry is named with the person it was read for. The cache is emptied the moment the person, the business
 * or the language changes, and when the person changes something; every clear starts a new generation, and a
 * write that was started in an older one is dropped, so a late answer cannot bring back what was cleared.
 */
export class DataCache {
  private entries = new Map<string, { value: unknown; at: number }>()
  private listeners = new Set<() => void>()
  private failures: ReadonlySet<string> = new Set()
  generation = 0
  /** Keys being read ahead of a visit; forgotten when the cache is cleared. */
  readonly inflight = new Set<string>()

  constructor(private readonly userId: string | null) {}

  keyOf(key: string): string {
    return `${this.userId ?? ''}|${key}`
  }

  get<T>(key: string): T | undefined {
    return this.entries.get(this.keyOf(key))?.value as T | undefined
  }

  /** Milliseconds since the entry was written; undefined when there is none. */
  age(key: string): number | undefined {
    const entry = this.entries.get(this.keyOf(key))
    return entry ? Date.now() - entry.at : undefined
  }

  /** Stores `value`; returns false, storing nothing, when `generation` is not the current one. */
  set(key: string, value: unknown, generation: number = this.generation): boolean {
    if (generation !== this.generation) return false
    this.entries.set(this.keyOf(key), { value, at: Date.now() })
    return true
  }

  delete(key: string): void {
    this.entries.delete(this.keyOf(key))
  }

  clear(): void {
    this.generation += 1
    this.entries.clear()
    this.inflight.clear()
    this.setFailures(new Set())
  }

  /** Keys whose quiet refresh failed while their earlier data stayed on screen. */
  get failed(): ReadonlySet<string> {
    return this.failures
  }

  markFailed(key: string, failed: boolean): void {
    if (this.failures.has(key) === failed) return
    const next = new Set(this.failures)
    if (failed) next.add(key)
    else next.delete(key)
    this.setFailures(next)
  }

  forgetFailures(): void {
    if (this.failures.size > 0) this.setFailures(new Set())
  }

  subscribe = (listener: () => void): (() => void) => {
    this.listeners.add(listener)
    return () => this.listeners.delete(listener)
  }

  snapshot = (): ReadonlySet<string> => this.failures

  private setFailures(next: ReadonlySet<string>): void {
    this.failures = next
    for (const listener of this.listeners) listener()
  }
}

let active: DataCache | null = null

/** Empties the cache in use, if there is one: what a write by the person, or a page back from memory, calls for. */
export function clearActiveCache(): void {
  active?.clear()
}

export const DataCacheContext = createContext<DataCache | null>(null)

export function useDataCache(): DataCache | null {
  return useContext(DataCacheContext)
}

/**
 * The cache of one person looking at one business in one language: when any of the three changes, this render
 * already gets a new, empty cache (so nothing of the old scope is read for even one render), and the old one is emptied.
 */
export function useScopedCache(scope: { userId: string | null; merchantId: string | undefined; lang: string }): DataCache {
  const { userId, merchantId, lang } = scope
  // eslint-disable-next-line react-hooks/exhaustive-deps -- a new scope is a new cache
  const cache = useMemo(() => new DataCache(userId), [userId, merchantId, lang])
  useEffect(() => {
    active = cache
    return () => {
      if (active === cache) active = null
      cache.clear()
    }
  }, [cache])
  return cache
}

/** True while at least one quiet refresh failed and left its earlier data on the page. */
export function useRefreshFailed(): boolean {
  const cache = useDataCache()
  const subscribe = useMemo(() => (cache ? cache.subscribe : () => () => undefined), [cache])
  const size = useSyncExternalStore(subscribe, () => (cache ? cache.snapshot() : EMPTY)).size
  return size > 0
}
const EMPTY: ReadonlySet<string> = new Set()
