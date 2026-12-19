import { createContext, useContext, useEffect } from 'react'

/**
 * What the screens read before, kept by key so that a return visit can show it at once while it is read again.
 * It lives as long as one person looks at one business in one language, and is emptied the moment any of
 * these changes or the person changes something (see `useCacheScope` and `guardSession`).
 */
export class DataCache {
  private entries = new Map<string, unknown>()

  get<T>(key: string): T | undefined {
    return this.entries.get(key) as T | undefined
  }

  set(key: string, value: unknown): void {
    this.entries.set(key, value)
  }

  clear(): void {
    this.entries.clear()
  }
}

export const DataCacheContext = createContext<DataCache | null>(null)

export function useDataCache(): DataCache | null {
  return useContext(DataCacheContext)
}

/** Empties the cache when the signed-in person, the business or the language changes. */
export function useCacheScope(cache: DataCache, scope: { userId: string | null; merchantId: string | undefined; lang: string }): void {
  const { userId, merchantId, lang } = scope
  useEffect(() => {
    cache.clear()
  }, [cache, userId, merchantId, lang])
}
