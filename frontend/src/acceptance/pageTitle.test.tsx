// The browser tab names the page, and a shop the person may not open shows one message.
import { screen, waitFor } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { MERCHANT_A, OWNER, dict, makeOrder, makeWorld, openApp, ordersTable } from './test/contractApi'

const t = dict.vi
const BASE = `/merchants/${MERCHANT_A}`

describe('the browser tab', () => {
  it('names the page', async () => {
    await openApp({ path: `${BASE}/orders`, signedInAs: OWNER, world: makeWorld() })
    await ordersTable()
    expect(document.title).toBe(`${t.orders.title} · REVIA`)
  })

  it('names a case by its order code', async () => {
    const world = makeWorld()
    const order = makeOrder(1)
    await openApp({ path: `${BASE}/orders/${order.orderId}`, signedInAs: OWNER, world })
    await waitFor(() => expect(document.title).toBe(`${order.orderId} · REVIA`))
  })
})

describe('a shop the person may not open', () => {
  it('shows one message and the way to their own first page, and asks for nothing', async () => {
    const app = await openApp({ path: '/merchants/T-MER-NONE/overview', signedInAs: OWNER, world: makeWorld() })
    expect(await screen.findByText(t.common.errors.FORBIDDEN_MERCHANT)).toBeInTheDocument()
    expect(screen.getByRole('link', { name: t.shell.noAccess.home })).toHaveAttribute('href', `${BASE}/overview`)
    expect(screen.queryByRole('button', { name: t.common.retry })).not.toBeInTheDocument()
    expect(app.calls.filter((c) => c.path.includes('T-MER-NONE'))).toEqual([])
  })
})
