"""The action queue and the determinations on findings."""

from collections.abc import Callable
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Path, Query

from mra.api import assembly
from mra.api.deps import MerchantDep, PageDep
from mra.api.errors import error_responses, invalid_field, not_available, not_found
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
from mra.core.params import DEFAULT_PARAMS as PARAMS
from mra.core.policy import PolicyError, ProposalPlan, decide
from mra.core.queue import accepts_determination
from mra.proposals import SYSTEM_ACTOR, new_proposal
from mra.workflow import DeterminationAnswer, InvalidState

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
    sort_keys = SORT_KEYS
    if ctx.engine is not None:
        engine = ctx.engine
        with ctx.store() as store:
            stored = assembly.read_stored(store, ctx, engine.entries, engine.decisions)
        every = assembly.findings_of(engine.run, engine.entries, engine.decisions, stored, PARAMS)
        position = {f.finding_id: i for i, f in enumerate(every)}
        sort_keys = {**SORT_KEYS, "priority": lambda f: position[f.finding_id]}
    else:
        assert ctx.sample is not None
        every = list(ctx.sample.findings)
    kept = [
        f
        for f in every
        if (state is None or f.state == state)
        and (difference_type is None or f.difference_type == difference_type)
        and (priority is None or f.priority == priority)
    ]
    page, pagination = paginate(kept, paging, sort_keys[sort_by])
    return FindingPage(data=page, pagination=pagination)


@router.post(
    "/findings/{findingId}/determinations",
    response_model=DeterminationResult,
    status_code=201,
    responses=error_responses(401, 403, 404, 409, 422, 501),
)
def record_determination(
    ctx: MerchantDep,
    finding_id: Annotated[str, Path(alias="findingId")],
    body: DeterminationRequest,
) -> DeterminationResult:
    """Record a person's answer and, in the same transaction, the proposal that results."""
    engine = ctx.engine
    if engine is None:
        raise not_available()
    entry = next((e for e in engine.entries if e.key == finding_id), None)
    if entry is None:
        raise not_found()
    deciding = entry.deciding_order_id
    first = None if deciding is None else engine.decisions[deciding]
    empty = assembly.Stored({}, {})

    def stored_now() -> assembly.Stored:
        if not ctx.has_database():
            return empty
        with ctx.store() as store:
            return assembly.read_stored(store, ctx, [entry], engine.decisions)

    now = stored_now()
    before = assembly.finding_in(engine.run, entry, engine.decisions, now, PARAMS)
    standing = assembly.answer_on(entry, engine.decisions, now)
    if not accepts_determination(
        entry, first, before.state.value, None if standing is None else standing.answer.value
    ):
        raise InvalidState("the finding does not await an answer")
    assert deciding is not None
    try:
        decision = decide(engine.run, deciding, PARAMS, determination=body.answer.value)
    except PolicyError:
        raise invalid_field("answer", "This answer does not apply to this finding.") from None
    new = (
        new_proposal(decision, engine.run, engine.run_id)
        if isinstance(decision, ProposalPlan)
        else None
    )
    with ctx.store() as store:
        determination, proposal = store.record_determination_and_propose(
            ctx.merchant_id,
            finding_id,
            entry.code,
            DeterminationAnswer(body.answer.value),
            body.note,
            ctx.actor,
            new,
            SYSTEM_ACTOR,
        )
        stored = assembly.read_stored(store, ctx, [entry], engine.decisions)
    after = assembly.finding_in(engine.run, entry, engine.decisions, stored, PARAMS)
    return DeterminationResult(
        finding_id=finding_id,
        answer=body.answer,
        recorded_by_user_id=determination.user_id,
        recorded_at=determination.recorded_at,
        finding_state=after.state,
        proposal=assembly.proposal_ref(proposal),
    )
