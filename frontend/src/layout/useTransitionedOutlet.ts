import { createElement, useEffect, useLayoutEffect, useRef, useState, type ReactNode } from 'react'
import { UNSAFE_LocationContext, useLocation, useNavigationType, useOutlet } from 'react-router-dom'

const reducedMotion = () => window.matchMedia('(prefers-reduced-motion: reduce)').matches
const canTransition = () => typeof document.startViewTransition === 'function' && !reducedMotion()

/**
 * The screen of the open address. When the browser can run a view transition and the reader has not asked for
 * less motion, the swap from one screen to the next happens inside one, so the content area cross-fades;
 * otherwise the new screen is simply there. A change that keeps the path (the tab in the address) never waits.
 * `key` is the history entry of the screen on show, `pathname` its path.
 */
export function useTransitionedOutlet(): { outlet: ReactNode; pathname: string; key: string } {
  const outlet = useOutlet()
  const location = useLocation()
  const navigationType = useNavigationType()
  const [shown, setShown] = useState({ location, navigationType, outlet })
  const latest = useRef({ location, navigationType, outlet })
  const swapped = useRef<(() => void) | null>(null)
  const live = shown.location.pathname === location.pathname || !canTransition()

  // While the page on show is the one of the address, what it is made of follows the address.
  if (live && shown.location !== location) setShown({ location, navigationType, outlet })

  useLayoutEffect(() => {
    latest.current = { location, navigationType, outlet }
    if (shown.location.pathname !== location.pathname) return
    swapped.current?.()
    swapped.current = null
  })

  useEffect(() => {
    if (live) return
    const swap = () =>
      new Promise<void>((resolve) => {
        swapped.current = resolve
        setShown(latest.current)
      })
    const transition = document.startViewTransition(swap)
    transition.ready.catch(() => undefined)
    transition.finished.catch(() => undefined)
  }, [live, location.pathname, location.key])

  // The screen on show always sits in the same wrapper, so a change from live to leaving never remounts it.
  // The one that is leaving keeps the address it was opened with, so it cannot read the query of the next one.
  const on = live ? { location, navigationType, outlet } : shown
  return {
    outlet: createElement(UNSAFE_LocationContext.Provider, { value: { location: on.location, navigationType: on.navigationType } }, on.outlet),
    pathname: on.location.pathname,
    key: on.location.key,
  }
}
