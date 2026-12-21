"""Who holds the merchant's money not yet received."""

from fastapi import APIRouter

from mra.api import assembly
from mra.api.deps import MerchantDep
from mra.api.errors import error_responses
from mra.api.receivables_assembly import holders_of
from mra.api.sample_data import sample_receivables
from mra.api.schemas import FindingState, ReceivableHolders
from mra.core.holders import group_by_holder, receivables_of_run
from mra.core.params import DEFAULT_PARAMS as PARAMS
from mra.core.records import OrderId

router = APIRouter(prefix="/api/merchants/{merchantId}", tags=["receivables"])


@router.get(
    "/receivables/holders",
    response_model=ReceivableHolders,
    responses=error_responses(401, 403, 422),
)
def get_receivable_holders(ctx: MerchantDep) -> ReceivableHolders:
    """The receivables of the list, grouped by holder, the overdue split by ageing band."""
    if ctx.engine is None:
        assert ctx.sample is not None
        return holders_of(
            ctx.merchant_id, group_by_holder(sample_receivables(ctx.sample), PARAMS), PARAMS
        )
    engine = ctx.engine
    with ctx.store() as store:
        stored = assembly.read_stored(store, ctx, engine.entries, engine.decisions)
    findings = assembly.findings_of(engine.run, engine.entries, engine.decisions, stored, PARAMS)
    # The findings still being watched are the money not yet due, the amount each still waits for.
    not_due = {
        OrderId(f.order_id): f.waiting.still_due_vnd
        for f in findings
        if f.state == FindingState.WATCHING and f.waiting is not None and f.order_id is not None
    }
    rows = receivables_of_run(engine.scope, engine.run, not_due, PARAMS)
    return holders_of(ctx.merchant_id, group_by_holder(rows, PARAMS), PARAMS)
