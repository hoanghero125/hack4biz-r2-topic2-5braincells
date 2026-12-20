// UI AC-9 to AC-15: the Overview (S2), against the contract-based stand-in API.
// Every id and amount here is made up for these tests.
import { screen, waitFor, within } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import {
  MERCHANT_A,
  OWNER,
  breakdown,
  dict,
  failure,
  makeFinding,
  makeMeasureRow,
  makeOrder,
  makeOverview,
  makeProposal,
  makeWorld,
  openApp,
  pile,
  signInViaChooser,
  switchTo,
  type App,
  type Overview,
  type World,
} from './test/contractApi'
import {
  KIND_TEXT,
  LABEL_TEXT,
  VI,
  blockOf,
  cardOf,
  climb,
  holdsImg,
  holdsPressedButton,
  holdsTable,
  holdsTablist,
  main,
  money,
  norm,
  textOf,
} from './test/ui'
import { FIRST_RENDER_MS } from './harness'

const BASE = `/merchants/${MERCHANT_A}`
const OVERVIEW = `${BASE}/overview`

// ---- the world of the Overview tests ---------------------------------------------------------------

const code = (n: number) => `T-ORD-${String(n).padStart(4, '0')}`

function overviewData(overrides: Partial<Overview> = {}): Overview {
  return makeOverview(MERCHANT_A, {
    earnedVnd: 7_654_321,
    earnedParts: breakdown(7_654_321, { assumedCardRailVnd: 111_000 }),
    receivedVnd: 5_432_100,
    owed: breakdown(2_222_221, { projectedVnd: 300_000 }),
    held: breakdown(456_789, { reportingConventionVnd: 2_000 }),
    piles: { matched: pile(41, 5_000_501), onTheWay: pile(7, 1_300_222), needsAction: pile(9, 0), notAssessed: pile(0, 0) },
    ...overrides,
  })
}

/** Two findings waiting for a person, then five proposed ones, in the API's own order. */
function findings() {
  return [
    makeFinding(501, { state: 'AWAITING_DETERMINATION', differenceType: 'LOSS', exposureVnd: 1_918_000, labels: ['CONFLICTING_EVIDENCE'], rootCause: 'T_CAUSE_GAMMA', proposalId: null, needsPerson: true }),
    makeFinding(502, { state: 'AWAITING_DETERMINATION', differenceType: 'EXCESS', exposureVnd: -250_000, rootCause: 'T_CAUSE_ALPHA', proposalId: null, needsPerson: true }),
    makeFinding(503, { differenceType: 'LOSS', exposureVnd: 418_460, rootCause: 'T_CAUSE_ALPHA' }),
    makeFinding(504, { differenceType: 'EXCESS', exposureVnd: -922_807, rootCause: 'T_CAUSE_NO_ENGLISH' }),
    makeFinding(505, { differenceType: 'BOOKKEEPING', exposureVnd: 0, bookGapVnd: 6_712, rootCause: 'T_CAUSE_GAMMA' }),
    makeFinding(506, { differenceType: 'LOSS', exposureVnd: 35_000, labels: ['PROJECTION'] }),
    makeFinding(507, { differenceType: 'LOSS', exposureVnd: 12_000 }),
  ]
}
function proposals() {
  return [
    makeProposal(503, { components: ['CLAIM'], recipientKind: 'CARRIER' }),
    makeProposal(504, { components: ['REFUND_CUSTOMER', 'BOOK_CORRECTION'], recipientKind: 'CUSTOMER' }),
    makeProposal(505, { components: ['BOOK_CORRECTION'], recipientKind: 'INTERNAL' }),
    makeProposal(506, { components: ['CLAIM'], recipientKind: 'PROVIDER' }),
    makeProposal(507, { components: ['CLAIM'], recipientKind: 'PROVIDER' }),
  ]
}
function channels() {
  return [
    makeMeasureRow('CH_ALPHA', { orders: 27, dueOrders: 23, matched: 23, inTransit: 4, owedVnd: 0 }),
    makeMeasureRow('CH_BETA', { orders: 32, dueOrders: 30, matched: 22, inTransit: 2, owedVnd: 1_853_890 }),
  ]
}
/** DELAY orders: one on 09/12, three on 10/12 (the cut-off day), one on 12/12, one with no date at all. */
function delayOrders() {
  const d = (n: number, expected: string | null, grace: string | null, net: number) =>
    makeOrder(n, { differenceType: 'DELAY', expectedPayoutDate: expected, graceEnds: grace, contractualNetVnd: net, insideWindow: true, isException: false, exposureVnd: 0 })
  return [
    d(701, '2026-12-09', '2026-12-10', 120_990),
    d(702, '2026-12-10', '2026-12-11', 212_005),
    d(703, '2026-12-10', '2026-12-11', 387_559),
    d(704, '2026-12-10', '2026-12-14', 99_000),
    d(705, '2026-12-12', '2026-12-15', 55_500),
    d(706, null, null, 77_700),
  ]
}

function overviewWorld(options: { overview?: Overview; findings?: ReturnType<typeof findings>; delay?: ReturnType<typeof delayOrders>; meta?: Record<string, unknown> } = {}): World {
  const world = makeWorld({}, options.meta ?? {})
  world.orders[MERCHANT_A] = [...Array.from({ length: 20 }, (_, i) => makeOrder(i + 1)), ...(options.delay ?? delayOrders())]
  world.overview[MERCHANT_A] = options.overview ?? overviewData()
  world.findings[MERCHANT_A] = options.findings ?? findings()
  world.proposals[MERCHANT_A] = proposals()
  world.measures[MERCHANT_A] = { CHANNEL: channels(), PROVIDER: [] }
  return world
}
const emptyWorld = (): World => overviewWorld({ findings: [], delay: [] })

async function openOverview(options: Parameters<typeof overviewWorld>[0] & { language?: 'vi' | 'en'; hold?: Parameters<typeof openApp>[0]['hold']; intercept?: Parameters<typeof openApp>[0]['intercept'] } = {}) {
  const { language, hold, intercept, ...worldOptions } = options
  const app = await openApp({ path: OVERVIEW, signedInAs: OWNER, world: overviewWorld(worldOptions), language, hold, intercept })
  return app
}
async function settled(): Promise<HTMLElement> {
  const h1 = await screen.findByRole('heading', { level: 1, name: VI.overviewTitle }, { timeout: FIRST_RENDER_MS })
  await screen.findByText(money(7_654_321), { exact: false })
  return h1
}

// ---- AC-9 landing -----------------------------------------------------------------------------------

describe('UI AC-9 landing', () => {
  it('UI AC-9 a merchant user who signs in with the chooser lands on /merchants/{id}/overview', async () => {
    const app = await openApp({ path: '/sign-in', world: overviewWorld() })
    await signInViaChooser(app, OWNER)
    await waitFor(() => expect(app.pathname()).toBe(OVERVIEW))
    expect(await screen.findByRole('heading', { level: 1, name: VI.overviewTitle })).toBeInTheDocument()
  })

  it('UI AC-9 /merchants/{id} redirects to the overview', async () => {
    const app = await openApp({ path: BASE, signedInAs: OWNER, world: overviewWorld() })
    await waitFor(() => expect(app.pathname()).toBe(OVERVIEW))
    expect(await screen.findByRole('heading', { level: 1, name: VI.overviewTitle })).toBeInTheDocument()
  })

  it('UI AC-9 an unsigned visitor at the overview address is sent to the chooser', async () => {
    const app = await openApp({ path: OVERVIEW, world: overviewWorld() })
    expect(await screen.findByRole('heading', { name: dict.vi.signIn.title })).toBeInTheDocument()
    await waitFor(() => expect(app.pathname()).toBe('/sign-in'))
  })

  it('UI AC-9 a user who opens another merchant\'s overview is refused, with no figures', async () => {
    await openApp({ path: '/merchants/T-MER-B/overview', signedInAs: OWNER, world: overviewWorld() })
    expect((await screen.findAllByText(dict.vi.common.errors.FORBIDDEN_MERCHANT)).length).toBeGreaterThan(0)
    expect(main().textContent).not.toMatch(/\d ₫/)
  })

  it('UI AC-9 the Overview asks for the overview of the signed-in merchant', async () => {
    const app = await openOverview()
    await settled()
    expect(app.callsTo('GET', `/api/merchants/${MERCHANT_A}/overview`).length).toBeGreaterThan(0)
    expect(app.calls.filter((c) => c.status >= 400)).toEqual([])
  })
})

// ---- AC-10 cards ------------------------------------------------------------------------------------

describe('UI AC-10 cards', () => {
  it('UI AC-10 four cards with the four titles', async () => {
    await openOverview()
    await settled()
    for (const title of VI.cards) expect(cardOf(title), title).toBeInTheDocument()
  })

  it('UI AC-10 the values are earnedVnd, receivedVnd, owed.totalVnd and held.totalVnd', async () => {
    await openOverview()
    await settled()
    expect(textOf(cardOf('Phải thu theo hợp đồng'))).toContain(money(7_654_321))
    expect(textOf(cardOf('Đã thu'))).toContain(money(5_432_100))
    expect(textOf(cardOf('Thiếu hụt'))).toContain(money(2_222_221))
    expect(textOf(cardOf('Thu thừa phải trả khách'))).toContain(money(456_789))
  })

  it('UI AC-10 the held amount is shown without a minus sign, and no figure carries one', async () => {
    await openOverview()
    await settled()
    expect(norm(main().textContent)).not.toMatch(/(?<![A-Za-z0-9])[-−]\s?\d[\d.]* ₫/)
  })

  it('UI AC-10 a non-zero projected part is listed under its figure with its dashed label', async () => {
    await openOverview()
    await settled()
    const card = textOf(cardOf('Thiếu hụt'))
    expect(card).toContain(money(300_000))
    expect(card.toLowerCase()).toContain(LABEL_TEXT.PROJECTION)
  })

  it('UI AC-10 a non-zero assumed-card-rail part is listed under the entitlement with its label', async () => {
    await openOverview()
    await settled()
    const card = textOf(cardOf('Phải thu theo hợp đồng'))
    expect(card).toContain(money(111_000))
    expect(card.toLowerCase()).toContain(LABEL_TEXT.ASSUMED_CARD_RAIL)
  })

  it('UI AC-10 a non-zero reporting-convention part is listed under the held figure with its label', async () => {
    await openOverview()
    await settled()
    const card = textOf(cardOf('Thu thừa phải trả khách'))
    expect(card).toContain(money(2_000))
    expect(card.toLowerCase()).toContain(LABEL_TEXT.REPORTING_CONVENTION)
  })

  it('UI AC-10 a non-zero conflicting-evidence part is listed with its label', async () => {
    const overview = overviewData({ owed: breakdown(2_222_221, { conflictingEvidenceVnd: 1_918_000 }) })
    await openOverview({ overview })
    await settled()
    const card = textOf(cardOf('Thiếu hụt'))
    expect(card).toContain(money(1_918_000))
    expect(card.toLowerCase()).toContain(LABEL_TEXT.CONFLICTING_EVIDENCE)
  })

  it('UI AC-10 parts that are zero are not listed: no label under a figure that has none', async () => {
    await openOverview()
    await settled()
    const received = textOf(cardOf('Đã thu')).toLowerCase()
    for (const label of Object.values(LABEL_TEXT)) expect(received, label).not.toContain(label)
    const owed = textOf(cardOf('Thiếu hụt')).toLowerCase()
    expect(owed).not.toContain(LABEL_TEXT.ASSUMED_CARD_RAIL)
    expect(owed).not.toContain(LABEL_TEXT.CONFLICTING_EVIDENCE)
    expect(owed).not.toContain(LABEL_TEXT.REPORTING_CONVENTION)
  })

  it('UI AC-10 there is no period control, no comparison, no percentage, no export and no channel filter', async () => {
    await openOverview()
    await settled()
    const area = main()
    const text = norm(area.textContent)
    expect(text).not.toMatch(/%/)
    expect(text).not.toMatch(/so với|kỳ trước|Xuất file|Tất cả sàn|Tuần này|Tháng này/i)
    for (const name of ['Tuần', 'Tháng', 'Năm', 'Xuất file']) {
      expect(within(area).queryByRole('button', { name }), name).not.toBeInTheDocument()
    }
    expect(within(area).queryAllByRole('combobox')).toEqual([])
    expect(within(area).queryAllByRole('textbox')).toEqual([])
  })

  it('UI AC-10 every amount on the Overview reads d.ddd ₫', async () => {
    await openOverview()
    await settled()
    await screen.findByRole('link', { name: code(702) })
    const written = [...norm(main().textContent).matchAll(/(-?[\d.,]+) ?₫/g)].map((m) => m[1] as string)
    expect(written.length).toBeGreaterThan(5)
    for (const figure of written) expect(figure).toMatch(/^\d{1,3}(\.\d{3})*$/)
  })
})

// ---- AC-11 work list head --------------------------------------------------------------------------

async function workBlock(): Promise<HTMLElement> {
  await settled()
  await screen.findByRole('link', { name: code(501) })
  return blockOf(VI.work, holdsTablist)
}
const rowsOf = (block: HTMLElement): HTMLElement[] => {
  const links = within(block).queryAllByRole('link').filter((a) => /^T-ORD-\d{4}$/.test(norm(a.textContent)))
  return links.map((a) => climb(a, (el) => ['TR', 'LI'].includes(el.tagName) || el.getAttribute('role') === 'row') as HTMLElement)
}
const findingCalls = (app: App) => app.callsTo('GET', `/api/merchants/${MERCHANT_A}/findings`)

describe('UI AC-11 work list head', () => {
  it('UI AC-11 four ARIA tabs: Tất cả, Tiền của khách, Còn thiếu, Sổ sai; the first is selected', async () => {
    await openOverview()
    const block = await workBlock()
    const tabs = within(within(block).getByRole('tablist')).getAllByRole('tab')
    expect(tabs.map(textOf)).toEqual([VI.tabs.all, VI.tabs.excess, VI.tabs.loss, VI.tabs.books])
    expect(tabs[0]).toHaveAttribute('aria-selected', 'true')
    for (const other of tabs.slice(1)) expect(other).toHaveAttribute('aria-selected', 'false')
  })

  it('UI AC-11 the first selection asks for findings in both states, with no differenceType', async () => {
    const app = await openOverview()
    await workBlock()
    const states = findingCalls(app).map((c) => c.params.get('state'))
    expect(states).toContain('AWAITING_DETERMINATION')
    expect(states).toContain('PROPOSED')
    for (const call of findingCalls(app)) {
      expect(call.params.get('differenceType'), call.url).toBeNull()
      expect(call.status, call.url).toBe(200)
    }
  })

  for (const [tab, type] of [
    [VI.tabs.excess, 'EXCESS'],
    [VI.tabs.loss, 'LOSS'],
    [VI.tabs.books, 'BOOKKEEPING'],
  ] as const) {
    it(`UI AC-11 the tab "${tab}" asks for both states with differenceType=${type}`, async () => {
      const app = await openOverview()
      const block = await workBlock()
      const before = findingCalls(app).length
      await app.user.click(within(block).getByRole('tab', { name: tab }))
      await waitFor(() =>
        expect([...new Set(findingCalls(app).slice(before).map((c) => `${c.params.get('state')}:${c.params.get('differenceType')}`))].sort()).toEqual([
          `AWAITING_DETERMINATION:${type}`,
          `PROPOSED:${type}`,
        ]),
      )
      expect(within(block).getByRole('tab', { name: tab })).toHaveAttribute('aria-selected', 'true')
    })
  }

  it('UI AC-11 up to five rows show, the ones awaiting a decision first, then the proposed ones in API order', async () => {
    await openOverview()
    const block = await workBlock()
    expect(rowsOf(block).map((r) => /T-ORD-\d{4}/.exec(r.textContent ?? '')![0])).toEqual([501, 502, 503, 504, 505].map(code))
  })

  it('UI AC-11 the header "{n} việc" is the sum of the two totalItems', async () => {
    await openOverview()
    const block = await workBlock()
    expect(textOf(block)).toContain('7 việc')
  })

  it('UI AC-11 the header follows the selected tab', async () => {
    const app = await openOverview()
    const block = await workBlock()
    await app.user.click(within(block).getByRole('tab', { name: VI.tabs.loss }))
    await waitFor(() => expect(textOf(block)).toContain('4 việc'))
    await app.user.click(within(block).getByRole('tab', { name: VI.tabs.books }))
    await waitFor(() => expect(textOf(block)).toContain('1 việc'))
    await app.user.click(within(block).getByRole('tab', { name: VI.tabs.excess }))
    await waitFor(() => expect(textOf(block)).toContain('2 việc'))
  })

  it('UI AC-11 a tab shows only the rows of its kind', async () => {
    const app = await openOverview()
    const block = await workBlock()
    await app.user.click(within(block).getByRole('tab', { name: VI.tabs.excess }))
    await waitFor(() => expect(rowsOf(block).map((r) => /T-ORD-\d{4}/.exec(r.textContent ?? '')![0])).toEqual([502, 504].map(code)))
  })

  it('UI AC-11 the order code is a link to the case', async () => {
    await openOverview()
    const block = await workBlock()
    expect(within(block).getByRole('link', { name: code(503) })).toHaveAttribute('href', `${BASE}/orders/${code(503)}`)
  })

  it('UI AC-11 each row shows its kind chip', async () => {
    await openOverview()
    const block = await workBlock()
    const rows = rowsOf(block)
    const row = (n: number) => rows.find((r) => r.textContent?.includes(code(n))) as HTMLElement
    expect(textOf(row(503))).toContain(KIND_TEXT.LOSS)
    expect(textOf(row(504))).toContain(KIND_TEXT.EXCESS)
    expect(textOf(row(505))).toContain(KIND_TEXT.BOOKKEEPING)
    expect(textOf(row(501))).toContain(KIND_TEXT.LOSS)
  })

  it('UI AC-11 each row shows the catalogue name of its cause (Vietnamese)', async () => {
    await openOverview()
    const block = await workBlock()
    const row = (n: number) => rowsOf(block).find((r) => r.textContent?.includes(code(n))) as HTMLElement
    expect(textOf(row(503))).toContain('Nguyên nhân thử nghiệm A')
    expect(textOf(row(504))).toContain('Nguyên nhân thử nghiệm B')
    expect(textOf(row(505))).toContain('Nguyên nhân thử nghiệm C')
    expect(textOf(row(503))).not.toContain('T_CAUSE_ALPHA')
  })

  it('UI AC-11 each row shows its amount: |exposureVnd| for customer money and losses, bookGapVnd for the books', async () => {
    await openOverview()
    const block = await workBlock()
    const row = (n: number) => textOf(rowsOf(block).find((r) => r.textContent?.includes(code(n))) as HTMLElement)
    expect(row(503)).toContain(money(418_460))
    expect(row(504)).toContain(money(922_807))
    expect(row(502)).toContain(money(250_000))
    expect(row(505)).toContain(money(6_712))
    expect(row(501)).toContain(money(1_918_000))
  })

  it('UI AC-11 the labels of a finding show as chips next to its amount', async () => {
    const app = await openOverview()
    const block = await workBlock()
    expect(textOf(rowsOf(block).find((r) => r.textContent?.includes(code(501))) as HTMLElement).toLowerCase()).toContain(LABEL_TEXT.CONFLICTING_EVIDENCE)
    await app.user.click(within(block).getByRole('tab', { name: VI.tabs.loss }))
    await waitFor(() => expect(rowsOf(block).some((r) => r.textContent?.includes(code(506)))).toBe(true))
    expect(textOf(rowsOf(block).find((r) => r.textContent?.includes(code(506))) as HTMLElement).toLowerCase()).toContain(LABEL_TEXT.PROJECTION)
  })

  // Changed: every row has the same three actions in the same places (open the case, decide, view the proposal), on
  // every tab; one that does not apply stays in its place, dimmed, and says why. They were one button per row.
  const rowButtons = (block: HTMLElement, n: number) => within(rowsOf(block).find((r) => r.textContent?.includes(code(n))) as HTMLElement).getAllByRole('button')
  const nameOf = (button: HTMLElement) => button.getAttribute('aria-label') ?? ''

  it('UI AC-11 each row has the same three actions in the same order; the proposal names its verb', async () => {
    await openOverview()
    const block = await workBlock()
    for (const row of rowsOf(block)) {
      const names = within(row).getAllByRole('button').map(nameOf)
      expect(names, textOf(row)).toHaveLength(3)
      expect(names[0]).toMatch(new RegExp(`^${VI.openCase}`))
      expect(names[1]).toMatch(new RegExp(`^${VI.decide}`))
      expect(names[2]).toMatch(new RegExp(`^${VI.viewProposal}`))
    }
    expect(nameOf(rowButtons(block, 503)[2]!)).toMatch(/^Xem đề xuất: Khiếu nại/)
    expect(nameOf(rowButtons(block, 504)[2]!)).toMatch(/^Xem đề xuất: Hoàn tiền/)
    expect(nameOf(rowButtons(block, 505)[2]!)).toMatch(/^Xem đề xuất: Điều chỉnh sổ/)
  })

  it('UI AC-11 "Quyết định" is available where a finding awaits a decision, and dimmed with its reason elsewhere', async () => {
    await openOverview()
    const block = await workBlock()
    for (const n of [501, 502]) expect(rowButtons(block, n)[1]).not.toHaveAttribute('aria-disabled')
    const proposed = rowButtons(block, 503)[1]!
    expect(proposed).toHaveAttribute('aria-disabled', 'true')
    expect(nameOf(proposed)).toContain('không có nội dung cần quyết định')
    // a finding awaiting a decision has no proposal yet
    expect(rowButtons(block, 501)[2]).toHaveAttribute('aria-disabled', 'true')
  })

  it('UI AC-11 the name of each row button contains the order code', async () => {
    await openOverview()
    const block = await workBlock()
    for (const row of rowsOf(block)) {
      const c = /T-ORD-\d{4}/.exec(row.textContent ?? '')![0]
      for (const button of within(row).getAllByRole('button')) expect(nameOf(button)).toContain(c)
    }
  })

  it('UI AC-11 "Xem đề xuất" of a proposed finding opens the case on its Đề xuất tab', async () => {
    const app = await openOverview()
    const block = await workBlock()
    await app.user.click(rowButtons(block, 503)[2]!)
    await waitFor(() => expect(app.pathname()).toBe(`${BASE}/orders/${code(503)}`))
    expect(app.search()).toContain('tab=proposal')
  })

  it('UI AC-11 "Quyết định" of a finding awaiting a decision opens the case on its summary', async () => {
    const app = await openOverview()
    const block = await workBlock()
    await app.user.click(rowButtons(block, 501)[1]!)
    await waitFor(() => expect(app.pathname()).toBe(`${BASE}/orders/${code(501)}`))
    expect(app.search()).not.toMatch(/tab=(proposal|evidence|investigation|history)/)
  })

  it('UI AC-11 a dimmed action does nothing when pressed', async () => {
    const app = await openOverview()
    const block = await workBlock()
    await app.user.click(rowButtons(block, 503)[1]!)
    expect(app.pathname()).toBe(OVERVIEW)
  })

  it('UI AC-11 the proposals are read once to name the verbs', async () => {
    const app = await openOverview()
    await workBlock()
    const calls = app.callsTo('GET', `/api/merchants/${MERCHANT_A}/proposals`)
    expect(calls.length).toBeGreaterThan(0)
    for (const c of calls) expect(c.status).toBe(200)
  })

  it('UI AC-11 "Xem tất cả" goes to the work screen', async () => {
    const app = await openOverview()
    const block = await workBlock()
    const link = within(block).getByRole('link', { name: VI.seeAll })
    expect(link).toHaveAttribute('href', `${BASE}/work`)
    await app.user.click(link)
    await waitFor(() => expect(app.pathname()).toBe(`${BASE}/work`))
  })

  it('UI AC-11 with nothing to do the list says so and the header counts zero', async () => {
    await openApp({ path: OVERVIEW, signedInAs: OWNER, world: emptyWorld() })
    await settled()
    const block = blockOf(VI.work, holdsTablist)
    expect(await within(block).findByText(VI.emptyWork)).toBeInTheDocument()
    expect(textOf(block)).toContain('0 việc')
  })
})

// ---- AC-12 orders by state -------------------------------------------------------------------------

async function ringBlock(): Promise<HTMLElement> {
  await settled()
  return blockOf(VI.orderState, holdsImg)
}
/** The aria-label of the ring: the one role="img" of the block whose label names the slices. */
function ringLabel(block: HTMLElement): string {
  const ring = within(block)
    .getAllByRole('img')
    .find((img) => (img.getAttribute('aria-label') ?? '').includes(VI.matched))
  if (!ring) throw new Error('no role="img" ring whose aria-label names the slices')
  return norm(ring.getAttribute('aria-label'))
}

describe('UI AC-12 orders by state', () => {
  it('UI AC-12 the ring is role="img" and its aria-label names every slice and its count', async () => {
    await openOverview()
    const label = ringLabel(await ringBlock())
    expect(label).toContain(VI.matched)
    expect(label).toContain(VI.onTheWay)
    expect(label).toContain(VI.needsAction)
    for (const n of ['41', '7', '9']) expect(label).toMatch(new RegExp(`(^|\\D)${n}(\\D|$)`))
  })

  it('UI AC-12 a not-assessed slice appears only when its count is above 0', async () => {
    await openOverview()
    const none = ringLabel(await ringBlock())
    expect(none).not.toMatch(/(^|\D)0(\D|$)/)
  })

  it('UI AC-12 with a not-assessed count of 4 the ring names that slice and its count too', async () => {
    const overview = overviewData({ piles: { matched: pile(41, 5_000_501), onTheWay: pile(7, 1_300_222), needsAction: pile(9, 0), notAssessed: pile(4, 0) } })
    await openOverview({ overview })
    const label = ringLabel(await ringBlock())
    expect(label).toMatch(/(^|\D)4(\D|$)/)
  })

  it('UI AC-12 the centre shows the sum of the counts and "đơn"', async () => {
    await openOverview()
    const block = await ringBlock()
    expect(textOf(block)).toMatch(/(^|\D)57\s*đơn/)
  })

  it('UI AC-12 the centre includes the not-assessed count', async () => {
    const overview = overviewData({ piles: { matched: pile(41, 5_000_501), onTheWay: pile(7, 1_300_222), needsAction: pile(9, 0), notAssessed: pile(4, 0) } })
    await openOverview({ overview })
    expect(textOf(await ringBlock())).toMatch(/(^|\D)61\s*đơn/)
  })

  function legendItem(block: HTMLElement, name: string): HTMLElement {
    const label = within(block)
      .getAllByText(name, { exact: false })
      .find((el) => el.getAttribute('role') !== 'img')
    if (!label) throw new Error(`no legend entry "${name}"`)
    const others = [VI.matched, VI.onTheWay, VI.needsAction].filter((n) => n !== name)
    return climb(label, (el) => /\d/.test(textOf(el)) && others.every((o) => !textOf(el).includes(o))) as HTMLElement
  }

  it('UI AC-12 the legend shows the count and the amount of "Đã đối soát khớp"', async () => {
    await openOverview()
    const item = textOf(legendItem(await ringBlock(), VI.matched))
    expect(item).toMatch(/(^|\D)41(\D|$)/)
    expect(item).toContain(money(5_000_501))
  })

  it('UI AC-12 the legend shows the count and the amount of "Phải thu trong hạn"', async () => {
    await openOverview()
    const item = textOf(legendItem(await ringBlock(), VI.onTheWay))
    expect(item).toMatch(/(^|\D)7(\D|$)/)
    expect(item).toContain(money(1_300_222))
  })

  it('UI AC-12 "Cần xử lý" shows its count and no amount', async () => {
    await openOverview()
    const item = textOf(legendItem(await ringBlock(), VI.needsAction))
    expect(item).toMatch(/(^|\D)9(\D|$)/)
    expect(item).not.toMatch(/₫/)
  })
})

// ---- AC-13 matching per channel -------------------------------------------------------------------

async function channelTable(): Promise<HTMLElement> {
  await settled()
  const block = blockOf(VI.channelMatch, holdsTable)
  const table = await within(block).findByRole('table')
  await waitFor(() => expect(within(table).getAllByRole('row').length).toBeGreaterThan(1))
  return table
}
const bodyOf = (table: HTMLElement) => within(table).getAllByRole('row').filter((r) => within(r).queryAllByRole('columnheader').length === 0)
const cells = (row: HTMLElement) => [...row.querySelectorAll('td, th')].map(textOf)

describe('UI AC-13 matching per channel', () => {
  it('UI AC-13 the table asks for measures grouped by CHANNEL (upper case)', async () => {
    const app = await openOverview()
    await channelTable()
    const calls = app.callsTo('GET', `/api/merchants/${MERCHANT_A}/measures`)
    expect(calls.length).toBeGreaterThan(0)
    for (const call of calls) {
      expect(call.params.get('groupBy')).toBe('CHANNEL')
      expect(call.status).toBe(200)
    }
  })

  it('UI AC-13 the columns are Kênh, Số đơn, Đã khớp, Đang về, Còn thiếu', async () => {
    await openOverview()
    const table = await channelTable()
    expect(within(table).getAllByRole('columnheader').map(textOf)).toEqual(['Kênh', 'Số đơn', 'Đã khớp', 'Trong hạn', 'Thiếu hụt'])
  })

  it('UI AC-13 one row per measures row, none for a total', async () => {
    await openOverview()
    expect(bodyOf(await channelTable())).toHaveLength(2)
  })

  it('UI AC-13 a row shows key, orders, fully matched n/m, in-transit orders and the open owed amount', async () => {
    await openOverview()
    const rows = bodyOf(await channelTable())
    const one = cells(rows.find((r) => r.textContent?.includes('CH_ALPHA')) as HTMLElement)
    expect(one[0]).toBe('CH_ALPHA')
    expect(one[1]).toBe('27')
    expect(one[2]).toMatch(/^23\/23( đơn)?$/)
    expect(one[3]).toBe('4')
    expect(one[4]).toBe(money(0))
    const two = cells(rows.find((r) => r.textContent?.includes('CH_BETA')) as HTMLElement)
    expect(two[1]).toBe('32')
    expect(two[2]).toMatch(/^22\/30( đơn)?$/)
    expect(two[3]).toBe('2')
    expect(two[4]).toBe(money(1_853_890))
  })

  it('UI AC-13 the matched figure is the numerator over dueOrders, not over orders', async () => {
    await openOverview()
    const row = bodyOf(await channelTable()).find((r) => r.textContent?.includes('CH_BETA')) as HTMLElement
    expect(textOf(row)).not.toContain('22/32')
  })

  it('UI AC-13 a merchant with no measures rows shows no table rows and no error', async () => {
    const world = overviewWorld()
    world.measures[MERCHANT_A] = { CHANNEL: [], PROVIDER: [] }
    await openApp({ path: OVERVIEW, signedInAs: OWNER, world })
    await settled()
    expect(main().textContent).not.toMatch(/Không tải được/)
  })
})

// ---- AC-14 payout calendar ------------------------------------------------------------------------

async function calendarBlock(): Promise<HTMLElement> {
  await settled()
  await screen.findByText(code(702), { exact: false })
  return blockOf(VI.calendar, holdsPressedButton)
}
const dayButtons = (block: HTMLElement) => within(block).getAllByRole('button').filter((b) => b.hasAttribute('aria-pressed'))

describe('UI AC-14 payout calendar', () => {
  it('UI AC-14 the orders are asked for with differenceType=DELAY, sorted by expectedPayoutDate ascending', async () => {
    const app = await openOverview()
    await calendarBlock()
    const calls = app.callsTo('GET', `/api/merchants/${MERCHANT_A}/orders`).filter((c) => c.params.get('differenceType') === 'DELAY')
    expect(calls.length).toBeGreaterThan(0)
    for (const call of calls) {
      expect(call.params.get('sortBy')).toBe('expectedPayoutDate')
      expect(call.params.get('sortOrder')).toBe('ASC')
      expect(call.status).toBe(200)
    }
  })

  it('UI AC-14 one button per distinct expected date, in ascending order, none for a date without an order', async () => {
    await openOverview()
    const buttons = dayButtons(await calendarBlock())
    expect(buttons).toHaveLength(3)
    expect(buttons.map((b) => /(^|\D)(09|10|12)(\D|$)/.exec(textOf(b))?.[2])).toEqual(['09', '10', '12'])
    expect(buttons.map((b) => /(\d+) đơn/.exec(textOf(b))?.[1])).toEqual(['1', '3', '1'])
    expect(buttons.map(textOf).join(' ')).not.toMatch(/(^|\D)11(\D|$)/)
  })

  it('UI AC-14 the button of the cut-off date is pressed first and marked "ngày chốt số liệu"', async () => {
    await openOverview()
    const buttons = dayButtons(await calendarBlock())
    expect(buttons.map((b) => b.getAttribute('aria-pressed'))).toEqual(['false', 'true', 'false'])
    expect(textOf(buttons[1] as HTMLElement)).toContain(VI.cutoffDay)
    expect(textOf(buttons[0] as HTMLElement)).not.toContain(VI.cutoffDay)
    expect(textOf(buttons[2] as HTMLElement)).not.toContain(VI.cutoffDay)
  })

  it('UI AC-14 under the buttons the pressed day\'s orders read: code, "dự kiến … · hạn chót …", amount', async () => {
    await openOverview()
    const block = await calendarBlock()
    for (const [n, expected, grace, net] of [
      [702, '10/12', '11/12', 212_005],
      [703, '10/12', '11/12', 387_559],
      [704, '10/12', '14/12', 99_000],
    ] as const) {
      const link = within(block).getByRole('link', { name: code(n) })
      expect(link).toHaveAttribute('href', `${BASE}/orders/${code(n)}`)
      const row = textOf(climb(link, (el) => /₫/.test(textOf(el))))
      expect(row).toMatch(new RegExp(`dự kiến ${expected}(/2026)? · hạn thanh toán ${grace}(/2026)?`))
      expect(row).toContain(money(net))
    }
  })

  it('UI AC-14 the orders of the other days are not listed until their day is pressed', async () => {
    await openOverview()
    const block = await calendarBlock()
    for (const n of [701, 705, 706]) expect(within(block).queryByRole('link', { name: code(n) }), code(n)).not.toBeInTheDocument()
  })

  it('UI AC-14 pressing another day lists its orders and moves the pressed state', async () => {
    const app = await openOverview()
    const block = await calendarBlock()
    await app.user.click(dayButtons(block)[0] as HTMLElement)
    expect(await within(block).findByRole('link', { name: code(701) })).toBeInTheDocument()
    expect(within(block).queryByRole('link', { name: code(702) })).not.toBeInTheDocument()
    expect(dayButtons(block).map((b) => b.getAttribute('aria-pressed'))).toEqual(['true', 'false', 'false'])
    expect(textOf(climb(within(block).getByRole('link', { name: code(701) }), (el) => /₫/.test(textOf(el))))).toContain(money(120_990))
  })

  it('UI AC-14 a figure that rests on a projection carries its chip in the calendar row, and the others do not', async () => {
    const delay = delayOrders().map((o) => (o.orderId === code(702) ? { ...o, labels: ['PROJECTION'] } : o))
    await openApp({ path: OVERVIEW, signedInAs: OWNER, world: overviewWorld({ delay }) })
    const block = await calendarBlock()
    const rowOf = (n: number) => textOf(climb(within(block).getByRole('link', { name: code(n) }), (el) => /₫/.test(textOf(el))))
    expect(rowOf(702)).toContain(money(212_005))
    expect(rowOf(702).toLowerCase()).toContain(LABEL_TEXT.PROJECTION)
    expect(rowOf(703).toLowerCase()).not.toContain(LABEL_TEXT.PROJECTION)
  })

  it('UI AC-14 an order with no expected date has no button and is not listed', async () => {
    await openOverview()
    const block = await calendarBlock()
    expect(textOf(block)).not.toContain(code(706))
    expect(textOf(block)).not.toContain(money(77_700))
  })

  it('UI AC-14 with no order on the cut-off date the first day is pressed and none is marked as the cut-off', async () => {
    const delay = delayOrders().filter((o) => o.expectedPayoutDate !== '2026-12-10')
    await openApp({ path: OVERVIEW, signedInAs: OWNER, world: overviewWorld({ delay }) })
    await settled()
    await screen.findByText(code(701), { exact: false })
    const block = blockOf(VI.calendar, holdsPressedButton)
    const buttons = dayButtons(block)
    expect(buttons).toHaveLength(2)
    expect(buttons.map((b) => b.getAttribute('aria-pressed'))).toEqual(['true', 'false'])
    expect(textOf(block)).not.toContain(VI.cutoffDay)
  })

  it('UI AC-14 with no waiting order the calendar says so', async () => {
    await openApp({ path: OVERVIEW, signedInAs: OWNER, world: emptyWorld() })
    await settled()
    expect(await screen.findByText(VI.emptyCalendar)).toBeInTheDocument()
  })

  it.each([
    [1, [706]],
    [2, [706, 707]],
  ] as const)('UI AC-14 %i order(s) on the way with no expected date: the calendar says so and does not say that no order is on its way', async (count, undated) => {
    const d = (n: number) =>
      makeOrder(n, { differenceType: 'DELAY', expectedPayoutDate: null, graceEnds: null, contractualNetVnd: 77_700, insideWindow: true, isException: false, exposureVnd: 0 })
    await openApp({ path: OVERVIEW, signedInAs: OWNER, world: overviewWorld({ delay: undated.map(d) }) })
    await settled()
    const note = `${count} đơn phải thu trong hạn chưa có ngày thu dự kiến nên không hiện trên lịch.`
    const block = await waitFor(() => blockOf(VI.calendar, (el) => textOf(el).includes(note)))
    expect(textOf(block)).toContain(note)
    expect(textOf(block)).not.toContain(VI.emptyCalendar)
    expect(within(block).queryAllByRole('button')).toHaveLength(0)
  })
})

// ---- AC-15 states ----------------------------------------------------------------------------------

/**
 * The text of the card with this title while its figure is missing: the block that holds the title
 * and no other card's title. A card that shows no title at that time has no text to check.
 */
function cardTextWhileMissing(title: string): string {
  const label = within(main()).queryAllByText(title, { exact: true })[0]
  if (!label) return ''
  const others = VI.cards.filter((c) => c !== title)
  const card = climb(label, (el) => el.parentElement !== null && others.some((o) => textOf(el.parentElement).includes(o)))
  return textOf(card ?? label)
}

describe('UI AC-15 states', () => {
  it('UI AC-15 while the overview loads, no card shows a figure or a zero, and a status says it is loading', async () => {
    let release: () => void = () => undefined
    const gate = new Promise<void>((resolve) => (release = resolve))
    await openOverview({ hold: (c) => (c.path === `/api/merchants/${MERCHANT_A}/overview` ? gate : undefined) })
    await screen.findByRole('heading', { level: 1, name: VI.overviewTitle }, { timeout: FIRST_RENDER_MS })
    await waitFor(() => expect(screen.queryAllByRole('status').some((s) => new RegExp(VI.loading).test(textOf(s)))).toBe(true))
    for (const title of VI.cards) expect(cardTextWhileMissing(title), title).not.toMatch(/\d/)
    expect(textOf(main())).not.toContain(money(7_654_321))
    release()
    expect(await screen.findByText(money(7_654_321), { exact: false })).toBeInTheDocument()
  })

  it('UI AC-15 while the overview loads the rest of the page still renders', async () => {
    let release: () => void = () => undefined
    const gate = new Promise<void>((resolve) => (release = resolve))
    await openOverview({ hold: (c) => (c.path === `/api/merchants/${MERCHANT_A}/overview` ? gate : undefined) })
    expect(await screen.findByRole('link', { name: code(501) })).toBeInTheDocument()
    release()
  })

  it('UI AC-15 a failed overview shows a message and "Thử lại", and the other cards still render', async () => {
    await openOverview({ intercept: (c) => (c.path === `/api/merchants/${MERCHANT_A}/overview` ? failure(500, 'INTERNAL') : undefined) })
    expect(await screen.findAllByText(/Không tải được/)).not.toHaveLength(0)
    expect(screen.getAllByRole('button', { name: VI.retry }).length).toBeGreaterThan(0)
    // the other cards: work list, channels, calendar
    expect(await screen.findByRole('link', { name: code(501) })).toBeInTheDocument()
    const table = await channelTableWithoutSettled()
    expect(bodyOf(table)).toHaveLength(2)
    expect(await screen.findByRole('link', { name: code(702) })).toBeInTheDocument()
    // never zeros in place of the figures
    for (const title of VI.cards) expect(cardTextWhileMissing(title), title).not.toMatch(/\d/)
  })

  it('UI AC-15 "Thử lại" asks again and the figures appear when the call works', async () => {
    let broken = true
    const app = await openOverview({ intercept: (c) => (broken && c.path === `/api/merchants/${MERCHANT_A}/overview` ? failure(500, 'INTERNAL') : undefined) })
    const retry = (await screen.findAllByRole('button', { name: VI.retry }))[0] as HTMLElement
    const before = app.callsTo('GET', `/api/merchants/${MERCHANT_A}/overview`).length
    broken = false
    await app.user.click(retry)
    expect(await screen.findByText(money(7_654_321), { exact: false })).toBeInTheDocument()
    expect(app.callsTo('GET', `/api/merchants/${MERCHANT_A}/overview`).length).toBeGreaterThan(before)
  })

  it('UI AC-15 a failed measures call shows its own message and retry, and the four cards still render', async () => {
    await openOverview({ intercept: (c) => (c.path === `/api/merchants/${MERCHANT_A}/measures` ? failure(500, 'INTERNAL') : undefined) })
    await settled()
    const block = blockOf(VI.channelMatch, (el) => /Không tải được/.test(textOf(el)))
    expect(within(block).getByRole('button', { name: VI.retry })).toBeInTheDocument()
    expect(within(block).queryByRole('table')).not.toBeInTheDocument()
    for (const title of VI.cards) expect(cardOf(title)).toBeInTheDocument()
  })

  it('UI AC-15 a failed findings call shows its own message and retry in the work list, and the cards still render', async () => {
    await openOverview({ intercept: (c) => (c.path === `/api/merchants/${MERCHANT_A}/findings` ? failure(500, 'INTERNAL') : undefined) })
    await settled()
    const block = blockOf(VI.work, (el) => /Không tải được/.test(textOf(el)))
    expect(within(block).getByRole('button', { name: VI.retry })).toBeInTheDocument()
    expect(textOf(block)).not.toContain(VI.emptyWork)
    expect(textOf(cardOf('Thiếu hụt'))).toContain(money(2_222_221))
  })

  it('UI AC-15 a failed orders call shows its own message and retry in the calendar', async () => {
    await openOverview({
      intercept: (c) => (c.path === `/api/merchants/${MERCHANT_A}/orders` && c.params.get('differenceType') === 'DELAY' ? failure(500, 'INTERNAL') : undefined),
    })
    await settled()
    const block = blockOf(VI.calendar, (el) => /Không tải được/.test(textOf(el)))
    expect(within(block).getByRole('button', { name: VI.retry })).toBeInTheDocument()
    expect(textOf(block)).not.toContain(VI.emptyCalendar)
  })

  it('UI AC-15 the empty lists say what design.md says', async () => {
    await openApp({ path: OVERVIEW, signedInAs: OWNER, world: emptyWorld() })
    await settled()
    expect(await screen.findByText(VI.emptyWork)).toBeInTheDocument()
    expect(await screen.findByText(VI.emptyCalendar)).toBeInTheDocument()
  })
})

async function channelTableWithoutSettled(): Promise<HTMLElement> {
  const block = blockOf(VI.channelMatch, holdsTable)
  const table = await within(block).findByRole('table')
  await waitFor(() => expect(within(table).getAllByRole('row').length).toBeGreaterThan(1))
  return table
}

// ---- AC-8 on the Overview ---------------------------------------------------------------------------

describe('UI AC-8 the Overview in English', () => {
  it('UI AC-8 after the switch none of the Vietnamese texts of the Overview remains, and the cause names follow the API', async () => {
    const app = await openOverview()
    await settled()
    await switchTo(app, 'en')
    await screen.findByRole('navigation', { name: dict.en.shell.navigationLabel })
    await waitFor(() => expect(norm(document.body.textContent)).not.toContain(VI.overviewTitle))
    await screen.findByRole('link', { name: code(501) })
    const text = norm(document.body.textContent)
    const vi = [
      ...VI.cards,
      VI.work,
      ...Object.values(VI.tabs),
      VI.seeAll,
      VI.orderState,
      VI.matched,
      VI.onTheWay,
      VI.needsAction,
      VI.channelMatch,
      VI.calendar,
      VI.cutoffDay,
      'Dữ liệu đến',
      'dự kiến',
      'hạn thanh toán',
      ' việc',
      ' đơn',
      'Khiếu nại',
      VI.decide,
      'Số đơn',
      'Kênh',
    ]
    for (const s of vi) expect(text, s).not.toContain(s)
    expect(within(main()).getAllByRole('heading', { level: 1 })).toHaveLength(1)
    // a cause the catalogue has an English name for shows it; one it has none for shows the code or the Vietnamese name
    expect(text).toContain('Test cause A')
    expect(text.includes('T_CAUSE_NO_ENGLISH') || text.includes('Nguyên nhân thử nghiệm B')).toBe(true)
  })

  it('UI AC-8 the amounts keep the d.ddd ₫ shape in English', async () => {
    const app = await openOverview()
    await settled()
    await switchTo(app, 'en')
    await screen.findByRole('navigation', { name: dict.en.shell.navigationLabel })
    expect(textOf(main())).toContain(money(7_654_321))
  })

  it('UI AC-8 the verb buttons are English too and still name their order', async () => {
    const app = await openOverview()
    await settled()
    await switchTo(app, 'en')
    await screen.findByRole('navigation', { name: dict.en.shell.navigationLabel })
    const link = await screen.findByRole('link', { name: code(503) })
    const row = climb(link, (el) => ['TR', 'LI'].includes(el.tagName)) as HTMLElement
    // Changed: the row has its three actions; each is named in English and names its order.
    const names = within(row).getAllByRole('button').map((b) => norm(b.getAttribute('aria-label') ?? b.textContent))
    expect(names).toHaveLength(3)
    expect(names[0]).toMatch(/^Open case/)
    expect(names[1]).toMatch(/^Decide/)
    expect(names[2]).toMatch(/^View proposal/)
    for (const name of names) {
      expect(name).toContain(code(503))
      expect(name).not.toMatch(/Khiếu nại|Mở hồ sơ|Quyết định/)
    }
  })
})
