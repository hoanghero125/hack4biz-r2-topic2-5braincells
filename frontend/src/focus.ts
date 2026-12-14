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

const QUERY = '(max-width: 1023.98px)'

function subscribe(onChange: () => void) {
  if (typeof window.matchMedia !== 'function') return () => undefined
  const list = window.matchMedia(QUERY)
  list.addEventListener('change', onChange)
  return () => list.removeEventListener('change', onChange)
}

const snapshot = () => typeof window.matchMedia === 'function' && window.matchMedia(QUERY).matches

/** True below the `lg` breakpoint, where the panel and the menu cover the screen and so behave as dialogs. */
export function useBelowLg(): boolean {
  return useSyncExternalStore(subscribe, snapshot, () => false)
}
