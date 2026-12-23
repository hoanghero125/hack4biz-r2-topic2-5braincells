import { expect, test, type Locator, type Page } from '@playwright/test'
import { FIXTURE_IDS } from '../src/api/fixtures/data'
import { LANGS, dict, fill, openSurface, panelLocator, type Lang, settled } from './helpers'

test.use({ viewport: { width: 390, height: 844 } })

/** True when focus is inside the element. */
const holdsFocus = (root: Locator) => root.evaluate((el) => el.contains(document.activeElement))

/** The element is a modal dialog, or the content behind it is inert. */
async function isModalOrBehindInert(root: Locator, behind: string): Promise<boolean> {
  return root.evaluate(
    (el, selector) => {
      if (el.closest('[role="dialog"][aria-modal="true"]')) return true
      const rest = document.querySelector(selector)
      return rest !== null && rest.closest('[inert]') !== null && el.closest('[inert]') === null
    },
    behind,
  )
}

async function pressInside(page: Page, root: Locator, key: string, times: number) {
  const escaped: string[] = []
  for (let i = 0; i < times; i += 1) {
    await page.keyboard.press(key)
    if (!(await holdsFocus(root))) {
      escaped.push(await page.evaluate(() => {
        const el = document.activeElement
        return el ? `<${el.tagName.toLowerCase()}> ${(el.getAttribute('aria-label') ?? el.textContent ?? '').trim().slice(0, 30)}` : 'nothing'
      }))
    }
  }
  return escaped
}

for (const lang of LANGS) {
  test.describe(`AC-9 phone width ${lang} order panel`, () => {
    const id = FIXTURE_IDS.largeAmountLongCodesOrderId
    const openerOf = (page: Page, l: Lang) =>
      page.getByRole('listitem').filter({ hasText: id }).getByRole('button', { name: fill(dict[l].orders.table.openDetail, { orderId: id }) })

    test('AC-9 the open panel is a modal dialog, or the content behind it is inert', async ({ page }) => {
      await openSurface(page, 'orderPanel', lang)
      expect(await isModalOrBehindInert(panelLocator(page, lang), 'table')).toBe(true)
    })

    test('AC-9 Tab and Shift+Tab past the last and first control keep focus inside the panel', async ({ page }) => {
      await openSurface(page, 'orderPanel', lang)
      const panel = panelLocator(page, lang)
      expect(await pressInside(page, panel, 'Tab', 30), 'focus left the panel going forward').toEqual([])
      expect(await pressInside(page, panel, 'Shift+Tab', 30), 'focus left the panel going backward').toEqual([])
    })

    test('AC-9 Escape closes the panel and focus returns to the control that opened it', async ({ page }) => {
      await openSurface(page, 'orderPanel', lang)
      await page.keyboard.press('Escape')
      await expect(panelLocator(page, lang)).toBeHidden()
      await expect(openerOf(page, lang)).toBeFocused()
    })
  })

  test.describe(`AC-9 phone width ${lang} navigation menu`, () => {
    const menuRoot = (page: Page) => {
      const nav = page.getByRole('navigation', { name: dict[lang].shell.navigationLabel })
      return nav.locator('xpath=ancestor-or-self::*[@role="dialog"][1]').or(nav).last()
    }
    const open = async (page: Page) => {
      await openSurface(page, 'orders', lang)
      await page.getByRole('button', { name: dict[lang].shell.openMenu }).click()
      await expect(page.getByRole('navigation', { name: dict[lang].shell.navigationLabel })).toBeVisible()
      // The menu slides in; check it once it is open.
      await settled(page)
    }

    test('AC-9 the open menu is a modal dialog, or the content behind it is inert', async ({ page }) => {
      await open(page)
      expect(await isModalOrBehindInert(menuRoot(page), 'main')).toBe(true)
    })

    test('AC-9 opening the menu moves focus into it, and Tab stays inside', async ({ page }) => {
      await open(page)
      const root = menuRoot(page)
      await expect.poll(() => holdsFocus(root), { message: 'focus moved into the menu' }).toBe(true)
      expect(await pressInside(page, root, 'Tab', 20), 'focus left the menu going forward').toEqual([])
      expect(await pressInside(page, root, 'Shift+Tab', 20), 'focus left the menu going backward').toEqual([])
    })

    test('AC-9 Escape closes the menu and focus returns to the menu button', async ({ page }) => {
      await open(page)
      await page.keyboard.press('Escape')
      await expect(page.getByRole('button', { name: dict[lang].shell.openMenu })).toBeFocused()
      await expect.poll(async () => {
        const nav = page.getByRole('navigation', { name: dict[lang].shell.navigationLabel })
        if (!(await nav.isVisible())) return 'hidden'
        // The drawer may finish sliding out between the two reads: hidden, the role no longer finds it, so the box is
        // read with a short wait and a drawer that has gone counts as hidden (waiting on it hung the poll past its 5 s).
        const b = await nav.boundingBox({ timeout: 250 }).catch(() => null)
        return b === null || b.x + b.width <= 1 ? 'hidden' : 'shown'
      }).toBe('hidden')
    })
  })
}
