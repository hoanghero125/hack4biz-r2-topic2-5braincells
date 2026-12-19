import AxeBuilder from '@axe-core/playwright'
import { expect, test } from '@playwright/test'
import { LANGS, dict, spill } from './helpers'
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

test.describe('the Settings page', () => {
  for (const width of [390, 1024, 1280, 1440]) {
    for (const lang of LANGS) {
      test(`at ${width} in ${lang}: heading, three groups, no sideways scroll`, async ({ page }) => {
        await page.setViewportSize({ width, height: 900 })
        await openScreen(page, 'settings', lang)
        const t = dict[lang].settings
        for (const name of [t.theme.label, t.textSize.label, t.language.label]) {
          await expect(page.getByRole('radiogroup', { name })).toBeVisible()
        }
        expect(await spill(page.locator('body'))).toEqual([])
      })
    }
  }

  test('colour mode and text size apply at once and stay after a reload', async ({ page }) => {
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
    await openScreen(page, 'settings', 'vi')
    await expect(page.locator('html')).toHaveAttribute('data-theme', 'light')
    await page.emulateMedia({ colorScheme: 'dark' })
    await expect(page.locator('html')).toHaveAttribute('data-theme', 'dark')
    expect(await page.evaluate(() => document.querySelector('meta[name="theme-color"]')!.getAttribute('content'))).not.toBe('#024a3f')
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
