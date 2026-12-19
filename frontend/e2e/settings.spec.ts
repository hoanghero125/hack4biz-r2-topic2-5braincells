import AxeBuilder from '@axe-core/playwright'
import { expect, test, type Page } from '@playwright/test'
import { LANGS, accountButton, dict, pressAccountItem } from './helpers'
import { SCREENS, openScreen, storeAppearance, type Screen } from './screens'

const TAGS = ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa']
const WIDE = SCREENS.filter((s) => s !== 'signOut')

/** How far the page, or the content area that scrolls inside it, runs past its own width (tables scroll in their own boxes). */
async function sidewaysOverflow(page: import('@playwright/test').Page) {
  return page.evaluate(() => {
    const main = document.querySelector('main')
    const inner = main ? main.scrollWidth - main.clientWidth : 0
    return Math.max(document.documentElement.scrollWidth - window.innerWidth, inner)
  })
}

/** What the dialog holds back: it must sit inside the window, show its title and close button, and keep its content inside its own box. */
async function dialogFits(page: Page) {
  const dialog = page.locator('dialog[open]')
  const box = (await dialog.boundingBox())!
  const view = page.viewportSize()!
  expect(box.x, 'left edge').toBeGreaterThanOrEqual(-0.5)
  expect(box.y, 'top edge').toBeGreaterThanOrEqual(-0.5)
  expect(box.x + box.width, 'right edge').toBeLessThanOrEqual(view.width + 0.5)
  expect(box.y + box.height, 'bottom edge').toBeLessThanOrEqual(view.height + 0.5)
  await expect(dialog.getByRole('heading', { name: /./ }).first()).toBeInViewport()
  await expect(dialog.getByRole('button', { name: /^(Đóng cài đặt|Close settings)$/ })).toBeInViewport()
  return dialog.evaluate((el) => {
    const panel = el.querySelector<HTMLElement>('[role="tabpanel"]')!
    const right = panel.getBoundingClientRect().right
    const out: string[] = []
    if (panel.scrollWidth > panel.clientWidth + 1) out.push('the panel scrolls sideways')
    for (const child of panel.querySelectorAll('*')) {
      const r = child.getBoundingClientRect()
      if (r.width === 0 || r.height === 0) continue
      if (child.closest('.sr-only')) continue
      if (r.right > right + 1) out.push(`${(child.textContent ?? '').trim().slice(0, 30)} ends ${Math.round(r.right)} > ${Math.round(right)}`)
    }
    return out
  })
}

test.describe('the Settings dialog', () => {
  for (const [width, height] of [[390, 844], [1024, 768], [1280, 720], [1440, 900]] as const) {
    for (const lang of LANGS) {
      for (const theme of ['light', 'dark'] as const) {
        for (const size of ['default', 'xlarge'] as const) {
          test(`at ${width}x${height}, ${theme}, ${size}, ${lang}: opens over the screen, fits, nothing clipped`, async ({ page }) => {
            await page.setViewportSize({ width, height })
            await storeAppearance(page, theme, size)
            await openScreen(page, 'settings', lang)
            const t = dict[lang].settings
            const dialog = page.locator('dialog[open]')
            expect(page.url()).toMatch(/\/overview$/)
            expect(await dialogFits(page)).toEqual([])
            await expect(dialog.getByRole('radiogroup', { name: t.theme.label })).toBeVisible()
            await dialog.getByRole('tab', { name: t.sections.language }).click()
            await expect(dialog.getByRole('radiogroup', { name: t.language.label })).toBeVisible()
            await dialog.getByRole('tab', { name: t.sections.appearance }).click()
            // The last thing of the section is reached by scrolling inside the dialog, not by the page.
            await dialog.getByRole('button', { name: t.reset.button }).scrollIntoViewIfNeeded()
            await expect(dialog.getByRole('button', { name: t.reset.button })).toBeInViewport()
            expect(await dialogFits(page)).toEqual([])
            expect(await sidewaysOverflow(page)).toBeLessThanOrEqual(0)
          })
        }
      }
    }
  }

  test('the screen behind stays where it is: same address, same heading, nothing reloaded', async ({ page }) => {
    await openScreen(page, 'overview', 'vi')
    const before = page.url()
    await page.evaluate(() => ((window as unknown as { __kept: boolean }).__kept = true))
    await pressAccountItem(page, dict.vi.settings.open)
    await expect(page.locator('dialog[open]')).toBeVisible()
    expect(page.url()).toBe(before)
    expect(await page.evaluate(() => (window as unknown as { __kept?: boolean }).__kept)).toBe(true)
    await expect(page.getByRole('heading', { level: 1, name: dict.vi.overview.title })).toBeAttached()
  })

  test('Escape, the close button and a click on the backdrop close it and the focus goes back to the account button', async ({ page }) => {
    await page.setViewportSize({ width: 1280, height: 800 })
    await openScreen(page, 'overview', 'vi')
    const account = accountButton(page)
    const open = () => pressAccountItem(page, dict.vi.settings.open)
    const dialog = page.locator('dialog[open]')
    await open()
    await page.keyboard.press('Escape')
    await expect(dialog).toHaveCount(0)
    await expect(account).toBeFocused()
    await open()
    await dialog.getByRole('button', { name: dict.vi.settings.close }).click()
    await expect(dialog).toHaveCount(0)
    await expect(account).toBeFocused()
    await open()
    await page.mouse.click(10, 10)
    await expect(dialog).toHaveCount(0)
    await expect(account).toBeFocused()
  })

  test('colour mode and text size apply at once behind the dialog and stay after a reload', async ({ page }) => {
    await openScreen(page, 'settings', 'vi')
    const t = dict.vi.settings
    await page.getByRole('radio', { name: t.theme.options.dark }).check({ force: true })
    await page.getByRole('radio', { name: t.textSize.options.xlarge }).check({ force: true })
    const html = page.locator('html')
    await expect(html).toHaveAttribute('data-theme', 'dark')
    await expect(html).toHaveAttribute('data-text-size', 'xlarge')
    expect(await page.evaluate(() => getComputedStyle(document.documentElement).fontSize)).toBe('20px')
    // The fixture session lives in memory, so a reload ends at the chooser: it honours the settings too.
    await page.reload()
    await expect(html).toHaveAttribute('data-theme', 'dark')
    await expect(html).toHaveAttribute('data-text-size', 'xlarge')
    expect(await page.evaluate(() => [localStorage.getItem('revia.theme'), localStorage.getItem('revia.textSize')])).toEqual(['dark', 'xlarge'])
  })

  test('System follows the device while the page is open', async ({ page }) => {
    await page.emulateMedia({ colorScheme: 'light' })
    await openScreen(page, 'overview', 'vi')
    await expect(page.locator('html')).toHaveAttribute('data-theme', 'light')
    await page.emulateMedia({ colorScheme: 'dark' })
    await expect(page.locator('html')).toHaveAttribute('data-theme', 'dark')
    expect(await page.evaluate(() => document.querySelector('meta[name="theme-color"]')!.getAttribute('content'))).not.toBe('#024a3f')
  })

  test('the language is chosen here, and the dialog and the screen change together', async ({ page }) => {
    await openScreen(page, 'settings', 'vi')
    const dialog = page.locator('dialog[open]')
    await dialog.getByRole('tab', { name: dict.vi.settings.sections.language }).click()
    await dialog.getByRole('radio', { name: 'English' }).check({ force: true })
    await expect(page.getByRole('dialog', { name: dict.en.settings.title })).toBeVisible()
    await expect(page.getByRole('heading', { level: 1, name: dict.en.overview.title })).toBeVisible()
    await expect(page.locator('html')).toHaveAttribute('lang', 'en')
  })
})

test.describe('no flash of the wrong theme', () => {
  test('the first paint is already dark when dark is stored, before the app has started', async ({ page }) => {
    await storeAppearance(page, 'dark', 'default')
    // Hold the app script back so only the page and the script in its head have run.
    await page.route('**/src/main.tsx*', async (route) => {
      await new Promise((r) => setTimeout(r, 1500))
      await route.continue()
    })
    await page.goto('/', { waitUntil: 'commit' })
    await page.waitForFunction(() => document.body !== null && document.readyState !== 'loading', null, { timeout: 5000 })
    const early = await page.evaluate(() => ({
      theme: document.documentElement.dataset.theme,
      bg: getComputedStyle(document.documentElement).backgroundColor,
      scheme: getComputedStyle(document.documentElement).colorScheme,
      rootEmpty: document.getElementById('root')!.childElementCount === 0,
    }))
    expect(early.rootEmpty, 'the app had not rendered yet').toBe(true)
    expect(early.theme).toBe('dark')
    expect(early.bg).toBe('rgb(13, 21, 18)')
    expect(early.scheme).toBe('dark')
  })
})

for (const theme of ['light', 'dark'] as const) {
  test.describe(`axe on every screen, ${theme}`, () => {
    test.use({ viewport: { width: 1280, height: 800 } })
    for (const screen of SCREENS) {
      for (const lang of LANGS) {
        test(`${screen} in ${lang}`, async ({ page }) => {
          await storeAppearance(page, theme, 'default')
          await openScreen(page, screen as Screen, lang)
          await expect(page.locator('html')).toHaveAttribute('data-theme', theme)
          const result = await new AxeBuilder({ page }).withTags(TAGS).analyze()
          const summary = result.violations.map((v) => `${v.id}: ${v.nodes.map((n) => n.target.join(' ')).slice(0, 4).join(' | ')}`)
          expect(summary).toEqual([])
        })
      }
    }
  })
}

test.describe('Extra large text', () => {
  for (const width of [1280, 1440]) {
    for (const screen of WIDE) {
      test(`${screen} at ${width}: no sideways scroll of the page`, async ({ page }) => {
        await page.setViewportSize({ width, height: 800 })
        await storeAppearance(page, 'light', 'xlarge')
        await openScreen(page, screen, 'vi')
        await expect(page.locator('html')).toHaveAttribute('data-text-size', 'xlarge')
        expect(await sidewaysOverflow(page)).toBeLessThanOrEqual(0)
      })
    }
  }
})
