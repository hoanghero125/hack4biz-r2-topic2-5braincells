import type { ReactNode } from 'react'

const bar = "flex items-center gap-2 before:h-4 before:w-[3px] before:rounded-[1px] before:bg-accent before:content-['']"

/** The title of a block inside the case card, with the accent bar the other screens use. */
export function SectionTitle({ children }: { children: ReactNode }) {
  return <h2 className={`m-0 text-sm font-semibold leading-5 ${bar}`}>{children}</h2>
}
