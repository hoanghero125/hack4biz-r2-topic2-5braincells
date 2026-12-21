// UI AC-4: the status of an order on the Orders screen. One chip, from the kind of difference; a matched order reads
// quietly; an order not assessed yet says so. No "past window" chip and no "exception" chip in a row.
import { within } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { MERCHANT_A, OWNER, dict, headers, makeOrder, makeWorld, openApp, ordersTable, rowOf, type Detail } from './test/contractApi'
import { textOf } from './test/ui'

const ORDERS = `/merchants/${MERCHANT_A}/orders`
const N = { matched: 31, loss: 32, delay: 33, books: 34, excess: 35, booksException: 36, unassessed: 37 } as const

const orders = (): Detail[] => [
  makeOrder(N.matched, { differenceType: 'NONE', isException: false, insideWindow: false, exposureVnd: 0 }),
  makeOrder(N.loss, { differenceType: 'LOSS', isException: true, insideWindow: false, exposureVnd: 400_000 }),
  makeOrder(N.delay, { differenceType: 'DELAY', isException: false, insideWindow: true, exposureVnd: 0, graceEnds: '2026-12-11' }),
  makeOrder(N.books, { differenceType: 'BOOKKEEPING', isException: false, insideWindow: false, exposureVnd: 0 }),
  makeOrder(N.excess, { differenceType: 'EXCESS', isException: true, insideWindow: false, exposureVnd: -922_807 }),
  // a books-only difference of 0 ₫ that is an exception and past its window: the case the old chips got wrong
  makeOrder(N.booksException, { differenceType: 'BOOKKEEPING', isException: true, insideWindow: false, exposureVnd: 0 }),
  makeOrder(N.unassessed, { differenceType: null, isException: null, insideWindow: null, exposureVnd: null }),
]

async function open(language: 'vi' | 'en' = 'vi') {
  const world = makeWorld()
  world.orders[MERCHANT_A] = orders()
  await openApp({ path: ORDERS, signedInAs: OWNER, world, language })
  return ordersTable()
}
const id = (n: number) => makeOrder(n).orderId
const statusOf = async (n: number, language: 'vi' | 'en' = 'vi') => rowOf(await open(language), id(n))

describe('UI AC-4 status of an order', () => {
  it.each([
    ['LOSS', 'Thiếu hụt', N.loss],
    ['EXCESS', 'Thu thừa', N.excess],
    ['BOOKKEEPING', 'Sai lệch sổ sách', N.books],
    ['BOOKKEEPING of 0 ₫, an exception past its window', 'Sai lệch sổ sách', N.booksException],
  ])('UI AC-4 %s shows one chip, "%s"', async (_name, chip, n) => {
    const row = await statusOf(n)
    expect(within(row).getAllByText(chip, { exact: true })).toHaveLength(1)
  })

  it('UI AC-4 a delay shows "Chưa đến hạn (hạn …)" with the last day of grace as dd/MM', async () => {
    const text = textOf(await statusOf(N.delay))
    expect(text).toMatch(/Chưa đến hạn \(hạn 11\/12\)/)
  })

  // Changed: every state is a chip, the matched one included (the green of "matched or received").
  it('UI AC-4 a matched order shows "Đã khớp" as a green chip', async () => {
    const row = await statusOf(N.matched)
    const chip = within(row).getByText('Đã khớp')
    expect(chip.className).toMatch(/rounded-full/)
    expect(chip.getAttribute('data-tone')).toBe('ok')
  })

  it('UI AC-4 an order not assessed yet shows "Chưa đánh giá" as a neutral chip', async () => {
    const row = await statusOf(N.unassessed)
    const chip = within(row).getByText('Chưa đánh giá')
    expect(chip.className).toMatch(/rounded-full/)
    expect(chip.className).not.toMatch(/owed|amber|yellow|orange/)
  })

  it.each([
    ['matched', N.matched],
    ['LOSS', N.loss],
    ['DELAY', N.delay],
    ['BOOKKEEPING', N.books],
    ['EXCESS', N.excess],
    ['BOOKKEEPING exception', N.booksException],
    ['not assessed', N.unassessed],
  ])('UI AC-4 the row of a %s order has no "Quá hạn thanh toán", no "Chưa đến hạn thanh toán" and no "Ngoại lệ" chip', async (_name, n) => {
    const text = textOf(await statusOf(n))
    expect(text).not.toContain(dict.vi.orders.status.pastWindow)
    expect(text).not.toContain(dict.vi.orders.status.insideWindow)
    expect(text).not.toContain(dict.vi.orders.status.exception)
  })

  it('UI AC-4 in English the rows carry no "Past due" and no "Exception" chip either, and a matched order reads as matched', async () => {
    const table = await open('en')
    for (const n of Object.values(N)) {
      const text = textOf(rowOf(table, id(n)))
      expect(text, id(n)).not.toContain(dict.en.orders.status.pastWindow)
      expect(text, id(n)).not.toContain(dict.en.orders.status.exception)
    }
    expect(textOf(rowOf(table, id(N.matched))).toLowerCase()).toContain('matched')
  })

  it('UI AC-4 the money column headers carry no "(VND)": the cells already show the sign', async () => {
    const table = await open()
    for (const h of headers(table)) expect(textOf(h)).not.toMatch(/\(VND\)/)
  })
})
