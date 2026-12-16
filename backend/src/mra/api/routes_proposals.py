"""Proposals, approvals and the export pack."""

from collections.abc import Callable
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Path, Query

from mra.api import assembly
from mra.api.deps import MerchantContext, MerchantDep, PageDep
from mra.api.errors import error_responses, not_available, not_found
from mra.api.paging import paginate
from mra.api.schemas import (
    ApprovalRequest,
    ApprovalResult,
    ExportPack,
    Proposal,
    ProposalPage,
    ProposalState,
)
from mra.core.params import DEFAULT_PARAMS as PARAMS
from mra.proposals import current_snapshot_hash
from mra.workflow import Decision, InvalidInput, merchant_trail
from mra.workflow.types import check_id

router = APIRouter(prefix="/api/merchants/{merchantId}", tags=["proposals"])

ProposalSortBy = Literal["createdAt", "actionAmountVnd"]
ProposalIdPath = Annotated[str, Path(alias="proposalId")]
SORT_KEYS: dict[str, Callable[[Proposal], Any]] = {
    "createdAt": lambda p: p.created_at,
    "actionAmountVnd": lambda p: p.action_amount_vnd,
}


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
    engine = ctx.engine
    checked_id(ctx, proposal_id)
    with ctx.store() as store:
        stored = store.get_proposal(ctx.merchant_id, proposal_id)
        (answer,) = assembly.proposals_of(store, ctx, engine.run, engine.run_id, [stored], PARAMS)
    return answer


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
            )
    kept = [
        p
        for p in every
        if (state is None or p.state == state)
        and (awaiting_me is None or assembly.awaiting_me(p, ctx.user) == awaiting_me)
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
