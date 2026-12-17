"""The comparisons of one order are computed in the core (design 2.3): what the order received
against what it should have, the fee charged against the contract fee, the sale line against the
customer's payable, and each booked deduction against the same deduction on the payout. Every
difference is `None` exactly when one of its two sides is, never a zero standing in for a missing
figure.

The criteria are in `ACCEPTANCE_AGENT.md` in this folder."""

import ast
from dataclasses import fields, replace
from pathlib import Path
from types import MappingProxyType

from mra.core.classify import COMMISSION_LINE, SALE_LINE, WITHHOLDING_LINE
from mra.core.comparisons import BookedAgainstPayout, OrderComparisons, order_comparisons
from mra.core.evidence import OrderEvidence
from mra.core.forecast import PAYMENT_FEE_LINE
from mra.core.params import DEFAULT_PARAMS
from mra.core.pipeline import run_merchant
from mra.core.records import OrderId
from tests.core.causes_support import EXPECTS, mini_run, scope_of

CORE = Path(__file__).resolve().parents[2] / "src" / "mra" / "core"
KINDS = ("payment_fee", "commission", "withholding")


def mini_evidence() -> list[OrderEvidence]:
    return [ev for run in mini_run().merchant_runs.values() for ev in run.evidence.values()]


def evidence_of_tag(tag: str) -> OrderEvidence:
    order_id = OrderId(EXPECTS[tag].order)
    return mini_run().merchant_runs[scope_of(order_id).merchant.merchant_id].evidence[order_id]


def difference(left: int | None, right: int | None) -> int | None:
    return None if left is None or right is None else left - right


def deduction_on_payout(ev: OrderEvidence, line_type: str) -> int | None:
    total = ev.payout_line_totals.get(line_type)
    return None if total is None else -total


def expected_booked(ev: OrderEvidence) -> tuple[BookedAgainstPayout, ...]:
    booked = {
        "payment_fee": ev.booked_fee_vnd,
        "commission": ev.booked_commission_vnd,
        "withholding": ev.booked_withholding_vnd,
    }
    lines = {
        "payment_fee": PAYMENT_FEE_LINE,
        "commission": COMMISSION_LINE,
        "withholding": WITHHOLDING_LINE,
    }
    return tuple(
        BookedAgainstPayout(
            kind=kind,
            booked_vnd=booked[kind],
            on_payout_vnd=deduction_on_payout(ev, lines[kind]),
            difference_vnd=difference(booked[kind], deduction_on_payout(ev, lines[kind])),
        )
        for kind in KINDS
    )


# --- every mini order, field by field -------------------------------------------------------------


def test_ac4_every_field_follows_the_evidence_on_every_mini_order() -> None:
    evidence = mini_evidence()
    assert len(evidence) > 0
    for ev in evidence:
        found = order_comparisons(ev)
        fee = ev.forecast.fees.processing_fee_vnd if ev.forecast.fees is not None else None
        sale = ev.payout_line_totals.get(SALE_LINE)
        assert found == OrderComparisons(
            money_received_vnd=ev.money_received_vnd,
            charged_fee_vnd=ev.charged_fee_vnd,
            contract_fee_vnd=fee,
            charged_minus_contract_fee_vnd=difference(ev.charged_fee_vnd, fee),
            sale_line_vnd=sale,
            customer_payable_vnd=ev.order.customer_payable_vnd,
            sale_line_minus_payable_vnd=difference(sale, ev.order.customer_payable_vnd),
            booked_against_payout=expected_booked(ev),
            delivered_after_promise=ev.delivered_after_promise,
            capture_count=len(ev.captures),
            unrefunded_capture_count=len(ev.unrefunded_captures),
        ), ev.order_id


def test_ac4_the_mini_orders_cover_every_case_of_a_missing_side() -> None:
    """The field-by-field comparison is not vacuous: some order lacks each side, and some order
    has each difference non-zero."""
    found = [order_comparisons(ev) for ev in mini_evidence()]
    assert any(c.charged_fee_vnd is None for c in found)
    assert any(c.contract_fee_vnd is None for c in found)
    assert any(c.charged_minus_contract_fee_vnd is None for c in found)
    assert any(c.charged_minus_contract_fee_vnd not in (None, 0) for c in found)
    assert any(c.sale_line_vnd is None and c.sale_line_minus_payable_vnd is None for c in found)
    assert any(c.sale_line_minus_payable_vnd not in (None, 0) for c in found)
    pairs = [b for c in found for b in c.booked_against_payout]
    assert any(b.on_payout_vnd is None for b in pairs)
    assert any(b.on_payout_vnd is not None and b.difference_vnd not in (None, 0) for b in pairs)
    assert any(c.delivered_after_promise is True for c in found)
    assert any(c.delivered_after_promise is None for c in found)
    assert any(c.capture_count != c.unrefunded_capture_count for c in found)


def test_ac4_each_difference_is_none_exactly_when_an_operand_is() -> None:
    for ev in mini_evidence():
        c = order_comparisons(ev)
        assert (c.charged_minus_contract_fee_vnd is None) == (
            c.charged_fee_vnd is None or c.contract_fee_vnd is None
        )
        assert (c.sale_line_minus_payable_vnd is None) == (c.sale_line_vnd is None)
        for b in c.booked_against_payout:
            assert (b.difference_vnd is None) == (b.booked_vnd is None or b.on_payout_vnd is None)
            if b.difference_vnd is not None:
                assert b.booked_vnd is not None and b.on_payout_vnd is not None
                assert b.difference_vnd == b.booked_vnd - b.on_payout_vnd


def test_ac4_the_booked_comparisons_come_in_the_order_fee_commission_withholding() -> None:
    for ev in mini_evidence():
        kinds = tuple(b.kind for b in order_comparisons(ev).booked_against_payout)
        assert kinds == KINDS


def test_ac4_the_three_line_types_are_the_ones_the_classifier_reads() -> None:
    assert (PAYMENT_FEE_LINE, COMMISSION_LINE, WITHHOLDING_LINE) == KINDS
    assert SALE_LINE == "sale"


# --- three pinned orders --------------------------------------------------------------------------


def test_ac4_a_fee_overcharge_order_shows_the_charged_fee_above_the_contract_fee() -> None:
    """Payout line 9,400 against a contract fee of 4,400 on 500,000; the books carry what was
    charged, so the books and the payout agree and the charge and the contract do not."""
    c = order_comparisons(evidence_of_tag("fee_overcharge"))
    assert c.money_received_vnd == 490_600
    assert c.charged_fee_vnd == 9_400
    assert c.contract_fee_vnd == 4_400
    assert c.charged_minus_contract_fee_vnd == 5_000
    assert c.sale_line_vnd == 500_000
    assert c.customer_payable_vnd == 500_000
    assert c.sale_line_minus_payable_vnd == 0
    assert c.booked_against_payout == (
        BookedAgainstPayout("payment_fee", 9_400, 9_400, 0),
        BookedAgainstPayout("commission", 0, None, None),
        BookedAgainstPayout("withholding", 0, None, None),
    )
    assert (c.capture_count, c.unrefunded_capture_count) == (1, 1)
    assert c.delivered_after_promise is None


def test_ac4_a_commission_not_booked_order_shows_the_deduction_as_a_positive_amount() -> None:
    """Commission 47,500 taken on the payout and never booked: booked 0, on the payout 47,500, so
    the difference is negative."""
    c = order_comparisons(evidence_of_tag("commission_not_accrued"))
    assert c.charged_minus_contract_fee_vnd == 0
    assert c.booked_against_payout == (
        BookedAgainstPayout("payment_fee", 10_000, 10_000, 0),
        BookedAgainstPayout("commission", 0, 47_500, -47_500),
        BookedAgainstPayout("withholding", 0, None, None),
    )


def test_ac4_an_order_with_no_sub_ledger_row_has_no_booked_figure_and_no_difference() -> None:
    order_id = OrderId(EXPECTS["fee_overcharge"].order)
    scope = scope_of(order_id)
    edited = replace(
        scope,
        receivables=MappingProxyType(
            {key: row for key, row in scope.receivables.items() if key != order_id}
        ),
    )
    ev = run_merchant(edited, DEFAULT_PARAMS).evidence[order_id]
    assert ev.receivable is None
    c = order_comparisons(ev)
    assert c.booked_against_payout == (
        BookedAgainstPayout("payment_fee", None, 9_400, None),
        BookedAgainstPayout("commission", None, None, None),
        BookedAgainstPayout("withholding", None, None, None),
    )
    # the figures that do not depend on the books are unchanged
    assert c.charged_minus_contract_fee_vnd == 5_000
    assert c.money_received_vnd == 490_600


# --- shape ---------------------------------------------------------------------------------------


def test_ac4_the_values_have_the_fields_of_the_design_in_order() -> None:
    assert [f.name for f in fields(BookedAgainstPayout)] == [
        "kind",
        "booked_vnd",
        "on_payout_vnd",
        "difference_vnd",
    ]
    assert [f.name for f in fields(OrderComparisons)] == [
        "money_received_vnd",
        "charged_fee_vnd",
        "contract_fee_vnd",
        "charged_minus_contract_fee_vnd",
        "sale_line_vnd",
        "customer_payable_vnd",
        "sale_line_minus_payable_vnd",
        "booked_against_payout",
        "delivered_after_promise",
        "capture_count",
        "unrefunded_capture_count",
    ]


def test_ac4_the_module_imports_no_verdict() -> None:
    """Design 2.2: comparisons reads the evidence and the forecast and nothing that decides."""
    tree = ast.parse((CORE / "comparisons.py").read_text(encoding="utf-8"))
    imported = {
        node.module
        for node in ast.walk(tree)
        if isinstance(node, ast.ImportFrom) and node.module is not None
    }
    assert imported.isdisjoint(
        {"mra.core.classify", "mra.core.sizing", "mra.core.policy", "mra.core.pipeline"}
    )
