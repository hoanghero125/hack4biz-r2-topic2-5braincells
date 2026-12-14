"""Consents and the audit trail."""

from collections.abc import Callable
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Query

from mra.api import sample_data
from mra.api.deps import MerchantDep, PageDep
from mra.api.errors import error_responses
from mra.api.paging import paginate
from mra.api.schemas import (
    AuditEvent,
    AuditEventPage,
    Consent,
    ConsentDecision,
    ConsentList,
    ConsentRequest,
    ConsentStatus,
    SubjectType,
)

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
    return ConsentList(data=list(ctx.sample.consents))


@router.post(
    "/consents",
    response_model=Consent,
    status_code=201,
    responses=error_responses(401, 403, 422),
)
def record_consent(ctx: MerchantDep, body: ConsentRequest) -> Consent:
    """What the change would produce; nothing is stored."""
    granted = body.decision == ConsentDecision.GRANT
    return Consent(
        merchant_id=ctx.merchant_id,
        purpose=body.purpose,
        status=ConsentStatus.GRANTED if granted else ConsentStatus.WITHDRAWN,
        user_id=ctx.user.user_id,
        text_version=body.text_version,
        recorded_at=sample_data.SAMPLE_NOW,
    )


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
    kept = [
        e
        for e in ctx.sample.audit_events
        if (subject_type is None or e.subject_type == subject_type)
        and (subject_id is None or e.subject_id == subject_id)
    ]
    page, pagination = paginate(kept, paging, SORT_KEYS[sort_by])
    return AuditEventPage(data=page, pagination=pagination)
