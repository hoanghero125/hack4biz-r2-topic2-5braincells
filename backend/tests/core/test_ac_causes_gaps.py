"""The gaps between findings and between records. Mini data set, one merchant altered in memory
at a time; no data package needed."""

from dataclasses import replace
from typing import Any

from mra.core.params import DEFAULT_PARAMS
from mra.core.pipeline import MerchantRun, run_merchant
from mra.core.records import OrderId, RefundId, SettlementId
from mra.core.scope import MerchantScope
from mra.core.sizing import MoneyLabel
from tests.core.causes_support import EXPECTS, scope_of

PLAIN = EXPECTS["matched_plain"].order


def lines_of(scope: MerchantScope, oid: str) -> list[Any]:
    txns = {p.provider_txn_id for p in scope.payments if p.order_id == OrderId(oid)}
    return [ln for ln in scope.settlement_lines if ln.provider_txn_id in txns]


def orders_of_payout(scope: MerchantScope, settlement_id: SettlementId) -> list[str]:
    txns = {
        ln.provider_txn_id for ln in scope.settlement_lines if ln.settlement_id == settlement_id
    }
    return sorted(
        {str(p.order_id) for p in scope.payments if p.provider_txn_id in txns and p.provider_txn_id}
    )


def run_of(scope: MerchantScope) -> MerchantRun:
    return run_merchant(scope, DEFAULT_PARAMS)


def test_two_findings_that_explain_the_gap_only_together_leave_no_cause_pending_part() -> None:
    oid = EXPECTS["shipping_omitted"].order
    scope = scope_of(oid)
    fee_line = next(ln for ln in lines_of(scope, oid) if ln.line_type == "payment_fee")
    overcharged = replace(
        scope,
        settlement_lines=tuple(
            replace(ln, amount_vnd=ln.amount_vnd - 3_000) if ln.line_id == fee_line.line_id else ln
            for ln in scope.settlement_lines
        ),
    )
    a = run_of(overcharged).assessments[OrderId(oid)]
    codes = {f.code for f in a.findings}
    assert {"SHIPPING_OMITTED", "FEE_OVERCHARGE"} <= codes
    assert MoneyLabel.CAUSE_PENDING not in a.labels
    assert a.exposure_vnd == 30_000 + 3_000


def test_one_bank_line_naming_two_payouts_with_a_shared_reference_matches_neither() -> None:
    scope = scope_of(EXPECTS["transfer_unmatched"].order)  # merchant C: several payouts
    first, second = sorted(scope.settlements)[:2]
    shared = scope.settlements[first].bank_reference
    altered = replace(
        scope,
        settlements={
            **scope.settlements,
            second: replace(scope.settlements[second], bank_reference=shared),
        },
    )
    run = run_of(altered)
    orders = (*orders_of_payout(altered, first), *orders_of_payout(altered, second))
    assert orders
    for oid in orders:
        assert run.assessments[OrderId(oid)].primary != "NONE", oid


def test_a_customer_who_paid_more_than_the_payable_with_the_payout_at_the_net_is_not_matched() -> (
    None
):
    scope = scope_of(PLAIN)
    over = replace(
        scope,
        payments=tuple(
            replace(p, amount_vnd=p.amount_vnd + 5_000) if p.order_id == OrderId(PLAIN) else p
            for p in scope.payments
        ),
    )
    a = run_of(over).assessments[OrderId(PLAIN)]
    assert a.primary != "NONE"


def test_refund_not_synced_holds_on_a_cancelled_order_whose_books_still_carry_the_revenue() -> None:
    oid = EXPECTS["refund_not_synced"].order
    scope = scope_of(oid)
    order = scope.orders[OrderId(oid)]
    cancelled = replace(
        scope,
        orders={**scope.orders, order.order_id: replace(order, fulfillment_status="cancelled")},
    )
    a = run_of(cancelled).assessments[OrderId(oid)]
    assert a.primary == "REFUND_NOT_SYNCED"
    assert (a.difference_type.value, a.exposure_vnd) == ("BOOKKEEPING", 0)


def test_an_order_priced_through_its_projection_and_refunded_in_full_follows_the_shape() -> None:
    oid = EXPECTS["held_inside_window"].order  # a held payment of 220,000, projected net 218,064
    scope = scope_of(oid)
    order = scope.orders[OrderId(oid)]
    pay = next(p for p in scope.payments if p.order_id == order.order_id)
    refund = replace(
        next(iter(scope.refunds)),
        refund_id=RefundId("RFD-HELD"),
        payment_id=pay.payment_id,
        order_id=order.order_id,
        merchant_id=order.merchant_id,
        status="completed",
        amount_vnd=order.customer_payable_vnd,
    )
    books = scope.receivables[order.order_id]
    returned = replace(
        scope,
        orders={**scope.orders, order.order_id: replace(order, fulfillment_status="returned")},
        refunds=(*scope.refunds, refund),
    )
    a = run_of(returned).assessments[OrderId(oid)]
    # net minus the refund is -1,936: the provider keeps its fee, the merchant bears it
    assert a.entitlement_vnd == 218_064 - 220_000
    assert a.exposure_vnd == a.entitlement_vnd - (a.money_received_vnd or 0)
    assert a.primary != "NONE"
    assert a.customer_money_owed_back_vnd in (None, 0)
    # On a rail with no fee the net minus the refund is 0 and nothing was received: the shape holds
    free = replace(
        returned,
        contracts=tuple(
            replace(c, percent_bps=0, payment_fee_bps=0, fixed_fee_vnd=0)
            if c.provider_code == pay.provider_code
            else c
            for c in returned.contracts
        ),
        receivables={
            **returned.receivables,
            order.order_id: replace(
                books,
                invoice_ar_vnd=0,
                vat_amount_vnd=0,
                revenue_511_vnd=0,
                fee_booked_vnd=0,
                open_ar_vnd=0,
            ),
        },
    )
    shaped = run_of(free).assessments[OrderId(oid)]
    assert (shaped.entitlement_vnd, shaped.money_received_vnd) == (0, 0)
    assert (shaped.primary, shaped.difference_type.value) == ("NONE", "NONE")
