import { useEffect, useId, useRef, type ReactNode } from 'react'
import { trapTab, useBelowLg, useBelowXl } from '../focus'
import { Button } from './Button'
import { CloseIcon } from './Icons'

// Over the screen. The `lg` panel covers it all. The `xl` panel, where the side bar stays in view, is a drawer on the right
// from 640 px (the list shows dimmed behind it) and a full sheet below that; either way it sits above the side bar.
const MODAL = {
  lg: 'fixed inset-0 z-30 flex flex-col bg-sheet',
  xl: 'fixed inset-y-0 right-0 z-50 flex w-full flex-col bg-sheet sm:w-[26rem] sm:max-w-[90%] sm:border-l sm:border-rule',
}
// Beside the table, taking width from it: from `lg` for a panel next to a narrow table, from `xl` where a wider one needs the room.
const BESIDE = {
  lg: 'lg:static lg:z-auto lg:w-[20rem] 2xl:w-[24rem] lg:shrink-0 lg:rounded-card lg:border lg:border-rule',
  xl: 'xl:static xl:z-auto xl:w-[17rem] xl:max-w-none 2xl:w-[24rem] xl:shrink-0 xl:rounded-card xl:border xl:border-rule',
}
const HEADER = { lg: 'lg:rounded-t-card', xl: 'xl:rounded-t-card' }

/**
 * The frame of the detail panel: a side panel next to the table on wide screens, a modal dialog over the
 * screen below `lg`. Focus moves in when it opens, Tab stays inside when modal, Escape closes it.
 */
export function PanelFrame({
  label,
  labelledBy,
  onClose,
  focusTarget = 'frame',
  from = 'lg',
  children,
}: {
  /** Names the frame when nothing inside it does. */
  label?: string
  labelledBy?: string
  onClose: () => void
  focusTarget?: 'frame' | 'none'
  /** The width from which the panel sits beside its table; below it, it is a modal sheet. */
  from?: 'lg' | 'xl'
  children: ReactNode
}) {
  const belowLg = useBelowLg()
  const belowXl = useBelowXl()
  const modal = from === 'xl' ? belowXl : belowLg
  const ref = useRef<HTMLElement>(null)

  useEffect(() => {
    if (focusTarget === 'frame') ref.current?.focus()
  }, [focusTarget])

  return (
    <>
      {modal && from === 'xl' && (
        <div aria-hidden="true" onClick={onClose} data-panel-backdrop className="fixed inset-0 z-50 hidden bg-black/40 sm:block" />
      )}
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
        className={`${MODAL[from]} ${BESIDE[from]} focus-target`}
      >
        {children}
      </aside>
    </>
  )
}

export function Panel({
  title,
  closeLabel,
  onClose,
  from = 'lg',
  children,
}: {
  title: ReactNode
  closeLabel: string
  onClose: () => void
  from?: 'lg' | 'xl'
  children: ReactNode
}) {
  const headingId = useId()
  const headingRef = useRef<HTMLHeadingElement>(null)

  useEffect(() => {
    headingRef.current?.focus()
  }, [])

  return (
    <PanelFrame labelledBy={headingId} onClose={onClose} focusTarget="none" from={from}>
      <div className={`flex items-start justify-between gap-2 border-b border-rule bg-band px-4 py-2.5 ${HEADER[from]}`}>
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
