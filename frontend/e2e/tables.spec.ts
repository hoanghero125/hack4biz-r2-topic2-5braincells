import { expect, test, type Page } from '@playwright/test'
import { FIXTURE_IDS } from '../src/api/fixtures/data'
import { LANGS, dict, followNavEntry, signInMerchant, switchLanguage } from './helpers'

// The Orders table makes room for the detail panel without cutting anything, and the channel table fits without scrolling
// where it has the room.
// Changed: 1536 joins the widths. With the 18 px default root the panel sits beside the table from the `xl` breakpoint,
// 80 rem = 1440 px (it was 1280 px at 16 px), and the eleven columns of the channel measures need more than 1440 px in
// English; below that they scroll inside their own box.
const WIDTHS = [1280, 1366, 1440, 1536]
/** The window width from which the order panel sits beside the table: the `xl` breakpoint, 80 rem of the 18 px default root. */
const SIDE_BY_SIDE_FROM = 1440
/** From this width the channel measures fit their box in both languages without scrolling. */
const MEASURES_FIT_FROM = 1536

for (const width of WIDTHS) {
  for (const lang of LANGS) {
    test.describe(`tables at ${width} ${lang}`, () => {
      test.use({ viewport: { width, height: 800 } })

      // Below xl the panel is a sheet over the table; the panel tests further down cover it there.
      if (width >= SIDE_BY_SIDE_FROM) test('Orders: the open panel sits beside the table, which drops its low-value columns and cuts nothing', async ({ page }) => {
        await signInMerchant(page)
        await followNavEntry(page, /^Đơn hàng/)
        if (lang === 'en') await switchLanguage(page, 'en')
        const region = page.getByRole('region', { name: dict[lang].orders.table.caption })
        await expect(region.getByRole('row')).not.toHaveCount(1)
        const wide = await region.evaluate((el) => el.querySelectorAll('thead th').length)
        const id = FIXTURE_IDS.largeAmountLongCodesOrderId
        const row = region.getByRole('row').filter({ hasText: id })
        await row.getByRole('cell').nth(1).click()
        const panel = page.getByRole('complementary')
        await expect(panel).toBeVisible()
        const p = (await panel.boundingBox())!
        const r = (await region.boundingBox())!
        expect(Math.round(r.x + r.width), 'the table ends before the panel starts, so nothing of the table lies under it').toBeLessThanOrEqual(Math.round(p.x))
        // the columns left are the ones that matter: id, contractual net, payout date, exposure, status (the panel shows the order date)
        const shown = await region.evaluate((el) => [...el.querySelectorAll('thead th')].filter((th) => getComputedStyle(th).display !== 'none').map((th) => th.textContent))
        expect(shown, `of ${wide} columns`).toHaveLength(5)
        const o = dict[lang].orders.table.columns
        for (const name of [o.orderId, o.contractualNet, o.expectedPayoutDate, o.exposure, o.status]) {
          expect(shown.some((text) => text?.includes(name)), name).toBe(true)
        }
        // no sideways scroll, no cell or header clipped, the highlight covers the whole row
        const cut = await region.evaluate((el) => {
          const out: string[] = []
          if (el.scrollWidth > el.clientWidth + 1) out.push(`table scrolls: ${el.scrollWidth} > ${el.clientWidth}`)
          for (const cell of el.querySelectorAll('th, td')) {
            if (getComputedStyle(cell).display === 'none') continue
            const box = cell.getBoundingClientRect()
            if (box.right > el.getBoundingClientRect().right + 1) out.push(`past the edge: ${cell.textContent}`)
            for (const inner of cell.querySelectorAll('*')) {
              const b = inner.getBoundingClientRect()
              if (b.width > 0 && b.right > box.right + 1) out.push(`cut: ${inner.textContent}`)
            }
          }
          return out
        })
        expect(cut).toEqual([])
        const cells = await row.getByRole('cell').evaluateAll((tds) => tds.map((td) => getComputedStyle(td.parentElement!).backgroundColor))
        expect(new Set(cells).size).toBe(1)
        // closing the panel brings every column back
        await panel.getByRole('button', { name: dict[lang].orders.detail.close }).click()
        await expect(panel).toBeHidden()
        const back = await region.evaluate((el) => [...el.querySelectorAll('thead th')].filter((th) => getComputedStyle(th).display !== 'none').length)
        expect(back).toBe(wide)
      })

      test('Case file: the two money tables of the Summary have rows of one height', async ({ page }) => {
        await signInMerchant(page)
        await followNavEntry(page, /^Đơn hàng/)
        if (lang === 'en') await switchLanguage(page, 'en')
        await page.getByRole('link', { name: FIXTURE_IDS.movedForCutoffOrderId, exact: true }).click()
        const panel = page.getByRole('tabpanel')
        await expect(panel.getByRole('table')).not.toHaveCount(0)
        const heights = await panel.evaluate((el) => [...el.querySelectorAll('table')].map((t) => [...t.querySelectorAll('tbody tr')].map((r) => Math.round(r.getBoundingClientRect().height * 2) / 2)))
        expect(heights.length, 'two tables').toBe(2)
        expect([...new Set(heights.flat())], JSON.stringify(heights)).toHaveLength(1)
      })

      test('Case file: the cause code with its brackets stays on one line', async ({ page }) => {
        await signInMerchant(page)
        await followNavEntry(page, /^Đơn hàng/)
        if (lang === 'en') await switchLanguage(page, 'en')
        await page.getByRole('link', { name: FIXTURE_IDS.exceptionOrderId, exact: true }).click()
        const code = page.locator('[data-cause-code]')
        await expect(code).toBeVisible()
        // Squeeze the fact until even the code alone does not fit: it may not break inside, and so it overflows on one line.
        await code.evaluate((el) => {
          el.parentElement!.style.display = 'block'
          el.parentElement!.style.width = `${Math.round(el.getBoundingClientRect().width * 0.7)}px`
        })
        const lines = await code.evaluate((el) => {
          const range = document.createRange()
          range.selectNodeContents(el)
          return new Set([...range.getClientRects()].filter((r) => r.width > 0).map((r) => Math.round(r.top))).size
        })
        expect(lines, `"${await code.textContent()}" is on one line`).toBe(1)
        expect(await code.textContent()).toMatch(/^\([A-Z_]{8,}\)$/)
      })

      test('Channels: no column is cut and the rows are even', async ({ page }) => {
        await signInMerchant(page)
        await followNavEntry(page, /^Phân tích kênh/)
        if (lang === 'en') await switchLanguage(page, 'en')
        const table = page.getByRole('table').first()
        await expect(table.getByRole('row').nth(1)).toBeVisible()
        const region = page.getByRole('region').filter({ has: table })
        const [client, scroll] = await region.first().evaluate((el) => [el.clientWidth, el.scrollWidth])
        if (width >= MEASURES_FIT_FROM) {
          expect(scroll, 'the table needs no sideways scroll').toBeLessThanOrEqual(client!)
        } else if (scroll > client! + 1) {
          // Changed: narrower, the table scrolls inside its box. Scrolled to its end, the name column stays in view
          // and nothing is cut at the box's right edge.
          const cut = await region.first().evaluate((el) => {
            el.scrollLeft = el.scrollWidth
            const box = el.getBoundingClientRect()
            const out: string[] = []
            for (const row of el.querySelectorAll('tbody tr')) {
              const name = (row.children[0] as HTMLElement).getBoundingClientRect()
              if (name.left < box.left - 1) out.push(`name scrolled away: ${row.children[0]!.textContent}`)
              const last = (row.lastElementChild as HTMLElement).getBoundingClientRect()
              if (last.right > box.right + 1) out.push(`last column cut: ${row.lastElementChild!.textContent}`)
            }
            return out
          })
          expect(cut).toEqual([])
        }
        // "23/23 100%" is one line in every row
        const wrapped = await table.locator('tbody td').evaluateAll((tds) =>
          tds
            .filter((td) => /^\s*\d+\/\d+/.test(td.textContent ?? ''))
            .filter((td) => {
              const range = document.createRange()
              range.selectNodeContents(td)
              const tops = new Set([...range.getClientRects()].filter((r) => r.width > 0).map((r) => Math.round(r.top / 4)))
              return tops.size > 1
            })
            .map((td) => td.textContent),
        )
        expect(wrapped).toEqual([])
      })
    })
  }
}

// ---- The order panel at every width -------------------------------------------------------------------
// Beside the table from xl (1440 px at the 18 px default root) up, a modal sheet below it; in both, nothing inside the
// panel runs past its edge.
const PANEL_WIDTHS = [1024, 1100, 1200, 1260, 1280, 1366, 1440, 1920]
const PANEL_ORDERS = { 'assumed rail': FIXTURE_IDS.exceptionOrderId, 'long codes': FIXTURE_IDS.largeAmountLongCodesOrderId }

for (const [what, orderId] of Object.entries(PANEL_ORDERS)) {
  for (const width of PANEL_WIDTHS) {
    for (const lang of LANGS) {
      test(`Orders panel (${what}) at ${width} ${lang}: nothing is cut, and it is ${width >= SIDE_BY_SIDE_FROM ? 'beside the table' : 'a modal sheet'}`, async ({ page }) => {
        await page.setViewportSize({ width, height: 800 })
        await signInMerchant(page)
        await followNavEntry(page, /^Đơn hàng/)
        if (lang === 'en') await switchLanguage(page, 'en')
        const region = page.getByRole('region', { name: dict[lang].orders.table.caption })
        await expect(region.getByRole('row')).not.toHaveCount(1)
        await region.getByRole('row').filter({ hasText: orderId }).getByRole('cell').nth(1).click()
        const beside = width >= SIDE_BY_SIDE_FROM
        const panel = beside ? page.getByRole('complementary') : page.getByRole('dialog')
        await expect(panel).toBeVisible()
        await expect(panel.getByRole('heading', { level: 2 })).toContainText(orderId)

        // nothing inside the panel extends past the panel's content box
        const spill = await panel.evaluate((aside) => {
          const scroller = aside.querySelector('.overflow-y-auto') as HTMLElement
          const style = getComputedStyle(scroller)
          const box = scroller.getBoundingClientRect()
          const left = box.left + parseFloat(style.paddingLeft)
          const right = box.right - parseFloat(style.paddingRight)
          const out: string[] = []
          for (const el of scroller.querySelectorAll('*')) {
            const r = el.getBoundingClientRect()
            if (r.width === 0 || r.height === 0) continue
            if (r.right > right + 0.5 || r.left < left - 0.5) out.push(`${(el.textContent ?? '').trim().slice(0, 30)} [${Math.round(r.left)}..${Math.round(r.right)}] in [${Math.round(left)}..${Math.round(right)}]`)
          }
          return out
        })
        expect(spill).toEqual([])

        if (beside) {
          // the table keeps clear of the panel, scrolls nowhere, and no cell is cut
          const r = (await region.boundingBox())!
          const p = (await panel.boundingBox())!
          expect(Math.round(r.x + r.width)).toBeLessThanOrEqual(Math.round(p.x))
          const cut = await region.evaluate((el) => {
            const out: string[] = []
            if (el.scrollWidth > el.clientWidth + 1) out.push(`table scrolls: ${el.scrollWidth} > ${el.clientWidth}`)
            for (const cell of el.querySelectorAll('th, td')) {
              if (getComputedStyle(cell).display === 'none') continue
              const box = cell.getBoundingClientRect()
              if (box.right > el.getBoundingClientRect().right + 1) out.push(`past the edge: ${cell.textContent}`)
            }
            return out
          })
          expect(cut).toEqual([])
        } else {
          // behind the sheet the table keeps every column (at the default text size every column is shown)
          const columns = await region.evaluate((el) => [...el.querySelectorAll('thead th')].filter((th) => getComputedStyle(th).display !== 'none').length)
          expect(columns).toBeGreaterThanOrEqual(7)
          // Escape closes the sheet and focus goes back to the row it was opened from
          await page.keyboard.press('Escape')
          await expect(panel).toBeHidden()
          const focused = await page.evaluate(() => (document.activeElement as HTMLElement | null)?.closest('tr')?.textContent ?? '')
          expect(focused).toContain(orderId)
        }
      })
    }
  }
}

// ---- The drawer, the title and the labels ------------------------------------------------------------
async function openPanel(page: Page, width: number, lang: (typeof LANGS)[number], orderId: string) {
  await page.setViewportSize({ width, height: 800 })
  await signInMerchant(page)
  await followNavEntry(page, /^Đơn hàng/)
  if (lang === 'en') await switchLanguage(page, 'en')
  const region = page.getByRole('region', { name: dict[lang].orders.table.caption })
  await expect(region.getByRole('row')).not.toHaveCount(1)
  await region.getByRole('row').filter({ hasText: orderId }).getByRole('cell').nth(1).click()
  const panel = width >= SIDE_BY_SIDE_FROM ? page.getByRole('complementary') : page.getByRole('dialog')
  await expect(panel).toBeVisible()
  // A sheet slides in from its edge; it is measured once it is in place.
  await panel.evaluate((el) => Promise.all(el.getAnimations().map((a) => a.finished)))
  return { panel, region }
}

for (const width of [1024, 1200]) {
  for (const lang of LANGS) {
    test(`Orders panel at ${width} ${lang}: a drawer on the right over a backdrop, which closes it`, async ({ page }) => {
      const { panel } = await openPanel(page, width, lang, FIXTURE_IDS.exceptionOrderId)
      const box = (await panel.boundingBox())!
      expect(box.x).toBeGreaterThan(width / 2)
      expect(Math.round(box.x + box.width)).toBe(width)
      // Changed: the drawer is 26 rem at most, measured in the page's own root size (18 px by default, no longer 16).
      const rem = await page.evaluate(() => parseFloat(getComputedStyle(document.documentElement).fontSize))
      expect(Math.round(box.width)).toBeLessThanOrEqual(Math.round(26 * rem))
      const backdrop = page.locator('[data-panel-backdrop]')
      await expect(backdrop).toHaveCount(1)
      await expect(page.getByRole('region', { name: dict[lang].orders.table.caption })).toBeVisible()
      await page.mouse.click(60, 400)
      await expect(panel).toBeHidden()
    })
  }
}

for (const width of PANEL_WIDTHS) {
  for (const lang of LANGS) {
    for (const [what, orderId] of Object.entries(PANEL_ORDERS)) {
      test(`Orders panel (${what}) at ${width} ${lang}: the id in the title is on one line`, async ({ page }) => {
        const { panel } = await openPanel(page, width, lang, orderId)
        const id = panel.locator('[data-order-id]')
        const lines = await id.evaluate((el) => el.getBoundingClientRect().height / parseFloat(getComputedStyle(el).lineHeight))
        expect(lines).toBeLessThan(1.5)
      })
    }
  }
}

for (const width of [1024, 1920]) {
  for (const lang of LANGS) {
    test(`Orders panel at ${width} ${lang}: short and long labels stay on one line`, async ({ page }) => {
      const { panel } = await openPanel(page, width, lang, FIXTURE_IDS.exceptionOrderId)
      const d = dict[lang].orders.detail
      for (const label of [d.channel, d.expectedPayoutDate]) {
        const dt = panel.locator('dt', { hasText: new RegExp(`^${label}$`) })
        const lines = await dt.evaluate((el) => el.getBoundingClientRect().height / parseFloat(getComputedStyle(el).lineHeight))
        expect(lines, label).toBeLessThan(1.5)
      }
    })
  }
}

// ---- The Proposals panel --------------------------------------------------------------------------------
// Beside the list from 90 rem up; a drawer over it below that.
// Changed: 90 rem is 1620 px at the 18 px default root (it was 1440 px at 16 px).
const PROPOSALS_BESIDE_FROM = 1620
const ALL_WIDTHS = [1024, 1100, 1200, 1280, 1366, 1440, 1536, 1620, 1920]

// Changed (F20): the list has a third view, the open cases, between "Waiting for me" and "All"; both are checked.
const PROPOSAL_VIEWS = ['all', 'open'] as const
const LANG_VIEWS = LANGS.flatMap((lang) => PROPOSAL_VIEWS.map((view) => [lang, view] as const))
// "Waiting for me" lists other proposals first than the chosen view does, so a row is pressed only once the chosen view's
// rows are on screen: in the sample data both views start with the longest open case, FXT-PRP-002.
async function waitForView(page: Page) {
  await expect(page.locator('[data-proposal]').first()).toHaveAttribute('data-proposal', 'FXT-PRP-002')
  await expect(page.getByRole('tabpanel')).not.toHaveAttribute('aria-busy', 'true')
}

for (const width of ALL_WIDTHS) {
  for (const [lang, view] of LANG_VIEWS) {
    test(`Proposals (${view}) with a proposal open at ${width} ${lang}: whole tabs, no cut cell, drawer or side panel`, async ({ page }) => {
      await page.setViewportSize({ width, height: 800 })
      await signInMerchant(page)
      await followNavEntry(page, /^Đề xuất/)
      if (lang === 'en') await switchLanguage(page, 'en')
      await page.getByRole('tab', { name: dict[lang].proposals[view], exact: true }).click()
      const button = page.locator('[data-proposal]').first()
      await expect(button).toBeVisible()
      await waitForView(page)
      // Changed: a press on the row opens the proposal; the row's first button now opens the case.
      await page.getByRole('tabpanel').getByRole('row').nth(1).getByRole('cell').nth(1).click()
      const beside = width >= PROPOSALS_BESIDE_FROM
      const panel = beside ? page.getByRole('complementary') : page.getByRole('dialog')
      await expect(panel).toBeVisible()

      // the tab strip does not scroll and every tab is whole
      const tabsCut = await page.getByRole('tablist').evaluate((list) => {
        const out: string[] = []
        if (list.scrollWidth > list.clientWidth + 1) out.push(`strip scrolls ${list.scrollWidth} > ${list.clientWidth}`)
        for (const tab of list.querySelectorAll('[role=tab]')) {
          if (tab.scrollWidth > tab.clientWidth + 1) out.push(`cut tab: ${tab.textContent}`)
          if (tab.getBoundingClientRect().right > list.getBoundingClientRect().right + 1) out.push(`tab past the strip: ${tab.textContent}`)
        }
        return out
      })
      expect(tabsCut).toEqual([])

      // nothing inside the panel passes its content box; the id in the title is one line
      const spill = await panel.evaluate((aside) => {
        const scroller = aside.querySelector('.overflow-y-auto') as HTMLElement
        const style = getComputedStyle(scroller)
        const box = scroller.getBoundingClientRect()
        const left = box.left + parseFloat(style.paddingLeft)
        const right = box.right - parseFloat(style.paddingRight)
        const out: string[] = []
        for (const el of scroller.querySelectorAll('*')) {
          const r = el.getBoundingClientRect()
          if (r.width === 0 || r.height === 0) continue
          if (r.right > right + 0.5 || r.left < left - 0.5) out.push(`${(el.textContent ?? '').trim().slice(0, 30)} [${Math.round(r.left)}..${Math.round(r.right)}] in [${Math.round(left)}..${Math.round(right)}]`)
        }
        return out
      })
      expect(spill).toEqual([])
      // the title and the link at the foot both carry the id, and it is one line in each
      const id = panel.locator('[data-order-id]')
      await expect(id).toHaveCount(2)
      const lines = await id.evaluateAll((els) => els.map((el) => el.getBoundingClientRect().height / parseFloat(getComputedStyle(el).lineHeight)))
      for (const n of lines) expect(n).toBeLessThan(1.5)

      if (beside) {
        const cut = await page.getByRole('tabpanel').evaluate((el) => {
          const out: string[] = []
          const scroller = el.querySelector('table')!.parentElement!
          if (scroller.scrollWidth > scroller.clientWidth + 1) out.push(`table scrolls: ${scroller.scrollWidth} > ${scroller.clientWidth}`)
          const edge = scroller.getBoundingClientRect().right
          for (const cell of el.querySelectorAll('th, td, button')) {
            if (cell.getClientRects().length === 0) continue
            if (cell.getBoundingClientRect().right > edge + 1) out.push(`past the edge: ${cell.textContent}`)
          }
          return out
        })
        expect(cut).toEqual([])
      } else {
        const box = (await panel.boundingBox())!
        if (width >= 640) expect(box.x).toBeGreaterThan(width / 2)
        await expect(page.locator('[data-panel-backdrop]')).toHaveCount(1)
        await expect(page.getByRole('tabpanel').locator('table')).toBeVisible()
        await page.keyboard.press('Escape')
        await expect(panel).toBeHidden()
        await expect(page.locator('[data-proposal]').first()).toBeFocused()
      }
    })
  }
}

// The Proposals list below 1280 px keeps State and the action, never scrolls sideways, and its Task text takes two lines at most,
// with the panel closed and with the drawer open over it.
for (const width of [1024, 1100, 1200]) {
  for (const [lang, view] of LANG_VIEWS) {
    for (const open of [false, true]) {
      test(`Proposals list (${view}) at ${width} ${lang}, panel ${open ? 'open' : 'closed'}: no sideways scroll, whole id, two lines of task`, async ({ page }) => {
        await page.setViewportSize({ width, height: 800 })
        await signInMerchant(page)
        await followNavEntry(page, /^Đề xuất/)
        if (lang === 'en') await switchLanguage(page, 'en')
        await page.getByRole('tab', { name: dict[lang].proposals[view], exact: true }).click()
        const button = page.locator('[data-proposal]').first()
        await expect(button).toBeVisible()
        await waitForView(page)
        if (open) {
          // Changed: a press on the row opens the proposal; the row's first button now opens the case.
          await page.getByRole('tabpanel').getByRole('row').nth(1).getByRole('cell').nth(1).click()
          await expect(page.getByRole('dialog')).toBeVisible()
        }
        const problems = await page.getByRole('tabpanel').evaluate((el) => {
          const out: string[] = []
          const scroller = el.querySelector('table')!.parentElement!
          const box = scroller.getBoundingClientRect()
          if (scroller.scrollWidth > scroller.clientWidth + 1) out.push(`scrolls ${scroller.scrollWidth} > ${scroller.clientWidth}`)
          if (scroller.scrollLeft !== 0) out.push(`scrolled to ${scroller.scrollLeft}`)
          const heads = [...el.querySelectorAll('thead th')].filter((th) => th.getClientRects().length > 0).map((th) => th.textContent)
          for (const row of el.querySelectorAll('tbody tr')) {
            const cells = [...row.children].filter((c) => c.getClientRects().length > 0) as HTMLElement[]
            const first = cells[0]!.getBoundingClientRect()
            if (first.left < box.left - 1 || first.right > box.right + 1) out.push(`id cut: ${cells[0]!.textContent}`)
            const task = cells[1]!
            const style = getComputedStyle(task)
            const text = task.getBoundingClientRect().height - parseFloat(style.paddingTop) - parseFloat(style.paddingBottom)
            if (text / parseFloat(style.lineHeight) > 2.5) out.push(`task on ${Math.round(text / parseFloat(style.lineHeight))} lines`)
            const last = cells[cells.length - 1]!.getBoundingClientRect()
            if (last.right > box.right + 1) out.push('action cut')
            if (!row.querySelector('[data-proposal]') || !(row.querySelector('[data-proposal]') as HTMLElement).getClientRects().length) out.push('no action button')
            if (cells.length < 4) out.push(`only ${cells.length} columns: ${heads.join('|')}`)
          }
          return [...new Set(out)]
        })
        expect(problems).toEqual([])
        // State (the stage, for the open cases) stays: the badge of the row is visible
        const stateHead = view === 'open' ? dict[lang].proposals.columns.stage : dict[lang].proposals.columns.state
        await expect(page.getByRole('tabpanel').locator('thead th').filter({ hasText: stateHead })).toBeVisible()
      })
    }
  }
}
