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
