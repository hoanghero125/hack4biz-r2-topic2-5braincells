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

/*
 * The icons of row actions: one per action, on the same 16 px grid and line weight as the rest. Each is shown in an
 * icon button whose name and tooltip carry the action's words; the drawing only helps the eye find it again.
 */

/** Decide: a balance, the case waits for a person to weigh it. */
export function DecideIcon({ className }: IconProps) {
  return (
    <svg {...base} className={className}>
      <path d="M8 2.5v11M5 13.5h6M3 4.5h10M3 4.5 1.5 8.5M3 4.5l1.5 4M13 4.5l-1.5 4M13 4.5l1.5 4M1.5 8.5a1.5 1.5 0 003 0zM11.5 8.5a1.5 1.5 0 003 0z" />
    </svg>
  )
}

/** Open the case file: an open folder. */
export function FolderOpenIcon({ className }: IconProps) {
  return (
    <svg {...base} className={className}>
      <path d="M2 12.5v-9h4l1.5 1.5h5v2M2 12.5l2-5.5h10l-2 5.5z" />
    </svg>
  )
}

/** Claim from the provider: a flag raised. */
export function FlagIcon({ className }: IconProps) {
  return (
    <svg {...base} className={className}>
      <path d="M3.5 14.5v-12M3.5 2.5h8.5l-2 3 2 3H3.5" />
    </svg>
  )
}

/** Refund the customer: money goes back. */
export function RefundIcon({ className }: IconProps) {
  return (
    <svg {...base} className={className}>
      <path d="M5.5 3.5l-3 3 3 3M2.5 6.5H10a3.5 3.5 0 010 7H7" />
    </svg>
  )
}

/** Correct the books: an open ledger. */
export function BookIcon({ className }: IconProps) {
  return (
    <svg {...base} className={className}>
      <path d="M8 4.5C6.5 3.5 4.5 3 2 3v9.5c2.5 0 4.5.5 6 1.5 1.5-1 3.5-1.5 6-1.5V3c-2.5 0-4.5.5-6 1.5zM8 4.5V14" />
    </svg>
  )
}

/** Correct the link between records: a chain link. */
export function LinkIcon({ className }: IconProps) {
  return (
    <svg {...base} className={className}>
      <path d="M6.5 9.5l3-3M7.5 4.5l1-1a2.5 2.5 0 013.5 3.5l-1 1M8.5 11.5l-1 1A2.5 2.5 0 014 9l1-1" />
    </svg>
  )
}

/** Review inside the business: a magnifier. */
export function SearchIcon({ className }: IconProps) {
  return (
    <svg {...base} className={className}>
      <path d="M7 2.5a4.5 4.5 0 100 9 4.5 4.5 0 000-9zM10.3 10.3l3.7 3.7" />
    </svg>
  )
}

/** Collect from the customer: money comes into the tray. */
export function CollectIcon({ className }: IconProps) {
  return (
    <svg {...base} className={className}>
      <path d="M8 2v7M5 6l3 3 3-3M2.5 9.5v4h11v-4" />
    </svg>
  )
}

/** Send documents: a paper plane. */
export function SendIcon({ className }: IconProps) {
  return (
    <svg {...base} className={className}>
      <path d="M14 2L7 9M14 2l-4.5 12L7 9 2 6.5z" />
    </svg>
  )
}

/** Answer a dispute: a speech bubble. */
export function ReplyIcon({ className }: IconProps) {
  return (
    <svg {...base} className={className}>
      <path d="M2.5 3h11v7.5H7l-3 2.5v-2.5H2.5zM5 6h6M5 8h3.5" />
    </svg>
  )
}

/** Record a bank credit: a bank. */
export function BankIcon({ className }: IconProps) {
  return (
    <svg {...base} className={className}>
      <path d="M1.5 6L8 2.5 14.5 6zM3 6.5v5M6.3 6.5v5M9.7 6.5v5M13 6.5v5M1.5 13.5h13" />
    </svg>
  )
}

/** Monitor: an eye that keeps watch. */
export function EyeIcon({ className }: IconProps) {
  return (
    <svg {...base} className={className}>
      <path d="M1.5 8S4 3.5 8 3.5 14.5 8 14.5 8 12 12.5 8 12.5 1.5 8 1.5 8zM8 6a2 2 0 100 4 2 2 0 000-4z" />
    </svg>
  )
}

/** Review and approve a proposal: a clipboard with a tick. */
export function ApproveIcon({ className }: IconProps) {
  return (
    <svg {...base} className={className}>
      <path d="M5.5 2h5v2.5h-5zM5.5 3.25h-2V14h9V3.25h-2M5.8 9.2l1.7 1.7 3-3.3" />
    </svg>
  )
}
