import { screen, waitFor, within } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { FIXTURE_IDS, fixtureOrderDetails } from '../api/fixtures/data'
import {
  ACCOUNTANT,
  M1,
  ORDERS_PATH,
  bodyRows,
  columnHeader,
  ddmmyyyy,
  dict,
  expectedIds,
  findPanel,
  idsOf,
  interpolate,
  opener,
  order,
  ordersTable,
  rowOf,
  setFilter,
  setup,
  vnd,
  type Harness,
} from './harness'

const t = dict.vi
const LIST = new RegExp(`^/api/merchants/${M1}/orders$`)
const DETAIL = (id: string) => `/api/merchants/${M1}/orders/${id}`
const all = fixtureOrderDetails(M1)
// The list opens with the largest exposure first (ties by order id, an order without an exposure last).
const byExposure = (orders: typeof all) =>
  [...orders].sort((a, b) => (a.exposureVnd === null ? 1 : b.exposureVnd === null ? -1 : b.exposureVnd - a.exposureVnd || a.orderId.localeCompare(b.orderId)))

async function openOrders() {
  const h = await setup({ path: ORDERS_PATH, signedInAs: ACCOUNTANT })
  const table = await ordersTable()
  return { h, table }
}
const lastList = (h: Harness) => h.lastCall('GET', LIST)

describe('AC-4 orders table', () => {
  it('AC-4 requests the merchant\'s orders and shows the agreed column headers', async () => {
    const { h, table } = await openOrders()
    expect(h.callsTo('GET', LIST).length).toBeGreaterThan(0)
    const c = t.orders.table.columns
    // Channel and provider share one cell; a blank reason shows under the dash of its amount and a label on its figure.
    for (const name of [c.orderId, c.channelProvider, c.contractualNet, c.expectedPayoutDate, c.status]) {
      expect(columnHeader(table, name)).toBeInTheDocument()
    }
  })

  it('AC-4 shows 25 rows on the first page', async () => {
    const { table } = await openOrders()
    expect(bodyRows(table)).toHaveLength(25)
  })

  it('AC-4 the rows are the ones the API returned for the request', async () => {
    const { h, table } = await openOrders()
    expect(idsOf(bodyRows(table))).toEqual(await expectedIds(lastList(h)!.url))
  })

  // Changed (AC-4): the status is one chip from the kind of difference; the window and exception chips are gone.
  it('AC-4 status shows the kind of difference for every assessed row, and no window or exception chip in any row', async () => {
    const { table } = await openOrders()
    const kindText: Record<string, RegExp> = {
      LOSS: /Thiếu hụt/,
      EXCESS: /Thu thừa/,
      BOOKKEEPING: /Sai lệch sổ sách/,
      DELAY: /Chưa đến hạn \(hạn \d{2}\/\d{2}\)/,
    }
    for (const row of bodyRows(table)) {
      const id = /FXT-ORD-\d{4}/.exec(row.textContent ?? '')![0]
      const o = all.find((x) => x.orderId === id)!
      const text = row.textContent ?? ''
      if (o.differenceType !== null && kindText[o.differenceType]) expect(text, id).toMatch(kindText[o.differenceType]!)
      expect(text, id).not.toContain(t.orders.status.pastWindow)
      expect(text, id).not.toContain(t.orders.status.exception)
    }
  })

  it('AC-4 shows the label of an order that carries one', async () => {
    const { table } = await openOrders()
    expect(rowOf(table, FIXTURE_IDS.assumedCardRailPastWindowOrderId).textContent).toContain(t.orders.labels.ASSUMED_CARD_RAIL.label)
    expect(rowOf(table, FIXTURE_IDS.assumedCardRailInWindowOrderId).textContent).toContain(t.orders.labels.ASSUMED_CARD_RAIL.label)
  })

  it('AC-4 next page requests page=2 and shows the next 25 orders', async () => {
    const { h, table } = await openOrders()
    const first = idsOf(bodyRows(table))
    await h.user.click(screen.getByRole('button', { name: t.orders.paging.next }))
    await waitFor(() => expect(lastList(h)!.params.get('page')).toBe('2'))
    await waitFor(() => expect(idsOf(bodyRows(screen.getByRole('table')))).not.toEqual(first))
    const second = idsOf(bodyRows(screen.getByRole('table')))
    expect(second).toHaveLength(25)
    expect(second.filter((id) => first.includes(id))).toEqual([])
    expect(second).toEqual(await expectedIds(lastList(h)!.url))
  })

  it('AC-4 the last page shows the remaining 12 orders', async () => {
    const { h } = await openOrders()
    const next = screen.getByRole('button', { name: t.orders.paging.next })
    await h.user.click(next)
    await waitFor(() => expect(lastList(h)!.params.get('page')).toBe('2'))
    await waitFor(() => expect(screen.getByRole('button', { name: t.orders.paging.next })).toBeEnabled())
    await h.user.click(screen.getByRole('button', { name: t.orders.paging.next }))
    await waitFor(() => expect(lastList(h)!.params.get('page')).toBe('3'))
    await waitFor(() => expect(bodyRows(screen.getByRole('table'))).toHaveLength(12))
  })

  it('AC-4 the channel filter sends channel= and narrows the rows', async () => {
    const { h } = await openOrders()
    await setFilter(h, t.orders.filters.channel, 'MOBILE_APP')
    await waitFor(() => expect(lastList(h)!.params.get('channel')).toBe('MOBILE_APP'))
    const want = byExposure(all.filter((o) => o.channel === 'MOBILE_APP')).map((o) => o.orderId).slice(0, 25)
    await waitFor(() => expect(idsOf(bodyRows(screen.getByRole('table')))).toEqual(want))
  })

  it('AC-4 the provider filter sends provider= and narrows the rows', async () => {
    const { h } = await openOrders()
    await setFilter(h, t.orders.filters.provider, 'WALLET_TWO')
    await waitFor(() => expect(lastList(h)!.params.get('provider')).toBe('WALLET_TWO'))
    const want = byExposure(all.filter((o) => o.provider === 'WALLET_TWO')).map((o) => o.orderId).slice(0, 25)
    await waitFor(() => expect(idsOf(bodyRows(screen.getByRole('table')))).toEqual(want))
  })

  it('AC-4 the exceptions-only filter sends isException=true and shows only exceptions', async () => {
    const { h } = await openOrders()
    if (screen.queryAllByLabelText(t.orders.filters.exceptions).length > 0) {
      await setFilter(h, t.orders.filters.exceptions, true, t.orders.filters.exceptionsOnly)
    } else {
      await setFilter(h, t.orders.filters.exceptionsOnly, true)
    }
    await waitFor(() => expect(lastList(h)!.params.get('isException')).toBe('true'))
    const want = byExposure(all.filter((o) => o.isException)).map((o) => o.orderId)
    expect(want).toHaveLength(11)
    await waitFor(() => expect(idsOf(bodyRows(screen.getByRole('table')))).toEqual(want))
  })

  it('AC-4 a filter that matches nothing shows the empty message, not an empty grid', async () => {
    const { h } = await openOrders()
    await setFilter(h, t.orders.filters.channel, 'NO_SUCH_CHANNEL')
    expect(await screen.findByText(t.orders.states.empty, {}, { timeout: 4000 })).toBeInTheDocument()
  })

  it('AC-4 changing a filter returns to page 1', async () => {
    const { h } = await openOrders()
    await h.user.click(screen.getByRole('button', { name: t.orders.paging.next }))
    await waitFor(() => expect(lastList(h)!.params.get('page')).toBe('2'))
    await setFilter(h, t.orders.filters.channel, 'MOBILE_APP')
    await waitFor(() => expect(lastList(h)!.params.get('channel')).toBe('MOBILE_APP'))
    expect(lastList(h)!.params.get('page') ?? '1').toBe('1')
  })

  // The contract sorts by order time (the default), expected payout date, contractual net and exposure.
  // Channel and provider are filters, so they are not sort columns (API AC-2).
  const sortable = [
    ['status', 'differenceType'],
    ['contractualNet', 'contractualNetVnd'],
    ['expectedPayoutDate', 'expectedPayoutDate'],
  ] as const
  for (const [column, sortBy] of sortable) {
    it(`AC-4 sorting by ${column} requests sortBy=${sortBy}, ASC then DESC, and sets aria-sort`, async () => {
      const { h, table } = await openOrders()
      const header = () => columnHeader(screen.getByRole('table'), t.orders.table.columns[column])
      const press = async () => {
        const th = header()
        await h.user.click(within(th).queryByRole('button') ?? th)
      }
      expect(header()).not.toHaveAttribute('aria-sort', 'ascending')
      await press()
      await waitFor(() => expect(lastList(h)!.params.get('sortBy')).toBe(sortBy))
      expect(lastList(h)!.params.get('sortOrder')).toBe('ASC')
      await waitFor(() => expect(header()).toHaveAttribute('aria-sort', 'ascending'))
      await waitFor(async () => expect(idsOf(bodyRows(screen.getByRole('table')))).toEqual(await expectedIds(lastList(h)!.url)))
      await press()
      await waitFor(() => expect(lastList(h)!.params.get('sortOrder')).toBe('DESC'))
      await waitFor(() => expect(header()).toHaveAttribute('aria-sort', 'descending'))
      await waitFor(async () => expect(idsOf(bodyRows(screen.getByRole('table')))).toEqual(await expectedIds(lastList(h)!.url)))
      void table
    })
  }

  it('AC-4 only the sorted column carries aria-sort', async () => {
    const { h } = await openOrders()
    const th = columnHeader(screen.getByRole('table'), t.orders.table.columns.contractualNet)
    await h.user.click(within(th).queryByRole('button') ?? th)
    await waitFor(() => expect(lastList(h)!.params.get('sortBy')).toBe('contractualNetVnd'))
    const sorted = within(screen.getByRole('table'))
      .getAllByRole('columnheader')
      .filter((c) => ['ascending', 'descending'].includes(c.getAttribute('aria-sort') ?? ''))
    expect(sorted).toHaveLength(1)
  })
})

describe('AC-4 order detail panel', () => {
  it('AC-4 clicking a row requests the order detail and opens a panel with the fee breakdown', async () => {
    const { h, table } = await openOrders()
    const id = FIXTURE_IDS.movedForCutoffOrderId
    await h.user.click(opener(table, id))
    await waitFor(() => expect(h.callsTo('GET', DETAIL(id)).length).toBeGreaterThan(0))
    const panel = await findPanel()
    const o = order(M1, id)
    for (const label of [t.orders.detail.processingFee, t.orders.detail.commission, t.orders.detail.payoutDeduction]) {
      expect(within(panel).getByText(label, { exact: false })).toBeInTheDocument()
    }
    expect(panel.textContent).toContain(vnd(o.fees!.processingFeeVnd))
    expect(panel.textContent).toContain(vnd(o.fees!.commissionVnd))
    expect(panel.textContent).toContain(vnd(o.contractualNetVnd!))
  })

  it('AC-4 the keyboard opens the panel too (Enter on the row control)', async () => {
    const { h, table } = await openOrders()
    const id = FIXTURE_IDS.movedForNonBusinessDayOrderId
    const control = opener(table, id)
    control.focus()
    expect(control).toHaveFocus()
    await h.user.keyboard('{Enter}')
    await waitFor(() => expect(h.callsTo('GET', DETAIL(id)).length).toBeGreaterThan(0))
    expect(await findPanel()).toBeInTheDocument()
  })

  it('AC-4 the row control can be reached with Tab', async () => {
    const { h, table } = await openOrders()
    const control = opener(table, all[0]!.orderId)
    for (let i = 0; i < 80 && document.activeElement !== control; i += 1) await h.user.tab()
    expect(control).toHaveFocus()
  })

  it('AC-4 the panel gives the contract, clock start, SLA, grace end and says no move for an order that was not moved', async () => {
    const { h, table } = await openOrders()
    const id = FIXTURE_IDS.largeAmountLongCodesOrderId
    await h.user.click(opener(table, id))
    const panel = await findPanel()
    const o = order(M1, id)
    expect(panel.textContent).toContain(o.contractId!)
    expect(panel.textContent).toContain(ddmmyyyy(o.clockStartedAt!))
    // the clock start's own date and time, as written in the timestamp, next to each other
    const clock = new RegExp(`${ddmmyyyy(o.clockStartedAt!)}[^\\d]{0,4}${o.clockStartedAt!.slice(11, 16)}(?!\\d)`)
    expect(panel.textContent).toMatch(clock)
    expect(panel.textContent).toContain(interpolate(t.orders.detail.businessDays, { n: o.slaBusinessDays! }))
    expect(panel.textContent).toContain(ddmmyyyy(o.graceEnds!))
    expect(panel.textContent).not.toContain(interpolate(t.orders.detail.movedForCutoff, { hour: o.cutoffHour! }))
    expect(panel.textContent).not.toContain(t.orders.detail.movedForNonBusinessDay)
  })

  const moved = [
    ['0011 the day moved for the cut-off hour', FIXTURE_IDS.movedForCutoffOrderId, true, false],
    ['0012 the day moved for a non-business day', FIXTURE_IDS.movedForNonBusinessDayOrderId, false, true],
    ['0013 the day moved for both', FIXTURE_IDS.movedForBothOrderId, true, true],
  ] as const
  for (const [name, id, cutoff, weekend] of moved) {
    it(`AC-4 ${name}: the panel says exactly which move applied`, async () => {
      const { h, table } = await openOrders()
      await h.user.click(opener(table, id))
      const panel = await findPanel()
      const o = order(M1, id)
      const cutoffText = interpolate(t.orders.detail.movedForCutoff, { hour: o.cutoffHour! })
      expect(panel.textContent?.includes(cutoffText)).toBe(cutoff)
      expect(panel.textContent?.includes(t.orders.detail.movedForNonBusinessDay)).toBe(weekend)
      expect(panel.textContent).toContain(ddmmyyyy(o.baseDay!))
    })
  }

  it('AC-4 an order with no forecast opens a panel that gives its blank reason', async () => {
    const { h, table } = await openOrders()
    await h.user.click(opener(table, FIXTURE_IDS.blankReasonOrderIds.NO_CAPTURE))
    const panel = await findPanel()
    const r = t.orders.blankReasons.NO_CAPTURE
    expect(panel.textContent?.includes(r.explanation) || panel.textContent?.includes(r.label)).toBe(true)
  })

  it('AC-4 the panel can be closed', async () => {
    const { h, table } = await openOrders()
    await h.user.click(opener(table, FIXTURE_IDS.movedForCutoffOrderId))
    const panel = await findPanel()
    await h.user.click(within(panel).getByRole('button', { name: t.orders.detail.close }))
    await waitFor(() => expect(screen.queryByText(t.orders.detail.feeBreakdown)).not.toBeInTheDocument())
  })

  it('AC-4 a 404 from the detail shows the dictionary error text, and the list survives', async () => {
    const id = FIXTURE_IDS.movedForCutoffOrderId
    const h = await setup({
      path: ORDERS_PATH,
      signedInAs: ACCOUNTANT,
      intercept: (c) =>
        c.method === 'GET' && c.path === DETAIL(id)
          ? new Response(JSON.stringify({ error: { code: 'NOT_FOUND', message: 'raw server words', details: null } }), {
              status: 404,
              headers: { 'Content-Type': 'application/json' },
            })
          : undefined,
    })
    const table = await ordersTable()
    await h.user.click(opener(table, id))
    await waitFor(() => expect(h.callsTo('GET', DETAIL(id)).length).toBeGreaterThan(0))
    await waitFor(() => {
      const text = document.body.textContent ?? ''
      expect(text.includes(t.common.errors.NOT_FOUND) || text.includes(t.orders.states.detailError)).toBe(true)
    })
    expect(document.body.textContent).not.toContain('raw server words')
    expect(screen.getByRole('table')).toBeInTheDocument()
  })

  it('AC-4 a failed list shows an error message instead of a crash', async () => {
    await setup({
      path: ORDERS_PATH,
      signedInAs: ACCOUNTANT,
      intercept: (c) =>
        c.method === 'GET' && LIST.test(c.path)
          ? new Response(JSON.stringify({ error: { code: 'INTERNAL', message: 'boom', details: null } }), {
              status: 500,
              headers: { 'Content-Type': 'application/json' },
            })
          : undefined,
    })
    await waitFor(() => {
      const text = document.body.textContent ?? ''
      expect(text.includes(t.common.errors.INTERNAL) || text.includes(t.orders.states.error)).toBe(true)
    })
    expect(document.body.textContent).not.toContain('boom')
  })

  it('AC-4 a merchant with no orders shows an empty message', async () => {
    await setup({ path: `/merchants/${FIXTURE_IDS.merchant3}/orders`, signedInAs: FIXTURE_IDS.otherAccountantUserId })
    await waitFor(() => {
      const text = document.body.textContent ?? ''
      expect(text.includes(t.orders.states.emptyNoFilter) || text.includes(t.orders.states.empty)).toBe(true)
    })
  })

  it('AC-4 a merchant the user may not open shows an error, not the other merchant\'s orders', async () => {
    await setup({ path: `/merchants/${FIXTURE_IDS.merchant2}/orders`, signedInAs: ACCOUNTANT })
    await waitFor(() => {
      const text = document.body.textContent ?? ''
      expect(text.includes(t.common.errors.FORBIDDEN_MERCHANT) || text.includes(t.orders.states.error)).toBe(true)
    })
    expect(document.body.textContent).not.toContain(FIXTURE_IDS.merchant2OrderId)
  })
})

describe('AC-6 formats', () => {
  it('AC-6 whole VND with dot thousands separators (order 0010 net)', async () => {
    const { table } = await openOrders()
    const o = order(M1, FIXTURE_IDS.largeAmountLongCodesOrderId)
    expect(rowOf(table, o.orderId).textContent).toContain(vnd(o.contractualNetVnd!))
    expect(rowOf(table, o.orderId).textContent).not.toMatch(/\d,\d{3}|(?<![\d./-])\d{4,}/)
  })

  it('AC-6 dates are dd/MM/yyyy, never the ISO form', async () => {
    const { table } = await openOrders()
    const o = order(M1, FIXTURE_IDS.movedForCutoffOrderId)
    const text = rowOf(table, o.orderId).textContent ?? ''
    expect(text).toContain(ddmmyyyy(o.expectedPayoutDate!))
    expect(text).not.toMatch(/\d{4}-\d{2}-\d{2}/)
  })

  // Changed (UI AC-5): every amount on every built screen reads `d.ddd ₫`, so the row carries the sign.
  it('AC-6 the money column has a heading and the amount in a row reads d.ddd ₫', async () => {
    const { table } = await openOrders()
    expect(columnHeader(table, t.orders.table.columns.contractualNet).textContent?.trim()).not.toBe('')
    const o = order(M1, FIXTURE_IDS.largeAmountLongCodesOrderId)
    const text = (rowOf(table, o.orderId).textContent ?? '').replace(/\s+/g, ' ')
    expect(text).toContain(`${vnd(o.contractualNetVnd!)} ₫`)
  })

  const reasons = Object.entries(FIXTURE_IDS.blankReasonOrderIds) as [keyof typeof t.orders.blankReasons, string][]
  for (const [reason, id] of reasons) {
    it(`AC-6 ${reason}: a blank net and date show a dash and the reason is visible in the row`, async () => {
      const { table } = await openOrders()
      const row = rowOf(table, id)
      const dashCells = within(row)
        .getAllByRole('cell')
        .filter((c) => (c.textContent ?? '').trim().startsWith(t.common.emptyValue))
      expect(dashCells.length).toBeGreaterThanOrEqual(2)
      expect(row.textContent).toContain(t.orders.blankReasons[reason].label)
      expect(row.textContent).not.toMatch(/\bnull\b|\bundefined\b|NaN/)
    })
  }
})
