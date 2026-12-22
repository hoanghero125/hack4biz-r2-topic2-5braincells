"""The engine's results and the store's rows as the contract's answers.

This module reads the store and maps values: a core string becomes the contract's enum of the same
value, a figure becomes a field. It holds no rule. Which order decides a finding, its figures, its
state and its rank come from `mra.core.queue`; the policy's decisions come from `mra.core.policy`.
"""

from collections.abc import Iterable, Mapping, Sequence, Set
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any, Protocol, TypedDict

from mra.api.schemas import (
    ActionComponent,
    ActorKind,
    ApprovalDecision,
    ApprovalRecord,
    ApprovalRule,
    AuditEvent,
    AuditEventType,
    BilingualText,
    BookItem,
    BooksGap,
    CaseLeg,
    CaseStage,
    CloseBasis,
    ClosureKind,
    ComponentDetail,
    Consent,
    ConsentPurpose,
    ConsentStatus,
    DemoUser,
    DifferenceType,
    DueLine,
    DuePart,
    EntitlementBasis,
    EvidenceKind,
    EvidenceRecord,
    ExportPack,
    FeeTerms,
    Finding,
    FindingState,
    InvestigationSource,
    JournalLine,
    LabelCode,
    LegStatus,
    LinkConflict,
    MissingCredit,
    MoneyPosition,
    NoRecheckReason,
    OrderDetail,
    PartnerReply,
    PricedOn,
    Priority,
    ProposalRef,
    ProposalState,
    RecipientKind,
    RecordedDetermination,
    RecordStatus,
    ReferenceDate,
    ReferenceDateKind,
    ReplyOutcome,
    ReversalLeg,
    SubjectType,
    TieStrength,
    UncoveredFinding,
    UserRole,
    Waiting,
)
from mra.api.schemas import DeterminationAnswer as AnswerCode
from mra.api.schemas import Proposal as ProposalAnswer
from mra.core.calendar import local_time
from mra.core.evidence_rows import EvidenceRow
from mra.core.evidence_rows import MissingCredit as CoreMissingCredit
from mra.core.params import DEFAULT_CASE_PARAMS, RuleParams
from mra.core.pipeline import MerchantRun
from mra.core.policy import ProposalPlan, Wait
from mra.core.policy_types import UncoveredFinding as PolicyUncovered
from mra.core.policy_types import Waiting as PolicyWaiting
from mra.core.queue import (
    PolicyDecision,
    QueueEntry,
    awaits,
    current_proposal,
    decision_now,
    determination_subject,
    entry_state,
    has_verdict,
    lacks_second_approver,
    put_off,
)
from mra.core.records import OrderId
from mra.core.sizing import OrderAssessment
from mra.core.working import BooksGap as CoreBooksGap
from mra.core.working import DueLine as CoreDueLine
from mra.core.working import FeeTerms as CoreFeeTerms
from mra.core.working import PricedOn as CorePricedOn
from mra.proposals import current_snapshot_hash
from mra.workflow import (
    Approval,
    ChainHead,
    Determination,
    DeterminationAnswer,
    Proposal,
    TrailEvent,
    WorkflowStore,
    case_stage,
)
from mra.workflow import ClosureKind as StoredClosureKind
from mra.workflow import Consent as StoredConsent
from mra.workflow import ExportPack as StoredPack

# The tables a finding's evidence cites, as the contract names the kind of record.
EVIDENCE_KINDS: Mapping[str, EvidenceKind] = {
    "order": EvidenceKind.ORDER,
    "payment": EvidenceKind.PAYMENT,
    "settlement_line": EvidenceKind.PAYOUT_LINE,
    "bank_statement": EvidenceKind.BANK_LINE,
    "shipment": EvidenceKind.SHIPMENT,
    "contract": EvidenceKind.CONTRACT_ROW,
    "receivable": EvidenceKind.BOOK_ROW,
    "refund": EvidenceKind.REFUND,
    "cash_day": EvidenceKind.CASH_DAY,
}


# --- What the run says about an order ---------------------------------------------------------


class AssessmentFields(TypedDict):
    root_cause: str | None
    difference_type: DifferenceType
    exposure_vnd: int | None
    is_exception: bool | None
    labels: list[LabelCode]


def assessment_summary(a: OrderAssessment) -> AssessmentFields:
    """The assessment's fields of an order row; null where the engine has no verdict."""
    assessed = has_verdict(a)
    return AssessmentFields(
        root_cause=a.primary if assessed else None,
        difference_type=DifferenceType(a.difference_type.value),
        exposure_vnd=a.exposure_vnd,
        is_exception=a.is_exception if assessed else None,
        labels=[LabelCode(label.value) for label in a.labels],
    )


def money_position(a: OrderAssessment) -> MoneyPosition | None:
    if a.entitlement_vnd is None or a.basis is None or a.money_received_vnd is None:
        return None
    return MoneyPosition(
        entitlement_vnd=a.entitlement_vnd,
        basis=EntitlementBasis(a.basis.value),
        money_received_vnd=a.money_received_vnd,
        exposure_vnd=a.exposure_vnd or 0,
        labels=[LabelCode(label.value) for label in a.labels],
    )


def evidence_records(rows: Sequence[EvidenceRow]) -> list[EvidenceRecord]:
    return [
        EvidenceRecord(
            kind=EVIDENCE_KINDS[row.table],
            record_id=row.record_id,
            occurred_at=row.occurred_at,
            amount_vnd=row.amount_vnd,
            partner_ref=row.partner_ref,
            status=None if row.status is None else RecordStatus(row.status.value),
        )
        for row in rows
    ]


def missing_credit_of(missing: CoreMissingCredit | None) -> MissingCredit | None:
    if missing is None:
        return None
    return MissingCredit(
        expected_vnd=missing.expected_vnd,
        due_date=missing.due_date,
        labels=[LabelCode(label.value) for label in missing.labels],
    )


def fee_terms_of(terms: CoreFeeTerms | None) -> FeeTerms | None:
    if terms is None:
        return None
    return FeeTerms(
        base_vnd=terms.base_vnd, rates_bps=list(terms.rates_bps), fixed_vnd=terms.fixed_vnd
    )


def due_lines_of(lines: Iterable[CoreDueLine]) -> list[DueLine]:
    return [
        DueLine(
            part=DuePart(line.part.value),
            amount_vnd=line.amount_vnd,
            terms=fee_terms_of(line.terms),
        )
        for line in lines
    ]


def _priced_on(row: CorePricedOn | None) -> PricedOn | None:
    if row is None:
        return None
    return PricedOn(
        contract_id=row.contract_id,
        effective_from=row.effective_from,
        terms=fee_terms_of(row.terms),
    )


def books_gap_of(gap: CoreBooksGap | None) -> BooksGap | None:
    if gap is None:
        return None
    return BooksGap(
        item=BookItem(gap.item.value),
        on_payout_vnd=gap.on_payout_vnd,
        booked_vnd=gap.booked_vnd,
        gap_vnd=gap.gap_vnd,
        payout_priced_on=_priced_on(gap.payout_priced_on),
        booked_priced_on=_priced_on(gap.booked_priced_on),
    )


def related_orders(a: OrderAssessment) -> list[str]:
    """The other orders of the order's findings, each once."""
    related: list[str] = []
    for finding in a.findings:
        for other in finding.orders:
            if other != a.order_id and other not in related:
                related.append(other)
    return related


def entries_of_order(entries: Sequence[QueueEntry], a: OrderAssessment) -> list[QueueEntry]:
    """The entries on an order: its findings in the assessment's order, the primary first, and a
    cause-pending order's own entry before them."""
    position = {finding.finding_id: i for i, finding in enumerate(a.findings)}
    own = [e for e in entries if a.order_id in e.order_ids]
    return sorted(own, key=lambda e: position.get(e.key, -1))


# --- What the store holds ---------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class Stored:
    """What one merchant's store says about the queue: the proposal each key reads from (rule P),
    the answers recorded for the subjects the policy sends to a person, and the id of every
    proposal a key has had, oldest first."""

    proposals: Mapping[str, Proposal]
    answers: Mapping[str, Determination]
    every_proposal: Mapping[str, Sequence[str]] = field(default_factory=dict)


class Tenant(Protocol):
    """What a store call needs of the checked request: the merchant it was checked for."""

    @property
    def merchant_id(self) -> str: ...


def read_stored(
    store: WorkflowStore,
    ctx: Tenant,
    entries: Sequence[QueueEntry],
    decisions: Mapping[OrderId, PolicyDecision],
) -> Stored:
    """Read the merchant's proposals and the determinations its entries wait on."""
    stored = store.list_proposals(ctx.merchant_id)
    proposals: dict[str, Proposal] = {}
    every: dict[str, Sequence[str]] = {}
    for entry in entries:
        covering = [p for p in stored if entry.key in p.finding_ids]
        every[entry.key] = [p.proposal_id for p in covering]
        chosen = current_proposal([p.state.value for p in covering])
        if chosen is not None:
            proposals[entry.key] = covering[chosen]
    answers: dict[str, Determination] = {}
    for entry in entries:
        if entry.deciding_order_id is None:
            continue
        subject = determination_subject(decisions[entry.deciding_order_id])
        if subject is None or subject in answers:
            continue
        determination = store.get_determination(ctx.merchant_id, subject)
        if determination is not None:
            answers[subject] = determination
    return Stored(proposals, answers, every)


# --- Entries as findings ----------------------------------------------------------------------


def _waiting(waiting: PolicyWaiting | None) -> Waiting | None:
    if waiting is None:
        return None
    return Waiting(
        still_due_vnd=waiting.still_due_vnd,
        recheck_date=waiting.recheck_date,
        no_recheck_reason=(
            None
            if waiting.no_recheck_reason is None
            else NoRecheckReason(waiting.no_recheck_reason.value)
        ),
    )


def _dates(now: PolicyDecision | None) -> list[ReferenceDate]:
    if not isinstance(now, ProposalPlan):
        return []
    return [
        ReferenceDate(
            kind=ReferenceDateKind(d.kind.value), date=d.on, is_legal=d.is_legal, source=d.source
        )
        for d in now.reference_dates
    ]


def finding_of(
    entry: QueueEntry,
    now: PolicyDecision | None,
    state: str,
    proposal: Proposal | None,
    deferred: bool = False,
) -> Finding:
    """One entry of the queue as the contract's finding."""
    waiting: PolicyWaiting | None = None
    uncovered: tuple[PolicyUncovered, ...] = ()
    needs_person = False
    if isinstance(now, Wait | ProposalPlan):
        waiting = now.waiting
        uncovered = now.uncovered
        needs_person = now.needs_person
    return Finding(
        finding_id=entry.key,
        order_id=entry.deciding_order_id,
        root_cause=entry.code,
        is_primary=entry.is_primary,
        state=FindingState(state),
        difference_type=DifferenceType(entry.difference_type),
        priority=Priority(entry.priority),
        exposure_vnd=entry.exposure_vnd,
        explained_amount_vnd=entry.explained_amount_vnd,
        book_gap_vnd=entry.book_gap_vnd,
        tie=TieStrength(entry.tie),
        related_order_ids=[o for o in entry.order_ids if o != entry.deciding_order_id],
        labels=[LabelCode(label) for label in entry.labels],
        reference_dates=(
            _dates(now) if proposal is None else reference_dates_of(proposal.finding_snapshot)
        ),
        proposal_id=None if proposal is None else proposal.proposal_id,
        waiting=_waiting(waiting),
        uncovered=[UncoveredFinding(finding_id=u.finding_id, code=u.code) for u in uncovered],
        needs_person=needs_person,
        deferred=deferred,
        link_conflict=(
            None
            if entry.link_conflict is None
            else LinkConflict(
                payment_id=entry.link_conflict.payment_id,
                gateway_order_id=entry.link_conflict.gateway_order_id,
                oms_order_id=entry.link_conflict.oms_order_id,
            )
        ),
    )


def findings_of(
    run: MerchantRun,
    entries: Sequence[QueueEntry],
    decisions: Mapping[OrderId, PolicyDecision],
    stored: Stored,
    p: RuleParams,
) -> list[Finding]:
    """The entries as findings, in the order they are given."""
    return [finding_in(run, entry, decisions, stored, p) for entry in entries]


def finding_in(
    run: MerchantRun,
    entry: QueueEntry,
    decisions: Mapping[OrderId, PolicyDecision],
    stored: Stored,
    p: RuleParams,
) -> Finding:
    """One entry as a finding, in the state the store and the policy put it in."""
    recorded = answer_on(entry, decisions, stored)
    answer = None if recorded is None else recorded.answer.value
    now = decision_now(run, entry, decisions, answer, p)
    proposal = stored.proposals.get(entry.key)
    state = entry_state(
        entry, now, None if proposal is None else proposal.state.value, answer is not None
    )
    return finding_of(entry, now, state, proposal, put_off(state, answer))


def answer_on(
    entry: QueueEntry, decisions: Mapping[OrderId, PolicyDecision], stored: Stored
) -> Determination | None:
    """The answer that stands for the subject an entry's deciding order is sent to a person on."""
    if entry.deciding_order_id is None:
        return None
    subject = determination_subject(decisions[entry.deciding_order_id])
    return None if subject is None else stored.answers.get(subject)


def determination_of(recorded: Determination | None) -> RecordedDetermination | None:
    if recorded is None:
        return None
    return RecordedDetermination(
        answer=AnswerCode(recorded.answer.value),
        note=recorded.note,
        display_name=recorded.display_name,
        role=UserRole(recorded.role.value),
        recorded_at=recorded.recorded_at,
    )


def with_stored_findings(
    detail: OrderDetail,
    run: MerchantRun,
    entries: Sequence[QueueEntry],
    decisions: Mapping[OrderId, PolicyDecision],
    store: WorkflowStore,
    ctx: Tenant,
    p: RuleParams,
) -> OrderDetail:
    """The order's detail with its findings in the state the store puts them in, and the proposal,
    the earlier ones and the person's answer on its primary finding."""
    own = entries_of_order(entries, run.assessments[OrderId(detail.order_id)])
    stored = read_stored(store, ctx, own, decisions)
    return detail.model_copy(
        update={
            "findings": findings_of(run, own, decisions, stored, p),
            "proposal": proposal_ref(stored.proposals.get(own[0].key)) if own else None,
            "proposal_ids": list(stored.every_proposal[own[0].key]) if own else [],
            "determination": (
                determination_of(answer_on(own[0], decisions, stored)) if own else None
            ),
        }
    )


def consent_of(consent: StoredConsent) -> Consent:
    """A stored consent as the contract's: the same fields, the same values."""
    return Consent(
        merchant_id=consent.merchant_id,
        purpose=ConsentPurpose(consent.purpose.value),
        status=ConsentStatus(consent.status.value),
        user_id=consent.user_id,
        text_version=consent.text_version,
        recorded_at=consent.recorded_at,
    )


def audit_event_of(entry: TrailEvent) -> AuditEvent:
    """An entry of the merchant's own trail as the contract's: its position, its hash and the
    hash of the entry before it, with the stored event's other fields. The database's own
    sequence and hashes are not shown."""
    event = entry.event
    return AuditEvent(
        sequence=entry.position,
        occurred_at=event.occurred_at,
        actor_kind=ActorKind(event.actor_kind.value),
        actor_id=event.actor_id,
        actor_display_name=event.actor_display_name,
        actor_role=None if event.actor_role is None else UserRole(event.actor_role.value),
        merchant_id=event.merchant_id,
        event_type=AuditEventType(event.event_type.value),
        subject_type=SubjectType(event.subject_type.value),
        subject_id=event.subject_id,
        payload=event.payload,  # type: ignore[arg-type]
        previous_hash=entry.previous_hash,
        hash=entry.hash,
    )


def trail_head_of(trail: Sequence[TrailEvent], head: ChainHead) -> str:
    """`<position>:<hash>` in the merchant's trail of the event the database's head names."""
    (entry,) = (t for t in trail if t.event.sequence == head.sequence)
    return f"{entry.position}:{entry.hash}"


def proposal_ref(proposal: Proposal | None) -> ProposalRef | None:
    if proposal is None:
        return None
    return ProposalRef(proposal_id=proposal.proposal_id, state=ProposalState(proposal.state.value))


# --- Stored proposals as the contract's -------------------------------------------------------


def approval_record_of(approval: Approval) -> ApprovalRecord:
    return ApprovalRecord(
        user_id=approval.user_id,
        display_name=approval.display_name,
        decision=ApprovalDecision(approval.decision.value),
        decided_at=approval.decided_at,
        role=UserRole(approval.role.value),
        note=approval.note,
    )


def _snapshot_rows(snapshot: Mapping[str, object], name: str) -> list[dict[str, Any]]:
    rows = snapshot.get(name)
    return [] if not isinstance(rows, list) else [r for r in rows if isinstance(r, dict)]


def journal_lines_of(snapshot: Mapping[str, object]) -> list[JournalLine]:
    """The journal lines the proposal was made with, read from what was stored."""
    return [
        JournalLine(
            account=row["ledger_code"],
            debit_vnd=row["debit_vnd"],
            credit_vnd=row["credit_vnd"],
            order_id=row["order_id"],
        )
        for row in _snapshot_rows(snapshot, "journal_lines")
    ]


def reference_dates_of(snapshot: Mapping[str, object]) -> list[ReferenceDate]:
    """The reference dates the proposal was made with, read from what was stored."""
    return [
        ReferenceDate(
            kind=ReferenceDateKind(row["kind"]),
            date=row["on"],
            is_legal=row["is_legal"],
            source=row["source"],
        )
        for row in _snapshot_rows(snapshot, "reference_dates")
    ]


def approval_text_of(snapshot: Mapping[str, object]) -> BilingualText | None:
    approval = snapshot.get("approval")
    if not isinstance(approval, dict):
        return None
    return BilingualText(vi=approval["text_vi"], en=approval["text_en"])


def answer_of(store: WorkflowStore, ctx: Tenant, proposal: Proposal) -> DeterminationAnswer | None:
    """The answer stored for the subject the proposal waited on, when there is one."""
    if proposal.determination_subject is None:
        return None
    found = store.get_determination(ctx.merchant_id, proposal.determination_subject)
    return None if found is None else found.answer


def days_open(created_at: datetime, closed_at: datetime | None, now: datetime) -> int:
    """Calendar days in package time from creation to closing, or to `now` while open."""
    end = closed_at if closed_at is not None else now
    return (local_time(end).date() - local_time(created_at).date()).days


def legs_of(stored: Proposal) -> list[CaseLeg]:
    """The four legs of a reversal, each as its latest mark leaves it; none for another case."""
    if stored.closure_kind is not StoredClosureKind.REVERSAL:
        return []
    latest = {mark.leg: mark for mark in stored.legs}
    legs: list[CaseLeg] = []
    for leg in DEFAULT_CASE_PARAMS.reversal_legs.value:
        mark = latest.get(leg)
        if mark is None:
            legs.append(CaseLeg(leg=ReversalLeg(leg), status=LegStatus.OPEN))
            continue
        legs.append(
            CaseLeg(
                leg=ReversalLeg(leg),
                status=LegStatus(mark.status.value),
                note=mark.note,
                display_name=mark.display_name,
                role=UserRole(mark.role.value),
                recorded_at=mark.recorded_at,
            )
        )
    return legs


def proposal_of(stored: Proposal, changed: bool, approvers: Set[str]) -> ProposalAnswer:
    """A stored proposal as the contract's. The money, the lines, the dates and the texts are what
    was stored with it, never recomputed; `changed` says whether the run now gives another plan,
    and `approvers` are the users of the merchant who may decide."""
    lead = stored.components[0]
    return ProposalAnswer(
        proposal_id=stored.proposal_id,
        state=ProposalState(stored.state.value),
        finding_ids=list(stored.finding_ids),
        components=[ActionComponent(c.kind.value) for c in stored.components],
        recipient_kind=RecipientKind(lead.recipient_kind.value),
        recipient_ref=lead.recipient_ref,
        owner_team=lead.owner_team,
        action_amount_vnd=stored.action_amount_vnd,
        changes_books=stored.changes_books,
        approvals_required=stored.approvals_required,
        approval_rule=ApprovalRule(stored.approval_rule.value),
        approvals_given=[approval_record_of(a) for a in stored.approvals],
        second_approver_missing=lacks_second_approver(
            stored.state.value, approvers, {a.user_id for a in stored.approvals}
        ),
        finding_changed_since_snapshot=changed,
        explanation=stored.approval_rule_text,
        journal_lines=journal_lines_of(stored.finding_snapshot),
        draft=BilingualText(vi=stored.draft_vi, en=stored.draft_en),
        reference_dates=reference_dates_of(stored.finding_snapshot),
        source=InvestigationSource(stored.source.value),
        created_at=stored.created_at,
        approval_rule_text=approval_text_of(stored.finding_snapshot),
        lifecycle=lifecycle_of(stored),
        closure_kind=ClosureKind(stored.closure_kind.value),
        days_open=days_open(stored.created_at, stored.closed_at, datetime.now(UTC)),
        sent_at=stored.sent_at,
        sent_by=stored.sent_by,
        closed_at=stored.closed_at,
        closed_by=stored.closed_by,
        close_basis=None if stored.close_basis is None else CloseBasis(stored.close_basis.value),
        close_reason=stored.close_reason,
        closing_credit_id=stored.closing_credit_id,
        legs=legs_of(stored),
        replies=[
            PartnerReply(
                outcome=ReplyOutcome(r.outcome.value),
                note=r.note,
                display_name=r.display_name,
                role=UserRole(r.role.value),
                recorded_at=r.recorded_at,
            )
            for r in stored.replies
        ],
    )


def lifecycle_of(stored: Proposal) -> CaseStage | None:
    stage = case_stage(stored.state)
    return None if stage is None else CaseStage(stage.value)


def proposals_of(
    store: WorkflowStore,
    ctx: Tenant,
    run: MerchantRun,
    run_id: str,
    stored: Sequence[Proposal],
    p: RuleParams,
    approvers: Set[str],
) -> list[ProposalAnswer]:
    """The stored proposals as the contract's, each compared with what the run says now."""
    return [
        proposal_of(
            s,
            current_snapshot_hash(s, run, run_id, answer_of(store, ctx, s), p) != s.substance_hash,
            approvers,
        )
        for s in stored
    ]


def export_pack_of(pack: StoredPack, snapshot: Mapping[str, object], head: str) -> ExportPack:
    """The one pack of a proposal: what the store says of its approvals and components, with the
    lines, dates and records the proposal was made with, and `head`, its export event's place in
    the merchant's own trail. Equal on every repeat, because every part is stored."""
    return ExportPack(
        proposal_id=pack.proposal_id,
        state=ProposalState(pack.state.value),
        title=f"Action pack for {pack.proposal_id}",
        draft=BilingualText(vi=pack.draft_vi, en=pack.draft_en),
        journal_lines=journal_lines_of(snapshot),
        reference_dates=reference_dates_of(snapshot),
        evidence_record_ids=[row["record_id"] for row in _snapshot_rows(snapshot, "evidence")],
        notice=BilingualText(vi=pack.notice_vi, en=pack.notice_en),
        head=head,
        approvals=[approval_record_of(a) for a in pack.approvals],
        components=[
            ComponentDetail(
                kind=ActionComponent(c.kind.value),
                recipient_kind=RecipientKind(c.recipient_kind.value),
                recipient_ref=c.recipient_ref,
                owner_team=c.owner_team,
                amount_vnd=c.amount_vnd,
                changes_books=c.changes_books,
            )
            for c in pack.components
        ],
        action_amount_vnd=pack.action_amount_vnd,
        finding_ids=list(pack.finding_ids),
        finding_snapshot_hash=pack.finding_snapshot_hash,
        exported_at=pack.exported_at,
    )


def awaiting_me(proposal: ProposalAnswer, user: DemoUser) -> bool:
    """Whether `user` could give the next approval of `proposal`."""
    return awaits(
        proposal.state.value,
        proposal.finding_changed_since_snapshot,
        any(given.user_id == user.user_id for given in proposal.approvals_given),
    )
