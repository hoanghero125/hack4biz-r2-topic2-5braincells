import AxeBuilder from '@axe-core/playwright'
import { expect, test } from '@playwright/test'
import { dict, fill, followNavEntry, signInMerchant, switchLanguage } from './helpers'

const t = dict.vi.credits
const open = async (page: import('@playwright/test').Page) => {
  await signInMerchant(page)
  await followNavEntry(page, /^(Khoản )?[Gg]hi có chưa gắn đơn/)
  await expect(page.getByRole('heading', { level: 1, name: t.title })).toBeVisible()
}

test('the credits list shows each credit with its suggestions, and a confirmation is recorded and undone', async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 })
  await open(page)
  const row = page.locator('[data-credit="FXT-BANK-0102"]')
  await expect(row).toBeVisible()
  await expect(row.locator('[data-suggestion]')).toHaveCount(3)
  await expect(page.locator('[data-credit="FXT-BANK-0103"]')).toContainText(t.noSuggestions)

  await row.locator('[data-suggestion]').first().getByRole('button').first().click()
  await expect(row).toContainText(t.status.CONFIRMED)
  await expect(page.locator('[data-credits-result]')).toContainText('FXT-BANK-0102')
  await expect(row).toContainText('Trần Văn Minh')

  await row.getByRole('button', { name: fill(t.actions.undoFor, { line: 'FXT-BANK-0102' }) }).click()
  await expect(row).toContainText(t.status.OPEN)
  await expect(row.locator('[data-suggestion]')).toHaveCount(3)
})

test('rejecting a suggestion takes it off and marking none fits closes the credit', async ({ page }) => {
  await page.setViewportSize({ width: 1280, height: 800 })
  await open(page)
  const row = page.locator('[data-credit="FXT-BANK-0102"]')
  await row.locator('[data-suggestion]').first().getByRole('button').nth(1).click()
  await expect(row.locator('[data-suggestion]')).toHaveCount(2)
  await expect(row).toContainText(dict.vi.credits.rejected.split('{')[0] as string)
  await page.locator('[data-credit="FXT-BANK-0103"]').getByRole('button', { name: fill(t.actions.noneFitsFor, { line: 'FXT-BANK-0103' }) }).click()
  await expect(page.locator('[data-credit="FXT-BANK-0103"]')).toContainText(t.status.NO_MATCH)
})

test('a decision shows on the order and the books tab lists the order without a credit', async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 })
  await open(page)
  await page.getByRole('tab', { name: t.tabs.books }).click()
  const link = page.getByRole('table').getByRole('link').first()
  await expect(link).toBeVisible()
  await link.click()
  await expect(page.locator('[data-statement-check]')).toContainText('620.000')
})

test('each tab carries its count, and the side bar entry carries the open ones, which follow a decision', async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 })
  await open(page)
  await expect(page.getByRole('tab', { name: `${t.tabs.OPEN} (4)` })).toBeVisible()
  await expect(page.getByRole('tab', { name: `${t.tabs.CONFIRMED} (0)` })).toBeVisible()
  await expect(page.getByRole('tab', { name: `${t.tabs.books} (1)` })).toBeVisible()
  const entry = page.getByRole('navigation', { name: dict.vi.shell.navigationLabel }).getByRole('link', { name: /^(Khoản )?[Gg]hi có chưa gắn đơn/ })
  await expect(entry.locator('[data-count-badge]')).toContainText('4')
  await page.locator('[data-credit="FXT-BANK-0103"]').getByRole('button', { name: fill(t.actions.noneFitsFor, { line: 'FXT-BANK-0103' }) }).click()
  await expect(page.getByRole('tab', { name: `${t.tabs.OPEN} (3)` })).toBeVisible()
  await expect(page.getByRole('tab', { name: `${t.tabs.NO_MATCH} (1)` })).toBeVisible()
  await expect(entry.locator('[data-count-badge]')).toContainText('3')
})

test('a tab with no credits shows its empty state', async ({ page }) => {
  await page.setViewportSize({ width: 1366, height: 800 })
  await open(page)
  await page.getByRole('tab', { name: t.tabs.NO_MATCH }).click()
  await expect(page.getByText(t.empty.NO_MATCH)).toBeVisible()
})

for (const [width, height] of [[1440, 900], [1280, 800], [390, 844]] as const) {
  for (const lang of ['vi', 'en'] as const) {
    for (const theme of ['light', 'dark'] as const) {
      test(`the credits screen at ${width}x${height} ${lang} ${theme}: named controls, contrast, no sideways scroll`, async ({ page }) => {
        await page.addInitScript((th) => localStorage.setItem('revia.theme', th), theme)
        await page.setViewportSize({ width, height })
        await signInMerchant(page)
        await followNavEntry(page, /^(Khoản )?[Gg]hi có chưa gắn đơn/)
        if (lang === 'en') await switchLanguage(page, 'en')
        await expect(page.locator('[data-credit]').first()).toBeVisible()
        await page.waitForTimeout(500)
        const result = await new AxeBuilder({ page }).withRules(['button-name', 'link-name', 'label', 'color-contrast', 'th-has-data-cells']).analyze()
        expect(result.violations.map((v) => `${v.id}: ${v.nodes.map((n) => n.target.join(' ')).slice(0, 4).join(' | ')}`)).toEqual([])
        const overflow = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth)
        expect(overflow).toBeLessThanOrEqual(0)
      })
    }
  }
}
