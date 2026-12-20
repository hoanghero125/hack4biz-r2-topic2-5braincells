// Larger text must not break layouts whose breakpoints are in pixels: they follow the root size, and
// parts that cannot fit side by side stack instead of being cut.
import { expect, test, type Locator } from '@playwright/test'
import { FIXTURE_IDS } from '../src/api/fixtures/data'
import { LANGS, dict, followNavEntry, signInMerchant } from './helpers'
import { openScreen, storeAppearance } from './screens'

const SIZES = ['small', 'default', 'large', 'xlarge'] as const

/** Null when the box (with a margin for an outline) lies, sideways, inside every ancestor that clips or scrolls; else which one cuts it. */
async function notClipped(locator: Locator, margin: number) {
  return locator.evaluate((el, m) => {
    const r = el.getBoundingClientRect()
    const want = { l: r.left - m, t: r.top - m, r: r.right + m, b: r.bottom + m }
    for (let p = el.parentElement; p; p = p.parentElement) {
      const o = getComputedStyle(p)
      if (o.overflowX === 'visible' && o.overflowY === 'visible') continue
      const pr = p.getBoundingClientRect()
      // Sideways only: a box that scrolls up and down is allowed to hold what is further down.
      const clipsY = o.overflowY === 'hidden' || o.overflowY === 'clip'
      if (want.l < pr.left - 0.5 || want.r > pr.right + 0.5 || (clipsY && (want.t < pr.top - 0.5 || want.b > pr.bottom + 0.5))) return `clipped by <${p.tagName.toLowerCase()} class="${p.className.toString().slice(0, 60)}">`
    }
    return null
  }, margin)
}

/** Focuses the control with the keyboard path (so :focus-visible applies) and checks that its ring is drawn and not cut off. */
async function ringShows(control: Locator) {
  await control.evaluate((el) => {
    // A script focus after a pointer click is not "focus-visible" by itself: leave and come back as the keyboard does.
    ;(el as HTMLElement).blur()
    ;(el as HTMLElement).focus({ focusVisible: true } as FocusOptions)
  })
  await expect(control).toBeFocused()
  const ring = await control.evaluate((el) => {
    const cs = getComputedStyle(el)
    return { style: cs.outlineStyle, width: parseFloat(cs.outlineWidth), offset: parseFloat(cs.outlineOffset) }
  })
  expect(ring.style, 'an outline is drawn').not.toBe('none')
  expect(ring.width).toBeGreaterThanOrEqual(2)
  expect(await notClipped(control, Math.max(ring.offset + ring.width, 0))).toBeNull()
}

for (const width of [1280, 1440]) {
  for (const size of ['large', 'xlarge'] as const) {
    test.describe(`${size} text at ${width}`, () => {
      test.use({ viewport: { width, height: 800 } })

      test('Overview: the To do table shows its amount and action without sideways scroll, or the columns stack', async ({ page }) => {
        await storeAppearance(page, 'light', size)
        await openScreen(page, 'overview', 'vi')
        const table = page.getByRole('main').getByRole('table').first()
        await expect(table).toBeVisible()
        const state = await table.evaluate((el) => {
          let box: HTMLElement | null = el.parentElement
          while (box && getComputedStyle(box).overflowX === 'visible') box = box.parentElement
          const scroller = box ?? document.documentElement
          return { over: scroller.scrollWidth - scroller.clientWidth, tableWidth: el.getBoundingClientRect().width, boxWidth: scroller.getBoundingClientRect().width }
        })
        expect(state.over, `the table (${Math.round(state.tableWidth)} px) in its box (${Math.round(state.boxWidth)} px) scrolls sideways`).toBeLessThanOrEqual(1)
        const action = page.getByRole('main').getByRole('button', { name: /^Quyết định/ }).first()
        await expect(action).toBeVisible()
        expect(await notClipped(action, 0)).toBeNull()
      })

      test('the case file shows all five tabs', async ({ page }) => {
        await storeAppearance(page, 'light', size)
        await openScreen(page, 'case', 'vi')
        const list = page.getByRole('tablist').first()
        await expect(list.getByRole('tab')).toHaveCount(5)
        const fits = await list.evaluate((el) => {
          const r = el.getBoundingClientRect()
          return { scrolls: el.scrollWidth - el.clientWidth, outside: [...el.querySelectorAll('[role="tab"]')].filter((t) => t.getBoundingClientRect().right > r.right + 1).length }
        })
        expect(fits.scrolls).toBeLessThanOrEqual(1)
        expect(fits.outside).toBe(0)
      })
    })
  }
}

for (const width of [1280, 1440]) {
  for (const size of SIZES) {
    for (const lang of LANGS) {
      test(`Overview at ${width}, ${size}, ${lang}: every figure and its label chip stay inside their card`, async ({ page }) => {
        await page.setViewportSize({ width, height: 800 })
        await storeAppearance(page, 'light', size)
        await openScreen(page, 'overview', lang)
        const stray = await page.getByRole('main').evaluate((main) => {
          const out: string[] = []
          for (const card of main.querySelectorAll('section[aria-label] > article')) {
            const cr = card.getBoundingClientRect()
            for (const child of card.querySelectorAll('*')) {
              const r = child.getBoundingClientRect()
              if (r.width === 0 || r.height === 0) continue
              if (r.right > cr.right + 1 || r.left < cr.left - 1) out.push(`${(child.textContent ?? '').trim().slice(0, 30)} ends ${Math.round(r.right)} > ${Math.round(cr.right)}`)
            }
          }
          return out
        })
        expect(stray).toEqual([])
      })
    }
  }
}

test.describe('keyboard focus is visible on segmented controls and in cards with clipped corners', () => {
  test.use({ viewport: { width: 1280, height: 800 } })

  test('the channel grouping toggle', async ({ page }) => {
    await openScreen(page, 'channels', 'vi')
    for (const b of await page.getByRole('group', { name: dict.vi.channels.measures.groupLabel }).getByRole('button').all()) await ringShows(b)
  })

  test('the rows of the sign-in list', async ({ page }) => {
    await page.goto('/')
    const rows = page.getByRole('list').getByRole('button')
    await expect(rows.first()).toBeVisible()
    await ringShows(rows.first())
    await ringShows(rows.last())
  })

  test('the text-size tiles, the colour cards and the language rows in Settings', async ({ page }) => {
    await openScreen(page, 'settings', 'vi')
    const dialog = page.locator('dialog[open]')
    // The radios are hidden inputs drawn as boxes: the ring is on the box beside the focused input.
    const radios = dialog.getByRole('radio')
    const count = await radios.count()
    expect(count).toBeGreaterThan(5)
    for (let i = 0; i < count; i += 1) {
      await radios.nth(i).evaluate((el) => {
        ;(el as HTMLElement).blur()
        ;(el as HTMLElement).focus({ focusVisible: true } as FocusOptions)
      })
      // A radio drawn as a box (cards, tiles) shows the ring on the box beside it; a plain radio (the language rows) shows its own.
      const drawn = await radios.nth(i).evaluate((el) => el.classList.contains('sr-only'))
      const box = drawn ? radios.nth(i).locator('xpath=following-sibling::span[1]') : radios.nth(i)
      const ring = await box.evaluate((el) => {
        const cs = getComputedStyle(el)
        return { style: cs.outlineStyle, width: parseFloat(cs.outlineWidth) }
      })
      expect(ring.style).not.toBe('none')
      expect(ring.width).toBeGreaterThanOrEqual(2)
    }
  })
})

test('the order panel opens and nothing runs past the window at Extra large, at 1280 and 1440', async ({ page }) => {
  for (const width of [1280, 1440]) {
    await page.setViewportSize({ width, height: 800 })
    await storeAppearance(page, 'light', 'xlarge')
    await signInMerchant(page)
    await followNavEntry(page, /^Đơn hàng/)
    await page.getByRole('row').filter({ hasText: FIXTURE_IDS.largeAmountLongCodesOrderId }).first().click()
    await expect(page.getByRole('dialog', { name: new RegExp(`^${dict.vi.orders.detail.title}`) }).or(page.getByRole('complementary', { name: new RegExp(`^${dict.vi.orders.detail.title}`) })).first()).toBeVisible()
    expect(await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth)).toBeLessThanOrEqual(0)
  }
})

test.describe('Orders table fits its box', () => {
  for (const [size, width] of [['xlarge', 1280], ['large', 1280], ['xlarge', 1440], ['large', 1440]] as const) {
    test(`at ${size} and ${width}: no sideways scroll, the last column is not hidden behind one`, async ({ page }) => {
      await page.setViewportSize({ width, height: 800 })
      await storeAppearance(page, 'light', size)
      await openScreen(page, 'orders', 'vi')
      const table = page.getByRole('table')
      await expect(table).toBeVisible()
      const m = await table.evaluate((el) => {
        let box: HTMLElement | null = el.parentElement
        while (box && getComputedStyle(box).overflowX === 'visible') box = box.parentElement
        return { table: Math.round(el.getBoundingClientRect().width), box: Math.round(box?.clientWidth ?? 0), over: box ? box.scrollWidth - box.clientWidth : 0 }
      })
      expect(m.over, `table ${m.table} px in a box of ${m.box} px`).toBeLessThanOrEqual(1)
    })
  }
})

for (const size of ['default', 'small'] as const) {
  for (const width of [1024, 1280, 1440]) {
    test(`Orders at ${size} and ${width} shows all seven column headers`, async ({ page }) => {
      await page.setViewportSize({ width, height: 800 })
      await storeAppearance(page, 'light', size)
      await openScreen(page, 'orders', 'vi')
      const heads = page.getByRole('table').locator('thead th')
      await expect(heads).toHaveCount(7)
      for (const h of await heads.all()) await expect(h).toBeVisible()
    })
  }
}
