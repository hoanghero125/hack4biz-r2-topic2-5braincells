import type { ReactNode, Ref } from 'react'
import { SortIcon } from './Icons'

/** A table that scrolls inside its own area; the page never scrolls sideways. */
export function TableScroll({ label, children, ref }: { label: string; children: ReactNode; ref?: Ref<HTMLDivElement> }) {
  return (
    // The scroll area takes a Tab stop so it can be scrolled with the keyboard.
    <div
      ref={ref}
      role="region"
      aria-label={label}
      tabIndex={0}
      className="relative min-h-0 min-w-0 flex-1 overflow-auto rounded border border-rule bg-sheet"
    >
      {children}
    </div>
  )
}

export type SortDirection = 'asc' | 'desc'

export function Th({
  children,
  align = 'left',
  sort,
  onSort,
  className = '',
}: {
  children: ReactNode
  align?: 'left' | 'right'
  /** `undefined`: not sortable. `null`: sortable, not the sorted column. */
  sort?: SortDirection | null
  onSort?: () => void
  className?: string
}) {
  const ariaSort = sort === 'asc' ? 'ascending' : sort === 'desc' ? 'descending' : undefined
  return (
    <th
      scope="col"
      aria-sort={ariaSort}
      className={`sticky top-0 z-10 border-b-[3px] border-double border-rule-strong bg-[#e8edf1] px-3 py-2 text-xs font-semibold text-text ${
        align === 'right' ? 'text-right' : 'text-left'
      } ${className}`}
    >
      {sort === undefined ? (
        children
      ) : (
        <button
          type="button"
          onClick={onSort}
          className={`min-h-6 rounded-sm font-semibold hover:text-accent-strong ${align === 'right' ? 'text-right' : 'text-left'}`}
        >
          {children}
          <SortIcon direction={sort} className="ml-1 inline-block align-middle" />
        </button>
      )}
    </th>
  )
}
