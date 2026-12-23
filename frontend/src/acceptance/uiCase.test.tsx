// UI AC-16 to AC-25: the case screen (S3), against the contract-based stand-in API.
// Every id, name and figure here is made up for these tests; the Vietnamese texts are the ones the criteria and the design name.
import { cleanup, screen, waitFor, within } from '@testing-library/react'
import { beforeAll, describe, expect, it, vi } from 'vitest'
import { MERCHANT_A, dict, failure, investigationIdOf, openApp, proposalIdOf, switchTo, type App, type FakeReference, type World } from './test/contractApi'
import {
  ACCOUNTANT_ID,
  BANK_AT_MERCHANT_ID,
  BASE,
  ENGINE_META,
  N,
  OWNER_ID,
  OWNER_NAME,
  SAMPLE_META,
  SECOND_ID,
  buildCaseWorld,
  casePath,
  code,
} from './test/caseWorld'
import { climb, installDialogPolyfill, main, money, norm, textOf } from './test/ui'

vi.setConfig({ testTimeout: 30_000 })
beforeAll(installDialogPolyfill)

const TABS = ['Tóm tắt', 'Bằng chứng', 'Phân tích AI', 'Đề xuất', 'Nhật ký']
const KIND = { LOSS: 'Thiếu hụt', EXCESS: 'Thu thừa', BOOKKEEPING: 'Sai lệch sổ sách' }
const EMPTY = '–'

interface Options {
  as?: string
  world?: World
  language?: 'vi' | 'en'
  intercept?: Parameters<typeof openApp>[0]['intercept']
}
async function openCase(n: number, tab?: string, options: Options = {}): Promise<App> {
  const app = await openApp({ path: casePath(n, tab), signedInAs: options.as ?? OWNER_ID, world: options.world ?? buildCaseWorld(), language: options.language, intercept: options.intercept })
  const title = options.language === 'en' ? `Case file for order ${code(n)}` : `Hồ sơ đơn ${code(n)}`
  await screen.findByRole('heading', { level: 1, name: title }, { timeout: 10_000 })
  return app
}
/** The case once its tab has loaded: the text of the whole page, as a reader sees it. */
const page = () => norm(document.body.textContent)
async function pageHas(text: string | RegExp) {
  await waitFor(() => (typeof text === 'string' ? expect(page()).toContain(text) : expect(page()).toMatch(text)), { timeout: 4000 })
}
const panel = () => screen.getByRole('tabpanel')
async function tabPanel(): Promise<HTMLElement> {
  return screen.findByRole('tabpanel', {}, { timeout: 4000 })
}
async function goToTab(app: App, name: string) {
  await app.user.click(await screen.findByRole('tab', { name }))
}
const buttonsOutsideChrome = () =>
  screen.queryAllByRole('button').filter((b) => b.closest('nav, header, [role="banner"], [role="navigation"]') === null)
const approveButton = () => screen.queryByRole('button', { name: 'Duyệt' })
const rejectButton = () => screen.queryByRole('button', { name: 'Trả lại' })

// ---- AC-16 frame -----------------------------------------------------------------------------------

describe('UI AC-16 frame', () => {
  it('UI AC-16 the h1 reads "Hồ sơ đơn {orderId}", with a link back to Orders', async () => {
    await openCase(N.loss)
    expect(screen.getAllByRole('heading', { level: 1 })).toHaveLength(1)
    const back = within(main()).getAllByRole('link').find((a) => a.getAttribute('href') === `${BASE}/orders`)
    expect(back, 'a link to the Orders screen inside the page').toBeDefined()
  })

  it('UI AC-16 the kind chip, the state chip, the channel, the provider and the order time show', async () => {
    await openCase(N.loss)
    await pageHas(KIND.LOSS)
    // the kind chip is the one badge outside the tab panel; the summary's own rows are inside it
    const chips = screen.getAllByText(KIND.LOSS, { exact: true }).filter((el) => /rounded-full/.test(el.className) && !el.closest('[role="tabpanel"]'))
    expect(chips).toHaveLength(1)
    const text = page()
    expect(text).toContain('CH_ODD')
    expect(text).toContain('PV_THREE')
    expect(text).toContain('02/09/2026')
  })

  it('UI AC-16 the five tabs are ARIA tabs in this order', async () => {
    await openCase(N.loss)
    const names = within(main()).getAllByRole('tab').map((t) => textOf(t))
    expect(names).toEqual(TABS)
    expect(screen.getAllByRole('tablist').length).toBeGreaterThan(0)
  })

  it.each([
    ['Tóm tắt', 'summary'],
    ['Bằng chứng', 'evidence'],
    ['Phân tích AI', 'investigation'],
    ['Đề xuất', 'proposal'],
    ['Nhật ký', 'history'],
  ])('UI AC-16 choosing %s sets ?tab=%s', async (name, value) => {
    const app = await openCase(N.loss, name === 'Tóm tắt' ? 'evidence' : undefined)
    await goToTab(app, name)
    await waitFor(() => expect(app.search()).toContain(`tab=${value}`))
    expect(screen.getByRole('tab', { name })).toHaveAttribute('aria-selected', 'true')
  })

  it.each(['summary', 'evidence', 'investigation', 'proposal', 'history'])('UI AC-16 opening the address with ?tab=%s selects that tab (a reload keeps it)', async (value) => {
    await openCase(N.loss, value)
    const selected = within(main()).getAllByRole('tab').filter((t) => t.getAttribute('aria-selected') === 'true')
    expect(selected).toHaveLength(1)
    expect(textOf(selected[0])).toBe(TABS[['summary', 'evidence', 'investigation', 'proposal', 'history'].indexOf(value)])
  })

  it('UI AC-16 with no ?tab= the summary shows', async () => {
    await openCase(N.loss)
    expect(screen.getByRole('tab', { name: 'Tóm tắt' })).toHaveAttribute('aria-selected', 'true')
  })

  it('UI AC-16 an unknown order shows the 404 message and a way back to Orders', async () => {
    await openApp({ path: `${BASE}/orders/T-ORD-9999`, signedInAs: OWNER_ID, world: buildCaseWorld() })
    await pageHas('Không tìm thấy đơn này')
    const back = within(main()).getAllByRole('link').find((a) => a.getAttribute('href') === `${BASE}/orders`)
    expect(back).toBeDefined()
  })

  it('UI AC-16 the case reads the order, and only the investigation and proposal it names', async () => {
    const app = await openCase(N.loss, 'proposal')
    await pageHas('Dòng một của bản nháp')
    expect(app.callsTo('GET', `/api/merchants/${MERCHANT_A}/orders/${code(N.loss)}`).length).toBeGreaterThan(0)
    expect(app.calls.filter((x) => x.status >= 400).map((x) => `${x.method} ${x.path} ${x.status}`)).toEqual([])
  })
})

// ---- AC-17 summary ---------------------------------------------------------------------------------

/** The five steps of the dates, as the listitems of the list that holds them. */
function dateSteps(): HTMLElement[] {
  const lists = within(screen.getByRole('tabpanel'))
    .getAllByRole('list')
    .filter((l) => within(l).queryAllByRole('listitem').length >= 5)
  const list = lists.find((l) => textOf(l).includes('Bắt đầu tính')) ?? lists[0]
  if (!list) throw new Error('no list of five date steps')
  return within(list).getAllByRole('listitem').map((i) => i as HTMLElement)
}
const conclusion = (): string => {
  const heading = screen.getByRole('heading', { name: 'Kết luận' })
  return textOf(heading.parentElement).replace('Kết luận', '').trim()
}

describe('UI AC-17 summary', () => {
  it('UI AC-17 the conclusion for a loss with nothing received, past its deadline, says the money has not come and the deadline has passed', async () => {
    await openCase(N.lossNothingReceived)
    await screen.findByRole('heading', { name: 'Kết luận' })
    expect(conclusion()).toBe('Chưa nhận được khoản thu của đơn này và đã quá hạn thanh toán theo hợp đồng.')
  })

  it('UI AC-17 a loss that was paid in part never says the money has not come', async () => {
    await openCase(N.loss)
    await screen.findByRole('heading', { name: 'Kết luận' })
    expect(conclusion()).not.toContain('Chưa nhận được')
    expect(conclusion()).not.toBe('')
  })

  it.each([
    ['one order', N.awaitingAgree],
    ['a pair, with no date and no contract', N.pairA],
  ])('UI AC-17 a finding that awaits a decision (%s) says a person must decide, with no deadline and no "not arrived"', async (_name, n) => {
    await openCase(n)
    await screen.findByRole('heading', { name: 'Kết luận' })
    const sentence = conclusion()
    expect(sentence).toContain('quyết định')
    expect(sentence).not.toContain('đã quá hạn thanh toán')
    expect(sentence).not.toContain('Chưa nhận được')
  })

  it.each([
    ['matched in full', N.matched],
    ['a book gap', N.books],
    ['the customer\'s money', N.excess],
  ])('UI AC-17 the last date step of an order past its window (%s) says "sau hạn thanh toán", not overdue and not that the money has not come', async (_name, n) => {
    await openCase(n)
    await screen.findByRole('heading', { name: 'Kết luận' })
    const last = textOf(dateSteps()[4] as HTMLElement)
    expect(last).toContain('sau hạn thanh toán')
    expect(last).not.toContain('quá hạn')
    expect(last).not.toContain('Chưa nhận được')
  })

  it('UI AC-17 the conclusion holds no figure and differs by kind and by window', async () => {
    const texts: string[] = []
    for (const n of [N.lossNothingReceived, N.loss, N.excess, N.books, N.insideWindowDelay, N.awaitingAgree]) {
      await openCase(n)
      await screen.findByRole('heading', { name: 'Kết luận' })
      const sentence = conclusion()
      expect(sentence, `conclusion of ${code(n)}`).not.toBe('')
      expect(sentence, `no figure in the conclusion of ${code(n)}`).not.toMatch(/\d/)
      texts.push(sentence)
      cleanup()
    }
    expect(new Set(texts).size, 'six situations, six sentences').toBe(6)
  })

  it('UI AC-17 the facts name the kind, the cause by its name (never its code), the priority and the agreement of the investigation', async () => {
    await openCase(N.loss)
    await pageHas('Nguyên nhân thử nghiệm A')
    const text = page()
    expect(text).not.toContain('T_CAUSE_ALPHA')
    expect(text).toContain('Nguyên nhân thử nghiệm A')
    const kindFact = within(panel()).getByText('Loại chênh lệch:', { exact: false }).parentElement!
    expect(textOf(kindFact)).toBe(`Loại chênh lệch: ${KIND.LOSS}`)
    expect(text).toContain('Trung bình')
    expect(text).toContain('Cùng kết luận với bộ quy tắc')
  })

  it('UI AC-17 an order with no investigation shows no agreement', async () => {
    await openCase(N.noInvestigation)
    await pageHas('Nguyên nhân thử nghiệm A')
    expect(page()).not.toContain('Cùng kết luận với bộ quy tắc')
  })

  it('UI AC-17 the statement: entitlement, received, and the shortfall named "Thiếu hụt"', async () => {
    await openCase(N.loss)
    await pageHas(money(418_460))
    const p = panel()
    for (const [label, amount] of [
      ['Phải thu theo hợp đồng', 418_460],
      ['Đã thu', 18_460],
      ['Thiếu hụt', 400_000],
    ] as const) {
      const holder = within(p).getAllByText(label, { exact: true }).find((el) => [el, el.parentElement, el.parentElement?.parentElement].some((a) => a && textOf(a).includes(money(amount))))
      expect(holder, `${label} next to ${money(amount)}`).toBeDefined()
    }
  })

  it('UI AC-17 money taken back after it arrived: the net received is negative, named as such, and the conclusion says so', async () => {
    const world = buildCaseWorld()
    const order = world.orders[MERCHANT_A]!.find((o) => o.orderId === code(N.loss))!
    order.moneyPosition = { ...order.moneyPosition!, moneyReceivedVnd: -381_540 }
    await openCase(N.loss, undefined, { world })
    await pageHas('Đơn này đã được thanh toán nhưng sau đó bị trừ lại')
    expect(page()).not.toContain('Chưa nhận được khoản thu')
    const p = panel()
    const label = within(p).getByText('Thực thu ròng', { exact: true })
    expect([label, label.parentElement, label.parentElement?.parentElement].some((a) => a && textOf(a).includes('381.540'))).toBe(true)
    expect(within(p).queryByText('Đã thu', { exact: true })).toBeNull()
  })

  it('UI AC-17 a negative exposure is the customer\'s money: named "Thu thừa đã về tài khoản", shown without a minus sign', async () => {
    await openCase(N.excess)
    await pageHas(money(922_807))
    const p = panel()
    const label = within(p).getAllByText('Thu thừa đã về tài khoản', { exact: true })[0]!
    expect([label, label.parentElement, label.parentElement?.parentElement].some((a) => a && textOf(a).includes(money(922_807)))).toBe(true)
    expect(textOf(p)).not.toMatch(/[-−–]\s?922\.807/)
    expect(textOf(p)).toContain(money(1_845_614))
  })

  // A duplicate capture refunds the customer's whole payment, while what arrived was net of the fee taken on it: the table
  // explains the gap as that fee, which the proposed entry debits, so the refund it proposes matches the table.
  it('UI AC-17 an excess refunded with the fee taken on it shows the excess, the fee and the refund that adds them up', async () => {
    const world = buildCaseWorld()
    const order = world.orders[MERCHANT_A]!.find((o) => o.orderId === code(N.excess))!
    order.fees = { processingFeeVnd: 8_193, commissionVnd: 0, payoutDeductionVnd: 0 }
    const proposal = world.proposals[MERCHANT_A]!.find((p) => p.proposalId === proposalIdOf(N.excess))!
    proposal.journalLines = [
      { account: '112', debitVnd: 922_807, creditVnd: 0, orderId: code(N.excess) },
      { account: '642', debitVnd: 8_193, creditVnd: 0, orderId: code(N.excess) },
      { account: '3387', debitVnd: 0, creditVnd: 931_000, orderId: code(N.excess) },
    ]
    for (const language of ['vi', 'en'] as const) {
      await openCase(N.excess, undefined, { world, language })
      await pageHas(money(931_000))
      const rows = within(panel()).getAllByRole('table')[0]!.querySelectorAll('tbody tr')
      const lines = [...rows].map((row) => norm(row.textContent))
      expect(lines).toEqual(
        language === 'vi'
          ? [
              `Phải thu theo hợp đồng ${money(922_807)}`,
              `Đã thu ${money(1_845_614)}`,
              `Thu thừa đã về tài khoản ${money(922_807)}`,
              `Cộng: phí của giao dịch thừa (bút toán đề xuất ghi Nợ TK 642) ${money(8_193)}`,
              `Phải hoàn trả khách ${money(931_000)}`,
            ]
          : [
              `Due under the contract ${money(922_807)}`,
              `Received ${money(1_845_614)}`,
              `Excess received in the account ${money(922_807)}`,
              `Add: fee on the extra payment (the proposed entry debits account 642) ${money(8_193)}`,
              `Refund owed to the customer ${money(931_000)}`,
            ],
      )
      cleanup()
    }
  })

  it('UI AC-17 the case header names the channel and the provider, never their codes', async () => {
    const world = buildCaseWorld()
    const order = world.orders[MERCHANT_A]!.find((o) => o.orderId === code(N.loss))!
    order.channel = 'WEB'
    order.provider = 'JNT'
    for (const [language, line] of [['vi', 'Website · Nhà cung cấp J&T Express ·'], ['en', 'Website · Provider: J&T Express ·']] as const) {
      await openCase(N.loss, undefined, { world, language })
      expect(page(), language).toContain(line)
      cleanup()
    }
  })

  it('UI AC-17 an excess whose refund gap is not one of its fees keeps the one line "Thu thừa đã về tài khoản"', async () => {
    await openCase(N.excess)
    await pageHas(money(922_807))
    expect(textOf(panel())).not.toContain('Phải hoàn trả khách')
    expect(within(panel()).getAllByText('Thu thừa đã về tài khoản', { exact: true }).length).toBeGreaterThan(0)
  })

  it('UI AC-17 a cancelled or refunded order also shows its contract net; an order due its net does not repeat it', async () => {
    const line = 'Thực nhận theo hợp đồng, trước khi hủy hoặc hoàn tiền'
    for (const basis of ['ZERO_CANCELLED', 'NET_AFTER_REFUND', 'CONTRACTUAL_NET'] as const) {
      const world = buildCaseWorld()
      const order = world.orders[MERCHANT_A]!.find((o) => o.orderId === code(N.loss))!
      order.contractualNetVnd = 273_000
      Object.assign(order.moneyPosition!, { basis, entitlementVnd: 0 })
      await openCase(N.loss, undefined, { world })
      await pageHas('Phải thu theo hợp đồng')
      const row = within(panel()).queryByRole('row', { name: new RegExp(line) })
      if (basis === 'CONTRACTUAL_NET') expect(row, basis).toBeNull()
      else expect(textOf(row!), basis).toContain(money(273_000))
      cleanup()
    }
  })

  it('UI AC-17 a payment recorded for another order is named as the reason of the missing date, not "no payment found"', async () => {
    await openCase(N.pairA)
    await pageHas('Khoản thanh toán T-PAY-PAIR được hệ thống bán hàng gắn vào đơn này, nhưng cổng thanh toán ghi cho đơn khác')
    expect(page()).not.toContain('Không tìm thấy khoản thanh toán nào của đơn hàng này.')
    cleanup()
    await openCase(N.blank)
    await pageHas('Không tìm thấy khoản thanh toán nào của đơn hàng này.')
  })

  it('UI AC-17 a zero exposure is named "Chênh lệch"', async () => {
    await openCase(N.books)
    await pageHas(money(1_652_830))
    expect(within(panel()).getAllByText('Chênh lệch', { exact: true }).length).toBeGreaterThan(0)
  })

  it('UI AC-17 only the fee lines that are not zero show, and the contract id', async () => {
    await openCase(N.loss)
    await pageHas(money(17_540))
    const text = textOf(panel())
    expect(text).toContain('T-CON-801')
    expect(text, 'no zero fee line').not.toMatch(/(^|[^\d.])0 ₫/)
  })

  it('UI AC-17 a pair with no non-zero fee and no contract shows no "Các khoản khấu trừ theo hợp đồng" block', async () => {
    await openCase(N.pairA)
    await pageHas(money(1_889_230))
    expect(textOf(main())).not.toContain('Các khoản khấu trừ theo hợp đồng')
  })

  it('UI AC-17 on a pair, the first date step with no date shows the reason the API gives, and the others do not repeat it', async () => {
    await openCase(N.pairA)
    await pageHas('Bắt đầu tính')
    const steps = dateSteps()
    expect(textOf(steps[1] as HTMLElement)).toContain('Chưa có thanh toán')
    for (const i of [2, 3]) expect(textOf(steps[i] as HTMLElement), `step ${i + 1}`).not.toContain('Chưa có thanh toán')
  })

  it('UI AC-17 an order with fees and a contract still shows the "Các khoản khấu trừ theo hợp đồng" block', async () => {
    await openCase(N.loss)
    await pageHas(money(17_540))
    expect(textOf(main())).toContain('Các khoản khấu trừ theo hợp đồng')
  })

  /** The table under the given heading, as rows of [label, note or null, amount]. */
  function tableRows(heading: string): (string | null)[][] {
    const table = within(panel()).getByText(heading, { exact: true }).closest('table')!
    return [...table.querySelectorAll('tbody tr')].map((row) => {
      const [label, amount] = [...row.querySelectorAll('td')] as HTMLElement[]
      const note = label!.querySelector('span')
      return [textOf(label!).replace(note ? textOf(note) : '', '').trim(), note ? textOf(note) : null, textOf(amount!)]
    })
  }

  it('UI AC-17 the amount due is taken apart: each part with its sign, each fee with the contract rate, and the total', async () => {
    const world = buildCaseWorld()
    const order = world.orders[MERCHANT_A]!.find((o) => o.orderId === code(N.loss))!
    order.dueLines = [
      { part: 'SELLING_PRICE', amountVnd: 411_000, terms: null },
      { part: 'BUYER_SHIPPING', amountVnd: 25_000, terms: null },
      { part: 'PAYMENT_FEE', amountVnd: -17_540, terms: { baseVnd: 436_000, ratesBps: [150], fixedVnd: 11_000 } },
    ]
    await openCase(N.loss, undefined, { world })
    await pageHas('Cách tính số phải thu')
    expect(tableRows('Cách tính số phải thu')).toEqual([
      ['Giá bán sau giảm giá của cửa hàng', null, money(411_000)],
      ['Phí vận chuyển khách trả', null, money(25_000)],
      ['Phí thanh toán', `1,5% × ${money(436_000)} + ${money(11_000)}`, `-${money(17_540)}`],
      ['Số phải thu', 'Hợp đồng T-CON-801', money(418_460)],
    ])
    // the fees are in the working, so the shorter block does not repeat them
    expect(textOf(main())).not.toContain('Các khoản khấu trừ theo hợp đồng')
  })

  it('UI AC-17 an amount missing from the books shows what the payout took beside what the books carry', async () => {
    const world = buildCaseWorld()
    const order = world.orders[MERCHANT_A]!.find((o) => o.orderId === code(N.books))!
    order.booksGap = {
      item: 'PAYMENT_FEE',
      onPayoutVnd: 25_170,
      bookedVnd: 18_458,
      gapVnd: 6_712,
      payoutPricedOn: { contractId: 'T-CON-NEW', effectiveFrom: '2026-10-15', terms: { baseVnd: 1_678_000, ratesBps: [150], fixedVnd: 0 } },
      bookedPricedOn: { contractId: 'T-CON-OLD', effectiveFrom: '2026-01-01', terms: { baseVnd: 1_678_000, ratesBps: [110], fixedVnd: 0 } },
    }
    const rows = [
      ['Phí thanh toán đã bị trừ', `1,5% × ${money(1_678_000)} Hợp đồng T-CON-NEW áp dụng từ 15/10/2026`, money(25_170)],
      ['Đã ghi trên sổ', `1,1% × ${money(1_678_000)} Hợp đồng T-CON-OLD đã hết hiệu lực`, money(18_458)],
      ['Sổ còn ghi thiếu', null, money(6_712)],
    ]
    const app = await openCase(N.books, undefined, { world })
    await pageHas('Đối chiếu sổ sách')
    expect(tableRows('Đối chiếu sổ sách')).toEqual(rows)
    // the approver reads the same comparison above the entry
    await app.user.click(screen.getByRole('tab', { name: 'Đề xuất' }))
    await waitFor(() => expect(tableRows('Khoản')).toEqual(rows))
  })

  it('UI AC-17 a finding that is not about the books shows no books table', async () => {
    await openCase(N.loss)
    await pageHas(money(418_460))
    expect(page()).not.toContain('Đối chiếu sổ sách')
  })

  it('UI AC-17 the facts name the team that answers for the finding', async () => {
    const world = buildCaseWorld()
    world.proposals[MERCHANT_A]!.find((p) => p.proposalId === proposalIdOf(N.loss))!.ownerTeam = 'carrier_ops'
    await openCase(N.loss, undefined, { world })
    await pageHas('Nhóm phụ trách')
    const fact = within(panel()).getByText('Nhóm phụ trách:', { exact: false }).parentElement!
    expect(textOf(fact)).toBe('Nhóm phụ trách: Vận hành vận chuyển')
  })

  it('UI AC-17 the date steps come in order, each with its date', async () => {
    await openCase(N.loss)
    await pageHas('Bắt đầu tính')
    const steps = dateSteps()
    expect(steps).toHaveLength(5)
    ;['02/09/2026', '03/09/2026', '14/09/2026', '15/09/2026', '10/12/2026'].forEach((date, i) => expect(textOf(steps[i]), `step ${i + 1}`).toContain(date))
  })

  it('UI AC-17 the base day says why it moved: a day that is not a working day', async () => {
    await openCase(N.loss)
    await pageHas('Bắt đầu tính')
    expect(textOf(dateSteps()[1])).toContain('không phải ngày làm việc')
    expect(textOf(dateSteps()[1])).not.toContain('17')
  })

  it('UI AC-17 a base day moved by the cut-off hour names that hour', async () => {
    const world = buildCaseWorld()
    const order = world.orders[MERCHANT_A]!.find((o) => o.orderId === code(N.loss))!
    order.baseDayMovedByCutoff = true
    order.baseDayMovedByNonBusinessDay = false
    await openCase(N.loss, undefined, { world })
    await pageHas('Đơn này đã được thanh toán')
    expect(textOf(dateSteps()[1])).toContain('17')
    expect(textOf(dateSteps()[1])).not.toContain('không phải ngày làm việc')
  })

  it('UI AC-17 the expected date shows the contract\'s business days and is never called a deadline; the last day of grace is "hạn thanh toán"', async () => {
    await openCase(N.loss)
    await pageHas('Bắt đầu tính')
    const steps = dateSteps()
    expect(textOf(steps[2])).toMatch(/7 ngày làm việc/)
    expect(textOf(steps[2]).toLowerCase()).not.toContain('hạn')
    expect(textOf(steps[3]).toLowerCase()).toContain('hạn thanh toán')
  })

  it.each([
    [1, 'base day plus 1 working day under the contract'],
    [2, 'base day plus 2 working days under the contract'],
  ] as const)('UI AC-17 in English a contract of %i business day(s) reads "%s"', async (days, sentence) => {
    const world = buildCaseWorld()
    const order = world.orders[MERCHANT_A]!.find((o) => o.orderId === code(N.loss))!
    order.slaBusinessDays = days
    await openCase(N.loss, undefined, { world, language: 'en' })
    await waitFor(() => expect(dateSteps().length).toBe(5), { timeout: 4000 })
    expect(textOf(dateSteps()[2])).toContain(sentence)
    expect(textOf(dateSteps()[2])).not.toMatch(/working day\(s\)/)
  })

  it('UI AC-17 the cut-off step says "sau hạn thanh toán" past the window and "trước hạn thanh toán" inside it', async () => {
    const cutoffStep = () => dateSteps().find((step) => textOf(step).includes('Ngày chốt số liệu'))!
    await openCase(N.loss)
    await pageHas('Bắt đầu tính')
    expect(textOf(cutoffStep())).toContain('sau hạn thanh toán')
    expect(textOf(cutoffStep())).not.toContain('trước hạn thanh toán')
    cleanup()
    await openCase(N.insideWindowDelay)
    await screen.findByRole('heading', { name: 'Kết luận' })
    expect(textOf(cutoffStep())).toContain('trước hạn thanh toán')
    expect(textOf(cutoffStep())).not.toContain('sau hạn thanh toán')
  })

  it('UI AC-17 the steps read in date order: a cut-off before the payment date comes before that step', async () => {
    for (const name of [N.loss, N.insideWindowDelay]) {
      await openCase(name)
      await screen.findByRole('heading', { name: 'Kết luận' })
      const days = dateSteps()
        .map((step) => /(\d{2})\/(\d{2})\/(\d{4})/.exec(textOf(step)))
        .filter((m) => m !== null)
        .map((m) => `${m[3]}-${m[2]}-${m[1]}`)
      expect(days.length, String(name)).toBe(5)
      expect(days, String(name)).toEqual([...days].sort())
      cleanup()
    }
  })

  it('UI AC-17 a field the API leaves null shows a dash, and the reason the API gives', async () => {
    await openCase(N.blank)
    await screen.findByRole('heading', { name: 'Kết luận' })
    expect(page()).toContain('Chưa có thanh toán')
    const steps = dateSteps()
    for (const i of [1, 2, 3]) expect(textOf(steps[i]), `step ${i + 1}`).toContain(EMPTY)
    expect(page()).not.toContain('NaN')
    expect(page()).not.toContain('undefined')
    expect(page()).not.toContain('null')
  })

  it('UI AC-17 no figure is red and no amount has a minus: amounts read d.ddd ₫', async () => {
    await openCase(N.loss)
    await pageHas(money(418_460))
    for (const m of textOf(panel()).match(/[\d.]+\s?₫/g) ?? []) expect(m).toMatch(/^\d{1,3}(\.\d{3})*\s₫$/)
  })
})

// ---- AC-18 evidence --------------------------------------------------------------------------------

describe('UI AC-18 evidence', () => {
  it('UI AC-18 one row per record: kind name, record id, time or a dash, amount or a dash', async () => {
    const app = await openCase(N.loss, 'evidence')
    const table = await within(await tabPanel()).findByRole('table')
    const rows = within(table).getAllByRole('row').filter((r) => within(r).queryAllByRole('columnheader').length === 0)
    expect(rows).toHaveLength(3)
    const [order, payment, shipment] = rows.map((r) => textOf(r))
    expect(order).toContain('Đơn hàng')
    expect(order).toContain(code(N.loss))
    expect(order).toContain('02/09/2026')
    expect(order, 'amount null: a dash').toContain(EMPTY)
    expect(payment).toContain('Thanh toán')
    expect(payment).toContain('T-PAY-801')
    expect(payment).toContain(money(436_000))
    expect(payment, 'time null: a dash').toContain(EMPTY)
    expect(shipment).toContain('Vận đơn')
    expect(shipment).toContain('T-SHP-801')
    expect((shipment ?? '').split(EMPTY).length - 1, 'time and amount are both dashes').toBeGreaterThanOrEqual(2)
    expect(app.pathname()).toBe(`${BASE}/orders/${code(N.loss)}`)
  })

  it('UI AC-18 a record shows its state in words and the partner\'s own reference; a state with no word is a dash', async () => {
    const world = buildCaseWorld()
    const order = world.orders[MERCHANT_A]!.find((o) => o.orderId === code(N.loss))!
    order.evidence = [
      { kind: 'SHIPMENT', recordId: 'T-SHP-1', occurredAt: '2026-09-04T10:00:00+07:00', amountVnd: 436_000, partnerRef: 'T-WAYBILL-9', status: 'COD_NOT_REMITTED' },
      { kind: 'CONTRACT_ROW', recordId: 'T-CTR-1', occurredAt: '2026-01-01T00:00:00+07:00', amountVnd: null },
    ]
    await openCase(N.loss, 'evidence', { world })
    const rows = within(await within(await tabPanel()).findByRole('table')).getAllByRole('row').slice(1).map((r) => textOf(r))
    expect(rows[0]).toContain('T-WAYBILL-9')
    expect(rows[0]).toContain('Chưa nộp tiền thu hộ')
    expect(rows[0]).toContain('04/09/2026')
    expect(rows[1], 'no state and no amount: two dashes').toMatch(/–.*01\/01\/2026.*–/)
  })

  it.each([
    ['vi', 'Chưa có khoản ghi có trên sao kê', 'Ngày thu dự kiến 16/09/2026'],
    ['en', 'No credit on the bank statement', 'Expected receipt 16/09/2026'],
  ] as const)('UI AC-18 when a credit never came, the last row says so with the amount and the date it was due (%s)', async (language, title, due) => {
    const world = buildCaseWorld()
    const order = world.orders[MERCHANT_A]!.find((o) => o.orderId === code(N.loss))!
    Object.assign(order, { missingCredit: { expectedVnd: 418_460, dueDate: '2026-09-16', labels: [] } })
    await openCase(N.loss, 'evidence', { world, language })
    const last = textOf(within(await within(await tabPanel()).findByRole('table')).getAllByRole('row').at(-1)!)
    expect(last).toContain(title)
    expect(last).toContain(due)
    expect(last).toContain(money(418_460))
  })

  it('UI AC-18 with no expected date on the order, the date of the missing credit is called provisional', async () => {
    const world = buildCaseWorld()
    const order = world.orders[MERCHANT_A]!.find((o) => o.orderId === code(N.loss))!
    Object.assign(order, { expectedPayoutDate: null, missingCredit: { expectedVnd: 418_460, dueDate: '2026-09-16', labels: [] } })
    await openCase(N.loss, 'evidence', { world })
    const last = textOf(within(await within(await tabPanel()).findByRole('table')).getAllByRole('row').at(-1)!)
    expect(last).toContain('Ngày thu tạm tính 16/09/2026')
    expect(last).not.toContain('dự kiến')
  })

  it('UI AC-18 an order with no evidence says there is no record', async () => {
    await openCase(N.blank, 'evidence')
    await pageHas('Chưa có bản ghi nào.')
  })
})

// ---- AC-19 investigation ---------------------------------------------------------------------------

describe('UI AC-19 investigation', () => {
  it('UI AC-19 with no investigation: the no-investigation text, nothing else', async () => {
    await openCase(N.noInvestigation, 'investigation')
    await pageHas('Chưa có phân tích AI cho đơn này. Kết luận hiện tại do bộ quy tắc đối soát xác định.')
  })

  it('UI AC-19 RUNNING says it is not finished and shows no result', async () => {
    await openCase(N.running, 'investigation')
    await pageHas('Phân tích chưa hoàn tất')
    expect(textOf(panel())).not.toContain('Giả thuyết')
  })

  it('UI AC-19 FAILED says it did not succeed and shows no result', async () => {
    await openCase(N.failed, 'investigation')
    await pageHas('Phân tích không thành công')
    expect(textOf(panel())).not.toContain('Giả thuyết')
  })

  it('UI AC-19 a LIVE investigation: the chip "Phân tích AI", the agreement, the confidence, the model and the completion date', async () => {
    await openCase(N.loss, 'investigation')
    await pageHas('Cùng kết luận với bộ quy tắc')
    const p = textOf(panel())
    expect(p).toContain('Phân tích AI')
    expect(p).not.toContain('Chỉ bộ quy tắc')
    expect(p).toContain('Cao')
    expect(p).toContain('test-model-9')
    expect(p).toContain('09/12/2026')
  })

  it('UI AC-19 a rules-only investigation carries the chip "Chỉ bộ quy tắc" and its explanation', async () => {
    await openCase(N.rulesOnly, 'investigation')
    await pageHas('Giải thích chỉ của bộ quy tắc.')
    expect(textOf(panel())).toContain('Chỉ bộ quy tắc')
    expect(within(panel()).queryAllByText('Phân tích AI', { exact: true })).toHaveLength(0)
  })

  it('UI AC-19 the explanation is in the screen\'s language and every {{reference}} is resolved by its value type', async () => {
    await openCase(N.loss, 'investigation')
    await pageHas(`Đơn ${code(N.loss)} giao ngày`)
    const p = textOf(panel())
    expect(p).toContain(`Đơn ${code(N.loss)} giao ngày 03/09/2026`)
    expect(p, 'a datetime shows its date').toContain('03/09/2026')
    expect(p, 'a vnd value').toContain(`hãng thu hộ ${money(436_000)}`)
    expect(p, 'a bool reads Có').toContain('thu hộ: Có')
    expect(p, 'any other value as it is').toContain('trạng thái PENDING_TEST')
    expect(page(), 'a reference the API does not give').not.toContain('T-NOWHERE')
    expect(page()).not.toContain('{{')
    expect(page()).not.toContain('}}')
  })

  it('UI AC-19 in English the explanation is the English text, resolved the same way', async () => {
    await openCase(N.loss, 'investigation', { language: 'en' })
    await pageHas('was delivered on 03/09/2026')
    expect(page()).toContain(`carrier collected ${money(436_000)}`)
    expect(page()).not.toContain('{{')
    expect(page()).not.toContain('Đơn T-ORD')
  })

  it('UI AC-19 the hypotheses: statement, status, evidence for and against, each reference as a row of record, field and value', async () => {
    const app = await openCase(N.loss, 'investigation')
    await pageHas('Giả thuyết thử nghiệm một.')
    // the rejected hypothesis is one button away
    await app.user.click(within(panel()).getByRole('button', { name: /giả thuyết bị bác bỏ/ }))
    const [supported, rejected] = within(panel()).getAllByRole('article')
    const first = textOf(supported)
    const second = textOf(rejected)
    expect(first).toContain('Giả thuyết thử nghiệm một.')
    const cellsOf = (card: HTMLElement) => within(card).getAllByRole('row').map((r) => within(r).queryAllByRole('cell').map(textOf))
    expect(cellsOf(supported!)).toContainEqual(['T-SHP-801', 'Số tiền thu hộ', money(436_000)])
    expect(cellsOf(supported!)).toContainEqual([code(N.loss), 'Mã đơn', code(N.loss)])
    expect(second).toContain('Giả thuyết thử nghiệm hai.')
    const delivered = cellsOf(rejected!).find((cells) => cells[1] === 'Giao hàng lúc')
    expect(delivered?.[0]).toBe(code(N.loss))
    expect(delivered?.[2]).toContain('03/09/2026')
    expect(first, 'supported and rejected read differently').toContain('Được ủng hộ')
    expect(second).toContain('Bị bác bỏ')
  })

  describe('references of every kind', () => {
    const refOf = (reference: string, valueType: string, value: FakeReference['value'], field: string | null, recordId: string | null): FakeReference => ({
      reference,
      recordId,
      table: 't',
      field,
      value,
      valueType,
      labels: [],
      isDerived: recordId === null,
      isNamedByField: recordId === null,
      subjectIds: [],
    })
    function referenceWorld(): World {
      const world = buildCaseWorld()
      const inv = world.investigations[investigationIdOf(N.loss)]!
      inv.references = [
        ...inv.references,
        refOf('T-CON-1.fee_bps', 'bps', 183, 'fee_bps', 'T-CON-1'),
        refOf('T-CON-1.cap_bps', 'bps', 9100, 'cap_bps', 'T-CON-1'),
        refOf('T-ID-1.status', 'id', 'PENDING', 'status', 'T-ID-1'),
        refOf('T-ID-1.count', 'int', 42, 'count', 'T-ID-1'),
        refOf('T-REC-77', 'string', null, null, 'T-REC-77'),
        refOf('calc.T-ORD-9', 'string', null, null, null),
      ]
      inv.result!.explanation = {
        vi: 'Phí {{T-CON-1.fee_bps}}, trần {{T-CON-1.cap_bps}}; mã {{T-ID-1.status}}; số {{T-ID-1.count}}; khối {{calc.T-ORD-9}}.',
        en: 'Fee {{T-CON-1.fee_bps}}, cap {{T-CON-1.cap_bps}}; id {{T-ID-1.status}}; count {{T-ID-1.count}}; block {{calc.T-ORD-9}}.',
      }
      inv.result!.hypotheses = [{ ...inv.result!.hypotheses[0]!, evidenceFor: ['T-REC-77', 'calc.T-ORD-9', `T-SHP-${N.loss}.cod_amount_vnd`] }, ...inv.result!.hypotheses.slice(1)]
      return world
    }

    it('UI AC-19 a bps value shows as a percentage, an id or an int value as it is', async () => {
      await openCase(N.loss, 'investigation', { world: referenceWorld() })
      await pageHas('Phí 1,83%, trần 91%;')
      const p = page()
      expect(p, 'an id is not looked up as a code').toContain('mã PENDING;')
      expect(p).not.toContain('Đang chờ')
      expect(p).toContain('số 42;')
      expect(p).not.toContain('{{')
    })

    it('UI AC-19 a bps value shows as a percentage in English, with a decimal point', async () => {
      await openCase(N.loss, 'investigation', { world: referenceWorld(), language: 'en' })
      await pageHas('Fee 1.83%, cap 91%;')
      expect(page()).toContain('id PENDING;')
      expect(page()).toContain('count 42;')
    })

    it('UI AC-19 a reference that names only a record shows the record id once and no dash', async () => {
      await openCase(N.loss, 'investigation', { world: referenceWorld() })
      await pageHas('Giả thuyết thử nghiệm một.')
      const items = within(panel()).getAllByRole('row').filter((li) => textOf(li).includes('T-REC-77'))
      expect(items).toHaveLength(1)
      expect(textOf(items[0])).toBe('T-REC-77')
      expect(page().split('T-REC-77')).toHaveLength(2)
    })

    it('UI AC-19 a reference to a whole worked-out block prints no raw internal key', async () => {
      await openCase(N.loss, 'investigation', { world: referenceWorld() })
      await pageHas('Giả thuyết thử nghiệm một.')
      expect(page()).not.toContain('calc.')
      expect(page()).not.toContain('T-ORD-9')
    })
  })

  it('UI AC-19 the conclusion that holds under all hypotheses shows when the API gives it', async () => {
    await openCase(N.loss, 'investigation')
    await pageHas(`Kết luận thử nghiệm dưới mọi giả thuyết ${money(436_000)}.`)
    cleanup()
    await openCase(N.rulesOnly, 'investigation')
    await pageHas('Giải thích chỉ của bộ quy tắc.')
    expect(page()).not.toContain('dưới mọi giả thuyết')
  })

  it('UI AC-19 each checker rule shows with its outcome', async () => {
    await openCase(N.loss, 'investigation')
    await pageHas('C1')
    const p = panel()
    const rowOf = (rule: string) => {
      const el = within(p).getAllByText(rule, { exact: true })[0]!
      return textOf(el.closest('tr, li') ?? el.parentElement)
    }
    const [c1, c2, c3] = [rowOf('C1'), rowOf('C2'), rowOf('C3')].map((t, i) => t.replace(`C${i + 1}`, '').trim())
    expect(c1).not.toBe('')
    expect(c2).not.toBe('')
    expect(c3).not.toBe('')
    expect(new Set([c1, c2, c3]).size, 'passed, fired and not applicable read differently').toBe(3)
  })

  it('UI AC-19 the pair\'s two unresolved hypotheses both show', async () => {
    await openCase(N.pairA, 'investigation')
    await pageHas('Liên kết của cổng đúng.')
    expect(page()).toContain('Liên kết của hệ thống bán hàng đúng.')
    expect(page()).toContain('Dù liên kết nào đúng, chưa gửi gì cho khách.')
  })
})

// ---- AC-20 proposal tab ----------------------------------------------------------------------------

describe('UI AC-20 proposal tab', () => {
  it('UI AC-20 the tab does not repeat the rail: recipient, amount and rule text are not in the tab, and the amount shows once on the page', async () => {
    await openCase(N.loss, 'proposal')
    await pageHas('Dòng một của bản nháp')
    const p = textOf(panel())
    expect(p).not.toContain('PV_THREE')
    expect(p).not.toContain(money(407_070))
    expect(p).not.toContain('Cần một người duyệt (thử).')
    expect(p).not.toContain('Cần một người duyệt')
    // the rail keeps them, once
    expect(page().split(money(407_070)).length - 1, 'the amount of the action shows once on the screen').toBe(1)
    expect(page().split('Cần một người duyệt (thử).').length - 1, 'the rule text shows once on the screen').toBe(1)
  })

  it('UI AC-20 a proposal of two components lists both in the tab, each by its action words', async () => {
    await openCase(N.excess, 'proposal')
    await tabPanel()
    await waitFor(() => expect(textOf(panel())).toContain('Hoàn tiền'))
    expect(textOf(panel())).toContain('Điều chỉnh sổ')
  })

  it('UI AC-20 a proposal of one component lists that one only', async () => {
    await openCase(N.loss, 'proposal')
    await pageHas('Dòng một của bản nháp')
    expect(textOf(panel())).toContain('Khiếu nại')
    expect(textOf(panel())).not.toContain('Điều chỉnh sổ')
    expect(textOf(panel())).not.toContain('Hoàn tiền')
  })

  it('UI AC-20 the rule text in the rail is in the screen\'s language', async () => {
    await openCase(N.loss, 'proposal')
    await pageHas('Dòng một của bản nháp')
    expect(page()).toContain('Cần một người duyệt (thử).')
    expect(page()).not.toContain('One approval (test).')
  })

  it('UI AC-20 the owner team shows by a dictionary name, never as the raw code (unknown codes read as generic text)', async () => {
    const world = buildCaseWorld()
    const proposal = world.proposals[MERCHANT_A]?.find((x) => x.proposalId === proposalIdOf(N.loss))
    if (!proposal) throw new Error('the loss proposal is missing from the world')
    proposal.ownerTeam = 'carrier_ops'
    await openCase(N.loss, 'proposal', { world })
    await pageHas('Dòng một của bản nháp')
    expect(textOf(panel())).not.toContain('carrier_ops')
    expect(textOf(panel())).toContain('Nhóm phụ trách')
    cleanup()
    await openCase(N.loss, 'proposal')
    await pageHas('Dòng một của bản nháp')
    expect(page(), 'a code the dictionary does not know').not.toContain('carrier_ops_test')
  })

  it('UI AC-20 in English the owner team is a name too, and the label is English', async () => {
    const world = buildCaseWorld()
    const proposal = world.proposals[MERCHANT_A]?.find((x) => x.proposalId === proposalIdOf(N.loss))
    if (!proposal) throw new Error('the loss proposal is missing from the world')
    proposal.ownerTeam = 'carrier_ops'
    await openCase(N.loss, 'proposal', { world, language: 'en' })
    await pageHas('Draft line one')
    expect(page()).not.toContain('carrier_ops')
  })

  it('UI AC-20 in English the draft is English', async () => {
    await openCase(N.loss, 'proposal', { language: 'en' })
    await pageHas('Draft line one')
    expect(page()).toContain('One approval (test).')
    expect(page()).not.toContain('Cần một người duyệt (thử).')
    expect(page()).not.toContain('Dòng một của bản nháp')
  })

  it('UI AC-20 the approvals given are in the rail once: name, role, time and note appear once on the screen', async () => {
    await openCase(N.awaitingSecond, 'proposal')
    await pageHas(OWNER_NAME)
    expect(textOf(panel())).not.toContain(OWNER_NAME)
    expect(textOf(panel())).not.toContain('Ghi chú thử nghiệm')
    // the sidebar names the signed-in user too, so count in the main content only
    const content = textOf(main())
    expect(content.split(OWNER_NAME).length - 1, 'the approver shows once').toBe(1)
    expect(content.split('Ghi chú thử nghiệm').length - 1, 'the note shows once').toBe(1)
    expect(content).toContain('Chủ doanh nghiệp')
    expect(content).toContain('09/12/2026')
  })

  it('UI AC-20 the journal lines table has account, debit, credit and order, and no total of its own', async () => {
    await openCase(N.loss, 'proposal')
    await pageHas('3387')
    const p = panel()
    const table = within(p).getAllByRole('table').find((t) => textOf(t).includes('3387'))!
    const rows = within(table).getAllByRole('row').filter((r) => within(r).queryAllByRole('columnheader').length === 0)
    expect(rows).toHaveLength(3)
    const credit = rows.find((r) => textOf(r).includes('3387'))!
    expect(textOf(credit)).toContain(money(931_000))
    expect(textOf(credit)).toContain(code(N.loss))
    expect(textOf(rows.find((r) => textOf(r).includes('642'))!)).toContain(money(31_000))
    expect(textOf(p), 'no sum of the lines').not.toContain('1.862.000')
    expect(textOf(p)).not.toContain('931.031')
  })

  it('UI AC-20 a reference date shows its date and the dictionary\'s citation, never the API\'s English source', async () => {
    await openCase(N.loss, 'proposal')
    await pageHas('13/11/2026')
    expect(page()).not.toContain('SOURCE-ENGLISH-ONLY-MARKER')
    const el = within(panel()).getAllByText(/13\/11\/2026/)[0]!
    const holder = textOf(el.closest('li, tr, div') ?? el)
    expect(holder.replace('13/11/2026', '').trim().length, 'a citation beside the date').toBeGreaterThan(10)
  })

  it('UI AC-20 a reference date before the data date says it is already past; a later one does not', async () => {
    await openCase(N.loss, 'proposal')
    await pageHas('13/11/2026')
    expect(page()).toContain('13/11/2026 · Hết thời hạn 60 ngày để khách khiếu nại giao dịch · đã qua trước ngày chốt số liệu')
    cleanup()
    const world = buildCaseWorld({ ...ENGINE_META, cutoffDate: '2026-11-13' })
    await openCase(N.loss, 'proposal', { world })
    await pageHas('13/11/2026')
    expect(page()).not.toContain('đã qua trước ngày chốt số liệu')
  })

  it('a dispute whose estimated day has passed says to ask the provider now; one still ahead does not', async () => {
    const dispute = (date: string) => {
      const world = buildCaseWorld()
      for (const p of Object.values(world.proposals ?? {}).flat()) p.referenceDates = [{ kind: 'DOCUMENTS_DUE', date, isLegal: false, source: 'x' }]
      return world
    }
    await openCase(N.loss, 'proposal', { world: dispute('2026-10-14') })
    await pageHas('14/10/2026 · Ngày cần gửi chứng từ tranh chấp (ước tính) · đã qua trước ngày chốt số liệu')
    expect(page()).toContain('Liên hệ ngay nhà cung cấp thanh toán để hỏi còn nhận chứng từ không.')
    cleanup()
    await openCase(N.loss, 'proposal', { world: dispute('2027-01-04') })
    await pageHas('04/01/2027 · Ngày cần gửi chứng từ tranh chấp (ước tính)')
    expect(page()).not.toContain('Liên hệ ngay nhà cung cấp thanh toán')
  })

  it('UI AC-20 the draft keeps its line breaks, and the English-only explanation is not shown', async () => {
    await openCase(N.loss, 'proposal')
    await pageHas('Dòng một của bản nháp')
    const el = within(panel()).getAllByText(/Dòng một của bản nháp/)[0]!
    const holder = el.closest('pre, p, div') ?? el
    const keptByText = (holder.textContent ?? '').includes('Dòng một của bản nháp\nDòng hai của bản nháp')
    const keptByElements = holder.querySelectorAll('br').length > 0 || within(holder as HTMLElement).queryAllByText(/Dòng hai của bản nháp/).length > 0
    expect(keptByText || keptByElements, 'two lines, not one run').toBe(true)
    expect(page()).not.toContain('EXPLANATION-ENGLISH-ONLY-MARKER')
  })

  it('UI AC-20 an order with no proposal shows no decision and no made-up figure on this tab', async () => {
    await openCase(N.running, 'proposal')
    await tabPanel()
    expect(approveButton()).toBeNull()
    expect(rejectButton()).toBeNull()
    expect(textOf(panel())).not.toMatch(/NaN|undefined|null/)
  })
})

// ---- AC-21 decision --------------------------------------------------------------------------------

const REFUSALS = [
  ['ROLE_NOT_ALLOWED', 403],
  ['SECOND_APPROVER_MUST_DIFFER', 409],
  ['ALREADY_DECIDED', 409],
  ['INVALID_STATE', 409],
  ['STALE_FINDING', 409],
  ['DETERMINATION_REQUIRED', 409],
  ['NOT_AVAILABLE_YET', 501],
] as const

async function openDialog(app: App, opener: 'Duyệt' | 'Trả lại'): Promise<HTMLElement> {
  await app.user.click(await screen.findByRole('button', { name: opener }))
  return screen.findByRole('dialog')
}
const confirmIn = (dialog: HTMLElement) =>
  within(dialog)
    .getAllByRole('button')
    .find((b) => /^(Xác nhận|Duyệt|Trả lại)/.test(textOf(b)))!
const cancelIn = (dialog: HTMLElement) =>
  within(dialog)
    .getAllByRole('button')
    .find((b) => /^(Hủy|Huỷ|Đóng|Quay lại)/.test(textOf(b)))
const postsTo = (app: App, suffix: string) => app.calls.filter((c) => c.method === 'POST' && c.path.endsWith(suffix))

describe('UI AC-21 decision: who sees the buttons', () => {
  it.each([
    ['owner', OWNER_ID],
    ['accountant', ACCOUNTANT_ID],
    ['second approver', SECOND_ID],
  ])('UI AC-21 the %s sees Duyệt and Trả lại on a proposal that is PROPOSED', async (_name, user) => {
    await openCase(N.loss, 'proposal', { as: user })
    expect(await screen.findByRole('button', { name: 'Duyệt' })).toBeEnabled()
    expect(rejectButton()).toBeEnabled()
  })

  it('UI AC-21 a bank user sees neither button', async () => {
    await openApp({ path: casePath(N.loss, 'proposal'), signedInAs: BANK_AT_MERCHANT_ID, world: buildCaseWorld() })
    await waitFor(() => expect(document.body.textContent).toBeTruthy())
    await new Promise((r) => setTimeout(r, 300))
    expect(approveButton()).toBeNull()
    expect(rejectButton()).toBeNull()
  })

  it.each([
    ['APPROVED', N.approved],
    ['EXPORTED', N.exported],
    ['REJECTED', N.rejected],
    ['NEEDS_DETERMINATION', N.needsDetermination],
  ])('UI AC-21 a proposal in %s offers neither Duyệt nor Trả lại', async (_state, n) => {
    await openCase(n, 'proposal')
    await tabPanel()
    await new Promise((r) => setTimeout(r, 300))
    expect(approveButton()).toBeNull()
    expect(rejectButton()).toBeNull()
  })

  it('UI AC-21 a proposal awaiting a second approver offers the buttons to someone who has not approved', async () => {
    await openCase(N.awaitingSecond, 'proposal', { as: ACCOUNTANT_ID })
    expect(await screen.findByRole('button', { name: 'Duyệt' })).toBeEnabled()
  })

  it('UI AC-21 the one who gave the first approval is told so, and has no buttons', async () => {
    await openCase(N.awaitingSecond, 'proposal', { as: OWNER_ID })
    await pageHas('Bạn đã duyệt. Cần người phê duyệt thứ hai.')
    expect(approveButton()).toBeNull()
    expect(rejectButton()).toBeNull()
  })

  it('US-26 the only person who may approve is told that a second approver must be named', async () => {
    const world = buildCaseWorld()
    Object.assign(world.proposals[MERCHANT_A]!.find((p) => p.proposalId === proposalIdOf(N.awaitingSecond))!, { secondApproverMissing: true })
    await openCase(N.awaitingSecond, 'proposal', { as: OWNER_ID, world })
    await pageHas('Bạn đã duyệt. Doanh nghiệp chưa có người phê duyệt thứ hai: cần chỉ định thêm một người thì đề xuất mới hoàn tất.')
    expect(page()).not.toContain('Cần người phê duyệt thứ hai.')
    expect(approveButton()).toBeNull()
  })

  it('UI AC-21 the rail shows the action sentence, the amount, the rule text, the approvals and the state on every tab', async () => {
    await openCase(N.awaitingSecond, 'summary')
    await pageHas('Bạn đã duyệt. Cần người phê duyệt thứ hai.')
    expect(page()).toContain(OWNER_NAME)
    expect(page()).toContain(money(100_000 + N.awaitingSecond))
    expect(page()).toContain('Cần một người duyệt (thử).')
  })
})

describe('UI AC-21 decision: approving and rejecting', () => {
  it('UI AC-21 approving asks for confirmation in a dialog, and nothing is sent before it', async () => {
    const app = await openCase(N.loss, 'proposal')
    const dialog = await openDialog(app, 'Duyệt')
    expect(dialog).toBeInTheDocument()
    expect(postsTo(app, '/approvals')).toHaveLength(0)
    await app.user.click(cancelIn(dialog)!)
    await waitFor(() => expect(screen.queryByRole('dialog')).toBeNull())
    expect(postsTo(app, '/approvals')).toHaveLength(0)
  })

  it.each(['Duyệt', 'Trả lại'] as const)('UI AC-21 after "Hủy" in the dialog opened by "%s", focus is on the button that opened it', async (opener) => {
    const app = await openCase(N.loss, 'proposal')
    const button = await screen.findByRole('button', { name: opener })
    const dialog = await openDialog(app, opener)
    await app.user.click(cancelIn(dialog)!)
    await waitFor(() => expect(screen.queryByRole('dialog')).toBeNull())
    await waitFor(() => expect(document.activeElement).toBe(screen.getByRole('button', { name: opener })))
    expect(document.activeElement).toBe(button)
  })

  it('UI AC-21 the return form asks for no personal data of customers, as the description of its field', async () => {
    const app = await openCase(N.loss, 'proposal')
    const dialog = await openDialog(app, 'Trả lại')
    expect(within(dialog).getByRole('textbox')).toHaveAccessibleDescription(/Không nhập tên, số điện thoại hoặc địa chỉ của khách/)
  })

  it('UI AC-21 confirming sends APPROVE; one approval is enough here, so the rail shows the new state and offers the export', async () => {
    const app = await openCase(N.loss, 'proposal')
    await app.user.click(confirmIn(await openDialog(app, 'Duyệt')))
    await waitFor(() => expect(postsTo(app, '/approvals')).toHaveLength(1))
    expect(postsTo(app, '/approvals')[0]!.body).toMatchObject({ decision: 'APPROVE' })
    expect(await screen.findByRole('button', { name: 'Xuất hồ sơ' })).toBeInTheDocument()
    expect(approveButton()).toBeNull()
    expect(page()).toContain('Đã duyệt')
    expect(page()).toContain(OWNER_NAME)
  })

  it('UI AC-21 after a decision, focus is on the status line', async () => {
    const app = await openCase(N.loss, 'proposal')
    await app.user.click(confirmIn(await openDialog(app, 'Duyệt')))
    await screen.findByRole('button', { name: 'Xuất hồ sơ' })
    await waitFor(() => {
      const active = document.activeElement
      expect(active, 'something has focus').not.toBe(document.body)
      expect(active?.getAttribute('role') === 'status' || active?.closest('[role="status"]') !== null).toBe(true)
    })
  })

  it('UI AC-21 with two approvals needed, the first leaves the proposal waiting for another person', async () => {
    const app = await openCase(N.twoStepLoss, 'proposal', { as: ACCOUNTANT_ID })
    await app.user.click(confirmIn(await openDialog(app, 'Duyệt')))
    await pageHas('Bạn đã duyệt. Cần người phê duyệt thứ hai.')
    expect(approveButton()).toBeNull()
    expect(rejectButton()).toBeNull()
  })

  it('UI AC-21 rejecting needs a note: the confirm button stays disabled while the note is empty', async () => {
    const app = await openCase(N.loss, 'proposal')
    const dialog = await openDialog(app, 'Trả lại')
    const note = within(dialog).getByRole('textbox')
    expect(confirmIn(dialog)).toBeDisabled()
    await app.user.type(note, '   ')
    expect(confirmIn(dialog), 'blanks are no note').toBeDisabled()
    await app.user.type(note, 'Lý do thử nghiệm')
    expect(confirmIn(dialog)).toBeEnabled()
    await app.user.clear(note)
    expect(confirmIn(dialog)).toBeDisabled()
    expect(postsTo(app, '/approvals')).toHaveLength(0)
  })

  it('UI AC-21 a rejection sends REJECT with the note, and the rail shows the state and the note', async () => {
    const app = await openCase(N.loss, 'proposal')
    const dialog = await openDialog(app, 'Trả lại')
    await app.user.type(within(dialog).getByRole('textbox'), 'Lý do thử nghiệm')
    await app.user.click(confirmIn(dialog))
    await waitFor(() => expect(postsTo(app, '/approvals')).toHaveLength(1))
    expect(postsTo(app, '/approvals')[0]!.body).toMatchObject({ decision: 'REJECT', note: 'Lý do thử nghiệm' })
    await pageHas('Lý do thử nghiệm')
    expect(approveButton()).toBeNull()
    expect(rejectButton()).toBeNull()
  })

  it('UI AC-21 a rejected proposal shows the note of the rejection', async () => {
    await openCase(N.rejected, 'proposal')
    await pageHas('Lý do từ chối thử nghiệm')
  })

  it.each(REFUSALS)('UI AC-21 %s (%i) shows a text of its own under the buttons, not the server\'s words', async (codeName, status) => {
    const world = buildCaseWorld()
    const app = await openCase(N.loss, 'proposal', { world, intercept: (c) => (c.method === 'POST' && c.path.endsWith('/approvals') ? failure(status, codeName) : undefined) })
    await app.user.click(confirmIn(await openDialog(app, 'Duyệt')))
    const alert = await screen.findByRole('alert', {}, { timeout: 4000 })
    expect(textOf(alert)).not.toBe('')
    expect(textOf(alert)).not.toContain('server words')
    expect(page()).not.toContain('server words')
  })

  it('UI AC-21 the seven refusals read seven different ways', async () => {
    const texts: string[] = []
    for (const [codeName, status] of REFUSALS) {
      const app = await openCase(N.loss, 'proposal', { intercept: (c) => (c.method === 'POST' && c.path.endsWith('/approvals') ? failure(status, codeName) : undefined) })
      await app.user.click(confirmIn(await openDialog(app, 'Duyệt')))
      texts.push(textOf(await screen.findByRole('alert', {}, { timeout: 4000 })))
      cleanup()
    }
    expect(new Set(texts).size, texts.join(' | ')).toBe(REFUSALS.length)
  })

  it('UI AC-21 a second approval by the person who gave the first is not even offered, so the API is never asked for it', async () => {
    const app = await openCase(N.awaitingSecond, 'proposal', { as: OWNER_ID })
    await pageHas('Bạn đã duyệt. Cần người phê duyệt thứ hai.')
    expect(postsTo(app, '/approvals')).toHaveLength(0)
    expect(app.calls.filter((c) => c.status === 409)).toHaveLength(0)
  })
})

describe('UI AC-21 decision: export', () => {
  it('UI AC-21 an APPROVED proposal offers "Xuất hồ sơ"', async () => {
    await openCase(N.approved, 'proposal')
    expect(await screen.findByRole('button', { name: 'Xuất hồ sơ' })).toBeEnabled()
    expect(page()).toContain('Đã duyệt')
  })

  it('UI AC-21 exporting shows the notice in the screen\'s language, the export time and a .json download', async () => {
    const app = await openCase(N.approved, 'proposal')
    await app.user.click(await screen.findByRole('button', { name: 'Xuất hồ sơ' }))
    await waitFor(() => expect(postsTo(app, '/export')).toHaveLength(1))
    await pageHas('Không có gì được gửi đi (thử).')
    expect(page()).not.toContain('Nothing was sent (test).')
    expect(page()).toContain('10/12/2026')
    const download = document.querySelector('a[download*=".json"]') ?? screen.queryAllByRole('button', { name: /\.json|Tải/ })[0] ?? screen.queryAllByRole('link', { name: /\.json|Tải/ })[0]
    expect(download, 'the pack offered as a .json download').toBeTruthy()
    expect(screen.queryByRole('button', { name: 'Xuất hồ sơ' }), 'the export is done').toBeNull()
  })

  it('UI AC-21 in English the notice is the English one', async () => {
    const app = await openCase(N.approved, 'proposal', { language: 'en' })
    await app.user.click(await screen.findByRole('button', { name: /export/i }))
    await pageHas('Nothing was sent (test).')
    expect(page()).not.toContain('Không có gì được gửi đi (thử).')
  })

  it('UI AC-21 an EXPORTED proposal shows the notice and the time again', async () => {
    await openCase(N.exported, 'proposal')
    await pageHas('Không có gì được gửi đi (thử).')
    expect(page()).toContain('10/12/2026')
    expect(screen.queryByRole('button', { name: 'Xuất hồ sơ' })).toBeNull()
  })

  it('UI AC-21 an export the API refuses shows a text of its own', async () => {
    const world = buildCaseWorld()
    world.refuse.export = { status: 409, code: 'INVALID_STATE' }
    const app = await openCase(N.approved, 'proposal', { world })
    await app.user.click(await screen.findByRole('button', { name: 'Xuất hồ sơ' }))
    const alert = await screen.findByRole('alert', {}, { timeout: 4000 })
    expect(textOf(alert)).not.toContain('server words')
    expect(textOf(alert)).not.toBe('')
  })

  it('UI AC-21 in sample data the buttons are disabled and the sample line is given', async () => {
    await openCase(N.loss, 'proposal', { world: buildCaseWorld(SAMPLE_META) })
    await pageHas('Dữ liệu mẫu: thao tác duyệt không được lưu.')
    expect(screen.getByRole('button', { name: 'Duyệt' })).toBeDisabled()
    expect(screen.getByRole('button', { name: 'Trả lại' })).toBeDisabled()
    cleanup()
    await openCase(N.approved, 'proposal', { world: buildCaseWorld(SAMPLE_META) })
    expect(await screen.findByRole('button', { name: 'Xuất hồ sơ' })).toBeDisabled()
  })

  it('UI AC-21 the same buttons are enabled when the writes are stored', async () => {
    await openCase(N.loss, 'proposal', { world: buildCaseWorld({ ...ENGINE_META }) })
    expect(await screen.findByRole('button', { name: 'Duyệt' })).toBeEnabled()
    expect(page()).not.toContain('thao tác duyệt không được lưu')
  })
})

// ---- AC-22 determination ---------------------------------------------------------------------------

function answerControls(): HTMLElement[] {
  const radios = screen.queryAllByRole('radio') as HTMLElement[]
  if (radios.length > 0) return radios
  return screen.queryAllByRole('option').filter((o) => (o as HTMLOptionElement).value) as HTMLElement[]
}
const answerValues = () => answerControls().map((c) => (c as HTMLInputElement).value).sort()
const submitButton = () => screen.queryAllByRole('button').find((b) => /^Ghi nhận/.test(textOf(b)))

describe('UI AC-22 determination', () => {
  it('UI AC-22 a finding awaiting a determination shows the form in the rail, and no Duyệt', async () => {
    await openCase(N.awaitingAgree)
    await waitFor(() => expect(answerControls().length).toBeGreaterThan(0))
    expect(approveButton()).toBeNull()
    expect(submitButton()).toBeDefined()
  })

  it('UI AC-22 a proposal in NEEDS_DETERMINATION shows the form and no Duyệt', async () => {
    await openCase(N.needsDetermination, 'proposal')
    await waitFor(() => expect(answerControls().length).toBeGreaterThan(0))
    expect(approveButton()).toBeNull()
  })

  it('UI AC-22 an ordinary finding offers exactly ACCEPT_RULES and DEFER, whether the investigation agrees or disagrees, and never ACCEPT_AGENT', async () => {
    await openCase(N.awaitingAgree)
    await waitFor(() => expect(answerControls().length).toBeGreaterThan(0))
    expect(answerValues()).toEqual(['ACCEPT_RULES', 'DEFER'])
    cleanup()
    await openCase(N.awaitingDisagree)
    await waitFor(() => expect(answerControls().length).toBeGreaterThan(0))
    expect(answerValues()).toEqual(['ACCEPT_RULES', 'DEFER'])
  })

  it('UI AC-22 a conflicting pair offers the two links and DEFER, never ACCEPT_RULES', async () => {
    await openCase(N.pairA)
    await waitFor(() => expect(answerControls().length).toBeGreaterThan(0))
    expect(answerValues()).toEqual(['ACCEPT_GATEWAY_LINK', 'ACCEPT_OMS_LINK', 'DEFER'])
  })

  it('UI AC-22 the note is required before the answer can be recorded', async () => {
    const app = await openCase(N.pairA)
    await waitFor(() => expect(answerControls().length).toBeGreaterThan(0))
    await app.user.click(answerControls().find((c) => (c as HTMLInputElement).value === 'ACCEPT_GATEWAY_LINK')!)
    expect(submitButton()).toBeDisabled()
    await app.user.type(screen.getByRole('textbox'), 'Ghi chú thử nghiệm')
    expect(submitButton()).toBeEnabled()
  })

  it('UI AC-22 the owner records an answer: the body holds the answer and the note, and the rail then shows the proposal it created', async () => {
    const app = await openCase(N.pairA)
    await waitFor(() => expect(answerControls().length).toBeGreaterThan(0))
    const option = answerControls().find((c) => (c as HTMLInputElement).value === 'ACCEPT_GATEWAY_LINK')!
    if (option.tagName === 'OPTION') await app.user.selectOptions(option.closest('select')!, 'ACCEPT_GATEWAY_LINK')
    else await app.user.click(option)
    await app.user.type(screen.getByRole('textbox'), 'Ghi chú thử nghiệm')
    await app.user.click(submitButton()!)
    await waitFor(() => expect(postsTo(app, '/determinations')).toHaveLength(1))
    expect(postsTo(app, '/determinations')[0]!.body).toEqual({ answer: 'ACCEPT_GATEWAY_LINK', note: 'Ghi chú thử nghiệm' })
    expect(await screen.findByRole('button', { name: 'Duyệt' }, { timeout: 4000 })).toBeInTheDocument()
    expect(answerControls()).toHaveLength(0)
    expect(app.pathname()).toBe(`${BASE}/orders/${code(N.pairA)}`)
  })

  it('UI AC-22 the accountant may record; the second approver sees the explanatory line and no way to submit', async () => {
    await openCase(N.pairA, undefined, { as: ACCOUNTANT_ID })
    await waitFor(() => expect(answerControls().length).toBeGreaterThan(0))
    expect(submitButton()).toBeDefined()
    cleanup()
    await openCase(N.pairA, undefined, { as: SECOND_ID })
    await pageHas('Chỉ chủ doanh nghiệp hoặc kế toán được ghi nhận quyết định này.')
    expect(submitButton()).toBeUndefined()
    expect(approveButton()).toBeNull()
  })

  it('UI AC-22 a 422 from the API shows its text and leaves the form', async () => {
    const world = buildCaseWorld()
    world.refuse.determinations = { status: 422, code: 'VALIDATION_ERROR' }
    const app = await openCase(N.awaitingAgree, undefined, { world })
    await waitFor(() => expect(answerControls().length).toBeGreaterThan(0))
    const first = answerControls()[0]!
    if (first.tagName === 'OPTION') await app.user.selectOptions(first.closest('select')!, (first as HTMLOptionElement).value)
    else await app.user.click(first)
    await app.user.type(screen.getByRole('textbox'), 'Ghi chú thử nghiệm')
    await app.user.click(submitButton()!)
    const alert = await screen.findByRole('alert', {}, { timeout: 4000 })
    expect(textOf(alert)).not.toBe('')
    expect(textOf(alert)).not.toContain('server words')
    expect(answerControls().length).toBeGreaterThan(0)
  })

  it('UI AC-22 a determination required (409) on an approval shows its own text', async () => {
    const app = await openCase(N.loss, 'proposal', { intercept: (c) => (c.method === 'POST' && c.path.endsWith('/approvals') ? failure(409, 'DETERMINATION_REQUIRED') : undefined) })
    await app.user.click(confirmIn(await openDialog(app, 'Duyệt')))
    const alert = await screen.findByRole('alert', {}, { timeout: 4000 })
    expect(textOf(alert)).not.toContain('server words')
  })
})

// ---- AC-23 pair view -------------------------------------------------------------------------------

describe('UI AC-23 pair view', () => {
  it('UI AC-23 both orders show side by side: code as a link, channel, provider, entitlement, received, difference', async () => {
    await openCase(N.pairA)
    await pageHas(money(1_889_230))
    const p = panel()
    for (const n of [N.pairA, N.pairB]) {
      const links = within(p).getAllByRole('link', { name: new RegExp(code(n)) })
      expect(links.some((a) => a.getAttribute('href') === `${BASE}/orders/${code(n)}`), `${code(n)} links to its case`).toBe(true)
    }
    const text = textOf(p)
    for (const value of ['CH_ODD', 'CH_EVEN', 'PV_PAIR', money(1_918_000), money(1_889_230)]) expect(text).toContain(value)
    expect(text.toLowerCase()).toContain('chứng từ mâu thuẫn')
    expect(text).toContain('Chênh lệch')
  })

  it('UI AC-23 what holds whichever link is right shows only when the API gives it', async () => {
    const world = buildCaseWorld()
    const order = world.orders[MERCHANT_A]!.find((o) => o.orderId === code(N.pairA))!
    order.unpaidEitherWayVnd = 1_918_000
    await openCase(N.pairA, undefined, { world })
    await pageHas(`Dù liên kết nào đúng, một trong hai đơn đã giao vẫn chưa thu được ${money(1_918_000)}.`)
    cleanup()
    await openCase(N.pairA)
    await pageHas(money(1_889_230))
    expect(textOf(panel())).not.toContain('Dù liên kết nào đúng')
  })

  it('UI AC-23 the difference of a pair that rests on conflicting evidence carries the chip of that label', async () => {
    await openCase(N.pairA)
    await pageHas(money(1_889_230))
    const p = panel()
    const cell = climb(within(p).getAllByText(/Chênh lệch/)[0] as HTMLElement, (el) => /₫/.test(textOf(el)))
    expect(textOf(cell).toLowerCase()).toContain('chứng từ mâu thuẫn')
  })

  it('UI AC-23 the entitlement of a pair is shown once per order on the summary, with no statement that repeats it', async () => {
    await openCase(N.pairA)
    await pageHas(money(1_889_230))
    const text = textOf(panel())
    // the pair table holds it twice at most (entitlement and, equal to it, the difference); the statement adds none
    expect(text.split(money(1_918_000)).length - 1).toBeLessThanOrEqual(2)
    expect(text.split('Phải thu theo hợp đồng').length - 1, 'one entitlement row for the pair').toBeLessThanOrEqual(1)
    expect(text).not.toContain('Đối chiếu số tiền')
  })

  it('UI AC-23 the second order is read from the API', async () => {
    const app = await openCase(N.pairA)
    await pageHas(money(1_889_230))
    expect(app.callsTo('GET', `/api/merchants/${MERCHANT_A}/orders/${code(N.pairB)}`).length).toBeGreaterThan(0)
  })

  it('UI AC-23 opening either order shows the same pair and the same finding', async () => {
    await openCase(N.pairB)
    await pageHas(money(1_918_000))
    const p = textOf(panel())
    expect(p).toContain(code(N.pairA))
    expect(p).toContain(money(1_889_230))
    expect(p.toLowerCase()).toContain('chứng từ mâu thuẫn')
    expect(screen.queryAllByRole('radio').length + screen.queryAllByRole('option').length, 'the form is on this order too').toBeGreaterThan(0)
  })

  it('UI AC-23 an order with no related order shows no pair', async () => {
    await openCase(N.loss)
    await pageHas(money(418_460))
    expect(textOf(panel()).toLowerCase()).not.toContain('chứng từ mâu thuẫn')
    expect(textOf(panel())).not.toContain(code(N.pairA))
  })
})

// ---- AC-24 history ---------------------------------------------------------------------------------

describe('UI AC-24 history', () => {
  it('UI AC-24 the events of the proposal, the investigation and the finding are read by their own ids', async () => {
    const app = await openCase(N.loss, 'history')
    await pageHas('Actor Three')
    const subjects = app.callsTo('GET', `/api/merchants/${MERCHANT_A}/audit-events`).map((c) => c.params.get('subjectId'))
    expect(subjects).toEqual(expect.arrayContaining(['T-PRP-0801', 'T-INV-0801', 'T-FND-0801']))
  })

  it('UI AC-24 the events are merged by sequence, whatever subject they belong to, and others are left out', async () => {
    const world = buildCaseWorld()
    // The system is named by the product, so every actor is made a person here to keep its own name.
    for (const event of world.audit) event.actorKind = 'USER'
    await openCase(N.loss, 'history', { world })
    await pageHas('Actor Six')
    const text = textOf(panel())
    // The comparison with the rules is the rules' own step, whoever the trail names.
    const at = ['Actor One', 'Bộ quy tắc REVIA', 'Actor Three', 'Actor Four', 'Actor Five', 'Actor Six'].map((n) => text.indexOf(n))
    expect(at.every((i) => i >= 0)).toBe(true)
    expect([...at].sort((a, b) => a - b)).toEqual(at)
    expect(text).not.toContain('Actor Elsewhere')
  })

  it('UI AC-24 each event shows its time, the actor\'s role, and the event name in the screen\'s language', async () => {
    await openCase(N.loss, 'history')
    await pageHas('Actor Five')
    const p = panel()
    const row = textOf(within(p).getByText('Actor Five').closest('tr, li') ?? p)
    expect(row).toContain('09/12/2026')
    expect(row).toContain('Kế toán')
    expect(textOf(p)).not.toMatch(/PROPOSAL_CREATED|APPROVAL_GRANTED|INVESTIGATION_COMPLETED|DETERMINATION_RECORDED|AGREEMENT_COMPUTED/)
  })

  it('UI AC-24 in English no raw event code shows either, and the name differs from the Vietnamese', async () => {
    await openCase(N.loss, 'history')
    await pageHas('Actor Five')
    const vi = textOf(within(panel()).getByText('Actor Five').closest('tr, li')!)
    cleanup()
    await openCase(N.loss, 'history', { language: 'en' })
    await pageHas('Actor Five')
    const en = textOf(within(panel()).getByText('Actor Five').closest('tr, li')!)
    expect(textOf(panel())).not.toMatch(/PROPOSAL_CREATED|APPROVAL_GRANTED|INVESTIGATION_COMPLETED/)
    expect(en).not.toBe(vi)
  })
})

// ---- AC-25 waiting order ---------------------------------------------------------------------------

describe('UI AC-25 waiting order', () => {
  it('UI AC-25 the rail says there is nothing to do, with the last day of grace and the date to look again', async () => {
    await openCase(N.watching)
    await pageHas('Không có việc cần làm.')
    expect(page()).toContain('11/12/2026')
    expect(page()).toContain('12/12/2026')
  })

  it('UI AC-25 the waiting state has one name on the case screen: the "Chưa đến hạn" chip is not repeated', async () => {
    await openCase(N.watching)
    await pageHas('Không có việc cần làm.')
    // the sidebar link, the kind chip and the kind fact may name the kind; the state must not be a second name for it
    expect(page(), 'no second name for the waiting state').not.toContain('Chưa đến hạn thanh toán')
    const chips = within(main()).queryAllByText(/^Chưa đến hạn$/)
    const stateChips = chips.filter((el) => el.className.includes('rounded-full'))
    expect(stateChips.length, 'one chip for the waiting order in the header').toBeLessThanOrEqual(1)
  })

  it('UI AC-22 the awaiting state reads "Chờ quyết định", never "Chờ kết luận"', async () => {
    await openCase(N.awaitingAgree)
    await pageHas('Chờ quyết định')
    expect(page()).not.toContain('Chờ kết luận')
  })

  it('UI AC-25 no button of any kind shows for the order, on any tab', async () => {
    const app = await openCase(N.watching)
    await pageHas('Không có việc cần làm.')
    expect(buttonsOutsideChrome().map((b) => textOf(b))).toEqual([])
    for (const tab of ['Bằng chứng', 'Phân tích AI', 'Đề xuất', 'Nhật ký']) {
      await goToTab(app, tab)
      await tabPanel()
      expect(buttonsOutsideChrome().map((b) => textOf(b)), tab).toEqual([])
    }
  })

  it('UI AC-25 with no date to look again the reason is given instead, and no date is made up', async () => {
    await openCase(N.watchingNoDate)
    await pageHas('Không có việc cần làm.')
    expect(page()).toContain('11/12/2026')
    expect(page()).not.toContain('12/12/2026')
    expect(buttonsOutsideChrome()).toHaveLength(0)
    const watching = textOf(main())
    expect(watching).not.toContain('AWAITING_DELIVERY')
  })

  it('UI AC-25 a waiting order has no Duyệt, no Trả lại and no form', async () => {
    await openCase(N.watching, 'proposal')
    await tabPanel()
    expect(approveButton()).toBeNull()
    expect(rejectButton()).toBeNull()
    expect(answerControls()).toHaveLength(0)
  })
})

// ---- no template marks anywhere --------------------------------------------------------------------

describe('UI AC-19 and AC-20 no unresolved mark', () => {
  it.each(['summary', 'evidence', 'investigation', 'proposal', 'history'])('UI AC-19 no {{ in the page on the %s tab, in both languages', async (tab) => {
    const app = await openCase(N.loss, tab)
    await tabPanel()
    await new Promise((r) => setTimeout(r, 200))
    expect(page()).not.toContain('{{')
    await switchTo(app, 'en')
    await new Promise((r) => setTimeout(r, 200))
    expect(page()).not.toContain('{{')
    expect(dict.vi.common.appName).toBe('REVIA')
  })
})
