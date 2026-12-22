"""The fact sheet of one order: every record joined to it and every comparison the rules need.

Design 2.3 (`OrderEvidence`), 3.3 and 3.5. Facts and comparisons only: nothing here is a cause
code, an exposure, or a verdict. Rules in `classify` and `sizing` read this and nothing else.
"""

from collections.abc import Collection, Mapping
from dataclasses import dataclass, replace
from datetime import date, datetime, timedelta
from enum import StrEnum
from types import MappingProxyType

from mra.core.bank_lines import BankLineClass, BankLineKind, payout_credit_differences
from mra.core.calendar import local_time
from mra.core.forecast import (
    CAPTURE_STATUS,
    CARRIER_COLLECTED_STATUS,
    COD_METHOD,
    PAYMENT_FEE_LINE,
    PENDING_STATUS,
    BlankReason,
    FeeBreakdown,
    Forecast,
    forecast_order,
    price_under_contract,
)
from mra.core.match import LinkConflict, MatchSet
from mra.core.params import LARGEST_PAYABLE_THEN_LARGEST_ORDER_ID, RuleParams
from mra.core.records import (
    BankLineId,
    CashDay,
    ContractId,
    MerchantId,
    Order,
    OrderId,
    Payment,
    PaymentId,
    ReceivableRow,
    Refund,
    SettlementId,
    SettlementLine,
    Shipment,
)
from mra.core.scope import MerchantScope
from mra.core.tie import Tie

CASH_METHOD = "CASH"
TRANSFER_METHOD = "TRANSFER"
HELD_STATUS = "held"
PARTIAL_STATUS = "partial"
CANCELLED_STATUS = "cancelled"
RETURNED_STATUS = "returned"
DELIVERED_STATUS = "delivered"
OMS_PAID_STATUS = "paid"
REFUND_COMPLETED_STATUS = "completed"
REMITTANCE_PENDING_STATUS = "pending"


class PaymentState(StrEnum):
    """Which payment speaks for the order, by status (a captured payment first)."""

    NO_PAYMENT = "NO_PAYMENT"
    CAPTURED = "CAPTURED"
    HELD = "HELD"
    PARTIAL = "PARTIAL"
    AWAITING_DELIVERY = "AWAITING_DELIVERY"  # cash on delivery, payment pending, nothing collected
    PENDING = "PENDING"
    FAILED_ONLY = "FAILED_ONLY"


class ProjectionKind(StrEnum):
    HELD = "HELD"
    PARTIAL = "PARTIAL"
    AWAITING_DELIVERY = "AWAITING_DELIVERY"
    TRANSFER = "TRANSFER"  # a pending bank transfer, priced as if received


@dataclass(frozen=True, slots=True)
class ProjectedFigure:
    """A net and a date for an order with no capture, computed with the forecast's own functions
    as if the payment had been captured. For a partial payment the fee is on the part collected
    and the net is on the full payable (design 3.6). For an order awaiting delivery nothing has
    started the clock, so the window is taken as open. For a pending bank transfer the window is
    the transfer-matching window after initiation. `fees` are the fees inside `net_vnd`: for a
    partial payment the processing fee is the one on the part collected."""

    kind: ProjectionKind
    net_vnd: int
    expected_payout_date: date
    grace_ends: date
    inside_window: bool
    assumed_card_rail: bool
    fees: FeeBreakdown | None = None


@dataclass(frozen=True, slots=True)
class FeeComparison:
    """The fee of one contract row (same merchant, provider and method as the capture) on the
    order's payable, against the fee charged on the payout and the fee the books carry."""

    contract_id: ContractId
    fee_vnd: int
    effective_from: date
    effective_to: date | None
    in_force: bool  # in force on the date the clock started
    superseded: bool  # its period ended before that date
    equals_charged_fee: bool  # within the amount tolerance
    equals_booked_fee: bool


@dataclass(frozen=True, slots=True)
class LinkConflictFact:
    """A payment of this order whose gateway reference and OMS link name different orders."""

    conflict: LinkConflict
    other_order_id: OrderId  # the order on the other side of the conflict
    this_order_is_oms_linked: bool
    oms_order_payable_vnd: int | None
    gateway_order_payable_vnd: int | None
    both_delivered: bool
    same_payable: bool


@dataclass(frozen=True, slots=True)
class BankLineFact:
    """A classified bank line seen from the order it is tied or matched to. `amount_vnd` keeps the
    statement's sign. `unique_structural_tie` is true when exactly one candidate fitted by
    structure alone; false when the text had to select among several. `text_names_same_order`:
    `None` when the description names no order, else whether it names this one."""

    statement_line_id: BankLineId
    amount_vnd: int
    booking_date: date
    unique_structural_tie: bool
    text_names_same_order: bool | None


@dataclass(frozen=True, slots=True)
class CashDayFact:
    """The merchant's drawer count for the business day of a cash order (design 3.6).
    `day_cash_payments_vnd` is what the day's cash payments add up to; `carries_day_shortage` is
    true on the one order the reporting convention names, preferring the day's standing orders
    that have no difference of their own (see `choose_cash_carrier`)."""

    business_date: date
    expected_cash_vnd: int
    counted_cash_vnd: int
    variance_vnd: int
    day_cash_payments_vnd: int
    carries_day_shortage: bool


@dataclass(frozen=True, slots=True)
class OrderEvidence:
    """Everything known about one order; the only input of `find_causes` and `assess_order`."""

    merchant_id: MerchantId
    order_id: OrderId
    order: Order
    forecast: Forecast
    # Records joined to the order.
    payments: tuple[Payment, ...]  # by gateway reference, earliest first
    captures: tuple[Payment, ...]  # the payments that count as captures, by status
    unrefunded_captures: tuple[Payment, ...]  # captures without a completed refund
    payout_lines: tuple[SettlementLine, ...]  # lines of all its payments
    refunds: tuple[Refund, ...]
    shipment: Shipment | None
    receivable: ReceivableRow | None
    link_conflicts: tuple[LinkConflictFact, ...]
    # Comparisons and states.
    payment_state: PaymentState
    projection: ProjectedFigure | None  # only where the forecast has no figure
    cutoff_inside_window: bool | None  # None when no date can be given
    money_received_vnd: int  # payout lines, plus a tied bank debit, plus a matched transfer
    bank_debit_vnd: int  # tied acquirer debits, negative as on the statement
    confirmed_refund_vnd: int  # refunds the provider completed
    charged_fee_vnd: int | None  # payment fee on the payout lines of the capture used
    booked_fee_vnd: int | None
    book_open_receivable_vnd: int | None
    fee_comparisons: tuple[FeeComparison, ...]
    cod_delivered: bool | None  # None when there is no shipment
    cod_remittance_pending: bool | None
    is_cash: bool  # cash is assessed at day grain, not here
    is_cancelled: bool
    is_returned: bool
    oms_says_paid: bool
    # Bank lines of this order (design 3.4).
    tied_bank_debits: tuple[BankLineFact, ...]
    matched_transfer: BankLineFact | None
    matched_transfer_vnd: int
    # The books for this order, from the sub-ledger; `None` when it has no row.
    booked_commission_vnd: int | None
    booked_withholding_vnd: int | None
    booked_liability_3387_vnd: int | None
    booked_invoice_ar_vnd: int | None
    booked_revenue_vnd: int | None
    booked_vat_vnd: int | None
    # Payout lines by line type (sum of amounts, as on the payout).
    payout_line_totals: Mapping[str, int]
    delivered_after_promise: bool | None  # `None` when undelivered or no promise
    cash_day: CashDayFact | None  # cash orders only
    captured_cash_vnd: int  # cash payments that were captured
    transfer_candidate_lines: tuple[BankLineId, ...]  # credits that list this order, none matched
    charged_fee_by_capture: tuple[int, ...]  # payment-fee lines of each capture that has any
    unbanked_payouts: tuple[SettlementId, ...]  # payouts of its lines not credited at their net


def _time_key(payment: Payment) -> tuple[datetime, str]:
    return (payment.completed_at or payment.initiated_at, payment.payment_id)


def _is_capture(payment: Payment) -> bool:
    return payment.status == CAPTURE_STATUS or (
        payment.status == CARRIER_COLLECTED_STATUS and payment.method_code == COD_METHOD
    )


def _earliest(candidates: list[Payment]) -> Payment | None:
    """The earliest payment by time; none when the earliest time is shared by two payments."""
    if not candidates:
        return None
    first = min(_time_key(pay)[0] for pay in candidates)
    tied = [pay for pay in candidates if _time_key(pay)[0] == first]
    return tied[0] if len(tied) == 1 else None


def _projection_source(
    payments: tuple[Payment, ...], forecast: Forecast
) -> tuple[ProjectionKind, Payment] | None:
    """The payment that speaks for an order without a capture, and what kind of projection. Two
    candidates tied on time give no projection: the choice would rest on an identifier."""
    if forecast.reason is BlankReason.AWAITING_DELIVERY:
        waiting = _earliest(
            [
                pay
                for pay in payments
                if pay.status == PENDING_STATUS and pay.method_code == COD_METHOD
            ]
        )
        return None if waiting is None else (ProjectionKind.AWAITING_DELIVERY, waiting)
    for status, kind in (
        (HELD_STATUS, ProjectionKind.HELD),
        (PARTIAL_STATUS, ProjectionKind.PARTIAL),
    ):
        candidates = [pay for pay in payments if pay.status == status]
        if candidates:
            found = _earliest(candidates)
            return None if found is None else (kind, found)
    transfers = [
        pay
        for pay in payments
        if pay.status == PENDING_STATUS and pay.method_code == TRANSFER_METHOD
    ]
    if transfers:
        found = _earliest(transfers)
        return None if found is None else (ProjectionKind.TRANSFER, found)
    return None


def _project(
    scope: MerchantScope,
    order: Order,
    forecast: Forecast,
    payments: tuple[Payment, ...],
    links: MatchSet,
    p: RuleParams,
) -> ProjectedFigure | None:
    """Price the payment that speaks for an order without a capture, with the forecast's own
    functions, as if that payment had been captured."""
    source = _projection_source(payments, forecast)
    if source is None:
        return None
    kind, payment = source
    promoted_status = (
        CARRIER_COLLECTED_STATUS if payment.method_code == COD_METHOD else CAPTURE_STATUS
    )
    patched = replace(
        links,
        payments_by_order=MappingProxyType(
            {order.order_id: (replace(payment, status=promoted_status),)}
        ),
    )
    figure = forecast_order(scope, order.order_id, patched, p)
    if (
        figure.contractual_net_vnd is None
        or figure.expected_payout_date is None
        or figure.grace_ends is None
        or figure.inside_window is None
    ):
        return None
    net = figure.contractual_net_vnd
    fees = figure.fees
    if kind is ProjectionKind.PARTIAL and figure.fees is not None:
        row = next(c for c in scope.contracts if c.contract_id == figure.contract_id)
        on_part = price_under_contract(order, row, payment.amount_vnd).processing_fee_vnd
        net = net + figure.fees.processing_fee_vnd - on_part
        fees = replace(figure.fees, processing_fee_vnd=on_part)
    if kind is ProjectionKind.TRANSFER:
        due = local_time(payment.initiated_at).date() + timedelta(
            days=p.transfer_match_window_days.value
        )
        return ProjectedFigure(
            kind=kind,
            net_vnd=net,
            expected_payout_date=due,
            grace_ends=due,
            inside_window=due >= p.cutoff_date.value,
            assumed_card_rail=bool(figure.labels),
            fees=fees,
        )
    return ProjectedFigure(
        kind=kind,
        net_vnd=net,
        expected_payout_date=figure.expected_payout_date,
        grace_ends=figure.grace_ends,
        inside_window=True if kind is ProjectionKind.AWAITING_DELIVERY else figure.inside_window,
        assumed_card_rail=bool(figure.labels),
        fees=fees,
    )


def _refunded_payments(
    payments: tuple[Payment, ...], completed: list[Refund]
) -> frozenset[PaymentId]:
    """Payments whose completed refunds add up to at least the amount paid."""
    refunded: dict[PaymentId, int] = {}
    for refund in completed:
        refunded[refund.payment_id] = refunded.get(refund.payment_id, 0) + refund.amount_vnd
    return frozenset(
        pay.payment_id for pay in payments if refunded.get(pay.payment_id, 0) >= pay.amount_vnd
    )


def _payment_state(
    payments: tuple[Payment, ...], captures: tuple[Payment, ...], forecast: Forecast
) -> PaymentState:
    if captures:
        return PaymentState.CAPTURED
    if any(pay.status == HELD_STATUS for pay in payments):
        return PaymentState.HELD
    if any(pay.status == PARTIAL_STATUS for pay in payments):
        return PaymentState.PARTIAL
    if forecast.reason is BlankReason.AWAITING_DELIVERY:
        return PaymentState.AWAITING_DELIVERY
    if any(pay.status == PENDING_STATUS for pay in payments):
        return PaymentState.PENDING
    return PaymentState.FAILED_ONLY if payments else PaymentState.NO_PAYMENT


def _fee_comparisons(
    scope: MerchantScope,
    order: Order,
    forecast: Forecast,
    capture: Payment | None,
    charged: int | None,
    booked: int | None,
    tolerance: int,
) -> tuple[FeeComparison, ...]:
    if capture is None or forecast.clock_started_at is None:
        return ()
    day = local_time(forecast.clock_started_at).date()
    rows = (
        row
        for row in scope.contracts
        if row.merchant_id == scope.merchant.merchant_id
        and row.provider_code == capture.provider_code
        and row.method_code == capture.method_code
    )
    result: list[FeeComparison] = []
    for row in sorted(rows, key=lambda r: (r.effective_from, r.contract_id)):
        fee = price_under_contract(order, row).processing_fee_vnd
        result.append(
            FeeComparison(
                contract_id=row.contract_id,
                fee_vnd=fee,
                effective_from=row.effective_from,
                effective_to=row.effective_to,
                in_force=row.effective_from <= day
                and (row.effective_to is None or day <= row.effective_to),
                superseded=row.effective_to is not None and row.effective_to < day,
                equals_charged_fee=charged is not None and abs(fee - charged) <= tolerance,
                equals_booked_fee=booked is not None and abs(fee - booked) <= tolerance,
            )
        )
    return tuple(result)


def _conflict_facts(
    scope: MerchantScope, order_id: OrderId, links: MatchSet
) -> tuple[LinkConflictFact, ...]:
    facts: list[LinkConflictFact] = []
    for conflict in sorted(links.conflicts_by_order.get(order_id, ()), key=lambda c: c.payment_id):
        oms = scope.orders.get(conflict.oms_order_id)
        gateway = scope.orders.get(conflict.gateway_order_id)
        is_oms = conflict.oms_order_id == order_id
        facts.append(
            LinkConflictFact(
                conflict=conflict,
                other_order_id=conflict.gateway_order_id if is_oms else conflict.oms_order_id,
                this_order_is_oms_linked=is_oms,
                oms_order_payable_vnd=None if oms is None else oms.customer_payable_vnd,
                gateway_order_payable_vnd=None if gateway is None else gateway.customer_payable_vnd,
                both_delivered=oms is not None
                and gateway is not None
                and oms.fulfillment_status == DELIVERED_STATUS
                and gateway.fulfillment_status == DELIVERED_STATUS,
                same_payable=oms is not None
                and gateway is not None
                and oms.customer_payable_vnd == gateway.customer_payable_vnd,
            )
        )
    return tuple(facts)


@dataclass(frozen=True, slots=True)
class CashDayOrders:
    """One cash day as the drawer and the payments see it (design 3.6)."""

    business_date: date
    drawer: CashDay | None  # the drawer row of that date
    order_ids: tuple[OrderId, ...]  # orders of the day's captured cash payments, sorted, distinct
    total_vnd: int  # sum of those payments' amounts


def cash_day_orders(scope: MerchantScope, links: MatchSet, day: date) -> CashDayOrders:
    """The day's captured cash payments that have a gateway link, completed on `day` in package
    time: their orders and their total. The one selection of a cash day's payments (design 3.6)."""
    drawer = next((c for c in scope.cash_days if c.business_date == day), None)
    on_day = [
        pay
        for pay in scope.payments
        if pay.method_code == CASH_METHOD
        and pay.status == CAPTURE_STATUS
        and local_time(pay.completed_at or pay.initiated_at).date() == day
        and pay.payment_id in links.order_of_payment
    ]
    return CashDayOrders(
        business_date=day,
        drawer=drawer,
        order_ids=tuple(sorted({links.order_of_payment[pay.payment_id] for pay in on_day})),
        total_vnd=sum(pay.amount_vnd for pay in on_day),
    )


def _cash_day(
    scope: MerchantScope,
    order_id: OrderId,
    links: MatchSet,
    p: RuleParams,
    own_difference_orders: frozenset[OrderId] = frozenset(),
) -> CashDayFact | None:
    """The drawer count of the business day of this cash order, with what the day's cash payments
    add up to. The day's shortage is carried by the cash order with the largest customer payable,
    ties to the largest order id (the reporting convention), among the day's cash orders whose sale
    stands (not cancelled, not returned) and that have no difference of their own (not in
    `own_difference_orders`); when every standing order has one, among all the standing orders.
    The order of a cash day is read from the gateway link of its cash payments; the day is that of
    the earliest of them."""
    if p.cash_reporting_convention.value != LARGEST_PAYABLE_THEN_LARGEST_ORDER_ID:
        raise ValueError("unsupported cash reporting convention")
    mine = sorted(
        (
            pay
            for pay in links.payments_by_order.get(order_id, ())
            if pay.method_code == CASH_METHOD and pay.status == CAPTURE_STATUS
        ),
        key=_time_key,
    )
    if not mine:
        return None
    day = local_time(mine[0].completed_at or mine[0].initiated_at).date()
    on_day = cash_day_orders(scope, links, day)
    row = on_day.drawer
    if row is None:
        return None
    standing = {
        o
        for o in on_day.order_ids
        if scope.orders[o].fulfillment_status not in (CANCELLED_STATUS, RETURNED_STATUS)
    }
    carrier = max(
        (standing - own_difference_orders) or standing,
        key=lambda o: (scope.orders[o].customer_payable_vnd, o),
        default=None,
    )
    return CashDayFact(
        business_date=day,
        expected_cash_vnd=row.expected_cash_vnd,
        counted_cash_vnd=row.counted_cash_vnd,
        variance_vnd=row.variance_vnd,
        day_cash_payments_vnd=on_day.total_vnd,
        carries_day_shortage=row.variance_vnd < 0 and carrier == order_id,
    )


def _bank_fact(line: BankLineClass) -> BankLineFact:
    return BankLineFact(
        statement_line_id=line.statement_line_id,
        amount_vnd=line.amount_vnd,
        booking_date=line.booking_date,
        unique_structural_tie=line.tie is Tie.STRUCTURAL,
        text_names_same_order=line.text_names_same_order,
    )


def build_evidence(
    scope: MerchantScope,
    order_id: OrderId,
    forecast: Forecast,
    links: MatchSet,
    bank: Collection[BankLineClass],
    p: RuleParams,
) -> OrderEvidence:
    """Join the records of one order and compute the comparisons (design 3.3, 3.6).

    `bank` is the collection of this merchant's classified bank lines; those tied or matched to
    this order give the debit and transfer facts and enter money received.
    """
    order = scope.orders[order_id]
    payments = tuple(sorted(links.payments_by_order.get(order_id, ()), key=_time_key))
    captures = tuple(pay for pay in payments if _is_capture(pay))
    refunds = tuple(
        sorted(
            (r for pay in payments for r in links.refunds_by_payment.get(pay.payment_id, ())),
            key=lambda r: r.refund_id,
        )
    )
    completed = [r for r in refunds if r.status == REFUND_COMPLETED_STATUS]
    refunded_ids = _refunded_payments(payments, completed)
    lines = tuple(
        sorted(
            (line for pay in payments for line in links.lines_by_payment.get(pay.payment_id, ())),
            key=lambda line: line.line_id,
        )
    )
    receivable = scope.receivables.get(order_id)
    shipment = scope.shipments.get(order_id)
    capture = next((pay for pay in captures if pay.payment_id == forecast.capture_payment_id), None)
    fee_lines = (
        [
            line
            for line in links.lines_by_payment.get(capture.payment_id, ())
            if line.line_type == PAYMENT_FEE_LINE
        ]
        if capture is not None
        else []
    )
    charged = -sum(line.amount_vnd for line in fee_lines) if fee_lines else None
    booked = None if receivable is None else receivable.fee_booked_vnd
    state = _payment_state(payments, captures, forecast)
    projection = (
        _project(scope, order, forecast, payments, links, p)
        if forecast.contractual_net_vnd is None
        and state
        in (
            PaymentState.HELD,
            PaymentState.PARTIAL,
            PaymentState.AWAITING_DELIVERY,
            PaymentState.PENDING,
        )
        else None
    )
    inside = forecast.inside_window
    if inside is None and projection is not None:
        inside = projection.inside_window
    is_cash = any(pay.method_code == CASH_METHOD for pay in payments)
    cash_captured = sum(
        pay.amount_vnd
        for pay in payments
        if pay.method_code == CASH_METHOD and pay.status == CAPTURE_STATUS
    )
    tied = sorted((b for b in bank if b.order_id == order_id), key=lambda b: b.statement_line_id)
    # A payout reached the bank when the bank lines that name it, and no other payout, add up to
    # its net; read from the scope, whatever bank classes were passed in.
    not_banked = payout_credit_differences(scope)
    debits = tuple(_bank_fact(b) for b in tied if b.kind is BankLineKind.ACQUIRER_DEBIT)
    transfers = [_bank_fact(b) for b in tied if b.kind is BankLineKind.CUSTOMER_TRANSFER]
    candidate_lines = tuple(
        sorted(
            b.statement_line_id
            for b in bank
            if b.kind is BankLineKind.CUSTOMER_TRANSFER and order_id in b.candidates
        )
    )
    fee_by_capture = tuple(
        -sum(
            line.amount_vnd
            for line in links.lines_by_payment.get(pay.payment_id, ())
            if line.line_type == PAYMENT_FEE_LINE
        )
        for pay in captures
        if any(
            line.line_type == PAYMENT_FEE_LINE
            for line in links.lines_by_payment.get(pay.payment_id, ())
        )
    )
    debit_vnd = sum(f.amount_vnd for f in debits)
    transfer_vnd = sum(f.amount_vnd for f in transfers)
    line_totals: dict[str, int] = {}
    for line in lines:
        line_totals[line.line_type] = line_totals.get(line.line_type, 0) + line.amount_vnd
    return OrderEvidence(
        merchant_id=scope.merchant.merchant_id,
        order_id=order_id,
        order=order,
        forecast=forecast,
        payments=payments,
        captures=captures,
        unrefunded_captures=tuple(pay for pay in captures if pay.payment_id not in refunded_ids),
        payout_lines=lines,
        refunds=refunds,
        shipment=shipment,
        receivable=receivable,
        link_conflicts=_conflict_facts(scope, order_id, links),
        payment_state=state,
        projection=projection,
        cutoff_inside_window=inside,
        money_received_vnd=sum(line.amount_vnd for line in lines) + debit_vnd + transfer_vnd,
        bank_debit_vnd=debit_vnd,
        confirmed_refund_vnd=sum(r.amount_vnd for r in completed),
        charged_fee_vnd=charged,
        booked_fee_vnd=booked,
        book_open_receivable_vnd=None if receivable is None else receivable.open_ar_vnd,
        fee_comparisons=_fee_comparisons(
            scope, order, forecast, capture, charged, booked, p.amount_tolerance_vnd.value
        ),
        cod_delivered=None if shipment is None else shipment.delivered_at is not None,
        cod_remittance_pending=None
        if shipment is None
        else shipment.remittance_status == REMITTANCE_PENDING_STATUS,
        is_cash=is_cash,
        is_cancelled=order.fulfillment_status == CANCELLED_STATUS,
        is_returned=order.fulfillment_status == RETURNED_STATUS,
        oms_says_paid=order.oms_payment_status == OMS_PAID_STATUS,
        tied_bank_debits=debits,
        matched_transfer=transfers[0] if len(transfers) == 1 else None,
        matched_transfer_vnd=transfer_vnd,
        booked_commission_vnd=None if receivable is None else receivable.commission_booked_vnd,
        booked_withholding_vnd=None if receivable is None else receivable.withholding_booked_vnd,
        booked_liability_3387_vnd=None if receivable is None else receivable.liability_3387_vnd,
        booked_invoice_ar_vnd=None if receivable is None else receivable.invoice_ar_vnd,
        booked_revenue_vnd=None if receivable is None else receivable.revenue_511_vnd,
        booked_vat_vnd=None if receivable is None else receivable.vat_amount_vnd,
        payout_line_totals=MappingProxyType(dict(sorted(line_totals.items()))),
        delivered_after_promise=None
        if order.delivered_at is None or order.promise_deliver_by is None
        else order.delivered_at > order.promise_deliver_by,
        cash_day=_cash_day(scope, order_id, links, p) if is_cash else None,
        captured_cash_vnd=cash_captured,
        transfer_candidate_lines=candidate_lines,
        charged_fee_by_capture=fee_by_capture,
        unbanked_payouts=tuple(sorted({line.settlement_id for line in lines} & not_banked.keys())),
    )


def choose_cash_carrier(
    scope: MerchantScope,
    ev: OrderEvidence,
    links: MatchSet,
    own_difference_orders: frozenset[OrderId],
    p: RuleParams,
) -> OrderEvidence:
    """The evidence with its cash day read again, now that the cash orders with a difference of
    their own are known: the day's shortage goes to an order without one where the day has such
    an order (design 3.6: the convention decides only which order shows the day)."""
    if ev.cash_day is None:
        return ev
    return replace(ev, cash_day=_cash_day(scope, ev.order_id, links, p, own_difference_orders))


def shown_blank_reason(ev: OrderEvidence) -> BlankReason | None:
    """The reason a screen gives for a blank payout date. With no capture, "no money recorded"
    would contradict the money received on a payment made in part, and on a bank transfer not yet
    confirmed for the order."""
    reason = ev.forecast.reason
    if reason is not BlankReason.NO_CAPTURE:
        return reason
    if any(pay.status == PARTIAL_STATUS for pay in ev.payments):
        return BlankReason.PARTIAL_PAYMENT
    if any(
        pay.method_code == TRANSFER_METHOD and pay.status == PENDING_STATUS for pay in ev.payments
    ):
        return BlankReason.TRANSFER_UNCONFIRMED
    return reason
