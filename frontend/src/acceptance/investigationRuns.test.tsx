// The AI tab shows its work: what the AI suggests and asks, every run with the checks it failed, why the rules stand in,
// and the refund the rules computed.
import { screen, waitFor, within } from '@testing-library/react'
import { beforeAll, describe, expect, it, vi } from 'vitest'
import { investigationIdOf, openApp, type App, type World } from './test/contractApi'
import { N, OWNER_ID, buildCaseWorld, casePath, code } from './test/caseWorld'
import { installDialogPolyfill, norm, textOf } from './test/ui'

vi.setConfig({ testTimeout: 30_000 })
beforeAll(installDialogPolyfill)

/** The case with fields added to its stored investigation, and to that investigation's answer. */
function worldWith(n: number, fields: Record<string, unknown>, answer: Record<string, unknown> = {}): World {
  const world = buildCaseWorld()
  const inv = world.investigations[investigationIdOf(n)]!
  Object.assign(inv, fields)
  Object.assign(inv.result!, answer)
  return world
}
async function openTab(n: number, world: World, language: 'vi' | 'en' = 'vi', tab = 'investigation'): Promise<App> {
  const app = await openApp({ path: casePath(n, tab), signedInAs: OWNER_ID, world, language })
  await screen.findByRole('heading', { level: 1, name: language === 'en' ? `Case file for order ${code(n)}` : `Hồ sơ đơn ${code(n)}` }, { timeout: 10_000 })
  return app
}
const panel = () => screen.getByRole('tabpanel')
const panelHas = (text: string) => waitFor(() => expect(textOf(panel())).toContain(text), { timeout: 4000 })

const REFUSED = {
  position: 1,
  modelServed: 'test-model-1',
  disposition: 'REJECT',
  agreement: 'AGREE',
  failedChecks: [
    { rule: 'C2', code: 'UNRESOLVED_REFERENCE', count: 7 },
    { rule: 'C3', code: 'DIGIT', count: 1 },
  ],
  shown: false,
}
const PASSED = { position: 2, modelServed: 'test-model-9', disposition: 'PASS', agreement: 'AGREE', failedChecks: [], shown: true }

describe('what the AI suggests and asks', () => {
  const answer = {
    actionSummary: { vi: `Gửi yêu cầu {{T-SHP-${N.loss}.cod_amount_vnd}}.`, en: `Send a claim for {{T-SHP-${N.loss}.cod_amount_vnd}}.` },
    question: { vi: 'Chứng từ giao hàng đã đủ chưa?', en: 'Is the proof of delivery complete?' },
  }

  it('the suggested action and the question have a heading each, with the values filled in', async () => {
    await openTab(N.loss, worldWith(N.loss, {}, answer))
    await panelHas('Gửi yêu cầu 436.000 ₫.')
    const p = within(panel())
    expect(p.getByRole('heading', { name: 'Việc AI đề nghị' })).toBeInTheDocument()
    expect(p.getByRole('heading', { name: 'Cần xác nhận trước khi gửi' })).toBeInTheDocument()
    expect(textOf(panel())).toContain('Chứng từ giao hàng đã đủ chưa?')
  })

  it('the question also stands beside the approve button', async () => {
    await openTab(N.loss, worldWith(N.loss, {}, answer), 'vi', 'proposal')
    const approve = await screen.findByRole('button', { name: 'Duyệt' })
    const rail = approve.closest('section, aside')!
    await waitFor(() => expect(textOf(rail as HTMLElement)).toContain('Cần xác nhận trước khi gửi'))
    expect(textOf(rail as HTMLElement)).toContain('Chứng từ giao hàng đã đủ chưa?')
  })

  it('an answer with no question shows no heading for one', async () => {
    await openTab(N.loss, worldWith(N.loss, {}, { ...answer, question: null }), 'en')
    await panelHas('Send a claim for 436.000 ₫.')
    expect(within(panel()).getByRole('heading', { name: 'What the AI suggests' })).toBeInTheDocument()
    expect(norm(document.body.textContent)).not.toContain('To confirm before sending')
  })
})

describe('every run of the case', () => {
  it('lists each run in order with its model, what it failed in words with a count, and which one is shown', async () => {
    await openTab(N.loss, worldWith(N.loss, { attempts: [REFUSED, PASSED] }))
    await panelHas('Các lần chạy')
    const rows = within(within(panel()).getByRole('region', { name: 'Các lần chạy' })).getAllByRole('row').slice(1)
    expect(rows).toHaveLength(2)
    expect(textOf(rows[0])).toContain('test-model-1')
    expect(textOf(rows[0])).toContain('Không qua kiểm tra')
    expect(textOf(rows[0])).toContain('7 dẫn chiếu không có trong hồ sơ')
    expect(textOf(rows[0])).toContain('1 con số không có dẫn chiếu')
    expect(textOf(rows[0])).toContain('Không hiển thị')
    expect(textOf(rows[1])).toContain('test-model-9')
    expect(textOf(rows[1])).toContain('Qua kiểm tra')
    expect(textOf(rows[1])).toContain('Đang hiển thị')
  })

  it('counts one in the singular in English, and a run with no answer says so', async () => {
    const none = { ...REFUSED, modelServed: null, disposition: 'FAILED', agreement: 'NOT_COMPARED', failedChecks: [{ rule: 'C1', code: 'NO_RESULT', count: 1 }] }
    await openTab(N.loss, worldWith(N.loss, { attempts: [none, { ...REFUSED, position: 2 }, { ...PASSED, position: 3 }] }), 'en')
    await panelHas('Runs')
    const rows = within(within(panel()).getByRole('region', { name: 'Runs' })).getAllByRole('row').slice(1)
    expect(textOf(rows[0])).toContain('No answer')
    expect(textOf(rows[1])).toContain('7 references not in the case records')
    expect(textOf(rows[1])).toContain('1 figure without a reference')
    expect(textOf(rows[1])).not.toContain('1 figures')
  })
})

describe('the rules standing in for the AI', () => {
  const failed = { ...REFUSED, disposition: 'PASS_WITH_WARNINGS', failedChecks: [{ rule: 'C11', code: 'COLLECTION_WORDING', count: 4 }] }

  it('a failed check is named at the top of the tab, and the checks below are those of the rules\' text', async () => {
    const report = [{ rule: 'C1', passed: true, message: null, outcome: 'PASSED' }]
    await openTab(N.rulesOnly, worldWith(N.rulesOnly, { attempts: [failed], standIn: { reason: 'CHECK_FAILED', rules: ['C11'] }, checkReport: report }))
    await panelHas('Câu trả lời của AI không qua kiểm tra từ ngữ nên không được hiển thị. Nội dung dưới đây là kết luận của bộ quy tắc.')
    const text = textOf(panel())
    expect(text.startsWith('Câu trả lời của AI không qua kiểm tra')).toBe(true)
    expect(text).toContain('Kiểm tra nội dung của bộ quy tắc')
    expect(text).not.toContain('Kiểm tra của bộ quy tắc')
    expect(text).toContain('4 chỗ dùng từ ngữ đòi nợ')
  })

  it.each([
    ['DISAGREEMENT', 'The AI answer reached a different conclusion from the rules and is not shown.'],
    ['NO_OPINION', 'The AI gave no conclusion.'],
    ['NO_ANSWER', 'The AI returned no answer.'],
  ])('the reason %s is said in words', async (reason, words) => {
    await openTab(N.rulesOnly, worldWith(N.rulesOnly, { attempts: [failed], standIn: { reason, rules: [] } }), 'en')
    await panelHas(`${words} What follows is the rule engine's conclusion.`)
  })

  it('an answer of the AI carries no such notice', async () => {
    await openTab(N.loss, worldWith(N.loss, { attempts: [PASSED], standIn: null }))
    await panelHas('Các lần chạy')
    expect(textOf(panel())).not.toContain('không được hiển thị')
  })
})

describe('the refund the rules computed', () => {
  it.each([
    ['vi', { amountVnd: 931_000, deductedVnd: 8_193, deductedOn: 'EXTRA_PAYMENT' }, 'Số phải hoàn cho khách theo đề xuất: 931.000 ₫ (gồm 8.193 ₫ phí của giao dịch thừa)'],
    ['en', { amountVnd: 931_000, deductedVnd: 8_193, deductedOn: 'EXTRA_PAYMENT' }, 'Refund to the customer as proposed: 931.000 ₫ (includes the 8.193 ₫ fee of the extra payment)'],
    ['vi', { amountVnd: 150_000, deductedVnd: 1_320, deductedOn: 'CANCELLED_ORDER' }, 'Số phải hoàn cho khách theo đề xuất: 150.000 ₫ (gồm 1.320 ₫ phí và khấu trừ của đơn đã hủy)'],
  ] as const)('is stated under the AI text (%s)', async (language, refund, line) => {
    await openTab(N.loss, worldWith(N.loss, { refund }), language)
    await panelHas(line)
  })

  it('has no bracket when nothing was deducted, and no line when nothing is refunded', async () => {
    await openTab(N.loss, worldWith(N.loss, { refund: { amountVnd: 100_000, deductedVnd: 0, deductedOn: 'EXTRA_PAYMENT' } }))
    await panelHas('Số phải hoàn cho khách theo đề xuất: 100.000 ₫')
    expect(textOf(panel())).not.toContain('(gồm')
  })
})

describe('the two conclusions side by side when a run disagrees', () => {
  const DISAGREED = { ...PASSED, position: 1, agreement: 'DISAGREE' }
  const HELD_BACK = { ...DISAGREED, shown: false }
  const answer = {
    rootCause: 'T_CAUSE_OTHER',
    explanation: { vi: 'Lời của AI.', en: 'Words of the AI.' },
    actionSummary: { vi: 'AI đề nghị chờ thêm.', en: 'The AI suggests waiting.' },
  }
  const side = (name: string) => textOf(within(panel()).getByRole('group', { name }))

  it('puts the cause and action of the rules beside those of the answer that is shown', async () => {
    await openTab(N.loss, worldWith(N.loss, { agreement: 'DISAGREE', attempts: [DISAGREED] }, answer), 'en')
    await panelHas('The two conclusions side by side')
    const rules = side('Rule engine conclusion')
    expect(rules).toContain('Primary cause')
    expect(rules).toMatch(/Action.* · [\d.]+ ₫/)
    expect(rules).not.toContain('T_CAUSE_OTHER')
    const ai = side('AI agent conclusion')
    expect(ai).toContain('T_CAUSE_OTHER')
    expect(ai).toContain('The AI suggests waiting.')
  })

  it('says of a refused run only that it disagreed, with nothing the case holds in its place', async () => {
    const world = worldWith(N.rulesOnly, { attempts: [HELD_BACK], standIn: { reason: 'DISAGREEMENT', rules: [] } }, answer)
    await openTab(N.rulesOnly, world)
    await panelHas('Hai kết luận đặt cạnh nhau')
    expect(side('Kết luận của AI')).toBe('Kết luận của AILần chạy 1 nêu một nguyên nhân chính khác. Câu trả lời đó không được hiển thị.')
  })

  it('keeps back a live answer whose run is not marked as shown', async () => {
    await openTab(N.loss, worldWith(N.loss, { agreement: 'DISAGREE', attempts: [HELD_BACK] }, answer), 'en')
    await panelHas('The two conclusions side by side')
    expect(side('AI agent conclusion')).toBe('AI agent conclusionRun 1 named another primary cause. Its answer is not shown.')
  })

  it('says when a later run agreed, and the answer shown is that one', async () => {
    await openTab(N.loss, worldWith(N.loss, { attempts: [HELD_BACK, PASSED] }), 'en')
    await panelHas('The two conclusions side by side')
    expect(side('AI agent conclusion')).toContain('Run 1 named another primary cause. Its answer is not shown. A later run agreed with the rules; that answer is the one shown.')
  })

  it.each([['AGREE'], ['PARTIAL'], ['NO_OPINION']])('has no such block when every run is %s', async (agreement) => {
    await openTab(N.loss, worldWith(N.loss, { agreement, attempts: [{ ...PASSED, agreement }] }), 'en')
    await panelHas('Runs')
    expect(textOf(panel())).not.toContain('The two conclusions side by side')
  })
})
