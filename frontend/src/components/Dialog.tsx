import { useEffect, useId, useRef, type ReactNode } from 'react'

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
  return (
    <dialog
      ref={ref}
      aria-labelledby={titleId}
      onClose={onClose}
      className="m-auto w-[min(28rem,calc(100vw-2rem))] rounded-card border border-rule bg-sheet p-0 text-text backdrop:bg-black/50"
    >
      <div className="flex flex-col gap-3 p-5">
        <h2 id={titleId} className="m-0 text-base font-semibold leading-6">
          {title}
        </h2>
        {children}
        <div className="mt-1 flex flex-wrap justify-end gap-2">{actions}</div>
      </div>
    </dialog>
  )
}
