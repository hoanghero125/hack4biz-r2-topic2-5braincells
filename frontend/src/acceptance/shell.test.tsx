import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeAll, describe, expect, it } from 'vitest'
import { ACCOUNTANT, M1, ORDERS_PATH, dict, merchantName, setup, user } from './harness'
import { VI, installDialogPolyfill, statusTexts } from './test/ui'
import { pressAccountItem } from './test/accountMenu'

beforeAll(installDialogPolyfill)

const t = dict.vi
const NOT_BUILT_PATH = `/merchants/${M1}/not-built-yet`

async function openOrders() {
  const h = await setup({ path: ORDERS_PATH, signedInAs: ACCOUNTANT })
  const nav = await screen.findByRole('navigation', { name: t.shell.navigationLabel })
  return { h, nav }
}

describe('AC-2 shell', () => {
  it('AC-2 has a navigation landmark named by the dictionary', async () => {
    const { nav } = await openOrders()
    expect(nav).toBeInTheDocument()
  })

  // Changed with the restyle (UI AC-2): the six product groups became the entries of the screens that exist.
  it('AC-2 the navigation shows Tổng quan and then Đơn hàng', async () => {
    const { nav } = await openOrders()
    const overview = within(nav).getByRole('link', { name: new RegExp(`^${VI.navOverview}`) })
    const orders = within(nav).getByRole('link', { name: new RegExp(`^${VI.navOrders}`) })
    expect(overview.compareDocumentPosition(orders) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy()
  })

  it('AC-2 the Orders item leads to the Orders screen', async () => {
    const { h, nav } = await openOrders()
    // leave Orders first so arriving back is a real navigation
    await h.user.click(within(nav).getByRole('link', { name: new RegExp(`^${VI.navOverview}`) }))
    await screen.findByRole('heading', { level: 1, name: VI.overviewTitle })
    const link = within(screen.getByRole('navigation', { name: t.shell.navigationLabel })).getByRole('link', {
      name: new RegExp(`^${VI.navOrders}`),
    })
    await h.user.click(link)
    expect(await screen.findByRole('heading', { name: t.orders.title })).toBeInTheDocument()
    expect(h.pathname()).toBe(ORDERS_PATH)
  })

  // Changed (UI AC-2): the four groups without a screen left the navigation; an address that is not built
  // still ends on the not-available page.
  it('AC-2 an address that is not built leads to the not-available page', async () => {
    const { h } = await openOrders()
    await h.go(NOT_BUILT_PATH)
    expect(await screen.findByRole('heading', { name: t.notAvailable.title })).toBeInTheDocument()
    expect(screen.getByText(t.notAvailable.body)).toBeInTheDocument()
    expect(screen.queryByRole('table')).not.toBeInTheDocument()
  })

  it('AC-2 the not-available page links back to the Orders list', async () => {
    const { h } = await openOrders()
    await h.go(NOT_BUILT_PATH)
    await screen.findByRole('heading', { name: t.notAvailable.title })
    await h.user.click(screen.getByRole('link', { name: t.notAvailable.backToOrders }))
    expect(await screen.findByRole('heading', { name: t.orders.title })).toBeInTheDocument()
  })

  // Changed (UI AC-2): the merchant, the user and the role moved from the top bar to the bottom of the sidebar.
  it('AC-2 the bottom of the sidebar shows the merchant name, the signed-in user and the role label', async () => {
    const { nav } = await openOrders()
    expect(nav.textContent).toContain(merchantName(M1))
    expect(nav.textContent).toContain(user(ACCOUNTANT).displayName)
    expect(nav.textContent).toContain(t.common.roles[user(ACCOUNTANT).role])
  })

  // Changed: the language is no longer switched in the header; Settings holds it (see the Settings dialog tests).
  it('AC-2 the language is chosen in Settings: no switch in the header, the account menu opens the dialog with both languages', async () => {
    await openOrders()
    const name = t.common.language.switchToEn
    const control = ['button', 'radio', 'tab', 'menuitem', 'link', 'option'].flatMap((role) => screen.queryAllByRole(role, { name }))
    expect(control).toHaveLength(0)
    await pressAccountItem(userEvent.setup(), t.settings.open)
    const dialog = await screen.findByRole('dialog', { name: t.settings.title })
    await userEvent.setup().click(within(dialog).getByRole('tab', { name: t.settings.sections.language }))
    expect(within(dialog).getAllByRole('radio').map((r) => r.getAttribute('value'))).toEqual(['vi', 'en'])
  })

  // Changed (UI AC-3): the AI banner bar became status pills; the texts are those of the new design.
  it('AC-2 the AI note says the assistant is off when GET /api/meta says so', async () => {
    const h = await setup({ path: ORDERS_PATH, signedInAs: ACCOUNTANT })
    await waitFor(() => expect(statusTexts()).toContain(VI.aiOff))
    expect(statusTexts()).toContain(VI.principle)
    await waitFor(() => expect(h.callsTo('GET', '/api/meta').length).toBeGreaterThan(0))
  })

  it('AC-2 the AI note also shows on the sign-in screen', async () => {
    await setup({ path: '/sign-in' })
    await waitFor(() => expect(statusTexts()).toContain(VI.principle))
    expect(statusTexts()).toContain(VI.aiOff)
  })

  it('AC-2 the shell has a main landmark holding the screen', async () => {
    await openOrders()
    const main = screen.getByRole('main')
    expect(within(main).getByRole('heading', { name: t.orders.title })).toBeInTheDocument()
  })
})
