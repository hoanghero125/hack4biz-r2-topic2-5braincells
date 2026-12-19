import AxeBuilder from '@axe-core/playwright'
import { expect, test } from '@playwright/test'
import { LANGS, SIZES, SURFACES, dict, openSurface } from './helpers'

const RULES = ['button-name', 'link-name', 'label', 'select-name', 'color-contrast', 'th-has-data-cells']

for (const size of SIZES) {
  for (const lang of LANGS) {
    for (const surface of SURFACES) {
      test.describe(`AC-9 ${size.name} ${lang} ${surface}`, () => {
        test.use({ viewport: { width: size.width, height: size.height } })

        test('AC-9 every control has a name, contrast passes, table headers have data cells', async ({ page }) => {
          await openSurface(page, surface, lang)
          const result = await new AxeBuilder({ page }).withRules(RULES).analyze()
          const summary = result.violations.map((v) => `${v.id}: ${v.nodes.map((n) => n.target.join(' ')).slice(0, 5).join(' | ')}`)
          expect(summary).toEqual([])
        })

        test('AC-9 focus is visible on every element reached with Tab', async ({ page }) => {
          await openSurface(page, surface, lang)
          await page.locator('body').click({ position: { x: 1, y: 1 } })
          const seen: string[] = []
          const hidden: string[] = []
          for (let i = 0; i < 12; i += 1) {
            await page.keyboard.press('Tab')
            const info = await page.evaluate(() => {
              const el = document.activeElement
              if (!el || el === document.body) return null
              const cs = getComputedStyle(el)
              const outline = cs.outlineStyle !== 'none' && parseFloat(cs.outlineWidth) > 0
              const shadow = cs.boxShadow !== 'none'
              const label = `<${el.tagName.toLowerCase()}> ${(el.getAttribute('aria-label') ?? el.textContent ?? '').trim().slice(0, 30)}`
              return { label, visible: outline || shadow }
            })
            if (!info) continue
            seen.push(info.label)
            if (!info.visible) hidden.push(info.label)
          }
          expect(seen.length, 'Tab reaches focusable elements').toBeGreaterThanOrEqual(3)
          expect(hidden, 'focused elements without an outline or shadow').toEqual([])
        })

        if (surface === 'bank') {
          test('API AC-4 the bank page has no accessibility violations (WCAG 2.2 AA rule set) and a heading and a main landmark', async ({ page }) => {
            await openSurface(page, surface, lang)
            const result = await new AxeBuilder({ page }).withTags(['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa']).analyze()
            const summary = result.violations.map((v) => `${v.id}: ${v.nodes.map((n) => n.target.join(' ')).slice(0, 5).join(' | ')}`)
            expect(summary).toEqual([])
            await expect(page.getByRole('main')).toHaveCount(1)
            await expect(page.getByRole('heading', { level: 1 })).toHaveCount(1)
          })
        }

        if (surface !== 'signIn' && surface !== 'bank') {
          test('AC-9 the table has column headers', async ({ page }) => {
            await openSurface(page, surface, lang)
            const c = dict[lang].orders.table.columns
            // Below 560 px the orders are a list of cards, each with its own labelled lines, and there is no header row.
            if (page.viewportSize()!.width < 560) {
              await expect(page.getByRole('list', { name: dict[lang].orders.table.caption }).getByRole('listitem').first()).toBeVisible()
              return
            }
            const headers = page.getByRole('columnheader')
            await expect(headers.first()).toBeVisible()
            // With the panel open on a wide screen the table drops its channel and provider cell and its order date column.
            const open = surface === 'orderPanel' && page.viewportSize()!.width >= 1280
            expect(await headers.count()).toBeGreaterThanOrEqual(open ? 5 : 7)
            const names = open ? [c.orderId, c.contractualNet, c.expectedPayoutDate, c.status] : [c.orderId, c.channelProvider, c.contractualNet, c.expectedPayoutDate, c.status]
            for (const name of names) {
              await expect(headers.filter({ hasText: name }).first()).toBeVisible()
            }
          })
        }
      })
    }
  }
}
