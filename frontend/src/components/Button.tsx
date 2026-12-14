import type { ComponentProps } from 'react'

type Variant = 'primary' | 'secondary' | 'ghost'

const variants: Record<Variant, string> = {
  primary: 'bg-accent text-white hover:bg-accent-strong border border-accent',
  secondary: 'bg-sheet text-text border border-rule-strong hover:bg-band',
  ghost: 'bg-transparent text-text border border-transparent hover:bg-black/5',
}

export function Button({
  variant = 'secondary',
  className = '',
  type = 'button',
  ...props
}: ComponentProps<'button'> & { variant?: Variant }) {
  return (
    <button
      type={type}
      className={`inline-flex min-h-7 min-w-7 items-center justify-center gap-1.5 rounded px-2.5 py-1 text-[13px] font-medium disabled:cursor-not-allowed disabled:opacity-50 ${variants[variant]} ${className}`}
      {...props}
    />
  )
}
