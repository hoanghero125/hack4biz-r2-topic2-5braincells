// The words of the screens a judge walked: each one true for the state and the reader it is shown to.
import { screen, waitFor } from '@testing-library/react'
import { beforeAll, describe, expect, it, vi } from 'vitest'
import { MERCHANT_A, dict, makeConsent, makeFigure, makeRecommendation, makeVerdict, makeWorld, openApp, type World } from './test/contractApi'
import { BANK_ID, ENGINE_META, N, OWNER_ID, buildCaseWorld, casePath } from './test/caseWorld'
import { installDialogPolyfill, main, norm, textOf } from './test/ui'

vi.setConfig({ testTimeout: 30_000 })
beforeAll(installDialogPolyfill)

const BASE = `/merchants/${MERCHANT_A}`

describe('the names of causes, records and dates', () => {
  const { vi: v, en: e } = dict

  it('a transfer no order code came with is named for that, a false success is not only a POS one', () => {
    expect([v.common.rootCauses.TRANSFER_UNMATCHED, e.common.rootCauses.TRANSFER_UNMATCHED]).toEqual(['Chuyển khoản không ghi mã đơn', 'Transfer without an order code'])
    expect([v.common.rootCauses.FALSE_PAYMENT_SUCCESS, e.common.rootCauses.FALSE_PAYMENT_SUCCESS]).toEqual([
      'Báo đã thanh toán, chưa nhận tiền',
      'Reported as paid, no money received',
    ])
  })

  it('a deduction at payout is never called a tax', () => {
    for (const c of [v.caseFile, e.caseFile]) {
      const words = c === v.caseFile ? 'Khấu trừ khi quyết toán' : 'Deducted at payout'
      expect(c.evidence.statuses.WITHHOLDING).toBe(words)
      expect(c.investigation.codeValues.WITHHOLDING).toBe(words)
    }
  })

  it('the missing credit is dated by the name the timeline gives that date', () => {
    expect(v.caseFile.evidence.missing.due).toBe(`${v.caseFile.summary.steps.expected} {date}`)
    expect(e.caseFile.evidence.missing.due).toBe(`${e.caseFile.summary.steps.expected} {date}`)
    expect(v.caseFile.summary.steps.baseDayNonBusiness).toContain('chuyển sang')
  })

  it('a date the contract has not yet set is called provisional', () => {
    expect(v.caseFile.evidence.missing.dueProjected).toBe(`${v.caseFile.investigation.derivedFields.projected_payout_date} {date}`)
    expect(e.caseFile.evidence.missing.dueProjected).toBe(`${e.caseFile.investigation.derivedFields.projected_payout_date} {date}`)
  })

  it('the letter dates the contract date by the same name', () => {
    expect([v.caseFile.letter.details.DUE_DATE, e.caseFile.letter.details.DUE_DATE]).toEqual(['Ngày thu dự kiến theo hợp đồng', 'Expected receipt under the contract'])
  })

  it('a bank credit of a payout is not read as the amount of one order', () => {
    expect([v.caseFile.evidence.statuses.PAYOUT, e.caseFile.evidence.statuses.PAYOUT]).toEqual(['Ghi có của cả đợt chi trả', 'Credit of the whole payout'])
  })
})

describe('an order that needs no AI analysis says so', () => {
  it.each([
    [N.matched, 'Đơn đã khớp, không có chênh lệch nên không cần AI phân tích.'],
    [N.insideWindowDelay, 'Khoản này chưa đến hạn nên không cần AI phân tích.'],
  ])('order %s', async (n, sentence) => {
    const world = buildCaseWorld()
    const order = world.orders[MERCHANT_A]!.find((o) => o.orderId.endsWith(String(n)))!
    order.latestInvestigation = null
    await openApp({ path: casePath(n, 'investigation'), signedInAs: OWNER_ID, world })
    await waitFor(() => expect(norm(document.body.textContent)).toContain(sentence))
    expect(norm(document.body.textContent)).not.toContain(dict.vi.caseFile.investigation.none)
  })
})

const figure = makeFigure({ vi: 'Đơn đã quyết toán thử', en: 'Test settled orders' }, { status: 'CONTRACT', source: 'Merchant data', valueCount: 14 })
const blank = (code: string, caption: string) => makeFigure({ vi: caption, en: caption }, { code: code as never, status: 'ASSUMPTION' })

function adviceWorld(): World {
  const world = makeWorld({}, ENGINE_META)
  world.users = [
    { userId: OWNER_ID, displayName: 'Test Owner', role: 'MERCHANT_OWNER', merchantId: MERCHANT_A },
    { userId: BANK_ID, displayName: 'Test Bank', role: 'BANK_STAFF', merchantId: null },
  ]
  const verdict = makeVerdict('CH_ALPHA', 'KEEP', {
    evidence: [figure, blank('VPBANK_SETTLEMENT_TIME', 'Thời gian thử'), blank('BUYER_ACCEPTANCE', 'Người mua thử')],
    providers: [
      { provider: 'PV_ONE', method: null, measures: null as never, providerSettledOrders: 12, providerLowVolume: false, attributableExceptions: 0, attributableOwedVnd: 0, counterpartyRisk: false, ordersPerPayout: null },
    ],
  })
  world.recommendation[MERCHANT_A] = makeRecommendation(MERCHANT_A, [verdict])
  world.consents[MERCHANT_A] = [makeConsent(MERCHANT_A, 'BANK_ADVISORY', 'GRANTED')]
  return world
}
// The folds keep their content in the page, so the text is read without opening them.
const cardShown = () => screen.findAllByRole('article')

describe('the verdict card', () => {
  it('names the business data as the source of a computed figure and says why a value is missing', async () => {
    await openApp({ path: `${BASE}/channels?tab=advice`, signedInAs: OWNER_ID, world: adviceWorld() })
    await cardShown()
    await waitFor(() => expect(textOf(main())).toContain('Dữ liệu của doanh nghiệp'))
    expect(textOf(main())).toContain('VPBank chưa công bố')
    expect(textOf(main())).toContain('Chưa có dữ liệu')
    expect(textOf(main())).toContain('tab Số liệu')
  })

  it('on the bank page names no tab the bank does not have', async () => {
    await openApp({ path: `/bank/merchants/${MERCHANT_A}`, signedInAs: BANK_ID, world: adviceWorld() })
    await cardShown()
    await waitFor(() => expect(textOf(main())).toContain(dict.vi.channels.advice.providers.owedNote))
    expect(textOf(main())).not.toContain('tab Số liệu')
  })

  it('says nothing about data not reaching the bank', () => {
    expect(dict.vi.channels.vpbank.note).not.toContain('không gửi dữ liệu')
    expect(dict.en.channels.vpbank.note).not.toContain('does not send')
  })
})
