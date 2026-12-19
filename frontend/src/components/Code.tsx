import { Fragment } from 'react'

/**
 * A long code (channel, provider, reference) that may wrap after an underscore, never in the middle of a word.
 * `whole` keeps it on one line (the name column of a table that has room for it).
 */
export function Code({ value, whole = false }: { value: string; whole?: boolean }) {
  if (whole) return <span className="whitespace-nowrap">{value}</span>
  const parts = value.split('_')
  return (
    <>
      {parts.map((part, i) => (
        <Fragment key={i}>
          {part}
          {i < parts.length - 1 && '_'}
          {i < parts.length - 1 && <wbr />}
        </Fragment>
      ))}
    </>
  )
}
