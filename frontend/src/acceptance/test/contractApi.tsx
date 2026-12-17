// A stand-in for the API that follows docs/api/openapi.json strictly, so a request the real API
// would refuse (a wrong sort value, a lower-case sort order) is refused here the same way.
// It does not use the app's own sample data, so these tests do not depend on it.
import { act, render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { readFileSync } from 'node:fs'
import { resolve } from 'node:path'
import { MemoryRouter, useLocation, useNavigate } from 'react-router-dom'
import { expect } from 'vitest'
import { AppRoot } from '../../App'
import { createApiClient } from '../../api/client'
import { LanguageProvider, interpolate, type Language } from '../../i18n'
import { en } from '../../i18n/en'
import { vi } from '../../i18n/vi'
import { FIRST_RENDER_MS } from '../harness'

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
  evidence: unknown[]
  relatedOrderIds: string[]
  latestInvestigation: unknown
  proposal: unknown
}

const SUMMARY_KEYS = [
  'orderId',
  'orderTime',
  'channel',
  'provider',
  'contractualNetVnd',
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
    evidence: [],
    relatedOrderIds: [],
    latestInvestigation: null,
    proposal: null,
    ...overrides,
  }
}

export const CAUSES = [
  { code: 'T_CAUSE_ALPHA', nameVi: 'Nguyên nhân thử nghiệm A', nameEn: 'Test cause A' },
  { code: 'T_CAUSE_NO_ENGLISH', nameVi: 'Nguyên nhân thử nghiệm B', nameEn: null },
  { code: 'T_CAUSE_GAMMA', nameVi: 'Nguyên nhân thử nghiệm C', nameEn: 'Test cause C' },
].map((c) => ({ ...c, isException: false, difficulty: 'EASY', lossStage: 'NONE', defaultOwner: null }))

export interface World {
  meta: Record<string, unknown>
  users: { userId: string; displayName: string; role: string; merchantId: string | null }[]
  merchants: { merchantId: string; tradeName: string }[]
  orders: Record<string, Detail[]>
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
  const channel = q.get('channel')
  const provider = q.get('provider')
  const key = sortBy as 'orderTime' | 'expectedPayoutDate' | 'contractualNetVnd' | 'exposureVnd'
  const sign = sortOrder === 'ASC' ? 1 : -1
  const rows = (world.orders[merchantId] ?? [])
    .filter((o) => channel === null || o.channel === channel)
    .filter((o) => provider === null || o.provider === provider)
    .filter((o) => exc === null || o.isException === (exc === 'true'))
    .sort((a, b) => {
      const av = a[key]
      const bv = b[key]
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
  if (method !== 'GET' || parts[0] !== 'api' || parts[1] !== 'merchants') return failure(404, 'NOT_FOUND')
  if (parts.length === 2) {
    const mine = me.merchantId === null ? world.merchants : world.merchants.filter((m) => m.merchantId === me.merchantId)
    return json({
      data: mine.map((m) => ({ ...m, businessType: 'COMPANY', channels: ['CH_EVEN'], sharedWithBank: true })),
    })
  }
  const merchantId = parts[2]!
  if (me.merchantId !== merchantId) return failure(403, 'FORBIDDEN_MERCHANT')
  if (parts.length === 4 && parts[3] === 'orders') return listAnswer(world, merchantId, url.searchParams)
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
  intercept?: (call: { method: string; path: string; params: URLSearchParams }) => Response | undefined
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
    const call: Call = { method, url: raw, path: url.pathname, params: url.searchParams, status: 0 }
    const response = options.intercept?.(call) ?? answerFor(world, session, method, url, body)
    call.status = response.status
    calls.push(call)
    return response
  }) as typeof fetch
  const client = createApiClient(fetchImpl)
  if (options.signedInAs) {
    await client.signIn(options.signedInAs)
    calls.length = 0
  }
  let pathname = options.path
  let navigateTo: (path: string) => void = () => undefined
  function Probe() {
    const location = useLocation()
    const navigate = useNavigate()
    pathname = location.pathname
    navigateTo = (p) => void navigate(p)
    return null
  }
  render(
    <LanguageProvider initialLanguage={options.language ?? 'vi'}>
      <MemoryRouter initialEntries={[options.path]}>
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
  const name = interpolate(dict[lang].signIn.signInAs, { name: found.displayName })
  await app.user.click(await screen.findByRole('button', { name }))
}

export async function switchTo(app: App, to: Language) {
  const from: Language = to === 'en' ? 'vi' : 'en'
  const name = to === 'en' ? dict[from].common.language.switchToEn : dict[from].common.language.switchToVi
  for (const role of ['button', 'radio', 'tab', 'menuitem', 'link', 'option'] as const) {
    const el = screen.queryAllByRole(role, { name })[0]
    if (el) {
      await app.user.click(el)
      return
    }
  }
  throw new Error(`no language switch named "${name}"`)
}

export const ddmmyyyy = (iso: string): string => {
  const [y, m, d] = iso.slice(0, 10).split('-')
  return `${d}/${m}/${y}`
}
