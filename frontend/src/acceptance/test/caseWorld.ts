// An invented merchant whose orders cover every state of the case screen, the work list, On the way and Proposals.
// Every id, name and figure here is made up for these tests.
import {
  MERCHANT_A,
  findingIdOf,
  investigationIdOf,
  makeAudit,
  makeFinding,
  makeInvestigation,
  makeOrder,
  makeProposal,
  makeWorld,
  orderIdOf,
  proposalIdOf,
  type Detail,
  type Finding,
  type FakeHypothesis,
  type FakeReference,
  type Proposal,
  type World,
} from './contractApi'

export const OWNER_ID = 'T-USR-OWNER'
export const ACCOUNTANT_ID = 'T-USR-ACCT'
export const SECOND_ID = 'T-USR-SECOND'
export const BANK_ID = 'T-USR-BANK'
export const BANK_AT_MERCHANT_ID = 'T-USR-BANKM'
export const OWNER_NAME = 'Test Owner One'
export const ACCOUNTANT_NAME = 'Test Accountant Two'
export const SECOND_NAME = 'Test Second Three'

/** Order numbers of the situations; the order code is `T-ORD-` and the number padded to four digits. */
export const N = {
  loss: 801, // LOSS, past the deadline, proposal PROPOSED, LIVE investigation, journal lines, reference date
  noInvestigation: 802,
  running: 803,
  failed: 804,
  rulesOnly: 805,
  watching: 806,
  watchingNoDate: 807,
  pairA: 808,
  pairB: 809,
  needsDetermination: 810,
  approved: 811,
  exported: 812,
  awaitingSecond: 813,
  rejected: 814,
  excess: 815,
  books: 816,
  blank: 817,
  awaitingAgree: 818,
  awaitingDisagree: 819,
  insideWindowDelay: 820,
  twoStepLoss: 821, // PROPOSED, two approvals needed, nobody has approved
  lossNothingReceived: 822, // LOSS, nothing received, past its window
  matched: 823, // no difference, past its window
  projection: 824, // LOSS whose figures rest on a projection
} as const
export const code = orderIdOf
export const BASE = `/merchants/${MERCHANT_A}`
export const casePath = (n: number, tab?: string) => `${BASE}/orders/${code(n)}${tab ? `?tab=${tab}` : ''}`

export const ENGINE_META = {
  dataSource: 'ENGINE',
  aiAvailable: false,
  cutoffDate: '2026-12-10',
  availability: {
    orders: 'REAL',
    findings: 'REAL',
    proposals: 'REAL',
    consents: 'REAL',
    auditEvents: 'REAL',
    overview: 'REAL',
    measures: 'REAL',
    recommendation: 'REAL',
    investigations: 'REAL',
    bankSummary: 'REAL',
    rootCauses: 'REAL',
    writesStored: true,
  },
}
export const SAMPLE_META = { ...ENGINE_META, dataSource: 'SAMPLE', availability: { ...ENGINE_META.availability, writesStored: false } }

const ref = (reference: string, valueType: string, value: FakeReference['value'], field: string): FakeReference => {
  const recordId = reference.slice(0, reference.indexOf('.'))
  return { reference, recordId, table: 't', field, value, valueType, labels: [], isDerived: false, isNamedByField: false, subjectIds: [] }
}

function lossOrder(n: number, overrides: Partial<Detail> = {}): Detail {
  return makeOrder(n, {
    channel: 'CH_ODD',
    provider: 'PV_THREE',
    differenceType: 'LOSS',
    rootCause: 'T_CAUSE_ALPHA',
    isException: true,
    orderTime: '2026-09-02T11:05:28+07:00',
    clockStartedAt: '2026-09-02T11:05:28+07:00',
    baseDay: '2026-09-03',
    baseDayMovedByCutoff: false,
    baseDayMovedByNonBusinessDay: true,
    cutoffHour: 17,
    slaBusinessDays: 7,
    expectedPayoutDate: '2026-09-14',
    graceEnds: '2026-09-15',
    insideWindow: false,
    contractId: `T-CON-${n}`,
    contractualNetVnd: 418_460,
    exposureVnd: 400_000,
    fees: { processingFeeVnd: 17_540, commissionVnd: 0, payoutDeductionVnd: 0 },
    moneyPosition: { entitlementVnd: 418_460, basis: 'CONTRACTUAL_NET', moneyReceivedVnd: 18_460, exposureVnd: 400_000, labels: [] },
    evidence: [
      { kind: 'ORDER', recordId: code(n), occurredAt: '2026-09-02T11:05:28+07:00', amountVnd: null },
      { kind: 'PAYMENT', recordId: `T-PAY-${n}`, occurredAt: null, amountVnd: 436_000 },
      { kind: 'SHIPMENT', recordId: `T-SHP-${n}`, occurredAt: null, amountVnd: null },
    ],
    ...overrides,
  })
}

const links = (n: number, finding: Finding | null, proposal: Proposal | null, investigationId: string | null, status = 'COMPLETED', source = 'LIVE') => ({
  findings: finding ? [finding] : [],
  proposal: proposal ? { proposalId: proposal.proposalId, state: proposal.state } : null,
  latestInvestigation: investigationId ? { investigationId, orderId: code(n), status, source, reused: false } : null,
})

const approval = (userId: string, name: string, role: string, decision: 'APPROVE' | 'REJECT', note: string | null) => ({
  userId,
  displayName: name,
  decision,
  decidedAt: '2026-12-09T14:20:00+07:00',
  role,
  note,
})

export const HYPOTHESES: FakeHypothesis[] = [
  {
    cause: 'T_CAUSE_ALPHA',
    status: 'SUPPORTED',
    statement: { vi: 'Giả thuyết thử nghiệm một.', en: 'Test hypothesis one.' },
    evidenceFor: [`T-SHP-${N.loss}.cod_amount_vnd`, `${code(N.loss)}.order_id`],
    evidenceAgainst: [],
  },
  {
    cause: 'T_CAUSE_GAMMA',
    status: 'REJECTED',
    statement: { vi: 'Giả thuyết thử nghiệm hai.', en: 'Test hypothesis two.' },
    evidenceFor: [],
    evidenceAgainst: [`${code(N.loss)}.delivered_at`],
  },
]
export const LIVE_REFERENCES: FakeReference[] = [
  ref(`${code(N.loss)}.order_id`, 'id', code(N.loss), 'order_id'),
  ref(`${code(N.loss)}.delivered_at`, 'datetime', '2026-09-03T15:05:28+07:00', 'delivered_at'),
  ref(`${code(N.loss)}.delivery_day`, 'date', '2026-09-03', 'delivery_day'),
  ref(`T-SHP-${N.loss}.cod_amount_vnd`, 'vnd', 436_000, 'cod_amount_vnd'),
  ref(`T-SHP-${N.loss}.is_cod`, 'bool', true, 'is_cod'),
  ref(`T-SHP-${N.loss}.remittance_status`, 'string', 'PENDING_TEST', 'remittance_status'),
]
export const EXPLANATION = {
  vi: `Đơn {{${code(N.loss)}.order_id}} giao ngày {{${code(N.loss)}.delivery_day}} lúc {{${code(N.loss)}.delivered_at}}; hãng thu hộ {{T-SHP-${N.loss}.cod_amount_vnd}}; thu hộ: {{T-SHP-${N.loss}.is_cod}}; trạng thái {{T-SHP-${N.loss}.remittance_status}}; thiếu {{T-NOWHERE.field}}.`,
  en: `Order {{${code(N.loss)}.order_id}} was delivered on {{${code(N.loss)}.delivery_day}} at {{${code(N.loss)}.delivered_at}}; carrier collected {{T-SHP-${N.loss}.cod_amount_vnd}}; collected: {{T-SHP-${N.loss}.is_cod}}; status {{T-SHP-${N.loss}.remittance_status}}; lacks {{T-NOWHERE.field}}.`,
}

export function buildCaseWorld(metaOverrides: Record<string, unknown> = ENGINE_META): World {
  const world = makeWorld({}, metaOverrides)
  world.users = [
    { userId: OWNER_ID, displayName: OWNER_NAME, role: 'MERCHANT_OWNER', merchantId: MERCHANT_A },
    { userId: ACCOUNTANT_ID, displayName: ACCOUNTANT_NAME, role: 'MERCHANT_ACCOUNTANT', merchantId: MERCHANT_A },
    { userId: SECOND_ID, displayName: SECOND_NAME, role: 'SECOND_APPROVER', merchantId: MERCHANT_A },
    { userId: BANK_ID, displayName: 'Test Bank Officer', role: 'BANK_STAFF', merchantId: null },
    { userId: BANK_AT_MERCHANT_ID, displayName: 'Test Bank At Merchant', role: 'BANK_STAFF', merchantId: MERCHANT_A },
  ]

  const orders: Detail[] = []
  const findings: Finding[] = []
  const proposals: Proposal[] = []

  // 801: the reference case
  {
    const f = makeFinding(N.loss, { differenceType: 'LOSS', exposureVnd: 400_000, priority: 'MEDIUM' })
    const p = makeProposal(N.loss, {
      components: ['CLAIM'],
      recipientKind: 'CARRIER',
      recipientRef: 'PV_THREE',
      ownerTeam: 'carrier_ops_test',
      actionAmountVnd: 407_070,
      explanation: 'EXPLANATION-ENGLISH-ONLY-MARKER',
      draft: { vi: 'Dòng một của bản nháp\nDòng hai của bản nháp', en: 'Draft line one\nDraft line two' },
      journalLines: [
        { account: '642', debitVnd: 31_000, creditVnd: 0, orderId: code(N.loss) },
        { account: '112', debitVnd: 900_000, creditVnd: 0, orderId: code(N.loss) },
        { account: '3387', debitVnd: 0, creditVnd: 931_000, orderId: code(N.loss) },
      ],
      referenceDates: [{ kind: 'LEGAL_COMPLAINT_UNTIL', date: '2026-11-13', isLegal: true, source: 'SOURCE-ENGLISH-ONLY-MARKER' }],
    })
    findings.push(f)
    proposals.push(p)
    orders.push(lossOrder(N.loss, links(N.loss, f, p, investigationIdOf(N.loss))))
    world.investigations[investigationIdOf(N.loss)] = makeInvestigation(N.loss, {
      agreement: 'AGREE',
      references: LIVE_REFERENCES,
      result: {
        rootCause: 'T_CAUSE_ALPHA',
        confidence: 'HIGH',
        summary: 'summary',
        explanation: EXPLANATION,
        hypotheses: HYPOTHESES,
        conclusionUnderAllHypotheses: { vi: `Kết luận thử nghiệm dưới mọi giả thuyết {{T-SHP-${N.loss}.cod_amount_vnd}}.`, en: `Test conclusion under all hypotheses {{T-SHP-${N.loss}.cod_amount_vnd}}.` },
      },
      checkReport: [
        { rule: 'C1', passed: true, message: null, outcome: 'PASSED' },
        { rule: 'C2', passed: false, message: null, outcome: 'FIRED' },
        { rule: 'C3', passed: true, message: null, outcome: 'NOT_APPLICABLE' },
      ],
    })
    world.audit.push(
      makeAudit(1, 'INVESTIGATION', investigationIdOf(N.loss), 'INVESTIGATION_COMPLETED', { name: 'Actor One', role: null }),
      makeAudit(2, 'INVESTIGATION', investigationIdOf(N.loss), 'AGREEMENT_COMPUTED', { name: 'Actor Two', role: null }),
      makeAudit(3, 'FINDING', findingIdOf(N.loss), 'DETERMINATION_RECORDED', { name: 'Actor Three', role: 'MERCHANT_OWNER' }),
      makeAudit(4, 'PROPOSAL', proposalIdOf(N.loss), 'PROPOSAL_CREATED', { name: 'Actor Four', role: null }),
      makeAudit(5, 'PROPOSAL', proposalIdOf(N.loss), 'APPROVAL_GRANTED', { name: 'Actor Five', role: 'MERCHANT_ACCOUNTANT' }),
      makeAudit(6, 'FINDING', findingIdOf(N.loss), 'DETERMINATION_RECORDED', { name: 'Actor Six', role: 'MERCHANT_OWNER' }),
      makeAudit(7, 'PROPOSAL', proposalIdOf(N.noInvestigation), 'PROPOSAL_CREATED', { name: 'Actor Elsewhere', role: null }),
    )
  }

  // 802: a proposal and no investigation
  {
    const f = makeFinding(N.noInvestigation)
    const p = makeProposal(N.noInvestigation)
    findings.push(f)
    proposals.push(p)
    orders.push(lossOrder(N.noInvestigation, links(N.noInvestigation, f, p, null)))
  }
  // 803 RUNNING, 804 FAILED, 805 DETERMINISTIC
  orders.push(lossOrder(N.running, links(N.running, null, null, investigationIdOf(N.running), 'RUNNING')))
  world.investigations[investigationIdOf(N.running)] = makeInvestigation(N.running, { status: 'RUNNING', completedAt: null, result: null, agreement: 'NOT_COMPARED', modelServed: null })
  orders.push(lossOrder(N.failed, links(N.failed, null, null, investigationIdOf(N.failed), 'FAILED')))
  world.investigations[investigationIdOf(N.failed)] = makeInvestigation(N.failed, { status: 'FAILED', result: null, agreement: 'NOT_COMPARED', modelServed: null })
  orders.push(lossOrder(N.rulesOnly, links(N.rulesOnly, null, null, investigationIdOf(N.rulesOnly), 'COMPLETED', 'DETERMINISTIC')))
  world.investigations[investigationIdOf(N.rulesOnly)] = makeInvestigation(N.rulesOnly, {
    source: 'DETERMINISTIC',
    modelServed: null,
    agreement: 'NOT_COMPARED',
    result: { rootCause: 'T_CAUSE_ALPHA', confidence: 'MEDIUM', summary: 's', explanation: { vi: 'Giải thích chỉ của bộ quy tắc.', en: 'Rules-only explanation.' }, hypotheses: [], conclusionUnderAllHypotheses: null },
  })

  // 806, 807: waiting
  for (const [n, waiting] of [
    [N.watching, { stillDueVnd: 120_990, recheckDate: '2026-12-12', noRecheckReason: null }],
    [N.watchingNoDate, { stillDueVnd: 55_500, recheckDate: null, noRecheckReason: 'AWAITING_DELIVERY' }],
  ] as const) {
    const f = makeFinding(n, { state: 'WATCHING', differenceType: 'DELAY', exposureVnd: 0, proposalId: null, waiting: { ...waiting }, priority: 'LOW' })
    findings.push(f)
    orders.push(
      lossOrder(n, {
        ...links(n, f, null, null),
        differenceType: 'DELAY',
        rootCause: 'T_CAUSE_GAMMA',
        isException: false,
        insideWindow: true,
        expectedPayoutDate: '2026-12-09',
        graceEnds: '2026-12-11',
        exposureVnd: 0,
        moneyPosition: { entitlementVnd: waiting.stillDueVnd, basis: 'CONTRACTUAL_NET', moneyReceivedVnd: 0, exposureVnd: 0, labels: [] },
      }),
    )
  }

  // 808 and 809: a pair
  {
    const f = makeFinding(N.pairA, {
      state: 'AWAITING_DETERMINATION',
      tie: 'CONFLICTING',
      linkConflict: { paymentId: 'T-PAY-PAIR', gatewayOrderId: code(N.pairB), omsOrderId: code(N.pairA) },
      relatedOrderIds: [code(N.pairB)],
      labels: ['CONFLICTING_EVIDENCE'],
      exposureVnd: 1_918_000,
      proposalId: null,
      needsPerson: true,
      rootCause: 'T_CAUSE_GAMMA',
    })
    findings.push(f)
    const inv = investigationIdOf(N.pairA)
    world.investigations[inv] = makeInvestigation(N.pairA, {
      agreement: 'AGREE',
      references: [],
      result: {
        rootCause: 'T_CAUSE_GAMMA',
        confidence: 'MEDIUM',
        summary: 's',
        explanation: { vi: 'Hai liên kết đều có thể đúng.', en: 'Both links may be right.' },
        hypotheses: [
          { cause: 'T_CAUSE_GAMMA', status: 'UNRESOLVED', statement: { vi: 'Liên kết của cổng đúng.', en: 'The gateway link is right.' }, evidenceFor: [], evidenceAgainst: [] },
          { cause: 'T_CAUSE_GAMMA', status: 'UNRESOLVED', statement: { vi: 'Liên kết của hệ thống bán hàng đúng.', en: 'The sales-system link is right.' }, evidenceFor: [], evidenceAgainst: [] },
        ],
        conclusionUnderAllHypotheses: { vi: 'Dù liên kết nào đúng, chưa gửi gì cho khách.', en: 'Whichever link is right, nothing was sent to a customer.' },
      },
    })
    orders.push(
      lossOrder(N.pairA, {
        ...links(N.pairA, f, null, inv),
        provider: null,
        channel: 'CH_ODD',
        contractId: null,
        fees: null,
        blankReason: 'NO_PAYMENT',
        contractualNetVnd: null,
        expectedPayoutDate: null,
        graceEnds: null,
        insideWindow: null,
        baseDay: null,
        exposureVnd: 1_918_000,
        labels: ['CONFLICTING_EVIDENCE'],
        relatedOrderIds: [code(N.pairB)],
        moneyPosition: { entitlementVnd: 1_918_000, basis: 'CUSTOMER_PAYABLE', moneyReceivedVnd: 0, exposureVnd: 1_918_000, labels: ['CONFLICTING_EVIDENCE'] },
      }),
      lossOrder(N.pairB, {
        ...links(N.pairB, f, null, inv),
        differenceType: 'BOOKKEEPING',
        provider: 'PV_PAIR',
        channel: 'CH_EVEN',
        exposureVnd: 0,
        contractualNetVnd: 1_889_230,
        labels: ['CONFLICTING_EVIDENCE'],
        relatedOrderIds: [code(N.pairA)],
        moneyPosition: { entitlementVnd: 1_889_230, basis: 'CONTRACTUAL_NET', moneyReceivedVnd: 1_889_230, exposureVnd: 0, labels: ['CONFLICTING_EVIDENCE'] },
      }),
    )
  }

  // 810: a proposal that needs a determination
  {
    const f = makeFinding(N.needsDetermination, { state: 'AWAITING_DETERMINATION', tie: 'CONFLICTING', needsPerson: true })
    const p = makeProposal(N.needsDetermination, { state: 'NEEDS_DETERMINATION' })
    findings.push(f)
    proposals.push(p)
    orders.push(lossOrder(N.needsDetermination, links(N.needsDetermination, f, p, null)))
  }

  // 811 APPROVED, 812 EXPORTED, 813 AWAITING_SECOND, 814 REJECTED, 821 PROPOSED with two approvals needed
  for (const [n, state, given, required] of [
    [N.approved, 'APPROVED', [approval(ACCOUNTANT_ID, ACCOUNTANT_NAME, 'MERCHANT_ACCOUNTANT', 'APPROVE', null)], 1],
    [N.exported, 'EXPORTED', [approval(ACCOUNTANT_ID, ACCOUNTANT_NAME, 'MERCHANT_ACCOUNTANT', 'APPROVE', null)], 1],
    [N.awaitingSecond, 'AWAITING_SECOND', [approval(OWNER_ID, OWNER_NAME, 'MERCHANT_OWNER', 'APPROVE', 'Ghi chú thử nghiệm')], 2],
    [N.rejected, 'REJECTED', [approval(ACCOUNTANT_ID, ACCOUNTANT_NAME, 'MERCHANT_ACCOUNTANT', 'REJECT', 'Lý do từ chối thử nghiệm')], 1],
    [N.twoStepLoss, 'PROPOSED', [], 2],
  ] as const) {
    const f = makeFinding(n)
    const p = makeProposal(n, { state, approvalsGiven: [...given], approvalsRequired: required, changesBooks: required === 2, approvalRule: required === 2 ? 'CHANGES_BOOKS' : 'SINGLE_APPROVAL' })
    findings.push(f)
    proposals.push(p)
    orders.push(lossOrder(n, links(n, f, p, null)))
  }

  // 815 a customer's money, 816 a book gap
  {
    const f = makeFinding(N.excess, { differenceType: 'EXCESS', exposureVnd: -922_807 })
    const p = makeProposal(N.excess, { components: ['REFUND_CUSTOMER', 'BOOK_CORRECTION'], recipientKind: 'CUSTOMER', recipientRef: null, actionAmountVnd: 931_000, changesBooks: true, approvalsRequired: 2, approvalRule: 'CHANGES_BOOKS' })
    findings.push(f)
    proposals.push(p)
    orders.push(
      lossOrder(N.excess, {
        ...links(N.excess, f, p, null),
        differenceType: 'EXCESS',
        exposureVnd: -922_807,
        contractualNetVnd: 922_807,
        moneyPosition: { entitlementVnd: 922_807, basis: 'CONTRACTUAL_NET', moneyReceivedVnd: 1_845_614, exposureVnd: -922_807, labels: [] },
      }),
    )
    const fb = makeFinding(N.books, { differenceType: 'BOOKKEEPING', exposureVnd: 0, bookGapVnd: 6_712, rootCause: 'T_CAUSE_GAMMA' })
    const pb = makeProposal(N.books, { components: ['BOOK_CORRECTION'], recipientKind: 'INTERNAL', recipientRef: null, actionAmountVnd: 6_712, changesBooks: true, approvalsRequired: 2, approvalRule: 'CHANGES_BOOKS' })
    findings.push(fb)
    proposals.push(pb)
    orders.push(
      lossOrder(N.books, {
        ...links(N.books, fb, pb, null),
        differenceType: 'BOOKKEEPING',
        isException: true,
        exposureVnd: 0,
        contractualNetVnd: 1_652_830,
        moneyPosition: { entitlementVnd: 1_652_830, basis: 'CONTRACTUAL_NET', moneyReceivedVnd: 1_652_830, exposureVnd: 0, labels: [] },
      }),
    )
  }

  // 817: nothing known about the dates, the contract or the money
  orders.push(
    lossOrder(N.blank, {
      differenceType: null,
      rootCause: null,
      isException: null,
      provider: null,
      blankReason: 'NO_PAYMENT',
      clockStartedAt: null,
      baseDay: null,
      baseDayMovedByCutoff: null,
      baseDayMovedByNonBusinessDay: null,
      cutoffHour: null,
      slaBusinessDays: null,
      expectedPayoutDate: null,
      graceEnds: null,
      insideWindow: null,
      contractId: null,
      contractualNetVnd: null,
      exposureVnd: null,
      fees: null,
      moneyPosition: null,
      evidence: [],
    }),
  )

  // 818, 819: a finding that awaits a decision, no pair
  for (const [n, agreement] of [
    [N.awaitingAgree, 'AGREE'],
    [N.awaitingDisagree, 'DISAGREE'],
  ] as const) {
    const f = makeFinding(n, { state: 'AWAITING_DETERMINATION', proposalId: null, needsPerson: true, tie: 'NONE' })
    findings.push(f)
    world.investigations[investigationIdOf(n)] = makeInvestigation(n, { agreement })
    orders.push(lossOrder(n, links(n, f, null, investigationIdOf(n))))
  }

  // 820: a delay still inside its window, with a conclusion of its own
  orders.push(lossOrder(N.insideWindowDelay, { differenceType: 'DELAY', insideWindow: true, isException: false, exposureVnd: 0, expectedPayoutDate: '2026-12-09', graceEnds: '2026-12-11' }))

  // 822: nothing has come; 823: matched in full; 824: a projection
  orders.push(
    lossOrder(N.lossNothingReceived, {
      exposureVnd: 418_460,
      moneyPosition: { entitlementVnd: 418_460, basis: 'CONTRACTUAL_NET', moneyReceivedVnd: 0, exposureVnd: 418_460, labels: [] },
    }),
    lossOrder(N.matched, {
      differenceType: 'NONE',
      rootCause: null,
      isException: false,
      exposureVnd: 0,
      moneyPosition: { entitlementVnd: 418_460, basis: 'CONTRACTUAL_NET', moneyReceivedVnd: 418_460, exposureVnd: 0, labels: [] },
    }),
  )
  {
    const f = makeFinding(N.projection, { state: 'OPEN', proposalId: null, labels: ['PROJECTION'], exposureVnd: 400_000 })
    findings.push(f)
    orders.push(
      lossOrder(N.projection, {
        ...links(N.projection, f, null, null),
        labels: ['PROJECTION'],
        moneyPosition: { entitlementVnd: 418_460, basis: 'CONTRACTUAL_NET', moneyReceivedVnd: 18_460, exposureVnd: 400_000, labels: ['PROJECTION'] },
      }),
    )
  }

  world.orders[MERCHANT_A] = [...Array.from({ length: 5 }, (_, i) => makeOrder(i + 1)), ...orders]
  world.findings[MERCHANT_A] = findings
  world.proposals[MERCHANT_A] = proposals
  return world
}
