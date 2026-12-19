import type { ReactNode } from 'react'

/**
 * One tone, one meaning. ok: matched, received or approved (the only green). action: money still to
 * receive, or something a person has to do (amber). problem: a record that is wrong (strong neutral: dark text
 * on a filled grey tint, 11.5:1; red is kept for error messages). customer:
 * money held for a customer. neutral: a state that only waits, or a plain fact. (A figure that rests on an
 * assumption carries a LabelChip, not a badge.)
 */
export type Tone = 'ok' | 'action' | 'problem' | 'customer' | 'neutral'

const tones: Record<Tone, string> = {
  ok: 'bg-ok-bg text-ok-text border-transparent',
  action: 'bg-owed-bg text-owed-text border-transparent',
  problem: 'bg-flag-bg text-text border-transparent',
  customer: 'bg-held-bg text-held-text border-transparent',
  neutral: 'bg-sheet text-muted border-rule-strong',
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

/**
 * A small, quiet tag for a figure that rests on an assumption: square-cornered and grey, so it never reads as a status,
 * and it never breaks over two lines. Its explanation is its title.
 */
export function Tag({ title, children, note = false }: { title?: string; children: ReactNode; /** A note about a row (few data), not a label on a figure. */ note?: boolean }) {
  return (
    <span
      data-tone={note ? 'note' : 'label'}
      title={title}
      className={`inline-flex h-5 flex-none items-center whitespace-nowrap font-sans text-[0.6875rem] font-medium leading-4 text-muted ${note ? '' : 'rounded-[4px] border border-rule bg-band px-1.5'}`}
    >
      {children}
    </span>
  )
}
