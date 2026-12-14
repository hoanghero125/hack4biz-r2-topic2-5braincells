"""Orders, their detail, and their investigations."""

from collections.abc import Callable
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Body, Path, Query, Response

from mra.api import workflow
from mra.api.deps import MerchantContext, MerchantDep, PageDep
from mra.api.errors import error_responses, not_found
from mra.api.paging import paginate
from mra.api.schemas import (
    DifferenceType,
    Investigation,
    InvestigationRef,
    InvestigationRequest,
    OrderDetail,
    OrderSummary,
    OrderSummaryPage,
)

router = APIRouter(prefix="/api/merchants/{merchantId}", tags=["orders"])

OrderSortBy = Literal["orderTime", "expectedPayoutDate", "contractualNetVnd", "exposureVnd"]
OrderIdPath = Annotated[str, Path(alias="orderId")]

SORT_KEYS: dict[str, Callable[[OrderSummary], Any]] = {
    "orderTime": lambda o: o.order_time,
    "expectedPayoutDate": lambda o: o.expected_payout_date,
    "contractualNetVnd": lambda o: o.contractual_net_vnd,
    "exposureVnd": lambda o: o.exposure_vnd,
}


def find_order(ctx: MerchantContext, order_id: str) -> OrderDetail:
    orders = (
        ctx.view.details if ctx.view is not None else {o.order_id: o for o in ctx.sample.orders}
    )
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
) -> OrderSummaryPage:
    rows = (
        ctx.view.summaries
        if ctx.view is not None
        else tuple(OrderSummary.model_validate(o, from_attributes=True) for o in ctx.sample.orders)
    )
    kept = [
        row
        for row in rows
        if (difference_type is None or row.difference_type == difference_type)
        and (root_cause is None or row.root_cause == root_cause)
        and (channel is None or row.channel == channel)
        and (provider is None or row.provider == provider)
        and (is_exception is None or row.is_exception == is_exception)
    ]
    page, pagination = paginate(kept, paging, SORT_KEYS[sort_by])
    return OrderSummaryPage(data=page, pagination=pagination)


@router.get(
    "/orders/{orderId}",
    response_model=OrderDetail,
    responses=error_responses(401, 403, 404, 422),
)
def get_order(ctx: MerchantDep, order_id: OrderIdPath) -> OrderDetail:
    return find_order(ctx, order_id)


@router.post(
    "/orders/{orderId}/investigations",
    response_model=InvestigationRef,
    status_code=202,
    responses={200: {"model": InvestigationRef}, **error_responses(401, 403, 404, 409, 422)},
)
def start_investigation(
    ctx: MerchantDep,
    order_id: OrderIdPath,
    response: Response,
    body: Annotated[InvestigationRequest | None, Body()] = None,
) -> InvestigationRef:
    """202 for a new investigation; 200 with the stored one for the same inputs."""
    status, reference = workflow.investigate(
        find_order(ctx, order_id), force=body is not None and body.force
    )
    response.status_code = status
    return reference


@router.get(
    "/investigations/{investigationId}",
    response_model=Investigation,
    responses=error_responses(401, 403, 404, 422),
)
def get_investigation(
    ctx: MerchantDep, investigation_id: Annotated[str, Path(alias="investigationId")]
) -> Investigation:
    found = next(
        (i for i in ctx.sample.investigations if i.investigation_id == investigation_id), None
    )
    if found is None:
        raise not_found()
    return found
