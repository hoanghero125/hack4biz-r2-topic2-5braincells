import type { ReactNode } from 'react'

/** customer: money held for a customer; owed: money still to receive; books: books to correct; wait: money on its way. */
export type Tone = 'customer' | 'owed' | 'books' | 'wait' | 'neutral' | 'label'

const tones: Record<Tone, string> = {
  customer: 'bg-brand text-white border-transparent',
  owed: 'bg-owed-bg text-owed-text border-transparent',
  books: 'bg-accent-soft text-books-text border-transparent',
  wait: 'bg-wait-bg text-wait-text border-transparent',
  neutral: 'bg-sheet text-muted border-rule-strong',
  label: 'bg-sheet text-owed-text border-dashed border-owed-text font-medium',
}

/** A 24 px pill. The text sits directly in the pill, so the pill reads as one phrase. */
export function Badge({ tone, title, children }: { tone: Tone; title?: string; children: ReactNode }) {
  return (
    <span
      title={title}
      className={`inline-flex h-6 items-center whitespace-nowrap rounded-full border px-2.5 text-xs font-semibold leading-4 ${tones[tone]}`}
    >
      {children}
    </span>
  )
}
