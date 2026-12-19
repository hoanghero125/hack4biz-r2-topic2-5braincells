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

export function ChevronIcon({ direction, className }: IconProps & { direction: 'left' | 'right' | 'down' }) {
  const path = direction === 'left' ? 'M10 3 5 8l5 5' : direction === 'right' ? 'M6 3l5 5-5 5' : 'M3 6l5 5 5-5'
  return (
    <svg {...base} className={className}>
      <path d={path} />
    </svg>
  )
}

/** The icons of the side bar: one per entry, drawn on the same 16 px grid and line weight as the rest. */
export function OverviewIcon({ className }: IconProps) {
  return (
    <svg {...base} className={className}>
      <path d="M2.5 2.5h4.5v4.5H2.5zM9 2.5h4.5V7H9zM2.5 9H7v4.5H2.5zM9 9h4.5v4.5H9z" />
    </svg>
  )
}

export function OrdersIcon({ className }: IconProps) {
  return (
    <svg {...base} className={className}>
      <path d="M3.5 1.5h9v13l-2-1.2-2.5 1.2-2.5-1.2-2 1.2zM6 5.5h4M6 8.5h4" />
    </svg>
  )
}

export function WatchingIcon({ className }: IconProps) {
  return (
    <svg {...base} className={className}>
      <path d="M8 1.5a6.5 6.5 0 100 13 6.5 6.5 0 000-13zM8 4.5V8l2.5 1.5" />
    </svg>
  )
}

export function WorkIcon({ className }: IconProps) {
  return (
    <svg {...base} className={className}>
      <path d="M2.5 2.5h11v11h-11zM5.2 8.2l2 2 3.6-4" />
    </svg>
  )
}

export function ProposalsIcon({ className }: IconProps) {
  return (
    <svg {...base} className={className}>
      <path d="M8 1.5l5.5 2v4c0 3.2-2.3 5.6-5.5 7-3.2-1.4-5.5-3.8-5.5-7v-4zM5.7 8l1.8 1.8 3-3.3" />
    </svg>
  )
}

export function ChannelsIcon({ className }: IconProps) {
  return (
    <svg {...base} className={className}>
      <path d="M2.5 13.5h11M4.5 13.5V8.5M8 13.5v-9M11.5 13.5V6.5" />
    </svg>
  )
}

export function SignOutIcon({ className }: IconProps) {
  return (
    <svg {...base} className={className}>
      <path d="M6.5 2.5h-3v11h3M10 5l3 3-3 3M13 8H6.5" />
    </svg>
  )
}

export function GearIcon({ className }: IconProps) {
  return (
    <svg {...base} className={className}>
      <circle cx="8" cy="8" r="2.25" />
      <path d="M8 1.5v1.75M8 12.75v1.75M1.5 8h1.75M12.75 8h1.75M3.4 3.4l1.25 1.25M11.35 11.35l1.25 1.25M12.6 3.4l-1.25 1.25M4.65 11.35L3.4 12.6" />
    </svg>
  )
}
