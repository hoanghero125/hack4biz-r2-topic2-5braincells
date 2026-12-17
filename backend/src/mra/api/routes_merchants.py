"""Merchants the user may open, and one merchant's overview."""

from fastapi import APIRouter

from mra.api import assembly
from mra.api.deps import MerchantDep, VisibleMerchantsDep
from mra.api.errors import error_responses
from mra.api.measures_assembly import priorities_of, totals_of
from mra.api.schemas import MerchantList, MerchantOverview
from mra.core.params import DEFAULT_PARAMS as PARAMS

router = APIRouter(prefix="/api", tags=["merchants"])


@router.get("/merchants", response_model=MerchantList, responses=error_responses(401))
def list_merchants(merchants: VisibleMerchantsDep) -> MerchantList:
    return MerchantList(data=merchants)


@router.get(
    "/merchants/{merchantId}/overview",
    response_model=MerchantOverview,
    responses=error_responses(401, 403, 422),
)
def get_overview(ctx: MerchantDep) -> MerchantOverview:
    """The merchant's figures; in engine mode the next things to do are the head of the findings
    route's own list."""
    engine = ctx.engine
    if engine is None:
        assert ctx.sample is not None
        return ctx.sample.overview
    stored = assembly.Stored({}, {})  # without a database nothing is stored, and a read makes none
    if ctx.has_database():
        with ctx.store() as store:
            stored = assembly.read_stored(store, ctx, engine.entries, engine.decisions)
    findings = assembly.findings_of(engine.run, engine.entries, engine.decisions, stored, PARAMS)
    totals = totals_of(ctx.merchant_id, engine.measures, PARAMS)
    return MerchantOverview(**dict(totals), priorities=priorities_of(findings))
