import { useEffect, useLayoutEffect, useRef, useState, type ReactNode } from 'react'
import { createPortal } from 'react-dom'

/** Space between the trigger and the tip, and the least room kept to the window's edge, in px. */
const GAP = 6
const EDGE = 8
/** A short wait before the tip goes, so the pointer can cross from the trigger onto the tip without losing it. */
const HIDE_DELAY_MS = 80

/**
 * A short text that shows above its trigger while the pointer rests on it or keyboard focus is in it, and goes on
 * Escape, on scroll or when both leave. It is drawn on the page body, so the scroll box of a table never cuts it.
 *
 * The tip repeats a name the trigger already has (its text, or the `aria-label` of the control inside), so it is
 * hidden from assistive technology; it never carries anything a screen reader would not otherwise hear.
 * `when` decides at the moment of showing whether there is anything to show (a cut text, for instance).
 */
export function Tooltip({
  label,
  heading,
  children,
  when,
  className = '',
}: {
  label: string
  /** A first line in bold above the text, for a tip that explains a term. */
  heading?: string
  children: ReactNode
  when?: (trigger: HTMLElement) => boolean
  className?: string
}) {
  const trigger = useRef<HTMLSpanElement>(null)
  const tip = useRef<HTMLDivElement>(null)
  const [open, setOpen] = useState(false)
  const [place, setPlace] = useState<{ left: number; top: number } | null>(null)
  const hideTimer = useRef<number | undefined>(undefined)

  const show = () => {
    window.clearTimeout(hideTimer.current)
    const el = trigger.current
    if (!el || (when && !when(el))) return
    setOpen(true)
  }
  const hide = () => {
    window.clearTimeout(hideTimer.current)
    hideTimer.current = window.setTimeout(() => {
      setOpen(false)
      setPlace(null)
    }, HIDE_DELAY_MS)
  }
  const hideNow = () => {
    window.clearTimeout(hideTimer.current)
    setOpen(false)
    setPlace(null)
  }

  // Placed once it can be measured: above the trigger and centred on it, below when there is no room above,
  // and kept inside the window on both sides.
  useLayoutEffect(() => {
    if (!open || !trigger.current || !tip.current) return
    const t = trigger.current.getBoundingClientRect()
    const w = tip.current.offsetWidth
    const h = tip.current.offsetHeight
    const left = Math.min(Math.max(t.left + t.width / 2 - w / 2, EDGE), window.innerWidth - w - EDGE)
    const top = t.top - GAP - h >= EDGE ? t.top - GAP - h : t.bottom + GAP
    setPlace({ left, top })
  }, [open])

  useEffect(() => {
    if (!open) return
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') hideNow()
    }
    window.addEventListener('keydown', onKey)
    window.addEventListener('scroll', hideNow, true)
    window.addEventListener('resize', hideNow)
    return () => {
      window.removeEventListener('keydown', onKey)
      window.removeEventListener('scroll', hideNow, true)
      window.removeEventListener('resize', hideNow)
    }
  }, [open])

  useEffect(() => () => window.clearTimeout(hideTimer.current), [])

  return (
    <span
      ref={trigger}
      // The text of the tip, readable before it shows: a check can tell a cut text that offers its whole text from one that does not.
      data-tooltip-label={label}
      className={className || 'inline-flex'}
      onPointerEnter={(e) => e.pointerType === 'mouse' && show()}
      onPointerLeave={(e) => e.pointerType === 'mouse' && hide()}
      // Focus shows the tip only when it came from the keyboard; a click that focuses a button does not.
      onFocus={(e) => fromKeyboard(e.target) && show()}
      onBlur={hideNow}
      onPointerDown={hideNow}
    >
      {children}
      {open &&
        createPortal(
          <div
            ref={tip}
            aria-hidden="true"
            data-tooltip
            onPointerEnter={show}
            onPointerLeave={hide}
            style={place ? { left: place.left, top: place.top } : { left: 0, top: 0, visibility: 'hidden' }}
            className="fixed z-50 max-w-[20rem] rounded-control bg-text px-2.5 py-1.5 text-xs font-medium leading-4 text-sheet shadow-menu transition-opacity duration-150 ease-out starting:opacity-0 motion-reduce:transition-none"
          >
            {heading && <span className="mb-0.5 block font-semibold">{heading}</span>}
            {label}
          </div>,
          document.body,
        )}
    </span>
  )
}

/**
 * A text kept to one line: what does not fit ends in an ellipsis and the whole text shows in a tooltip. The full text
 * stays in the page, so a screen reader reads all of it. The parent gives the width (a cell with `max-w-0`, or a
 * `max-w-*` here).
 */
export function OneLine({ text, children, className = '' }: { text: string; children?: ReactNode; className?: string }) {
  return (
    <Tooltip label={text} className={`block min-w-0 ${className}`} when={(el) => isCut(el.firstElementChild)}>
      <span className="block truncate">{children ?? text}</span>
    </Tooltip>
  )
}

function fromKeyboard(el: Element): boolean {
  try {
    return el.matches(':focus-visible')
  } catch {
    // An engine that does not know the selector: show the tip on any focus.
    return true
  }
}

function isCut(el: Element | null): boolean {
  return el instanceof HTMLElement && el.scrollWidth > el.clientWidth + 1
}
