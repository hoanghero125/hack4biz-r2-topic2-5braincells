// Steps a signed-in person takes through the screens, shared by the walk over the organisers' data and the
// one over the small data set. Everything is done through what the screen offers: the chooser, the sidebar,
// the rows and the buttons. The texts are the ones the user reads.
import { expect, type Locator, type Page } from '@playwright/test'

export const norm = (s: string | null | undefined): string => (s ?? '').replace(/[  ]/g, ' ').replace(/\s+/g, ' ').trim()
export const money = (n: number): string => `${String(n).replace(/\B(?=(\d{3})+(?!\d))/g, '.')} ₫`

export async function signInAs(page: Page, displayName: string): Promise<void> {
  await page.goto('/')
  await expect(page.getByRole('heading', { level: 1, name: 'Đăng nhập' })).toBeVisible()
  // The list is searched by the account's name, as a person would; exactly one account may match.
  await page.getByRole('searchbox').fill(displayName)
  const matches = page.getByRole('main').getByRole('button', { name: /^Đăng nhập: / })
  await expect(matches, `exactly one account matches "${displayName}"`).toHaveCount(1)
  await matches.click()
  await expect(page.getByRole('heading', { level: 1, name: 'Tổng quan đối soát' })).toBeVisible()
}

export async function signOut(page: Page): Promise<void> {
  await closeOpenPanel(page)
  // Sign out is an item of the account menu at the foot of the side bar.
  await page.locator('[data-nav-foot] button[aria-haspopup="menu"]').first().click()
  await page.getByRole('menu').getByRole('menuitem', { name: 'Đăng xuất', exact: true }).click()
  await page.getByRole('dialog').getByRole('button', { name: 'Đăng xuất', exact: true }).click()
  await expect(page.getByRole('heading', { level: 1, name: 'Đăng nhập' })).toBeVisible()
}

/** Below 1440 px a side panel is a modal sheet over the page; a person closes it with its close button before going elsewhere. */
export async function closeOpenPanel(page: Page): Promise<void> {
  const dialog = page.getByRole('dialog')
  if ((await dialog.count()) === 0) return
  await dialog.last().getByRole('button', { name: /^Đóng/ }).click()
  await expect(dialog, 'the panel is closed').toHaveCount(0)
}

/** The notice a block shows while its data is on the way (the sentence screen readers announce). */
const LOADING = 'Đang tải…'

/**
 * Waits until the screen in the main area is settled: no block of it is still loading. A screen that has only
 * its skeleton shows no rows yet, and one that shows rows from memory may still be refreshing them.
 */
export async function expectLoaded(page: Page): Promise<void> {
  await expect(page.getByRole('main').getByText(LOADING), 'no block of the screen is still loading').toHaveCount(0)
}

/**
 * Follows a side bar entry and returns when the screen of that entry is the only one in the main area. The
 * content area cross-fades from one screen to the next, and until the swap the screen that is leaving is still
 * there with its rows and its text. The title of the screen is the mark: it sits in the same swap as the screen
 * itself, so the title of the entry (the name of an entry is the name of its screen) means the old one is gone.
 */
export async function goTo(page: Page, entry: string): Promise<void> {
  await closeOpenPanel(page)
  await page.getByRole('navigation').getByRole('link', { name: new RegExp(`^${entry}`) }).click()
  await expect(page.getByRole('main').getByRole('heading', { level: 1 }), `the screen "${entry}" has replaced the previous one`).toHaveText(new RegExp(`^${entry}`))
  await expectLoaded(page)
}

/**
 * Presses "Trang sau" on a paged list and returns when the next page is on show: its first row differs from the
 * one before and its data has arrived. Reading the text before that would read the page that is being left.
 */
export async function goToNextListPage(page: Page): Promise<void> {
  const first = await page.getByRole('main').getByRole('row').nth(1).innerText()
  await page.getByRole('button', { name: 'Trang sau' }).click()
  await expect.poll(async () => page.getByRole('main').getByRole('row').nth(1).innerText(), { message: 'the next page of the list is on show' }).not.toBe(first)
  await expectLoaded(page)
}

export const mainText = async (page: Page): Promise<string> => norm(await page.getByRole('main').innerText())
export const pageText = async (page: Page): Promise<string> => norm(await page.locator('body').innerText())

/** A table row of the main area that holds `text`. */
export function rowWith(page: Page, text: string): Locator {
  return page.getByRole('main').getByRole('row').filter({ hasText: text }).first()
}

/** Opens a case from a row's own button on the Overview, naming the verb on it. */
export async function openFromOverview(page: Page, orderId: string, verb: string): Promise<void> {
  const row = rowWith(page, orderId)
  await expect(row, `${orderId} is on the Overview work list`).toBeVisible()
  // The row has its three actions: "Quyết định" where a finding awaits one, otherwise "Xem đề xuất", named with the verb.
  const action = verb === 'Quyết định' ? row.getByRole('button', { name: /^Quyết định/ }) : row.getByRole('button', { name: new RegExp(`^Xem đề xuất: ${verb}`) })
  await expect(action).toBeVisible()
  await action.click()
  await expect(page.getByRole('heading', { level: 1, name: `Hồ sơ đơn ${orderId}` })).toBeVisible()
}

/** Opens a case from the work list: the sidebar entry, an optional tab, paging until the row is found. */
export async function openFromWork(page: Page, orderId: string, tabName?: string): Promise<void> {
  await goTo(page, 'Việc cần làm')
  await expect(page.getByRole('main').getByRole('tab', { name: 'Tất cả' })).toBeVisible()
  if (tabName) {
    const chosen = page.getByRole('main').getByRole('tab', { name: tabName })
    await chosen.click()
    await expect(chosen).toHaveAttribute('aria-selected', 'true')
    await expectLoaded(page)
  }
  for (let i = 0; i < 20; i += 1) {
    await expect(page.getByRole('main').getByRole('row').nth(1)).toBeVisible()
    const row = rowWith(page, orderId)
    if ((await row.count()) > 0) {
      await row.getByRole('button', { name: /^Mở hồ sơ/ }).click()
      await expect(page.getByRole('heading', { level: 1, name: `Hồ sơ đơn ${orderId}` })).toBeVisible()
      return
    }
    const next = page.getByRole('button', { name: 'Trang sau' })
    if ((await next.count()) === 0 || (await next.isDisabled())) break
    await goToNextListPage(page)
  }
  throw new Error(`${orderId} is not on the work list`)
}

export async function tab(page: Page, name: string): Promise<void> {
  await page.getByRole('tab', { name, exact: true }).click()
  await expect(page.getByRole('tab', { name, exact: true })).toHaveAttribute('aria-selected', 'true')
}

/** The date steps of the Tóm tắt tab: the items of the list that holds five or more. */
export async function dateSteps(page: Page): Promise<string[]> {
  const lists = page.getByRole('tabpanel').getByRole('list')
  const count = await lists.count()
  for (let i = 0; i < count; i += 1) {
    const items = await lists.nth(i).getByRole('listitem').allInnerTexts()
    if (items.length >= 5) return items.map(norm)
  }
  throw new Error('no list of date steps')
}

/** Buttons the person can press in the page body and the decision rail: not in the sidebar, the header or the tab list. */
export async function actionButtons(page: Page): Promise<string[]> {
  return page.evaluate(() =>
    [...document.querySelectorAll('button, [role="button"]')]
      .filter((b) => b.closest('nav, header, [role="banner"], [role="navigation"], [role="tablist"]') === null && b.getAttribute('role') !== 'tab')
      .map((b) => (b.getAttribute('aria-label') ?? b.textContent ?? '').trim()),
  )
}

/** Presses Duyệt (or Trả lại) and confirms in the dialog. */
export async function decide(page: Page, button: 'Duyệt' | 'Trả lại', note?: string): Promise<void> {
  await page.getByRole('button', { name: button, exact: true }).click()
  const dialog = page.getByRole('dialog').last()
  await expect(dialog).toBeVisible()
  if (note) await dialog.getByRole('textbox').fill(note)
  await dialog.getByRole('button', { name: /^(Xác nhận|Duyệt|Trả lại)/ }).click()
  await expect(page.getByRole('dialog')).toHaveCount(0)
}

export async function expectNoTemplateMarks(page: Page): Promise<void> {
  const text = await pageText(page)
  expect(text).not.toContain('{{')
  expect(text).not.toContain('}}')
  expect(text).not.toMatch(/\bundefined\b|\bNaN\b/)
}

/** The Proposals screen, opened from the sidebar. */
export async function openProposals(page: Page): Promise<void> {
  await goTo(page, 'Đề xuất và phê duyệt')
  await expect(page.getByRole('heading', { level: 1 })).toBeVisible()
  await expect(page.getByRole('tab', { name: /^Chờ tôi duyệt/ }).or(page.getByRole('button', { name: /^Chờ tôi duyệt/ }))).toBeVisible()
}

/** In the Proposals list, presses a row's "Duyệt", confirms, and closes the proposal if it opened over the list. */
export async function approveFromProposals(page: Page, orderId: string): Promise<void> {
  await openProposals(page)
  const row = rowWith(page, orderId)
  await expect(row, `${orderId} waits for this person`).toBeVisible()
  await row.getByRole('button', { name: /^Duyệt/ }).click()
  const confirm = page.getByRole('button', { name: /^Xác nhận duyệt/ })
  await expect(confirm).toBeVisible()
  await confirm.click()
  await expectLoaded(page)
  await expect(rowWith(page, orderId)).toHaveCount(0)
  // On a narrow window the proposal opens as a sheet over the list; close it so the side bar can be used again.
  const backdrop = page.locator('[data-panel-backdrop]')
  if (await backdrop.isVisible()) {
    await backdrop.click({ position: { x: 10, y: 400 } })
    await expect(backdrop).toBeHidden()
  }
}

/** Reads the state of an order's proposal back from the Proposals screen: "Tất cả", then the state. */
export async function listAllInState(page: Page, stateCode: string): Promise<string> {
  await openProposals(page)
  const all = page.getByRole('tab', { name: /^Tất cả/ }).or(page.getByRole('button', { name: /^Tất cả/ }))
  await all.first().click()
  await page.getByRole('combobox').selectOption(stateCode)
  await expect(page.getByRole('main').getByRole('table')).toBeVisible()
  // The rows on show stay until the filtered ones arrive and then cross-fade in, so read the list once it has settled.
  await page.waitForLoadState('networkidle')
  await page.waitForFunction(() => document.getAnimations().every((a) => a.playState !== 'running'))
  return norm(await page.getByRole('main').innerText())
}
