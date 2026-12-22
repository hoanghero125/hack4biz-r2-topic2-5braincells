"""Every request and response model of the API.

Fields are camelCase on the wire, enum values are upper snake case, money is an integer
number of VND (names end in `Vnd`), dates are `YYYY-MM-DD` and timestamps carry an offset.
No model has a field for a buyer or payer name, phone, e-mail, address, account number or
free text taken from the data package.
"""

import unicodedata
from datetime import date
from enum import StrEnum

from pydantic import (
    AwareDatetime,
    BaseModel,
    ConfigDict,
    Field,
    JsonValue,
    ValidationInfo,
    field_validator,
)
from pydantic.alias_generators import to_camel
from pydantic_core import PydanticCustomError

from mra.core.forecast import BlankReason

Day = date  # the field `ReferenceDate.date` shadows the name inside its class


class ApiModel(BaseModel):
    """Base of every response model."""

    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)


class RequestModel(ApiModel):
    """Base of every request body: unknown fields are refused."""

    model_config = ConfigDict(extra="forbid")


# --- Enums -------------------------------------------------------------------------------------


class DataSource(StrEnum):
    """Where the orders list and order detail come from."""

    ENGINE = "ENGINE"
    SAMPLE = "SAMPLE"


class UserRole(StrEnum):
    MERCHANT_OWNER = "MERCHANT_OWNER"
    MERCHANT_ACCOUNTANT = "MERCHANT_ACCOUNTANT"
    SECOND_APPROVER = "SECOND_APPROVER"
    BANK_STAFF = "BANK_STAFF"


class SortOrder(StrEnum):
    ASC = "ASC"
    DESC = "DESC"


class LabelCode(StrEnum):
    """A label that must travel with a figure."""

    ASSUMED_CARD_RAIL = "ASSUMED_CARD_RAIL"
    PROJECTION = "PROJECTION"
    REPORTING_CONVENTION = "REPORTING_CONVENTION"
    CONFLICTING_EVIDENCE = "CONFLICTING_EVIDENCE"
    NOT_YET_ASSESSED = "NOT_YET_ASSESSED"
    CAUSE_PENDING = "CAUSE_PENDING"


class DifferenceType(StrEnum):
    """Follows from the order's money position; NOT_ASSESSED when no rule covers the order."""

    DELAY = "DELAY"
    LOSS = "LOSS"
    EXCESS = "EXCESS"
    BOOKKEEPING = "BOOKKEEPING"
    NONE = "NONE"
    NOT_ASSESSED = "NOT_ASSESSED"


class EntitlementBasis(StrEnum):
    CONTRACTUAL_NET = "CONTRACTUAL_NET"
    ZERO_CANCELLED = "ZERO_CANCELLED"
    NET_AFTER_REFUND = "NET_AFTER_REFUND"
    PROJECTED_NET = "PROJECTED_NET"
    CUSTOMER_PAYABLE = "CUSTOMER_PAYABLE"
    DRAWER_COUNT = "DRAWER_COUNT"


class EvidenceKind(StrEnum):
    ORDER = "ORDER"
    PAYMENT = "PAYMENT"
    PAYOUT_LINE = "PAYOUT_LINE"
    PAYOUT = "PAYOUT"
    BANK_LINE = "BANK_LINE"
    JOURNAL_LINE = "JOURNAL_LINE"
    SHIPMENT = "SHIPMENT"
    CONTRACT_ROW = "CONTRACT_ROW"
    BOOK_ROW = "BOOK_ROW"
    REFUND = "REFUND"
    CASH_DAY = "CASH_DAY"


class RecordStatus(StrEnum):
    """The state of a record of the evidence trail, or what kind of line it is."""

    DELIVERED = "DELIVERED"
    IN_TRANSIT = "IN_TRANSIT"
    CANCELLED = "CANCELLED"
    RETURNED = "RETURNED"
    SUCCESS = "SUCCESS"
    PARTIAL = "PARTIAL"
    PENDING = "PENDING"
    COLLECTED_BY_CARRIER = "COLLECTED_BY_CARRIER"
    HELD = "HELD"
    FAILED = "FAILED"
    SALE = "SALE"
    PAYMENT_FEE = "PAYMENT_FEE"
    COMMISSION = "COMMISSION"
    WITHHOLDING = "WITHHOLDING"
    SHIPPING_FEE = "SHIPPING_FEE"
    PLATFORM_SUBSIDY = "PLATFORM_SUBSIDY"
    REFUND = "REFUND"
    PENALTY = "PENALTY"
    ADJUSTMENT = "ADJUSTMENT"
    PAYOUT = "PAYOUT"
    CUSTOMER_TRANSFER = "CUSTOMER_TRANSFER"
    ACQUIRER_DEBIT = "ACQUIRER_DEBIT"
    BANK_INTEREST = "BANK_INTEREST"
    BANK_FEE = "BANK_FEE"
    OWNER_TOPUP = "OWNER_TOPUP"
    OTHER = "OTHER"
    COD_REMITTED = "COD_REMITTED"
    COD_NOT_REMITTED = "COD_NOT_REMITTED"
    REFUND_COMPLETED = "REFUND_COMPLETED"
    REFUND_PENDING = "REFUND_PENDING"
    IN_FORCE = "IN_FORCE"
    ENDED = "ENDED"
    OPEN_RECEIVABLE = "OPEN_RECEIVABLE"
    BOOKED_LIABILITY = "BOOKED_LIABILITY"
    BOOKED_REVENUE = "BOOKED_REVENUE"
    CASH_SHORT = "CASH_SHORT"
    CASH_OVER = "CASH_OVER"
    CASH_EVEN = "CASH_EVEN"


class Priority(StrEnum):
    HIGH = "HIGH"
    MEDIUM = "MEDIUM"
    LOW = "LOW"


class TieStrength(StrEnum):
    STRUCTURAL = "STRUCTURAL"
    STRUCTURAL_AND_TEXT = "STRUCTURAL_AND_TEXT"
    CONFLICTING = "CONFLICTING"
    NONE = "NONE"


class FindingState(StrEnum):
    """WATCHING: inside its window. AWAITING_DETERMINATION: a person must answer first."""

    WATCHING = "WATCHING"
    AWAITING_DETERMINATION = "AWAITING_DETERMINATION"
    OPEN = "OPEN"
    PROPOSED = "PROPOSED"
    CLOSED = "CLOSED"


class SubjectType(StrEnum):
    ORDER = "ORDER"
    FINDING = "FINDING"
    INVESTIGATION = "INVESTIGATION"
    PROPOSAL = "PROPOSAL"
    CONSENT = "CONSENT"
    RECOMMENDATION = "RECOMMENDATION"
    BANK_LINE = "BANK_LINE"


class InvestigationStatus(StrEnum):
    RUNNING = "RUNNING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"


class InvestigationSource(StrEnum):
    LIVE = "LIVE"
    DETERMINISTIC = "DETERMINISTIC"


class StepKind(StrEnum):
    TOOL_CALL = "TOOL_CALL"
    TOOL_RESULT = "TOOL_RESULT"
    HYPOTHESIS = "HYPOTHESIS"


class Agreement(StrEnum):
    """Whether the investigation's cause agrees with the rule engine's."""

    AGREE = "AGREE"
    DISAGREE = "DISAGREE"
    NOT_COMPARED = "NOT_COMPARED"
    PARTIAL = "PARTIAL"
    NO_OPINION = "NO_OPINION"


class RuleOutcome(StrEnum):
    """What one rule of the checker found: held, fired, did not apply, or was not run."""

    PASSED = "PASSED"
    FIRED = "FIRED"
    NOT_APPLICABLE = "NOT_APPLICABLE"
    NOT_RUN = "NOT_RUN"


class CheckDisposition(StrEnum):
    """What the checker made of one run's answer."""

    PASS = "PASS"
    PASS_WITH_WARNINGS = "PASS_WITH_WARNINGS"
    ROUTE_TO_PERSON = "ROUTE_TO_PERSON"
    REJECT = "REJECT"
    FAILED = "FAILED"


class StandInReason(StrEnum):
    """Why the rules' answer is shown in place of the AI's."""

    CHECK_FAILED = "CHECK_FAILED"
    DISAGREEMENT = "DISAGREEMENT"
    NO_OPINION = "NO_OPINION"
    NO_ANSWER = "NO_ANSWER"


class RefundDeductedOn(StrEnum):
    """The sale whose fees and deductions a refund also gives back."""

    EXTRA_PAYMENT = "EXTRA_PAYMENT"
    CANCELLED_ORDER = "CANCELLED_ORDER"


class HypothesisStatus(StrEnum):
    SUPPORTED = "SUPPORTED"
    REJECTED = "REJECTED"
    UNRESOLVED = "UNRESOLVED"


class Confidence(StrEnum):
    HIGH = "HIGH"
    MEDIUM = "MEDIUM"
    LOW = "LOW"


class DeterminationAnswer(StrEnum):
    ACCEPT_RULES = "ACCEPT_RULES"
    ACCEPT_AGENT = "ACCEPT_AGENT"
    ACCEPT_GATEWAY_LINK = "ACCEPT_GATEWAY_LINK"
    ACCEPT_OMS_LINK = "ACCEPT_OMS_LINK"
    DEFER = "DEFER"


class ProposalState(StrEnum):
    NEEDS_DETERMINATION = "NEEDS_DETERMINATION"
    PROPOSED = "PROPOSED"
    AWAITING_SECOND = "AWAITING_SECOND"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"
    SUPERSEDED = "SUPERSEDED"
    DEFERRED = "DEFERRED"
    EXPORTED = "EXPORTED"
    SENT = "SENT"
    CLOSED = "CLOSED"


class CaseStage(StrEnum):
    """Where a case stands: draft (a returned proposal is back here), awaiting approval, approved,
    sent (a person confirmed it), closed."""

    DRAFT = "DRAFT"
    AWAITING_APPROVAL = "AWAITING_APPROVAL"
    APPROVED = "APPROVED"
    SENT = "SENT"
    CLOSED = "CLOSED"


class ClosureKind(StrEnum):
    """How a case closes: a claim on a matching bank credit or an approver's reason, a reversal on
    its four legs, any other action on an approver's reason."""

    CLAIM = "CLAIM"
    REVERSAL = "REVERSAL"
    ACTION = "ACTION"


class CloseBasis(StrEnum):
    BANK_CREDIT = "BANK_CREDIT"
    APPROVER = "APPROVER"
    LEGS = "LEGS"


class ReversalLeg(StrEnum):
    CUSTOMER_REFUND = "CUSTOMER_REFUND"
    FEES = "FEES"
    BOOKS = "BOOKS"
    CHARGEBACK = "CHARGEBACK"


class LegStatus(StrEnum):
    OPEN = "OPEN"
    DONE = "DONE"
    NOT_APPLICABLE = "NOT_APPLICABLE"


class ReplyOutcome(StrEnum):
    ACCEPTED = "ACCEPTED"
    DISPUTED = "DISPUTED"


class ActionComponent(StrEnum):
    WAIT = "WAIT"
    BOOK_CORRECTION = "BOOK_CORRECTION"
    LINK_CORRECTION = "LINK_CORRECTION"
    APPLY_BANK_CREDIT = "APPLY_BANK_CREDIT"
    CLAIM = "CLAIM"
    PROVIDE_DOCUMENTS = "PROVIDE_DOCUMENTS"
    DISPUTE_CHARGEBACK = "DISPUTE_CHARGEBACK"
    REFUND_CUSTOMER = "REFUND_CUSTOMER"
    COLLECT_FROM_CUSTOMER = "COLLECT_FROM_CUSTOMER"
    INTERNAL_REVIEW = "INTERNAL_REVIEW"


class RecipientKind(StrEnum):
    PROVIDER = "PROVIDER"
    CARRIER = "CARRIER"
    MARKETPLACE = "MARKETPLACE"
    CUSTOMER = "CUSTOMER"
    BANK = "BANK"
    INTERNAL = "INTERNAL"


class ApprovalRule(StrEnum):
    """Why the number of approvals is what it is."""

    AMOUNT_ABOVE_THRESHOLD = "AMOUNT_ABOVE_THRESHOLD"
    CHANGES_BOOKS = "CHANGES_BOOKS"
    SINGLE_APPROVAL = "SINGLE_APPROVAL"


class ApprovalDecision(StrEnum):
    APPROVE = "APPROVE"
    REJECT = "REJECT"


class ReferenceDateKind(StrEnum):
    """The legal clock, an estimate and our own target are kept apart."""

    LEGAL_COMPLAINT_UNTIL = "LEGAL_COMPLAINT_UNTIL"
    LEGAL_RESOLUTION_DUE = "LEGAL_RESOLUTION_DUE"
    LEGAL_COMPENSATION_DUE = "LEGAL_COMPENSATION_DUE"
    DOCUMENTS_DUE = "DOCUMENTS_DUE"
    OUR_TARGET = "OUR_TARGET"


class MeasureGroupBy(StrEnum):
    CHANNEL = "CHANNEL"
    PROVIDER = "PROVIDER"


class Verdict(StrEnum):
    KEEP = "KEEP"
    CHANGE_PROVIDER = "CHANGE_PROVIDER"
    ADD = "ADD"
    DROP = "DROP"
    NOT_ENOUGH_DATA = "NOT_ENOUGH_DATA"


class FigureStatus(StrEnum):
    """What a figure rests on.

    CONTRACT: computed from the merchant's own records and contract rows in the data.
    PUBLISHED: a figure the bank publishes. ASSUMPTION: neither.
    """

    CONTRACT = "CONTRACT"
    PUBLISHED = "PUBLISHED"
    ASSUMPTION = "ASSUMPTION"


class VpbankFit(StrEnum):
    DIRECT = "DIRECT"
    SUBSTITUTE = "SUBSTITUTE"
    ADJACENT = "ADJACENT"


class AddMethod(StrEnum):
    PREPAID_AT_CHECKOUT = "PREPAID_AT_CHECKOUT"
    DYNAMIC_QR_PER_ORDER = "DYNAMIC_QR_PER_ORDER"
    SEPARATE_BUSINESS_ACCOUNT = "SEPARATE_BUSINESS_ACCOUNT"


class VpbankRanking(StrEnum):
    VPBANK_CHEAPER = "VPBANK_CHEAPER"
    VPBANK_COSTLIER = "VPBANK_COSTLIER"
    NOT_DECIDED = "NOT_DECIDED"
    NOT_RANKED = "NOT_RANKED"


class NotRankedReason(StrEnum):
    NOT_DIRECT = "NOT_DIRECT"
    NOT_ALL_PRICED = "NOT_ALL_PRICED"
    RESTS_ON_ASSUMPTION = "RESTS_ON_ASSUMPTION"
    LOW_VOLUME = "LOW_VOLUME"
    MONTHLY_FEES_NOT_COMPUTED = "MONTHLY_FEES_NOT_COMPUTED"


class CoveredType(StrEnum):
    VIETQR = "VIETQR"
    TRANSFER = "TRANSFER"
    QR_GATEWAY = "QR_GATEWAY"
    EWALLET = "EWALLET"
    CARD = "CARD"
    COD = "COD"
    ESCROW = "ESCROW"
    PREPAID_AT_CHECKOUT = "PREPAID_AT_CHECKOUT"
    DYNAMIC_QR_PER_ORDER = "DYNAMIC_QR_PER_ORDER"


class FigureCode(StrEnum):
    SETTLED_ORDERS = "SETTLED_ORDERS"
    SHARE_OF_GROSS_SALES = "SHARE_OF_GROSS_SALES"
    TOTAL_DEDUCTION_RATE = "TOTAL_DEDUCTION_RATE"
    CONTRACT_FEE_RATE = "CONTRACT_FEE_RATE"
    ON_TIME_RATE = "ON_TIME_RATE"
    MEDIAN_DAYS_TO_CASH = "MEDIAN_DAYS_TO_CASH"
    MONEY_NOT_RIGHT_RATE = "MONEY_NOT_RIGHT_RATE"
    ATTRIBUTABLE_EXCEPTIONS = "ATTRIBUTABLE_EXCEPTIONS"
    OPEN_OWED = "OPEN_OWED"
    OPEN_HELD = "OPEN_HELD"
    COD_SHARE = "COD_SHARE"
    COD_SAMPLE = "COD_SAMPLE"
    COD_PAID_LATE = "COD_PAID_LATE"
    COD_UNREMITTED = "COD_UNREMITTED"
    COD_OWED = "COD_OWED"
    COD_PRICED = "COD_PRICED"
    COD_NOT_PRICED = "COD_NOT_PRICED"
    CURRENT_CONTRACT_COST = "CURRENT_CONTRACT_COST"
    ALTERNATIVE_CONTRACT_COST = "ALTERNATIVE_CONTRACT_COST"
    FEE_CHANGE = "FEE_CHANGE"
    ALTERNATIVE_SETTLED_ORDERS = "ALTERNATIVE_SETTLED_ORDERS"
    SLA_CURRENT = "SLA_CURRENT"
    SLA_ALTERNATIVE = "SLA_ALTERNATIVE"
    ALTERNATIVE_EXCEPTIONS = "ALTERNATIVE_EXCEPTIONS"
    UNAPPLIED_ORDERS = "UNAPPLIED_ORDERS"
    SHORT_ORDERS = "SHORT_ORDERS"
    REFERENCE_AMOUNT = "REFERENCE_AMOUNT"
    BUYER_ACCEPTANCE = "BUYER_ACCEPTANCE"
    OWNER_TOPUPS = "OWNER_TOPUPS"
    OTHER_UNEXPLAINED_CREDITS = "OTHER_UNEXPLAINED_CREDITS"
    UNTIED_CREDITS = "UNTIED_CREDITS"
    UNTIED_CREDITS_AMOUNT = "UNTIED_CREDITS_AMOUNT"
    TOP_CHOICE_COST = "TOP_CHOICE_COST"
    VPBANK_RATE = "VPBANK_RATE"
    VPBANK_PER_TRANSACTION_FEE = "VPBANK_PER_TRANSACTION_FEE"
    VPBANK_MONTHLY_FEE_TERM = "VPBANK_MONTHLY_FEE_TERM"
    VPBANK_FEES = "VPBANK_FEES"
    VPBANK_MONTHLY_FEES = "VPBANK_MONTHLY_FEES"
    VPBANK_DIFFERENCE = "VPBANK_DIFFERENCE"
    VPBANK_NOT_PRICED = "VPBANK_NOT_PRICED"
    CONTRACT_SETTLEMENT_DAYS = "CONTRACT_SETTLEMENT_DAYS"
    VPBANK_SETTLEMENT_TIME = "VPBANK_SETTLEMENT_TIME"
    VPBANK_RECONCILIATION_DATA = "VPBANK_RECONCILIATION_DATA"
    VPBANK_ELIGIBILITY = "VPBANK_ELIGIBILITY"


class RecommendationSource(StrEnum):
    LIVE = "LIVE"
    DETERMINISTIC = "DETERMINISTIC"


class ConsentPurpose(StrEnum):
    BANK_ADVISORY = "BANK_ADVISORY"
    FINANCING_PRECHECK = "FINANCING_PRECHECK"


class ConsentDecision(StrEnum):
    GRANT = "GRANT"
    WITHDRAW = "WITHDRAW"


class ConsentStatus(StrEnum):
    GRANTED = "GRANTED"
    WITHDRAWN = "WITHDRAWN"
    NOT_ASKED = "NOT_ASKED"


class ActorKind(StrEnum):
    USER = "USER"
    AGENT = "AGENT"
    SYSTEM = "SYSTEM"


class AuditEventType(StrEnum):
    INVESTIGATION_COMPLETED = "INVESTIGATION_COMPLETED"
    CHECK_REPORTED = "CHECK_REPORTED"
    AGREEMENT_COMPUTED = "AGREEMENT_COMPUTED"
    DETERMINATION_RECORDED = "DETERMINATION_RECORDED"
    PROPOSAL_CREATED = "PROPOSAL_CREATED"
    APPROVAL_GRANTED = "APPROVAL_GRANTED"
    APPROVAL_REJECTED = "APPROVAL_REJECTED"
    PROPOSAL_SUPERSEDED = "PROPOSAL_SUPERSEDED"
    PROPOSAL_EXPORTED = "PROPOSAL_EXPORTED"
    PROPOSAL_SENT = "PROPOSAL_SENT"
    PARTNER_REPLY_RECORDED = "PARTNER_REPLY_RECORDED"
    LEG_RECORDED = "LEG_RECORDED"
    PROPOSAL_CLOSED = "PROPOSAL_CLOSED"
    PROPOSAL_RESUBMITTED = "PROPOSAL_RESUBMITTED"
    PROPOSAL_DRAFT_REWORDED = "PROPOSAL_DRAFT_REWORDED"
    CONSENT_GRANTED = "CONSENT_GRANTED"
    CONSENT_WITHDRAWN = "CONSENT_WITHDRAWN"
    RECOMMENDATION_GENERATED = "RECOMMENDATION_GENERATED"
    CREDIT_MATCH_RECORDED = "CREDIT_MATCH_RECORDED"
    CREDIT_MATCH_UNDONE = "CREDIT_MATCH_UNDONE"
    ACCESS_DENIED = "ACCESS_DENIED"


class ParameterKind(StrEnum):
    BINDING = "BINDING"
    OURS = "OURS"


class NoRecheckReason(StrEnum):
    """Why a wait has no date to look again."""

    AWAITING_DELIVERY = "AWAITING_DELIVERY"


class PartStatus(StrEnum):
    """What a part of the product answers from.

    REAL: the part's reads answer from the loaded data package, the run, the action policy or the
    store; each of its write routes stores what it accepts, or answers 501 while it is not built.
    SAMPLE: the reads answer invented sample content and the writes answer 501.
    NOT_AVAILABLE: the content is not computed in this version; its routes answer 501
    NOT_AVAILABLE_YET to a user who passes the access checks.
    """

    REAL = "REAL"
    SAMPLE = "SAMPLE"
    NOT_AVAILABLE = "NOT_AVAILABLE"


# --- Lists and pages ---------------------------------------------------------------------------


class Pagination(ApiModel):
    page: int
    page_size: int
    total_items: int
    total_pages: int


class Listed[T](ApiModel):
    """A list that is not paginated."""

    data: list[T]


class Paginated[T](ApiModel):
    """A paginated list."""

    data: list[T]
    pagination: Pagination


# --- Meta, users, session ----------------------------------------------------------------------


class Availability(ApiModel):
    """What each part of the product answers from, and whether a write is stored."""

    orders: PartStatus
    findings: PartStatus
    proposals: PartStatus
    consents: PartStatus
    audit_events: PartStatus
    overview: PartStatus
    measures: PartStatus
    recommendation: PartStatus
    investigations: PartStatus
    bank_summary: PartStatus
    root_causes: PartStatus
    writes_stored: bool


class Meta(ApiModel):
    data_source: DataSource
    ai_available: bool
    model: str | None
    prompt_version: str
    rules_version: str
    run_id: str
    cutoff_date: date
    data_checksum: str | None
    commit: str | None
    availability: Availability


class DemoUser(ApiModel):
    user_id: str
    display_name: str
    role: UserRole
    merchant_id: str | None


class SessionUser(DemoUser):
    """The signed-in user."""


class SessionRequest(RequestModel):
    user_id: str = Field(max_length=64)


class DemoUserList(Listed[DemoUser]):
    pass


# --- Merchants and overview --------------------------------------------------------------------


class BusinessType(StrEnum):
    COMPANY = "COMPANY"
    HOUSEHOLD = "HOUSEHOLD"


class MerchantRef(ApiModel):
    merchant_id: str
    trade_name: str
    business_type: BusinessType
    channels: list[str]
    shared_with_bank: bool


class MerchantList(Listed[MerchantRef]):
    pass


class ExposureBreakdown(ApiModel):
    """A total and its labelled parts; the parts add up to the total."""

    total_vnd: int
    contractual_vnd: int
    projected_vnd: int
    assumed_card_rail_vnd: int
    conflicting_evidence_vnd: int
    reporting_convention_vnd: int


class Pile(ApiModel):
    """Orders in one pile, their amount and what the amount rests on."""

    order_count: int
    amount_vnd: int
    parts: ExposureBreakdown


class Piles(ApiModel):
    matched: Pile
    on_the_way: Pile
    needs_action: Pile
    not_assessed: Pile


class OverviewTotals(ApiModel):
    merchant_id: str
    cutoff_date: date
    earned_vnd: int
    earned_parts: ExposureBreakdown
    received_vnd: int
    piles: Piles
    owed: ExposureBreakdown
    held: ExposureBreakdown
    ties_out: bool
    """Amount due less received equals shortfall plus not yet due less held."""


class PriorityItem(ApiModel):
    finding_id: str
    order_id: str | None
    root_cause: str
    priority: Priority
    exposure_vnd: int
    labels: list[LabelCode]


class MerchantOverview(OverviewTotals):
    priorities: list[PriorityItem]


# --- Orders ------------------------------------------------------------------------------------


class OrderSummary(ApiModel):
    order_id: str
    order_time: AwareDatetime
    channel: str
    provider: str | None
    contractual_net_vnd: int | None
    amount_due_vnd: int | None
    """The amount due the case file shows (the order's entitlement); `contractual_net_vnd` is
    the forecast's figure, blank when nothing was captured."""
    expected_payout_date: date | None
    grace_ends: date | None
    inside_window: bool | None
    blank_reason: BlankReason | None
    labels: list[LabelCode]
    root_cause: str | None
    difference_type: DifferenceType | None
    exposure_vnd: int | None
    is_exception: bool | None


class FeeBreakdown(ApiModel):
    processing_fee_vnd: int
    commission_vnd: int
    payout_deduction_vnd: int


class MoneyPosition(ApiModel):
    entitlement_vnd: int
    basis: EntitlementBasis
    money_received_vnd: int
    exposure_vnd: int
    labels: list[LabelCode]


class DuePart(StrEnum):
    SELLING_PRICE = "SELLING_PRICE"
    PLATFORM_SUBSIDY = "PLATFORM_SUBSIDY"
    BUYER_SHIPPING = "BUYER_SHIPPING"
    PAYMENT_FEE = "PAYMENT_FEE"
    COMMISSION = "COMMISSION"
    CONTRACT_DEDUCTION = "CONTRACT_DEDUCTION"
    SELLER_SHIPPING = "SELLER_SHIPPING"
    LATE_DELIVERY_PENALTY = "LATE_DELIVERY_PENALTY"
    REFUND = "REFUND"


class FeeTerms(ApiModel):
    """The contract's terms behind a fee: each rate on `baseVnd`, plus the fixed part."""

    base_vnd: int
    rates_bps: list[int]
    fixed_vnd: int


class DueLine(ApiModel):
    """One part of the amount due, with the signed amount it adds."""

    part: DuePart
    amount_vnd: int
    terms: FeeTerms | None = Field(
        default=None, description="Only on a fee whose contract row is known."
    )


class BookItem(StrEnum):
    PAYMENT_FEE = "PAYMENT_FEE"
    COMMISSION = "COMMISSION"
    WITHHOLDING = "WITHHOLDING"
    PLATFORM_SUBSIDY = "PLATFORM_SUBSIDY"


class PricedOn(ApiModel):
    """The contract row a fee was priced on, the day it came into force and its terms."""

    contract_id: str
    effective_from: date
    terms: FeeTerms | None


class BooksGap(ApiModel):
    """An amount the books carry too little of: what the payout shows, what the books carry and
    the difference the proposed entry books."""

    item: BookItem
    on_payout_vnd: int
    booked_vnd: int
    gap_vnd: int
    payout_priced_on: PricedOn | None = Field(
        default=None,
        description="Only for a fee booked on an old schedule: the row in force, which prices the"
        " fee taken.",
    )
    booked_priced_on: PricedOn | None = Field(
        default=None,
        description="Only for a fee booked on an old schedule: the superseded row the books used.",
    )


class EvidenceRecord(ApiModel):
    """One record of the evidence trail: its kind, id and source values, never its personal
    fields."""

    kind: EvidenceKind
    record_id: str
    occurred_at: AwareDatetime | None
    amount_vnd: int | None
    partner_ref: str | None = Field(
        default=None,
        description="The reference the other party knows the record by: the channel's order"
        " reference, the provider's transaction id, the waybill number or the bank's reference.",
    )
    status: RecordStatus | None = None


class MissingCredit(ApiModel):
    """A payout or a cash remittance that is past its date with no credit on the bank statement."""

    expected_vnd: int
    due_date: Day = Field(
        description="The expected payout date under the contract, without the days of grace."
    )
    labels: list[LabelCode]


class ReferenceDate(ApiModel):
    kind: ReferenceDateKind
    date: Day
    is_legal: bool
    source: str | None


class Waiting(ApiModel):
    """What a wait still owes: the amount due, the date to look again, or why there is none."""

    still_due_vnd: int
    recheck_date: Day | None
    no_recheck_reason: NoRecheckReason | None


class LinkConflict(ApiModel):
    """One payment that two sources link to two orders."""

    payment_id: str
    gateway_order_id: str = Field(description="The order the payment gateway's reference names.")
    oms_order_id: str = Field(description="The order the merchant's own system links.")


class UncoveredFinding(ApiModel):
    """A finding on the order that the order's action does not cover."""

    finding_id: str
    code: str


class Finding(ApiModel):
    finding_id: str
    order_id: str | None
    root_cause: str
    is_primary: bool
    state: FindingState
    difference_type: DifferenceType
    priority: Priority
    exposure_vnd: int
    explained_amount_vnd: int | None
    book_gap_vnd: int | None
    tie: TieStrength
    related_order_ids: list[str]
    labels: list[LabelCode]
    reference_dates: list[ReferenceDate]
    proposal_id: str | None
    waiting: Waiting | None = Field(
        default=None,
        description="The wait's figures when the source gives them; the sample never does.",
    )
    uncovered: list[UncoveredFinding] = []
    needs_person: bool = False
    deferred: bool = Field(
        default=False,
        description="A person put the decision off; the finding still waits for it.",
    )
    link_conflict: LinkConflict | None = Field(
        default=None,
        description="Set when the finding is that one payment is linked to two orders.",
    )


class ProposalRef(ApiModel):
    proposal_id: str
    state: ProposalState


class InvestigationRef(ApiModel):
    """`reused` is true when the stored investigation for the same inputs is returned."""

    investigation_id: str
    order_id: str
    status: InvestigationStatus
    source: InvestigationSource
    reused: bool


class BookedWithoutCredit(ApiModel):
    """An order whose bank receipt the books record while no bank credit supports it: no payout of
    the order reached the bank and no customer credit is tied to it. Only a bank credit proves money
    arrived, so this is a warning to look at the order, not a finding of its own."""

    order_id: str
    channel: str
    booked_vnd: int = Field(description="Debits to the bank deposit account for this order.")
    last_posted_on: Day
    root_cause: str | None = Field(
        description="The order's primary cause in the run, when the rules found one."
    )


class BookedWithoutCreditList(Listed[BookedWithoutCredit]):
    pass


class OrderCreditMatch(ApiModel):
    """The credit a person confirmed as the payment of this order, and who confirmed it."""

    statement_line_id: str
    booking_date: Day
    amount_vnd: int
    decided_by_id: str
    decided_by_name: str
    decided_at: AwareDatetime


class RecordedDetermination(ApiModel):
    """The answer a person gave where the rules sent the order to one, as it was recorded."""

    answer: DeterminationAnswer
    note: str
    display_name: str
    role: UserRole
    recorded_at: AwareDatetime


class OrderDetail(OrderSummary):
    contract_id: str | None
    capture_payment_id: str | None
    clock_started_at: AwareDatetime | None
    base_day: date | None
    base_day_moved_by_cutoff: bool | None
    base_day_moved_by_non_business_day: bool | None
    cutoff_hour: int | None
    sla_business_days: int | None
    fees: FeeBreakdown | None
    findings: list[Finding]
    money_position: MoneyPosition | None
    due_lines: list[DueLine] = Field(
        default=[],
        description="The parts the amount due is made of; they add up to"
        " `moneyPosition.entitlementVnd`. Empty when nothing is due or no such split exists.",
    )
    books_gap: BooksGap | None = Field(
        default=None,
        description="Set when the finding is an amount missing from the books.",
    )
    unpaid_either_way_vnd: int | None = Field(
        default=None,
        description="Set on the two orders of a mis-linked payment when both were delivered for"
        " the same price: the amount one of them leaves unpaid, whichever link is right.",
    )
    evidence: list[EvidenceRecord]
    missing_credit: MissingCredit | None = Field(
        default=None,
        description="Set when the finding is that a credit never came: no record can be cited.",
    )
    related_order_ids: list[str]
    latest_investigation: InvestigationRef | None
    proposal: ProposalRef | None
    booked_without_credit: BookedWithoutCredit | None = None
    credit_match: OrderCreditMatch | None = Field(
        default=None,
        description="A person's confirmation of a bank credit for this order. A record only: no"
        " figure of the run changes with it.",
    )
    proposal_ids: list[str] = Field(
        default_factory=list,
        description="Every proposal made for the primary finding, oldest first: a returned one and"
        " the one drafted after it both count.",
    )
    determination: RecordedDetermination | None = Field(
        default=None,
        description="The answer that stands for the order's primary finding. A `DEFER` can be"
        " followed by another answer; any other is final.",
    )


class OrderSummaryPage(Paginated[OrderSummary]):
    pass


class FindingPage(Paginated[Finding]):
    pass


# --- Investigations and determinations ---------------------------------------------------------


class BilingualText(ApiModel):
    vi: str
    en: str


class InvestigationStep(ApiModel):
    sequence: int
    kind: StepKind
    tool_name: str | None
    summary: str | None
    record_ids: list[str] = []
    is_error: bool = False


class InvestigationHypothesis(ApiModel):
    cause: str
    status: HypothesisStatus
    statement: BilingualText
    evidence_for: list[str]
    evidence_against: list[str]


class InvestigationResult(ApiModel):
    root_cause: str
    confidence: Confidence
    summary: str
    explanation: BilingualText | None = None
    hypotheses: list[InvestigationHypothesis] = []
    conclusion_under_all_hypotheses: BilingualText | None = None
    action_summary: BilingualText | None = None
    question: BilingualText | None = Field(
        default=None,
        description="What a person is asked to confirm. Null when nothing is asked, or when the"
        " question is about a date the case file already shows.",
    )


class FailedCheck(ApiModel):
    """The issues of one kind that one rule of the checker raised on a run."""

    rule: str
    code: str
    count: int


class InvestigationAttempt(ApiModel):
    """One live run of the case and what became of it. The text of a run that is not shown is not
    served."""

    position: int
    model_served: str | None
    disposition: CheckDisposition
    agreement: Agreement
    failed_checks: list[FailedCheck]
    shown: bool
    investigation_id: str = Field(
        default="", description="The run's id, which its events in the audit trail carry."
    )


class StandIn(ApiModel):
    """Why the AI's answer is not shown and the rules' conclusion is, with the rules of the checker
    the last answer failed."""

    reason: StandInReason
    rules: list[str]


class CaseRefund(ApiModel):
    """The refund the rules computed for a case where money goes back to the customer.
    `deducted_vnd` is the part of it that never reached the merchant."""

    amount_vnd: int
    deducted_vnd: int
    deducted_on: RefundDeductedOn


class CheckResult(ApiModel):
    """One rule of the checker (C1 to C11) and whether the output passed it."""

    rule: str
    passed: bool
    message: str | None
    outcome: RuleOutcome | None = None


class InvestigationReference(ApiModel):
    """A value a text of the result cites by `{{reference}}`: a record's field the agent's tools
    returned, or a figure of the finding (`finding.<name>`)."""

    reference: str
    record_id: str | None
    table: str | None
    field: str | None
    value: int | str | bool | None
    value_type: str | None
    labels: list[str]
    is_derived: bool  # the system worked it out from loaded records
    is_named_by_field: bool  # shown by the name of its field: derived facts and ledger rows
    subject_ids: list[str]  # the other records the fact refers to or was built from, not itself


class TokenUsage(ApiModel):
    input_tokens: int
    output_tokens: int
    cache_read_tokens: int
    cache_write_tokens: int


class Investigation(ApiModel):
    investigation_id: str
    order_id: str
    status: InvestigationStatus
    source: InvestigationSource
    started_at: AwareDatetime
    completed_at: AwareDatetime | None
    steps: list[InvestigationStep]
    result: InvestigationResult | None
    check_report: list[CheckResult]
    agreement: Agreement
    model_served: str | None
    prompt_version: str
    usage: TokenUsage | None
    references: list[InvestigationReference] = []
    attempts: list[InvestigationAttempt] = Field(
        default=[], description="Every live run of the case, in order."
    )
    stand_in: StandIn | None = None
    refund: CaseRefund | None = None


class DeterminationRequest(RequestModel):
    answer: DeterminationAnswer
    note: str = Field(max_length=2000)

    @field_validator("note", mode="after")
    @classmethod
    def _note_has_text(cls, note: str) -> str:
        _with_text(note, "A determination")
        return note


class DeterminationResult(ApiModel):
    finding_id: str
    answer: DeterminationAnswer
    recorded_by_user_id: str
    recorded_at: AwareDatetime
    finding_state: FindingState
    proposal: ProposalRef | None


# --- Proposals and approvals -------------------------------------------------------------------


class ApprovalRecord(ApiModel):
    user_id: str
    display_name: str
    decision: ApprovalDecision
    decided_at: AwareDatetime
    role: UserRole | None = None
    note: str | None = None


class JournalLine(ApiModel):
    account: str
    debit_vnd: int
    credit_vnd: int
    order_id: str | None = None


class CaseLeg(ApiModel):
    """One leg of a reversal as its latest mark leaves it; OPEN with no one when never marked."""

    leg: ReversalLeg
    status: LegStatus
    note: str | None = None
    display_name: str | None = None
    role: UserRole | None = None
    recorded_at: AwareDatetime | None = None


class PartnerReply(ApiModel):
    """The partner's reply as a person recorded it: the system receives nothing by itself."""

    outcome: ReplyOutcome
    note: str
    display_name: str
    role: UserRole
    recorded_at: AwareDatetime


class LetterDetailKind(StrEnum):
    """A row of a letter's reference block."""

    ORDER = "ORDER"
    CHANNEL_ORDER = "CHANNEL_ORDER"
    WAYBILL = "WAYBILL"
    TRANSACTION = "TRANSACTION"
    REFUND_TRANSACTION = "REFUND_TRANSACTION"
    PAYOUT = "PAYOUT"
    CALCULATION = "CALCULATION"
    AMOUNT = "AMOUNT"
    DUE_DATE = "DUE_DATE"
    CONTRACT = "CONTRACT"


class LetterDetail(ApiModel):
    kind: LetterDetailKind
    value: BilingualText


class ProposalLetter(ApiModel):
    """The letter of a proposal addressed outside the company. A person sends it; REVIA does not."""

    recipient_kind: RecipientKind
    recipient: BilingualText = Field(
        description="The partner's name; a customer is only named as the customer of the order."
    )
    sender_name: str = Field(description="The merchant's trade name.")
    source: InvestigationSource = Field(
        description="LIVE when the body is the AI's text, which was used because its amounts are "
        "the proposal's; DETERMINISTIC when the rules wrote it."
    )
    body: BilingualText = Field(
        description="An AI text may hold `{{reference}}` markers, filled from `references`. Its "
        "closing sentence about waiting for approval is taken off once the proposal is approved."
    )
    references: list[InvestigationReference]
    details: list[LetterDetail] = Field(
        description="The reference block, written by the rules: identifiers, amount, dates."
    )
    labels: list[LabelCode] = Field(description="The labels the amount carries.")
    audit_code: str | None = Field(
        description="`<position>:<hash>` of the approval that completed the proposal in the "
        "merchant's audit trail; null until it is approved, when the letter may be sent."
    )


class Proposal(ApiModel):
    proposal_id: str
    state: ProposalState
    finding_ids: list[str]
    components: list[ActionComponent]
    recipient_kind: RecipientKind
    recipient_ref: str | None
    owner_team: str
    action_amount_vnd: int
    changes_books: bool
    approvals_required: int
    approval_rule: ApprovalRule
    approvals_given: list[ApprovalRecord]
    finding_changed_since_snapshot: bool
    explanation: str
    journal_lines: list[JournalLine]
    draft: BilingualText
    reference_dates: list[ReferenceDate]
    source: InvestigationSource
    created_at: AwareDatetime
    approval_rule_text: BilingualText | None = None
    lifecycle: CaseStage | None = Field(
        default=None, description="The case's stage; null for a superseded or deferred proposal."
    )
    closure_kind: ClosureKind = ClosureKind.ACTION
    days_open: int = Field(
        default=0,
        description="Calendar days in package time from the proposal's creation to its closing, "
        "or to today while it is open.",
    )
    sent_at: AwareDatetime | None = None
    sent_by: str | None = None
    closed_at: AwareDatetime | None = None
    closed_by: str | None = None
    close_basis: CloseBasis | None = None
    close_reason: str | None = None
    closing_credit_id: str | None = None
    legs: list[CaseLeg] = Field(
        default_factory=list, description="The four legs of a reversal; empty for any other case."
    )
    replies: list[PartnerReply] = Field(default_factory=list)
    second_approver_missing: bool = Field(
        default=False,
        description="The proposal waits for its second approval and the business has no other user "
        "who may give it: a second approver must be named.",
    )
    letter: ProposalLetter | None = Field(
        default=None,
        description="Null when nothing leaves the company, and in a list of proposals.",
    )


def _with_text(value: str | None, what: str) -> str | None:
    if value is not None and not value.strip():
        raise PydanticCustomError("empty_text", f"{what} needs something in it.")
    return value


class SentRequest(RequestModel):
    """A person confirms they sent the approved case; nothing is sent by the system."""

    note: str | None = Field(default=None, max_length=2000)


class ReplyRequest(RequestModel):
    outcome: ReplyOutcome
    note: str = Field(max_length=2000)

    @field_validator("note", mode="after")
    @classmethod
    def _note_has_text(cls, note: str) -> str:
        _with_text(note, "A reply")
        return note


class LegRequest(RequestModel):
    """A step of a reversal marked; "not applicable" needs a note that says why."""

    leg: ReversalLeg
    status: LegStatus
    note: str | None = Field(default=None, max_length=2000, validate_default=True)

    @field_validator("note", mode="after")
    @classmethod
    def _not_applicable_needs_a_note(cls, note: str | None, info: ValidationInfo) -> str | None:
        if info.data.get("status") == LegStatus.NOT_APPLICABLE and not (note or "").strip():
            raise PydanticCustomError("not_applicable_note", "Not applicable needs a note.")
        return _with_text(note, "A note")


class CloseRequest(RequestModel):
    """A claim or any other action needs a reason; a reversal closes on its legs."""

    reason: str | None = Field(default=None, max_length=2000)

    @field_validator("reason", mode="after")
    @classmethod
    def _reason_has_text(cls, reason: str | None) -> str | None:
        return _with_text(reason, "A reason")


class ResubmitRequest(RequestModel):
    note: str | None = Field(default=None, max_length=2000)


class ProposalPage(Paginated[Proposal]):
    pass


class ApprovalRequest(RequestModel):
    """A decision and a note; a rejection needs a note with something in it."""

    decision: ApprovalDecision
    note: str | None = Field(default=None, max_length=2000, validate_default=True)

    @field_validator("note", mode="after")
    @classmethod
    def _rejection_needs_a_reason(cls, note: str | None, info: ValidationInfo) -> str | None:
        if info.data.get("decision") == ApprovalDecision.REJECT and not (note or "").strip():
            raise PydanticCustomError("rejection_reason", "A rejection needs a reason.")
        return note


class ApprovalResult(ApiModel):
    proposal_id: str
    approval: ApprovalRecord
    state: ProposalState


class ComponentDetail(ApiModel):
    """One part of an action: what, for whom, how much, and whether it changes the books."""

    kind: ActionComponent
    recipient_kind: RecipientKind
    recipient_ref: str | None
    owner_team: str
    amount_vnd: int
    changes_books: bool


class ExportPack(ApiModel):
    """The pack as a document for a person to act on; nothing is sent."""

    proposal_id: str
    state: ProposalState
    title: str
    draft: BilingualText
    journal_lines: list[JournalLine]
    reference_dates: list[ReferenceDate]
    evidence_record_ids: list[str]
    notice: BilingualText
    head: str = Field(
        description="`<position>:<hash>` of the export event in this merchant's own trail, as the"
        " audit list shows it."
    )
    approvals: list[ApprovalRecord]
    components: list[ComponentDetail]
    action_amount_vnd: int
    finding_ids: list[str]
    finding_snapshot_hash: str
    exported_at: AwareDatetime


# --- Measures and recommendation ---------------------------------------------------------------


class Rate(ApiModel):
    """A rate with the counts it rests on; `bps` is null when the denominator is 0."""

    numerator: int
    denominator: int
    sample_orders: int
    bps: int | None
    low_volume: bool


class DeductionBreakdown(ApiModel):
    payment_fee_vnd: int
    commission_vnd: int
    withholding_vnd: int
    shipping_merchant_vnd: int
    penalties_vnd: int
    total_vnd: int
    assumed_card_rail_vnd: int


class SettlementSpeed(ApiModel):
    """The median is an exact decimal string, for example "2.5"."""

    median_days: str | None
    paid_count: int
    max_days: int | None
    on_time_rate_bps: int | None
    on_time: Rate
    unpaid_past_grace: int


class DifferenceCount(ApiModel):
    difference_type: DifferenceType
    count: int


class AgeingBucket(ApiModel):
    from_days: int
    to_days: int | None
    owed_vnd: int
    held_vnd: int


class HolderKind(StrEnum):
    """Who holds money not yet received: the carrier of a COD order, a marketplace, a payment
    gateway or a wallet. BANK: a bank transfer not made in full, which no one holds. CUSTOMER: an
    underpaid order, the customer still owes. UNKNOWN: no payment, cash, payments from more than
    one group, or a payment that only reported success."""

    CARRIER = "CARRIER"
    MARKETPLACE = "MARKETPLACE"
    WALLET = "WALLET"
    BANK = "BANK"
    GATEWAY = "GATEWAY"
    CUSTOMER = "CUSTOMER"
    UNKNOWN = "UNKNOWN"


class ReceivableStatus(StrEnum):
    """OVERDUE: a shortfall past its payment term. IN_TERM: still inside the term or its grace."""

    OVERDUE = "OVERDUE"
    IN_TERM = "IN_TERM"


class AgeBand(ApiModel):
    from_days: int
    to_days: int | None


class HolderRow(ApiModel):
    """One holder: its money not yet due, its overdue money and the overdue split by age band."""

    kind: HolderKind
    provider: str | None
    not_due_vnd: int
    not_due_count: int
    overdue_vnd: int
    overdue_count: int
    overdue_by_age_vnd: list[int]


class ReceivableItem(ApiModel):
    """One receivable of the list below the holders: its holder and, when overdue, its age."""

    order_id: str
    status: ReceivableStatus
    holder_kind: HolderKind
    provider: str | None
    amount_vnd: int
    age_days: int | None


class ReceivableHolders(ApiModel):
    """The merchant's receivables grouped by the holder of the money. The totals are those of the
    receivables list: not yet due is the findings still being watched, overdue the orders with a
    shortfall. `bands` are the ageing buckets, one amount per band in `overdueByAgeVnd`."""

    merchant_id: str
    cutoff_date: date
    bands: list[AgeBand]
    holders: list[HolderRow]
    items: list[ReceivableItem]
    not_due_vnd: int
    not_due_count: int
    overdue_vnd: int
    overdue_count: int
    overdue_by_age_vnd: list[int]


class MeasureRow(ApiModel):
    key: str
    orders: int
    in_transit_orders: int
    not_assessed_orders: int
    due_orders: int
    money_matched_bps: int | None
    fully_matched_bps: int | None
    money_matched: Rate
    fully_matched: Rate
    deductions_as_taken: DeductionBreakdown
    deductions_by_contract: DeductionBreakdown
    second_capture_fees_vnd: int
    other_deductions_vnd: int
    period_costs_vnd: int | None
    settled_orders: int
    gross_receivable_vnd: int
    effective_fee_bps: int | None
    contract_fee_bps: int | None
    total_deduction_rate_bps: int | None
    effective_fee: Rate
    contract_fee: Rate
    contract_fee_labels: list[LabelCode]
    total_deduction_rate: Rate
    settlement: SettlementSpeed
    unresolved: list[DifferenceCount]
    open_owed: ExposureBreakdown
    open_held: ExposureBreakdown
    ageing: list[AgeingBucket]
    oldest_owed_days: int | None
    oldest_held_days: int | None
    low_volume: bool


class CreditSummary(ApiModel):
    """Credits at merchant level; they cannot be assigned to a channel."""

    sales_credits_vnd: int
    refund_batches_vnd: int
    chargebacks_vnd: int
    bank_interest_vnd: int
    owner_topups_vnd: int
    other_credits_vnd: int


class MeasureSheet(ApiModel):
    merchant_id: str
    group_by: MeasureGroupBy
    rows: list[MeasureRow]
    total: MeasureRow
    credits: CreditSummary


class RevenueBridgeLine(StrEnum):
    """A line of the period revenue bridge, in reading order. Its amount is what it adds: money
    received, the fees, commission, contract deduction, seller shipping and penalty taken out of
    it (positive), the platform subsidy and the buyer's shipping inside it (negative), the orders
    whose sale no longer stands, money on the way inside its window, the open amounts owed
    (positive) and held for a customer (negative), the cash-day reporting convention, and the
    standing orders not yet assessed."""

    SALES_RECEIVED = "SALES_RECEIVED"
    PAYMENT_FEE = "PAYMENT_FEE"
    COMMISSION = "COMMISSION"
    CONTRACT_DEDUCTION = "CONTRACT_DEDUCTION"
    SELLER_SHIPPING = "SELLER_SHIPPING"
    LATE_DELIVERY_PENALTY = "LATE_DELIVERY_PENALTY"
    PLATFORM_SUBSIDY = "PLATFORM_SUBSIDY"
    BUYER_SHIPPING = "BUYER_SHIPPING"
    RETURNS_AND_CANCELLATIONS = "RETURNS_AND_CANCELLATIONS"
    ON_THE_WAY = "ON_THE_WAY"
    OPEN_OWED = "OPEN_OWED"
    OPEN_HELD = "OPEN_HELD"
    CASH_DAY_CONVENTION = "CASH_DAY_CONVENTION"
    NOT_ASSESSED = "NOT_ASSESSED"


class BridgeAmount(ApiModel):
    line: RevenueBridgeLine
    amount_vnd: int
    labels: list[LabelCode]


class RevenueBridge(ApiModel):
    """One channel's bridge, or all channels' (key `ALL`). `lines` holds every line in reading
    order, zero amounts included; they add up to `grossRevenueVnd`, the seller basis of the
    `standingOrders` (orders neither cancelled nor returned)."""

    key: str
    orders: int
    standing_orders: int
    lines: list[BridgeAmount]
    gross_revenue_vnd: int


class NonSalesCreditKind(StrEnum):
    OWNER_TOPUP = "OWNER_TOPUP"
    BANK_INTEREST = "BANK_INTEREST"
    UNKNOWN_ORIGIN = "UNKNOWN_ORIGIN"
    UNATTRIBUTED_PAYOUT = "UNATTRIBUTED_PAYOUT"


class NonSalesCredit(ApiModel):
    """A bank credit that is not sales money, kept and classified. `needsVerification` flags a
    credit of unknown origin for a person to check; it is never a finding of a breach."""

    statement_line_id: str
    kind: NonSalesCreditKind
    amount_vnd: int
    booking_date: date
    needs_verification: bool
    candidate_order_ids: list[str]


class CreditReconcilingLine(StrEnum):
    CASH_AT_COUNTER = "CASH_AT_COUNTER"
    REFUND_BATCHES = "REFUND_BATCHES"
    CHARGEBACKS = "CHARGEBACKS"
    COSTS_NETTED_IN_PAYOUTS = "COSTS_NETTED_IN_PAYOUTS"
    PAYOUT_DIFFERENCES = "PAYOUT_DIFFERENCES"
    NOT_RECONCILED_BY_LINE = "NOT_RECONCILED_BY_LINE"


class CreditReconcilingAmount(ApiModel):
    """One line from the statement's sales credits to the sales money received, signed."""

    line: CreditReconcilingLine
    amount_vnd: int


class BankCreditBridge(ApiModel):
    """Every credit of the statement: `totalCreditsVnd` = `salesCreditsVnd` +
    `nonSalesCreditsVnd`, and the non-sales items add up to `nonSalesCreditsVnd`. Then
    `salesCreditsVnd` plus the `reconciling` lines, in reading order, is `salesReceivedVnd`, the
    sales money received order by order (the first line of the revenue bridge)."""

    total_credits_vnd: int
    sales_credits_vnd: int
    sales_credit_lines: int
    non_sales_credits_vnd: int
    items: list[NonSalesCredit]
    reconciling: list[CreditReconcilingAmount]
    sales_received_vnd: int


class OrderRevenue(ApiModel):
    """One order's share of the bridge. `lines` holds, in reading order, only the amounts that are
    not zero; they add up to `grossRevenueVnd`, the seller basis of an order whose sale still
    stands (`standing`: neither cancelled nor returned) and 0 of any other."""

    order_id: str
    channel: str
    order_date: date
    standing: bool
    lines: list[BridgeAmount]
    gross_revenue_vnd: int


class PeriodRevenue(ApiModel):
    """The merchant's revenue of the data period, bridged from the money received, for review.
    It is not a tax return. `orders` holds every order's share, by order date: for each line and
    channel, the amounts of the orders add up to the line. It is empty in the sample, whose totals
    are invented."""

    merchant_id: str
    period_from: date | None
    period_to: date
    channels: list[RevenueBridge]
    total: RevenueBridge
    orders: list[OrderRevenue]
    bank_credits: BankCreditBridge


class Ratio(ApiModel):
    """A rate as two integers; it is compared by cross-multiplication, never by a float."""

    numerator: int
    denominator: int


class ProviderFacts(ApiModel):
    """What the rules know of one provider on a channel."""

    provider: str
    method: str | None
    measures: MeasureRow | None
    provider_settled_orders: int
    provider_low_volume: bool
    attributable_exceptions: int
    attributable_owed_vnd: int
    counterparty_risk: bool
    orders_per_payout: Ratio | None


class Figure(ApiModel):
    """A figure with the status that says what it rests on."""

    label: str
    value_vnd: int | None
    value_bps: int | None
    status: FigureStatus
    source: str | None
    code: FigureCode | None = None
    caption: BilingualText | None = None
    value_vnd_high: int | None = None
    value_bps_high: int | None = None
    value_count: int | None = None
    value_business_days: int | None = None
    value_days: str | None = None
    ratio: Ratio | None = None
    labels: list[LabelCode] = []
    excludes_vat: bool = False
    term_id: str | None = None
    product_text: str | None = None
    product_label: BilingualText | None = None
    source_url: str | None = None
    effective_date: date | None = None
    retrieved_on: date | None = None
    priced_on: list[str] = Field(
        default=[],
        description=(
            "Providers whose contract rows priced this cost; set on a block's top-choice and "
            "current costs."
        ),
    )


class VpbankBlock(ApiModel):
    service: str
    fit: VpbankFit
    comparison: list[Figure]
    better_if: str | None
    covers: CoveredType | None = None
    ranking: VpbankRanking = VpbankRanking.NOT_RANKED
    not_ranked_reasons: list[NotRankedReason] = []
    better_if_text: BilingualText | None = None


class ChannelVerdict(ApiModel):
    channel: str
    provider: str | None
    verdict: Verdict
    rule: str
    summary: str
    evidence: list[Figure]
    vpbank: VpbankBlock | None
    reason: BilingualText | None = None
    alternative_provider: str | None = None
    moved_providers: list[str] = []
    add_method: AddMethod | None = None
    providers: list[ProviderFacts] = []
    vpbank_blocks: list[VpbankBlock] = []


class Recommendation(ApiModel):
    merchant_id: str
    source: RecommendationSource
    input_hash: str
    generated_at: AwareDatetime
    verdicts: list[ChannelVerdict]
    merchant_verdicts: list[ChannelVerdict] = []


# --- Customer credits tied to no order (F06) ---------------------------------------------------


class CreditStatus(StrEnum):
    """OPEN: no decision closes the credit. CONFIRMED: a person named the order. NO_MATCH: a person
    found that no suggested order fits."""

    OPEN = "OPEN"
    CONFIRMED = "CONFIRMED"
    NO_MATCH = "NO_MATCH"


class CreditDecisionKind(StrEnum):
    CONFIRM = "CONFIRM"
    REJECT = "REJECT"
    NONE_FITS = "NONE_FITS"


class CreditSuggestion(ApiModel):
    """An order that may be the sale behind a credit, ranked by structured fields only: the amount,
    the days between the order and the credit, the payment method and whether it is already paid."""

    order_id: str
    rank: int
    order_time: AwareDatetime
    channel: str
    due_vnd: int = Field(description="What the order still owes.")
    amount_difference_vnd: int = Field(description="The credit less what the order owes.")
    days_before_credit: int


class CreditDecisionRecord(ApiModel):
    """The latest decision of a credit that still stands."""

    decided_by_id: str
    decided_by_name: str
    decided_at: AwareDatetime


class UnmatchedCredit(ApiModel):
    statement_line_id: str
    booking_date: Day
    amount_vnd: int
    status: CreditStatus
    confirmed_order_id: str | None
    suggestions: list[CreditSuggestion] = Field(
        description="The best candidates not rejected and not confirmed for another credit."
    )
    candidate_count: int = Field(description="Every order that qualifies, before the list is cut.")
    rejected_order_ids: list[str]
    decision: CreditDecisionRecord | None


class UnmatchedCreditSummary(ApiModel):
    """Counts over every untied credit of the merchant, whatever the filter."""

    open_count: int
    open_amount_vnd: int
    confirmed_count: int
    no_match_count: int
    booked_without_credit_count: int
    """Orders the books record as received through the bank with no credit: the fourth tab."""


class UnmatchedCreditPage(Paginated[UnmatchedCredit]):
    summary: UnmatchedCreditSummary


class CreditDecisionRequest(RequestModel):
    decision: CreditDecisionKind
    order_id: str | None = Field(default=None, max_length=64)


# --- Consents and audit ------------------------------------------------------------------------


class Consent(ApiModel):
    merchant_id: str
    purpose: ConsentPurpose
    status: ConsentStatus
    user_id: str | None
    text_version: str | None
    recorded_at: AwareDatetime | None


# The versions of the consent texts the web app shows (i18n/*/channels.ts), by purpose.
CONSENT_TEXT_VERSIONS: dict[ConsentPurpose, tuple[str, ...]] = {
    ConsentPurpose.BANK_ADVISORY: (
        "bank-advisory-2026-12-18-v2-vi",
        "bank-advisory-2026-12-18-v2-en",
    ),
    ConsentPurpose.FINANCING_PRECHECK: (
        "financing-precheck-2026-12-18-v2-vi",
        "financing-precheck-2026-12-18-v2-en",
    ),
}


class ConsentRequest(RequestModel):
    purpose: ConsentPurpose
    decision: ConsentDecision
    text_version: str = Field(max_length=64)

    @field_validator("text_version", mode="after")
    @classmethod
    def _text_version_is_required(cls, value: str, info: ValidationInfo) -> str:
        if not value.strip():
            raise PydanticCustomError("text_version_required", "A text version is required.")
        if any(c.isspace() or unicodedata.category(c) in ("Cc", "Cf") for c in value):
            raise PydanticCustomError(
                "text_version_plain",
                "A text version has no spaces or control characters.",
            )
        purpose = info.data.get("purpose")
        if purpose is not None and value not in CONSENT_TEXT_VERSIONS[purpose]:
            raise PydanticCustomError("text_version_unknown", "This text version is not known.")
        return value


class ConsentList(Listed[Consent]):
    pass


class AuditEvent(ApiModel):
    sequence: int = Field(
        description="The event's position in this merchant's own trail, numbered from 1."
    )
    occurred_at: AwareDatetime
    actor_kind: ActorKind
    actor_id: str
    actor_display_name: str
    actor_role: UserRole | None
    merchant_id: str | None
    event_type: AuditEventType
    subject_type: SubjectType
    subject_id: str
    payload: dict[str, JsonValue]
    previous_hash: str | None = Field(
        description="The hash of the previous event in this merchant's own trail; null for the"
        " first."
    )
    hash: str = Field(
        description="The event's hash in this merchant's own trail: made from its own fields, its"
        " position and the previous hash."
    )


class AuditEventPage(Paginated[AuditEvent]):
    pass


# --- Bank --------------------------------------------------------------------------------------


class BankMerchantSummary(ApiModel):
    merchant: MerchantRef
    consent: Consent
    totals: OverviewTotals
    recommendation: Recommendation | None


# --- Reference ---------------------------------------------------------------------------------


class RootCause(ApiModel):
    code: str
    name_vi: str
    name_en: str | None
    is_exception: bool
    difficulty: str
    loss_stage: str
    default_owner: str | None


class RootCauseList(Listed[RootCause]):
    pass


class RuleParameter(ApiModel):
    key: str
    value: str
    kind: ParameterKind
    source: str


class RuleParameterList(Listed[RuleParameter]):
    pass
