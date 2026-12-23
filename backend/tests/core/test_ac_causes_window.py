"""The payout window and the money position. Inside the window only the money still due is held
back from the exposure; money received above what the order is owed is excess at once, inside the
window or outside it; an order with money still due inside its window is never matched. Mini data
set, one payout line raised or lowered in memory."""

from dataclasses import replace

import pytest

from mra.core.params import DEFAULT_PARAMS
from mra.core.pipeline import run_merchant
from mra.core.records import OrderId
from mra.core.scope import MerchantScope
from mra.core.sizing import BasisLabel, OrderAssessment
from tests.core.causes_support import scope_of

INSIDE = "ORD-0007"  # paid in full inside its window: 120,000 sale line, fee 1,056, owed 118,944
OUTSIDE = "ORD-0001"  # paid in full, outside its window: 200,000 sale line, owed 200,000
NOTHING_RECEIVED = "ORD-0028"  # captured, no payout yet, inside its window


def assess(scope: MerchantScope, oid: str) -> OrderAssessment:
    return run_merchant(scope, DEFAULT_PARAMS).assessments[OrderId(oid)]


def with_line_changed(scope: MerchantScope, oid: str, line_type: str, delta: int) -> MerchantScope:
    pay = next(p for p in scope.payments if p.order_id == OrderId(oid))
    target = next(
        ln
        for ln in scope.settlement_lines
        if ln.provider_txn_id == pay.provider_txn_id and ln.line_type == line_type
    )
    return replace(
        scope,
        settlement_lines=tuple(
            replace(ln, amount_vnd=ln.amount_vnd + delta) if ln.line_id == target.line_id else ln
            for ln in scope.settlement_lines
        ),
    )


def codes(a: OrderAssessment) -> set[str]:
    return {f.code for f in a.findings}


def test_an_order_paid_in_full_inside_its_window_is_matched() -> None:
    a = assess(scope_of(INSIDE), INSIDE)
    assert (a.primary, a.difference_type.value, a.exposure_vnd, a.is_exception) == (
        "NONE",
        "NONE",
        0,
        False,
    )


def test_an_order_with_nothing_received_inside_its_window_is_in_transit() -> None:
    a = assess(scope_of(NOTHING_RECEIVED), NOTHING_RECEIVED)
    assert (a.primary, a.difference_type.value, a.exposure_vnd) == ("IN_TRANSIT", "DELAY", 0)


def test_money_above_what_is_owed_inside_the_window_is_excess_at_once() -> None:
    scope = with_line_changed(scope_of(INSIDE), INSIDE, "sale", 5_000)
    a = assess(scope, INSIDE)
    assert (a.entitlement_vnd, a.money_received_vnd) == (118_944, 123_944)
    assert a.exposure_vnd == -5_000
    assert a.difference_type.value == "EXCESS"
    assert a.primary == "CAUSE_PENDING"
    assert a.is_exception is True


def test_money_above_what_is_owed_outside_the_window_is_excess() -> None:
    scope = with_line_changed(scope_of(OUTSIDE), OUTSIDE, "sale", 5_000)
    a = assess(scope, OUTSIDE)
    assert a.exposure_vnd == -5_000
    assert a.difference_type.value == "EXCESS"
    assert a.primary == "CAUSE_PENDING"
    assert a.is_exception is True


def test_a_short_payout_inside_the_window_is_in_transit_for_the_part_still_due() -> None:
    scope = with_line_changed(scope_of(INSIDE), INSIDE, "sale", -20_000)
    a = assess(scope, INSIDE)
    assert a.money_received_vnd == 98_944
    assert a.exposure_vnd == 0
    assert a.difference_type.value == "DELAY"
    assert a.primary == "IN_TRANSIT"
    assert "IN_TRANSIT" in codes(a)


def test_a_short_payout_outside_the_window_is_a_loss() -> None:
    scope = with_line_changed(scope_of(OUTSIDE), OUTSIDE, "sale", -20_000)
    a = assess(scope, OUTSIDE)
    assert a.exposure_vnd == 20_000
    assert a.difference_type.value == "LOSS"
    assert a.primary == "CAUSE_PENDING"
    assert a.is_exception is True


def test_a_short_payout_inside_the_window_with_another_finding_keeps_both() -> None:
    scope = with_line_changed(scope_of(INSIDE), INSIDE, "payment_fee", -3_000)  # fee overcharged
    a = assess(scope, INSIDE)
    assert a.primary == "FEE_OVERCHARGE"
    assert {"FEE_OVERCHARGE", "IN_TRANSIT"} <= codes(a)
    assert a.difference_type.value == "DELAY"
    assert a.exposure_vnd == 0


@pytest.mark.parametrize(("delta", "typed"), [(-1, "DELAY"), (1, "EXCESS")])
def test_the_smallest_difference_inside_the_window_is_still_told_apart(
    delta: int, typed: str
) -> None:
    scope = with_line_changed(scope_of(INSIDE), INSIDE, "sale", delta)
    a = assess(scope, INSIDE)
    assert a.difference_type.value == typed
    assert a.primary != "NONE"


def test_a_captured_order_cancelled_inside_its_window_has_nothing_in_transit() -> None:
    scope = scope_of(NOTHING_RECEIVED)
    order = scope.orders[OrderId(NOTHING_RECEIVED)]
    cancelled = replace(
        scope,
        orders={
            **scope.orders,
            order.order_id: replace(order, fulfillment_status="cancelled"),
        },
    )
    a = assess(cancelled, NOTHING_RECEIVED)
    assert "IN_TRANSIT" not in codes(a)
    assert a.primary == "CANCEL_NOT_REFUNDED"  # the customer's money was taken, nothing refunded
    assert a.entitlement_vnd == 0
    assert a.basis is BasisLabel.ZERO_CANCELLED
    assert a.money_received_vnd == 0
    assert a.exposure_vnd == 0
    assert a.difference_type.value == "BOOKKEEPING"
    assert a.is_exception is True
