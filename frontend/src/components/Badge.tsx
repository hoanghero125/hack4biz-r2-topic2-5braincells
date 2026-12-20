import type { ReactNode } from 'react'

/**
 * One tone, one meaning. ok: matched, received or approved (the only green). action: money still to
 * receive, or something a person has to do (amber). problem: a record that is wrong (strong neutral: dark text
 * on a filled grey tint, 11.5:1; red is kept for error messages). customer:
 * money held for a customer. danger: refused or failed. neutral: a closed state or a plain fact. (A figure that rests on an
 * assumption carries a LabelChip, not a badge.)
 */
export type Tone = 'ok' | 'action' | 'problem' | 'customer' | 'danger' | 'neutral'

const tones: Record<Tone, string> = {
  ok: 'bg-ok-bg text-ok-text border-transparent',
  action: 'bg-owed-bg text-owed-text border-transparent',
  problem: 'bg-flag-bg text-text border-transparent',
  customer: 'bg-held-bg text-held-text border-transparent',
  danger: 'bg-danger-bg text-danger border-transparent',
  neutral: 'bg-band text-muted border-rule',
}

/**
 * A 24 px pill. The text sits directly in the pill, so the pill reads as one phrase and never relies on colour alone.
 * With `dot`, a live state (to act on, done, refused) leads with a dot in its own colour, so it stands out in a column.
 */
export function Badge({ tone, title, dot = false, children }: { tone: Tone; title?: string; dot?: boolean; children: ReactNode }) {
  return (
    <span
      data-tone={tone}
      title={title}
      className={`inline-flex h-6 items-center whitespace-nowrap rounded-full border px-2.5 text-xs font-semibold leading-4 ${tones[tone]}`}
    >
      {dot && tone !== 'neutral' && <span aria-hidden="true" className="mr-1.5 size-1.5 flex-none rounded-full bg-current" />}
      {children}
    </span>
  )
}

/**
 * A small, quiet tag for a figure that rests on an assumption: a grey pill, lighter than a status chip,
 * and it never breaks over two lines. Its explanation is its title.
 */
export function Tag({ title, children }: { title?: string; children: ReactNode }) {
  return (
    <span
      data-tone="label"
      title={title}
      className="inline-flex h-5 flex-none items-center whitespace-nowrap rounded-full border border-rule bg-band px-2 font-sans text-[0.6875rem] font-medium leading-4 text-muted"
    >
      {children}
    </span>
  )
}
