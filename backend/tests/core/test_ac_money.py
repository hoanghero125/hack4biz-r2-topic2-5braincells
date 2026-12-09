"""AC-4 (and AC-9): whole-VND arithmetic and the fee formulas. No data needed."""

import ast
from datetime import date, datetime
from pathlib import Path
from typing import Any

import pytest

from mra.core.forecast import FeeBreakdown, price_under_contract
from mra.core.money import pct
from mra.core.records import PACKAGE_TZ, ContractId, ContractRow, MerchantId, Order, OrderId

CORE_DIR = Path(__file__).resolve().parents[2] / "src" / "mra" / "core"


def make_order(**overrides: Any) -> Order:
    values: dict[str, Any] = {
        "order_id": OrderId("O-1"),
        "merchant_id": MerchantId("M-1"),
        "channel_code": "WEB",
        "channel_order_ref_raw": "REF-1",
        "channel_order_ref": "REF-1",
        "order_time": datetime(2026, 9, 7, 10, 0, tzinfo=PACKAGE_TZ),
        "fulfillment_status": "delivered",
        "promise_deliver_by": None,
        "delivered_at": None,
        "cancelled_at": None,
        "oms_payment_status": "paid",
        "oms_settlement_status": "settled",
        "oms_paid_amount_vnd": 0,
        "currency": "VND",
        "gmv_vnd": 0,
        "discount_merchant_vnd": 0,
        "discount_platform_vnd": 0,
        "shipping_customer_vnd": 0,
        "shipping_merchant_vnd": 0,
        "seller_basis_vnd": 0,
        "customer_payable_vnd": 0,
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


def make_row(**overrides: Any) -> ContractRow:
    values: dict[str, Any] = {
        "contract_id": ContractId("C-1"),
        "merchant_id": MerchantId("M-1"),
        "rail_code": "R",
        "provider_code": "P",
        "method_code": "M",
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


# --- pct -------------------------------------------------------------------------------------


def test_ac4_pct_exact_half_rounds_up() -> None:
    assert pct(100, 50) == 1  # 0.5
    assert pct(300, 50) == 2  # 1.5


def test_ac4_pct_below_half_rounds_down() -> None:
    assert pct(99, 50) == 0  # 0.495
    assert pct(250, 50) == 1  # 1.25


def test_ac4_pct_above_half_rounds_up() -> None:
    assert pct(101, 50) == 1  # 0.505


def test_ac4_pct_zero_amount_and_zero_rate() -> None:
    assert pct(0, 150) == 0
    assert pct(274_000, 0) == 0


def test_ac4_pct_exact_results_from_the_worked_examples() -> None:
    assert pct(274_000, 150) == 4_110
    assert pct(304_000, 850) == 25_840
    assert pct(391_000, 150) == 5_865


def test_ac4_pct_returns_int() -> None:
    for amount, bps in [(0, 0), (100, 50), (274_000, 150), (1_652_830, 275)]:
        assert type(pct(amount, bps)) is int


# --- price_under_contract: the two worked examples ----------------------------------------------


def shopee_order() -> Order:
    return make_order(
        gmv_vnd=304_000,
        discount_platform_vnd=30_000,
        seller_basis_vnd=304_000,
        customer_payable_vnd=274_000,
    )


def cod_order() -> Order:
    return make_order(
        gmv_vnd=387_000,
        discount_merchant_vnd=31_000,
        shipping_customer_vnd=35_000,
        seller_basis_vnd=356_000,
        customer_payable_vnd=391_000,
    )


def test_ac4_marketplace_example_fees() -> None:
    row = make_row(payment_fee_bps=150, commission_bps=850)
    fees = price_under_contract(shopee_order(), row)
    assert fees == FeeBreakdown(
        processing_fee_vnd=4_110, commission_vnd=25_840, payout_deduction_vnd=0
    )


def test_ac4_marketplace_example_net_is_304050() -> None:
    order = shopee_order()
    fees = price_under_contract(order, make_row(payment_fee_bps=150, commission_bps=850))
    net = (
        order.seller_basis_vnd
        + order.discount_platform_vnd
        + order.shipping_customer_vnd
        - fees.processing_fee_vnd
        - fees.commission_vnd
        - fees.payout_deduction_vnd
        - order.shipping_merchant_vnd
    )
    assert net == 304_050


def test_ac4_cod_example_fees() -> None:
    row = make_row(percent_bps=150, fixed_fee_vnd=11_000)
    fees = price_under_contract(cod_order(), row)
    assert fees == FeeBreakdown(processing_fee_vnd=16_865, commission_vnd=0, payout_deduction_vnd=0)


def test_ac4_cod_example_net_is_374135() -> None:
    order = cod_order()
    fees = price_under_contract(order, make_row(percent_bps=150, fixed_fee_vnd=11_000))
    net = (
        order.seller_basis_vnd
        + order.discount_platform_vnd
        + order.shipping_customer_vnd
        - fees.processing_fee_vnd
        - fees.commission_vnd
        - fees.payout_deduction_vnd
        - order.shipping_merchant_vnd
    )
    assert net == 374_135


def test_ac4_processing_fee_on_payable_commission_and_deduction_on_seller_basis() -> None:
    # Seller basis 180,000 differs from customer payable 175,000.
    order = make_order(
        gmv_vnd=200_000,
        discount_merchant_vnd=20_000,
        discount_platform_vnd=10_000,
        shipping_customer_vnd=5_000,
        seller_basis_vnd=180_000,
        customer_payable_vnd=175_000,
    )
    row = make_row(
        percent_bps=200,
        payment_fee_bps=100,
        fixed_fee_vnd=1_000,
        commission_bps=500,
        withholding_bps=150,
    )
    fees = price_under_contract(order, row)
    assert fees.processing_fee_vnd == 3_500 + 1_750 + 1_000
    assert fees.commission_vnd == 9_000
    assert fees.payout_deduction_vnd == 2_700


def test_ac4_fee_amounts_are_int() -> None:
    row = make_row(percent_bps=200, payment_fee_bps=100, commission_bps=500, withholding_bps=150)
    fees = price_under_contract(shopee_order(), row)
    assert type(fees.processing_fee_vnd) is int
    assert type(fees.commission_vnd) is int
    assert type(fees.payout_deduction_vnd) is int


def test_ac4_processing_fee_uses_the_collected_amount_when_given() -> None:
    order = make_order(seller_basis_vnd=180_000, customer_payable_vnd=175_000)
    row = make_row(percent_bps=200, payment_fee_bps=100, fixed_fee_vnd=1_000, commission_bps=500)
    fees = price_under_contract(order, row, collected_vnd=100_000)
    assert fees.processing_fee_vnd == 2_000 + 1_000 + 1_000
    assert fees.commission_vnd == 9_000


# --- no floating point in the engine -------------------------------------------------------------


def core_sources() -> list[Path]:
    return sorted(CORE_DIR.rglob("*.py"))


def test_ac4_core_directory_is_found() -> None:
    assert len(core_sources()) >= 8


@pytest.mark.parametrize("path", core_sources(), ids=lambda p: p.name)
def test_ac4_core_has_no_float_literal_division_float_or_round(path: Path) -> None:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    problems: list[str] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Constant) and isinstance(node.value, float):
            problems.append(f"float literal at line {node.lineno}")
        if isinstance(node, ast.BinOp | ast.AugAssign) and isinstance(node.op, ast.Div):
            problems.append(f"true division at line {node.lineno}")
        if (
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Name)
            and node.func.id in {"float", "round"}
        ):
            problems.append(f"{node.func.id}() call at line {node.lineno}")
    assert problems == []
