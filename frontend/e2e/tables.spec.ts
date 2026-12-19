import { expect, test } from '@playwright/test'
import { FIXTURE_IDS } from '../src/api/fixtures/data'
import { LANGS, dict, followNavEntry, signInMerchant, switchLanguage } from './helpers'

// The Orders table keeps its width when the detail panel opens, and the channel table fits without scrolling.
const WIDTHS = [1280, 1440]

for (const width of WIDTHS) {
  for (const lang of LANGS) {
    test.describe(`tables at ${width} ${lang}`, () => {
      test.use({ viewport: { width, height: 800 } })

      test('Orders: the open panel lies over the table, which keeps its width, its rows and its highlight', async ({ page }) => {
        await signInMerchant(page)
        await followNavEntry(page, /^Đơn hàng/)
        if (lang === 'en') await switchLanguage(page, 'en')
        const region = page.getByRole('region', { name: dict[lang].orders.table.caption })
        await expect(region.getByRole('row')).not.toHaveCount(1)
        const before = await region.boundingBox()
        const id = FIXTURE_IDS.largeAmountLongCodesOrderId
        const row = region.getByRole('row').filter({ hasText: id })
        await row.getByRole('cell').nth(1).click()
        const panel = page.getByRole('complementary')
        await expect(panel).toBeVisible()
        const after = await region.boundingBox()
        expect(after!.width, 'the table is as wide as without the panel').toBe(before!.width)
        // the panel sits inside the table frame, on its right edge
        const p = (await panel.boundingBox())!
        expect(Math.round(p.x + p.width)).toBeLessThanOrEqual(Math.round(after!.x + after!.width))
        // the highlight covers the whole row, and the id, the date and the amounts to the left of the panel are not cut
        const cells = await row.getByRole('cell').evaluateAll((tds) => tds.map((td) => getComputedStyle(td.parentElement!).backgroundColor))
        expect(new Set(cells).size).toBe(1)
        const cut = await region.evaluate((el, panelLeft) => {
          const out: string[] = []
          for (const td of el.querySelectorAll('tbody tr:nth-child(1) td')) {
            const r = td.getBoundingClientRect()
            if (r.right <= panelLeft && td.scrollWidth > td.clientWidth + 1) out.push(td.textContent ?? '')
          }
          return out
        }, p.x)
        expect(cut).toEqual([])
      })

      test('Channels: no column is cut and the rows are even', async ({ page }) => {
        await signInMerchant(page)
        await followNavEntry(page, /^Phân tích kênh/)
        if (lang === 'en') await switchLanguage(page, 'en')
        const table = page.getByRole('table').first()
        await expect(table.getByRole('row').nth(1)).toBeVisible()
        const region = page.getByRole('region').filter({ has: table })
        const [client, scroll] = await region.first().evaluate((el) => [el.clientWidth, el.scrollWidth])
        expect(scroll, 'the table needs no sideways scroll').toBeLessThanOrEqual(client!)
        // "23/23 100%" is one line in every row
        const wrapped = await table.locator('tbody td').evaluateAll((tds) =>
          tds
            .filter((td) => /^\s*\d+\/\d+/.test(td.textContent ?? ''))
            .filter((td) => {
              const range = document.createRange()
              range.selectNodeContents(td)
              const tops = new Set([...range.getClientRects()].map((r) => Math.round(r.top / 4)))
              return tops.size > 1
            })
            .map((td) => td.textContent),
        )
        expect(wrapped).toEqual([])
      })
    })
  }
}
