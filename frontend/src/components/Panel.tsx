import { useEffect, useId, useRef, type ReactNode } from 'react'
import { trapTab, useBelowLg } from '../focus'
import { Button } from './Button'
import { CloseIcon } from './Icons'

const modalClass = 'fixed inset-0 z-30 flex flex-col bg-sheet'
// Beside the table, taking width from it, or over the table's right edge, taking none.
const besideClass = 'lg:static lg:z-auto lg:w-[24rem] lg:shrink-0 lg:rounded-card lg:border lg:border-rule'
const overClass =
  'lg:absolute lg:inset-y-0 lg:left-auto lg:right-0 lg:z-20 lg:w-[24rem] lg:rounded-card lg:border lg:border-rule-strong lg:shadow-overlay'

/**
 * The frame of the detail panel: a side panel next to the table on wide screens, a modal dialog over the
 * screen below `lg`. Focus moves in when it opens, Tab stays inside when modal, Escape closes it.
 */
export function PanelFrame({
  label,
  labelledBy,
  onClose,
  focusTarget = 'frame',
  overlay = false,
  children,
}: {
  /** Names the frame when nothing inside it does. */
  label?: string
  labelledBy?: string
  onClose: () => void
  focusTarget?: 'frame' | 'none'
  /** On wide screens the panel lies over the right edge of the nearest positioned ancestor instead of taking its width. */
  overlay?: boolean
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
      className={`${modalClass} ${overlay ? overClass : besideClass} focus-target`}
    >
      {children}
    </aside>
  )
}

export function Panel({
  title,
  closeLabel,
  onClose,
  overlay,
  children,
}: {
  title: ReactNode
  closeLabel: string
  onClose: () => void
  overlay?: boolean
  children: ReactNode
}) {
  const headingId = useId()
  const headingRef = useRef<HTMLHeadingElement>(null)

  useEffect(() => {
    headingRef.current?.focus()
  }, [])

  return (
    <PanelFrame labelledBy={headingId} onClose={onClose} focusTarget="none" overlay={overlay}>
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
