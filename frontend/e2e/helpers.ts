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
// The user of the bank role: the page they land on is a plain list of the merchants (route /bank).
const bankUser = fixtureUsers.find((u) => u.role === 'BANK_STAFF')!
export const merchantOrders = fixtureOrderDetails(FIXTURE_IDS.merchant1)

export function fill(template: string, values: Record<string, string | number>): string {
  return template.replace(/\{(\w+)\}/g, (m, k: string) => (k in values ? String(values[k]) : m))
}
export function vnd(amount: number): string {
  return String(amount).replace(/\B(?=(\d{3})+(?!\d))/g, '.')
}

/** Picks the language switch, whatever control kind it is. */
export async function switchLanguage(page: Page, to: Lang) {
  const from: Lang = to === 'en' ? 'vi' : 'en'
  const name = to === 'en' ? dict[from].common.language.switchToEn : dict[from].common.language.switchToVi
  const control = page
    .getByRole('button', { name })
    .or(page.getByRole('radio', { name }))
    .or(page.getByRole('tab', { name }))
    .or(page.getByRole('link', { name }))
    .or(page.getByRole('menuitem', { name }))
    .first()
  await control.click()
}

export function panelLocator(page: Page, lang: Lang): Locator {
  const name = new RegExp(`^${dict[lang].orders.detail.title}`)
  return page
    .getByRole('dialog', { name })
    .or(page.getByRole('complementary', { name }))
    .or(page.getByRole('region', { name }))
    .first()
}

/** Opens the page for a surface in the language, ready to measure. */
export async function openSurface(page: Page, surface: Surface, lang: Lang) {
  await page.goto('/')
  await expect(page.getByRole('heading', { name: dict.vi.signIn.title })).toBeVisible()
  if (surface === 'bank') {
    await page.getByRole('button', { name: fill(dict.vi.signIn.signInAs, { name: bankUser.displayName }) }).click()
    await expect(page).toHaveURL(/\/bank$/)
    await expect(page.getByRole('main')).toBeVisible()
    await expect(page.getByRole('main')).toContainText(fixtureMerchants[0]!.tradeName)
  } else if (surface !== 'signIn') {
    await page.getByRole('button', { name: fill(dict.vi.signIn.signInAs, { name: accountant.displayName }) }).click()
    await expect(page.getByRole('table')).toBeVisible()
    await expect(page.getByRole('row')).toHaveCount(26)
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
    const row = page.getByRole('row').filter({ hasText: id })
    const name = fill(dict[lang].orders.table.openDetail, { orderId: id })
    const button = row.getByRole('button', { name })
    await ((await button.count()) > 0 ? button : row).first().click()
    await expect(panelLocator(page, lang)).toBeVisible()
    await expect(panelLocator(page, lang)).toContainText(vnd(merchantOrders.find((o) => o.orderId === id)!.contractualNetVnd!))
  }
  await page.evaluate(() => document.fonts.ready)
}
