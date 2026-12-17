import { useEffect, useState } from 'react'
import { ApiError } from '../../api/client'
import type { ErrorCode } from '../../api/types'

export type Loaded<T> = { status: 'loading' } | { status: 'ready'; data: T } | { status: 'error'; code: ErrorCode }

/**
 * Runs `load` when the component appears and again whenever `load` changes (a new function means new inputs,
 * so the caller wraps it in `useCallback`). While a call is out, or when it failed, there is no data to show.
 * `retry` asks again after a failure.
 */
export function useLoad<T>(load: () => Promise<T>): { state: Loaded<T>; retry: () => void } {
  const [attempt, setAttempt] = useState(0)
  const [done, setDone] = useState<{ load: () => Promise<T>; attempt: number; result: Loaded<T> } | null>(null)

  useEffect(() => {
    let cancelled = false
    load()
      .then((data) => !cancelled && setDone({ load, attempt, result: { status: 'ready', data } }))
      .catch((e: unknown) => !cancelled && setDone({ load, attempt, result: { status: 'error', code: e instanceof ApiError ? e.code : 'INTERNAL' } }))
    return () => {
      cancelled = true
    }
  }, [load, attempt])

  const current = done !== null && done.load === load && done.attempt === attempt ? done.result : null
  return { state: current ?? { status: 'loading' }, retry: () => setAttempt((n) => n + 1) }
}
