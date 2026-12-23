"""Consents and the audit trail."""

from collections.abc import Callable
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Query

from mra.api import assembly
from mra.api.deps import MerchantDep, PageDep
from mra.api.errors import error_responses, not_available
from mra.api.paging import paginate
from mra.api.schemas import (
    AuditEvent,
    AuditEventPage,
    Consent,
    ConsentList,
    ConsentRequest,
    SubjectType,
)
from mra.workflow import ConsentDecision, ConsentPurpose, merchant_trail

router = APIRouter(prefix="/api/merchants/{merchantId}", tags=["governance"])

AuditSortBy = Literal["sequence", "occurredAt"]
SORT_KEYS: dict[str, Callable[[AuditEvent], Any]] = {
    "sequence": lambda e: e.sequence,
    "occurredAt": lambda e: e.occurred_at,
}


@router.get(
    "/consents",
    response_model=ConsentList,
    responses=error_responses(401, 403, 422),
)
def list_consents(ctx: MerchantDep) -> ConsentList:
    """One consent per purpose; in engine mode what the store holds, NOT_ASKED where nothing is."""
    if ctx.engine is None:
        assert ctx.sample is not None
        return ConsentList(data=list(ctx.sample.consents))
    with ctx.store() as store:
        return ConsentList(
            data=[assembly.consent_of(c) for c in store.list_consents(ctx.merchant_id)]
        )


@router.post(
    "/consents",
    response_model=Consent,
    status_code=201,
    responses=error_responses(401, 403, 422, 501),
)
def record_consent(ctx: MerchantDep, body: ConsentRequest) -> Consent:
    """Store the grant or withdrawal; sample mode stores nothing, so it refuses."""
    if ctx.engine is None:
        raise not_available()
    with ctx.store() as store:
        stored = store.record_consent(
            ctx.merchant_id,
            ConsentPurpose(body.purpose.value),
            ConsentDecision(body.decision.value),
            body.text_version,
            ctx.actor,
        )
    return assembly.consent_of(stored)


@router.get(
    "/audit-events",
    response_model=AuditEventPage,
    responses=error_responses(401, 403, 422),
)
def list_audit_events(
    ctx: MerchantDep,
    paging: PageDep,
    sort_by: Annotated[AuditSortBy, Query(alias="sortBy")] = "sequence",
    subject_type: Annotated[SubjectType | None, Query(alias="subjectType")] = None,
    subject_id: Annotated[str | None, Query(alias="subjectId")] = None,
) -> AuditEventPage:
    if ctx.engine is not None:
        with ctx.store() as store:
            trail = merchant_trail(store.audit_events(ctx.merchant_id))
        kept = [
            assembly.audit_event_of(t)
            for t in trail
            if (subject_type is None or t.event.subject_type.value == subject_type.value)
            and (subject_id is None or t.event.subject_id == subject_id)
        ]
    else:
        assert ctx.sample is not None
        kept = [
            e
            for e in ctx.sample.audit_events
            if (subject_type is None or e.subject_type == subject_type)
            and (subject_id is None or e.subject_id == subject_id)
        ]
    page, pagination = paginate(kept, paging, SORT_KEYS[sort_by])
    return AuditEventPage(data=page, pagination=pagination)
