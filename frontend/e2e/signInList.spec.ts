import { expect, test } from '@playwright/test'
import { LANGS, WIDTHS, dict, switchLanguage, spill } from './helpers'

for (const width of WIDTHS) {
  for (const lang of LANGS) {
    test(`Sign-in at ${width} ${lang}: grouped, searchable, aligned and nothing cut`, async ({ page }) => {
      await page.setViewportSize({ width, height: 800 })
      await page.goto('/')
      await expect(page.getByRole('searchbox')).toBeFocused()
      if (lang === 'en') await switchLanguage(page, 'en')
      const s = dict[lang].signIn
      const search = page.getByRole('searchbox', { name: s.searchLabel })
      await expect(page.getByRole('heading', { level: 3 }).first()).toHaveText(s.bankGroup)
      // the logo and the title start on one left edge
      const logo = (await page.getByRole('img', { name: dict[lang].common.appName }).first().boundingBox())!
      const title = (await page.getByRole('heading', { level: 1 }).boundingBox())!
      expect(Math.abs(logo.x - title.x)).toBeLessThanOrEqual(2)
      await search.fill('zzz')
      await expect(page.getByText(s.noMatch.replace('{query}', 'zzz'))).toBeVisible()
      await search.fill('')
      expect(await spill(page.locator('main'))).toEqual([])
    })
  }
}
