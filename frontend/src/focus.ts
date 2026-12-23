import { useSyncExternalStore, type KeyboardEvent as ReactKeyboardEvent } from 'react'
import { useAppearance, type TextSize } from './appearance'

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

/** The root font size of each text-size setting, in px: a breakpoint written in rem follows it, as the layout does. */
const ROOT_PX: Record<TextSize, number> = { small: 16, default: 18, large: 20, xlarge: 22 }

/**
 * A hook that is true while the window is narrower than `rem` rem. The layout's breakpoints are in rem and measured
 * against the root size, so a larger text size reaches them at a wider window; this follows the same size.
 */
function watchBelow(rem: number) {
  // One subscription per query, shared by every render, so the listener is not removed and added again each time.
  const stores = new Map<string, { subscribe: (onChange: () => void) => () => void; snapshot: () => boolean }>()
  const storeFor = (query: string) => {
    let store = stores.get(query)
    if (!store) {
      store = {
        subscribe: (onChange) => {
          if (typeof window.matchMedia !== 'function') return () => undefined
          const list = window.matchMedia(query)
          list.addEventListener('change', onChange)
          return () => list.removeEventListener('change', onChange)
        },
        snapshot: () => typeof window.matchMedia === 'function' && window.matchMedia(query).matches,
      }
      stores.set(query, store)
    }
    return store
  }
  return () => {
    const { textSize } = useAppearance()
    const { subscribe, snapshot } = storeFor(`(max-width: ${rem * ROOT_PX[textSize] - 0.02}px)`)
    return useSyncExternalStore(subscribe, snapshot, () => false)
  }
}

/** True below the `lg` breakpoint (64 rem, 1152 px at the default size), where the panel and the menu cover the screen and so behave as dialogs. */
export const useBelowLg = watchBelow(64)

/** True below the `xl` breakpoint (80 rem, 1440 px at the default size), where the order panel is a sheet over the screen, not beside the table. */
export const useBelowXl = watchBelow(80)

/** True below 90 rem (1620 px at the default size), where the proposals panel is a drawer, not beside its list. */
export const useBelowWide = watchBelow(90)

/** True below 35 rem (630 px at the default size), where a table of rows is shown as stacked rows. */
export const useNarrow = watchBelow(35)
