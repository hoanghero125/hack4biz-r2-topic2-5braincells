import { Fragment } from 'react'

/** A long code (channel, provider, reference) that may wrap after an underscore, never in the middle of a word. */
export function Code({ value }: { value: string }) {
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
