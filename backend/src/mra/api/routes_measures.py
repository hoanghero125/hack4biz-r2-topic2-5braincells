"""Measures and the channel recommendation."""

from typing import Annotated

from fastapi import APIRouter, Query

from mra.api.deps import MerchantDep
from mra.api.errors import error_responses, not_available
from mra.api.schemas import MeasureGroupBy, MeasureSheet, Recommendation

router = APIRouter(prefix="/api/merchants/{merchantId}", tags=["measures"])


@router.get(
    "/measures",
    response_model=MeasureSheet,
    responses=error_responses(401, 403, 422, 501),
)
def get_measures(
    ctx: MerchantDep,
    group_by: Annotated[MeasureGroupBy, Query(alias="groupBy")] = MeasureGroupBy.CHANNEL,
) -> MeasureSheet:
    sample = ctx.sample_or_not_available()
    return next(sheet for sheet in sample.measures if sheet.group_by == group_by)


@router.get(
    "/recommendation",
    response_model=Recommendation,
    responses=error_responses(401, 403, 422, 501),
)
def get_recommendation(ctx: MerchantDep) -> Recommendation:
    return ctx.sample_or_not_available().recommendation


@router.post(
    "/recommendation/regenerate",
    response_model=Recommendation,
    status_code=200,
    responses=error_responses(401, 403, 422, 501),
)
def regenerate_recommendation(ctx: MerchantDep) -> Recommendation:
    """No recommendation is computed or stored in this version."""
    raise not_available()
