import { expect, test } from '@playwright/test'
import { FIXTURE_IDS } from '../src/api/fixtures/data'
import { fixtureFindings } from '../src/api/fixtures/overviewData'
import { openScreen } from './screens'
import { dict, followNavEntry, signInMerchant } from './helpers'

const TITLE = dict.vi.caseFile.rail.title

// The person who approves reads the evidence and the decision together: the card does not scroll away with the page.
test('The decision card stays in view while the case file scrolls', async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 720 })
  await openScreen(page, 'case', 'vi')
  const card = page.getByRole('complementary', { name: TITLE })
  await expect(card).toBeInViewport({ ratio: 1 })
  // The sample case is short; a real one, with its working and its books check, is about two windows long.
  await page.getByRole('tabpanel').evaluate((panel) => {
    panel.style.minHeight = '1300px'
  })
  const main = page.getByRole('main')
  const scrolled = await main.evaluate((m) => {
    m.scrollTo(0, m.scrollHeight)
    return m.scrollTop
  })
  expect(scrolled, 'the page is long enough to scroll').toBeGreaterThan(200)
  await expect(card).toBeInViewport({ ratio: 1 })
})

// On a window too low to hold the card whole it scrolls with the page, so its last button is never out of reach.
test('On a low window the decision card scrolls with the page', async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 600 })
  await openScreen(page, 'case', 'vi')
  const card = page.getByRole('complementary', { name: TITLE })
  await page.getByRole('main').evaluate((m) => m.scrollTo(0, m.scrollHeight))
  await expect(card).not.toBeInViewport({ ratio: 1 })
})

const TABS = ['summary', 'evidence', 'investigation', 'proposal', 'history'] as const

// A hidden header placed from the page itself, not from its own block, makes the page scroll behind the side bar.
for (const [width, height] of [
  [390, 844],
  [1280, 720],
  [1440, 900],
] as const) {
  test(`No tab of the case makes the page taller or wider than a ${width} x ${height} window`, async ({ page }) => {
    await page.setViewportSize({ width, height })
    await openScreen(page, 'case', 'vi')
    for (const tab of TABS) {
      await page.getByRole('tab', { name: dict.vi.caseFile.tabs[tab] }).click()
      await expect(page.getByRole('tabpanel')).toBeVisible()
      if (tab === 'investigation') await expect(page.getByRole('heading', { name: dict.vi.caseFile.investigation.hypothesesTitle })).toBeVisible()
      // As far down as the hypotheses of a real case, which is about two windows long.
      await page.getByRole('tabpanel').evaluate((panel) => {
        panel.style.paddingTop = '1300px'
      })
      // Measured at rest: while a block still moves it holds its hidden parts itself.
      await page.waitForFunction(() => document.getAnimations().every((a) => a.playState !== 'running'))
      const size = await page.evaluate(() => [document.documentElement.scrollWidth, document.documentElement.scrollHeight])
      expect(size, tab).toEqual([width, height])
    }
  })
}

// A small laptop has the decision card beside the case; the case beside it still has room for its tables.
for (const width of [1260, 1280, 1335]) {
  test(`At ${width} px the pair keeps its two columns and the evidence its table, beside the decision card`, async ({ page }) => {
    await page.setViewportSize({ width, height: 720 })
    await signInMerchant(page)
    await followNavEntry(page, /^Đơn hàng/)
    // The first two sample orders with a finding are one linked pair.
    await page.getByRole('link', { name: fixtureFindings(FIXTURE_IDS.merchant1)[0]!.orderId!, exact: true }).click()
    const panel = page.getByRole('tabpanel')
    const card = page.getByRole('complementary', { name: TITLE })
    await expect(card).toBeVisible()
    expect((await card.boundingBox())!.x).toBeGreaterThan((await panel.boundingBox())!.x + 400)
    const pair = panel.getByRole('table', { name: dict.vi.caseFile.summary.pair.title })
    await expect(pair.getByRole('columnheader')).toHaveCount(3)
    await page.getByRole('tab', { name: dict.vi.caseFile.tabs.evidence }).click()
    await expect(panel.getByRole('columnheader')).toHaveCount(5)
    expect(await panel.getByRole('region').evaluate((el) => el.scrollWidth - el.clientWidth)).toBe(0)
  })
}
