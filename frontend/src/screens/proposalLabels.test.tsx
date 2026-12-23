// A proposal's amount carries the labels of its finding wherever the amount shows (invented data only).
import { screen, waitFor, within } from '@testing-library/react'
import { afterEach, beforeAll, describe, expect, it, vi } from 'vitest'
import { MERCHANT_A, openApp } from '../acceptance/test/contractApi'
import { BASE, N, OWNER_ID, buildCaseWorld, code } from '../acceptance/test/caseWorld'
import { installDialogPolyfill, main } from '../acceptance/test/ui'

vi.setConfig({ testTimeout: 30_000 })
beforeAll(installDialogPolyfill)
afterEach(() => vi.unstubAllGlobals())

function labelledWorld() {
  const world = buildCaseWorld()
  for (const f of world.findings[MERCHANT_A]!) {
    if (f.orderId === code(N.loss)) f.labels = ['ASSUMED_CARD_RAIL']
    if (f.orderId === code(N.excess)) f.labels = ['REPORTING_CONVENTION']
  }
  return world
}

const rowFor = (n: number) =>
  within(main())
    .getAllByRole('row')
    .find((r) => r.textContent?.includes(code(n)))!

describe('proposal amounts carry the labels of their finding', () => {
  it('table: the amount of a labelled finding shows its chip, a plain one shows none', async () => {
    await openApp({ path: `${BASE}/proposals`, signedInAs: OWNER_ID, world: labelledWorld() })
    await waitFor(() => expect(within(main()).getAllByRole('row').length).toBeGreaterThan(2), { timeout: 10_000 })
    expect(rowFor(N.loss).textContent).toContain('Giả định')
    expect(rowFor(N.excess).textContent).toContain('Quy ước báo cáo')
    expect(rowFor(N.noInvestigation).textContent).not.toMatch(/Giả định|Quy ước báo cáo/)
  })

  it('stacked list: the chip stays with the amount', async () => {
    vi.stubGlobal('matchMedia', (query: string) => ({
      matches: query === '(max-width: 559.98px)' || query.includes('max-width'),
      media: query,
      addEventListener: () => undefined,
      removeEventListener: () => undefined,
    }))
    await openApp({ path: `${BASE}/proposals`, signedInAs: OWNER_ID, world: labelledWorld() })
    const list = await screen.findByRole('list', { name: /đề xuất/i }, { timeout: 10_000 })
    const item = within(list)
      .getAllByRole('listitem')
      .find((li) => li.textContent?.includes(code(N.loss)))!
    expect(item.textContent).toContain('Giả định')
  })

  it('panel: the amount in the panel shows the chip', async () => {
    const app = await openApp({ path: `${BASE}/proposals`, signedInAs: OWNER_ID, world: labelledWorld() })
    await waitFor(() => expect(within(main()).getAllByRole('row').length).toBeGreaterThan(2), { timeout: 10_000 })
    // A press on the row's task opens the proposal (its buttons now open the case, approve and reject).
    await app.user.click(within(rowFor(N.loss)).getAllByRole('cell')[1]!)
    const panel = await screen.findByRole('complementary', {}, { timeout: 10_000 }).catch(() => screen.getAllByRole('dialog').at(-1)!)
    expect(panel.textContent).toContain('Giả định')
  })

  it('case file rail: the amount shows the chip', async () => {
    await openApp({ path: `${BASE}/orders/${code(N.loss)}`, signedInAs: OWNER_ID, world: labelledWorld() })
    const rail = await screen.findByRole('complementary', {}, { timeout: 10_000 })
    await waitFor(() => expect(rail.textContent).toContain('407.070'))
    expect(rail.textContent).toContain('Giả định')
  })
})
