import { screen, waitFor } from '@testing-library/react'
import { beforeAll, describe, expect, it } from 'vitest'
import { fixtureUsers } from '../api/fixtures/data'
import { ACCOUNTANT, FIRST_RENDER_MS, M1, ORDERS_PATH, dict, interpolate, merchantName, setup, user } from './harness'
import { VI, confirmSignOut, installDialogPolyfill } from './test/ui'

beforeAll(installDialogPolyfill)

const t = dict.vi
const OVERVIEW_PATH = `/merchants/${M1}/overview`
const FIRST_RENDER = { timeout: FIRST_RENDER_MS }

describe('AC-3 sign-in', () => {
  it('AC-3 an unsigned visitor to an Orders address lands on the chooser', async () => {
    const h = await setup({ path: ORDERS_PATH })
    expect(await screen.findByRole('heading', { name: t.signIn.title }, FIRST_RENDER)).toBeInTheDocument()
    await waitFor(() => expect(h.pathname()).toBe('/sign-in'), FIRST_RENDER)
    expect(screen.queryByRole('table')).not.toBeInTheDocument()
    await h.go(ORDERS_PATH)
    expect(await screen.findByRole('heading', { name: t.signIn.title }, FIRST_RENDER)).toBeInTheDocument()
    await waitFor(() => expect(h.pathname()).toBe('/sign-in'), FIRST_RENDER)
    expect(screen.queryByRole('table')).not.toBeInTheDocument()
  })

  it('AC-3 the chooser reads GET /api/demo-users and lists every demo user with a role label', async () => {
    const h = await setup({ path: '/sign-in' })
    for (const u of fixtureUsers) {
      expect(await screen.findByText(u.displayName, { exact: false })).toBeInTheDocument()
      const button = screen.getByRole('button', {
        name: interpolate(t.signIn.signInAs, { name: u.displayName }),
      })
      const card = button.closest('li, tr, article, [role="listitem"]') ?? button.parentElement ?? button
      const text = `${card.textContent ?? ''} ${button.textContent ?? ''}`
      expect(text, `role label for ${u.displayName}`).toContain(t.common.roles[u.role])
    }
    expect(h.callsTo('GET', '/api/demo-users').length).toBeGreaterThan(0)
  })

  it('AC-3 the chooser shows the role label next to each name, not the raw role code', async () => {
    await setup({ path: '/sign-in' })
    await screen.findByText(user(ACCOUNTANT).displayName, { exact: false })
    expect(screen.queryByText(/MERCHANT_ACCOUNTANT|MERCHANT_OWNER|BANK_STAFF|SECOND_APPROVER/)).not.toBeInTheDocument()
  })

  // Changed (UI AC-9): sign-in lands on the Overview of the merchant, no longer on its Orders.
  it('AC-3 choosing a user calls POST /api/session and lands on that user\'s Overview', async () => {
    const h = await setup({ path: '/sign-in' })
    const name = interpolate(t.signIn.signInAs, { name: user(ACCOUNTANT).displayName })
    await h.user.click(await screen.findByRole('button', { name }, FIRST_RENDER))
    await waitFor(() => expect(h.callsTo('POST', '/api/session')).toHaveLength(1), FIRST_RENDER)
    expect(h.callsTo('POST', '/api/session')[0]).toBeDefined()
    await waitFor(() => expect(h.pathname()).toBe(OVERVIEW_PATH), FIRST_RENDER)
    expect(await screen.findByRole('heading', { level: 1, name: VI.overviewTitle }, FIRST_RENDER)).toBeInTheDocument()
  })

  it('AC-3 a user with two merchants lands on the Overview of one of their merchants', async () => {
    const h = await setup({ path: '/sign-in' })
    const name = interpolate(t.signIn.signInAs, { name: user('FXT-USR-ACCT2').displayName })
    await h.user.click(await screen.findByRole('button', { name }))
    await waitFor(() => expect(h.pathname()).toMatch(/^\/merchants\/FXT-MER-00[23]\/overview$/))
  })

  it('AC-3 the chosen user and merchant show in the sidebar after sign-in', async () => {
    const h = await setup({ path: '/sign-in' })
    const name = interpolate(t.signIn.signInAs, { name: user(ACCOUNTANT).displayName })
    await h.user.click(await screen.findByRole('button', { name }))
    await screen.findByRole('heading', { level: 1, name: VI.overviewTitle }, FIRST_RENDER)
    expect(document.querySelector('[data-nav-foot]')?.getAttribute('title')).toContain(user(ACCOUNTANT).displayName)
    expect(document.body.textContent).toContain(merchantName(M1))
  })

  it('AC-3 sign-out calls DELETE /api/session and returns to the chooser', async () => {
    const h = await setup({ path: ORDERS_PATH, signedInAs: ACCOUNTANT })
    await screen.findByRole('table')
    await h.user.click(screen.getByRole('button', { name: t.shell.topBar.signOut }))
    await confirmSignOut(h.user)
    await waitFor(() => expect(h.callsTo('DELETE', '/api/session')).toHaveLength(1))
    await waitFor(() => expect(h.pathname()).toBe('/sign-in'))
    expect(await screen.findByRole('heading', { name: t.signIn.title })).toBeInTheDocument()
  })

  it('AC-3 after sign-out an Orders address sends the visitor back to the chooser', async () => {
    const h = await setup({ path: ORDERS_PATH, signedInAs: ACCOUNTANT })
    await screen.findByRole('table')
    await h.user.click(screen.getByRole('button', { name: t.shell.topBar.signOut }))
    await confirmSignOut(h.user)
    await waitFor(() => expect(h.pathname()).toBe('/sign-in'))
    expect(screen.queryByRole('table')).not.toBeInTheDocument()
    await h.go(ORDERS_PATH)
    expect(await screen.findByRole('heading', { name: t.signIn.title })).toBeInTheDocument()
    await waitFor(() => expect(h.pathname()).toBe('/sign-in'))
    expect(screen.queryByRole('table')).not.toBeInTheDocument()
  })

  it('AC-3 a signed-in visitor at an Orders address is not sent to the chooser', async () => {
    const h = await setup({ path: ORDERS_PATH, signedInAs: ACCOUNTANT })
    expect(await screen.findByRole('table')).toBeInTheDocument()
    expect(h.pathname()).toBe(ORDERS_PATH)
  })
})
