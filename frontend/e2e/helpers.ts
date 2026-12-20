// Shared helpers for the browser tests (fixture mode: the app answers from local sample data).
import type { Locator, Page } from '@playwright/test'
import { expect } from '@playwright/test'
import { FIXTURE_IDS, fixtureMerchants, fixtureOrderDetails, fixtureUsers } from '../src/api/fixtures/data'
import { en } from '../src/i18n/en'
import { vi } from '../src/i18n/vi'

export type Lang = 'vi' | 'en'
export const dict = { vi, en }
export const SIZES = [
  { name: '1366x768', width: 1366, height: 768 },
  { name: '1920x1080', width: 1920, height: 1080 },
  { name: '390x844', width: 390, height: 844 },
] as const
export const LANGS: Lang[] = ['vi', 'en']
export type Surface = 'signIn' | 'orders' | 'orderPanel' | 'bank'
export const SURFACES: Surface[] = ['signIn', 'orders', 'orderPanel', 'bank']

const accountant = fixtureUsers.find((u) => u.userId === FIXTURE_IDS.accountantUserId)!
const owner = fixtureUsers.find((u) => u.userId === FIXTURE_IDS.ownerUserId)!
// The user of the bank role: the page they land on is a plain list of the merchants (route /bank).
const bankUser = fixtureUsers.find((u) => u.role === 'BANK_STAFF')!
export const merchantOrders = fixtureOrderDetails(FIXTURE_IDS.merchant1)

/** The accessible name of an account's button in the sign-in list (Vietnamese): its role and its business. */
function signInName(u: { role: keyof typeof dict.vi.common.roles; merchantId: string | null }): string {
  const role = dict.vi.common.roles[u.role]
  return u.merchantId === null ? fill(dict.vi.signIn.signInAsBank, { role }) : fill(dict.vi.signIn.signInAs, { role, business: u.merchantId })
}

export function fill(template: string, values: Record<string, string | number>): string {
  return template.replace(/\{(\w+)\}/g, (m, k: string) => (k in values ? String(values[k]) : m))
}
export function vnd(amount: number): string {
  return String(amount).replace(/\B(?=(\d{3})+(?!\d))/g, '.')
}

/** The account button: the side bar's foot, or the bank bar. It opens the menu with Settings and Sign out. */
export function accountButton(page: Page): Locator {
  return page.locator('[data-nav-foot] button[aria-haspopup="menu"]').first()
}

/** Opens the account menu and chooses one of its items. */
export async function pressAccountItem(page: Page, name: string) {
  await accountButton(page).click()
  await page.getByRole('menu').getByRole('menuitem', { name, exact: true }).click()
}

/**
 * Sets the language the supported way: in the Settings dialog when signed in (opened from the account menu, behind the
 * menu button on a narrow screen), on the sign-in page (which has no switch) through the stored choice and a reload.
 */
export async function switchLanguage(page: Page, to: Lang) {
  const from: Lang = to === 'en' ? 'vi' : 'en'
  const account = accountButton(page)
  const opener = page.getByRole('button', { name: dict[from].shell.openMenu })
  const signInSearch = page.getByRole('searchbox')
  // Once the page has loaded it has the account button, the menu button that hides the side bar, or the chooser's search.
  await account.or(opener).or(signInSearch).first().waitFor({ state: 'attached' })
  if ((await account.count()) === 0 && (await opener.count()) === 0) {
    // The chooser has no language switch: the stored choice Settings would write is set and the page loaded again.
    await page.evaluate((lang) => localStorage.setItem('revia.language', lang), to)
    await page.reload()
    await settled(page)
    return
  }
  // The menu may still be sliding shut after a link in it was followed: let it settle before reading whether it is open.
  await settled(page)
  const menuWasShut = !(await account.isVisible()) && (await opener.isVisible())
  if (menuWasShut) await opener.click()
  await pressAccountItem(page, dict[from].settings.open)
  const dialog = page.locator('dialog[open]')
  await dialog.getByRole('radio', { name: dict[from].common.language[to] }).check({ force: true })
  await dialog.getByRole('button', { name: dict[to].settings.close }).click()
  await expect(dialog).toHaveCount(0)
  if (menuWasShut) await page.getByRole('button', { name: dict[to].shell.closeMenu }).first().click()
  await settled(page)
}

/** Waits until the side menu has stopped sliding and the words of a new language have faded up, so what follows measures still things. */
export async function settled(page: Page) {
  await page.evaluate(() => Promise.all(document.querySelector('nav')?.parentElement?.getAnimations().map((a) => a.finished) ?? []))
  await expect(page.locator('html.lang-switching')).toHaveCount(0)
}

export function panelLocator(page: Page, lang: Lang): Locator {
  const name = new RegExp(`^${dict[lang].orders.detail.title}`)
  return page
    .getByRole('dialog', { name })
    .or(page.getByRole('complementary', { name }))
    .or(page.getByRole('region', { name }))
    .first()
}

/** The sidebar entries of the screens that exist, as the reader sees them (UI AC-2). */
export const NAV_ENTRIES: Record<Lang, string[]> = { vi: ['Tổng quan', 'Đơn hàng'], en: ['Overview', 'Orders'] }
export const OVERVIEW_TITLE = { vi: 'Tổng quan đối soát' }

/** Signs the accountant of the first fixture merchant in, in Vietnamese; the app lands on the Overview. */
export async function signInMerchant(page: Page) {
  await page.goto('/')
  await expect(page.getByRole('heading', { name: dict.vi.signIn.title })).toBeVisible()
  await page.getByRole('button', { name: signInName(accountant) }).click()
  await expect(page).toHaveURL(/\/merchants\/[^/]+\/(overview|orders)$/)
}

/** Signs the owner of the first fixture merchant in, in Vietnamese. */
export async function signInOwner(page: Page) {
  await page.goto('/')
  await expect(page.getByRole('heading', { name: dict.vi.signIn.title })).toBeVisible()
  await page.getByRole('button', { name: signInName(owner) }).click()
  await expect(page).toHaveURL(/\/merchants\/[^/]+\/(overview|orders)$/)
}

/** Opens the sidebar when it sits behind a menu button (a narrow screen), then follows the entry of this name. */
export async function followNavEntry(page: Page, entry: string | RegExp) {
  const opener = page.getByRole('button', { name: dict.vi.shell.openMenu })
  const nav = page.getByRole('navigation', { name: dict.vi.shell.navigationLabel })
  // The shell may still be drawing: wait for the menu button or the navigation before deciding which one to use.
  await opener.or(nav.getByRole('link').first()).first().waitFor()
  if (await opener.isVisible()) await opener.click()
  await page
    .getByRole('navigation', { name: dict.vi.shell.navigationLabel })
    .getByRole('link', { name: entry })
    .click()
  // The content area cross-fades: until the swap the screen that is leaving is still in `main`. Its title
  // is the one of the entry, and it changes in the same swap as the screen.
  await expect(page.getByRole('main').getByRole('heading', { level: 1 }), 'the screen of the entry has replaced the previous one').toHaveText(entry)
  // Its data then arrives and cross-fades in; wait for the answers and for every finite animation, so what follows
  // measures the screen at rest.
  await page.waitForLoadState('networkidle')
  await page.evaluate(() =>
    Promise.all(
      document
        .getAnimations()
        .filter((a) => a.effect?.getTiming().iterations !== Infinity)
        .map((a) => a.finished.catch(() => undefined)),
    ),
  )
}

/** The Overview of the merchant, in the language, once its first request has been answered. */
export async function openOverview(page: Page, lang: Lang) {
  await signInMerchant(page)
  await expect(page).toHaveURL(/\/overview$/)
  await expect(page.getByRole('heading', { level: 1, name: OVERVIEW_TITLE.vi })).toBeVisible()
  if (lang === 'en') {
    await switchLanguage(page, 'en')
    await expect(page.locator('html')).toHaveAttribute('lang', 'en')
  }
  await expect(page.getByRole('main').getByText(/\d ₫/).first()).toBeVisible()
  await page.evaluate(() => document.fonts.ready)
}

/** Opens the page for a surface in the language, ready to measure. */
export async function openSurface(page: Page, surface: Surface, lang: Lang) {
  await page.goto('/')
  await expect(page.getByRole('heading', { name: dict.vi.signIn.title })).toBeVisible()
  if (surface === 'bank') {
    await page.getByRole('button', { name: signInName(bankUser) }).click()
    await expect(page).toHaveURL(/\/bank$/)
    await expect(page.getByRole('main')).toBeVisible()
    await expect(page.getByRole('main')).toContainText(fixtureMerchants[0]!.tradeName)
  } else if (surface !== 'signIn') {
    await signInMerchant(page)
    // A merchant user lands on the Overview (UI AC-9); Orders is one entry away.
    if (!/\/orders$/.test(page.url())) await followNavEntry(page, /^Đơn hàng/)
    // Below 560 px the orders are cards in a list, above it a table with a header row and 25 rows.
    if ((page.viewportSize()?.width ?? 1280) < 560) {
      await expect(page.getByRole('list', { name: dict.vi.orders.table.caption }).getByRole('listitem')).toHaveCount(25)
    } else {
      await expect(page.getByRole('table')).toBeVisible()
      await expect(page.getByRole('row')).toHaveCount(26)
    }
  }
  if (lang === 'en') {
    await switchLanguage(page, 'en')
    await expect(page.locator('html')).toHaveAttribute('lang', 'en')
  }
  if (surface === 'signIn') {
    await expect(page.getByRole('heading', { name: dict[lang].signIn.title })).toBeVisible()
  } else if (surface === 'bank') {
    await expect(page.getByRole('main').getByRole('heading').first()).toBeVisible()
    await expect(page.getByRole('main')).toContainText(fixtureMerchants[0]!.tradeName)
  } else {
    await expect(page.getByRole('heading', { name: dict[lang].orders.title })).toBeVisible()
  }
  if (surface === 'orderPanel') {
    const id = FIXTURE_IDS.largeAmountLongCodesOrderId
    const narrow = (page.viewportSize()?.width ?? 1280) < 560
    const row = narrow ? page.getByRole('listitem').filter({ hasText: id }) : page.getByRole('row').filter({ hasText: id })
    const name = fill(dict[lang].orders.table.openDetail, { orderId: id })
    const button = row.getByRole('button', { name })
    // The control is hidden until it has focus (the row itself is what a pointer clicks), so it is reached with the keyboard.
    if ((await button.count()) > 0) {
      await button.first().focus()
      await page.keyboard.press('Enter')
    } else {
      await row.first().click()
    }
    await expect(panelLocator(page, lang)).toBeVisible()
    await expect(panelLocator(page, lang)).toContainText(vnd(merchantOrders.find((o) => o.orderId === id)!.contractualNetVnd!))
  }
  await page.evaluate(() => document.fonts.ready)
}

/** The widths of the demo screens. */
export const WIDTHS = [1024, 1280, 1440]

/** Everything in `root` that runs past its right edge or the window's, as a short list of names. */
export async function spill(root: ReturnType<Page['locator']>) {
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

