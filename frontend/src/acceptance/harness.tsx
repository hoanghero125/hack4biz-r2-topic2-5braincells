// Shared helpers for the acceptance tests: render the app the way main.tsx does, record API calls.
import { installDialogPolyfill } from './test/ui'
import { act, render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter, useLocation, useNavigate } from 'react-router-dom'
import { expect } from 'vitest'
import { AppRoot } from '../App'
import { createApiClient } from '../api/client'
import { createFixtureFetch } from '../api/fixtures/fetch'
import { fixtureMerchants, fixtureOrderDetails, fixtureUsers } from '../api/fixtures/data'
import { LanguageProvider, interpolate, type Language } from '../i18n'
import { en } from '../i18n/en'
import { vi } from '../i18n/vi'
import { pressAccountItem, queryAccountButton } from './test/accountMenu'

export { interpolate }
export const dict = { vi, en }

export interface Call {
  method: string
  url: string
  path: string
  params: URLSearchParams
}

function LocationProbe({
  onChange,
  onNavigate,
}: {
  onChange: (path: string) => void
  onNavigate: (go: (path: string) => void) => void
}) {
  const location = useLocation()
  const navigate = useNavigate()
  onChange(location.pathname)
  onNavigate((path) => void navigate(path))
  return null
}

export interface Harness {
  calls: Call[]
  user: ReturnType<typeof userEvent.setup>
  pathname: () => string
  /** Moves to an address inside the app, as typing it or following a link would. */
  go: (path: string) => Promise<void>
  callsTo: (method: string, pathPattern: RegExp | string) => Call[]
  lastCall: (method: string, pathPattern: RegExp | string) => Call | undefined
}

/** Renders the app at `path`. `signedInAs` signs that fixture user in before the first screen. */
export async function setup(options: {
  path: string
  signedInAs?: string
  language?: Language
  /** Answers a call itself (for failure paths); return nothing to let the fixtures answer. */
  intercept?: (call: Call) => Response | Promise<Response | undefined> | undefined
}): Promise<Harness> {
  const inner = createFixtureFetch()
  const calls: Call[] = []
  const fetchSpy = ((input: RequestInfo | URL, init?: RequestInit) => {
    const raw = input instanceof Request ? input.url : String(input)
    const url = new URL(raw, 'http://fixtures.local')
    const method = (input instanceof Request ? input.method : (init?.method ?? 'GET')).toUpperCase()
    const call = { method, url: raw, path: url.pathname, params: url.searchParams }
    calls.push(call)
    return Promise.resolve(options.intercept?.(call)).then((r) => r ?? inner(input, init))
  }) as typeof fetch
  const client = createApiClient(fetchSpy)
  if (options.signedInAs) {
    await client.signIn(options.signedInAs)
    calls.length = 0
  }
  let pathname = options.path
  let navigateTo: (path: string) => void = () => undefined
  render(
    <LanguageProvider initialLanguage={options.language ?? 'vi'}>
      <MemoryRouter initialEntries={[options.path]}>
        <LocationProbe onChange={(p) => (pathname = p)} onNavigate={(go) => (navigateTo = go)} />
        <AppRoot client={client} />
      </MemoryRouter>
    </LanguageProvider>,
  )
  const matches = (c: Call, m: string, p: RegExp | string) =>
    c.method === m && (typeof p === 'string' ? c.path === p : p.test(c.path))
  return {
    calls,
    user: userEvent.setup(),
    pathname: () => pathname,
    go: async (path) => {
      await act(async () => navigateTo(path))
    },
    callsTo: (m, p) => calls.filter((c) => matches(c, m, p)),
    lastCall: (m, p) => calls.filter((c) => matches(c, m, p)).at(-1),
  }
}

export const M1 = 'FXT-MER-001'
export const ORDERS_PATH = `/merchants/${M1}/orders`
export const ACCOUNTANT = 'FXT-USR-ACCT'

export function merchantName(id: string): string {
  return fixtureMerchants.find((m) => m.merchantId === id)?.tradeName ?? ''
}
/** The accessible name of an account's button in the sign-in list: its role and its business, not its person's name. */
export function signInName(userId: string, language: Language = 'vi'): string {
  const u = user(userId)
  const d = dict[language].signIn
  const role = dict[language].common.roles[u.role]
  return u.merchantId === null ? interpolate(d.signInAsBank, { role }) : interpolate(d.signInAs, { role, business: u.merchantId })
}
export function user(id: string) {
  const found = fixtureUsers.find((u) => u.userId === id)
  if (!found) throw new Error(`no fixture user ${id}`)
  return found
}
export function order(merchantId: string, orderId: string): ReturnType<typeof fixtureOrderDetails>[number] {
  const found = fixtureOrderDetails(merchantId).find((o) => o.orderId === orderId)
  if (!found) throw new Error(`no fixture order ${orderId}`)
  return found
}

/** Independent of the product's formatter: `1234567` -> `1.234.567`. */
export function vnd(amount: number): string {
  return String(amount).replace(/\B(?=(\d{3})+(?!\d))/g, '.')
}
/** `2026-11-05` -> `05/11/2026`. */
export function ddmmyyyy(iso: string): string {
  const [y, m, d] = iso.slice(0, 10).split('-')
  return `${d}/${m}/${y}`
}

// The first full render took up to 1,000 ms under load, the default limit of an async query.
export const FIRST_RENDER_MS = 3000

/** The Orders table once its rows have loaded. */
export async function ordersTable(): Promise<HTMLElement> {
  const table = await screen.findByRole('table', {}, { timeout: FIRST_RENDER_MS })
  await waitFor(() => expect(within(table).getAllByRole('row').length).toBeGreaterThan(1))
  return table
}
export function bodyRows(table: HTMLElement): HTMLElement[] {
  return within(table)
    .getAllByRole('row')
    .filter((r) => within(r).queryAllByRole('columnheader').length === 0)
}
export function rowOf(table: HTMLElement, orderId: string): HTMLElement {
  const row = bodyRows(table).find((r) => r.textContent?.includes(orderId))
  if (!row) throw new Error(`no row for ${orderId}`)
  return row
}
export function columnHeader(table: HTMLElement, text: string): HTMLElement {
  const th = within(table)
    .getAllByRole('columnheader')
    .find((h) => (h.textContent ?? '').includes(text))
  if (!th) throw new Error(`no column header containing "${text}"`)
  return th
}

/** The control that opens an order: a button named by `orders.table.openDetail`, else the row itself. */
export function opener(table: HTMLElement, orderId: string, lang: Language = 'vi'): HTMLElement {
  const row = rowOf(table, orderId)
  const name = interpolate(dict[lang].orders.table.openDetail, { orderId })
  return within(row).queryByRole('button', { name }) ?? within(row).queryByRole('link', { name }) ?? row
}

/** The panel that shows an order's detail: a dialog, complementary or region named by `orders.detail.title`. */
export async function findPanel(lang: Language = 'vi'): Promise<HTMLElement> {
  const title = dict[lang].orders.detail.title
  const starts = new RegExp(`^${title.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')}`)
  return waitFor(
    () => {
      for (const role of ['dialog', 'complementary', 'region'] as const) {
        const hit = screen.queryAllByRole(role, { name: starts })
        if (hit[0]) return hit[0]
      }
      throw new Error('detail panel not found')
    },
    { timeout: FIRST_RENDER_MS },
  )
}

/** Sets the language the supported way: through Settings when signed in, through the sign-in page's own switch when not. */
export async function switchLanguage(h: Harness, to: Language, from: Language = 'vi') {
  // jsdom has no modal dialog of its own.
  if (typeof HTMLDialogElement.prototype.showModal !== 'function') installDialogPolyfill()
  const settings = dict[from].settings
  if (queryAccountButton()) {
    // Signed in: the language is set in Settings, opened from the account menu as a person does it, and the dialog is closed again.
    await pressAccountItem(h.user, settings.open)
    const dialog = await screen.findByRole('dialog', { name: settings.title })
    await h.user.click(within(dialog).getByRole('tab', { name: settings.sections.language }))
    await h.user.click(within(dialog).getByRole('radio', { name: dict[from].common.language[to] }))
    await h.user.click(within(dialog).getByRole('button', { name: dict[to].settings.close }))
    await waitFor(() => expect(screen.queryByRole('dialog', { name: dict[to].settings.title })).not.toBeInTheDocument())
    return
  }
  // Not signed in: the chooser has one quiet language switch.
  const name = to === 'en' ? dict[from].common.language.switchToEn : dict[from].common.language.switchToVi
  await h.user.click(screen.getByRole('button', { name }))
}

export async function signInViaChooser(h: Harness, userId: string) {
  await h.user.click(await screen.findByRole('button', { name: signInName(userId) }))
}

/** Order ids the fixture API returns for a request URL the app made (an independent session). */
export async function expectedIds(url: string, userId = ACCOUNTANT): Promise<string[]> {
  const f = createFixtureFetch()
  await f('/api/session', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ userId }),
  })
  const body = (await (await f(url)).json()) as { data: { orderId: string }[] }
  return body.data.map((o) => o.orderId)
}

export function idsOf(rows: HTMLElement[]): string[] {
  return rows.map((r) => /FXT-ORD-\d{4}/.exec(r.textContent ?? '')?.[0] ?? '')
}

/** Sets a labelled filter, whether it is a select, a text box, a checkbox or a button. */
export async function setFilter(h: Harness, label: string, value: string | boolean, optionLabel?: string) {
  const byLabel = screen.queryAllByLabelText(label, { exact: true })
  const select = byLabel.find((e) => e.tagName === 'SELECT') as HTMLSelectElement | undefined
  if (select) {
    await h.user.selectOptions(select, optionLabel ?? String(value))
    return
  }
  const box = byLabel.find((e) => e.tagName === 'INPUT') as HTMLInputElement | undefined
  if (box && (box.type === 'checkbox' || box.type === 'radio')) {
    await h.user.click(box)
    return
  }
  if (box) {
    await h.user.clear(box)
    await h.user.type(box, String(value))
    return
  }
  const control = screen.queryAllByRole('switch', { name: label })[0] ?? screen.queryAllByRole('button', { name: label })[0]
  if (control) {
    await h.user.click(control)
    return
  }
  throw new Error(`no filter control labelled "${label}"`)
}
