// Signing out asks first: a modal question whose first focus is "Stay", so Enter never signs out by accident.
import { screen, waitFor, within } from '@testing-library/react'
import { afterEach, beforeAll, describe, expect, it } from 'vitest'
import { BANK, MERCHANT_A, OWNER, dict, openApp, signInViaChooser } from './test/contractApi'
import { installDialogPolyfill, navigation } from './test/ui'

beforeAll(installDialogPolyfill)

const OVERVIEW = `/merchants/${MERCHANT_A}/overview`

async function ready(language: 'vi' | 'en' = 'vi') {
  const app = await openApp({ path: OVERVIEW, signedInAs: OWNER, language })
  await screen.findByRole('heading', { level: 1 })
  const t = dict[language]
  const button = within(navigation(language)).getByRole('button', { name: t.shell.topBar.signOut })
  return { app, t, button }
}

describe('sign-out confirmation', () => {
  it('asks first, names the choices, puts the focus on "Stay" and signs nobody out yet', async () => {
    const { app, t, button } = await ready()
    await app.user.click(button)
    const dialog = await screen.findByRole('dialog', { name: t.shell.signOutAsk.title })
    expect(t.shell.signOutAsk.title).toBe('Đăng xuất khỏi REVIA?')
    expect(within(dialog).getByRole('button', { name: 'Ở lại' })).toHaveFocus()
    expect(within(dialog).getByRole('button', { name: 'Đăng xuất' })).toBeInTheDocument()
    expect(app.callsTo('DELETE', '/api/session')).toHaveLength(0)
  })

  it('"Stay" closes the question, gives the focus back to the sign-out button and signs nobody out', async () => {
    const { app, t, button } = await ready()
    await app.user.click(button)
    const dialog = await screen.findByRole('dialog', { name: t.shell.signOutAsk.title })
    await app.user.click(within(dialog).getByRole('button', { name: t.shell.signOutAsk.stay }))
    await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument())
    expect(button).toHaveFocus()
    expect(app.callsTo('DELETE', '/api/session')).toHaveLength(0)
    expect(app.pathname()).toBe(OVERVIEW)
  })

  it('"Sign out" signs out and returns to the chooser', async () => {
    const { app, t, button } = await ready()
    await app.user.click(button)
    const dialog = await screen.findByRole('dialog', { name: t.shell.signOutAsk.title })
    await app.user.click(within(dialog).getByRole('button', { name: t.shell.signOutAsk.confirm }))
    await waitFor(() => expect(app.callsTo('DELETE', '/api/session')).toHaveLength(1))
    await waitFor(() => expect(app.pathname()).toBe('/sign-in'))
  })

  it('reads in English when the language is English', async () => {
    const { app, t, button } = await ready('en')
    await app.user.click(button)
    const dialog = await screen.findByRole('dialog', { name: 'Sign out of REVIA?' })
    expect(within(dialog).getByRole('button', { name: 'Stay' })).toBeInTheDocument()
    expect(within(dialog).getByRole('button', { name: t.shell.topBar.signOut })).toBeInTheDocument()
  })

  it('asks in the bank bar too', async () => {
    const app = await openApp({ path: '/sign-in' })
    await signInViaChooser(app, BANK)
    await waitFor(() => expect(app.pathname()).toBe('/bank'))
    const t = dict.vi
    await app.user.click(await screen.findByRole('button', { name: t.shell.topBar.signOut }))
    const dialog = await screen.findByRole('dialog', { name: t.shell.signOutAsk.title })
    expect(within(dialog).getByRole('button', { name: t.shell.signOutAsk.stay })).toHaveFocus()
    expect(app.callsTo('DELETE', '/api/session')).toHaveLength(0)
  })

  describe('in the menu drawer below 1024 px', () => {
    const real = window.matchMedia
    afterEach(() => {
      window.matchMedia = real
    })
    // A window 768 px wide: every "max-width" query at or above that width holds.
    const at768 = () => {
      window.matchMedia = ((q: string) => ({
        matches: Number(/max-width:\s*([\d.]+)px/.exec(q)?.[1] ?? 0) >= 768,
        media: q,
        addEventListener: () => undefined,
        removeEventListener: () => undefined,
      })) as unknown as typeof window.matchMedia
    }

    async function inDrawer() {
      at768()
      const app = await openApp({ path: OVERVIEW, signedInAs: OWNER })
      await screen.findByRole('heading', { level: 1 })
      const t = dict.vi
      await app.user.click(screen.getByRole('button', { name: t.shell.openMenu }))
      const drawer = await screen.findByRole('dialog', { name: t.shell.navigationLabel })
      const button = within(drawer).getByRole('button', { name: t.shell.topBar.signOut })
      await app.user.click(button)
      const dialog = await screen.findByRole('dialog', { name: t.shell.signOutAsk.title })
      return { app, t, button, dialog }
    }

    it('Escape closes the question only: the menu stays open and the focus is on the sign-out button', async () => {
      const { app, t, button } = await inDrawer()
      await app.user.keyboard('{Escape}')
      await waitFor(() => expect(screen.queryByRole('dialog', { name: t.shell.signOutAsk.title })).not.toBeInTheDocument())
      expect(screen.getByRole('dialog', { name: t.shell.navigationLabel })).toBeInTheDocument()
      expect(button).toHaveFocus()
    })

    it('Tab is the dialog\'s own: from "Stay" to "Sign out", round to "Stay" again, and back with Shift', async () => {
      const { app, t, dialog } = await inDrawer()
      expect(within(dialog).getByRole('button', { name: t.shell.signOutAsk.stay })).toHaveFocus()
      await app.user.tab()
      expect(within(dialog).getByRole('button', { name: t.shell.signOutAsk.confirm })).toHaveFocus()
      await app.user.tab()
      expect(within(dialog).getByRole('button', { name: t.shell.signOutAsk.stay })).toHaveFocus()
      await app.user.tab({ shift: true })
      expect(within(dialog).getByRole('button', { name: t.shell.signOutAsk.confirm })).toHaveFocus()
    })
  })
})
