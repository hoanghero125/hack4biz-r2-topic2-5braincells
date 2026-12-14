"""Bank staff: one consenting merchant's summary."""

from fastapi import APIRouter

from mra.api.deps import BankMerchantDep
from mra.api.errors import error_responses
from mra.api.schemas import BankMerchantSummary, ConsentPurpose

router = APIRouter(prefix="/api/bank", tags=["bank"])


@router.get(
    "/merchants/{merchantId}/summary",
    response_model=BankMerchantSummary,
    responses=error_responses(401, 403, 404, 422),
)
def get_merchant_summary(ctx: BankMerchantDep) -> BankMerchantSummary:
    consent = next(c for c in ctx.sample.consents if c.purpose == ConsentPurpose.BANK_ADVISORY)
    return BankMerchantSummary(
        merchant=ctx.sample.ref,
        consent=consent,
        totals=ctx.sample.totals(),
        recommendation=ctx.sample.recommendation,
    )
