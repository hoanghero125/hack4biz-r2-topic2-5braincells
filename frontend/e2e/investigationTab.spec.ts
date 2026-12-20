import { expect, test, type Page } from '@playwright/test'
import { FIXTURE_IDS } from '../src/api/fixtures/data'
import { LANGS, WIDTHS, dict, followNavEntry, signInMerchant, switchLanguage, spill, type Lang } from './helpers'

async function openInvestigation(page: Page, width: number, lang: Lang) {
  await page.setViewportSize({ width, height: 800 })
  await signInMerchant(page)
  await followNavEntry(page, /^Đơn hàng/)
  if (lang === 'en') await switchLanguage(page, 'en')
  await page.getByRole('link', { name: FIXTURE_IDS.exceptionOrderId, exact: true }).click()
  await page.getByRole('tab', { name: dict[lang].caseFile.tabs.investigation }).click()
  const panel = page.getByRole('tabpanel')
  await expect(panel.getByRole('region', { name: dict[lang].caseFile.investigation.verdict })).toBeVisible()
  return panel
}

for (const width of WIDTHS) {
  for (const lang of LANGS) {
    test(`Investigation tab at ${width} ${lang}: verdict before hypotheses, rejected ones collapsed, nothing cut`, async ({ page }) => {
      const panel = await openInvestigation(page, width, lang)
      const c = dict[lang].caseFile.investigation
      const verdict = await panel.getByRole('region', { name: c.verdict }).boundingBox()
      const hypotheses = await panel.getByRole('heading', { name: c.hypothesesTitle }).boundingBox()
      expect(verdict!.y).toBeLessThan(hypotheses!.y)
      // Changed: from 1440 (it was 1280). At the 18 px default text the proposal card sits beside the tab from 1440, where the
      // verdict and the start of the leading hypothesis are in the first screen; narrower, the card stacks above the tab.
      if (width >= 1440) expect(hypotheses!.y).toBeLessThan(500)
      else expect(verdict!.y).toBeLessThan(800)
      const toggle = panel.getByRole('button', { name: new RegExp(lang === 'vi' ? 'bác bỏ' : 'rejected') })
      await expect(toggle).toHaveAttribute('aria-expanded', 'false')
      await toggle.click()
      await expect(toggle).toHaveAttribute('aria-expanded', 'true')
      // The block eases open; what is cut is measured once it is open.
      await page.locator(`[id="${await toggle.getAttribute('aria-controls')}"]`).evaluate((el) => Promise.all(el.getAnimations().map((a) => a.finished)))
      expect(await spill(panel)).toEqual([])
    })
  }
}
