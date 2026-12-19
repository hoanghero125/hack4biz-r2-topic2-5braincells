// Settings is a modal dialog over the screen the person is on: it opens from the gear, nothing navigates, and
// every change applies at once behind it.
import { fireEvent, screen, waitFor, within } from '@testing-library/react'
import { beforeAll, beforeEach, describe, expect, it } from 'vitest'
import { fixtureUsers } from '../../api/fixtures/data'
import { ACCOUNTANT, M1, dict, setup, type Harness } from '../../acceptance/harness'
import { installDialogPolyfill } from '../../acceptance/test/ui'
import { syncAppearance } from '../../appearance'
import { accountButton, pressAccountItem, queryAccountButton } from '../../acceptance/test/accountMenu'

beforeAll(installDialogPolyfill)

const t = dict.vi
const html = document.documentElement
const bankUser = fixtureUsers.find((u) => u.role === 'BANK_STAFF')!.userId
const OVERVIEW = `/merchants/${M1}/overview`

beforeEach(() => {
  localStorage.clear()
  window.matchMedia = ((q: string) => ({ media: q, matches: false, addEventListener() {}, removeEventListener() {} })) as unknown as typeof window.matchMedia
  syncAppearance()
})

async function openOverview(language: 'vi' | 'en' = 'vi') {
  const app = await setup({ path: OVERVIEW, signedInAs: ACCOUNTANT, language })
  await screen.findByRole('heading', { level: 1 })
  return app
}

// Settings is opened from the account menu; the focus comes back to the account button.
const gear = () => accountButton()

async function openSettings(app: Harness, language: 'vi' | 'en' = 'vi') {
  await pressAccountItem(app.user, dict[language].settings.open)
  return screen.findByRole('dialog', { name: dict[language].settings.title })
}

describe('the gear opens a dialog over the screen', () => {
  it('opens a modal dialog named Settings, does not navigate and keeps the screen behind mounted', async () => {
    const app = await openOverview()
    const heading = screen.getByRole('heading', { level: 1 })
    // Let the screen finish reading its data, so any later read is the dialog's doing.
    await screen.findAllByText(/\d ₫/, {}, { timeout: 3000 })
    await new Promise((r) => setTimeout(r, 300))
    const reads = app.calls.length
    const dialog = await openSettings(app)
    expect(app.pathname()).toBe(OVERVIEW)
    expect(heading).toBeInTheDocument()
    expect(heading.isConnected).toBe(true)
    // Nothing was read again for the screen behind.
    expect(app.calls.length).toBe(reads)
    expect(dialog).toHaveAttribute('open')
    expect(within(dialog).getByRole('button', { name: t.settings.close })).toBeInTheDocument()
  })

  it('closes with the close button, with Escape, and with a click on the backdrop, each time giving the focus back to the gear', async () => {
    const app = await openOverview()
    for (const how of ['button', 'escape', 'backdrop'] as const) {
      const dialog = await openSettings(app)
      if (how === 'button') await app.user.click(within(dialog).getByRole('button', { name: t.settings.close }))
      else if (how === 'escape') await app.user.keyboard('{Escape}')
      else await app.user.click(dialog)
      await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument())
      expect(gear()).toHaveFocus()
      expect(app.pathname()).toBe(OVERVIEW)
    }
  })

  it('does not close when a click lands inside the dialog', async () => {
    const app = await openOverview()
    const dialog = await openSettings(app)
    await app.user.click(within(dialog).getByRole('radiogroup', { name: t.settings.theme.label }))
    expect(screen.getByRole('dialog')).toBeInTheDocument()
  })

  it('does not close when the press began inside and was let go over the backdrop', async () => {
    const app = await openOverview()
    const dialog = await openSettings(app)
    // A drag from a control out to the backdrop ends in a click whose target is the dialog itself.
    fireEvent.pointerDown(within(dialog).getByRole('radiogroup', { name: t.settings.theme.label }))
    fireEvent.click(dialog)
    expect(screen.getByRole('dialog')).toBeInTheDocument()
    // A press and a release both on the backdrop still close it.
    fireEvent.pointerDown(dialog)
    fireEvent.click(dialog)
    await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument())
  })

  it('is in the bank staff bar too', async () => {
    const app = await setup({ path: '/bank', signedInAs: bankUser })
    await screen.findByRole('heading', { level: 1 })
    const dialog = await openSettings(app)
    expect(within(dialog).getByRole('radiogroup', { name: t.settings.theme.label })).toBeInTheDocument()
    expect(app.pathname()).toBe('/bank')
  })

  it('has no address of its own: /settings goes to the default screen', async () => {
    const app = await setup({ path: '/settings', signedInAs: ACCOUNTANT })
    await waitFor(() => expect(app.pathname()).toBe(OVERVIEW))
    const bank = await setup({ path: '/settings', signedInAs: bankUser })
    await waitFor(() => expect(bank.pathname()).toBe('/bank'))
  })

  it('sends a visitor who is not signed in to the chooser', async () => {
    const app = await setup({ path: '/settings' })
    await waitFor(() => expect(app.pathname()).toBe('/sign-in'))
  })
})

describe('the sections are vertical tabs', () => {
  it('lists Appearance and Language, marks the current one, and moves with the arrow keys, Home and End', async () => {
    const app = await openOverview()
    const dialog = await openSettings(app)
    const list = within(dialog).getByRole('tablist', { name: t.settings.sectionsLabel })
    expect(list).toHaveAttribute('aria-orientation', 'vertical')
    const [appearance, language] = within(list).getAllByRole('tab')
    expect(appearance).toHaveTextContent(t.settings.sections.appearance)
    expect(language).toHaveTextContent(t.settings.sections.language)
    expect(appearance).toHaveAttribute('aria-selected', 'true')
    expect(appearance).toHaveFocus()
    expect(within(dialog).getByRole('tabpanel')).toContainElement(within(dialog).getByRole('radiogroup', { name: t.settings.theme.label }))
    await app.user.keyboard('{ArrowDown}')
    expect(language).toHaveAttribute('aria-selected', 'true')
    expect(language).toHaveFocus()
    expect(within(dialog).getByRole('radiogroup', { name: t.settings.language.label })).toBeInTheDocument()
    expect(within(dialog).queryByRole('radiogroup', { name: t.settings.theme.label })).not.toBeInTheDocument()
    await app.user.keyboard('{ArrowUp}')
    expect(appearance).toHaveAttribute('aria-selected', 'true')
    await app.user.keyboard('{End}')
    expect(language).toHaveAttribute('aria-selected', 'true')
    await app.user.keyboard('{Home}')
    expect(appearance).toHaveAttribute('aria-selected', 'true')
  })
})

describe('the settings in the dialog', () => {
  it('has the three groups with their help lines tied by aria-describedby', async () => {
    const app = await openOverview()
    const dialog = await openSettings(app)
    expect(within(dialog).getByRole('radiogroup', { name: t.settings.theme.label })).toHaveAccessibleDescription(t.settings.theme.help)
    expect(within(dialog).getByRole('radiogroup', { name: t.settings.textSize.label })).toHaveAccessibleDescription(t.settings.textSize.help)
    await app.user.click(within(dialog).getByRole('tab', { name: t.settings.sections.language }))
    expect(within(dialog).getByRole('radiogroup', { name: t.settings.language.label })).toHaveAccessibleDescription(t.settings.language.help)
  })

  it('does not point to a header button in the language help', () => {
    for (const d of [dict.vi, dict.en]) expect(d.settings.language.help).not.toMatch(/VI \/ EN|header|đầu mỗi trang/i)
  })

  it('starts on System, Default and the language in use', async () => {
    const app = await openOverview()
    const dialog = await openSettings(app)
    expect(within(dialog).getByRole('radio', { name: t.settings.theme.options.system })).toBeChecked()
    expect(within(dialog).getByRole('radio', { name: t.settings.textSize.options.default })).toBeChecked()
    await app.user.click(within(dialog).getByRole('tab', { name: t.settings.sections.language }))
    expect(within(dialog).getByRole('radio', { name: t.common.language.vi })).toBeChecked()
  })

  it('moves colour mode with the arrow keys and applies it at once, behind the dialog', async () => {
    const app = await openOverview()
    const dialog = await openSettings(app)
    await app.user.click(within(dialog).getByRole('radio', { name: t.settings.theme.options.light }))
    expect(html.dataset.theme).toBe('light')
    await app.user.keyboard('{ArrowRight}')
    const dark = within(dialog).getByRole('radio', { name: t.settings.theme.options.dark })
    expect(dark).toBeChecked()
    expect(dark).toHaveFocus()
    expect(html.dataset.theme).toBe('dark')
    expect(localStorage.getItem('revia.theme')).toBe('dark')
  })

  it('moves text size with the arrow keys and shows a sample with a money figure', async () => {
    const app = await openOverview()
    const dialog = await openSettings(app)
    await app.user.click(within(dialog).getByRole('radio', { name: t.settings.textSize.options.default }))
    await app.user.keyboard('{ArrowRight}{ArrowRight}')
    expect(within(dialog).getByRole('radio', { name: t.settings.textSize.options.xlarge })).toBeChecked()
    expect(html.dataset.textSize).toBe('xlarge')
    expect(within(dialog).getByText(t.settings.textSize.sampleText)).toBeInTheDocument()
    expect(within(dialog).getByText(/12\.480\.000 ₫/)).toBeInTheDocument()
  })

  it('announces a change politely', async () => {
    const app = await openOverview()
    const dialog = await openSettings(app)
    await app.user.click(within(dialog).getByRole('radio', { name: t.settings.theme.options.dark }))
    const live = dialog.querySelector<HTMLElement>('[data-settings-live]')!
    expect(live).toHaveAttribute('aria-live', 'polite')
    await waitFor(() => expect(live).toHaveTextContent('Chế độ màu: Tối'))
  })

  it('changes the language of the screen behind and of the dialog itself, and names each language in its own language', async () => {
    const app = await openOverview()
    const dialog = await openSettings(app)
    await app.user.click(within(dialog).getByRole('tab', { name: t.settings.sections.language }))
    expect(within(dialog).getByRole('radio', { name: 'Tiếng Việt' })).toBeInTheDocument()
    await app.user.click(within(dialog).getByRole('radio', { name: 'English' }))
    expect(document.documentElement.lang).toBe('en')
    expect(localStorage.getItem('revia.language')).toBe('en')
    expect(screen.getByRole('dialog', { name: dict.en.settings.title })).toBeInTheDocument()
    expect(screen.getByRole('heading', { level: 1, name: dict.en.overview.title })).toBeInTheDocument()
    expect(screen.getByRole('tab', { name: dict.en.settings.sections.language })).toHaveAttribute('aria-selected', 'true')
  })

  it('resets colour mode and text size, and leaves the language', async () => {
    const app = await openOverview('en')
    const dialog = await openSettings(app, 'en')
    const e = dict.en.settings
    await app.user.click(within(dialog).getByRole('radio', { name: e.theme.options.dark }))
    await app.user.click(within(dialog).getByRole('radio', { name: e.textSize.options.large }))
    await app.user.click(within(dialog).getByRole('button', { name: e.reset.button }))
    expect(within(dialog).getByRole('radio', { name: e.theme.options.system })).toBeChecked()
    expect(within(dialog).getByRole('radio', { name: e.textSize.options.default })).toBeChecked()
    expect(html.dataset.theme).toBe('light')
    expect(html.dataset.textSize).toBe('default')
    expect(document.documentElement.lang).toBe('en')
  })

  it('survives signing out', async () => {
    const app = await openOverview()
    const dialog = await openSettings(app)
    await app.user.click(within(dialog).getByRole('radio', { name: t.settings.theme.options.dark }))
    await app.user.click(within(dialog).getByRole('radio', { name: t.settings.textSize.options.large }))
    await app.user.click(within(dialog).getByRole('button', { name: t.settings.close }))
    await pressAccountItem(app.user, t.shell.topBar.signOut)
    const ask = await screen.findByRole('dialog', { name: t.shell.signOutAsk.title })
    await app.user.click(within(ask).getByRole('button', { name: t.shell.signOutAsk.confirm }))
    await waitFor(() => expect(app.pathname()).toBe('/sign-in'))
    expect(localStorage.getItem('revia.theme')).toBe('dark')
    expect(localStorage.getItem('revia.textSize')).toBe('large')
    expect(html.dataset.theme).toBe('dark')
  })
})

describe('language control', () => {
  it('is not in the header of the merchant screens', async () => {
    await openOverview()
    expect(screen.queryByRole('button', { name: t.common.language.switchToEn })).not.toBeInTheDocument()
    expect(screen.queryByRole('group', { name: t.common.language.label })).not.toBeInTheDocument()
  })

  it('is not in the bank staff bar or its page', async () => {
    await setup({ path: '/bank', signedInAs: bankUser })
    await screen.findByRole('heading', { level: 1 })
    expect(screen.queryByRole('button', { name: t.common.language.switchToEn })).not.toBeInTheDocument()
    expect(screen.queryByRole('group', { name: t.common.language.label })).not.toBeInTheDocument()
  })

  it('is one quiet switch on the sign-in page, which has no gear', async () => {
    const app = await setup({ path: '/sign-in' })
    await screen.findByRole('heading', { name: t.signIn.title })
    expect(queryAccountButton()).toBeNull()
    const group = screen.getByRole('group', { name: t.common.language.label })
    expect(group).toHaveTextContent('Tiếng Việt')
    expect(group).toHaveTextContent('English')
    await app.user.click(within(group).getByRole('button', { name: t.common.language.switchToEn }))
    expect(await screen.findByRole('heading', { name: dict.en.signIn.title })).toBeInTheDocument()
    expect(document.documentElement.lang).toBe('en')
  })
})
