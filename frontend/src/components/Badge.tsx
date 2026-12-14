import type { ReactNode } from 'react'

export type Tone = 'wait' | 'past' | 'unknown' | 'alert' | 'assume'

const tones: Record<Tone, string> = {
  wait: 'bg-wait-bg text-wait-text border-transparent',
  past: 'bg-past-bg text-past-text border-transparent',
  unknown: 'bg-sheet text-muted border-dashed border-rule-strong',
  alert: 'bg-alert-bg text-alert-text border-transparent',
  assume: 'bg-assume-bg text-assume-text border-transparent',
}

const dots: Record<Tone, string> = {
  wait: 'bg-wait-text',
  past: 'bg-past-text',
  unknown: 'bg-muted',
  alert: 'bg-alert-text',
  assume: 'bg-assume-text',
}

export function Badge({ tone, title, children }: { tone: Tone; title?: string; children: ReactNode }) {
  return (
    <span
      title={title}
      className={`inline-flex items-center gap-1.5 whitespace-nowrap rounded-sm border px-1.5 py-0.5 text-xs font-semibold leading-tight ${tones[tone]}`}
    >
      <span aria-hidden="true" className={`size-1.5 rounded-full ${dots[tone]}`} />
      {children}
    </span>
  )
}
