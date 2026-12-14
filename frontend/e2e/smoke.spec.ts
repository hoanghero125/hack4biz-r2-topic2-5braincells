import { expect, test } from '@playwright/test'
import { vi } from '../src/i18n/vi'

test('the app loads and an unsigned visitor lands on the chooser', async ({ page }) => {
  await page.goto('/')
  await expect(page.getByRole('heading', { name: vi.signIn.title })).toBeVisible()
})
