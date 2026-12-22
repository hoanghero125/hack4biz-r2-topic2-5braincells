// The letter of a proposal that leaves the company: what the approver reads on the proposal tab, and the sheet that prints.
import { screen, waitFor, within } from '@testing-library/react'
import { afterEach, beforeAll, describe, expect, it, vi } from 'vitest'
import { MERCHANT_A, openApp, proposalIdOf, type App, type World } from './test/contractApi'
import { N, OWNER_ID, OWNER_NAME, buildCaseWorld, casePath, code } from './test/caseWorld'
import { installDialogPolyfill, norm, textOf } from './test/ui'

vi.setConfig({ testTimeout: 30_000 })
beforeAll(installDialogPolyfill)
afterEach(() => vi.restoreAllMocks())

const LETTER = {
  recipientKind: 'CARRIER',
  recipient: { vi: 'J&T Express', en: 'J&T Express' },
  senderName: 'Cửa Hàng Thử',
  source: 'LIVE',
  body: { vi: 'Kính gửi J&T Express, đề nghị chuyển {{T-1.amount}} của đơn T-WEB-1.', en: 'Dear J&T Express, please remit {{T-1.amount}} for order T-WEB-1.' },
  references: [{ reference: 'T-1.amount', recordId: 'T-1', table: 't', field: 'amount', value: -418_460, valueType: 'vnd', labels: [], isDerived: false, isNamedByField: false, subjectIds: [] }],
  details: [
    { kind: 'WAYBILL', value: { vi: 'T-WAYBILL-1', en: 'T-WAYBILL-1' } },
    { kind: 'CALCULATION', value: { vi: '436.000 ₫ (thu hộ) − 17.540 ₫ (phí) = 418.460 ₫', en: '436.000 ₫ (collected) − 17.540 ₫ (fee) = 418.460 ₫' } },
    { kind: 'AMOUNT', value: { vi: '418.460 ₫', en: '418.460 ₫' } },
    { kind: 'DUE_DATE', value: { vi: '14/09/2026', en: '14/09/2026' } },
  ],
  labels: [] as string[],
  auditCode: null as string | null,
}
const APPROVAL = { userId: OWNER_ID, displayName: OWNER_NAME, decision: 'APPROVE', decidedAt: '2026-12-09T10:00:00+07:00', role: 'MERCHANT_OWNER', note: null }

function worldWith(n: number, letter: Record<string, unknown> | null, fields: Record<string, unknown> = {}): World {
  const world = buildCaseWorld()
  Object.assign(world.proposals[MERCHANT_A]!.find((p) => p.proposalId === proposalIdOf(n))!, { letter, ...fields })
  return world
}
async function openTab(n: number, world: World, language: 'vi' | 'en' = 'vi'): Promise<App> {
  const app = await openApp({ path: casePath(n, 'proposal'), signedInAs: OWNER_ID, world, language })
  await screen.findByRole('heading', { level: 1, name: language === 'en' ? `Case file for order ${code(n)}` : `Hồ sơ đơn ${code(n)}` }, { timeout: 10_000 })
  return app
}
const panel = () => screen.getByRole('tabpanel')
const letterOf = (name: string) => within(panel()).findByRole('region', { name })
const sheet = () => document.querySelector<HTMLElement>('body > .letter-sheet')

describe('the letter on the proposal tab', () => {
  it('stands above the journal lines, named by its recipient, with the amounts filled in unsigned and the reference block', async () => {
    const app = await openTab(N.loss, worldWith(N.loss, LETTER))
    const letter = await letterOf('Thư gửi J&T Express')
    const text = textOf(letter)
    expect(text).toContain('Kính gửi J&T Express, đề nghị chuyển 418.460 ₫ của đơn T-WEB-1.')
    expect(text).toContain('Nội dung do AI soạn')
    const rows = within(letter).getAllByRole('row').map((r) => textOf(r))
    expect(rows).toEqual(['Mã vận đơnT-WAYBILL-1', 'Cách tính436.000 ₫ (thu hộ) − 17.540 ₫ (phí) = 418.460 ₫', 'Số tiền418.460 ₫', 'Ngày thu dự kiến theo hợp đồng14/09/2026'])
    const all = textOf(panel())
    expect(all.indexOf('Thư gửi J&T Express')).toBeLessThan(all.indexOf('Bút toán dự kiến'))
    // the memo to the approver folds away behind its title
    expect(all).toContain('Tóm tắt đề xuất')
    expect(all).not.toContain('Dòng một của bản nháp')
    const show = within(panel()).getByRole('button', { name: 'Xem tóm tắt' })
    expect(show).toHaveAttribute('aria-expanded', 'false')
    await app.user.click(show)
    expect(textOf(panel())).toContain('Dòng một của bản nháp')
    expect(within(panel()).getByRole('button', { name: 'Ẩn tóm tắt' })).toHaveAttribute('aria-expanded', 'true')
  })

  it('a letter the rules wrote says so, and an amount on an assumption carries its label', async () => {
    await openTab(N.loss, worldWith(N.loss, { ...LETTER, source: 'DETERMINISTIC', labels: ['ASSUMED_CARD_RAIL'] }), 'en')
    const letter = await letterOf('Letter to J&T Express')
    expect(textOf(letter)).toContain('Written by the rules')
    expect(textOf(letter)).toContain('Assumed')
  })

  it('a proposal that stays in the company shows its memo in full and no letter', async () => {
    await openTab(N.loss, worldWith(N.loss, null))
    await waitFor(() => expect(textOf(panel())).toContain('Dòng một của bản nháp'))
    expect(within(panel()).queryByRole('region', { name: /^Thư gửi/ })).toBeNull()
    expect(within(panel()).queryByRole('button', { name: 'Xem tóm tắt' })).toBeNull()
    expect(sheet()).toBeNull()
  })

  it('cannot be printed or copied before it is approved', async () => {
    await openTab(N.loss, worldWith(N.loss, LETTER))
    const letter = await letterOf('Thư gửi J&T Express')
    expect(within(letter).queryAllByRole('button')).toHaveLength(0)
    expect(textOf(letter)).toContain('Thư gửi được sau khi đề xuất được duyệt.')
    expect(sheet()).toBeNull()
  })
})

describe('the approved letter', () => {
  const approved = (letter: Record<string, unknown> = {}) => worldWith(N.approved, { ...LETTER, auditCode: '12:abc123', ...letter }, { approvalsGiven: [APPROVAL] })

  it('prints on a sheet of its own: sender, recipient, body, references, who approved, and nothing meant for the shop alone', async () => {
    const print = vi.fn(() => expect(document.title).toContain('J&T Express'))
    vi.stubGlobal('print', print)
    const app = await openTab(N.approved, approved())
    const letter = await letterOf('Thư gửi J&T Express')
    const title = document.title
    await app.user.click(within(letter).getByRole('button', { name: 'In hoặc lưu PDF' }))
    expect(print).toHaveBeenCalledTimes(1)
    window.dispatchEvent(new Event('afterprint'))
    expect(document.title).toBe(title)

    const paper = sheet()!
    const text = textOf(paper)
    expect(within(paper).getByAltText('REVIA')).toBeInTheDocument()
    for (const part of ['Cửa Hàng Thử', 'J&T Express', 'đề nghị chuyển 418.460 ₫', 'T-WAYBILL-1', OWNER_NAME, '09/12/2026 10:00']) expect(text).toContain(part)
    expect(textOf(paper.querySelector('header'))).toBe('Cửa Hàng Thử09/12/2026')
    expect(text).toContain('Người duyệt đã duyệt hành động và số tiền')
    expect(text).not.toContain('REVIA không tự gửi thư này ra ngoài.')
    expect(text).not.toContain('12:abc123')
    expect(textOf(letter), 'the shop still reads it on the screen').toContain('REVIA không tự gửi thư này ra ngoài.')
    expect(paper.querySelectorAll('button, nav, a')).toHaveLength(0)
    vi.unstubAllGlobals()
  })

  it('is copied as text, with its references and the sender\'s name', async () => {
    const app = await openTab(N.approved, approved())
    const written = vi.spyOn(navigator.clipboard, 'writeText').mockResolvedValue()
    const letter = await letterOf('Thư gửi J&T Express')
    await app.user.click(within(letter).getByRole('button', { name: 'Sao chép nội dung' }))
    const text = norm(written.mock.calls[0]![0])
    expect(text).toContain('đề nghị chuyển 418.460 ₫')
    expect(text).toContain('Mã vận đơn: T-WAYBILL-1')
    expect(text).toContain('Trân trọng, Cửa Hàng Thử')
    expect(text).not.toContain('REVIA')
    expect(text).not.toContain('12:abc123')
    expect(await within(letter).findByRole('button', { name: 'Đã sao chép' })).toBeInTheDocument()
  })

  it('carries the label of an assumed amount onto the paper and into the copied text', async () => {
    const app = await openTab(N.approved, approved({ labels: ['ASSUMED_CARD_RAIL'] }))
    const written = vi.spyOn(navigator.clipboard, 'writeText').mockResolvedValue()
    const letter = await letterOf('Thư gửi J&T Express')
    await app.user.click(within(letter).getByRole('button', { name: 'Sao chép nội dung' }))
    for (const text of [norm(written.mock.calls[0]![0]), textOf(sheet())]) {
      expect(text).toContain('418.460 ₫ · Giả định')
      expect(text).toContain('Giả định: Số tiền và ngày thu dự kiến')
    }
  })

  it('keeps the export pack as the quieter way out', async () => {
    await openTab(N.approved, approved())
    await letterOf('Thư gửi J&T Express')
    expect(screen.getByRole('button', { name: 'Xuất hồ sơ' }).className).not.toContain('bg-accent')
  })
})
