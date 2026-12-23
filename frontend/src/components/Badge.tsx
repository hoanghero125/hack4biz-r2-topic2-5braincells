import type { ReactNode } from 'react'
import { InfoIcon } from './Icons'
import { Tooltip } from './Tooltip'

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
 * A 24 px pill, its words centred by their letters (`pill-words`). The text sits directly in the pill, so the pill reads as one phrase and never relies on colour alone.
 * With `dot`, a live state (to act on, done, refused) leads with a dot in its own colour, so it stands out in a column.
 */
export function Badge({ tone, title, dot = false, children }: { tone: Tone; title?: string; dot?: boolean; children: ReactNode }) {
  return (
    <span
      data-tone={tone}
      title={title}
      className={`pill-words inline-flex h-6 items-center whitespace-nowrap rounded-full border px-2.5 text-xs font-semibold leading-4 ${tones[tone]}`}
    >
      {dot && tone !== 'neutral' && <span aria-hidden="true" className="pill-dot mr-1.5 size-1.5 flex-none rounded-full bg-current" />}
      {children}
    </span>
  )
}

/**
 * A note on a figure that rests on an assumption, read like a footnote: a small info mark and a word with a dotted
 * underline, in the quiet text colour, never over two lines. It is not a status, so it is not a pill. Its explanation
 * shows in a tip while the pointer rests on it, and a screen reader hears it as the note's description.
 */
export function Tag({ title, children }: { title?: string; children: ReactNode }) {
  const note = (
    <span
      data-tone="label"
      aria-description={title}
      className={`inline-block flex-none whitespace-nowrap font-sans text-[0.6875rem] font-medium leading-4 text-muted ${title ? 'cursor-help' : ''}`}
    >
      {/* The mark takes no room of its own: it stands in the padding at the start of the words, so the two never part when
          a narrow column wraps the note, on either side the text is aligned to. */}
      <span className="relative pl-4 underline decoration-dotted decoration-1 underline-offset-2">
        <InfoIcon className="absolute top-[0.04rem] left-0 size-3" />
        {children}
      </span>
    </span>
  )
  if (!title) return note
  return (
    <Tooltip label={title} heading={typeof children === 'string' ? children : undefined}>
      {note}
    </Tooltip>
  )
}
