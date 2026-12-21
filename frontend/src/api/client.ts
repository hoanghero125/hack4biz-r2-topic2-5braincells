import type {
  BankMerchantSummary,
  Consent,
  ConsentList,
  ConsentRequest,
  BookedWithoutCreditList,
  CreditDecisionRequest,
  CreditsQuery,
  UnmatchedCredit,
  UnmatchedCreditPage,
  Recommendation,
  ApprovalRequest,
  ApprovalResult,
  AuditEventPage,
  AuditEventsQuery,
  DemoUser,
  DemoUserList,
  DeterminationRequest,
  DeterminationResult,
  ErrorCode,
  ErrorResponse,
  ExportPack,
  FindingPage,
  FindingsQuery,
  Investigation,
  Proposal,
  MeasureGroupBy,
  MeasureSheet,
  PeriodRevenue,
  MerchantList,
  MerchantOverview,
  Meta,
  OrderDetail,
  OrdersQuery,
  OrderSummaryPage,
  ProposalPage,
  ProposalsQuery,
  ReceivableHolders,
  RootCauseList,
  SentRequest,
  ReplyRequest,
  LegRequest,
  CloseRequest,
  ResubmitRequest,
} from './types'

/** Every code of the contract; a code added to the contract fails the type check until it is listed. */
const KNOWN_ERROR_CODES: Record<ErrorCode, true> = {
  NOT_SIGNED_IN: true,
  FORBIDDEN_MERCHANT: true,
  CONSENT_REQUIRED: true,
  ROLE_NOT_ALLOWED: true,
  NOT_FOUND: true,
  METHOD_NOT_ALLOWED: true,
  INVALID_STATE: true,
  SECOND_APPROVER_MUST_DIFFER: true,
  ALREADY_DECIDED: true,
  BOOKS_NEED_SECOND_PERSON: true,
  STALE_FINDING: true,
  DETERMINATION_REQUIRED: true,
  VALIDATION_ERROR: true,
  INTERNAL: true,
  NOT_AVAILABLE_YET: true,
}

/** Every non-2xx answer, a network failure and an unreadable body end up as this. */
export class ApiError extends Error {
  readonly status: number
  readonly code: ErrorCode
  readonly details: unknown

  constructor(status: number, code: ErrorCode, message: string, details: unknown = null) {
    super(message)
    this.name = 'ApiError'
    this.status = status
    this.code = code
    this.details = details
  }
}

export interface ApiClient {
  getMeta(): Promise<Meta>
  getDemoUsers(): Promise<DemoUserList>
  getSession(): Promise<DemoUser>
  signIn(userId: string): Promise<DemoUser>
  signOut(): Promise<void>
  getMerchants(): Promise<MerchantList>
  getOrders(merchantId: string, query: OrdersQuery): Promise<OrderSummaryPage>
  getOrder(merchantId: string, orderId: string): Promise<OrderDetail>
  getOverview(merchantId: string): Promise<MerchantOverview>
  getFindings(merchantId: string, query: FindingsQuery): Promise<FindingPage>
  getProposals(merchantId: string, query: ProposalsQuery): Promise<ProposalPage>
  getMeasures(merchantId: string, groupBy: MeasureGroupBy): Promise<MeasureSheet>
  /** The receivables grouped by the holder of the money, the overdue split by ageing band. */
  getReceivableHolders(merchantId: string): Promise<ReceivableHolders>
  getPeriodRevenue(merchantId: string): Promise<PeriodRevenue>
  getInvestigation(merchantId: string, investigationId: string): Promise<Investigation>
  getProposal(merchantId: string, proposalId: string): Promise<Proposal>
  getAuditEvents(merchantId: string, query: AuditEventsQuery): Promise<AuditEventPage>
  postApproval(merchantId: string, proposalId: string, body: ApprovalRequest): Promise<ApprovalResult>
  postExport(merchantId: string, proposalId: string): Promise<ExportPack>
  postSent(merchantId: string, proposalId: string, body: SentRequest): Promise<Proposal>
  postReply(merchantId: string, proposalId: string, body: ReplyRequest): Promise<Proposal>
  postLeg(merchantId: string, proposalId: string, body: LegRequest): Promise<Proposal>
  postClose(merchantId: string, proposalId: string, body: CloseRequest): Promise<Proposal>
  postResubmit(merchantId: string, proposalId: string, body: ResubmitRequest): Promise<Proposal>
  postDetermination(merchantId: string, findingId: string, body: DeterminationRequest): Promise<DeterminationResult>
  getRecommendation(merchantId: string): Promise<Recommendation>
  getConsents(merchantId: string): Promise<ConsentList>
  postConsent(merchantId: string, body: ConsentRequest): Promise<Consent>
  getBankSummary(merchantId: string): Promise<BankMerchantSummary>
  getUnmatchedCredits(merchantId: string, query: CreditsQuery): Promise<UnmatchedCreditPage>
  postCreditDecision(merchantId: string, statementLineId: string, body: CreditDecisionRequest): Promise<UnmatchedCredit>
  deleteCreditDecision(merchantId: string, statementLineId: string): Promise<UnmatchedCredit>
  getBooksWithoutCredit(merchantId: string): Promise<BookedWithoutCreditList>
  /** The catalogue of causes; asked once, and asked again only after a failure. */
  getRootCauses(): Promise<RootCauseList>
}

function isErrorBody(value: unknown): value is ErrorResponse {
  if (typeof value !== 'object' || value === null || !('error' in value)) return false
  const error = (value as { error: unknown }).error
  return (
    typeof error === 'object' &&
    error !== null &&
    typeof (error as { code?: unknown }).code === 'string' &&
    typeof (error as { message?: unknown }).message === 'string'
  )
}

const seg = encodeURIComponent

/** `?a=1&b=2` from the defined values of a query object, or an empty string. */
function queryString(query: object): string {
  const params = new URLSearchParams()
  for (const [key, value] of Object.entries(query)) {
    if (value !== undefined && value !== null) params.set(key, String(value))
  }
  const qs = params.toString()
  return qs ? `?${qs}` : ''
}

/** The only module that calls `fetch`. */
export function createApiClient(fetchImpl: typeof fetch = fetch): ApiClient {
  let rootCauses: Promise<RootCauseList> | null = null
  async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
    let response: Response
    try {
      response = await fetchImpl(`/api${path}`, { ...init, credentials: 'same-origin' })
    } catch {
      throw new ApiError(0, 'INTERNAL', 'Network request failed')
    }

    if (response.status === 204) return undefined as T

    const text = await response.text()
    let body: unknown
    try {
      body = JSON.parse(text)
    } catch {
      body = undefined
    }

    if (!response.ok) {
      if (isErrorBody(body)) {
        const { code, message, details } = body.error
        const known = Object.hasOwn(KNOWN_ERROR_CODES, code)
        throw new ApiError(response.status, known ? code : 'INTERNAL', message, details ?? null)
      }
      throw new ApiError(response.status, 'INTERNAL', 'Unexpected response from the server')
    }
    if (body === undefined) {
      throw new ApiError(response.status, 'INTERNAL', 'Unreadable response from the server')
    }
    return body as T
  }

  /** One step of a case after its approval; the answer is the case as the step leaves it. */
  const step = (merchantId: string, proposalId: string, what: string, body: object) =>
    request<Proposal>(`/merchants/${seg(merchantId)}/proposals/${seg(proposalId)}/${what}`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body),
    })

  return {
    getMeta: () => request<Meta>('/meta'),
    getDemoUsers: () => request<DemoUserList>('/demo-users'),
    getSession: () => request<DemoUser>('/session'),
    signIn: (userId) =>
      request<DemoUser>('/session', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ userId }),
      }),
    signOut: () => request<void>('/session', { method: 'DELETE' }),
    getMerchants: () => request<MerchantList>('/merchants'),
    getOrders: (merchantId, query) =>
      request<OrderSummaryPage>(`/merchants/${seg(merchantId)}/orders${queryString(query)}`),
    getOrder: (merchantId, orderId) =>
      request<OrderDetail>(`/merchants/${seg(merchantId)}/orders/${seg(orderId)}`),
    getOverview: (merchantId) => request<MerchantOverview>(`/merchants/${seg(merchantId)}/overview`),
    getFindings: (merchantId, query) =>
      request<FindingPage>(`/merchants/${seg(merchantId)}/findings${queryString(query)}`),
    getProposals: (merchantId, query) =>
      request<ProposalPage>(`/merchants/${seg(merchantId)}/proposals${queryString(query)}`),
    getMeasures: (merchantId, groupBy) =>
      request<MeasureSheet>(`/merchants/${seg(merchantId)}/measures${queryString({ groupBy })}`),
    getReceivableHolders: (merchantId) => request<ReceivableHolders>(`/merchants/${seg(merchantId)}/receivables/holders`),
    getPeriodRevenue: (merchantId) => request<PeriodRevenue>(`/merchants/${seg(merchantId)}/period-revenue`),
    getInvestigation: (merchantId, investigationId) =>
      request<Investigation>(`/merchants/${seg(merchantId)}/investigations/${seg(investigationId)}`),
    getProposal: (merchantId, proposalId) =>
      request<Proposal>(`/merchants/${seg(merchantId)}/proposals/${seg(proposalId)}`),
    getAuditEvents: (merchantId, query) =>
      request<AuditEventPage>(`/merchants/${seg(merchantId)}/audit-events${queryString(query)}`),
    postApproval: (merchantId, proposalId, body) =>
      request<ApprovalResult>(`/merchants/${seg(merchantId)}/proposals/${seg(proposalId)}/approvals`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(body),
      }),
    postExport: (merchantId, proposalId) =>
      request<ExportPack>(`/merchants/${seg(merchantId)}/proposals/${seg(proposalId)}/export`, { method: 'POST' }),
    postSent: (merchantId, proposalId, body) => step(merchantId, proposalId, 'sent', body),
    postReply: (merchantId, proposalId, body) => step(merchantId, proposalId, 'replies', body),
    postLeg: (merchantId, proposalId, body) => step(merchantId, proposalId, 'legs', body),
    postClose: (merchantId, proposalId, body) => step(merchantId, proposalId, 'close', body),
    postResubmit: (merchantId, proposalId, body) => step(merchantId, proposalId, 'resubmit', body),
    postDetermination: (merchantId, findingId, body) =>
      request<DeterminationResult>(`/merchants/${seg(merchantId)}/findings/${seg(findingId)}/determinations`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(body),
      }),
    getRecommendation: (merchantId) => request<Recommendation>(`/merchants/${seg(merchantId)}/recommendation`),
    getConsents: (merchantId) => request<ConsentList>(`/merchants/${seg(merchantId)}/consents`),
    postConsent: (merchantId, body) =>
      request<Consent>(`/merchants/${seg(merchantId)}/consents`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(body),
      }),
    getUnmatchedCredits: (merchantId, query) =>
      request<UnmatchedCreditPage>(`/merchants/${seg(merchantId)}/unmatched-credits${queryString(query)}`),
    postCreditDecision: (merchantId, statementLineId, body) =>
      request<UnmatchedCredit>(`/merchants/${seg(merchantId)}/unmatched-credits/${seg(statementLineId)}/decision`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(body),
      }),
    deleteCreditDecision: (merchantId, statementLineId) =>
      request<UnmatchedCredit>(`/merchants/${seg(merchantId)}/unmatched-credits/${seg(statementLineId)}/decision`, { method: 'DELETE' }),
    getBooksWithoutCredit: (merchantId) => request<BookedWithoutCreditList>(`/merchants/${seg(merchantId)}/books-without-credit`),
    getBankSummary: (merchantId) => request<BankMerchantSummary>(`/bank/merchants/${seg(merchantId)}/summary`),
    getRootCauses: () => {
      rootCauses ??= request<RootCauseList>('/reference/root-causes').catch((e: unknown) => {
        rootCauses = null
        throw e
      })
      return rootCauses
    },
  }
}
