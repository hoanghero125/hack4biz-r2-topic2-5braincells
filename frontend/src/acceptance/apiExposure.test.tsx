// API AC-2 / AC-3: the exposure column of the Orders table. A figure on an assumed card rail carries its label
// in its own cell; a blank figure carries its reason; the title is neutral; a negative figure says it is held
// for a customer.
import { screen, waitFor, within } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import {
  MERCHANT_A,
  OWNER,
  dict,
  headers,
  interpolate,
  makeOrder,
  makeWorld,
  openApp,
  ordersTable,
  rowOf,
  switchTo,
} from './test/contractApi'

const ORDERS = `/merchants/${MERCHANT_A}/orders`
const LANGS = ['vi', 'en'] as const

const railOrder = makeOrder(201, { labels: ['ASSUMED_CARD_RAIL'], exposureVnd: 7_654_321 })
const projectionOrder = makeOrder(202, { labels: ['PROJECTION'], exposureVnd: 8_765_432 })
const negativeOrder = makeOrder(203, { labels: [], exposureVnd: -1_222_000 })
const positiveOrder = makeOrder(204, { labels: [], exposureVnd: 2_345_678 })
const blankOrder = makeOrder(205, { labels: [], exposureVnd: null, isException: null, blankReason: null })
const labelledBlankOrder = makeOrder(206, { labels: ['ASSUMED_CARD_RAIL'], exposureVnd: null, isException: null })

async function open(lang: 'vi' | 'en') {
  const world = makeWorld()
  world.orders[MERCHANT_A] = [railOrder, projectionOrder, negativeOrder, positiveOrder, blankOrder, labelledBlankOrder]
  const app = await openApp({ path: ORDERS, signedInAs: OWNER, world, language: lang })
  const table = await ordersTable()
  return { app, table }
}

/** The exposure cell of an order, found by the column the dictionary titles as the exposure column. */
function exposureCell(table: HTMLElement, orderId: string, lang: 'vi' | 'en'): HTMLElement {
  const title = dict[lang].orders.table.columns.exposure
  const index = headers(table).findIndex((h) => (h.textContent ?? '').includes(title))
  expect(index, `a column titled ${title}`).toBeGreaterThanOrEqual(0)
  return within(rowOf(table, orderId)).getAllByRole('cell')[index]!
}
const dots = (n: number) => String(Math.abs(n)).replace(/\B(?=(\d{3})+(?!\d))/g, '.')

describe('API AC-2 the exposure cell carries the label of the figure', () => {
  for (const lang of LANGS) {
    it(`API AC-2 an amount on the assumed card rail shows that label in the exposure cell itself (${lang})`, async () => {
      const { table } = await open(lang)
      const cell = exposureCell(table, railOrder.orderId, lang)
      expect(cell.textContent).toContain(dots(7_654_321))
      expect(cell.textContent).toContain(dict[lang].orders.labels.ASSUMED_CARD_RAIL.label)
    })

    it(`API AC-2 a projection shows its label in the exposure cell itself (${lang})`, async () => {
      const { table } = await open(lang)
      const cell = exposureCell(table, projectionOrder.orderId, lang)
      expect(cell.textContent).toContain(dots(8_765_432))
      expect(cell.textContent).toContain(dict[lang].orders.labels.PROJECTION.label)
    })

    it(`API AC-2 an order without a label shows no label in the exposure cell (${lang})`, async () => {
      const { table } = await open(lang)
      const text = exposureCell(table, positiveOrder.orderId, lang).textContent ?? ''
      expect(text).toContain(dots(2_345_678))
      for (const entry of Object.values(dict[lang].orders.labels)) expect(text).not.toContain(entry.label)
    })
  }
})

describe('API AC-3 a blank exposure shows the dash with the not-assessed reason', () => {
  for (const lang of LANGS) {
    it(`API AC-3 the dash carries the same reason text as the not-assessed badge (${lang})`, async () => {
      const { table } = await open(lang)
      const d = dict[lang]
      for (const order of [blankOrder, labelledBlankOrder]) {
        const cell = exposureCell(table, order.orderId, lang)
        expect(cell.textContent).toContain(d.common.emptyValue)
        expect(cell.textContent).toContain(interpolate(d.orders.table.emptyValueReason, { reason: d.orders.status.notAssessed }))
        expect(cell.querySelector(`[title="${d.orders.status.notAssessedHint}"]`), 'the explanation is available').not.toBeNull()
        expect(cell.textContent).not.toMatch(/\bnull\b|undefined|NaN/)
      }
    })
  }
})

describe('API AC-3 the exposure column title and a figure held for a customer', () => {
  const old = { vi: 'Số tiền có rủi ro (VND)', en: 'Amount at risk (VND)' }
  for (const lang of LANGS) {
    it(`API AC-3 the title is not the old "at risk" wording and comes from the dictionary (${lang})`, async () => {
      const { table } = await open(lang)
      const title = dict[lang].orders.table.columns.exposure
      expect(title).not.toBe(old[lang])
      expect(title).not.toMatch(/rủi ro|at risk/i)
      expect(headers(table).some((h) => (h.textContent ?? '').includes(title))).toBe(true)
      expect(document.body.textContent).not.toContain(old[lang])
    })

    it(`API AC-3 a negative amount shows its figure and the held-for-a-customer text (${lang})`, async () => {
      const { table } = await open(lang)
      const held = dict[lang].orders.table.heldForCustomer
      expect(held.trim(), 'a dictionary text').not.toBe('')
      const text = exposureCell(table, negativeOrder.orderId, lang).textContent ?? ''
      expect(text).toContain(dots(-1_222_000))
      expect(text).toContain(held)
    })

    it(`API AC-3 a positive amount, a blank one and a labelled one do not show that text (${lang})`, async () => {
      const { table } = await open(lang)
      const held = dict[lang].orders.table.heldForCustomer
      for (const order of [positiveOrder, railOrder, projectionOrder, blankOrder]) {
        expect(exposureCell(table, order.orderId, lang).textContent, order.orderId).not.toContain(held)
      }
    })
  }

  it('API AC-3 the held-for-a-customer text reads differently in the two languages and follows the switch', async () => {
    const { app, table } = await open('vi')
    expect(dict.vi.orders.table.heldForCustomer).not.toBe(dict.en.orders.table.heldForCustomer)
    expect(exposureCell(table, negativeOrder.orderId, 'vi').textContent).toContain(dict.vi.orders.table.heldForCustomer)
    await switchTo(app, 'en')
    await waitFor(() =>
      expect(exposureCell(screen.getByRole('table'), negativeOrder.orderId, 'en').textContent).toContain(
        dict.en.orders.table.heldForCustomer,
      ),
    )
  })
})
