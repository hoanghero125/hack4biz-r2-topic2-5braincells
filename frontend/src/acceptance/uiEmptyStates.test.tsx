// An empty or missing result says what happened and offers the next step beside the sentence.
import { screen, waitFor, within } from '@testing-library/react'
import { beforeAll, describe, expect, it, vi } from 'vitest'
import { ACCOUNTANT, M1, ORDERS_PATH, bodyRows, dict, ordersTable, setFilter, setup } from './harness'
import { openApp } from './test/contractApi'
import { BASE, OWNER_ID, buildCaseWorld } from './test/caseWorld'
import { installDialogPolyfill, main } from './test/ui'

vi.setConfig({ testTimeout: 30_000 })
beforeAll(installDialogPolyfill)
const t = dict.vi

describe('empty and missing states', () => {
  it('a filter that matches nothing shows its sentence with the clear-filters button beside it, and no empty table frame', async () => {
    const h = await setup({ path: ORDERS_PATH, signedInAs: ACCOUNTANT })
    await ordersTable()
    await setFilter(h, t.orders.filters.channel, 'NO-SUCH-CHANNEL')
    const sentence = await screen.findByText(t.orders.states.empty, {}, { timeout: 10_000 })
    const box = sentence.closest('[data-empty]') as HTMLElement
    expect(box, 'the sentence sits in an empty-state box').not.toBeNull()
    const clear = within(box).getByRole('button', { name: t.orders.filters.reset })
    expect(screen.getAllByRole('button', { name: t.orders.filters.reset }), 'one clear-filters button on the page').toHaveLength(1)
    expect(screen.queryByRole('table')).not.toBeInTheDocument()
    await h.user.click(clear)
    await waitFor(() => expect(bodyRows(screen.getByRole('table')).length).toBeGreaterThan(0))
  })

  it('an order that does not exist says so and links back to the list inside the same box', async () => {
    await openApp({ path: `${BASE}/orders/T-ORD-9999`, signedInAs: OWNER_ID, world: buildCaseWorld() })
    const sentence = await screen.findByText('Không tìm thấy đơn này')
    const box = sentence.closest('[data-empty]') as HTMLElement
    expect(box).not.toBeNull()
    const back = within(box).getByRole('link', { name: t.caseFile.backToOrders })
    expect(back).toHaveAttribute('href', `${BASE}/orders`)
    expect(main()).toContainElement(box)
  })

  it('no proposal waiting for me points to the list of all proposals', async () => {
    const h = await setup({
      path: `/merchants/${M1}/proposals`,
      signedInAs: ACCOUNTANT,
      intercept: (call) =>
        call.path === `/api/merchants/${M1}/proposals` && call.params.get('awaitingMe') === 'true'
          ? Response.json({ data: [], pagination: { page: 1, pageSize: 100, totalItems: 0, totalPages: 0 } })
          : undefined,
    })
    const sentence = await screen.findByText(t.proposals.emptyMine)
    const box = sentence.closest('[data-empty]') as HTMLElement
    expect(box).not.toBeNull()
    await h.user.click(within(box).getByRole('button', { name: t.proposals.seeAll }))
    await waitFor(() => expect(h.pathname() + '').toContain('/proposals'))
    await waitFor(() => expect(screen.getByRole('tab', { name: t.proposals.all })).toHaveAttribute('aria-selected', 'true'))
  })

  it('nothing on the way points to the list of orders', async () => {
    const empty = () => Response.json({ data: [], pagination: { page: 1, pageSize: 100, totalItems: 0, totalPages: 0 } })
    await setup({
      path: `/merchants/${M1}/watching`,
      signedInAs: ACCOUNTANT,
      intercept: (call) => (call.path === `/api/merchants/${M1}/findings` || call.path === `/api/merchants/${M1}/orders` ? empty() : undefined),
    })
    const sentence = await screen.findByText(t.watching.empty)
    const box = sentence.closest('[data-empty]') as HTMLElement
    expect(box).not.toBeNull()
    expect(within(box).getByRole('link', { name: t.common.seeOrders })).toHaveAttribute('href', `/merchants/${M1}/orders`)
  })
})
