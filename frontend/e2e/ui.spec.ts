// UI AC-1, AC-3, AC-5, AC-6 and AC-7: what only a browser can see, on the Overview and on Orders
// (fixture mode: the app answers from local sample data). The Overview in fixture mode must show at least
// one channel row and one waiting day, so the checks below have something to measure.
import AxeBuilder from '@axe-core/playwright'
import { expect, test, type Page } from '@playwright/test'
import { LANGS, dict, openOverview, openSurface, type Lang } from './helpers'

const SCREENS = ['overview', 'orders'] as const
type Screen = (typeof SCREENS)[number]

async function open(page: Page, screen: Screen, lang: Lang) {
  if (screen === 'overview') await openOverview(page, lang)
  else await openSurface(page, 'orders', lang)
}

// ---- UI AC-1 font and origin ------------------------------------------------------------------------

test.describe('UI AC-1 font', () => {
  test.use({ viewport: { width: 1440, height: 900 } })

  test('UI AC-1 the body font starts with Inter and the self-hosted file is loaded', async ({ page }) => {
    await openOverview(page, 'vi')
    const font = await page.evaluate(() => ({
      family: getComputedStyle(document.body).fontFamily,
      loaded: [...document.fonts].some((f) => f.family.replace(/["']/g, '') === 'Inter' && f.status === 'loaded'),
    }))
    expect(font.family.split(',')[0]!.replace(/["']/g, '').trim()).toBe('Inter')
    expect(font.loaded, 'an Inter face is loaded').toBe(true)
  })

  test('UI AC-1 while the Overview and Orders load, no request goes to another origin', async ({ page, baseURL }) => {
    const own = new URL(baseURL!).origin
    const foreign: string[] = []
    page.on('request', (r) => {
      const url = new URL(r.url())
      if (url.protocol === 'http:' || url.protocol === 'https:') if (url.origin !== own) foreign.push(r.url())
    })
    await openOverview(page, 'vi')
    await page.getByRole('navigation', { name: dict.vi.shell.navigationLabel }).getByRole('link', { name: /^Đơn hàng/ }).click()
    await expect(page.getByRole('table')).toBeVisible()
    expect(foreign).toEqual([])
  })
})

// ---- UI AC-3 the way to the language (the account button that opens Settings) at every width ---------------------------------------------------------

for (const width of [360, 390, 1024, 1440]) {
  test.describe(`UI AC-3 ${width}`, () => {
    test.use({ viewport: { width, height: 800 } })
    for (const screen of SCREENS) {
      // Changed: the header has no language switch any more; the language is chosen in Settings, opened from the account menu.
      test(`UI AC-3 the account button for Settings is visible, inside the screen, on ${screen}, and the header has no language switch`, async ({ page }) => {
        await open(page, screen, 'vi')
        await expect(page.getByRole('button', { name: dict.vi.common.language.switchToEn })).toHaveCount(0)
        // Under 1024 px the side bar sits behind the menu button.
        const opener = page.getByRole('button', { name: dict.vi.shell.openMenu })
        if (await opener.isVisible()) await opener.click()
        const control = page.locator('[data-nav-foot] button[aria-haspopup="menu"]').first()
        await expect(control).toBeVisible()
        // The side bar slides in from the left; measure once it has come to rest.
        await expect.poll(async () => (await control.boundingBox())!.x).toBeGreaterThanOrEqual(0)
        const box = (await control.boundingBox())!
        expect(box.x).toBeGreaterThanOrEqual(0)
        expect(box.x + box.width).toBeLessThanOrEqual(width)
      })
    }
  })
}

// ---- UI AC-5 shapes ---------------------------------------------------------------------------------

test.describe('UI AC-5 shapes at 1440', () => {
  test.use({ viewport: { width: 1440, height: 900 } })

  // Changed: rows are sized in rem and follow the root size: 3.5 rem body rows and 2.25 rem header rows, which is
  // 63 px and 40.5 px at the 18 px default root (56 px and 36 px at 16 px). The check reads the page's root size.
  test('UI AC-5 table body rows are 3.5 rem tall and header rows 2.25 rem', async ({ page }) => {
    await open(page, 'orders', 'vi')
    const rem = await page.evaluate(() => parseFloat(getComputedStyle(document.documentElement).fontSize))
    const rows = page.getByRole('table').getByRole('row')
    const head = (await rows.first().boundingBox())!
    const body = (await rows.nth(1).boundingBox())!
    expect(Math.abs(head.height - 2.25 * rem), `header row ${head.height}`).toBeLessThanOrEqual(1)
    expect(Math.abs(body.height - 3.5 * rem), `body row ${body.height}`).toBeLessThanOrEqual(1)
  })

  // Changed: in rem, as above (3.5 rem rows, 2.25 rem headers).
  test('UI AC-5 the rows of the Overview tables are at least 3.5 rem (a row with a wrapped chip may grow) and their headers 2.25 rem', async ({ page }) => {
    await open(page, 'overview', 'vi')
    const rem = await page.evaluate(() => parseFloat(getComputedStyle(document.documentElement).fontSize))
    const sizes = await page.evaluate(() =>
      [...document.querySelectorAll('main table')].map((table) => ({
        head: [...table.querySelectorAll('thead tr')].map((r) => r.getBoundingClientRect().height),
        // A row has a wrapped chip when one of its cells holds content on more than one line (a chip under its figure).
        body: [...table.querySelectorAll('tbody tr')].map((r) => {
          const wrapped = [...r.querySelectorAll('td')].some((cell) => {
            if (!cell.querySelector('[data-tone]')) return false
            const range = document.createRange()
            const tops: number[] = []
            for (const node of cell.querySelectorAll('*')) {
              if (node.children.length > 0 && !node.matches('[data-tone]')) continue
              range.selectNodeContents(node)
              for (const rect of range.getClientRects()) if (rect.height > 0) tops.push(rect.top)
            }
            return tops.length > 0 && Math.max(...tops) - Math.min(...tops) > 8
          })
          return { height: r.getBoundingClientRect().height, wrapped }
        }),
      })),
    )
    expect(sizes.length, 'a table on the Overview').toBeGreaterThan(0)
    for (const table of sizes) {
      for (const h of table.head) expect(Math.abs(h - 2.25 * rem)).toBeLessThanOrEqual(1)
      for (const row of table.body) {
        expect(row.height, `row height (wrapped chip: ${row.wrapped})`).toBeGreaterThanOrEqual(3.5 * rem - 1)
        if (!row.wrapped) expect(Math.abs(row.height - 3.5 * rem), `row without a wrapped chip ${row.height}`).toBeLessThanOrEqual(1)
      }
    }
  })

  for (const screen of SCREENS) {
    test(`UI AC-5 every visible button on ${screen} is at least 28 x 28`, async ({ page }) => {
      await open(page, screen, 'vi')
      const small = await page.evaluate(() => {
        const out: string[] = []
        for (const el of document.querySelectorAll<HTMLElement>('button, [role="button"]')) {
          const cs = getComputedStyle(el)
          const r = el.getBoundingClientRect()
          if (cs.display === 'none' || cs.visibility === 'hidden' || r.width <= 2 || r.height <= 2) continue
          if (r.right <= 0 || r.left >= window.innerWidth) continue
          if (r.width < 27.5 || r.height < 27.5) out.push(`"${(el.getAttribute('aria-label') ?? el.textContent ?? '').trim().slice(0, 30)}" ${Math.round(r.width)}x${Math.round(r.height)}`)
        }
        return out
      })
      expect(small).toEqual([])
    })

    test(`UI AC-5 on ${screen} every amount is tabular, right-aligned in its table, and none is red`, async ({ page }) => {
      await open(page, screen, 'vi')
      const result = await page.evaluate(() => {
        const issues: string[] = []
        let seen = 0
        const walker = document.createTreeWalker(document.querySelector('main')!, NodeFilter.SHOW_TEXT)
        for (let n = walker.nextNode(); n; n = walker.nextNode()) {
          // eslint-disable-next-line no-irregular-whitespace -- a no-break space may sit before the sign
          const text = (n.textContent ?? '').replace(/ /g, ' ').trim()
          if (!/^-?\d{1,3}(\.\d{3})* ₫$/.test(text)) continue
          const el = n.parentElement!
          seen += 1
          const cs = getComputedStyle(el)
          if (!cs.fontVariantNumeric.includes('tabular-nums')) issues.push(`${text}: not tabular (${cs.fontVariantNumeric})`)
          const [r, g, b] = (cs.color.match(/\d+(\.\d+)?/g) ?? []).map(Number) as [number, number, number]
          if (r >= 150 && g < 100 && b < 100) issues.push(`${text}: red (${cs.color})`)
          const cell = el.closest('td')
          if (cell && !['right', 'end'].includes(getComputedStyle(cell).textAlign)) issues.push(`${text}: not right-aligned in its table`)
        }
        return { seen, issues }
      })
      expect(result.seen, 'amounts on the screen').toBeGreaterThan(0)
      expect(result.issues).toEqual([])
    })
  }

  // A label note is a footnote under its figure, not a chip, so it is left out.
  test('UI AC-5 the chips of the work list are pills', async ({ page }) => {
    // The work list has its own page; the Overview no longer carries it.
    await open(page, 'overview', 'vi')
    await page.getByRole('navigation').getByRole('link', { name: /^Việc cần làm/ }).click()
    await expect(page.locator('main [data-tone]:not([data-tone="label"])').first()).toBeVisible()
    const chips = await page.evaluate(() =>
      [...document.querySelectorAll<HTMLElement>('main [data-tone]:not([data-tone="label"])')].map((el) => {
        const r = el.getBoundingClientRect()
        const radius = parseFloat(getComputedStyle(el).borderTopLeftRadius)
        return { text: el.textContent, height: r.height, radius }
      }),
    )
    expect(chips.length, 'a kind chip in the work list').toBeGreaterThan(0)
    for (const chip of chips) expect(chip.radius, chip.text ?? '').toBeGreaterThanOrEqual(chip.height / 2 - 1)
  })
})

// ---- UI AC-6 no sideways scroll ---------------------------------------------------------------------

for (const width of [360, 390, 1024, 1440]) {
  for (const lang of LANGS) {
    for (const screen of SCREENS) {
      test(`UI AC-6 ${screen} at ${width} (${lang}): the page does not scroll sideways`, async ({ page }) => {
        await page.setViewportSize({ width, height: 800 })
        await open(page, screen, lang)
        const wide = await page.evaluate(() => ({ sw: document.documentElement.scrollWidth, cw: document.documentElement.clientWidth }))
        expect(wide.sw).toBeLessThanOrEqual(wide.cw)
      })
    }
  }
}

test.describe('UI AC-6 a wide table scrolls inside its own labelled region', () => {
  test.use({ viewport: { width: 360, height: 800 } })
  for (const screen of SCREENS) {
    test(`UI AC-6 ${screen} at 360: every table wider than the screen sits in a scrolling, named region`, async ({ page }) => {
      await open(page, screen, 'vi')
      const problems = await page.evaluate(() => {
        const out: string[] = []
        for (const table of document.querySelectorAll('main table')) {
          if (table.getBoundingClientRect().width <= document.documentElement.clientWidth) continue
          let box: HTMLElement | null = null
          for (let a = table.parentElement; a && a !== document.body; a = a.parentElement) {
            const ox = getComputedStyle(a).overflowX
            if (ox === 'auto' || ox === 'scroll') {
              box = a
              break
            }
          }
          if (!box) {
            out.push('a wide table has no scroll container')
            continue
          }
          const named = (box.getAttribute('aria-label') ?? '').trim() !== '' || (box.getAttribute('aria-labelledby') ?? '').trim() !== ''
          if (!named) out.push('the scroll container of a wide table has no label')
          if (box.getBoundingClientRect().width > document.documentElement.clientWidth + 1) out.push('the scroll container is wider than the screen')
        }
        return out
      })
      expect(problems).toEqual([])
    })
  }
})

// ---- UI AC-7 axe ------------------------------------------------------------------------------------

for (const width of [1440, 390]) {
  for (const lang of LANGS) {
    for (const screen of SCREENS) {
      test(`UI AC-7 axe reports no serious or critical violation: ${screen} at ${width} (${lang})`, async ({ page }) => {
        await page.setViewportSize({ width, height: 900 })
        await open(page, screen, lang)
        const result = await new AxeBuilder({ page }).analyze()
        const bad = result.violations
          .filter((v) => v.impact === 'serious' || v.impact === 'critical')
          .map((v) => `${v.id} (${v.impact}): ${v.nodes.map((n) => n.target.join(' ')).slice(0, 4).join(' | ')}`)
        expect(bad).toEqual([])
      })
    }
  }
}

test.describe('UI AC-7 focus is visible on the Overview', () => {
  test.use({ viewport: { width: 1440, height: 900 } })
  test('UI AC-7 every element reached with Tab shows a focus ring', async ({ page }) => {
    await open(page, 'overview', 'vi')
    await page.locator('body').click({ position: { x: 1, y: 1 } })
    const hidden: string[] = []
    let seen = 0
    for (let i = 0; i < 25; i += 1) {
      await page.keyboard.press('Tab')
      const info = await page.evaluate(() => {
        const el = document.activeElement
        if (!el || el === document.body) return null
        const cs = getComputedStyle(el)
        return {
          label: `<${el.tagName.toLowerCase()}> ${(el.getAttribute('aria-label') ?? el.textContent ?? '').trim().slice(0, 30)}`,
          visible: (cs.outlineStyle !== 'none' && parseFloat(cs.outlineWidth) > 0) || cs.boxShadow !== 'none',
        }
      })
      if (!info) continue
      seen += 1
      if (!info.visible) hidden.push(info.label)
    }
    expect(seen).toBeGreaterThan(5)
    expect(hidden).toEqual([])
  })
})
