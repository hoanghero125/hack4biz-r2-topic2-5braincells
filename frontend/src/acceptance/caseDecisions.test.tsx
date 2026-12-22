// What the case page says and does once a person has decided: the recorded answer, the next step in words, the dialogs,
// where the focus goes, the counts in the menu, and the trail. Every id, name and figure here is made up for these tests.
import { cleanup, screen, waitFor, within } from '@testing-library/react'
import { afterEach, beforeAll, beforeEach, describe, expect, it, vi } from 'vitest'
import { MERCHANT_A, findingIdOf, investigationIdOf, makeAudit, openApp, proposalIdOf, type App, type World } from './test/contractApi'
import { ACCOUNTANT_ID, ACCOUNTANT_NAME, N, OWNER_ID, OWNER_NAME, buildCaseWorld, casePath, code } from './test/caseWorld'
import { installDialogPolyfill, main, norm, textOf } from './test/ui'

vi.setConfig({ testTimeout: 30_000 })
beforeAll(installDialogPolyfill)
afterEach(cleanup)

type Tab = Parameters<typeof casePath>[1]
async function openCase(n: number, tab?: Tab, world: World = buildCaseWorld(), as = OWNER_ID, language: 'vi' | 'en' = 'vi'): Promise<App> {
  const app = await openApp({ path: casePath(n, tab), signedInAs: as, world, language })
  await screen.findByRole('heading', { level: 1, name: new RegExp(code(n)) }, { timeout: 5000 })
  return app
}
const panel = () => screen.getByRole('tabpanel')
const rail = () => screen.getByRole('complementary', { name: 'Đề xuất' })
const orderIn = (world: World, n: number) => world.orders[MERCHANT_A]!.find((o) => o.orderId === code(n))!
const proposalIn = (world: World, n: number) => world.proposals[MERCHANT_A]!.find((p) => p.proposalId === proposalIdOf(n))!
const QUESTION = { vi: 'Khoản thanh toán thuộc đơn nào?', en: 'Which order does the payment belong to?' }

async function answerWith(app: App, label: string, note: string) {
  await app.user.click(await screen.findByRole('radio', { name: label }))
  await app.user.type(within(rail()).getByRole('textbox'), note)
  await app.user.click(screen.getByRole('button', { name: 'Ghi nhận quyết định' }))
}
async function approve(app: App) {
  await app.user.click(await screen.findByRole('button', { name: 'Duyệt' }))
  await app.user.click(within(await screen.findByRole('dialog')).getByRole('button', { name: 'Xác nhận duyệt' }))
}

describe('an order still within its payment term', () => {
  it('ends its statement on the amount not yet due, as the API gives it; a matched order ends on no difference', async () => {
    await openCase(N.watching)
    const rows = await waitFor(() => within(panel()).getAllByRole('row').map((r) => textOf(r)))
    expect(rows).toContain('Chưa đến hạn 120.990 ₫')
    expect(rows.some((r) => r.startsWith('Chênh lệch'))).toBe(false)
    cleanup()
    await openCase(N.matched)
    expect(within(panel()).getAllByRole('row').map((r) => textOf(r))).toContain('Chênh lệch 0 ₫')
  })
})

describe('the answer a person records on a pair', () => {
  function pairWorld(): World {
    const world = buildCaseWorld()
    ;(world.investigations[investigationIdOf(N.pairA)]!.result as Record<string, unknown>).question = QUESTION
    return world
  }

  it('each way to link the payment names the order that source links', async () => {
    await openCase(N.pairA)
    expect(await screen.findByRole('radio', { name: `Theo cổng thanh toán: ${code(N.pairB)}` })).toBeInTheDocument()
    expect(screen.getByRole('radio', { name: `Theo hệ thống bán hàng: ${code(N.pairA)}` })).toBeInTheDocument()
  })

  it('shows in the rail, in the pair and in the history with who, when and why, and the open question goes', async () => {
    const world = pairWorld()
    const app = await openCase(N.pairA, undefined, world)
    await waitFor(() => expect(textOf(panel())).toContain('Cần xác định liên kết đúng.'))
    await answerWith(app, `Theo cổng thanh toán: ${code(N.pairB)}`, 'Sao kê ghi mã đơn này')
    await screen.findByRole('button', { name: 'Duyệt' })

    const card = textOf(rail())
    for (const words of ['Quyết định đã ghi nhận', `Theo cổng thanh toán: ${code(N.pairB)}`, OWNER_NAME, 'Chủ doanh nghiệp', '10/12/2026 10:30', 'Ghi chú: Sao kê ghi mã đơn này']) expect(card).toContain(words)
    expect(card).not.toContain(QUESTION.vi)
    expect(textOf(panel())).not.toContain('Cần xác định liên kết đúng.')
    expect(textOf(panel())).toContain(`Quyết định: Theo cổng thanh toán: ${code(N.pairB)} (${OWNER_NAME}, 10/12/2026 10:30).`)
    // the form is gone, so the focus is on the decision, not lost on the page
    expect(textOf(document.activeElement)).toContain('Quyết định đã ghi nhận')

    await app.user.click(screen.getByRole('tab', { name: 'Phân tích AI' }))
    await waitFor(() => expect(textOf(panel())).toContain('Hai liên kết đều có thể đúng.'))
    expect(textOf(panel())).not.toContain(QUESTION.vi)
  })

  it('an answer from another day is there when the page opens', async () => {
    const world = pairWorld()
    orderIn(world, N.pairB).determination = { answer: 'ACCEPT_OMS_LINK', note: 'Khách xác nhận', displayName: ACCOUNTANT_NAME, role: 'MERCHANT_ACCOUNTANT', recordedAt: '2026-12-08T09:00:00+07:00' }
    const f = orderIn(world, N.pairB).findings as { state: string }[]
    orderIn(world, N.pairB).findings = f.map((x) => ({ ...x, state: 'PROPOSED' }))
    await openCase(N.pairB, undefined, world)
    await waitFor(() => expect(textOf(rail())).toContain(`Theo hệ thống bán hàng: ${code(N.pairA)}`))
    expect(textOf(rail())).toContain('Ghi chú: Khách xác nhận')
  })

  it('a deferral says who put it off, and the decision can still be taken', async () => {
    const app = await openCase(N.pairA, undefined, pairWorld())
    await answerWith(app, 'Tạm hoãn để rà soát sau', 'Chờ ngân hàng')
    await waitFor(() => expect(textOf(rail())).toContain('Ghi chú: Chờ ngân hàng'))
    expect(textOf(rail())).toContain('Quyết định đang tạm hoãn.')
    expect(textOf(main())).toContain('Cần xác định liên kết đúng.')
    expect(screen.queryByRole('radio', { name: 'Tạm hoãn để rà soát sau' })).toBeNull()
    await answerWith(app, `Theo hệ thống bán hàng: ${code(N.pairA)}`, 'Ngân hàng đã trả lời')
    expect(await screen.findByRole('button', { name: 'Duyệt' })).toBeInTheDocument()
    expect(textOf(rail())).toContain('Ghi chú: Ngân hàng đã trả lời')
    expect(app.calls.filter((c) => c.method === 'POST' && c.path.endsWith('/determinations'))).toHaveLength(2)
  })
})

describe('the counts in the menu', () => {
  it('are read again after an approval, after a step of the case and after a recorded answer', async () => {
    const reads = (app: App) => app.calls.filter((c) => c.method === 'GET' && c.path.endsWith('/proposals') && c.params.get('awaitingMe') === 'true').length
    const app = await openCase(N.loss)
    await screen.findByRole('button', { name: 'Duyệt' })
    const before = reads(app)
    await approve(app)
    await waitFor(() => expect(reads(app)).toBe(before + 1))
    cleanup()

    const second = await openCase(N.pairA)
    await screen.findByRole('radio', { name: /^Theo cổng/ })
    const start = reads(second)
    await answerWith(second, `Theo cổng thanh toán: ${code(N.pairB)}`, 'x')
    await waitFor(() => expect(reads(second)).toBe(start + 1))
  })
})

describe('the approval and the return', () => {
  it.each([
    ['Duyệt', 'Duyệt đề xuất này?'],
    ['Trả lại', 'Trả lại đề xuất để soạn lại?'],
  ])('the dialog opened by "%s" names the order, the action, the recipient and the amount', async (opener, title) => {
    const app = await openCase(N.loss)
    await app.user.click(await screen.findByRole('button', { name: opener }))
    const dialog = await screen.findByRole('dialog', { name: title })
    const facts = within(dialog)
      .getAllByRole('term')
      .map((dt) => `${textOf(dt)}: ${textOf(dt.nextElementSibling)}`)
    expect(facts).toEqual([`Đơn hàng: ${code(N.loss)}`, 'Đề xuất: Khiếu nại hãng vận chuyển', 'Bên nhận: PV_THREE', 'Số tiền: 407.070 ₫'])
  })
})

describe('where the focus goes when a dialog leaves', () => {
  // As in a browser: the dialog takes a moment to leave, and until then nothing behind it can take the focus.
  const own = HTMLElement.prototype.focus
  const style = document.createElement('style')
  beforeEach(() => {
    style.textContent = 'dialog { --dialog-exit: 40ms }'
    document.head.append(style)
    HTMLElement.prototype.focus = function (this: HTMLElement, options) {
      const modal = document.querySelector('dialog[open]')
      if (!modal || modal.contains(this)) own.call(this, options)
    }
  })
  afterEach(() => {
    style.remove()
    HTMLElement.prototype.focus = own
  })

  it('an approval leaves it on the state of the card', async () => {
    const app = await openCase(N.loss)
    await approve(app)
    await waitFor(() => expect(screen.queryByRole('dialog')).toBeNull())
    expect(document.activeElement).toHaveAttribute('role', 'status')
    expect(textOf(document.activeElement)).toContain('Đã duyệt')
  })

  it('a step of the case leaves it on where the case now stands, and "Hủy" on the button that opened it', async () => {
    const world = buildCaseWorld()
    Object.assign(proposalIn(world, N.approved), { lifecycle: 'APPROVED' })
    const sent = { ...proposalIn(world, N.approved), state: 'SENT', lifecycle: 'SENT', sentAt: '2026-12-12T10:00:00+07:00', sentBy: ACCOUNTANT_NAME }
    const app = await openApp({
      path: casePath(N.approved, 'proposal'),
      signedInAs: ACCOUNTANT_ID,
      world,
      intercept: (c) => (c.method === 'POST' && c.path.endsWith('/sent') ? new Response(JSON.stringify(sent), { headers: { 'Content-Type': 'application/json' } }) : undefined),
    })
    const button = await screen.findByRole('button', { name: 'Xác nhận đã gửi' })
    await app.user.click(button)
    await app.user.click(within(await screen.findByRole('dialog')).getByRole('button', { name: 'Hủy' }))
    await waitFor(() => expect(screen.queryByRole('dialog')).toBeNull())
    expect(document.activeElement).toBe(button)
    await app.user.click(button)
    await app.user.click(within(await screen.findByRole('dialog')).getByRole('button', { name: 'Xác nhận đã gửi' }))
    await waitFor(() => expect(screen.queryByRole('dialog')).toBeNull())
    expect(textOf(document.activeElement)).toContain(`Đã gửi: ${ACCOUNTANT_NAME}`)
  })
})

describe('the steps after approval', () => {
  const stage = (n: number, changes: Record<string, unknown>): World => {
    const world = buildCaseWorld()
    Object.assign(proposalIn(world, n), { closureKind: 'CLAIM', daysOpen: 3, legs: [], replies: [] }, changes)
    return world
  }
  const stepButtons = () => within(screen.getByRole('group', { name: 'Thao tác với hồ sơ' })).getAllByRole('button')

  it('are buttons with their words: the next one filled, the other quieter; the rail names the next one', async () => {
    await openCase(N.approved, 'proposal', stage(N.approved, { lifecycle: 'APPROVED' }))
    expect(stepButtons().map((b) => norm(b.textContent))).toEqual(['Xác nhận đã gửi'])
    expect(within(rail()).getByRole('link', { name: 'Xác nhận đã gửi' })).toHaveAttribute('href', expect.stringContaining('?tab=proposal'))
    cleanup()
    await openCase(N.approved, 'proposal', stage(N.approved, { state: 'SENT', lifecycle: 'SENT' }))
    expect(stepButtons().map((b) => norm(b.textContent))).toEqual(['Ghi nhận phản hồi của đối tác', 'Đóng hồ sơ'])
    expect(stepButtons().map((b) => /\bbg-accent\b/.test(b.className))).toEqual([true, false])
  })

  it('of a reversal are its four parts, then the closing; the rail and the tab name the same one', async () => {
    const legs = (status: string) => ['REFUND', 'FEES', 'BOOKS', 'DISPUTE'].map((leg) => ({ leg, status, displayName: null, recordedAt: null, note: null }))
    const filled = () => within(screen.getByRole('region', { name: 'Tiến trình hồ sơ' })).getAllByRole('button').filter((b) => /\bbg-accent\b/.test(b.className)).map((b) => norm(b.textContent))
    const reversal = { state: 'SENT', lifecycle: 'SENT', closureKind: 'REVERSAL', recipientKind: 'CUSTOMER' }
    await openCase(N.approved, 'proposal', stage(N.approved, { ...reversal, legs: legs('OPEN') }))
    expect(filled()).toEqual(['Đánh dấu đã xong'])
    expect(within(rail()).getByRole('link', { name: 'Bốn phần việc hoàn trả' })).toBeInTheDocument()
    cleanup()
    await openCase(N.approved, 'proposal', stage(N.approved, { ...reversal, legs: legs('DONE') }))
    expect(filled()).toEqual(['Đóng hồ sơ'])
    expect(stepButtons().map((b) => norm(b.textContent))).toEqual(['Đóng hồ sơ', 'Ghi nhận phản hồi của đối tác'])
    expect(within(rail()).getByRole('link', { name: 'Đóng hồ sơ' })).toBeInTheDocument()
  })

  it('a correction of the shop\'s own books is carried out, not sent, and waits for no partner', async () => {
    const internal = { recipientKind: 'INTERNAL', recipientRef: null, closureKind: 'ACTION', approvalsGiven: [] }
    await openCase(N.books, 'proposal', stage(N.books, { ...internal, lifecycle: 'AWAITING_APPROVAL' }))
    expect(textOf(rail())).toContain('Đây là việc nội bộ, không gửi cho bên ngoài.')
    expect(textOf(rail())).not.toContain('bên liên quan')
    expect(within(screen.getByRole('list', { name: 'Các bước của hồ sơ' })).getAllByRole('listitem').map((li) => textOf(li)).join(' ')).toMatch(/Đã thực hiện/)
    cleanup()
    await openCase(N.books, 'proposal', stage(N.books, { ...internal, state: 'APPROVED', lifecycle: 'APPROVED' }))
    expect(stepButtons().map((b) => norm(b.textContent))).toEqual(['Xác nhận đã thực hiện'])
    cleanup()
    await openCase(N.books, 'proposal', stage(N.books, { ...internal, state: 'SENT', lifecycle: 'SENT', sentAt: '2026-12-12T10:00:00+07:00', sentBy: OWNER_NAME }))
    expect(stepButtons().map((b) => norm(b.textContent))).toEqual(['Đóng hồ sơ'])
    expect(textOf(main())).toContain(`Đã thực hiện: ${OWNER_NAME}`)
    expect(textOf(main())).not.toMatch(/Đã gửi|Phản hồi của đối tác/)
    cleanup()
    const world = stage(N.books, { ...internal, state: 'SENT', lifecycle: 'SENT', sentAt: '2026-12-12T10:00:00+07:00', sentBy: OWNER_NAME })
    await openApp({ path: `/merchants/${MERCHANT_A}/proposals?view=open`, signedInAs: OWNER_ID, world })
    const row = (await screen.findAllByRole('row')).find((r) => textOf(r).includes(code(N.books)))
    expect(textOf(row)).toContain('Đã thực hiện')
  })
})

describe('the exported file', () => {
  it.each([
    ['vi', `Hồ sơ đơn ${code(N.exported)}`],
    ['en', `Case file for order ${code(N.exported)}`],
  ] as const)('is named after the order and titled in the reader\'s language (%s)', async (language, title) => {
    await openCase(N.exported, undefined, buildCaseWorld(), OWNER_ID, language)
    const link = await waitFor(() => {
      const found = document.querySelector<HTMLAnchorElement>('a[download]')
      if (!found) throw new Error('no file offered yet')
      return found
    })
    expect(link.download).toBe(`REVIA-${code(N.exported)}.json`)
    const file = JSON.parse(decodeURIComponent(link.href.split(',').slice(1).join(','))) as { title: string; proposalId: string }
    expect(file.title).toBe(title)
    expect(file.proposalId).toBe(proposalIdOf(N.exported))
  })
})

describe('what the AI did, on the summary', () => {
  it('is one line with its counts and the way to the analysis; a case the rules answered alone says nothing', async () => {
    const world = buildCaseWorld()
    const { hypotheses } = world.investigations[investigationIdOf(N.loss)]!.result as { hypotheses: { status: string }[] }
    const rejected = hypotheses.filter((h) => h.status === 'REJECTED').length
    await openCase(N.loss, undefined, world)
    await waitFor(() => expect(textOf(panel())).toContain(`AI đã xét ${hypotheses.length} giả thuyết, bác bỏ ${rejected}, đạt 1/2 kiểm tra.`))
    expect(within(panel()).getByRole('link', { name: 'Xem phân tích AI' })).toHaveAttribute('href', expect.stringContaining('?tab=investigation'))
    cleanup()
    await openCase(N.rulesOnly)
    expect(textOf(panel())).not.toContain('AI đã xét')
  })
})

describe('the history', () => {
  const investigation = (seq: number, id: string, type: string, payload: Record<string, unknown>) => ({ ...makeAudit(seq, 'INVESTIGATION', id, type, { name: 'agent', role: null }), actorKind: 'AGENT' as const, payload })
  const rows = () =>
    within(panel())
      .getAllByRole('row')
      .slice(1)
      .map((row) => within(row).getAllByRole('cell').slice(1).map((cell) => textOf(cell)).join(' | '))

  it('names the rules for the check and the comparison, and shows every AI run, the rejected one too', async () => {
    const world = buildCaseWorld()
    const shown = investigationIdOf(N.loss)
    const attempt = (position: number, investigationId: string, isShown: boolean) => ({ position, investigationId, modelServed: 'm', disposition: isShown ? 'PASS' : 'REJECT', agreement: 'AGREE', failedChecks: [], shown: isShown })
    world.investigations[shown]!.attempts = [attempt(1, 'T-INV-REFUSED', false), attempt(2, shown, true)]
    world.audit = [
      investigation(1, 'T-INV-REFUSED', 'INVESTIGATION_COMPLETED', { model_served: 'model-one' }),
      investigation(2, shown, 'INVESTIGATION_COMPLETED', { model_served: 'model-two' }),
      investigation(3, 'T-INV-REFUSED', 'CHECK_REPORTED', { position: 1, disposition: 'REJECT' }),
      investigation(4, shown, 'CHECK_REPORTED', { position: 2, disposition: 'PASS' }),
      investigation(5, shown, 'AGREEMENT_COMPUTED', { position: 2, agreement: 'AGREE' }),
    ]
    await openCase(N.loss, 'history', world)
    await waitFor(() => expect(rows()).toHaveLength(5))
    expect(rows()).toEqual([
      'Trợ lý AI điều tra | Hoàn tất phân tích AIMô hình model-one',
      'Trợ lý AI điều tra | Hoàn tất phân tích AIMô hình model-two',
      'Bộ quy tắc REVIA | Ghi nhận kết quả kiểm traLần 1 · Không qua kiểm tra',
      'Bộ quy tắc REVIA | Ghi nhận kết quả kiểm traLần 2 · Qua kiểm tra',
      'Bộ quy tắc REVIA | Đối chiếu kết luận với bộ quy tắcLần 2 · Cùng kết luận',
    ])
  })

  it('the same step several times in a row is one row with its number and its last time', async () => {
    const world = buildCaseWorld()
    const reworded = (seq: number, time: string) => makeAudit(seq, 'PROPOSAL', proposalIdOf(N.loss), 'PROPOSAL_DRAFT_REWORDED', { name: 'System', role: null }, time)
    world.audit = [
      reworded(1, '2026-12-09T09:00:00+07:00'),
      reworded(2, '2026-12-09T10:00:00+07:00'),
      reworded(3, '2026-12-10T11:00:00+07:00'),
      makeAudit(4, 'PROPOSAL', proposalIdOf(N.loss), 'PROPOSAL_EXPORTED', { name: 'System', role: null }),
      reworded(5, '2026-12-11T09:00:00+07:00'),
    ]
    await openCase(N.loss, 'history', world)
    await waitFor(() => expect(rows()).toHaveLength(3))
    expect(rows()).toEqual([
      'Hệ thống REVIA | Cập nhật câu chữ bản nháp3 lần, lần cuối 10/12/2026 11:00',
      'Hệ thống REVIA | Xuất hồ sơ',
      'Hệ thống REVIA | Cập nhật câu chữ bản nháp',
    ])
  })

  it('a recorded decision gives the answer with its order and the note, from the case when the trail has none', async () => {
    const world = buildCaseWorld()
    orderIn(world, N.pairA).determination = { answer: 'ACCEPT_GATEWAY_LINK', note: 'Theo sao kê', displayName: OWNER_NAME, role: 'MERCHANT_OWNER', recordedAt: '2026-12-09T09:00:00+07:00' }
    const recorded = (seq: number, payload: Record<string, unknown>) => ({ ...makeAudit(seq, 'FINDING', findingIdOf(N.pairA), 'DETERMINATION_RECORDED', { name: OWNER_NAME, role: 'MERCHANT_OWNER' }), payload })
    world.audit = [recorded(1, { answer: 'DEFER', note: 'Chờ ngân hàng' }), recorded(2, { answer: 'ACCEPT_GATEWAY_LINK' })]
    await openCase(N.pairA, 'history', world)
    await waitFor(() => expect(rows()).toHaveLength(2))
    expect(rows().map((r) => r.split(' | ')[1])).toEqual([
      'Ghi nhận quyết địnhTạm hoãn để rà soát sau · Chờ ngân hàng',
      `Ghi nhận quyết địnhTheo cổng thanh toán: ${code(N.pairB)} · Theo sao kê`,
    ])
  })
})
