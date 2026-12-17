"""Merchants the user may open, and one merchant's overview."""

from fastapi import APIRouter

from mra.api.deps import MerchantDep, VisibleMerchantsDep
from mra.api.errors import error_responses
from mra.api.schemas import MerchantList, MerchantOverview

router = APIRouter(prefix="/api", tags=["merchants"])


@router.get("/merchants", response_model=MerchantList, responses=error_responses(401))
def list_merchants(merchants: VisibleMerchantsDep) -> MerchantList:
    return MerchantList(data=merchants)


@router.get(
    "/merchants/{merchantId}/overview",
    response_model=MerchantOverview,
    responses=error_responses(401, 403, 422, 501),
)
def get_overview(ctx: MerchantDep) -> MerchantOverview:
    return ctx.sample_or_not_available().overview
