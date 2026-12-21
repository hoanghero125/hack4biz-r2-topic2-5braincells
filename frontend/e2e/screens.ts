// Opens each main screen the way a person would, for the checks that run on all of them.
import { expect, type Page } from '@playwright/test'
import { FIXTURE_IDS } from '../src/api/fixtures/data'
import { dict, followNavEntry, openSurface, pressAccountItem, signInMerchant, switchLanguage, type Lang } from './helpers'

export const SCREENS = ['signIn', 'overview', 'orders', 'orderPanel', 'case', 'work', 'watching', 'credits', 'proposals', 'channels', 'period', 'bank', 'signOut', 'settings', 'settingsOrders'] as const
export type Screen = (typeof SCREENS)[number]

/** Stores the settings before the first page loads, as a returning visitor would have them. */
export async function storeAppearance(page: Page, theme: 'light' | 'dark' | 'system', textSize: 'small' | 'default' | 'large' | 'xlarge') {
  await page.addInitScript(([th, sz]) => {
    localStorage.setItem('revia.theme', th as string)
    localStorage.setItem('revia.textSize', sz as string)
  }, [theme, textSize])
}

const ENTRY: Record<string, { vi: RegExp; en: RegExp; title: (l: Lang) => string }> = {
  work: { vi: /^Việc cần làm/, en: /^To do/, title: (l) => dict[l].work.title },
  watching: { vi: /^Các khoản phải thu/, en: /^Receivables/, title: (l) => dict[l].watching.title },
  credits: { vi: /^(Khoản )?[Gg]hi có chưa gắn đơn/, en: /^(Credits not tied|Untied credits)/, title: (l) => dict[l].credits.title },
  proposals: { vi: /^Đề xuất và phê duyệt/, en: /^Proposals/, title: (l) => dict[l].proposals.title },
  channels: { vi: /^Phân tích kênh/, en: /^Channel/, title: (l) => dict[l].channels.title },
  period: { vi: /^Doanh thu theo kỳ/, en: /^Period revenue/, title: (l) => dict[l].period.title },
}

async function openSideBarIfClosed(page: Page, lang: Lang) {
  const opener = page.getByRole('button', { name: dict[lang].shell.openMenu })
  if (await opener.isVisible()) await opener.click()
}

/** Opens a screen in the language and waits until it has its content. */
export async function openScreen(page: Page, screen: Screen, lang: Lang) {
  if (screen === 'signIn' || screen === 'orders' || screen === 'orderPanel' || screen === 'bank') {
    await openSurface(page, screen === 'orders' ? 'orders' : screen, lang)
    return
  }
  await signInMerchant(page)
  const t = dict[lang]
  // The side bar's entries are followed in Vietnamese, the language every visit starts in; the switch comes after.
  if (screen === 'case') {
    await followNavEntry(page, /^Đơn hàng/)
    await page.getByRole('link', { name: FIXTURE_IDS.exceptionOrderId, exact: true }).click()
  } else if (ENTRY[screen]) {
    await followNavEntry(page, ENTRY[screen].vi)
  }
  if (lang === 'en') {
    await switchLanguage(page, 'en')
    await expect(page.locator('html')).toHaveAttribute('lang', 'en')
  }
  if (screen === 'overview') {
    await expect(page.getByRole('heading', { level: 1, name: t.overview.title })).toBeVisible()
    await expect(page.getByRole('main').getByText(/\d ₫/).first()).toBeVisible()
  } else if (screen === 'settings' || screen === 'settingsOrders') {
    // The dialog opens over the Overview, or over Orders; the screen behind stays where it is.
    if (screen === 'settingsOrders') {
      const pickOrders = lang === 'vi' ? /^Đơn hàng/ : /^Orders/
      await openSideBarIfClosed(page, lang)
      await page.getByRole('navigation', { name: t.shell.navigationLabel }).getByRole('link', { name: pickOrders }).click()
      await expect(page.getByRole('heading', { level: 1, name: t.orders.title })).toBeVisible()
    }
    await openSideBarIfClosed(page, lang)
    await pressAccountItem(page, t.settings.open)
    await expect(page.getByRole('dialog', { name: t.settings.title })).toBeVisible()
    // The dialog fades and settles in (a sheet slides up on a phone); a measure is taken of it at rest.
    await page.waitForFunction(() => document.getAnimations().every((a) => a.playState !== 'running'))
  } else if (screen === 'signOut') {
    await openSideBarIfClosed(page, lang)
    await pressAccountItem(page, t.shell.topBar.signOut)
    await expect(page.getByRole('dialog', { name: t.shell.signOutAsk.title })).toBeVisible()
    await page.waitForFunction(() => document.getAnimations().every((a) => a.playState !== 'running'))
  } else if (screen === 'case') {
    await page.getByRole('tab', { name: t.caseFile.tabs.investigation }).click()
    await expect(page.getByRole('tabpanel').getByRole('region', { name: t.caseFile.investigation.verdict })).toBeVisible()
  } else {
    await expect(page.getByRole('heading', { level: 1, name: ENTRY[screen]!.title(lang) })).toBeVisible()
    await page.waitForTimeout(600)
  }
  await page.evaluate(() => document.fonts.ready)
}
