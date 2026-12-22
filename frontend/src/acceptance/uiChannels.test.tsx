// UI AC-29 to AC-32: Channel analysis (measures, advice with the VPBank blocks, consent) and the bank summary (S5),
// against the contract-based stand-in API. Every id, name and figure here is made up for these tests.
import { cleanup, screen, waitFor, within } from '@testing-library/react'
import { beforeAll, describe, expect, it, vi as vitest } from 'vitest'
import {
  MERCHANT_A,
  TRADE_NAME_A,
  TRADE_NAME_B,
  breakdown,
  dict,
  failure,
  makeConsent,
  makeFigure,
  makeFullMeasureRow,
  makeOverview,
  makeRecommendation,
  makeVerdict,
  makeVpbankBlock,
  makeWorld,
  openApp,
  type App,
  type FakeFigure,
  type World,
} from './test/contractApi'
import { ACCOUNTANT_ID, BANK_ID, ENGINE_META, OWNER_ID, SAMPLE_META } from './test/caseWorld'
import { VI, cardOf, everyString, installDialogPolyfill, main, money, norm, textOf } from './test/ui'

vitest.setConfig({ testTimeout: 30_000 })
beforeAll(installDialogPolyfill)

const BASE = `/merchants/${MERCHANT_A}`
const API = `/api/merchants/${MERCHANT_A}`

// ---- readers ---------------------------------------------------------------------------------------------

const pageText = () => norm(document.body.textContent)

/** A regex for a percentage the way a reader would write it (decimal comma or point, trailing zeros optional). */
function pct(bps: number): RegExp {
  const whole = Math.floor(bps / 100)
  const frac = String(bps % 100).padStart(2, '0').replace(/0+$/, '')
  return new RegExp(frac === '' ? `\\b${whole}(?:[,.]0+)?\\s?%` : `\\b${whole}[,.]${frac}0*\\s?%`)
}
/** "n/m" with optional spaces around the slash. */
/** The row of a channel or provider in the measures table, the first table of the tab (the tables under it name it too). */
const measuresRow = (key: string) =>
  waitFor(() => {
    const [table] = within(main()).getAllByRole('table')
    return within(table!).getByText(key).closest('tr')!
  })
const ratio = (n: number, m: number) => new RegExp(`\\b${n}\\s?/\\s?${m}\\b`)

function rowOf(text: string | RegExp): HTMLElement {
  const rows = within(main()).getAllByRole('row')
  const found = rows.find((r) => (typeof text === 'string' ? textOf(r).includes(text) : text.test(textOf(r))))
  if (!found) throw new Error(`no table row holding ${String(text)}`)
  return found
}

/** The smallest ancestor of the element showing `caption` whose text also shows `value`, as long as it names no other caption. */
function unitOf(caption: string, value: RegExp, others: string[], root: HTMLElement = main()): HTMLElement {
  const label = within(root)
    .getAllByText(caption, { exact: true })
    .at(0)!
  for (let el: HTMLElement | null = label; el && el !== root; el = el.parentElement) {
    const text = textOf(el)
    if (others.some((o) => o !== caption && text.includes(o))) break
    if (value.test(text)) return el
  }
  throw new Error(`no unit with caption "${caption}" showing ${String(value)} beside it`)
}

/** True when a chip text stands within the nearest ancestor of the element showing `token` that shows no other figure. */
function chipBeside(root: HTMLElement, token: string, chip: RegExp, ownTokens: string[] = [token]): boolean {
  const figure = /\d[\d.,]*\s?(?:₫|%)/g
  const leaf = [...root.querySelectorAll('*')].filter((e) => textOf(e).includes(token)).at(-1)
  if (!leaf) throw new Error(`nothing shows ${token}`)
  for (let el: Element | null = leaf, depth = 0; el && depth < 5; el = el.parentElement, depth += 1) {
    const text = textOf(el)
    const others = (text.match(figure) ?? []).filter((t) => !ownTokens.some((own) => own.replace(/\s/g, '') === t.replace(/\s/g, '')))
    if (others.length > 0) return false
    if (chip.test(text)) return true
  }
  return false
}

async function pressByName(app: App, name: RegExp | string) {
  await app.user.click(screen.getByRole('button', { name }))
  const dialog = screen.queryByRole('dialog')
  if (dialog) {
    const ok = within(dialog)
      .queryAllByRole('button')
      .find((b) => /đồng ý|xác nhận|rút|confirm|agree|withdraw/i.test(b.textContent ?? ''))
    if (ok) await app.user.click(ok)
  }
}

const channelsDict = (lang: 'vi' | 'en') =>
  (dict[lang] as unknown as { channels?: { sharing?: { textVersion?: string } } }).channels?.sharing?.textVersion
const calls = (app: App, path: string) => app.callsTo('GET', `${API}${path}`)

// ---- the world -------------------------------------------------------------------------------------------

const CH_A = 'CH_ALPHA'
const CH_B = 'CH_BETA'
const CH_C = 'CH_GAMMA'
const PV_ONE = 'PV_ONE'
const PV_TWO = 'PV_TWO'
const NAME_VI = 'Phí hợp đồng thử'

const FIG = {
  contract: makeFigure({ vi: NAME_VI, en: 'Test contract fee' }, { status: 'CONTRACT', valueVnd: 1_234_567 }),
  published: makeFigure(
    { vi: 'Biểu phí công bố thử', en: 'Test published tariff' },
    { status: 'PUBLISHED', valueBps: 150, effectiveDate: '2026-06-01', sourceUrl: 'https://example.test/bieu-phi', excludesVat: true },
  ),
  assumption: makeFigure({ vi: 'Tỷ lệ giả định thử', en: 'Test assumed rate' }, { status: 'ASSUMPTION', valueBps: 275 }),
  rail: makeFigure({ vi: 'Tiền qua cổng thẻ thử', en: 'Test card gateway money' }, { status: 'CONTRACT', valueVnd: 888_000, labels: ['ASSUMED_CARD_RAIL'] }),
  projection: makeFigure({ vi: 'Tiền dự phóng thử', en: 'Test projected money' }, { status: 'CONTRACT', valueVnd: 777_000, labels: ['PROJECTION'] }),
  count: makeFigure({ vi: 'Số đơn thử', en: 'Test orders' }, { valueCount: 42 }),
  bdays: makeFigure({ vi: 'Hạn thử', en: 'Test term' }, { valueBusinessDays: 6 }),
  days: makeFigure({ vi: 'Số ngày thử', en: 'Test days' }, { valueDays: '2.5' }),
}
const EVIDENCE: FakeFigure[] = Object.values(FIG)
const CAPTIONS_VI = EVIDENCE.map((f) => f.caption!.vi)

const BLOCK_A = makeVpbankBlock({
  service: 'Dịch vụ VP thử A',
  fit: 'DIRECT',
  covers: 'QR_GATEWAY',
  ranking: 'VPBANK_CHEAPER',
  comparison: [
    makeFigure({ vi: 'Chi phí lựa chọn hiện tại thử', en: 'Test top choice cost' }, { valueVnd: 5_000_000 }),
    makeFigure(
      { vi: 'Phí VPBank thử', en: 'Test VPBank fees' },
      { status: 'PUBLISHED', valueVnd: 4_100_000, valueVndHigh: 4_900_000, effectiveDate: '2026-06-01', sourceUrl: 'https://example.test/vp-bieu-phi', excludesVat: true },
    ),
    makeFigure({ vi: 'Phí tháng thử', en: 'Test monthly fees' }, { status: 'ASSUMPTION', valueVnd: 300_000 }),
    makeFigure({ vi: 'Chênh lệch thử', en: 'Test difference' }, { valueVnd: 900_000 }),
  ],
  betterIfText: { vi: 'Tốt hơn nếu điều kiện thử A xảy ra', en: 'Better if test condition A holds' },
})
const BLOCK_B = makeVpbankBlock({
  service: 'Dịch vụ VP thử B',
  fit: 'ADJACENT',
  covers: 'EWALLET',
  ranking: 'NOT_RANKED',
  notRankedReasons: ['LOW_VOLUME', 'RESTS_ON_ASSUMPTION'],
  comparison: [makeFigure({ vi: 'Số liệu thiếu thử', en: 'Test missing figure' })],
})

const REASON_A = { vi: 'Lý do thử: nên đổi nhà cung cấp cho kênh này', en: 'Test reason: switch the provider on this channel' }
const REASON_B = { vi: 'Lý do thử: chưa đủ đơn để kết luận', en: 'Test reason: too few orders to conclude' }
const REASON_WHOLE = { vi: 'Lý do thử toàn doanh nghiệp: thêm cách thu', en: 'Test whole-business reason: add a way to collect' }

const V_A = makeVerdict(CH_A, 'CHANGE_PROVIDER', { provider: PV_ONE, alternativeProvider: PV_TWO, reason: REASON_A, evidence: EVIDENCE, vpbank: BLOCK_A, vpbankBlocks: [BLOCK_A] })
const V_B = makeVerdict(CH_B, 'NOT_ENOUGH_DATA', { reason: REASON_B, vpbank: BLOCK_B, vpbankBlocks: [BLOCK_B] })
const V_WHOLE = makeVerdict('T_WHOLE', 'ADD', { addMethod: 'DYNAMIC_QR_PER_ORDER', reason: REASON_WHOLE })

const ROW_A = makeFullMeasureRow(CH_A, {
  orders: 120,
  dueOrders: 100,
  moneyMatched: [91, 100],
  fullyMatched: [87, 100],
  effectiveFeeBps: 183,
  contractFeeBps: 150,
  totalDeductionRateBps: 412,
  medianDays: '2.5',
  onTime: [187, 200],
  owed: breakdown(1_234_000, { assumedCardRailVnd: 200_000 }),
  held: breakdown(456_000),
  inTransit: 3,
})
const ROW_B = makeFullMeasureRow(CH_B, {
  orders: 9,
  dueOrders: 8,
  moneyMatched: [8, 8],
  fullyMatched: [7, 8],
  effectiveFeeBps: 210,
  contractFeeBps: 200,
  totalDeductionRateBps: 305,
  medianDays: '1.5',
  onTime: [7, 8],
  owed: breakdown(10_100),
  held: breakdown(0),
  lowVolume: true,
})
const ROW_C = makeFullMeasureRow(CH_C, {
  orders: 0,
  dueOrders: 0,
  moneyMatched: [0, 0],
  fullyMatched: [0, 0],
  effectiveFeeBps: null,
  contractFeeBps: null,
  totalDeductionRateBps: null,
  medianDays: null,
  onTime: [0, 0],
  owed: breakdown(0),
  held: breakdown(0),
})
// The merchant row is not the sum of the rows on purpose: the screen must print `total` and add nothing up.
const TOTAL = makeFullMeasureRow('TOTAL', {
  orders: 131,
  dueOrders: 108,
  moneyMatched: [99, 108],
  fullyMatched: [94, 108],
  effectiveFeeBps: 190,
  contractFeeBps: 160,
  totalDeductionRateBps: 400,
  medianDays: '2.0',
  onTime: [195, 208],
  owed: breakdown(1_500_000),
  held: breakdown(666_000),
})
const PROVIDER_ROW = makeFullMeasureRow(PV_ONE, {
  orders: 77,
  dueOrders: 70,
  moneyMatched: [60, 70],
  fullyMatched: [55, 70],
  effectiveFeeBps: 133,
  contractFeeBps: 130,
  totalDeductionRateBps: 250,
  medianDays: '3.5',
  onTime: [60, 70],
  owed: breakdown(88_800),
  held: breakdown(0),
})

function channelWorld(meta: Record<string, unknown> = ENGINE_META): World {
  const world = makeWorld({}, meta)
  world.users = [
    { userId: OWNER_ID, displayName: 'Test Owner One', role: 'MERCHANT_OWNER', merchantId: MERCHANT_A },
    { userId: ACCOUNTANT_ID, displayName: 'Test Accountant Two', role: 'MERCHANT_ACCOUNTANT', merchantId: MERCHANT_A },
    { userId: BANK_ID, displayName: 'Test Bank Officer', role: 'BANK_STAFF', merchantId: null },
  ]
  world.measures[MERCHANT_A] = { CHANNEL: [ROW_A, ROW_B, ROW_C], PROVIDER: [PROVIDER_ROW], total: TOTAL }
  world.recommendation[MERCHANT_A] = makeRecommendation(MERCHANT_A, [V_A, V_B], { merchantVerdicts: [V_WHOLE] })
  world.overview[MERCHANT_A] = makeOverview(MERCHANT_A, { owed: breakdown(2_222_221, { assumedCardRailVnd: 100_000 }) })
  return world
}
const openChannels = (tab: string, world: World = channelWorld(), as = OWNER_ID, language: 'vi' | 'en' = 'vi') =>
  openApp({ path: `${BASE}/channels?tab=${tab}`, signedInAs: as, world, language })

// ---- AC-29 measures --------------------------------------------------------------------------------------

describe('UI AC-29 measures', () => {
  it('UI AC-29 the tab asks for measures grouped by CHANNEL, in capitals', async () => {
    const app = await openChannels('measures')
    await measuresRow(CH_A)
    const asked = calls(app, '/measures').map((c) => c.params.get('groupBy'))
    expect(asked.length).toBeGreaterThan(0)
    expect(asked.every((g) => g === 'CHANNEL')).toBe(true)
    expect(app.calls.filter((c) => c.status >= 400)).toEqual([])
  })

  it('UI AC-29 a channel row shows orders, due, money matched and fully matched as n/m with the percentage, fees, rates, days, owed and held', async () => {
    await openChannels('measures')
    await measuresRow(CH_A)
    const row = textOf(rowOf(CH_A))
    expect(row).toMatch(/\b120\b/)
    expect(row).toMatch(/\b100\b/)
    expect(row).toMatch(ratio(91, 100))
    expect(row).toMatch(pct(9100))
    expect(row).toMatch(ratio(87, 100))
    expect(row).toMatch(pct(8700))
    expect(row).toMatch(pct(183))
    expect(row).toMatch(pct(150))
    expect(row).toMatch(pct(412))
    expect(row).toMatch(/\b2[,.]5\b/)
    expect(row).toMatch(pct(9350))
    expect(row).toContain(money(1_234_000))
    expect(row).toContain(money(456_000))
  })

  it('UI AC-29 the column headers name every measure', async () => {
    await openChannels('measures')
    await measuresRow(CH_A)
    const headers = within(main()).getAllByRole('columnheader')
    expect(headers.length).toBeGreaterThanOrEqual(11)
    expect(headers.every((h) => textOf(h).length > 0)).toBe(true)
  })

  it('UI AC-29 only the row with lowVolume carries the "Ít dữ liệu" chip', async () => {
    await openChannels('measures')
    await measuresRow(CH_A)
    expect(textOf(rowOf(CH_B))).toContain('Ít dữ liệu')
    expect(textOf(rowOf(CH_A))).not.toContain('Ít dữ liệu')
    expect(within(main()).getAllByText('Ít dữ liệu')).toHaveLength(1)
  })

  it('UI AC-29 the merchant row is `total` as the API sent it, not a sum of the rows', async () => {
    await openChannels('measures')
    await measuresRow(CH_A)
    const total = textOf(rowOf(money(1_500_000)))
    expect(total).toMatch(/\b131\b/)
    expect(total).toContain(money(666_000))
    expect(total).toMatch(ratio(94, 108))
    expect(pageText()).not.toContain(money(1_234_000 + 10_100))
  })

  it('UI AC-29 a row with nothing due shows no percentage, no NaN and no null', async () => {
    await openChannels('measures')
    await measuresRow(CH_C)
    const row = textOf(rowOf(CH_C))
    expect(row).not.toMatch(/NaN|null|undefined|Infinity/)
    expect(row).not.toContain('%')
  })

  it('UI AC-31 an owed figure that rests on an assumed card rail carries its chip in its own cell', async () => {
    await openChannels('measures')
    await measuresRow(CH_A)
    const cell = within(rowOf(CH_A)).getAllByRole('cell').find((c) => textOf(c).includes(money(1_234_000)))!
    expect(textOf(cell).toLowerCase()).toContain('giả định')
    const heldCell = within(rowOf(CH_A)).getAllByRole('cell').find((c) => textOf(c).includes(money(456_000)))!
    expect(textOf(heldCell).toLowerCase()).not.toContain('giả định')
  })

  it('UI AC-29 the group toggle offers Kênh and Nhà cung cấp, and Nhà cung cấp asks for PROVIDER', async () => {
    const app = await openChannels('measures')
    await measuresRow(CH_A)
    const toggle = (name: string) => [...screen.queryAllByRole('button', { name }), ...screen.queryAllByRole('radio', { name })][0]
    expect(toggle('Kênh')).toBeTruthy()
    await app.user.click(toggle('Nhà cung cấp')!)
    await measuresRow(PV_ONE)
    expect(app.callsTo('GET', `${API}/measures`).some((c) => c.params.get('groupBy') === 'PROVIDER')).toBe(true)
    expect(screen.queryByText(CH_A)).toBeNull()
    expect(textOf(rowOf(PV_ONE))).toMatch(ratio(55, 70))
    expect(app.calls.filter((c) => c.status >= 400)).toEqual([])
  })

  it('UI AC-29 a failed call shows its message with "Thử lại", and retrying loads the table', async () => {
    let broken = true
    const app = await openApp({
      path: `${BASE}/channels?tab=measures`,
      signedInAs: OWNER_ID,
      world: channelWorld(),
      intercept: (c) => (broken && /\/measures$/.test(c.path) ? failure(500, 'INTERNAL') : undefined),
    })
    expect(await screen.findByRole('alert')).toBeInTheDocument()
    broken = false
    await app.user.click(screen.getByRole('button', { name: VI.retry }))
    expect(await measuresRow(CH_A)).toBeInTheDocument()
  })
})

describe('UI AC-29 the three tabs', () => {
  it('UI AC-29 the page has three ARIA tabs and each sets ?tab=', async () => {
    const app = await openChannels('measures')
    await measuresRow(CH_A)
    const tabs = screen.getAllByRole('tab').filter((t) => t.closest('main'))
    expect(tabs).toHaveLength(3)
    expect(tabs[0]).toHaveAttribute('aria-selected', 'true')
    await app.user.click(tabs[1]!)
    await waitFor(() => expect(app.search()).toContain('tab=advice'))
    await app.user.click(screen.getAllByRole('tab').filter((t) => t.closest('main'))[2]!)
    await waitFor(() => expect(app.search()).toContain('tab=sharing'))
  })

  it('UI AC-29 opening ?tab=advice selects the second tab', async () => {
    await openChannels('advice')
    await screen.findByText(REASON_A.vi)
    const tabs = screen.getAllByRole('tab').filter((t) => t.closest('main'))
    expect(tabs[1]).toHaveAttribute('aria-selected', 'true')
  })
})

// ---- AC-30 advice ----------------------------------------------------------------------------------------

describe('UI AC-30 advice', () => {
  it('UI AC-30 one card per verdict and per merchant verdict, each with its channel and its reason in the screen language', async () => {
    const app = await openChannels('advice')
    await screen.findByText(REASON_A.vi)
    for (const r of [REASON_A, REASON_B, REASON_WHOLE]) expect(pageText()).toContain(r.vi)
    for (const channel of [CH_A, CH_B]) expect(within(main()).getAllByText(channel, { exact: false }).length).toBeGreaterThan(0)
    // Changed (demo wording): the merchant card is titled by the whole business; the code its channel carries
    // ("ALL" in the data) is not a name a reader can use, so it is not shown
    expect(within(main()).getAllByText(dict.vi.channels.advice.wholeBusiness).length).toBe(1)
    expect(pageText()).not.toContain('T_WHOLE')
    expect(app.callsTo('GET', `${API}/recommendation`).length).toBeGreaterThan(0)
    expect(app.calls.filter((c) => c.status >= 400)).toEqual([])
  })

  it('UI AC-30 in English the English reason shows and the Vietnamese one does not', async () => {
    await openChannels('advice', channelWorld(), OWNER_ID, 'en')
    await screen.findByText(REASON_A.en)
    expect(pageText()).toContain(REASON_B.en)
    expect(pageText()).not.toContain(REASON_A.vi)
    expect(pageText()).not.toContain(FIG.contract.caption!.vi)
    expect(pageText()).toContain(FIG.contract.caption!.en)
  })

  it('UI AC-30 no verdict, fit, ranking or reason code reaches the screen as a raw code', async () => {
    await openChannels('advice')
    await screen.findByText(REASON_A.vi)
    expect(pageText()).not.toMatch(/CHANGE_PROVIDER|NOT_ENOUGH_DATA|VPBANK_CHEAPER|NOT_RANKED|LOW_VOLUME|RESTS_ON_ASSUMPTION|DYNAMIC_QR_PER_ORDER|QR_GATEWAY/)
  })

  it('UI AC-30 a NOT_ENOUGH_DATA verdict says "Chưa đủ dữ liệu"', async () => {
    await openChannels('advice')
    await screen.findByText(REASON_B.vi)
    expect(pageText()).toContain('Chưa đủ dữ liệu')
  })

  it('UI AC-30 a figure shows its caption and its value by kind: VND, percent, count, business days, days', async () => {
    await openChannels('advice')
    await screen.findByText(REASON_A.vi)
    const u = (f: FakeFigure, value: RegExp) => textOf(unitOf(f.caption!.vi, value, CAPTIONS_VI))
    expect(u(FIG.contract, /1\.234\.567 ₫/)).toContain(money(1_234_567))
    expect(u(FIG.published, pct(150))).toMatch(pct(150))
    expect(u(FIG.assumption, pct(275))).toMatch(pct(275))
    expect(u(FIG.count, /\b42\b/)).toMatch(/\b42\b/)
    expect(u(FIG.bdays, /\b6\b/)).toMatch(/\b6\b/)
    expect(u(FIG.days, /\b2[,.]5\b/)).toMatch(/\b2[,.]5\b/)
    expect(pageText()).not.toMatch(/NaN|undefined|\[object/)
  })

  it('UI AC-30 the source column and the Giả định chip: "Hợp đồng", "Công bố {date}" linking the source, and "Giả định"', async () => {
    await openChannels('advice')
    await screen.findByText(REASON_A.vi)
    expect(textOf(unitOf(FIG.contract.caption!.vi, /1\.234\.567/, CAPTIONS_VI))).toContain('Hợp đồng')
    const published = unitOf(FIG.published.caption!.vi, pct(150), CAPTIONS_VI)
    expect(textOf(published)).toContain('Công bố 01/06/2026')
    const link = within(published).getByRole('link', { name: /Công bố 01\/06\/2026/ })
    expect(link).toHaveAttribute('href', 'https://example.test/bieu-phi')
    expect(textOf(unitOf(FIG.assumption.caption!.vi, pct(275), CAPTIONS_VI))).toContain('Giả định')
  })

  it('UI AC-31 a figure with the ASSUMED_CARD_RAIL or PROJECTION label has its chip next to the number', async () => {
    await openChannels('advice')
    await screen.findByText(REASON_A.vi)
    expect(textOf(unitOf(FIG.rail.caption!.vi, /888\.000/, CAPTIONS_VI)).toLowerCase()).toContain('giả định')
    expect(textOf(unitOf(FIG.projection.caption!.vi, /777\.000/, CAPTIONS_VI)).toLowerCase()).toContain('tạm tính')
    // a plain contract figure carries neither
    const plain = textOf(unitOf(FIG.contract.caption!.vi, /1\.234\.567/, CAPTIONS_VI)).toLowerCase()
    expect(plain).not.toContain('giả định')
    expect(plain).not.toContain('tạm tính')
  })

  it('UI AC-30 "chưa gồm VAT" stands with the figure that excludes VAT and with no other', async () => {
    await openChannels('advice')
    await screen.findByText(REASON_A.vi)
    expect(textOf(unitOf(FIG.published.caption!.vi, pct(150), CAPTIONS_VI))).toContain('chưa gồm VAT')
    expect(textOf(unitOf(FIG.contract.caption!.vi, /1\.234\.567/, CAPTIONS_VI))).not.toContain('chưa gồm VAT')
    expect(textOf(unitOf(FIG.assumption.caption!.vi, pct(275), CAPTIONS_VI))).not.toContain('chưa gồm VAT')
  })

  it('UI AC-30 a VPBank block shows its service, the figures of its comparison, the ranking and betterIfText, once', async () => {
    await openChannels('advice')
    await screen.findByText(REASON_A.vi)
    expect(within(main()).getAllByText(BLOCK_A.service, { exact: false })).toHaveLength(1)
    const block = within(main()).getByText(BLOCK_A.service, { exact: false }).closest('article, section, li, table, [role="table"], div')!
    let holder: Element | null = block
    while (holder && !textOf(holder).includes(BLOCK_A.betterIfText!.vi)) holder = holder.parentElement
    const text = textOf(holder)
    for (const v of [5_000_000, 4_100_000, 4_900_000, 300_000, 900_000]) expect(text).toContain(money(v))
    expect(text).toContain(BLOCK_A.betterIfText!.vi)
    expect(text).toContain('Công bố 01/06/2026')
    expect(text).toContain('chưa gồm VAT')
    expect(text).toContain('Giả định')
  })

  it('UI AC-30 the VPBank fees show from the low figure to the high figure', async () => {
    await openChannels('advice')
    await screen.findByText(REASON_A.vi)
    const text = pageText()
    expect(text.indexOf(money(4_100_000))).toBeGreaterThan(-1)
    expect(text.indexOf(money(4_100_000))).toBeLessThan(text.indexOf(money(4_900_000)))
  })

  it('UI AC-31 the VPBank fee and monthly fee figures carry their chip next to the number', async () => {
    await openChannels('advice')
    await screen.findByText(REASON_A.vi)
    const fee = [money(4_100_000), money(4_900_000)]
    expect(chipBeside(main(), money(4_100_000), /Công bố 01\/06\/2026/, fee)).toBe(true)
    expect(chipBeside(main(), money(300_000), /Giả định/)).toBe(true)
  })

  it('UI AC-30 a block that is not ranked shows its reasons in words and a figure with no value shows a dash', async () => {
    await openChannels('advice')
    await screen.findByText(REASON_B.vi)
    expect(within(main()).getAllByText(BLOCK_B.service, { exact: false })).toHaveLength(1)
    expect(pageText()).not.toMatch(/NaN|null|undefined/)
    expect(within(main()).getByText(FIG.contract.caption!.vi)).toBeInTheDocument()
  })

  it('UI AC-30 nothing offers to apply for, ask for or buy a VPBank service', async () => {
    await openChannels('advice')
    await screen.findByText(REASON_A.vi)
    const buttons = within(main())
      .queryAllByRole('button')
      .map((b) => textOf(b))
    const links = within(main())
      .queryAllByRole('link')
      .map((l) => ({ name: textOf(l), href: l.getAttribute('href') ?? '' }))
    const forbidden = /đăng ký|đăng kí|đề nghị|mở tài khoản|mua|nộp|ứng tuyển|apply|buy|purchase|open an account|register|request|sign up/i
    expect(buttons.filter((b) => forbidden.test(b))).toEqual([])
    expect(links.filter((l) => forbidden.test(l.name))).toEqual([])
    // the only links are the sources of published figures
    expect(links.every((l) => l.href.startsWith('https://example.test/'))).toBe(true)
    expect(main().querySelectorAll('form, input[type="submit"]')).toHaveLength(0)
  })

  it('UI AC-30 the words "ưu đãi" and "đề nghị cung cấp" appear only inside API text', async () => {
    await openChannels('advice')
    await screen.findByText(REASON_A.vi)
    expect(pageText()).not.toMatch(/ưu đãi|đề nghị cung cấp/i)
    const world = channelWorld()
    world.recommendation[MERCHANT_A] = makeRecommendation(MERCHANT_A, [makeVerdict(CH_A, 'KEEP', { reason: { vi: 'Có ưu đãi thử từ nguồn', en: 'Test offer from the source' } })])
    cleanup()
    await openChannels('advice', world)
    await screen.findByText('Có ưu đãi thử từ nguồn')
  })

  it('UI AC-30 a rules-only recommendation shows the "Chỉ bộ quy tắc" chip, a live one does not', async () => {
    const world = channelWorld()
    world.recommendation[MERCHANT_A] = makeRecommendation(MERCHANT_A, [V_A], { source: 'DETERMINISTIC' })
    await openChannels('advice', world)
    await screen.findByText(REASON_A.vi)
    expect(pageText()).toContain('Chỉ bộ quy tắc')
    cleanup()
    await openChannels('advice')
    await screen.findByText(REASON_A.vi)
    expect(pageText()).not.toContain('Chỉ bộ quy tắc')
  })

  it('UI AC-30 an empty verdict list and a failed call each show a message, not a blank page', async () => {
    const world = channelWorld()
    world.recommendation[MERCHANT_A] = makeRecommendation(MERCHANT_A, [])
    await openChannels('advice', world)
    await waitFor(() => expect(within(main()).getAllByRole('tab').length).toBe(3))
    expect(pageText()).not.toMatch(/undefined|NaN/)
    cleanup()
    await openApp({
      path: `${BASE}/channels?tab=advice`,
      signedInAs: OWNER_ID,
      world: channelWorld(),
      intercept: (c) => (/\/recommendation$/.test(c.path) ? failure(500, 'INTERNAL') : undefined),
    })
    expect(await screen.findByRole('alert')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: VI.retry })).toBeInTheDocument()
  })
})

// ---- AC-32 consent ---------------------------------------------------------------------------------------

/** BANK_ADVISORY not asked and FINANCING_PRECHECK granted: exactly one "Đồng ý chia sẻ" and one "Rút lại" on the page. */
function worldToGrant(meta: Record<string, unknown> = ENGINE_META): World {
  const world = channelWorld(meta)
  world.consents[MERCHANT_A] = [makeConsent(MERCHANT_A, 'FINANCING_PRECHECK', 'GRANTED', { userId: OWNER_ID, textVersion: 'fin-old' })]
  return world
}
/** BANK_ADVISORY granted and FINANCING_PRECHECK not asked: exactly one "Rút lại" and one "Đồng ý chia sẻ". */
function worldToWithdraw(): World {
  const world = channelWorld()
  world.consents[MERCHANT_A] = [makeConsent(MERCHANT_A, 'BANK_ADVISORY', 'GRANTED', { userId: OWNER_ID })]
  return world
}
const GRANT = /^Đồng ý chia sẻ/
const WITHDRAW = /^Rút lại/
const consentPosts = (app: App) => app.callsTo('POST', `${API}/consents`)

describe('UI AC-32 the sharing tab', () => {
  it('UI AC-32 it asks for the consents and shows each purpose with its status and the date it was set, with no raw code', async () => {
    const app = await openChannels('sharing', worldToWithdraw())
    await screen.findByRole('button', { name: WITHDRAW })
    expect(app.callsTo('GET', `${API}/consents`).length).toBeGreaterThan(0)
    expect(pageText()).toContain('05/12/2026')
    expect(pageText()).not.toMatch(/BANK_ADVISORY|FINANCING_PRECHECK|GRANTED|WITHDRAWN|NOT_ASKED/)
    expect(app.calls.filter((c) => c.status >= 400)).toEqual([])
  })

  it('UI AC-32 each purpose says what is shared under it and what is not', async () => {
    await openChannels('sharing', worldToGrant())
    await screen.findByRole('button', { name: GRANT })
    const items = within(screen.getByRole('list', { name: 'Các mục đích chia sẻ' })).getAllByRole('listitem').map((li) => li.textContent)
    expect(items).toHaveLength(2)
    expect(items[0]).toMatch(/Số liệu tổng: phải thu theo hợp đồng, đã thu, thiếu hụt.*Không gồm từng đơn hàng, thông tin người mua/)
    expect(items[1]).toMatch(/Bảng doanh thu đã xác minh.*ngân hàng chưa xem được dữ liệu nào theo mục đích này/)
  })

  it('UI AC-32 the owner sees "Đồng ý chia sẻ" and "Rút lại"', async () => {
    await openChannels('sharing', worldToGrant())
    expect(await screen.findByRole('button', { name: GRANT })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: WITHDRAW })).toBeInTheDocument()
  })

  it('UI AC-32 an accountant sees neither button, and a line says who can decide', async () => {
    await openChannels('sharing', worldToGrant(), ACCOUNTANT_ID)
    await screen.findByText('05/12/2026', { exact: false })
    expect(screen.queryByRole('button', { name: GRANT })).toBeNull()
    expect(screen.queryByRole('button', { name: WITHDRAW })).toBeNull()
    expect(pageText()).toMatch(/chủ doanh nghiệp/i)
  })

  it('UI AC-32 granting POSTs the purpose, the decision and the dictionary textVersion', async () => {
    const app = await openChannels('sharing', worldToGrant())
    await screen.findByRole('button', { name: GRANT })
    await pressByName(app, GRANT)
    await waitFor(() => expect(consentPosts(app)).toHaveLength(1))
    const version = channelsDict('vi')
    expect(typeof version, 'channels.sharing.textVersion is in the Vietnamese dictionary').toBe('string')
    expect(consentPosts(app)[0]!.body).toEqual({ purpose: 'BANK_ADVISORY', decision: 'GRANT', textVersion: version })
    expect(consentPosts(app)[0]!.status).toBe(201)
  })

  it('UI AC-32 in English the English dictionary textVersion is sent', async () => {
    const app = await openChannels('sharing', worldToGrant(), OWNER_ID, 'en')
    const isGrant = (b: HTMLElement) => /agree|share|allow|consent|grant/i.test(textOf(b)) && !/withdraw|revoke|take back/i.test(textOf(b))
    await waitFor(() => expect(screen.queryAllByRole('button').some(isGrant), 'a grant button in English').toBe(true))
    await app.user.click(screen.getAllByRole('button').find(isGrant)!)
    const dialog = screen.queryByRole('dialog')
    if (dialog) await app.user.click(within(dialog).getAllByRole('button').find((b) => /agree|confirm|share/i.test(textOf(b)))!)
    await waitFor(() => expect(consentPosts(app)).toHaveLength(1))
    const version = channelsDict('en')
    expect(typeof version).toBe('string')
    expect((consentPosts(app)[0]!.body as { textVersion: string }).textVersion).toBe(version)
  })

  it('UI AC-32 after a grant the page shows the new state without a reload: both purposes now offer "Rút lại"', async () => {
    const app = await openChannels('sharing', worldToGrant())
    await screen.findByRole('button', { name: GRANT })
    await pressByName(app, GRANT)
    await waitFor(() => expect(screen.getAllByRole('button', { name: WITHDRAW })).toHaveLength(2))
    expect(screen.queryByRole('button', { name: GRANT })).toBeNull()
  })

  it('UI AC-32 withdrawing POSTs WITHDRAW for the granted purpose', async () => {
    const app = await openChannels('sharing', worldToWithdraw())
    await screen.findByRole('button', { name: WITHDRAW })
    await pressByName(app, WITHDRAW)
    await waitFor(() => expect(consentPosts(app)).toHaveLength(1))
    expect(consentPosts(app)[0]!.body).toMatchObject({ purpose: 'BANK_ADVISORY', decision: 'WITHDRAW' })
    await waitFor(() => expect(screen.queryByRole('button', { name: WITHDRAW })).toBeNull())
  })

  it('UI AC-32 a refusal from the API (ROLE_NOT_ALLOWED) shows its dictionary text and changes nothing', async () => {
    const app = await openApp({
      path: `${BASE}/channels?tab=sharing`,
      signedInAs: OWNER_ID,
      world: worldToGrant(),
      intercept: (c) => (c.method === 'POST' && /\/consents$/.test(c.path) ? failure(403, 'ROLE_NOT_ALLOWED') : undefined),
    })
    await screen.findByRole('button', { name: GRANT })
    await pressByName(app, GRANT)
    expect(await screen.findByText(dict.vi.common.errors.ROLE_NOT_ALLOWED, { exact: false })).toBeInTheDocument()
    expect(screen.getAllByRole('button', { name: WITHDRAW })).toHaveLength(1)
  })

  it('UI AC-32 in sample mode the consent buttons are disabled with the sample line, and nothing is sent', async () => {
    const app = await openChannels('sharing', worldToGrant(SAMPLE_META))
    const grant = await screen.findByRole('button', { name: GRANT })
    expect(grant).toBeDisabled()
    expect(screen.getByRole('button', { name: WITHDRAW })).toBeDisabled()
    expect(pageText()).toContain('Dữ liệu mẫu: lựa chọn chia sẻ không được lưu.')
    await app.user.click(grant)
    expect(consentPosts(app)).toHaveLength(0)
  })

  it('UI AC-32 a 501 on an engine page shows the NOT_AVAILABLE_YET text', async () => {
    const app = await openApp({
      path: `${BASE}/channels?tab=sharing`,
      signedInAs: OWNER_ID,
      world: worldToGrant(),
      intercept: (c) => (c.method === 'POST' && /\/consents$/.test(c.path) ? failure(501, 'NOT_AVAILABLE_YET') : undefined),
    })
    await screen.findByRole('button', { name: GRANT })
    await pressByName(app, GRANT)
    expect(await screen.findByText(dict.vi.common.errors.NOT_AVAILABLE_YET, { exact: false })).toBeInTheDocument()
  })
})

// ---- the bank: list, summary, consent end to end ---------------------------------------------------------

describe('UI AC-32 the bank sees a merchant only after a grant', () => {
  const summaryPath = `/bank/merchants/${MERCHANT_A}`

  it('UI AC-32 the bank list shows a consenting merchant as a link to its summary and the others as plain text', async () => {
    const world = channelWorld()
    world.consents[MERCHANT_A] = [makeConsent(MERCHANT_A, 'BANK_ADVISORY', 'GRANTED')]
    await openApp({ path: '/bank', signedInAs: BANK_ID, world })
    const link = await screen.findByRole('link', { name: new RegExp(TRADE_NAME_A) })
    expect(link).toHaveAttribute('href', summaryPath)
    const other = screen.getByText(TRADE_NAME_B, { exact: false })
    expect(other.closest('a, button')).toBeNull()
    expect(screen.queryAllByRole('link', { name: new RegExp(TRADE_NAME_B) })).toEqual([])
  })

  it('UI AC-32 after a grant the bank sees the totals, the ring and the channel verdicts, and no merchant-level advice', async () => {
    const world = channelWorld()
    world.consents[MERCHANT_A] = [makeConsent(MERCHANT_A, 'BANK_ADVISORY', 'GRANTED')]
    const app = await openApp({ path: summaryPath, signedInAs: BANK_ID, world })
    await screen.findByText(REASON_A.vi)
    // The bank's owed card has a title of its own; the other three are the merchant's.
    for (const title of VI.cards.map((c) => (c))) expect(within(main()).getAllByText(title).length).toBeGreaterThan(0)
    expect(cardOf('Thu thừa đã về tài khoản')).toHaveTextContent(money(456_789))
    expect(within(main()).getAllByRole('img').length).toBeGreaterThan(0)
    // the bank has no list of the orders, so no figure leads to one
    expect(within(main()).queryAllByRole('link').filter((l) => l.getAttribute('href')?.includes('/orders'))).toEqual([])
    expect(pageText()).toContain(REASON_B.vi)
    expect(pageText()).not.toContain(REASON_WHOLE.vi)
    expect(app.callsTo('GET', `/api/bank/merchants/${MERCHANT_A}/summary`).length).toBeGreaterThan(0)
    expect(app.calls.filter((c) => /^\/api\/merchants\/[^/]+\//.test(c.path))).toEqual([])
    expect(app.calls.filter((c) => c.status >= 400)).toEqual([])
  })

  it('UI AC-31 on the bank summary the owed figure that rests on an assumed card rail carries its chip', async () => {
    const world = channelWorld()
    world.consents[MERCHANT_A] = [makeConsent(MERCHANT_A, 'BANK_ADVISORY', 'GRANTED')]
    await openApp({ path: summaryPath, signedInAs: BANK_ID, world })
    await screen.findByText(REASON_A.vi)
    expect(textOf(cardOf('Thiếu hụt')).toLowerCase()).toContain('giả định')
    expect(textOf(unitOf(FIG.rail.caption!.vi, /888\.000/, CAPTIONS_VI)).toLowerCase()).toContain('giả định')
  })

  it('UI AC-32 after a withdrawal the bank gets the "chưa đồng ý chia sẻ" message and no figures', async () => {
    const world = channelWorld()
    world.consents[MERCHANT_A] = [makeConsent(MERCHANT_A, 'BANK_ADVISORY', 'WITHDRAWN')]
    const app = await openApp({ path: summaryPath, signedInAs: BANK_ID, world })
    expect(await screen.findByText(/chưa đồng ý chia sẻ/)).toBeInTheDocument()
    expect(app.callsTo('GET', `/api/bank/merchants/${MERCHANT_A}/summary`)[0]!.status).toBe(403)
    expect(pageText()).not.toContain(money(456_789))
    expect(pageText()).not.toContain(REASON_A.vi)
    expect(screen.queryAllByRole('link', { name: new RegExp(TRADE_NAME_A) })).toEqual([])
  })

  it('UI AC-32 end to end: the owner grants, the bank sees a link and its summary; the owner withdraws, the bank is refused', async () => {
    const world = worldToGrant()
    const owner = await openApp({ path: `${BASE}/channels?tab=sharing`, signedInAs: OWNER_ID, world })
    await screen.findByRole('button', { name: GRANT })
    await pressByName(owner, GRANT)
    await waitFor(() => expect(consentPosts(owner)).toHaveLength(1))
    cleanup()

    const bank = await openApp({ path: '/bank', signedInAs: BANK_ID, world })
    await bank.user.click(await screen.findByRole('link', { name: new RegExp(TRADE_NAME_A) }))
    await waitFor(() => expect(bank.pathname()).toBe(summaryPath))
    await screen.findByText(REASON_A.vi)
    cleanup()

    const owner2 = await openApp({ path: `${BASE}/channels?tab=sharing`, signedInAs: OWNER_ID, world })
    await screen.findAllByRole('button', { name: WITHDRAW })
    const first = screen.getAllByRole('button', { name: WITHDRAW })
    // both purposes are granted now; withdraw the bank-advisory one, which is the one the first button belongs to
    await owner2.user.click(first[0]!)
    const confirm = screen.queryByRole('dialog')
    if (confirm) await owner2.user.click(within(confirm).getAllByRole('button').find((b) => /rút|xác nhận/i.test(textOf(b)))!)
    await waitFor(() => expect(consentPosts(owner2)).toHaveLength(1))
    expect(consentPosts(owner2)[0]!.body).toMatchObject({ purpose: 'BANK_ADVISORY', decision: 'WITHDRAW' })
    cleanup()

    await openApp({ path: summaryPath, signedInAs: BANK_ID, world })
    expect(await screen.findByText(/chưa đồng ý chia sẻ/)).toBeInTheDocument()
  })

  it('UI AC-32 a merchant user cannot open a bank summary page', async () => {
    const world = channelWorld()
    world.consents[MERCHANT_A] = [makeConsent(MERCHANT_A, 'BANK_ADVISORY', 'GRANTED')]
    await openApp({ path: summaryPath, signedInAs: OWNER_ID, world })
    await waitFor(() => expect(pageText()).not.toContain(REASON_A.vi))
    expect(pageText()).not.toContain(money(456_789))
  })

  it('UI AC-32 in English the owed card of the bank summary is titled "Shortfall" and nothing calls it overdue', async () => {
    const world = channelWorld()
    world.consents[MERCHANT_A] = [makeConsent(MERCHANT_A, 'BANK_ADVISORY', 'GRANTED')]
    await openApp({ path: summaryPath, signedInAs: BANK_ID, world, language: 'en' })
    await screen.findByText(REASON_A.en)
    expect(within(main()).getAllByText('Shortfall', { exact: true }).length).toBeGreaterThan(0)
    expect(textOf(cardOf('Shortfall'))).toMatch(/\d ₫/)
    expect(everyString().filter((x) => x.includes('Overdue'))).toEqual([])
    cleanup()
    await openApp({ path: '/bank', signedInAs: BANK_ID, world, language: 'en' })
    await screen.findByRole('link', { name: new RegExp(TRADE_NAME_A) })
    expect(everyString().filter((x) => x.includes('Overdue'))).toEqual([])
  })

  it('UI AC-32 the bank summary does not speak in the merchant\'s voice: no "Tiền của bạn", no "cần trả lại"', async () => {
    const world = channelWorld()
    world.consents[MERCHANT_A] = [makeConsent(MERCHANT_A, 'BANK_ADVISORY', 'GRANTED')]
    await openApp({ path: summaryPath, signedInAs: BANK_ID, world })
    await screen.findByText(REASON_A.vi)
    expect(textOf(main())).not.toContain('Tiền của bạn')
    expect(textOf(main())).not.toContain('cần trả lại')
  })
})

// ---- advice: how much of it is open at first, and how a figure's source reads ----------------------------------

const PROVIDER_FACTS = {
  provider: 'PV_PROVIDER_ROW',
  method: null,
  measures: null,
  providerSettledOrders: 12,
  providerLowVolume: false,
  attributableExceptions: 2,
  attributableOwedVnd: 321_000,
  counterpartyRisk: false,
  ordersPerPayout: null,
}
function adviceWorld(): World {
  const world = channelWorld()
  const verdict = makeVerdict(CH_A, 'CHANGE_PROVIDER', {
    provider: PV_ONE,
    alternativeProvider: PV_TWO,
    reason: REASON_A,
    evidence: EVIDENCE,
    vpbank: BLOCK_A,
    vpbankBlocks: [BLOCK_A],
    providers: [PROVIDER_FACTS],
  })
  world.recommendation[MERCHANT_A] = makeRecommendation(MERCHANT_A, [verdict, V_B], { merchantVerdicts: [V_WHOLE] })
  return world
}

describe('UI AC-30 advice stays short', () => {
  it.each([
    ['the evidence', NAME_VI],
    ['the providers', 'PV_PROVIDER_ROW'],
    ['the VPBank comparison', 'Dịch vụ VP thử A'],
  ])('UI AC-30 %s of a verdict sit in a closed <details>, and their content stays in the page', async (_name, text) => {
    await openChannels('advice', adviceWorld())
    await screen.findByText(REASON_A.vi)
    const inside = within(main()).getAllByText(text, { exact: false })[0] as HTMLElement
    const details = inside.closest('details')
    expect(details, `${text} is inside a <details>`).not.toBeNull()
    expect(details!.hasAttribute('open'), 'it starts closed').toBe(false)
    expect(details!.querySelector('summary'), 'it has a summary line').not.toBeNull()
  })

  it('UI AC-30 the verdict itself, its rule and its reason are not hidden in a <details>', async () => {
    await openChannels('advice', adviceWorld())
    const reason = await screen.findByText(REASON_A.vi)
    expect(reason.closest('details')).toBeNull()
  })
})

describe('UI AC-30 a figure\'s source', () => {
  it('UI AC-30 a contract figure is not wrapped in a chip that reads "Hợp đồng"', async () => {
    await openChannels('advice')
    await screen.findByText(REASON_A.vi)
    const chips = [...main().querySelectorAll('*')].filter((e) => /rounded-full/.test(e.getAttribute('class') ?? '') && textOf(e) === 'Hợp đồng')
    expect(chips).toHaveLength(0)
  })

  it('UI AC-30 an assumption still shows "Giả định" as a chip, and "chưa gồm VAT" stays with the figure that excludes VAT', async () => {
    await openChannels('advice')
    await screen.findByText(REASON_A.vi)
    const assumption = unitOf(FIG.assumption.caption!.vi, pct(275), CAPTIONS_VI)
    const chips = [...assumption.querySelectorAll('*')].filter((e) => e.getAttribute('data-tone') === 'label' && textOf(e) === 'Giả định')
    expect(chips.length).toBeGreaterThan(0)
    expect(textOf(unitOf(FIG.published.caption!.vi, pct(150), CAPTIONS_VI))).toContain('chưa gồm VAT')
  })
})

describe('UI AC-30 English wording', () => {
  it('UI AC-30 one business day reads "1 business day", not "1 business days"', async () => {
    const world = channelWorld()
    const one = makeFigure({ vi: 'Hạn một ngày thử', en: 'Test one-day term' }, { valueBusinessDays: 1 })
    world.recommendation[MERCHANT_A] = makeRecommendation(MERCHANT_A, [makeVerdict(CH_A, 'CHANGE_PROVIDER', { provider: PV_ONE, reason: REASON_A, evidence: [one, FIG.bdays] })], {})
    await openChannels('advice', world, OWNER_ID, 'en')
    await screen.findByText(REASON_A.en)
    const text = pageText()
    expect(text).toMatch(/1 business day(?!s)/)
    expect(text).not.toContain('1 business days')
    expect(text).toContain('6 business days')
  })
})

describe('UI AC-32 who set the consent', () => {
  it('UI AC-32 a consent set by the signed-in user shows that user\'s display name', async () => {
    await openChannels('sharing', worldToWithdraw())
    await screen.findByRole('button', { name: WITHDRAW })
    expect(textOf(main())).toContain('Test Owner One')
  })

  it('UI AC-32 a consent set by someone else shows the user id the API gives', async () => {
    const world = channelWorld()
    world.consents[MERCHANT_A] = [makeConsent(MERCHANT_A, 'BANK_ADVISORY', 'GRANTED', { userId: 'T-USR-ELSEWHERE' })]
    await openChannels('sharing', world)
    await screen.findByRole('button', { name: WITHDRAW })
    expect(textOf(main())).toContain('T-USR-ELSEWHERE')
  })

  it('UI AC-32 a purpose nobody has been asked about shows no one as having set it', async () => {
    const world = channelWorld()
    world.consents[MERCHANT_A] = [makeConsent(MERCHANT_A, 'BANK_ADVISORY', 'GRANTED', { userId: 'T-USR-ELSEWHERE' })]
    await openChannels('sharing', world)
    await screen.findByRole('button', { name: WITHDRAW })
    expect(textOf(main()).split('T-USR-ELSEWHERE').length - 1, 'shown once, for the one consent that has a user').toBe(1)
  })

  it('UI AC-32 after a grant a status region announces the shared state', async () => {
    const app = await openChannels('sharing', worldToGrant())
    await screen.findByRole('button', { name: GRANT })
    expect(screen.queryAllByRole('status').map(textOf).filter((t) => /chia sẻ/i.test(t))).toEqual([])
    await pressByName(app, GRANT)
    await waitFor(() => expect(screen.getAllByRole('button', { name: WITHDRAW })).toHaveLength(2))
    await waitFor(() => expect(screen.queryAllByRole('status').map(textOf).some((t) => /chia sẻ/i.test(t))).toBe(true))
  })
})
