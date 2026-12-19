import type { ReactNode } from 'react'

/**
 * One tone, one meaning. ok: matched, received or approved (the only green). action: money still to
 * receive, or something a person has to do (amber). problem: a record that is wrong (strong neutral: dark text
 * on a filled grey tint, 11.5:1; red is kept for error messages). customer:
 * money held for a customer. neutral: a state that only waits, or a plain fact. label: a figure rests on
 * an assumption.
 */
export type Tone = 'ok' | 'action' | 'problem' | 'customer' | 'neutral' | 'label'

const tones: Record<Tone, string> = {
  ok: 'bg-ok-bg text-ok-text border-transparent',
  action: 'bg-owed-bg text-owed-text border-transparent',
  problem: 'bg-flag-bg text-text border-transparent',
  customer: 'bg-held-bg text-held-text border-transparent',
  neutral: 'bg-sheet text-muted border-rule-strong',
  label: 'bg-sheet text-owed-text border-dashed border-owed-text font-medium',
}

/** A 24 px pill. The text sits directly in the pill, so the pill reads as one phrase and never relies on colour alone. */
export function Badge({ tone, title, children }: { tone: Tone; title?: string; children: ReactNode }) {
  return (
    <span
      data-tone={tone}
      title={title}
      className={`inline-flex h-6 items-center whitespace-nowrap rounded-full border px-2.5 text-xs font-semibold leading-4 ${tones[tone]}`}
    >
      {children}
    </span>
  )
}
