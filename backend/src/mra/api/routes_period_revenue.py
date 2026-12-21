"""The period revenue: the bridge from the money received to the revenue of the period, and the
bank credits that are not sales."""

from fastapi import APIRouter

from mra.api.deps import MerchantDep
from mra.api.errors import error_responses
from mra.api.period_revenue_assembly import period_revenue_of
from mra.api.schemas import PeriodRevenue

router = APIRouter(prefix="/api/merchants/{merchantId}", tags=["measures"])


@router.get(
    "/period-revenue",
    response_model=PeriodRevenue,
    responses=error_responses(401, 403, 422),
)
def get_period_revenue(ctx: MerchantDep) -> PeriodRevenue:
    """The revenue of the data period, per channel and for all channels, bridged from the money
    received, with the bank credits that are not sales. For review; it is not a tax return."""
    if ctx.engine is not None:
        return period_revenue_of(ctx.merchant_id, ctx.engine.period)
    assert ctx.sample is not None
    return ctx.sample.period_revenue
