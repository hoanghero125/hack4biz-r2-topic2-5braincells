"""The API contract as it stood before the routes were wired to the rule engine, the action policy
and the workflow store: the operations, the values of every enum and the type of every field.

It is the baseline of one rule of the contract (architecture 8.1, "Changes are additive"): later
versions only add values, fields, schemas and documented responses. The three removals the
product's decisions name are listed in `REMOVED_OPERATIONS`, `REMOVED_ENUM_VALUES` and
`REMOVED_SCHEMAS`, and the one change of type, `BankMerchantSummary.recommendation` from
`Recommendation` to `Recommendation|null`, in `CHANGED_FIELD_TYPES`; nothing else may leave or
change type.

A field is written `Schema.field=type`; a type is the schema's name, `list[...]`, `map[...]`,
`type:format`, and alternatives joined with `|` in sorted order (`null` among them).
"""

OPERATIONS = (
    "DELETE /api/session",
    "GET /api/bank/merchants/{merchantId}/summary",
    "GET /api/demo-users",
    "GET /api/merchants",
    "GET /api/merchants/{merchantId}/audit-events",
    "GET /api/merchants/{merchantId}/consents",
    "GET /api/merchants/{merchantId}/findings",
    "GET /api/merchants/{merchantId}/investigations/{investigationId}",
    "GET /api/merchants/{merchantId}/measures",
    "GET /api/merchants/{merchantId}/orders",
    "GET /api/merchants/{merchantId}/orders/{orderId}",
    "GET /api/merchants/{merchantId}/overview",
    "GET /api/merchants/{merchantId}/proposals",
    "GET /api/merchants/{merchantId}/proposals/{proposalId}",
    "GET /api/merchants/{merchantId}/recommendation",
    "GET /api/meta",
    "GET /api/reference/root-causes",
    "GET /api/reference/rules",
    "GET /api/session",
    "POST /api/merchants/{merchantId}/consents",
    "POST /api/merchants/{merchantId}/findings/{findingId}/determinations",
    "POST /api/merchants/{merchantId}/orders/{orderId}/investigations",
    "POST /api/merchants/{merchantId}/proposals/{proposalId}/approvals",
    "POST /api/merchants/{merchantId}/proposals/{proposalId}/export",
    "POST /api/merchants/{merchantId}/recommendation/regenerate",
    "POST /api/session",
)

REMOVED_OPERATIONS = ("POST /api/merchants/{merchantId}/orders/{orderId}/investigations",)
REMOVED_ENUM_VALUES = ("ErrorCode.NOT_AN_APPROVER", "ErrorCode.INVESTIGATION_IN_PROGRESS")
REMOVED_SCHEMAS = ("InvestigationRequest",)
# The one field whose type changed: the baseline line stays as it was, and the contract test
# compares against the baseline with this change applied.
CHANGED_FIELD_TYPES = {
    "BankMerchantSummary.recommendation": ("Recommendation", "Recommendation|null"),
}

ENUMS = {
    "ActionComponent": "WAIT,BOOK_CORRECTION,LINK_CORRECTION,APPLY_BANK_CREDIT,CLAIM,"
    "PROVIDE_DOCUMENTS,DISPUTE_CHARGEBACK,REFUND_CUSTOMER,COLLECT_FROM_CUSTOMER,INTERNAL_REVIEW",
    "ActorKind": "USER,AGENT,SYSTEM",
    "Agreement": "AGREE,DISAGREE,NOT_COMPARED",
    "ApprovalDecision": "APPROVE,REJECT",
    "ApprovalRule": "AMOUNT_ABOVE_THRESHOLD,CHANGES_BOOKS,SINGLE_APPROVAL",
    "AuditEventType": "INVESTIGATION_COMPLETED,CHECK_REPORTED,AGREEMENT_COMPUTED,"
    "DETERMINATION_RECORDED,PROPOSAL_CREATED,APPROVAL_GRANTED,APPROVAL_REJECTED,"
    "PROPOSAL_SUPERSEDED,PROPOSAL_EXPORTED,CONSENT_GRANTED,CONSENT_WITHDRAWN,"
    "RECOMMENDATION_GENERATED,ACCESS_DENIED,CREDIT_MATCH_RECORDED,CREDIT_MATCH_UNDONE",
    "BlankReason": "NO_PAYMENT,AWAITING_DELIVERY,NO_CAPTURE,CAPTURE_TIE,NO_CONTRACT,"
    "CONTRACT_OVERLAP,SHARED_REFERENCE",
    "BusinessType": "COMPANY,HOUSEHOLD",
    "Confidence": "HIGH,MEDIUM,LOW",
    "ConsentDecision": "GRANT,WITHDRAW",
    "ConsentPurpose": "BANK_ADVISORY,FINANCING_PRECHECK",
    "ConsentStatus": "GRANTED,WITHDRAWN,NOT_ASKED",
    "DataSource": "ENGINE,SAMPLE",
    "DeterminationAnswer": "ACCEPT_RULES,ACCEPT_AGENT,ACCEPT_GATEWAY_LINK,ACCEPT_OMS_LINK,DEFER",
    "DifferenceType": "DELAY,LOSS,EXCESS,BOOKKEEPING,NONE",
    "EntitlementBasis": "CONTRACTUAL_NET,ZERO_CANCELLED,NET_AFTER_REFUND,PROJECTED_NET,"
    "CUSTOMER_PAYABLE,DRAWER_COUNT",
    "ErrorCode": "NOT_SIGNED_IN,FORBIDDEN_MERCHANT,CONSENT_REQUIRED,NOT_AN_APPROVER,NOT_FOUND,"
    "METHOD_NOT_ALLOWED,INVALID_STATE,SECOND_APPROVER_MUST_DIFFER,ALREADY_DECIDED,"
    "STALE_FINDING,DETERMINATION_REQUIRED,INVESTIGATION_IN_PROGRESS,VALIDATION_ERROR,INTERNAL",
    "EvidenceKind": "ORDER,PAYMENT,PAYOUT_LINE,PAYOUT,BANK_LINE,JOURNAL_LINE",
    "FigureStatus": "CONTRACT,PUBLISHED,ASSUMPTION",
    "FindingState": "WATCHING,AWAITING_DETERMINATION,OPEN,PROPOSED,CLOSED",
    "InvestigationSource": "LIVE,DETERMINISTIC",
    "InvestigationStatus": "RUNNING,COMPLETED,FAILED",
    "LabelCode": "ASSUMED_CARD_RAIL,PROJECTION,REPORTING_CONVENTION",
    "MeasureGroupBy": "CHANNEL,PROVIDER",
    "ParameterKind": "BINDING,OURS",
    "Priority": "HIGH,MEDIUM,LOW",
    "ProposalState": "NEEDS_DETERMINATION,PROPOSED,AWAITING_SECOND,APPROVED,REJECTED,"
    "SUPERSEDED,DEFERRED,EXPORTED",
    "RecipientKind": "PROVIDER,CARRIER,MARKETPLACE,CUSTOMER,BANK,INTERNAL",
    "RecommendationSource": "LIVE,DETERMINISTIC",
    "ReferenceDateKind": "LEGAL_COMPLAINT_UNTIL,LEGAL_RESOLUTION_DUE,LEGAL_COMPENSATION_DUE,"
    "DOCUMENTS_DUE,OUR_TARGET",
    "SortOrder": "ASC,DESC",
    "StepKind": "TOOL_CALL,TOOL_RESULT,HYPOTHESIS",
    "SubjectType": "ORDER,FINDING,INVESTIGATION,PROPOSAL,CONSENT,RECOMMENDATION,BANK_LINE",
    "TieStrength": "STRUCTURAL,STRUCTURAL_AND_TEXT,CONFLICTING",
    "UserRole": "MERCHANT_OWNER,MERCHANT_ACCOUNTANT,SECOND_APPROVER,BANK_STAFF",
    "Verdict": "KEEP,CHANGE_PROVIDER,ADD,DROP,NOT_ENOUGH_DATA",
    "VpbankFit": "DIRECT,SUBSTITUTE,ADJACENT",
}

FIELDS = """
AgeingBucket.fromDays=integer
AgeingBucket.heldVnd=integer
AgeingBucket.owedVnd=integer
AgeingBucket.toDays=integer|null
ApprovalRecord.decidedAt=string:date-time
ApprovalRecord.decision=ApprovalDecision
ApprovalRecord.displayName=string
ApprovalRecord.userId=string
ApprovalRequest.decision=ApprovalDecision
ApprovalRequest.note=null|string
ApprovalResult.approval=ApprovalRecord
ApprovalResult.proposalId=string
ApprovalResult.state=ProposalState
AuditEvent.actorDisplayName=string
AuditEvent.actorId=string
AuditEvent.actorKind=ActorKind
AuditEvent.actorRole=UserRole|null
AuditEvent.eventType=AuditEventType
AuditEvent.hash=string
AuditEvent.merchantId=null|string
AuditEvent.occurredAt=string:date-time
AuditEvent.payload=map[JsonValue]
AuditEvent.previousHash=null|string
AuditEvent.sequence=integer
AuditEvent.subjectId=string
AuditEvent.subjectType=SubjectType
AuditEventPage.data=list[AuditEvent]
AuditEventPage.pagination=Pagination
BankMerchantSummary.consent=Consent
BankMerchantSummary.merchant=MerchantRef
BankMerchantSummary.recommendation=Recommendation
BankMerchantSummary.totals=OverviewTotals
BilingualText.en=string
BilingualText.vi=string
ChannelVerdict.channel=string
ChannelVerdict.evidence=list[Figure]
ChannelVerdict.provider=null|string
ChannelVerdict.rule=string
ChannelVerdict.summary=string
ChannelVerdict.verdict=Verdict
ChannelVerdict.vpbank=VpbankBlock|null
CheckResult.message=null|string
CheckResult.passed=boolean
CheckResult.rule=string
Consent.merchantId=string
Consent.purpose=ConsentPurpose
Consent.recordedAt=null|string:date-time
Consent.status=ConsentStatus
Consent.textVersion=null|string
Consent.userId=null|string
ConsentList.data=list[Consent]
ConsentRequest.decision=ConsentDecision
ConsentRequest.purpose=ConsentPurpose
ConsentRequest.textVersion=string
CreditSummary.bankInterestVnd=integer
CreditSummary.chargebacksVnd=integer
CreditSummary.otherCreditsVnd=integer
CreditSummary.ownerTopupsVnd=integer
CreditSummary.refundBatchesVnd=integer
CreditSummary.salesCreditsVnd=integer
DeductionBreakdown.commissionVnd=integer
DeductionBreakdown.paymentFeeVnd=integer
DeductionBreakdown.penaltiesVnd=integer
DeductionBreakdown.shippingMerchantVnd=integer
DeductionBreakdown.withholdingVnd=integer
DemoUser.displayName=string
DemoUser.merchantId=null|string
DemoUser.role=UserRole
DemoUser.userId=string
DemoUserList.data=list[DemoUser]
DeterminationRequest.answer=DeterminationAnswer
DeterminationRequest.note=string
DeterminationResult.answer=DeterminationAnswer
DeterminationResult.findingId=string
DeterminationResult.findingState=FindingState
DeterminationResult.proposal=ProposalRef|null
DeterminationResult.recordedAt=string:date-time
DeterminationResult.recordedByUserId=string
DifferenceCount.count=integer
DifferenceCount.differenceType=DifferenceType
ErrorBody.code=ErrorCode
ErrorBody.details=JsonValue|null
ErrorBody.message=string
ErrorResponse.error=ErrorBody
EvidenceRecord.amountVnd=integer|null
EvidenceRecord.kind=EvidenceKind
EvidenceRecord.occurredAt=null|string:date-time
EvidenceRecord.recordId=string
ExportPack.draft=BilingualText
ExportPack.evidenceRecordIds=list[string]
ExportPack.journalLines=list[JournalLine]
ExportPack.notice=BilingualText
ExportPack.proposalId=string
ExportPack.referenceDates=list[ReferenceDate]
ExportPack.state=ProposalState
ExportPack.title=string
ExposureBreakdown.assumedCardRailVnd=integer
ExposureBreakdown.conflictingEvidenceVnd=integer
ExposureBreakdown.contractualVnd=integer
ExposureBreakdown.projectedVnd=integer
ExposureBreakdown.totalVnd=integer
FeeBreakdown.commissionVnd=integer
FeeBreakdown.payoutDeductionVnd=integer
FeeBreakdown.processingFeeVnd=integer
Figure.label=string
Figure.source=null|string
Figure.status=FigureStatus
Figure.valueBps=integer|null
Figure.valueVnd=integer|null
Finding.bookGapVnd=integer|null
Finding.differenceType=DifferenceType
Finding.explainedAmountVnd=integer|null
Finding.exposureVnd=integer
Finding.findingId=string
Finding.isPrimary=boolean
Finding.labels=list[LabelCode]
Finding.orderId=null|string
Finding.priority=Priority
Finding.proposalId=null|string
Finding.referenceDates=list[ReferenceDate]
Finding.relatedOrderIds=list[string]
Finding.rootCause=string
Finding.state=FindingState
Finding.tie=TieStrength
FindingPage.data=list[Finding]
FindingPage.pagination=Pagination
Investigation.agreement=Agreement
Investigation.checkReport=list[CheckResult]
Investigation.completedAt=null|string:date-time
Investigation.investigationId=string
Investigation.modelServed=null|string
Investigation.orderId=string
Investigation.promptVersion=string
Investigation.result=InvestigationResult|null
Investigation.source=InvestigationSource
Investigation.startedAt=string:date-time
Investigation.status=InvestigationStatus
Investigation.steps=list[InvestigationStep]
Investigation.usage=TokenUsage|null
InvestigationRef.investigationId=string
InvestigationRef.orderId=string
InvestigationRef.reused=boolean
InvestigationRef.source=InvestigationSource
InvestigationRef.status=InvestigationStatus
InvestigationRequest.force=boolean
InvestigationResult.confidence=Confidence
InvestigationResult.rootCause=string
InvestigationResult.summary=string
InvestigationStep.kind=StepKind
InvestigationStep.sequence=integer
InvestigationStep.summary=null|string
InvestigationStep.toolName=null|string
JournalLine.account=string
JournalLine.creditVnd=integer
JournalLine.debitVnd=integer
MeasureRow.ageing=list[AgeingBucket]
MeasureRow.contractFeeBps=integer|null
MeasureRow.deductionsAsTaken=DeductionBreakdown
MeasureRow.deductionsByContract=DeductionBreakdown
MeasureRow.dueOrders=integer
MeasureRow.effectiveFeeBps=integer|null
MeasureRow.fullyMatchedBps=integer|null
MeasureRow.grossReceivableVnd=integer
MeasureRow.key=string
MeasureRow.lowVolume=boolean
MeasureRow.moneyMatchedBps=integer|null
MeasureRow.openHeld=ExposureBreakdown
MeasureRow.openOwed=ExposureBreakdown
MeasureRow.settlement=SettlementSpeed
MeasureRow.totalDeductionRateBps=integer|null
MeasureRow.unresolved=list[DifferenceCount]
MeasureSheet.credits=CreditSummary
MeasureSheet.groupBy=MeasureGroupBy
MeasureSheet.merchantId=string
MeasureSheet.rows=list[MeasureRow]
MerchantList.data=list[MerchantRef]
MerchantOverview.cutoffDate=string:date
MerchantOverview.earnedVnd=integer
MerchantOverview.held=ExposureBreakdown
MerchantOverview.merchantId=string
MerchantOverview.owed=ExposureBreakdown
MerchantOverview.piles=Piles
MerchantOverview.priorities=list[PriorityItem]
MerchantOverview.receivedVnd=integer
MerchantRef.businessType=BusinessType
MerchantRef.channels=list[string]
MerchantRef.merchantId=string
MerchantRef.sharedWithBank=boolean
MerchantRef.tradeName=string
Meta.aiAvailable=boolean
Meta.commit=null|string
Meta.cutoffDate=string:date
Meta.dataChecksum=null|string
Meta.dataSource=DataSource
Meta.model=null|string
Meta.promptVersion=string
Meta.rulesVersion=string
Meta.runId=string
MoneyPosition.basis=EntitlementBasis
MoneyPosition.entitlementVnd=integer
MoneyPosition.exposureVnd=integer
MoneyPosition.labels=list[LabelCode]
MoneyPosition.moneyReceivedVnd=integer
OrderDetail.baseDay=null|string:date
OrderDetail.baseDayMovedByCutoff=boolean|null
OrderDetail.baseDayMovedByNonBusinessDay=boolean|null
OrderDetail.blankReason=BlankReason|null
OrderDetail.capturePaymentId=null|string
OrderDetail.channel=string
OrderDetail.clockStartedAt=null|string:date-time
OrderDetail.contractId=null|string
OrderDetail.contractualNetVnd=integer|null
OrderDetail.cutoffHour=integer|null
OrderDetail.differenceType=DifferenceType|null
OrderDetail.evidence=list[EvidenceRecord]
OrderDetail.expectedPayoutDate=null|string:date
OrderDetail.exposureVnd=integer|null
OrderDetail.fees=FeeBreakdown|null
OrderDetail.findings=list[Finding]
OrderDetail.graceEnds=null|string:date
OrderDetail.insideWindow=boolean|null
OrderDetail.isException=boolean|null
OrderDetail.labels=list[LabelCode]
OrderDetail.latestInvestigation=InvestigationRef|null
OrderDetail.moneyPosition=MoneyPosition|null
OrderDetail.orderId=string
OrderDetail.orderTime=string:date-time
OrderDetail.proposal=ProposalRef|null
OrderDetail.provider=null|string
OrderDetail.relatedOrderIds=list[string]
OrderDetail.rootCause=null|string
OrderDetail.slaBusinessDays=integer|null
OrderSummary.blankReason=BlankReason|null
OrderSummary.channel=string
OrderSummary.contractualNetVnd=integer|null
OrderSummary.differenceType=DifferenceType|null
OrderSummary.expectedPayoutDate=null|string:date
OrderSummary.exposureVnd=integer|null
OrderSummary.graceEnds=null|string:date
OrderSummary.insideWindow=boolean|null
OrderSummary.isException=boolean|null
OrderSummary.labels=list[LabelCode]
OrderSummary.orderId=string
OrderSummary.orderTime=string:date-time
OrderSummary.provider=null|string
OrderSummary.rootCause=null|string
OrderSummaryPage.data=list[OrderSummary]
OrderSummaryPage.pagination=Pagination
OverviewTotals.cutoffDate=string:date
OverviewTotals.earnedVnd=integer
OverviewTotals.held=ExposureBreakdown
OverviewTotals.merchantId=string
OverviewTotals.owed=ExposureBreakdown
OverviewTotals.piles=Piles
OverviewTotals.receivedVnd=integer
Pagination.page=integer
Pagination.pageSize=integer
Pagination.totalItems=integer
Pagination.totalPages=integer
Pile.amountVnd=integer
Pile.orderCount=integer
Piles.matched=Pile
Piles.needsAction=Pile
Piles.onTheWay=Pile
PriorityItem.exposureVnd=integer
PriorityItem.findingId=string
PriorityItem.orderId=null|string
PriorityItem.priority=Priority
PriorityItem.rootCause=string
Proposal.actionAmountVnd=integer
Proposal.approvalRule=ApprovalRule
Proposal.approvalsGiven=list[ApprovalRecord]
Proposal.approvalsRequired=integer
Proposal.changesBooks=boolean
Proposal.components=list[ActionComponent]
Proposal.createdAt=string:date-time
Proposal.draft=BilingualText
Proposal.explanation=string
Proposal.findingChangedSinceSnapshot=boolean
Proposal.findingIds=list[string]
Proposal.journalLines=list[JournalLine]
Proposal.ownerTeam=string
Proposal.proposalId=string
Proposal.recipientKind=RecipientKind
Proposal.recipientRef=null|string
Proposal.referenceDates=list[ReferenceDate]
Proposal.source=InvestigationSource
Proposal.state=ProposalState
ProposalPage.data=list[Proposal]
ProposalPage.pagination=Pagination
ProposalRef.proposalId=string
ProposalRef.state=ProposalState
Recommendation.generatedAt=string:date-time
Recommendation.inputHash=string
Recommendation.merchantId=string
Recommendation.source=RecommendationSource
Recommendation.verdicts=list[ChannelVerdict]
ReferenceDate.date=string:date
ReferenceDate.isLegal=boolean
ReferenceDate.kind=ReferenceDateKind
ReferenceDate.source=null|string
RootCause.code=string
RootCause.defaultOwner=null|string
RootCause.difficulty=string
RootCause.isException=boolean
RootCause.lossStage=string
RootCause.nameEn=null|string
RootCause.nameVi=string
RootCauseList.data=list[RootCause]
RuleParameter.key=string
RuleParameter.kind=ParameterKind
RuleParameter.source=string
RuleParameter.value=string
RuleParameterList.data=list[RuleParameter]
SessionRequest.userId=string
SessionUser.displayName=string
SessionUser.merchantId=null|string
SessionUser.role=UserRole
SessionUser.userId=string
SettlementSpeed.maxDays=integer|null
SettlementSpeed.medianDays=null|string
SettlementSpeed.onTimeRateBps=integer|null
SettlementSpeed.paidCount=integer
TokenUsage.cacheReadTokens=integer
TokenUsage.cacheWriteTokens=integer
TokenUsage.inputTokens=integer
TokenUsage.outputTokens=integer
ValidationDetail.field=string
ValidationDetail.message=string
ValidationErrorBody.code=ErrorCode
ValidationErrorBody.details=list[ValidationDetail]
ValidationErrorBody.message=string
ValidationErrorResponse.error=ValidationErrorBody
VpbankBlock.betterIf=null|string
VpbankBlock.comparison=list[Figure]
VpbankBlock.fit=VpbankFit
VpbankBlock.service=string
"""
