import { createContext, useContext, type ReactNode } from 'react'
import { createPortal } from 'react-dom'

/**
 * Two places in the page header a screen can fill once its data is there: the line above the title
 * (a breadcrumb) and the title itself, which then sits on one row with the AI note and the language switch.
 */
export interface HeaderSlots {
  crumb: HTMLElement | null
  title: HTMLElement | null
}

const HeaderSlotsContext = createContext<HeaderSlots>({ crumb: null, title: null })

export const HeaderSlotsProvider = HeaderSlotsContext.Provider

/** Puts `children` in the header slot when there is one, and where it is written when there is none. */
export function InHeader({ slot, children }: { slot: keyof HeaderSlots; children: ReactNode }) {
  const target = useContext(HeaderSlotsContext)[slot]
  return target ? createPortal(children, target) : <>{children}</>
}
