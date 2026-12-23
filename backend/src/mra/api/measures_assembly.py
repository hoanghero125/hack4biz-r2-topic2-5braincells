"""The core's measures as the contract's answers.

This module maps values: a core figure becomes a field of the same meaning. It holds no rule and
computes nothing, except the overview's priorities, which it cuts to the head of the findings
route's own list. Every figure comes from `mra.core.measures`.
"""

from collections.abc import Sequence

from mra.api.schemas import (
    AgeingBucket,
    CreditSummary,
    DeductionBreakdown,
    DifferenceCount,
    DifferenceType,
    ExposureBreakdown,
    Finding,
    FindingState,
    LabelCode,
    MeasureGroupBy,
    MeasureRow,
    MeasureSheet,
    OverviewTotals,
    Pile,
    Piles,
    PriorityItem,
    Rate,
    SettlementSpeed,
)
from mra.core import measures as core
from mra.core.measures import Credits, Deductions, GroupMeasures, MerchantMeasures, Parts
from mra.core.params import RuleParams

# how many next things to do the merchant home shows; a screen's length, not a rule, so it is not a
# rule parameter and not in the run id
OVERVIEW_QUEUE_HEAD_SIZE = 5

OPEN_STATES = (FindingState.OPEN, FindingState.AWAITING_DETERMINATION, FindingState.PROPOSED)


def exposure_of(parts: Parts) -> ExposureBreakdown:
    return ExposureBreakdown(
        total_vnd=parts.total_vnd,
        contractual_vnd=parts.contractual_vnd,
        projected_vnd=parts.projected_vnd,
        assumed_card_rail_vnd=parts.assumed_card_rail_vnd,
        conflicting_evidence_vnd=parts.conflicting_evidence_vnd,
        reporting_convention_vnd=parts.reporting_convention_vnd,
    )


def deductions_of(d: Deductions) -> DeductionBreakdown:
    return DeductionBreakdown(
        payment_fee_vnd=d.payment_fee_vnd,
        commission_vnd=d.commission_vnd,
        withholding_vnd=d.withholding_vnd,
        shipping_merchant_vnd=d.shipping_merchant_vnd,
        penalties_vnd=d.penalties_vnd,
        total_vnd=d.total_vnd,
        assumed_card_rail_vnd=d.assumed_card_rail_vnd,
    )


def rate_of(rate: core.Rate, p: RuleParams) -> Rate:
    return Rate(
        numerator=rate.numerator,
        denominator=rate.denominator,
        sample_orders=rate.sample_orders,
        bps=rate.bps,
        low_volume=rate.low_volume(p),
    )


def row_of(m: GroupMeasures, p: RuleParams, *, period_costs: bool) -> MeasureRow:
    """One group's row; `period_costs` False (a channel row) leaves `periodCostsVnd` null."""
    t = m.totals
    return MeasureRow(
        key=m.key,
        orders=t.orders,
        in_transit_orders=t.in_transit_orders,
        not_assessed_orders=t.not_assessed_orders,
        due_orders=t.due_orders,
        money_matched_bps=m.money_matched.bps,
        fully_matched_bps=m.fully_matched.bps,
        money_matched=rate_of(m.money_matched, p),
        fully_matched=rate_of(m.fully_matched, p),
        deductions_as_taken=deductions_of(t.taken),
        deductions_by_contract=deductions_of(t.by_contract),
        second_capture_fees_vnd=t.second_capture_fees_vnd,
        other_deductions_vnd=t.other_deductions_vnd,
        period_costs_vnd=t.period_costs_vnd if period_costs else None,
        settled_orders=t.settled_orders,
        gross_receivable_vnd=t.gross_receivable_vnd,
        effective_fee_bps=m.effective_fee.bps,
        contract_fee_bps=m.contract_fee.bps,
        total_deduction_rate_bps=m.total_deduction_rate.bps,
        effective_fee=rate_of(m.effective_fee, p),
        contract_fee=rate_of(m.contract_fee, p),
        contract_fee_labels=(
            [LabelCode.ASSUMED_CARD_RAIL] if m.contract_fee_assumed_card_rail else []
        ),
        total_deduction_rate=rate_of(m.total_deduction_rate, p),
        settlement=SettlementSpeed(
            median_days=(
                None if m.median_half_days is None else core.half_days_text(m.median_half_days)
            ),
            paid_count=t.paid_orders,
            max_days=m.max_days,
            on_time_rate_bps=m.on_time.bps,
            on_time=rate_of(m.on_time, p),
            unpaid_past_grace=t.unpaid_past_grace,
        ),
        unresolved=[
            DifferenceCount(difference_type=DifferenceType(kind.value), count=count)
            for kind, count in t.unresolved
        ],
        open_owed=exposure_of(t.owed),
        open_held=exposure_of(t.held),
        ageing=[
            AgeingBucket(
                from_days=b.from_days, to_days=b.to_days, owed_vnd=b.owed_vnd, held_vnd=b.held_vnd
            )
            for b in m.ageing
        ],
        oldest_owed_days=t.oldest_owed_days,
        oldest_held_days=t.oldest_held_days,
        low_volume=m.low_volume,
    )


def credits_of(c: Credits) -> CreditSummary:
    return CreditSummary(
        sales_credits_vnd=c.sales_credits_vnd,
        refund_batches_vnd=c.refund_batches_vnd,
        chargebacks_vnd=c.chargebacks_vnd,
        bank_interest_vnd=c.bank_interest_vnd,
        owner_topups_vnd=c.owner_topups_vnd,
        other_credits_vnd=c.other_credits_vnd,
    )


def sheet_of(
    merchant_id: str, m: MerchantMeasures, group_by: MeasureGroupBy, p: RuleParams
) -> MeasureSheet:
    """The rows of one grouping in ascending key order, the merchant's own row (key `ALL`) and its
    credits. A channel row has no period costs; a provider row and the total have."""
    by_channel = group_by == MeasureGroupBy.CHANNEL
    groups = m.by_channel if by_channel else m.by_provider
    return MeasureSheet(
        merchant_id=merchant_id,
        group_by=group_by,
        rows=[
            row_of(core.group_measures(key, totals, p), p, period_costs=not by_channel)
            for key, totals in groups.items()
        ],
        total=row_of(core.group_measures("ALL", m.total, p), p, period_costs=True),
        credits=credits_of(m.credits),
    )


def _pile_of(pile: core.Pile) -> Pile:
    return Pile(
        order_count=pile.orders,
        amount_vnd=pile.amount.total_vnd,
        parts=exposure_of(pile.amount),
    )


def totals_of(merchant_id: str, m: MerchantMeasures, p: RuleParams) -> OverviewTotals:
    t = m.total
    return OverviewTotals(
        merchant_id=merchant_id,
        cutoff_date=p.cutoff_date.value,
        earned_vnd=t.earned.total_vnd,
        earned_parts=exposure_of(t.earned),
        received_vnd=t.received_vnd,
        piles=Piles(
            matched=_pile_of(t.matched),
            on_the_way=_pile_of(t.on_the_way),
            needs_action=_pile_of(t.needs_action),
            not_assessed=_pile_of(t.not_assessed),
        ),
        owed=exposure_of(t.owed),
        held=exposure_of(t.held),
        ties_out=core.ties_out(
            due=t.earned.total_vnd,
            received=t.received_vnd,
            owed=t.owed.total_vnd,
            on_the_way=t.on_the_way.amount.total_vnd,
            held=t.held.total_vnd,
        ),
    )


def priorities_of(findings: Sequence[Finding]) -> list[PriorityItem]:
    """The first open items of the findings route's list, in its order."""
    open_items = [f for f in findings if f.state in OPEN_STATES]
    return [
        PriorityItem(
            finding_id=f.finding_id,
            order_id=f.order_id,
            root_cause=f.root_cause,
            priority=f.priority,
            exposure_vnd=f.exposure_vnd,
            labels=list(f.labels),
        )
        for f in open_items[:OVERVIEW_QUEUE_HEAD_SIZE]
    ]
