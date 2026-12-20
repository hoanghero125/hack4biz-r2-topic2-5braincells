// UI AC-26 to AC-28: Work, On the way and Proposals (S4), against the contract-based stand-in API.
// Every id, name and figure here is made up for these tests.
import { screen, waitFor, within } from '@testing-library/react'
import { beforeAll, describe, expect, it, vi } from 'vitest'
import { MERCHANT_A, contractEnum, makeFinding, makeOrder, makeProposal, makeWorld, openApp, orderIdOf, type App, type World } from './test/contractApi'
import { ACCOUNTANT_ID, BASE, ENGINE_META, N, OWNER_ID, SECOND_ID, buildCaseWorld, code } from './test/caseWorld'
import { installDialogPolyfill, main, money, norm, textOf } from './test/ui'

vi.setConfig({ testTimeout: 30_000 })
beforeAll(installDialogPolyfill)

const API = `/api/merchants/${MERCHANT_A}`
const TABS = { all: 'Tất cả', excess: 'Thu thừa', loss: 'Thiếu hụt', books: 'Sai lệch sổ sách' }
const page = () => norm(document.body.textContent)
const rowsOf = (root: HTMLElement = main()): HTMLElement[] =>
  within(root)
    .queryAllByRole('row')
    .filter((r) => within(r).queryAllByRole('columnheader').length === 0) as HTMLElement[]
const codesIn = (rows: HTMLElement[]) => rows.map((r) => /T-ORD-\d{4}/.exec(r.textContent ?? '')?.[0] ?? '')

// ---- the world of the work list -------------------------------------------------------------------

const AWAITING = [901, 902, 903]
const PROPOSED = Array.from({ length: 57 }, (_, i) => 910 + i)
const KINDS = ['LOSS', 'EXCESS', 'BOOKKEEPING'] as const

function workWorld(): World {
  const world = makeWorld({}, ENGINE_META)
  const findings = [
    ...AWAITING.map((n, i) => makeFinding(n, { state: 'AWAITING_DETERMINATION', proposalId: null, needsPerson: true, differenceType: KINDS[i % 3]!, exposureVnd: 5_000 + n })),
    ...PROPOSED.map((n, i) => makeFinding(n, { differenceType: KINDS[i % 3]!, exposureVnd: 7_000 + n, bookGapVnd: KINDS[i % 3] === 'BOOKKEEPING' ? 300 + n : null })),
    makeFinding(970, { state: 'OPEN', orderId: null, rootCause: 'T_CAUSE_GAMMA', differenceType: 'BOOKKEEPING', exposureVnd: 0, explainedAmountVnd: 80_000_000, proposalId: null }),
    makeFinding(971, { state: 'OPEN', orderId: null, rootCause: 'T_CAUSE_ALPHA', differenceType: 'BOOKKEEPING', exposureVnd: 0, explainedAmountVnd: 123_456, proposalId: null }),
    makeFinding(980, { state: 'WATCHING', differenceType: 'DELAY', exposureVnd: 0, proposalId: null, waiting: { stillDueVnd: 212_005, recheckDate: '2026-12-14', noRecheckReason: null } }),
    makeFinding(981, { state: 'WATCHING', differenceType: 'DELAY', exposureVnd: 0, proposalId: null, waiting: { stillDueVnd: 120_990, recheckDate: null, noRecheckReason: 'AWAITING_DELIVERY' } }),
    makeFinding(982, { state: 'WATCHING', differenceType: 'DELAY', exposureVnd: 0, proposalId: null, waiting: { stillDueVnd: 387_559, recheckDate: '2026-12-12', noRecheckReason: null } }),
  ]
  const delay = (n: number, expected: string, grace: string, channel: string, provider: string) =>
    makeOrder(n, { differenceType: 'DELAY', expectedPayoutDate: expected, graceEnds: grace, channel, provider, insideWindow: true, isException: false, exposureVnd: 0 })
  world.orders[MERCHANT_A] = [
    ...Array.from({ length: 5 }, (_, i) => makeOrder(i + 1)),
    delay(980, '2026-12-12', '2026-12-13', 'CH_ALPHA', 'PV_ONE'),
    delay(981, '2026-12-09', '2026-12-10', 'CH_BETA', 'PV_TWO'),
    delay(982, '2026-12-11', '2026-12-12', 'CH_ALPHA', 'PV_THREE'),
  ]
  world.findings[MERCHANT_A] = findings
  world.proposals[MERCHANT_A] = PROPOSED.map((n, i) => makeProposal(n, { components: i % 3 === 1 ? ['REFUND_CUSTOMER'] : ['CLAIM'] }))
  return world
}
const emptyWorld = (): World => {
  const world = makeWorld({}, ENGINE_META)
  world.orders[MERCHANT_A] = Array.from({ length: 5 }, (_, i) => makeOrder(i + 1))
  return world
}

async function openWork(path: string, world: World = workWorld(), as = OWNER_ID): Promise<App> {
  return openApp({ path: `${BASE}/${path}`, signedInAs: as, world })
}
const findingCalls = (app: App) => app.callsTo('GET', `${API}/findings`)
const callsFor = (app: App, state: string, kind?: string) =>
  findingCalls(app).filter((c) => c.params.get('state') === state && (kind === undefined ? !c.params.has('differenceType') : c.params.get('differenceType') === kind))

// ---- AC-26 work ------------------------------------------------------------------------------------

async function workReady(): Promise<HTMLElement> {
  await screen.findByRole('tab', { name: TABS.all }, { timeout: 5000 })
  await waitFor(() => expect(rowsOf().length).toBeGreaterThan(0), { timeout: 5000 })
  return main()
}
async function allCodesByPaging(app: App): Promise<string[]> {
  const out: string[] = []
  for (let i = 0; i < 12; i += 1) {
    out.push(...codesIn(rowsOf()))
    const next = screen.queryByRole('button', { name: 'Trang sau' })
    if (!next || (next as HTMLButtonElement).disabled || next.getAttribute('aria-disabled') === 'true') break
    const before = codesIn(rowsOf())[0]
    await app.user.click(next)
    await waitFor(() => expect(codesIn(rowsOf())[0]).not.toBe(before))
  }
  return out
}

describe('UI AC-26 work', () => {
  it('UI AC-26 the four tabs of the work list are ARIA tabs', async () => {
    await openWork('work')
    await workReady()
    expect(within(main()).getAllByRole('tab').map((t) => textOf(t))).toEqual([TABS.all, TABS.excess, TABS.loss, TABS.books])
  })

  it('UI AC-26 the h1 and the sidebar entry are the work list', async () => {
    await openWork('work')
    await workReady()
    expect(screen.getAllByRole('heading', { level: 1 })).toHaveLength(1)
    const link = within(screen.getByRole('navigation')).getByRole('link', { name: /^Việc cần làm/ })
    expect(link).toHaveAttribute('aria-current', 'page')
  })

  it('UI AC-26 "Tất cả" asks for the findings awaiting a decision and the proposed ones, with no kind', async () => {
    const app = await openWork('work')
    await workReady()
    expect(callsFor(app, 'AWAITING_DETERMINATION').length).toBeGreaterThan(0)
    expect(callsFor(app, 'PROPOSED').length).toBeGreaterThan(0)
  })

  it.each([
    ['excess', 'EXCESS'],
    ['loss', 'LOSS'],
    ['books', 'BOOKKEEPING'],
  ] as const)('UI AC-26 the tab for %s asks for both states with differenceType=%s and lists only that kind', async (tab, kind) => {
    const app = await openWork('work')
    await workReady()
    await app.user.click(screen.getByRole('tab', { name: TABS[tab] }))
    await waitFor(() => expect(callsFor(app, 'PROPOSED', kind).length).toBeGreaterThan(0))
    expect(callsFor(app, 'AWAITING_DETERMINATION', kind).length).toBeGreaterThan(0)
    const kindOf = (n: number) => KINDS[(AWAITING.includes(n) ? AWAITING.indexOf(n) : PROPOSED.indexOf(n)) % 3]
    const wanted = new Set([...AWAITING, ...PROPOSED].filter((n) => kindOf(n) === kind).map(orderIdOf))
    await waitFor(() => expect(codesIn(rowsOf()).length).toBeGreaterThan(0))
    for (const c of codesIn(rowsOf())) expect(wanted.has(c), `${c} is of kind ${kind}`).toBe(true)
  })

  it('UI AC-26 the results page, awaiting ones first, then the proposed ones in the API\'s order, each once', async () => {
    const app = await openWork('work')
    await workReady()
    const codes = await allCodesByPaging(app)
    expect(codes).toEqual([...AWAITING, ...PROPOSED].map(orderIdOf))
  })

  it('UI AC-26 a first page shorter than the whole list has a way to the next page', async () => {
    await openWork('work')
    await workReady()
    expect(rowsOf().length).toBeLessThan(60)
    expect(screen.getByRole('button', { name: 'Trang sau' })).toBeInTheDocument()
  })

  // Changed: every row has the same three actions in the same places (open the case, decide, view the proposal);
  // one that does not apply stays in its place, dimmed, and says why. It was one button per row.
  it('UI AC-26 each row has the same three actions, each named with its order code, and "Quyết định" available where a finding awaits one', async () => {
    await openWork('work')
    await workReady()
    for (const row of rowsOf()) {
      const buttons = within(row).getAllByRole('button')
      expect(buttons, textOf(row)).toHaveLength(3)
      const c = /T-ORD-\d{4}/.exec(row.textContent ?? '')![0]
      for (const b of buttons) expect(b.getAttribute('aria-label') ?? b.textContent).toContain(c)
      expect(buttons.map((b) => b.getAttribute('aria-label'))).toEqual([expect.stringMatching(/^Mở hồ sơ/), expect.stringMatching(/^Quyết định/), expect.stringMatching(/^Xem đề xuất/)])
    }
    const decide = within(rowsOf()[0]!).getAllByRole('button')[1]!
    expect(decide).not.toHaveAttribute('aria-disabled')
  })

  // Changed: so that every row keeps one height, the cause is one line, cut with an ellipsis when it does not fit and
  // shown whole in a tooltip. It is never clamped to some lines, and its whole text stays in the page for a screen reader.
  it('UI AC-26 the cause cell is one line that keeps its whole text in the page, never a clamp of lines', async () => {
    const world = workWorld()
    world.findings[MERCHANT_A] = world.findings[MERCHANT_A]!.map((f) => (f.orderId === code(901) ? { ...f, rootCause: 'T_CAUSE_NO_ENGLISH' } : f))
    await openApp({ path: `${BASE}/work`, signedInAs: OWNER_ID, world, language: 'en' })
    await waitFor(() => expect(rowsOf().length).toBeGreaterThan(0), { timeout: 5000 })
    const row = rowsOf().find((r) => r.textContent?.includes(code(901)))!
    const heads = within(main()).getAllByRole('columnheader').map((h) => textOf(h).toLowerCase())
    const cell = within(row).getAllByRole('cell')[heads.findIndex((h) => h.includes('cause'))]!
    // English shows the code when the catalogue has no English name
    expect(cell.textContent).toBe('T_CAUSE_NO_ENGLISH')
    expect(cell.querySelector('.truncate')?.textContent).toBe('T_CAUSE_NO_ENGLISH')
    expect([cell, ...cell.querySelectorAll('*')].filter((el) => /(^|\s)line-clamp/.test(el.getAttribute('class') ?? ''))).toEqual([])
    for (const other of rowsOf()) {
      const c = within(other).getAllByRole('cell')[heads.findIndex((h) => h.includes('cause'))]!
      expect([c, ...c.querySelectorAll('*')].filter((el) => /(^|\s)line-clamp/.test(el.getAttribute('class') ?? ''))).toEqual([])
    }
  })

  it('UI AC-26 an order that is only waiting is not on the work list', async () => {
    const app = await openWork('work')
    await workReady()
    const codes = await allCodesByPaging(app)
    for (const n of [980, 981, 982]) expect(codes).not.toContain(orderIdOf(n))
  })

  it('UI AC-26 the merchant-level OPEN findings sit in a closed <details>: cause name and explained amount, no action', async () => {
    const app = await openWork('work')
    await workReady()
    await waitFor(() => expect(callsFor(app, 'OPEN').length).toBeGreaterThan(0))
    const details = main().querySelector('details') as HTMLDetailsElement
    expect(details, 'a <details> element').not.toBeNull()
    expect(details.open).toBe(false)
    const text = textOf(details)
    expect(text).toContain('Nguyên nhân thử nghiệm C')
    expect(text).toContain('Nguyên nhân thử nghiệm A')
    expect(text).toContain(money(80_000_000))
    expect(text).toContain(money(123_456))
    const actions = [...details.querySelectorAll('button, a[href], [role="button"]')].filter((el) => el.closest('summary') === null)
    expect(actions, 'no action inside').toHaveLength(0)
  })

  it('UI AC-26 the OPEN findings are not rows of the list above', async () => {
    const app = await openWork('work')
    await workReady()
    const codes = await allCodesByPaging(app)
    expect(codes).toHaveLength(60)
  })

  it('UI AC-26 with nothing to do the list says so', async () => {
    await openWork('work', emptyWorld())
    await screen.findByText('Không có việc nào cần làm.', {}, { timeout: 5000 })
    expect(main().querySelector('details')).toBeNull()
  })

  it('UI AC-26 a failed call shows a message with "Thử lại" and no zero', async () => {
    const world = workWorld()
    const app = await openApp({
      path: `${BASE}/work`,
      signedInAs: OWNER_ID,
      world,
      intercept: (c) => (c.method === 'GET' && c.path === `${API}/findings` && c.params.get('state') === 'PROPOSED' ? new Response(JSON.stringify({ error: { code: 'INTERNAL', message: 'server words', details: null } }), { status: 500, headers: { 'Content-Type': 'application/json' } }) : undefined),
    })
    expect(await screen.findByRole('button', { name: 'Thử lại' }, { timeout: 5000 })).toBeInTheDocument()
    expect(screen.getAllByRole('alert').length).toBeGreaterThan(0)
    expect(page()).not.toContain('server words')
    expect(app.calls.length).toBeGreaterThan(0)
  })
})

// ---- AC-27 on the way ------------------------------------------------------------------------------

async function watchingReady(): Promise<HTMLElement> {
  await waitFor(() => expect(rowsOf().length).toBeGreaterThan(0), { timeout: 5000 })
  return screen.getByRole('table')
}
const cellsOf = (row: HTMLElement) => within(row).getAllByRole('cell').map((c) => textOf(c))

describe('UI AC-27 on the way', () => {
  it('UI AC-27 the sentence above the table says the money is inside its window and nothing is to be chased', async () => {
    await openWork('watching')
    await watchingReady()
    expect(page()).toContain('Các khoản phải thu dưới đây chưa đến hạn thanh toán theo hợp đồng nên chưa cần xử lý.')
    const link = within(screen.getByRole('navigation')).getByRole('link', { name: /^Phải thu trong hạn/ })
    expect(link).toHaveAttribute('aria-current', 'page')
  })

  it('UI AC-27 the WATCHING findings come by expected date, ascending, whatever order the API gave them', async () => {
    const app = await openWork('watching')
    const table = await watchingReady()
    expect(codesIn(rowsOf(table))).toEqual([orderIdOf(981), orderIdOf(982), orderIdOf(980)])
    expect(callsFor(app, 'WATCHING').length).toBeGreaterThan(0)
    const delay = app.callsTo('GET', `${API}/orders`).filter((c) => c.params.get('differenceType') === 'DELAY')
    expect(delay.length, 'the DELAY orders are read for channel, provider and dates').toBeGreaterThan(0)
  })

  it('UI AC-27 each row: the code as a link, channel, provider, still due, expected, deadline and the day to look again', async () => {
    await openWork('watching')
    const table = await watchingReady()
    const rows = rowsOf(table)
    const row = rows[2]!
    expect(within(row).getByRole('link', { name: new RegExp(orderIdOf(980)) })).toHaveAttribute('href', `${BASE}/orders/${orderIdOf(980)}`)
    const text = textOf(row)
    for (const v of ['CH_ALPHA', 'PV_ONE', money(212_005), '12/12/2026', '13/12/2026', '14/12/2026']) expect(text, v).toContain(v)
    const heads = within(table).getAllByRole('columnheader').map((h) => textOf(h).toLowerCase())
    for (const h of ['dự kiến', 'hạn thanh toán', 'rà soát lại']) expect(heads.some((x) => x.includes(h)), `a column "${h}"`).toBe(true)
  })

  it('UI AC-27 each date sits in the column of its name', async () => {
    await openWork('watching')
    const table = await watchingReady()
    const heads = within(table).getAllByRole('columnheader').map((h) => textOf(h).toLowerCase())
    const at = (name: string) => heads.findIndex((h) => h.includes(name))
    const cells = cellsOf(rowsOf(table)[0]!)
    expect(cells[at('dự kiến')]).toContain('09/12/2026')
    expect(cells[at('hạn thanh toán')]).toContain('10/12/2026')
  })

  it('UI AC-27 with no date to look again the reason is given in its place, not a date or an empty cell', async () => {
    await openWork('watching')
    const table = await watchingReady()
    const heads = within(table).getAllByRole('columnheader').map((h) => textOf(h).toLowerCase())
    const cell = cellsOf(rowsOf(table)[0]!)[heads.findIndex((h) => h.includes('rà soát lại'))]!
    expect(cell).not.toMatch(/\d{2}\/\d{2}\/\d{4}/)
    expect(cell).not.toBe('')
    expect(cell).not.toBe('–')
    expect(cell).not.toContain('AWAITING_DELIVERY')
  })

  it('UI AC-27 a projected order with no expected date and no deadline says "Chưa có ngày" in both cells, not a dash', async () => {
    const world = workWorld()
    world.orders[MERCHANT_A] = world.orders[MERCHANT_A]!.map((o) =>
      o.orderId === orderIdOf(982) ? { ...o, expectedPayoutDate: null, graceEnds: null, labels: ['PROJECTION'] } : o,
    )
    await openWork('watching', world)
    const table = await watchingReady()
    const heads = within(table).getAllByRole('columnheader').map((h) => textOf(h).toLowerCase())
    const at = (name: string) => heads.findIndex((h) => h.includes(name))
    const row = rowsOf(table).find((r) => r.textContent?.includes(orderIdOf(982)))!
    const cells = cellsOf(row)
    expect(cells[at('dự kiến')]).toBe('Chưa có ngày')
    expect(cells[at('hạn thanh toán')]).toBe('Chưa có ngày')
    // the row's other dates are still dates, and the undated row goes last
    expect(codesIn(rowsOf(table)).at(-1)).toBe(orderIdOf(982))
  })

  it('UI AC-27 more than 100 orders on the way: the screen reads past the first page and the 101st row shows its channel', async () => {
    const ids = Array.from({ length: 105 }, (_, i) => 1001 + i)
    const world = makeWorld({}, ENGINE_META)
    world.orders[MERCHANT_A] = ids.map((n) =>
      makeOrder(n, { differenceType: 'DELAY', channel: n === 1101 ? 'CH_BEYOND' : 'CH_ALPHA', provider: 'PV_ONE', expectedPayoutDate: '2026-12-10', graceEnds: '2026-12-11', insideWindow: true, isException: false, exposureVnd: 0 }),
    )
    world.findings[MERCHANT_A] = ids.map((n) =>
      makeFinding(n, { state: 'WATCHING', differenceType: 'DELAY', exposureVnd: 0, proposalId: null, waiting: { stillDueVnd: 10_000 + n, recheckDate: '2026-12-12', noRecheckReason: null } }),
    )
    world.proposals[MERCHANT_A] = []
    const app = await openWork('watching', world)
    const table = await watchingReady()
    await waitFor(() => expect(rowsOf(table)).toHaveLength(105))
    expect(textOf(rowsOf(table)[100]!)).toContain(orderIdOf(1101))
    expect(textOf(rowsOf(table)[100]!)).toContain('CH_BEYOND')
    expect(callsFor(app, 'WATCHING').some((c) => c.params.get('page') === '2')).toBe(true)
  })

  it('UI AC-27 no row has a button', async () => {
    await openWork('watching')
    const table = await watchingReady()
    for (const row of rowsOf(table)) expect(within(row).queryAllByRole('button'), textOf(row)).toHaveLength(0)
  })

  it('UI AC-27 with no order on the way the screen says so', async () => {
    await openWork('watching', emptyWorld())
    await screen.findByText('Không có khoản phải thu nào trong hạn.', {}, { timeout: 5000 })
  })
})

// ---- AC-28 proposals -------------------------------------------------------------------------------

async function proposalsReady(): Promise<void> {
  await waitFor(() => expect(rowsOf().length).toBeGreaterThan(0), { timeout: 5000 })
}
const pickByName = async (name: string | RegExp) => {
  for (const role of ['tab', 'button', 'link', 'radio'] as const) {
    const el = screen.queryAllByRole(role, { name })[0]
    if (el) return el
  }
  throw new Error(`no tab, button or link named ${String(name)}`)
}
const proposalRow = (n: number) => rowsOf().find((r) => r.textContent?.includes(code(n)))!
async function topDialog(): Promise<HTMLElement> {
  await waitFor(() => expect(screen.queryAllByRole('dialog').length).toBeGreaterThan(0))
  return screen.getAllByRole('dialog').at(-1)!
}
const rowButton = (n: number, action: 'Mở hồ sơ' | 'Duyệt' | 'Từ chối') =>
  within(proposalRow(n)).getAllByRole('button').find((b) => (b.getAttribute('aria-label') ?? '').startsWith(action))!
/** The confirmation dialog that a row's Approve or Reject opens at once. */
async function confirmation(label: RegExp): Promise<HTMLElement> {
  await waitFor(() => expect(screen.getAllByRole('dialog').some((d) => within(d).queryAllByRole('button').some((b) => label.test(textOf(b))))).toBe(true))
  return screen.getAllByRole('dialog').find((d) => within(d).queryAllByRole('button').some((b) => label.test(textOf(b))))!
}
/** A press on the row's task, not on its link or buttons, opens the proposal to read it. */
const openRow = (app: App, n: number) => app.user.click(within(proposalRow(n)).getAllByRole('cell')[1]!)
const awaitingCount = (n: number) => within(screen.getByRole('navigation')).getByRole('link', { name: new RegExp(`^Đề xuất và phê duyệt\\s*${n}$`) })

describe('UI AC-28 proposals', () => {
  it('UI AC-28 it opens on "Chờ tôi duyệt" with its count, asking for awaitingMe=true', async () => {
    const app = await openWork('proposals', buildCaseWorld())
    await proposalsReady()
    expect(app.callsTo('GET', `${API}/proposals`).some((c) => c.params.get('awaitingMe') === 'true')).toBe(true)
    expect(await pickByName(/^Chờ tôi duyệt/)).toBeTruthy()
    expect(textOf(await pickByName(/^Chờ tôi duyệt/))).toContain('5')
  })

  it('UI AC-28 only the proposals that wait for this user show; the sidebar entry carries the same count', async () => {
    await openWork('proposals', buildCaseWorld())
    await proposalsReady()
    expect(codesIn(rowsOf()).sort()).toEqual([N.loss, N.noInvestigation, N.excess, N.books, N.twoStepLoss].map(code).sort())
    expect(awaitingCount(5)).toBeInTheDocument()
  })

  it('UI AC-28 a person who already gave the first approval does not have that proposal in their list; another person does', async () => {
    await openWork('proposals', buildCaseWorld(), OWNER_ID)
    await proposalsReady()
    expect(codesIn(rowsOf())).not.toContain(code(N.awaitingSecond))
    expect(rowsOf()).toHaveLength(5)
  })

  it('UI AC-28 the accountant\'s list includes the proposal waiting for a second approver', async () => {
    await openWork('proposals', buildCaseWorld(), ACCOUNTANT_ID)
    await proposalsReady()
    expect(codesIn(rowsOf())).toContain(code(N.awaitingSecond))
    expect(rowsOf()).toHaveLength(6)
  })

  it('UI AC-28 columns: order code, task, amount, approvals "{given}/{required}", state, created', async () => {
    await openWork('proposals', buildCaseWorld(), ACCOUNTANT_ID)
    await proposalsReady()
    const heads = within(screen.getByRole('table')).getAllByRole('columnheader').map((h) => textOf(h))
    for (const h of ['Mã đơn', 'Việc', 'Số tiền', 'Đã duyệt', 'Trạng thái', 'Tạo lúc']) expect(heads, h).toContain(h)
    const loss = textOf(proposalRow(N.loss))
    expect(loss).toContain(code(N.loss))
    expect(loss).toMatch(/Khiếu nại/)
    expect(loss).toContain(money(407_070))
    expect(loss).toContain('0/1')
    expect(loss).toContain('09/12/2026')
    expect(textOf(proposalRow(N.awaitingSecond))).toContain('1/2')
    expect(textOf(proposalRow(N.excess))).toContain(money(931_000))
  })

  it('UI AC-28 the order code of a row comes from the findings list, by the proposal\'s findingIds', async () => {
    const app = await openWork('proposals', buildCaseWorld())
    await proposalsReady()
    expect(findingCalls(app).length).toBeGreaterThan(0)
  })

  // Changed: every row has the same three actions in the same places: open the case, approve, reject. It was one
  // "Xem và duyệt" button per row.
  it('UI AC-28 each row has the same three actions, "Mở hồ sơ", "Duyệt" and "Từ chối", named with its order code', async () => {
    await openWork('proposals', buildCaseWorld())
    await proposalsReady()
    for (const row of rowsOf()) {
      const names = within(row).getAllByRole('button').map((b) => b.getAttribute('aria-label') ?? textOf(b))
      expect(names).toEqual([expect.stringMatching(/^Mở hồ sơ/), expect.stringMatching(/^Duyệt/), expect.stringMatching(/^Từ chối/)])
      for (const name of names) expect(name).toContain(/T-ORD-\d{4}/.exec(row.textContent ?? '')![0])
    }
  })

  it('UI AC-28 "Mở hồ sơ" opens the case on its Đề xuất tab', async () => {
    const app = await openWork('proposals', buildCaseWorld())
    await proposalsReady()
    await app.user.click(rowButton(N.loss, 'Mở hồ sơ'))
    await waitFor(() => expect(app.pathname()).toBe(`${BASE}/orders/${code(N.loss)}`))
    expect(app.search()).toContain('tab=proposal')
  })

  it('UI AC-28 a proposal already approved keeps "Duyệt" and "Từ chối" in place, dimmed, saying why', async () => {
    const app = await openWork('proposals', buildCaseWorld())
    await proposalsReady()
    await app.user.click(await pickByName(/^Tất cả/))
    await app.user.selectOptions(await screen.findByRole('combobox'), 'APPROVED')
    await waitFor(() => expect(codesIn(rowsOf())).toEqual([code(N.approved)]))
    for (const action of ['Duyệt', 'Từ chối'] as const) {
      const button = rowButton(N.approved, action)
      expect(button).toHaveAttribute('aria-disabled', 'true')
      expect(button.getAttribute('aria-label')).toContain('đề xuất không còn chờ duyệt')
    }
    await app.user.click(rowButton(N.approved, 'Duyệt'))
    expect(screen.queryAllByRole('dialog')).toHaveLength(0)
  })

  it('UI AC-28 a row\'s "Từ chối" opens the rejection, which asks for its reason', async () => {
    const app = await openWork('proposals', buildCaseWorld())
    await proposalsReady()
    await app.user.click(rowButton(N.loss, 'Từ chối'))
    const dialog = await confirmation(/^Xác nhận từ chối/)
    expect(within(dialog).getByRole('textbox')).toBeInTheDocument()
  })

  it('UI AC-28 "Tất cả" adds a select over every state of a proposal and asks for them without awaitingMe', async () => {
    const app = await openWork('proposals', buildCaseWorld())
    await proposalsReady()
    expect(screen.queryByRole('combobox')).toBeNull()
    await app.user.click(await pickByName(/^Tất cả/))
    const select = await screen.findByRole('combobox')
    const values = within(select).getAllByRole('option').map((o) => (o as HTMLOptionElement).value).filter(Boolean)
    expect([...values].sort()).toEqual([...contractEnum('ProposalState')].sort())
    await waitFor(() => expect(app.search()).toContain('view=all'))
    const last = app.callsTo('GET', `${API}/proposals`).at(-1)!
    expect(last.params.has('awaitingMe') && last.params.get('awaitingMe') === 'true').toBe(false)
  })

  it('UI AC-28 choosing a state asks for exactly that state and lists those proposals', async () => {
    const app = await openWork('proposals', buildCaseWorld())
    await proposalsReady()
    await app.user.click(await pickByName(/^Tất cả/))
    await app.user.selectOptions(await screen.findByRole('combobox'), 'APPROVED')
    await waitFor(() => expect(app.callsTo('GET', `${API}/proposals`).some((c) => c.params.get('state') === 'APPROVED')).toBe(true))
    await waitFor(() => expect(codesIn(rowsOf())).toEqual([code(N.approved)]))
    expect(app.search()).toContain('state=APPROVED')
  })

  it('UI AC-28 the address with view=all and a state opens that list', async () => {
    const app = await openApp({ path: `${BASE}/proposals?view=all&state=EXPORTED`, signedInAs: OWNER_ID, world: buildCaseWorld() })
    await waitFor(() => expect(codesIn(rowsOf())).toEqual([code(N.exported)]), { timeout: 5000 })
    expect(app.callsTo('GET', `${API}/proposals`).some((c) => c.params.get('state') === 'EXPORTED')).toBe(true)
  })

  it('UI AC-28 a press on a row opens a panel with the decision and a link to the case', async () => {
    const app = await openWork('proposals', buildCaseWorld())
    await proposalsReady()
    await openRow(app, N.loss)
    const panel = await topDialog().catch(() => null)
    const root: HTMLElement = panel ?? (await screen.findByRole('complementary'))
    expect(await within(root).findByRole('button', { name: 'Duyệt' })).toBeEnabled()
    expect(within(root).getByRole('button', { name: 'Từ chối' })).toBeEnabled()
    expect(within(root).getAllByRole('link').some((a) => a.getAttribute('href') === `${BASE}/orders/${code(N.loss)}`)).toBe(true)
    expect(textOf(root)).toContain(money(407_070))
  })

  it.each(['Escape', 'the close button'] as const)('UI AC-28 closing the panel with %s returns focus to the first action of its row', async (how) => {
    const app = await openWork('proposals', buildCaseWorld())
    await proposalsReady()
    await openRow(app, N.loss)
    const root = await topDialog().catch(() => screen.getByRole('complementary'))
    if (how === 'Escape') await app.user.keyboard('{Escape}')
    else await app.user.click(within(root).getByRole('button', { name: 'Đóng khung đề xuất' }))
    await waitFor(() => expect(screen.queryByRole('dialog')).toBeNull())
    await waitFor(() => expect(document.activeElement).toBe(rowButton(N.loss, 'Mở hồ sơ')))
  })

  it('UI AC-28 approving from a row: the confirmation asks at once, then the list and the sidebar count refresh without a reload', async () => {
    const app = await openWork('proposals', buildCaseWorld())
    await proposalsReady()
    const listCalls = app.callsTo('GET', `${API}/proposals`).length
    await app.user.click(rowButton(N.loss, 'Duyệt'))
    const dialog = await confirmation(/^Xác nhận duyệt/)
    await app.user.click(within(dialog).getByRole('button', { name: /^Xác nhận duyệt/ }))
    await waitFor(() => expect(app.calls.filter((c) => c.method === 'POST' && c.path.endsWith('/approvals'))).toHaveLength(1))
    expect(app.calls.find((c) => c.method === 'POST')!.body).toMatchObject({ decision: 'APPROVE' })
    await waitFor(() => expect(app.callsTo('GET', `${API}/proposals`).length).toBeGreaterThan(listCalls + 0))
    await waitFor(() => expect(codesIn(rowsOf())).not.toContain(code(N.loss)))
    expect(rowsOf()).toHaveLength(4)
    expect(awaitingCount(4)).toBeInTheDocument()
  })

  async function approveFromPanelThenEscape(path: string): Promise<App> {
    const app = await openWork(path, buildCaseWorld())
    await proposalsReady()
    await app.user.click(rowButton(N.loss, 'Duyệt'))
    const dialog = await confirmation(/^Xác nhận duyệt/)
    await app.user.click(within(dialog).getByRole('button', { name: /^Xác nhận duyệt/ }))
    await waitFor(() => expect(app.calls.filter((c) => c.method === 'POST' && c.path.endsWith('/approvals'))).toHaveLength(1))
    await waitFor(() => expect(app.callsTo('GET', `${API}/proposals`).length).toBeGreaterThan(1))
    await waitFor(() => expect(screen.getAllByRole('dialog').some((d) => within(d).queryAllByRole('button', { name: /^Xác nhận duyệt/ }).length > 0)).toBe(false))
    await app.user.keyboard('{Escape}')
    await waitFor(() => expect(screen.queryByRole('dialog')).toBeNull())
    return app
  }

  it('UI AC-28 approving from a row and closing the panel with Escape in "Tất cả": focus is on that row\'s first action, never on the page body', async () => {
    await approveFromPanelThenEscape('proposals?view=all')
    await waitFor(() => expect(document.activeElement).toBe(rowButton(N.loss, 'Mở hồ sơ')))
    expect(document.activeElement).not.toBe(document.body)
  })

  it('UI AC-28 approving from a row and closing the panel with Escape in "Chờ tôi duyệt": the row is gone and focus is on the tab panel, never on the page body', async () => {
    await approveFromPanelThenEscape('proposals')
    await waitFor(() => expect(codesIn(rowsOf())).not.toContain(code(N.loss)))
    await waitFor(() => expect(document.activeElement).toBe(screen.getByRole('tabpanel')))
    expect(document.activeElement).not.toBe(document.body)
  })

  it('UI AC-28 a proposal that needs two approvals leaves the list of the one who gave the first approval', async () => {
    const app = await openWork('proposals', buildCaseWorld(), ACCOUNTANT_ID)
    await proposalsReady()
    await app.user.click(rowButton(N.twoStepLoss, 'Duyệt'))
    const dialog = await confirmation(/^Xác nhận duyệt/)
    await app.user.click(within(dialog).getByRole('button', { name: /^Xác nhận duyệt/ }))
    await waitFor(() => expect(app.calls.filter((c) => c.method === 'POST')).toHaveLength(1))
    await waitFor(() => expect(codesIn(rowsOf())).not.toContain(code(N.twoStepLoss)))
  })

  it('UI AC-28 a second approver may approve what the first approved, from the same list', async () => {
    await openWork('proposals', buildCaseWorld(), SECOND_ID)
    await proposalsReady()
    expect(codesIn(rowsOf())).toContain(code(N.awaitingSecond))
  })

  it('UI AC-28 with nothing waiting the list says so', async () => {
    await openWork('proposals', emptyWorld())
    await screen.findByText('Không có đề xuất nào chờ bạn duyệt.', {}, { timeout: 5000 })
  })
})
