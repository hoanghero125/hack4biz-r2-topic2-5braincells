import { expect, test, type Page } from '@playwright/test'
import { LANGS, WIDTHS, dict, signInMerchant, switchLanguage } from './helpers'

for (const width of WIDTHS) {
  for (const lang of LANGS) {
    test(`Overview at ${width}x720 ${lang}: the owed figure leads, and the figures and the orders by state are above the fold, with the payout calendar beside them where there is room`, async ({ page }) => {
      await page.setViewportSize({ width, height: 720 })
      await signInMerchant(page)
      if (lang === 'en') await switchLanguage(page, 'en')
      const cards = dict[lang].overview.cards
      const owed = page.getByRole('article').filter({ has: page.getByRole('heading', { name: cards.owed.title }) })
      const figure = owed.locator('.font-display').first()
      await expect(figure).toBeVisible()
      const sizeOf = (box: ReturnType<Page['locator']>) => box.evaluate((el) => parseFloat(getComputedStyle(el).fontSize))
      const other = page.getByRole('article').filter({ has: page.getByRole('heading', { name: cards.earned.title }) }).locator('.font-display')
      expect(await sizeOf(figure)).toBeGreaterThan(await sizeOf(other))
      // The orders by state and the payout calendar share one frame under the figures; side by side from 1260 px.
      const states = page.getByRole('heading', { name: dict[lang].overview.state.title })
      const calendar = page.getByRole('heading', { name: dict[lang].overview.calendar.title })
      const bottom = async (el: ReturnType<Page['locator']>) => {
        const box = (await el.boundingBox())!
        return box.y + box.height
      }
      expect(await bottom(states)).toBeLessThanOrEqual(720)
      if (width >= 1260) {
        expect(await bottom(calendar)).toBeLessThanOrEqual(720)
        expect(Math.abs((await states.boundingBox())!.y - (await calendar.boundingBox())!.y)).toBeLessThanOrEqual(2)
      }
      await expect(page.getByRole('heading', { name: dict[lang].work.title })).toHaveCount(0)
      expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true)
    })
  }
}
