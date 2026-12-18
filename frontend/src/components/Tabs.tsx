import { useRef, type KeyboardEvent } from 'react'

export interface TabItem {
  id: string
  label: string
}

export const tabId = (prefix: string, id: string): string => `${prefix}-tab-${id}`
export const panelId = (prefix: string): string => `${prefix}-panel`

const pill = {
  list: 'flex flex-wrap gap-1',
  tab: 'h-7 rounded-control border px-3 text-[13px] transition-colors duration-150',
  on: 'border-accent-edge bg-accent-soft font-semibold text-brand',
  off: 'border-transparent font-medium text-muted hover:bg-tint',
}
const line = {
  list: 'flex gap-5 overflow-x-auto border-b border-rule',
  tab: '-mb-px h-10 shrink-0 whitespace-nowrap border-b-2 text-sm transition-colors duration-150',
  on: 'border-accent font-semibold text-text',
  off: 'border-transparent font-medium text-muted hover:text-text',
}

/**
 * ARIA tabs with automatic activation: the arrow keys, Home and End move the selection and the focus.
 * The caller renders the panel with `id={panelId(prefix)}` and `aria-labelledby={tabId(prefix, value)}`.
 */
export function Tabs({
  items,
  value,
  onChange,
  variant = 'pill',
  label,
  prefix,
}: {
  items: TabItem[]
  value: string
  onChange: (id: string) => void
  variant?: 'pill' | 'line'
  label: string
  prefix: string
}) {
  const refs = useRef<Record<string, HTMLButtonElement | null>>({})
  const style = variant === 'pill' ? pill : line

  function move(e: KeyboardEvent, index: number) {
    const last = items.length - 1
    const next =
      e.key === 'ArrowRight' ? (index + 1) % items.length : e.key === 'ArrowLeft' ? (index - 1 + items.length) % items.length : e.key === 'Home' ? 0 : e.key === 'End' ? last : null
    if (next === null) return
    e.preventDefault()
    const target = items[next]
    if (!target) return
    onChange(target.id)
    refs.current[target.id]?.focus()
  }

  return (
    <div role="tablist" aria-label={label} className={style.list}>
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
            className={`${style.tab} ${selected ? style.on : style.off}`}
          >
            {item.label}
          </button>
        )
      })}
    </div>
  )
}
