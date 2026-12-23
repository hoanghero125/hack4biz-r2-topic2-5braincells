// The AI investigation tab reads verdict first, and the case file's empty states keep a next step.
import { screen, waitFor, within } from '@testing-library/react'
import { beforeAll, describe, expect, it, vi } from 'vitest'
import { investigationIdOf, openApp, type App, type World } from './test/contractApi'
import { N, OWNER_ID, buildCaseWorld, casePath, code } from './test/caseWorld'
import { installDialogPolyfill, money, norm, textOf } from './test/ui'

vi.setConfig({ testTimeout: 30_000 })
beforeAll(installDialogPolyfill)

async function openCase(n: number, tab?: string, options: { world?: World; language?: 'vi' | 'en' } = {}): Promise<App> {
  const app = await openApp({ path: casePath(n, tab), signedInAs: OWNER_ID, world: options.world ?? buildCaseWorld(), language: options.language })
  const title = options.language === 'en' ? `Case file for order ${code(n)}` : `Hồ sơ đơn ${code(n)}`
  await screen.findByRole('heading', { level: 1, name: title }, { timeout: 10_000 })
  return app
}
const page = () => norm(document.body.textContent)
const panel = () => screen.getByRole('tabpanel')
async function pageHas(text: string) {
  await waitFor(() => expect(page()).toContain(text), { timeout: 4000 })
}
/** The position of a text in the panel's text, to compare what comes first. */
const at = (text: string) => textOf(panel()).indexOf(text)

describe('the investigation tab, verdict first', () => {
  it('the verdict block leads: agreement badge, confidence as a labelled value, model and time on one quiet line, before the hypotheses', async () => {
    await openCase(N.loss, 'investigation')
    await pageHas('Cùng kết luận với bộ quy tắc')
    const verdict = within(panel()).getByRole('region', { name: 'Kết luận' })
    expect(textOf(verdict)).toContain('Cùng kết luận với bộ quy tắc')
    expect(textOf(verdict)).toContain('Độ tin cậy: Cao')
    const meta = within(verdict).getByText(/test-model-9/).closest('p')!
    expect(textOf(meta)).toContain('09/12/2026')
    // model and finish time are text a reader can read, labelled, not tooltips
    expect(textOf(meta)).toContain('Mô hình test-model-9')
    expect(textOf(meta)).toContain('Hoàn tất lúc')
    expect(meta.querySelector('[title]')).toBeNull()
    expect(at('Cùng kết luận với bộ quy tắc')).toBeLessThan(at('Giả thuyết'))
    expect(at('Độ tin cậy')).toBeLessThan(at('Giả thuyết'))
  })

  it('the supported hypothesis leads as a card with a "Được ủng hộ" badge; the rejected one is collapsed behind a button that counts it', async () => {
    const app = await openCase(N.loss, 'investigation')
    await pageHas('Giả thuyết thử nghiệm một.')
    const supported = within(panel()).getByRole('article', { name: /Giả thuyết thử nghiệm một\./ })
    expect(textOf(supported)).toContain('Được ủng hộ')
    expect(page(), 'a rejected hypothesis is not shown at first').not.toContain('Giả thuyết thử nghiệm hai.')
    const toggle = within(panel()).getByRole('button', { name: 'Xem 1 giả thuyết bị bác bỏ' })
    expect(toggle).toHaveAttribute('aria-expanded', 'false')
    // what the button controls is on the page, hidden while closed
    const controlled = document.getElementById(toggle.getAttribute('aria-controls')!)
    expect(controlled).not.toBeNull()
    expect(controlled).toHaveAttribute('hidden')
    await app.user.click(toggle)
    expect(toggle).toHaveAttribute('aria-expanded', 'true')
    expect(controlled).not.toHaveAttribute('hidden')
    const rejected = within(panel()).getByRole('article', { name: /Giả thuyết thử nghiệm hai\./ })
    expect(textOf(rejected)).toContain('Bị bác bỏ')
    expect(at('Giả thuyết thử nghiệm một.'), 'the supported one comes first').toBeLessThan(at('Giả thuyết thử nghiệm hai.'))
    await app.user.click(toggle)
    expect(toggle).toHaveAttribute('aria-expanded', 'false')
    expect(page()).not.toContain('Giả thuyết thử nghiệm hai.')
  })

  it('evidence sits under "Bằng chứng ủng hộ" and "Bằng chứng phản bác", one row per reference with the record, the field and the value in their own cells', async () => {
    const app = await openCase(N.loss, 'investigation')
    await pageHas('Giả thuyết thử nghiệm một.')
    const supported = within(panel()).getByRole('article', { name: /Giả thuyết thử nghiệm một\./ })
    expect(within(supported).getByRole('heading', { name: 'Bằng chứng ủng hộ' })).toBeInTheDocument()
    const row = within(supported).getAllByRole('row').find((r) => textOf(r).includes('T-SHP-801'))
    expect(row, 'the row of the carrier record').toBeDefined()
    const cells = within(row!).getAllByRole('cell').map((c) => textOf(c))
    expect(cells).toEqual(['T-SHP-801', 'Số tiền thu hộ', money(436_000)])
    await app.user.click(within(panel()).getByRole('button', { name: /giả thuyết bị bác bỏ/ }))
    const rejected = within(panel()).getByRole('article', { name: /Giả thuyết thử nghiệm hai\./ })
    expect(within(rejected).getByRole('heading', { name: 'Bằng chứng phản bác' })).toBeInTheDocument()
    expect(within(rejected).queryByRole('heading', { name: 'Bằng chứng ủng hộ' }), 'an empty group shows no heading').toBeNull()
  })

  it('a reference that names only a record shows its id once, in a row of its own', async () => {
    const world = buildCaseWorld()
    const inv = world.investigations[investigationIdOf(N.loss)]!
    inv.references = [...inv.references, { reference: 'T-REC-77', recordId: 'T-REC-77', table: 't', field: null, value: null, valueType: 'string', labels: [], isDerived: false, isNamedByField: false, subjectIds: [] }]
    inv.result!.hypotheses = [{ ...inv.result!.hypotheses[0]!, evidenceFor: ['T-REC-77'] }, ...inv.result!.hypotheses.slice(1)]
    await openCase(N.loss, 'investigation', { world })
    await pageHas('Giả thuyết thử nghiệm một.')
    const rows = within(panel()).getAllByRole('row').filter((r) => textOf(r).includes('T-REC-77'))
    expect(rows).toHaveLength(1)
    expect(textOf(rows[0])).toBe('T-REC-77')
  })

  it('the checks: the summary line leads, a warning or a not-applicable check comes before the passed ones, each with its name and result', async () => {
    await openCase(N.loss, 'investigation')
    await pageHas('Đạt 1/2 kiểm tra áp dụng · 1 không áp dụng')
    // a check that did not pass is named outright
    await pageHas('Không đạt: Mọi dẫn chiếu đều có trong hồ sơ của lần phân tích này')
    const list = within(panel()).getByRole('list', { name: 'Kiểm tra của bộ quy tắc' })
    const items = within(list).getAllByRole('listitem').map((li) => textOf(li))
    expect(items).toHaveLength(3)
    expect(items[0]).toContain('C2')
    expect(items[0]).toContain('Mọi dẫn chiếu đều có trong hồ sơ của lần phân tích này')
    expect(items[0]).toContain('Có cảnh báo')
    expect(items[1]).toContain('Không áp dụng')
    expect(items[2]).toContain('Đạt')
  })

  it('when every check passed the list is collapsed behind the summary line', async () => {
    const world = buildCaseWorld()
    const inv = world.investigations[investigationIdOf(N.loss)]!
    inv.checkReport = Array.from({ length: 11 }, (_, i) => ({ rule: `C${i + 1}`, passed: true, message: null, outcome: 'PASSED' as const }))
    const app = await openCase(N.loss, 'investigation', { world })
    await pageHas('Đạt 11/11 kiểm tra áp dụng')
    expect(within(panel()).queryByRole('list', { name: 'Kiểm tra của bộ quy tắc' })).toBeNull()
    const toggle = within(panel()).getByRole('button', { name: 'Xem từng kiểm tra' })
    expect(toggle).toHaveAttribute('aria-expanded', 'false')
    await app.user.click(toggle)
    expect(toggle).toHaveAttribute('aria-expanded', 'true')
    expect(within(within(panel()).getByRole('list', { name: 'Kiểm tra của bộ quy tắc' })).getAllByRole('listitem')).toHaveLength(11)
  })

  it('a check that is only not applicable does not open the list: the summary counts it', async () => {
    const world = buildCaseWorld()
    const inv = world.investigations[investigationIdOf(N.loss)]!
    inv.checkReport = [
      { rule: 'C1', passed: true, message: null, outcome: 'PASSED' },
      { rule: 'C2', passed: true, message: null, outcome: 'PASSED' },
      { rule: 'C3', passed: true, message: null, outcome: 'NOT_APPLICABLE' },
    ]
    await openCase(N.loss, 'investigation', { world })
    await pageHas('Đạt 2/2 kiểm tra áp dụng · 1 không áp dụng')
    expect(within(panel()).queryByRole('list', { name: 'Kiểm tra của bộ quy tắc' })).toBeNull()
  })

  it('a check that did not run is named, so "9/10" never stands without a reason; the lines use the flag tone, not the owed-money colour', async () => {
    const world = buildCaseWorld()
    const inv = world.investigations[investigationIdOf(N.loss)]!
    inv.checkReport = [
      ...Array.from({ length: 9 }, (_, i) => ({ rule: `C${i + 1}`, passed: true, message: null, outcome: 'PASSED' as const })),
      { rule: 'C10', passed: false, message: null, outcome: 'NOT_RUN' as const },
    ]
    await openCase(N.loss, 'investigation', { world })
    await pageHas('Đạt 9/10 kiểm tra áp dụng')
    const line = within(panel()).getByText(/^Không chạy: /)
    expect(line.textContent).toContain('Có ít nhất hai giả thuyết và đủ bằng chứng')
    expect(line.className).not.toContain('owed')
    // the list opens by itself when something did not pass
    expect(within(panel()).getByRole('list', { name: 'Kiểm tra của bộ quy tắc' })).toBeVisible()
  })

  it('in English the same structure reads in English', async () => {
    await openCase(N.loss, 'investigation', { language: 'en' })
    await pageHas('1 of 2 applicable checks passed · 1 not applicable')
    expect(within(panel()).getByRole('button', { name: 'Show 1 rejected hypothesis' })).toBeInTheDocument()
    expect(within(panel()).getByRole('heading', { name: 'Evidence for' })).toBeInTheDocument()
    expect(textOf(panel())).toContain('Confidence: High')
  })
})

describe('the case file: empty states and the proposal card', () => {
  it('no investigation: the sentence stays and a link leads to the summary by the rules', async () => {
    await openCase(N.noInvestigation, 'investigation')
    await pageHas('Chưa có phân tích AI cho đơn này. Kết luận hiện tại do bộ quy tắc đối soát xác định.')
    const link = within(panel()).getByRole('link', { name: 'Xem kết luận của bộ quy tắc' })
    expect(link.getAttribute('href')).toContain('tab=summary')
  })

  it('the proposal card says the state once: the badge, and no second "nobody approved" line', async () => {
    await openCase(N.loss)
    const rail = await screen.findByRole('complementary', { name: 'Đề xuất' })
    const text = textOf(rail)
    expect(text.split('Chờ duyệt')).toHaveLength(2)
    expect(text).not.toContain('Chưa có lượt duyệt')
  })

  it('no proposal: the card says there is nothing to do and links to the other work waiting', async () => {
    await openCase(N.matched)
    const rail = await screen.findByRole('complementary', { name: 'Đề xuất' })
    expect(textOf(rail)).toContain('Không có việc cần làm.')
    expect(within(rail).getByRole('link', { name: 'Xem các khoản khác cần xử lý' }).getAttribute('href')).toMatch(/\/work$/)
  })
})

