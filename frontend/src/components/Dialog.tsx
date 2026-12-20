import { useEffect, useId, useRef, useState, type KeyboardEvent, type ReactNode } from 'react'
import { createPortal } from 'react-dom'
import { CloseIcon } from './Icons'

const STOPS = 'a[href], button:not([disabled]), input:not([disabled]), select:not([disabled]), textarea:not([disabled])'

/** Tab on the last control goes round to the first (Shift+Tab the other way), so focus never leaves the dialog. */
function wrapTab(e: KeyboardEvent<HTMLDialogElement>, dialog: HTMLDialogElement) {
  const stops = [...dialog.querySelectorAll<HTMLElement>(STOPS)]
  const edge = e.shiftKey ? stops[0] : stops[stops.length - 1]
  if (edge && document.activeElement === edge) {
    e.preventDefault()
    stops[e.shiftKey ? stops.length - 1 : 0]?.focus()
  }
}

/** How long the closing animation of this dialog runs, in ms: 0 where styles or motion are off. */
function exitMs(el: HTMLElement): number {
  const value = getComputedStyle(el).getPropertyValue('--dialog-exit').trim()
  const ms = value.endsWith('ms') ? parseFloat(value) : value.endsWith('s') ? parseFloat(value) * 1000 : 0
  return Number.isFinite(ms) ? ms : 0
}

/**
 * A modal dialog on the browser's own `<dialog>`: it traps focus, Escape closes it, and focus goes back to the
 * control that opened it. It fades and settles in when `open` turns true, and plays its exit before it leaves the
 * page; `onClosed` runs once it has gone, which is when the page behind can take focus again.
 */
export function Dialog({
  title,
  open,
  onClose,
  onClosed,
  children,
  actions,
  large,
}: {
  title: string
  open: boolean
  onClose: () => void
  /** Runs once the dialog has left the page, after its exit animation. */
  onClosed?: () => void
  children?: ReactNode
  actions?: ReactNode
  /** A large, centred panel with a close button at the top, closed by a click on the backdrop; a full-height sheet below 640 px. */
  large?: { closeLabel: string }
}) {
  const ref = useRef<HTMLDialogElement>(null)
  const titleId = useId()
  // A click closes only when the press and the release were both on the backdrop, so a drag out of a control does not.
  const downOnBackdrop = useRef(false)
  // On the page while open, and for the length of the exit animation after.
  const [present, setPresent] = useState(open)
  const [leaving, setLeaving] = useState(false)
  const closedRef = useRef(onClosed)
  useEffect(() => {
    closedRef.current = onClosed
  })

  if (open && !present) setPresent(true)
  if (open && leaving) setLeaving(false)
  if (!open && present && !leaving) setLeaving(true)

  useEffect(() => {
    const el = ref.current
    if (!open || !el) return
    if (!el.open) el.showModal()
    // A dialog that must not be answered by a stray Enter marks the button to start on.
    el.querySelector<HTMLElement>('[data-autofocus], textarea, input, select')?.focus()
  }, [open, present])

  useEffect(() => {
    if (!leaving) return
    const el = ref.current
    const finish = () => {
      if (el?.open) el.close()
      setLeaving(false)
      setPresent(false)
      closedRef.current?.()
    }
    const ms = el ? exitMs(el) : 0
    if (ms <= 0) {
      finish()
      return
    }
    const timer = window.setTimeout(finish, ms)
    return () => window.clearTimeout(timer)
  }, [leaving])

  if (!present) return null
  // In a portal on the page, not inside whatever opened it: a key pressed here is the dialog's, and must not
  // reach a menu or panel that the dialog happens to sit in (React sends events up the component tree too).
  return createPortal(
    <dialog
      ref={ref}
      aria-labelledby={titleId}
      data-leaving={leaving ? '' : undefined}
      // Escape asks the owner to close, so the exit can play; the browser does not close it on its own.
      onCancel={(e) => {
        e.preventDefault()
        if (!leaving) onClose()
      }}
      onClose={() => {
        if (open) onClose()
      }}
      onPointerDown={large ? (e) => (downOnBackdrop.current = e.target === e.currentTarget) : undefined}
      onClick={large ? (e) => e.target === e.currentTarget && downOnBackdrop.current && !leaving && onClose() : undefined}
      onKeyDown={(e) => {
        e.stopPropagation()
        if (e.key === 'Tab') wrapTab(e, e.currentTarget)
      }}
      className={`dialog-motion m-auto rounded-card border border-rule bg-sheet p-0 text-text shadow-dialog backdrop:bg-scrim ${
        large
          ? 'dialog-large max-h-[calc(100dvh-2rem)] w-[min(44rem,calc(100vw-2rem))] max-w-none overflow-hidden max-sm:h-dvh max-sm:max-h-none max-sm:w-screen max-sm:rounded-none max-sm:border-0'
          : 'w-[min(28rem,calc(100vw-2rem))]'
      }`}
    >
      {large ? (
        // As tall as its content, so nothing needs scrolling; only a window too short for it scrolls the body.
        <div className="flex max-h-[calc(100dvh-2rem)] min-h-0 flex-col max-sm:h-full max-sm:max-h-none">
          <div className="flex flex-none items-center justify-between gap-3 border-b border-rule px-5 py-3">
            <h2 id={titleId} className="m-0 text-base font-semibold leading-6">
              {title}
            </h2>
            <button
              type="button"
              onClick={onClose}
              aria-label={large.closeLabel}
              title={large.closeLabel}
              className="inline-flex size-8 flex-none items-center justify-center rounded-control text-muted transition-colors duration-150 hover:bg-tint hover:text-text"
            >
              <CloseIcon />
            </button>
          </div>
          <div className="flex min-h-0 flex-1 flex-col">{children}</div>
        </div>
      ) : (
        <div className="flex flex-col gap-3 p-5">
          <h2 id={titleId} className="m-0 text-base font-semibold leading-6">
            {title}
          </h2>
          {children}
          <div className="mt-1 flex flex-wrap justify-end gap-2">{actions}</div>
        </div>
      )}
    </dialog>,
    document.body,
  )
}
