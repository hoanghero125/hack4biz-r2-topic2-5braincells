"""Proposals, approvals and the export pack."""

from collections.abc import Callable
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Path, Query

from mra.api import workflow
from mra.api.deps import MerchantContext, MerchantDep, PageDep
from mra.api.errors import error_responses, not_found
from mra.api.paging import paginate
from mra.api.schemas import (
    ApprovalRequest,
    ApprovalResult,
    ExportPack,
    Proposal,
    ProposalPage,
    ProposalState,
)

router = APIRouter(prefix="/api/merchants/{merchantId}", tags=["proposals"])

ProposalSortBy = Literal["createdAt", "actionAmountVnd"]
ProposalIdPath = Annotated[str, Path(alias="proposalId")]
SORT_KEYS: dict[str, Callable[[Proposal], Any]] = {
    "createdAt": lambda p: p.created_at,
    "actionAmountVnd": lambda p: p.action_amount_vnd,
}


def find_proposal(ctx: MerchantContext, proposal_id: str) -> Proposal:
    proposal = next((p for p in ctx.sample.proposals if p.proposal_id == proposal_id), None)
    if proposal is None:
        raise not_found()
    return proposal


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
    kept = [
        p
        for p in ctx.sample.proposals
        if (state is None or p.state == state)
        and (awaiting_me is None or workflow.awaiting(p, ctx.user) == awaiting_me)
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
    responses=error_responses(401, 403, 404, 409, 422),
)
def decide_proposal(
    ctx: MerchantDep, proposal_id: ProposalIdPath, body: ApprovalRequest
) -> ApprovalResult:
    """403 NOT_AN_APPROVER for a second approver on a proposal with no first approval."""
    return workflow.decide_approval(find_proposal(ctx, proposal_id), ctx.user, body.decision)


@router.post(
    "/proposals/{proposalId}/export",
    response_model=ExportPack,
    status_code=200,
    responses=error_responses(401, 403, 404, 409, 422),
)
def export_proposal(ctx: MerchantDep, proposal_id: ProposalIdPath) -> ExportPack:
    """The same pack each time."""
    return workflow.export_pack(
        find_proposal(ctx, proposal_id), ctx.sample.orders, ctx.sample.findings
    )
