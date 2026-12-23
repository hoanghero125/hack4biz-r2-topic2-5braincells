import { Children, type ComponentProps, type ReactNode } from 'react'
import { Tooltip } from './Tooltip'

type Variant = 'primary' | 'secondary' | 'outline' | 'ghost'
type Size = 'default' | 'block'

const variants: Record<Variant, string> = {
  primary: 'bg-accent text-on-brand border border-accent font-semibold hover:bg-brand hover:border-brand',
  secondary: 'bg-sheet text-text border border-rule-strong hover:bg-tint',
  outline: 'bg-sheet text-accent border border-accent hover:bg-tint',
  ghost: 'bg-transparent text-muted border border-transparent hover:bg-tint hover:text-text',
}

const sizes: Record<Size, string> = {
  default: 'min-h-7 min-w-7 px-3',
  block: 'min-h-10 w-full text-sm',
}

/** The look of a button, for a link that works as one. */
export const linkButtonClass =
  'inline-flex h-8 items-center justify-center rounded-control border border-accent bg-accent px-3 text-[0.8125rem] font-semibold text-on-brand transition-colors duration-150 hover:border-brand hover:bg-brand'

/** The same for a link that works as an outline button, beside a title. */
export const outlineLinkClass =
  'inline-flex h-7 items-center justify-center gap-1.5 whitespace-nowrap rounded-control border border-accent bg-sheet px-3 text-[0.8125rem] font-medium text-accent transition-colors duration-150 hover:bg-tint'

/** Outline buttons are 28 px high (one per table row); the others 32 px. */
export function Button({
  variant = 'secondary',
  size = 'default',
  className = '',
  type = 'button',
  children,
  ...props
}: ComponentProps<'button'> & { variant?: Variant; size?: Size }) {
  const height = size === 'default' ? (variant === 'outline' ? 'h-7' : 'h-8') : ''
  return (
    <button
      type={type}
      className={`inline-flex items-center justify-center gap-1.5 whitespace-nowrap rounded-control text-[0.8125rem] font-medium transition-colors duration-150 disabled:cursor-not-allowed disabled:opacity-50 ${height} ${sizes[size]} ${variants[variant]} ${className}`}
      {...props}
    >
      {capCentred(children)}
    </button>
  )
}

/** Words in a control are trimmed to their letters, so they sit in the middle of the control and level with an icon beside them. */
export function capCentred(children: ReactNode): ReactNode {
  // Neighbouring pieces of text stay one run of words in one box; anything else (an icon) stays an item of its own.
  const out: ReactNode[] = []
  let words: (string | number)[] = []
  const flush = () => {
    if (words.length) out.push(<span key={`words-${out.length}`} className="cap-centre">{words.join('')}</span>)
    words = []
  }
  for (const child of Children.toArray(children)) {
    if (typeof child === 'string' || typeof child === 'number') words.push(child)
    else {
      flush()
      out.push(child)
    }
  }
  flush()
  return out
}

/**
 * A row action shown as its icon: a 2 rem square (32 px at the smallest text size), the action's words in a tooltip on
 * hover and on keyboard focus. `label` is those words; the accessible name is `aria-label` when given (the label with
 * what it acts on, such as the order), else the label itself. `primary` is filled, for the step that waits on this
 * person; the others are outlined.
 */
export function IconButton({
  label,
  icon,
  primary = false,
  unavailable,
  className = '',
  type = 'button',
  onClick,
  'aria-label': ariaLabel,
  ...props
}: Omit<ComponentProps<'button'>, 'children'> & {
  label: string
  icon: ReactNode
  primary?: boolean
  /** Why the action cannot be taken on this row now. The button stays in its place, dimmed, still reachable by
   * pointer and keyboard so its tip can say why; a click does nothing. */
  unavailable?: string
}) {
  const name = ariaLabel ?? label
  return (
    <Tooltip label={unavailable ? `${label}: ${unavailable}` : label}>
      <button
        type={type}
        aria-label={unavailable ? `${name}. ${unavailable}` : name}
        aria-disabled={unavailable ? true : undefined}
        className={`inline-flex size-8 flex-none items-center justify-center rounded-control border transition-colors duration-150 ${
          unavailable
            ? 'cursor-default border-rule bg-sheet text-muted opacity-45'
            : primary
              ? 'border-accent bg-accent text-on-brand hover:border-brand hover:bg-brand'
              : 'border-rule-strong bg-sheet text-accent hover:border-accent hover:bg-tint'
        } ${className}`}
        onClick={(e) => {
          if (unavailable) {
            e.preventDefault()
            e.stopPropagation()
            return
          }
          onClick?.(e)
        }}
        {...props}
      >
        {icon}
      </button>
    </Tooltip>
  )
}
