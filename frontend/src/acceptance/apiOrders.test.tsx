// API AC-2: the Orders screen loads from an API that follows the contract: first load, page sizes,
// pages, every sortable column in both directions, every filter, the order date column.
import { screen, waitFor } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import {
  MERCHANT_A,
  OWNER,
  SORT_BY,
  bodyRows,
  cellAt,
  dict,
  headers,
  idsOf,
  makeMeasureRow,
  makeOrder,
  makeWorld,
  openApp,
  ordersTable,
  pressHeader,
  rowOf,
  sortableHeaders,
  sortedHeader,
  ddmmyyyy,
  switchTo,
  type App,
  type Detail,
} from './test/contractApi'

const t = dict.vi
const ORDERS = `/merchants/${MERCHANT_A}/orders`

async function open(language: 'vi' | 'en' = 'vi', world = makeWorld()) {
  const app = await openApp({ path: ORDERS, signedInAs: OWNER, world, language })
  const table = await ordersTable()
  return { app, table }
}
const noRequestFailed = (app: App) => expect(app.calls.filter((c) => c.status >= 400)).toEqual([])
const idsOnScreen = () => idsOf(bodyRows(screen.getByRole('table')))

describe('API AC-2 first load', () => {
  it('API AC-2 the first orders request is sortBy=exposureVnd with a contract sort order (largest first), and it answers 200', async () => {
    const { app } = await open()
    const first = app.callsTo('GET', `/api/merchants/${MERCHANT_A}/orders`)[0]!
    expect(first.params.get('sortBy')).toBe('exposureVnd')
    expect(first.params.get('sortOrder')).toBe('DESC')
    expect(first.status).toBe(200)
    noRequestFailed(app)
  })

  it('API AC-2 shows the first 25 rows, in the order the API answered', async () => {
    const { table } = await open()
    const rows = bodyRows(table)
    expect(rows).toHaveLength(25)
    const exposures = idsOf(rows).map((id) => makeWorld().orders[MERCHANT_A]!.find((o) => o.orderId === id)!.exposureVnd ?? -Infinity)
    expect([...exposures].sort((a, b) => b - a)).toEqual(exposures)
  })

  it('API AC-2 shows the pagination counts the API sent', async () => {
    await open()
    expect(document.body.textContent).toContain('130')
  })
})

describe('API AC-2 the order date column', () => {
  it('API AC-2 the default-sorted column carries aria-sort, and the order date column shows orderTime as dd/MM/yyyy', async () => {
    const { table } = await open()
    const sortedBy = sortedHeader(table)
    expect(sortedBy, 'the column of the default sort carries aria-sort').toBeDefined()
    expect(sortedBy).toHaveAttribute('aria-sort', 'descending')
    expect(sortedBy!.textContent).toContain(t.orders.table.columns.exposure)
    const sorted = headers(table).find((h) => (h.textContent ?? '').includes(t.orders.table.columns.orderTime))!
    for (const row of bodyRows(table).slice(0, 5)) {
      const id = /T-ORD-\d{4}/.exec(row.textContent ?? '')![0]
      const order = makeWorld().orders[MERCHANT_A]!.find((o) => o.orderId === id)!
      expect(cellAt(table, id, sorted!)).toBe(ddmmyyyy(order.orderTime))
    }
  })

  it('API AC-2 the order date is the day the timestamp states, whatever the time zone of the machine', async () => {
    const world = makeWorld()
    const early = makeOrder(500, { orderTime: '2026-11-05T01:30:00+07:00', expectedPayoutDate: '2026-11-20' })
    const late = makeOrder(501, { orderTime: '2026-11-05T23:45:00+07:00', expectedPayoutDate: '2026-11-21' })
    world.orders[MERCHANT_A] = [early, late]
    const { table } = await open('vi', world)
    const col = headers(table).find((h) => (h.textContent ?? '').includes(t.orders.table.columns.orderTime))!
    expect(cellAt(table, early.orderId, col)).toBe('05/11/2026')
    expect(cellAt(table, late.orderId, col)).toBe('05/11/2026')
  })

  it('API AC-2 the order date column has a header of its own in both languages', async () => {
    const { app, table } = await open()
    const viName = sortedHeader(table)!.textContent
    await switchTo(app, 'en')
    await waitFor(() => expect(sortedHeader(screen.getByRole('table'))!.textContent).not.toBe(viName))
    const names = headers(screen.getByRole('table')).map((h) => (h.textContent ?? '').trim())
    expect(new Set(names).size).toBe(names.length)
  })
})

describe('API AC-2 sorting offers exactly what the contract sorts by', () => {
  it('API AC-2 five columns can be sorted, and each asks for a different contract sortBy value', async () => {
    const { app, table } = await open()
    const seen: string[] = []
    for (const header of sortableHeaders(table)) {
      await pressHeader(app, header)
      await waitFor(() => expect(app.lastList()!.params.get('sortBy')).not.toBeNull())
      seen.push(app.lastList()!.params.get('sortBy')!)
      // wait for the answer before pressing the next header
      await waitFor(() => expect(sortedHeader(screen.getByRole('table'))).toBeDefined())
    }
    // The forecast's net is still a sort value of the API; the column shows, and sorts by, the amount due.
    expect([...seen].sort()).toEqual(SORT_BY.filter((value) => value !== 'contractualNetVnd').sort())
    noRequestFailed(app)
  })

  it('API AC-2 channel and provider are filters, not sort columns', async () => {
    const { table } = await open()
    const sortable = sortableHeaders(table).map((h) => h.textContent ?? '')
    for (const name of [t.orders.table.columns.channelProvider, t.orders.table.columns.orderId]) {
      expect(sortable.some((s) => s.includes(name)), `${name} is not sortable`).toBe(false)
    }
    expect(screen.getAllByLabelText(t.orders.filters.channel).length).toBeGreaterThan(0)
    expect(screen.getAllByLabelText(t.orders.filters.provider).length).toBeGreaterThan(0)
  })

  it('API AC-2 each sortable column sorts ascending, then descending, with ASC and DESC, and the rows follow the answer', async () => {
    // The generated orders have no status, so give them a few: sorting by status has to move rows.
    const world = makeWorld()
    const kinds = ['NONE', 'LOSS', 'EXCESS', 'DELAY']
    world.orders[MERCHANT_A] = world.orders[MERCHANT_A]!.map((o, i) => ({ ...o, differenceType: kinds[i % kinds.length]! }))
    const { app, table } = await open('vi', world)
    const columns = sortableHeaders(table)
    expect(columns).toHaveLength(5)
    for (let i = 0; i < columns.length; i += 1) {
      const header = () => sortableHeaders(screen.getByRole('table'))[i]!
      await pressHeader(app, header())
      let first = ''
      await waitFor(() => {
        first = app.lastList()!.params.get('sortOrder') ?? ''
        expect(['ASC', 'DESC']).toContain(first)
        expect(header()).toHaveAttribute('aria-sort', first === 'ASC' ? 'ascending' : 'descending')
      })
      await waitFor(() => expect(app.lastList()!.status).toBe(200))
      const answered = idsOnScreen()
      expect(answered).toHaveLength(25)
      await pressHeader(app, header())
      const other = first === 'ASC' ? 'DESC' : 'ASC'
      await waitFor(() => {
        expect(app.lastList()!.params.get('sortOrder')).toBe(other)
        expect(header()).toHaveAttribute('aria-sort', other === 'ASC' ? 'ascending' : 'descending')
      })
      await waitFor(() => expect(app.lastList()!.status).toBe(200))
      await waitFor(() => expect(idsOnScreen()).not.toEqual(answered))
    }
    noRequestFailed(app)
  })

  it('API AC-2 a column other than the default starts ascending', async () => {
    const { app, table } = await open()
    const other = sortableHeaders(table).find((h) => h !== sortedHeader(table))!
    await pressHeader(app, other)
    await waitFor(() => expect(app.lastList()!.params.get('sortBy')).not.toBe('orderTime'))
    expect(app.lastList()!.params.get('sortOrder')).toBe('ASC')
    await waitFor(() => expect(other).toHaveAttribute('aria-sort', 'ascending'))
  })

  it('API AC-2 sorting returns to page 1', async () => {
    const { app, table } = await open()
    await app.user.click(screen.getByRole('button', { name: t.orders.paging.next }))
    await waitFor(() => expect(app.lastList()!.params.get('page')).toBe('2'))
    const other = sortableHeaders(table).find((h) => h !== sortedHeader(table))!
    await pressHeader(app, other)
    await waitFor(() => expect(app.lastList()!.params.get('sortBy')).not.toBe('orderTime'))
    expect(app.lastList()!.params.get('page') ?? '1').toBe('1')
  })
})

describe('API AC-2 page sizes and pages', () => {
  it('API AC-2 every page size the screen offers answers 200 and shows that many rows', async () => {
    const { app } = await open()
    const select = screen.getByLabelText(t.orders.paging.pageSize) as HTMLSelectElement
    const sizes = [...select.options].map((o) => Number(o.value))
    expect(sizes.length).toBeGreaterThanOrEqual(2)
    for (const size of sizes) expect(size).toBeLessThanOrEqual(100)
    for (const size of sizes) {
      await app.user.selectOptions(screen.getByLabelText(t.orders.paging.pageSize), String(size))
      await waitFor(() => expect(app.lastList()!.params.get('pageSize')).toBe(String(size)))
      await waitFor(() => expect(idsOnScreen()).toHaveLength(Math.min(size, 130)))
      expect(app.lastList()!.status).toBe(200)
    }
    noRequestFailed(app)
  })

  it('API AC-2 paging through every page at 50 rows shows each order exactly once', async () => {
    const { app } = await open()
    await app.user.selectOptions(screen.getByLabelText(t.orders.paging.pageSize), '50')
    await waitFor(() => expect(idsOnScreen()).toHaveLength(50))
    const seen = [...idsOnScreen()]
    for (const page of [2, 3]) {
      await app.user.click(screen.getByRole('button', { name: t.orders.paging.next }))
      await waitFor(() => expect(app.lastList()!.params.get('page')).toBe(String(page)))
      await waitFor(() => expect(idsOnScreen()[0]).not.toBe(seen.at(-1)))
      await waitFor(() => expect(app.lastList()!.status).toBe(200))
      seen.push(...idsOnScreen())
    }
    expect(seen).toHaveLength(130)
    expect(new Set(seen).size).toBe(130)
    expect(screen.getByRole('button', { name: t.orders.paging.next })).toBeDisabled()
    noRequestFailed(app)
  })
})

describe('API AC-2 filters', () => {
  /** The choices of the two filters are the channels and providers the business's measures list. */
  const openWithChoices = () => {
    const world = makeWorld()
    const rows = (keys: string[]) => keys.map((key) => makeMeasureRow(key, { orders: 1, dueOrders: 1, matched: 1, inTransit: 0, owedVnd: 0 }))
    world.measures[MERCHANT_A] = { CHANNEL: rows(['CH_EVEN', 'CH_ODD', 'WEB']), PROVIDER: rows(['PV_THREE', 'PV_OTHER', 'BANK_TRANSFER', 'NO_PAYMENT']) }
    return open('vi', world)
  }
  async function choose(app: App, label: string, value: string) {
    const select = screen.getByLabelText(label)
    await waitFor(() => expect(select.querySelector(`option[value="${value}"]`)).not.toBeNull())
    await app.user.selectOptions(select, value)
  }
  const all = makeWorld().orders[MERCHANT_A]!
  const byChannel = (c: string) => all.filter((o) => o.channel === c)

  it('API AC-2 the channel filter sends channel= and shows only that channel\'s orders', async () => {
    const { app } = await openWithChoices()
    await choose(app, t.orders.filters.channel, 'CH_EVEN')
    await waitFor(() => expect(app.lastList()!.params.get('channel')).toBe('CH_EVEN'))
    await waitFor(() => expect(app.lastList()!.status).toBe(200))
    await waitFor(() => expect(idsOnScreen()).toHaveLength(25))
    for (const id of idsOnScreen()) expect(byChannel('CH_EVEN').some((o) => o.orderId === id)).toBe(true)
    noRequestFailed(app)
  })

  it('API AC-2 the two filters offer the business\'s channels and providers by name', async () => {
    await openWithChoices()
    const names = (label: string) => [...(screen.getByLabelText(label) as HTMLSelectElement).options].map((o) => o.textContent)
    await waitFor(() => expect(names(t.orders.filters.channel)).toEqual([t.orders.filters.all, 'CH_EVEN', 'CH_ODD', 'Website']))
    expect(names(t.orders.filters.provider)).toEqual([t.orders.filters.all, 'Chuyển khoản', 'PV_OTHER', 'PV_THREE'])
  })

  it('API AC-2 the channel filter opened from an address shows the channel by its name', async () => {
    const app = await openApp({ path: `${ORDERS}?channel=WEB`, signedInAs: OWNER, world: makeWorld(), language: 'vi' })
    const box = (await screen.findByLabelText(t.orders.filters.channel)) as HTMLSelectElement
    expect(box.selectedOptions[0]!.textContent).toBe('Website')
    await waitFor(() => expect(app.lastList()!.params.get('channel')).toBe('WEB'))
  })

  it('API AC-2 the provider filter sends provider= and shows only that provider\'s orders', async () => {
    const { app } = await openWithChoices()
    await choose(app, t.orders.filters.provider, 'PV_THREE')
    await waitFor(() => expect(app.lastList()!.params.get('provider')).toBe('PV_THREE'))
    await waitFor(() => expect(app.lastList()!.status).toBe(200))
    await waitFor(() => expect(idsOnScreen().length).toBeGreaterThan(0))
    for (const id of idsOnScreen()) expect(all.find((o) => o.orderId === id)!.provider).toBe('PV_THREE')
    noRequestFailed(app)
  })

  it('API AC-2 the exceptions-only filter sends isException=true and shows the rows that are exceptions', async () => {
    const { app } = await open()
    await app.user.selectOptions(screen.getByLabelText(t.orders.filters.exceptions), t.orders.filters.exceptionsOnly)
    await waitFor(() => expect(app.lastList()!.params.get('isException')).toBe('true'))
    await waitFor(() => expect(app.lastList()!.status).toBe(200))
    await waitFor(() => expect(idsOnScreen()).toHaveLength(13))
    for (const id of idsOnScreen()) expect(all.find((o) => o.orderId === id)!.isException).toBe(true)
    noRequestFailed(app)
  })

  it('API AC-2 the without-exceptions filter sends isException=false', async () => {
    const { app } = await open()
    await app.user.selectOptions(screen.getByLabelText(t.orders.filters.exceptions), t.orders.filters.withoutExceptions)
    await waitFor(() => expect(app.lastList()!.params.get('isException')).toBe('false'))
    await waitFor(() => expect(app.lastList()!.status).toBe(200))
    await waitFor(() => expect(idsOnScreen()).toHaveLength(25))
    for (const id of idsOnScreen()) expect(all.find((o) => o.orderId === id)!.isException).toBe(false)
  })

  it('API AC-2 a filter that matches nothing shows the empty state, not an error', async () => {
    const { app } = await openWithChoices()
    await app.user.type(screen.getByLabelText(t.orders.filters.orderId), 'NO-SUCH-CODE')
    expect(await screen.findByText(t.orders.states.empty)).toBeInTheDocument()
    expect(screen.queryByRole('alert')).not.toBeInTheDocument()
  })

  it('API AC-2 changing a filter returns to page 1', async () => {
    const { app } = await openWithChoices()
    await app.user.click(screen.getByRole('button', { name: t.orders.paging.next }))
    await waitFor(() => expect(app.lastList()!.params.get('page')).toBe('2'))
    await choose(app, t.orders.filters.channel, 'CH_ODD')
    await waitFor(() => expect(app.lastList()!.params.get('channel')).toBe('CH_ODD'))
    expect(app.lastList()!.params.get('page') ?? '1').toBe('1')
  })
})

describe('API AC-3 engine mode: isException is null on every order', () => {
  const engineWorld = () => {
    const world = makeWorld({}, { dataSource: 'ENGINE', dataChecksum: 'abc123', commit: 'abc123' })
    world.orders[MERCHANT_A] = world.orders[MERCHANT_A]!.map((o) => ({ ...o, isException: null }))
    return world
  }

  it('API AC-2 the screen loads, sorts and pages with 200 answers', async () => {
    const world = engineWorld()
    const { app, table } = await open('vi', world)
    expect(bodyRows(table)).toHaveLength(25)
    await pressHeader(app, sortableHeaders(table).find((h) => h !== sortedHeader(table))!)
    await waitFor(() => expect(app.lastList()!.params.get('sortBy')).not.toBe('orderTime'))
    await app.user.click(screen.getByRole('button', { name: t.orders.paging.next }))
    await waitFor(() => expect(app.lastList()!.params.get('page')).toBe('2'))
    await waitFor(() => expect(app.lastList()!.status).toBe(200))
    noRequestFailed(app)
  })

  it('API AC-2 the exceptions-only filter shows the normal empty state, not an error', async () => {
    const { app } = await open('vi', engineWorld())
    await app.user.selectOptions(screen.getByLabelText(t.orders.filters.exceptions), t.orders.filters.exceptionsOnly)
    expect(await screen.findByText(t.orders.states.empty)).toBeInTheDocument()
    expect(screen.queryByRole('alert')).not.toBeInTheDocument()
  })

  it('API AC-3 an order whose isException is null says it is not assessed yet, and is not shown as matched', async () => {
    const world = makeWorld()
    const base = { insideWindow: false, blankReason: null }
    // The status chip comes from the kind of difference (UI AC-4), so each row carries its own.
    const unassessed = makeOrder(901, { ...base, isException: null, differenceType: null })
    const matched = makeOrder(902, { ...base, isException: false, differenceType: 'NONE' })
    const flagged = makeOrder(903, { ...base, isException: true, differenceType: 'LOSS' })
    world.orders[MERCHANT_A] = [unassessed, matched, flagged]
    const texts: Record<'vi' | 'en', Record<string, string>> = { vi: {}, en: {} }
    const first = await openApp({ path: ORDERS, signedInAs: OWNER, world })
    let table = await ordersTable()
    const statusHeader = headers(table).find((h) => (h.textContent ?? '').includes(t.orders.table.columns.status))!
    for (const o of [unassessed, matched, flagged]) texts.vi[o.orderId] = cellAt(table, o.orderId, statusHeader)
    await switchTo(first, 'en')
    await waitFor(() => expect(screen.getByRole('table')).toHaveTextContent(dict.en.orders.table.columns.status))
    table = screen.getByRole('table')
    const statusEn = headers(table).find((h) => (h.textContent ?? '').includes(dict.en.orders.table.columns.status))!
    for (const o of [unassessed, matched, flagged]) texts.en[o.orderId] = cellAt(table, o.orderId, statusEn)

    for (const lang of ['vi', 'en'] as const) {
      const x = texts[lang]
      expect(x[unassessed.orderId], `${lang}: not assessed differs from matched`).not.toBe(x[matched.orderId])
      expect(x[unassessed.orderId], `${lang}: not assessed differs from exception`).not.toBe(x[flagged.orderId])
      expect(x[unassessed.orderId]!.replace(x[matched.orderId]!, '').trim(), `${lang}: has text of its own`).not.toBe('')
      expect(x[unassessed.orderId], `${lang}: is not the exception badge`).not.toContain(dict[lang].orders.status.exception)
    }
    expect(texts.vi[unassessed.orderId]).not.toBe(texts.en[unassessed.orderId])
    expect(texts.vi[unassessed.orderId], 'an unassessed order reads "Chưa đánh giá"').toContain('Chưa đánh giá')
    expect(texts.vi[unassessed.orderId], 'an unassessed order is never shown as matched').not.toContain('Đã khớp')
    expect(texts.vi[matched.orderId], 'a matched order reads "Đã khớp"').toContain('Đã khớp')
    expect(texts.vi[matched.orderId]).not.toContain('Chưa đánh giá')
  })
})

describe('API AC-3 a row reads the contract\'s field names', () => {
  it('API AC-3 a blank amount shows its reason, from blankReason, in the row', async () => {
    const world = makeWorld()
    world.orders[MERCHANT_A] = [makeOrder(910, { blankReason: 'NO_CAPTURE', contractualNetVnd: null, expectedPayoutDate: null, insideWindow: null })]
    await openApp({ path: ORDERS, signedInAs: OWNER, world })
    const table = await ordersTable()
    expect(rowOf(table, 'T-ORD-0910').textContent).toContain(t.orders.blankReasons.NO_CAPTURE.label)
  })

  it('API AC-3 the order date, amount and payout date are read from orderTime, contractualNetVnd and expectedPayoutDate', async () => {
    const world = makeWorld()
    const o: Detail = makeOrder(911, { orderTime: '2026-09-03T09:00:00+07:00', contractualNetVnd: 1_234_567, expectedPayoutDate: '2026-09-09' })
    world.orders[MERCHANT_A] = [o]
    await openApp({ path: ORDERS, signedInAs: OWNER, world })
    const table = await ordersTable()
    const text = rowOf(table, o.orderId).textContent ?? ''
    expect(text).toContain('1.234.567')
    expect(text).toContain('03/09/2026')
    expect(text).toContain('09/09/2026')
  })
})
