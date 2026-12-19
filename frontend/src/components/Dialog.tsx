import { useEffect, useId, useRef, type KeyboardEvent, type ReactNode } from 'react'
import { createPortal } from 'react-dom'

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

/**
 * A modal dialog on the browser's own `<dialog>`: it traps focus, Escape closes it, and focus goes back to the
 * control that opened it. It exists on the page only while `open`; focus starts on its first field or button.
 */
export function Dialog({
  title,
  open,
  onClose,
  children,
  actions,
}: {
  title: string
  open: boolean
  onClose: () => void
  children?: ReactNode
  actions: ReactNode
}) {
  const ref = useRef<HTMLDialogElement>(null)
  const titleId = useId()

  useEffect(() => {
    const el = ref.current
    if (!open || !el) return
    if (!el.open) el.showModal()
    // A dialog that must not be answered by a stray Enter marks the button to start on.
    el.querySelector<HTMLElement>('[data-autofocus], textarea, input, select')?.focus()
  }, [open])

  if (!open) return null
  // In a portal on the page, not inside whatever opened it: a key pressed here is the dialog's, and must not
  // reach a menu or panel that the dialog happens to sit in (React sends events up the component tree too).
  return createPortal(
    <dialog
      ref={ref}
      aria-labelledby={titleId}
      onClose={onClose}
      onKeyDown={(e) => {
        e.stopPropagation()
        if (e.key === 'Tab') wrapTab(e, e.currentTarget)
      }}
      className="m-auto w-[min(28rem,calc(100vw-2rem))] rounded-card border border-rule bg-sheet p-0 text-text backdrop:bg-black/50"
    >
      <div className="flex flex-col gap-3 p-5">
        <h2 id={titleId} className="m-0 text-base font-semibold leading-6">
          {title}
        </h2>
        {children}
        <div className="mt-1 flex flex-wrap justify-end gap-2">{actions}</div>
      </div>
    </dialog>,
    document.body,
  )
}
