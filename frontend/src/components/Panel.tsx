import { useEffect, useId, useRef, type ReactNode } from 'react'
import { trapTab, useBelowLg } from '../focus'
import { Button } from './Button'
import { CloseIcon } from './Icons'

const modalClass = 'fixed inset-0 z-30 flex flex-col bg-sheet'
// Beside the table, taking width from it.
const besideClass = 'lg:static lg:z-auto lg:w-[20rem] 2xl:w-[24rem] lg:shrink-0 lg:rounded-card lg:border lg:border-rule'

/**
 * The frame of the detail panel: a side panel next to the table on wide screens, a modal dialog over the
 * screen below `lg`. Focus moves in when it opens, Tab stays inside when modal, Escape closes it.
 */
export function PanelFrame({
  label,
  labelledBy,
  onClose,
  focusTarget = 'frame',
  children,
}: {
  /** Names the frame when nothing inside it does. */
  label?: string
  labelledBy?: string
  onClose: () => void
  focusTarget?: 'frame' | 'none'
  children: ReactNode
}) {
  const modal = useBelowLg()
  const ref = useRef<HTMLElement>(null)

  useEffect(() => {
    if (focusTarget === 'frame') ref.current?.focus()
  }, [focusTarget])

  return (
    <aside
      ref={ref}
      tabIndex={-1}
      aria-label={label}
      aria-labelledby={labelledBy}
      role={modal ? 'dialog' : undefined}
      aria-modal={modal ? true : undefined}
      onKeyDown={(e) => {
        if (e.key === 'Escape') onClose()
        else if (modal && ref.current) trapTab(e, ref.current)
      }}
      className={`${modalClass} ${besideClass} focus-target`}
    >
      {children}
    </aside>
  )
}

export function Panel({
  title,
  closeLabel,
  onClose,
  children,
}: {
  title: ReactNode
  closeLabel: string
  onClose: () => void
  children: ReactNode
}) {
  const headingId = useId()
  const headingRef = useRef<HTMLHeadingElement>(null)

  useEffect(() => {
    headingRef.current?.focus()
  }, [])

  return (
    <PanelFrame labelledBy={headingId} onClose={onClose} focusTarget="none">
      <div className="flex items-start justify-between gap-2 border-b border-rule bg-band px-4 py-2.5 lg:rounded-t-card">
        <h2
          id={headingId}
          ref={headingRef}
          tabIndex={-1}
          className="focus-target min-w-0 break-words text-[15px] font-semibold leading-snug"
        >
          {title}
        </h2>
        <Button variant="ghost" onClick={onClose} aria-label={closeLabel} title={closeLabel}>
          <CloseIcon />
        </Button>
      </div>
      <div className="min-h-0 flex-1 overflow-y-auto px-4 py-3">{children}</div>
    </PanelFrame>
  )
}
