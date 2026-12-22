// The Orders table as a reader scans it: status first, exposure by size, one cell for how it was sold and paid,
// no column that repeats a label or a reason (invented data only).
import { screen, within } from '@testing-library/react'
import { describe, expect, it, vi } from 'vitest'
import { MERCHANT_A, OWNER, dict, headers, makeOrder, makeWorld, openApp, ordersTable, rowOf } from '../acceptance/test/contractApi'

const ORDERS = `/merchants/${MERCHANT_A}/orders`
const t = dict.vi

const matched = makeOrder(301, { differenceType: 'NONE', exposureVnd: 0, isException: false, channel: 'CH_ONE', provider: 'PV_ONE' })
const zeroException = makeOrder(302, { differenceType: 'LOSS', exposureVnd: 0, isException: true })
const loss = makeOrder(303, { differenceType: 'LOSS', exposureVnd: 88_000, isException: true })
const blank = makeOrder(304, { differenceType: null, exposureVnd: null, contractualNetVnd: null, expectedPayoutDate: null, blankReason: 'NO_CAPTURE', isException: null })
const labelledBlank = makeOrder(305, { differenceType: 'NONE', exposureVnd: 0, contractualNetVnd: null, expectedPayoutDate: null, blankReason: 'NO_CAPTURE', labels: ['ASSUMED_CARD_RAIL'], isException: false })
const labelledNothing = makeOrder(307, { differenceType: null, exposureVnd: null, contractualNetVnd: null, expectedPayoutDate: null, blankReason: 'NO_CAPTURE', labels: ['REPORTING_CONVENTION'], isException: null })
const labelled = makeOrder(306, { differenceType: 'LOSS', exposureVnd: 12_000, labels: ['REPORTING_CONVENTION'], isException: true })

async function open(lang: 'vi' | 'en' = 'vi') {
  const world = makeWorld()
  world.orders[MERCHANT_A] = [matched, zeroException, loss, blank, labelledBlank, labelled, labelledNothing]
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

  it('has seven columns, with no Labels column and no blank-reason column', async () => {
    const { table } = await open()
    const names = headers(table).map((h) => (h.textContent ?? '').trim())
    expect(names).toEqual([c.orderId, c.status, c.exposure, c.contractualNet, c.expectedPayoutDate, c.orderTime, c.channelProvider])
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

  // Added (demo wording): a channel or provider the dictionary names is shown by its name, never its code.
  for (const [lang, want] of [['vi', 'Website · Chuyển khoản'], ['en', 'Website · Bank transfer']] as const) {
    it(`${lang}: names a known channel and provider instead of printing their codes`, async () => {
      const world = makeWorld()
      const named = makeOrder(308, { channel: 'WEB', provider: 'BANK_TRANSFER' })
      world.orders[MERCHANT_A] = [named]
      await openApp({ path: ORDERS, signedInAs: OWNER, world, language: lang })
      const table = await ordersTable()
      const text = (cell(table, named, dict[lang].orders.table.columns.channelProvider).textContent ?? '').replace(/\s+/g, ' ').trim()
      expect(text).toBe(want)
    })
  }

  it('leaves the exposure of a matched row blank and keeps a real zero on an exception row', async () => {
    const { table } = await open()
    expect((cell(table, matched, c.exposure).textContent ?? '').trim()).toBe('')
    expect(cell(table, zeroException, c.exposure).textContent).toContain('0')
    expect(cell(table, loss, c.exposure).textContent).toContain('88.000')
  })

  it('shows the amount due the case has, and says in the date\'s place why there is no date', async () => {
    const world = makeWorld()
    const due = makeOrder(309, { contractualNetVnd: null, amountDueVnd: 263_000, expectedPayoutDate: null, blankReason: 'TRANSFER_UNCONFIRMED' })
    world.orders[MERCHANT_A] = [due, blank]
    await openApp({ path: ORDERS, signedInAs: OWNER, world })
    const table = await ordersTable()
    expect(cell(table, due, c.contractualNet).textContent).toContain('263.000')
    expect(cell(table, due, c.expectedPayoutDate).textContent).toBe(t.orders.blankReasons.TRANSFER_UNCONFIRMED.label)
    // With no amount due on the case either, the amount stays blank.
    expect(cell(table, blank, c.contractualNet).textContent).toContain(t.common.emptyValue)
    expect(cell(table, blank, c.expectedPayoutDate).textContent).toBe(t.orders.blankReasons.NO_CAPTURE.label)
  })

  // Changed: a label tag always sits in the amount column, before the amount or, with no amount shown, before the
  // blank; the status cell holds the status chip only. The label is still shown in the row in every case.
  it('shows a label on the figure it qualifies, and in the amount column when no amount shows', async () => {
    const { table } = await open()
    const label = t.orders.labels
    expect(cell(table, labelled, c.exposure).textContent).toContain(label.REPORTING_CONVENTION.label)
    expect(cell(table, labelledBlank, c.exposure).textContent).toContain(label.ASSUMED_CARD_RAIL.label)
    expect(cell(table, labelledBlank, c.status).textContent).not.toContain(label.ASSUMED_CARD_RAIL.label)
  })

  it('keeps a label in the amount column when both the net amount and the exposure are blank', async () => {
    const { table } = await open()
    expect(cell(table, labelledNothing, c.exposure).textContent).toContain(t.orders.labels.REPORTING_CONVENTION.label)
    expect(cell(table, labelledNothing, c.status).textContent).not.toContain(t.orders.labels.REPORTING_CONVENTION.label)
  })

  it('says in words what the exposure order is, and the header marks the same direction', async () => {
    const { app, table } = await open()
    const head = headers(table).find((h) => (h.textContent ?? '').includes(c.exposure))!
    expect(head.getAttribute('aria-sort')).toBe('descending')
    expect(screen.getByText(t.orders.sort.exposureDescending)).toBeVisible()
    await app.user.click(within(head).getByRole('button'))
    const again = headers(await ordersTable()).find((h) => (h.textContent ?? '').includes(c.exposure))!
    expect(again.getAttribute('aria-sort')).toBe('ascending')
    expect(await screen.findByText(t.orders.sort.exposureAscending)).toBeVisible()
    expect(screen.queryByText(t.orders.sort.exposureDescending)).toBeNull()
  })

  it('sorts by status from the header, most urgent first, and says the order in words', async () => {
    const { app, table } = await open()
    const head = headers(table).find((h) => (h.textContent ?? '').includes(c.status))!
    expect(head.getAttribute('aria-sort')).toBeNull()
    await app.user.click(within(head).getByRole('button'))
    await vi.waitFor(() => {
      const last = app.callsTo('GET', `/api/merchants/${MERCHANT_A}/orders`).at(-1)!
      expect(last.params.get('sortBy')).toBe('differenceType')
      expect(last.params.get('sortOrder')).toBe('ASC')
    })
    const sorted = headers(await ordersTable()).find((h) => (h.textContent ?? '').includes(c.status))!
    expect(sorted.getAttribute('aria-sort')).toBe('ascending')
    expect(await screen.findByText(t.orders.sort.statusAscending)).toBeVisible()
    await app.user.click(within(sorted).getByRole('button'))
    expect(await screen.findByText(t.orders.sort.statusDescending)).toBeVisible()
  })
})

describe('Orders filters from an address', () => {
  it('opens with the channel and status a link gives, and asks the API for them', async () => {
    const world = makeWorld()
    world.orders[MERCHANT_A] = [matched, loss, zeroException]
    const app = await openApp({ path: `${ORDERS}?channel=CH_ONE&status=LOSS`, signedInAs: OWNER, world })
    await vi.waitFor(() => expect(app.callsTo('GET', `/api/merchants/${MERCHANT_A}/orders`).length).toBeGreaterThan(0))
    const first = app.callsTo('GET', `/api/merchants/${MERCHANT_A}/orders`)[0]!
    expect(first.params.get('channel')).toBe('CH_ONE')
    expect(first.params.get('differenceType')).toBe('LOSS')
    expect((screen.getByRole('combobox', { name: t.orders.filters.channel }) as HTMLSelectElement).value).toBe('CH_ONE')
    expect((screen.getByRole('combobox', { name: t.orders.filters.status }) as HTMLSelectElement).value).toBe('LOSS')
  })

  it('filters by status from the status list, and clears it with the other filters', async () => {
    const world = makeWorld()
    world.orders[MERCHANT_A] = [matched, loss]
    const app = await openApp({ path: ORDERS, signedInAs: OWNER, world })
    await ordersTable()
    const select = screen.getByRole('combobox', { name: t.orders.filters.status })
    const names = within(select).getAllByRole('option').map((o) => o.textContent)
    expect(names).toEqual([t.orders.filters.all, t.orders.filters.due, t.common.kinds.LOSS, t.common.kinds.EXCESS, t.common.kinds.BOOKKEEPING, t.common.kinds.DELAY, t.common.kinds.NONE])
    await app.user.selectOptions(select, 'EXCESS')
    await vi.waitFor(() => expect(app.callsTo('GET', `/api/merchants/${MERCHANT_A}/orders`).at(-1)!.params.get('differenceType')).toBe('EXCESS'))
    await app.user.click(await screen.findByRole('button', { name: t.orders.filters.reset }))
    await vi.waitFor(() => expect(app.callsTo('GET', `/api/merchants/${MERCHANT_A}/orders`).at(-1)!.params.get('differenceType')).toBeNull())
  })

  it('opens on the due orders from an address, the ones that do not match first', async () => {
    const world = makeWorld()
    world.orders[MERCHANT_A] = [matched, loss]
    const app = await openApp({ path: `${ORDERS}?channel=CH_ONE&status=DUE`, signedInAs: OWNER, world })
    await vi.waitFor(() => expect(app.callsTo('GET', `/api/merchants/${MERCHANT_A}/orders`).length).toBeGreaterThan(0))
    const asked = app.callsTo('GET', `/api/merchants/${MERCHANT_A}/orders`)[0]!.params
    expect(asked.get('isDue')).toBe('true')
    expect(asked.get('differenceType')).toBeNull()
    expect(asked.get('sortBy')).toBe('differenceType')
    expect(asked.get('sortOrder')).toBe('ASC')
    expect((screen.getByRole('combobox', { name: t.orders.filters.status }) as HTMLSelectElement).value).toBe('DUE')
  })

  it('ignores a status the list does not know', async () => {
    const world = makeWorld()
    world.orders[MERCHANT_A] = [matched]
    const app = await openApp({ path: `${ORDERS}?status=WHATEVER`, signedInAs: OWNER, world })
    await vi.waitFor(() => expect(app.callsTo('GET', `/api/merchants/${MERCHANT_A}/orders`).length).toBeGreaterThan(0))
    expect(app.callsTo('GET', `/api/merchants/${MERCHANT_A}/orders`)[0]!.params.get('differenceType')).toBeNull()
  })
})

describe('Orders on a phone', () => {
  const narrow = (query: string) => ({
    matches: query.includes('max-width'),
    media: query,
    addEventListener: () => undefined,
    removeEventListener: () => undefined,
  })

  it('shows one card per order with the id and status, the exposure with its label, and the expected date', async () => {
    vi.stubGlobal('matchMedia', narrow)
    try {
      const world = makeWorld()
      world.orders[MERCHANT_A] = [labelled, matched]
      await openApp({ path: ORDERS, signedInAs: OWNER, world })
      const list = await screen.findByRole('list', { name: t.orders.table.caption }, { timeout: 10_000 })
      expect(screen.queryByRole('table')).toBeNull()
      const items = within(list).getAllByRole('listitem')
      expect(items).toHaveLength(2)
      const card = items.find((li) => li.textContent?.includes(labelled.orderId))!
      expect(within(card).getByRole('link', { name: labelled.orderId })).toBeVisible()
      expect(card.textContent).toContain('12.000')
      expect(card.textContent).toContain(t.orders.labels.REPORTING_CONVENTION.label)
      expect(card.textContent).toContain(t.orders.table.columns.expectedPayoutDate)
      const quiet = items.find((li) => li.textContent?.includes(matched.orderId))!
      expect(quiet.textContent).not.toMatch(/0 ₫/)
    } finally {
      vi.unstubAllGlobals()
    }
  })

  it('shows the order date on the card, labelled', async () => {
    vi.stubGlobal('matchMedia', narrow)
    try {
      const dated = makeOrder(310, { orderTime: '2026-11-05T10:00:00+07:00', differenceType: 'LOSS', exposureVnd: 5_000, isException: true })
      const world = makeWorld()
      world.orders[MERCHANT_A] = [dated]
      await openApp({ path: ORDERS, signedInAs: OWNER, world })
      const list = await screen.findByRole('list', { name: t.orders.table.caption }, { timeout: 10_000 })
      const card = within(list).getAllByRole('listitem')[0]!
      expect(card.textContent).toContain(t.orders.table.columns.orderTime)
      expect(card.textContent).toContain('05/11/2026')
    } finally {
      vi.unstubAllGlobals()
    }
  })

  it('offers the sort choices of the table headers above the cards and asks the API for the one picked', async () => {
    vi.stubGlobal('matchMedia', narrow)
    try {
      const world = makeWorld()
      world.orders[MERCHANT_A] = [labelled, matched]
      const app = await openApp({ path: ORDERS, signedInAs: OWNER, world })
      await screen.findByRole('list', { name: t.orders.table.caption }, { timeout: 10_000 })
      const select = screen.getByRole('combobox', { name: t.orders.sort.label })
      const names = within(select).getAllByRole('option').map((o) => o.textContent ?? '')
      for (const column of [c.status, c.exposure, c.contractualNet, c.expectedPayoutDate, c.orderTime]) {
        expect(names.filter((n) => n.includes(column)), column).toHaveLength(2)
      }
      expect((select as HTMLSelectElement).value).toBe('exposureVnd:DESC')
      await app.user.selectOptions(select, 'orderTime:ASC')
      await vi.waitFor(() => {
        const last = app.callsTo('GET', `/api/merchants/${MERCHANT_A}/orders`).at(-1)!
        expect(last.params.get('sortBy')).toBe('orderTime')
        expect(last.params.get('sortOrder')).toBe('ASC')
      })
    } finally {
      vi.unstubAllGlobals()
    }
  })

  it('shows the order date in the Summary of the panel', async () => {
    vi.stubGlobal('matchMedia', narrow)
    try {
      const dated = makeOrder(311, { orderTime: '2026-11-05T10:00:00+07:00' })
      const world = makeWorld()
      world.orders[MERCHANT_A] = [dated]
      const app = await openApp({ path: ORDERS, signedInAs: OWNER, world })
      const list = await screen.findByRole('list', { name: t.orders.table.caption }, { timeout: 10_000 })
      await app.user.click(within(list).getByRole('button', { name: new RegExp(dated.orderId) }))
      await screen.findByText(t.orders.detail.summary)
      const label = (await screen.findAllByText(t.orders.detail.orderTime)).find((el) => el.tagName === 'DT')!
      expect(label.parentElement!.textContent).toContain('05/11/2026')
    } finally {
      vi.unstubAllGlobals()
    }
  })

  it('opens the detail of an order from its card, as the table does', async () => {
    vi.stubGlobal('matchMedia', narrow)
    try {
      const world = makeWorld()
      world.orders[MERCHANT_A] = [labelled]
      const app = await openApp({ path: ORDERS, signedInAs: OWNER, world })
      const list = await screen.findByRole('list', { name: t.orders.table.caption }, { timeout: 10_000 })
      await app.user.click(within(list).getByRole('button', { name: new RegExp(labelled.orderId) }))
      expect(await screen.findAllByText(t.orders.detail.feeBreakdown, { exact: false })).not.toHaveLength(0)
    } finally {
      vi.unstubAllGlobals()
    }
  })
})

describe('Orders found by their code', () => {
  it('asks the API for the part of a code that is typed, and keeps the filters in the address', async () => {
    const world = makeWorld()
    world.orders[MERCHANT_A] = [matched, loss]
    const app = await openApp({ path: ORDERS, signedInAs: OWNER, world })
    await ordersTable()
    await app.user.type(screen.getByRole('textbox', { name: t.orders.filters.orderId }), '0303')
    await vi.waitFor(() => expect(app.callsTo('GET', `/api/merchants/${MERCHANT_A}/orders`).at(-1)!.params.get('orderId')).toBe('0303'))
    await vi.waitFor(() => expect(screen.queryByRole('link', { name: matched.orderId })).not.toBeInTheDocument())
    expect(screen.getByRole('link', { name: loss.orderId })).toBeInTheDocument()
  })

  it('shows the last page for an address past it, not an empty business', async () => {
    const world = makeWorld()
    world.orders[MERCHANT_A] = [matched, loss]
    const app = await openApp({ path: `${ORDERS}?page=99`, signedInAs: OWNER, world })
    const table = await ordersTable()
    expect(within(table).getByRole('link', { name: loss.orderId })).toBeTruthy()
    expect(screen.queryByText(t.orders.states.emptyNoFilter)).toBeNull()
    expect(app.callsTo('GET', `/api/merchants/${MERCHANT_A}/orders`).at(-1)!.params.get('page')).toBe('1')
  })

  it('opens from an address with the code, the page and the sort it carries', async () => {
    const world = makeWorld()
    const app = await openApp({ path: `${ORDERS}?orderId=T-ORD&page=2&sortBy=orderTime&sortOrder=ASC`, signedInAs: OWNER, world })
    await ordersTable()
    const asked = app.callsTo('GET', `/api/merchants/${MERCHANT_A}/orders`)[0]!.params
    expect([asked.get('orderId'), asked.get('page'), asked.get('sortBy'), asked.get('sortOrder')]).toEqual(['T-ORD', '2', 'orderTime', 'ASC'])
    expect((screen.getByRole('textbox', { name: t.orders.filters.orderId }) as HTMLInputElement).value).toBe('T-ORD')
  })
})
