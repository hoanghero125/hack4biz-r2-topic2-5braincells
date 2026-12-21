import { expect, test, type Page } from '@playwright/test'
import { FIXTURE_IDS } from '../src/api/fixtures/data'
import { LANGS, NAV_ENTRIES, SIZES, SURFACES, dict, openSurface, type Lang } from './helpers'

// ---- measurements, run inside the page --------------------------------------------------------

/** Text that is cut off by an element that hides its overflow (deliberate ellipsis with the full value as a title or name is fine). */
function findClippedText(): string[] {
  const out: string[] = []
  const vw = window.innerWidth
  const ownText = (el: Element) =>
    [...el.childNodes].some((n) => n.nodeType === Node.TEXT_NODE && (n.textContent ?? '').trim() !== '')
  const clips = (v: string) => v === 'hidden' || v === 'clip'
  const ellipsisWithFullName = (el: Element) => {
    const full = (el.textContent ?? '').trim()
    let truncating = false
    for (let a: Element | null = el; a && a !== document.body; a = a.parentElement) {
      if (getComputedStyle(a).textOverflow === 'ellipsis') truncating = true
    }
    if (!truncating) return false
    for (let a: Element | null = el; a && a !== document.body; a = a.parentElement) {
      // Changed: a tooltip of the app's own (data-tooltip-label) offers the whole text as a title does.
      const name = `${a.getAttribute('title') ?? ''}|${a.getAttribute('aria-label') ?? ''}|${a.getAttribute('data-tooltip-label') ?? ''}`
      if (full && name.includes(full)) return true
    }
    return false
  }
  for (const el of document.body.querySelectorAll('*')) {
    if (!ownText(el)) continue
    const cs = getComputedStyle(el)
    if (cs.display === 'none' || cs.visibility === 'hidden') continue
    const r = el.getBoundingClientRect()
    if (r.width <= 2 || r.height <= 2) continue // visually hidden helper text
    if (r.right <= 0 || r.left >= vw) continue // parked off-screen (closed menu)
    const label = `<${el.tagName.toLowerCase()}> "${(el.textContent ?? '').trim().slice(0, 40)}"`
    if (el.clientWidth > 0 && el.clientHeight > 0) {
      if ((clips(cs.overflowX) && el.scrollWidth > el.clientWidth + 1) || (clips(cs.overflowY) && el.scrollHeight > el.clientHeight + 1)) {
        if (!ellipsisWithFullName(el)) out.push(`${label} is cut by its own box`)
        continue
      }
    }
    for (let a = el.parentElement; a && a !== document.body && a !== document.documentElement; a = a.parentElement) {
      const acs = getComputedStyle(a)
      const ar = a.getBoundingClientRect()
      const x = clips(acs.overflowX) && (r.right > ar.right + 1 || r.left < ar.left - 1)
      const y = clips(acs.overflowY) && (r.bottom > ar.bottom + 1 || r.top < ar.top - 1)
      if ((x || y) && !ellipsisWithFullName(el)) {
        out.push(`${label} sticks out of <${a.tagName.toLowerCase()}> that hides overflow`)
        break
      }
    }
  }
  return out
}

/** Buttons and inputs smaller than 24 x 24 CSS px (a checkbox or radio counts with its label). */
function findSmallTargets(): string[] {
  const out: string[] = []
  const vw = window.innerWidth
  for (const el of document.body.querySelectorAll<HTMLElement>('button, input:not([type=hidden]), select, textarea, [role=button]')) {
    const cs = getComputedStyle(el)
    if (cs.display === 'none' || cs.visibility === 'hidden') continue
    let r = el.getBoundingClientRect()
    if (r.right <= 0 || r.left >= vw) continue
    if (el instanceof HTMLInputElement && (el.type === 'checkbox' || el.type === 'radio')) {
      const label = el.labels?.[0] ?? el.closest('label')
      if (label) {
        const lr = label.getBoundingClientRect()
        if (lr.width * lr.height > r.width * r.height) r = lr
      }
    }
    if (r.width <= 2 && r.height <= 2) continue
    if (r.width < 23.5 || r.height < 23.5) {
      out.push(`<${el.tagName.toLowerCase()}> "${(el.getAttribute('aria-label') ?? el.textContent ?? el.getAttribute('name') ?? '').trim().slice(0, 30)}" is ${Math.round(r.width)}x${Math.round(r.height)}`)
    }
  }
  return out
}

function measureTable() {
  const table = document.querySelector('table')
  if (!table) return null
  let container: HTMLElement | null = null
  for (let a = table.parentElement; a && a !== document.body; a = a.parentElement) {
    const ox = getComputedStyle(a).overflowX
    if (ox === 'auto' || ox === 'scroll') {
      container = a
      break
    }
  }
  const width = table.getBoundingClientRect().width
  const available = container ? container.clientWidth : document.documentElement.clientWidth
  let scrolled = 0
  if (container) {
    container.scrollLeft = 120
    scrolled = container.scrollLeft
    container.scrollLeft = 0
  }
  return {
    hasContainer: container !== null,
    tableWidth: width,
    available,
    containerScrollWidth: container?.scrollWidth ?? 0,
    containerClientWidth: container?.clientWidth ?? 0,
    scrolled,
    pageScrollWidth: document.documentElement.scrollWidth,
    pageClientWidth: document.documentElement.clientWidth,
  }
}

async function boxes(page: Page, lang: Lang) {
  const t = dict[lang]
  const landmarks = {
    topBar: page.getByRole('banner').first(),
    navigation: page.getByRole('navigation', { name: t.shell.navigationLabel }).first(),
    main: page.getByRole('main').first(),
  }
  const vw = page.viewportSize()!.width
  const out: Record<string, { x: number; y: number; width: number; height: number }> = {}
  for (const [name, loc] of Object.entries(landmarks)) {
    if ((await loc.count()) === 0 || !(await loc.isVisible())) continue
    const b = await loc.boundingBox()
    if (!b || b.x + b.width <= 0 || b.x >= vw) continue // closed menu parked off-screen
    out[name] = b
  }
  return out
}

// ---- AC-8 ------------------------------------------------------------------------------------

for (const size of SIZES) {
  for (const lang of LANGS) {
    for (const surface of SURFACES) {
      test.describe(`AC-8 ${size.name} ${lang} ${surface}`, () => {
        test.use({ viewport: { width: size.width, height: size.height } })

        test(`AC-8 no horizontal page scroll, no overlap of top bar, navigation and main`, async ({ page }) => {
          await openSurface(page, surface, lang)
          const scroll = await page.evaluate(() => ({
            sw: document.documentElement.scrollWidth,
            cw: document.documentElement.clientWidth,
            bw: document.body.scrollWidth,
          }))
          expect(scroll.sw, 'document scrollWidth').toBeLessThanOrEqual(scroll.cw)
          expect(scroll.bw, 'body scrollWidth').toBeLessThanOrEqual(scroll.cw)

          const b = await boxes(page, lang)
          expect(b.main, 'a visible main area').toBeDefined()
          const names = Object.keys(b)
          for (let i = 0; i < names.length; i += 1) {
            for (let j = i + 1; j < names.length; j += 1) {
              const a = b[names[i]!]!
              const c = b[names[j]!]!
              const w = Math.min(a.x + a.width, c.x + c.width) - Math.max(a.x, c.x)
              const h = Math.min(a.y + a.height, c.y + c.height) - Math.max(a.y, c.y)
              expect(w > 1 && h > 1, `${names[i]} and ${names[j]} overlap by ${Math.round(w)}x${Math.round(h)}`).toBe(false)
            }
          }
        })

        test(`AC-8 no text is clipped, and every button and input is at least 24x24`, async ({ page }) => {
          await openSurface(page, surface, lang)
          expect(await page.evaluate(findClippedText), 'clipped text').toEqual([])
          expect(await page.evaluate(findSmallTargets), 'small targets').toEqual([])
        })

        // Below 560 px the orders are cards: each carries its order date on a labelled line.
        if (surface === 'orders' && size.width === 390) {
          test(`API AC-2 each card shows the order date as dd/MM/yyyy under its label`, async ({ page }) => {
            await openSurface(page, surface, lang)
            const cards = page.getByRole('list', { name: dict[lang].orders.table.caption }).getByRole('listitem')
            const count = await cards.count()
            expect(count).toBeGreaterThan(0)
            for (let i = 0; i < count; i += 1) {
              const line = cards.nth(i).locator('div', { hasText: new RegExp(`^${dict[lang].orders.table.columns.orderTime}`) }).last()
              await expect(line).toBeVisible()
              expect((await line.innerText()).replace(dict[lang].orders.table.columns.orderTime, '').trim()).toMatch(/^\d{2}\/\d{2}\/\d{4}$/)
            }
          })
        }
        if (surface === 'orders' && size.width > 390) {
          test(`API AC-2 the order date column is visible, not clipped, and shows dd/MM/yyyy`, async ({ page }) => {
            await openSurface(page, surface, lang)
            const table = page.getByRole('table')
            // The list opens sorted by exposure, so the order date column is found by its name.
            const sorted = table.getByRole('columnheader').filter({ hasText: dict[lang].orders.table.columns.orderTime }).first()
            await expect(sorted, 'the order date column').toBeVisible()
            const index = await table.getByRole('columnheader').evaluateAll((hs, name) => hs.findIndex((h) => (h.textContent ?? '').includes(name)), dict[lang].orders.table.columns.orderTime)
            expect(index).toBeGreaterThanOrEqual(0)
            const cells = await table.getByRole('row').locator(`td:nth-child(${index + 1})`).allInnerTexts()
            expect(cells.length).toBeGreaterThan(0)
            for (const text of cells) expect(text.trim()).toMatch(/^\d{2}\/\d{2}\/\d{4}$/)
            const unclipped = await sorted.evaluate((h) => [...h.querySelectorAll('*'), h].every((e) => e.scrollWidth <= e.clientWidth + 1))
            expect(unclipped, 'the header text is not cut off').toBe(true)
          })
        }

        if (surface !== 'signIn' && surface !== 'bank') {
          test(`AC-8 the table scrolls inside its own area when it is wider than the screen`, async ({ page }) => {
            await openSurface(page, surface, lang)
            // Below 560 px the orders are a list of cards: nothing scrolls, and the page keeps to the screen.
            if (size.width === 390) {
              await expect(page.getByRole('table')).toHaveCount(0)
              const wide = await page.evaluate(() => ({ sw: document.documentElement.scrollWidth, cw: document.documentElement.clientWidth }))
              expect(wide.sw).toBeLessThanOrEqual(wide.cw)
              return
            }
            const m = (await page.evaluate(measureTable))!
            expect(m, 'a table on the page').not.toBeNull()
            expect(m.pageScrollWidth).toBeLessThanOrEqual(m.pageClientWidth)
            if (m.tableWidth > m.available + 1) {
              expect(m.hasContainer, 'a scroll container around the wide table').toBe(true)
              expect(m.containerScrollWidth).toBeGreaterThan(m.containerClientWidth)
              expect(m.scrolled, 'the container scrolls sideways').toBeGreaterThan(0)
            }
          })
        }
      })
    }
  }
}

// ---- navigation at each size -----------------------------------------------------------------

// Changed (UI AC-2): the six product groups became the entries of the screens that exist.

for (const lang of LANGS) {
  for (const size of SIZES.filter((s) => s.width > 390)) {
    test.describe(`AC-2 AC-8 ${size.name} ${lang} fixed navigation`, () => {
      test.use({ viewport: { width: size.width, height: size.height } })
      test('AC-2 the left navigation is visible without a menu button, on the left, with its entries unclipped', async ({ page }) => {
        await openSurface(page, 'orders', lang)
        const t = dict[lang]
        const nav = page.getByRole('navigation', { name: t.shell.navigationLabel })
        await expect(nav).toBeVisible()
        await expect(page.getByRole('button', { name: t.shell.openMenu })).toBeHidden()
        const nb = (await nav.boundingBox())!
        const mb = (await page.getByRole('main').boundingBox())!
        expect(nb.x).toBeLessThanOrEqual(1)
        expect(nb.x + nb.width, 'navigation is left of main').toBeLessThanOrEqual(mb.x + 1)
        for (const entry of NAV_ENTRIES[lang]) {
          const item = nav.getByText(entry, { exact: true })
          await expect(item).toBeVisible()
          const fits = await item.evaluate((e) => e.scrollWidth <= e.clientWidth + 1 || getComputedStyle(e).display === 'inline')
          expect(fits, `${entry} is not clipped`).toBe(true)
        }
      })
    })
  }

  test.describe(`AC-2 AC-8 390x844 ${lang} menu button`, () => {
    test.use({ viewport: { width: 390, height: 844 } })
    test('AC-2 the navigation sits behind a menu button that opens it with all entries visible and unclipped', async ({ page }) => {
      await openSurface(page, 'orders', lang)
      const t = dict[lang]
      const open = page.getByRole('button', { name: t.shell.openMenu })
      await expect(open).toBeVisible()
      await open.click()
      const nav = page.getByRole('navigation', { name: t.shell.navigationLabel })
      await expect(nav).toBeVisible()
      await expect.poll(async () => (await nav.boundingBox())?.x ?? -9999).toBeGreaterThanOrEqual(-1)
      for (const entry of NAV_ENTRIES[lang]) {
        const item = nav.getByText(entry, { exact: true })
        await expect(item).toBeVisible()
        const box = (await item.boundingBox())!
        expect(box.x).toBeGreaterThanOrEqual(0)
        expect(box.x + box.width, `${entry} fits in the screen`).toBeLessThanOrEqual(390)
        const fits = await item.evaluate((e) => e.scrollWidth <= e.clientWidth + 1 || getComputedStyle(e).display === 'inline')
        expect(fits, `${entry} is not clipped`).toBe(true)
      }
      expect(await page.evaluate(() => document.documentElement.scrollWidth <= document.documentElement.clientWidth)).toBe(true)
    })
    test('AC-2 the open menu can be closed with its close button', async ({ page }) => {
      await openSurface(page, 'orders', lang)
      const t = dict[lang]
      await page.getByRole('button', { name: t.shell.openMenu }).click()
      await page.getByRole('button', { name: t.shell.closeMenu }).first().click()
      await expect(page.getByRole('button', { name: t.shell.openMenu })).toBeVisible()
      await expect.poll(async () => {
        const nav = page.getByRole('navigation', { name: t.shell.navigationLabel })
        if (!(await nav.isVisible())) return 'hidden'
        // The drawer may finish sliding out between the two reads: hidden, the role no longer finds it, so the box is
        // read with a short wait and a drawer that has gone counts as hidden (waiting on it hung the poll past its 5 s).
        const b = await nav.boundingBox({ timeout: 250 }).catch(() => null)
        return b === null || b.x + b.width <= 1 ? 'hidden' : 'shown'
      }).toBe('hidden')
    })
  })
}

// ---- AC-6 right-aligned money -----------------------------------------------------------------

test('AC-6 money cells are right-aligned in the browser', async ({ page }) => {
  await openSurface(page, 'orders', 'vi')
  const id = FIXTURE_IDS.largeAmountLongCodesOrderId
  const row = page.getByRole('row').filter({ hasText: id })
  const cells = row.getByRole('cell')
  const amountCell = cells.filter({ hasText: /\d{1,3}(\.\d{3}){2,}/ }).first()
  await expect(amountCell).toBeVisible()
  const align = await amountCell.evaluate((e) => getComputedStyle(e).textAlign)
  expect(['right', 'end']).toContain(align)
})

test('AC-6 the long amount, channel and provider codes of the largest order stay inside their row', async ({ page }) => {
  await openSurface(page, 'orders', 'vi')
  const row = page.getByRole('row').filter({ hasText: FIXTURE_IDS.largeAmountLongCodesOrderId })
  await expect(row).toContainText(/4\.\d{3}\.\d{3}\.\d{3}/)
  const rb = (await row.boundingBox())!
  expect(rb.height, 'row is not blown up by long codes').toBeLessThan(200)
})
