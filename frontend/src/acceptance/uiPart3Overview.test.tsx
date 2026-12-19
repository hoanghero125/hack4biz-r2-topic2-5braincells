// Part 3, screen B: the Overview leads with the money still owed, and its figures and work rows lead somewhere.
import { screen, waitFor, within } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import {
  MERCHANT_A,
  OWNER,
  breakdown,
  makeFinding,
  makeMeasureRow,
  makeOrder,
  makeOverview,
  makeProposal,
  makeWorld,
  openApp,
  pile,
  type Overview,
  type World,
} from './test/contractApi'
import { VI, cardOf, money, textOf } from './test/ui'
import { FIRST_RENDER_MS } from './harness'

const BASE = `/merchants/${MERCHANT_A}`
const OVERVIEW = `${BASE}/overview`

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
describe('Part 3 B: the Overview', () => {
  it('the money still owed leads: its figure links to the losses in the work list, and what it is made of sits beside it', async () => {
    await openApp({ path: OVERVIEW, signedInAs: OWNER, world: overviewWorld() })
    await screen.findByRole('heading', { level: 1, name: VI.overviewTitle }, { timeout: FIRST_RENDER_MS })
    const owed = await waitFor(() => cardOf('Còn thiếu'))
    const link = within(owed).getByRole('link', { name: money(2_222_221) })
    expect(link.getAttribute('href')).toBe(`${BASE}/work?kind=LOSS`)
    const made = textOf(owed)
    expect(made).toContain('Theo hợp đồng')
    expect(made).toContain(money(1_922_221))
    expect(made).toContain(money(300_000))
    expect(made).toContain('tạm tính')
  })

  it('the held-for-customers figure links to the customers\' money in the work list; the due and received figures are plain', async () => {
    await openApp({ path: OVERVIEW, signedInAs: OWNER, world: overviewWorld() })
    await screen.findByRole('heading', { level: 1, name: VI.overviewTitle }, { timeout: FIRST_RENDER_MS })
    const held = await waitFor(() => cardOf('Đang giữ hộ khách'))
    expect(within(held).getByRole('link', { name: money(456_789) }).getAttribute('href')).toBe(`${BASE}/work?kind=EXCESS`)
    expect(within(await waitFor(() => cardOf('Phải nhận theo hợp đồng'))).queryByRole('link')).toBeNull()
    expect(within(await waitFor(() => cardOf('Đã nhận'))).queryByRole('link')).toBeNull()
  })

  it('the order piles that have a list lead to it: needs action to the work list, on the way to the waiting list; matched has none', async () => {
    await openApp({ path: OVERVIEW, signedInAs: OWNER, world: overviewWorld() })
    await screen.findByRole('heading', { level: 1, name: VI.overviewTitle }, { timeout: FIRST_RENDER_MS })
    const needs = await screen.findByRole('link', { name: /Cần xử lý.*9 đơn/ })
    expect(needs.getAttribute('href')).toBe(`${BASE}/work`)
    expect(screen.getByRole('link', { name: /Đang trên đường về.*7 đơn/ }).getAttribute('href')).toBe(`${BASE}/watching`)
    expect(screen.queryByRole('link', { name: /Đã về và khớp.*41 đơn/ })).toBeNull()
  })

  it('a row of the work list opens its case from anywhere on the row', async () => {
    const app = await openApp({ path: OVERVIEW, signedInAs: OWNER, world: overviewWorld() })
    await screen.findByRole('heading', { level: 1, name: VI.overviewTitle }, { timeout: FIRST_RENDER_MS })
    const row = (await screen.findAllByRole('row')).find((r) => textOf(r).includes(code(501)))!
    expect(row.className).toContain('cursor-pointer')
    await app.user.click(within(row).getAllByRole('cell')[2]!)
    await waitFor(() => expect(app.pathname()).toBe(`${BASE}/orders/${code(501)}`))
  })
})
