import { expect, test, type Page } from '@playwright/test'
import { FIXTURE_IDS } from '../src/api/fixtures/data'
import { dict, signInMerchant } from './helpers'

// Content that changes inside a page moves in a short, scoped transition; with reduced motion nothing moves.
const vi = dict.vi

/** Counts view transitions: those of the whole document and those scoped to one element. */
async function countTransitions(page: Page) {
  await page.addInitScript(() => {
    const w = window as unknown as { __doc: number; __scoped: number }
    w.__doc = 0
    w.__scoped = 0
    const doc = document.startViewTransition?.bind(document)
    if (doc) document.startViewTransition = ((a: never) => ((w.__doc += 1), doc(a))) as typeof document.startViewTransition
    const proto = Element.prototype as unknown as { startViewTransition?: (...a: unknown[]) => unknown }
    const scoped = proto.startViewTransition
    if (scoped)
      proto.startViewTransition = function (this: Element, ...a: unknown[]) {
        w.__scoped += 1
        return scoped.apply(this, a)
      }
  })
}
const counts = (page: Page) => page.evaluate(() => ({ doc: (window as unknown as { __doc: number }).__doc, scoped: (window as unknown as { __scoped: number }).__scoped }))
const reset = (page: Page) => page.evaluate(() => Object.assign(window, { __doc: 0, __scoped: 0 }))

/** Moves the app to an address without reloading it (the sample session lives in memory). */
async function go(page: Page, path: string) {
  await page.evaluate((p) => {
    history.pushState({}, '', p)
    dispatchEvent(new PopStateEvent('popstate'))
  }, path)
}

/** The heights a block goes through over the next `ms` milliseconds. */
function heightsOf(page: Page, selector: string, pseudo: string | null, ms = 400) {
  return page.evaluate(
    ([sel, pse, span]) =>
      new Promise<number[]>((resolve) => {
        const seen: number[] = []
        const end = performance.now() + (span as number)
        const tick = () => {
          const el = document.querySelector(sel as string)
          if (el) seen.push(Math.round(parseFloat(getComputedStyle(el, pse as string | null).blockSize) || 0))
          if (performance.now() < end) requestAnimationFrame(tick)
          else resolve(seen)
        }
        tick()
      }),
    [selector, pseudo, ms] as const,
  )
}
const between = (values: number[]) => {
  const lo = Math.min(...values)
  const hi = Math.max(...values)
  return values.filter((v) => v > lo && v < hi).length
}

test.use({ viewport: { width: 1366, height: 820 } })

test('a case file tab change runs a transition scoped to its card, not one of the whole page', async ({ page }) => {
  await countTransitions(page)
  await signInMerchant(page)
  await go(page, `/merchants/${FIXTURE_IDS.merchant1}/orders/${FIXTURE_IDS.exceptionOrderId}`)
  await expect(page.getByRole('main').getByRole('tab', { name: vi.caseFile.tabs.evidence })).toBeVisible()
  await page.waitForTimeout(500)
  await reset(page)
  await page.getByRole('main').getByRole('tab', { name: vi.caseFile.tabs.evidence }).click()
  await expect(page.getByRole('main').getByRole('tab', { name: vi.caseFile.tabs.evidence })).toHaveAttribute('aria-selected', 'true')
  const n = await counts(page)
  expect(n.scoped).toBeGreaterThan(0)
  expect(n.doc, 'the page-level transition is left alone').toBe(0)
})

test('an Orders filter cross-fades from the old rows to the new ones, with no placeholder between', async ({ page }) => {
  await countTransitions(page)
  await signInMerchant(page)
  await page.getByRole('navigation', { name: vi.shell.navigationLabel }).getByRole('link', { name: /^Đơn hàng/ }).click()
  const rows = page.getByRole('main').locator('tbody tr')
  await expect(rows.first()).toBeVisible()
  await page.waitForTimeout(500)
  await reset(page)
  await page.evaluate(() => {
    const w = window as unknown as { __placeholder: boolean }
    w.__placeholder = false
    new MutationObserver(() => {
      if (document.querySelector('main [data-skeleton]')) w.__placeholder = true
    }).observe(document.querySelector('main')!, { subtree: true, childList: true })
  })
  await page.getByRole('main').getByLabel(vi.orders.filters.exceptions).selectOption('true')
  await expect(page.getByRole('main').getByRole('button', { name: vi.orders.filters.reset }).first()).toBeVisible()
  await page.waitForTimeout(500)
  expect((await counts(page)).scoped).toBeGreaterThan(0)
  expect(await page.evaluate(() => (window as unknown as { __placeholder: boolean }).__placeholder)).toBe(false)
})

test('rejected hypotheses ease open: the block passes through heights between shut and open', async ({ page }) => {
  await signInMerchant(page)
  await go(page, `/merchants/${FIXTURE_IDS.merchant1}/orders/${FIXTURE_IDS.exceptionOrderId}?tab=investigation`)
  const toggle = page.getByRole('button', { name: /bác bỏ/ }).first()
  await expect(toggle).toBeVisible()
  const id = await toggle.getAttribute('aria-controls')
  const sampling = heightsOf(page, `[id="${id}"]`, null, 900)
  await toggle.click()
  const heights = await sampling
  expect(Math.max(...heights)).toBeGreaterThan(40)
  expect(between(heights), `heights seen: ${heights.join(' ')}`).toBeGreaterThan(1)
})

test('a <details> block eases open', async ({ page }) => {
  await signInMerchant(page)
  await go(page, `/merchants/${FIXTURE_IDS.merchant1}/channels?tab=advice`)
  const summary = page.locator('main details summary').first()
  await expect(summary).toBeVisible()
  const sampling = heightsOf(page, 'main details', '::details-content', 900)
  await summary.click()
  const heights = await sampling
  expect(between(heights), `heights seen: ${heights.join(' ')}`).toBeGreaterThan(1)
})

test('the phone menu slides out when closed instead of vanishing', async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 })
  await signInMerchant(page)
  await page.getByRole('button', { name: vi.shell.openMenu }).click()
  const drawer = page.getByRole('dialog', { name: vi.shell.navigationLabel })
  await expect(drawer).toBeVisible()
  await page.waitForTimeout(400)
  await page.getByRole('button', { name: vi.shell.closeMenu }).first().click()
  const mid = await page.evaluate(() => {
    const nav = document.querySelector('nav')!.parentElement!
    return { visibility: getComputedStyle(nav).visibility, x: nav.getBoundingClientRect().x }
  })
  expect(mid.visibility, 'still drawn while it slides').toBe('visible')
  await expect(page.locator('[data-scrim]')).toHaveCSS('opacity', '0')
})

test('with reduced motion no transition starts and disclosures open at once', async ({ browser }) => {
  const context = await browser.newContext({ reducedMotion: 'reduce', viewport: { width: 1366, height: 820 } })
  const page = await context.newPage()
  await countTransitions(page)
  await signInMerchant(page)
  await go(page, `/merchants/${FIXTURE_IDS.merchant1}/orders/${FIXTURE_IDS.exceptionOrderId}`)
  await page.getByRole('main').getByRole('tab', { name: vi.caseFile.tabs.investigation }).click()
  const toggle = page.getByRole('button', { name: /bác bỏ/ }).first()
  await expect(toggle).toBeVisible()
  const id = await toggle.getAttribute('aria-controls')
  const sampling = heightsOf(page, `[id="${id}"]`, null, 250)
  await toggle.click()
  expect(between(await sampling)).toBe(0)
  await page.getByRole('navigation', { name: vi.shell.navigationLabel }).getByRole('link', { name: /^Đơn hàng/ }).click()
  await expect(page.getByRole('main').locator('tbody tr').first()).toBeVisible()
  await page.getByRole('main').getByLabel(vi.orders.filters.exceptions).selectOption('true')
  await page.waitForTimeout(400)
  expect(await counts(page)).toEqual({ doc: 0, scoped: 0 })
  await context.close()
})
