import type { ReactNode } from 'react'

/** A word joined by a hyphen (a reference such as an order) is kept on one line: the browser would otherwise break the line after its hyphen. */
export function keepWordsWhole(text: string): ReactNode[] {
  return text.split(/(\S+-\S+)/).map((part, i) => (i % 2 === 1 ? <span key={i} className="whitespace-nowrap">{part}</span> : part))
}
