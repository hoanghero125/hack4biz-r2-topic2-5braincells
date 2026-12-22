// A stand-in for the API that follows docs/api/openapi.json strictly, so a request the real API
// would refuse (a wrong sort value, a lower-case sort order) is refused here the same way.
// It does not use the app's own sample data, so these tests do not depend on it.
import { installDialogPolyfill } from './ui'
import { act, render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { readFileSync } from 'node:fs'
import { resolve } from 'node:path'
import { MemoryRouter, useLocation, useNavigate } from 'react-router-dom'
import { expect } from 'vitest'
import { AppRoot } from '../../App'
import { createApiClient } from '../../api/client'
import { holdersOf } from '../../api/fixtures/holdersData'
import type { Finding as ApiFinding, OrderSummary } from '../../api/types'
import { LanguageProvider, interpolate, type Language } from '../../i18n'
import { en } from '../../i18n/en'
import { vi } from '../../i18n/vi'
import { FIRST_RENDER_MS } from '../harness'
import { pressAccountItem, queryAccountButton } from './accountMenu'

export { interpolate }
export const dict = { vi, en }

// ---- the contract, read from the committed OpenAPI file ---------------------------------------

interface Spec {
  paths: Record<string, { get?: { parameters?: { name: string; schema: Record<string, unknown> }[] } }>
  components: { schemas: Record<string, { enum?: string[] }> }
}
const spec = JSON.parse(readFileSync(resolve(__dirname, '..', '..', '..', '..', 'docs', 'api', 'openapi.json'), 'utf8')) as Spec

export function contractEnum(name: string): string[] {
  const values = spec.components.schemas[name]?.enum
  if (!values) throw new Error(`the contract has no enum ${name}`)
  return values
}
const ordersParams = spec.paths['/api/merchants/{merchantId}/orders']!.get!.parameters!
export const SORT_BY = ordersParams.find((p) => p.name === 'sortBy')!.schema.enum as string[]
export const SORT_ORDER = contractEnum('SortOrder')

// ---- sample content (made up for these tests) --------------------------------------------------

export interface Detail {
  orderId: string
  orderTime: string
  channel: string
  provider: string | null
  contractualNetVnd: number | null
  amountDueVnd: number | null
  expectedPayoutDate: string | null
  graceEnds: string | null
  insideWindow: boolean | null
  blankReason: string | null
  labels: string[]
  rootCause: string | null
  differenceType: string | null
  exposureVnd: number | null
  isException: boolean | null
  contractId: string | null
  capturePaymentId: string | null
  clockStartedAt: string | null
  baseDay: string | null
  baseDayMovedByCutoff: boolean | null
  baseDayMovedByNonBusinessDay: boolean | null
  cutoffHour: number | null
  slaBusinessDays: number | null
  fees: { processingFeeVnd: number; commissionVnd: number; payoutDeductionVnd: number } | null
  findings: unknown[]
  moneyPosition: unknown
  dueLines: unknown[]
  booksGap?: unknown
  unpaidEitherWayVnd?: number
  determination?: { answer: string; note: string; displayName: string; role: string; recordedAt: string }
  evidence: unknown[]
  relatedOrderIds: string[]
  latestInvestigation: unknown
  proposal: unknown
  proposalIds?: string[]
}

const SUMMARY_KEYS = [
  'orderId',
  'orderTime',
  'channel',
  'provider',
  'contractualNetVnd',
  'amountDueVnd',
  'expectedPayoutDate',
  'graceEnds',
  'insideWindow',
  'blankReason',
  'labels',
  'rootCause',
  'differenceType',
  'exposureVnd',
  'isException',
] as const

const pad = (n: number, width = 2) => String(n).padStart(width, '0')
export const orderIdOf = (n: number) => `T-ORD-${pad(n, 4)}`

export function makeOrder(n: number, overrides: Partial<Detail> = {}): Detail {
  const day = 1 + (n % 27)
  return {
    orderId: orderIdOf(n),
    orderTime: `2026-10-${pad(day)}T${pad(8 + (n % 10))}:15:00+07:00`,
    channel: n % 2 === 0 ? 'CH_EVEN' : 'CH_ODD',
    provider: n % 3 === 0 ? 'PV_THREE' : 'PV_OTHER',
    contractualNetVnd: 100_000 + ((n * 7919) % 900_000),
    expectedPayoutDate: `2026-11-${pad(1 + ((n * 5) % 27))}`,
    graceEnds: `2026-11-${pad(2 + ((n * 5) % 27))}`,
    insideWindow: n % 4 === 0,
    blankReason: null,
    labels: [],
    rootCause: null,
    differenceType: null,
    exposureVnd: (n * 1_237) % 500_000,
    isException: n % 10 === 0,
    contractId: `T-CON-${pad(n, 3)}`,
    capturePaymentId: `T-PAY-${pad(n, 4)}`,
    clockStartedAt: `2026-10-${pad(day)}T10:15:00+07:00`,
    baseDay: `2026-10-${pad(day)}`,
    baseDayMovedByCutoff: false,
    baseDayMovedByNonBusinessDay: false,
    cutoffHour: 17,
    slaBusinessDays: 3,
    fees: { processingFeeVnd: 11_111, commissionVnd: 22_222, payoutDeductionVnd: 33_333 },
    findings: [],
    moneyPosition: null,
    dueLines: [],
    evidence: [],
    relatedOrderIds: [],
    latestInvestigation: null,
    proposal: null,
    ...overrides,
    // As the API gives it for an order with a capture; a test of a blank one says what is due.
    amountDueVnd: 'amountDueVnd' in overrides ? (overrides.amountDueVnd ?? null) : 'contractualNetVnd' in overrides ? (overrides.contractualNetVnd ?? null) : 100_000 + ((n * 7919) % 900_000),
  }
}

export const CAUSES = [
  { code: 'T_CAUSE_ALPHA', nameVi: 'Nguyên nhân thử nghiệm A', nameEn: 'Test cause A' },
  { code: 'T_CAUSE_NO_ENGLISH', nameVi: 'Nguyên nhân thử nghiệm B', nameEn: null },
  { code: 'T_CAUSE_GAMMA', nameVi: 'Nguyên nhân thử nghiệm C', nameEn: 'Test cause C' },
].map((c) => ({ ...c, isException: false, difficulty: 'EASY', lossStage: 'NONE', defaultOwner: null }))

// ---- findings, proposals, overview and measures (the routes the Overview reads) ------------------

export interface Finding {
  findingId: string
  orderId: string | null
  rootCause: string
  isPrimary: boolean
  state: string
  differenceType: string
  priority: string
  exposureVnd: number
  explainedAmountVnd: number | null
  bookGapVnd: number | null
  tie: string
  relatedOrderIds: string[]
  linkConflict?: { paymentId: string; gatewayOrderId: string; omsOrderId: string }
  labels: string[]
  referenceDates: unknown[]
  proposalId: string | null
  waiting: { stillDueVnd: number; recheckDate: string | null; noRecheckReason: string | null } | null
  uncovered: unknown[]
  needsPerson: boolean
  deferred: boolean
}

export const findingIdOf = (n: number) => `T-FND-${pad(n, 4)}`
export const proposalIdOf = (n: number) => `T-PRP-${pad(n, 4)}`

export function makeFinding(n: number, overrides: Partial<Finding> = {}): Finding {
  return {
    findingId: findingIdOf(n),
    orderId: orderIdOf(n),
    rootCause: 'T_CAUSE_ALPHA',
    isPrimary: true,
    state: 'PROPOSED',
    differenceType: 'LOSS',
    priority: 'MEDIUM',
    exposureVnd: 100_000 + n,
    explainedAmountVnd: null,
    bookGapVnd: null,
    tie: 'STRUCTURAL',
    relatedOrderIds: [],
    labels: [],
    referenceDates: [],
    proposalId: proposalIdOf(n),
    waiting: null,
    uncovered: [],
    needsPerson: false,
    deferred: false,
    ...overrides,
  }
}

export interface Proposal {
  proposalId: string
  state: string
  findingIds: string[]
  components: string[]
  recipientKind: string
  recipientRef: string | null
  ownerTeam: string
  actionAmountVnd: number
  changesBooks: boolean
  approvalsRequired: number
  approvalRule: string
  approvalsGiven: unknown[]
  findingChangedSinceSnapshot: boolean
  explanation: string
  journalLines: unknown[]
  draft: { vi: string; en: string }
  referenceDates: unknown[]
  source: string
  createdAt: string
  approvalRuleText: { vi: string; en: string } | null
}

export function makeProposal(n: number, overrides: Partial<Proposal> = {}): Proposal {
  return {
    proposalId: proposalIdOf(n),
    state: 'PROPOSED',
    findingIds: [findingIdOf(n)],
    components: ['CLAIM'],
    recipientKind: 'CARRIER',
    recipientRef: 'PV_THREE',
    ownerTeam: 'FINANCE',
    actionAmountVnd: 100_000 + n,
    changesBooks: false,
    approvalsRequired: 1,
    approvalRule: 'SINGLE_APPROVAL',
    approvalsGiven: [],
    findingChangedSinceSnapshot: false,
    explanation: 'test explanation',
    journalLines: [],
    draft: { vi: 'Bản nháp thử', en: 'Test draft' },
    referenceDates: [],
    source: 'LIVE',
    createdAt: '2026-12-09T09:00:00+07:00',
    approvalRuleText: { vi: 'Cần một người duyệt (thử).', en: 'One approval (test).' },
    ...overrides,
  }
}

// ---- investigations, audit events and the writes of the case screen ---------------------------------

export interface FakeReference {
  reference: string
  recordId: string | null
  table: string | null
  field: string | null
  value: number | string | boolean | null
  valueType: string | null
  labels: string[]
  isDerived: boolean
  isNamedByField: boolean
  subjectIds: string[]
}
export interface FakeHypothesis {
  cause: string
  status: 'SUPPORTED' | 'REJECTED' | 'UNRESOLVED'
  statement: { vi: string; en: string }
  evidenceFor: string[]
  evidenceAgainst: string[]
}
export interface FakeInvestigation {
  investigationId: string
  orderId: string
  status: 'RUNNING' | 'COMPLETED' | 'FAILED'
  source: 'LIVE' | 'DETERMINISTIC'
  startedAt: string
  completedAt: string | null
  steps: unknown[]
  result: {
    rootCause: string
    confidence: 'HIGH' | 'MEDIUM' | 'LOW'
    summary: string
    explanation: { vi: string; en: string } | null
    hypotheses: FakeHypothesis[]
    conclusionUnderAllHypotheses: { vi: string; en: string } | null
  } | null
  checkReport: { rule: string; passed: boolean; message: string | null; outcome: string | null }[]
  agreement: 'AGREE' | 'DISAGREE' | 'NOT_COMPARED' | 'PARTIAL' | 'NO_OPINION'
  modelServed: string | null
  promptVersion: string
  usage: unknown
  references: FakeReference[]
  attempts: unknown[]
}
export const investigationIdOf = (n: number) => `T-INV-${pad(n, 4)}`

export function makeInvestigation(n: number, overrides: Partial<FakeInvestigation> = {}): FakeInvestigation {
  return {
    investigationId: investigationIdOf(n),
    orderId: orderIdOf(n),
    status: 'COMPLETED',
    source: 'LIVE',
    startedAt: '2026-12-09T08:00:00+07:00',
    completedAt: '2026-12-09T08:05:00+07:00',
    steps: [],
    result: {
      rootCause: 'T_CAUSE_ALPHA',
      confidence: 'HIGH',
      summary: 'test summary',
      explanation: { vi: 'Giải thích thử nghiệm.', en: 'Test explanation.' },
      hypotheses: [],
      conclusionUnderAllHypotheses: null,
    },
    checkReport: [],
    agreement: 'AGREE',
    modelServed: 'test-model-9',
    promptVersion: 'p-1',
    usage: null,
    references: [],
    attempts: [],
    ...overrides,
  }
}

export interface FakeAudit {
  sequence: number
  occurredAt: string
  actorKind: 'USER' | 'AGENT' | 'SYSTEM'
  actorId: string
  actorDisplayName: string
  actorRole: string | null
  merchantId: string | null
  eventType: string
  subjectType: string
  subjectId: string
  payload: Record<string, unknown>
  previousHash: string | null
  hash: string
}
export function makeAudit(sequence: number, subjectType: string, subjectId: string, eventType: string, actor: { name: string; role: string | null }, occurredAt = '2026-12-09T09:00:00+07:00'): FakeAudit {
  return {
    sequence,
    occurredAt,
    actorKind: actor.role === null ? 'SYSTEM' : 'USER',
    actorId: `T-ACT-${sequence}`,
    actorDisplayName: actor.name,
    actorRole: actor.role,
    merchantId: MERCHANT_A_ID,
    eventType,
    subjectType,
    subjectId,
    payload: {},
    previousHash: null,
    hash: `hash-${sequence}`,
  }
}
const MERCHANT_A_ID = 'T-MER-A'

export const PACK_NOTICE = { vi: 'Không có gì được gửi đi (thử).', en: 'Nothing was sent (test).' }
const PACK_TIME = '2026-12-10T11:30:00+07:00'

/** Makes the next write of a kind answer with a refusal, whatever the request. */
export interface Refusal {
  status: number
  code: string
}

export interface Breakdown {
  totalVnd: number
  contractualVnd: number
  projectedVnd: number
  assumedCardRailVnd: number
  conflictingEvidenceVnd: number
  reportingConventionVnd: number
}
/** A breakdown whose parts add up to its total; `contractualVnd` is what is left after the labelled parts. */
export function breakdown(totalVnd: number, parts: Partial<Omit<Breakdown, 'totalVnd' | 'contractualVnd'>> = {}): Breakdown {
  const full = { projectedVnd: 0, assumedCardRailVnd: 0, conflictingEvidenceVnd: 0, reportingConventionVnd: 0, ...parts }
  const labelled = full.projectedVnd + full.assumedCardRailVnd + full.conflictingEvidenceVnd + full.reportingConventionVnd
  return { totalVnd, contractualVnd: totalVnd - labelled, ...full }
}

export interface Pile {
  orderCount: number
  amountVnd: number
  parts: Breakdown
}
export interface Overview {
  merchantId: string
  cutoffDate: string
  earnedVnd: number
  earnedParts: Breakdown
  receivedVnd: number
  piles: { matched: Pile; onTheWay: Pile; needsAction: Pile; notAssessed: Pile }
  owed: Breakdown
  held: Breakdown
  tiesOut: boolean
  priorities: unknown[]
}
export const pile = (orderCount: number, amountVnd: number): Pile => ({ orderCount, amountVnd, parts: breakdown(amountVnd) })

export function makeOverview(merchantId: string, overrides: Partial<Overview> = {}): Overview {
  return {
    merchantId,
    cutoffDate: '2026-12-10',
    earnedVnd: 7_654_321,
    earnedParts: breakdown(7_654_321),
    receivedVnd: 5_432_100,
    piles: { matched: pile(41, 5_000_501), onTheWay: pile(7, 1_300_222), needsAction: pile(9, 0), notAssessed: pile(0, 0) },
    owed: breakdown(2_222_221),
    held: breakdown(456_789),
    tiesOut: true,
    priorities: [],
    ...overrides,
  }
}

export interface MeasureRowFake {
  key: string
  orders: number
  inTransitOrders: number
  dueOrders: number
  fullyMatched: { numerator: number; denominator: number; sampleOrders: number; bps: number | null; lowVolume: boolean }
  openOwed: Breakdown
  [more: string]: unknown
}
const rate = (numerator: number, denominator: number) => ({
  numerator,
  denominator,
  sampleOrders: denominator,
  bps: denominator === 0 ? null : Math.trunc((numerator * 10_000) / denominator),
  lowVolume: false,
})
export function makeMeasureRow(
  key: string,
  v: { orders: number; dueOrders: number; matched: number; inTransit: number; owedVnd: number },
): MeasureRowFake {
  return {
    key,
    orders: v.orders,
    inTransitOrders: v.inTransit,
    notAssessedOrders: 0,
    dueOrders: v.dueOrders,
    moneyMatchedBps: null,
    fullyMatchedBps: null,
    moneyMatched: rate(v.matched, v.dueOrders),
    fullyMatched: rate(v.matched, v.dueOrders),
    secondCaptureFeesVnd: 0,
    otherDeductionsVnd: 0,
    periodCostsVnd: null,
    settledOrders: v.matched,
    grossReceivableVnd: 0,
    effectiveFeeBps: null,
    contractFeeBps: null,
    totalDeductionRateBps: null,
    effectiveFee: rate(0, 0),
    contractFee: rate(0, 0),
    contractFeeLabels: [],
    totalDeductionRate: rate(0, 0),
    unresolved: [],
    openOwed: breakdown(v.owedVnd),
    openHeld: breakdown(0),
    ageing: [],
    oldestOwedDays: null,
    oldestHeldDays: null,
    lowVolume: false,
  }
}

/** A measure row with every field the contract requires (the Overview's makeMeasureRow keeps only what it reads). */
export function makeFullMeasureRow(
  key: string,
  v: {
    orders: number
    dueOrders: number
    moneyMatched: [number, number]
    fullyMatched: [number, number]
    effectiveFeeBps: number | null
    contractFeeBps: number | null
    totalDeductionRateBps: number | null
    medianDays: string | null
    onTime: [number, number]
    owed: Breakdown
    held: Breakdown
    lowVolume?: boolean
    inTransit?: number
  },
): MeasureRowFake {
  const base = makeMeasureRow(key, { orders: v.orders, dueOrders: v.dueOrders, matched: v.fullyMatched[0], inTransit: v.inTransit ?? 0, owedVnd: v.owed.totalVnd })
  const lowVolume = v.lowVolume ?? false
  const withFlag = (r: ReturnType<typeof rate>) => ({ ...r, lowVolume })
  const none = { paymentFeeVnd: 0, commissionVnd: 0, withholdingVnd: 0, shippingMerchantVnd: 0, penaltiesVnd: 0, totalVnd: 0, assumedCardRailVnd: 0 }
  const oneRate = (bps: number | null) => ({ numerator: bps ?? 0, denominator: bps === null ? 0 : 10_000, sampleOrders: v.orders, bps, lowVolume })
  const moneyMatched = withFlag(rate(...v.moneyMatched))
  const fullyMatched = withFlag(rate(...v.fullyMatched))
  return {
    ...base,
    moneyMatchedBps: moneyMatched.bps,
    fullyMatchedBps: fullyMatched.bps,
    moneyMatched,
    fullyMatched,
    deductionsAsTaken: none,
    deductionsByContract: none,
    effectiveFeeBps: v.effectiveFeeBps,
    contractFeeBps: v.contractFeeBps,
    totalDeductionRateBps: v.totalDeductionRateBps,
    effectiveFee: oneRate(v.effectiveFeeBps),
    contractFee: oneRate(v.contractFeeBps),
    totalDeductionRate: oneRate(v.totalDeductionRateBps),
    settlement: {
      medianDays: v.medianDays,
      paidCount: v.onTime[1],
      maxDays: v.medianDays === null ? null : 9,
      onTimeRateBps: v.onTime[1] === 0 ? null : Math.trunc((v.onTime[0] * 10_000) / v.onTime[1]),
      onTime: withFlag(rate(...v.onTime)),
      unpaidPastGrace: 0,
    },
    openOwed: v.owed,
    openHeld: v.held,
    lowVolume,
  }
}

// ---- recommendation (channel advice), consents and the bank summary ------------------------------------

export interface Bilingual {
  vi: string
  en: string
}
export interface FakeFigure {
  label: string
  valueVnd: number | null
  valueBps: number | null
  status: 'CONTRACT' | 'PUBLISHED' | 'ASSUMPTION'
  source: string | null
  code: string | null
  caption: Bilingual | null
  valueVndHigh: number | null
  valueBpsHigh: number | null
  valueCount: number | null
  valueBusinessDays: number | null
  valueDays: string | null
  ratio: { numerator: number; denominator: number } | null
  labels: string[]
  excludesVat: boolean
  termId: string | null
  productText: string | null
  sourceUrl: string | null
  effectiveDate: string | null
  retrievedOn: string | null
  pricedOn: string[]
}
export function makeFigure(caption: Bilingual, over: Partial<FakeFigure> = {}): FakeFigure {
  return {
    label: 'figure',
    valueVnd: null,
    valueBps: null,
    status: 'CONTRACT',
    source: null,
    code: null,
    caption,
    valueVndHigh: null,
    valueBpsHigh: null,
    valueCount: null,
    valueBusinessDays: null,
    valueDays: null,
    ratio: null,
    labels: [],
    excludesVat: false,
    termId: null,
    productText: null,
    sourceUrl: null,
    effectiveDate: null,
    retrievedOn: null,
    pricedOn: [],
    ...over,
  }
}
export interface FakeVpbankBlock {
  service: string
  fit: 'DIRECT' | 'SUBSTITUTE' | 'ADJACENT'
  comparison: FakeFigure[]
  betterIf: string | null
  covers: string | null
  ranking: 'VPBANK_CHEAPER' | 'VPBANK_COSTLIER' | 'NOT_DECIDED' | 'NOT_RANKED'
  notRankedReasons: string[]
  betterIfText: Bilingual | null
}
export function makeVpbankBlock(over: Partial<FakeVpbankBlock> = {}): FakeVpbankBlock {
  return {
    service: 'Dịch vụ thử nghiệm',
    fit: 'DIRECT',
    comparison: [],
    betterIf: null,
    covers: 'QR_GATEWAY',
    ranking: 'NOT_RANKED',
    notRankedReasons: [],
    betterIfText: null,
    ...over,
  }
}
export interface FakeVerdict {
  channel: string
  provider: string | null
  verdict: 'KEEP' | 'CHANGE_PROVIDER' | 'ADD' | 'DROP' | 'NOT_ENOUGH_DATA'
  rule: string
  summary: string
  evidence: FakeFigure[]
  vpbank: FakeVpbankBlock | null
  reason: Bilingual | null
  alternativeProvider: string | null
  movedProviders: string[]
  addMethod: string | null
  providers: unknown[]
  vpbankBlocks: FakeVpbankBlock[]
}
export function makeVerdict(channel: string, verdict: FakeVerdict['verdict'], over: Partial<FakeVerdict> = {}): FakeVerdict {
  return {
    channel,
    provider: null,
    verdict,
    rule: 'T_RULE',
    summary: 'test summary',
    evidence: [],
    vpbank: null,
    reason: null,
    alternativeProvider: null,
    movedProviders: [],
    addMethod: null,
    providers: [],
    vpbankBlocks: [],
    ...over,
  }
}
export interface FakeRecommendation {
  merchantId: string
  source: 'LIVE' | 'DETERMINISTIC'
  inputHash: string
  generatedAt: string
  verdicts: FakeVerdict[]
  merchantVerdicts: FakeVerdict[]
}
export function makeRecommendation(merchantId: string, verdicts: FakeVerdict[], over: Partial<FakeRecommendation> = {}): FakeRecommendation {
  return { merchantId, source: 'LIVE', inputHash: 'hash-test', generatedAt: '2026-12-10T09:00:00+07:00', verdicts, merchantVerdicts: [], ...over }
}
export interface FakeConsent {
  merchantId: string
  purpose: 'BANK_ADVISORY' | 'FINANCING_PRECHECK'
  status: 'GRANTED' | 'WITHDRAWN' | 'NOT_ASKED'
  userId: string | null
  textVersion: string | null
  recordedAt: string | null
}
export function makeConsent(merchantId: string, purpose: FakeConsent['purpose'], status: FakeConsent['status'], over: Partial<FakeConsent> = {}): FakeConsent {
  const asked = status !== 'NOT_ASKED'
  return {
    merchantId,
    purpose,
    status,
    userId: asked ? OWNER : null,
    textVersion: asked ? 'old-text-version' : null,
    recordedAt: asked ? '2026-12-05T10:30:00+07:00' : null,
    ...over,
  }
}
const PURPOSES = ['BANK_ADVISORY', 'FINANCING_PRECHECK'] as const
function consentsOf(world: World, merchantId: string): FakeConsent[] {
  const stored = world.consents[merchantId] ?? []
  return PURPOSES.map((p) => stored.find((c) => c.purpose === p) ?? makeConsent(merchantId, p, 'NOT_ASKED'))
}
/** True when the owner has granted the bank-advisory purpose. */
export function bankMayRead(world: World, merchantId: string): boolean {
  return consentsOf(world, merchantId).some((c) => c.purpose === 'BANK_ADVISORY' && c.status === 'GRANTED')
}
function writesAreStored(world: World): boolean {
  const availability = world.meta.availability as { writesStored?: boolean } | undefined
  return availability?.writesStored !== false
}
function consentWriteAnswer(world: World, merchantId: string, me: { userId: string; role: string; merchantId: string | null }, body: unknown): Response {
  if (me.merchantId !== merchantId) return failure(403, 'FORBIDDEN_MERCHANT')
  if (me.role !== 'MERCHANT_OWNER') return failure(403, 'ROLE_NOT_ALLOWED')
  if (!writesAreStored(world)) return failure(501, 'NOT_AVAILABLE_YET')
  const b = body as { purpose?: string; decision?: string; textVersion?: unknown } | null
  const keys = b ? Object.keys(b) : []
  const valid =
    b !== null &&
    keys.every((k) => ['purpose', 'decision', 'textVersion'].includes(k)) &&
    contractEnum('ConsentPurpose').includes(b.purpose ?? '') &&
    contractEnum('ConsentDecision').includes(b.decision ?? '') &&
    typeof b.textVersion === 'string' &&
    b.textVersion.length > 0 &&
    b.textVersion.length <= 64
  if (!valid) return failure(422, 'VALIDATION_ERROR', [{ field: 'body', message: 'not valid' }])
  const saved = makeConsent(merchantId, b!.purpose as FakeConsent['purpose'], b!.decision === 'GRANT' ? 'GRANTED' : 'WITHDRAWN', {
    userId: me.userId,
    textVersion: b!.textVersion as string,
    recordedAt: '2026-12-10T12:00:00+07:00',
  })
  world.consents[merchantId] = [...consentsOf(world, merchantId).filter((c) => c.purpose !== saved.purpose), saved]
  return json(saved, 201)
}
function bankSummaryAnswer(world: World, me: { role: string }, merchantId: string): Response {
  if (me.role !== 'BANK_STAFF') return failure(403, 'FORBIDDEN_MERCHANT')
  const merchant = world.merchants.find((m) => m.merchantId === merchantId)
  if (!merchant) return failure(404, 'NOT_FOUND')
  if (!bankMayRead(world, merchantId)) return failure(403, 'CONSENT_REQUIRED')
  const { priorities: _priorities, ...totals } = world.overview[merchantId] ?? makeOverview(merchantId)
  void _priorities
  return json({
    merchant: { ...merchant, businessType: 'COMPANY', channels: ['CH_EVEN'], sharedWithBank: true },
    consent: consentsOf(world, merchantId).find((c) => c.purpose === 'BANK_ADVISORY'),
    totals,
    recommendation: world.recommendation[merchantId] ?? null,
  })
}

export interface World {
  meta: Record<string, unknown>
  users: { userId: string; displayName: string; role: string; merchantId: string | null }[]
  merchants: { merchantId: string; tradeName: string }[]
  orders: Record<string, Detail[]>
  /** Per merchant; a merchant with no entry gets a valid default, so a screen that reads it never meets a 404. */
  overview: Record<string, Overview>
  findings: Record<string, Finding[]>
  proposals: Record<string, Proposal[]>
  measures: Record<string, { CHANNEL: MeasureRowFake[]; PROVIDER: MeasureRowFake[]; total?: MeasureRowFake }>
  /** By investigation id. */
  investigations: Record<string, FakeInvestigation>
  /** Per merchant; a merchant with no entry answers 404. */
  recommendation: Record<string, FakeRecommendation>
  /** Per merchant; a merchant with no entry has both purposes NOT_ASKED. Writes change this list, so a second app on the same world sees them. */
  consents: Record<string, FakeConsent[]>
  audit: FakeAudit[]
  /** A refusal the next write of that kind answers with (set it on the world before the action). */
  refuse: { approvals?: Refusal; export?: Refusal; determinations?: Refusal }
}

export const MERCHANT_A = 'T-MER-A'
export const MERCHANT_B = 'T-MER-B'
export const OWNER = 'T-USR-OWNER'
export const BANK = 'T-USR-BANK'
export const TRADE_NAME_A = 'Alpha Trading Test Co'
export const TRADE_NAME_B = 'Bravo Retail Test Household'

export function makeWorld(overrides: Partial<World> = {}, metaOverrides: Record<string, unknown> = {}): World {
  return {
    meta: {
      dataSource: 'SAMPLE',
      aiAvailable: false,
      model: null,
      promptVersion: 'p-1',
      rulesVersion: 'r-1',
      runId: 'run-1',
      cutoffDate: '2026-12-10',
      dataChecksum: null,
      commit: null,
      ...metaOverrides,
    },
    users: [
      { userId: OWNER, displayName: 'Test Owner One', role: 'MERCHANT_OWNER', merchantId: MERCHANT_A },
      { userId: BANK, displayName: 'Test Bank Officer', role: 'BANK_STAFF', merchantId: null },
    ],
    merchants: [
      { merchantId: MERCHANT_A, tradeName: TRADE_NAME_A },
      { merchantId: MERCHANT_B, tradeName: TRADE_NAME_B },
    ],
    orders: { [MERCHANT_A]: Array.from({ length: 130 }, (_, i) => makeOrder(i + 1)), [MERCHANT_B]: [] },
    overview: { [MERCHANT_A]: makeOverview(MERCHANT_A), [MERCHANT_B]: makeOverview(MERCHANT_B) },
    findings: { [MERCHANT_A]: [], [MERCHANT_B]: [] },
    proposals: { [MERCHANT_A]: [], [MERCHANT_B]: [] },
    measures: {
      [MERCHANT_A]: { CHANNEL: [], PROVIDER: [] },
      [MERCHANT_B]: { CHANNEL: [], PROVIDER: [] },
    },
    investigations: {},
    recommendation: {},
    consents: {},
    audit: [],
    refuse: {},
    ...overrides,
  }
}

// ---- the fake API -----------------------------------------------------------------------------

export interface Call {
  method: string
  url: string
  path: string
  params: URLSearchParams
  status: number
  /** The parsed JSON body of a write, or null. */
  body: unknown
}

function json(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), { status, headers: { 'Content-Type': 'application/json' } })
}
export function failure(status: number, code: string, details: unknown = null): Response {
  return json({ error: { code, message: 'server words', details } }, status)
}

function listAnswer(world: World, merchantId: string, q: URLSearchParams): Response {
  const bad = (field: string) => failure(422, 'VALIDATION_ERROR', [{ field, message: 'not valid' }])
  const sortBy = q.get('sortBy') ?? 'orderTime'
  const sortOrder = q.get('sortOrder') ?? 'ASC'
  if (!SORT_BY.includes(sortBy)) return bad('sortBy')
  if (!SORT_ORDER.includes(sortOrder)) return bad('sortOrder')
  const page = q.get('page') === null ? 1 : Number(q.get('page'))
  const pageSize = q.get('pageSize') === null ? 25 : Number(q.get('pageSize'))
  if (!Number.isInteger(page) || page < 1) return bad('page')
  if (!Number.isInteger(pageSize) || pageSize < 1 || pageSize > 100) return bad('pageSize')
  const exc = q.get('isException')
  if (exc !== null && exc !== 'true' && exc !== 'false') return bad('isException')
  const difference = q.get('differenceType')
  if (difference !== null && !contractEnum('DifferenceType').includes(difference)) return bad('differenceType')
  const channel = q.get('channel')
  const provider = q.get('provider')
  const code = q.get('orderId')?.toLowerCase() ?? null
  const key = sortBy as 'orderTime' | 'expectedPayoutDate' | 'contractualNetVnd' | 'amountDueVnd' | 'exposureVnd' | 'differenceType'
  // The contract orders the status by urgency, not by the letters of its code.
  const urgency = ['LOSS', 'EXCESS', 'BOOKKEEPING', 'DELAY', 'NONE', 'NOT_ASSESSED']
  const sortValue = (o: (typeof world.orders)[string][number]) => (key === 'differenceType' ? (o.differenceType === null ? null : urgency.indexOf(o.differenceType)) : o[key])
  const sign = sortOrder === 'ASC' ? 1 : -1
  const rows = (world.orders[merchantId] ?? [])
    .filter((o) => channel === null || o.channel === channel)
    .filter((o) => provider === null || o.provider === provider)
    .filter((o) => code === null || o.orderId.toLowerCase().includes(code))
    .filter((o) => exc === null || o.isException === (exc === 'true'))
    .filter((o) => difference === null || o.differenceType === difference)
    .sort((a, b) => {
      const av = sortValue(a)
      const bv = sortValue(b)
      if (av === null && bv === null) return a.orderId.localeCompare(b.orderId)
      if (av === null) return 1
      if (bv === null) return -1
      if (av === bv) return a.orderId.localeCompare(b.orderId)
      return sign * (av < bv ? -1 : 1)
    })
  const data = rows.slice((page - 1) * pageSize, page * pageSize).map((o) => {
    const summary: Record<string, unknown> = {}
    for (const k of SUMMARY_KEYS) summary[k] = o[k]
    return summary
  })
  return json({
    data,
    pagination: { page, pageSize, totalItems: rows.length, totalPages: Math.ceil(rows.length / pageSize) },
  })
}

/** A page of `rows`, refusing a page or page size the contract refuses; `order` keeps the rows' own order. */
function pagedAnswer(rows: unknown[], q: URLSearchParams): Response {
  const bad = (field: string) => failure(422, 'VALIDATION_ERROR', [{ field, message: 'not valid' }])
  const page = q.get('page') === null ? 1 : Number(q.get('page'))
  const pageSize = q.get('pageSize') === null ? 25 : Number(q.get('pageSize'))
  if (!Number.isInteger(page) || page < 1) return bad('page')
  if (!Number.isInteger(pageSize) || pageSize < 1 || pageSize > 100) return bad('pageSize')
  const so = q.get('sortOrder')
  if (so !== null && !SORT_ORDER.includes(so)) return bad('sortOrder')
  return json({
    data: rows.slice((page - 1) * pageSize, page * pageSize),
    pagination: { page, pageSize, totalItems: rows.length, totalPages: Math.ceil(rows.length / pageSize) },
  })
}

function findingsAnswer(world: World, merchantId: string, q: URLSearchParams): Response {
  const bad = (field: string) => failure(422, 'VALIDATION_ERROR', [{ field, message: 'not valid' }])
  const state = q.get('state')
  if (state !== null && !contractEnum('FindingState').includes(state)) return bad('state')
  const difference = q.get('differenceType')
  if (difference !== null && !contractEnum('DifferenceType').includes(difference)) return bad('differenceType')
  const sortBy = q.get('sortBy')
  if (sortBy !== null && !['priority', 'exposureVnd'].includes(sortBy)) return bad('sortBy')
  const rows = (world.findings[merchantId] ?? [])
    .filter((f) => state === null || f.state === state)
    .filter((f) => difference === null || f.differenceType === difference)
  return pagedAnswer(rows, q)
}

type Me = World['users'][number]
const APPROVER_ROLES = ['MERCHANT_OWNER', 'MERCHANT_ACCOUNTANT', 'SECOND_APPROVER']
const DETERMINER_ROLES = ['MERCHANT_OWNER', 'MERCHANT_ACCOUNTANT']
const approvedBy = (p: Proposal, userId: string) => (p.approvalsGiven as { userId: string; decision: string }[]).some((a) => a.userId === userId && a.decision === 'APPROVE')
/** A proposal waits for this user when they may approve it and it is open for them. */
const awaitsUser = (p: Proposal, me: Me) =>
  APPROVER_ROLES.includes(me.role) && (p.state === 'PROPOSED' || (p.state === 'AWAITING_SECOND' && !approvedBy(p, me.userId)))

function proposalsAnswer(world: World, merchantId: string, q: URLSearchParams, me: Me): Response {
  const bad = (field: string) => failure(422, 'VALIDATION_ERROR', [{ field, message: 'not valid' }])
  const state = q.get('state')
  if (state !== null && !contractEnum('ProposalState').includes(state)) return bad('state')
  const mine = q.get('awaitingMe')
  if (mine !== null && mine !== 'true' && mine !== 'false') return bad('awaitingMe')
  const rows = (world.proposals[merchantId] ?? [])
    .filter((p) => state === null || p.state === state)
    .filter((p) => mine !== 'true' || awaitsUser(p, me))
  return pagedAnswer(rows, q)
}

function findProposal(world: World, merchantId: string, proposalId: string): Proposal | undefined {
  return (world.proposals[merchantId] ?? []).find((p) => p.proposalId === proposalId)
}

/** Keeps the order details' proposal reference in step with the proposal, as the real API answers it. */
function syncProposalState(world: World, merchantId: string, proposal: Proposal) {
  for (const o of world.orders[merchantId] ?? []) {
    const ref = o.proposal as { proposalId: string; state: string } | null
    if (ref && ref.proposalId === proposal.proposalId) ref.state = proposal.state
  }
}

function approvalAnswer(world: World, merchantId: string, proposalId: string, me: Me, body: unknown): Response {
  const forced = world.refuse.approvals
  if (forced) return failure(forced.status, forced.code)
  const proposal = findProposal(world, merchantId, proposalId)
  if (!proposal) return failure(404, 'NOT_FOUND')
  if (!APPROVER_ROLES.includes(me.role)) return failure(403, 'ROLE_NOT_ALLOWED')
  const request = body as { decision?: string; note?: string | null } | null
  if (request?.decision !== 'APPROVE' && request?.decision !== 'REJECT') return failure(422, 'VALIDATION_ERROR', [{ field: 'decision', message: 'not valid' }])
  if (request.decision === 'REJECT' && !(request.note ?? '').trim()) return failure(422, 'VALIDATION_ERROR', [{ field: 'note', message: 'a note is required' }])
  if (proposal.state === 'NEEDS_DETERMINATION') return failure(409, 'DETERMINATION_REQUIRED')
  if (['APPROVED', 'REJECTED', 'EXPORTED'].includes(proposal.state)) return failure(409, 'ALREADY_DECIDED')
  if (!['PROPOSED', 'AWAITING_SECOND'].includes(proposal.state)) return failure(409, 'INVALID_STATE')
  if (request.decision === 'APPROVE' && approvedBy(proposal, me.userId)) return failure(409, 'SECOND_APPROVER_MUST_DIFFER')
  const record = {
    userId: me.userId,
    displayName: me.displayName,
    decision: request.decision,
    decidedAt: '2026-12-10T10:00:00+07:00',
    role: me.role,
    note: request.note ?? null,
  }
  proposal.approvalsGiven.push(record)
  if (request.decision === 'REJECT') proposal.state = 'REJECTED'
  else {
    const given = (proposal.approvalsGiven as { decision: string }[]).filter((a) => a.decision === 'APPROVE').length
    proposal.state = given >= proposal.approvalsRequired ? 'APPROVED' : 'AWAITING_SECOND'
  }
  // The case's stage follows its state, as the store maps it (backend/src/mra/workflow/types.py).
  if ('lifecycle' in proposal) proposal.lifecycle = proposal.state === 'APPROVED' ? 'APPROVED' : proposal.state === 'REJECTED' ? 'DRAFT' : 'AWAITING_APPROVAL'
  syncProposalState(world, merchantId, proposal)
  return json({ proposalId, approval: record, state: proposal.state }, 201)
}

function exportAnswer(world: World, merchantId: string, proposalId: string, me: Me): Response {
  const forced = world.refuse.export
  if (forced) return failure(forced.status, forced.code)
  const proposal = findProposal(world, merchantId, proposalId)
  if (!proposal) return failure(404, 'NOT_FOUND')
  if (!APPROVER_ROLES.includes(me.role)) return failure(403, 'ROLE_NOT_ALLOWED')
  if (proposal.state !== 'APPROVED' && proposal.state !== 'EXPORTED') return failure(409, 'INVALID_STATE')
  proposal.state = 'EXPORTED'
  syncProposalState(world, merchantId, proposal)
  return json({
    proposalId,
    state: 'EXPORTED',
    title: 'Test pack title',
    draft: proposal.draft,
    journalLines: proposal.journalLines,
    referenceDates: proposal.referenceDates,
    evidenceRecordIds: [],
    notice: PACK_NOTICE,
    head: 'TESTHEAD',
    approvals: proposal.approvalsGiven,
    components: [],
    actionAmountVnd: proposal.actionAmountVnd,
    findingIds: proposal.findingIds,
    findingSnapshotHash: 'snap-1',
    exportedAt: PACK_TIME,
  })
}

let determinedCount = 0
function determinationAnswer(world: World, merchantId: string, findingId: string, me: Me, body: unknown): Response {
  const forced = world.refuse.determinations
  if (forced) return failure(forced.status, forced.code)
  const finding = (world.findings[merchantId] ?? []).find((f) => f.findingId === findingId)
  if (!finding) return failure(404, 'NOT_FOUND')
  if (!DETERMINER_ROLES.includes(me.role)) return failure(403, 'ROLE_NOT_ALLOWED')
  const request = body as { answer?: string; note?: string } | null
  if (!contractEnum('DeterminationAnswer').includes(request?.answer ?? '') || !(request?.note ?? '').trim()) {
    return failure(422, 'VALIDATION_ERROR', [{ field: 'note', message: 'not valid' }])
  }
  const orders = (world.orders[merchantId] ?? []).filter((o) => (o.findings as Finding[]).some((f) => f.findingId === findingId))
  // One answer stands; a deferral can be followed by any other.
  if (finding.state !== 'AWAITING_DETERMINATION' || (finding.deferred && request!.answer === 'DEFER')) return failure(409, 'INVALID_STATE')
  const pair = finding.tie === 'CONFLICTING' && finding.relatedOrderIds.length > 0
  const allowed = pair ? ['ACCEPT_GATEWAY_LINK', 'ACCEPT_OMS_LINK', 'DEFER'] : ['ACCEPT_RULES', 'DEFER']
  if (!allowed.includes(request!.answer!)) return failure(422, 'VALIDATION_ERROR', [{ field: 'answer', message: 'This answer does not apply' }])
  const recordedAt = '2026-12-10T10:30:00+07:00'
  for (const o of orders) o.determination = { answer: request!.answer!, note: request!.note!, displayName: me.displayName, role: me.role, recordedAt }
  let proposalRef: { proposalId: string; state: string } | null = null
  if (request!.answer === 'DEFER') {
    finding.deferred = true
    for (const o of orders) for (const f of o.findings as Finding[]) if (f.findingId === findingId) f.deferred = true
  } else {
    determinedCount += 1
    const created = makeProposal(900 + determinedCount, {
      findingIds: [findingId],
      components: pair ? ['LINK_CORRECTION', 'BOOK_CORRECTION'] : ['CLAIM'],
      recipientKind: pair ? 'INTERNAL' : 'PROVIDER',
      changesBooks: pair,
      approvalsRequired: 2,
      approvalRule: 'CHANGES_BOOKS',
      actionAmountVnd: Math.abs(finding.exposureVnd),
    })
    world.proposals[merchantId]!.push(created)
    finding.state = 'PROPOSED'
    finding.deferred = false
    finding.proposalId = created.proposalId
    proposalRef = { proposalId: created.proposalId, state: created.state }
    for (const o of world.orders[merchantId] ?? []) {
      const inner = (o.findings as Finding[]).find((f) => f.findingId === findingId)
      if (inner) {
        inner.state = 'PROPOSED'
        inner.deferred = false
        inner.proposalId = created.proposalId
        o.proposal = { ...proposalRef }
      }
    }
  }
  return json({ findingId, answer: request!.answer, recordedByUserId: me.userId, recordedAt, findingState: finding.state, proposal: proposalRef }, 201)
}

function auditAnswer(world: World, merchantId: string, q: URLSearchParams): Response {
  const subjectId = q.get('subjectId')
  const type = q.get('subjectType')
  const sign = q.get('sortOrder') === 'DESC' ? -1 : 1
  const rows = world.audit
    .filter((e) => e.merchantId === merchantId)
    .filter((e) => subjectId === null || e.subjectId === subjectId)
    .filter((e) => type === null || e.subjectType === type)
    .sort((a, b) => sign * (a.sequence - b.sequence))
  return pagedAnswer(rows, q)
}

function measuresAnswer(world: World, merchantId: string, q: URLSearchParams): Response {
  const groupBy = q.get('groupBy') ?? 'CHANNEL'
  if (!contractEnum('MeasureGroupBy').includes(groupBy)) return failure(422, 'VALIDATION_ERROR', [{ field: 'groupBy', message: 'not valid' }])
  const rows = world.measures[merchantId]?.[groupBy as 'CHANNEL' | 'PROVIDER'] ?? []
  return json({
    merchantId,
    groupBy,
    rows,
    total: world.measures[merchantId]?.total ?? makeMeasureRow('TOTAL', { orders: 0, dueOrders: 0, matched: 0, inTransit: 0, owedVnd: 0 }),
    credits: {
      salesCreditsVnd: 0,
      refundBatchesVnd: 0,
      chargebacksVnd: 0,
      bankInterestVnd: 0,
      ownerTopupsVnd: 0,
      otherCreditsVnd: 0,
    },
  })
}

function answerFor(world: World, session: { user: World['users'][number] | null }, method: string, url: URL, body: unknown): Response {
  const path = url.pathname
  if (method === 'GET' && path === '/api/meta') return json(world.meta)
  if (method === 'GET' && path === '/api/demo-users') return json({ data: world.users })
  if (path === '/api/session') {
    if (method === 'GET') return session.user ? json(session.user) : failure(401, 'NOT_SIGNED_IN')
    if (method === 'DELETE') {
      session.user = null
      return new Response(null, { status: 204 })
    }
    if (method === 'POST') {
      const found = world.users.find((u) => u.userId === (body as { userId?: string } | null)?.userId)
      if (!found) return failure(404, 'NOT_FOUND')
      session.user = found
      return json(found)
    }
  }
  const me = session.user
  if (!me) return failure(401, 'NOT_SIGNED_IN')
  if (method === 'GET' && path === '/api/reference/root-causes') return json({ data: CAUSES })
  const parts = path.split('/').filter(Boolean).map(decodeURIComponent)
  if (method === 'GET' && parts.length === 5 && parts[0] === 'api' && parts[1] === 'bank' && parts[2] === 'merchants' && parts[4] === 'summary') {
    return bankSummaryAnswer(world, me, parts[3]!)
  }
  if (method === 'POST' && parts.length === 4 && parts[0] === 'api' && parts[1] === 'merchants' && parts[3] === 'consents') {
    return consentWriteAnswer(world, parts[2]!, me, body)
  }
  if (parts[0] === 'api' && parts[1] === 'merchants' && method === 'POST' && parts.length === 6) {
    const writeMerchant = parts[2]!
    if (me.merchantId !== writeMerchant) return failure(403, 'FORBIDDEN_MERCHANT')
    if (parts[3] === 'proposals' && parts[5] === 'approvals') return approvalAnswer(world, writeMerchant, parts[4]!, me, body)
    if (parts[3] === 'proposals' && parts[5] === 'export') return exportAnswer(world, writeMerchant, parts[4]!, me)
    if (parts[3] === 'findings' && parts[5] === 'determinations') return determinationAnswer(world, writeMerchant, parts[4]!, me, body)
    return failure(404, 'NOT_FOUND')
  }
  if (method !== 'GET' || parts[0] !== 'api' || parts[1] !== 'merchants') return failure(404, 'NOT_FOUND')
  if (parts.length === 2) {
    const mine = me.merchantId === null ? world.merchants : world.merchants.filter((m) => m.merchantId === me.merchantId)
    return json({
      data: mine.map((m) => ({ ...m, businessType: 'COMPANY', channels: ['CH_EVEN'], sharedWithBank: bankMayRead(world, m.merchantId) })),
    })
  }
  const merchantId = parts[2]!
  if (me.merchantId !== merchantId) return failure(403, 'FORBIDDEN_MERCHANT')
  if (parts.length === 4 && parts[3] === 'orders') return listAnswer(world, merchantId, url.searchParams)
  if (parts.length === 4 && parts[3] === 'overview') return json(world.overview[merchantId] ?? makeOverview(merchantId))
  if (parts.length === 4 && parts[3] === 'findings') return findingsAnswer(world, merchantId, url.searchParams)
  if (parts.length === 4 && parts[3] === 'proposals') return proposalsAnswer(world, merchantId, url.searchParams, me)
  // No credit is tied to no order in this world: the side bar reads the count and finds none.
  if (parts.length === 4 && parts[3] === 'unmatched-credits') {
    const none = { openCount: 0, openAmountVnd: 0, confirmedCount: 0, noMatchCount: 0, bookedWithoutCreditCount: 0 }
    return json({ data: [], pagination: { page: 1, pageSize: 1, totalItems: 0, totalPages: 0 }, summary: none })
  }
  if (parts.length === 4 && parts[3] === 'measures') return measuresAnswer(world, merchantId, url.searchParams)
  if (parts.length === 5 && parts[3] === 'receivables' && parts[4] === 'holders') {
    const orders = (world.orders[merchantId] ?? []) as unknown as OrderSummary[]
    return json(holdersOf(merchantId, String(world.meta.cutoffDate), orders, (world.findings[merchantId] ?? []) as unknown as ApiFinding[], (provider) => (provider === null ? 'UNKNOWN' : 'GATEWAY')))
  }
  if (parts.length === 4 && parts[3] === 'consents') return json({ data: consentsOf(world, merchantId) })
  if (parts.length === 4 && parts[3] === 'recommendation') {
    const found = world.recommendation[merchantId]
    return found ? json(found) : failure(404, 'NOT_FOUND')
  }
  if (parts.length === 4 && parts[3] === 'audit-events') return auditAnswer(world, merchantId, url.searchParams)
  if (parts.length === 5 && parts[3] === 'proposals') {
    const found = findProposal(world, merchantId, parts[4]!)
    return found ? json(found) : failure(404, 'NOT_FOUND')
  }
  if (parts.length === 5 && parts[3] === 'investigations') {
    const found = world.investigations[parts[4]!]
    return found ? json(found) : failure(404, 'NOT_FOUND')
  }
  if (parts.length === 5 && parts[3] === 'orders') {
    const found = (world.orders[merchantId] ?? []).find((o) => o.orderId === parts[4])
    return found ? json(found) : failure(404, 'NOT_FOUND')
  }
  return failure(404, 'NOT_FOUND')
}

export interface App {
  calls: Call[]
  user: ReturnType<typeof userEvent.setup>
  pathname: () => string
  /** The query string of the current address, with its leading `?` (empty when there is none). */
  search: () => string
  go: (path: string) => Promise<void>
  callsTo: (method: string, pathPattern: RegExp | string) => Call[]
  lastList: (merchantId?: string) => Call | undefined
  world: World
}

export async function openApp(options: {
  path: string
  world?: World
  signedInAs?: string
  language?: Language
  intercept?: (call: { method: string; path: string; params: URLSearchParams; body: unknown }) => Response | undefined
  /** Keeps a call waiting until the returned promise settles (to look at a screen while its data is loading). */
  hold?: (call: { method: string; path: string; params: URLSearchParams }) => Promise<unknown> | undefined
}): Promise<App> {
  const world = options.world ?? makeWorld()
  const session: { user: World['users'][number] | null } = { user: null }
  const calls: Call[] = []
  const fetchImpl = (async (input: RequestInfo | URL, init?: RequestInit) => {
    const raw = input instanceof Request ? input.url : String(input)
    const url = new URL(raw, 'http://contract.local')
    const method = (input instanceof Request ? input.method : (init?.method ?? 'GET')).toUpperCase()
    const text = typeof init?.body === 'string' ? init.body : input instanceof Request ? await input.text() : null
    const body = text ? (JSON.parse(text) as unknown) : null
    const call: Call = { method, url: raw, path: url.pathname, params: url.searchParams, status: 0, body }
    calls.push(call)
    await options.hold?.(call)
    const response = options.intercept?.(call) ?? answerFor(world, session, method, url, body)
    call.status = response.status
    return response
  }) as typeof fetch
  const client = createApiClient(fetchImpl)
  if (options.signedInAs) {
    await client.signIn(options.signedInAs)
    calls.length = 0
  }
  let pathname = options.path
  let search = ''
  let navigateTo: (path: string) => void = () => undefined
  function Probe() {
    const location = useLocation()
    const navigate = useNavigate()
    pathname = location.pathname
    search = location.search
    navigateTo = (p) => void navigate(p)
    return null
  }
  render(
    <LanguageProvider initialLanguage={options.language ?? 'vi'}>
      {/* As in main.tsx: an address change renders with the state change made beside it, not later as a transition. */}
      <MemoryRouter initialEntries={[options.path]} useTransitions={false}>
        <Probe />
        <AppRoot client={client} />
      </MemoryRouter>
    </LanguageProvider>,
  )
  const matches = (c: Call, m: string, p: RegExp | string) => c.method === m && (typeof p === 'string' ? c.path === p : p.test(c.path))
  return {
    calls,
    world,
    user: userEvent.setup(),
    pathname: () => pathname,
    search: () => search,
    go: async (p) => {
      await act(async () => navigateTo(p))
    },
    callsTo: (m, p) => calls.filter((c) => matches(c, m, p)),
    lastList: (merchantId = MERCHANT_A) => calls.filter((c) => matches(c, 'GET', `/api/merchants/${merchantId}/orders`)).at(-1),
  }
}

// ---- reading the screen -----------------------------------------------------------------------

export function bodyRows(table: HTMLElement): HTMLElement[] {
  return within(table)
    .getAllByRole('row')
    .filter((r) => within(r).queryAllByRole('columnheader').length === 0)
}
export async function ordersTable(): Promise<HTMLElement> {
  const table = await screen.findByRole('table', {}, { timeout: FIRST_RENDER_MS })
  await waitFor(() => expect(bodyRows(table).length).toBeGreaterThan(0))
  return table
}
export const idsOf = (rows: HTMLElement[]): string[] => rows.map((r) => /T-ORD-\d{4}/.exec(r.textContent ?? '')?.[0] ?? '')
export function rowOf(table: HTMLElement, orderId: string): HTMLElement {
  const row = bodyRows(table).find((r) => r.textContent?.includes(orderId))
  if (!row) throw new Error(`no row for ${orderId}`)
  return row
}
export function headers(table: HTMLElement): HTMLElement[] {
  return within(table).getAllByRole('columnheader')
}
export function sortableHeaders(table: HTMLElement): HTMLElement[] {
  return headers(table).filter((h) => within(h).queryByRole('button') !== null)
}
export function cellAt(table: HTMLElement, orderId: string, header: HTMLElement): string {
  const index = headers(table).indexOf(header)
  return (within(rowOf(table, orderId)).getAllByRole('cell')[index]?.textContent ?? '').trim()
}
/** The header of the column that is sorted now (`aria-sort` ascending or descending). */
export function sortedHeader(table: HTMLElement): HTMLElement | undefined {
  return headers(table).find((h) => ['ascending', 'descending'].includes(h.getAttribute('aria-sort') ?? ''))
}
export async function pressHeader(app: App, header: HTMLElement) {
  await app.user.click(within(header).getByRole('button'))
}
export function openerOf(table: HTMLElement, orderId: string, lang: Language = 'vi'): HTMLElement {
  const name = interpolate(dict[lang].orders.table.openDetail, { orderId })
  return within(rowOf(table, orderId)).getByRole('button', { name })
}
export async function findPanel(lang: Language = 'vi'): Promise<HTMLElement> {
  const title = dict[lang].orders.detail.title
  return waitFor(
    () => {
      for (const role of ['dialog', 'complementary', 'region'] as const) {
        const hit = screen
          .queryAllByRole(role)
          .find((e) => (e.getAttribute('aria-label') ?? '').includes(title) || (e.textContent ?? '').startsWith(title))
        if (hit && /T-ORD-\d{4}/.test(hit.textContent ?? '')) return hit
      }
      throw new Error('detail panel not found')
    },
    { timeout: 3000 },
  )
}

export async function signInViaChooser(app: App, userId: string, lang: Language = 'vi') {
  const found = app.world.users.find((u) => u.userId === userId)!
  const role = dict[lang].common.roles[found.role as keyof (typeof dict)['vi']['common']['roles']]
  const name = found.merchantId === null ? interpolate(dict[lang].signIn.signInAsBank, { role }) : interpolate(dict[lang].signIn.signInAs, { role, business: found.merchantId })
  await app.user.click(await screen.findByRole('button', { name }))
}

/** Sets the language the supported way: through Settings when signed in, through the sign-in page's own switch when not. */
export async function switchTo(app: App, to: Language, from: Language = to === 'en' ? 'vi' : 'en') {
  // jsdom has no modal dialog of its own.
  if (typeof HTMLDialogElement.prototype.showModal !== 'function') installDialogPolyfill()
  const settings = dict[from].settings
  if (queryAccountButton()) {
    // Signed in: the language is set in Settings, opened from the account menu as a person does it, and the dialog is closed again.
    await pressAccountItem(app.user, settings.open)
    const dialog = await screen.findByRole('dialog', { name: settings.title })
    await app.user.click(within(dialog).getByRole('radio', { name: dict[from].common.language[to] }))
    await app.user.click(within(dialog).getByRole('button', { name: dict[to].settings.close }))
    await waitFor(() => expect(screen.queryByRole('dialog', { name: dict[to].settings.title })).not.toBeInTheDocument())
    return
  }
  // Not signed in: the chooser has one quiet language switch.
  const name = to === 'en' ? dict[from].common.language.switchToEn : dict[from].common.language.switchToVi
  await app.user.click(screen.getByRole('button', { name }))
}

export const ddmmyyyy = (iso: string): string => {
  const [y, m, d] = iso.slice(0, 10).split('-')
  return `${d}/${m}/${y}`
}
