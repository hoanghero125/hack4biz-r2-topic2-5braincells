import { useId, type InputHTMLAttributes, type ReactNode, type SelectHTMLAttributes } from 'react'
import { ChevronIcon } from './Icons'

/** A native select drawn like the text fields: the same height, border and radius, with our own arrow. */
export function NativeSelect({ className = '', children, ...props }: SelectHTMLAttributes<HTMLSelectElement> & { children: ReactNode }) {
  return (
    // Its own width, not the column's: the arrow sits inside the box it belongs to.
    <span className="relative inline-flex w-fit min-w-0 max-w-full">
      <select
        className={`min-h-8 min-w-0 appearance-none rounded-control border border-rule-strong bg-sheet py-0 pl-2 pr-8 text-[0.8125rem] text-text ${className}`}
        {...props}
      >
        {children}
      </select>
      <ChevronIcon direction="down" className="pointer-events-none absolute right-2 top-1/2 -translate-y-1/2 text-muted" />
    </span>
  )
}

export function Select({
  label,
  children,
  ...props
}: SelectHTMLAttributes<HTMLSelectElement> & { label: string; children: ReactNode }) {
  const id = useId()
  return (
    <div className="flex min-w-0 flex-col gap-1">
      <label htmlFor={id} className="text-xs font-semibold text-muted">
        {label}
      </label>
      <NativeSelect id={id} {...props}>
        {children}
      </NativeSelect>
    </div>
  )
}

export function TextField({
  label,
  className = '',
  ...props
}: InputHTMLAttributes<HTMLInputElement> & { label: string }) {
  const id = useId()
  return (
    <div className="flex min-w-0 flex-col gap-1">
      <label htmlFor={id} className="text-xs font-semibold text-muted">
        {label}
      </label>
      <input
        id={id}
        type="text"
        autoComplete="off"
        className={`min-h-8 min-w-0 rounded-control border border-rule-strong bg-sheet px-2 text-[0.8125rem] text-text placeholder:text-muted ${className}`}
        {...props}
      />
    </div>
  )
}
