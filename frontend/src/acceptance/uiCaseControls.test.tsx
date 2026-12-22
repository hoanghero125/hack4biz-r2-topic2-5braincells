// The controls a person meets before and after a step: who may confirm the books, the export of a case
// already marked sent, and a decision someone else took first. Every id, name and figure here is made up.
import { cleanup, screen, waitFor, within } from '@testing-library/react'
import { afterEach, beforeAll, describe, expect, it, vi } from 'vitest'
import { MERCHANT_A, openApp, proposalIdOf, type App, type World } from './test/contractApi'
import { ACCOUNTANT_ID, N, OWNER_ID, OWNER_NAME, SECOND_ID, buildCaseWorld, casePath } from './test/caseWorld'
import { installDialogPolyfill, norm } from './test/ui'

vi.setConfig({ testTimeout: 30_000 })
beforeAll(installDialogPolyfill)
afterEach(cleanup)

const BOOKS_NOTE = 'Điều chỉnh sổ sách cần người thứ hai xác nhận.'
const proposalOf = (world: World) => world.proposals[MERCHANT_A]!.find((p) => p.proposalId === proposalIdOf(N.approved))!
const page = () => norm(document.body.textContent)

function sentRefund(): World {
  const world = buildCaseWorld()
  Object.assign(proposalOf(world), {
    state: 'SENT',
    lifecycle: 'SENT',
    closureKind: 'REVERSAL',
    daysOpen: 1,
    approvalsRequired: 1,
    approvalsGiven: [{ userId: OWNER_ID, displayName: OWNER_NAME, decision: 'APPROVE', decidedAt: '2026-12-09T09:00:00+07:00', role: 'MERCHANT_OWNER' }],
    legs: ['CUSTOMER_REFUND', 'FEES', 'BOOKS', 'CHARGEBACK'].map((leg) => ({ leg, status: 'OPEN' })),
    replies: [],
  })
  return world
}

async function openProposalTab(world: World, as: string): Promise<App> {
  const app = await openApp({ path: casePath(N.approved, 'proposal'), signedInAs: as, world })
  await screen.findByRole('group', { name: 'Thao tác với hồ sơ' }, { timeout: 10_000 })
  return app
}
const bookButton = (name: RegExp) => screen.getByRole('button', { name })

describe('the books of a refund one person approved', () => {
  it('the approver reads why beside the step and cannot mark it either way', async () => {
    await openProposalTab(sentRefund(), OWNER_ID)
    expect(page()).toContain(BOOKS_NOTE)
    for (const action of [/^Đánh dấu đã xong: Điều chỉnh sổ/, /^Đánh dấu không áp dụng: Điều chỉnh sổ/]) expect(bookButton(action)).toHaveAttribute('aria-disabled', 'true')
  })

  it.each([ACCOUNTANT_ID, SECOND_ID])('%s, who did not approve, may mark it', async (who) => {
    await openProposalTab(sentRefund(), who)
    expect(bookButton(/^Đánh dấu đã xong: Điều chỉnh sổ/)).not.toHaveAttribute('aria-disabled', 'true')
    expect(page()).toContain('Đã mở 1 ngày')
  })
})

describe('a case marked sent before its pack was taken', () => {
  it('still offers the export', async () => {
    await openProposalTab(sentRefund(), OWNER_ID)
    expect(screen.getByRole('button', { name: 'Xuất hồ sơ' })).toBeEnabled()
  })
})

describe('a decision someone else took first', () => {
  it('reloads the proposal, names who decided and takes the buttons away', async () => {
    const world = buildCaseWorld()
    const app = await openApp({ path: casePath(N.loss, 'proposal'), signedInAs: ACCOUNTANT_ID, world })
    await app.user.click(await screen.findByRole('button', { name: 'Duyệt' }, { timeout: 10_000 }))
    const dialog = await screen.findByRole('dialog')
    const proposal = world.proposals[MERCHANT_A]!.find((p) => p.proposalId === proposalIdOf(N.loss))!
    Object.assign(proposal, {
      state: 'APPROVED',
      approvalsGiven: [{ userId: OWNER_ID, displayName: OWNER_NAME, decision: 'APPROVE', decidedAt: '2026-12-09T09:00:00+07:00', role: 'MERCHANT_OWNER' }],
    })
    await app.user.click(within(dialog).getByRole('button', { name: 'Xác nhận duyệt' }))
    await waitFor(() => expect(page()).toContain('Đề xuất này vừa được người khác xử lý.'))
    expect(page()).toContain(OWNER_NAME)
    expect(screen.queryByRole('button', { name: 'Trả lại' })).toBeNull()
  })
})
