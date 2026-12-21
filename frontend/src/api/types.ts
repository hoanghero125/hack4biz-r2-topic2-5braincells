// Names the front end uses for the API's types. Every shape comes from `./schema`, which is generated
// from docs/api/openapi.json (`npm run gen:api`); nothing here repeats the contract by hand.
import type { components, operations } from './schema'

type Schemas = components['schemas']

export type ActionComponent = Schemas['ActionComponent']
export type BlankReason = Schemas['BlankReason']
export type DemoUser = Schemas['DemoUser']
export type DemoUserList = Schemas['DemoUserList']
export type DifferenceType = Schemas['DifferenceType']
export type ErrorCode = Schemas['ErrorCode']
export type ErrorResponse = Schemas['ErrorResponse']
export type ExposureBreakdown = Schemas['ExposureBreakdown']
export type FeeBreakdown = Schemas['FeeBreakdown']
export type Finding = Schemas['Finding']
export type FindingPage = Schemas['FindingPage']
export type Label = Schemas['LabelCode']
export type MeasureRow = Schemas['MeasureRow']
export type MeasureSheet = Schemas['MeasureSheet']
export type Merchant = Schemas['MerchantRef']
export type MerchantList = Schemas['MerchantList']
export type MerchantOverview = Schemas['MerchantOverview']
export type Meta = Schemas['Meta']
export type OrderDetail = Schemas['OrderDetail']
export type OrderSummary = Schemas['OrderSummary']
export type OrderSummaryPage = Schemas['OrderSummaryPage']
export type Pagination = Schemas['Pagination']
export type Pile = Schemas['Pile']
export type Proposal = Schemas['Proposal']
export type ProposalPage = Schemas['ProposalPage']
export type Agreement = Schemas['Agreement']
export type ApprovalRecord = Schemas['ApprovalRecord']
export type ApprovalRequest = Schemas['ApprovalRequest']
export type ApprovalResult = Schemas['ApprovalResult']
export type AuditEvent = Schemas['AuditEvent']
export type AuditEventPage = Schemas['AuditEventPage']
export type AuditEventType = Schemas['AuditEventType']
export type DeterminationAnswer = Schemas['DeterminationAnswer']
export type DeterminationRequest = Schemas['DeterminationRequest']
export type DeterminationResult = Schemas['DeterminationResult']
export type EvidenceKind = Schemas['EvidenceKind']
export type ExportPack = Schemas['ExportPack']
export type Investigation = Schemas['Investigation']
export type InvestigationHypothesis = Schemas['InvestigationHypothesis']
export type InvestigationReference = Schemas['InvestigationReference']
export type ReferenceDate = Schemas['ReferenceDate']
export type ReferenceDateKind = Schemas['ReferenceDateKind']
export type Priority = Schemas['Priority']
export type Confidence = Schemas['Confidence']
export type RuleOutcome = Schemas['RuleOutcome']
export type HypothesisStatus = Schemas['HypothesisStatus']
export type ProposalState = Schemas['ProposalState']
export type FindingState = Schemas['FindingState']
export type NoRecheckReason = Schemas['NoRecheckReason']
export type ActorKind = Schemas['ActorKind']
export type Rate = Schemas['Rate']
export type Role = Schemas['UserRole']
export type RootCause = Schemas['RootCause']
export type RootCauseList = Schemas['RootCauseList']
export type SortOrder = Schemas['SortOrder']

export type OrdersQuery = NonNullable<
  operations['list_orders_api_merchants__merchantId__orders_get']['parameters']['query']
>
export type OrderSortBy = NonNullable<OrdersQuery['sortBy']>

export type FindingsQuery = NonNullable<
  operations['list_findings_api_merchants__merchantId__findings_get']['parameters']['query']
>
export type ProposalsQuery = NonNullable<
  operations['list_proposals_api_merchants__merchantId__proposals_get']['parameters']['query']
>
export type AuditEventsQuery = NonNullable<
  operations['list_audit_events_api_merchants__merchantId__audit_events_get']['parameters']['query']
>
export type MeasureGroupBy = NonNullable<
  operations['get_measures_api_merchants__merchantId__measures_get']['parameters']['query']
>['groupBy']

// Channel advice, consent and the bank summary.
export type AddMethod = Schemas['AddMethod']
export type BankMerchantSummary = Schemas['BankMerchantSummary']
export type ChannelVerdict = Schemas['ChannelVerdict']
export type Consent = Schemas['Consent']
export type ConsentList = Schemas['ConsentList']
export type ConsentPurpose = Schemas['ConsentPurpose']
export type ConsentRequest = Schemas['ConsentRequest']
export type ConsentStatus = Schemas['ConsentStatus']
export type CoveredType = Schemas['CoveredType']
export type Figure = Schemas['Figure']
export type FigureStatus = Schemas['FigureStatus']
export type NotRankedReason = Schemas['NotRankedReason']
export type OverviewTotals = Schemas['OverviewTotals']
export type ProviderFacts = Schemas['ProviderFacts']
export type Recommendation = Schemas['Recommendation']
export type Verdict = Schemas['Verdict']
export type VpbankBlock = Schemas['VpbankBlock']
export type VpbankFit = Schemas['VpbankFit']
export type VpbankRanking = Schemas['VpbankRanking']

// Credits on the bank statement that no order is tied to, and the books that show money with no credit behind it.
export type BookedWithoutCredit = Schemas['BookedWithoutCredit']
export type BookedWithoutCreditList = Schemas['BookedWithoutCreditList']
export type CreditDecisionKind = Schemas['CreditDecisionKind']
export type CreditDecisionRequest = Schemas['CreditDecisionRequest']
export type CreditStatus = Schemas['CreditStatus']
export type CreditSuggestion = Schemas['CreditSuggestion']
export type OrderCreditMatch = Schemas['OrderCreditMatch']
export type UnmatchedCredit = Schemas['UnmatchedCredit']
export type UnmatchedCreditPage = Schemas['UnmatchedCreditPage']
export type UnmatchedCreditSummary = Schemas['UnmatchedCreditSummary']
export type CreditsQuery = NonNullable<
  operations['list_unmatched_credits_api_merchants__merchantId__unmatched_credits_get']['parameters']['query']
>
