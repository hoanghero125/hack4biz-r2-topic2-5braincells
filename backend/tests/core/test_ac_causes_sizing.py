"""Sizing at order level (design 3.6) on the mini data set: every row of the entitlement table,
cash at merchant-and-day grain, one primary per order, and the summary the run builds."""

from collections import Counter, defaultdict
from datetime import date

import pytest

from mra.core.classify import CATALOGUE_CODES
from mra.core.pipeline import MerchantFindingKind
from mra.core.sizing import BasisLabel, DifferenceType, MoneyLabel
from tests.core.causes_support import EXPECTS, assessments, mini_assessment, mini_dataset, mini_run

ALL = assessments


def test_inside_the_window_only_money_above_what_is_owed_shows_and_outside_the_difference() -> None:
    inside = 0
    for order, a in ALL(mini_run()).items():
        assert a.exposure_vnd is not None
        scope_inside = a.difference_type is DifferenceType.DELAY or (
            a.primary == "IN_TRANSIT" and a.exposure_vnd == 0
        )
        if scope_inside:
            inside += 1
            assert a.exposure_vnd == 0, order  # money still due is not a loss inside the window
        elif (
            a.entitlement_vnd is not None
            and a.money_received_vnd is not None
            and a.primary != "CASH_DRAWER_SHORT"
        ):
            assert a.exposure_vnd == a.entitlement_vnd - a.money_received_vnd, order
    assert inside >= 7


@pytest.mark.parametrize(
    ("tag", "basis", "entitlement", "received"),
    [
        ("matched_plain", BasisLabel.CONTRACTUAL_NET, 200_000, 200_000),
        ("cancel_not_refunded", BasisLabel.ZERO_CANCELLED, 0, 148_680),
        ("refund_not_synced", BasisLabel.NET_AFTER_REFUND, 0, 0),
        ("provider_hold", BasisLabel.PROJECTED_NET, 178_020, 0),
        ("held_inside_window", BasisLabel.PROJECTED_NET, 218_064, 0),
        ("partial_payment", BasisLabel.CONTRACTUAL_NET, 200_000, 140_000),
        ("false_payment_success_no_payment", BasisLabel.CUSTOMER_PAYABLE, 130_000, 0),
        ("false_payment_success_failed_only", BasisLabel.CUSTOMER_PAYABLE, 90_000, 0),
        ("mapping_oms_linked_order", BasisLabel.CUSTOMER_PAYABLE, 150_000, 0),
        ("cash_drawer_short", BasisLabel.DRAWER_COUNT, 320_000, 290_000),
        ("chargeback", BasisLabel.CONTRACTUAL_NET, 245_600, 245_600 - 350_000),
    ],
)
def test_each_row_of_the_entitlement_table(
    tag: str, basis: BasisLabel, entitlement: int, received: int
) -> None:
    a = mini_assessment(tag)
    assert (a.basis, a.entitlement_vnd, a.money_received_vnd) == (basis, entitlement, received)


def test_a_matched_transfer_adds_to_money_received_and_leaves_no_exposure() -> None:
    a = mini_assessment("transfer_unmatched")
    assert a.money_received_vnd == 200_000
    assert a.exposure_vnd == 0
    assert a.difference_type is DifferenceType.BOOKKEEPING


def test_a_pending_transfer_inside_its_window_is_a_delay() -> None:
    a = mini_assessment("transfer_pending_inside_window")
    assert (a.primary, a.difference_type, a.exposure_vnd) == ("IN_TRANSIT", DifferenceType.DELAY, 0)


def test_a_partial_payment_is_sized_on_the_full_payable() -> None:
    a = mini_assessment("partial_payment")
    assert a.entitlement_vnd == 200_000
    assert a.exposure_vnd == 60_000


def test_a_cancelled_order_is_sized_at_minus_everything_received() -> None:
    a = mini_assessment("cancelled_and_captured_twice")
    assert a.entitlement_vnd == 0
    assert a.money_received_vnd == 396_480
    assert a.exposure_vnd == -396_480


# --- cash at merchant-and-day grain --------------------------------------------------------------


def test_a_short_cash_day_is_shown_on_the_largest_payable_with_ties_to_the_largest_order_id() -> (
    None
):
    carrier = mini_assessment("cash_drawer_short")
    others = [mini_assessment("cash_day_other_order_1"), mini_assessment("cash_day_other_order_2")]
    assert carrier.order_id == max(
        EXPECTS[t].order for t in ("cash_day_other_order_2", "cash_drawer_short")
    )
    assert carrier.exposure_vnd == 30_000
    assert carrier.entitlement_vnd == 320_000  # the day's expected cash
    assert carrier.money_received_vnd == 290_000  # the cash counted
    assert carrier.basis is BasisLabel.DRAWER_COUNT
    assert MoneyLabel.REPORTING_CONVENTION in carrier.labels
    assert [o.exposure_vnd for o in others] == [0, 0]
    assert all(o.primary == "NONE" for o in others)


def test_the_day_shortage_is_counted_once() -> None:
    day = [
        EXPECTS[t].order
        for t in ("cash_day_other_order_1", "cash_day_other_order_2", "cash_drawer_short")
    ]
    assert sum(ALL(mini_run())[o].exposure_vnd or 0 for o in day) == 30_000


def test_a_cash_day_with_variance_zero_is_matched() -> None:
    for tag in ("cash_exact_day_1", "cash_exact_day_2"):
        a = mini_assessment(tag)
        assert (a.primary, a.difference_type, a.exposure_vnd) == ("NONE", DifferenceType.NONE, 0)
        assert MoneyLabel.REPORTING_CONVENTION not in a.labels


# --- one primary, one type, one bucket ------------------------------------------------------------


def test_every_order_is_in_exactly_one_primary_bucket_and_one_type() -> None:
    run = mini_run()
    orders = ALL(run)
    allowed = {*CATALOGUE_CODES, "NONE", "CAUSE_PENDING"}
    assert all(a.primary in allowed for a in orders.values())
    by_code = Counter(a.primary for a in orders.values())
    assert sum(t.orders for t in run.summary.by_code.values()) + by_code["NONE"] + by_code[
        "CAUSE_PENDING"
    ] == len(orders)
    assert sum(run.summary.orders_by_difference_type.values()) == len(orders)


def test_the_summary_counts_and_exposure_per_code_equal_the_hand_worked_orders() -> None:
    run = mini_run()
    orders: dict[str, int] = defaultdict(int)
    exposure: dict[str, int] = defaultdict(int)
    for e in EXPECTS.values():
        orders[e.primary] += 1
        exposure[e.primary] += e.exposure or 0
    assert set(run.summary.by_code) == set(CATALOGUE_CODES)
    for code in CATALOGUE_CODES:
        assert (run.summary.by_code[code].orders, run.summary.by_code[code].exposure_vnd) == (
            orders[code],
            exposure[code],
        ), code


def test_the_summary_by_difference_type_owed_and_held_equal_the_hand_worked_orders() -> None:
    summary = mini_run().summary
    types = Counter(e.difference for e in EXPECTS.values())
    assert {k.value: v for k, v in summary.orders_by_difference_type.items() if v} == dict(types)
    assert summary.owed_to_merchants_vnd == sum(
        e.exposure or 0 for e in EXPECTS.values() if (e.exposure or 0) > 0
    )
    assert summary.held_for_customers_vnd == -sum(
        e.exposure or 0 for e in EXPECTS.values() if (e.exposure or 0) < 0
    )
    assert summary.cause_pending_count == sum(
        e.primary == "CAUSE_PENDING" for e in EXPECTS.values()
    )
    assert summary.cause_pending_count == 3  # two unmatched transfers and a refund on a delivery
    assert summary.not_yet_assessed_count == 0


def test_the_labelled_parts_of_the_summary() -> None:
    by_label = mini_run().summary.by_label
    for label in ("ASSUMED_CARD_RAIL", "CONFLICTING_EVIDENCE", "REPORTING_CONVENTION"):
        orders = [e for e in EXPECTS.values() if label in e.labels]
        total = by_label[MoneyLabel(label)]
        assert (total.orders, total.exposure_vnd) == (
            len(orders),
            sum(e.exposure or 0 for e in orders),
        )
    assert by_label[MoneyLabel.CONFLICTING_EVIDENCE].orders == 2
    assert by_label[MoneyLabel.ASSUMED_CARD_RAIL].exposure_vnd == 980
    assert by_label[MoneyLabel.REPORTING_CONVENTION].exposure_vnd == 30_000
    assert by_label[MoneyLabel.PROJECTION].orders >= 2


def test_period_costs_and_non_sales_bank_lines_are_merchant_level_and_never_on_orders() -> None:
    level = mini_run().summary.merchant_level
    assert (
        level[MerchantFindingKind.PERIOD_COST_ADJUSTMENT].items,
        level[MerchantFindingKind.PERIOD_COST_ADJUSTMENT].amount_vnd,
    ) == (1, -50_000)
    assert (
        level[MerchantFindingKind.BANK_INTEREST].items,
        level[MerchantFindingKind.BANK_INTEREST].amount_vnd,
    ) == (7, 435_000)
    assert (
        level[MerchantFindingKind.BANK_FEE].items,
        level[MerchantFindingKind.BANK_FEE].amount_vnd,
    ) == (3, -33_000)
    assert (
        level[MerchantFindingKind.OWNER_TOPUP].items,
        level[MerchantFindingKind.OWNER_TOPUP].amount_vnd,
    ) == (1, 5_000_000)
    assert (
        level[MerchantFindingKind.UNEXPLAINED].items,
        level[MerchantFindingKind.UNEXPLAINED].amount_vnd,
    ) == (3, -427_000)
    # The orders of the batch that carries the period cost are not shown short.
    for tag in ("matched_marketplace_with_subsidy", "matched_fee_line_equals_withholding_line"):
        a = mini_assessment(tag)
        assert (a.primary, a.exposure_vnd) == ("NONE", 0)


def test_a_merchant_finding_names_its_source_record() -> None:
    items = [f for mr in mini_run().merchant_runs.values() for f in mr.merchant_findings]
    assert items
    assert {f.source_table for f in items} == {"bank_statement", "settlement_line"}
    assert all(f.source_id for f in items)
    assert all(isinstance(f.on, date) for f in items)
    assert mini_dataset() is not None
