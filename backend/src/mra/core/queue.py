"""The merchant's action queue: what each entry is, which order decides it, its state and its rank.

Every rule about an entry lives here, on plain values, so that nothing above the core holds one
(BRD R-26). An entry is one finding of an order, one order whose cause is pending, or
one merchant-level record. The policy's decision for the order that decides an entry says what
can be done; a stored proposal or answer, passed in as a plain string, says where the entry stands.
"""

from collections.abc import Mapping, Sequence, Set
from dataclasses import dataclass
from datetime import date

from mra.core.calendar import local_time
from mra.core.classify import Finding
from mra.core.match import LinkConflict
from mra.core.params import OMS_LINKED_ORDER, RuleParams
from mra.core.pipeline import MerchantRun
from mra.core.policy import NoAction, NoActionReason, PolicyError, ProposalPlan, Wait, decide
from mra.core.policy_table import Determination
from mra.core.records import OrderId
from mra.core.sizing import PRIMARY_CAUSE_PENDING, PRIMARY_NOT_ASSESSED, OrderAssessment

PolicyDecision = NoAction | Wait | ProposalPlan

KIND_ORDER_FINDING = "ORDER_FINDING"
KIND_CAUSE_PENDING = "CAUSE_PENDING"
KIND_MERCHANT_LEVEL = "MERCHANT_LEVEL"

STATE_WATCHING = "WATCHING"
STATE_AWAITING_DETERMINATION = "AWAITING_DETERMINATION"
STATE_OPEN = "OPEN"
STATE_PROPOSED = "PROPOSED"
STATE_CLOSED = "CLOSED"

# Where a stored proposal puts the finding it covers. A decision put off is still to be taken.
_HELD = frozenset({"NEEDS_DETERMINATION", "DEFERRED"})
_SUPERSEDED = "SUPERSEDED"
# A case is followed until it is closed (feature list F20): exporting or sending it is not closing
# it, and a returned proposal is back in drafting (F11), so it still waits for a person.
_OPEN_PROPOSALS = frozenset(
    {"PROPOSED", "AWAITING_SECOND", "APPROVED", "EXPORTED", "SENT", "REJECTED"}
)
_CLOSED_PROPOSAL = "CLOSED"

_BOOKKEEPING = "BOOKKEEPING"
_NO_TIE = "NONE"
_WAIT_LEVEL = 7


@dataclass(frozen=True, slots=True)
class QueueEntry:
    key: str
    """The finding id; the order id of a cause-pending order; `<kind>:<source table>:<source id>`
    for a merchant-level record."""
    kind: str
    code: str
    deciding_order_id: OrderId | None
    order_ids: tuple[OrderId, ...]
    is_primary: bool
    difference_type: str
    tie: str
    labels: tuple[str, ...]
    exposure_vnd: int
    explained_amount_vnd: int | None
    book_gap_vnd: int | None
    amount_vnd: int
    """What the queue ranks by within a level; never negative."""
    since: date
    first_reference_day: date | None
    level: int
    priority: str
    link_conflict: LinkConflict | None = None
    """The two orders one payment is linked to, when the finding is that they differ."""


def deciding_order(run: MerchantRun, key: str, p: RuleParams) -> OrderId | None:
    """The one order on which the plan of a key is decided.

    A finding on one order is decided there. A finding on two orders (a link conflict) is decided
    on the order the parameter names, read from the structured link-conflict fact of the payment
    the finding cites, never from the order of identifiers. A cause-pending order is its own
    key. Anything else (a merchant-level key, a key the run no longer has) gives None.
    """
    finding = run.findings.get(key)
    if finding is not None:
        if len(finding.orders) == 1:
            return finding.orders[0]
        return _linked_order(run, finding, p)
    assessment = run.assessments.get(OrderId(key))
    if assessment is not None and assessment.primary == PRIMARY_CAUSE_PENDING:
        return assessment.order_id
    return None


def _linked_order(run: MerchantRun, finding: Finding, p: RuleParams) -> OrderId:
    if p.mislinked_exposure_placement.value != OMS_LINKED_ORDER:
        raise ValueError("a finding on several orders is decided on a placement this rule lacks")
    if len(finding.orders) != 2:
        raise ValueError("only a link conflict between two orders is decided on a linked order")
    conflict = _link_conflict(run, finding)
    if conflict is None:
        raise ValueError("a finding on two orders names no link conflict")
    return conflict.oms_order_id


def _link_conflict(run: MerchantRun, finding: Finding) -> LinkConflict | None:
    """The link conflict a finding on two orders cites; None for a finding on one order."""
    if len(finding.orders) != 2:
        return None
    payments = {record.record_id for record in finding.evidence}
    for order_id in finding.orders:
        for fact in run.evidence[order_id].link_conflicts:
            if (
                fact.conflict.payment_id in payments
                and fact.conflict.oms_order_id in finding.orders
            ):
                return fact.conflict
    return None


def _since(run: MerchantRun, order_id: OrderId | None, on: date | None) -> date:
    if on is not None:
        return on
    assert order_id is not None
    return local_time(run.evidence[order_id].order.order_time).date()


def _first_reference_day(decision: PolicyDecision | None) -> date | None:
    if not isinstance(decision, ProposalPlan) or not decision.reference_dates:
        return None
    return min(d.on for d in decision.reference_dates)


def _plan_amount(decision: PolicyDecision | None) -> int:
    if isinstance(decision, ProposalPlan):
        return abs(decision.action_amount_vnd)
    if isinstance(decision, Wait):
        return abs(decision.waiting.still_due_vnd)
    return 0


def _level(code: str, decision: PolicyDecision | None, p: RuleParams) -> int:
    """A wait is money in transit whatever its code; every other entry has the level of its code."""
    if isinstance(decision, Wait):
        return _WAIT_LEVEL
    levels = dict(p.queue_levels.value)
    if code not in levels:
        raise ValueError(f"the queue has no level for {code}")
    return levels[code]


def _entry(
    run: MerchantRun,
    decisions: Mapping[OrderId, PolicyDecision],
    p: RuleParams,
    *,
    key: str,
    kind: str,
    code: str,
    order_id: OrderId | None,
    order_ids: tuple[OrderId, ...],
    is_primary: bool,
    tie: str,
    exposure_vnd: int,
    explained: int | None,
    book_gap: int | None,
    ranking_amount: int,
    since: date | None = None,
    link_conflict: LinkConflict | None = None,
) -> QueueEntry:
    decision = None if order_id is None else decisions[order_id]
    assessment = None if order_id is None else run.assessments[order_id]
    level = _level(code, decision, p)
    priorities = dict(p.queue_priority_by_level.value)
    return QueueEntry(
        key=key,
        kind=kind,
        code=code,
        deciding_order_id=order_id,
        order_ids=order_ids,
        is_primary=is_primary,
        difference_type=_BOOKKEEPING if assessment is None else assessment.difference_type.value,
        tie=tie,
        labels=() if assessment is None else tuple(label.value for label in assessment.labels),
        exposure_vnd=exposure_vnd,
        explained_amount_vnd=explained,
        book_gap_vnd=book_gap,
        amount_vnd=ranking_amount,
        since=_since(run, order_id, since),
        first_reference_day=_first_reference_day(decision),
        level=level,
        priority=priorities[level],
        link_conflict=link_conflict,
    )


def queue_entries(
    run: MerchantRun, decisions: Mapping[OrderId, PolicyDecision], p: RuleParams
) -> tuple[QueueEntry, ...]:
    """Every entry of the merchant's action queue, in R-26 order: level, then the larger amount,
    then the older, then the earlier reference date (an entry with none after every entry with
    one), then the key so that the order is the same on every call."""
    entries: list[QueueEntry] = []
    for finding in run.findings.values():
        order_id = deciding_order(run, finding.finding_id, p)
        assert order_id is not None
        primary_on = [
            o
            for o in finding.orders
            if run.assessments[o].primary == finding.code
            and run.assessments[o].findings
            and run.assessments[o].findings[0].finding_id == finding.finding_id
        ]
        is_primary = order_id in primary_on
        exposure = sum(run.assessments[o].exposure_vnd or 0 for o in primary_on)
        decision = decisions[order_id]
        if is_primary:
            amount = (
                abs(exposure) or _plan_amount(decision) or abs(finding.explanatory_amount_vnd or 0)
            )
        else:
            amount = abs(finding.explanatory_amount_vnd or 0)
        entries.append(
            _entry(
                run,
                decisions,
                p,
                key=finding.finding_id,
                kind=KIND_ORDER_FINDING,
                code=finding.code,
                order_id=order_id,
                order_ids=finding.orders,
                is_primary=is_primary,
                tie=finding.tie.value,
                exposure_vnd=exposure,
                explained=finding.explanatory_amount_vnd,
                book_gap=finding.book_gap_vnd,
                ranking_amount=amount,
                link_conflict=_link_conflict(run, finding),
            )
        )
    for assessment in run.assessments.values():
        if assessment.primary != PRIMARY_CAUSE_PENDING:
            continue
        exposure = assessment.exposure_vnd or 0
        entries.append(
            _entry(
                run,
                decisions,
                p,
                key=str(assessment.order_id),
                kind=KIND_CAUSE_PENDING,
                code=PRIMARY_CAUSE_PENDING,
                order_id=assessment.order_id,
                order_ids=(assessment.order_id,),
                is_primary=True,
                tie=_NO_TIE,
                exposure_vnd=exposure,
                explained=None,
                book_gap=assessment.book_gap_vnd,
                ranking_amount=abs(exposure) or _plan_amount(decisions[assessment.order_id]),
            )
        )
    for record in run.merchant_findings:
        entries.append(
            _entry(
                run,
                decisions,
                p,
                key=f"{record.kind.value}:{record.source_table}:{record.source_id}",
                kind=KIND_MERCHANT_LEVEL,
                code=record.kind.value,
                order_id=None,
                order_ids=(),
                is_primary=True,
                tie=_NO_TIE,
                exposure_vnd=0,
                explained=record.amount_vnd,
                book_gap=None,
                ranking_amount=abs(record.amount_vnd),
                since=record.on,
            )
        )
    return tuple(sorted(entries, key=_rank))


def _rank(e: QueueEntry) -> tuple[int, int, date, tuple[int, date], str]:
    reference = (1, date.max) if e.first_reference_day is None else (0, e.first_reference_day)
    return (e.level, -e.amount_vnd, e.since, reference, e.key)


def current_proposal(states_oldest_first: Sequence[str]) -> int | None:
    """Which stored proposal an entry reads from: the latest one that is not superseded (its
    position in the list the store gave, oldest first), or None when there is none."""
    live = [i for i, state in enumerate(states_oldest_first) if state != _SUPERSEDED]
    return live[-1] if live else None


def has_verdict(assessment: OrderAssessment) -> bool:
    """False for an order no row of the entitlement table covers: the engine has no verdict."""
    return assessment.primary != PRIMARY_NOT_ASSESSED


def determination_subject(decision: PolicyDecision | None) -> str | None:
    """The id a person's answer is stored under, when the decision sends the order to a person."""
    return decision.determination_subject if isinstance(decision, ProposalPlan) else None


def decision_now(
    run: MerchantRun,
    entry: QueueEntry,
    decisions: Mapping[OrderId, PolicyDecision],
    answer: str | None,
    p: RuleParams,
) -> PolicyDecision | None:
    """The deciding order's decision, decided again with the stored answer when the order is sent
    to a person and there is one. None for a merchant-level record, or when the policy refuses the
    stored answer."""
    order_id = entry.deciding_order_id
    if order_id is None:
        return None
    first = decisions[order_id]
    if answer is None or not (
        isinstance(first, ProposalPlan) and first.determination_subject is not None
    ):
        return first
    try:
        return decide(run, order_id, p, determination=answer)
    except PolicyError:
        return None


def entry_state(
    entry: QueueEntry,
    now: PolicyDecision | None,
    proposal_state: str | None,
    determination_stored: bool,
) -> str:
    """Where an entry stands, from the first rule that applies: a merchant-level record
    or a further finding is open; a stored proposal decides next; else the current decision."""
    if entry.kind == KIND_MERCHANT_LEVEL or not entry.is_primary:
        return STATE_OPEN
    if proposal_state in _HELD:
        return STATE_AWAITING_DETERMINATION
    if proposal_state in _OPEN_PROPOSALS:
        return STATE_PROPOSED
    if proposal_state == _CLOSED_PROPOSAL:
        return STATE_CLOSED
    if isinstance(now, Wait):
        return STATE_WATCHING
    if isinstance(now, NoAction) and now.reason is NoActionReason.DEFERRED:
        return STATE_AWAITING_DETERMINATION
    if isinstance(now, ProposalPlan) and now.needs_person and not determination_stored:
        return STATE_AWAITING_DETERMINATION
    return STATE_OPEN


def awaits(proposal_state: str, finding_changed: bool, already_decided: bool) -> bool:
    """True when the proposal is open (proposed or awaiting its second approval), its finding is
    unchanged and this person has not decided on it."""
    return proposal_state in ("PROPOSED", "AWAITING_SECOND") and not (
        finding_changed or already_decided
    )


def lacks_second_approver(proposal_state: str, approvers: Set[str], decided_by: Set[str]) -> bool:
    """True when the proposal awaits its second approval and every user who may give one has
    already decided on it: another approver must be named first."""
    return proposal_state == "AWAITING_SECOND" and approvers <= decided_by


def put_off(state: str, answer: str | None) -> bool:
    """Whether a person has put off the decision an entry waits for."""
    return state == STATE_AWAITING_DETERMINATION and answer == Determination.DEFER.value


def accepts_determination(entry: QueueEntry, d0: PolicyDecision | None, state: str) -> bool:
    """Whether a person's answer may be recorded on this entry: it is the subject of its deciding
    order's plan (decided with no answer) and nothing has answered it yet, or the decision was
    put off."""
    return (
        isinstance(d0, ProposalPlan)
        and d0.determination_subject == entry.key
        and state == STATE_AWAITING_DETERMINATION
    )
