import { useEffect, useId, useRef, type ReactNode } from 'react'
import { trapTab, useBelowLg, useBelowWide, useBelowXl } from '../focus'
import { Button } from './Button'
import { CloseIcon } from './Icons'

// Over the screen. The `lg` panel covers it all. The `xl` panel, where the side bar stays in view, is a drawer on the right
// from 640 px (the list shows dimmed behind it) and a full sheet below that; either way it sits above the side bar.
const MODAL = {
  lg: 'fixed inset-0 z-30 flex flex-col bg-sheet',
  xl: 'fixed inset-y-0 right-0 z-50 flex w-full flex-col bg-sheet @min-[40rem]:w-[26rem] @min-[40rem]:max-w-[90%] @min-[40rem]:border-l @min-[40rem]:border-rule',
  wide: 'fixed inset-y-0 right-0 z-50 flex w-full flex-col bg-sheet @min-[40rem]:w-[26rem] @min-[40rem]:max-w-[90%] @min-[40rem]:border-l @min-[40rem]:border-rule',
}
// Beside the table, taking width from it: from `lg` for a panel next to a narrow table, from `xl` where a wider one needs the room.
const BESIDE = {
  lg: '@min-[64rem]:static @min-[64rem]:z-auto @min-[64rem]:w-[20rem] @min-[96rem]:w-[24rem] @min-[64rem]:shrink-0 @min-[64rem]:rounded-card @min-[64rem]:border @min-[64rem]:border-rule',
  xl: '@min-[80rem]:static @min-[80rem]:z-auto @min-[80rem]:w-[17rem] @min-[80rem]:max-w-none @min-[96rem]:w-[24rem] @min-[80rem]:shrink-0 @min-[80rem]:rounded-card @min-[80rem]:border @min-[80rem]:border-rule',
  wide: '@min-[90rem]:static @min-[90rem]:z-auto @min-[90rem]:w-[17rem]! @min-[90rem]:max-w-none! @min-[90rem]:shrink-0 @min-[90rem]:rounded-card @min-[90rem]:border @min-[90rem]:border-rule @min-[96rem]:w-[24rem]!',
}
const HEADER = { lg: '@min-[64rem]:rounded-t-card', xl: '@min-[80rem]:rounded-t-card', wide: '@min-[90rem]:rounded-t-card' }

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
  from?: 'lg' | 'xl' | 'wide'
  children: ReactNode
}) {
  const belowLg = useBelowLg()
  const belowXl = useBelowXl()
  const belowWide = useBelowWide()
  const modal = from === 'wide' ? belowWide : from === 'xl' ? belowXl : belowLg
  const ref = useRef<HTMLElement>(null)
  useEffect(() => {
    if (focusTarget === 'frame') ref.current?.focus()
  }, [focusTarget])

  return (
    <>
      {modal && from !== 'lg' && (
        <div aria-hidden="true" onClick={onClose} data-panel-backdrop className="backdrop-in fixed inset-0 z-50 hidden bg-scrim @min-[40rem]:block" />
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
        // Over the screen the panel slides in from its edge and its backdrop fades in (`.panel-in` in index.css).
        className={`${MODAL[from]} ${BESIDE[from]} focus-target ${modal ? 'panel-in' : ''}`}
      >
        {children}
      </aside>
    </>
  )
}

/**
 * The panel with its title and close button. Without a title (while what it shows is read, or when that failed) it is
 * the bare frame named by `label`, holding `children` as they are; the frame stays the same element when the title
 * comes, so the panel does not come in a second time.
 */
export function Panel({
  title,
  label,
  closeLabel,
  onClose,
  from = 'lg',
  children,
}: {
  title?: ReactNode
  label?: string
  closeLabel: string
  onClose: () => void
  from?: 'lg' | 'xl' | 'wide'
  children: ReactNode
}) {
  const headingId = useId()
  const headingRef = useRef<HTMLHeadingElement>(null)
  const titled = title !== undefined

  useEffect(() => {
    if (titled) headingRef.current?.focus()
  }, [titled])

  if (!titled)
    return (
      <PanelFrame label={label} onClose={onClose} from={from}>
        {children}
      </PanelFrame>
    )

  return (
    <PanelFrame labelledBy={headingId} onClose={onClose} focusTarget="none" from={from}>
      <div className={`flex items-start justify-between gap-2 border-b border-rule bg-band px-4 py-2.5 ${HEADER[from]}`}>
        <h2
          id={headingId}
          ref={headingRef}
          tabIndex={-1}
          className="focus-target min-w-0 break-words text-[0.9375rem] font-semibold leading-snug"
        >
          {title}
        </h2>
        <Button variant="ghost" onClick={onClose} aria-label={closeLabel} title={closeLabel}>
          <CloseIcon />
        </Button>
      </div>
      {/* The body scrolls on its own when the panel is taller than the window; it takes the keyboard focus so it can be scrolled without a mouse. */}
      <div role="region" aria-labelledby={headingId} tabIndex={0} className="min-h-0 flex-1 overflow-y-auto px-4 py-3 focus-visible:outline-offset-[-2px]">
        {children}
      </div>
    </PanelFrame>
  )
}
