"""The values the action policy returns (design 4.7, 5.2, 5.5). Plain frozen values with no logic;
the decision that fills them is `mra.core.policy`, which re-exports every name here."""

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date
from enum import StrEnum

from mra.core.policy_table import Action, ApprovalRule, Recipient, ReferenceDateKind
from mra.core.records import OrderId


class NoActionReason(StrEnum):
    MATCHED = "MATCHED"
    NOT_ASSESSED = "NOT_ASSESSED"
    DEFERRED = "DEFERRED"


class NoRecheckReason(StrEnum):
    AWAITING_DELIVERY = "AWAITING_DELIVERY"  # nothing has started the payout clock


@dataclass(frozen=True, slots=True)
class ActionPolicy:
    """What holds for one order now: the row of its cause with the order's own changes."""

    cause_code: str
    allowed: tuple[Action, ...]
    required: tuple[Action, ...]
    one_of: tuple[Action, ...]
    never: tuple[Action, ...]
    customer_contact_forbidden: bool
    wait_only: bool  # true exactly when the decision is a `Wait`
    in_window: bool  # the assessment's difference type is DELAY (design 3.6, 4.7 C4)
    recipients: Mapping[Action, Recipient]
    """Each allowed component other than WAIT -> its recipient for this order, the holder resolved;
    empty on a Wait and on a matched or not-assessed order (a deferred answer keeps its plan's)."""


@dataclass(frozen=True, slots=True)
class Waiting:
    """Money still due inside its window. Exactly one of `recheck_date` and `no_recheck_reason` is
    set."""

    still_due_vnd: int
    recheck_date: date | None
    no_recheck_reason: NoRecheckReason | None


@dataclass(frozen=True, slots=True)
class UncoveredFinding:
    finding_id: str
    code: str


@dataclass(frozen=True, slots=True)
class DraftFacts:
    """The facts a stand-in text is written from: the figures and records of the decision."""

    cause_code: str
    amounts: Mapping[str, int]
    dates: Mapping[str, date]
    references: tuple[str, ...]
    components: tuple[str, ...]
    recipient: str


@dataclass(frozen=True, slots=True)
class NoAction:
    order_id: OrderId
    cause_code: str
    policy: ActionPolicy
    reason: NoActionReason
    answer_changes_plan: bool
    """True means what `decide` returned holds only until a person answers and the answer decides
    the plan that follows: the caller must not store it and calls `decide` again with the answer.
    Always false on a `NoAction`."""


@dataclass(frozen=True, slots=True)
class Wait:
    order_id: OrderId
    cause_code: str
    policy: ActionPolicy
    waiting: Waiting
    owner_team: str
    uncovered: tuple[UncoveredFinding, ...]
    needs_person: bool
    note_vi: str
    note_en: str
    facts: DraftFacts
    answer_changes_plan: bool
    """True means what `decide` returned holds only until a person answers and the answer decides
    the plan that follows: the caller must not store it and calls `decide` again with the answer.
    Always false on a `Wait`."""


@dataclass(frozen=True, slots=True)
class PlannedComponent:
    kind: Action
    recipient_kind: Recipient
    recipient_ref: str | None
    owner_team: str
    amount_vnd: int
    changes_books: bool


@dataclass(frozen=True, slots=True)
class JournalLine:
    order_id: OrderId
    account_code: str
    debit_vnd: int
    credit_vnd: int


@dataclass(frozen=True, slots=True)
class ReferenceDate:
    kind: ReferenceDateKind
    on: date
    is_legal: bool
    source: str


@dataclass(frozen=True, slots=True)
class ApprovalRequirement:
    approvals_required: int
    rule: ApprovalRule
    text_vi: str
    text_en: str


@dataclass(frozen=True, slots=True)
class ProposalPlan:
    order_id: OrderId
    cause_code: str
    policy: ActionPolicy
    finding_ids: tuple[str, ...]
    order_ids: tuple[OrderId, ...]
    components: tuple[PlannedComponent, ...]
    recipient_kind: Recipient
    recipient_ref: str | None
    owner_team: str
    action_amount_vnd: int
    changes_books: bool
    approval: ApprovalRequirement
    journal_lines: tuple[JournalLine, ...]
    reference_dates: tuple[ReferenceDate, ...]
    waiting: Waiting | None  # set when money is also still due inside the window
    uncovered: tuple[UncoveredFinding, ...]  # findings on the order that this action does not cover
    needs_person: bool
    determination_subject: str | None
    draft_vi: str
    draft_en: str
    facts: DraftFacts
    answer_changes_plan: bool
    """True means what `decide` returned holds only until a person answers and the answer decides
    the plan that follows: the caller must not store it and calls `decide` again with the answer.
    It is true only before an answer, for a cause whose row has another form once answered."""
