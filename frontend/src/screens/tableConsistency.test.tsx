// The same column carries the same name in every table, and an empty list looks like every other empty list.
import { screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { MERCHANT_A, OWNER, dict, headers, makeWorld, openApp, ordersTable } from '../acceptance/test/contractApi'

describe('one name for the same column', () => {
  for (const lang of ['vi', 'en'] as const) {
    const d = dict[lang]
    it(`${lang}: order id, channel, provider, action and status`, () => {
      const ids = [d.orders.table.columns.orderId, d.proposals.columns.orderId, d.watching.columns.orderId, d.overview.work.columns.orderId]
      expect(new Set(ids).size, ids.join(' | ')).toBe(1)
      const providers = [d.orders.filters.provider, d.watching.columns.provider, d.caseFile.summary.pair.provider]
      expect(new Set(providers).size, providers.join(' | ')).toBe(1)
      const channels = [d.orders.filters.channel, d.watching.columns.channel, d.caseFile.summary.pair.channel]
      expect(new Set(channels).size, channels.join(' | ')).toBe(1)
      // The merged Orders column is named from the same two words.
      expect(d.orders.table.columns.channelProvider.toLowerCase()).toBe(`${d.orders.filters.channel} · ${d.orders.filters.provider}`.toLowerCase())
      expect(d.proposals.columns.action).toBe(d.overview.work.columns.action)
      expect(d.proposals.columns.state).toBe(d.orders.table.columns.status)
    })
  }
})

describe('the Orders header that is rendered', () => {
  it('names the merged column with both words', async () => {
    await openApp({ path: `/merchants/${MERCHANT_A}/orders`, signedInAs: OWNER, world: makeWorld() })
    const table = await ordersTable()
    expect(headers(table).map((h) => (h.textContent ?? '').trim())).toContain('Kênh · nhà cung cấp')
  })
})

describe('an empty To do list', () => {
  it('uses the shared empty state with the way on to the orders', async () => {
    const world = makeWorld()
    world.orders[MERCHANT_A] = []
    world.findings[MERCHANT_A] = []
    await openApp({ path: `/merchants/${MERCHANT_A}/work`, signedInAs: OWNER, world })
    const message = await screen.findByText(dict.vi.work.empty, {}, { timeout: 10_000 })
    expect(message.closest('[data-empty]')).not.toBeNull()
    expect(screen.getByRole('link', { name: dict.vi.common.seeOrders })).toBeVisible()
  })
})
