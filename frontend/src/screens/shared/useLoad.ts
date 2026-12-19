import { useEffect, useState } from 'react'
import { ApiError } from '../../api/client'
import { useDataCache } from '../../dataCache'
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
    let cancelled = false
    load()
      .then((data) => {
        if (key !== undefined) cache?.set(key, data)
        if (!cancelled) setDone({ load, attempt, result: { status: 'ready', data } })
      })
      .catch((e: unknown) => {
        // A refresh that fails leaves what was shown; only a first read that fails is an error on the page.
        if (key !== undefined && cache?.get(key) !== undefined) return
        if (!cancelled) setDone({ load, attempt, result: { status: 'error', code: e instanceof ApiError ? e.code : 'INTERNAL' } })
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
