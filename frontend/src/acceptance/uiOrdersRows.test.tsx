// The Orders rows: the row is the way in, the id is a link to the case file, and no per-row button shouts.
import { screen, waitFor, within } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { ACCOUNTANT, ORDERS_PATH, bodyRows, dict, findPanel, interpolate, ordersTable, rowOf, setup } from './harness'
import { FIXTURE_IDS } from '../api/fixtures/data'

const t = dict.vi

async function openOrders() {
  const h = await setup({ path: ORDERS_PATH, signedInAs: ACCOUNTANT })
  const table = await ordersTable()
  return { h, table }
}

describe('Orders rows', () => {
  it('clicking a cell of the row opens the detail panel and stays on the list', async () => {
    const { h, table } = await openOrders()
    const id = FIXTURE_IDS.movedForCutoffOrderId
    const cell = within(rowOf(table, id)).getAllByRole('cell')[1]!
    await h.user.click(cell)
    expect(await findPanel()).toBeInTheDocument()
    expect(h.pathname()).toBe(ORDERS_PATH)
  })

  it('clicking the order id goes to the case file and does not open the panel', async () => {
    const { h, table } = await openOrders()
    const id = FIXTURE_IDS.movedForCutoffOrderId
    await h.user.click(within(rowOf(table, id)).getByRole('link', { name: id }))
    await waitFor(() => expect(h.pathname()).toBe(`${ORDERS_PATH}/${id}`))
  })

  it('no row carries a visible button; the keyboard control stays, hidden until it has focus', async () => {
    const { table } = await openOrders()
    const id = FIXTURE_IDS.movedForCutoffOrderId
    const name = interpolate(t.orders.table.openDetail, { orderId: id })
    for (const row of bodyRows(table)) {
      for (const button of within(row).queryAllByRole('button')) expect(button.className).toMatch(/\bsr-only\b/)
    }
    expect(within(rowOf(table, id)).getByRole('button', { name })).toBeInTheDocument()
  })

  it('the row shows that it can be opened', async () => {
    const { table } = await openOrders()
    expect(rowOf(table, FIXTURE_IDS.movedForCutoffOrderId).className).toMatch(/cursor-pointer/)
  })

  it('the open row is marked as the current one', async () => {
    const { h, table } = await openOrders()
    const id = FIXTURE_IDS.movedForCutoffOrderId
    await h.user.click(within(rowOf(table, id)).getAllByRole('cell')[1]!)
    await findPanel()
    expect(rowOf(table, id)).toHaveAttribute('aria-current', 'true')
  })

  it('typing in a filter never moves focus out of the field, even when the list empties and fills again with a panel open', async () => {
    const { h, table } = await openOrders()
    const id = FIXTURE_IDS.movedForCutoffOrderId
    await h.user.click(within(rowOf(table, id)).getAllByRole('cell')[1]!)
    await findPanel()
    const field = screen.getByLabelText(t.orders.filters.orderId, { exact: true }) as HTMLInputElement
    await h.user.click(field)
    await h.user.type(field, 'ZZZ')
    await screen.findByText(t.orders.states.empty, {}, { timeout: 10_000 })
    await h.user.clear(field)
    await waitFor(() => expect(bodyRows(screen.getByRole('table')).length).toBeGreaterThan(0), { timeout: 10_000 })
    await new Promise((r) => setTimeout(r, 300))
    expect(document.activeElement).toBe(field)
    expect(screen.queryAllByRole('complementary')).toHaveLength(0)
    expect(screen.queryAllByRole('dialog')).toHaveLength(0)
  })
})
