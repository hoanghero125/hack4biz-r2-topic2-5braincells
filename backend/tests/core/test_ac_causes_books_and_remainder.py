"""An order with no sub-ledger row has no clean shape, and what no finding accounts for goes to a
person. Mini data set, one order altered in memory at a time; no data package needed."""

from dataclasses import replace
from typing import Any

from mra.core.params import DEFAULT_PARAMS
from mra.core.pipeline import run_merchant
from mra.core.records import OrderId, Refund, RefundId, SettlementLine, SettlementLineId
from mra.core.scope import MerchantScope
from mra.core.sizing import MoneyLabel, OrderAssessment
from tests.core.causes_support import EXPECTS, scope_of


def assess(scope: MerchantScope, oid: str) -> OrderAssessment:
    return run_merchant(scope, DEFAULT_PARAMS).assessments[OrderId(oid)]


def without_books(scope: MerchantScope, oid: str) -> MerchantScope:
    return replace(
        scope,
        receivables={k: v for k, v in scope.receivables.items() if k != OrderId(oid)},
    )


def with_status(scope: MerchantScope, oid: str, status: str) -> MerchantScope:
    order = scope.orders[OrderId(oid)]
    return replace(
        scope, orders={**scope.orders, order.order_id: replace(order, fulfillment_status=status)}
    )


def goes_to_a_person_for_its_books(a: OrderAssessment) -> None:
    assert a.primary == "CAUSE_PENDING"
    assert a.always_review is True
    assert (
        a.difference_type.value == "BOOKKEEPING"
    )  # the money is right, only the books are missing
    assert a.is_exception is True
    assert a.exposure_vnd == 0


# --- no sub-ledger row ---


def test_a_sold_and_paid_order_with_no_sub_ledger_row_is_not_matched() -> None:
    oid = EXPECTS["matched_plain"].order
    assert assess(scope_of(oid), oid).primary == "NONE"
    goes_to_a_person_for_its_books(assess(without_books(scope_of(oid), oid), oid))


def test_a_returned_and_refunded_order_with_no_sub_ledger_row_is_not_matched() -> None:
    oid = EXPECTS["refund_not_synced"].order
    scope = without_books(scope_of(oid), oid)
    a = assess(scope, oid)
    assert a.primary != "NONE"
    assert a.always_review is True
    assert a.exposure_vnd == 0


def test_a_cancelled_order_never_taken_with_no_sub_ledger_row_is_not_matched() -> None:
    oid = EXPECTS["transfer_pending_inside_window"].order
    scope = without_books(with_status(scope_of(oid), oid, "cancelled"), oid)
    a = assess(scope, oid)
    goes_to_a_person_for_its_books(a)
    assert a.entitlement_vnd == 0


# --- what no finding accounts for ---


def test_a_held_payment_on_a_returned_order_is_not_money_due_and_goes_to_a_person() -> None:
    oid = EXPECTS["provider_hold"].order
    scope = with_status(scope_of(oid), oid, "returned")
    a = assess(scope, oid)
    assert a.always_review is True
    assert MoneyLabel.CAUSE_PENDING in a.labels
    assert (a.exposure_vnd or 0) <= 0  # nothing reads as money due to the merchant
    assert (
        a.customer_money_owed_back_vnd == 180_000
    )  # the customer's money, still with the provider


def refunded_in_full_without_the_fee_booked(oid: str) -> MerchantScope:
    scope = scope_of(oid)
    order = scope.orders[OrderId(oid)]
    pay = next(p for p in scope.payments if p.order_id == order.order_id)
    sale: Any = next(
        ln
        for ln in scope.settlement_lines
        if ln.provider_txn_id == pay.provider_txn_id and ln.line_type == "sale"
    )
    refund_line = SettlementLine(
        line_id=SettlementLineId("STL-REFUND-LINE"),
        settlement_id=sale.settlement_id,
        merchant_id=sale.merchant_id,
        provider_code=sale.provider_code,
        channel_order_ref_raw=sale.channel_order_ref_raw,
        channel_order_ref=sale.channel_order_ref,
        provider_txn_id=sale.provider_txn_id,
        line_type="refund",
        amount_vnd=-order.customer_payable_vnd,
    )
    refund = Refund(
        refund_id=RefundId("RFD-FULL"),
        payment_id=pay.payment_id,
        order_id=order.order_id,
        merchant_id=order.merchant_id,
        provider_refund_id="PRF-FULL",
        requested_at=pay.initiated_at,
        completed_at=pay.initiated_at,
        status="completed",
        amount_vnd=order.customer_payable_vnd,
        reason_code="CUSTOMER_RETURN",
    )
    return replace(
        scope,
        settlement_lines=(*scope.settlement_lines, refund_line),
        refunds=(*scope.refunds, refund),
    )


def test_a_refunded_delivered_order_with_the_fee_not_booked_leaves_a_part_for_a_person() -> None:
    oid = EXPECTS["fee_not_accrued"].order
    a = assess(refunded_in_full_without_the_fee_booked(oid), oid)
    assert a.primary in ("FEE_NOT_ACCRUED", "CAUSE_PENDING")  # the code may stay primary
    assert a.always_review is True
    assert MoneyLabel.CAUSE_PENDING in a.labels  # the loss the fee finding does not explain
    assert a.primary != "NONE"
