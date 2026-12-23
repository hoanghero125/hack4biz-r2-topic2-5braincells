"""Orders, their detail, and the investigation read."""

from collections.abc import Callable
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Path, Query

from mra.api import assembly
from mra.api.credits_assembly import order_credit_match
from mra.api.deps import MerchantContext, MerchantDep, PageDep
from mra.api.errors import error_responses, not_found
from mra.api.investigations import deadline_of, investigation_of, investigation_ref
from mra.api.paging import paginate
from mra.api.schemas import (
    DifferenceType,
    Investigation,
    OrderDetail,
    OrderSummary,
    OrderSummaryPage,
)
from mra.core.params import DEFAULT_PARAMS as PARAMS
from mra.core.records import OrderId

router = APIRouter(prefix="/api/merchants/{merchantId}", tags=["orders"])

OrderSortBy = Literal[
    "orderTime",
    "expectedPayoutDate",
    "contractualNetVnd",
    "exposureVnd",
    "differenceType",
    "amountDueVnd",
]
OrderIdPath = Annotated[str, Path(alias="orderId")]

# An order's payment is due unless it is still inside its term or was never assessed; the match
# rates are counted over the due orders (core/measures.py).
NOT_DUE = (None, DifferenceType.DELAY, DifferenceType.NOT_ASSESSED)

# The status column reads most urgent first, so it sorts in this order, not by the codes.
STATUS_PRIORITY = {
    kind: rank
    for rank, kind in enumerate(
        (
            DifferenceType.LOSS,
            DifferenceType.EXCESS,
            DifferenceType.BOOKKEEPING,
            DifferenceType.DELAY,
            DifferenceType.NONE,
            DifferenceType.NOT_ASSESSED,
        )
    )
}

SORT_KEYS: dict[str, Callable[[OrderSummary], Any]] = {
    "orderTime": lambda o: o.order_time,
    "expectedPayoutDate": lambda o: o.expected_payout_date,
    "contractualNetVnd": lambda o: o.contractual_net_vnd,
    "amountDueVnd": lambda o: o.amount_due_vnd,
    "exposureVnd": lambda o: o.exposure_vnd,
    "differenceType": lambda o: (
        None if o.difference_type is None else STATUS_PRIORITY[o.difference_type]
    ),
}


def find_order(ctx: MerchantContext, order_id: str) -> OrderDetail:
    if ctx.engine is not None:
        orders = ctx.engine.view.details
    else:
        assert ctx.sample is not None
        orders = {o.order_id: o for o in ctx.sample.orders}
    order = orders.get(order_id)
    if order is None:
        raise not_found()
    return order


@router.get(
    "/orders",
    response_model=OrderSummaryPage,
    responses=error_responses(401, 403, 422),
)
def list_orders(
    ctx: MerchantDep,
    paging: PageDep,
    sort_by: Annotated[OrderSortBy, Query(alias="sortBy")] = "orderTime",
    difference_type: Annotated[DifferenceType | None, Query(alias="differenceType")] = None,
    root_cause: Annotated[str | None, Query(alias="rootCause")] = None,
    channel: Annotated[str | None, Query()] = None,
    provider: Annotated[str | None, Query()] = None,
    is_exception: Annotated[bool | None, Query(alias="isException")] = None,
    is_due: Annotated[bool | None, Query(alias="isDue")] = None,
    code: Annotated[str | None, Query(alias="orderId")] = None,
) -> OrderSummaryPage:
    if ctx.engine is not None:
        rows = ctx.engine.view.summaries
    else:
        assert ctx.sample is not None
        rows = tuple(
            OrderSummary.model_validate(o, from_attributes=True) for o in ctx.sample.orders
        )
    kept = [
        row
        for row in rows
        if (difference_type is None or row.difference_type == difference_type)
        and (root_cause is None or row.root_cause == root_cause)
        and (channel is None or row.channel == channel)
        and (provider is None or row.provider == provider)
        and (is_exception is None or row.is_exception == is_exception)
        and (is_due is None or (row.difference_type not in NOT_DUE) == is_due)
        and (code is None or code.casefold() in row.order_id.casefold())
    ]
    page, pagination = paginate(kept, paging, SORT_KEYS[sort_by])
    return OrderSummaryPage(data=page, pagination=pagination)


@router.get(
    "/orders/{orderId}",
    response_model=OrderDetail,
    responses=error_responses(401, 403, 404, 422),
)
def get_order(ctx: MerchantDep, order_id: OrderIdPath) -> OrderDetail:
    order = find_order(ctx, order_id)
    if ctx.engine is None:
        return order
    with ctx.store() as store:
        detail = assembly.with_stored_findings(
            order,
            ctx.engine.run,
            ctx.engine.entries,
            ctx.engine.decisions,
            store,
            ctx,
            PARAMS,
        )
        case = store.latest_case(ctx.merchant_id, order_id, ctx.engine.run_id)
        match = order_credit_match(
            ctx.engine.credits, store.credit_match_states(ctx.merchant_id), order_id
        )
    update: dict[str, Any] = {"credit_match": match}
    if case is not None:
        update["latest_investigation"] = investigation_ref(case)
    return detail.model_copy(update=update)


@router.get(
    "/investigations/{investigationId}",
    response_model=Investigation,
    responses=error_responses(401, 403, 404, 422),
)
def get_investigation(
    ctx: MerchantDep, investigation_id: Annotated[str, Path(alias="investigationId")]
) -> Investigation:
    if ctx.engine is None:
        assert ctx.sample is not None
        found = next(
            (i for i in ctx.sample.investigations if i.investigation_id == investigation_id),
            None,
        )
        if found is None:
            raise not_found()
        return found
    if not ctx.has_database():
        raise not_found()
    with ctx.store() as store:
        view = store.get_investigation(ctx.merchant_id, investigation_id)
        if view is None:
            raise not_found()
        runs = store.case_runs(ctx.merchant_id, view.check.case_id)
    order_id = OrderId(view.investigation.order_id)
    assessment = ctx.engine.run.assessments.get(order_id)
    return investigation_of(
        view,
        runs,
        "" if assessment is None else assessment.primary,
        deadline_of(ctx.engine.decisions.get(order_id)),
    )
