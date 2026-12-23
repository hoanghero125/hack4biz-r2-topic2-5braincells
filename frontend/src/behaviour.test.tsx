import { screen, waitFor, within } from '@testing-library/react'
import { beforeAll, describe, expect, it, vi } from 'vitest'
import { FIXTURE_IDS } from './api/fixtures/data'
import { createFixtureFetch } from './api/fixtures/fetch'
import {
  ACCOUNTANT,
  M1,
  ORDERS_PATH,
  bodyRows,
  columnHeader,
  dict,
  opener,
  order,
  ordersTable,
  rowOf,
  setup,
  signInName,
  signInViaChooser,
  user,
  vnd,
} from './acceptance/harness'
import { confirmSignOut, installDialogPolyfill } from './acceptance/test/ui'
import { pressAccountItem } from './acceptance/test/accountMenu'

beforeAll(installDialogPolyfill)

const t = dict.vi

/** The fixtures' answer to a GET, in a signed-in session of its own, so a test can alter the body. */
async function fetchFixture(url: string) {
  const f = createFixtureFetch()
  await f('/api/session', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ userId: ACCOUNTANT }),
  })
  return (await f(url)).json()
}

function cellOf(table: HTMLElement, orderId: string, column: string): HTMLElement {
  const index = within(table).getAllByRole('columnheader').indexOf(columnHeader(table, column))
  const cell = within(rowOf(table, orderId)).getAllByRole('cell')[index]
  if (!cell) throw new Error(`no ${column} cell for ${orderId}`)
  return cell
}

describe('assumed card rail label', () => {
  const label = t.orders.labels.ASSUMED_CARD_RAIL.label

  it('sits in the contractual net cell of each labelled order, next to the amount', async () => {
    await setup({ path: ORDERS_PATH, signedInAs: ACCOUNTANT })
    const table = await ordersTable()
    for (const id of [FIXTURE_IDS.assumedCardRailPastWindowOrderId, FIXTURE_IDS.assumedCardRailInWindowOrderId]) {
      const cell = cellOf(table, id, t.orders.table.columns.contractualNet)
      expect(cell).toHaveTextContent(vnd(order(M1, id).contractualNetVnd!))
      expect(cell).toHaveTextContent(label)
    }
  })

  it('is not in the net cell of an order without the label', async () => {
    await setup({ path: ORDERS_PATH, signedInAs: ACCOUNTANT })
    const table = await ordersTable()
    const id = FIXTURE_IDS.largeAmountLongCodesOrderId
    expect(order(M1, id).labels).toEqual([])
    expect(cellOf(table, id, t.orders.table.columns.contractualNet)).not.toHaveTextContent(label)
  })
})

describe('a screen that fails to render', () => {
  // Changed: the labels of each order are a number, which the Orders list cannot spread into its tags. (A null list no
  // longer breaks it: the tags are read through a Set, which takes null.) Only the Orders list's own request is broken,
  // so the other screens still draw.
  const breakList = (c: { method: string; path: string; url: string }) =>
    c.method === 'GET' && c.path === `/api/merchants/${M1}/orders` && c.url.includes('sortBy=exposureVnd')
      ? fetchFixture(c.url).then((body: { data: Record<string, unknown>[] }) =>
          new Response(JSON.stringify({ ...body, data: body.data.map((o) => ({ ...o, labels: 5 })) }), {
            status: 200,
            headers: { 'Content-Type': 'application/json' },
          }),
        )
      : undefined

  it('keeps the top bar, so the user can still sign out', async () => {
    const quiet = vi.spyOn(console, 'error').mockImplementation(() => undefined)
    try {
      const h = await setup({ path: ORDERS_PATH, signedInAs: ACCOUNTANT, intercept: breakList })
      expect(await screen.findByText(t.common.errors.INTERNAL)).toBeInTheDocument()
      await pressAccountItem(h.user, t.shell.topBar.signOut)
      await confirmSignOut(h.user)
      expect(await screen.findByRole('heading', { name: t.signIn.title })).toBeInTheDocument()
      expect(h.pathname()).toBe('/sign-in')
    } finally {
      quiet.mockRestore()
    }
  })

  it('recovers when the user moves to another screen', async () => {
    const quiet = vi.spyOn(console, 'error').mockImplementation(() => undefined)
    try {
      const h = await setup({ path: ORDERS_PATH, signedInAs: ACCOUNTANT, intercept: breakList })
      expect(await screen.findByText(t.common.errors.INTERNAL)).toBeInTheDocument()
      // Changed (UI AC-2): the entry of another screen is now the Overview; the "Đối chiếu" group is gone.
      await h.user.click(screen.getByRole('link', { name: /^Tổng quan/ }))
      expect(await screen.findByRole('heading', { level: 1, name: 'Tổng quan đối soát' })).toBeInTheDocument()
      expect(screen.queryByText(t.common.errors.INTERNAL)).not.toBeInTheDocument()
    } finally {
      quiet.mockRestore()
    }
  })
})

describe('retry', () => {
  it('is not offered for a merchant the user may not open', async () => {
    await setup({ path: `/merchants/${FIXTURE_IDS.merchant2}/orders`, signedInAs: ACCOUNTANT })
    expect(await screen.findByText(t.common.errors.FORBIDDEN_MERCHANT)).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: t.common.retry })).not.toBeInTheDocument()
  })

  it('is offered after a server error', async () => {
    await setup({
      path: ORDERS_PATH,
      signedInAs: ACCOUNTANT,
      intercept: (c) =>
        c.method === 'GET' && c.path === `/api/merchants/${FIXTURE_IDS.merchant1}/orders`
          ? new Response(JSON.stringify({ error: { code: 'INTERNAL', message: 'x', details: null } }), { status: 500 })
          : undefined,
    })
    expect(await screen.findByRole('button', { name: t.common.retry })).toBeInTheDocument()
  })
})

// Changed (UI AC-3): the cut-off date sits in the context line under the title, not in the top bar.
describe('page header', () => {
  it('shows the data cut-off date', async () => {
    await setup({ path: ORDERS_PATH, signedInAs: ACCOUNTANT })
    expect(await screen.findByText('Dữ liệu đến', { exact: false })).toHaveTextContent('10/12/2026')
  })
})

describe('sign-in', () => {
  it('tells a merchant user with no merchant so, and stays on the chooser', async () => {
    const h = await setup({
      path: '/sign-in',
      intercept: (c) =>
        c.method === 'GET' && c.path === '/api/merchants'
          ? new Response(JSON.stringify({ data: [] }), { status: 200, headers: { 'Content-Type': 'application/json' } })
          : undefined,
    })
    await signInViaChooser(h, ACCOUNTANT)
    expect(await screen.findByText(t.signIn.noMerchant)).toBeInTheDocument()
    expect(h.pathname()).toBe('/sign-in')
  })

  it('sends bank staff to the merchants page, not to a merchant', async () => {
    const h = await setup({ path: '/sign-in' })
    await signInViaChooser(h, FIXTURE_IDS.bankUserId)
    await waitFor(() => expect(h.pathname()).toBe('/bank'))
    expect(await screen.findByRole('heading', { level: 1, name: t.bank.title })).toBeInTheDocument()
    expect(h.calls.some((c) => /\/orders/.test(c.path))).toBe(false)
  })

  it('sends a bank user who opens a merchant address to the merchants page', async () => {
    const h = await setup({ path: ORDERS_PATH, signedInAs: FIXTURE_IDS.bankUserId })
    await waitFor(() => expect(h.pathname()).toBe('/bank'))
    expect(h.calls.some((c) => /\/orders/.test(c.path))).toBe(false)
  })

  it('names the role and the business of each account as the button name, and shows the role as its text', async () => {
    await setup({ path: '/sign-in' })
    const button = await screen.findByRole('button', { name: signInName(ACCOUNTANT) })
    expect(button).toHaveTextContent(t.common.roles[user(ACCOUNTANT).role])
    expect(button).not.toHaveTextContent(user(ACCOUNTANT).displayName)
  })
})

describe('focus', () => {
  it('goes to the main area after signing in', async () => {
    const h = await setup({ path: '/sign-in' })
    await signInViaChooser(h, ACCOUNTANT)
    // Changed (UI AC-9): sign-in lands on the Overview, which has no single orders table.
    await waitFor(() => expect(h.pathname()).toMatch(/\/overview$/))
    // Changed: a page opens with the focus on its title, not on the whole content area.
    const title = await screen.findByRole('heading', { level: 1, name: t.overview.title })
    await waitFor(() => expect(title).toHaveFocus())
  })

  it('goes to the search box of the chooser after signing out', async () => {
    const h = await setup({ path: ORDERS_PATH, signedInAs: ACCOUNTANT })
    await ordersTable()
    await pressAccountItem(h.user, t.shell.topBar.signOut)
    await confirmSignOut(h.user)
    await screen.findByRole('heading', { name: t.signIn.title })
    // The search box takes the focus once the list of accounts is there; wait for it.
    const search = await screen.findByRole('searchbox')
    await waitFor(() => expect(search).toHaveFocus())
  })

  it('goes to the table when the panel closes and its row is no longer on the page', async () => {
    const h = await setup({ path: ORDERS_PATH, signedInAs: ACCOUNTANT })
    const table = await ordersTable()
    await h.user.click(opener(table, bodyRows(table).length > 0 ? FIXTURE_IDS.orderIdsOfMerchant1[0]! : ''))
    const close = await screen.findByRole('button', { name: t.orders.detail.close })
    await h.user.click(screen.getByRole('button', { name: t.orders.paging.next }))
    await waitFor(() => expect(h.lastCall('GET', /orders$/)?.params.get('page')).toBe('2'))
    await waitFor(() => expect(within(screen.getByRole('table')).queryByText(FIXTURE_IDS.orderIdsOfMerchant1[0]!)).toBeNull())
    await h.user.click(close)
    expect(screen.getByRole('region', { name: t.orders.table.caption })).toHaveFocus()
  })

  it('starts on the skip link, which moves focus to the main area', async () => {
    const h = await setup({ path: ORDERS_PATH, signedInAs: ACCOUNTANT })
    await ordersTable()
    ;(document.activeElement as HTMLElement).blur()
    await h.user.tab()
    const skip = screen.getByRole('link', { name: t.shell.skipToContent })
    expect(skip).toHaveFocus()
    await h.user.keyboard('{Enter}')
    expect(screen.getByRole('main')).toHaveFocus()
  })

  it('moves to the main area from the skip link on the sign-in screen too', async () => {
    const h = await setup({ path: '/sign-in' })
    await screen.findByRole('heading', { name: t.signIn.title })
    // The search box takes the focus once the accounts have loaded; only then move away from it.
    await waitFor(() => expect(screen.getByRole('searchbox')).toHaveFocus())
    ;(document.activeElement as HTMLElement).blur()
    await h.user.tab()
    expect(screen.getByRole('link', { name: t.shell.skipToContent })).toHaveFocus()
    await h.user.keyboard('{Enter}')
    expect(screen.getByRole('main')).toHaveFocus()
  })

  it('goes to the main area when the menu item of the page already open is chosen', async () => {
    const h = await setup({ path: ORDERS_PATH, signedInAs: ACCOUNTANT })
    await ordersTable()
    await h.user.click(screen.getByRole('button', { name: t.shell.openMenu }))
    await h.user.click(screen.getByRole('link', { name: /^Đơn hàng/ }))
    expect(h.pathname()).toBe(ORDERS_PATH)
    // Changed: the focus goes to the title of the page.
    expect(screen.getByRole('heading', { level: 1 })).toHaveFocus()
  })
})
