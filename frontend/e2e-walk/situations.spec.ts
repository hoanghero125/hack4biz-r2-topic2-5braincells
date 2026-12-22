// The walk over the organisers' data: the four demo situations and the edge case, each clicked through as a signed-in
// user in engine mode (UI AC-16 to AC-28 and design section 3). It runs only when MRA_DATA_DIR and
// MRA_WALK_STORE_SOURCE point at the data and at a store made on it (see playwright.walk.config.ts); otherwise every
// test is skipped with its reason. The ids and figures are the ones the API returned for the run `3aa782463fc0728f`
// (rules assess-15, cut-off 02/12/2026); nothing is asserted that the API does not return.
import { expect, test, type Page } from '@playwright/test'
import {
  actionButtons,
  approveFromProposals,
  dateSteps,
  decide,
  expectLoaded,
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
} from './test/walkSteps'

const WAITING = 'Bạn đã duyệt. Cần người phê duyệt thứ hai.'

/** Set when the store holds no answer of the model, only the rules' own reading (`mra agent rules-only`): the same walk
 *  with no key, and every case must then say that the rules alone wrote it (US-47). */
const NO_MODEL = process.env.MRA_WALK_NO_MODEL === '1'

/** With no model the AI tab says so in its label, and names no model. */
async function expectRulesOnly(page: Page) {
  await expect(page.getByRole('tabpanel').getByText('Chỉ bộ quy tắc')).toBeVisible()
  await expectAll(page, ['Kiểm tra nội dung của bộ quy tắc'])
  expect(norm(await page.getByRole('tabpanel').innerText()), 'no model is named').not.toContain('claude')
}

test.beforeEach(async ({ request }) => {
  const reason = process.env.MRA_WALK_SKIP_REASON ?? 'the walk was started without its configuration'
  test.skip(reason !== '', reason)
  const users = (await (await request.get('/api/demo-users')).json()) as { data: { userId: string }[] }
  const ids = new Set(users.data.map((u) => u.userId))
  const wanted = ['DEMO-ACCOUNTANT-MCH-018', 'DEMO-ACCOUNTANT-MCH-011', 'DEMO-OWNER-MCH-011', 'DEMO-OWNER-MCH-030', 'DEMO-SECOND-MCH-030', 'DEMO-OWNER-MCH-031', 'DEMO-ACCOUNTANT-MCH-031']
  test.skip(!wanted.every((w) => ids.has(w)), 'the data set behind the API holds no demo merchants MCH-011, MCH-018, MCH-030 and MCH-031')
})

async function expectAll(page: Page, texts: string[], where: 'main' | 'page' = 'main') {
  const text = where === 'main' ? await mainText(page) : await pageText(page)
  for (const t of texts) expect(text, `the screen shows "${t}"`).toContain(t)
}

test('D1 money at risk: ORD-00047, claim the carrier, approve, export', async ({ page }) => {
  await signInAs(page, 'Accountant MCH-018')
  await openFromWork(page, 'ORD-00047', 'Thiếu hụt')
  await tab(page, 'Tóm tắt')

  // the summary: the statement and the five date steps
  await expectAll(page, ['Loại chênh lệch: Thiếu hụt', 'Phải thu theo hợp đồng', money(418_460), 'Thiếu hụt', 'CTR-0211', money(17_540), 'COD đã thu nhưng chưa nộp về', 'J&T Express'])
  // how the amount due is worked out, and the team that answers for it
  await expectAll(page, ['Cách tính số phải thu', money(411_000), money(25_000), `1,5% × ${money(436_000)} + ${money(11_000)}`, 'Nhóm phụ trách: Vận hành vận chuyển'])
  const steps = await dateSteps(page)
  expect(steps).toHaveLength(5)
  expect(steps[0]).toContain('02/09/2026')
  expect(steps[1]).toContain('03/09/2026')
  expect(steps[1], 'moved because 02/09 is not a working day').toContain('không phải ngày làm việc')
  expect(steps[1], 'not moved by the cut-off hour').not.toContain('17')
  expect(steps[2]).toContain('14/09/2026')
  expect(steps[2]).toMatch(/7 ngày làm việc/)
  expect((steps[2] ?? '').toLowerCase()).not.toContain('hạn')
  expect(steps[3]).toContain('15/09/2026')
  expect(steps[4]).toContain('02/12/2026')
  expect(steps[4]).toContain('sau hạn thanh toán')
  await expectNoTemplateMarks(page)

  await tab(page, 'Bằng chứng')
  // the sale, the payment, the waybill, the books and the contract, and the bank credit that is missing with its amount and date
  await expectAll(page, ['ORD-00047', 'PAY-000045', 'SHP-000003', 'Công nợ phải thu còn mở', 'CTR-0211', 'Đang hiệu lực', 'Chưa có khoản ghi có trên sao kê', 'Ngày thu dự kiến 14/09/2026', money(418_460)])
  expect(await page.getByRole('tabpanel').getByRole('row').filter({ hasText: /(ORD|PAY|SHP|STL|BNK|CTR)-\d/ }).count()).toBe(5)

  // the stored investigation, written by the model
  await tab(page, 'Phân tích AI')
  if (NO_MODEL) await expectRulesOnly(page)
  else {
    await expectAll(page, ['Cùng kết luận với bộ quy tắc', 'claude-haiku-5-5'])
    // the evidence is a table of record, field and value: the three cells of one row
    const evidenceRow = page
      .getByRole('tabpanel')
      .getByRole('row')
      .filter({ has: page.getByRole('cell', { name: 'SHP-000003', exact: true }) })
      .filter({ has: page.getByRole('cell', { name: 'Số tiền thu hộ', exact: true }) })
      .filter({ has: page.getByRole('cell', { name: /^436\.000\s₫$/ }) })
    await expect(evidenceRow.first(), 'SHP-000003, Số tiền thu hộ and 436.000 ₫ are the cells of one row').toBeVisible()
  }
  await expectNoTemplateMarks(page)
  // one card per hypothesis; the rejected ones are one button away
  const toggle = page.getByRole('tabpanel').getByRole('button', { name: /bác bỏ/ })
  await expect(toggle).toHaveAttribute('aria-expanded', 'false')
  await toggle.click()
  await expect(toggle).toHaveAttribute('aria-expanded', 'true')
  expect(await page.getByRole('tabpanel').getByRole('article').count(), 'one card per hypothesis').toBeGreaterThanOrEqual(NO_MODEL ? 2 : 3)

  // decide and hand over
  await tab(page, 'Đề xuất')
  await expectAll(page, ['Khiếu nại', 'J&T Express', money(418_460), 'Số tiền không vượt 1.000.000 ₫ và sổ sách không thay đổi, nên cần một người phê duyệt.'])
  await expect(page.getByRole('button', { name: 'Xuất hồ sơ' })).toHaveCount(0)
  await decide(page, 'Duyệt')
  await expect(page.getByRole('button', { name: 'Xuất hồ sơ' })).toBeVisible()
  expect(await pageText(page)).toContain('Đã duyệt')
  expect(await pageText(page)).toContain('Accountant MCH-018')
  await expect(page.getByRole('button', { name: 'Duyệt', exact: true })).toHaveCount(0)
  await page.getByRole('button', { name: 'Xuất hồ sơ' }).click()
  await expect(page.getByText('Không có gì được gửi đi.', { exact: false })).toBeVisible()
  await expect(page.getByRole('button', { name: 'Xuất hồ sơ' })).toHaveCount(0)
  await expect(page.locator('a[download*=".json"]').or(page.getByRole('button', { name: /\.json|Tải/ })).first()).toBeVisible()

  await tab(page, 'Nhật ký')
  expect(await mainText(page)).toContain('Accountant MCH-018')
  await expectNoTemplateMarks(page)
})

test('D2 customer money: ORD-00373, held, refund, two different approvers', async ({ page }) => {
  await signInAs(page, 'Accountant MCH-011')
  await openFromWork(page, 'ORD-00373', 'Thu thừa')
  await tab(page, 'Tóm tắt')
  await expectAll(page, ['Thu thừa', 'Thu thừa đã về tài khoản', money(922_807), 'Đã thu', money(1_845_614), money(8_193)])
  const summary = await mainText(page)
  expect(summary, 'the customer\'s money is not a shortfall').not.toContain('Thiếu hụt')
  expect(summary, 'held money has no minus sign').not.toMatch(/[-−–]\s?922\.807/)

  // the analysis names what the customer is owed, the fee included
  await tab(page, 'Phân tích AI')
  if (NO_MODEL) await expectRulesOnly(page)
  else await expectAll(page, ['Cùng kết luận với bộ quy tắc'])
  await expectAll(page, [`Số phải hoàn cho khách theo đề xuất: ${money(931_000)}`])

  await tab(page, 'Đề xuất')
  await expectAll(page, ['Hoàn tiền', money(931_000), '112', '642', '3387', money(922_807), money(8_193), '13/11/2026', 'Thao tác này làm thay đổi sổ sách, nên cần hai người phê duyệt có tên.'])
  await expectNoTemplateMarks(page)

  await decide(page, 'Duyệt')
  await expect(page.getByText(WAITING)).toBeVisible()
  expect(await actionButtons(page)).not.toContain('Duyệt')
  await page.reload()
  await expect(page.getByText(WAITING)).toBeVisible()
  expect(await actionButtons(page)).not.toContain('Duyệt')

  // the same person has nothing left to approve in the list
  await openProposals(page)
  await expect(page.getByRole('main').getByRole('row').nth(1)).toBeVisible()
  expect(await mainText(page)).not.toContain('ORD-00373')

  await signOut(page)
  await signInAs(page, 'Owner MCH-011')
  await openProposals(page)
  const row = rowWith(page, 'ORD-00373')
  await expect(row).toBeVisible()
  expect(norm(await row.innerText())).toContain('1/2')
  await approveFromProposals(page, 'ORD-00373')
  const approved = await listAllInState(page, 'APPROVED')
  expect(approved).toContain('ORD-00373')
  expect(approved).toContain('2/2')
})

test('D3 not lost, nothing to chase: ORD-02186 waits and has no button anywhere', async ({ page }) => {
  await signInAs(page, 'Accountant MCH-018')
  const calendar = page.getByRole('main')
  await expect(calendar.getByRole('button', { pressed: true }).first()).toContainText('ngày chốt số liệu')
  await page.getByRole('main').getByRole('link', { name: 'ORD-02186', exact: true }).click()
  await expect(page.getByRole('heading', { level: 1, name: 'Hồ sơ đơn ORD-02186' })).toBeVisible()

  await expectAll(page, ['Không có việc cần làm.', '03/12/2026', '04/12/2026'], 'page')
  expect(await actionButtons(page), 'no button in the rail or the page body').toEqual([])
  const steps = await dateSteps(page)
  expect(steps[1]).toContain('23/11/2026')
  expect(steps[1]).toContain('17')
  expect(steps[1]).toContain('không phải ngày làm việc')
  expect(steps[2]).toContain('02/12/2026')
  // the steps are in date order, so the closing date comes before the deadline it has not reached
  expect(steps[3]).toContain('trước hạn thanh toán')
  expect(steps[4]).toContain('03/12/2026')
  for (const name of ['Bằng chứng', 'Phân tích AI', 'Đề xuất', 'Nhật ký']) {
    await tab(page, name)
    expect(await actionButtons(page), name).toEqual([])
  }
  await tab(page, 'Phân tích AI')
  await expectAll(page, ['Khoản này chưa đến hạn nên không cần AI phân tích.'])
  await tab(page, 'Đề xuất')
  await expect(page.getByRole('button', { name: 'Duyệt', exact: true })).toHaveCount(0)

  // on the way, in order of the expected date
  await goTo(page, 'Các khoản phải thu')
  const table = page.getByRole('main').getByRole('table', { name: 'Các khoản phải thu', exact: true })
  await expect(table).toBeVisible()
  await expect(page.getByText('Chưa đến hạn: chưa tới hạn thanh toán theo hợp đồng, chưa cần xử lý. Quá hạn: đã qua hạn thanh toán mà chưa thu đủ (các đơn Thiếu hụt).')).toBeVisible()
  const row = rowWith(page, 'ORD-02186')
  await expect(row).toBeVisible()
  const text = norm(await row.innerText())
  for (const v of [money(120_990), '02/12/2026', '03/12/2026', '04/12/2026']) expect(text).toContain(v)
  expect(await row.getByRole('button').count()).toBe(0)
  const heads = (await table.getByRole('columnheader').allInnerTexts()).map((h) => norm(h).toLowerCase())
  const at = heads.findIndex((h) => h.includes('dự kiến'))
  expect(at).toBeGreaterThanOrEqual(0)
  const dates: string[] = []
  for (const r of await table.getByRole('row').all()) {
    const cells = await r.getByRole('cell').allInnerTexts()
    // an overdue order with no due date in its records says so and has no place in the order of dates
    if (cells.length <= at || norm(cells[at]) === 'Chưa có ngày') continue
    dates.push(cells[at]!.match(/(\d{2})\/(\d{2})\/(\d{4})/)?.slice(1).reverse().join('-') ?? '')
  }
  expect(dates.length).toBeGreaterThan(1)
  expect(dates, 'expected dates ascend').toEqual([...dates].sort())

  // and nowhere on the work list
  await goTo(page, 'Việc cần làm')
  await expect(page.getByRole('main').getByRole('row').nth(1)).toBeVisible()
  for (let i = 0; i < 20; i += 1) {
    expect(await mainText(page)).not.toContain('ORD-02186')
    const next = page.getByRole('button', { name: 'Trang sau' })
    if ((await next.count()) === 0 || (await next.isDisabled())) break
    await goToNextListPage(page)
  }
})

test('D4 books wrong, money right: ORD-02095, a book correction by two people', async ({ page }) => {
  await signInAs(page, 'Owner MCH-030')
  await openFromWork(page, 'ORD-02095', 'Sai lệch sổ sách')
  await tab(page, 'Tóm tắt')
  await expectAll(page, ['Sai lệch sổ sách', 'Chênh lệch', money(1_652_830), 'CTR-0343', money(25_170), 'Nội bộ đang dùng biểu phí cũ'])
  const books = ['Đối chiếu sổ sách', money(25_170), `1,5% × ${money(1_678_000)} Hợp đồng CTR-0343 áp dụng từ 15/10/2026`, money(18_458), `1,1% × ${money(1_678_000)} Hợp đồng CTR-0342 đã hết hiệu lực`, money(6_712)]
  await expectAll(page, books)
  expect(await mainText(page), 'no money is short').not.toContain('Thiếu hụt')

  await tab(page, 'Bằng chứng')
  // what MoMo took, and the two contract rows: the ended one the books used and the one in force MoMo charged by
  await expectAll(page, ['CTR-0342', 'Đã hết hiệu lực', 'CTR-0343', 'Đang hiệu lực', 'PAY-002091', 'STL-01588-002'])

  // the first answer of the AI was refused, and the larger model's is the one shown
  await tab(page, 'Phân tích AI')
  if (NO_MODEL) await expectRulesOnly(page)
  else {
    const runs = page.getByRole('tabpanel').getByRole('row')
    await expect(runs.filter({ hasText: 'claude-haiku-5-5' })).toContainText('Không hiển thị')
    await expect(runs.filter({ hasText: 'claude-opus-5-5' })).toContainText('Đang hiển thị')
  }
  await tab(page, 'Đề xuất')
  // the approver reads what was taken, what was booked and the entry on one tab
  await expectAll(page, ['Điều chỉnh sổ', ...books, '642', '131'])
  await decide(page, 'Duyệt')
  await expect(page.getByText(WAITING)).toBeVisible()

  await signOut(page)
  await signInAs(page, 'Second approver MCH-030')
  await approveFromProposals(page, 'ORD-02095')
  expect(await listAllInState(page, 'APPROVED')).toContain('ORD-02095')
})

test('Edge: ORD-01482 and ORD-01483, a pair that needs a person before anything can be approved', async ({ page }) => {
  await signInAs(page, 'Owner MCH-031')
  await openFromWork(page, 'ORD-01482')
  await tab(page, 'Tóm tắt')

  // the pair, side by side, with the mark of conflicting evidence
  await expectAll(page, ['ORD-01482', 'ORD-01483', money(1_918_000), money(1_889_230)])
  expect((await mainText(page)).toLowerCase()).toContain('chứng từ mâu thuẫn')
  await expectAll(page, [`Dù liên kết nào đúng, một trong hai đơn đã giao vẫn chưa thu được ${money(1_918_000)}.`])
  await expect(page.getByRole('main').getByRole('link', { name: 'ORD-01483' }).first()).toBeVisible()

  // two hypotheses, neither settled, and what holds under both
  await tab(page, 'Phân tích AI')
  if (NO_MODEL) await expectRulesOnly(page)
  else await expectAll(page, ['chưa gửi gì cho khách'])
  await expectNoTemplateMarks(page)

  // no Duyệt before a determination
  await tab(page, 'Tóm tắt')
  await expect(page.getByRole('button', { name: 'Duyệt', exact: true })).toHaveCount(0)
  expect(await page.locator('input[value="ACCEPT_GATEWAY_LINK"], option[value="ACCEPT_GATEWAY_LINK"]').count()).toBeGreaterThan(0)
  expect(await page.locator('input[value="ACCEPT_OMS_LINK"], option[value="ACCEPT_OMS_LINK"]').count()).toBeGreaterThan(0)
  expect(await page.locator('input[value="ACCEPT_RULES"], option[value="ACCEPT_RULES"]').count(), 'a pair is not decided by the rules').toBe(0)

  // the owner records the gateway's link, with a note
  const radio = page.locator('input[value="ACCEPT_GATEWAY_LINK"]')
  if ((await radio.count()) > 0) await radio.check({ force: true })
  else await page.locator('select').filter({ has: page.locator('option[value="ACCEPT_GATEWAY_LINK"]') }).selectOption('ACCEPT_GATEWAY_LINK')
  await page.getByRole('main').getByRole('textbox').fill('Đã đối chiếu mã tham chiếu của cổng thanh toán.')
  await page.getByRole('button', { name: /^Ghi nhận/ }).click()
  await expect(page.getByRole('button', { name: 'Duyệt', exact: true })).toBeVisible()
  await expect(page.locator('input[value="ACCEPT_GATEWAY_LINK"]')).toHaveCount(0)

  await tab(page, 'Đề xuất')
  await expectAll(page, [money(1_918_000), '131', '642', money(28_770), money(1_889_230)])
  await decide(page, 'Duyệt')
  await expect(page.getByText(WAITING)).toBeVisible()

  // the other order shows the same pair
  await tab(page, 'Tóm tắt')
  await page.getByRole('main').getByRole('link', { name: 'ORD-01483' }).first().click()
  await expect(page.getByRole('heading', { level: 1, name: 'Hồ sơ đơn ORD-01483' })).toBeVisible()
  await expectAll(page, ['ORD-01482', money(1_918_000), money(1_889_230)])

  // the accountant is the second approver; then the pack is handed over
  await signOut(page)
  await signInAs(page, 'Accountant MCH-031')
  await approveFromProposals(page, 'ORD-01482')
  expect(await listAllInState(page, 'APPROVED')).toContain('ORD-01482')
  await rowWith(page, 'ORD-01482').getByRole('button', { name: /^Mở hồ sơ/ }).click()
  await expect(page.getByRole('heading', { level: 1, name: 'Hồ sơ đơn ORD-01482' })).toBeVisible()
  await tab(page, 'Đề xuất')
  await page.getByRole('button', { name: 'Xuất hồ sơ' }).click()
  await expect(page.getByText('Không có gì được gửi đi', { exact: false })).toBeVisible()
  await expectNoTemplateMarks(page)
})

for (const { merchant, name, channels, piles, due, overview, advice } of [
  {
    merchant: 'MCH-018',
    name: 'Organic Góc Bếp',
    channels: 2,
    piles: [45, 6, 8],
    due: 53,
    overview: ['45 đơn', '6 đơn', '8 đơn', money(1_853_890)],
    advice: ['POS Giữ nguyên', 'Website Đổi nhà cung cấp', 'Đổi Giao Hàng Nhanh, Giao Hàng Tiết Kiệm, J&T Express sang VietQR', money(1_161_970), 'Tách tài khoản kinh doanh'],
  },
  {
    merchant: 'MCH-011',
    name: 'Denim Dust Studio',
    channels: 3,
    piles: [46, 5, 8],
    due: 54,
    overview: ['46 đơn', '5 đơn', '8 đơn', money(1_838_585), money(1_720_047)],
    advice: ['Shopee Giữ nguyên', 'TikTok Shop Giữ nguyên', 'Website Đổi nhà cung cấp', 'Đổi Giao Hàng Nhanh, J&T Express sang VietQR', money(1_723_585)],
  },
])
  test(`Merchant view: ${merchant}, the overview and the channel recommendation with the VPBank service`, async ({ page }) => {
    await signInAs(page, `Owner ${merchant}`)
    await expectLoaded(page)
    await expectAll(page, [name, ...overview])

    // each pile of the ring opens exactly the orders it counts, and a match rate the due orders it is taken over
    const listOf = (orders: number) => expect(page.getByRole('main').getByText(`trên ${orders} đơn hàng`)).toBeVisible()
    for (const [i, pile] of ['Đã đối soát khớp', 'Chưa đến hạn', 'Cần xử lý'].entries()) {
      await page.getByRole('main').getByRole('link', { name: pile, exact: true }).click()
      await listOf(piles[i]!)
      await goTo(page, 'Tổng quan')
    }
    await goTo(page, 'Phân tích kênh')
    await expectLoaded(page)
    await page.getByRole('main').getByRole('link', { name: new RegExp(`^${piles[0]}/${due} .*Khớp đầy đủ, Cả doanh nghiệp$`) }).click()
    await listOf(due)

    await goTo(page, 'Phân tích kênh')
    await tab(page, 'Khuyến nghị')
    await expectLoaded(page)
    await expectAll(page, ['Chỉ bộ quy tắc', ...advice])
    // the VPBank services compared with a channel open under it, with the published fee and what they are not
    const compare = page.getByRole('main').locator('summary', { hasText: 'So sánh tham khảo với VPBank' })
    expect(await compare.count(), 'one comparison per channel').toBe(channels)
    await compare.last().click()
    await expect(compare.last().locator('..').getByText('MerchantQR').first()).toBeVisible()
    await expectAll(page, ['MerchantQR', '0,3%', 'đây không phải lời chào bán hay cam kết của VPBank'])
    await expectNoTemplateMarks(page)
  })
