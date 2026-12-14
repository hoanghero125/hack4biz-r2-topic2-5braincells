// End-to-end smoke against the real API (API AC-5). It holds in both modes of the API: nothing here
// names an order, a merchant, a person or a count from either data set; users and rows are taken from the page.
import { readFileSync } from 'node:fs'
import { resolve } from 'node:path'
import { expect, test, type Locator, type Page, type Response } from '@playwright/test'
import { en } from '../src/i18n/en'
import { vi } from '../src/i18n/vi'

const contract = JSON.parse(readFileSync(resolve(import.meta.dirname, '..', '..', 'docs', 'api', 'openapi.json'), 'utf8')) as {
  paths: Record<string, { get?: { parameters?: { name: string; schema: { enum?: string[] } }[] } }>
}
const CONTRACT_SORT_BY = contract.paths['/api/merchants/{merchantId}/orders']!.get!.parameters!.find((p) => p.name === 'sortBy')!.schema.enum!

const t = vi

// ---- recording every answer of the API ----------------------------------------------------------

interface Seen {
  method: string
  path: string
  status: number
}

function record(page: Page): Seen[] {
  const seen: Seen[] = []
  page.on('response', (r) => {
    const url = new URL(r.url())
    if (!url.pathname.startsWith('/api/')) return
    seen.push({ method: r.request().method(), path: url.pathname + url.search, status: r.status() })
  })
  return seen
}

/** A visitor who is not signed in asks `GET /api/session` first, and the API answers 401: that one is expected. */
function unexpectedFailures(seen: Seen[]): Seen[] {
  return seen.filter((s) => s.status >= 400 && !(s.method === 'GET' && s.path === '/api/session' && s.status === 401))
}

const isOrdersList = (r: Response) => r.request().method() === 'GET' && /\/api\/merchants\/[^/]+\/orders(\?|$)/.test(new URL(r.url()).pathname + new URL(r.url()).search)
const isOrderDetail = (r: Response) => r.request().method() === 'GET' && /\/api\/merchants\/[^/]+\/orders\/[^/?]+$/.test(new URL(r.url()).pathname)

// ---- helpers --------------------------------------------------------------------------------------

function templateRegExp(template: string): RegExp {
  const escaped = template.replace(/[.*+?^${}()|[\]\\]/g, '\\$&').replace('\\{name\\}', '.+')
  return new RegExp(`^${escaped}$`)
}

async function listWhile(page: Page, action: () => Promise<unknown>) {
  const wait = page.waitForResponse(isOrdersList)
  await action()
  const response = await wait
  const url = new URL(response.url())
  return { status: response.status(), params: url.searchParams, body: response.status() === 200 ? ((await response.json()) as { data: unknown[]; pagination: { totalItems: number; page: number; pageSize: number } }) : null }
}

async function settledTable(page: Page): Promise<Locator> {
  const table = page.getByRole('table')
  await expect(table).toBeVisible()
  await expect(table.getByRole('row').nth(1)).toBeVisible()
  return table
}
const bodyRowCount = async (table: Locator) => (await table.getByRole('row').count()) - 1

async function columnIndex(table: Locator, name: string): Promise<number> {
  const texts = await table.getByRole('columnheader').allInnerTexts()
  const index = texts.findIndex((x) => x.includes(name))
  expect(index, `a column named ${name}`).toBeGreaterThanOrEqual(0)
  return index
}

async function signInWithRole(page: Page, roles: string[], lang: 'vi' | 'en' = 'vi') {
  await page.goto('/')
  await expect(page.getByRole('heading', { name: t.signIn.title })).toBeVisible()
  const pattern = new RegExp(roles.join('|'))
  const row = page.getByRole('listitem').filter({ hasText: pattern }).first()
  await expect(row, 'the chooser lists a user with the wanted role').toBeVisible()
  await row.getByRole('button', { name: templateRegExp(lang === 'vi' ? t.signIn.signInAs : en.signIn.signInAs) }).click()
}

async function switchLanguage(page: Page, to: 'vi' | 'en') {
  const name = to === 'en' ? vi.common.language.switchToEn : en.common.language.switchToVi
  await page
    .getByRole('button', { name })
    .or(page.getByRole('radio', { name }))
    .or(page.getByRole('tab', { name }))
    .or(page.getByRole('link', { name }))
    .or(page.getByRole('menuitem', { name }))
    .first()
    .click()
}

// ---- the merchant journey ------------------------------------------------------------------------

test('API AC-5 a merchant user: rows, every sort in both directions, paging, every filter, a detail panel, language, sign-out', async ({ page }) => {
  const seen = record(page)

  // sign in as a merchant user, taken from what the chooser shows
  const firstList = page.waitForResponse(isOrdersList)
  await signInWithRole(page, [t.common.roles.MERCHANT_OWNER, t.common.roles.MERCHANT_ACCOUNTANT])
  const first = await firstList
  const firstUrl = new URL(first.url())
  expect(first.status(), 'the first orders request answers 200').toBe(200)
  expect(firstUrl.searchParams.get('sortBy')).toBe('orderTime')
  await expect(page).toHaveURL(/\/merchants\/[^/]+\/orders$/)
  const table = await settledTable(page)
  expect(await bodyRowCount(table)).toBeGreaterThan(0)

  // sort: every sortable column, both directions
  const sortable = table.getByRole('columnheader').filter({ has: page.getByRole('button') })
  expect(await sortable.count(), 'four sortable columns').toBe(CONTRACT_SORT_BY.length)
  const sortedBy: string[] = []
  for (let i = 0; i < CONTRACT_SORT_BY.length; i += 1) {
    const press = () => listWhile(page, () => sortable.nth(i).getByRole('button').click())
    const one = await press()
    const two = await press()
    expect(one.status).toBe(200)
    expect(two.status).toBe(200)
    expect(one.params.get('sortBy')).toBe(two.params.get('sortBy'))
    expect(new Set([one.params.get('sortOrder'), two.params.get('sortOrder')])).toEqual(new Set(['ASC', 'DESC']))
    sortedBy.push(one.params.get('sortBy')!)
    await settledTable(page)
  }
  expect([...sortedBy].sort()).toEqual([...CONTRACT_SORT_BY].sort())

  // page sizes and pages
  const sizeSelect = page.getByLabel(t.orders.paging.pageSize)
  const sizes = await sizeSelect.locator('option').evaluateAll((os) => os.map((o) => (o as HTMLOptionElement).value))
  expect(sizes.length).toBeGreaterThanOrEqual(2)
  for (const size of sizes) {
    const answer = await listWhile(page, () => sizeSelect.selectOption(size))
    expect(answer.status).toBe(200)
    expect(answer.params.get('pageSize')).toBe(size)
    await settledTable(page)
  }
  const smallest = [...sizes].sort((a, b) => Number(a) - Number(b))[0]!
  const small = await listWhile(page, () => sizeSelect.selectOption(smallest))
  expect(small.status).toBe(200)
  if (small.body!.pagination.totalItems > Number(smallest)) {
    const next = await listWhile(page, () => page.getByRole('button', { name: t.orders.paging.next }).click())
    expect(next.status).toBe(200)
    expect(next.params.get('page')).toBe('2')
    await settledTable(page)
    const back = await listWhile(page, () => page.getByRole('button', { name: t.orders.paging.previous }).click())
    expect(back.status).toBe(200)
  }

  // filters: channel and provider from what the first row shows; exceptions both ways
  const channelAt = await columnIndex(table, t.orders.table.columns.channel)
  const providerAt = await columnIndex(table, t.orders.table.columns.provider)
  const row = table.getByRole('row').nth(1)
  const channel = (await row.getByRole('cell').nth(channelAt).innerText()).trim()
  expect(channel.length).toBeGreaterThan(0)
  const byChannel = await listWhile(page, () => page.getByLabel(t.orders.filters.channel, { exact: true }).fill(channel))
  expect(byChannel.status).toBe(200)
  expect(byChannel.params.get('channel')).toBe(channel)
  await settledTable(page)
  for (const cell of await table.getByRole('row').locator(`td:nth-child(${channelAt + 1})`).allInnerTexts()) expect(cell.trim()).toBe(channel)
  const cleared = await listWhile(page, () => page.getByRole('button', { name: t.orders.filters.reset }).click())
  expect(cleared.status).toBe(200)
  expect(cleared.params.get('channel')).toBeNull()
  await settledTable(page)

  const providers = (await table.getByRole('row').locator(`td:nth-child(${providerAt + 1})`).allInnerTexts()).map((x) => x.trim()).filter((x) => x !== t.common.emptyValue && x !== '')
  if (providers.length > 0) {
    const byProvider = await listWhile(page, () => page.getByLabel(t.orders.filters.provider, { exact: true }).fill(providers[0]!))
    expect(byProvider.status).toBe(200)
    expect(byProvider.params.get('provider')).toBe(providers[0])
    await settledTable(page)
    const again = await listWhile(page, () => page.getByRole('button', { name: t.orders.filters.reset }).click())
    expect(again.status).toBe(200)
    await settledTable(page)
  }

  const exceptions = page.getByLabel(t.orders.filters.exceptions)
  for (const [option, value] of [
    [t.orders.filters.exceptionsOnly, 'true'],
    [t.orders.filters.withoutExceptions, 'false'],
  ] as const) {
    const answer = await listWhile(page, () => exceptions.selectOption({ label: option }))
    expect(answer.status).toBe(200)
    expect(answer.params.get('isException')).toBe(value)
    // rows, or the normal empty state (in engine mode no order is assessed yet, so "exceptions only" has none)
    await expect(page.getByRole('table').getByRole('row').nth(1).or(page.getByText(t.orders.states.empty))).toBeVisible()
    await expect(page.getByRole('alert')).toHaveCount(0)
  }
  await listWhile(page, () => exceptions.selectOption({ label: t.orders.filters.all }))
  await settledTable(page)

  // a detail panel
  const openName = templateRegExp(t.orders.table.openDetail.replace('{orderId}', '{name}'))
  const detail = page.waitForResponse(isOrderDetail)
  await table.getByRole('row').nth(1).getByRole('button', { name: openName }).click()
  expect((await detail).status()).toBe(200)
  const title = new RegExp(`^${t.orders.detail.title}`)
  const panel = page.getByRole('dialog', { name: title }).or(page.getByRole('complementary', { name: title })).or(page.getByRole('region', { name: title })).first()
  await expect(panel).toBeVisible()
  await expect(panel).toContainText(t.orders.detail.feeBreakdown)
  await panel.getByRole('button', { name: t.orders.detail.close }).click()
  await expect(panel).toBeHidden()

  // language
  await switchLanguage(page, 'en')
  await expect(page.locator('html')).toHaveAttribute('lang', 'en')
  await expect(page.getByRole('heading', { name: en.orders.title })).toBeVisible()

  // sign out
  const signedOut = page.waitForResponse((r) => r.request().method() === 'DELETE' && new URL(r.url()).pathname === '/api/session')
  await page.getByRole('button', { name: en.shell.topBar.signOut }).click()
  expect((await signedOut).status()).toBe(204)
  await expect(page.getByRole('heading', { name: en.signIn.title })).toBeVisible()
  await expect(page).toHaveURL(/\/sign-in$/)

  expect(unexpectedFailures(seen), 'no answer of /api/ was 4xx or 5xx').toEqual([])
})

// ---- the bank journey ----------------------------------------------------------------------------

test('API AC-5 a bank user lands on the merchants list, and no request of theirs fails', async ({ page }) => {
  const seen = record(page)
  const meta = (await (await page.request.get('/api/meta')).json()) as { dataSource: string }
  const merchants = page.waitForResponse((r) => r.request().method() === 'GET' && new URL(r.url()).pathname === '/api/merchants' && r.status() === 200)
  await signInWithRole(page, [t.common.roles.BANK_STAFF])
  const answer = (await (await merchants).json()) as { data: { tradeName: string }[] }
  await expect(page).toHaveURL(/\/bank$/)
  const main = page.getByRole('main')
  await expect(main).toBeVisible()
  if (meta.dataSource === 'SAMPLE') expect(answer.data.length, 'sample mode lists merchants for bank staff').toBeGreaterThan(0)
  if (answer.data.length === 0) {
    // engine mode: no merchant has shared its data with the bank yet, so the list is empty and the page says so
    await expect(main).toContainText(t.bank.empty)
  }
  for (const merchant of answer.data.slice(0, 20)) await expect(main).toContainText(merchant.tradeName)
  // plain text, not links
  for (const merchant of answer.data.slice(0, 20)) await expect(main.getByRole('link', { name: merchant.tradeName })).toHaveCount(0)
  // arrival asked for no merchant's orders
  expect(seen.filter((s) => /\/orders/.test(s.path))).toEqual([])
  expect(unexpectedFailures(seen), 'no answer of /api/ was 4xx or 5xx').toEqual([])
})
