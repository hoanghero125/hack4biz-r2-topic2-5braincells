// Sample data of the case file: the links an exception order carries, its investigation, its proposal and its history.
// Derived from the sample findings and the sample orders, so every figure and every cited value agrees with the overview,
// the work list and the order itself.
import type { AuditEvent, Investigation, OrderDetail, Proposal } from '../types'
import { fixtureOrderDetails } from './data'
import { fixtureFindings, fixtureProposals } from './overviewData'

const investigationIdOf = (findingId: string): string => findingId.replace('FND', 'INV')

/** The order with the links of its finding: money position, evidence, investigation and proposal. Orders without a finding stay as they are. */
export function fixtureCaseOrder(merchantId: string, order: OrderDetail): OrderDetail {
  const finding = fixtureFindings(merchantId).find((f) => f.orderId === order.orderId)
  if (!finding) return order
  const net = order.contractualNetVnd ?? 0
  // The first two orders with a finding are one linked pair: one payment that could belong to either of them.
  const [pairA, pairB] = fixtureFindings(merchantId).flatMap((f) => (f.orderId === null ? [] : [f.orderId]))
  const partner = order.orderId === pairA ? pairB : order.orderId === pairB ? pairA : undefined
  return {
    ...order,
    findings: [finding],
    relatedOrderIds: partner === undefined ? [] : [partner],
    moneyPosition: {
      entitlementVnd: net,
      basis: 'CONTRACTUAL_NET',
      moneyReceivedVnd: net - finding.exposureVnd,
      exposureVnd: finding.exposureVnd,
      labels: partner === undefined ? order.labels : [...new Set([...order.labels, 'CONFLICTING_EVIDENCE' as const])],
    },
    evidence: [
      { kind: 'ORDER', recordId: order.orderId, occurredAt: order.orderTime, amountVnd: null },
      ...(order.capturePaymentId ? [{ kind: 'PAYMENT' as const, recordId: order.capturePaymentId, occurredAt: null, amountVnd: net }] : []),
    ],
    latestInvestigation: {
      investigationId: investigationIdOf(finding.findingId),
      orderId: order.orderId,
      status: 'COMPLETED',
      source: 'LIVE',
      reused: false,
    },
    proposal: finding.proposalId ? { proposalId: finding.proposalId, state: fixtureProposal(merchantId, finding.proposalId)?.state ?? 'PROPOSED' } : null,
  }
}

export function fixtureInvestigation(merchantId: string, investigationId: string): Investigation | null {
  const finding = fixtureFindings(merchantId).find((f) => investigationIdOf(f.findingId) === investigationId)
  if (!finding) return null
  const orderId = finding.orderId ?? ''
  const order = fixtureOrderDetails(merchantId).find((o) => o.orderId === orderId)
  const reference = (field: string, value: string | number, valueType: string) => ({
    reference: `${orderId}.${field}`,
    recordId: orderId,
    table: 'orders',
    field,
    value,
    valueType,
    labels: [],
    isDerived: false,
    isNamedByField: false,
    subjectIds: [],
  })
  return {
    investigationId,
    orderId: finding.orderId ?? '',
    status: 'COMPLETED',
    source: 'LIVE',
    startedAt: '2026-12-10T08:00:00+07:00',
    completedAt: '2026-12-10T08:00:01+07:00',
    steps: [],
    result: {
      rootCause: finding.rootCause,
      confidence: 'MEDIUM',
      summary: 'Sample investigation.',
      explanation: {
        vi: 'Bộ quy tắc so khớp số tiền hợp đồng với tiền thực nhận và thấy chênh lệch này. Đây là dữ liệu mẫu.',
        en: 'The rules compared the contract amount with the money received and found this difference. This is sample data.',
      },
      hypotheses: [
        {
          cause: finding.rootCause,
          status: 'SUPPORTED',
          statement: { vi: 'Số tiền nhận được khác số tiền theo hợp đồng.', en: 'The money received differs from the contract amount.' },
          evidenceFor: [`${orderId}.contractual_net_vnd`, `${orderId}.order_time`],
          evidenceAgainst: [],
        },
        {
          cause: finding.rootCause,
          status: 'REJECTED',
          statement: { vi: 'Tiền vẫn còn trong hạn chi trả của hợp đồng.', en: 'The money is still inside the payout window of the contract.' },
          evidenceFor: [],
          evidenceAgainst: [`${orderId}.expected_payout_date`],
        },
      ],
      conclusionUnderAllHypotheses: null,
    },
    checkReport: Array.from({ length: 11 }, (_, i) => ({
      rule: `C${i + 1}`,
      passed: i !== 3,
      message: null,
      outcome: i === 3 ? ('NOT_APPLICABLE' as const) : ('PASSED' as const),
    })),
    agreement: 'AGREE',
    modelServed: 'sample-model',
    promptVersion: 'fixtures-0',
    usage: null,
    attempts: [],
    references: [
      reference('contractual_net_vnd', order?.contractualNetVnd ?? 0, 'vnd'),
      reference('order_time', order?.orderTime ?? '', 'datetime'),
      reference('expected_payout_date', order?.expectedPayoutDate ?? '', 'date'),
    ],
  }
}

export function fixtureProposal(merchantId: string, proposalId: string): Proposal | null {
  const proposal = fixtureProposals(merchantId).find((p) => p.proposalId === proposalId)
  if (!proposal) return null
  return {
    ...proposal,
    approvalRuleText: { vi: 'Cần một người duyệt.', en: 'One approval is needed.' },
    draft: {
      vi: 'Kính gửi bên nhận,\nChúng tôi đề nghị đối soát khoản tiền của đơn này theo hợp đồng.',
      en: 'Dear recipient,\nWe ask you to reconcile the money of this order under the contract.',
    },
  }
}

/** The events of one subject; the sample data holds the creation of each proposal and the end of each investigation. */
export function fixtureAuditEvents(merchantId: string, subjectId: string): AuditEvent[] {
  const findings = fixtureFindings(merchantId)
  const base = { actorKind: 'SYSTEM' as const, actorId: 'FXT-SYSTEM', actorDisplayName: 'REVIA', actorRole: null, merchantId, payload: {}, previousHash: null, hash: '' }
  const proposed = findings.find((f) => f.proposalId === subjectId)
  const proposal = proposed ? fixtureProposal(merchantId, subjectId) : null
  if (proposal) {
    // Each step a person took on the sample case, in the order it was taken.
    const by = (displayName: string, role: AuditEvent['actorRole']) => ({ actorKind: 'USER' as const, actorId: displayName, actorDisplayName: displayName, actorRole: role })
    const steps: Omit<AuditEvent, 'sequence' | 'merchantId' | 'previousHash' | 'hash' | 'subjectType' | 'subjectId'>[] = [
      { ...base, occurredAt: proposal.createdAt, eventType: 'PROPOSAL_CREATED' },
      ...proposal.approvalsGiven.map((a) => ({ ...base, ...by(a.displayName, a.role ?? null), occurredAt: a.decidedAt, eventType: 'APPROVAL_GRANTED' as const })),
      ...(proposal.sentAt && proposal.sentBy ? [{ ...base, ...by(proposal.sentBy, 'MERCHANT_ACCOUNTANT'), occurredAt: proposal.sentAt, eventType: 'PROPOSAL_SENT' as const }] : []),
      ...(proposal.legs ?? []).flatMap((l) => (l.recordedAt && l.displayName ? [{ ...base, ...by(l.displayName, l.role ?? null), occurredAt: l.recordedAt, eventType: 'LEG_RECORDED' as const }] : [])),
      ...(proposal.replies ?? []).map((r) => ({ ...base, ...by(r.displayName, r.role), occurredAt: r.recordedAt, eventType: 'PARTNER_REPLY_RECORDED' as const })),
    ]
    return steps
      .sort((x, y) => x.occurredAt.localeCompare(y.occurredAt))
      .map((step, i) => ({ ...base, ...step, sequence: i + 2, subjectType: 'PROPOSAL', subjectId }))
  }
  const investigated = findings.find((f) => investigationIdOf(f.findingId) === subjectId)
  if (investigated) {
    return [{ ...base, sequence: 1, occurredAt: '2026-12-10T08:00:01+07:00', eventType: 'INVESTIGATION_COMPLETED', subjectType: 'INVESTIGATION', subjectId }]
  }
  return []
}
