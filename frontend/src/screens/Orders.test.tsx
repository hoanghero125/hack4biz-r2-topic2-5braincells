// The Orders table as a reader scans it: status first, exposure by size, one cell for how it was sold and paid,
// no column that repeats a label or a reason (invented data only).
import { within } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { MERCHANT_A, OWNER, dict, headers, makeOrder, makeWorld, openApp, ordersTable, rowOf } from '../acceptance/test/contractApi'

const ORDERS = `/merchants/${MERCHANT_A}/orders`
const t = dict.vi

const matched = makeOrder(301, { differenceType: 'NONE', exposureVnd: 0, isException: false, channel: 'CH_ONE', provider: 'PV_ONE' })
const zeroException = makeOrder(302, { differenceType: 'LOSS', exposureVnd: 0, isException: true })
const loss = makeOrder(303, { differenceType: 'LOSS', exposureVnd: 88_000, isException: true })
const blank = makeOrder(304, { differenceType: null, exposureVnd: null, contractualNetVnd: null, expectedPayoutDate: null, blankReason: 'NO_CAPTURE', isException: null })
const labelledBlank = makeOrder(305, { differenceType: 'NONE', exposureVnd: 0, contractualNetVnd: null, expectedPayoutDate: null, blankReason: 'NO_CAPTURE', labels: ['ASSUMED_CARD_RAIL'], isException: false })
const labelled = makeOrder(306, { differenceType: 'LOSS', exposureVnd: 12_000, labels: ['REPORTING_CONVENTION'], isException: true })

async function open(lang: 'vi' | 'en' = 'vi') {
  const world = makeWorld()
  world.orders[MERCHANT_A] = [matched, zeroException, loss, blank, labelledBlank, labelled]
  const app = await openApp({ path: ORDERS, signedInAs: OWNER, world, language: lang })
  const table = await ordersTable()
  return { app, table }
}
const cells = (table: HTMLElement, order: { orderId: string }) => within(rowOf(table, order.orderId)).getAllByRole('cell')
/** The cell of an order under the column the dictionary names. */
function cell(table: HTMLElement, order: { orderId: string }, column: string): HTMLElement {
  const index = headers(table).findIndex((h) => (h.textContent ?? '').includes(column))
  expect(index, `a column named ${column}`).toBeGreaterThanOrEqual(0)
  return cells(table, order)[index]!
}
const c = t.orders.table.columns

describe('Orders table', () => {
  it('opens sorted by exposure, largest first', async () => {
    const { app } = await open()
    const first = app.callsTo('GET', `/api/merchants/${MERCHANT_A}/orders`)[0]!
    expect(first.params.get('sortBy')).toBe('exposureVnd')
    expect(first.params.get('sortOrder')).toBe('DESC')
  })

  it('puts the status right after the order id', async () => {
    const { table } = await open()
    const names = headers(table).map((h) => h.textContent ?? '')
    expect(names[1]).toContain(t.orders.table.columns.status)
  })

  it('has no Labels column and no blank-reason column', async () => {
    const { table } = await open()
    const names = headers(table).map((h) => h.textContent ?? '')
    expect(names.some((n) => n.includes(t.orders.table.columns.labels))).toBe(false)
    expect(names.some((n) => n.includes(t.orders.table.columns.blankReason))).toBe(false)
  })

  it('shows channel on top and provider beneath in one cell', async () => {
    const { table } = await open()
    const names = headers(table).map((h) => h.textContent ?? '')
    const index = names.findIndex((n) => n.includes(c.channelProvider))
    expect(index).toBeGreaterThan(0)
    const text = cells(table, matched)[index]!.textContent ?? ''
    expect(text).toContain('CH_ONE')
    expect(text).toContain('PV_ONE')
    expect(text.indexOf('CH_ONE')).toBeLessThan(text.indexOf('PV_ONE'))
  })

  it('leaves the exposure of a matched row blank and keeps a real zero on an exception row', async () => {
    const { table } = await open()
    expect((cell(table, matched, c.exposure).textContent ?? '').trim()).toBe('')
    expect(cell(table, zeroException, c.exposure).textContent).toContain('0')
    expect(cell(table, loss, c.exposure).textContent).toContain('88.000')
  })

  it('shows the blank reason under the dash where the amount is blank', async () => {
    const { table } = await open()
    const net = cell(table, blank, c.contractualNet)
    expect(net.textContent).toContain(t.common.emptyValue)
    expect(within(net).getByText(t.orders.blankReasons.NO_CAPTURE.label)).toBeVisible()
  })

  it('shows a label on the figure it qualifies, and in the status cell when no amount shows', async () => {
    const { table } = await open()
    const label = t.orders.labels
    expect(cell(table, labelled, c.exposure).textContent).toContain(label.REPORTING_CONVENTION.label)
    expect(cell(table, labelledBlank, c.status).textContent).toContain(label.ASSUMED_CARD_RAIL.label)
  })
})
