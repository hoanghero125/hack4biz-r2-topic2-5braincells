import { expect, test } from '@playwright/test'
import { followNavEntry, signInMerchant } from './helpers'

// A tab does not change width when it turns bold, so the tabs next to it do not move.
test('Channel tabs keep their widths when the selection moves', async ({ page }) => {
  await page.setViewportSize({ width: 1366, height: 800 })
  await signInMerchant(page)
  await followNavEntry(page, /^Phân tích kênh/)
  const tabs = page.getByRole('tab')
  await expect(tabs.first()).toBeVisible()
  const widths = async () => tabs.evaluateAll((els) => els.map((el) => el.getBoundingClientRect().width))
  const before = await widths()
  for (let i = 1; i < before.length; i += 1) {
    await tabs.nth(i).click()
    expect(await widths(), `after choosing tab ${i}`).toEqual(before)
  }
  await tabs.nth(0).click()
  expect(await widths()).toEqual(before)
})
