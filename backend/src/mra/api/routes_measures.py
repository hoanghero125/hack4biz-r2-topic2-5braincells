"""Measures and the channel recommendation."""

from typing import Annotated

from fastapi import APIRouter, Query

from mra.api.deps import MerchantDep
from mra.api.errors import error_responses, not_available
from mra.api.measures_assembly import sheet_of
from mra.api.schemas import MeasureGroupBy, MeasureSheet, Recommendation
from mra.core.params import DEFAULT_PARAMS as PARAMS

router = APIRouter(prefix="/api/merchants/{merchantId}", tags=["measures"])


@router.get(
    "/measures",
    response_model=MeasureSheet,
    responses=error_responses(401, 403, 422),
)
def get_measures(
    ctx: MerchantDep,
    group_by: Annotated[MeasureGroupBy, Query(alias="groupBy")] = MeasureGroupBy.CHANNEL,
) -> MeasureSheet:
    if ctx.engine is not None:
        return sheet_of(ctx.merchant_id, ctx.engine.measures, group_by, PARAMS)
    assert ctx.sample is not None
    return next(sheet for sheet in ctx.sample.measures if sheet.group_by == group_by)


@router.get(
    "/recommendation",
    response_model=Recommendation,
    responses=error_responses(401, 403, 422),
)
def get_recommendation(ctx: MerchantDep) -> Recommendation:
    if ctx.engine is not None:
        return ctx.engine.recommendation
    assert ctx.sample is not None
    return ctx.sample.recommendation


@router.post(
    "/recommendation/regenerate",
    response_model=Recommendation,
    status_code=200,
    responses=error_responses(401, 403, 422, 501),
)
def regenerate_recommendation(ctx: MerchantDep) -> Recommendation:
    """The rules-only recommendation is computed once from the loaded data and not stored, so there is nothing to regenerate."""  # noqa: E501
    raise not_available()
