// Sample data of the channel advice, the consents and the bank summary. Every VPBank figure here is labelled as an assumption.
import type { BankMerchantSummary, ChannelVerdict, Consent, Figure, Recommendation, VpbankBlock } from '../types'
import { FIXTURE_IDS, fixtureMerchants, fixtureMeta } from './data'
import { fixtureOverview } from './overviewData'

const NO_FIGURE: Figure = {
  label: '',
  valueVnd: null,
  valueBps: null,
  status: 'CONTRACT',
  source: null,
  caption: null,
  labels: [],
  excludesVat: false,
  pricedOn: [],
}

function figure(caption: { vi: string; en: string }, over: Partial<Figure>): Figure {
  return { ...NO_FIGURE, label: caption.en, caption, ...over }
}

const evidence: Figure[] = [
  figure({ vi: 'Đơn đã quyết toán', en: 'Settled orders' }, { valueCount: 25 }),
  figure({ vi: 'Tỷ lệ phí theo hợp đồng', en: 'Contract fee rate' }, { valueBps: 275 }),
  figure({ vi: 'Tỷ lệ trả đúng hạn', en: 'Paid on time' }, { valueBps: 8929 }),
  figure({ vi: 'Số ngày trung vị để nhận tiền', en: 'Median days to cash' }, { valueDays: '3.0' }),
]

const vpbankBlock: VpbankBlock = {
  service: 'Cổng thanh toán VPBank (mẫu)',
  fit: 'DIRECT',
  covers: 'QR_GATEWAY',
  ranking: 'NOT_RANKED',
  notRankedReasons: ['RESTS_ON_ASSUMPTION'],
  betterIf: null,
  betterIfText: {
    vi: 'VPBank chỉ rẻ hơn nếu biểu phí thật thấp hơn mức giả định này.',
    en: 'VPBank is cheaper only if the real tariff is below this assumed rate.',
  },
  comparison: [
    figure({ vi: 'Chi phí của lựa chọn hiện tại', en: 'Cost of the current choice' }, { valueVnd: 1_200_000 }),
    figure({ vi: 'Phí VPBank cho các đơn này', en: 'VPBank fees on these orders' }, { status: 'ASSUMPTION', valueVnd: 900_000, valueVndHigh: 1_100_000, excludesVat: true }),
  ],
}

const perOrderQrBlock: VpbankBlock = {
  service: 'MerchantQR',
  fit: 'DIRECT',
  covers: 'DYNAMIC_QR_PER_ORDER',
  ranking: 'NOT_RANKED',
  notRankedReasons: ['RESTS_ON_ASSUMPTION'],
  betterIf: null,
  betterIfText: {
    vi: 'VPBank chỉ là phương án tham khảo: việc tham chiếu của đơn có quay lại trong sao kê là giả định, chưa có số liệu để so sánh chi phí.',
    en: 'VPBank is shown as a reference only: that the order reference returns in the statement is an assumption, so no cost comparison is ranked.',
  },
  comparison: [
    figure({ vi: 'Phí QR VPBank (chưa gồm VAT)', en: 'VPBank QR fee (excl. VAT)' }, { status: 'PUBLISHED', valueBps: 30, excludesVat: true }),
    figure({ vi: 'Tham chiếu của đơn quay lại trong sao kê', en: 'Order reference returns in the statement' }, { status: 'ASSUMPTION' }),
  ],
}

function verdicts(): ChannelVerdict[] {
  const [first, second] = fixtureMerchants[0]?.channels ?? []
  const base = { provider: null, rule: 'KEEP_SOUND', summary: '', movedProviders: [], addMethod: null, providers: [], alternativeProvider: null }
  return [
    {
      ...base,
      channel: first ?? 'WEBSITE',
      verdict: 'KEEP',
      reason: { vi: 'Giữ kênh này: tiền về đúng hạn và phí đúng hợp đồng.', en: 'Keep this channel: money arrives on time and fees match the contract.' },
      evidence,
      vpbank: vpbankBlock,
      vpbankBlocks: [vpbankBlock],
      providers: [
        { provider: 'PAYGATE_ONE', method: null, measures: null, providerSettledOrders: 18, providerLowVolume: false, attributableExceptions: 2, attributableOwedVnd: 369_000, counterpartyRisk: false, ordersPerPayout: null },
        { provider: 'WALLET_TWO', method: null, measures: null, providerSettledOrders: 7, providerLowVolume: true, attributableExceptions: 0, attributableOwedVnd: 0, counterpartyRisk: true, ordersPerPayout: null },
      ],
    },
    {
      ...base,
      channel: second ?? 'MOBILE_APP',
      rule: 'NOT_ENOUGH_DATA_LOW_VOLUME',
      verdict: 'NOT_ENOUGH_DATA',
      reason: { vi: 'Chưa đủ đơn để kết luận cho kênh này.', en: 'Too few orders to conclude for this channel.' },
      evidence: [],
      vpbank: null,
      vpbankBlocks: [],
    },
  ]
}

export function fixtureRecommendation(merchantId: string): Recommendation {
  return {
    merchantId,
    source: 'DETERMINISTIC',
    inputHash: 'fixtures-0',
    generatedAt: `${fixtureMeta.cutoffDate}T09:00:00+07:00`,
    verdicts: verdicts(),
    merchantVerdicts: [
      {
        channel: 'ALL',
        provider: null,
        verdict: 'ADD',
        rule: 'ADD_SEPARATE_BUSINESS_ACCOUNT',
        summary: '',
        reason: { vi: 'Tách riêng một tài khoản cho hoạt động kinh doanh để đối soát dễ hơn.', en: 'Keep a separate account for the business to make reconciliation easier.' },
        evidence: [],
        vpbank: null,
        movedProviders: [],
        addMethod: 'SEPARATE_BUSINESS_ACCOUNT',
        providers: [],
        vpbankBlocks: [],
      },
      {
        channel: 'ALL',
        provider: null,
        verdict: 'ADD',
        rule: 'ADD_PER_ORDER_QR_FOR_UNTIED_CREDITS',
        summary: '',
        reason: {
          vi: 'Thêm mã QR hoặc tài khoản định danh riêng cho từng đơn, cố định số tiền và mã đơn. Trong kỳ có 4 khoản ghi có từ khách, tổng 4.930.000 ₫, không gắn được vào đơn nào theo số tiền và ngày. Đổi lại, khách phải quét mã hoặc chuyển đúng vào tài khoản của từng đơn thay vì tài khoản chung; mã QR của VPBank có phí công bố, còn phí tài khoản định danh chưa có trong biểu phí tham chiếu. Việc tham chiếu của đơn có quay lại trong sao kê và việc khách chấp nhận cách trả này là giả định.',
          en: "Add a QR code or a dedicated account per order, fixing the amount and the order reference. This period 4 transfers from customers, 4,930,000 VND in all, could not be applied to any order by amount and date. The trade-off is that buyers must scan the code or pay into that order's own account instead of the shared one; VPBank's QR carries a published fee, while a dedicated account's fee is not in the reference schedule. That the order reference returns in the statement and that buyers will pay this way are assumptions.",
        },
        evidence: [
          figure({ vi: 'Khoản ghi có chưa gắn được đơn', en: 'Customer credits tied to no order' }, { valueCount: 4 }),
          figure({ vi: 'Số tiền ghi có chưa gắn được đơn', en: 'Amount of credits tied to no order' }, { valueVnd: 4_930_000 }),
        ],
        vpbank: perOrderQrBlock,
        movedProviders: [],
        addMethod: 'DYNAMIC_QR_PER_ORDER',
        providers: [],
        vpbankBlocks: [perOrderQrBlock],
      },
    ],
  }
}

/** The purposes of one merchant: a merchant that shares with the bank has granted the advisory purpose. */
export function fixtureConsents(merchantId: string): Consent[] {
  const shared = fixtureMerchants.find((m) => m.merchantId === merchantId)?.sharedWithBank === true
  const granted: Consent = {
    merchantId,
    purpose: 'BANK_ADVISORY',
    status: 'GRANTED',
    userId: FIXTURE_IDS.ownerUserId,
    textVersion: 'fixtures-0',
    recordedAt: '2026-12-05T10:30:00+07:00',
  }
  const none = (purpose: Consent['purpose']): Consent => ({ merchantId, purpose, status: 'NOT_ASKED', userId: null, textVersion: null, recordedAt: null })
  return [shared ? granted : none('BANK_ADVISORY'), none('FINANCING_PRECHECK')]
}

/** The summary of a merchant, or null when it has not shared. */
export function fixtureBankSummary(merchantId: string): BankMerchantSummary | null {
  const merchant = fixtureMerchants.find((m) => m.merchantId === merchantId)
  const consent = fixtureConsents(merchantId)[0]
  if (!merchant || !consent || consent.status !== 'GRANTED') return null
  const { priorities: _priorities, ...totals } = fixtureOverview(merchantId)
  void _priorities
  return { merchant, consent, totals, recommendation: { ...fixtureRecommendation(merchantId), merchantVerdicts: [] } }
}
