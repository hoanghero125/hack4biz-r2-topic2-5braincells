// Hand-written request and response types for the API (design 8.1, 8.2).
// Conventions: camelCase fields, upper snake case enum values, money as whole VND integers,
// dates as `YYYY-MM-DD`, timestamps as ISO 8601 with offset. No personal data fields.
// Generated types can replace this file later; nothing else declares API types.

export type Role = 'MERCHANT_OWNER' | 'MERCHANT_ACCOUNTANT' | 'SECOND_APPROVER' | 'BANK_STAFF'

export type MetaSource = 'ENGINE' | 'SAMPLE'

export interface Meta {
  aiAvailable: boolean
  model: string | null
  promptVersion: string
  rulesVersion: string
  runId: string
  /** `YYYY-MM-DD` */
  cutoffDate: string
  dataChecksum: string
  commit: string
  source: MetaSource
}

export interface DemoUser {
  userId: string
  displayName: string
  role: Role
  merchantIds: string[]
}

export interface Merchant {
  merchantId: string
  name: string
}

/** A list that is not paged. */
export interface DataList<T> {
  data: T[]
}

export interface Pagination {
  page: number
  pageSize: number
  totalItems: number
  totalPages: number
}

export interface Paginated<T> {
  data: T[]
  pagination: Pagination
}

export const ERROR_CODES = [
  'NOT_SIGNED_IN',
  'FORBIDDEN_MERCHANT',
  'CONSENT_REQUIRED',
  'NOT_AN_APPROVER',
  'NOT_FOUND',
  'INVALID_STATE',
  'SECOND_APPROVER_MUST_DIFFER',
  'ALREADY_DECIDED',
  'STALE_FINDING',
  'DETERMINATION_REQUIRED',
  'INVESTIGATION_IN_PROGRESS',
  'VALIDATION_ERROR',
  'INTERNAL',
] as const

export type ErrorCode = (typeof ERROR_CODES)[number]

export interface ErrorBody {
  error: {
    code: ErrorCode
    message: string
    details: unknown
  }
}

export type BlankReason =
  | 'NO_PAYMENT'
  | 'AWAITING_DELIVERY'
  | 'NO_CAPTURE'
  | 'CAPTURE_TIE'
  | 'NO_CONTRACT'
  | 'CONTRACT_OVERLAP'
  | 'SHARED_REFERENCE'

export type Label = 'ASSUMED_CARD_RAIL'

export interface FeeBreakdown {
  processingFeeVnd: number
  commissionVnd: number
  payoutDeductionVnd: number
}

export interface OrderSummary {
  orderId: string
  channel: string
  provider: string | null
  capturePaymentId: string | null
  contractId: string | null
  fees: FeeBreakdown | null
  contractualNetVnd: number | null
  /** `YYYY-MM-DD` */
  expectedPayoutDate: string | null
  /** `YYYY-MM-DD` */
  graceEnds: string | null
  /** True while the order is still inside its settlement window; null when no forecast. */
  insideWindow: boolean | null
  /** Why the amount and date are blank; null when the forecast is complete. */
  reason: BlankReason | null
  labels: Label[]
  isException: boolean
  primaryCause: string | null
  differenceType: string | null
  exposureVnd: number | null
}

export interface OrderDetail extends OrderSummary {
  /** ISO 8601 timestamp with offset: when the settlement clock started. */
  clockStartedAt: string | null
  /** `YYYY-MM-DD`: the day the SLA is counted from, after any move. */
  baseDay: string | null
  baseDayMovedForCutoff: boolean
  baseDayMovedForNonBusinessDay: boolean
  slaBusinessDays: number | null
  cutoffHour: number | null
}

export type OrderSortBy =
  | 'orderId'
  | 'channel'
  | 'provider'
  | 'contractualNetVnd'
  | 'expectedPayoutDate'
  | 'exposureVnd'

export type SortOrder = 'asc' | 'desc'

export interface OrdersQuery {
  channel?: string
  provider?: string
  isException?: boolean
  page?: number
  pageSize?: number
  sortBy?: OrderSortBy
  sortOrder?: SortOrder
}
