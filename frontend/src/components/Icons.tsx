type IconProps = { className?: string }

const base = {
  width: 16,
  height: 16,
  viewBox: '0 0 16 16',
  fill: 'none',
  stroke: 'currentColor',
  strokeWidth: 1.5,
  strokeLinecap: 'round' as const,
  strokeLinejoin: 'round' as const,
  'aria-hidden': true,
  focusable: false,
}

/** The brand mark: money arriving into a ledger square. */
export function BrandMark({ className }: IconProps) {
  return (
    <svg width="28" height="28" viewBox="0 0 28 28" aria-hidden="true" focusable="false" className={className}>
      <rect x="1" y="1" width="26" height="26" rx="5" fill="#0a64a0" />
      <path d="M8 8h12M8 13h6" stroke="#fff" strokeWidth="2" strokeLinecap="round" />
      <path d="M12 20h8m0 0v-6m0 6-7-7" stroke="#8fd0ff" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" fill="none" />
    </svg>
  )
}

export function MenuIcon({ className }: IconProps) {
  return (
    <svg {...base} className={className}>
      <path d="M2 4h12M2 8h12M2 12h12" />
    </svg>
  )
}

export function CloseIcon({ className }: IconProps) {
  return (
    <svg {...base} className={className}>
      <path d="M3.5 3.5l9 9M12.5 3.5l-9 9" />
    </svg>
  )
}

export function SortIcon({ direction, className }: IconProps & { direction: 'asc' | 'desc' | null }) {
  return (
    <svg {...base} className={className} width="12" height="12">
      <path d="M8 2.5 4.5 6.5h7z" fill={direction === 'asc' ? 'currentColor' : 'none'} opacity={direction === 'desc' ? 0.35 : 1} />
      <path d="M8 13.5l-3.5-4h7z" fill={direction === 'desc' ? 'currentColor' : 'none'} opacity={direction === 'asc' ? 0.35 : 1} />
    </svg>
  )
}

export function ChevronIcon({ direction, className }: IconProps & { direction: 'left' | 'right' }) {
  return (
    <svg {...base} className={className}>
      <path d={direction === 'left' ? 'M10 3 5 8l5 5' : 'M6 3l5 5-5 5'} />
    </svg>
  )
}

const groupPaths: Record<string, string> = {
  dataIntake: 'M8 2v8m0 0L5 7m3 3 3-3M3 13h10',
  forecastAndOrders: 'M3 3h10v10H3zM3 6.5h10M6.5 6.5V13',
  matching: 'M2.5 5.5h8m0 0-2-2m2 2-2 2M13.5 10.5h-8m0 0 2-2m-2 2 2 2',
  causeInvestigation: 'M7 11.5a4.5 4.5 0 1 0 0-9 4.5 4.5 0 0 0 0 9zM10.5 10.5l3 3',
  proposalsAndApprovals: 'M4 2.5h8v11H4zM6.5 6l1.2 1.2L10 4.9M6.5 10.5h3',
  channelAnalysis: 'M3 13V8m4 5V3m4 10V6m2 7H2',
}

export function GroupIcon({ group, className }: IconProps & { group: string }) {
  return (
    <svg {...base} className={className}>
      <path d={groupPaths[group] ?? ''} />
    </svg>
  )
}
