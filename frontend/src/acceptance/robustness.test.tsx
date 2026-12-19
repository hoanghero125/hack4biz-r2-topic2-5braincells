import { screen, waitFor, within } from '@testing-library/react'
import { beforeAll, describe, expect, it } from 'vitest'
import { FIXTURE_IDS, fixtureOrderDetails } from '../api/fixtures/data'
import { createFixtureFetch } from '../api/fixtures/fetch'
import {
  ACCOUNTANT,
  M1,
  ORDERS_PATH,
  bodyRows,
  columnHeader,
  dict,
  findPanel,
  opener,
  ordersTable,
  rowOf,
  setup,
  type Call,
} from './harness'
import { confirmSignOut, installDialogPolyfill } from './test/ui'

beforeAll(installDialogPolyfill)

const t = dict.vi
const LIST = new RegExp(`^/api/merchants/${M1}/orders$`)
const DETAIL = (id: string) => `/api/merchants/${M1}/orders/${id}`

const errorResponse = (status: number, code: string) =>
  new Response(JSON.stringify({ error: { code, message: 'server words', details: null } }), {
    status,
    headers: { 'Content-Type': 'application/json' },
  })

/** Answers a call from the fixtures, in an independent signed-in session, so a test can alter the body. */
async function fixtureAnswer(call: Call): Promise<unknown> {
  const f = createFixtureFetch()
  await f('/api/session', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ userId: ACCOUNTANT }),
  })
  return (await f(call.url)).json()
}
const jsonResponse = (body: unknown) =>
  new Response(JSON.stringify(body), { status: 200, headers: { 'Content-Type': 'application/json' } })

async function openOrders(options: Parameters<typeof setup>[0] extends infer O ? Partial<O> : never = {}) {
  const h = await setup({ path: ORDERS_PATH, signedInAs: ACCOUNTANT, ...options })
  const table = await ordersTable()
  return { h, table }
}

describe('AC-4 assumed card rail label in the panel', () => {
  it('AC-4 the label shows in the fee breakdown section of the panel as well as next to the net', async () => {
    const { h, table } = await openOrders()
    await h.user.click(opener(table, FIXTURE_IDS.assumedCardRailPastWindowOrderId))
    const panel = await findPanel()
    const label = t.orders.labels.ASSUMED_CARD_RAIL.label
    expect(panel.textContent).toContain(label)
    let section: HTMLElement = within(panel).getByText(t.orders.detail.feeBreakdown, { exact: false })
    while (section !== panel && !(section.textContent ?? '').includes(t.orders.detail.processingFee)) {
      section = section.parentElement as HTMLElement
    }
    expect(section, 'the fee breakdown is a section of its own, not the whole panel').not.toBe(panel)
    expect(section.textContent, 'label inside the fee breakdown').toContain(label)
  })
})

describe('AC-3 session lost or sign-out failing', () => {
  async function lostSession(trigger: 'list' | 'detail') {
    let lost = false
    const h = await setup({
      path: ORDERS_PATH,
      signedInAs: ACCOUNTANT,
      intercept: (c) => {
        if (!lost) return undefined
        if (c.method === 'GET' && c.path === '/api/session') return errorResponse(401, 'NOT_SIGNED_IN')
        if (c.method === 'GET' && (LIST.test(c.path) || c.path.startsWith(`${DETAIL('')}`))) {
          return errorResponse(401, 'NOT_SIGNED_IN')
        }
        return undefined
      },
    })
    const table = await ordersTable()
    lost = true
    if (trigger === 'list') {
      await h.user.click(screen.getByRole('button', { name: t.orders.paging.next }))
    } else {
      await h.user.click(opener(table, FIXTURE_IDS.movedForCutoffOrderId))
    }
    return h
  }

  for (const trigger of ['list', 'detail'] as const) {
    it(`AC-3 a 401 NOT_SIGNED_IN from the ${trigger} after the first load sends the user to the chooser`, async () => {
      const h = await lostSession(trigger)
      await waitFor(() => expect(h.pathname()).toBe('/sign-in'))
      expect(await screen.findByRole('heading', { name: t.signIn.title })).toBeInTheDocument()
      expect(screen.queryByRole('button', { name: t.shell.topBar.signOut })).not.toBeInTheDocument()
    })
  }

  it('AC-3 when DELETE /api/session fails the user stays signed in and sees an error text', async () => {
    const h = await setup({
      path: ORDERS_PATH,
      signedInAs: ACCOUNTANT,
      intercept: (c) => (c.method === 'DELETE' && c.path === '/api/session' ? errorResponse(500, 'INTERNAL') : undefined),
    })
    await ordersTable()
    await h.user.click(screen.getByRole('button', { name: t.shell.topBar.signOut }))
    await confirmSignOut(h.user)
    await waitFor(() => expect(h.callsTo('DELETE', '/api/session')).toHaveLength(1))
    expect(await screen.findByText(t.common.errors.INTERNAL, { exact: false })).toBeInTheDocument()
    expect(h.pathname()).toBe(ORDERS_PATH)
    expect(screen.getByRole('table')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: t.shell.topBar.signOut })).toBeInTheDocument()
    expect(screen.queryByRole('heading', { name: t.signIn.title })).not.toBeInTheDocument()
  })
})

describe('AC-7 values the app does not know', () => {
  const labelled = FIXTURE_IDS.inWindowOrderId
  const reasoned = FIXTURE_IDS.exceptionOrderId

  const injecting = (extra: (c: Call, body: unknown) => unknown) => async (c: Call) => {
    if (c.method !== 'GET') return undefined
    if (!LIST.test(c.path) && !c.path.startsWith(DETAIL(''))) return undefined
    return jsonResponse(extra(c, await fixtureAnswer(c)))
  }
  const unknownValues = injecting((c, body) => {
    const patch = (o: Record<string, unknown>) =>
      o.orderId === labelled ? { ...o, labels: ['NEW_LABEL'] } : o.orderId === reasoned ? { ...o, blankReason: 'NEW_REASON' } : o
    if (LIST.test(c.path)) {
      const page = body as { data: Record<string, unknown>[] }
      return { ...page, data: page.data.map(patch) }
    }
    return patch(body as Record<string, unknown>)
  })

  it('AC-7 an unknown label and an unknown blank reason leave the table rendered with a fallback text', async () => {
    const { table } = await openOrders({ intercept: unknownValues })
    expect(bodyRows(table)).toHaveLength(25)
    const cellText = (orderId: string, column: string) => {
      const index = within(table).getAllByRole('columnheader').indexOf(columnHeader(table, column))
      return (within(rowOf(table, orderId)).getAllByRole('cell')[index]?.textContent ?? '').trim()
    }
    expect(cellText(labelled, t.orders.table.columns.labels)).not.toBe('')
    expect(cellText(labelled, t.orders.table.columns.labels)).not.toBe(t.common.emptyValue)
    expect(cellText(reasoned, t.orders.table.columns.blankReason)).not.toBe('')
    expect(cellText(reasoned, t.orders.table.columns.blankReason)).not.toBe(t.common.emptyValue)
    expect(document.body.textContent).not.toMatch(/undefined|\[object/)
  })

  it('AC-7 the panel of an order with an unknown label still opens', async () => {
    const { h, table } = await openOrders({ intercept: unknownValues })
    await h.user.click(opener(table, labelled))
    const panel = await findPanel()
    expect(panel.textContent).toContain(t.orders.detail.feeBreakdown)
    expect(screen.getByRole('table')).toBeInTheDocument()
  })

  it('AC-7 an error body with an unknown code shows the generic error text, not an empty alert (detail)', async () => {
    const id = FIXTURE_IDS.movedForCutoffOrderId
    const { h, table } = await openOrders({
      intercept: (c) => (c.method === 'GET' && c.path === DETAIL(id) ? errorResponse(500, 'NEW_CODE') : undefined),
    })
    await h.user.click(opener(table, id))
    await waitFor(() => {
      const alerts = screen.getAllByRole('alert')
      expect(alerts.some((a) => (a.textContent ?? '').includes(t.common.errors.INTERNAL))).toBe(true)
    })
    for (const a of screen.getAllByRole('alert')) expect((a.textContent ?? '').trim()).not.toBe('')
    expect(screen.getByRole('table')).toBeInTheDocument()
  })

  it('AC-7 an error body with an unknown code shows the generic error text (list)', async () => {
    await setup({
      path: ORDERS_PATH,
      signedInAs: ACCOUNTANT,
      intercept: (c) => (c.method === 'GET' && LIST.test(c.path) ? errorResponse(500, 'NEW_CODE') : undefined),
    })
    await waitFor(() => {
      const alerts = screen.getAllByRole('alert')
      expect(alerts.some((a) => (a.textContent ?? '').includes(t.common.errors.INTERNAL))).toBe(true)
    })
  })

  it('AC-7 the fixture data has the orders these tests rely on', () => {
    expect(fixtureOrderDetails(M1).some((o) => o.orderId === labelled)).toBe(true)
    expect(fixtureOrderDetails(M1).some((o) => o.orderId === reasoned)).toBe(true)
  })
})
