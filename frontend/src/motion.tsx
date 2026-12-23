import { createContext, useCallback, useContext, useEffect, useRef, useState, type ReactNode, type RefObject } from 'react'
import { flushSync } from 'react-dom'

/**
 * How content changes on screen. A change inside a page (a tab, a sort, a filter, rows that arrive, a decision) runs
 * as a view transition scoped to the block that changes: the block cross-fades from how it looked to how it looks
 * after, and its frame eases to its new size (see "In-page changes" in index.css). The rest of the page stays as it
 * is and stays usable, and the page-level transition between screens is never interrupted by it.
 *
 * Where the browser cannot scope a transition to an element, or the reader asked for less motion, the change is
 * simply made.
 */

/** `rise`: a panel that replaces another (a tab). It cross-fades in place like `fade`, so the card around it stays still. */
export type SwapKind = 'fade' | 'rise'
export type Run = (update: () => void, kind?: SwapKind) => void

type Scoped = HTMLElement & {
  startViewTransition?: (options: { update: () => void; types?: string[] }) => { ready: Promise<void>; finished: Promise<void> }
}

export function reducedMotion(): boolean {
  return typeof window.matchMedia === 'function' && window.matchMedia('(prefers-reduced-motion: reduce)').matches
}

// Updates asked for while the transition of their block has not yet captured how it looks: they join that one, so
// answers that arrive together change the block once.
const waiting = new WeakMap<HTMLElement, (() => void)[]>()

/** Makes `update` (a React state change) inside a transition of `scope`, or at once when there is none to run. */
export function swap(scope: HTMLElement | null, update: () => void, kind: SwapKind = 'fade'): void {
  const el = scope as Scoped | null
  // A sheet over the screen inside the block (a panel below its width) is not drawn in the block's box: a transition of
  // the block would draw it in the wrong place, so the change is made at once.
  const sheet = el?.querySelector?.('[aria-modal="true"]:not(dialog)')
  if (!el?.isConnected || typeof el.startViewTransition !== 'function' || reducedMotion() || sheet) {
    update()
    return
  }
  const queued = waiting.get(el)
  if (queued) {
    queued.push(update)
    return
  }
  const batch = [update]
  waiting.set(el, batch)
  const transition = el.startViewTransition({
    update: () => {
      waiting.delete(el)
      flushSync(() => batch.forEach((change) => change()))
    },
    types: [kind],
  })
  // A newer change of the same block ends this one early; that is not an error.
  transition.ready.catch(() => undefined)
  transition.finished.catch(() => undefined)
}

const SwapContext = createContext<Run>((update) => update())

/** The way to change content in the nearest block that transitions; outside any, the change is made at once. */
export function useSwap(): Run {
  return useContext(SwapContext)
}

/** A block of one's own that transitions: put the ref on it and make its changes through the function. */
export function useSwapScope<T extends HTMLElement = HTMLDivElement>(): readonly [RefObject<T | null>, Run] {
  const ref = useRef<T>(null)
  const run = useCallback<Run>((update, kind) => swap(ref.current, update, kind), [])
  return [ref, run] as const
}

/** Gives the blocks inside `children` the transition of a block made with `useSwapScope`. */
export function SwapProvider({ run, children }: { run: Run; children: ReactNode }) {
  return <SwapContext value={run}>{children}</SwapContext>
}

/** A block that transitions as a whole, for the changes made inside it (rows that arrive, a decision). */
export function Swap({ className, children }: { className?: string; children: ReactNode }) {
  const [ref, run] = useSwapScope()
  return (
    <div ref={ref} className={className}>
      <SwapContext value={run}>{children}</SwapContext>
    </div>
  )
}

/**
 * A change of the whole window (signing in or out, a sheet that leaves): the old window cross-fades into the new one.
 * The page-level transition between screens uses the same document transition; this one is never started while the
 * reader asked for less motion.
 */
export function swapWindow(update: () => void): void {
  const start = document.startViewTransition as ((options: { update: () => void; types?: string[] }) => ViewTransition) | undefined
  if (typeof start !== 'function' || reducedMotion()) {
    update()
    return
  }
  const transition = start.call(document, { update: () => flushSync(update), types: ['window'] })
  transition.ready.catch(() => undefined)
  transition.finished.catch(() => undefined)
}

/**
 * A block shown and hidden by a button (`aria-expanded`, `aria-controls={id}`). It eases open and shut (`.reveal` in
 * index.css) and is `hidden` while shut. What it holds is drawn only while it is open, and while it is closing.
 */
export function Reveal({ open, id, className = '', children }: { open: boolean; id?: string; className?: string; children: ReactNode }) {
  const ref = useRef<HTMLDivElement>(null)
  const [kept, setKept] = useState(open)
  if (open && !kept) setKept(true)
  useEffect(() => {
    if (open || !kept) return
    const closing = ref.current?.getAnimations?.() ?? []
    if (closing.length === 0) {
      setKept(false)
      return
    }
    let live = true
    void Promise.allSettled(closing.map((a) => a.finished)).then(() => live && setKept(false))
    return () => {
      live = false
    }
  }, [open, kept])
  return (
    <div ref={ref} id={id} hidden={!open} className={`reveal ${className}`}>
      {kept && children}
    </div>
  )
}
