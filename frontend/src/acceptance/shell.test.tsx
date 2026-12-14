import { screen, waitFor, within } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { ACCOUNTANT, M1, ORDERS_PATH, dict, merchantName, setup, user } from './harness'

const t = dict.vi
const GROUPS = [
  t.shell.nav.dataIntake,
  t.shell.nav.forecastAndOrders,
  t.shell.nav.matching,
  t.shell.nav.causeInvestigation,
  t.shell.nav.proposalsAndApprovals,
  t.shell.nav.channelAnalysis,
]
const OTHER_GROUPS = GROUPS.filter((g) => g !== t.shell.nav.forecastAndOrders)

async function openOrders() {
  const h = await setup({ path: ORDERS_PATH, signedInAs: ACCOUNTANT })
  const nav = await screen.findByRole('navigation', { name: t.shell.navigationLabel })
  return { h, nav }
}

function clickable(nav: HTMLElement, label: string): HTMLElement {
  const text = within(nav).getByText(label)
  return (text.closest('a, button, [role="link"], [role="button"], [role="menuitem"]') as HTMLElement | null) ?? text
}

describe('AC-2 shell', () => {
  it('AC-2 has a navigation landmark named by the dictionary', async () => {
    const { nav } = await openOrders()
    expect(nav).toBeInTheDocument()
  })

  it('AC-2 the navigation shows the six groups in the agreed order', async () => {
    const { nav } = await openOrders()
    const found = GROUPS.map((g) => within(nav).getByText(g))
    for (let i = 1; i < found.length; i += 1) {
      const before = found[i - 1] as HTMLElement
      const after = found[i] as HTMLElement
      expect(
        before.compareDocumentPosition(after) & Node.DOCUMENT_POSITION_FOLLOWING,
        `${GROUPS[i - 1]} must come before ${GROUPS[i]}`,
      ).toBeTruthy()
    }
    expect(GROUPS).toEqual([
      'Nạp dữ liệu',
      'Dự báo và đơn hàng',
      'Đối chiếu',
      'Điều tra nguyên nhân',
      'Đề xuất và phê duyệt',
      'Phân tích kênh',
    ])
  })

  it('AC-2 the Orders item leads to the Orders screen', async () => {
    const { h, nav } = await openOrders()
    // leave Orders first so arriving back is a real navigation
    await h.user.click(clickable(nav, OTHER_GROUPS[0] as string))
    await screen.findByRole('heading', { name: t.notAvailable.title })
    const link = within(screen.getByRole('navigation', { name: t.shell.navigationLabel })).getByRole('link', {
      name: t.shell.navItems.orders,
    })
    await h.user.click(link)
    expect(await screen.findByRole('heading', { name: t.orders.title })).toBeInTheDocument()
    expect(h.pathname()).toBe(ORDERS_PATH)
  })

  for (const group of OTHER_GROUPS) {
    it(`AC-2 the group "${group}" leads to the not-available page`, async () => {
      const { h, nav } = await openOrders()
      await h.user.click(clickable(nav, group))
      expect(await screen.findByRole('heading', { name: t.notAvailable.title })).toBeInTheDocument()
      expect(screen.getByText(t.notAvailable.body)).toBeInTheDocument()
      expect(screen.queryByRole('table')).not.toBeInTheDocument()
    })
  }

  it('AC-2 the not-available page links back to the Orders list', async () => {
    const { h, nav } = await openOrders()
    await h.user.click(clickable(nav, OTHER_GROUPS[1] as string))
    await screen.findByRole('heading', { name: t.notAvailable.title })
    await h.user.click(screen.getByRole('link', { name: t.notAvailable.backToOrders }))
    expect(await screen.findByRole('heading', { name: t.orders.title })).toBeInTheDocument()
  })

  it('AC-2 the top bar shows the merchant name, the signed-in user and the role label', async () => {
    await openOrders()
    const bar = screen.getByRole('banner')
    expect(bar.textContent).toContain(merchantName(M1))
    expect(bar.textContent).toContain(user(ACCOUNTANT).displayName)
    expect(bar.textContent).toContain(t.common.roles[user(ACCOUNTANT).role])
  })

  it('AC-2 the top bar has a language switch', async () => {
    await openOrders()
    const bar = screen.getByRole('banner')
    const name = t.common.language.switchToEn
    const control = ['button', 'radio', 'tab', 'menuitem', 'link', 'option']
      .flatMap((role) => within(bar).queryAllByRole(role, { name }))
    expect(control.length).toBeGreaterThan(0)
  })

  it('AC-2 the AI banner says the assistant is not available when GET /api/meta says so', async () => {
    const h = await setup({ path: ORDERS_PATH, signedInAs: ACCOUNTANT })
    expect(await screen.findByText(t.shell.aiBanner.unavailable, { exact: false })).toBeInTheDocument()
    expect(screen.queryByText(t.shell.aiBanner.available)).not.toBeInTheDocument()
    await waitFor(() => expect(h.callsTo('GET', '/api/meta').length).toBeGreaterThan(0))
  })

  it('AC-2 the AI banner also shows on the sign-in screen', async () => {
    await setup({ path: '/sign-in' })
    expect(await screen.findByText(t.shell.aiBanner.unavailable, { exact: false })).toBeInTheDocument()
  })

  it('AC-2 the shell has a main landmark holding the screen', async () => {
    await openOrders()
    const main = screen.getByRole('main')
    expect(within(main).getByRole('heading', { name: t.orders.title })).toBeInTheDocument()
  })
})
