// Signing out asks first: a modal question whose first focus is "Stay", so Enter never signs out by accident.
import { screen, waitFor, within } from '@testing-library/react'
import { beforeAll, describe, expect, it } from 'vitest'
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
})
