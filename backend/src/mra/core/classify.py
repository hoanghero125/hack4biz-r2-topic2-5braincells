"""Cause signatures: every rule is tested on every order and every one that holds is kept.

Design 3.5 and 3.6. A signature is a general rule over the structured fields of
`OrderEvidence`. The catalogue (`Reference.root_causes`) supplies `is_exception`, loss stage,
owner, names and default action; this module holds only the signatures.
"""

import hashlib
from collections.abc import Iterable
from dataclasses import dataclass

from mra.core.calendar import Calendar
from mra.core.entitlement import (
    customer_money_taken,
    customer_money_taken_vnd,
    money_still_due_vnd,
)
from mra.core.evidence import (
    CASH_METHOD,
    REFUND_COMPLETED_STATUS,
    LinkConflictFact,
    OrderEvidence,
    PaymentState,
    ProjectionKind,
)
from mra.core.forecast import COD_METHOD, PAYMENT_FEE_LINE
from mra.core.params import RuleParams
from mra.core.records import OrderId, Payment, RootCause
from mra.core.tie import Tie as Tie  # re-exported: the strength of a link lives in `tie`

IN_TRANSIT = "IN_TRANSIT"
COD_NOT_REMITTED = "COD_NOT_REMITTED"
DUPLICATE_CAPTURE = "DUPLICATE_CAPTURE"
STALE_FEE_SCHEDULE = "STALE_FEE_SCHEDULE"
ORDER_MAPPING_ERROR = "ORDER_MAPPING_ERROR"
FEE_NOT_ACCRUED = "FEE_NOT_ACCRUED"
FEE_OVERCHARGE = "FEE_OVERCHARGE"
SETTLEMENT_LATE = "SETTLEMENT_LATE"
REFUND_NOT_SYNCED = "REFUND_NOT_SYNCED"
TRANSFER_UNMATCHED = "TRANSFER_UNMATCHED"
PARTIAL_PAYMENT = "PARTIAL_PAYMENT"
PLATFORM_SUBSIDY_MISSING = "PLATFORM_SUBSIDY_MISSING"
COMMISSION_NOT_ACCRUED = "COMMISSION_NOT_ACCRUED"
PROVIDER_HOLD = "PROVIDER_HOLD"
SHIPPING_OMITTED = "SHIPPING_OMITTED"
CHARGEBACK = "CHARGEBACK"
CANCEL_NOT_REFUNDED = "CANCEL_NOT_REFUNDED"
FALSE_PAYMENT_SUCCESS = "FALSE_PAYMENT_SUCCESS"
CASH_DRAWER_SHORT = "CASH_DRAWER_SHORT"
WITHHOLDING_NOT_ACCRUED = "WITHHOLDING_NOT_ACCRUED"
PAYOUT_NETTING = "PAYOUT_NETTING"

CATALOGUE_CODES: tuple[str, ...] = (
    IN_TRANSIT,
    COD_NOT_REMITTED,
    DUPLICATE_CAPTURE,
    STALE_FEE_SCHEDULE,
    ORDER_MAPPING_ERROR,
    FEE_NOT_ACCRUED,
    FEE_OVERCHARGE,
    SETTLEMENT_LATE,
    REFUND_NOT_SYNCED,
    TRANSFER_UNMATCHED,
    PARTIAL_PAYMENT,
    PLATFORM_SUBSIDY_MISSING,
    COMMISSION_NOT_ACCRUED,
    PROVIDER_HOLD,
    SHIPPING_OMITTED,
    CHARGEBACK,
    CANCEL_NOT_REFUNDED,
    FALSE_PAYMENT_SUCCESS,
    CASH_DRAWER_SHORT,
    WITHHOLDING_NOT_ACCRUED,
    PAYOUT_NETTING,
)
"""Every code of the catalogue: the five above plus the sixteen exception codes."""

IMPLEMENTED_CODES: tuple[str, ...] = CATALOGUE_CODES
"""The catalogue codes whose signatures exist: every code of the catalogue."""

TRANSFER_METHOD = "TRANSFER"
PENDING_STATUS = "pending"
SALE_LINE = "sale"
PENALTY_LINE = "penalty"
REFUND_LINE = "refund"
COMMISSION_LINE = "commission"
WITHHOLDING_LINE = "withholding"
SUBSIDY_LINE = "platform_subsidy"


@dataclass(frozen=True, slots=True)
class EvidenceRef:
    """A pointer to one record that proves a finding: its table and its opaque identifier."""

    table: str
    record_id: str


@dataclass(frozen=True, slots=True)
class Finding:
    """One cause that holds (design 2.3). A finding on a pair of orders is one finding.

    `finding_id` is stable: derived from the code and the structured keys of the evidence, so
    the same data gives the same id. `orders` names every order the finding spans.
    `explanatory_amount_vnd` is what the cause explains (negative for money held in excess);
    `book_gap_vnd` is the difference between the books and the money, when the cause is one.
    """

    code: str
    finding_id: str
    orders: tuple[OrderId, ...]
    evidence: tuple[EvidenceRef, ...]
    explanatory_amount_vnd: int | None
    book_gap_vnd: int | None
    tie: Tie
    always_review: bool
    cause: RootCause | None = None
    """The catalogue row of `code`. `find_causes` leaves it empty; `run_merchant` attaches it
    from the scope's reference, and everything catalogue-driven is read from it."""


def make_finding_id(code: str, orders: tuple[OrderId, ...], keys: tuple[str, ...]) -> str:
    """A stable id from the code, the sorted orders and the sorted structured keys."""
    text = "|".join((code, ",".join(sorted(orders)), ",".join(sorted(keys))))
    return f"{code}-{hashlib.sha256(text.encode('utf-8')).hexdigest()[:16]}"


def _ref(table: str, record_id: str) -> EvidenceRef:
    return EvidenceRef(table, record_id)


def _refs(*refs: EvidenceRef) -> tuple[EvidenceRef, ...]:
    return tuple(sorted(set(refs), key=lambda r: (r.table, r.record_id)))


def _make(
    code: str,
    orders: tuple[OrderId, ...],
    keys: tuple[str, ...],
    evidence: tuple[EvidenceRef, ...],
    explanatory: int | None,
    book_gap: int | None = None,
    tie: Tie = Tie.STRUCTURAL,
    always_review: bool = False,
) -> Finding:
    ordered = tuple(sorted(orders))
    return Finding(
        code=code,
        finding_id=make_finding_id(code, ordered, keys),
        orders=ordered,
        evidence=evidence,
        explanatory_amount_vnd=explanatory,
        book_gap_vnd=book_gap,
        tie=tie,
        always_review=always_review,
    )


def _due_vnd(ev: OrderEvidence) -> int | None:
    """What the order is entitled to from the forecast or its projection, less what arrived."""
    net = ev.forecast.contractual_net_vnd
    if net is None and ev.projection is not None:
        net = ev.projection.net_vnd
    return None if net is None else net - ev.money_received_vnd


def _payment_refs(payments: tuple[Payment, ...]) -> tuple[EvidenceRef, ...]:
    return tuple(_ref("payment", pay.payment_id) for pay in payments)


def _total(ev: OrderEvidence, line_type: str) -> int:
    return ev.payout_line_totals.get(line_type, 0)


def _in_transit(ev: OrderEvidence, p: RuleParams) -> Finding | None:
    """Money not yet due: a capture, a held payment or an undelivered cash-on-delivery order, the
    cut-off date still inside the window (expected date plus grace), and money still due against
    the entitlement, nothing received or a short payout; it explains the part still on the way."""
    on_the_way = ev.payment_state in (
        PaymentState.CAPTURED,
        PaymentState.HELD,
        PaymentState.AWAITING_DELIVERY,
        PaymentState.PENDING,
    )
    if (
        ev.is_cash
        or not on_the_way
        or ev.cutoff_inside_window is not True
        or ev.matched_transfer is not None
    ):
        return None
    still_due = money_still_due_vnd(ev, p)
    if still_due is None or still_due <= 0:
        return None
    paying = ev.captures or ev.payments
    return _make(
        IN_TRANSIT,
        (ev.order_id,),
        tuple(pay.payment_id for pay in paying),
        _refs(_ref("order", ev.order_id), *_payment_refs(paying)),
        still_due,
    )


def _cod_not_remitted(ev: OrderEvidence) -> Finding | None:
    """Cash on delivery collected by the carrier, delivered, remittance still pending, no payout
    line, and the cut-off date past the window."""
    collected = tuple(pay for pay in ev.captures if pay.method_code == COD_METHOD)
    if (
        not collected
        or ev.shipment is None
        or ev.cutoff_inside_window is not False
        or ev.payout_lines
        or not ev.cod_delivered
        or not ev.cod_remittance_pending
    ):
        return None
    return _make(
        COD_NOT_REMITTED,
        (ev.order_id,),
        (*(pay.payment_id for pay in collected), ev.shipment.shipment_id),
        _refs(
            _ref("order", ev.order_id),
            _ref("shipment", ev.shipment.shipment_id),
            *_payment_refs(collected),
        ),
        _due_vnd(ev),
    )


def _duplicate_capture(ev: OrderEvidence) -> Finding | None:
    """Two or more captures of one order for one amount, with distinct transaction ids, none of
    them refunded in full."""
    captures = ev.unrefunded_captures
    txn_ids = {pay.provider_txn_id for pay in captures}
    if (
        len(captures) < 2
        or len({pay.amount_vnd for pay in captures}) != 1
        or None in txn_ids
        or len(txn_ids) != len(captures)
    ):
        return None
    ids = {pay.payment_id for pay in captures}
    lines = tuple(
        _ref("settlement_line", line.line_id)
        for line in ev.payout_lines
        if any(line.provider_txn_id == pay.provider_txn_id for pay in captures)
    )
    return _make(
        DUPLICATE_CAPTURE,
        (ev.order_id,),
        tuple(ids),
        _refs(_ref("order", ev.order_id), *_payment_refs(captures), *lines),
        _due_vnd(ev),
    )


def _stale_fee_schedule(ev: OrderEvidence, p: RuleParams) -> Finding | None:
    """The payout fee equals a contract row in force, the books carry a smaller non-zero fee that
    equals the fee of a row whose period had ended, and the open receivable equals the
    difference."""
    charged, booked = ev.charged_fee_vnd, ev.booked_fee_vnd
    if charged is None or booked is None or booked <= 0 or charged <= booked:
        return None
    gap = charged - booked
    open_ar = ev.book_open_receivable_vnd
    in_force_matches = any(c.in_force and c.equals_charged_fee for c in ev.fee_comparisons)
    superseded = tuple(c for c in ev.fee_comparisons if c.superseded and c.equals_booked_fee)
    if (
        open_ar is None
        or abs(open_ar - gap) > p.amount_tolerance_vnd.value
        or not in_force_matches
        or not superseded
    ):
        return None
    capture = ev.forecast.capture_payment_id
    fee_lines = tuple(
        _ref("settlement_line", line.line_id)
        for line in ev.payout_lines
        if line.line_type == PAYMENT_FEE_LINE
        and any(
            pay.payment_id == capture and pay.provider_txn_id == line.provider_txn_id
            for pay in ev.captures
        )
    )
    contracts = tuple(_ref("contract", c.contract_id) for c in superseded)
    return _make(
        STALE_FEE_SCHEDULE,
        (ev.order_id,),
        (str(capture), *(c.contract_id for c in superseded)),
        _refs(
            _ref("order", ev.order_id),
            _ref("payment", str(capture)),
            _ref("receivable", ev.order_id),
            *contracts,
            *fee_lines,
        ),
        0,
        book_gap=gap,
    )


def _order_mapping_error(fact: LinkConflictFact) -> Finding:
    """A payment whose OMS order differs from the order its gateway reference names: one finding
    for the pair, the same from either order, sized at one payable and always reviewed."""
    c = fact.conflict
    return _make(
        ORDER_MAPPING_ERROR,
        (c.gateway_order_id, c.oms_order_id),
        (c.payment_id,),
        _refs(
            _ref("payment", c.payment_id),
            _ref("order", c.gateway_order_id),
            _ref("order", c.oms_order_id),
        ),
        fact.oms_order_payable_vnd,
        tie=Tie.CONFLICTING,
        always_review=True,
    )


def _cancel_not_refunded(ev: OrderEvidence) -> Finding | None:
    """A cancelled order whose customer's money was taken (`entitlement.customer_money_taken`: a
    capture, captured cash, a payment held or paid in part, payout lines or a matched transfer),
    with no completed refund and no refund line. It explains what the merchant holds by payout
    lines or captured cash; while none of it has reached the merchant, the customer's money is
    still with the provider and it explains the amount taken."""
    held = sum(line.amount_vnd for line in ev.payout_lines) + ev.captured_cash_vnd
    refunded = any(r.status == REFUND_COMPLETED_STATUS for r in ev.refunds)
    if not ev.is_cancelled or not customer_money_taken(ev) or refunded or _total(ev, REFUND_LINE):
        return None
    with_provider = customer_money_taken_vnd(ev)
    return _make(
        CANCEL_NOT_REFUNDED,
        (ev.order_id,),
        tuple(pay.payment_id for pay in ev.captures),
        _refs(_ref("order", ev.order_id), *_payment_refs(ev.captures)),
        -(held if held > 0 else with_provider),
    )


def _false_payment_success(ev: OrderEvidence) -> Finding | None:
    """The OMS says paid in full, no payment of the order succeeded (none, or only failed ones),
    no payout line, and the order is not the OMS-linked side of a mis-linked payment."""
    if (
        not ev.oms_says_paid
        or ev.order.oms_paid_amount_vnd != ev.order.customer_payable_vnd
        or ev.payment_state not in (PaymentState.NO_PAYMENT, PaymentState.FAILED_ONLY)
        or ev.payout_lines
        or any(fact.this_order_is_oms_linked for fact in ev.link_conflicts)
    ):
        return None
    return _make(
        FALSE_PAYMENT_SUCCESS,
        (ev.order_id,),
        tuple(pay.payment_id for pay in ev.payments),
        _refs(_ref("order", ev.order_id), *_payment_refs(ev.payments)),
        ev.order.customer_payable_vnd,
    )


def _chargeback(ev: OrderEvidence) -> Finding | None:
    """An acquirer debit tied to this order by structure. A tie that needed the text, or a text
    that names another order, goes to a person."""
    if not ev.tied_bank_debits:
        return None
    structural = all(fact.unique_structural_tie for fact in ev.tied_bank_debits)
    text_differs = any(fact.text_names_same_order is False for fact in ev.tied_bank_debits)
    return _make(
        CHARGEBACK,
        (ev.order_id,),
        tuple(fact.statement_line_id for fact in ev.tied_bank_debits),
        _refs(
            _ref("order", ev.order_id),
            *(_ref("bank_statement", fact.statement_line_id) for fact in ev.tied_bank_debits),
        ),
        -ev.bank_debit_vnd,
        tie=Tie.STRUCTURAL if structural else Tie.STRUCTURAL_AND_TEXT,
        always_review=not structural or text_differs,
    )


def refunds_reached_customer(ev: OrderEvidence) -> bool:
    """The order has completed refunds and all of them reached the customer: deducted by a payout
    refund line, or paid back on a cash payment."""
    cash_ids = {pay.payment_id for pay in ev.payments if pay.method_code == CASH_METHOD}
    cash_refunded = sum(
        r.amount_vnd
        for r in ev.refunds
        if r.status == REFUND_COMPLETED_STATUS and r.payment_id in cash_ids
    )
    reached = cash_refunded - _total(ev, REFUND_LINE)
    return bool(ev.confirmed_refund_vnd) and reached == ev.confirmed_refund_vnd


def _refund_not_synced(ev: OrderEvidence) -> Finding | None:
    """A returned or cancelled order whose completed refunds all reached the customer (deducted by
    a payout refund line, or paid back on a cash payment) while the books still carry the revenue,
    whatever the OMS says; a partial refund counts."""
    if (
        not (ev.is_returned or ev.is_cancelled)
        or not refunds_reached_customer(ev)
        or not (ev.booked_revenue_vnd or 0) > 0
    ):
        return None
    return _make(
        REFUND_NOT_SYNCED,
        (ev.order_id,),
        tuple(r.refund_id for r in ev.refunds),
        _refs(
            _ref("order", ev.order_id),
            _ref("receivable", ev.order_id),
            *(_ref("refund", r.refund_id) for r in ev.refunds),
        ),
        0,
    )


def _payout_netting(ev: OrderEvidence) -> Finding | None:
    """A penalty line on an order delivered no later than promised."""
    penalty = _total(ev, PENALTY_LINE)
    if not penalty or ev.delivered_after_promise is not False:
        return None
    lines = tuple(
        _ref("settlement_line", line.line_id)
        for line in ev.payout_lines
        if line.line_type == PENALTY_LINE
    )
    return _make(
        PAYOUT_NETTING,
        (ev.order_id,),
        tuple(line.record_id for line in lines),
        _refs(_ref("order", ev.order_id), *lines),
        -penalty,
    )


def _shipping_omitted(ev: OrderEvidence, p: RuleParams) -> Finding | None:
    """Customer shipping on a channel where the merchant collects it, and a sale line equal to
    the payable less that shipping."""
    shipping = ev.order.shipping_customer_vnd
    sale = _total(ev, SALE_LINE)
    if (
        not shipping
        or not sale
        or ev.order.channel_code not in p.direct_sales_channels.value
        or sale != ev.order.customer_payable_vnd - shipping
    ):
        return None
    lines = tuple(
        _ref("settlement_line", line.line_id)
        for line in ev.payout_lines
        if line.line_type == SALE_LINE
    )
    return _make(
        SHIPPING_OMITTED,
        (ev.order_id,),
        tuple(line.record_id for line in lines),
        _refs(_ref("order", ev.order_id), *lines),
        shipping,
    )


def _fee_overcharge(ev: OrderEvidence) -> Finding | None:
    """A payment-fee line above the fee of the contract row in force."""
    fees = ev.forecast.fees
    if fees is None or not ev.charged_fee_by_capture:
        return None
    charged = max(ev.charged_fee_by_capture)
    if charged <= fees.processing_fee_vnd:
        return None
    lines = tuple(
        _ref("settlement_line", line.line_id)
        for line in ev.payout_lines
        if line.line_type == PAYMENT_FEE_LINE
    )
    return _make(
        FEE_OVERCHARGE,
        (ev.order_id,),
        (str(ev.forecast.contract_id), *(line.record_id for line in lines)),
        _refs(_ref("order", ev.order_id), _ref("contract", str(ev.forecast.contract_id)), *lines),
        charged - fees.processing_fee_vnd,
    )


def _hold_is_overdue(ev: OrderEvidence, p: RuleParams) -> bool:
    projection = ev.projection
    if projection is None or projection.kind is not ProjectionKind.HELD:
        return False
    if projection.inside_window:
        return False
    extra = p.hold_extra_days.value
    if not extra:
        return True
    due = Calendar(p.holidays.value).add_business_days(projection.grace_ends, extra)
    return p.cutoff_date.value > due


def _provider_hold(ev: OrderEvidence, p: RuleParams) -> Finding | None:
    """A held payment whose projected date, plus grace and any extra days, has passed."""
    if not _hold_is_overdue(ev, p):
        return None
    held = tuple(pay for pay in ev.payments if pay.status == "held")
    return _make(
        PROVIDER_HOLD,
        (ev.order_id,),
        tuple(pay.payment_id for pay in held),
        _refs(_ref("order", ev.order_id), *_payment_refs(held)),
        _due_vnd(ev),
    )


def _partial_payment(ev: OrderEvidence) -> Finding | None:
    """A partial payment for less than the payable, on a sale that stands: on a cancelled or
    returned order the customer owes nothing more."""
    partial = tuple(
        pay
        for pay in ev.payments
        if pay.status == "partial" and pay.amount_vnd < ev.order.customer_payable_vnd
    )
    if not partial or ev.is_cancelled or ev.is_returned:
        return None
    return _make(
        PARTIAL_PAYMENT,
        (ev.order_id,),
        tuple(pay.payment_id for pay in partial),
        _refs(_ref("order", ev.order_id), *_payment_refs(partial)),
        ev.order.customer_payable_vnd - sum(pay.amount_vnd for pay in partial),
    )


def _transfer_unmatched(ev: OrderEvidence) -> Finding | None:
    """A pending bank-transfer payment whose credit reached the bank and matches it one to one."""
    pending = tuple(
        pay
        for pay in ev.payments
        if pay.method_code == TRANSFER_METHOD and pay.status == PENDING_STATUS
    )
    credit = ev.matched_transfer
    if not pending or credit is None:
        return None
    return _make(
        TRANSFER_UNMATCHED,
        (ev.order_id,),
        (*(pay.payment_id for pay in pending), credit.statement_line_id),
        _refs(
            _ref("order", ev.order_id),
            _ref("bank_statement", credit.statement_line_id),
            *_payment_refs(pending),
        ),
        0,
    )


def _settlement_late(ev: OrderEvidence, p: RuleParams) -> Finding | None:
    """A captured payment by a provider, not cash and not collected on delivery, no payout line,
    the cut-off date past the window, and money still due against the entitlement: an order
    refunded in full with nothing left to pay out is not late."""
    paying = tuple(pay for pay in ev.captures if pay.method_code not in (COD_METHOD, "CASH"))
    if not paying or ev.cutoff_inside_window is not False or ev.payout_lines or ev.is_cash:
        return None
    still_due = money_still_due_vnd(ev, p)
    if still_due is not None and still_due <= 0:
        return None
    return _make(
        SETTLEMENT_LATE,
        (ev.order_id,),
        tuple(pay.payment_id for pay in paying),
        _refs(_ref("order", ev.order_id), *_payment_refs(paying)),
        _due_vnd(ev),
    )


def _cash_drawer_short(ev: OrderEvidence) -> Finding | None:
    """A counted cash day short of its expected cash, shown on the one order the reporting
    convention names."""
    day = ev.cash_day
    if day is None or not day.carries_day_shortage:
        return None
    return _make(
        CASH_DRAWER_SHORT,
        (ev.order_id,),
        (day.business_date.isoformat(),),
        _refs(_ref("order", ev.order_id), _ref("cash_day", day.business_date.isoformat())),
        -day.variance_vnd,
    )


def _book_only(
    ev: OrderEvidence, code: str, paid: int, booked: int | None, line_type: str
) -> Finding | None:
    if booked is None or paid <= booked:
        return None
    lines = tuple(
        _ref("settlement_line", line.line_id)
        for line in ev.payout_lines
        if line.line_type == line_type
    )
    return _make(
        code,
        (ev.order_id,),
        tuple(line.record_id for line in lines),
        _refs(_ref("order", ev.order_id), _ref("receivable", ev.order_id), *lines),
        0,
        book_gap=paid - booked,
    )


def _fee_not_accrued(ev: OrderEvidence) -> Finding | None:
    """A payment-fee line paid on the payout while the books carry no fee."""
    if not ev.charged_fee_by_capture or ev.booked_fee_vnd != 0:
        return None
    return _book_only(
        ev, FEE_NOT_ACCRUED, -_total(ev, PAYMENT_FEE_LINE), ev.booked_fee_vnd, PAYMENT_FEE_LINE
    )


def _commission_not_accrued(ev: OrderEvidence) -> Finding | None:
    """Commission lines on the payout above the commission the books carry."""
    return _book_only(
        ev,
        COMMISSION_NOT_ACCRUED,
        -_total(ev, COMMISSION_LINE),
        ev.booked_commission_vnd,
        COMMISSION_LINE,
    )


def _withholding_not_accrued(ev: OrderEvidence) -> Finding | None:
    """Withholding lines on the payout above the withholding the books carry."""
    return _book_only(
        ev,
        WITHHOLDING_NOT_ACCRUED,
        -_total(ev, WITHHOLDING_LINE),
        ev.booked_withholding_vnd,
        WITHHOLDING_LINE,
    )


def _platform_subsidy_missing(ev: OrderEvidence) -> Finding | None:
    """A platform-subsidy line on the payout that the invoice omits: the 3387 balance holds it."""
    held = ev.booked_liability_3387_vnd
    subsidy = _total(ev, SUBSIDY_LINE)
    if not held or subsidy != held:
        return None
    lines = tuple(
        _ref("settlement_line", line.line_id)
        for line in ev.payout_lines
        if line.line_type == SUBSIDY_LINE
    )
    return _make(
        PLATFORM_SUBSIDY_MISSING,
        (ev.order_id,),
        tuple(line.record_id for line in lines),
        _refs(_ref("order", ev.order_id), _ref("receivable", ev.order_id), *lines),
        0,
        book_gap=held,
    )


def by_precedence(findings: Iterable[Finding], p: RuleParams) -> tuple[Finding, ...]:
    """The findings in the order of `p.primary_precedence`; a code not listed comes last."""
    rank = {code: n for n, code in enumerate(p.primary_precedence.value)}
    return tuple(
        sorted(findings, key=lambda f: (rank.get(f.code, len(rank)), f.code, f.finding_id))
    )


def find_causes(ev: OrderEvidence, p: RuleParams) -> tuple[Finding, ...]:
    """Every signature in `IMPLEMENTED_CODES` that holds on this order (design 3.6).

    No early exit: each signature is tested on every order. The result follows
    `p.primary_precedence`. A finding that spans two orders is returned for both, equal.
    Catalogue rows are not attached here.
    """
    return by_precedence(
        (
            f
            for f in (
                _in_transit(ev, p),
                _cod_not_remitted(ev),
                _duplicate_capture(ev),
                _stale_fee_schedule(ev, p),
                _cancel_not_refunded(ev),
                _false_payment_success(ev),
                _chargeback(ev),
                _refund_not_synced(ev),
                _payout_netting(ev),
                _shipping_omitted(ev, p),
                _fee_overcharge(ev),
                _provider_hold(ev, p),
                _partial_payment(ev),
                _transfer_unmatched(ev),
                _settlement_late(ev, p),
                _cash_drawer_short(ev),
                _fee_not_accrued(ev),
                _commission_not_accrued(ev),
                _withholding_not_accrued(ev),
                _platform_subsidy_missing(ev),
                *(_order_mapping_error(fact) for fact in ev.link_conflicts),
            )
            if f is not None
        ),
        p,
    )
