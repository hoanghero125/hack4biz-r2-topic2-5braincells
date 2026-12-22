// The five demo situations on the small invented data set (backend/tests/fixtures/mini), each clicked through as a
// signed-in user in engine mode: the same paths as the walk over the organisers' data, on the orders that mirror them
// (UI AC-16 to AC-28). It runs in CI beside the other smoke tests.
//
// It needs the API in engine mode on that data, with a store of its own: MRA_DATA_DIR and MRA_DB_PATH must be set in the
// environment of this run (the smoke config's API inherits them), and MRA_DB_PATH must name a fresh file, because the
// walk approves and exports. In sample mode, or without those two variables, every test is skipped with its reason.
// The proposals do not exist in a fresh store, so the run first creates them with `mra proposals create`, as the README says.
import { execFileSync } from 'node:child_process'
import { resolve } from 'node:path'
import { expect, test, type Page } from '@playwright/test'
import {
  actionButtons,
  approveFromProposals,
  dateSteps,
  decide,
  expectNoTemplateMarks,
  goTo,
  goToNextListPage,
  listAllInState,
  mainText,
  money,
  norm,
  openFromWork,
  openProposals,
  pageText,
  rowWith,
  signInAs,
  signOut,
  tab,
} from '../e2e-walk/test/walkSteps'

const WAITING = 'Bạn đã duyệt. Cần người phê duyệt thứ hai.'
const dataDir = process.env.MRA_DATA_DIR ?? ''
const dbPath = process.env.MRA_DB_PATH ?? ''
const envReason = !dataDir || !dbPath ? 'the situations walk needs MRA_DATA_DIR and a fresh MRA_DB_PATH in the environment of the run' : ''

test.beforeAll(() => {
  if (envReason) return
  execFileSync('uv', ['run', '--project', resolve(import.meta.dirname, '..', '..', 'backend'), 'mra', 'proposals', 'create', '--data', dataDir, '--db', dbPath], { stdio: 'pipe' })
})

test.beforeEach(async ({ request }) => {
  test.skip(envReason !== '', envReason)
  const meta = (await (await request.get('/api/meta')).json()) as { dataSource: string }
  test.skip(meta.dataSource === 'SAMPLE', 'the API is in sample mode: it stores nothing, so there is nothing to approve')
  const users = (await (await request.get('/api/demo-users')).json()) as { data: { userId: string }[] }
  const ids = new Set(users.data.map((u) => u.userId))
  const wanted = ['DEMO-ACCOUNTANT-MCH-C', 'DEMO-OWNER-MCH-A', 'DEMO-SECOND-MCH-A', 'DEMO-OWNER-MCH-B', 'DEMO-ACCOUNTANT-MCH-B']
  test.skip(!wanted.every((w) => ids.has(w)), 'the data set behind the API is not the small invented one')
})

async function expectAll(page: Page, texts: string[], where: 'main' | 'page' = 'main') {
  const text = where === 'main' ? await mainText(page) : await pageText(page)
  for (const t of texts) expect(text, `the screen shows "${t}"`).toContain(t)
}

/** From the Overview's own row when it is listed there, otherwise from the work list. */
async function openCase(page: Page, orderId: string, verb: string, workTab?: string) {
  await expect(page.getByRole('main').getByRole('row').nth(1)).toBeVisible()
  const row = rowWith(page, orderId)
  if ((await row.count()) > 0) {
    // The row has its three actions: "Quyết định" where a finding awaits one, otherwise "Xem đề xuất", named with the verb.
    const action = verb === 'Quyết định' ? row.getByRole('button', { name: /^Quyết định/ }) : row.getByRole('button', { name: new RegExp(`^Xem đề xuất: ${verb}`) })
    await expect(action).toBeVisible()
    await action.click()
    await expect(page.getByRole('heading', { level: 1, name: `Hồ sơ đơn ${orderId}` })).toBeVisible()
  } else {
    await openFromWork(page, orderId, workTab)
  }
}

test('D1 mirror: ORD-0043, a COD the carrier never remitted, claim, approve, export', async ({ page }) => {
  await signInAs(page, 'Accountant MCH-C')
  await openCase(page, 'ORD-0043', 'Khiếu nại')
  await tab(page, 'Tóm tắt')
  await expectAll(page, ['Loại chênh lệch: Thiếu hụt', 'Phải thu theo hợp đồng', money(383_000), 'Thiếu hụt', 'K-0012', money(17_000), 'Nguyên nhân: COD đã thu nhưng chưa nộp về'])
  // the cause is shown by its name, never its code (demo wording)
  expect(await mainText(page)).not.toContain('COD_NOT_REMITTED')
  const steps = await dateSteps(page)
  expect(steps).toHaveLength(5)
  expect(steps[0]).toContain('08/09/2026')
  expect(steps[1], 'the base day did not move').toContain('08/09/2026')
  expect(steps[1]).not.toContain('không phải ngày làm việc')
  expect(steps[2]).toContain('17/09/2026')
  expect(steps[2]).toMatch(/7 ngày làm việc/)
  expect((steps[2] ?? '').toLowerCase()).not.toContain('hạn')
  expect(steps[3]).toContain('18/09/2026')
  expect(steps[4]).toContain('02/12/2026')
  expect(steps[4]).toContain('sau hạn thanh toán')
  await expectNoTemplateMarks(page)

  await tab(page, 'Bằng chứng')
  await expectAll(page, ['ORD-0043', 'PAY-0043', 'SHP-0001'])
  await tab(page, 'Phân tích AI')
  await expectAll(page, ['Chưa có phân tích AI cho đơn này. Kết luận hiện tại do bộ quy tắc đối soát xác định.'])

  await tab(page, 'Đề xuất')
  await expectAll(page, ['Khiếu nại', 'J&T Express', money(383_000), 'Số tiền không vượt 1.000.000 ₫ và sổ sách không thay đổi, nên cần một người phê duyệt.'])
  await decide(page, 'Duyệt')
  await expect(page.getByRole('button', { name: 'Xuất hồ sơ' })).toBeVisible()
  expect(await pageText(page)).toContain('Đã duyệt')
  await page.getByRole('button', { name: 'Xuất hồ sơ' }).click()
  await expect(page.getByText('Không có gì được gửi đi', { exact: false })).toBeVisible()
  await expect(page.getByRole('button', { name: 'Xuất hồ sơ' })).toHaveCount(0)
  await expect(page.locator('a[download*=".json"]').or(page.getByRole('button', { name: /\.json|Tải/ })).first()).toBeVisible()
  await tab(page, 'Nhật ký')
  expect(await mainText(page)).toContain('Accountant MCH-C')
})

test('D2 mirror: ORD-0008, a duplicate capture: held money, refund, two different approvers', async ({ page }) => {
  await signInAs(page, 'Owner MCH-A')
  await openCase(page, 'ORD-0008', 'Hoàn tiền')
  await tab(page, 'Tóm tắt')
  // the refund is the excess plus the fee of the extra capture, each on its own row (demo wording)
  await expectAll(page, ['Thu thừa', 'Thu thừa đã về tài khoản', money(297_360), 'Đã thu', money(594_720), 'Cộng: phí của giao dịch thừa', money(2_640), 'Phải hoàn trả khách', money(300_000)])
  const summary = await mainText(page)
  expect(summary).not.toContain('Thiếu hụt')
  expect(summary).not.toMatch(/[-−–]\s?297\.360/)

  await tab(page, 'Đề xuất')
  await expectAll(page, ['Hoàn tiền', money(300_000), '112', '642', '3387', money(297_360), money(2_640), '07/11/2026', 'Thao tác này làm thay đổi sổ sách, nên cần hai người phê duyệt có tên.'])
  await decide(page, 'Duyệt')
  await expect(page.getByText(WAITING)).toBeVisible()
  expect(await actionButtons(page)).not.toContain('Duyệt')
  await page.reload()
  await expect(page.getByText(WAITING)).toBeVisible()

  await signOut(page)
  await signInAs(page, 'Second approver MCH-A')
  await openProposals(page)
  const row = rowWith(page, 'ORD-0008')
  await expect(row).toBeVisible()
  expect(norm(await row.innerText())).toContain('1/2')
  await approveFromProposals(page, 'ORD-0008')
  const approved = await listAllInState(page, 'APPROVED')
  expect(approved).toContain('ORD-0008')
  expect(approved).toContain('2/2')
})

test('D3 mirror: ORD-0028 is still inside its window: nothing to do, no button', async ({ page }) => {
  await signInAs(page, 'Owner MCH-B')
  await expect(page.getByRole('main').getByRole('button', { pressed: true }).first()).toContainText('ngày chốt số liệu')
  await page.getByRole('main').getByRole('link', { name: 'ORD-0028', exact: true }).click()
  await expect(page.getByRole('heading', { level: 1, name: 'Hồ sơ đơn ORD-0028' })).toBeVisible()

  await expectAll(page, ['Không có việc cần làm.', '03/12/2026', '04/12/2026'], 'page')
  expect(await actionButtons(page)).toEqual([])
  const steps = await dateSteps(page)
  // the data cut-off step sits in date order, before the due date it precedes (demo wording)
  expect(steps[2]).toContain('02/12/2026')
  expect(steps[3]).toContain('02/12/2026')
  expect(steps[3]).toContain('trước hạn thanh toán')
  expect(steps[4]).toContain('03/12/2026')
  for (const name of ['Bằng chứng', 'Phân tích AI', 'Đề xuất', 'Nhật ký']) {
    await tab(page, name)
    expect(await actionButtons(page), name).toEqual([])
  }

  await goTo(page, 'Các khoản phải thu')
  const table = page.getByRole('main').getByRole('table', { name: 'Các khoản phải thu', exact: true })
  await expect(table).toBeVisible()
  await expect(page.getByText('Chưa đến hạn: chưa tới hạn thanh toán theo hợp đồng, chưa cần xử lý. Quá hạn: đã qua hạn thanh toán mà chưa thu đủ (các đơn Thiếu hụt).')).toBeVisible()
  const row = rowWith(page, 'ORD-0028')
  const text = norm(await row.innerText())
  for (const v of [money(158_592), '02/12/2026', '03/12/2026', '04/12/2026']) expect(text).toContain(v)
  expect(await row.getByRole('button').count()).toBe(0)

  await goTo(page, 'Việc cần làm')
  await expect(page.getByRole('main').getByRole('row').nth(1)).toBeVisible()
  for (let i = 0; i < 20; i += 1) {
    expect(await mainText(page)).not.toContain('ORD-0028')
    const next = page.getByRole('button', { name: 'Trang sau' })
    if ((await next.count()) === 0 || (await next.isDisabled())) break
    await goToNextListPage(page)
  }
})

test('D4 mirror: ORD-0009, a stale fee in the books: a book correction by two people', async ({ page }) => {
  await signInAs(page, 'Owner MCH-A')
  await openCase(page, 'ORD-0009', 'Điều chỉnh sổ', 'Sai lệch sổ sách')
  await tab(page, 'Tóm tắt')
  await expectAll(page, ['Sai lệch sổ sách', 'Chênh lệch', money(394_000), 'K-0002', money(6_000), 'Nguyên nhân: Nội bộ đang dùng biểu phí cũ'])
  expect(await mainText(page)).not.toContain('STALE_FEE_SCHEDULE')
  expect(await mainText(page)).not.toContain('Thiếu hụt')
  await tab(page, 'Bằng chứng')
  await expectAll(page, ['K-0003', 'ORD-0009', 'PAY-0010', 'STL-0008-002'])
  await tab(page, 'Đề xuất')
  await expectAll(page, ['Điều chỉnh sổ', money(1_600), '642', '131'])
  await decide(page, 'Duyệt')
  await expect(page.getByText(WAITING)).toBeVisible()

  await signOut(page)
  await signInAs(page, 'Second approver MCH-A')
  await approveFromProposals(page, 'ORD-0009')
  expect(await listAllInState(page, 'APPROVED')).toContain('ORD-0009')
})

test('Edge mirror: ORD-0036 and ORD-0037, a pair that needs a person before anything can be approved', async ({ page }) => {
  await signInAs(page, 'Owner MCH-B')
  await openCase(page, 'ORD-0036', 'Quyết định')
  await tab(page, 'Tóm tắt')
  await expectAll(page, ['ORD-0036', 'ORD-0037', money(150_000)])
  expect((await mainText(page)).toLowerCase()).toContain('chứng từ mâu thuẫn')
  await expect(page.getByRole('main').getByRole('link', { name: 'ORD-0037' }).first()).toBeVisible()

  await tab(page, 'Đề xuất')
  await expect(page.getByRole('button', { name: 'Duyệt', exact: true })).toHaveCount(0)
  await tab(page, 'Tóm tắt')
  await expect(page.getByRole('button', { name: 'Duyệt', exact: true })).toHaveCount(0)
  expect(await page.locator('input[value="ACCEPT_GATEWAY_LINK"], option[value="ACCEPT_GATEWAY_LINK"]').count()).toBeGreaterThan(0)
  expect(await page.locator('input[value="ACCEPT_OMS_LINK"], option[value="ACCEPT_OMS_LINK"]').count()).toBeGreaterThan(0)
  expect(await page.locator('input[value="ACCEPT_RULES"], option[value="ACCEPT_RULES"]').count()).toBe(0)

  const radio = page.locator('input[value="ACCEPT_GATEWAY_LINK"]')
  if ((await radio.count()) > 0) await radio.check({ force: true })
  else await page.locator('select').filter({ has: page.locator('option[value="ACCEPT_GATEWAY_LINK"]') }).selectOption('ACCEPT_GATEWAY_LINK')
  await page.getByRole('main').getByRole('textbox').fill('Đã đối chiếu mã tham chiếu của cổng thanh toán.')
  await page.getByRole('button', { name: /^Ghi nhận/ }).click()
  await expect(page.getByRole('button', { name: 'Duyệt', exact: true })).toBeVisible()
  await expect(page.locator('input[value="ACCEPT_GATEWAY_LINK"]')).toHaveCount(0)
  await tab(page, 'Đề xuất')
  await expectAll(page, [money(150_000)])
  await decide(page, 'Duyệt')
  await expect(page.getByText(WAITING)).toBeVisible()

  await tab(page, 'Tóm tắt')
  await page.getByRole('main').getByRole('link', { name: 'ORD-0037' }).first().click()
  await expect(page.getByRole('heading', { level: 1, name: 'Hồ sơ đơn ORD-0037' })).toBeVisible()
  await expectAll(page, ['ORD-0036', money(150_000)])

  await signOut(page)
  await signInAs(page, 'Accountant MCH-B')
  await approveFromProposals(page, 'ORD-0036')
  expect(await listAllInState(page, 'APPROVED')).toContain('ORD-0036')
  await rowWith(page, 'ORD-0036').getByRole('button', { name: /^Mở hồ sơ/ }).click()
  await expect(page.getByRole('heading', { level: 1, name: 'Hồ sơ đơn ORD-0036' })).toBeVisible()
  await tab(page, 'Đề xuất')
  await page.getByRole('button', { name: 'Xuất hồ sơ' }).click()
  await expect(page.getByText('Không có gì được gửi đi', { exact: false })).toBeVisible()
  await expectNoTemplateMarks(page)
})
