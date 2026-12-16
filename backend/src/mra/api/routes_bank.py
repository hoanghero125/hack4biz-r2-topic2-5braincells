"""Bank staff: one consenting merchant's summary."""

from fastapi import APIRouter

from mra.api.deps import BankMerchantDep
from mra.api.errors import error_responses
from mra.api.schemas import BankMerchantSummary, ConsentPurpose

router = APIRouter(prefix="/api/bank", tags=["bank"])


@router.get(
    "/merchants/{merchantId}/summary",
    response_model=BankMerchantSummary,
    responses=error_responses(401, 403, 404, 422, 501),
)
def get_merchant_summary(ctx: BankMerchantDep) -> BankMerchantSummary:
    sample = ctx.sample_or_not_available()
    consent = next(c for c in sample.consents if c.purpose == ConsentPurpose.BANK_ADVISORY)
    return BankMerchantSummary(
        merchant=sample.ref,
        consent=consent,
        totals=sample.totals(),
        recommendation=sample.recommendation,
    )
