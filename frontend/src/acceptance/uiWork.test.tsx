// UI AC-26 to AC-28: Work, On the way and Proposals (S4), against the contract-based stand-in API.
// Every id, name and figure here is made up for these tests.
import { screen, waitFor, within } from '@testing-library/react'
import { beforeAll, describe, expect, it, vi } from 'vitest'
import { MERCHANT_A, contractEnum, dict, makeFinding, makeOrder, makeProposal, makeWorld, openApp, orderIdOf, proposalIdOf, type App, type World } from './test/contractApi'
import { ACCOUNTANT_ID, BASE, ENGINE_META, N, OWNER_ID, SECOND_ID, buildCaseWorld, code } from './test/caseWorld'
import { sortRows, type Row } from '../screens/watching/WatchingScreen'
import { cardOf, installDialogPolyfill, main, money, norm, textOf } from './test/ui'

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
  await screen.findByRole('tab', { name: TABS.all }, { timeout: 10_000 })
  await waitFor(() => expect(rowsOf().length).toBeGreaterThan(0), { timeout: 10_000 })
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

  it('UI AC-26 a decision put off and a proposal returned stay in the list, each with its badge; the other rows have none', async () => {
    const world = makeWorld({}, ENGINE_META)
    world.orders[MERCHANT_A] = [901, 902, 910, 911].map((n) => makeOrder(n))
    world.findings[MERCHANT_A] = [
      makeFinding(901, { state: 'AWAITING_DETERMINATION', proposalId: null, needsPerson: true, deferred: true }),
      makeFinding(902, { state: 'AWAITING_DETERMINATION', proposalId: null, needsPerson: true }),
      makeFinding(910),
      makeFinding(911),
    ]
    world.proposals[MERCHANT_A] = [makeProposal(910, { state: 'REJECTED' }), makeProposal(911)]
    await openWork('work', world)
    await workReady()
    const row = (n: number) => rowsOf().find((r) => textOf(r).includes(orderIdOf(n)))!
    expect(within(row(901)).getByText('Đã hoãn')).toBeInTheDocument()
    expect(within(row(901)).getByRole('button', { name: /^Quyết định/ })).toBeEnabled()
    expect(within(row(910)).getByText('Đã trả lại')).toBeInTheDocument()
    for (const n of [902, 911]) expect(textOf(row(n))).not.toMatch(/Đã hoãn|Đã trả lại/)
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

  // Changed: a cause takes a second line rather than being cut.
  it('UI AC-26 the cause cell shows its whole text, never cut or clamped', async () => {
    const world = workWorld()
    world.findings[MERCHANT_A] = world.findings[MERCHANT_A]!.map((f) => (f.orderId === code(901) ? { ...f, rootCause: 'T_CAUSE_NO_ENGLISH' } : f))
    await openApp({ path: `${BASE}/work`, signedInAs: OWNER_ID, world, language: 'en' })
    await waitFor(() => expect(rowsOf().length).toBeGreaterThan(0), { timeout: 10_000 })
    const row = rowsOf().find((r) => r.textContent?.includes(code(901)))!
    const heads = within(main()).getAllByRole('columnheader').map((h) => textOf(h).toLowerCase())
    const at = heads.findIndex((h) => h.includes('cause'))
    // English shows the code when the catalogue has no English name
    expect(within(row).getAllByRole('cell')[at]!.textContent).toBe('T_CAUSE_NO_ENGLISH')
    for (const other of rowsOf()) {
      const c = within(other).getAllByRole('cell')[at]!
      expect([c, ...c.querySelectorAll('*')].filter((el) => /(^|\s)(line-clamp|truncate)/.test(el.getAttribute('class') ?? ''))).toEqual([])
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
    await screen.findByText('Không có việc nào cần làm.', {}, { timeout: 10_000 })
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
    expect(await screen.findByRole('button', { name: 'Thử lại' }, { timeout: 10_000 })).toBeInTheDocument()
    expect(screen.getAllByRole('alert').length).toBeGreaterThan(0)
    expect(page()).not.toContain('server words')
    expect(app.calls.length).toBeGreaterThan(0)
  })

  // ---- the table itself (WorkTable), which the Overview no longer carries ---------------------------

  const rowOf = (n: number) => rowsOf().find((r) => r.textContent?.includes(orderIdOf(n)))!
  const rowButtons = (n: number) => within(rowOf(n)).getAllByRole('button')
  const nameOf = (button: HTMLElement) => button.getAttribute('aria-label') ?? ''

  it('UI AC-26 each row says the step its proposal has reached', async () => {
    const world = workWorld()
    world.proposals[MERCHANT_A] = world.proposals[MERCHANT_A]!.map((p) => ({ ...p, state: 'SENT' }))
    await openApp({ path: `${BASE}/work`, signedInAs: OWNER_ID, world })
    await workReady()
    expect(textOf(rowOf(910))).toContain('Đã gửi')
  })

  it('UI AC-26 the order code is a link to the case', async () => {
    await openWork('work')
    await workReady()
    expect(within(rowOf(910)).getByRole('link', { name: orderIdOf(910) })).toHaveAttribute('href', `${BASE}/orders/${orderIdOf(910)}`)
  })

  it('UI AC-26 on "Tất cả" the "Loại chênh lệch" column shows and each row shows its kind chip', async () => {
    await openWork('work')
    await workReady()
    expect(within(main()).getAllByRole('columnheader').map((h) => textOf(h))).toContain('Loại chênh lệch')
    expect(textOf(rowOf(910))).toContain(TABS.loss)
    expect(textOf(rowOf(911))).toContain(TABS.excess)
    expect(textOf(rowOf(912))).toContain(TABS.books)
    expect(textOf(rowOf(901))).toContain(TABS.loss)
  })

  it.each([
    ['excess', 'EXCESS', 911],
    ['loss', 'LOSS', 910],
    ['books', 'BOOKKEEPING', 912],
  ] as const)('UI AC-26 on the tab for %s (%s) the "Loại chênh lệch" column and the kind chips are not rendered', async (tab, _kind, shown) => {
    const app = await openWork('work')
    await workReady()
    await app.user.click(screen.getByRole('tab', { name: TABS[tab] }))
    await waitFor(() => expect(codesIn(rowsOf())).toContain(orderIdOf(shown)))
    expect(within(main()).getAllByRole('columnheader').map((h) => textOf(h))).not.toContain('Loại chênh lệch')
    const chipNames = [TABS.excess, TABS.loss, TABS.books]
    for (const row of rowsOf()) {
      for (const cell of within(row).getAllByRole('cell')) expect(chipNames, textOf(row)).not.toContain(textOf(cell))
    }
    // the body has one cell fewer than on "Tất cả": code, cause, step, amount, actions
    expect(within(rowOf(shown)).getAllByRole('cell')).toHaveLength(5)
  })

  it('UI AC-26 coming back to "Tất cả" brings the kind column back', async () => {
    const app = await openWork('work')
    await workReady()
    await app.user.click(screen.getByRole('tab', { name: TABS.loss }))
    await waitFor(() => expect(within(main()).getAllByRole('columnheader').map((h) => textOf(h))).not.toContain('Loại chênh lệch'))
    await app.user.click(screen.getByRole('tab', { name: TABS.all }))
    await waitFor(() => expect(within(main()).getAllByRole('columnheader').map((h) => textOf(h))).toContain('Loại chênh lệch'))
  })

  it('UI AC-26 each row shows the catalogue name of its cause (Vietnamese)', async () => {
    const world = workWorld()
    world.findings[MERCHANT_A] = world.findings[MERCHANT_A]!.map((f) =>
      f.orderId === orderIdOf(910) ? { ...f, rootCause: 'T_CAUSE_ALPHA' } : f.orderId === orderIdOf(911) ? { ...f, rootCause: 'T_CAUSE_NO_ENGLISH' } : f.orderId === orderIdOf(912) ? { ...f, rootCause: 'T_CAUSE_GAMMA' } : f,
    )
    await openWork('work', world)
    await workReady()
    expect(textOf(rowOf(910))).toContain('Nguyên nhân thử nghiệm A')
    expect(textOf(rowOf(911))).toContain('Nguyên nhân thử nghiệm B')
    expect(textOf(rowOf(912))).toContain('Nguyên nhân thử nghiệm C')
    expect(textOf(rowOf(910))).not.toContain('T_CAUSE_ALPHA')
  })

  it('UI AC-26 each row shows its amount: |exposureVnd| for customer money and losses, bookGapVnd for the books', async () => {
    const world = workWorld()
    world.findings[MERCHANT_A] = world.findings[MERCHANT_A]!.map((f) =>
      f.orderId === orderIdOf(902) ? { ...f, exposureVnd: -250_000 } : f.orderId === orderIdOf(911) ? { ...f, exposureVnd: -922_807 } : f,
    )
    await openWork('work', world)
    await workReady()
    expect(textOf(rowOf(910))).toContain(money(7_910))
    expect(textOf(rowOf(911))).toContain(money(922_807))
    expect(textOf(rowOf(902))).toContain(money(250_000))
    expect(textOf(rowOf(912))).toContain(money(1_212))
    expect(norm(main().textContent)).not.toMatch(/(?<![A-Za-z0-9])[-−]\s?\d[\d.]* ₫/)
  })

  // A bookkeeping cause with no gap between the books and the money (a refund the books never reversed) shows the amount
  // of the correction its proposal makes, never a dash.
  it('UI AC-26 a book row with no book gap shows the amount of the correction its proposal makes', async () => {
    const world = workWorld()
    world.findings[MERCHANT_A] = world.findings[MERCHANT_A]!.map((f) => (f.orderId === orderIdOf(912) ? { ...f, bookGapVnd: null } : f))
    world.proposals[MERCHANT_A] = world.proposals[MERCHANT_A]!.map((p) =>
      p.proposalId === proposalIdOf(912) ? { ...p, components: ['BOOK_CORRECTION'], actionAmountVnd: 3_156_000 } : p,
    )
    await openWork('work', world)
    await workReady()
    expect(textOf(rowOf(912))).toContain(money(3_156_000))
    expect(cellsOf(rowOf(912))).not.toContain('–')
  })

  it('UI AC-26 the labels of a finding show as chips next to its amount', async () => {
    const world = workWorld()
    world.findings[MERCHANT_A] = world.findings[MERCHANT_A]!.map((f) =>
      f.orderId === orderIdOf(901) ? { ...f, labels: ['CONFLICTING_EVIDENCE'] } : f.orderId === orderIdOf(910) ? { ...f, labels: ['PROJECTION'] } : f,
    )
    await openWork('work', world)
    await workReady()
    expect(textOf(rowOf(901)).toLowerCase()).toContain('chứng từ mâu thuẫn')
    expect(textOf(rowOf(910)).toLowerCase()).toContain('tạm tính')
    expect(textOf(rowOf(911)).toLowerCase()).not.toMatch(/tạm tính|chứng từ mâu thuẫn/)
  })

  it('UI AC-26 the proposal action names its verb, and the other two keep their names', async () => {
    await openWork('work')
    await workReady()
    expect(nameOf(rowButtons(910)[2]!)).toMatch(/^Xem đề xuất: Khiếu nại/)
    expect(nameOf(rowButtons(911)[2]!)).toMatch(/^Xem đề xuất: Hoàn tiền/)
    expect(nameOf(rowButtons(910)[0]!)).toMatch(/^Mở hồ sơ/)
    expect(nameOf(rowButtons(901)[1]!)).toMatch(/^Quyết định/)
  })

  it('UI AC-26 "Quyết định" is available where a finding awaits a decision, and dimmed with its reason elsewhere', async () => {
    await openWork('work')
    await workReady()
    for (const n of AWAITING) expect(rowButtons(n)[1]).not.toHaveAttribute('aria-disabled')
    const proposed = rowButtons(910)[1]!
    expect(proposed).toHaveAttribute('aria-disabled', 'true')
    expect(nameOf(proposed)).toContain('không có nội dung cần quyết định')
    // a finding awaiting a decision has no proposal yet
    expect(rowButtons(901)[2]).toHaveAttribute('aria-disabled', 'true')
  })

  it('UI AC-26 "Xem đề xuất" of a proposed finding opens the case on its Đề xuất tab', async () => {
    const app = await openWork('work')
    await workReady()
    await app.user.click(rowButtons(910)[2]!)
    await waitFor(() => expect(app.pathname()).toBe(`${BASE}/orders/${orderIdOf(910)}`))
    expect(app.search()).toContain('tab=proposal')
  })

  it('UI AC-26 "Quyết định" of a finding awaiting a decision opens the case on its summary', async () => {
    const app = await openWork('work')
    await workReady()
    await app.user.click(rowButtons(901)[1]!)
    await waitFor(() => expect(app.pathname()).toBe(`${BASE}/orders/${orderIdOf(901)}`))
    expect(app.search()).not.toMatch(/tab=(proposal|evidence|investigation|history)/)
  })

  it('UI AC-26 a dimmed action does nothing when pressed', async () => {
    const app = await openWork('work')
    await workReady()
    await app.user.click(rowButtons(910)[1]!)
    expect(app.pathname()).toBe(`${BASE}/work`)
  })

  it('UI AC-26 a press anywhere on a row, not on its link or buttons, opens its case', async () => {
    const app = await openWork('work')
    await workReady()
    const row = rowOf(901)
    expect(row.className).toContain('cursor-pointer')
    await app.user.click(within(row).getAllByRole('cell')[2]!)
    await waitFor(() => expect(app.pathname()).toBe(`${BASE}/orders/${orderIdOf(901)}`))
  })

  it('UI AC-26 the proposals are read once to name the verbs', async () => {
    const app = await openWork('work')
    await workReady()
    const calls = app.callsTo('GET', `${API}/proposals`)
    expect(calls.length).toBeGreaterThan(0)
    for (const c of calls) expect(c.status).toBe(200)
  })

  it('UI AC-26 in English the row actions are English too and still name their order', async () => {
    await openApp({ path: `${BASE}/work`, signedInAs: OWNER_ID, world: workWorld(), language: 'en' })
    await waitFor(() => expect(rowsOf().length).toBeGreaterThan(0), { timeout: 10_000 })
    expect(textOf(rowOf(910))).toContain('Test cause A')
    const names = rowButtons(910).map((b) => norm(nameOf(b)))
    expect(names).toHaveLength(3)
    expect(names[0]).toMatch(/^Open case/)
    expect(names[1]).toMatch(/^Decide/)
    expect(names[2]).toMatch(/^View proposal/)
    for (const name of names) {
      expect(name).toContain(orderIdOf(910))
      expect(name).not.toMatch(/Khiếu nại|Mở hồ sơ|Quyết định/)
    }
  })
})

// ---- AC-27 on the way ------------------------------------------------------------------------------

async function watchingReady(): Promise<HTMLElement> {
  // The receivables table; the table of holders above it is named otherwise.
  const table = await screen.findByRole('table', { name: 'Các khoản phải thu' }, { timeout: 10_000 })
  await waitFor(() => expect(rowsOf(table).length).toBeGreaterThan(0), { timeout: 10_000 })
  return table
}
const cellsOf = (row: HTMLElement) => within(row).getAllByRole('cell').map((c) => textOf(c))

describe('UI AC-27 on the way', () => {
  it('UI AC-27 the sentence above the table explains both statuses, and the sidebar entry is "Các khoản phải thu"', async () => {
    await openWork('watching')
    await watchingReady()
    expect(page()).toContain(
      'Chưa đến hạn: chưa tới hạn thanh toán theo hợp đồng, chưa cần xử lý. Quá hạn: đã qua hạn thanh toán mà chưa thu đủ (các đơn Thiếu hụt).',
    )
    expect(screen.getAllByRole('heading', { level: 1 }).map((h) => textOf(h))).toEqual(['Các khoản phải thu'])
    const link = within(screen.getByRole('navigation')).getByRole('link', { name: /^Các khoản phải thu/ })
    expect(link).toHaveAttribute('aria-current', 'page')
  })

  it('UI AC-27 the in-term (WATCHING) findings come by expected date, ascending, whatever order the API gave them', async () => {
    const app = await openWork('watching')
    const table = await watchingReady()
    expect(codesIn(rowsOf(table))).toEqual([orderIdOf(981), orderIdOf(982), orderIdOf(980)])
    expect(callsFor(app, 'WATCHING').length).toBeGreaterThan(0)
    const delay = app.callsTo('GET', `${API}/orders`).filter((c) => c.params.get('differenceType') === 'DELAY')
    expect(delay.length, 'the DELAY orders are read for channel, provider and dates').toBeGreaterThan(0)
  })

  it('UI AC-27 each row: the code as a link, status, channel, provider, still due, expected, deadline and the day to look again', async () => {
    await openWork('watching')
    const table = await watchingReady()
    const rows = rowsOf(table)
    const row = rows[2]!
    expect(within(row).getByRole('link', { name: new RegExp(orderIdOf(980)) })).toHaveAttribute('href', `${BASE}/orders/${orderIdOf(980)}`)
    const text = textOf(row)
    for (const v of ['CH_ALPHA', 'PV_ONE', money(212_005), '12/12/2026', '13/12/2026', '14/12/2026']) expect(text, v).toContain(v)
    const heads = within(table).getAllByRole('columnheader').map((h) => textOf(h).toLowerCase())
    for (const h of ['dự kiến', 'hạn thanh toán']) expect(heads.some((x) => x.includes(h)), `a column "${h}"`).toBe(true)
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
    const cell = cellsOf(rowsOf(table)[0]!)[heads.findIndex((h) => h.includes('hạn thanh toán'))]!
    expect(cell).toContain('Rà soát')
    expect(cell.replace(/^\d{2}\/\d{2}\/\d{4}/, '')).not.toMatch(/\d{2}\/\d{2}\/\d{4}/)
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
    expect(cells[at('hạn thanh toán')]).toMatch(/^Chưa có ngày/)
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

  // ---- the receivables page: in-term and overdue orders together -----------------------------------

  /** The in-term world of `workWorld`, plus two overdue (LOSS) orders: 990 owes 450.000 and 991 owes 90.000. */
  function receivablesWorld(): World {
    const world = workWorld()
    const loss = (n: number, expected: string, grace: string, exposureVnd: number) =>
      makeOrder(n, { differenceType: 'LOSS', expectedPayoutDate: expected, graceEnds: grace, channel: 'CH_BETA', provider: 'PV_FOUR', insideWindow: false, isException: false, exposureVnd })
    world.orders[MERCHANT_A] = [...world.orders[MERCHANT_A]!, loss(990, '2026-12-05', '2026-12-06', -450_000), loss(991, '2026-12-07', '2026-12-08', 90_000)]
    return world
  }
  const headerOf = (table: HTMLElement, name: string) => within(table).getByRole('columnheader', { name: new RegExp(name) })
  const sortButton = (table: HTMLElement, name: string) => within(headerOf(table, name)).getByRole('button')
  const ids = (...ns: number[]) => ns.map(orderIdOf)

  it('UI AC-27 three summary cards: the total, the in-term and the overdue receivables, each with its amount and its count of orders', async () => {
    await openWork('watching', receivablesWorld())
    const table = await watchingReady()
    await waitFor(() => expect(rowsOf(table)).toHaveLength(5))
    const total = textOf(cardOf('Tổng phải thu'))
    const inTerm = textOf(cardOf('Phải thu chưa đến hạn'))
    const overdue = textOf(cardOf('Phải thu quá hạn'))
    expect(total).toContain(money(212_005 + 120_990 + 387_559 + 450_000 + 90_000))
    expect(total).toContain('5 đơn')
    expect(inTerm).toContain(money(212_005 + 120_990 + 387_559))
    expect(inTerm).toContain('3 đơn')
    expect(overdue).toContain(money(540_000))
    expect(overdue).toContain('2 đơn')
  })

  it('UI AC-27 with no overdue order the overdue card says 0 đơn and the totals are the in-term ones', async () => {
    await openWork('watching')
    await watchingReady()
    expect(textOf(cardOf('Phải thu quá hạn'))).toContain('0 đơn')
    expect(textOf(cardOf('Tổng phải thu'))).toContain(money(212_005 + 120_990 + 387_559))
  })

  it('UI AC-27 the columns are Mã đơn, Tình trạng, Kênh · nhà cung cấp, Số tiền phải thu, Ngày thu dự kiến, Hạn thanh toán, Tuổi nợ', async () => {
    await openWork('watching', receivablesWorld())
    const table = await watchingReady()
    expect(within(table).getAllByRole('columnheader').map((h) => textOf(h))).toEqual([
      'Mã đơn',
      'Tình trạng',
      'Kênh · nhà cung cấp',
      'Số tiền phải thu',
      'Ngày thu dự kiến',
      'Hạn thanh toán',
      'Tuổi nợ',
    ])
  })

  it('UI AC-27 an overdue (LOSS) order shows the "Quá hạn" badge, |exposureVnd| as its amount and no day to look again', async () => {
    await openWork('watching', receivablesWorld())
    const table = await watchingReady()
    await waitFor(() => expect(rowsOf(table)).toHaveLength(5))
    const row = rowsOf(table).find((r) => r.textContent?.includes(orderIdOf(990)))!
    const badge = within(row).getByText('Quá hạn')
    expect(badge.getAttribute('data-tone')).toBe('action')
    expect(within(row).queryByText('Chưa đến hạn')).toBeNull()
    const cells = cellsOf(row)
    expect(cells[3]).toBe(money(450_000))
    expect(cells[4]).toContain('05/12/2026')
    expect(cells[5]).toContain('06/12/2026')
    // the age: days from the expected day (5 December) to the cut-off (10 December)
    expect(cells[6]).toBe('5 ngày')
    expect(cells[5]).not.toContain('Rà soát')
    expect(cellsOf(rowsOf(table).find((r) => r.textContent?.includes(orderIdOf(991)))!)[3]).toBe(money(90_000))
    // an in-term row has the other badge, in the neutral tone, and no age
    expect(cellsOf(rowsOf(table).find((r) => r.textContent?.includes(orderIdOf(980)))!)[6]).toBe(dict.vi.common.emptyValue)
    const inTerm = within(rowsOf(table).find((r) => r.textContent?.includes(orderIdOf(980)))!).getByText('Chưa đến hạn')
    expect(inTerm.getAttribute('data-tone')).toBe('neutral')
  })

  it('UI AC-27 by default the overdue rows come first, then the in-term ones by expected date ascending', async () => {
    const app = await openWork('watching', receivablesWorld())
    const table = await watchingReady()
    await waitFor(() => expect(rowsOf(table)).toHaveLength(5))
    expect(codesIn(rowsOf(table))).toEqual(ids(990, 991, 981, 982, 980))
    expect(headerOf(table, 'Tình trạng')).toHaveAttribute('aria-sort', 'ascending')
    const loss = app.callsTo('GET', `${API}/orders`).filter((c) => c.params.get('differenceType') === 'LOSS')
    expect(loss.length, 'the LOSS orders are read for the overdue rows').toBeGreaterThan(0)
  })

  it('UI AC-27 pressing "Số tiền phải thu" sorts the largest first, pressing it again the smallest first', async () => {
    const app = await openWork('watching', receivablesWorld())
    const table = await watchingReady()
    await waitFor(() => expect(rowsOf(table)).toHaveLength(5))
    await app.user.click(sortButton(table, 'Số tiền phải thu'))
    await waitFor(() => expect(codesIn(rowsOf(table))).toEqual(ids(990, 982, 980, 981, 991)))
    expect(headerOf(table, 'Số tiền phải thu')).toHaveAttribute('aria-sort', 'descending')
    await app.user.click(sortButton(table, 'Số tiền phải thu'))
    await waitFor(() => expect(codesIn(rowsOf(table))).toEqual(ids(991, 981, 980, 982, 990)))
    expect(headerOf(table, 'Số tiền phải thu')).toHaveAttribute('aria-sort', 'ascending')
  })

  it('UI AC-27 pressing "Tình trạng" again puts "Chưa đến hạn" first', async () => {
    const app = await openWork('watching', receivablesWorld())
    const table = await watchingReady()
    await waitFor(() => expect(rowsOf(table)).toHaveLength(5))
    await app.user.click(sortButton(table, 'Tình trạng'))
    await waitFor(() => expect(codesIn(rowsOf(table))).toEqual(ids(981, 982, 980, 990, 991)))
    expect(headerOf(table, 'Tình trạng')).toHaveAttribute('aria-sort', 'descending')
    await app.user.click(sortButton(table, 'Tình trạng'))
    await waitFor(() => expect(codesIn(rowsOf(table))).toEqual(ids(990, 991, 981, 982, 980)))
  })

  it.each(['Ngày thu dự kiến', 'Hạn thanh toán'])('UI AC-27 pressing "%s" sorts by that date, earliest first and then latest first', async (name) => {
    const app = await openWork('watching', receivablesWorld())
    const table = await watchingReady()
    await waitFor(() => expect(rowsOf(table)).toHaveLength(5))
    await app.user.click(sortButton(table, name))
    await waitFor(() => expect(headerOf(table, name)).toHaveAttribute('aria-sort', 'ascending'))
    expect(codesIn(rowsOf(table))).toEqual(ids(990, 991, 981, 982, 980))
    await app.user.click(sortButton(table, name))
    await waitFor(() => expect(headerOf(table, name)).toHaveAttribute('aria-sort', 'descending'))
    expect(codesIn(rowsOf(table))).toEqual(ids(980, 982, 981, 991, 990))
  })

  it('UI AC-27 the columns that are not sortable have no sort button', async () => {
    await openWork('watching', receivablesWorld())
    const table = await watchingReady()
    for (const name of ['Mã đơn', 'Kênh · nhà cung cấp']) expect(within(headerOf(table, name)).queryAllByRole('button'), name).toHaveLength(0)
  })

  describe('sortRows', () => {
    const row = (n: number, status: Row['status'], expected: string | null, amountVnd: number | null): Row =>
      ({ key: `k${n}`, orderId: orderIdOf(n), status, order: makeOrder(n, { expectedPayoutDate: expected, graceEnds: expected }), amountVnd, labels: [], finding: undefined }) as unknown as Row
    const rows = [row(3, 'IN_TERM', '2026-12-12', 30), row(1, 'OVERDUE', '2026-12-05', 10), row(2, 'IN_TERM', null, 20), row(4, 'IN_TERM', '2026-12-12', 40), row(5, 'OVERDUE', null, null)]
    const order = (list: Row[]) => list.map((r) => r.orderId)

    it('UI AC-27 status ascending: overdue first, ties by expected date ascending then order id, an absent date last', () => {
      expect(order(sortRows(rows, 'status', 'asc'))).toEqual(ids(1, 5, 3, 4, 2))
    })

    it('UI AC-27 status descending: in-term first, the same ties', () => {
      expect(order(sortRows(rows, 'status', 'desc'))).toEqual(ids(3, 4, 2, 1, 5))
    })

    it('UI AC-27 an absent date sorts last whichever way the date column is sorted', () => {
      expect(order(sortRows(rows, 'expected', 'asc')).slice(-2)).toEqual(ids(2, 5))
      expect(order(sortRows(rows, 'expected', 'desc')).slice(-2)).toEqual(ids(2, 5))
      expect(order(sortRows(rows, 'expected', 'asc')).slice(0, 3)).toEqual(ids(1, 3, 4))
      expect(order(sortRows(rows, 'expected', 'desc')).slice(0, 3)).toEqual(ids(3, 4, 1))
    })

    it('UI AC-27 an absent age sorts last whichever way the age is sorted', () => {
      const aged = rows.map((r, i) => ({ ...r, ageDays: [null, 12, null, 40, 3][i]! }))
      expect(order(sortRows(aged, 'age', 'desc'))).toEqual(ids(4, 1, 5, 3, 2))
      expect(order(sortRows(aged, 'age', 'asc'))).toEqual(ids(5, 1, 4, 3, 2))
    })

    it('UI AC-27 an absent amount sorts last whichever way the amount is sorted, and the input is not changed', () => {
      const before = order(rows)
      expect(order(sortRows(rows, 'amount', 'desc'))).toEqual(ids(4, 3, 2, 1, 5))
      expect(order(sortRows(rows, 'amount', 'asc'))).toEqual(ids(1, 2, 3, 4, 5))
      expect(order(rows)).toEqual(before)
    })
  })

  describe('who holds the money', () => {
    // receivablesWorld: PV_FOUR holds two overdue orders (450,000 aged 5 days, 90,000 aged 3 days); PV_ONE, PV_TWO and
    // PV_THREE each hold one amount not yet due (212,005; 120,990; 387,559).
    const holdersTable = () => screen.findByRole('table', { name: 'Số tiền phải thu theo bên đang giữ' }, { timeout: 10_000 })
    const holderButton = (name: string) => screen.getByRole('button', { name: new RegExp(`^${name}`) })
    const world = () => {
      const w = workWorld()
      const loss = (n: number, expected: string, grace: string, exposureVnd: number) =>
        makeOrder(n, { differenceType: 'LOSS', expectedPayoutDate: expected, graceEnds: grace, channel: 'CH_BETA', provider: 'PV_FOUR', insideWindow: false, isException: false, exposureVnd })
      w.orders[MERCHANT_A] = [...w.orders[MERCHANT_A]!, loss(990, '2026-12-05', '2026-12-06', -450_000), loss(991, '2026-12-07', '2026-12-08', 90_000)]
      return w
    }

    it('UI AC-27 the block "Ai đang giữ tiền của bạn" lists one row per holder with its amounts, and a total row that ties to the cards', async () => {
      await openWork('watching', world())
      const table = await holdersTable()
      expect(screen.getByRole('heading', { name: 'Ai đang giữ tiền của bạn' })).toBeInTheDocument()
      const body = within(table).getAllByRole('row').slice(1)
      // the largest overdue first, then the largest not yet due
      expect(body.map((r) => cellsOf(r)[0])).toEqual([expect.stringContaining('PV_FOUR'), expect.stringContaining('PV_THREE'), expect.stringContaining('PV_ONE'), expect.stringContaining('PV_TWO'), 'Tổng'])
      const four = cellsOf(body[0]!)
      expect(four[0]).toContain('Cổng thanh toán')
      expect(four.slice(1)).toEqual([dict.vi.common.emptyValue, money(540_000), money(540_000), dict.vi.common.emptyValue, dict.vi.common.emptyValue, dict.vi.common.emptyValue])
      const total = cellsOf(body.at(-1)!)
      expect(total.slice(1, 3)).toEqual([money(212_005 + 120_990 + 387_559), money(540_000)])
      expect(textOf(cardOf('Phải thu chưa đến hạn'))).toContain(total[1])
      expect(textOf(cardOf('Phải thu quá hạn'))).toContain(total[2])
    })

    it('UI AC-27 the overdue money is split by the ageing bands of the parameter: 0 to 30, 31 to 60, 61 to 90, over 90 days', async () => {
      await openWork('watching', world())
      const table = await holdersTable()
      const heads = within(table).getAllByRole('columnheader').map((h) => textOf(h))
      expect(heads.slice(3)).toEqual(['Quá hạn 0 – 30 ngày', 'Quá hạn 31 – 60 ngày', 'Quá hạn 61 – 90 ngày', 'Quá hạn Trên 90 ngày'])
    })

    it('UI AC-27 choosing a holder filters the table below, shows the filter and clears it', async () => {
      const app = await openWork('watching', world())
      const receivables = await watchingReady()
      await holdersTable()
      await waitFor(() => expect(rowsOf(receivables)).toHaveLength(5))
      await app.user.click(holderButton('PV_FOUR'))
      await waitFor(() => expect(codesIn(rowsOf(receivables))).toEqual(ids(990, 991)))
      expect(holderButton('PV_FOUR')).toHaveAttribute('aria-pressed', 'true')
      expect(screen.getByText('Hiển thị 2 trên 5 khoản')).toBeInTheDocument()
      expect(screen.getByText(/Đang lọc theo bên giữ tiền/)).toBeInTheDocument()
      // the three totals describe the whole business, whatever the filter
      expect(textOf(cardOf('Tổng phải thu'))).toContain('5 đơn')
      await app.user.click(screen.getByRole('button', { name: 'Bỏ lọc' }))
      await waitFor(() => expect(rowsOf(receivables)).toHaveLength(5))
      expect(holderButton('PV_FOUR')).toHaveAttribute('aria-pressed', 'false')
      expect(screen.queryByRole('button', { name: 'Bỏ lọc' })).toBeNull()
    })

    it('UI AC-27 choosing the same holder again clears the filter, and another holder replaces it', async () => {
      const app = await openWork('watching', world())
      const receivables = await watchingReady()
      await holdersTable()
      await app.user.click(holderButton('PV_ONE'))
      await waitFor(() => expect(codesIn(rowsOf(receivables))).toEqual(ids(980)))
      await app.user.click(holderButton('PV_TWO'))
      await waitFor(() => expect(codesIn(rowsOf(receivables))).toEqual(ids(981)))
      await app.user.click(holderButton('PV_TWO'))
      await waitFor(() => expect(rowsOf(receivables)).toHaveLength(5))
    })

    it('UI AC-27 the age column sorts, oldest first on the first press, and a receivable not yet due has none', async () => {
      const app = await openWork('watching', world())
      const table = await watchingReady()
      await waitFor(() => expect(rowsOf(table)).toHaveLength(5))
      await app.user.click(sortButton(table, 'Tuổi nợ'))
      await waitFor(() => expect(headerOf(table, 'Tuổi nợ')).toHaveAttribute('aria-sort', 'descending'))
      expect(codesIn(rowsOf(table)).slice(0, 2)).toEqual(ids(990, 991))
      await app.user.click(sortButton(table, 'Tuổi nợ'))
      await waitFor(() => expect(headerOf(table, 'Tuổi nợ')).toHaveAttribute('aria-sort', 'ascending'))
      expect(codesIn(rowsOf(table)).slice(0, 2)).toEqual(ids(991, 990))
      // an absent age is last whichever way the column is sorted
      expect(codesIn(rowsOf(table)).slice(2).sort()).toEqual(ids(980, 981, 982))
    })
  })

  it('UI AC-27 with no receivable the screen says so', async () => {
    await openWork('watching', emptyWorld())
    await screen.findByText('Không có khoản phải thu nào.', {}, { timeout: 10_000 })
  })
})

// ---- AC-28 proposals -------------------------------------------------------------------------------

async function proposalsReady(): Promise<void> {
  await waitFor(() => expect(rowsOf().length).toBeGreaterThan(0), { timeout: 10_000 })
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
const rowButton = (n: number, action: 'Mở hồ sơ' | 'Duyệt' | 'Trả lại') =>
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

  it('UI AC-28 the proposals that wait for this user follow the order of the findings, whatever order the API lists them in', async () => {
    const world = buildCaseWorld()
    const inOrder = world.findings[MERCHANT_A]!.map((f) => f.orderId!)
    world.proposals[MERCHANT_A]!.reverse()
    await openWork('proposals', world)
    await proposalsReady()
    const shown = codesIn(rowsOf())
    expect(shown).toHaveLength(5)
    expect(shown).toEqual(inOrder.filter((id) => shown.includes(id)))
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
    for (const h of ['Mã đơn', 'Nội dung', 'Số tiền', 'Đã duyệt', 'Trạng thái', 'Ngày tạo']) expect(heads, h).toContain(h)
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
  it('UI AC-28 each row has the same three actions, "Mở hồ sơ", "Duyệt" and "Trả lại", named with its order code', async () => {
    await openWork('proposals', buildCaseWorld())
    await proposalsReady()
    for (const row of rowsOf()) {
      const names = within(row).getAllByRole('button').map((b) => b.getAttribute('aria-label') ?? textOf(b))
      expect(names).toEqual([expect.stringMatching(/^Mở hồ sơ/), expect.stringMatching(/^Duyệt/), expect.stringMatching(/^Trả lại/)])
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

  it('UI AC-28 a proposal already approved keeps "Duyệt" and "Trả lại" in place, dimmed, saying why', async () => {
    const app = await openWork('proposals', buildCaseWorld())
    await proposalsReady()
    await app.user.click(await pickByName(/^Tất cả/))
    await app.user.selectOptions(await screen.findByRole('combobox'), 'APPROVED')
    await waitFor(() => expect(codesIn(rowsOf())).toEqual([code(N.approved)]))
    for (const action of ['Duyệt', 'Trả lại'] as const) {
      const button = rowButton(N.approved, action)
      expect(button).toHaveAttribute('aria-disabled', 'true')
      expect(button.getAttribute('aria-label')).toContain('đề xuất đã được xử lý')
    }
    await app.user.click(rowButton(N.approved, 'Duyệt'))
    expect(screen.queryAllByRole('dialog')).toHaveLength(0)
  })

  it('US-26 the proposal of a lone approver says on its buttons that a second approver must be named', async () => {
    const world = buildCaseWorld()
    Object.assign(world.proposals[MERCHANT_A]!.find((p) => p.proposalId === proposalIdOf(N.awaitingSecond))!, { secondApproverMissing: true })
    const app = await openWork('proposals', world)
    await proposalsReady()
    await app.user.click(await pickByName(/^Tất cả/))
    await app.user.selectOptions(await screen.findByRole('combobox'), 'AWAITING_SECOND')
    await waitFor(() => expect(codesIn(rowsOf())).toEqual([code(N.awaitingSecond)]))
    expect(rowButton(N.awaitingSecond, 'Duyệt').getAttribute('aria-label')).toContain('bạn đã duyệt; cần chỉ định người phê duyệt thứ hai')
  })

  it('UI AC-28 a row\'s "Trả lại" opens the rejection, which asks for its reason', async () => {
    const app = await openWork('proposals', buildCaseWorld())
    await proposalsReady()
    await app.user.click(rowButton(N.loss, 'Trả lại'))
    const dialog = await confirmation(/^Xác nhận trả lại/)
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
    await waitFor(() => expect(codesIn(rowsOf())).toEqual([code(N.exported)]), { timeout: 10_000 })
    expect(app.callsTo('GET', `${API}/proposals`).some((c) => c.params.get('state') === 'EXPORTED')).toBe(true)
  })

  it('UI AC-28 a press on a row opens a panel with the decision and a link to the case', async () => {
    const app = await openWork('proposals', buildCaseWorld())
    await proposalsReady()
    await openRow(app, N.loss)
    const panel = await topDialog().catch(() => null)
    const root: HTMLElement = panel ?? (await screen.findByRole('complementary'))
    expect(await within(root).findByRole('button', { name: 'Duyệt' })).toBeEnabled()
    expect(within(root).getByRole('button', { name: 'Trả lại' })).toBeEnabled()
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
    await screen.findByText('Không có đề xuất nào chờ bạn duyệt.', {}, { timeout: 10_000 })
  })
})
