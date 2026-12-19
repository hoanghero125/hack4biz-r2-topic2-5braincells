import { useEffect, useLayoutEffect, useRef, useState, type ReactElement } from 'react'
import { useLocation, useOutlet } from 'react-router-dom'

const reducedMotion = () => window.matchMedia('(prefers-reduced-motion: reduce)').matches
const canTransition = () => typeof document.startViewTransition === 'function' && !reducedMotion()

/**
 * The screen of the open address. When the browser can run a view transition and the reader has not asked for
 * less motion, the swap from one screen to the next happens inside one, so the content area cross-fades;
 * otherwise the new screen is simply there. A change that keeps the path (the tab in the address) never waits.
 * `key` is the history entry of the screen on show, `pathname` its path.
 */
export function useTransitionedOutlet(): { outlet: ReactElement | null; pathname: string; key: string } {
  const outlet = useOutlet()
  const location = useLocation()
  const [shown, setShown] = useState({ pathname: location.pathname, key: location.key, outlet })
  const latest = useRef({ location, outlet })
  const swapped = useRef<(() => void) | null>(null)
  const live = shown.pathname === location.pathname || !canTransition()

  useLayoutEffect(() => {
    latest.current = { location, outlet }
    if (shown.pathname !== location.pathname) return
    swapped.current?.()
    swapped.current = null
  })

  useEffect(() => {
    if (live) return
    const swap = () =>
      new Promise<void>((resolve) => {
        swapped.current = resolve
        const { location: now, outlet: next } = latest.current
        setShown({ pathname: now.pathname, key: now.key, outlet: next })
      })
    const transition = document.startViewTransition(swap)
    transition.ready.catch(() => undefined)
    transition.finished.catch(() => undefined)
  }, [live, location.pathname, location.key])

  return live ? { outlet, pathname: location.pathname, key: location.key } : shown
}
