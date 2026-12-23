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
/** The amount column sorts by the amount it shows, amountDueVnd; the contract also keeps the net amount on its own, which no column shows. */
const TABLE_SORT_BY = CONTRACT_SORT_BY.filter((by) => by !== 'contractualNetVnd')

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

// The Orders screen's own list. The Overview also lists orders (the waiting ones, `differenceType=DELAY`); that call is not this one.
const isOrdersList = (r: Response) =>
  r.request().method() === 'GET' &&
  /\/api\/merchants\/[^/]+\/orders$/.test(new URL(r.url()).pathname) &&
  !new URL(r.url()).searchParams.has('differenceType')
const isOrderDetail = (r: Response) => r.request().method() === 'GET' && /\/api\/merchants\/[^/]+\/orders\/[^/?]+$/.test(new URL(r.url()).pathname)

// ---- helpers --------------------------------------------------------------------------------------

/** The code a name on the screen stands for; a code without a name is shown as it is. */
const codeOf = (names: Record<string, string>, name: string) => Object.keys(names).find((code) => names[code] === name) ?? name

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
  // New rows replace the old ones inside a cross-fade that starts a frame or two after the answer arrives, so wait
  // for those frames and for the fade to end before reading the rows.
  await page.evaluate(() => new Promise((done) => requestAnimationFrame(() => requestAnimationFrame(() => requestAnimationFrame(done)))))
  await page.waitForFunction(() => document.getAnimations().every((a) => a.playState !== 'running'))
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
  // A row's button is named by its role and business; whatever the role, the name starts with the same words.
  await row.getByRole('button', { name: lang === 'vi' ? /^Đăng nhập: / : /^Sign in: / }).click()
}

/** Opens the account menu (the side bar's foot) and chooses one of its items. */
async function pressAccountItem(page: Page, name: string) {
  await page.locator('[data-nav-foot] button[aria-haspopup="menu"]').first().click()
  await page.getByRole('menu').getByRole('menuitem', { name, exact: true }).click()
}

async function switchLanguage(page: Page, to: 'vi' | 'en') {
  // Signed in, the language is set in the Settings dialog opened from the account menu.
  const from = to === 'en' ? vi : en
  await pressAccountItem(page, from.settings.open)
  const dialog = page.locator('dialog[open]')
  await dialog.getByRole('radio', { name: from.common.language[to] }).check({ force: true })
  await dialog.getByRole('button', { name: (to === 'en' ? en : vi).settings.close }).click()
  await expect(dialog).toHaveCount(0)
}

// ---- the Overview (UI AC-9 to AC-15) ----------------------------------------------------------------
// What the screen shows is compared with what the API answered, so it holds in sample mode and in engine mode.

const money = (n: number) => `${String(n).replace(/\B(?=(\d{3})+(?!\d))/g, '.')} ₫`
const dmy = (iso: string) => iso.slice(0, 10).split('-').reverse().join('/')

interface OverviewAnswers {
  overview?: { earnedVnd: number; receivedVnd: number; owed: { totalVnd: number }; held: { totalVnd: number } }
  measures?: { rows: { key: string }[] }
  delay?: { data: { expectedPayoutDate: string | null }[]; pagination: { totalItems: number; pageSize: number } }
}

/** Collects what the Overview's calls answered, from before the sign-in click. */
function collectOverview(page: Page): OverviewAnswers {
  const answers: OverviewAnswers = {}
  page.on('response', (r) => {
    if (r.request().method() !== 'GET' || r.status() !== 200) return
    const url = new URL(r.url())
    const merchantPath = /^\/api\/merchants\/[^/]+\/(overview|measures|orders)$/.exec(url.pathname)
    if (!merchantPath) return
    void r.json().then((body: unknown) => {
      const what = merchantPath[1]
      if (what === 'overview') answers.overview = body as OverviewAnswers['overview']
      if (what === 'measures' && url.searchParams.get('groupBy') === 'CHANNEL') answers.measures = body as OverviewAnswers['measures']
      if (what === 'orders' && url.searchParams.get('differenceType') === 'DELAY') answers.delay = body as OverviewAnswers['delay']
    })
  })
  return answers
}

async function checkOverview(page: Page, answers: OverviewAnswers) {
  const meta = (await (await page.request.get('/api/meta')).json()) as { cutoffDate: string; dataSource: string; aiAvailable: boolean }
  const main = page.getByRole('main')
  await expect(page.getByRole('heading', { level: 1, name: 'Tổng quan đối soát' })).toBeVisible()
  await expect.poll(() => answers.overview !== undefined && answers.measures !== undefined && answers.delay !== undefined, { message: 'the Overview asked for its data' }).toBe(true)

  // header: the context line holds the cut-off date, the pills follow meta
  await expect(page.getByText(`Dữ liệu đến ${dmy(meta.cutoffDate)}`, { exact: false })).toBeVisible()
  const pills = page.getByRole('status')
  await expect(pills.filter({ hasText: 'Trợ lý AI đang tắt' })).toHaveCount(meta.aiAvailable ? 0 : 1)
  await expect(pills.filter({ hasText: 'Dữ liệu mẫu · thao tác không được lưu' })).toHaveCount(meta.dataSource === 'SAMPLE' ? 1 : 0)

  // four cards with the API's figures
  const o = answers.overview!
  for (const [title, value] of [
    ['Phải thu theo hợp đồng', o.earnedVnd],
    ['Đã thu', o.receivedVnd],
    ['Thiếu hụt', o.owed.totalVnd],
    ['Thu thừa đã về tài khoản', o.held.totalVnd],
  ] as const) {
    await expect(main.getByText(title, { exact: true }).first(), title).toBeVisible()
    await expect(main.getByText(money(value), { exact: false }).first(), `${title} ${money(value)}`).toBeVisible()
  }

  // channel matching: one row per measures row
  const channelTable = main.getByRole('table').filter({ has: page.getByRole('columnheader', { name: 'Kênh', exact: true }) })
  await expect(channelTable.getByRole('columnheader')).toHaveCount(5)
  await expect(channelTable.getByRole('row')).toHaveCount(answers.measures!.rows.length + 1)

  // calendar: one button per distinct expected date (when one page holds them all)
  const day = main.getByRole('button').and(page.locator('[aria-pressed]'))
  if (answers.delay!.pagination.totalItems <= answers.delay!.pagination.pageSize) {
    const dates = new Set(answers.delay!.data.map((x) => x.expectedPayoutDate).filter((d): d is string => d !== null))
    await expect(day).toHaveCount(dates.size)
    if (dates.size > 0) {
      await expect(day.first()).toBeVisible()
      await expect(main.getByRole('button', { pressed: true })).toHaveCount(1)
    }
  }
}

// ---- the merchant journey ------------------------------------------------------------------------

test('API AC-5 a merchant user: rows, every sort in both directions, paging, every filter, a detail panel, language, sign-out', async ({ page }) => {
  const seen = record(page)
  const overviewAnswers = collectOverview(page)

  // sign in as a merchant user, taken from what the chooser shows: the Overview (UI AC-9)
  await signInWithRole(page, [t.common.roles.MERCHANT_OWNER, t.common.roles.MERCHANT_ACCOUNTANT])
  await expect(page).toHaveURL(/\/merchants\/[^/]+\/overview$/)
  await checkOverview(page, overviewAnswers)

  // then the Orders screen, from the sidebar
  const firstList = page.waitForResponse(isOrdersList)
  await page.getByRole('navigation', { name: t.shell.navigationLabel }).getByRole('link', { name: /^Đơn hàng/ }).click()
  const first = await firstList
  const firstUrl = new URL(first.url())
  expect(first.status(), 'the first orders request answers 200').toBe(200)
  expect(firstUrl.searchParams.get('sortBy')).toBe('exposureVnd')
  await expect(page).toHaveURL(/\/merchants\/[^/]+\/orders$/)
  // the Overview is still in the content area, tables and all, until the cross-fade has swapped the screens
  await expect(page.getByRole('main').getByRole('heading', { level: 1, name: t.orders.title })).toBeVisible()
  const table = await settledTable(page)
  expect(await bodyRowCount(table)).toBeGreaterThan(0)

  // sort: every sortable column, both directions
  const sortable = table.getByRole('columnheader').filter({ has: page.getByRole('button') })
  expect(await sortable.count(), 'one sortable column per key the table shows').toBe(TABLE_SORT_BY.length)
  const sortedBy: string[] = []
  for (let i = 0; i < TABLE_SORT_BY.length; i += 1) {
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
  expect([...sortedBy].sort()).toEqual([...TABLE_SORT_BY].sort())

  // page sizes and pages
  const sizeSelect = page.getByLabel(t.orders.paging.pageSize)
  const sizes = await sizeSelect.locator('option').evaluateAll((os) => os.map((o) => (o as HTMLOptionElement).value))
  expect(sizes.length).toBeGreaterThanOrEqual(2)
  // the size in use is not asked for again; the smallest one is chosen just below
  const inUse = await sizeSelect.inputValue()
  for (const size of sizes.filter((x) => x !== inUse)) {
    const answer = await listWhile(page, () => sizeSelect.selectOption(size))
    expect(answer.status).toBe(200)
    expect(answer.params.get('pageSize')).toBe(size)
    await settledTable(page)
  }
  const smallest = [...sizes].sort((a, b) => Number(a) - Number(b))[0]!
  const small = await listWhile(page, () => sizeSelect.selectOption(smallest))
  expect(small.status).toBe(200)
  expect(small.params.get('pageSize')).toBe(smallest)
  if (small.body!.pagination.totalItems > Number(smallest)) {
    const next = await listWhile(page, () => page.getByRole('button', { name: t.orders.paging.next }).click())
    expect(next.status).toBe(200)
    expect(next.params.get('page')).toBe('2')
    await settledTable(page)
    const back = await listWhile(page, () => page.getByRole('button', { name: t.orders.paging.previous }).click())
    expect(back.status).toBe(200)
  }

  // filters: channel and provider from what the first row shows; exceptions both ways
  // One cell holds the channel, then a "·" for screen readers and the provider under it when there is one.
  const channelAt = await columnIndex(table, t.orders.table.columns.channelProvider)
  const lines = (text: string) => text.split(/\n|·/).map((x) => x.trim()).filter((x) => x !== '')
  const row = table.getByRole('row').nth(1)
  const channel = lines(await row.getByRole('cell').nth(channelAt).innerText())[0]!
  expect(channel.length).toBeGreaterThan(0)
  const byChannel = await listWhile(page, () => page.getByLabel(t.orders.filters.channel, { exact: true }).selectOption({ label: channel }))
  expect(byChannel.status).toBe(200)
  // the cell shows the channel by its name; the filter asks for the code the name stands for
  expect(byChannel.params.get('channel')).toBe(codeOf(vi.common.channelNames, channel))
  await settledTable(page)
  for (const cell of await table.getByRole('row').locator(`td:nth-child(${channelAt + 1})`).allInnerTexts()) expect(lines(cell)[0]).toBe(channel)
  const cleared = await listWhile(page, () => page.getByRole('button', { name: t.orders.filters.reset }).click())
  expect(cleared.status).toBe(200)
  expect(cleared.params.get('channel')).toBeNull()
  await settledTable(page)

  const providers = (await table.getByRole('row').locator(`td:nth-child(${channelAt + 1})`).allInnerTexts()).map((x) => lines(x)[1] ?? '').filter((x) => x !== '')
  if (providers.length > 0) {
    const byProvider = await listWhile(page, () => page.getByLabel(t.orders.filters.provider, { exact: true }).selectOption({ label: providers[0]! }))
    expect(byProvider.status).toBe(200)
    expect(byProvider.params.get('provider')).toBe(codeOf(vi.common.providerNames, providers[0]!))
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
    // the list that was on show before the answer is not the answer: wait until it is no longer refreshing
    await expect(page.locator('[aria-busy="true"]')).toHaveCount(0)
    await expect(page.getByRole('alert')).toHaveCount(0)
  }
  await listWhile(page, () => exceptions.selectOption({ label: t.orders.filters.all }))
  await settledTable(page)

  // an order found by its code, then the orders whose money is due
  const code = lines(await table.getByRole('row').nth(1).getByRole('cell').first().innerText())[0]!
  const found = await listWhile(page, () => page.getByLabel(t.orders.filters.orderId, { exact: true }).fill(code))
  expect(found.status).toBe(200)
  expect(found.params.get('orderId')).toBe(code)
  await settledTable(page)
  await expect(table.getByRole('row')).toHaveCount(2)
  await listWhile(page, () => page.getByRole('button', { name: t.orders.filters.reset }).click())
  await settledTable(page)
  const due = await listWhile(page, () => page.getByLabel(t.orders.filters.status, { exact: true }).selectOption('DUE'))
  expect(due.status).toBe(200)
  expect(due.params.get('isDue')).toBe('true')
  await listWhile(page, () => page.getByRole('button', { name: t.orders.filters.reset }).click())
  await settledTable(page)

  // a detail panel
  const openName = templateRegExp(t.orders.table.openDetail.replace('{orderId}', '{name}'))
  const detail = page.waitForResponse(isOrderDetail)
  // The control is hidden until it has focus, so it is reached with the keyboard.
  await table.getByRole('row').nth(1).getByRole('button', { name: openName }).focus()
  await page.keyboard.press('Enter')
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
  await pressAccountItem(page, en.shell.topBar.signOut)
  await page.getByRole('dialog').getByRole('button', { name: en.shell.signOutAsk.confirm }).click()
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
  const answer = (await (await merchants).json()) as { data: { merchantId: string; tradeName: string; sharedWithBank: boolean }[] }
  await expect(page).toHaveURL(/\/bank$/)
  const main = page.getByRole('main')
  await expect(main).toBeVisible()
  if (meta.dataSource === 'SAMPLE') expect(answer.data.length, 'sample mode lists merchants for bank staff').toBeGreaterThan(0)
  if (answer.data.length === 0) {
    // engine mode: no merchant has shared its data with the bank yet, so the list is empty and the page says so
    await expect(main).toContainText(t.bank.empty)
  }
  for (const merchant of answer.data.slice(0, 20)) await expect(main).toContainText(merchant.tradeName)
  // a merchant that has not shared with the bank is plain text; one that has is a link to its bank summary
  for (const merchant of answer.data.slice(0, 20)) {
    const links = main.getByRole('link', { name: merchant.tradeName })
    if (merchant.sharedWithBank) {
      await expect(links).toHaveCount(1)
      await expect(links).toHaveAttribute('href', new RegExp(`/bank/merchants/${encodeURIComponent(merchant.merchantId)}$`))
    } else {
      await expect(links).toHaveCount(0)
    }
  }
  // arrival asked for no merchant's orders
  expect(seen.filter((s) => /\/orders/.test(s.path))).toEqual([])
  expect(unexpectedFailures(seen), 'no answer of /api/ was 4xx or 5xx').toEqual([])
})
