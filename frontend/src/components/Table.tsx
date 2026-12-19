import { useCallback, useLayoutEffect, useRef, useState, type ComponentProps, type ReactNode, type Ref } from 'react'
import { SortIcon } from './Icons'

/**
 * A table that scrolls inside its own area; the page never scrolls sideways.
 * `plain` drops the frame, for a table that already sits in a card.
 */
export function TableScroll({
  label,
  children,
  ref,
  plain = false,
  shadow = false,
}: {
  label: string
  children: ReactNode
  ref?: Ref<HTMLDivElement>
  plain?: boolean
  /** Soft edges that show on which side more of the table lies out of view. */
  shadow?: boolean
}) {
  // The box is a Tab stop only while there is something to scroll to: a stop that does nothing is noise for the keyboard.
  // Until it has been measured it stays a stop, so a table that scrolls is never unreachable.
  const inner = useRef<HTMLDivElement | null>(null)
  const [scrolls, setScrolls] = useState(true)
  useLayoutEffect(() => {
    const el = inner.current
    if (!el) return
    const measure = () => setScrolls(el.scrollWidth > el.clientWidth + 1 || el.scrollHeight > el.clientHeight + 1)
    measure()
    if (typeof ResizeObserver === 'undefined') return
    const observer = new ResizeObserver(measure)
    observer.observe(el)
    for (const child of el.children) observer.observe(child)
    return () => observer.disconnect()
  }, [])
  const setRef = useCallback(
    (node: HTMLDivElement | null) => {
      inner.current = node
      if (typeof ref === 'function') ref(node)
      else if (ref) ref.current = node
    },
    [ref],
  )
  return (
    <div
      ref={setRef}
      role="region"
      aria-label={label}
      tabIndex={scrolls ? 0 : -1}
      className={`relative min-w-0 overflow-auto ${shadow ? 'scroll-shadow' : 'bg-sheet'} ${plain ? '' : 'min-h-0 flex-1 rounded-card border border-rule'}`}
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
      className={`sticky top-0 z-10 h-9 bg-band px-2.5 text-xs font-semibold text-muted first:rounded-l-control first:pl-3 last:rounded-r-control last:pr-3 ${
        align === 'right' ? 'text-right' : 'text-left'
      } ${className}`}
    >
      {sort === undefined ? (
        children
      ) : (
        <button
          type="button"
          onClick={onSort}
          className={`inline-flex min-h-7 items-center gap-1 rounded-sm font-semibold hover:text-text ${align === 'right' ? 'flex-row-reverse text-right' : 'text-left'}`}
        >
          {/* The arrow is its own item beside the title: a title that needs two lines wraps inside its block and the arrow never drops onto a line of its own. It sits on the outer side of a right-aligned title, so figures and titles share one edge. */}
          <span className="text-balance">{children}</span>
          <SortIcon direction={sort} className="flex-none" />
        </button>
      )}
    </th>
  )
}

/** A body cell: 40 px rows, a 1 px rule between them; `num` right-aligns a figure. */
export function Td({ num = false, className = '', children, ...props }: ComponentProps<'td'> & { num?: boolean }) {
  return (
    <td
      className={`h-10 border-b border-rule px-2.5 align-middle first:pl-3 last:pr-3 ${num ? 'tnum text-right' : ''} ${className}`}
      {...props}
    >
      {/* A space of its own keeps a figure from running into the cell before it when the page text is read as one string. */}
      {num && ' '}
      {children}
    </td>
  )
}
