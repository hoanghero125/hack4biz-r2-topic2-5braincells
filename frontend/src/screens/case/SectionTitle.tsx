import type { ReactNode } from 'react'

/** The title of a block inside the case card; the green bar is kept for the sections of a page, not for blocks in a card. */
export function SectionTitle({ children }: { children: ReactNode }) {
  return <h2 className="m-0 text-sm font-semibold leading-5">{children}</h2>
}
