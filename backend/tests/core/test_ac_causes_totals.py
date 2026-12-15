"""Totals on the organisers' data equal the dataset study for every catalogue code. Skipped
without the data package. The numbers are in `backend/tests/data_expectations.toml`."""

import tomllib
from collections import Counter
from pathlib import Path

import pytest

from mra.core.bank_lines import BankLineKind
from mra.core.classify import CATALOGUE_CODES
from mra.core.pipeline import MerchantFindingKind
from mra.core.sizing import DifferenceType, MoneyLabel, OrderAssessment
from tests.core.assess_builders import DataRun, load_data_run
from tests.core.causes_support import RawFacts, raw_facts

EXPECTATIONS = tomllib.loads(
    (Path(__file__).resolve().parents[1] / "data_expectations.toml").read_text(encoding="utf-8")
)
TOTALS = EXPECTATIONS["totals"]
CODES_WITH_TOTALS = [*CATALOGUE_CODES, "NONE"]


@pytest.fixture(scope="module")
def data(data_root: Path) -> DataRun:
    return load_data_run(data_root)


@pytest.fixture(scope="module")
def facts(data_root: Path) -> RawFacts:
    return raw_facts(str(data_root))


def everyone(data: DataRun) -> dict[str, OrderAssessment]:
    return {str(o): a for m in data.run.merchant_runs.values() for o, a in m.assessments.items()}


@pytest.mark.data
def test_the_study_lists_every_code_of_the_catalogue_and_none() -> None:
    assert set(TOTALS) == set(CODES_WITH_TOTALS)
    assert len(CATALOGUE_CODES) == 21


@pytest.mark.data
@pytest.mark.parametrize("code", CODES_WITH_TOTALS)
def test_orders_and_exposure_of_a_code_equal_the_study(data: DataRun, code: str) -> None:
    rows = [a for a in everyone(data).values() if a.primary == code]
    assert len(rows) == TOTALS[code]["orders"]
    assert sum(a.exposure_vnd or 0 for a in rows) == TOTALS[code]["exposure_vnd"]
    if code != "NONE":
        total = data.run.summary.by_code[code]
        assert (total.orders, total.exposure_vnd) == (
            TOTALS[code]["orders"],
            TOTALS[code]["exposure_vnd"],
        )


@pytest.mark.data
def test_every_order_is_in_exactly_one_primary_bucket_and_the_buckets_sum_to_the_orders(
    data: DataRun,
) -> None:
    orders = everyone(data)
    counted = Counter(a.primary for a in orders.values())
    assert len(orders) == EXPECTATIONS["orders"]["total"] == sum(counted.values())
    assert set(counted) <= {*CATALOGUE_CODES, "NONE"}
    assert counted["NONE"] + sum(t.orders for t in data.run.summary.by_code.values()) == 2_400


@pytest.mark.data
def test_the_difference_types_equal_the_study(data: DataRun) -> None:
    counted = Counter(a.difference_type.value for a in everyone(data).values())
    assert dict(counted) == EXPECTATIONS["difference_types"]
    summary = {t.value: n for t, n in data.run.summary.orders_by_difference_type.items() if n}
    assert summary == EXPECTATIONS["difference_types"]


@pytest.mark.data
def test_no_order_is_not_assessed_and_none_is_waiting_for_a_cause(data: DataRun) -> None:
    orders = everyone(data)
    position = EXPECTATIONS["position"]
    assert (
        sum(a.difference_type is DifferenceType.NOT_ASSESSED for a in orders.values())
        == position["not_assessed"]
        == 0
    )
    assert (
        sum(MoneyLabel.CAUSE_PENDING in a.labels for a in orders.values())
        == position["cause_pending"]
        == 0
    )
    assert sum(MoneyLabel.NOT_YET_ASSESSED in a.labels for a in orders.values()) == 0
    assert data.run.summary.cause_pending_count == 0
    assert data.run.summary.not_yet_assessed_count == 0
    assert all(a.exposure_vnd is not None for a in orders.values())


@pytest.mark.data
def test_exceptions_owed_to_merchants_and_held_for_customers_equal_the_study(data: DataRun) -> None:
    orders = everyone(data)
    position = EXPECTATIONS["position"]
    assert sum(a.is_exception for a in orders.values()) == position["exception_orders"]
    # The summary states the held figure as a positive number: the sum of negative exposure, negated
    assert data.run.summary.owed_to_merchants_vnd == position["owed_to_merchants_vnd"]
    assert data.run.summary.held_for_customers_vnd == position["held_for_customers_vnd"]
    assert (
        sum(max(a.exposure_vnd or 0, 0) for a in orders.values())
        == position["owed_to_merchants_vnd"]
    )
    assert (
        -sum(min(a.exposure_vnd or 0, 0) for a in orders.values())
        == position["held_for_customers_vnd"]
    )


@pytest.mark.data
@pytest.mark.parametrize(
    "label",
    [
        "ASSUMED_CARD_RAIL",
        "CONFLICTING_EVIDENCE",
        "REPORTING_CONVENTION",
        "PROJECTION",
        "CAUSE_PENDING",
    ],
)
def test_each_labelled_part_equals_the_study(data: DataRun, label: str) -> None:
    carrying = [a for a in everyone(data).values() if MoneyLabel(label) in a.labels]
    expected = EXPECTATIONS["labels"][label]
    assert len(carrying) == expected["orders"]
    assert sum(a.exposure_vnd or 0 for a in carrying) == expected["exposure_vnd"]
    total = data.run.summary.by_label[MoneyLabel(label)]
    assert (total.orders, total.exposure_vnd) == (expected["orders"], expected["exposure_vnd"])


@pytest.mark.data
def test_the_projection_label_is_on_the_held_payments_and_the_undelivered_cod_order_only(
    data: DataRun, facts: RawFacts
) -> None:
    carrying = {o for o, a in everyone(data).items() if MoneyLabel.PROJECTION in a.labels}
    assert len(carrying - facts.held) == 1
    assert facts.held <= carrying


@pytest.mark.data
@pytest.mark.parametrize(
    ("code", "attribute"),
    [
        ("CANCEL_NOT_REFUNDED", "cancelled"),
        ("REFUND_NOT_SYNCED", "refund_not_synced"),
        ("PROVIDER_HOLD", "held"),
        ("PARTIAL_PAYMENT", "partial"),
        ("TRANSFER_UNMATCHED", "pending_transfer"),
        ("PAYOUT_NETTING", "penalty"),
        ("CHARGEBACK", "chargeback"),
        ("CASH_DRAWER_SHORT", "cash_short"),
        ("FALSE_PAYMENT_SUCCESS", "false_payment"),
        ("FEE_NOT_ACCRUED", "fee_not_accrued"),
        ("COMMISSION_NOT_ACCRUED", "commission_not_accrued"),
        ("WITHHOLDING_NOT_ACCRUED", "withholding_not_accrued"),
        ("PLATFORM_SUBSIDY_MISSING", "subsidy_missing"),
    ],
)
def test_the_orders_of_a_code_are_the_ones_the_raw_files_point_to(
    data: DataRun, facts: RawFacts, code: str, attribute: str
) -> None:
    got = {o for o, a in everyone(data).items() if a.primary == code}
    assert got == set(getattr(facts, attribute))


@pytest.mark.data
def test_the_mapping_pairs_are_both_orders_with_the_exposure_on_the_oms_linked_one(
    data: DataRun, facts: RawFacts
) -> None:
    orders = everyone(data)
    got = {o for o, a in orders.items() if a.primary == "ORDER_MAPPING_ERROR"}
    assert got == set(facts.mapping_oms | facts.mapping_gateway)
    assert sum(orders[o].exposure_vnd or 0 for o in facts.mapping_oms) == 7_419_000
    assert sum(orders[o].exposure_vnd or 0 for o in facts.mapping_gateway) == 0


@pytest.mark.data
def test_the_123_orders_that_were_typed_matched_are_no_longer_none(
    data: DataRun, facts: RawFacts
) -> None:
    orders = everyone(data)
    formerly = (
        facts.chargeback
        | facts.fee_not_accrued
        | facts.refund_not_synced
        | facts.subsidy_missing
        | facts.commission_not_accrued
        | facts.withholding_not_accrued
    )
    assert len(facts.chargeback) == 15
    assert len(formerly) == 15 + 108 == 123
    wrong = [
        o
        for o in formerly
        if orders[o].primary == "NONE" or orders[o].difference_type is DifferenceType.NONE
    ]
    assert wrong == []
    assert sum(orders[o].exposure_vnd or 0 for o in facts.chargeback) == 4_715_000


@pytest.mark.data
def test_the_book_gaps_of_the_book_only_codes_equal_the_study(data: DataRun) -> None:
    orders = everyone(data)
    for code in (
        "FEE_NOT_ACCRUED",
        "COMMISSION_NOT_ACCRUED",
        "WITHHOLDING_NOT_ACCRUED",
        "PLATFORM_SUBSIDY_MISSING",
    ):
        gap = sum(a.book_gap_vnd or 0 for a in orders.values() if a.primary == code)
        assert gap == TOTALS[code]["book_gap_vnd"], code


@pytest.mark.data
def test_every_bank_line_is_classified_in_the_run_and_the_counts_equal_the_study(
    data: DataRun,
) -> None:
    lines = [c for m in data.run.merchant_runs.values() for c in m.bank_lines]
    counted = Counter(c.kind.value for c in lines)
    for kind in BankLineKind:
        assert counted.get(kind.value, 0) == EXPECTATIONS["bank_classes"][kind.value], kind
    assert len({c.statement_line_id for c in lines}) == len(lines)


@pytest.mark.data
def test_the_bank_class_totals_equal_the_raw_files(data: DataRun, facts: RawFacts) -> None:
    amounts: Counter[str] = Counter()
    for m in data.run.merchant_runs.values():
        for c in m.bank_lines:
            amounts[c.kind.value] += c.amount_vnd
    assert {k: v for k, v in amounts.items() if v} == facts.bank_amounts


@pytest.mark.data
def test_merchant_level_totals_equal_the_study_and_nothing_is_unexplained(data: DataRun) -> None:
    level = data.run.summary.merchant_level
    for kind in MerchantFindingKind:
        expected = EXPECTATIONS["merchant_level"][kind.value]
        assert (level[kind].items, level[kind].amount_vnd) == (
            expected["items"],
            expected["amount_vnd"],
        ), kind


@pytest.mark.data
def test_the_adjustment_lines_equal_the_raw_files_and_sit_on_no_order(
    data: DataRun, facts: RawFacts
) -> None:
    assert facts.adjustments == (24, -13_600_000)
    items = [
        f
        for m in data.run.merchant_runs.values()
        for f in m.merchant_findings
        if f.kind is MerchantFindingKind.PERIOD_COST_ADJUSTMENT
    ]
    assert len(items) == 24
    assert all(f.source_table == "settlement_line" for f in items)
