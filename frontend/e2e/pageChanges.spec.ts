import { expect, test, type Page } from '@playwright/test'
import { FIXTURE_IDS } from '../src/api/fixtures/data'
import { LANGS, dict, signInMerchant, switchLanguage, type Lang } from './helpers'

// Moving between pages: the header stays put, nothing flashes empty, focus and scroll follow, motion respects the reader.
const MERCHANT_PAGES: Record<Lang, string[]> = {
  vi: ['Tổng quan', 'Đơn hàng', 'Việc cần làm', 'Phải thu trong hạn', 'Đề xuất và phê duyệt', 'Phân tích kênh'],
  en: ['Overview', 'Orders', 'To do', 'Not yet due', 'Proposals', 'Channel analysis'],
}

async function headerSpots(page: Page) {
  return page.evaluate(() => {
    const at = (sel: string) => {
      const r = document.querySelector(sel)!.getBoundingClientRect()
      return [Math.round(r.x), Math.round(r.y), Math.round(r.width), Math.round(r.height)]
    }
    // The AI note sits once in the side bar now; the page title is what must not move.
    return { title: at('main h1') }
  })
}

for (const lang of LANGS) {
  test(`the header keeps its title in the same place on every merchant page and the case file (${lang})`, async ({ page }) => {
    await page.setViewportSize({ width: 1280, height: 720 })
    await signInMerchant(page)
    if (lang === 'en') await switchLanguage(page, 'en')
    await page.waitForTimeout(800)
    const first = await headerSpots(page)
    for (const name of MERCHANT_PAGES[lang]) {
      await page.getByRole('navigation').getByRole('link', { name: new RegExp(`^${name}`) }).click()
      await page.waitForTimeout(300)
      expect(await headerSpots(page), name).toEqual(first)
    }
    await page.getByRole('navigation').getByRole('link', { name: new RegExp(`^${MERCHANT_PAGES[lang][1]}`) }).click()
    await page.getByRole('link', { name: FIXTURE_IDS.exceptionOrderId, exact: true }).click()
    await expect(page.getByRole('heading', { level: 1 })).toContainText(FIXTURE_IDS.exceptionOrderId)
    expect(await headerSpots(page), 'case file').toEqual(first)
  })
}

test('moving between pages never leaves the content area empty, and the title takes the focus', async ({ page }) => {
  await page.setViewportSize({ width: 1280, height: 720 })
  await signInMerchant(page)
  await page.evaluate(() => {
    const w = window as unknown as { __empty: number }
    w.__empty = 0
    const tick = () => {
      const main = document.querySelector('main')!
      const body = [...main.children].filter((c) => c.tagName !== 'HEADER')
      if (body.length === 0 || body.every((c) => (c as HTMLElement).offsetHeight === 0)) w.__empty += 1
      requestAnimationFrame(tick)
    }
    tick()
  })
  for (const name of [...MERCHANT_PAGES.vi, ...MERCHANT_PAGES.vi.slice().reverse()]) {
    await page.getByRole('navigation').getByRole('link', { name: new RegExp(`^${name}`) }).click()
    const title = page.getByRole('heading', { level: 1 })
    await expect(title).toBeFocused()
  }
  expect(await page.evaluate(() => (window as unknown as { __empty: number }).__empty)).toBe(0)
})

test('with reduced motion no view transition starts; without it each page change runs one', async ({ browser }) => {
  for (const reduced of [true, false]) {
    const context = await browser.newContext({ reducedMotion: reduced ? 'reduce' : 'no-preference', viewport: { width: 1280, height: 720 } })
    const page = await context.newPage()
    await page.addInitScript(() => {
      const w = window as unknown as { __vt: number }
      w.__vt = 0
      const original = document.startViewTransition?.bind(document)
      if (original) document.startViewTransition = ((cb: never) => { w.__vt += 1; return original(cb) }) as typeof document.startViewTransition
    })
    await signInMerchant(page)
    // Signing in cross-fades the whole window in a transition of its own; only the page changes below are counted.
    await page.waitForTimeout(300)
    await page.evaluate(() => Object.assign(window, { __vt: 0 }))
    await page.getByRole('navigation').getByRole('link', { name: /^Đơn hàng/ }).click()
    await expect(page.getByRole('heading', { level: 1, name: dict.vi.orders.title })).toBeVisible()
    await page.getByRole('navigation').getByRole('link', { name: /^Tổng quan/ }).click()
    await expect(page.getByRole('heading', { level: 1, name: dict.vi.overview.title })).toBeVisible()
    const count = await page.evaluate(() => (window as unknown as { __vt: number }).__vt)
    if (reduced) expect(count).toBe(0)
    else expect(count).toBe(2)
    await context.close()
  }
})

test('Back returns to the scroll position the page was left at, and a new page starts at the top', async ({ page }) => {
  await page.setViewportSize({ width: 1280, height: 520 })
  await signInMerchant(page)
  const main = page.locator('main')
  await expect(main.getByRole('heading', { level: 1 })).toBeVisible()
  await page.waitForTimeout(600)
  await main.evaluate((el) => (el.scrollTop = 220))
  await page.waitForTimeout(100)
  await page.getByRole('navigation').getByRole('link', { name: /^Đơn hàng/ }).click()
  await expect(page.getByRole('heading', { level: 1, name: dict.vi.orders.title })).toBeVisible()
  expect(await main.evaluate((el) => el.scrollTop)).toBe(0)
  await page.goBack()
  await expect(page.getByRole('heading', { level: 1, name: dict.vi.overview.title })).toBeVisible()
  await expect.poll(() => main.evaluate((el) => el.scrollTop)).toBe(220)
})

test('a round of pages shifts nothing: layout shift stays at zero from Overview to Channel analysis and back', async ({ page }) => {
  await page.setViewportSize({ width: 1280, height: 720 })
  await signInMerchant(page)
  await page.waitForTimeout(800)
  await page.evaluate(() => {
    const w = window as unknown as { __cls: number }
    w.__cls = 0
    new PerformanceObserver((list) => {
      for (const e of list.getEntries()) w.__cls += (e as unknown as { value: number }).value
    }).observe({ type: 'layout-shift', buffered: false })
  })
  const route = [1, 2, 4, 5, 3, 0, 1, 0]
  for (const i of route) {
    await page.getByRole('navigation').getByRole('link', { name: new RegExp(`^${MERCHANT_PAGES.vi[i]}`) }).click()
    await page.waitForTimeout(500)
  }
  expect(await page.evaluate(() => (window as unknown as { __cls: number }).__cls)).toBeLessThan(0.01)
})
