import { useEffect, useState } from 'react'
import { ApiError } from '../../api/client'
import { FRESH_MS, useDataCache } from '../../dataCache'
import type { ErrorCode } from '../../api/types'

export type Loaded<T> = { status: 'loading' } | { status: 'ready'; data: T } | { status: 'error'; code: ErrorCode }

/**
 * Runs `load` when the component appears and again whenever `load` changes (a new function means new inputs,
 * so the caller wraps it in `useCallback`). While a call is out, or when it failed, there is no data to show.
 * `retry` asks again after a failure.
 *
 * With a `key` the result is also kept in the data cache: the next visit starts from it, with no loading state,
 * and `load` still runs to refresh it quietly (a failed refresh leaves what was shown).
 */
export function useLoad<T>(load: () => Promise<T>, key?: string): { state: Loaded<T>; retry: () => void } {
  const cache = useDataCache()
  const [attempt, setAttempt] = useState(0)
  const [done, setDone] = useState<{ load: () => Promise<T>; attempt: number; result: Loaded<T> } | null>(null)

  useEffect(() => {
    // An entry read a moment ago is shown as it is; only a hand-made retry reads again at once.
    if (attempt === 0 && key !== undefined && (cache?.age(key) ?? Infinity) < FRESH_MS) return
    let cancelled = false
    const generation = cache?.generation
    load()
      .then((data) => {
        if (cancelled) return
        if (key !== undefined) {
          cache?.set(key, data, generation)
          cache?.markFailed(key, false)
        }
        setDone({ load, attempt, result: { status: 'ready', data } })
      })
      .catch((e: unknown) => {
        if (key !== undefined && cache && isAccessError(e)) {
          // What the person may no longer see is not shown from memory: drop it, and on a 403 everything else too.
          // This holds even when the answer comes after the person left the page.
          cache.delete(key)
          if (e.status === 403) cache.clear()
        }
        if (cancelled) return
        if (key !== undefined && cache && !isAccessError(e) && cache.get(key) !== undefined) {
          // The network or the server failed: what was shown stays, and the page says it is not fresh.
          cache.markFailed(key, true)
          return
        }
        setDone({ load, attempt, result: { status: 'error', code: e instanceof ApiError ? e.code : 'INTERNAL' } })
      })
    return () => {
      cancelled = true
    }
  }, [load, attempt, key, cache])

  const current = done !== null && done.load === load && done.attempt === attempt ? done.result : null
  const earlier = key !== undefined ? cache?.get<T>(key) : undefined
  const state: Loaded<T> = current ?? (earlier !== undefined ? { status: 'ready', data: earlier } : { status: 'loading' })
  return { state, retry: () => setAttempt((n) => n + 1) }
}

/** The person may not see this (403), it is not there (404), or sharing was withdrawn (consent). */
function isAccessError(e: unknown): e is ApiError {
  return e instanceof ApiError && (e.status === 403 || e.status === 404 || e.code === 'CONSENT_REQUIRED')
}
