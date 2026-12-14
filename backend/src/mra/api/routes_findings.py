"""The action queue and the determinations on findings."""

from collections.abc import Callable
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Path, Query

from mra.api import workflow
from mra.api.deps import MerchantDep, PageDep
from mra.api.errors import error_responses, not_found
from mra.api.paging import paginate
from mra.api.schemas import (
    DeterminationRequest,
    DeterminationResult,
    DifferenceType,
    Finding,
    FindingPage,
    FindingState,
    Priority,
)

router = APIRouter(prefix="/api/merchants/{merchantId}", tags=["findings"])

FindingSortBy = Literal["priority", "exposureVnd"]
PRIORITY_RANK = {Priority.HIGH: 0, Priority.MEDIUM: 1, Priority.LOW: 2}
SORT_KEYS: dict[str, Callable[[Finding], Any]] = {
    "priority": lambda f: (PRIORITY_RANK[f.priority], f.finding_id),
    "exposureVnd": lambda f: f.exposure_vnd,
}


@router.get(
    "/findings",
    response_model=FindingPage,
    responses=error_responses(401, 403, 422),
)
def list_findings(
    ctx: MerchantDep,
    paging: PageDep,
    sort_by: Annotated[FindingSortBy, Query(alias="sortBy")] = "priority",
    state: Annotated[FindingState | None, Query()] = None,
    difference_type: Annotated[DifferenceType | None, Query(alias="differenceType")] = None,
    priority: Annotated[Priority | None, Query()] = None,
) -> FindingPage:
    """The action queue, customer money first; `priority` sorts most urgent first."""
    kept = [
        f
        for f in ctx.sample.findings
        if (state is None or f.state == state)
        and (difference_type is None or f.difference_type == difference_type)
        and (priority is None or f.priority == priority)
    ]
    page, pagination = paginate(kept, paging, SORT_KEYS[sort_by])
    return FindingPage(data=page, pagination=pagination)


@router.post(
    "/findings/{findingId}/determinations",
    response_model=DeterminationResult,
    status_code=201,
    responses=error_responses(401, 403, 404, 409, 422),
)
def record_determination(
    ctx: MerchantDep,
    finding_id: Annotated[str, Path(alias="findingId")],
    body: DeterminationRequest,
) -> DeterminationResult:
    finding = next((f for f in ctx.sample.findings if f.finding_id == finding_id), None)
    if finding is None:
        raise not_found()
    return workflow.determine(finding, body.answer, ctx.user)
