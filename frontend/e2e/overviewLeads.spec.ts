import { expect, test, type Page } from '@playwright/test'
import { LANGS, WIDTHS, dict, signInMerchant, switchLanguage } from './helpers'

for (const width of WIDTHS) {
  for (const lang of LANGS) {
    test(`Overview at ${width}x720 ${lang}: the owed figure leads, and the figures and the first work rows are above the fold`, async ({ page }) => {
      await page.setViewportSize({ width, height: 720 })
      await signInMerchant(page)
      if (lang === 'en') await switchLanguage(page, 'en')
      const cards = dict[lang].overview.cards
      const owed = page.getByRole('article').filter({ has: page.getByRole('heading', { name: cards.owed.title }) })
      const figure = owed.getByRole('link').first()
      await expect(figure).toBeVisible()
      const sizeOf = (box: ReturnType<Page['locator']>) => box.evaluate((el) => parseFloat(getComputedStyle(el).fontSize))
      const other = page.getByRole('article').filter({ has: page.getByRole('heading', { name: cards.earned.title }) }).locator('.font-display')
      expect(await sizeOf(figure.locator('xpath=..'))).toBeGreaterThan(await sizeOf(other))
      const first = page.getByRole('row').nth(1)
      const box = (await first.boundingBox())!
      expect(box.y + box.height).toBeLessThanOrEqual(720)
      expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true)
    })
  }
}
