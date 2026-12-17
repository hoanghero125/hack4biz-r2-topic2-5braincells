import { useId, type InputHTMLAttributes, type ReactNode, type SelectHTMLAttributes } from 'react'

export function Select({
  label,
  children,
  className = '',
  ...props
}: SelectHTMLAttributes<HTMLSelectElement> & { label: string; children: ReactNode }) {
  const id = useId()
  return (
    <div className="flex min-w-0 flex-col gap-1">
      <label htmlFor={id} className="text-xs font-semibold text-muted">
        {label}
      </label>
      <select
        id={id}
        className={`min-h-8 min-w-0 rounded-control border border-rule-strong bg-sheet px-2 text-[13px] text-text ${className}`}
        {...props}
      >
        {children}
      </select>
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
        className={`min-h-8 min-w-0 rounded-control border border-rule-strong bg-sheet px-2 text-[13px] text-text placeholder:text-muted ${className}`}
        {...props}
      />
    </div>
  )
}
