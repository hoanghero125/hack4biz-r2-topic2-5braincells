"""Bank staff: one consenting merchant's summary."""

from fastapi import APIRouter

from mra.api import assembly
from mra.api.deps import BankMerchantDep
from mra.api.engine import merchant_ref
from mra.api.errors import error_responses
from mra.api.measures_assembly import totals_of
from mra.api.schemas import BankMerchantSummary, ConsentPurpose
from mra.core.params import DEFAULT_PARAMS as PARAMS

router = APIRouter(prefix="/api/bank", tags=["bank"])


@router.get(
    "/merchants/{merchantId}/summary",
    response_model=BankMerchantSummary,
    responses=error_responses(401, 403, 404, 422),
)
def get_merchant_summary(ctx: BankMerchantDep) -> BankMerchantSummary:
    """The merchant's own figures and, in engine mode, its rules-only recommendation."""
    engine = ctx.engine
    if engine is not None:
        assert ctx.consent is not None  # the access check read it, and it is a grant
        return BankMerchantSummary(
            merchant=merchant_ref(engine.scope).model_copy(update={"shared_with_bank": True}),
            consent=assembly.consent_of(ctx.consent),
            totals=totals_of(ctx.merchant_id, engine.measures, PARAMS),
            recommendation=(
                engine.recommendation.model_copy(update={"merchant_verdicts": []})
                if engine.recommendation is not None
                else None
            ),
        )
    assert ctx.sample is not None
    sample = ctx.sample
    consent = next(c for c in sample.consents if c.purpose == ConsentPurpose.BANK_ADVISORY)
    return BankMerchantSummary(
        merchant=sample.ref,
        consent=consent,
        totals=sample.totals(),
        recommendation=sample.recommendation,
    )
