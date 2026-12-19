import { expect, test } from '@playwright/test'
import { LANGS, WIDTHS, dict, signInMerchant, switchLanguage, spill } from './helpers'

for (const width of WIDTHS) {
  for (const lang of LANGS) {
    test(`Side bar at ${width}x720 ${lang}: no entry wraps, one left edge, one height, no scrolling`, async ({ page }) => {
      await page.setViewportSize({ width, height: 720 })
      await signInMerchant(page)
      if (lang === 'en') await switchLanguage(page, 'en')
      const nav = page.getByRole('navigation', { name: dict[lang].shell.navigationLabel })
      // The entries of the screens; the gear in the foot block is a link too, and is checked apart.
      const links = nav.getByRole('group').getByRole('link')
      await expect(links).toHaveCount(6)
      const boxes = await links.evaluateAll((els) => els.map((el) => {
        const r = el.getBoundingClientRect()
        const label = el.querySelector('span.truncate') as HTMLElement
        return { h: r.height, x: r.x, truncated: label.scrollWidth > label.clientWidth, lines: label.getClientRects().length }
      }))
      for (const b of boxes) {
        expect(b.truncated).toBe(false)
        expect(b.lines).toBe(1)
        expect(b.h).toBe(boxes[0]!.h)
        expect(b.x).toBe(boxes[0]!.x)
      }
      const logo = (await nav.getByRole('img').boundingBox())!
      const heading = await nav.locator('[role="group"] > p').first().evaluate((el) => ({ x: el.getBoundingClientRect().x + parseFloat(getComputedStyle(el).paddingLeft) }))
      const avatar = (await nav.locator('[data-nav-foot] > span').boundingBox())!
      // the logo, the group headings, the icons and the foot start on one left edge
      const icon = (await links.first().locator('svg').boundingBox())!
      for (const x of [logo.x, heading.x, avatar.x]) expect(Math.abs(x - icon.x)).toBeLessThanOrEqual(4)
      expect(await nav.evaluate((el) => el.scrollHeight <= el.clientHeight)).toBe(true)
      expect(await spill(nav)).toEqual([])
    })
  }
}
