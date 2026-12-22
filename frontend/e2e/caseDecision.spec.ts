import { expect, test } from '@playwright/test'
import { openScreen } from './screens'
import { dict } from './helpers'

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
