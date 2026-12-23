"""Contractual net and expected payout date for each order, under Appendix A."""

from dataclasses import dataclass
from datetime import date, datetime
from enum import StrEnum

from mra.core.calendar import Calendar, expected_payout_date, is_overdue, local_time
from mra.core.match import MatchSet
from mra.core.money import pct
from mra.core.params import RuleParams
from mra.core.records import ContractId, ContractRow, Order, OrderId, Payment, PaymentId
from mra.core.scope import MerchantScope

INTERNATIONAL_RAIL = "CARD_INT"  # rail_code in the contract file
ESCROW_METHOD = "ESCROW"
COD_METHOD = "COD"
CAPTURE_STATUS = "success"
CARRIER_COLLECTED_STATUS = "collected_by_carrier"
PAYMENT_FEE_LINE = "payment_fee"
PENDING_STATUS = "pending"


class BlankReason(StrEnum):
    NO_PAYMENT = "NO_PAYMENT"
    AWAITING_DELIVERY = "AWAITING_DELIVERY"
    NO_CAPTURE = "NO_CAPTURE"
    CAPTURE_TIE = "CAPTURE_TIE"
    NO_CONTRACT = "NO_CONTRACT"
    CONTRACT_OVERLAP = "CONTRACT_OVERLAP"
    SHARED_REFERENCE = "SHARED_REFERENCE"
    # Never given by the forecast: what a screen says in place of NO_CAPTURE (see core/evidence.py).
    TRANSFER_UNCONFIRMED = "TRANSFER_UNCONFIRMED"
    PARTIAL_PAYMENT = "PARTIAL_PAYMENT"


class Label(StrEnum):
    ASSUMED_CARD_RAIL = "ASSUMED_CARD_RAIL"


@dataclass(frozen=True, slots=True)
class FeeBreakdown:
    processing_fee_vnd: int
    commission_vnd: int
    payout_deduction_vnd: int


@dataclass(frozen=True, slots=True)
class Forecast:
    order_id: OrderId
    capture_payment_id: PaymentId | None
    contract_id: ContractId | None
    fees: FeeBreakdown | None
    contractual_net_vnd: int | None
    expected_payout_date: date | None
    grace_ends: date | None
    inside_window: bool | None  # True when the cut-off date is not past the grace
    reason: BlankReason | None
    labels: tuple[Label, ...]
    # How the expected date was reached; all None on a blank forecast.
    clock_started_at: datetime | None = None
    base_day: date | None = None
    base_day_moved_by_cutoff: bool | None = None
    base_day_moved_by_non_business_day: bool | None = None
    cutoff_hour: int | None = None
    sla_business_days: int | None = None


def price_under_contract(
    order: Order, row: ContractRow, collected_vnd: int | None = None
) -> FeeBreakdown:
    """Fees on the customer payable (or `collected_vnd`); the rest on the seller basis."""
    payable = order.customer_payable_vnd if collected_vnd is None else collected_vnd
    processing = (
        pct(payable, row.percent_bps) + pct(payable, row.payment_fee_bps) + row.fixed_fee_vnd
    )
    return FeeBreakdown(
        processing_fee_vnd=processing,
        commission_vnd=pct(order.seller_basis_vnd, row.commission_bps),
        payout_deduction_vnd=pct(order.seller_basis_vnd, row.withholding_bps),
    )


def net_under_contract(order: Order, row: ContractRow) -> int:
    """Contractual net of `order` under `row`: seller basis + platform discount + customer
    shipping - processing fee - commission - payout deduction - merchant shipping (Appendix A).
    The one place the net is written (design 3.1)."""
    fees = price_under_contract(order, row)
    return (
        order.seller_basis_vnd
        + order.discount_platform_vnd
        + order.shipping_customer_vnd
        - fees.processing_fee_vnd
        - fees.commission_vnd
        - fees.payout_deduction_vnd
        - order.shipping_merchant_vnd
    )


def _fee(row: ContractRow, payable: int) -> int:
    return pct(payable, row.percent_bps) + pct(payable, row.payment_fee_bps) + row.fixed_fee_vnd


def _is_capture(payment: Payment) -> bool:
    return payment.status == CAPTURE_STATUS or (
        payment.status == CARRIER_COLLECTED_STATUS and payment.method_code == COD_METHOD
    )


def _capture_time(payment: Payment) -> datetime:
    return payment.completed_at or payment.initiated_at


def _clock_start(order: Order, payment: Payment) -> datetime:
    return order.order_time if payment.method_code == COD_METHOD else _capture_time(payment)


@dataclass(frozen=True, slots=True)
class _Priced:
    row: ContractRow
    fees: FeeBreakdown
    net: int
    expected: date
    assumed: bool
    start: datetime


def _in_force(scope: MerchantScope, capture: Payment, day: date) -> list[ContractRow]:
    return [
        c
        for c in scope.contracts
        if c.merchant_id == scope.merchant.merchant_id
        and c.provider_code == capture.provider_code
        and c.method_code == capture.method_code
        and c.effective_from <= day
        and (c.effective_to is None or day <= c.effective_to)
    ]


def _card_rail_row(
    rows: list[ContractRow], order: Order, capture: Payment, links: MatchSet
) -> tuple[ContractRow, bool]:
    """The row whose fee equals a fee charged, else the domestic row (and True: assumed)."""
    charged = {
        -line.amount_vnd
        for line in links.lines_by_txn.get(capture.provider_txn_id or "", ())
        if line.line_type == PAYMENT_FEE_LINE
    }
    if capture.method_code != ESCROW_METHOD:
        charged.add(capture.fee_vnd)
    matching = [r for r in rows if _fee(r, order.customer_payable_vnd) in charged]
    if len(matching) == 1:
        return matching[0], False
    return next(r for r in rows if r.rail_code != INTERNATIONAL_RAIL), True


def _price_capture(
    scope: MerchantScope, order: Order, capture: Payment, links: MatchSet, cal: Calendar
) -> _Priced | BlankReason:
    start = _clock_start(order, capture)
    rows = _in_force(scope, capture, local_time(start).date())
    if not rows:
        return BlankReason.NO_CONTRACT
    assumed = False
    if len(rows) == 1:
        row = rows[0]
    elif len(rows) == 2 and sum(r.rail_code == INTERNATIONAL_RAIL for r in rows) == 1:
        row, assumed = _card_rail_row(rows, order, capture, links)
    else:
        return BlankReason.CONTRACT_OVERLAP
    fees = price_under_contract(order, row)
    net = net_under_contract(order, row)
    expected = expected_payout_date(start, row.cutoff_hour, row.sla_business_days, cal)
    return _Priced(row, fees, net, expected, assumed, start)


def _base_day(start: datetime, cutoff_hour: int, cal: Calendar) -> tuple[date, bool, bool]:
    """The day the SLA counts from, and whether the cut-off hour or a non-business day moved it."""
    local = local_time(start)
    by_cutoff = local.hour >= cutoff_hour
    by_non_business_day = not cal.is_business_day(local.date())
    day = local.date()
    return (
        cal.next_business_day(day) if by_cutoff or by_non_business_day else day,
        by_cutoff,
        by_non_business_day,
    )


def _blank(order_id: OrderId, reason: BlankReason) -> Forecast:
    return Forecast(
        order_id=order_id,
        capture_payment_id=None,
        contract_id=None,
        fees=None,
        contractual_net_vnd=None,
        expected_payout_date=None,
        grace_ends=None,
        inside_window=None,
        reason=reason,
        labels=(),
    )


def forecast_order(
    scope: MerchantScope, order_id: OrderId, links: MatchSet, p: RuleParams
) -> Forecast:
    order = scope.orders[order_id]
    if order_id in links.shared_reference_orders:
        return _blank(order_id, BlankReason.SHARED_REFERENCE)
    payments = links.payments_by_order.get(order_id, ())
    if not payments:
        return _blank(order_id, BlankReason.NO_PAYMENT)
    captures = [pay for pay in payments if _is_capture(pay)]
    if not captures:
        awaiting = any(
            pay.method_code == COD_METHOD and pay.status == PENDING_STATUS for pay in payments
        )
        return _blank(
            order_id, BlankReason.AWAITING_DELIVERY if awaiting else BlankReason.NO_CAPTURE
        )
    earliest = min(_capture_time(pay) for pay in captures)
    cal = Calendar(p.holidays.value)
    candidates = [pay for pay in captures if _capture_time(pay) == earliest]
    priced = [(pay, _price_capture(scope, order, pay, links, cal)) for pay in candidates]
    capture, first = priced[0]
    if any(other != first for _, other in priced[1:]):
        return _blank(order_id, BlankReason.CAPTURE_TIE)
    if isinstance(first, BlankReason):
        return _blank(order_id, first)
    grace_ends = cal.add_business_days(first.expected, p.grace_business_days.value)
    base_day, by_cutoff, by_non_business_day = _base_day(first.start, first.row.cutoff_hour, cal)
    return Forecast(
        order_id=order_id,
        capture_payment_id=capture.payment_id if len(priced) == 1 else None,
        contract_id=first.row.contract_id,
        fees=first.fees,
        contractual_net_vnd=first.net,
        expected_payout_date=first.expected,
        grace_ends=grace_ends,
        inside_window=not is_overdue(
            first.expected, p.grace_business_days.value, p.cutoff_date.value, cal
        ),
        reason=None,
        labels=(Label.ASSUMED_CARD_RAIL,) if first.assumed else (),
        clock_started_at=first.start,
        base_day=base_day,
        base_day_moved_by_cutoff=by_cutoff,
        base_day_moved_by_non_business_day=by_non_business_day,
        cutoff_hour=first.row.cutoff_hour,
        sla_business_days=first.row.sla_business_days,
    )


def forecast_scope(scope: MerchantScope, links: MatchSet, p: RuleParams) -> tuple[Forecast, ...]:
    return tuple(forecast_order(scope, order_id, links, p) for order_id in scope.orders)
