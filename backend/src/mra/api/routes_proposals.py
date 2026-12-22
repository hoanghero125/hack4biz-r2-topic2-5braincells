"""Proposals, approvals and the export pack."""

from collections.abc import Callable
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Path, Query

from mra.api import assembly
from mra.api.deps import MerchantContext, MerchantDep, PageDep
from mra.api.errors import error_responses, invalid_field, not_available, not_found
from mra.api.letters import letter_of
from mra.api.paging import paginate
from mra.api.schemas import (
    ApprovalRequest,
    ApprovalResult,
    CaseStage,
    CloseRequest,
    ExportPack,
    LegRequest,
    Proposal,
    ProposalPage,
    ProposalState,
    ReplyRequest,
    ResubmitRequest,
    SentRequest,
)
from mra.core.params import DEFAULT_PARAMS as PARAMS
from mra.proposals import current_snapshot_hash, new_proposal, plan_for
from mra.workflow import ClosureKind as StoredClosureKind
from mra.workflow import (
    Decision,
    InvalidInput,
    InvalidState,
    LegStatus,
    ReplyOutcome,
    WorkflowStore,
    merchant_trail,
)
from mra.workflow import Proposal as StoredProposal
from mra.workflow import ProposalState as StoredState
from mra.workflow.types import check_id

router = APIRouter(prefix="/api/merchants/{merchantId}", tags=["proposals"])

ProposalSortBy = Literal["createdAt", "actionAmountVnd", "daysOpen"]
ProposalIdPath = Annotated[str, Path(alias="proposalId")]
SORT_KEYS: dict[str, Callable[[Proposal], Any]] = {
    "createdAt": lambda p: p.created_at,
    "actionAmountVnd": lambda p: p.action_amount_vnd,
    "daysOpen": lambda p: p.days_open,
}
# The stages of a case that is not closed yet (feature list F20: the open cases and their age).
OPEN_STAGES = (
    CaseStage.DRAFT,
    CaseStage.AWAITING_APPROVAL,
    CaseStage.APPROVED,
    CaseStage.SENT,
)


def checked_id(ctx: MerchantContext, proposal_id: str) -> str:
    """An id the store could never hold, or any id before the store exists, is a proposal that
    does not exist."""
    try:
        check_id("proposal_id", proposal_id)
    except InvalidInput:
        raise not_found() from None
    if not ctx.has_database():
        raise not_found()
    return proposal_id


def find_proposal(ctx: MerchantContext, proposal_id: str) -> Proposal:
    if ctx.engine is None:
        sample = ctx.sample_or_not_available()
        found = next((p for p in sample.proposals if p.proposal_id == proposal_id), None)
        if found is None:
            raise not_found()
        return found
    checked_id(ctx, proposal_id)
    with ctx.store() as store:
        return _answer(ctx, store, store.get_proposal(ctx.merchant_id, proposal_id))


@router.get(
    "/proposals",
    response_model=ProposalPage,
    responses=error_responses(401, 403, 422),
)
def list_proposals(
    ctx: MerchantDep,
    paging: PageDep,
    sort_by: Annotated[ProposalSortBy, Query(alias="sortBy")] = "createdAt",
    state: Annotated[ProposalState | None, Query()] = None,
    awaiting_me: Annotated[bool | None, Query(alias="awaitingMe")] = None,
    open_only: Annotated[
        bool | None,
        Query(alias="open", description="Only the cases not closed yet, superseded or deferred."),
    ] = None,
) -> ProposalPage:
    if ctx.engine is None:
        every = list(ctx.sample_or_not_available().proposals)
    else:
        engine = ctx.engine
        with ctx.store() as store:
            every = assembly.proposals_of(
                store,
                ctx,
                engine.run,
                engine.run_id,
                store.list_proposals(ctx.merchant_id),
                PARAMS,
                ctx.approvers,
            )
    kept = [
        p
        for p in every
        if (state is None or p.state == state)
        and (awaiting_me is None or assembly.awaiting_me(p, ctx.user) == awaiting_me)
        and (open_only is None or (p.lifecycle in OPEN_STAGES) == open_only)
    ]
    page, pagination = paginate(kept, paging, SORT_KEYS[sort_by])
    return ProposalPage(data=page, pagination=pagination)


@router.get(
    "/proposals/{proposalId}",
    response_model=Proposal,
    responses=error_responses(401, 403, 404, 422),
)
def get_proposal(ctx: MerchantDep, proposal_id: ProposalIdPath) -> Proposal:
    return find_proposal(ctx, proposal_id)


@router.post(
    "/proposals/{proposalId}/approvals",
    response_model=ApprovalResult,
    status_code=201,
    responses=error_responses(401, 403, 404, 409, 422, 501),
)
def decide_proposal(
    ctx: MerchantDep, proposal_id: ProposalIdPath, body: ApprovalRequest
) -> ApprovalResult:
    """Record one approval or rejection. The finding is compared with what the run says now, so a
    proposal whose finding changed is refused."""
    engine = ctx.engine
    if engine is None:
        raise not_available()
    checked_id(ctx, proposal_id)
    with ctx.store() as store:
        stored = store.get_proposal(ctx.merchant_id, proposal_id)
        current = current_snapshot_hash(
            stored, engine.run, engine.run_id, assembly.answer_of(store, ctx, stored), PARAMS
        )
        after = store.decide(
            ctx.merchant_id,
            stored.proposal_id,
            ctx.actor,
            Decision(body.decision.value),
            body.note,
            current_snapshot_hash=current,
        )
    mine = next(a for a in after.approvals if a.user_id == ctx.user.user_id)
    return ApprovalResult(
        proposal_id=after.proposal_id,
        approval=assembly.approval_record_of(mine),
        state=ProposalState(after.state.value),
    )


@router.post(
    "/proposals/{proposalId}/export",
    response_model=ExportPack,
    status_code=200,
    responses=error_responses(401, 403, 404, 409, 422, 501),
)
def export_proposal(ctx: MerchantDep, proposal_id: ProposalIdPath) -> ExportPack:
    """Hand over an approved proposal as one pack. Nothing is sent; asking again answers the same
    pack."""
    if ctx.engine is None:
        raise not_available()
    checked_id(ctx, proposal_id)
    with ctx.store() as store:
        pack = store.export(ctx.merchant_id, proposal_id, ctx.actor)
        stored = store.get_proposal(ctx.merchant_id, proposal_id)
        trail = merchant_trail(store.audit_events(ctx.merchant_id))
    head = assembly.trail_head_of(trail, pack.head)
    return assembly.export_pack_of(pack, stored.finding_snapshot, head)


# --- following a case until it is closed (feature list F20) -----------------------------------


def _answer(ctx: MerchantContext, store: WorkflowStore, stored: StoredProposal) -> Proposal:
    """One proposal as the contract's, with its letter; a list leaves the letters out."""
    engine = ctx.engine
    assert engine is not None
    (answer,) = assembly.proposals_of(
        store, ctx, engine.run, engine.run_id, [stored], PARAMS, ctx.approvers
    )
    return answer.model_copy(update={"letter": letter_of(ctx, store, engine, stored)})


def _step(
    ctx: MerchantContext, proposal_id: str, act: Callable[[WorkflowStore], StoredProposal]
) -> Proposal:
    """One step on a stored case, answered as the case after it; sample mode stores nothing."""
    if ctx.engine is None:
        raise not_available()
    checked_id(ctx, proposal_id)
    with ctx.store() as store:
        return _answer(ctx, store, act(store))


WRITE_ERRORS = error_responses(401, 403, 404, 409, 422, 501)


@router.post("/proposals/{proposalId}/sent", response_model=Proposal, responses=WRITE_ERRORS)
def mark_sent(ctx: MerchantDep, proposal_id: ProposalIdPath, body: SentRequest) -> Proposal:
    """A person confirms they sent the approved case. REVIA sends nothing."""
    return _step(
        ctx,
        proposal_id,
        lambda store: store.mark_sent(ctx.merchant_id, proposal_id, ctx.actor, body.note),
    )


@router.post("/proposals/{proposalId}/replies", response_model=Proposal, responses=WRITE_ERRORS)
def record_reply(ctx: MerchantDep, proposal_id: ProposalIdPath, body: ReplyRequest) -> Proposal:
    """A person records the partner's reply to a sent case. Nothing is received by itself."""
    return _step(
        ctx,
        proposal_id,
        lambda store: store.record_reply(
            ctx.merchant_id, proposal_id, ctx.actor, ReplyOutcome(body.outcome.value), body.note
        ),
    )


@router.post("/proposals/{proposalId}/legs", response_model=Proposal, responses=WRITE_ERRORS)
def record_leg(ctx: MerchantDep, proposal_id: ProposalIdPath, body: LegRequest) -> Proposal:
    """A person marks one leg of a sent reversal done, not applicable, or open again."""
    return _step(
        ctx,
        proposal_id,
        lambda store: store.record_leg(
            ctx.merchant_id,
            proposal_id,
            ctx.actor,
            body.leg.value,
            LegStatus(body.status.value),
            body.note,
        ),
    )


@router.post("/proposals/{proposalId}/close", response_model=Proposal, responses=WRITE_ERRORS)
def close_case(ctx: MerchantDep, proposal_id: ProposalIdPath, body: CloseRequest) -> Proposal:
    """A person who may approve closes a sent case: a reversal once its four legs are marked, a
    claim or any other action with a reason."""

    def act(store: WorkflowStore) -> StoredProposal:
        stored = store.get_proposal(ctx.merchant_id, proposal_id)
        if body.reason is None and stored.closure_kind is not StoredClosureKind.REVERSAL:
            raise invalid_field("reason", "A claim or another action closes with a reason.")
        return store.close_case(ctx.merchant_id, proposal_id, ctx.actor, body.reason)

    return _step(ctx, proposal_id, act)


@router.post(
    "/proposals/{proposalId}/resubmit",
    response_model=Proposal,
    status_code=201,
    responses=WRITE_ERRORS,
)
def resubmit(ctx: MerchantDep, proposal_id: ProposalIdPath, body: ResubmitRequest) -> Proposal:
    """The preparer resubmits a returned case: a new proposal from what the run plans now, with no
    approval carried over; the returned one is superseded."""

    def act(store: WorkflowStore) -> StoredProposal:
        engine = ctx.engine
        assert engine is not None
        stored = store.get_proposal(ctx.merchant_id, proposal_id)
        plan = plan_for(
            engine.run, stored.finding_ids, assembly.answer_of(store, ctx, stored), PARAMS
        )
        if stored.state is not StoredState.REJECTED or plan is None:
            raise InvalidState("only a returned case the run still plans can be resubmitted")
        return store.resubmit(
            ctx.merchant_id,
            proposal_id,
            new_proposal(plan, engine.run, engine.run_id),
            ctx.actor,
            body.note,
        )

    return _step(ctx, proposal_id, act)
