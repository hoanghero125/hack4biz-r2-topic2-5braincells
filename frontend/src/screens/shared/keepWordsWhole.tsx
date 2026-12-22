import type { ReactNode } from 'react'

/**
 * A word joined by a hyphen (a reference such as an order) and an amount with its currency sign are each kept on one line:
 * the browser would otherwise break the line after the hyphen, or before the sign.
 */
export function keepWordsWhole(text: string): ReactNode[] {
  return text.split(/(\S+-\S+|[\d.]+ ₫)/).map((part, i) => (i % 2 === 1 ? <span key={i} className="whitespace-nowrap">{part}</span> : part))
}
