import type { ComponentProps, ReactNode } from 'react'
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

/** Outline buttons are 28 px high (one per table row); the others 32 px. */
export function Button({
  variant = 'secondary',
  size = 'default',
  className = '',
  type = 'button',
  ...props
}: ComponentProps<'button'> & { variant?: Variant; size?: Size }) {
  const height = size === 'default' ? (variant === 'outline' ? 'h-7' : 'h-8') : ''
  return (
    <button
      type={type}
      className={`inline-flex items-center justify-center gap-1.5 whitespace-nowrap rounded-control text-[0.8125rem] font-medium transition-colors duration-150 disabled:cursor-not-allowed disabled:opacity-50 ${height} ${sizes[size]} ${variants[variant]} ${className}`}
      {...props}
    />
  )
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
  className = '',
  type = 'button',
  ...props
}: Omit<ComponentProps<'button'>, 'children'> & { label: string; icon: ReactNode; primary?: boolean }) {
  return (
    <Tooltip label={label}>
      <button
        type={type}
        aria-label={props['aria-label'] ?? label}
        className={`inline-flex size-8 flex-none items-center justify-center rounded-control border transition-colors duration-150 ${
          primary
            ? 'border-accent bg-accent text-on-brand hover:border-brand hover:bg-brand'
            : 'border-rule-strong bg-sheet text-accent hover:border-accent hover:bg-tint'
        } ${className}`}
        {...props}
      >
        {icon}
      </button>
    </Tooltip>
  )
}
