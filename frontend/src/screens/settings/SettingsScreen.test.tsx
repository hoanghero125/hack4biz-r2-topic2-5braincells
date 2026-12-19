// The Settings page: colour mode, text size, language and reset, as real radio groups that apply at once.
import { screen, waitFor, within } from '@testing-library/react'
import { beforeAll, beforeEach, describe, expect, it } from 'vitest'
import { fixtureUsers } from '../../api/fixtures/data'
import { ACCOUNTANT, dict, setup } from '../../acceptance/harness'
import { installDialogPolyfill } from '../../acceptance/test/ui'
import { syncAppearance } from '../../appearance'

beforeAll(installDialogPolyfill)

const t = dict.vi
const html = document.documentElement
const bankUser = fixtureUsers.find((u) => u.role === 'BANK_STAFF')!.userId

beforeEach(() => {
  localStorage.clear()
  window.matchMedia = ((q: string) => ({ media: q, matches: false, addEventListener() {}, removeEventListener() {} })) as unknown as typeof window.matchMedia
  syncAppearance()
})

async function open(language: 'vi' | 'en' = 'vi', user = ACCOUNTANT) {
  const app = await setup({ path: '/settings', signedInAs: user, language })
  await screen.findByRole('heading', { level: 1, name: dict[language].settings.title })
  return app
}

describe('Settings page', () => {
  it('has the page heading, a list of sections and three groups of choices', async () => {
    await open()
    expect(screen.getByRole('navigation', { name: t.settings.sectionsLabel })).toBeInTheDocument()
    for (const name of [t.settings.theme.label, t.settings.textSize.label, t.settings.language.label]) {
      expect(screen.getByRole('radiogroup', { name })).toBeInTheDocument()
    }
  })

  it('ties each group to its help line with aria-describedby', async () => {
    await open()
    const pairs: [string, string][] = [
      [t.settings.theme.label, t.settings.theme.help],
      [t.settings.textSize.label, t.settings.textSize.help],
      [t.settings.language.label, t.settings.language.help],
    ]
    for (const [name, help] of pairs) {
      expect(screen.getByRole('radiogroup', { name })).toHaveAccessibleDescription(help)
    }
  })

  it('starts on System, Default and the language in use', async () => {
    await open()
    expect(screen.getByRole('radio', { name: t.settings.theme.options.system })).toBeChecked()
    expect(screen.getByRole('radio', { name: t.settings.textSize.options.default })).toBeChecked()
    expect(screen.getByRole('radio', { name: t.common.language.vi })).toBeChecked()
  })

  it('moves colour mode with the arrow keys and applies it at once', async () => {
    const app = await open()
    const light = screen.getByRole('radio', { name: t.settings.theme.options.light })
    await app.user.click(light)
    expect(html.dataset.theme).toBe('light')
    await app.user.keyboard('{ArrowRight}')
    const dark = screen.getByRole('radio', { name: t.settings.theme.options.dark })
    expect(dark).toBeChecked()
    expect(dark).toHaveFocus()
    expect(html.dataset.theme).toBe('dark')
    expect(localStorage.getItem('revia.theme')).toBe('dark')
  })

  it('moves text size with the arrow keys and applies it at once', async () => {
    const app = await open()
    await app.user.click(screen.getByRole('radio', { name: t.settings.textSize.options.default }))
    await app.user.keyboard('{ArrowRight}{ArrowRight}')
    expect(screen.getByRole('radio', { name: t.settings.textSize.options.xlarge })).toBeChecked()
    expect(html.dataset.textSize).toBe('xlarge')
    expect(localStorage.getItem('revia.textSize')).toBe('xlarge')
  })

  it('shows a sample line with a money figure beside the text-size choice', async () => {
    await open()
    expect(screen.getByText(t.settings.textSize.sampleText)).toBeInTheDocument()
    expect(screen.getByText(/12\.480\.000 ₫/)).toBeInTheDocument()
  })

  it('announces a change politely', async () => {
    const app = await open()
    await app.user.click(screen.getByRole('radio', { name: t.settings.theme.options.dark }))
    const live = document.querySelector<HTMLElement>('[data-settings-live]')!
    expect(live).toHaveAttribute('aria-live', 'polite')
    await waitFor(() => expect(live).toHaveTextContent('Chế độ màu: Tối'))
  })

  it('keeps the language in step with the switch in the header, both ways', async () => {
    const app = await open()
    await app.user.click(screen.getByRole('radio', { name: t.common.language.en }))
    expect(screen.getByRole('heading', { level: 1 })).toHaveTextContent(dict.en.settings.title)
    expect(document.documentElement.lang).toBe('en')
    expect(localStorage.getItem('revia.language')).toBe('en')
    const toggle = screen.getByRole('button', { name: dict.en.common.language.switchToVi })
    await app.user.click(toggle)
    expect(screen.getByRole('radio', { name: t.common.language.vi })).toBeChecked()
    expect(screen.getByRole('heading', { level: 1 })).toHaveTextContent(t.settings.title)
  })

  it('names each language in its own language', async () => {
    await open('en')
    expect(screen.getByRole('radio', { name: 'Tiếng Việt' })).toBeInTheDocument()
    expect(screen.getByRole('radio', { name: 'English' })).toBeInTheDocument()
  })

  it('resets colour mode and text size, and leaves the language', async () => {
    const app = await open('en')
    await app.user.click(screen.getByRole('radio', { name: dict.en.settings.theme.options.dark }))
    await app.user.click(screen.getByRole('radio', { name: dict.en.settings.textSize.options.large }))
    await app.user.click(screen.getByRole('button', { name: dict.en.settings.reset.button }))
    expect(screen.getByRole('radio', { name: dict.en.settings.theme.options.system })).toBeChecked()
    expect(screen.getByRole('radio', { name: dict.en.settings.textSize.options.default })).toBeChecked()
    expect(screen.getByRole('radio', { name: 'English' })).toBeChecked()
    expect(html.dataset.theme).toBe('light')
    expect(html.dataset.textSize).toBe('default')
  })

  it('survives signing out', async () => {
    const app = await open()
    await app.user.click(screen.getByRole('radio', { name: t.settings.theme.options.dark }))
    await app.user.click(screen.getByRole('radio', { name: t.settings.textSize.options.large }))
    await app.user.click(screen.getByRole('button', { name: t.shell.topBar.signOut }))
    const dialog = await screen.findByRole('dialog', { name: t.shell.signOutAsk.title })
    await app.user.click(within(dialog).getByRole('button', { name: t.shell.signOutAsk.confirm }))
    await waitFor(() => expect(app.pathname()).toBe('/sign-in'))
    expect(localStorage.getItem('revia.theme')).toBe('dark')
    expect(localStorage.getItem('revia.textSize')).toBe('large')
    expect(html.dataset.theme).toBe('dark')
  })
})

describe('reaching Settings', () => {
  it('a gear button beside sign-out in the side bar opens it', async () => {
    const app = await setup({ path: '/merchants/FXT-MER-001/overview', signedInAs: ACCOUNTANT })
    await screen.findByRole('heading', { level: 1 })
    const nav = screen.getByRole('navigation', { name: t.shell.navigationLabel })
    await app.user.click(within(nav).getByRole('link', { name: t.settings.open }))
    await screen.findByRole('heading', { level: 1, name: t.settings.title })
    expect(app.pathname()).toBe('/settings')
    expect(screen.getByRole('navigation', { name: t.shell.navigationLabel })).toBeInTheDocument()
  })

  it('the back link returns to the page of the business it came from', async () => {
    const app = await setup({ path: '/merchants/FXT-MER-001/orders', signedInAs: ACCOUNTANT })
    await screen.findByRole('heading', { level: 1 })
    await app.user.click(screen.getByRole('link', { name: t.settings.open }))
    await screen.findByRole('heading', { level: 1, name: t.settings.title })
    await app.user.click(screen.getByRole('link', { name: t.settings.back }))
    await waitFor(() => expect(app.pathname()).toMatch(/^\/merchants\/[^/]+\/overview$/))
  })

  it('the bank staff bar has the gear and shows the page', async () => {
    const app = await setup({ path: '/bank', signedInAs: bankUser })
    await screen.findByRole('heading', { level: 1 })
    await app.user.click(screen.getByRole('link', { name: t.settings.open }))
    await screen.findByRole('heading', { level: 1, name: t.settings.title })
    expect(screen.getByRole('radiogroup', { name: t.settings.theme.label })).toBeInTheDocument()
    await app.user.click(screen.getByRole('link', { name: t.settings.back }))
    await waitFor(() => expect(app.pathname()).toBe('/bank'))
  })

  it('a visitor who is not signed in goes to the chooser', async () => {
    const app = await setup({ path: '/settings' })
    await waitFor(() => expect(app.pathname()).toBe('/sign-in'))
  })
})
