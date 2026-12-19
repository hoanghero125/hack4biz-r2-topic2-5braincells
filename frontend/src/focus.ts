import { useSyncExternalStore, type KeyboardEvent as ReactKeyboardEvent } from 'react'

const FOCUSABLE =
  'a[href], button:not([disabled]), input:not([disabled]), select:not([disabled]), textarea:not([disabled]), [tabindex]:not([tabindex="-1"])'

/** Keeps Tab and Shift+Tab inside `root`. */
export function trapTab(event: ReactKeyboardEvent, root: HTMLElement) {
  if (event.key !== 'Tab') return
  const items = [...root.querySelectorAll<HTMLElement>(FOCUSABLE)].filter((el) => el.getClientRects().length > 0)
  const first = items[0]
  const last = items[items.length - 1]
  if (!first || !last) {
    event.preventDefault()
    return
  }
  const index = items.indexOf(document.activeElement as HTMLElement)
  if (event.shiftKey && index <= 0) {
    event.preventDefault()
    last.focus()
  } else if (!event.shiftKey && index === items.length - 1) {
    event.preventDefault()
    first.focus()
  }
}

const LG_QUERY = '(max-width: 1023.98px)'
const XL_QUERY = '(max-width: 1279.98px)'
const WIDE_QUERY = '(max-width: 1439.98px)'
const NARROW_QUERY = '(max-width: 559.98px)'

function watch(query: string) {
  const subscribe = (onChange: () => void) => {
    if (typeof window.matchMedia !== 'function') return () => undefined
    const list = window.matchMedia(query)
    list.addEventListener('change', onChange)
    return () => list.removeEventListener('change', onChange)
  }
  const snapshot = () => typeof window.matchMedia === 'function' && window.matchMedia(query).matches
  return () => useSyncExternalStore(subscribe, snapshot, () => false)
}

/** True below the `lg` breakpoint, where the panel and the menu cover the screen and so behave as dialogs. */
export const useBelowLg = watch(LG_QUERY)

/** True below the `xl` breakpoint (1280 px), where the order panel is a sheet over the screen, not beside the table. */
export const useBelowXl = watch(XL_QUERY)

/** True below 1440 px, where the proposals panel is a drawer, not beside its list. */
export const useBelowWide = watch(WIDE_QUERY)

/** True below 560 px, where a table of rows is shown as stacked rows. */
export const useNarrow = watch(NARROW_QUERY)
