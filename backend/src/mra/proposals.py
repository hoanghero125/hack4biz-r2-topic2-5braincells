"""From the action policy's decisions to stored proposals.

The API and the creation command both need what the policy decides for every order of a merchant's
run, the plan behind a stored proposal, and what a proposal rests on. This module sits at the
package root, beside `cli.py`, because neither `mra.api` nor a later batch run may import the
other. It imports `mra.core` and `mra.workflow` only, and no function of it takes the data set:
each takes a `MerchantRun` built from one merchant's scope.
"""

from collections import Counter
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from types import MappingProxyType

from mra.core.calendar import local_time
from mra.core.classify import EvidenceRef
from mra.core.closure import claim_credit
from mra.core.params import RuleParams
from mra.core.pipeline import RULES_VERSION, MerchantRun
from mra.core.policy import PolicyError, ProposalPlan, Wait, decide
from mra.core.queue import PolicyDecision, deciding_order
from mra.core.records import BankLine, OrderId
from mra.workflow import (
    Actor,
    ActorKind,
    ApprovalRule,
    ClosureKind,
    Component,
    ComponentKind,
    CreditSeen,
    DeterminationAnswer,
    DeterminationRequired,
    InvalidState,
    NewProposal,
    Proposal,
    ProposalSource,
    ProposalState,
    RecipientKind,
    WorkflowError,
    WorkflowStore,
)
from mra.workflow.db import snapshot_identity_hash

# The actor of every proposal the product creates or supersedes by itself.
SYSTEM_ACTOR = Actor(
    kind=ActorKind.SYSTEM, actor_id="system", display_name="System", role=None, merchant_id=None
)

# The states in which a proposal can still be superseded.
_OPEN_STATES = (ProposalState.PROPOSED, ProposalState.AWAITING_SECOND)

# The current hash of a proposal the run no longer gives a plan for; no stored hash equals it.
NO_CURRENT_PLAN = "no-current-plan"


class DecisionRefused(Exception):
    """The policy refused an order of a run, with no answer given: a defect of the core, since a run
    built by `run_merchant` always has a decision."""

    def __init__(self, order_id: str) -> None:
        super().__init__(f"the policy refused order {order_id}")
        self.order_id = order_id


def decisions_of(run: MerchantRun, p: RuleParams) -> Mapping[OrderId, PolicyDecision]:
    """`decide(run, order_id, p)` for every order of the run, with no determination."""
    decisions: dict[OrderId, PolicyDecision] = {}
    for order_id in run.assessments:
        try:
            decisions[order_id] = decide(run, order_id, p)
        except PolicyError as exc:
            raise DecisionRefused(order_id) from exc
    return MappingProxyType(decisions)


def _key_of(plan: ProposalPlan) -> tuple[str, ...]:
    """What a plan is stored under: its findings, or its order for a cause-pending order."""
    return plan.finding_ids or (plan.order_id,)


def plan_for(
    run: MerchantRun, key: tuple[str, ...], answer: DeterminationAnswer | None, p: RuleParams
) -> ProposalPlan | None:
    """The plan the run gives now for a proposal key, decided on the key's deciding order with the
    stored answer when there is one. A deferral ends the subject, so a deferred answer is ignored:
    what was deferred is the plan decided with no answer. None when the key is not one id, the
    run no longer has it, the policy refuses the stored answer, or the decision is not a plan
    for exactly this key."""
    if len(key) != 1:
        return None
    order_id = deciding_order(run, key[0], p)
    if order_id is None:
        return None
    given = None if answer is None or answer is DeterminationAnswer.DEFER else answer.value
    try:
        decision = decide(run, order_id, p, determination=given)
    except PolicyError:
        return None
    if isinstance(decision, ProposalPlan) and _key_of(decision) == key:
        return decision
    return None


def finding_snapshot(plan: ProposalPlan, run: MerchantRun, run_id: str) -> dict[str, object]:
    """What a proposal rests on and what an approver is shown: the money position of each order,
    the records cited, the components, the approval rule in both languages, the journal lines, the
    reference dates, the findings the action does not cover and the wait. JSON values only, and
    no answer: what an answer changes in the plan is already in the plan."""
    orders: list[dict[str, object]] = []
    for order_id in plan.order_ids:
        a = run.assessments[order_id]
        orders.append(
            {
                "order_id": order_id,
                "difference_type": a.difference_type.value,
                "entitlement_vnd": a.entitlement_vnd,
                "money_received_vnd": a.money_received_vnd,
                "exposure_vnd": a.exposure_vnd,
                "labels": [label.value for label in a.labels],
            }
        )
    cited: list[EvidenceRef] = []
    for finding_id in plan.finding_ids:
        for ref in run.findings[finding_id].evidence:
            if ref not in cited:
                cited.append(ref)
    waiting = plan.waiting
    return {
        "rules_version": RULES_VERSION,
        "run_id": run_id,
        "cause_code": plan.cause_code,
        "subject": plan.determination_subject,
        "finding_ids": list(plan.finding_ids),
        "order_ids": list(plan.order_ids),
        "orders": orders,
        "evidence": [{"table": r.table, "record_id": r.record_id} for r in cited],
        "components": [
            {
                "kind": c.kind.value,
                "recipient_kind": c.recipient_kind.value,
                "recipient_ref": c.recipient_ref,
                "owner_team": c.owner_team,
                "amount_vnd": c.amount_vnd,
                "changes_books": c.changes_books,
            }
            for c in plan.components
        ],
        "action_amount_vnd": plan.action_amount_vnd,
        "approval": {
            "approvals_required": plan.approval.approvals_required,
            "rule": plan.approval.rule.value,
            "text_vi": plan.approval.text_vi,
            "text_en": plan.approval.text_en,
        },
        "journal_lines": [
            {
                "order_id": line.order_id,
                "ledger_code": line.account_code,
                "debit_vnd": line.debit_vnd,
                "credit_vnd": line.credit_vnd,
            }
            for line in plan.journal_lines
        ],
        "reference_dates": [
            {
                "kind": d.kind.value,
                "on": d.on.isoformat(),
                "is_legal": d.is_legal,
                "source": d.source,
            }
            for d in plan.reference_dates
        ],
        "uncovered": [{"finding_id": u.finding_id, "code": u.code} for u in plan.uncovered],
        "waiting": (
            None
            if waiting is None
            else {
                "still_due_vnd": waiting.still_due_vnd,
                "recheck_date": (
                    None if waiting.recheck_date is None else waiting.recheck_date.isoformat()
                ),
                "no_recheck_reason": (
                    None if waiting.no_recheck_reason is None else waiting.no_recheck_reason.value
                ),
            }
        ),
    }


def new_proposal(plan: ProposalPlan, run: MerchantRun, run_id: str) -> NewProposal:
    """The plan as the store takes it. The store keeps one approval text, the English one; the
    snapshot keeps both."""
    return NewProposal(
        finding_ids=_key_of(plan),
        components=tuple(
            Component(
                ComponentKind(c.kind.value),
                RecipientKind(c.recipient_kind.value),
                c.recipient_ref,
                c.owner_team,
                c.amount_vnd,
                c.changes_books,
            )
            for c in plan.components
        ),
        action_amount_vnd=plan.action_amount_vnd,
        approvals_required=plan.approval.approvals_required,
        approval_rule=ApprovalRule(plan.approval.rule.value),
        approval_rule_text=plan.approval.text_en,
        finding_snapshot=finding_snapshot(plan, run, run_id),
        draft_vi=plan.draft_vi,
        draft_en=plan.draft_en,
        source=ProposalSource.DETERMINISTIC,
        determination_subject=plan.determination_subject,
    )


def current_snapshot_hash(
    proposal: Proposal,
    run: MerchantRun,
    run_id: str,
    answer: DeterminationAnswer | None,
    p: RuleParams,
) -> str:
    """The hash of what the run says now for a stored proposal, without its wording (compared with
    the proposal's `substance_hash`), or `NO_CURRENT_PLAN` when it gives no plan for it. Never
    None, and never raises for a stored answer the policy refuses."""
    plan = plan_for(run, proposal.finding_ids, answer, p)
    if plan is None:
        return NO_CURRENT_PLAN
    return snapshot_identity_hash(finding_snapshot(plan, run, run_id))


@dataclass(frozen=True, slots=True)
class CreationReport:
    """What `create_proposals` did for one merchant."""

    created: tuple[str, ...]  # proposal ids created, in creation order
    held: tuple[str, ...]  # the created ones stored waiting for a determination
    superseded: tuple[str, ...]  # open proposals superseded because their snapshot changed
    replaced: int  # of those, the ones whose finding got a new proposal in the same run
    unchanged: int  # plans already stored
    reworded: int  # undecided proposals given the rules' current wording of the same plan
    waits: int  # waits: nothing to store
    awaiting_answer: int  # plans not stored until a person answers
    deferred: int  # subjects a person deferred: nothing stored
    refused: tuple[tuple[str, str], ...]  # (subject id, error class name)


def _stored_answer(
    store: WorkflowStore, run: MerchantRun, subject: str | None
) -> DeterminationAnswer | None:
    if subject is None:
        return None
    found = store.get_determination(run.merchant_id, subject)
    return None if found is None else found.answer


def create_proposals(
    store: WorkflowStore,
    run: MerchantRun,
    decisions: Mapping[OrderId, PolicyDecision],
    run_id: str,
    p: RuleParams,
    *,
    system: Actor = SYSTEM_ACTOR,
) -> CreationReport:
    """Store what the policy plans for one merchant's run. Running it again on the same run writes
    nothing: a proposal whose finding has changed is superseded and replaced, one whose finding
    is gone is superseded, and every other plan already stored is left as it is."""
    merchant_id = run.merchant_id
    superseded: list[Proposal] = []
    reworded = 0
    for stored in store.list_proposals(merchant_id):
        if stored.state not in (*_OPEN_STATES, ProposalState.NEEDS_DETERMINATION):
            continue
        answer = _stored_answer(store, run, stored.determination_subject)
        plan = plan_for(run, stored.finding_ids, answer, p)
        snapshot = None if plan is None else finding_snapshot(plan, run, run_id)
        # Wording is left out of what is compared: a change in how the rules word the same plan
        # rewords the proposal below and never reads as a changed finding.
        current = NO_CURRENT_PLAN if snapshot is None else snapshot_identity_hash(snapshot)
        if current != stored.substance_hash:
            if stored.state is ProposalState.NEEDS_DETERMINATION:
                continue  # held for a person's answer: what happens to it is the answer's
            try:
                store.supersede_if_changed(merchant_id, stored.proposal_id, current, system)
            except InvalidState:
                continue  # a person decided it meanwhile: it is no longer open, leave it
            superseded.append(stored)
            continue
        # Unchanged in substance: a proposal no one has decided yet takes the words the current
        # plan gives it with the answer recorded for it, if any (a store made before a change of
        # wording, or a proposal released by an answer while it still asked for one): its drafts,
        # its approval sentence and the wording its snapshot keeps.
        assert plan is not None and snapshot is not None  # the hashes match, so there is a plan
        try:
            if store.reword_draft(
                merchant_id,
                stored.proposal_id,
                current,
                plan.draft_vi,
                plan.draft_en,
                system,
                approval_rule_text=plan.approval.text_en,
                finding_snapshot=snapshot,
            ):
                reworded += 1
        except InvalidState:
            continue  # a person decided it meanwhile: it keeps the words it was decided on

    created: list[Proposal] = []
    refused: list[tuple[str, str]] = []
    unchanged = waits = awaiting = deferred = 0
    for order_id, decision in decisions.items():
        if isinstance(decision, Wait):
            waits += 1
            continue
        if not isinstance(decision, ProposalPlan):
            continue
        key = _key_of(decision)
        if deciding_order(run, key[0], p) != order_id:
            continue  # the other order of a pair: its plan is decided on the deciding order
        subject = decision.determination_subject
        answer = _stored_answer(store, run, subject)
        if answer is None and decision.answer_changes_plan:
            awaiting += 1
            continue
        plan = decision
        if answer is not None:
            try:
                decided = decide(run, order_id, p, determination=answer.value)
            except PolicyError as exc:
                refused.append((str(subject), type(exc).__name__))
                continue
            if not isinstance(decided, ProposalPlan):
                deferred += 1
                continue
            plan = decided
        try:
            made_now = store.create_proposal_unless_live(
                merchant_id, new_proposal(plan, run, run_id), system, answer_seen=answer
            )
            if made_now is None:
                unchanged += 1  # stored already, or a person answered while this ran
            else:
                created.append(made_now)
        except DeterminationRequired:
            awaiting += 1  # the store holds back a plan for a customer until a person answers
        except WorkflowError as exc:
            refused.append((str(subject or key[0]), type(exc).__name__))

    made = {c.finding_ids for c in created}
    return CreationReport(
        created=tuple(c.proposal_id for c in created),
        held=tuple(c.proposal_id for c in created if c.state is ProposalState.NEEDS_DETERMINATION),
        superseded=tuple(s.proposal_id for s in superseded),
        replaced=sum(1 for s in superseded if s.finding_ids in made),
        unchanged=unchanged,
        reworded=reworded,
        waits=waits,
        awaiting_answer=awaiting,
        deferred=deferred,
        refused=tuple(refused),
    )


def close_claims_with_credit(
    store: WorkflowStore,
    lines: Sequence[BankLine],
    run: MerchantRun,
    *,
    system: Actor = SYSTEM_ACTOR,
) -> tuple[str, ...]:
    """Close every sent claim of the run's merchant that one bank credit matches (feature list
    F20, `CaseParams.claim_credit_match`): from the claim's recipient, for the claimed amount,
    booked on or after the day it was sent, and not a line the run already explains or another case
    closed on. A credit that two sent claims fit closes neither: a person decides which it pays.
    The system is the actor; nothing is closed on anything but a statement line. Returns the ids
    closed, oldest proposal first."""
    merchant_id = run.merchant_id
    explained = {
        c.statement_line_id
        for c in run.bank_lines
        if c.settlement_id is not None or c.order_id is not None
    }
    stored = store.list_proposals(merchant_id)
    taken = explained | {p.closing_credit_id for p in stored if p.closing_credit_id is not None}
    fits: dict[str, BankLine] = {}
    for proposal in stored:
        if proposal.state is not ProposalState.SENT or proposal.closure_kind is not (
            ClosureKind.CLAIM
        ):
            continue
        assert proposal.sent_at is not None
        claimed = next(c for c in proposal.components if c.kind is ComponentKind.CLAIM)
        found = claim_credit(
            lines,
            amount_vnd=claimed.amount_vnd,
            provider=claimed.recipient_ref,
            sent_on=local_time(proposal.sent_at).date(),
            taken=taken,
        )
        if found is not None:
            fits[proposal.proposal_id] = found
    claims_per_line = Counter(line.statement_line_id for line in fits.values())
    closed: list[str] = []
    for proposal_id, line in fits.items():
        if claims_per_line[line.statement_line_id] > 1:
            continue
        store.close_by_credit(
            merchant_id,
            proposal_id,
            system,
            CreditSeen(line.statement_line_id, line.amount_vnd, line.booking_date),
        )
        closed.append(proposal_id)
    return tuple(closed)
