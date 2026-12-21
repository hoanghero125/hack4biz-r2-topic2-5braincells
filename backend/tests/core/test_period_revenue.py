"""The period revenue bridge and the non-sales credits on the mini data set (F13, F14).

The bridge goes from the sales money received to the gross revenue of the period, per channel and
for all channels, and every line ties to a figure that already exists: the Analyze measures'
money received, money on the way, owed and held, and the orders' own seller basis.
"""

import dataclasses
from types import MappingProxyType

import pytest

from mra.core.entitlement import MoneyLabel
from mra.core.params import DEFAULT_PARAMS as P
from mra.core.records import BankLine, BankLineId, CounterpartyKind
from tests.core.measures_support import mini_run, mini_scope
from tests.core.period_revenue_support import GONE, tie_failures

MERCHANTS = ("MCH-A", "MCH-B", "MCH-C")


@pytest.mark.parametrize("merchant", MERCHANTS)
def test_the_bridge_ties_for_every_mini_merchant(merchant: str) -> None:
    assert tie_failures(mini_scope(merchant), mini_run(merchant), P) == []


@pytest.mark.parametrize("merchant", MERCHANTS)
def test_an_order_whose_sale_no_longer_stands_adds_nothing_to_the_gross(merchant: str) -> None:
    from mra.core.period_revenue import order_bridge

    scope, run = mini_scope(merchant), mini_run(merchant)
    gone = [o for o in scope.orders.values() if o.fulfillment_status in GONE]
    for order in gone:
        assert order_bridge(scope, run, order.order_id, P).gross_vnd == 0, order.order_id


def test_the_fee_lines_are_the_forecast_fees_of_a_priced_standing_order() -> None:
    from mra.core.period_revenue import BridgeLine, order_bridge

    checked = 0
    for merchant in MERCHANTS:
        scope, run = mini_scope(merchant), mini_run(merchant)
        for order_id, ev in run.evidence.items():
            fees = ev.forecast.fees
            if fees is None or ev.order.fulfillment_status in GONE or ev.is_cash:
                continue
            if run.assessments[order_id].basis is None:
                continue
            lines = order_bridge(scope, run, order_id, P).lines
            assert lines[BridgeLine.PAYMENT_FEE] == fees.processing_fee_vnd, order_id
            assert lines[BridgeLine.COMMISSION] == fees.commission_vnd, order_id
            assert lines[BridgeLine.CONTRACT_DEDUCTION] == fees.payout_deduction_vnd, order_id
            assert lines[BridgeLine.SELLER_SHIPPING] == ev.order.shipping_merchant_vnd, order_id
            assert lines[BridgeLine.PLATFORM_SUBSIDY] == -ev.order.discount_platform_vnd, order_id
            assert lines[BridgeLine.BUYER_SHIPPING] == -ev.order.shipping_customer_vnd, order_id
            checked += 1
    assert checked > 0


def test_a_line_resting_on_the_assumed_card_rail_carries_its_label() -> None:
    from mra.core.period_revenue import BridgeLine, period_revenue

    for merchant in MERCHANTS:
        scope, run = mini_scope(merchant), mini_run(merchant)
        assumed = any(
            MoneyLabel.ASSUMED_CARD_RAIL in a.labels and a.difference_type.value != "NOT_ASSESSED"
            for a in run.assessments.values()
        )
        labels = period_revenue(scope, run, P).total.labels
        if assumed:
            assert MoneyLabel.ASSUMED_CARD_RAIL in labels[BridgeLine.PAYMENT_FEE], merchant
            return
    pytest.fail("the mini data set has no order priced on the assumed card rail")


def test_money_on_the_way_is_never_an_open_difference() -> None:
    from mra.core.period_revenue import BridgeLine, order_bridge

    seen = 0
    for merchant in MERCHANTS:
        scope, run = mini_scope(merchant), mini_run(merchant)
        for order_id, a in run.assessments.items():
            if a.difference_type.value != "DELAY":
                continue
            lines = order_bridge(scope, run, order_id, P).lines
            assert lines[BridgeLine.ON_THE_WAY] > 0, order_id
            assert lines[BridgeLine.OPEN_OWED] == 0 and lines[BridgeLine.OPEN_HELD] == 0, order_id
            seen += 1
    assert seen > 0


# --- non-sales credits (F13) ----------------------------------------------------------------------


def _with_line(merchant: str, line: BankLine):  # type: ignore[no-untyped-def]
    scope = mini_scope(merchant)
    return dataclasses.replace(scope, bank_lines=(*scope.bank_lines, line))


def _credit(line_id: str, amount: int, kind: CounterpartyKind) -> BankLine:
    first = mini_scope("MCH-A").bank_lines[0]
    return dataclasses.replace(
        first,
        statement_line_id=BankLineId(line_id),
        amount_vnd=amount,
        end_to_end_id=None,
        counterparty_kind=kind,
        counterparty_provider=None,
        description_order_refs=(),
    )


def test_an_owner_top_up_is_recorded_as_a_non_sales_credit_that_needs_no_check() -> None:
    from mra.core.period_revenue import CreditKind, bank_credits
    from mra.core.pipeline import run_merchant

    scope = _with_line("MCH-A", _credit("TEST-TOPUP", 5_000_000, CounterpartyKind.OWN_ACCOUNT))
    credits = bank_credits(scope, run_merchant(scope, P))
    found = [c for c in credits.non_sales if c.statement_line_id == "TEST-TOPUP"]
    assert [(c.kind, c.amount_vnd, c.needs_verification) for c in found] == [
        (CreditKind.OWNER_TOPUP, 5_000_000, False)
    ]


def test_a_credit_of_unknown_origin_is_kept_and_flagged_for_a_check() -> None:
    from mra.core.period_revenue import CreditKind, bank_credits
    from mra.core.pipeline import run_merchant

    scope = _with_line("MCH-A", _credit("TEST-UNKNOWN", 777_777, CounterpartyKind.OTHER))
    run = run_merchant(scope, P)
    credits = bank_credits(scope, run)
    found = [c for c in credits.non_sales if c.statement_line_id == "TEST-UNKNOWN"]
    assert [(c.kind, c.needs_verification) for c in found] == [(CreditKind.UNKNOWN_ORIGIN, True)]
    assert tie_failures(scope, run, P) == []


def test_the_credit_list_is_in_booking_date_order() -> None:
    from mra.core.period_revenue import bank_credits

    for merchant in MERCHANTS:
        listed = bank_credits(mini_scope(merchant), mini_run(merchant)).non_sales
        keys = [(c.booking_date, c.statement_line_id) for c in listed]
        assert keys == sorted(keys)


def test_the_result_is_read_only() -> None:
    from mra.core.period_revenue import period_revenue

    result = period_revenue(mini_scope("MCH-A"), mini_run("MCH-A"), P)
    assert isinstance(result.by_channel, MappingProxyType)
    assert isinstance(result.total.lines, MappingProxyType)


def test_the_mini_set_leaves_nothing_unreconciled_between_bank_and_orders() -> None:
    from mra.core.period_revenue import CreditToReceived, bank_credits

    for merchant in MERCHANTS:
        lines = bank_credits(mini_scope(merchant), mini_run(merchant)).reconciling
        assert isinstance(lines, MappingProxyType)
        assert lines[CreditToReceived.NOT_RECONCILED_BY_LINE] == 0, merchant


def test_cash_taken_at_the_counter_is_a_reconciling_line() -> None:
    from mra.core.period_revenue import CreditToReceived, bank_credits

    for merchant in MERCHANTS:
        run = mini_run(merchant)
        cash = sum(
            a.money_received_vnd or 0
            for order_id, a in run.assessments.items()
            if run.evidence[order_id].is_cash
        )
        lines = bank_credits(mini_scope(merchant), run).reconciling
        assert lines[CreditToReceived.CASH_AT_COUNTER] == cash
