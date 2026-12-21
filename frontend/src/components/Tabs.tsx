import { useLayoutEffect, useRef, type KeyboardEvent } from 'react'
import { reducedMotion } from '../motion'

export interface TabItem {
  id: string
  label: string
}

export const tabId = (prefix: string, id: string): string => `${prefix}-tab-${id}`
export const panelId = (prefix: string): string => `${prefix}-panel`

// One style for every set of tabs: an underline under the chosen one. The label is laid out in its bold
// width from the start (an invisible copy in `before`), so choosing a tab never moves the ones beside it.
// The rule under the list is an inset shadow, so the underline of the chosen tab sits on it without a negative
// margin: that margin pushed the tab a pixel past the list and made the list scroll vertically. Sideways scrolling
// stays for a narrow screen; the focus ring is drawn inside the tab so the list does not clip it.
const style = {
  list: 'flex gap-5 overflow-x-auto overflow-y-hidden [scrollbar-width:none] shadow-[inset_0_-1px_0_var(--color-rule)]',
  tab: "flex h-10 shrink-0 flex-col items-center justify-center whitespace-nowrap border-b-2 text-sm transition-colors duration-150 focus-visible:outline-offset-[-2px] before:invisible before:h-0 before:overflow-hidden before:font-semibold before:content-[attr(data-label)]",
  on: 'border-accent font-semibold text-text',
  off: 'border-transparent font-medium text-muted hover:text-text',
}

/** How much of the next tab shows beside the chosen one, in px. */
const GLIMPSE = 28

const rowStyle = 'flex h-9 items-center whitespace-nowrap rounded-control border px-2.5 text-left text-[0.8125rem] font-medium transition-colors duration-150'

/**
 * ARIA tabs with automatic activation: the arrow keys, Home and End move the selection and the focus.
 * The caller renders the panel with `id={panelId(prefix)}` and `aria-labelledby={tabId(prefix, value)}`.
 */
export function Tabs({
  items,
  value,
  onChange,
  label,
  prefix,
  vertical,
}: {
  items: TabItem[]
  value: string
  onChange: (id: string) => void
  label: string
  prefix: string
  /** A column of entries (arrow Up and Down), marked like the selected entry of the side bar. */
  vertical?: boolean
}) {
  const refs = useRef<Record<string, HTMLButtonElement | null>>({})
  const drawn = useRef(false)

  // On a narrow screen the list scrolls sideways: the chosen tab is brought in whole, with a glimpse of the one beside it.
  useLayoutEffect(() => {
    const tab = refs.current[value]
    const list = tab?.parentElement
    const glide = drawn.current && !reducedMotion()
    drawn.current = true
    if (!tab || !list) return
    const t = tab.getBoundingClientRect()
    const l = list.getBoundingClientRect()
    const by = t.right > l.right ? t.right - l.right + GLIMPSE : t.left < l.left ? t.left - l.left - GLIMPSE : 0
    if (by !== 0) list.scrollBy({ left: by, behavior: glide ? 'smooth' : 'instant' })
  }, [value])

  function move(e: KeyboardEvent, index: number) {
    const last = items.length - 1
    const [forward, back] = vertical ? ['ArrowDown', 'ArrowUp'] : ['ArrowRight', 'ArrowLeft']
    const next =
      e.key === forward ? (index + 1) % items.length : e.key === back ? (index - 1 + items.length) % items.length : e.key === 'Home' ? 0 : e.key === 'End' ? last : null
    if (next === null) return
    e.preventDefault()
    const target = items[next]
    if (!target) return
    onChange(target.id)
    refs.current[target.id]?.focus()
  }

  return (
    <div role="tablist" aria-label={label} aria-orientation={vertical ? 'vertical' : undefined} className={vertical ? 'flex flex-col gap-0.5' : style.list}>
      {items.map((item, index) => {
        const selected = item.id === value
        return (
          <button
            key={item.id}
            ref={(el) => {
              refs.current[item.id] = el
            }}
            type="button"
            role="tab"
            id={tabId(prefix, item.id)}
            aria-selected={selected}
            aria-controls={selected ? panelId(prefix) : undefined}
            tabIndex={selected ? 0 : -1}
            onClick={() => onChange(item.id)}
            onKeyDown={(e) => move(e, index)}
            data-label={item.label}
            data-autofocus={vertical && selected ? '' : undefined}
            className={vertical ? `${rowStyle} ${selected ? 'border-accent-edge bg-accent-soft font-semibold text-brand' : 'border-transparent text-text hover:bg-tint'}` : `${style.tab} ${selected ? style.on : style.off}`}
          >
            {item.label}
          </button>
        )
      })}
    </div>
  )
}
