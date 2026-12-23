import { useEffect, useRef, useState } from 'react'
import { ApiError } from '../../api/client'
import { FRESH_MS, useDataCache } from '../../dataCache'
import type { ErrorCode } from '../../api/types'
import { useSwap, type Run } from '../../motion'

/** A skeleton appears this long after a call goes out (the CSS delay in index.css), and once shown stays at least MIN_SHOWN_MS. */
const SKELETON_DELAY_MS = 100
const MIN_SHOWN_MS = 300

export type Loaded<T> = { status: 'loading' } | { status: 'ready'; data: T } | { status: 'error'; code: ErrorCode }

/**
 * Runs `load` when the component appears and again whenever `load` changes (a new function means new inputs,
 * so the caller wraps it in `useCallback`). While a call is out, or when it failed, there is no data to show.
 * `retry` asks again after a failure.
 *
 * With a `key` the result is also kept in the data cache: the next visit starts from it, with no loading state,
 * and `load` still runs to refresh it quietly (a failed refresh leaves what was shown).
 *
 * An answer that replaces a placeholder, an error or kept rows comes in through the transition of the nearest block
 * that has one (src/motion.tsx), or of `swap` when the caller owns the block, so it cross-fades instead of popping in.
 *
 * With `keepPrevious`, a change of `load` (another tab, page or view) keeps the last result on show, marked `stale`,
 * until the new one is there, so the block changes once, from the old rows to the new, and never through a placeholder.
 * Kept rows are dropped after an error and after any clear of the cache (a write, a 403, another person or language):
 * a row that was decided, or may no longer be seen, is never shown from memory.
 */
export function useLoad<T>(
  load: () => Promise<T>,
  key?: string,
  options: { keepPrevious?: boolean; swap?: Run } = {},
): { state: Loaded<T>; retry: () => void; stale: boolean } {
  const cache = useDataCache()
  const nearest = useSwap()
  const run = options.swap ?? nearest
  const [attempt, setAttempt] = useState(0)
  const [done, setDone] = useState<{ load: () => Promise<T>; attempt: number; generation: number | undefined; result: Loaded<T> } | null>(null)
  const [last, setLast] = useState<{ data: T; generation: number | undefined } | null>(null)
  // Whether fresh data is on show: then an answer only refreshes it, with no transition.
  const settled = useRef(false)
  // Whether a placeholder is on show, so an answer that lands just after it appeared waits out its minimum time.
  const placeholder = useRef(false)

  useEffect(() => {
    // An entry read a moment ago is shown as it is; only a hand-made retry reads again at once.
    if (attempt === 0 && key !== undefined && (cache?.age(key) ?? Infinity) < FRESH_MS) return
    let cancelled = false
    const generation = cache?.generation
    const started = performance.now()
    // An answer that lands after the skeleton appeared but before it was on show for MIN_SHOWN_MS waits the rest, so it does not flicker.
    const hold = () => {
      const elapsed = performance.now() - started
      const until = SKELETON_DELAY_MS + MIN_SHOWN_MS
      return placeholder.current && elapsed > SKELETON_DELAY_MS && elapsed < until
        ? new Promise<void>((resolve) => setTimeout(resolve, until - elapsed))
        : null
    }
    load()
      .then((data) => {
        const show = () => {
          if (cancelled) return
          if (key !== undefined) {
            cache?.set(key, data, generation)
            cache?.markFailed(key, false)
          }
          const result: Loaded<T> = { status: 'ready', data }
          if (settled.current) setDone({ load, attempt, generation, result })
          else run(() => setDone({ load, attempt, generation, result }))
        }
        const wait = hold()
        if (wait) void wait.then(show)
        else show()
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
        const result: Loaded<T> = { status: 'error', code: e instanceof ApiError ? e.code : 'INTERNAL' }
        run(() => setDone({ load, attempt, generation, result }))
      })
    return () => {
      cancelled = true
    }
  }, [load, attempt, key, cache, run])

  const current = done !== null && done.load === load && done.attempt === attempt ? done.result : null
  const earlier = key !== undefined ? cache?.get<T>(key) : undefined
  const own: Loaded<T> = current ?? (earlier !== undefined ? { status: 'ready', data: earlier } : { status: 'loading' })

  // The last result on show, for `keepPrevious`: noted while rendering, as it is a copy of what is shown. What was read
  // before the last clear of the cache is still shown as it is, but is not kept for later.
  const generation = cache?.generation
  const ownGeneration = current ? done?.generation : generation
  if (options.keepPrevious && own.status === 'ready' && ownGeneration === generation && (last?.data !== own.data || last.generation !== generation)) setLast({ data: own.data, generation })
  else if (last !== null && (own.status === 'error' || last.generation !== generation)) setLast(null)
  const keep = !!options.keepPrevious && own.status === 'loading' && last !== null && last.generation === generation
  const state: Loaded<T> = keep ? { status: 'ready', data: last.data } : own
  useEffect(() => {
    settled.current = state.status === 'ready' && !keep
    placeholder.current = state.status === 'loading'
  })
  return { state, retry: () => setAttempt((n) => n + 1), stale: keep }
}

/** The person may not see this (403), it is not there (404), or sharing was withdrawn (consent). */
function isAccessError(e: unknown): e is ApiError {
  return e instanceof ApiError && (e.status === 403 || e.status === 404 || e.code === 'CONSENT_REQUIRED')
}
