"""Inside the payout window, money still due is measured against the entitlement the sizing uses,
so a contractual deduction does not read as money on the way."""

from dataclasses import replace

import pytest

from mra.core.classify import CANCEL_NOT_REFUNDED, IN_TRANSIT, find_causes
from mra.core.entitlement import money_still_due_vnd
from mra.core.params import DEFAULT_PARAMS
from mra.core.records import OrderId, Refund, RefundId
from mra.core.scope import MerchantScope
from mra.core.sizing import DifferenceType, assess_order
from tests.core.causes_support import EXPECTS, evidence_with_bank, scope_of
from tests.core.test_ac_causes_window import INSIDE, NOTHING_RECEIVED, with_line_changed


def test_a_late_delivery_penalty_paid_in_full_inside_the_window_is_matched() -> None:
    oid = EXPECTS["penalty_on_a_late_delivery"].order
    ev = replace(evidence_with_bank(scope_of(oid), oid), cutoff_inside_window=True)
    assert money_still_due_vnd(ev, DEFAULT_PARAMS) == 0
    findings = find_causes(ev, DEFAULT_PARAMS)
    assert IN_TRANSIT not in {f.code for f in findings}
    a = assess_order(ev, findings, DEFAULT_PARAMS)
    assert (a.primary, a.difference_type, a.exposure_vnd) == ("NONE", DifferenceType.NONE, 0)


def cancelled_with_refund(status: str) -> MerchantScope:
    """The captured order with nothing paid out yet, cancelled, with one refund of its capture."""
    scope = scope_of(NOTHING_RECEIVED)
    order = scope.orders[OrderId(NOTHING_RECEIVED)]
    pay = next(p for p in scope.payments if p.order_id == order.order_id)
    refund = Refund(
        refund_id=RefundId("RFD-TEST"),
        payment_id=pay.payment_id,
        order_id=order.order_id,
        merchant_id=order.merchant_id,
        provider_refund_id="PRF-TEST",
        requested_at=pay.initiated_at,
        completed_at=pay.initiated_at if status == "completed" else None,
        status=status,
        amount_vnd=pay.amount_vnd,
        reason_code="CUSTOMER_CANCEL",
    )
    return replace(
        scope,
        orders={**scope.orders, order.order_id: replace(order, fulfillment_status="cancelled")},
        refunds=(*scope.refunds, refund),
    )


@pytest.mark.parametrize(("status", "holds"), [("pending", True), ("completed", False)])
def test_only_a_completed_refund_clears_a_cancelled_capture(status: str, holds: bool) -> None:
    ev = evidence_with_bank(cancelled_with_refund(status), NOTHING_RECEIVED)
    codes = {f.code for f in find_causes(ev, DEFAULT_PARAMS)}
    assert (CANCEL_NOT_REFUNDED in codes) is holds
    assert IN_TRANSIT not in codes


def test_a_short_payout_inside_the_window_explains_the_part_still_due() -> None:
    scope = with_line_changed(scope_of(INSIDE), INSIDE, "sale", -20_000)
    ev = evidence_with_bank(scope, INSIDE)
    transit = [f for f in find_causes(ev, DEFAULT_PARAMS) if f.code == IN_TRANSIT]
    assert [f.explanatory_amount_vnd for f in transit] == [20_000]
    assert transit[0].orders == (OrderId(INSIDE),)
