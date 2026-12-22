// F20 and F11: following a case from draft to closed, on the case screen and in the proposals list.
// Every id, name and figure here is made up for these tests.
import { cleanup, screen, waitFor, within } from '@testing-library/react'
import { afterEach, beforeAll, describe, expect, it, vi } from 'vitest'
import { MERCHANT_A, openApp, proposalIdOf, type App, type World } from './test/contractApi'
import { ACCOUNTANT_ID, ACCOUNTANT_NAME, N, OWNER_ID, SECOND_ID, buildCaseWorld, casePath } from './test/caseWorld'
import { installDialogPolyfill, norm, textOf } from './test/ui'
import { setup } from './harness'

vi.setConfig({ testTimeout: 30_000 })
beforeAll(installDialogPolyfill)
afterEach(cleanup)

const LEGS = ['CUSTOMER_REFUND', 'FEES', 'BOOKS', 'CHARGEBACK'] as const
type Json = Record<string, unknown>

/** The world of the case tests with one proposal changed, as the API would answer it after the steps so far. */
function worldWith(n: number, changes: Json): World {
  const world = buildCaseWorld()
  const proposal = world.proposals[MERCHANT_A]!.find((p) => p.proposalId === proposalIdOf(n))!
  Object.assign(proposal, { lifecycle: 'AWAITING_APPROVAL', closureKind: 'CLAIM', daysOpen: 12, legs: [], replies: [] }, changes)
  return world
}

const SENT = { sentAt: '2026-12-12T10:00:00+07:00', sentBy: ACCOUNTANT_NAME }
const sentClaim = () => ({ state: 'SENT', lifecycle: 'SENT', ...SENT })
const sentReversal = (statuses: string[]) => ({
  state: 'SENT',
  lifecycle: 'SENT',
  closureKind: 'REVERSAL',
  components: ['REFUND_CUSTOMER'],
  ...SENT,
  legs: LEGS.map((leg, i) => ({ leg, status: statuses[i] ?? 'OPEN' })),
})

function answer(body: unknown): Response {
  return new Response(JSON.stringify(body), { status: 200, headers: { 'Content-Type': 'application/json' } })
}

async function openProposalTab(world: World, as: string, intercept?: (c: { method: string; path: string; body: unknown }) => Response | undefined): Promise<App> {
  const app = await openApp({ path: casePath(N.approved, 'proposal'), signedInAs: as, world, intercept })
  await screen.findByRole('group', { name: 'Thao tác với hồ sơ' }, { timeout: 10_000 })
  return app
}
const actions = () => screen.getByRole('group', { name: 'Thao tác với hồ sơ' })
/** An action of the case by its words; a dimmed one carries its reason after them. */
const action = (name: string) => within(actions()).getByRole('button', { name: new RegExp(`^${name}`) })
const page = () => norm(document.body.textContent)
const posts = (app: App, suffix: string) => app.calls.filter((c) => c.method === 'POST' && c.path.endsWith(suffix))
const confirmIn = (dialog: HTMLElement, name: string) => within(dialog).getByRole('button', { name })
// Changed (F20 review): a step of the case is offered only at the stage it belongs to; only the role can dim it.
const CASE_ACTIONS = ['Soạn lại đề xuất', 'Xác nhận đã gửi', 'Ghi nhận phản hồi của đối tác', 'Đóng hồ sơ']
const shownActions = () => CASE_ACTIONS.filter((name) => within(actions()).queryByRole('button', { name: new RegExp(`^${name}`) }))

describe('F20 the case lifecycle on the proposal tab', () => {
  it('shows the five steps with the approved one current and the days the case has been open', async () => {
    await openProposalTab(worldWith(N.approved, { lifecycle: 'APPROVED' }), ACCOUNTANT_ID)
    const steps = screen.getByRole('list', { name: 'Các bước của hồ sơ' })
    expect(within(steps).getAllByRole('listitem').map((li) => norm(li.textContent).replace(/[\d/]+$/, '').replace(/^\d/, ''))).toEqual([
      'Nháp',
      'Chờ duyệt',
      'Đã duyệt',
      'Đã gửi',
      'Đã đóng',
    ])
    expect(textOf(steps.querySelector('[aria-current="step"]')!)).toContain('Đã duyệt')
    expect(page()).toContain('Đã mở 12 ngày')
  })

  it('the preparer confirms an approved case as sent; nothing is sent by REVIA', async () => {
    const world = worldWith(N.approved, { lifecycle: 'APPROVED' })
    const proposal = world.proposals[MERCHANT_A]!.find((p) => p.proposalId === proposalIdOf(N.approved))!
    const app = await openProposalTab(world, ACCOUNTANT_ID, (c) =>
      c.method === 'POST' && c.path.endsWith('/sent') ? answer({ ...proposal, ...sentClaim() }) : undefined,
    )
    await app.user.click(action('Xác nhận đã gửi'))
    const dialog = await screen.findByRole('dialog')
    expect(textOf(dialog)).toContain('REVIA không gửi gì ra ngoài')
    await app.user.click(confirmIn(dialog, 'Xác nhận đã gửi'))
    await waitFor(() => expect(posts(app, '/sent')).toHaveLength(1))
    expect(posts(app, '/sent')[0]!.body).toEqual({})
    await waitFor(() => expect(textOf(screen.getByRole('list', { name: 'Các bước của hồ sơ' }).querySelector('[aria-current="step"]')!)).toContain('Đã gửi'))
    expect(page()).toContain(`Đã gửi: ${ACCOUNTANT_NAME}`)
  })

  it('once an exported case is confirmed as sent, the rail no longer says that nothing was sent, nor offers the export again', async () => {
    const world = worldWith(N.exported, { lifecycle: 'APPROVED' })
    const proposal = world.proposals[MERCHANT_A]!.find((p) => p.proposalId === proposalIdOf(N.exported))!
    const app = await openApp({
      path: casePath(N.exported, 'proposal'),
      signedInAs: ACCOUNTANT_ID,
      world,
      intercept: (c) => (c.method === 'POST' && c.path.endsWith('/sent') ? answer({ ...proposal, ...sentClaim() }) : undefined),
    })
    await waitFor(() => expect(page()).toContain('Không có gì được gửi đi (thử).'))
    await app.user.click(action('Xác nhận đã gửi'))
    await app.user.click(confirmIn(await screen.findByRole('dialog'), 'Xác nhận đã gửi'))
    await waitFor(() => expect(page()).toContain(`Đã gửi: ${ACCOUNTANT_NAME}`))
    expect(page()).not.toContain('Không có gì được gửi đi (thử).')
    expect(screen.queryByRole('button', { name: 'Xuất hồ sơ' })).toBeNull()
    expect(document.querySelector('a[download*=".json"]'), 'the file taken before stays').not.toBeNull()
  })

  it('the second approver cannot confirm sending: the action stays dimmed and says why', async () => {
    await openProposalTab(worldWith(N.approved, { lifecycle: 'APPROVED' }), SECOND_ID)
    const send = action('Xác nhận đã gửi')
    expect(send).toHaveAttribute('aria-disabled', 'true')
    expect(send).toHaveAccessibleName(/vai trò của bạn không thực hiện bước này/)
  })

  it('a sent claim closes by an approver only with a reason, and the label says replies are recorded by a person', async () => {
    const world = worldWith(N.approved, sentClaim())
    const app = await openProposalTab(world, OWNER_ID, (c) =>
      c.method === 'POST' && c.path.endsWith('/close') ? answer({ ...world.proposals[MERCHANT_A]!.find((p) => p.proposalId === proposalIdOf(N.approved)), state: 'CLOSED', lifecycle: 'CLOSED', closeBasis: 'APPROVER', closeReason: 'Đã nhận đủ tiền', closedAt: '2026-12-20T09:00:00+07:00', closedBy: 'Test Owner One' }) : undefined,
    )
    expect(page()).toContain('Do người dùng ghi nhận lại. REVIA không nhận phản hồi trực tiếp từ đối tác.')
    await app.user.click(action('Đóng hồ sơ'))
    const dialog = await screen.findByRole('dialog')
    const confirm = confirmIn(dialog, 'Xác nhận đóng')
    expect(confirm).toBeDisabled()
    await app.user.type(within(dialog).getByRole('textbox', { name: 'Lý do đóng (bắt buộc)' }), 'Đã nhận đủ tiền')
    await app.user.click(confirm)
    await waitFor(() => expect(posts(app, '/close')).toHaveLength(1))
    expect(posts(app, '/close')[0]!.body).toEqual({ reason: 'Đã nhận đủ tiền' })
    await waitFor(() => expect(page()).toContain('Đóng theo quyết định của người duyệt. Lý do: Đã nhận đủ tiền'))
  })

  it('a partner reply is recorded with its outcome and its words', async () => {
    const world = worldWith(N.approved, sentClaim())
    const app = await openProposalTab(world, ACCOUNTANT_ID, (c) => (c.method === 'POST' && c.path.endsWith('/replies') ? answer({ ...world.proposals[MERCHANT_A]![0], ...sentClaim() }) : undefined))
    await app.user.click(action('Ghi nhận phản hồi của đối tác'))
    const dialog = await screen.findByRole('dialog')
    await app.user.click(within(dialog).getByRole('radio', { name: 'Đối tác không chấp nhận' }))
    await app.user.type(within(dialog).getByRole('textbox'), 'Cần thêm biên bản giao hàng')
    await app.user.click(confirmIn(dialog, 'Ghi nhận phản hồi'))
    await waitFor(() => expect(posts(app, '/replies')).toHaveLength(1))
    expect(posts(app, '/replies')[0]!.body).toEqual({ outcome: 'DISPUTED', note: 'Cần thêm biên bản giao hàng' })
  })

  it('approving in the rail moves the step bar to "Đã duyệt" at once, with the day it was approved', async () => {
    const world = worldWith(N.loss, { state: 'PROPOSED', approvalsGiven: [] })
    const app = await openApp({ path: casePath(N.loss, 'proposal'), signedInAs: OWNER_ID, world })
    const steps = await screen.findByRole('list', { name: 'Các bước của hồ sơ' }, { timeout: 10_000 })
    expect(textOf(steps.querySelector('[aria-current="step"]')!)).toContain('Chờ duyệt')
    await app.user.click(await screen.findByRole('button', { name: 'Duyệt' }))
    const dialog = await screen.findByRole('dialog')
    await app.user.click(within(dialog).getAllByRole('button').find((b) => /^(Xác nhận|Duyệt)/.test(textOf(b)))!)
    await waitFor(() => expect(textOf(screen.getByRole('list', { name: 'Các bước của hồ sơ' }).querySelector('[aria-current="step"]')!)).toContain('Đã duyệt'))
    // The same list stays on the screen, so its rule and circles move by their transitions instead of being drawn anew.
    expect(screen.getByRole('list', { name: 'Các bước của hồ sơ' })).toBe(steps)
    expect(textOf(steps.querySelectorAll('li')[2]!)).toContain('10/12/2026')
  })

  it('a time the server recorded in UTC is shown in Vietnam time', async () => {
    const world = worldWith(N.approved, { lifecycle: 'APPROVED' })
    const proposal = world.proposals[MERCHANT_A]!.find((p) => p.proposalId === proposalIdOf(N.approved))!
    const given = proposal.approvalsGiven as Json[]
    given.splice(0, given.length, { ...given[0], decision: 'APPROVE', decidedAt: '2026-12-21T18:27:05.123456Z' })
    await openProposalTab(world, ACCOUNTANT_ID)
    expect(page()).toContain('22/12/2026 01:27')
    expect(page()).not.toContain('21/12/2026 18:27')
    expect(textOf(screen.getByRole('list', { name: 'Các bước của hồ sơ' }).querySelectorAll('li')[2]!)).toContain('22/12/2026')
  })
})

describe('F20 the four steps of a reversal', () => {
  it('lists the four steps with their state, and closing waits until none is open', async () => {
    await openProposalTab(worldWith(N.approved, sentReversal(['DONE', 'NOT_APPLICABLE'])), OWNER_ID)
    expect(page()).toContain('Bốn phần việc hoàn trả')
    for (const words of ['Hoàn tiền cho khách hàng, đúng một lần', 'Thu hồi phí và các khoản khấu trừ', 'Điều chỉnh sổ sách', 'Phản hồi yêu cầu tra soát, bồi hoàn']) {
      expect(page()).toContain(words)
    }
    const close = action('Đóng hồ sơ')
    expect(close).toHaveAttribute('aria-disabled', 'true')
    expect(close).toHaveAccessibleName(/còn phần việc hoàn trả chưa xong/)
  })

  it('an open refund step of a plan that pays the customer nothing says the money already went back, and how to mark it', async () => {
    const byBank = 'Ngân hàng đã ghi nợ để trả lại chủ thẻ. Không hoàn thêm cho khách; đánh dấu không áp dụng.'
    const already = 'Khách đã được hoàn tiền (xem tab Bằng chứng). Không hoàn thêm; đánh dấu đã xong.'
    const shows = async (components: string[], statuses: string[]) => {
      await openProposalTab(worldWith(N.approved, { ...sentReversal(statuses), components }), OWNER_ID)
      const shown = [byBank, already].filter((words) => page().includes(words))
      cleanup()
      return shown
    }
    expect(await shows(['DISPUTE_CHARGEBACK'], [])).toEqual([byBank])
    expect(await shows(['CORRECT_BOOKS'], [])).toEqual([already])
    // a plan that refunds the customer, or a step already marked, says neither
    expect(await shows(['REFUND_CUSTOMER'], [])).toEqual([])
    expect(await shows(['DISPUTE_CHARGEBACK'], ['NOT_APPLICABLE'])).toEqual([])
  })

  it('marking a step not applicable needs a note, and sends the step, its state and the note', async () => {
    const world = worldWith(N.approved, sentReversal([]))
    const app = await openProposalTab(world, ACCOUNTANT_ID, (c) => (c.method === 'POST' && c.path.endsWith('/legs') ? answer({ ...world.proposals[MERCHANT_A]!.find((p) => p.proposalId === proposalIdOf(N.approved)) }) : undefined))
    await app.user.click(screen.getByRole('button', { name: 'Đánh dấu không áp dụng: Thu hồi phí và các khoản khấu trừ' }))
    const dialog = await screen.findByRole('dialog')
    expect(confirmIn(dialog, 'Ghi nhận')).toBeDisabled()
    await app.user.type(within(dialog).getByRole('textbox', { name: 'Ghi chú (bắt buộc)' }), 'Không có phí')
    await app.user.click(confirmIn(dialog, 'Ghi nhận'))
    await waitFor(() => expect(posts(app, '/legs')).toHaveLength(1))
    expect(posts(app, '/legs')[0]!.body).toEqual({ leg: 'FEES', status: 'NOT_APPLICABLE', note: 'Không có phí' })
  })

  it('before approval the case offers none of its later steps, not even dimmed', async () => {
    const reversal = { closureKind: 'REVERSAL', components: ['REFUND_CUSTOMER'], legs: LEGS.map((leg) => ({ leg, status: 'OPEN' })) }
    await openApp({ path: casePath(N.approved, 'proposal'), signedInAs: OWNER_ID, world: worldWith(N.approved, { state: 'PROPOSED', ...reversal }) })
    const steps = await screen.findByRole('list', { name: 'Các bước của hồ sơ' }, { timeout: 10_000 })
    expect(textOf(steps.querySelector('[aria-current="step"]')!)).toContain('Chờ duyệt')
    expect(screen.queryByRole('group', { name: 'Thao tác với hồ sơ' })).toBeNull()
    for (const name of [...CASE_ACTIONS, 'Đánh dấu đã xong', 'Đánh dấu không áp dụng']) {
      expect(screen.queryByRole('button', { name: new RegExp(`^${name}`) })).toBeNull()
    }
    // the four steps of the reversal are listed with their state, without buttons yet
    expect(page()).toContain('Hoàn tiền cho khách hàng, đúng một lần')
  })

  it('an approved case offers only the confirmation that it was sent', async () => {
    await openProposalTab(worldWith(N.approved, { lifecycle: 'APPROVED' }), ACCOUNTANT_ID)
    expect(shownActions()).toEqual(['Xác nhận đã gửi'])
  })

  it('a sent case offers only the reply and the close', async () => {
    await openProposalTab(worldWith(N.approved, sentClaim()), OWNER_ID)
    expect(shownActions()).toEqual(['Ghi nhận phản hồi của đối tác', 'Đóng hồ sơ'])
  })

  it('with all four steps marked, the approver may close the case without a reason', async () => {
    await openProposalTab(worldWith(N.approved, sentReversal(['DONE', 'NOT_APPLICABLE', 'DONE', 'NOT_APPLICABLE'])), OWNER_ID)
    expect(action('Đóng hồ sơ')).not.toHaveAttribute('aria-disabled')
  })
})

describe('F11 a returned proposal goes back to drafting', () => {
  it('a returned proposal is a draft again and its preparer may redraft it', async () => {
    const world = worldWith(N.rejected, { state: 'REJECTED', lifecycle: 'DRAFT' })
    const proposal = world.proposals[MERCHANT_A]!.find((p) => p.proposalId === proposalIdOf(N.rejected))!
    const app = await openApp({
      path: casePath(N.rejected, 'proposal'),
      signedInAs: ACCOUNTANT_ID,
      world,
      intercept: (c) => (c.method === 'POST' && c.path.endsWith('/resubmit') ? answer({ ...proposal, proposalId: 'T-PRP-NEW', state: 'PROPOSED', lifecycle: 'AWAITING_APPROVAL', approvalsGiven: [] }) : undefined),
    })
    await screen.findByRole('group', { name: 'Thao tác với hồ sơ' }, { timeout: 10_000 })
    expect(page()).toContain('Đề xuất đã được trả lại.')
    expect(textOf(screen.getByRole('list', { name: 'Các bước của hồ sơ' }).querySelector('[aria-current="step"]')!)).toContain('Nháp')
    expect(shownActions()).toEqual(['Soạn lại đề xuất'])
    await app.user.click(action('Soạn lại đề xuất'))
    await app.user.click(confirmIn(await screen.findByRole('dialog'), 'Soạn lại'))
    await waitFor(() => expect(posts(app, '/resubmit')).toHaveLength(1))
    await waitFor(() => expect(textOf(screen.getByRole('list', { name: 'Các bước của hồ sơ' }).querySelector('[aria-current="step"]')!)).toContain('Chờ duyệt'))
  })
})

describe('F20 the open cases in the proposals list', () => {
  it('lists the cases not closed, longest open first, with their days open and stage; the heading turns the order round', async () => {
    const app = await setup({ path: '/merchants/FXT-MER-001/proposals?view=open', signedInAs: 'FXT-USR-OWNER' })
    const table = await screen.findByRole('table', {}, { timeout: 10_000 })
    // The navigation asks for the count of proposals waiting for me too; the list's own call is the one with `open`.
    const openCalls = () => app.callsTo('GET', /\/proposals$/).filter((c) => c.params.get('open') === 'true')
    await waitFor(() => expect(openCalls()).not.toHaveLength(0))
    const call = openCalls().at(-1)!
    expect(call.params.get('sortBy')).toBe('daysOpen')
    expect(call.params.get('sortOrder')).toBe('DESC')
    const days = () => within(table).getAllByRole('row').slice(1).map((r) => Number(/(\d+) ngày/.exec(textOf(r))?.[1]))
    expect(days()).toEqual([...days()].sort((a, b) => b - a))
    expect(textOf(table)).toContain('Đã gửi')
    expect(textOf(table)).toContain('Đã duyệt')
    await app.user.click(within(table).getByRole('button', { name: /Số ngày mở/ }))
    await waitFor(() => expect(openCalls().at(-1)?.params.get('sortOrder')).toBe('ASC'))
  })
})
