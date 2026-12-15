"""An order is matched only when it has one of the three clean shapes; anything else that no
catalogue signature claims goes to a person. Mini data set, one order changed in memory."""

from dataclasses import replace

import pytest

from mra.core.classify import CANCEL_NOT_REFUNDED, PARTIAL_PAYMENT, SETTLEMENT_LATE
from mra.core.clean import CleanShape, clean_shape
from mra.core.entitlement import BasisLabel
from mra.core.params import DEFAULT_PARAMS
from mra.core.pipeline import run_merchant
from mra.core.records import OrderId, PaymentId, Refund, RefundId, SettlementLineId
from mra.core.scope import MerchantScope
from mra.core.sizing import DifferenceType, OrderAssessment
from tests.core.causes_support import EXPECTS, evidence_with_bank, scope_of

CANCELLED_PAID_OUT = EXPECTS["cancel_not_refunded"].order  # 150,000 captured, 148,680 paid out
REFUND_ON_DELIVERED = EXPECTS["refund_on_a_delivered_order"].order
PARTIAL = EXPECTS["partial_payment"].order  # 140,000 paid of 200,000
HELD = EXPECTS["provider_hold"].order  # 180,000 held, past its date
MATCHED = EXPECTS["matched_plain"].order  # zero-fee rail, 200,000 paid out, outside the window


def assess(scope: MerchantScope, oid: str) -> OrderAssessment:
    return run_merchant(scope, DEFAULT_PARAMS).assessments[OrderId(oid)]


def with_status(scope: MerchantScope, oid: str, status: str) -> MerchantScope:
    order = scope.orders[OrderId(oid)]
    return replace(
        scope, orders={**scope.orders, order.order_id: replace(order, fulfillment_status=status)}
    )


def with_refund(scope: MerchantScope, oid: str, *, status: str, line: bool) -> MerchantScope:
    """One refund of the order's first payment, for its whole amount; with `line`, a payout refund
    line deducts it."""
    pay = next(p for p in scope.payments if p.order_id == OrderId(oid))
    refund = Refund(
        refund_id=RefundId("RFD-TEST"),
        payment_id=pay.payment_id,
        order_id=pay.order_id,
        merchant_id=pay.merchant_id,
        provider_refund_id="PRF-TEST",
        requested_at=pay.initiated_at,
        completed_at=pay.initiated_at if status == "completed" else None,
        status=status,
        amount_vnd=pay.amount_vnd,
        reason_code="CUSTOMER_RETURN",
    )
    scope = replace(scope, refunds=(*scope.refunds, refund))
    if not line:
        return scope
    sale = next(
        ln
        for ln in scope.settlement_lines
        if ln.provider_txn_id == pay.provider_txn_id and ln.line_type == "sale"
    )
    refund_line = replace(
        sale, line_id=SettlementLineId("STL-TEST"), line_type="refund", amount_vnd=-pay.amount_vnd
    )
    return replace(scope, settlement_lines=(*scope.settlement_lines, refund_line))


def with_books_reversed(scope: MerchantScope, oid: str) -> MerchantScope:
    """The books carry no revenue for the order: invoice, revenue, VAT and open receivable 0, the
    fee booked as charged."""
    pay = next(p for p in scope.payments if p.order_id == OrderId(oid))
    fee = -sum(
        ln.amount_vnd
        for ln in scope.settlement_lines
        if ln.provider_txn_id == pay.provider_txn_id and ln.line_type == "payment_fee"
    )
    row = scope.receivables[OrderId(oid)]
    reversed_row = replace(
        row,
        invoice_ar_vnd=0,
        vat_amount_vnd=0,
        revenue_511_vnd=0,
        open_ar_vnd=0,
        fee_booked_vnd=fee,
    )
    return replace(scope, receivables={**scope.receivables, row.order_id: reversed_row})


def settled(status: str) -> MerchantScope:
    scope = with_refund(
        scope_of(CANCELLED_PAID_OUT), CANCELLED_PAID_OUT, status="completed", line=True
    )
    return with_books_reversed(with_status(scope, CANCELLED_PAID_OUT, status), CANCELLED_PAID_OUT)


# --- the three shapes ---


def test_an_order_sold_and_paid_has_the_first_shape() -> None:
    ev = evidence_with_bank(scope_of(MATCHED), MATCHED)
    assert clean_shape(ev, 200_000, 200_000) is CleanShape.SOLD_AND_PAID
    assert clean_shape(ev, 200_000, 199_999) is None


@pytest.mark.parametrize(
    ("status", "shape"),
    [
        ("cancelled", CleanShape.CANCELLED_AND_SETTLED),
        ("returned", CleanShape.RETURNED_AND_REFUNDED),
    ],
)
def test_a_fee_rail_order_refunded_in_full_keeps_its_fee_as_a_cost_and_is_matched(
    status: str, shape: CleanShape
) -> None:
    scope = settled(status)
    a = assess(scope, CANCELLED_PAID_OUT)
    assert a.basis is BasisLabel.NET_AFTER_REFUND
    assert (a.entitlement_vnd, a.money_received_vnd, a.exposure_vnd) == (-1_320, -1_320, 0)
    assert (a.primary, a.difference_type, a.always_review) == ("NONE", DifferenceType.NONE, False)
    assert a.customer_money_owed_back_vnd == 0
    ev = evidence_with_bank(scope, CANCELLED_PAID_OUT)
    assert clean_shape(ev, -1_320, -1_320) is shape


NOT_CLEAN_BOOKS = {  # each one no signature claims, so only the shape keeps it out of NONE
    "revenue reversed twice": {"revenue_511_vnd": -1},
    "VAT booked": {"vat_amount_vnd": 1},
    "invoice booked": {"invoice_ar_vnd": 1},
    "receivable open": {"open_ar_vnd": 1},
    "fee not as charged": {"fee_booked_vnd": 7},
    "3387 balance": {"liability_3387_vnd": 5_000},
    "commission not as on the payout": {"commission_booked_vnd": 7},
    "withholding not as on the payout": {"withholding_booked_vnd": 7},
}


@pytest.mark.parametrize("status", ["cancelled", "returned"])
@pytest.mark.parametrize("check", sorted(NOT_CLEAN_BOOKS))
def test_each_book_condition_keeps_a_settled_order_out_of_none(status: str, check: str) -> None:
    scope = settled(status)
    row = scope.receivables[OrderId(CANCELLED_PAID_OUT)]
    wrong = replace(row, **NOT_CLEAN_BOOKS[check])  # type: ignore[arg-type]
    scope = replace(scope, receivables={**scope.receivables, row.order_id: wrong})
    a = assess(scope, CANCELLED_PAID_OUT)
    assert (a.primary, a.always_review) == ("CAUSE_PENDING", True), check


def test_a_cancelled_order_refunded_in_part_is_not_settled() -> None:
    oid = REFUND_ON_DELIVERED  # zero-fee rail, captured and paid out, refund completed, no line
    scope = with_books_reversed(with_status(scope_of(oid), oid, "cancelled"), oid)
    pay = next(p for p in scope.payments if p.order_id == OrderId(oid))
    scope = replace(
        scope,
        refunds=tuple(
            replace(r, amount_vnd=pay.amount_vnd - 1_000) if r.payment_id == pay.payment_id else r
            for r in scope.refunds
        ),
        settlement_lines=tuple(
            ln for ln in scope.settlement_lines if ln.provider_txn_id != pay.provider_txn_id
        ),
    )
    a = assess(scope, oid)
    assert (a.entitlement_vnd, a.money_received_vnd) == (0, 0)
    assert (a.primary, a.always_review) == ("CAUSE_PENDING", True)
    assert a.customer_money_owed_back_vnd == 1_000


def test_a_cancelled_order_with_nothing_taken_but_a_refund_record_is_not_settled() -> None:
    ev = evidence_with_bank(settled("cancelled"), CANCELLED_PAID_OUT)
    assert ev.receivable is not None
    never_taken = replace(
        ev,
        captures=(),
        unrefunded_captures=(),
        payments=tuple(replace(p, status="failed") for p in ev.payments),
        payout_lines=(),
        payout_line_totals={},
        captured_cash_vnd=0,
        refunds=(),
        confirmed_refund_vnd=0,
        receivable=replace(ev.receivable, fee_booked_vnd=0),
    )
    assert clean_shape(never_taken, 0, 0) is CleanShape.CANCELLED_AND_SETTLED
    pending = replace(never_taken, refunds=tuple(replace(r, status="pending") for r in ev.refunds))
    assert clean_shape(pending, 0, 0) is None
    refund_line_only = replace(never_taken, payout_line_totals={"refund": -1_000})
    assert clean_shape(refund_line_only, 0, 0) is None


def test_a_cancelled_order_whose_money_was_taken_and_never_refunded_is_not_settled() -> None:
    ev = evidence_with_bank(settled("cancelled"), CANCELLED_PAID_OUT)
    kept = replace(
        ev,
        refunds=(),
        confirmed_refund_vnd=0,
        payout_line_totals={k: v for k, v in ev.payout_line_totals.items() if k != "refund"},
    )
    assert clean_shape(kept, 0, 0) is None


def test_an_order_with_nothing_to_pay_and_nothing_paid_is_not_sold_and_paid() -> None:
    ev = evidence_with_bank(scope_of(MATCHED), MATCHED)
    free = replace(
        ev,
        order=replace(ev.order, customer_payable_vnd=0),
        captures=(),
        unrefunded_captures=(),
        payments=(),
    )
    assert clean_shape(free, 200_000, 200_000) is None


def test_a_refund_line_with_no_refund_record_on_a_delivered_order_is_not_sold_and_paid() -> None:
    ev = evidence_with_bank(scope_of(MATCHED), MATCHED)
    lined = replace(ev, payout_line_totals={**ev.payout_line_totals, "refund": -1_000})
    assert clean_shape(lined, 200_000, 200_000) is None


def test_a_cancelled_order_given_back_by_a_refund_line_but_no_refund_is_not_settled() -> None:
    ev = evidence_with_bank(settled("cancelled"), CANCELLED_PAID_OUT)
    assert clean_shape(ev, -1_320, -1_320) is CleanShape.CANCELLED_AND_SETTLED
    no_record = replace(ev, refunds=(), confirmed_refund_vnd=0)
    assert clean_shape(no_record, -1_320, -1_320) is None


def test_an_order_paid_in_full_but_not_yet_delivered_is_not_sold_and_paid() -> None:
    ev = evidence_with_bank(scope_of(MATCHED), MATCHED)
    in_transit = replace(ev, order=replace(ev.order, fulfillment_status="in_transit"))
    assert clean_shape(in_transit, 200_000, 200_000) is None
    a = assess(with_status(scope_of(MATCHED), MATCHED, "in_transit"), MATCHED)
    assert (a.primary, a.always_review) == ("CAUSE_PENDING", True)


def test_a_payable_paid_partly_by_a_partial_payment_is_not_sold_and_paid() -> None:
    ev = evidence_with_bank(scope_of(MATCHED), MATCHED)
    capture = ev.captures[0]
    part = replace(capture, payment_id=PaymentId("PAY-TEST"), status="partial", amount_vnd=50_000)
    split = replace(
        ev,
        captures=(replace(capture, amount_vnd=150_000),),
        payments=(*ev.payments, part),
    )
    assert clean_shape(split, 200_000, 200_000) is None


def test_a_capture_short_of_the_payable_is_not_sold_and_paid() -> None:
    ev = evidence_with_bank(scope_of(MATCHED), MATCHED)
    short = replace(ev, captures=(replace(ev.captures[0], amount_vnd=199_999),))
    assert clean_shape(short, 200_000, 200_000) is None


def test_a_cancelled_order_refunded_in_full_with_the_sale_still_booked_is_not_matched() -> None:
    scope = with_refund(
        scope_of(CANCELLED_PAID_OUT), CANCELLED_PAID_OUT, status="completed", line=True
    )
    a = assess(with_status(scope, CANCELLED_PAID_OUT, "cancelled"), CANCELLED_PAID_OUT)
    assert a.primary != "NONE"
    assert a.exposure_vnd == 0


# --- a refund on a delivered order has no clean shape ---


@pytest.mark.parametrize(("status", "line"), [("completed", False), ("pending", False)])
def test_a_refund_on_a_delivered_order_goes_to_a_person(status: str, line: bool) -> None:
    scope = with_refund(scope_of(MATCHED), MATCHED, status=status, line=line)
    a = assess(scope, MATCHED)
    assert (a.primary, a.always_review, a.is_exception) == ("CAUSE_PENDING", True, True)
    assert a.difference_type is DifferenceType.BOOKKEEPING
    assert a.entitlement_vnd == 200_000


def test_the_refund_on_a_delivered_order_of_the_fixture_is_not_matched() -> None:
    a = assess(scope_of(REFUND_ON_DELIVERED), REFUND_ON_DELIVERED)
    assert (a.primary, a.always_review) == ("CAUSE_PENDING", True)


# --- held and partial payments are money taken from the customer ---


@pytest.mark.parametrize("status", ["cancelled", "returned"])
def test_a_partial_payment_on_an_order_that_no_longer_stands_is_owed_back(status: str) -> None:
    a = assess(with_status(scope_of(PARTIAL), PARTIAL, status), PARTIAL)
    assert PARTIAL_PAYMENT not in {f.code for f in a.findings}
    assert a.customer_money_owed_back_vnd == 140_000
    assert a.entitlement_vnd == 0


@pytest.mark.parametrize("status", ["cancelled", "returned"])
def test_a_held_payment_on_an_order_that_no_longer_stands_is_owed_back(status: str) -> None:
    a = assess(with_status(scope_of(HELD), HELD, status), HELD)
    assert a.customer_money_owed_back_vnd == 180_000
    assert a.entitlement_vnd == 0
    assert a.exposure_vnd == 0


def test_a_cancelled_held_payment_is_explained_as_not_refunded() -> None:
    a = assess(with_status(scope_of(HELD), HELD, "cancelled"), HELD)
    cancel = [f for f in a.findings if f.code == CANCEL_NOT_REFUNDED]
    assert [f.explanatory_amount_vnd for f in cancel] == [-180_000]
    assert a.primary == CANCEL_NOT_REFUNDED


def test_a_held_payment_refunded_in_full_on_a_returned_order_is_not_a_hold_loss() -> None:
    scope = with_refund(
        with_status(scope_of(HELD), HELD, "returned"), HELD, status="completed", line=False
    )
    a = assess(scope, HELD)
    assert a.basis is BasisLabel.NET_AFTER_REFUND
    assert (a.entitlement_vnd, a.money_received_vnd, a.exposure_vnd) == (-1_980, 0, -1_980)
    assert a.difference_type is DifferenceType.EXCESS


# --- a settlement is late only while money is still due ---


def test_a_refunded_order_with_nothing_due_is_not_a_late_settlement() -> None:
    scope = with_refund(scope_of(MATCHED), MATCHED, status="completed", line=False)
    pay = next(p for p in scope.payments if p.order_id == OrderId(MATCHED))
    unpaid = replace(
        scope,
        settlement_lines=tuple(
            ln for ln in scope.settlement_lines if ln.provider_txn_id != pay.provider_txn_id
        ),
    )
    scope = with_books_reversed(with_status(unpaid, MATCHED, "cancelled"), MATCHED)
    a = assess(scope, MATCHED)
    assert SETTLEMENT_LATE not in {f.code for f in a.findings}
    assert (a.entitlement_vnd, a.money_received_vnd, a.primary) == (0, 0, "NONE")
