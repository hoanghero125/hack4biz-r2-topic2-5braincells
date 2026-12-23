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
      className={`@container/table relative min-w-0 overflow-auto ${shadow ? 'scroll-shadow' : 'bg-sheet'} ${plain ? '' : 'min-h-0 flex-1 rounded-card border border-rule'}`}
    >
      {children}
    </div>
  )
}

/** The look every data table shares: full width, collapsed rules, one text size. */
export const tableClass = 'w-full border-collapse text-[0.8125rem]'

/**
 * For a table of many figures: in a box narrower than 64 rem its cells pad less and a label note takes two lines, and
 * in one narrower than 44 rem (the larger text sizes on a laptop) the headers take two lines too, so no column is pushed
 * out of view and no figure is broken.
 */
export const compactTable =
  '@max-[44rem]/table:[&_th]:whitespace-normal @max-[64rem]/table:[&_td]:px-1.5 @max-[64rem]/table:[&_th]:px-1.5 @max-[64rem]/table:[&_[data-tone=label]]:max-w-[6.5rem] @max-[64rem]/table:[&_[data-tone=label]]:whitespace-normal @max-[64rem]/table:[&_[data-tone=label]]:shrink @max-[64rem]/table:[&_[data-tone=label]]:min-w-0'

/**
 * The column of row actions: as narrow as its icon buttons, right-aligned, its buttons on one line.
 * Put it on both the header cell and the body cells.
 */
export const actionColumn = 'w-px whitespace-nowrap text-right'

/**
 * A column of text that can run long (a cause, a task, a reason): it cuts its text to one line, the whole text in a
 * tooltip (see `OneLine`), so every row keeps one height. In a table box of 48 rem or more it takes about a third of
 * the table, and the rest is shared by the other columns, so they spread across the table instead of all standing at
 * its right edge; in a narrower box it takes what the other columns leave, down to nothing.
 */
export const fillColumn = 'w-full max-w-0 @min-[48rem]/table:w-[36%]'

/** A column's share of a wide table box (see `fillColumn`); in a narrower box the column is as wide as its content. */
export const share = {
  s: '@min-[48rem]/table:w-[10%]',
  m: '@min-[48rem]/table:w-[13%]',
  l: '@min-[48rem]/table:w-[15%]',
  xl: '@min-[48rem]/table:w-[17%]',
} as const

export type SortDirection = 'asc' | 'desc'

export function Th({
  children,
  align = 'left',
  sort,
  onSort,
  tight = false,
  className = '',
}: {
  children: ReactNode
  align?: 'left' | 'right'
  /** Half the side padding, for a table that has given room to a panel beside it. */
  tight?: boolean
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
      className={`sticky top-0 z-10 h-9 bg-band ${tight ? 'px-1.5' : 'px-3'} text-xs font-semibold text-muted first:rounded-l-control first:pl-4 last:rounded-r-control last:pr-4 ${
        align === 'right' ? 'text-right' : 'text-left'
      } ${className}`}
    >
      {sort === undefined ? (
        children
      ) : (
        <button
          type="button"
          onClick={onSort}
          className={`inline-flex min-h-7 items-center rounded-sm font-semibold hover:text-text ${align === 'right' ? 'text-right' : 'text-left'}`}
        >
          <span className={`cap-centre text-balance ${align === 'right' ? 'pl-[calc(0.25rem+12px)]' : 'pr-[calc(0.25rem+12px)]'}`}>
            {withArrow(
              children,
              <SortIcon
                direction={sort}
                className={`inline-block align-[calc(0.364em-6px)] ${align === 'right' ? '-ml-[calc(0.25rem+12px)] mr-1' : 'ml-1 -mr-[calc(0.25rem+12px)]'}`}
              />,
              align,
            )}
          </span>
        </button>
      )}
    </th>
  )
}

/**
 * The sort arrow goes in the line of the title, held to its nearest word: after the last word of a left-aligned title,
 * before the first word of a right-aligned one, so figures and titles share one edge. A title on two lines keeps its
 * arrow beside the words, never at the far side of the column, and the arrow never drops onto a line of its own. The
 * arrow takes no width in the line (its negative margin), so the title breaks where it did with the arrow beside it; the
 * title's padding on that side is the arrow's room, so the arrow stays inside the title's own box.
 */
function withArrow(title: ReactNode, arrow: ReactNode, align: 'left' | 'right'): ReactNode {
  if (typeof title !== 'string') return align === 'right' ? <>{arrow}{title}</> : <>{title}{arrow}</>
  const words = title.split(' ')
  if (align === 'right') {
    const [first, ...rest] = words
    return (
      <>
        <span className="whitespace-nowrap">
          {arrow}
          {first}
        </span>
        {rest.length > 0 && ` ${rest.join(' ')}`}
      </>
    )
  }
  const last = words.pop()
  return (
    <>
      {words.length > 0 && `${words.join(' ')} `}
      <span className="whitespace-nowrap">
        {last}
        {arrow}
      </span>
    </>
  )
}

/**
 * A body cell: rows 3.5 rem tall, with at least 0.5 rem above and below the content, so a note under a figure never touches
 * the rule; a 1 px rule between rows; `num`
 * right-aligns a figure and keeps it on one line. Cells pad 0.75 rem on each side, 1 rem at the outer edges, so
 * neighbouring columns never run together; `tight` halves the side padding where a panel takes part of the width.
 */
export function Td({ num = false, tight = false, className = '', children, ...props }: ComponentProps<'td'> & { num?: boolean; tight?: boolean }) {
  return (
    <td
      className={`h-14 border-b border-rule py-2 ${tight ? 'px-1.5' : 'px-3'} align-middle first:pl-4 last:pr-4 ${num ? 'tnum whitespace-nowrap text-right' : ''} ${className}`}
      {...props}
    >
      {/* A space of its own keeps a figure from running into the cell before it when the page text is read as one string. */}
      {num && ' '}
      {children}
    </td>
  )
}
