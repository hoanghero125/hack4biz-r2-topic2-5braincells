import { useId, type ReactNode } from 'react'

export interface RadioOption<V extends string> {
  value: V
  label: string
  /** A picture above the label (the colour-mode cards). */
  preview?: ReactNode
}

/**
 * One setting as a row: its name, one line of help and a native radio group. Native radios give the arrow keys,
 * the single tab stop and the checked state for free. `cards` and `tiles` hide the round control and draw the
 * choice as a box; `rows` keeps it. The help line is tied to the group with `aria-describedby`.
 */
export function RadioGroup<V extends string>({
  label,
  help,
  value,
  options,
  onChange,
  variant,
  below,
}: {
  label: string
  help: string
  value: V
  options: RadioOption<V>[]
  onChange: (value: V) => void
  variant: 'cards' | 'tiles' | 'rows'
  /** Content that belongs to the setting and sits under its choices (the text-size sample). */
  below?: ReactNode
}) {
  const name = useId()
  const labelId = `${name}-label`
  const helpId = `${name}-help`
  return (
    <div className={`flex flex-col gap-3 py-3.5 @xl:grid @xl:grid-cols-[minmax(0,2fr)_minmax(0,3fr)] @xl:items-start @xl:gap-8`}>
      <div>
        <p id={labelId} className="m-0 text-sm font-semibold leading-5">
          {label}
        </p>
        <p id={helpId} className="m-0 mt-0.5 text-[0.8125rem] leading-[1.125rem] text-muted">
          {help}
        </p>
      </div>
      <div className="min-w-0">
        <div
          role="radiogroup"
          aria-labelledby={labelId}
          aria-describedby={helpId}
          className={
            variant === 'cards'
              ? 'grid grid-cols-3 gap-2'
              : variant === 'tiles'
                ? 'grid grid-cols-2 gap-2 @md:grid-cols-4 @xl:grid-cols-2'
                : // The rows' hover tint reaches past the column, so each radio starts on the column's edge like the tiles above it.
                  '-mx-2 flex flex-col gap-1'
          }
        >
          {options.map((option) => (
            <label key={option.value} className={variant === 'rows' ? 'flex min-h-8 cursor-pointer items-center gap-2.5 rounded-control px-2 py-1.5 text-sm hover:bg-tint' : 'block cursor-pointer'}>
              <input
                type="radio"
                name={name}
                value={option.value}
                checked={value === option.value}
                onChange={() => onChange(option.value)}
                className={variant === 'rows' ? 'size-4 accent-accent' : 'peer sr-only'}
              />
              {variant === 'cards' && (
                <span className="flex flex-col gap-1.5 rounded-card border-2 border-rule bg-sheet p-1.5 text-center text-[0.8125rem] font-medium transition-colors duration-150 hover:bg-tint peer-checked:border-accent peer-checked:font-semibold peer-focus-visible:outline-2 peer-focus-visible:outline-offset-2 peer-focus-visible:outline-accent">
                  {option.preview}
                  <span>{option.label}</span>
                </span>
              )}
              {variant === 'tiles' && (
                <span className="flex min-h-9 items-center justify-center rounded-control border border-rule-strong bg-sheet px-2 py-1.5 text-center text-[0.8125rem] font-medium transition-colors duration-150 hover:bg-tint peer-checked:border-accent peer-checked:bg-accent-soft peer-checked:font-semibold peer-checked:text-brand peer-checked:outline-1 peer-checked:outline-accent peer-focus-visible:outline-2 peer-focus-visible:outline-offset-2 peer-focus-visible:outline-accent">
                  <span className="cap-centre">{option.label}</span>
                </span>
              )}
              {variant === 'rows' && <span className="cap-centre">{option.label}</span>}
            </label>
          ))}
        </div>
        {below}
      </div>
    </div>
  )
}
