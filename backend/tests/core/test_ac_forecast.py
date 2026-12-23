"""AC-5, AC-6 and AC-8: the forecast, on hand-built records and on the data package."""

import csv
from collections.abc import Mapping
from datetime import date, datetime
from pathlib import Path
from types import MappingProxyType
from typing import Any

import pytest

from mra.core.forecast import BlankReason, Forecast, Label, forecast_order, forecast_scope
from mra.core.loader import load_dataset
from mra.core.match import match_scope
from mra.core.params import DEFAULT_PARAMS
from mra.core.records import (
    PACKAGE_TZ,
    ContractId,
    ContractRow,
    Merchant,
    MerchantId,
    Order,
    OrderId,
    Payment,
    PaymentId,
    Reference,
)
from mra.core.scope import MerchantScope

MID = MerchantId("M-1")


def at(y: int, m: int, d: int, h: int = 10, mi: int = 0) -> datetime:
    return datetime(y, m, d, h, mi, tzinfo=PACKAGE_TZ)


def make_order(order_id: str, ref: str, **overrides: Any) -> Order:
    values: dict[str, Any] = {
        "order_id": OrderId(order_id),
        "merchant_id": MID,
        "channel_code": "WEB",
        "channel_order_ref_raw": ref,
        "channel_order_ref": ref,
        "order_time": at(2026, 9, 7, 10),
        "fulfillment_status": "delivered",
        "promise_deliver_by": None,
        "delivered_at": None,
        "cancelled_at": None,
        "oms_payment_status": "paid",
        "oms_settlement_status": "settled",
        "oms_paid_amount_vnd": 0,
        "currency": "VND",
        "gmv_vnd": 100_000,
        "discount_merchant_vnd": 0,
        "discount_platform_vnd": 0,
        "shipping_customer_vnd": 0,
        "shipping_merchant_vnd": 0,
        "seller_basis_vnd": 100_000,
        "customer_payable_vnd": 100_000,
        "vat_rate_bps": 0,
        "vat_base_vnd": 0,
        "vat_amount_vnd": 0,
        "einvoice_status": "none",
        "einvoice_form": None,
        "einvoice_series": None,
        "einvoice_number": None,
        "einvoice_issued_at": None,
        "ship_city": "X",
    }
    values.update(overrides)
    return Order(**values)


def make_payment(
    payment_id: str, order_id: str, ref: str, status: str = "success", **overrides: Any
) -> Payment:
    values: dict[str, Any] = {
        "payment_id": PaymentId(payment_id),
        "merchant_id": MID,
        "order_id": OrderId(order_id),
        "channel_code": "WEB",
        "provider_code": "PAYX",
        "method_code": "GATE",
        "provider_txn_id": None,
        "provider_order_ref_raw": ref,
        "provider_order_ref": ref,
        "initiated_at": at(2026, 9, 7, 10, 0),
        "completed_at": at(2026, 9, 7, 10, 1),
        "status": status,
        "amount_vnd": 100_000,
        "fee_vnd": 0,
        "net_vnd": 100_000,
        "failure_reason": None,
    }
    values.update(overrides)
    return Payment(**values)


def make_contract(contract_id: str = "C-1", **overrides: Any) -> ContractRow:
    values: dict[str, Any] = {
        "contract_id": ContractId(contract_id),
        "merchant_id": MID,
        "rail_code": "RAIL",
        "provider_code": "PAYX",
        "method_code": "GATE",
        "effective_from": date(2026, 1, 1),
        "effective_to": None,
        "percent_bps": 0,
        "fixed_fee_vnd": 0,
        "commission_bps": 0,
        "payment_fee_bps": 0,
        "withholding_bps": 0,
        "sla_business_days": 1,
        "cutoff_hour": 17,
    }
    values.update(overrides)
    return ContractRow(**values)


def make_scope(
    orders: list[Order], payments: list[Payment], contracts: list[ContractRow]
) -> MerchantScope:
    merchant = Merchant(
        merchant_id=MID,
        trade_name="T",
        business_type="B",
        industry_code="I",
        industry_name="I",
        city="C",
        district="D",
        vat_registered=False,
        size_band="S",
        bank_name="BANK",
        onboarded_date=date(2026, 1, 1),
        channels=("WEB",),
    )
    return MerchantScope(
        merchant=merchant,
        orders=MappingProxyType({o.order_id: o for o in orders}),
        payments=tuple(payments),
        settlements=MappingProxyType({}),
        settlement_lines=(),
        bank_lines=(),
        journal=(),
        receivables=MappingProxyType({}),
        shipments=MappingProxyType({}),
        refunds=(),
        cash_days=(),
        contracts=tuple(contracts),
        reference=Reference(sla_policies=(), root_causes=(), accounts=()),
    )


def run(
    order: Order,
    payments: list[Payment],
    contracts: list[ContractRow],
    others: list[Order] | None = None,
) -> Forecast:
    scope = make_scope([order, *(others or [])], payments, contracts)
    return forecast_order(scope, order.order_id, match_scope(scope), DEFAULT_PARAMS)


# --- AC-5, hand-built: the two worked examples through the whole forecast ---


def test_ac5_marketplace_worked_example_net_and_date() -> None:
    order = make_order(
        "O-1",
        "R-1",
        channel_code="SHOPEE",
        gmv_vnd=304_000,
        discount_platform_vnd=30_000,
        seller_basis_vnd=304_000,
        customer_payable_vnd=274_000,
    )
    pay = make_payment("P-1", "O-1", "R-1", provider_code="SHOPEE", method_code="ESCROW")
    contract = make_contract(
        provider_code="SHOPEE",
        method_code="ESCROW",
        payment_fee_bps=150,
        commission_bps=850,
        sla_business_days=5,
    )
    f = run(order, [pay], [contract])
    assert f.contractual_net_vnd == 304_050
    assert f.expected_payout_date == date(2026, 9, 14)
    assert f.reason is None
    assert f.capture_payment_id == "P-1"
    assert f.fees is not None
    assert f.fees.processing_fee_vnd == 4_110
    assert f.fees.commission_vnd == 25_840


def test_ac5_cod_worked_example_net_and_date_from_order_time() -> None:
    order = make_order(
        "O-1",
        "R-1",
        channel_code="WEB",
        order_time=at(2026, 9, 7, 10),
        gmv_vnd=387_000,
        discount_merchant_vnd=31_000,
        shipping_customer_vnd=35_000,
        seller_basis_vnd=356_000,
        customer_payable_vnd=391_000,
    )
    pay = make_payment(
        "P-1",
        "O-1",
        "R-1",
        status="collected_by_carrier",
        provider_code="GHN",
        method_code="COD",
        initiated_at=at(2026, 9, 14, 11),
        completed_at=None,
    )
    contract = make_contract(
        provider_code="GHN",
        method_code="COD",
        percent_bps=150,
        fixed_fee_vnd=11_000,
        sla_business_days=7,
    )
    f = run(order, [pay], [contract])
    assert f.contractual_net_vnd == 374_135
    assert f.expected_payout_date == date(2026, 9, 16)


def test_ac5_cod_clock_is_the_order_time_after_cutoff() -> None:
    order = make_order("O-1", "R-1", order_time=at(2026, 9, 4, 18, 0))
    pay = make_payment(
        "P-1",
        "O-1",
        "R-1",
        status="collected_by_carrier",
        provider_code="GHN",
        method_code="COD",
        initiated_at=at(2026, 9, 14, 9),
        completed_at=None,
    )
    contract = make_contract(provider_code="GHN", method_code="COD", sla_business_days=7)
    f = run(order, [pay], [contract])
    # Friday 18:00 is after the 17:00 cut-off: base Monday 7 September, plus 7 business days.
    assert f.expected_payout_date == date(2026, 9, 16)


# --- AC-5, hand-built: what is a capture ---------------------------------------------------------


@pytest.mark.parametrize("status", ["partial", "held", "pending", "failed"])
def test_ac5_a_payment_that_is_not_a_capture_gives_no_net_and_no_date(status: str) -> None:
    order = make_order("O-1", "R-1")
    pay = make_payment("P-1", "O-1", "R-1", status=status)
    f = run(order, [pay], [make_contract()])
    assert f.contractual_net_vnd is None
    assert f.expected_payout_date is None
    assert f.capture_payment_id is None
    assert f.reason is not None


def test_ac5_order_without_any_payment_has_reason_no_payment() -> None:
    f = run(make_order("O-1", "R-1"), [], [make_contract()])
    assert f.contractual_net_vnd is None
    assert f.expected_payout_date is None
    assert f.reason == BlankReason.NO_PAYMENT


def test_ac5_a_forecast_with_a_net_has_no_blank_reason() -> None:
    order = make_order("O-1", "R-1")
    ok = run(order, [make_payment("P-1", "O-1", "R-1")], [make_contract()])
    assert ok.contractual_net_vnd is not None
    assert ok.reason is None


def test_ac5_earliest_capture_is_used_whatever_the_row_order() -> None:
    order = make_order("O-1", "R-1")
    late = make_payment(
        "P-LATE", "O-1", "R-1", initiated_at=at(2026, 9, 8, 10), completed_at=at(2026, 9, 8, 10, 1)
    )
    early = make_payment("P-EARLY", "O-1", "R-1")
    f = run(order, [late, early], [make_contract()])
    assert f.capture_payment_id == "P-EARLY"
    assert f.expected_payout_date == date(2026, 9, 8)


def test_ac5_a_failed_payment_before_a_success_is_skipped() -> None:
    order = make_order("O-1", "R-1")
    failed = make_payment(
        "P-FAIL",
        "O-1",
        "R-1",
        status="failed",
        initiated_at=at(2026, 9, 7, 9),
        completed_at=at(2026, 9, 7, 9, 1),
    )
    ok = make_payment(
        "P-OK", "O-1", "R-1", initiated_at=at(2026, 9, 7, 11), completed_at=at(2026, 9, 7, 11, 1)
    )
    f = run(order, [failed, ok], [make_contract()])
    assert f.capture_payment_id == "P-OK"


def test_ac5_clock_falls_back_to_initiation_time_when_completion_is_missing() -> None:
    order = make_order("O-1", "R-1")
    pay = make_payment("P-1", "O-1", "R-1", initiated_at=at(2026, 9, 7, 10), completed_at=None)
    f = run(order, [pay], [make_contract()])
    assert f.expected_payout_date == date(2026, 9, 8)


def test_ac5_cutoff_hour_comes_from_the_contract_row() -> None:
    order = make_order("O-1", "R-1")
    pay = make_payment("P-1", "O-1", "R-1", completed_at=at(2026, 9, 7, 15, 30))
    after = run(order, [pay], [make_contract(cutoff_hour=15)])
    before = run(order, [pay], [make_contract(cutoff_hour=17)])
    assert after.expected_payout_date == date(2026, 9, 9)
    assert before.expected_payout_date == date(2026, 9, 8)


# --- AC-5, hand-built: links and contract rows ---------------------------------------------------


def test_ac5_payment_follows_the_gateway_reference_not_the_oms_link() -> None:
    order_a = make_order("O-A", "REF-A")
    order_b = make_order("O-B", "REF-B")
    # The OMS links the payment to O-A; its gateway reference is that of O-B.
    pay = make_payment("P-1", "O-A", "REF-B")
    scope = make_scope([order_a, order_b], [pay], [make_contract()])
    links = match_scope(scope)
    assert [p.payment_id for p in links.payments_by_order.get(order_b.order_id, ())] == ["P-1"]
    assert not links.payments_by_order.get(order_a.order_id)
    by_id = {f.order_id: f for f in forecast_scope(scope, links, DEFAULT_PARAMS)}
    assert by_id[OrderId("O-B")].contractual_net_vnd is not None
    assert by_id[OrderId("O-A")].contractual_net_vnd is None
    assert by_id[OrderId("O-A")].reason == BlankReason.NO_PAYMENT


def test_ac5_contract_row_in_force_on_the_transaction_date_is_used() -> None:
    old = make_contract("C-OLD", percent_bps=110, effective_to=date(2026, 10, 14))
    new = make_contract("C-NEW", percent_bps=150, effective_from=date(2026, 10, 15))
    order = make_order("O-1", "R-1", order_time=at(2026, 10, 14, 9, 59))
    last_old_day = make_payment(
        "P-1", "O-1", "R-1", initiated_at=at(2026, 10, 14, 10), completed_at=at(2026, 10, 14, 10, 1)
    )
    f_old = run(order, [last_old_day], [old, new])
    assert f_old.contractual_net_vnd == 100_000 - 1_100
    assert f_old.contract_id == "C-OLD"
    order2 = make_order("O-2", "R-2", order_time=at(2026, 10, 15, 9, 59))
    first_new_day = make_payment(
        "P-2", "O-2", "R-2", initiated_at=at(2026, 10, 15, 10), completed_at=at(2026, 10, 15, 10, 1)
    )
    f_new = run(order2, [first_new_day], [old, new])
    assert f_new.contractual_net_vnd == 100_000 - 1_500
    assert f_new.contract_id == "C-NEW"


def test_ac5_forecast_scope_returns_one_forecast_per_order() -> None:
    orders = [make_order("O-1", "R-1"), make_order("O-2", "R-2"), make_order("O-3", "R-3")]
    pays = [make_payment("P-1", "O-1", "R-1")]
    scope = make_scope(orders, pays, [make_contract()])
    result = forecast_scope(scope, match_scope(scope), DEFAULT_PARAMS)
    assert sorted(f.order_id for f in result) == ["O-1", "O-2", "O-3"]


# --- AC-5, AC-6, AC-8 on the data package -------------------------------------------------------


@pytest.fixture(scope="module")
def forecasts(data_root: Path) -> Mapping[OrderId, Forecast]:
    dataset = load_dataset(data_root)
    result: dict[OrderId, Forecast] = {}
    for merchant_id in dataset.merchant_ids():
        scope = dataset.scope(merchant_id)
        for f in forecast_scope(scope, match_scope(scope), DEFAULT_PARAMS):
            result[f.order_id] = f
    return result


def read_practice(data_root: Path) -> dict[str, tuple[int | None, date | None]]:
    path = data_root / "practice_set" / "practice_t2_payouts.csv"
    rows: dict[str, tuple[int | None, date | None]] = {}
    with path.open(encoding="utf-8-sig", newline="") as handle:
        for row in csv.DictReader(handle):
            net = int(row["contractual_net_vnd"]) if row["contractual_net_vnd"] else None
            day = (
                date.fromisoformat(row["expected_payout_date"])
                if row["expected_payout_date"]
                else None
            )
            rows[row["order_id"]] = (net, day)
    return rows


@pytest.mark.data
def test_ac5_every_order_has_exactly_one_forecast(forecasts: Mapping[OrderId, Forecast]) -> None:
    assert len(forecasts) == 2_400


@pytest.mark.data
@pytest.mark.parametrize("order_id", ["ORD-00465", "ORD-00873", "ORD-01488"])
def test_ac5_orders_with_two_captures_keep_the_practice_values(
    data_root: Path, forecasts: Mapping[OrderId, Forecast], order_id: str
) -> None:
    net, day = read_practice(data_root)[order_id]
    f = forecasts[OrderId(order_id)]
    assert f.contractual_net_vnd == net
    assert f.expected_payout_date == day
    assert net is not None


@pytest.mark.data
@pytest.mark.parametrize("order_id", ["ORD-00409", "ORD-01483"])
def test_ac5_orders_linked_to_another_order_in_the_oms_follow_the_gateway_reference(
    forecasts: Mapping[OrderId, Forecast], order_id: str
) -> None:
    f = forecasts[OrderId(order_id)]
    assert f.contractual_net_vnd is not None
    assert f.expected_payout_date is not None
    assert f.capture_payment_id is not None


@pytest.mark.data
@pytest.mark.parametrize("order_id", ["ORD-00223", "ORD-01267", "ORD-01475", "ORD-02156"])
def test_ac5_orders_with_undetermined_card_rail_carry_the_label(
    forecasts: Mapping[OrderId, Forecast], order_id: str
) -> None:
    f = forecasts[OrderId(order_id)]
    assert Label.ASSUMED_CARD_RAIL in f.labels
    assert f.contractual_net_vnd is not None
    assert f.expected_payout_date is not None


@pytest.mark.data
def test_ac5_only_those_four_orders_carry_the_label(
    forecasts: Mapping[OrderId, Forecast],
) -> None:
    labelled = sorted(f.order_id for f in forecasts.values() if Label.ASSUMED_CARD_RAIL in f.labels)
    assert labelled == ["ORD-00223", "ORD-01267", "ORD-01475", "ORD-02156"]


@pytest.mark.data
def test_ac5_order_without_capture_has_no_net_no_date_and_a_reason(
    forecasts: Mapping[OrderId, Forecast],
) -> None:
    blanks = [f for f in forecasts.values() if f.contractual_net_vnd is None]
    assert blanks
    for f in blanks:
        assert f.expected_payout_date is None
        assert f.capture_payment_id is None
        assert f.reason is not None
        assert f.reason in set(BlankReason)


@pytest.mark.data
def test_ac5_orders_with_a_net_have_a_capture_and_no_reason(
    forecasts: Mapping[OrderId, Forecast],
) -> None:
    for f in forecasts.values():
        if f.contractual_net_vnd is not None:
            assert f.capture_payment_id is not None
            assert f.reason is None
            assert f.expected_payout_date is not None


@pytest.mark.data
def test_ac5_money_in_the_forecast_is_int(forecasts: Mapping[OrderId, Forecast]) -> None:
    for f in forecasts.values():
        if f.contractual_net_vnd is not None:
            assert type(f.contractual_net_vnd) is int


@pytest.mark.data
def test_ac6_forecast_equals_the_practice_set_on_net_and_date(
    data_root: Path, forecasts: Mapping[OrderId, Forecast]
) -> None:
    practice = read_practice(data_root)
    assert len(practice) == 50
    net_ok = date_ok = 0
    for order_id, (net, day) in practice.items():
        f = forecasts[OrderId(order_id)]
        got_net = None if Label.ASSUMED_CARD_RAIL in f.labels else f.contractual_net_vnd
        net_ok += got_net == net
        date_ok += f.expected_payout_date == day
    assert (net_ok, date_ok) == (50, 50)


@pytest.mark.data
@pytest.mark.parametrize(
    ("order_id", "net", "day"),
    [
        ("ORD-00047", 418_460, date(2026, 9, 14)),
        ("ORD-02186", 120_990, date(2026, 12, 2)),
        ("ORD-00373", 922_807, date(2026, 9, 15)),
        ("ORD-02095", 1_652_830, date(2026, 11, 18)),
    ],
)
def test_ac8_known_orders(
    forecasts: Mapping[OrderId, Forecast], order_id: str, net: int, day: date
) -> None:
    f = forecasts[OrderId(order_id)]
    assert f.contractual_net_vnd == net
    assert f.expected_payout_date == day


@pytest.mark.data
def test_ac8_82_orders_have_no_contractual_net(forecasts: Mapping[OrderId, Forecast]) -> None:
    assert sum(1 for f in forecasts.values() if f.contractual_net_vnd is None) == 82
