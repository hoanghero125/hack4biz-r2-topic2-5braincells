// The side bar is grouped, each entry has an icon, the foot is one compact block.
import { screen, waitFor, within } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { BANK, MERCHANT_A, OWNER, TRADE_NAME_A, dict, openApp, signInViaChooser } from './test/contractApi'
import { BASE, OWNER_ID, buildCaseWorld } from './test/caseWorld'
import { navigation } from './test/ui'

const OVERVIEW = `/merchants/${MERCHANT_A}/overview`
const t = dict.vi

async function ready(language: 'vi' | 'en' = 'vi') {
  const app = await openApp({ path: OVERVIEW, signedInAs: OWNER, language })
  await screen.findByRole('heading', { level: 1 })
  return app
}

describe('the merchant side bar', () => {
  it('has three quiet groups, each named, holding the entries in the order money, act, analyse', async () => {
    await ready()
    const nav = within(navigation())
    const groups = nav.getAllByRole('group')
    expect(groups.map((g) => g.getAttribute('aria-labelledby') && document.getElementById(g.getAttribute('aria-labelledby')!)?.textContent)).toEqual([
      t.shell.navGroups.money,
      t.shell.navGroups.act,
      t.shell.navGroups.analyse,
    ])
    const names = groups.map((g) => within(g).getAllByRole('link').map((a) => a.getAttribute('href')!.split('/').pop()))
    expect(names).toEqual([['overview', 'orders', 'watching'], ['work', 'proposals'], ['channels']])
  })

  it('shows one icon beside each entry, hidden from assistive technology', async () => {
    await ready()
    // The entries of the screens; the gear in the foot block is a link too and is not one of them.
    const links = within(navigation()).getAllByRole('link').filter((a) => !a.closest('[data-nav-foot]'))
    expect(links).toHaveLength(6)
    for (const a of links) {
      const icons = a.querySelectorAll('svg')
      expect(icons, a.textContent ?? '').toHaveLength(1)
      expect(icons[0]!.getAttribute('aria-hidden')).toBe('true')
    }
  })

  it('keeps the full label as the accessible name of every entry, and marks only the open one as current', async () => {
    await ready()
    const nav = within(navigation())
    expect(nav.getByRole('link', { name: new RegExp(`^${t.shell.nav.proposals}`) })).toBeInTheDocument()
    expect(nav.getAllByRole('link').filter((a) => a.getAttribute('aria-current') === 'page')).toHaveLength(1)
  })

  it('shows the foot as one block: initials, the business on one line with its full name as a title, the role in the language shown', async () => {
    await ready()
    const nav = navigation()
    const foot = nav.querySelector('[data-nav-foot]') as HTMLElement
    expect(foot).not.toBeNull()
    const name = within(foot).getByText(TRADE_NAME_A)
    expect(name).toHaveAttribute('title', TRADE_NAME_A)
    expect(name.className).toContain('truncate')
    expect(within(foot).getByText(t.common.roles.MERCHANT_OWNER)).toBeInTheDocument()
    // The account name comes from the API in one language only, so it is not shown beside the role; it stays on the page for assistive technology.
    const hidden = foot.querySelector('.sr-only')
    expect(hidden?.textContent).toBe('Test Owner One')
    const out = within(foot).getByRole('button', { name: t.shell.topBar.signOut })
    expect(out).toHaveAttribute('title', t.shell.topBar.signOut)
  })

  it('shows the role in English when the language is English', async () => {
    await ready('en')
    const foot = navigation('en').querySelector('[data-nav-foot]') as HTMLElement
    expect(within(foot).getByText(dict.en.common.roles.MERCHANT_OWNER)).toBeInTheDocument()
    expect(within(foot).getByRole('button', { name: dict.en.shell.topBar.signOut })).toBeInTheDocument()
  })

  it('shows a count as one badge style, with the amber dot inside it', async () => {
    await openApp({ path: `${BASE}/proposals`, signedInAs: OWNER_ID, world: buildCaseWorld() })
    await screen.findByRole('heading', { level: 1 })
    await waitFor(() => expect(document.querySelectorAll('[data-count-badge]').length).toBeGreaterThan(0))
    for (const badge of document.querySelectorAll('[data-count-badge]')) {
      expect(badge.querySelector('[data-count-dot]')).not.toBeNull()
      expect(badge.className).toContain('rounded-full')
    }
  })
})

describe('the bank staff shell', () => {
  it('shows the same account block as the merchant side bar: initials, name, role, sign-out as an icon button', async () => {
    const app = await openApp({ path: '/sign-in' })
    await signInViaChooser(app, BANK)
    await waitFor(() => expect(app.pathname()).toBe('/bank'))
    const foot = (await waitFor(() => {
      const el = document.querySelector('[data-nav-foot]')
      expect(el).not.toBeNull()
      return el as HTMLElement
    })) as HTMLElement
    expect(within(foot).getByText('Test Bank Officer')).toBeInTheDocument()
    expect(within(foot).getByText(t.common.roles.BANK_STAFF)).toBeInTheDocument()
    expect(within(foot).getByRole('button', { name: t.shell.topBar.signOut })).toHaveAttribute('title', t.shell.topBar.signOut)
    expect(screen.getAllByRole('button', { name: t.shell.topBar.signOut })).toHaveLength(1)
  })
})
