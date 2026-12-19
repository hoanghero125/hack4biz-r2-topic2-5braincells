import { expect, test } from '@playwright/test'
import { LANGS, dict, signInMerchant, switchLanguage } from './helpers'

for (const lang of LANGS) {
  test(`sign-out asks first: Stay has the focus, Tab stays inside, Escape and Stay return to the button (${lang})`, async ({ page }) => {
    await signInMerchant(page)
    if (lang === 'en') await switchLanguage(page, 'en')
    const t = dict[lang].shell
    const button = page.getByRole('navigation').getByRole('button', { name: t.topBar.signOut })
    await button.click()
    const dialog = page.getByRole('dialog', { name: t.signOutAsk.title })
    await expect(dialog).toBeVisible()
    await expect(dialog.getByRole('button', { name: t.signOutAsk.stay })).toBeFocused()
    // focus cannot leave the dialog
    for (let i = 0; i < 4; i += 1) {
      await page.keyboard.press('Tab')
      // the page behind a modal dialog is inert: focus is in the dialog or at the browser's edge, never on the page
      expect(await page.evaluate(() => document.activeElement === document.body || !!document.activeElement?.closest('dialog'))).toBe(true)
    }
    await page.keyboard.press('Escape')
    await expect(dialog).toHaveCount(0)
    await expect(button).toBeFocused()
    await button.click()
    await page.getByRole('dialog').getByRole('button', { name: t.signOutAsk.stay }).click()
    await expect(page.getByRole('dialog')).toHaveCount(0)
    await expect(button).toBeFocused()
    // Enter on the first focus does not sign out
    await button.click()
    await page.keyboard.press('Enter')
    await expect(page.getByRole('dialog')).toHaveCount(0)
    await expect(page.getByRole('navigation')).toBeVisible()
    // and the other button does
    await button.click()
    await page.getByRole('dialog').getByRole('button', { name: t.signOutAsk.confirm }).click()
    await expect(page.getByRole('heading', { level: 1, name: dict[lang].signIn.title })).toBeVisible()
  })
}

test('in the menu drawer at 768 px Escape closes only the question, and Tab wraps inside it', async ({ page }) => {
  await page.setViewportSize({ width: 768, height: 900 })
  await signInMerchant(page)
  const t = dict.vi.shell
  await page.getByRole('button', { name: t.openMenu }).click()
  const drawer = page.getByRole('dialog', { name: t.navigationLabel })
  await expect(drawer).toBeVisible()
  const button = drawer.getByRole('button', { name: t.topBar.signOut })
  await button.click()
  const dialog = page.getByRole('dialog', { name: t.signOutAsk.title })
  await expect(dialog.getByRole('button', { name: t.signOutAsk.stay })).toBeFocused()
  // from "Sign out", the last button, Tab goes round to "Stay"
  await page.keyboard.press('Tab')
  await expect(dialog.getByRole('button', { name: t.signOutAsk.confirm })).toBeFocused()
  await page.keyboard.press('Tab')
  await expect(dialog.getByRole('button', { name: t.signOutAsk.stay })).toBeFocused()
  await page.keyboard.press('Escape')
  await expect(dialog).toHaveCount(0)
  await expect(drawer).toBeVisible()
  await expect(button).toBeFocused()
})
