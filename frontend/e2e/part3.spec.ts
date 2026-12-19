import { expect, test, type Page } from '@playwright/test'
import { FIXTURE_IDS } from '../src/api/fixtures/data'
import { LANGS, dict, followNavEntry, signInMerchant, switchLanguage, type Lang } from './helpers'

// Part 3: the investigation tab, the overview and the sign-in page at the widths of the demo.
const WIDTHS = [1024, 1280, 1440]

/** Everything in `root` that runs past its right edge or the window's, as a short list of names. */
async function spill(root: ReturnType<Page['locator']>) {
  return root.evaluate((el) => {
    const edge = el.getBoundingClientRect().right
    const out: string[] = []
    for (const child of el.querySelectorAll('*')) {
      const r = child.getBoundingClientRect()
      if (r.width === 0 || r.height === 0) continue
      if (r.right > edge + 1 && getComputedStyle(child).position !== 'fixed') out.push(`${(child.textContent ?? '').trim().slice(0, 30)} ends ${Math.round(r.right)} > ${Math.round(edge)}`)
    }
    if (document.documentElement.scrollWidth > window.innerWidth + 1) out.push('the page scrolls sideways')
    return out
  })
}

async function openInvestigation(page: Page, width: number, lang: Lang) {
  await page.setViewportSize({ width, height: 800 })
  await signInMerchant(page)
  await followNavEntry(page, /^Đơn hàng/)
  if (lang === 'en') await switchLanguage(page, 'en')
  await page.getByRole('link', { name: FIXTURE_IDS.exceptionOrderId, exact: true }).click()
  await page.getByRole('tab', { name: dict[lang].caseFile.tabs.investigation }).click()
  const panel = page.getByRole('tabpanel')
  await expect(panel.getByRole('region', { name: dict[lang].caseFile.investigation.verdict })).toBeVisible()
  return panel
}

for (const width of WIDTHS) {
  for (const lang of LANGS) {
    test(`Investigation tab at ${width} ${lang}: verdict before hypotheses, rejected ones collapsed, nothing cut`, async ({ page }) => {
      const panel = await openInvestigation(page, width, lang)
      const c = dict[lang].caseFile.investigation
      const verdict = await panel.getByRole('region', { name: c.verdict }).boundingBox()
      const hypotheses = await panel.getByRole('heading', { name: c.hypothesesTitle }).boundingBox()
      expect(verdict!.y).toBeLessThan(hypotheses!.y)
      // from 1280 the verdict and the start of the leading hypothesis are in the first screen; at 1024 the proposal card stacks above the tab
      if (width >= 1280) expect(hypotheses!.y).toBeLessThan(500)
      else expect(verdict!.y).toBeLessThan(800)
      const toggle = panel.getByRole('button', { name: new RegExp(lang === 'vi' ? 'bác bỏ' : 'rejected') })
      await expect(toggle).toHaveAttribute('aria-expanded', 'false')
      await toggle.click()
      await expect(toggle).toHaveAttribute('aria-expanded', 'true')
      expect(await spill(panel)).toEqual([])
    })
  }
}

for (const width of WIDTHS) {
  for (const lang of LANGS) {
    test(`Overview at ${width}x720 ${lang}: the owed figure leads, and the figures and the first work rows are above the fold`, async ({ page }) => {
      await page.setViewportSize({ width, height: 720 })
      await signInMerchant(page)
      if (lang === 'en') await switchLanguage(page, 'en')
      const cards = dict[lang].overview.cards
      const owed = page.getByRole('article').filter({ has: page.getByRole('heading', { name: cards.owed.title }) })
      const figure = owed.getByRole('link').first()
      await expect(figure).toBeVisible()
      const sizeOf = (box: ReturnType<Page['locator']>) => box.evaluate((el) => parseFloat(getComputedStyle(el).fontSize))
      const other = page.getByRole('article').filter({ has: page.getByRole('heading', { name: cards.earned.title }) }).locator('.font-display')
      expect(await sizeOf(figure.locator('xpath=..'))).toBeGreaterThan(await sizeOf(other))
      const first = page.getByRole('row').nth(1)
      const box = (await first.boundingBox())!
      expect(box.y + box.height).toBeLessThanOrEqual(720)
      expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true)
    })
  }
}

for (const width of WIDTHS) {
  for (const lang of LANGS) {
    test(`Sign-in at ${width} ${lang}: grouped, searchable, aligned and nothing cut`, async ({ page }) => {
      await page.setViewportSize({ width, height: 800 })
      await page.goto('/')
      await expect(page.getByRole('searchbox')).toBeFocused()
      if (lang === 'en') await switchLanguage(page, 'en')
      const s = dict[lang].signIn
      const search = page.getByRole('searchbox', { name: s.searchLabel })
      await expect(page.getByRole('heading', { level: 3 }).first()).toHaveText(s.bankGroup)
      // the logo and the title start on one left edge
      const logo = (await page.getByRole('img', { name: dict[lang].common.appName }).first().boundingBox())!
      const title = (await page.getByRole('heading', { level: 1 }).boundingBox())!
      expect(Math.abs(logo.x - title.x)).toBeLessThanOrEqual(2)
      await search.fill('zzz')
      await expect(page.getByText(s.noMatch.replace('{query}', 'zzz'))).toBeVisible()
      await search.fill('')
      expect(await spill(page.locator('main'))).toEqual([])
    })
  }
}

for (const width of WIDTHS) {
  for (const lang of LANGS) {
    test(`Side bar at ${width}x720 ${lang}: no entry wraps, one left edge, one height, no scrolling`, async ({ page }) => {
      await page.setViewportSize({ width, height: 720 })
      await signInMerchant(page)
      if (lang === 'en') await switchLanguage(page, 'en')
      const nav = page.getByRole('navigation', { name: dict[lang].shell.navigationLabel })
      const links = nav.getByRole('link')
      await expect(links).toHaveCount(6)
      const boxes = await links.evaluateAll((els) => els.map((el) => {
        const r = el.getBoundingClientRect()
        const label = el.querySelector('span.truncate') as HTMLElement
        return { h: r.height, x: r.x, truncated: label.scrollWidth > label.clientWidth, lines: label.getClientRects().length }
      }))
      for (const b of boxes) {
        expect(b.truncated).toBe(false)
        expect(b.lines).toBe(1)
        expect(b.h).toBe(boxes[0]!.h)
        expect(b.x).toBe(boxes[0]!.x)
      }
      const logo = (await nav.getByRole('img').boundingBox())!
      const heading = await nav.locator('[role="group"] > p').first().evaluate((el) => ({ x: el.getBoundingClientRect().x + parseFloat(getComputedStyle(el).paddingLeft) }))
      const avatar = (await nav.locator('[data-nav-foot] > span').boundingBox())!
      // the logo, the group headings, the icons and the foot start on one left edge
      const icon = (await links.first().locator('svg').boundingBox())!
      for (const x of [logo.x, heading.x, avatar.x]) expect(Math.abs(x - icon.x)).toBeLessThanOrEqual(4)
      expect(await nav.evaluate((el) => el.scrollHeight <= el.clientHeight)).toBe(true)
      expect(await spill(nav)).toEqual([])
    })
  }
}

// Part 3, E: moving between pages.
const MERCHANT_PAGES: Record<Lang, string[]> = {
  vi: ['Tổng quan', 'Đơn hàng', 'Việc cần làm', 'Đang trên đường về', 'Đề xuất và phê duyệt', 'Phân tích kênh'],
  en: ['Overview', 'Orders', 'To do', 'On the way', 'Proposals and approvals', 'Channel analysis'],
}

async function headerSpots(page: Page) {
  return page.evaluate(() => {
    const at = (sel: string) => {
      const r = document.querySelector(sel)!.getBoundingClientRect()
      return [Math.round(r.x), Math.round(r.y), Math.round(r.width), Math.round(r.height)]
    }
    return { pill: at('main header [role="status"]'), language: at('main header [role="group"]') }
  })
}

for (const lang of LANGS) {
  test(`the header keeps its pill and language switch in the same place on every merchant page and the case file (${lang})`, async ({ page }) => {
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
