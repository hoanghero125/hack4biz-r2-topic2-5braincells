import { expect, test, type Page } from '@playwright/test'
import { LANGS, dict, followNavEntry, signInMerchant, switchLanguage } from './helpers'

// Each table that was reworked, at the widths a reader meets it: the page never scrolls sideways, nothing is cut,
// the identifying column is in view, money is whole and a label stays with its figure.
const WIDTHS = [390, 768, 1024, 1280, 1440]

const pageOverflow = (page: Page) => page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth)

for (const width of WIDTHS) {
  for (const lang of LANGS) {
    test.describe(`Measures at ${width} ${lang}`, () => {
      test.use({ viewport: { width, height: 800 } })

      test('owed and held money sit right after the name, whole, with the table scroll showing', async ({ page }) => {
        await signInMerchant(page)
        await followNavEntry(page, /^Phân tích kênh/)
        if (lang === 'en') await switchLanguage(page, 'en')
        const table = page.getByRole('table').first()
        await expect(table.getByRole('row').nth(1)).toBeVisible()
        expect(await pageOverflow(page), 'the page does not scroll sideways').toBeLessThanOrEqual(0)
        const c = dict[lang].channels.measures.columns
        const heads = await table.getByRole('columnheader').allTextContents()
        expect(heads[1]).toBe(c.owed)
        expect(heads[2]).toBe(c.held)
        const out = await table.evaluate((t) => {
          const box = t.parentElement!.getBoundingClientRect()
          const problems: string[] = []
          for (const row of t.querySelectorAll('tbody tr')) {
            const cells = [...row.children].slice(0, 3)
            // the name is in view; the owed and held cells lie wholly inside the box, chip included
            for (const [i, cell] of cells.entries()) {
              const r = cell.getBoundingClientRect()
              if (r.left < box.left - 1 || r.right > box.right + 1) problems.push(`column ${i} of "${row.children[0]!.textContent}" is out of view`)
              for (const inner of cell.querySelectorAll('*')) {
                const b = inner.getBoundingClientRect()
                if (b.width > 0 && (b.right > r.right + 1 || b.left < r.left - 1)) problems.push(`cut: ${inner.textContent}`)
              }
            }
            for (const cell of [cells[1]!, cells[2]!]) if (!/^\s*-?\d[\d.]* ₫/.test(cell.textContent ?? '')) problems.push(`money not whole: ${cell.textContent}`)
          }
          return problems
        })
        expect(out).toEqual([])
        // a table that scrolls says so with an edge on the side where more lies hidden
        const scrolls = await table.evaluate((t) => t.parentElement!.scrollWidth > t.parentElement!.clientWidth + 1)
        if (scrolls) {
          const image = await table.evaluate((t) => getComputedStyle(t.parentElement!).backgroundImage)
          expect(image).toContain('linear-gradient')
        }
      })
    })
  }
}
