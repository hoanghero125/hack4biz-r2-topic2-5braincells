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
      <path d="M6.93 3.12L7.28 1.44L8.72 1.44L9.07 3.12L10.70 3.79L12.13 2.85L13.15 3.87L12.21 5.30L12.88 6.93L14.56 7.28L14.56 8.72L12.88 9.07L12.21 10.70L13.15 12.13L12.13 13.15L10.70 12.21L9.07 12.88L8.72 14.56L7.28 14.56L6.93 12.88L5.30 12.21L3.87 13.15L2.85 12.13L3.79 10.70L3.12 9.07L1.44 8.72L1.44 7.28L3.12 6.93L3.79 5.30L2.85 3.87L3.87 2.85L5.30 3.79Z" />
      <circle cx="8" cy="8" r="2" />
    </svg>
  )
}

/** Up and down chevrons: the row opens a menu. */
export function UpDownIcon({ className }: IconProps) {
  return (
    <svg {...base} className={className}>
      <path d="M5 6l3-3 3 3M5 10l3 3 3-3" />
    </svg>
  )
}
