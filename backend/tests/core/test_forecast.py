"""Forecast behaviour the acceptance tests leave open, on hand-built records."""

from dataclasses import replace
from datetime import date

import pytest

from mra.core.forecast import BlankReason, Forecast, Label, forecast_order
from mra.core.match import match_scope
from mra.core.params import DEFAULT_PARAMS
from mra.core.records import (
    ContractRow,
    MerchantId,
    Order,
    OrderId,
    Payment,
    SettlementId,
    SettlementLine,
    SettlementLineId,
)
from tests.core.test_ac_forecast import at, make_contract, make_order, make_payment, make_scope


def run(
    order: Order,
    payments: list[Payment],
    contracts: list[ContractRow],
    lines: list[SettlementLine] | None = None,
) -> Forecast:
    scope = replace(make_scope([order], payments, contracts), settlement_lines=tuple(lines or ()))
    return forecast_order(scope, order.order_id, match_scope(scope), DEFAULT_PARAMS)


def test_cod_payment_not_yet_collected_is_awaiting_delivery() -> None:
    pay = make_payment("P-1", "O-1", "R-1", status="pending", method_code="COD")
    f = run(make_order("O-1", "R-1"), [pay], [make_contract(method_code="COD")])
    assert f.reason == BlankReason.AWAITING_DELIVERY


def test_non_cod_payment_that_is_not_a_capture_is_no_capture() -> None:
    pay = make_payment("P-1", "O-1", "R-1", status="held")
    f = run(make_order("O-1", "R-1"), [pay], [make_contract()])
    assert f.reason == BlankReason.NO_CAPTURE


def test_collected_by_carrier_is_not_a_capture_for_a_non_cod_method() -> None:
    pay = make_payment("P-1", "O-1", "R-1", status="collected_by_carrier")
    f = run(make_order("O-1", "R-1"), [pay], [make_contract()])
    assert f.reason == BlankReason.NO_CAPTURE


def test_two_captures_at_the_same_time_with_the_same_result_give_a_figure() -> None:
    a = make_payment("P-A", "O-1", "R-1")
    b = make_payment("P-B", "O-1", "R-1")
    f = run(make_order("O-1", "R-1"), [a, b], [make_contract()])
    assert f.contractual_net_vnd == 100_000
    assert f.reason is None


def test_two_captures_at_the_same_time_with_different_results_are_a_tie() -> None:
    a = make_payment("P-A", "O-1", "R-1", provider_code="PAYX")
    b = make_payment("P-B", "O-1", "R-1", provider_code="PAYY")
    contracts = [
        make_contract(provider_code="PAYX"),
        make_contract("C-2", provider_code="PAYY", percent_bps=100),
    ]
    f = run(make_order("O-1", "R-1"), [a, b], contracts)
    assert f.reason == BlankReason.CAPTURE_TIE
    assert f.contractual_net_vnd is None
    assert f.expected_payout_date is None


def test_inside_window_and_grace_end() -> None:
    order = make_order("O-1", "R-1")
    inside = make_payment("P-1", "O-1", "R-1", completed_at=at(2026, 11, 30, 10))
    f = run(order, [inside], [make_contract()])
    assert f.expected_payout_date == date(2026, 12, 1)
    assert f.grace_ends == date(2026, 12, 2)
    assert f.inside_window is True
    late = make_payment("P-2", "O-1", "R-1", completed_at=at(2026, 11, 27, 10))
    g = run(order, [late], [make_contract()])
    assert g.expected_payout_date == date(2026, 11, 30)
    assert g.inside_window is False


def card_rows() -> list[ContractRow]:
    return [
        make_contract("C-DOM", rail_code="CARD_DOM", percent_bps=100),
        make_contract("C-INT", rail_code="CARD_INT", percent_bps=300),
    ]


def test_two_rows_in_force_the_row_matching_the_charged_fee_wins() -> None:
    pay = make_payment("P-1", "O-1", "R-1", fee_vnd=3_000)
    f = run(make_order("O-1", "R-1"), [pay], card_rows())
    assert f.contract_id == "C-INT"
    assert f.labels == ()


def test_two_rows_in_force_the_payout_line_fee_also_counts() -> None:
    pay = make_payment("P-1", "O-1", "R-1", fee_vnd=7, provider_txn_id="T-1")
    line = SettlementLine(
        line_id=SettlementLineId("L-1"),
        settlement_id=SettlementId("S-1"),
        merchant_id=pay.merchant_id,
        provider_code="PAYX",
        channel_order_ref_raw=None,
        channel_order_ref=None,
        provider_txn_id="T-1",
        line_type="payment_fee",
        amount_vnd=-3_000,
    )
    f = run(make_order("O-1", "R-1"), [pay], card_rows(), [line])
    assert f.contract_id == "C-INT"


def test_two_rows_in_force_no_match_falls_back_to_domestic_with_the_label() -> None:
    pay = make_payment("P-1", "O-1", "R-1", fee_vnd=5)
    f = run(make_order("O-1", "R-1"), [pay], card_rows())
    assert f.contract_id == "C-DOM"
    assert f.labels == (Label.ASSUMED_CARD_RAIL,)
    assert f.contractual_net_vnd == 100_000 - 1_000


def test_escrow_payment_fee_is_not_a_charged_fee() -> None:
    pay = make_payment("P-1", "O-1", "R-1", method_code="ESCROW", fee_vnd=3_000)
    rows = [replace(row, method_code="ESCROW") for row in card_rows()]
    f = run(make_order("O-1", "R-1"), [pay], rows)
    assert f.labels == (Label.ASSUMED_CARD_RAIL,)


def test_no_contract_in_force_blanks_that_order_only() -> None:
    pay = make_payment("P-1", "O-1", "R-1")
    f = run(make_order("O-1", "R-1"), [pay], [])
    assert f.reason == BlankReason.NO_CONTRACT
    assert f.contractual_net_vnd is None
    assert f.expected_payout_date is None


def test_a_contract_row_for_another_method_of_the_provider_is_not_in_force() -> None:
    pay = make_payment("P-1", "O-1", "R-1", method_code="GATE")
    f = run(make_order("O-1", "R-1"), [pay], [make_contract(method_code="OTHER")])
    assert f.reason == BlankReason.NO_CONTRACT


def test_a_contract_row_of_another_merchant_is_not_in_force() -> None:
    pay = make_payment("P-1", "O-1", "R-1")
    f = run(make_order("O-1", "R-1"), [pay], [make_contract(merchant_id=MerchantId("M-2"))])
    assert f.reason == BlankReason.NO_CONTRACT


def test_two_rows_in_force_that_are_not_a_card_pair_give_no_figure() -> None:
    pay = make_payment("P-1", "O-1", "R-1", fee_vnd=1_000)
    rows = [
        make_contract("C-A", rail_code="A", percent_bps=100),
        make_contract("C-B", rail_code="B", percent_bps=300),
    ]
    f = run(make_order("O-1", "R-1"), [pay], rows)
    assert f.reason == BlankReason.CONTRACT_OVERLAP
    assert f.contractual_net_vnd is None
    assert f.labels == ()


def test_three_rows_in_force_give_no_figure() -> None:
    pay = make_payment("P-1", "O-1", "R-1")
    rows = [*card_rows(), make_contract("C-X", rail_code="X")]
    f = run(make_order("O-1", "R-1"), [pay], rows)
    assert f.reason == BlankReason.CONTRACT_OVERLAP


def test_both_card_rows_matching_the_charged_fee_fall_back_to_domestic_with_the_label() -> None:
    rows = [
        make_contract("C-DOM", rail_code="CARD_DOM", percent_bps=100),
        make_contract("C-INT", rail_code="CARD_INT", percent_bps=100),
    ]
    pay = make_payment("P-1", "O-1", "R-1", fee_vnd=1_000)
    for ordered in (rows, rows[::-1]):
        f = run(make_order("O-1", "R-1"), [pay], ordered)
        assert f.contract_id == "C-DOM"
        assert f.labels == (Label.ASSUMED_CARD_RAIL,)


def test_tied_captures_that_price_the_same_name_no_capture_payment() -> None:
    a = make_payment("P-A", "O-1", "R-1")
    b = make_payment("P-B", "O-1", "R-1")
    f = run(make_order("O-1", "R-1"), [a, b], [make_contract()])
    assert f.contractual_net_vnd == 100_000
    assert f.capture_payment_id is None


def test_a_failed_cod_payment_is_no_capture_not_awaiting_delivery() -> None:
    pay = make_payment("P-1", "O-1", "R-1", status="failed", method_code="COD")
    f = run(make_order("O-1", "R-1"), [pay], [make_contract(method_code="COD")])
    assert f.reason == BlankReason.NO_CAPTURE


def test_unknown_order_id_is_not_found() -> None:
    scope = make_scope([make_order("O-1", "R-1")], [], [make_contract()])
    with pytest.raises(KeyError):
        forecast_order(scope, OrderId("nope"), match_scope(scope), DEFAULT_PARAMS)


def test_orders_that_share_a_reference_have_no_figure_and_say_why() -> None:
    first = make_order("O-1", "DUPREF")
    second = make_order("O-2", "DUPREF")
    pay = make_payment("P-1", "O-1", "DUPREF")
    scope = make_scope([first, second], [pay], [make_contract()])
    links = match_scope(scope)
    for order in (first, second):
        f = forecast_order(scope, order.order_id, links, DEFAULT_PARAMS)
        assert f.reason == BlankReason.SHARED_REFERENCE
        assert f.contractual_net_vnd is None
    other = make_order("O-3", "R-3")
    scope = make_scope(
        [first, second, other], [pay, make_payment("P-3", "O-3", "R-3")], [make_contract()]
    )
    ok = forecast_order(scope, other.order_id, match_scope(scope), DEFAULT_PARAMS)
    assert ok.contractual_net_vnd is not None


def test_an_order_and_a_payment_with_blank_references_give_no_payment() -> None:
    order = make_order("O-1", "")
    f = run(order, [make_payment("P-1", "O-1", "")], [make_contract()])
    assert f.reason == BlankReason.NO_PAYMENT
    assert f.contractual_net_vnd is None


def test_orders_with_blank_references_are_not_shared_reference() -> None:
    first = make_order("O-1", "")
    second = make_order("O-2", "")
    scope = make_scope([first, second], [], [make_contract()])
    links = match_scope(scope)
    for order in (first, second):
        f = forecast_order(scope, order.order_id, links, DEFAULT_PARAMS)
        assert f.reason == BlankReason.NO_PAYMENT
