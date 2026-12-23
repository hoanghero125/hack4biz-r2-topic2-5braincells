"""The Analyze measures (architecture section 6; BRD R-23 to R-25).

Every figure is a sum over orders of one per-order record, `order_totals`, so a channel, a provider,
a merchant and the data set are all `combine` of the same records and cannot disagree. Every
classification (difference type, labels, exposure, primary cause, forecast fees and dates, capture
used, evidence) is read from the merchant's run; nothing here decides a cause or a window again.
Money is whole-VND `int`; a rate is a numerator and a denominator with its sample; a median is held
as twice its value in whole days.

Everything takes a `MerchantScope` and that merchant's run, or totals already computed. Nothing
here takes a merchant id together with the data set.
"""

from collections import Counter
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, replace
from datetime import date
from enum import StrEnum
from types import MappingProxyType
from typing import Any

from mra.core.bank_lines import SALE_LINE, BankLineKind
from mra.core.calendar import local_time
from mra.core.entitlement import REFUND_LINE, MoneyLabel, order_entitlement
from mra.core.evidence import PARTIAL_STATUS, OrderEvidence, ProjectionKind
from mra.core.forecast import Label
from mra.core.params import RuleParams
from mra.core.pipeline import MerchantFindingKind, MerchantRun
from mra.core.records import MerchantId, OrderId, Payment, SettlementLine, SettlementLineId
from mra.core.scope import MerchantScope
from mra.core.sizing import DifferenceType, OrderAssessment

NO_PAYMENT = "NO_PAYMENT"  # provider key of an order with no payment by gateway reference
SEVERAL_PROVIDERS = "SEVERAL_PROVIDERS"  # provider key when its payments name several providers
DEDUCTION_LINE_TYPES = ("payment_fee", "commission", "withholding", "shipping_fee", "penalty")

_UNRESOLVED_TYPES = (
    DifferenceType.LOSS,
    DifferenceType.EXCESS,
    DifferenceType.BOOKKEEPING,
    DifferenceType.DELAY,
)
_PAYMENT_FEE, _COMMISSION, _WITHHOLDING, _SHIPPING, _PENALTY = DEDUCTION_LINE_TYPES


class ExposurePart(StrEnum):
    CONTRACTUAL = "CONTRACTUAL"
    PROJECTED = "PROJECTED"
    ASSUMED_CARD_RAIL = "ASSUMED_CARD_RAIL"
    CONFLICTING_EVIDENCE = "CONFLICTING_EVIDENCE"
    REPORTING_CONVENTION = "REPORTING_CONVENTION"


class AgeingAnchor(StrEnum):
    """Values of the parameters `ageing_anchors` and `ageing_fallback_anchor`."""

    EXPECTED_PAYOUT_DATE = "EXPECTED_PAYOUT_DATE"  # the forecast's, else the projection's
    PAYOUT_DATE = "PAYOUT_DATE"
    DEBIT_DATE = "DEBIT_DATE"
    CANCELLATION = "CANCELLATION"
    PAYMENT_DATE = "PAYMENT_DATE"
    ORDER_DATE = "ORDER_DATE"
    COUNTED_DAY = "COUNTED_DAY"
    LINKED_PAYMENT_DATE = "LINKED_PAYMENT_DATE"


@dataclass(frozen=True, slots=True)
class Parts:
    """An amount split by what it rests on; every field is a positive VND sum."""

    contractual_vnd: int
    projected_vnd: int
    assumed_card_rail_vnd: int
    conflicting_evidence_vnd: int
    reporting_convention_vnd: int

    @property
    def total_vnd(self) -> int:
        return (
            self.contractual_vnd
            + self.projected_vnd
            + self.assumed_card_rail_vnd
            + self.conflicting_evidence_vnd
            + self.reporting_convention_vnd
        )


@dataclass(frozen=True, slots=True)
class Deductions:
    """Positive VND taken from the merchant, by type. `assumed_card_rail_vnd` is the part of the
    total that rests on an assumed card rail (0 on the as-taken column)."""

    payment_fee_vnd: int
    commission_vnd: int
    withholding_vnd: int
    shipping_merchant_vnd: int
    penalties_vnd: int
    assumed_card_rail_vnd: int

    @property
    def total_vnd(self) -> int:
        return (
            self.payment_fee_vnd
            + self.commission_vnd
            + self.withholding_vnd
            + self.shipping_merchant_vnd
            + self.penalties_vnd
        )


@dataclass(frozen=True, slots=True)
class Rate:
    numerator: int
    denominator: int
    sample_orders: int

    @property
    def bps(self) -> int | None:
        return ratio_bps(self.numerator, self.denominator)

    def low_volume(self, p: RuleParams) -> bool:
        return self.sample_orders < p.measure_min_sample_orders.value


@dataclass(frozen=True, slots=True)
class Pile:
    orders: int
    amount: Parts  # amount.total_vnd is the pile's amount


@dataclass(frozen=True, slots=True)
class MeasureTotals:
    """Additive sums over a group of orders (one order, a channel, a provider, a merchant, the
    data set). Every field adds except the two `oldest_*`, which take the largest. Tuples indexed
    by ageing bucket have len(p.ageing_bucket_upper_days) + 1 entries."""

    orders: int
    in_transit_orders: int
    not_assessed_orders: int
    fully_matched_orders: int  # due and NONE
    money_matched_orders: int  # due and (NONE, or BOOKKEEPING without CONFLICTING_EVIDENCE)
    taken: Deductions  # over paid orders
    by_contract: Deductions  # over paid orders
    second_capture_fees_vnd: int
    other_deductions_vnd: int  # deduction lines in neither breakdown nor the second capture's
    period_costs_vnd: int  # provider rows and totals only
    settled_orders: int
    gross_receivable_vnd: int  # over settled orders
    fee_taken_vnd: int  # payment fee + commission as taken, settled orders
    fee_by_contract_vnd: int  # the same, as the contract says
    deductions_taken_on_settled_vnd: int  # all five as taken, settled orders
    settled_on_assumed_card_rail: int  # settled orders priced on the assumed rail
    paid_days: tuple[tuple[int, int], ...]  # (days, count), sorted by days, counts > 0
    paid_on_time: int
    unpaid_past_grace: int
    unresolved: tuple[tuple[DifferenceType, int], ...]  # LOSS, EXCESS, BOOKKEEPING, DELAY
    owed: Parts
    held: Parts
    ageing_owed_vnd: tuple[int, ...]
    ageing_held_vnd: tuple[int, ...]
    oldest_owed_days: int | None
    oldest_held_days: int | None
    earned: Parts  # entitlement of assessed orders, by labelled part
    received_vnd: int  # money received of assessed orders
    matched: Pile  # difference type NONE; amount = money received
    on_the_way: Pile  # DELAY; amount = entitlement - received - exposure
    needs_action: Pile  # LOSS, EXCESS, BOOKKEEPING; amount = owed + held parts
    not_assessed: Pile  # NOT_ASSESSED; amount all 0

    @property
    def due_orders(self) -> int:
        return self.orders - self.in_transit_orders - self.not_assessed_orders

    @property
    def paid_orders(self) -> int:
        return sum(count for _, count in self.paid_days)


@dataclass(frozen=True, slots=True)
class AgeingBucket:
    from_days: int
    to_days: int | None  # None for the last bucket
    owed_vnd: int
    held_vnd: int


@dataclass(frozen=True, slots=True)
class GroupMeasures:
    """The measures of one group, derived from its totals; nothing here is computed twice."""

    key: str  # channel or provider code, or "ALL"
    totals: MeasureTotals
    money_matched: Rate  # sample = due orders
    fully_matched: Rate
    effective_fee: Rate  # sample = settled orders
    contract_fee: Rate
    contract_fee_assumed_card_rail: bool  # settled_on_assumed_card_rail > 0
    total_deduction_rate: Rate
    median_half_days: int | None
    max_days: int | None
    on_time: Rate  # sample = paid + unpaid past grace
    ageing: tuple[AgeingBucket, ...]  # from the totals and the bucket parameter
    low_volume: bool  # settled_orders < p.measure_min_sample_orders.value


@dataclass(frozen=True, slots=True)
class Credits:
    sales_credits_vnd: int
    refund_batches_vnd: int
    chargebacks_vnd: int
    bank_interest_vnd: int
    owner_topups_vnd: int
    other_credits_vnd: int


@dataclass(frozen=True, slots=True)
class MerchantMeasures:
    merchant_id: MerchantId
    total: MeasureTotals
    by_channel: Mapping[str, MeasureTotals]  # keys in ascending order
    by_provider: Mapping[str, MeasureTotals]  # period costs included
    credits: Credits
    cash_repeat_vnd: int  # cash that earned and received both count twice (`cash_day_repeat`)


# --- pure helpers ---------------------------------------------------------------------------------


def ratio_bps(numerator: int, denominator: int) -> int | None:
    """numerator / denominator in basis points, half up, in integers; `None` without a
    denominator."""
    if denominator == 0:
        return None
    return (20000 * numerator + denominator) // (2 * denominator)


def _value_at(histogram: tuple[tuple[int, int], ...], index: int) -> int:
    seen = 0
    for days, count in histogram:
        seen += count
        if index < seen:
            return days
    raise IndexError(index)


def median_half_days(histogram: tuple[tuple[int, int], ...]) -> int | None:
    """Twice the median of the days in a sorted histogram; `None` when it is empty."""
    n = sum(count for _, count in histogram)
    if n == 0:
        return None
    return _value_at(histogram, (n - 1) // 2) + _value_at(histogram, n // 2)


def half_days_text(half_days: int) -> str:
    """Twice-a-median as a decimal string: 3 -> "1.5", 4 -> "2.0", -1 -> "-0.5"."""
    a = abs(half_days)
    return ("-" if half_days < 0 else "") + f"{a // 2}.{5 if a % 2 else 0}"


def ageing_bucket(age_days: int, p: RuleParams) -> int:
    """Index of the ageing bucket of an age in days; an age below 0 counts as 0."""
    for index, upper in enumerate(p.ageing_bucket_upper_days.value):
        if age_days <= upper:
            return index
    return len(p.ageing_bucket_upper_days.value)


def exposure_part(labels: Iterable[MoneyLabel]) -> ExposurePart:
    """The one labelled part an order's amount belongs to, by the first label it carries."""
    held = set(labels)
    if MoneyLabel.CONFLICTING_EVIDENCE in held:
        return ExposurePart.CONFLICTING_EVIDENCE
    if MoneyLabel.PROJECTION in held:
        return ExposurePart.PROJECTED
    if MoneyLabel.ASSUMED_CARD_RAIL in held:
        return ExposurePart.ASSUMED_CARD_RAIL
    if MoneyLabel.REPORTING_CONVENTION in held:
        return ExposurePart.REPORTING_CONVENTION
    return ExposurePart.CONTRACTUAL


def _parts(part: ExposurePart, amount: int) -> Parts:
    return Parts(
        amount if part is ExposurePart.CONTRACTUAL else 0,
        amount if part is ExposurePart.PROJECTED else 0,
        amount if part is ExposurePart.ASSUMED_CARD_RAIL else 0,
        amount if part is ExposurePart.CONFLICTING_EVIDENCE else 0,
        amount if part is ExposurePart.REPORTING_CONVENTION else 0,
    )


_NO_PARTS = Parts(0, 0, 0, 0, 0)
_NO_DEDUCTIONS = Deductions(0, 0, 0, 0, 0, 0)


def _capture_used(scope: MerchantScope, ev: OrderEvidence) -> Payment | None:
    wanted = ev.forecast.capture_payment_id
    if wanted is None:
        return None
    return next((pay for pay in scope.payments if pay.payment_id == wanted), None)


def order_provider(scope: MerchantScope, ev: OrderEvidence) -> str:
    """The capture used's provider; else the one provider of all its payments; else
    `NO_PAYMENT` (none) or `SEVERAL_PROVIDERS`."""
    capture = _capture_used(scope, ev)
    if capture is not None:
        return capture.provider_code
    codes = {pay.provider_code for pay in ev.payments}
    if not codes:
        return NO_PAYMENT
    if len(codes) == 1:
        return next(iter(codes))
    return SEVERAL_PROVIDERS


def ties_out(*, due: int, received: int, owed: int, on_the_way: int, held: int) -> bool:
    """Whether the overview's figures tie out: amount due less money received equals the
    shortfall plus the money not yet due less the money held for customers."""
    return due - received == owed + on_the_way - held


def empty_totals(p: RuleParams) -> MeasureTotals:
    buckets = (0,) * (len(p.ageing_bucket_upper_days.value) + 1)
    return MeasureTotals(
        orders=0,
        in_transit_orders=0,
        not_assessed_orders=0,
        fully_matched_orders=0,
        money_matched_orders=0,
        taken=_NO_DEDUCTIONS,
        by_contract=_NO_DEDUCTIONS,
        second_capture_fees_vnd=0,
        other_deductions_vnd=0,
        period_costs_vnd=0,
        settled_orders=0,
        gross_receivable_vnd=0,
        fee_taken_vnd=0,
        fee_by_contract_vnd=0,
        deductions_taken_on_settled_vnd=0,
        settled_on_assumed_card_rail=0,
        paid_days=(),
        paid_on_time=0,
        unpaid_past_grace=0,
        unresolved=tuple((kind, 0) for kind in _UNRESOLVED_TYPES),
        owed=_NO_PARTS,
        held=_NO_PARTS,
        ageing_owed_vnd=buckets,
        ageing_held_vnd=buckets,
        oldest_owed_days=None,
        oldest_held_days=None,
        earned=_NO_PARTS,
        received_vnd=0,
        matched=Pile(0, _NO_PARTS),
        on_the_way=Pile(0, _NO_PARTS),
        needs_action=Pile(0, _NO_PARTS),
        not_assessed=Pile(0, _NO_PARTS),
    )


def _sum_columns(rows: Sequence[tuple[int, ...]]) -> tuple[int, ...]:
    return tuple(sum(column) for column in zip(*rows, strict=True))


def _largest(values: Iterable[int | None]) -> int | None:
    present = [value for value in values if value is not None]
    return max(present) if present else None


def _add_parts(items: Sequence[Parts]) -> Parts:
    return Parts(
        sum(i.contractual_vnd for i in items),
        sum(i.projected_vnd for i in items),
        sum(i.assumed_card_rail_vnd for i in items),
        sum(i.conflicting_evidence_vnd for i in items),
        sum(i.reporting_convention_vnd for i in items),
    )


def _add_deductions(items: Sequence[Deductions]) -> Deductions:
    return Deductions(
        sum(i.payment_fee_vnd for i in items),
        sum(i.commission_vnd for i in items),
        sum(i.withholding_vnd for i in items),
        sum(i.shipping_merchant_vnd for i in items),
        sum(i.penalties_vnd for i in items),
        sum(i.assumed_card_rail_vnd for i in items),
    )


def _add_piles(items: Sequence[Pile]) -> Pile:
    return Pile(sum(i.orders for i in items), _add_parts([i.amount for i in items]))


def _add_histograms(items: Sequence[tuple[tuple[int, int], ...]]) -> tuple[tuple[int, int], ...]:
    merged: Counter[int] = Counter()
    for histogram in items:
        for days, count in histogram:
            merged[days] += count
    return tuple(sorted(merged.items()))


def _add_unresolved(
    items: Sequence[tuple[tuple[DifferenceType, int], ...]],
) -> tuple[tuple[DifferenceType, int], ...]:
    return tuple((kind, sum(dict(item)[kind] for item in items)) for kind in _UNRESOLVED_TYPES)


def combine(items: Iterable[MeasureTotals], p: RuleParams) -> MeasureTotals:
    """The totals of a group: the sum of the totals of its parts. Every field adds except the two
    `oldest_*` days, which take the largest."""
    parts = list(items)
    if not parts:
        return empty_totals(p)
    return MeasureTotals(
        orders=sum(t.orders for t in parts),
        in_transit_orders=sum(t.in_transit_orders for t in parts),
        not_assessed_orders=sum(t.not_assessed_orders for t in parts),
        fully_matched_orders=sum(t.fully_matched_orders for t in parts),
        money_matched_orders=sum(t.money_matched_orders for t in parts),
        taken=_add_deductions([t.taken for t in parts]),
        by_contract=_add_deductions([t.by_contract for t in parts]),
        second_capture_fees_vnd=sum(t.second_capture_fees_vnd for t in parts),
        other_deductions_vnd=sum(t.other_deductions_vnd for t in parts),
        period_costs_vnd=sum(t.period_costs_vnd for t in parts),
        settled_orders=sum(t.settled_orders for t in parts),
        gross_receivable_vnd=sum(t.gross_receivable_vnd for t in parts),
        fee_taken_vnd=sum(t.fee_taken_vnd for t in parts),
        fee_by_contract_vnd=sum(t.fee_by_contract_vnd for t in parts),
        deductions_taken_on_settled_vnd=sum(t.deductions_taken_on_settled_vnd for t in parts),
        settled_on_assumed_card_rail=sum(t.settled_on_assumed_card_rail for t in parts),
        paid_days=_add_histograms([t.paid_days for t in parts]),
        paid_on_time=sum(t.paid_on_time for t in parts),
        unpaid_past_grace=sum(t.unpaid_past_grace for t in parts),
        unresolved=_add_unresolved([t.unresolved for t in parts]),
        owed=_add_parts([t.owed for t in parts]),
        held=_add_parts([t.held for t in parts]),
        ageing_owed_vnd=_sum_columns([t.ageing_owed_vnd for t in parts]),
        ageing_held_vnd=_sum_columns([t.ageing_held_vnd for t in parts]),
        oldest_owed_days=_largest(t.oldest_owed_days for t in parts),
        oldest_held_days=_largest(t.oldest_held_days for t in parts),
        earned=_add_parts([t.earned for t in parts]),
        received_vnd=sum(t.received_vnd for t in parts),
        matched=_add_piles([t.matched for t in parts]),
        on_the_way=_add_piles([t.on_the_way for t in parts]),
        needs_action=_add_piles([t.needs_action for t in parts]),
        not_assessed=_add_piles([t.not_assessed for t in parts]),
    )


def sum_credits(items: Iterable[Credits]) -> Credits:
    parts = list(items)
    return Credits(
        sum(c.sales_credits_vnd for c in parts),
        sum(c.refund_batches_vnd for c in parts),
        sum(c.chargebacks_vnd for c in parts),
        sum(c.bank_interest_vnd for c in parts),
        sum(c.owner_topups_vnd for c in parts),
        sum(c.other_credits_vnd for c in parts),
    )


# --- one order ----------------------------------------------------------------------------------


def _taken(lines: Iterable[SettlementLine]) -> Deductions:
    """The deduction lines as positive amounts taken, by type."""
    by_type: Counter[str] = Counter()
    for line in lines:
        by_type[line.line_type] -= line.amount_vnd
    return Deductions(
        by_type[_PAYMENT_FEE],
        by_type[_COMMISSION],
        by_type[_WITHHOLDING],
        by_type[_SHIPPING],
        by_type[_PENALTY],
        0,
    )


def _local_date(moment: Any) -> date:
    result: date = local_time(moment).date()
    return result


def _payment_date(payment: Payment) -> date:
    return _local_date(payment.completed_at or payment.initiated_at)


def _anchor_date(
    anchor: AgeingAnchor, scope: MerchantScope, ev: OrderEvidence, sale_dates: list[date]
) -> date | None:
    """The date an open difference is aged from; `None` when the order has none."""
    if anchor is AgeingAnchor.EXPECTED_PAYOUT_DATE:
        if ev.forecast.expected_payout_date is not None:
            return ev.forecast.expected_payout_date
        return None if ev.projection is None else ev.projection.expected_payout_date
    if anchor is AgeingAnchor.PAYOUT_DATE:
        return max(sale_dates) if sale_dates else None
    if anchor is AgeingAnchor.DEBIT_DATE:
        return min((debit.booking_date for debit in ev.tied_bank_debits), default=None)
    if anchor is AgeingAnchor.CANCELLATION:
        cancelled = ev.order.cancelled_at
        return None if cancelled is None else _local_date(cancelled)
    if anchor is AgeingAnchor.PAYMENT_DATE:
        return min(
            (_payment_date(pay) for pay in ev.payments if pay.status == PARTIAL_STATUS),
            default=None,
        )
    if anchor is AgeingAnchor.ORDER_DATE:
        return _local_date(ev.order.order_time)
    if anchor is AgeingAnchor.COUNTED_DAY:
        return None if ev.cash_day is None else ev.cash_day.business_date
    if anchor is AgeingAnchor.LINKED_PAYMENT_DATE:
        wanted = {fact.conflict.payment_id for fact in ev.link_conflicts}
        return min(
            (_payment_date(pay) for pay in scope.payments if pay.payment_id in wanted),
            default=None,
        )
    raise ValueError(f"unhandled ageing anchor {anchor}")


def _age_anchor(
    a: OrderAssessment,
    scope: MerchantScope,
    ev: OrderEvidence,
    sale_dates: list[date],
    p: RuleParams,
) -> date:
    chosen = dict(p.ageing_anchors.value).get(a.primary)
    if chosen is not None:
        found = _anchor_date(AgeingAnchor(chosen), scope, ev, sale_dates)
        if found is not None:
            return found
    fallback = _anchor_date(AgeingAnchor(p.ageing_fallback_anchor.value), scope, ev, sale_dates)
    assert fallback is not None  # the order date always exists
    return fallback


def _unpaid_past_grace(ev: OrderEvidence, capture_used: bool) -> bool:
    if capture_used:
        return ev.forecast.inside_window is False
    projection = ev.projection
    return (
        projection is not None
        and projection.kind is ProjectionKind.HELD
        and projection.inside_window is False
    )


def order_totals(
    scope: MerchantScope, run: MerchantRun, order_id: OrderId, p: RuleParams
) -> MeasureTotals:
    """Every per-order rule of architecture section 6: the order's own record, which every group
    adds up."""
    a = run.assessments[order_id]
    ev = run.evidence[order_id]
    kind = a.difference_type
    assessed = kind is not DifferenceType.NOT_ASSESSED
    in_transit = kind is DifferenceType.DELAY
    due = assessed and not in_transit
    conflicting = MoneyLabel.CONFLICTING_EVIDENCE in a.labels
    part = exposure_part(a.labels)

    # The capture used, its payout lines, and the lines of the order's other captures.
    capture = _capture_used(scope, ev)
    used_txn = None if capture is None else capture.provider_txn_id
    used_lines = tuple(
        line
        for line in ev.payout_lines
        if used_txn is not None and line.provider_txn_id == used_txn
    )
    second_txn = (
        set()
        if capture is None
        else {
            pay.provider_txn_id
            for pay in ev.captures
            if pay.payment_id != capture.payment_id
            and pay.provider_txn_id is not None
            and pay.provider_txn_id != used_txn
        }
    )
    second_lines = [line for line in ev.payout_lines if line.provider_txn_id in second_txn]
    all_deductions = -sum(
        line.amount_vnd for line in ev.payout_lines if line.line_type in DEDUCTION_LINE_TYPES
    )

    sale_dates = [
        scope.settlements[line.settlement_id].settlement_date
        for line in ev.payout_lines
        if line.line_type == SALE_LINE
    ]
    used_sale_dates = [
        scope.settlements[line.settlement_id].settlement_date
        for line in used_lines
        if line.line_type == SALE_LINE
    ]
    paid = assessed and capture is not None and not ev.is_cash and bool(used_sale_dates)
    settled = (
        paid
        and not any(line.line_type == REFUND_LINE for line in ev.payout_lines)
        and ev.confirmed_refund_vnd == 0
    )

    taken = _NO_DEDUCTIONS
    by_contract = _NO_DEDUCTIONS
    gross = 0
    assumed_rail = Label.ASSUMED_CARD_RAIL in ev.forecast.labels
    paid_days: tuple[tuple[int, int], ...] = ()
    on_time = 0
    if paid:
        used_deductions = [line for line in used_lines if line.line_type in DEDUCTION_LINE_TYPES]
        taken = _taken(used_deductions)
        fees = ev.forecast.fees
        assert fees is not None and ev.forecast.clock_started_at is not None
        penalties = taken.penalties_vnd if ev.delivered_after_promise is True else 0
        contract_total = (
            fees.processing_fee_vnd
            + fees.commission_vnd
            + fees.payout_deduction_vnd
            + ev.order.shipping_merchant_vnd
            + penalties
        )
        by_contract = Deductions(
            fees.processing_fee_vnd,
            fees.commission_vnd,
            fees.payout_deduction_vnd,
            ev.order.shipping_merchant_vnd,
            penalties,
            contract_total if assumed_rail else 0,
        )
        days = (min(used_sale_dates) - _local_date(ev.forecast.clock_started_at)).days
        paid_days = ((days, 1),)
        expected = ev.forecast.expected_payout_date
        on_time = int(expected is not None and min(used_sale_dates) <= expected)
        if settled:
            order = ev.order
            gross = (
                order.seller_basis_vnd + order.discount_platform_vnd + order.shipping_customer_vnd
            )

    second = -sum(
        line.amount_vnd for line in second_lines if line.line_type in DEDUCTION_LINE_TYPES
    )
    other = all_deductions - taken.total_vnd - second

    exposure = a.exposure_vnd if assessed and a.exposure_vnd is not None else 0
    owed = _parts(part, exposure) if exposure > 0 else _NO_PARTS
    held = _parts(part, -exposure) if exposure < 0 else _NO_PARTS
    ageing_owed = [0] * (len(p.ageing_bucket_upper_days.value) + 1)
    ageing_held = list(ageing_owed)
    oldest_owed: int | None = None
    oldest_held: int | None = None
    if exposure != 0:
        age = (p.cutoff_date.value - _age_anchor(a, scope, ev, sale_dates, p)).days
        if exposure > 0:
            ageing_owed[ageing_bucket(age, p)] = exposure
            oldest_owed = max(age, 0)
        else:
            ageing_held[ageing_bucket(age, p)] = -exposure
            oldest_held = max(age, 0)

    entitlement = a.entitlement_vnd or 0
    received = a.money_received_vnd or 0
    return MeasureTotals(
        orders=1,
        in_transit_orders=int(in_transit),
        not_assessed_orders=int(not assessed),
        fully_matched_orders=int(due and kind is DifferenceType.NONE),
        money_matched_orders=int(
            due
            and (
                kind is DifferenceType.NONE
                or (kind is DifferenceType.BOOKKEEPING and not conflicting)
            )
        ),
        taken=taken,
        by_contract=by_contract,
        second_capture_fees_vnd=second,
        other_deductions_vnd=other,
        period_costs_vnd=0,
        settled_orders=int(settled),
        gross_receivable_vnd=gross,
        fee_taken_vnd=taken.payment_fee_vnd + taken.commission_vnd if settled else 0,
        fee_by_contract_vnd=(
            by_contract.payment_fee_vnd + by_contract.commission_vnd if settled else 0
        ),
        deductions_taken_on_settled_vnd=taken.total_vnd if settled else 0,
        settled_on_assumed_card_rail=int(settled and assumed_rail),
        paid_days=paid_days,
        paid_on_time=on_time,
        unpaid_past_grace=int(
            assessed and not ev.is_cash and not paid and _unpaid_past_grace(ev, capture is not None)
        ),
        unresolved=tuple((t, int(a.is_exception and kind is t)) for t in _UNRESOLVED_TYPES),
        owed=owed,
        held=held,
        ageing_owed_vnd=tuple(ageing_owed),
        ageing_held_vnd=tuple(ageing_held),
        oldest_owed_days=oldest_owed,
        oldest_held_days=oldest_held,
        earned=_parts(part, entitlement) if assessed else _NO_PARTS,
        received_vnd=received if assessed else 0,
        matched=_pile(kind is DifferenceType.NONE, part, received),
        on_the_way=_pile(in_transit, part, entitlement - received - exposure),
        needs_action=_pile(
            kind in (DifferenceType.LOSS, DifferenceType.EXCESS, DifferenceType.BOOKKEEPING),
            part,
            abs(exposure),
        ),
        not_assessed=Pile(int(not assessed), _NO_PARTS),
    )


def _pile(member: bool, part: ExposurePart, amount: int) -> Pile:
    return Pile(1, _parts(part, amount)) if member else Pile(0, _NO_PARTS)


# --- a merchant, a group ------------------------------------------------------------------------


def _credits(run: MerchantRun) -> Credits:
    sales = refunds = chargebacks = interest = topups = other = 0
    for line in run.bank_lines:
        named = line.settlement_id is not None
        if line.kind is BankLineKind.PAYOUT and named:
            if line.amount_vnd > 0:
                sales += line.amount_vnd
            else:
                refunds -= line.amount_vnd
        elif line.kind is BankLineKind.CUSTOMER_TRANSFER and line.order_id is not None:
            sales += line.amount_vnd
        elif line.kind is BankLineKind.ACQUIRER_DEBIT and line.order_id is not None:
            chargebacks -= line.amount_vnd
        elif line.kind is BankLineKind.BANK_INTEREST:
            interest += line.amount_vnd
        elif line.kind is BankLineKind.OWNER_TOPUP:
            topups += line.amount_vnd
    for finding in run.merchant_findings:
        if (
            finding.kind is MerchantFindingKind.UNEXPLAINED
            and finding.source_table == "bank_statement"
            and finding.amount_vnd > 0
        ):
            other += finding.amount_vnd
    return Credits(sales, refunds, chargebacks, interest, topups, other)


def cash_day_repeat(run: MerchantRun, p: RuleParams) -> int:
    """Cash the merchant's earned and received totals both hold twice. The order that reports a
    short cash day carries the whole day's cash, while the other cash orders of the day keep their
    own: what the carrier shows above its own entitlement is therefore counted again."""
    repeat = 0
    for order_id, assessment in run.assessments.items():
        if MoneyLabel.REPORTING_CONVENTION in assessment.labels:
            own = order_entitlement(run.evidence[order_id], p)
            assert own is not None and assessment.entitlement_vnd is not None
            repeat += assessment.entitlement_vnd - own[0]
    return repeat


def merchant_measures(scope: MerchantScope, run: MerchantRun, p: RuleParams) -> MerchantMeasures:
    """One merchant's totals, per channel, per provider and as a whole, and its credits."""
    assert scope.merchant.merchant_id == run.merchant_id
    by_channel: dict[str, list[MeasureTotals]] = {}
    by_provider: dict[str, list[MeasureTotals]] = {}
    every: list[MeasureTotals] = []
    for order_id in run.assessments:
        one = order_totals(scope, run, order_id, p)
        ev = run.evidence[order_id]
        by_channel.setdefault(ev.order.channel_code, []).append(one)
        by_provider.setdefault(order_provider(scope, ev), []).append(one)
        every.append(one)

    lines = {line.line_id: line for line in scope.settlement_lines}
    period_costs: Counter[str] = Counter()
    for finding in run.merchant_findings:
        if finding.kind is MerchantFindingKind.PERIOD_COST_ADJUSTMENT:
            line = lines[SettlementLineId(finding.source_id)]
            period_costs[line.provider_code] -= finding.amount_vnd
    for provider in period_costs:
        by_provider.setdefault(provider, [])

    def with_costs(provider: str, items: list[MeasureTotals]) -> MeasureTotals:
        return replace(combine(items, p), period_costs_vnd=period_costs[provider])

    total = replace(combine(every, p), period_costs_vnd=sum(period_costs.values()))
    return MerchantMeasures(
        merchant_id=run.merchant_id,
        total=total,
        by_channel=MappingProxyType(
            {key: combine(by_channel[key], p) for key in sorted(by_channel)}
        ),
        by_provider=MappingProxyType(
            {key: with_costs(key, by_provider[key]) for key in sorted(by_provider)}
        ),
        credits=_credits(run),
        cash_repeat_vnd=cash_day_repeat(run, p),
    )


def group_measures(key: str, totals: MeasureTotals, p: RuleParams) -> GroupMeasures:
    """The rates, median and ageing buckets of a group, derived from its totals."""
    due = totals.due_orders
    late = totals.paid_orders + totals.unpaid_past_grace
    uppers = p.ageing_bucket_upper_days.value
    buckets = tuple(
        AgeingBucket(
            from_days=0 if i == 0 else uppers[i - 1] + 1,
            to_days=uppers[i] if i < len(uppers) else None,
            owed_vnd=totals.ageing_owed_vnd[i],
            held_vnd=totals.ageing_held_vnd[i],
        )
        for i in range(len(uppers) + 1)
    )
    return GroupMeasures(
        key=key,
        totals=totals,
        money_matched=Rate(totals.money_matched_orders, due, due),
        fully_matched=Rate(totals.fully_matched_orders, due, due),
        effective_fee=Rate(
            totals.fee_taken_vnd, totals.gross_receivable_vnd, totals.settled_orders
        ),
        contract_fee=Rate(
            totals.fee_by_contract_vnd, totals.gross_receivable_vnd, totals.settled_orders
        ),
        contract_fee_assumed_card_rail=totals.settled_on_assumed_card_rail > 0,
        total_deduction_rate=Rate(
            totals.deductions_taken_on_settled_vnd,
            totals.gross_receivable_vnd,
            totals.settled_orders,
        ),
        median_half_days=median_half_days(totals.paid_days),
        max_days=max((days for days, _ in totals.paid_days), default=None),
        on_time=Rate(totals.paid_on_time, late, late),
        ageing=buckets,
        low_volume=totals.settled_orders < p.measure_min_sample_orders.value,
    )
