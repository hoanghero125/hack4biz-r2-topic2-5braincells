// Sample data for running the front end without the API. Every sample id in the project lives here.
import type {
  BlankReason,
  DemoUser,
  FeeBreakdown,
  Label,
  Merchant,
  Meta,
  OrderDetail,
  OrderSummary,
} from '../types'

const MERCHANT_1 = 'FXT-MER-001'
const MERCHANT_2 = 'FXT-MER-002'
const MERCHANT_3 = 'FXT-MER-003'

const LONG_CHANNEL = 'MARKETPLACE_CROSS_BORDER_PREMIUM_SELLER_STOREFRONT'
const LONG_PROVIDER = 'NATIONAL_INTERBANK_CARD_ACQUIRING_PROVIDER_SERVICES'

export const fixtureMeta: Meta = {
  aiAvailable: false,
  model: null,
  promptVersion: 'fixtures-0',
  rulesVersion: 'fixtures-0',
  runId: 'FXT-RUN-001',
  cutoffDate: '2026-12-10',
  dataChecksum: 'fixtures',
  commit: 'fixtures',
  source: 'SAMPLE',
}

export const fixtureMerchants: Merchant[] = [
  { merchantId: MERCHANT_1, name: 'Công ty TNHH Bán lẻ Sao Mai' },
  { merchantId: MERCHANT_2, name: 'Hộ kinh doanh Nhà Xanh' },
  { merchantId: MERCHANT_3, name: 'Công ty Cổ phần Thương mại Đông Hải' },
]

export const fixtureUsers: DemoUser[] = [
  { userId: 'FXT-USR-OWNER', displayName: 'Nguyễn Thị Lan', role: 'MERCHANT_OWNER', merchantIds: [MERCHANT_1] },
  { userId: 'FXT-USR-ACCT', displayName: 'Trần Văn Minh', role: 'MERCHANT_ACCOUNTANT', merchantIds: [MERCHANT_1] },
  { userId: 'FXT-USR-SECOND', displayName: 'Lê Hoàng Anh', role: 'SECOND_APPROVER', merchantIds: [MERCHANT_2] },
  { userId: 'FXT-USR-ACCT2', displayName: 'Phạm Thu Hà', role: 'MERCHANT_ACCOUNTANT', merchantIds: [MERCHANT_2, MERCHANT_3] },
  { userId: 'FXT-USR-BANK', displayName: 'Đỗ Quang Huy', role: 'BANK_STAFF', merchantIds: [] },
]

const CHANNELS = ['WEBSITE', 'MOBILE_APP', 'MARKETPLACE_A', LONG_CHANNEL]
const PROVIDERS = ['PAYGATE_ONE', 'WALLET_TWO', LONG_PROVIDER]

const ORDER_COUNT_1 = 62
const ORDER_COUNT_2 = 4

const SPECIAL_BLANKS: Record<number, BlankReason> = {
  1: 'NO_PAYMENT',
  2: 'AWAITING_DELIVERY',
  3: 'NO_CAPTURE',
  4: 'CAPTURE_TIE',
  5: 'NO_CONTRACT',
  6: 'CONTRACT_OVERLAP',
  7: 'SHARED_REFERENCE',
}
const BLANK_EXCEPTIONS = new Set([1, 6])

function orderId(n: number): string {
  return `FXT-ORD-${String(n).padStart(4, '0')}`
}

function addDays(isoDate: string, days: number): string {
  const d = new Date(`${isoDate}T00:00:00Z`)
  d.setUTCDate(d.getUTCDate() + days)
  return d.toISOString().slice(0, 10)
}

function isWeekend(isoDate: string): boolean {
  const day = new Date(`${isoDate}T00:00:00Z`).getUTCDay()
  return day === 0 || day === 6
}

function addBusinessDays(isoDate: string, days: number): string {
  let date = isoDate
  let left = days
  while (left > 0) {
    date = addDays(date, 1)
    if (!isWeekend(date)) left -= 1
  }
  return date
}

function nextBusinessDay(isoDate: string): string {
  let date = isoDate
  while (isWeekend(date)) date = addDays(date, 1)
  return date
}

interface Spec {
  merchantId: string
  n: number
}

function build({ n }: Spec): OrderDetail {
  const blank = SPECIAL_BLANKS[n] ?? null
  const channel = n === 10 ? LONG_CHANNEL : (CHANNELS[n % CHANNELS.length] as string)
  const provider = n === 10 ? LONG_PROVIDER : (PROVIDERS[(n + Math.floor(n / 4)) % PROVIDERS.length] as string)
  const inWindowCase = n % 3 === 0 || n === 9 || n === 14
  const gross = n === 10 ? 4_567_890_123 : 150_000 + ((n * 73_000) % 4_000_000)
  const cutoffHour = 17

  const base: OrderSummary = {
    orderId: orderId(n),
    channel,
    provider: blank === 'AWAITING_DELIVERY' ? null : provider,
    capturePaymentId: null,
    contractId: null,
    fees: null,
    contractualNetVnd: null,
    expectedPayoutDate: null,
    graceEnds: null,
    insideWindow: null,
    reason: blank,
    labels: [],
    isException: BLANK_EXCEPTIONS.has(n),
    primaryCause: BLANK_EXCEPTIONS.has(n) ? 'MISSING_EVIDENCE' : null,
    differenceType: BLANK_EXCEPTIONS.has(n) ? 'UNDETERMINED' : null,
    exposureVnd: null,
  }

  if (blank !== null) {
    return {
      ...base,
      capturePaymentId: blank === 'NO_PAYMENT' || blank === 'NO_CAPTURE' ? null : `FXT-PAY-${n}`,
      clockStartedAt: null,
      baseDay: null,
      baseDayMovedForCutoff: false,
      baseDayMovedForNonBusinessDay: false,
      slaBusinessDays: null,
      cutoffHour: null,
    }
  }

  // The clock starts in the evening on some orders (past the cut-off hour) and on a weekend on others.
  const movedForCutoff = n === 11 || n === 13 || n % 7 === 2
  const movedForWeekend = n === 12 || n === 13 || n % 11 === 5
  let startDate = inWindowCase ? addDays('2026-12-06', n % 2) : addDays('2026-11-02', n % 20)
  if (movedForWeekend) {
    while (!isWeekend(startDate)) startDate = addDays(startDate, 1)
  } else {
    while (isWeekend(startDate)) startDate = addDays(startDate, 1)
  }
  const hour = movedForCutoff ? 19 : 11
  const clockStartedAt = `${startDate}T${String(hour).padStart(2, '0')}:${String(10 + (n % 50)).padStart(2, '0')}:00+07:00`
  let baseDay = startDate
  if (movedForCutoff) baseDay = addDays(baseDay, 1)
  baseDay = nextBusinessDay(baseDay)

  const sla = 2 + (n % 2)
  const expectedPayoutDate = addBusinessDays(baseDay, sla)
  const graceEnds = addDays(expectedPayoutDate, 3)
  const insideWindow = fixtureMeta.cutoffDate <= graceEnds

  const fees: FeeBreakdown = {
    processingFeeVnd: Math.floor((gross * 275) / 10_000),
    commissionVnd: channel === 'WEBSITE' ? 0 : Math.floor((gross * 5) / 100),
    payoutDeductionVnd: 1_000 * (n % 3),
  }
  const net = gross - fees.processingFeeVnd - fees.commissionVnd - fees.payoutDeductionVnd
  const labels: Label[] = n === 8 || n === 9 || n % 9 === 4 ? ['ASSUMED_CARD_RAIL'] : []
  const isException = !insideWindow && n % 4 === 1

  return {
    ...base,
    capturePaymentId: `FXT-PAY-${n}`,
    contractId: `FXT-CON-${(n % 3) + 1}`,
    fees,
    contractualNetVnd: net,
    expectedPayoutDate,
    graceEnds,
    insideWindow,
    labels,
    isException,
    primaryCause: isException ? (n % 2 === 0 ? 'UNDERPAID' : 'NO_PAYOUT_RECEIVED') : null,
    differenceType: isException ? (n % 2 === 0 ? 'SHORT_PAID' : 'NOT_PAID') : null,
    exposureVnd: isException ? Math.floor(net / 10) + 1_000 : null,
    clockStartedAt,
    baseDay,
    baseDayMovedForCutoff: movedForCutoff,
    baseDayMovedForNonBusinessDay: movedForWeekend,
    slaBusinessDays: sla,
    cutoffHour,
  }
}

const specs: Spec[] = [
  ...Array.from({ length: ORDER_COUNT_1 }, (_, i) => ({ merchantId: MERCHANT_1, n: i + 1 })),
  ...Array.from({ length: ORDER_COUNT_2 }, (_, i) => ({ merchantId: MERCHANT_2, n: 101 + i })),
]

const detailsByMerchant = new Map<string, OrderDetail[]>()
for (const spec of specs) {
  const list = detailsByMerchant.get(spec.merchantId) ?? []
  list.push(build(spec))
  detailsByMerchant.set(spec.merchantId, list)
}

export function fixtureOrderDetails(merchantId: string): OrderDetail[] {
  return detailsByMerchant.get(merchantId) ?? []
}

/** Every order of every merchant, as list rows. */
export const fixtureOrders: OrderSummary[] = [...detailsByMerchant.values()].flat()

const ids1 = fixtureOrderDetails(MERCHANT_1).map((o) => o.orderId)

/** Ids the tests can rely on. */
export const FIXTURE_IDS = {
  merchant1: MERCHANT_1,
  merchant2: MERCHANT_2,
  merchant3: MERCHANT_3,
  ownerUserId: 'FXT-USR-OWNER',
  accountantUserId: 'FXT-USR-ACCT',
  secondApproverUserId: 'FXT-USR-SECOND',
  otherAccountantUserId: 'FXT-USR-ACCT2',
  bankUserId: 'FXT-USR-BANK',
  longChannel: LONG_CHANNEL,
  longProvider: LONG_PROVIDER,
  orderIdsOfMerchant1: ids1,
  merchant2OrderId: orderId(101),
  /** blank reason, by order id */
  blankReasonOrderIds: Object.fromEntries(
    Object.entries(SPECIAL_BLANKS).map(([n, reason]) => [reason, orderId(Number(n))]),
  ) as Record<BlankReason, string>,
  assumedCardRailPastWindowOrderId: orderId(8),
  assumedCardRailInWindowOrderId: orderId(9),
  largeAmountLongCodesOrderId: orderId(10),
  movedForCutoffOrderId: orderId(11),
  movedForNonBusinessDayOrderId: orderId(12),
  movedForBothOrderId: orderId(13),
  inWindowOrderId: orderId(14),
  exceptionOrderId: orderId(13),
}
