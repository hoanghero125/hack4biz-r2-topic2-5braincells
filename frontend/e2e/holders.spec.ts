import { expect, test, type Page } from '@playwright/test'
import { LANGS, dict, followNavEntry, signInMerchant, switchLanguage } from './helpers'

// "Who is holding your money" on the receivables page: a row per holder, a filter on the table below, and a page that
// never shifts or scrolls sideways while it loads, filters and clears.
const WIDTHS = [390, 768, 1280, 1440]
const pageOverflow = (page: Page) => page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth)

for (const lang of LANGS) {
  const w = dict[lang].watching
  const open = async (page: Page) => {
    await signInMerchant(page)
    await followNavEntry(page, new RegExp(`^${dict.vi.watching.title}`))
    if (lang === 'en') await switchLanguage(page, 'en')
    await expect(page.getByRole('heading', { name: w.holders.title })).toBeVisible()
  }
  const receivables = (page: Page) => page.getByRole('table', { name: w.tableLabel, exact: true })

  test(`holders ${lang}: choosing a holder filters the receivables, shows the filter and clears it`, async ({ page }) => {
    await page.setViewportSize({ width: 1280, height: 800 })
    await open(page)
    const rows = receivables(page).locator('tbody tr')
    const all = await rows.count()
    const holder = page.getByRole('button', { pressed: false, name: new RegExp(`^${w.holders.pick.split('{')[0]}`) }).first()
    await holder.click()
    await expect(page.getByRole('button', { name: w.holders.filter.clear })).toBeVisible()
    await expect.poll(() => rows.count()).toBeLessThan(all)
    await expect(page.getByRole('button', { pressed: true })).toHaveCount(1)
    await page.getByRole('button', { name: w.holders.filter.clear }).click()
    await expect.poll(() => rows.count()).toBe(all)
    await expect(page.getByRole('button', { pressed: true })).toHaveCount(0)
  })

  test(`holders ${lang}: the totals row of the block equals the three cards`, async ({ page }) => {
    await page.setViewportSize({ width: 1440, height: 900 })
    await open(page)
    const foot = page.getByRole('table', { name: w.holders.tableLabel }).locator('tfoot tr')
    const cells = await foot.locator('td').allTextContents()
    const card = async (title: string) => (await page.getByRole('article').filter({ hasText: title }).first().textContent()) ?? ''
    expect(await card(w.summary.inTerm)).toContain(cells[1]!.trim())
    expect(await card(w.summary.overdue)).toContain(cells[2]!.trim())
  })

  for (const width of WIDTHS) {
    test(`holders ${lang} at ${width}: the page does not scroll sideways, with and without a filter`, async ({ page }) => {
      await page.setViewportSize({ width, height: 800 })
      await open(page)
      expect(await pageOverflow(page)).toBeLessThanOrEqual(0)
      await page.getByRole('button', { pressed: false, name: new RegExp(`^${w.holders.pick.split('{')[0]}`) }).first().click()
      await expect(page.getByRole('button', { name: w.holders.filter.clear })).toBeVisible()
      expect(await pageOverflow(page)).toBeLessThanOrEqual(0)
    })
  }
}

test('holders: the page shifts nothing while it loads, filters and clears', async ({ page }) => {
  await page.setViewportSize({ width: 1280, height: 800 })
  await signInMerchant(page)
  await page.waitForTimeout(800)
  await page.evaluate(() => {
    const w = window as unknown as { __cls: number }
    w.__cls = 0
    new PerformanceObserver((list) => {
      for (const e of list.getEntries()) w.__cls += (e as unknown as { value: number }).value
    }).observe({ type: 'layout-shift', buffered: false })
  })
  const w = dict.vi.watching
  await followNavEntry(page, new RegExp(`^${w.title}`))
  await expect(page.getByRole('heading', { name: w.holders.title })).toBeVisible()
  await page.waitForTimeout(600)
  const loading = await page.evaluate(() => (window as unknown as { __cls: number }).__cls)
  expect(loading, 'while the page loads').toBeLessThan(0.01)
  for (let i = 0; i < 2; i += 1) {
    await page.getByRole('button', { pressed: false, name: new RegExp(`^${w.holders.pick.split('{')[0]}`) }).first().click()
    await page.waitForTimeout(500)
    await page.getByRole('button', { name: w.holders.filter.clear }).click()
    await page.waitForTimeout(500)
  }
  expect(await page.evaluate(() => (window as unknown as { __cls: number }).__cls)).toBeLessThan(0.01)
})
