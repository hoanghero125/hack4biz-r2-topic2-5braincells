// The history tab says what each step was, from what the audit trail stored: who approved how much, which part was done, the note given.
import { cleanup, screen, within } from '@testing-library/react'
import { beforeAll, describe, expect, it, vi } from 'vitest'
import { makeAudit, openApp, proposalIdOf } from './test/contractApi'
import { N, OWNER_ID, buildCaseWorld, casePath, code } from './test/caseWorld'
import { installDialogPolyfill, textOf } from './test/ui'

vi.setConfig({ testTimeout: 30_000 })
beforeAll(installDialogPolyfill)

async function rowsOf(events: [type: string, payload: Record<string, unknown>][], language: 'vi' | 'en' = 'vi'): Promise<string[]> {
  const world = buildCaseWorld()
  world.audit = events.map(([type, payload], i) => ({
    ...makeAudit(i + 1, 'PROPOSAL', proposalIdOf(N.loss), type, { name: `Actor ${i + 1}`, role: 'MERCHANT_OWNER' }),
    payload,
  }))
  await openApp({ path: casePath(N.loss, 'history'), signedInAs: OWNER_ID, world, language })
  await screen.findByRole('heading', { level: 1, name: new RegExp(code(N.loss)) }, { timeout: 10_000 })
  await screen.findByText('Actor 1')
  return within(screen.getByRole('tabpanel'))
    .getAllByRole('row')
    .slice(1)
    .map((row) => textOf(within(row).getAllByRole('cell').at(-1)!))
}

const APPROVED = { action_amount_vnd: 931_000, approvals_required: 2, approval_rule_text: 'ENGLISH-ONLY' }

describe('the second line of a history event', () => {
  it('an approval gives its place among those needed and the amount', async () => {
    expect(await rowsOf([['APPROVAL_GRANTED', APPROVED], ['APPROVAL_GRANTED', APPROVED]])).toEqual([
      'Duyệt đề xuất1/2 người duyệt · 931.000 ₫',
      'Duyệt đề xuất2/2 người duyệt · 931.000 ₫',
    ])
  })

  it('a created proposal gives its amount and the records it stands on', async () => {
    const snapshot = { evidence: [{ table: 'order', record_id: 'ORD-1' }, { table: 'payment', record_id: 'PAY-1' }] }
    expect(await rowsOf([['PROPOSAL_CREATED', { action_amount_vnd: 418_460, finding_snapshot: snapshot }]])).toEqual(['Tạo đề xuất418.460 ₫ · ORD-1, PAY-1'])
  })

  it('a part of a reversal is named with its status, and a return, a reply and a close give their words', async () => {
    expect(
      await rowsOf([
        ['LEG_RECORDED', { leg: 'FEES', status: 'NOT_APPLICABLE', note: 'Không có phí' }],
        ['LEG_RECORDED', { leg: 'BOOKS', status: 'DONE', note: null }],
        ['APPROVAL_REJECTED', { note: 'Sai số tiền' }],
        ['PARTNER_REPLY_RECORDED', { outcome: 'DISPUTED', note: 'Đã chuyển' }],
        ['PROPOSAL_CLOSED', { basis: 'APPROVER', reason: 'Khách bỏ đơn' }],
        ['PROPOSAL_CLOSED', { basis: 'BANK_CREDIT', statement_line_id: 'BNK-9', amount_vnd: 1, booking_date: '2026-12-01' }],
      ]),
    ).toEqual([
      'Cập nhật phần việc hoàn trảThu hồi phí và các khoản khấu trừ: Không áp dụng · Không có phí',
      'Cập nhật phần việc hoàn trảĐiều chỉnh sổ sách: Đã xong',
      'Trả lại đề xuấtSai số tiền',
      'Ghi nhận phản hồi của đối tácĐối tác không chấp nhận · Đã chuyển',
      'Đóng hồ sơĐóng theo quyết định của người duyệt. Lý do: Khách bỏ đơn',
      'Đóng hồ sơĐóng tự động khi sao kê có khoản ghi có BNK-9 khớp số tiền và bên trả.',
    ])
  })

  it('an event whose payload says nothing for the reader, or is not what was expected, shows its name alone', async () => {
    expect(await rowsOf([['PROPOSAL_EXPORTED', { finding_snapshot_hash: 'abc' }], ['APPROVAL_GRANTED', {}], ['LEG_RECORDED', { leg: 'NEW_LEG' }]])).toEqual([
      'Xuất hồ sơ',
      'Duyệt đề xuất',
      'Cập nhật phần việc hoàn trả',
    ])
  })

  it('names the product\'s own actors in the screen\'s language, and a person with the role under the name', async () => {
    await rowsOf([['APPROVAL_GRANTED', APPROVED]])
    expect(textOf(screen.getAllByRole('row').at(-1))).toContain('Actor 1Chủ doanh nghiệp')
    cleanup()
    const world = buildCaseWorld()
    world.audit = [{ ...makeAudit(1, 'PROPOSAL', proposalIdOf(N.loss), 'PROPOSAL_CREATED', { name: 'System', role: null }), actorId: 'system' }]
    await openApp({ path: casePath(N.loss, 'history'), signedInAs: OWNER_ID, world })
    await screen.findByText('Tạo đề xuất')
    expect(textOf(screen.getAllByRole('row').at(-1))).toContain('Hệ thống REVIATạo đề xuất')
  })

  it('reads in English too', async () => {
    expect(await rowsOf([['APPROVAL_GRANTED', { ...APPROVED, approvals_required: 1 }]], 'en')).toEqual(['Proposal approved1/1 approvers · 931.000 ₫'])
  })
})
