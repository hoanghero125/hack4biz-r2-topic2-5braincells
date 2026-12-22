"""Customer credits tied to no order (F06): the list with its suggested orders, a person's decision
and its undo, and the orders whose books say paid with no bank credit behind them.

A decision is recorded in the audit trail with the actor and the time. It is a record for people to
read; no figure of the run, the orders or the overview changes with it."""

from typing import Annotated, Literal

from fastapi import APIRouter, Path, Query

from mra.api.credits_assembly import credit_of, summary_of
from mra.api.deps import MerchantContext, MerchantDep, PageDep
from mra.api.errors import ApiError, ErrorCode, error_responses, invalid_field, not_available
from mra.api.paging import paginate
from mra.api.schemas import (
    BookedWithoutCredit,
    BookedWithoutCreditList,
    CreditDecisionKind,
    CreditDecisionRequest,
    CreditStatus,
    UnmatchedCredit,
    UnmatchedCreditPage,
)
from mra.core.params import DEFAULT_CREDIT_PARAMS as PARAMS
from mra.workflow import CreditMatchDecision

router = APIRouter(prefix="/api/merchants/{merchantId}", tags=["credits"])

CreditSortBy = Literal["bookingDate", "amountVnd"]
LinePath = Annotated[str, Path(alias="statementLineId")]
SORT_KEYS = {
    "bookingDate": lambda c: c.booking_date,
    "amountVnd": lambda c: c.amount_vnd,
}


def _all_credits(ctx: MerchantContext) -> list[UnmatchedCredit]:
    """Every untied credit with the state the trail gives it (SAMPLE: the sample's own)."""
    if ctx.engine is None:
        assert ctx.sample is not None
        return list(ctx.sample.credits)
    states = {}
    if ctx.has_database():
        with ctx.store() as store:
            states = store.credit_match_states(ctx.merchant_id)
    return [credit_of(ctx.engine.scope, c, states, PARAMS) for c in ctx.engine.credits]


def _booked_rows(ctx: MerchantContext) -> list[BookedWithoutCredit]:
    if ctx.engine is None:
        assert ctx.sample is not None
        return list(ctx.sample.booked_without_credit)
    return [
        d.booked_without_credit
        for d in ctx.engine.view.details.values()
        if d.booked_without_credit is not None
    ]


@router.get(
    "/unmatched-credits",
    response_model=UnmatchedCreditPage,
    responses=error_responses(401, 403, 422),
)
def list_unmatched_credits(
    ctx: MerchantDep,
    paging: PageDep,
    sort_by: Annotated[CreditSortBy, Query(alias="sortBy")] = "bookingDate",
    status: Annotated[CreditStatus | None, Query()] = None,
) -> UnmatchedCreditPage:
    """The merchant's customer credits that no order is tied to, with the orders that may be the
    sale behind each, best first. Reads change nothing."""
    every = _all_credits(ctx)
    kept = [c for c in every if status is None or c.status is status]
    page, pagination = paginate(kept, paging, SORT_KEYS[sort_by])
    return UnmatchedCreditPage(
        data=page, pagination=pagination, summary=summary_of(every, len(_booked_rows(ctx)))
    )


@router.post(
    "/unmatched-credits/{statementLineId}/decision",
    response_model=UnmatchedCredit,
    status_code=201,
    responses=error_responses(401, 403, 404, 409, 422, 501),
)
def decide_credit(
    ctx: MerchantDep, statement_line_id: LinePath, body: CreditDecisionRequest
) -> UnmatchedCredit:
    """Confirm an order for the credit, reject a suggested order, or say none fits. The order must
    be one the credit's list qualifies; the decision is one audit event with the actor and time."""
    engine = ctx.engine
    if engine is None:
        raise not_available()
    credit = next((c for c in engine.credits if c.statement_line_id == statement_line_id), None)
    if credit is None:
        raise ApiError(404, ErrorCode.NOT_FOUND, "Not found.")
    if body.decision is CreditDecisionKind.NONE_FITS:
        if body.order_id is not None:
            raise invalid_field("orderId", "No order is named when none fits.")
    elif body.order_id is None:
        raise invalid_field("orderId", "An order is required.")
    elif body.order_id not in {c.order_id for c in credit.candidates}:
        raise invalid_field("orderId", "The order is not one suggested for this credit.")
    with ctx.store() as store:
        store.record_credit_match(
            ctx.merchant_id,
            statement_line_id,
            CreditMatchDecision(body.decision.value),
            body.order_id,
            credit.amount_vnd,
            ctx.actor,
        )
        states = store.credit_match_states(ctx.merchant_id)
    return credit_of(engine.scope, credit, states, PARAMS)


@router.delete(
    "/unmatched-credits/{statementLineId}/decision",
    response_model=UnmatchedCredit,
    responses=error_responses(401, 403, 404, 409, 422, 501),
)
def undo_credit_decision(ctx: MerchantDep, statement_line_id: LinePath) -> UnmatchedCredit:
    """Take back the latest decision of the credit that still stands; the undo is an audit event
    of its own and the earlier event stays in the trail."""
    engine = ctx.engine
    if engine is None:
        raise not_available()
    credit = next((c for c in engine.credits if c.statement_line_id == statement_line_id), None)
    if credit is None:
        raise ApiError(404, ErrorCode.NOT_FOUND, "Not found.")
    with ctx.store() as store:
        store.undo_credit_match(ctx.merchant_id, statement_line_id, ctx.actor)
        states = store.credit_match_states(ctx.merchant_id)
    return credit_of(engine.scope, credit, states, PARAMS)


@router.get(
    "/books-without-credit",
    response_model=BookedWithoutCreditList,
    responses=error_responses(401, 403, 422),
)
def list_books_without_credit(ctx: MerchantDep) -> BookedWithoutCreditList:
    """Orders whose books record a bank receipt while no bank credit supports it, by order id."""
    return BookedWithoutCreditList(data=sorted(_booked_rows(ctx), key=lambda r: r.order_id))
