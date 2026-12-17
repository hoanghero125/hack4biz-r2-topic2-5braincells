import type { ComponentProps } from 'react'

type Variant = 'primary' | 'secondary' | 'outline' | 'ghost'
type Size = 'default' | 'block'

const variants: Record<Variant, string> = {
  primary: 'bg-accent text-white border border-accent font-semibold hover:bg-brand hover:border-brand',
  secondary: 'bg-sheet text-text border border-rule-strong hover:bg-tint',
  outline: 'bg-sheet text-accent border border-accent hover:bg-tint',
  ghost: 'bg-transparent text-muted border border-transparent hover:bg-tint hover:text-text',
}

const sizes: Record<Size, string> = {
  default: 'min-h-7 min-w-7 px-3',
  block: 'min-h-10 w-full text-sm',
}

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
      className={`inline-flex items-center justify-center gap-1.5 whitespace-nowrap rounded-control text-[13px] font-medium transition-colors duration-150 disabled:cursor-not-allowed disabled:opacity-50 ${height} ${sizes[size]} ${variants[variant]} ${className}`}
      {...props}
    />
  )
}
