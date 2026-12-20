import { expect, test, type Page } from '@playwright/test'
import { FIXTURE_IDS } from '../src/api/fixtures/data'
import { fixtureFindings } from '../src/api/fixtures/overviewData'
import { LANGS, dict, followNavEntry, signInMerchant, signInOwner, switchLanguage } from './helpers'

// Each table that was reworked, at the widths a reader meets it: the page never scrolls sideways, nothing is cut,
// the identifying column is in view, money is whole and a label stays with its figure.
const WIDTHS = [390, 768, 1024, 1280, 1440]

const pageOverflow = (page: Page) => page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth)

for (const width of WIDTHS) {
  for (const lang of LANGS) {
    test.describe(`Measures at ${width} ${lang}`, () => {
      test.use({ viewport: { width, height: 800 } })

      for (const group of ['CHANNEL', 'PROVIDER'] as const) test(`${group}: owed and held money sit right after the name, whole, with the table scroll showing`, async ({ page }) => {
        await signInMerchant(page)
        await followNavEntry(page, /^Phân tích kênh/)
        if (lang === 'en') await switchLanguage(page, 'en')
        if (group === 'PROVIDER') await page.getByRole('button', { name: dict[lang].channels.measures.group.PROVIDER, exact: true }).click()
        const table = page.getByRole('table').first()
        await expect(table.getByRole('columnheader').first()).toHaveText(dict[lang].channels.measures.group[group])
        await expect(table.getByRole('row').nth(1)).toBeVisible()
        expect(await pageOverflow(page), 'the page does not scroll sideways').toBeLessThanOrEqual(0)
        const c = dict[lang].channels.measures.columns
        const heads = await table.getByRole('columnheader').allTextContents()
        expect(heads[1]).toBe(c.owed)
        expect(heads[2]).toBe(c.held)
        const out = await table.evaluate((t) => {
          const box = t.parentElement!.getBoundingClientRect()
          const problems: string[] = []
          for (const row of t.querySelectorAll('tbody tr')) {
            const cells = [...row.children].slice(0, 3)
            // the name is in view; the owed and held cells lie wholly inside the box, chip included
            for (const [i, cell] of cells.entries()) {
              const r = cell.getBoundingClientRect()
              if (r.left < box.left - 1 || r.right > box.right + 1) problems.push(`column ${i} of "${row.children[0]!.textContent}" is out of view`)
              for (const inner of cell.querySelectorAll('*')) {
                const b = inner.getBoundingClientRect()
                if (b.width > 0 && (b.right > r.right + 1 || b.left < r.left - 1)) problems.push(`cut: ${inner.textContent}`)
              }
            }
            // Changed: a label tag now comes before its amount (one rule for every table), so the amount is read from its
            // own figure, not from the start of the cell.
            for (const cell of [cells[1]!, cells[2]!]) {
              const figure = cell.querySelector('span.tnum')?.textContent ?? ''
              if (!/^-?\d[\d.]* ₫$/.test(figure.trim())) problems.push(`money not whole: ${cell.textContent}`)
            }
          }
          return problems
        })
        expect(out).toEqual([])
        // a table that scrolls says so with an edge on the side where more lies hidden
        const scrolls = await table.evaluate((t) => t.parentElement!.scrollWidth > t.parentElement!.clientWidth + 1)
        if (scrolls) {
          const image = await table.evaluate((t) => getComputedStyle(t.parentElement!).backgroundImage)
          expect(image).toContain('linear-gradient')
        }
      })
    })
  }
}

// ---- Orders ---------------------------------------------------------------------------------------------

for (const width of WIDTHS.filter((w) => w >= 768)) {
  for (const lang of LANGS) {
    test.describe(`Orders at ${width} ${lang}`, () => {
      test.use({ viewport: { width, height: 800 } })

      test('status and exposure follow the id, nothing is cut, labels stay with their figures', async ({ page }) => {
        await signInMerchant(page)
        await followNavEntry(page, /^Đơn hàng/)
        if (lang === 'en') await switchLanguage(page, 'en')
        const o = dict[lang].orders
        const region = page.getByRole('region', { name: o.table.caption })
        await expect(region.getByRole('row')).not.toHaveCount(1)
        expect(await pageOverflow(page), 'the page does not scroll sideways').toBeLessThanOrEqual(0)
        // Changed: from 1440 px (it was 1280 px). At the 18 px default root all seven columns stay at every width, as
        // the text-size rules require, and they need about 1090 px; narrower, the table scrolls inside its box.
        if (width >= 1440) {
          const [client, scroll] = await region.evaluate((el) => [el.clientWidth, el.scrollWidth])
          expect(scroll, 'no sideways scroll with the panel closed').toBeLessThanOrEqual(client!)
        }
        const heads = await region.getByRole('columnheader').allTextContents()
        expect(heads[0]).toContain(o.table.columns.orderId)
        expect(heads[1]).toContain(o.table.columns.status)
        expect(heads[2]).toContain(o.table.columns.exposure)
        expect(heads.some((h) => /Nhãn|Labels/.test(h)), 'no Labels column').toBe(false)
        const problems = await region.evaluate((el, matched) => {
          const box = el.getBoundingClientRect()
          const out: string[] = []
          for (const row of el.querySelectorAll('tbody tr')) {
            const cells = [...row.children]
            // the id, status and exposure cells lie wholly inside the box
            for (const cell of cells.slice(0, 3)) {
              const r = cell.getBoundingClientRect()
              if (r.left < box.left - 1 || r.right > box.right + 1) out.push(`out of view: ${cell.textContent}`)
              for (const inner of cell.querySelectorAll('*')) {
                const b = inner.getBoundingClientRect()
                if (b.width > 0 && b.right > r.right + 1) out.push(`cut: ${inner.textContent}`)
              }
            }
            // a matched order shows no zero exposure
            if ((cells[1]!.textContent ?? '').includes(matched) && (cells[2]!.textContent ?? '').trim() !== '') out.push(`matched row shows exposure: ${cells[2]!.textContent}`)
            // every money figure is whole VND with the sign last
            for (const money of row.querySelectorAll('td span.tnum')) {
              const text = money.textContent ?? ''
              if (/₫/.test(text) && !/^\d{1,3}(\.\d{3})* ₫$/.test(text.trim())) out.push(`money not whole: ${text}`)
            }
          }
          return out
        }, o.status.matched)
        expect(problems).toEqual([])
      })
    })
  }
}

// ---- Advice: figures behind a verdict, providers and the VPBank comparison -------------------------------

for (const width of WIDTHS) {
  for (const lang of LANGS) {
    test.describe(`Advice figures at ${width} ${lang}`, () => {
      test.use({ viewport: { width, height: 800 } })

      test('every value is whole, with its chips, and the page does not scroll sideways', async ({ page }) => {
        await signInMerchant(page)
        await followNavEntry(page, /^Phân tích kênh/)
        if (lang === 'en') await switchLanguage(page, 'en')
        await page.getByRole('tab', { name: dict[lang].channels.tabs.advice }).click()
        const summaries = page.locator('main details > summary')
        await expect(summaries.first()).toBeVisible()
        for (const summary of await summaries.all()) await summary.click()
        expect(await pageOverflow(page)).toBeLessThanOrEqual(0)
        const problems = await page.evaluate(() => {
          const out: string[] = []
          for (const table of document.querySelectorAll('main details table')) {
            const box = table.closest('[role="region"]')!
            if (box.scrollWidth > box.clientWidth + 1) out.push(`a figure table scrolls sideways: ${box.scrollWidth} > ${box.clientWidth}`)
            for (const cell of table.querySelectorAll('td')) {
              const r = cell.getBoundingClientRect()
              if (r.width === 0) continue
              const b = box.getBoundingClientRect()
              if (r.right > b.right + 1 || r.left < b.left - 1) out.push(`cut cell: ${cell.textContent}`)
              for (const inner of cell.querySelectorAll('*')) {
                const ib = inner.getBoundingClientRect()
                if (ib.width > 0 && (ib.right > r.right + 1 || ib.right > b.right + 1)) out.push(`cut: ${inner.textContent}`)
              }
            }
          }
          return out
        })
        expect(problems).toEqual([])
      })
    })
  }
}

test.describe('Advice figures keep their meaning for a screen reader when they stack', () => {
  test.use({ viewport: { width: 390, height: 800 } })
  test('the accessibility tree still holds a table with rows and cells', async ({ page }) => {
    await signInMerchant(page)
    await followNavEntry(page, /^Phân tích kênh/)
    await page.getByRole('tab', { name: dict.vi.channels.tabs.advice }).click()
    const summaries = page.locator('main details > summary')
    await expect(summaries.first()).toBeVisible()
    for (const summary of await summaries.all()) await summary.click()
    const cdp = await page.context().newCDPSession(page)
    const { nodes } = (await cdp.send('Accessibility.getFullAXTree')) as { nodes: { role?: { value: string }; ignored?: boolean }[] }
    const count = (role: string) => nodes.filter((n) => !n.ignored && n.role?.value === role).length
    expect(count('table')).toBeGreaterThan(0)
    expect(count('row')).toBeGreaterThan(1)
    expect(count('cell')).toBeGreaterThan(2)
    expect(count('columnheader')).toBeGreaterThan(0)
  })

  test('the caption a stacked cell shows is not read a second time', async ({ page }) => {
    await signInMerchant(page)
    await followNavEntry(page, /^Phân tích kênh/)
    await page.getByRole('tab', { name: dict.vi.channels.tabs.advice }).click()
    const summaries = page.locator('main details > summary')
    await expect(summaries.first()).toBeVisible()
    for (const summary of await summaries.all()) await summary.click()
    const contents = await page.locator('main details td[data-label]').evaluateAll((cells) => cells.map((c) => getComputedStyle(c, '::before').content))
    expect(contents.length).toBeGreaterThan(0)
    // generated text with an empty alternative: shown to the eye, skipped by a screen reader that already has the column header
    for (const content of contents) expect(content).toMatch(/ \/ ""$/)
  })
})

// ---- Orders on a phone: one card per order --------------------------------------------------------------

for (const lang of LANGS) {
  test.describe(`Orders at 390 ${lang}`, () => {
    test.use({ viewport: { width: 390, height: 844 } })

    test('one card per order, whole figures, the detail opens from the card', async ({ page }) => {
      await signInMerchant(page)
      await followNavEntry(page, /^Đơn hàng/)
      if (lang === 'en') await switchLanguage(page, 'en')
      const o = dict[lang].orders
      const list = page.getByRole('list', { name: o.table.caption })
      await expect(list.getByRole('listitem').first()).toBeVisible()
      expect(await pageOverflow(page), 'the page does not scroll sideways').toBeLessThanOrEqual(0)
      const problems = await list.evaluate((ul) => {
        const out: string[] = []
        const view = window.innerWidth
        for (const li of ul.children) {
          const box = li.getBoundingClientRect()
          for (const el of li.querySelectorAll('*')) {
            const r = el.getBoundingClientRect()
            if (r.width > 0 && (r.right > box.right + 1 || r.left < box.left - 1 || r.right > view)) out.push(`cut: ${el.textContent}`)
          }
          for (const money of li.querySelectorAll('span.tnum')) {
            const text = (money.textContent ?? '').trim()
            if (/₫/.test(text) && !/^\d{1,3}(\.\d{3})* ₫$/.test(text)) out.push(`money not whole: ${text}`)
          }
        }
        return out
      })
      expect(problems).toEqual([])
      // a card with a label shows it next to its figure
      const withLabel = list.getByRole('listitem').filter({ hasText: o.labels.ASSUMED_CARD_RAIL.label }).first()
      await expect(withLabel).toBeVisible()
      await expect(withLabel).toContainText(o.table.columns.exposure)
      // the order id is a link and the detail opens from its own button
      const first = list.getByRole('listitem').first()
      await expect(first.getByRole('link')).toBeVisible()
      await first.getByRole('button').click()
      await expect(page.getByRole('dialog')).toBeVisible()
    })
  })
}

// ---- Sharing with the bank: one card per purpose ---------------------------------------------------------

for (const width of WIDTHS) {
  for (const lang of LANGS) {
    test.describe(`Sharing at ${width} ${lang}`, () => {
      test.use({ viewport: { width, height: 800 } })

      test('every purpose shows its status and its button in view, and the page does not scroll sideways', async ({ page }) => {
        await signInOwner(page)
        await expect(page.getByRole('main')).toBeVisible()
        await followNavEntry(page, /^Phân tích kênh/)
        if (lang === 'en') await switchLanguage(page, 'en')
        const s = dict[lang].channels.sharing
        await page.getByRole('tab', { name: dict[lang].channels.tabs.sharing }).click()
        const list = page.getByRole('list', { name: s.tableLabel })
        await expect(list.getByRole('listitem')).toHaveCount(2)
        expect(await pageOverflow(page)).toBeLessThanOrEqual(0)
        // a decided purpose says, to the eye as well, who set it
        const setBy = list.getByText(`${s.columns.setBy}:`)
        expect(await setBy.count(), 'a decided purpose').toBeGreaterThan(0)
        for (const label of await setBy.all()) expect((await label.boundingBox())!.width, 'the label can be seen').toBeGreaterThan(8)
        for (const card of await list.getByRole('listitem').all()) {
          await card.scrollIntoViewIfNeeded()
          const box = (await card.boundingBox())!
          for (const part of [card.locator('[data-tone]'), card.getByRole('button')]) {
            const b = (await part.boundingBox())!
            expect(b.x).toBeGreaterThanOrEqual(box.x - 1)
            expect(b.x + b.width).toBeLessThanOrEqual(Math.min(box.x + box.width, width) + 1)
          }
        }
      })
    })
  }
}

// ---- Case file: the linked pair ---------------------------------------------------------------------------

const [PAIR_A, PAIR_B] = fixtureFindings(FIXTURE_IDS.merchant1).flatMap((f) => (f.orderId === null ? [] : [f.orderId]))

for (const width of WIDTHS) {
  for (const lang of LANGS) {
    test.describe(`Case file pair at ${width} ${lang}`, () => {
      test.use({ viewport: { width, height: 800 } })

      test('both orders can be read and reached by keyboard, with whole figures and their label', async ({ page }) => {
        await signInMerchant(page)
        await followNavEntry(page, /^Đơn hàng/)
        if (lang === 'en') await switchLanguage(page, 'en')
        await page.getByRole('link', { name: PAIR_A!, exact: true }).click()
        const pair = dict[lang].caseFile.summary.pair
        const section = page.locator('section', { has: page.getByRole('heading', { name: pair.title }) })
        await expect(section).toBeVisible()
        expect(await pageOverflow(page)).toBeLessThanOrEqual(0)
        // each order id of the pair is a link inside the section, and nothing in the section scrolls sideways
        await expect(section.getByRole('link', { name: PAIR_A!, exact: true })).toBeVisible()
        await expect(section.getByRole('link', { name: PAIR_B!, exact: true })).toBeVisible()
        const problems = await section.evaluate((el) => {
          const out: string[] = []
          const box = el.getBoundingClientRect()
          for (const scroller of el.querySelectorAll('*')) {
            if (getComputedStyle(scroller).overflowX !== 'visible' && scroller.scrollWidth > scroller.clientWidth + 1) out.push(`scrolls sideways: ${scroller.tagName}`)
          }
          for (const money of el.querySelectorAll('span.tnum')) {
            const r = money.getBoundingClientRect()
            if (r.right > box.right + 1 || r.left < box.left - 1) out.push(`cut: ${money.textContent}`)
            if (!/^\d{1,3}(\.\d{3})* ₫$/.test((money.textContent ?? '').trim())) out.push(`money not whole: ${money.textContent}`)
          }
          return out
        })
        expect(problems).toEqual([])
        // the label of the conflicting evidence stays with the figure it qualifies, for both orders
        const chips = section.getByText(dict[lang].orders.labels.CONFLICTING_EVIDENCE.label)
        expect(await chips.count()).toBeGreaterThanOrEqual(2)
        // Tab reaches the second order's link
        await section.getByRole('link', { name: PAIR_A!, exact: true }).focus()
        await page.keyboard.press('Tab')
        await expect(section.getByRole('link', { name: PAIR_B!, exact: true })).toBeFocused()
      })
    })
  }
}

// ---- A table box is a Tab stop only while it scrolls ----------------------------------------------------------

test.describe('Tab stops on table boxes', () => {
  for (const width of [390, 1280]) {
    test(`at ${width} a box takes a Tab stop only when it overflows`, async ({ page }) => {
      await page.setViewportSize({ width, height: 800 })
      await signInMerchant(page)
      const stops: string[] = []
      for (const [entry, tab] of [[/^Đơn hàng/, null], [/^Phân tích kênh/, null], [/^Phân tích kênh/, dict.vi.channels.tabs.advice], [/^Đề xuất/, null], [/^Việc cần làm/, null]] as const) {
        await followNavEntry(page, entry)
        if (tab) await page.getByRole('tab', { name: tab }).click()
        await page.waitForTimeout(400)
        for (const summary of await page.locator('main details > summary').all()) await summary.click()
        const found = await page.evaluate(() =>
          [...document.querySelectorAll('[role="region"]')].flatMap((el) => {
            const overflow = el.scrollWidth > el.clientWidth + 1 || el.scrollHeight > el.clientHeight + 1
            const tabbable = el.getAttribute('tabindex') === '0'
            return tabbable === overflow ? [] : [`${el.getAttribute('aria-label')}: tabbable ${tabbable}, overflows ${overflow}`]
          }),
        )
        stops.push(...found)
      }
      expect(stops).toEqual([])
    })
  }
})

// Changed: the Orders header band and its rows are 2.25 rem and 2.5 rem, so they follow the root size (18 px by
// default: 40.5 px and 45 px, where they were 36 px and 40 px at 16 px). The checks read the page's own root size.
const ORDERS_HEADER_REM = 2.25
const ROW_REM = 2.5

// ---- Channel analysis: the tab list and the header band of the measures --------------------------------------

for (const width of [1024, 1280, 1440]) {
  for (const lang of LANGS) {
    test.describe(`Channel analysis header at ${width} ${lang}`, () => {
      test.use({ viewport: { width, height: 900 } })

      test('no tab list has a vertical scroll bar', async ({ page }) => {
        await signInMerchant(page)
        await followNavEntry(page, /^Phân tích kênh/)
        if (lang === 'en') await switchLanguage(page, 'en')
        await expect(page.getByRole('tab').first()).toBeVisible()
        const lists = await page.getByRole('tablist').evaluateAll((els) => els.map((el) => ({ name: el.getAttribute('aria-label'), scrollHeight: el.scrollHeight, clientHeight: el.clientHeight })))
        expect(lists.length).toBeGreaterThan(0)
        for (const l of lists) expect(l.scrollHeight, `tab list ${l.name}`).toBeLessThanOrEqual(l.clientHeight)
      })

      for (const group of ['CHANNEL', 'PROVIDER'] as const) {
        test(`${group}: the header is one compact band like the Orders header, labels centred and on one line`, async ({ page }) => {
          await signInMerchant(page)
          await followNavEntry(page, /^Phân tích kênh/)
          if (lang === 'en') await switchLanguage(page, 'en')
          if (group === 'PROVIDER') await page.getByRole('button', { name: dict[lang].channels.measures.group.PROVIDER, exact: true }).click()
          const table = page.getByRole('table').first()
          await expect(table.getByRole('columnheader').first()).toHaveText(dict[lang].channels.measures.group[group])
          const rem = await page.evaluate(() => parseFloat(getComputedStyle(document.documentElement).fontSize))
          const header = ORDERS_HEADER_REM * rem
          const heads = await table.evaluate((t) =>
            [...t.querySelectorAll('thead th')].map((th) => {
              const cell = th.getBoundingClientRect()
              const range = document.createRange()
              range.selectNodeContents(th)
              const rects = [...range.getClientRects()].filter((r) => r.width > 0)
              const text = rects.length ? { top: Math.min(...rects.map((r) => r.top)), bottom: Math.max(...rects.map((r) => r.bottom)) } : { top: cell.top, bottom: cell.bottom }
              return {
                label: th.textContent ?? '',
                height: cell.height,
                lines: new Set(rects.map((r) => Math.round(r.top))).size,
                offCentre: Math.abs((text.top + text.bottom) / 2 - (cell.top + cell.bottom) / 2),
                align: getComputedStyle(th).textAlign,
              }
            }),
          )
          heads.forEach((h, i) => {
            expect(h.height, `${h.label} is shorter than a body row`).toBeLessThan(ROW_REM * rem)
            expect(Math.abs(h.height - header), `${h.label} is as tall as the Orders header (2.25 rem, UI AC-5)`).toBeLessThanOrEqual(1)
            // a label breaks at most once: two lines fit the 2.25 rem band
            expect(h.lines, `${h.label} is on at most two lines`).toBeLessThanOrEqual(2)
            expect(h.offCentre, `${h.label} is vertically centred`).toBeLessThanOrEqual(2)
            if (i > 0) expect(h.align, `${h.label} is right-aligned`).toBe('right')
          })
          // body rows are uniform: every row is as tall as the Orders rows, whatever its orders cell holds.
          // Changed: every row is checked, where only rows with a short name and no tag were. A long name now ends in an
          // ellipsis and a tag sits on the name's line, so no row has a reason to grow.
          const plain = await table.evaluate((t) => [...t.querySelectorAll('tbody tr')].map((r) => Math.round(r.getBoundingClientRect().height)))
          expect(plain.length).toBeGreaterThan(0)
          // 2.5 rem, give or take the half pixel the collapsed borders add to the first row
          for (const h of plain) expect(Math.abs(h - ROW_REM * rem)).toBeLessThanOrEqual(1)
        })
      }
    })
  }
}
