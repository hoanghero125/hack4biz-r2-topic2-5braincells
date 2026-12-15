"""The customer's money on a returned or cancelled order with no completed refund."""

from dataclasses import replace

from mra.core.classify import CANCEL_NOT_REFUNDED
from mra.core.entitlement import BasisLabel
from mra.core.forecast import CAPTURE_STATUS
from mra.core.params import DEFAULT_PARAMS
from mra.core.pipeline import run_merchant
from mra.core.records import OrderId
from mra.core.scope import MerchantScope
from mra.core.sizing import DifferenceType, OrderAssessment
from tests.core.causes_support import scope_of
from tests.core.test_ac_causes_window import INSIDE, NOTHING_RECEIVED


def with_status(oid: str, status: str) -> MerchantScope:
    scope = scope_of(oid)
    order = scope.orders[OrderId(oid)]
    return replace(
        scope, orders={**scope.orders, order.order_id: replace(order, fulfillment_status=status)}
    )


def assess(scope: MerchantScope, oid: str) -> OrderAssessment:
    return run_merchant(scope, DEFAULT_PARAMS).assessments[OrderId(oid)]


def test_a_returned_order_paid_out_and_not_refunded_holds_everything_it_received() -> None:
    scope = with_status(INSIDE, "returned")
    payable = scope.orders[OrderId(INSIDE)].customer_payable_vnd
    a = assess(scope, INSIDE)
    assert a.basis is BasisLabel.NET_AFTER_REFUND
    assert (a.entitlement_vnd, a.money_received_vnd, a.exposure_vnd) == (0, 118_944, -118_944)
    assert (a.difference_type, a.primary, a.always_review) == (
        DifferenceType.EXCESS,
        "CAUSE_PENDING",
        True,
    )
    assert a.customer_money_owed_back_vnd == payable


def test_a_returned_order_not_refunded_with_nothing_paid_out_goes_to_a_person() -> None:
    scope = with_status(NOTHING_RECEIVED, "returned")
    a = assess(scope, NOTHING_RECEIVED)
    assert "IN_TRANSIT" not in {f.code for f in a.findings}
    assert (a.entitlement_vnd, a.money_received_vnd, a.exposure_vnd) == (0, 0, 0)
    assert (a.primary, a.always_review, a.is_exception) == ("CAUSE_PENDING", True, True)
    assert a.difference_type is not DifferenceType.NONE
    assert (a.customer_money_owed_back_vnd or 0) > 0


def test_a_cancelled_capture_with_nothing_paid_out_explains_the_amount_with_the_provider() -> None:
    scope = with_status(NOTHING_RECEIVED, "cancelled")
    captured = sum(
        p.amount_vnd
        for p in scope.payments
        if p.order_id == OrderId(NOTHING_RECEIVED) and p.status == CAPTURE_STATUS
    )
    a = assess(scope, NOTHING_RECEIVED)
    cancel = [f for f in a.findings if f.code == CANCEL_NOT_REFUNDED]
    assert captured > 0
    assert [f.explanatory_amount_vnd for f in cancel] == [-captured]
    assert a.exposure_vnd == 0
