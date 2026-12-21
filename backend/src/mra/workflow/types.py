"""Enums and value types of the workflow store.

Enum values are upper snake case and equal the API contract's values of the same meaning.
Datetimes are timezone-aware UTC. Money is an `int` number of VND.
"""

import re
import unicodedata
from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import date, datetime
from enum import StrEnum

from mra.workflow.db import snapshot_identity_hash
from mra.workflow.errors import InvalidInput

HIDDEN_CATEGORIES = frozenset({"Cc", "Cf", "Zs", "Zl", "Zp"})
HASH_PATTERN = re.compile(r"[0-9a-f]{64}")
HEAD_PATTERN = re.compile(r"([1-9][0-9]{0,18}):([0-9a-f]{64})")
MAX_SEQUENCE = 2**63 - 1  # SQLite's largest integer, so a head can name any stored sequence


class ActorKind(StrEnum):
    USER = "USER"
    AGENT = "AGENT"
    SYSTEM = "SYSTEM"


class Role(StrEnum):
    MERCHANT_OWNER = "MERCHANT_OWNER"
    MERCHANT_ACCOUNTANT = "MERCHANT_ACCOUNTANT"
    SECOND_APPROVER = "SECOND_APPROVER"
    BANK_STAFF = "BANK_STAFF"


class ProposalState(StrEnum):
    NEEDS_DETERMINATION = "NEEDS_DETERMINATION"
    PROPOSED = "PROPOSED"
    AWAITING_SECOND = "AWAITING_SECOND"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"
    DEFERRED = "DEFERRED"
    SUPERSEDED = "SUPERSEDED"
    EXPORTED = "EXPORTED"
    SENT = "SENT"
    CLOSED = "CLOSED"


class CaseStage(StrEnum):
    """Where a case stands in its life (feature list F20): draft, awaiting approval, approved,
    sent, closed. A returned proposal is back in drafting."""

    DRAFT = "DRAFT"
    AWAITING_APPROVAL = "AWAITING_APPROVAL"
    APPROVED = "APPROVED"
    SENT = "SENT"
    CLOSED = "CLOSED"


_STAGES = {
    ProposalState.NEEDS_DETERMINATION: CaseStage.DRAFT,
    ProposalState.REJECTED: CaseStage.DRAFT,
    ProposalState.PROPOSED: CaseStage.AWAITING_APPROVAL,
    ProposalState.AWAITING_SECOND: CaseStage.AWAITING_APPROVAL,
    ProposalState.APPROVED: CaseStage.APPROVED,
    ProposalState.EXPORTED: CaseStage.APPROVED,
    ProposalState.SENT: CaseStage.SENT,
    ProposalState.CLOSED: CaseStage.CLOSED,
}


def case_stage(state: ProposalState) -> CaseStage | None:
    """The stage of a proposal's state; None for a superseded or deferred one, which has left the
    lifecycle."""
    return _STAGES.get(state)


class ClosureKind(StrEnum):
    """How a case closes: a claim on a matching credit or an approver's reason, a reversal on its
    four legs, any other action on an approver's reason."""

    CLAIM = "CLAIM"
    REVERSAL = "REVERSAL"
    ACTION = "ACTION"


class CloseBasis(StrEnum):
    BANK_CREDIT = "BANK_CREDIT"
    APPROVER = "APPROVER"
    LEGS = "LEGS"


class LegStatus(StrEnum):
    """A mark on one leg of a reversal; OPEN takes back an earlier mark."""

    OPEN = "OPEN"
    DONE = "DONE"
    NOT_APPLICABLE = "NOT_APPLICABLE"


class ReplyOutcome(StrEnum):
    """The partner's answer as a person recorded it."""

    ACCEPTED = "ACCEPTED"
    DISPUTED = "DISPUTED"


class Decision(StrEnum):
    APPROVE = "APPROVE"
    REJECT = "REJECT"


class ProposalSource(StrEnum):
    DETERMINISTIC = "DETERMINISTIC"
    LIVE = "LIVE"


class ApprovalRule(StrEnum):
    AMOUNT_ABOVE_THRESHOLD = "AMOUNT_ABOVE_THRESHOLD"
    CHANGES_BOOKS = "CHANGES_BOOKS"
    SINGLE_APPROVAL = "SINGLE_APPROVAL"


class ComponentKind(StrEnum):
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


class DeterminationAnswer(StrEnum):
    ACCEPT_RULES = "ACCEPT_RULES"
    ACCEPT_AGENT = "ACCEPT_AGENT"
    ACCEPT_GATEWAY_LINK = "ACCEPT_GATEWAY_LINK"
    ACCEPT_OMS_LINK = "ACCEPT_OMS_LINK"
    DEFER = "DEFER"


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


class SubjectType(StrEnum):
    ORDER = "ORDER"
    FINDING = "FINDING"
    INVESTIGATION = "INVESTIGATION"
    PROPOSAL = "PROPOSAL"
    CONSENT = "CONSENT"
    RECOMMENDATION = "RECOMMENDATION"
    BANK_LINE = "BANK_LINE"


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


def as_enum[E: StrEnum](enum_type: type[E], value: object, name: str) -> E:
    """The enum member for a member or for its plain string value; anything else is refused."""
    if isinstance(value, enum_type):
        return value
    if isinstance(value, str):
        try:
            return enum_type(value)
        except ValueError:
            pass
    raise InvalidInput(f"{name} is not a valid {enum_type.__name__}")


def check_id(name: str, value: object) -> None:
    """An id is non-empty text with no control, format or space character anywhere."""
    if (
        not isinstance(value, str)
        or not value
        or any(unicodedata.category(char) in HIDDEN_CATEGORIES for char in value)
    ):
        raise InvalidInput(f"{name} must be non-empty text without control or space characters")


def check_text(name: str, value: object) -> None:
    if not isinstance(value, str):
        raise InvalidInput(f"{name} must be text")


def _check_name(name: str, value: object) -> None:
    if not isinstance(value, str) or not value or value != value.strip():
        raise InvalidInput(f"{name} must be non-empty and have no surrounding whitespace")


@dataclass(frozen=True)
class Actor:
    """Who performs a call; recorded on every row it writes."""

    kind: ActorKind
    actor_id: str
    display_name: str
    role: Role | None
    merchant_id: str | None

    def __post_init__(self) -> None:
        object.__setattr__(self, "kind", as_enum(ActorKind, self.kind, "kind"))
        if self.role is not None:
            object.__setattr__(self, "role", as_enum(Role, self.role, "role"))
        check_id("actor_id", self.actor_id)
        _check_name("display_name", self.display_name)
        if self.merchant_id is not None:
            check_id("merchant_id", self.merchant_id)


@dataclass(frozen=True)
class Component:
    kind: ComponentKind
    recipient_kind: RecipientKind
    recipient_ref: str | None
    owner_team: str
    amount_vnd: int
    changes_books: bool

    def __post_init__(self) -> None:
        object.__setattr__(self, "kind", as_enum(ComponentKind, self.kind, "kind"))
        object.__setattr__(
            self, "recipient_kind", as_enum(RecipientKind, self.recipient_kind, "recipient_kind")
        )
        if self.recipient_ref is not None:
            check_text("recipient_ref", self.recipient_ref)
        check_text("owner_team", self.owner_team)
        if not isinstance(self.changes_books, bool):
            raise InvalidInput("changes_books must be true or false")


@dataclass(frozen=True)
class NewProposal:
    finding_ids: tuple[str, ...]
    components: tuple[Component, ...]
    action_amount_vnd: int
    approvals_required: int
    approval_rule: ApprovalRule
    approval_rule_text: str
    finding_snapshot: dict[str, object]
    draft_vi: str
    draft_en: str
    source: ProposalSource
    investigation_id: str | None = None
    determination_subject: str | None = None

    def __post_init__(self) -> None:
        if isinstance(self.finding_ids, str) or not isinstance(self.finding_ids, tuple | list):
            raise InvalidInput("finding_ids must be a tuple or list of ids")
        if not self.finding_ids:
            raise InvalidInput("finding_ids is empty")
        for finding_id in self.finding_ids:
            check_id("finding_id", finding_id)
        object.__setattr__(self, "finding_ids", tuple(self.finding_ids))
        if not isinstance(self.components, tuple | list) or any(
            not isinstance(c, Component) for c in self.components
        ):
            raise InvalidInput("components must be a tuple or list of Component")
        object.__setattr__(self, "components", tuple(self.components))
        object.__setattr__(
            self, "approval_rule", as_enum(ApprovalRule, self.approval_rule, "approval_rule")
        )
        object.__setattr__(self, "source", as_enum(ProposalSource, self.source, "source"))
        check_text("approval_rule_text", self.approval_rule_text)
        check_text("draft_vi", self.draft_vi)
        check_text("draft_en", self.draft_en)
        if self.investigation_id is not None:
            check_text("investigation_id", self.investigation_id)
        if self.determination_subject is not None:
            check_id("determination_subject", self.determination_subject)


@dataclass(frozen=True)
class Approval:
    proposal_id: str
    user_id: str
    display_name: str
    role: Role
    decision: Decision
    note: str | None
    decided_at: datetime


@dataclass(frozen=True)
class LegRecord:
    """One mark on one leg of a reversal: who, when, and what."""

    leg: str
    status: LegStatus
    note: str | None
    user_id: str
    display_name: str
    role: Role
    recorded_at: datetime


@dataclass(frozen=True)
class ReplyRecord:
    """The partner's reply as a person recorded it; the system receives nothing by itself."""

    outcome: ReplyOutcome
    note: str
    user_id: str
    display_name: str
    role: Role
    recorded_at: datetime


@dataclass(frozen=True)
class CreditSeen:
    """A bank credit the caller found for a claim: the line, its amount and its booking date."""

    statement_line_id: str
    amount_vnd: int
    booking_date: date


@dataclass(frozen=True)
class Proposal:
    proposal_id: str
    merchant_id: str
    state: ProposalState
    finding_ids: tuple[str, ...]
    components: tuple[Component, ...]
    action_amount_vnd: int
    changes_books: bool
    approvals_required: int
    approval_rule: ApprovalRule
    approval_rule_text: str
    finding_snapshot: dict[str, object]
    finding_snapshot_hash: str
    draft_vi: str
    draft_en: str
    source: ProposalSource
    investigation_id: str | None
    determination_subject: str | None
    approvals: tuple[Approval, ...]
    created_at: datetime
    created_by_id: str
    closure_kind: ClosureKind = ClosureKind.ACTION
    sent_at: datetime | None = None
    sent_by: str | None = None
    closed_at: datetime | None = None
    closed_by: str | None = None
    close_basis: CloseBasis | None = None
    close_reason: str | None = None
    closing_credit_id: str | None = None
    legs: tuple[LegRecord, ...] = ()
    replies: tuple[ReplyRecord, ...] = ()

    @property
    def substance_hash(self) -> str:
        """The hash of what the proposal rests on, from its stored snapshot without its wording
        (`snapshot_identity_hash`): what every check of a changed finding compares. It equals
        `finding_snapshot_hash` for a proposal created or reworded since wording was left out of
        that hash, and is computed the same way for one stored before."""
        return snapshot_identity_hash(self.finding_snapshot)


@dataclass(frozen=True)
class Determination:
    determination_id: str
    merchant_id: str
    subject_id: str
    question: str
    answer: DeterminationAnswer
    note: str
    user_id: str
    display_name: str
    role: Role
    recorded_at: datetime


@dataclass(frozen=True)
class Consent:
    merchant_id: str
    purpose: ConsentPurpose
    status: ConsentStatus
    user_id: str | None
    display_name: str | None
    text_version: str | None
    recorded_at: datetime | None


@dataclass(frozen=True)
class AuditEvent:
    sequence: int
    occurred_at: datetime
    actor_kind: ActorKind
    actor_id: str
    actor_display_name: str
    actor_role: Role | None
    merchant_id: str | None
    event_type: AuditEventType
    subject_type: SubjectType
    subject_id: str
    payload: dict[str, object]
    previous_hash: str | None
    hash: str


@dataclass(frozen=True)
class TrailEvent:
    """One event as it stands in its merchant's own trail: numbered from 1 within that merchant,
    chained to the merchant's previous entry, and hashed from its own fields, its position and
    that previous hash. `event` is the stored event it comes from."""

    position: int
    previous_hash: str | None
    hash: str
    event: AuditEvent


@dataclass(frozen=True)
class ChainHead:
    """One event of the audit trail, written `<sequence>:<hash>`, to be recorded elsewhere.

    A head recorded outside the database pins the trail up to that event: a later check given
    it finds the event missing (the trail was cut) or changed (the trail was rewritten).
    """

    sequence: int
    hash: str

    def __post_init__(self) -> None:
        if isinstance(self.sequence, bool) or not isinstance(self.sequence, int):
            raise InvalidInput("a chain head's sequence must be an integer")
        if not 1 <= self.sequence <= MAX_SEQUENCE:
            raise InvalidInput(f"a chain head's sequence must be from 1 to {MAX_SEQUENCE}")
        if not isinstance(self.hash, str) or not HASH_PATTERN.fullmatch(self.hash):
            raise InvalidInput("a chain head's hash must be 64 lowercase hex characters")

    def __str__(self) -> str:
        return f"{self.sequence}:{self.hash}"

    @classmethod
    def parse(cls, text: str) -> "ChainHead":
        """Read `<sequence>:<hash>` exactly as `str()` writes it; anything else is refused.

        The pattern allows at most 19 digits, so the text is never converted to a huge number.
        """
        found = HEAD_PATTERN.fullmatch(text) if isinstance(text, str) else None
        if found is None:
            raise InvalidInput("a chain head is <sequence>:<hash> (64 lowercase hex characters)")
        return cls(int(found[1]), found[2])


@dataclass(frozen=True)
class ExportPack:
    proposal_id: str
    merchant_id: str
    state: ProposalState
    finding_ids: tuple[str, ...]
    components: tuple[Component, ...]
    action_amount_vnd: int
    draft_vi: str
    draft_en: str
    approvals: tuple[Approval, ...]
    finding_snapshot_hash: str
    exported_at: datetime
    head: ChainHead
    notice_vi: str = "Không có gì được gửi đi."
    notice_en: str = "Nothing was sent."


@dataclass(frozen=True)
class ChainReport:
    ok: bool
    events_checked: int
    first_bad_sequence: int | None
    reason: str | None
    head: ChainHead | None = None


class InvestigationStatus(StrEnum):
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"


class CaseShown(StrEnum):
    LIVE = "LIVE"
    RULES_ONLY = "RULES_ONLY"
    NO_ACTION = "NO_ACTION"
    NOTHING = "NOTHING"


class DecisionKind(StrEnum):
    NO_ACTION = "NO_ACTION"
    WAIT = "WAIT"
    PROPOSAL_PLAN = "PROPOSAL_PLAN"


@dataclass(frozen=True)
class NewInvestigation:
    """One run's work as the batch hands it over (design 4.5)."""

    investigation_id: str
    order_id: str
    source: ProposalSource
    status: InvestigationStatus
    failure_class: str | None
    tier: str | None
    model_asked: str | None
    model_served: str | None
    effort: str | None
    prompt_version: str | None
    input_hash: str
    input_tokens: int
    output_tokens: int
    cache_write_tokens: int
    cache_read_tokens: int
    cost_microcents: int
    result: dict[str, object] | None
    facts: tuple[dict[str, object], ...] | None
    steps: tuple[dict[str, object], ...]
    started_at: datetime
    completed_at: datetime
    # the owner code the model wrote when the checker replaced it; with a result only
    answered_owner: str | None = field(default=None, kw_only=True)


@dataclass(frozen=True)
class StoredRef:
    investigation_id: str
    attempt: int


@dataclass(frozen=True)
class NewCaseRun:
    """The check and agreement one run got in a case; exactly one of `new` and `reused`."""

    new: NewInvestigation | None
    reused: StoredRef | None
    servable: bool
    disposition: str
    outcomes: Mapping[str, str]
    issues: tuple[tuple[str, str, str], ...]
    owner_replaced_with: str | None
    text_replaced: bool
    agreement: str


@dataclass(frozen=True)
class NewCase:
    order_id: str
    run_id: str
    decision_kind: DecisionKind
    shown: CaseShown
    agreement: str
    escalation: tuple[str, ...]
    finding_facts: Mapping[str, int | str]
    runs: tuple[NewCaseRun, ...]
    shown_position: int | None


@dataclass(frozen=True)
class RecordedCase:
    case_id: str
    stored: bool


@dataclass(frozen=True)
class StoredInvestigation(NewInvestigation):
    attempt: int
    recorded_at: datetime
    recorded_by_id: str


@dataclass(frozen=True)
class StoredCheck:
    case_id: str
    position: int
    reused: bool
    servable: bool
    disposition: str
    outcomes: Mapping[str, str]
    issues: tuple[tuple[str, str, str], ...]
    owner_replaced_with: str | None
    text_replaced: bool
    agreement: str


@dataclass(frozen=True)
class InvestigationView:
    investigation: StoredInvestigation
    check: StoredCheck
    finding_facts: Mapping[str, int | str]


@dataclass(frozen=True)
class CaseView:
    case_id: str
    order_id: str
    run_id: str
    decision_kind: DecisionKind
    shown: CaseShown
    agreement: str
    escalation: tuple[str, ...]
    recorded_at: datetime
    shown_run: InvestigationView | None
