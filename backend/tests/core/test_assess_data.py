"""assess AC-4, AC-6, AC-7, AC-8 and AC-11 on the data package. Skipped without it."""

import tomllib
from collections import Counter
from collections.abc import Callable
from datetime import date
from pathlib import Path

import pytest

from mra.core.classify import IMPLEMENTED_CODES
from mra.core.params import DEFAULT_PARAMS
from mra.core.records import OrderId
from mra.core.sizing import (
    PRIMARY_CAUSE_PENDING,
    PRIMARY_NONE,
    PRIMARY_NOT_ASSESSED,
    BasisLabel,
    DifferenceType,
    MoneyLabel,
    OrderAssessment,
)
from tests.core.assess_builders import (
    DataRun,
    load_data_run,
    mislinked_pairs,
    read_rows,
    timed_run_all,
)
from tests.core.causes_support import raw_facts

EXPECTATIONS = tomllib.loads(
    (Path(__file__).resolve().parents[1] / "data_expectations.toml").read_text(encoding="utf-8")
)
TOTALS = EXPECTATIONS["totals"]
PRECEDENCE = DEFAULT_PARAMS.primary_precedence.value


@pytest.fixture(scope="module")
def data(data_root: Path) -> DataRun:
    return load_data_run(data_root)


def all_assessments(data: DataRun) -> dict[OrderId, OrderAssessment]:
    return {
        order_id: a
        for m in data.run.merchant_runs.values()
        for order_id, a in m.assessments.items()
    }


# --- assess AC-4 --------------------------------------------------------------------------------


@pytest.mark.data
def test_assess_ac4_every_order_has_a_money_position_in_integer_vnd(data: DataRun) -> None:
    assessments = all_assessments(data)
    assert len(assessments) == EXPECTATIONS["orders"]["total"]
    bad = 0
    for a in assessments.values():
        if a.difference_type is DifferenceType.NOT_ASSESSED:
            continue
        ok = (
            type(a.entitlement_vnd) is int
            and type(a.money_received_vnd) is int
            and type(a.exposure_vnd) is int
            and isinstance(a.basis, BasisLabel)
        )
        bad += not ok
    assert bad == 0


@pytest.mark.data
def test_assess_ac4_inside_the_window_only_excess_shows_and_outside_the_difference(
    data: DataRun,
) -> None:
    inside_wrong = outside_wrong = checked_inside = checked_outside = 0
    for order_id, a in all_assessments(data).items():
        if a.difference_type is DifferenceType.NOT_ASSESSED:
            continue
        inside = data.forecasts[order_id].inside_window
        assert a.entitlement_vnd is not None
        assert a.money_received_vnd is not None
        if inside is True:
            checked_inside += 1
            inside_wrong += a.exposure_vnd != min(0, a.entitlement_vnd - a.money_received_vnd)
        elif inside is False:
            checked_outside += 1
            outside_wrong += a.exposure_vnd != a.entitlement_vnd - a.money_received_vnd
    assert checked_inside > 0
    assert checked_outside > 0
    assert inside_wrong == 0
    assert outside_wrong == 0


@pytest.mark.data
def test_assess_ac4_a_contractual_net_basis_equals_the_forecast_net(data: DataRun) -> None:
    mismatches = checked = 0
    for order_id, a in all_assessments(data).items():
        net = data.forecasts[order_id].contractual_net_vnd
        if a.basis is BasisLabel.CONTRACTUAL_NET and net is not None:
            checked += 1
            mismatches += a.entitlement_vnd != net
    assert checked > 1_000
    assert mismatches == 0


@pytest.mark.data
def test_assess_ac4_cash_orders_are_assessed_at_day_grain_and_the_shortage_is_counted_once(
    data: DataRun, data_root: Path
) -> None:
    cash = {
        OrderId(p["order_id"])
        for p in read_rows(data_root, "data/payments.csv")
        if p["method_code"] == "CASH"
    }
    assessments = all_assessments(data)
    assert len(cash) == EXPECTATIONS["join_counts"]["cash_orders"]
    not_assessed = [
        o for o in cash if assessments[o].difference_type is DifferenceType.NOT_ASSESSED
    ]
    unlabelled = [o for o in cash if MoneyLabel.NOT_YET_ASSESSED in assessments[o].labels]
    assert not_assessed == []
    assert unlabelled == []
    assert all(assessments[o].exposure_vnd is not None for o in cash)
    assert (
        sum(assessments[o].exposure_vnd or 0 for o in cash)
        == TOTALS["CASH_DRAWER_SHORT"]["exposure_vnd"]
    )


@pytest.mark.data
def test_assess_ac4_a_missing_position_goes_with_not_assessed_and_the_count_is_in_the_summary(
    data: DataRun,
) -> None:
    assessments = all_assessments(data)
    not_assessed = [a for a in assessments.values() if a.primary == PRIMARY_NOT_ASSESSED]
    unassessed_type = [
        a for a in assessments.values() if a.difference_type is DifferenceType.NOT_ASSESSED
    ]
    broken = [
        a
        for a in assessments.values()
        if (a.exposure_vnd is None) != (a.difference_type is DifferenceType.NOT_ASSESSED)
    ]
    assert (
        len(not_assessed) == len(unassessed_type) == EXPECTATIONS["position"]["not_assessed"] == 0
    )
    assert broken == []
    assert data.run.summary.not_yet_assessed_count == len(not_assessed)


# --- assess AC-6 --------------------------------------------------------------------------------


def by_primary(data: DataRun, code: str) -> list[OrderAssessment]:
    return [a for a in all_assessments(data).values() if a.primary == code]


@pytest.mark.data
@pytest.mark.parametrize("code", ["IN_TRANSIT", "COD_NOT_REMITTED", "DUPLICATE_CAPTURE"])
def test_assess_ac6_orders_and_exposure_per_code_equal_the_expectations(
    data: DataRun, code: str
) -> None:
    rows = by_primary(data, code)
    exposure = sum(a.exposure_vnd or 0 for a in rows)
    assert len(rows) == TOTALS[code]["orders"]
    assert exposure == TOTALS[code]["exposure_vnd"]
    summary = data.run.summary.by_code[code]
    assert (summary.orders, summary.exposure_vnd) == (len(rows), exposure)


@pytest.mark.data
def test_assess_ac6_stale_fee_schedule_has_no_exposure_and_a_book_gap_equal_to_the_open_receivable(
    data: DataRun, data_root: Path
) -> None:
    rows = by_primary(data, "STALE_FEE_SCHEDULE")
    assert len(rows) == TOTALS["STALE_FEE_SCHEDULE"]["orders"]
    assert sum(a.exposure_vnd or 0 for a in rows) == TOTALS["STALE_FEE_SCHEDULE"]["exposure_vnd"]
    assert all(a.exposure_vnd == 0 for a in rows)
    gap = sum(a.book_gap_vnd or 0 for a in rows)
    open_ar = {
        r["order_id"]: int(r["open_ar_vnd"]) for r in read_rows(data_root, "data/ar_subledger.csv")
    }
    assert gap == sum(open_ar[a.order_id] for a in rows)
    assert gap == TOTALS["STALE_FEE_SCHEDULE"]["book_gap_vnd"]


@pytest.mark.data
def test_assess_ac6_the_mislinked_payments_are_16_orders_in_8_pairs_sized_on_the_oms_linked_order(
    data: DataRun, data_root: Path
) -> None:
    pairs = mislinked_pairs(data_root)
    rows = by_primary(data, "ORDER_MAPPING_ERROR")
    expected = TOTALS["ORDER_MAPPING_ERROR"]
    assessments = all_assessments(data)
    assert len(rows) == expected["orders"] == 2 * expected["pairs"] == 2 * len(pairs)
    assert {a.order_id for a in rows} == {o for pair in pairs for o in pair}
    assert sum(a.exposure_vnd or 0 for a in rows) == expected["exposure_vnd"]
    on_oms = sum(assessments[oms].exposure_vnd or 0 for oms, _ in pairs)
    on_gateway = sum(assessments[gw].exposure_vnd or 0 for _, gw in pairs)
    assert on_oms == expected["exposure_on_oms_linked_orders_vnd"]
    assert on_gateway == 0
    spans = {
        f.finding_id
        for m in data.run.merchant_runs.values()
        for f in m.findings.values()
        if f.code == "ORDER_MAPPING_ERROR"
    }
    assert len(spans) == expected["pairs"]


# --- assess AC-7: the fixed orders --------------------------------------------------------------


def one(data: DataRun, order_id: str) -> OrderAssessment:
    return data.run.merchant_runs[data.merchant_of[OrderId(order_id)]].assessments[
        OrderId(order_id)
    ]


@pytest.mark.data
def test_assess_ac7_money_at_risk_cod_not_remitted_with_the_base_day_moved_by_the_holiday(
    data: DataRun,
) -> None:
    a = one(data, "ORD-00047")
    f = data.forecasts[OrderId("ORD-00047")]
    assert a.primary == "COD_NOT_REMITTED"
    assert a.difference_type is DifferenceType.LOSS
    assert a.exposure_vnd == 418_460
    assert a.entitlement_vnd == 418_460
    assert a.money_received_vnd == 0
    assert a.basis is BasisLabel.CONTRACTUAL_NET
    assert a.is_exception is True
    assert f.expected_payout_date == date(2026, 9, 14)
    assert f.base_day_moved_by_non_business_day is True
    assert f.base_day == date(2026, 9, 3)


@pytest.mark.data
def test_assess_ac7_customer_money_duplicate_capture_one_net_too_many(data: DataRun) -> None:
    a = one(data, "ORD-00373")
    assert a.primary == "DUPLICATE_CAPTURE"
    assert a.difference_type is DifferenceType.EXCESS
    assert a.entitlement_vnd == 922_807
    assert a.money_received_vnd == 1_845_614
    assert a.exposure_vnd == -922_807
    assert a.is_exception is True


@pytest.mark.data
def test_assess_ac7_no_loss_no_chase_in_transit_expected_2_december_grace_to_3_december(
    data: DataRun,
) -> None:
    a = one(data, "ORD-02186")
    f = data.forecasts[OrderId("ORD-02186")]
    assert a.primary == "IN_TRANSIT"
    assert a.difference_type is DifferenceType.DELAY
    assert a.exposure_vnd == 0
    assert a.entitlement_vnd == 120_990
    assert a.money_received_vnd == 0
    assert a.is_exception is False
    assert f.expected_payout_date == date(2026, 12, 2)
    assert f.grace_ends == date(2026, 12, 3)
    assert f.inside_window is True


@pytest.mark.data
def test_assess_ac7_bookkeeping_stale_fee_schedule_with_a_book_gap_of_6712(data: DataRun) -> None:
    a = one(data, "ORD-02095")
    assert a.primary == "STALE_FEE_SCHEDULE"
    assert a.difference_type is DifferenceType.BOOKKEEPING
    assert a.exposure_vnd == 0
    assert a.entitlement_vnd == a.money_received_vnd == 1_652_830
    assert a.book_gap_vnd == 6_712
    assert a.is_exception is True


@pytest.mark.data
def test_assess_ac7_the_pair_is_one_finding_spanning_both_orders_for_review(data: DataRun) -> None:
    oms, gateway = OrderId("ORD-01482"), OrderId("ORD-01483")
    a, b = one(data, "ORD-01482"), one(data, "ORD-01483")
    run = data.run.merchant_runs[data.merchant_of[oms]]
    pair = [f for f in run.findings.values() if f.code == "ORDER_MAPPING_ERROR" and oms in f.orders]
    assert len(pair) == 1
    finding = pair[0]
    assert set(finding.orders) == {oms, gateway}
    assert finding.always_review is True
    for assessment in (a, b):
        assert [f.finding_id for f in assessment.findings if f.code == "ORDER_MAPPING_ERROR"] == [
            finding.finding_id
        ]
        assert MoneyLabel.CONFLICTING_EVIDENCE in assessment.labels
        assert assessment.always_review is True
        assert assessment.primary == "ORDER_MAPPING_ERROR"
    assert a.exposure_vnd == 1_918_000
    assert a.difference_type is DifferenceType.LOSS
    assert b.exposure_vnd == 0
    assert b.difference_type is DifferenceType.BOOKKEEPING


# --- assess AC-8 --------------------------------------------------------------------------------


@pytest.mark.data
def test_assess_ac8_every_order_has_one_type_and_one_primary_and_the_buckets_sum_to_the_orders(
    data: DataRun,
) -> None:
    assessments = all_assessments(data)
    buckets = data.run.summary.orders_by_difference_type
    allowed = {*IMPLEMENTED_CODES, PRIMARY_NONE, PRIMARY_CAUSE_PENDING, PRIMARY_NOT_ASSESSED}
    assert len(assessments) == EXPECTATIONS["orders"]["total"]
    assert all(isinstance(a.difference_type, DifferenceType) for a in assessments.values())
    assert all(a.primary in allowed for a in assessments.values())
    assert sum(buckets.values()) == EXPECTATIONS["orders"]["total"]
    counted = Counter(a.difference_type for a in assessments.values())
    assert {k: v for k, v in buckets.items() if v} == dict(counted)


@pytest.mark.data
def test_assess_ac8_the_delay_bucket_has_as_many_orders_as_in_transit(data: DataRun) -> None:
    delay = data.run.summary.orders_by_difference_type.get(DifferenceType.DELAY, 0)
    assert delay == TOTALS["IN_TRANSIT"]["orders"]
    assert all(
        a.primary == "IN_TRANSIT"
        for a in all_assessments(data).values()
        if a.difference_type is DifferenceType.DELAY
    )


@pytest.mark.data
def test_assess_ac8_no_order_with_exposure_is_none_and_those_without_a_finding_are_cause_pending(
    data: DataRun,
) -> None:
    wrong_none = wrong_pending = 0
    pending = 0
    for a in all_assessments(data).values():
        if not a.exposure_vnd:
            continue
        wrong_none += a.primary == PRIMARY_NONE or a.difference_type is DifferenceType.NONE
        if not a.findings:
            pending += 1
            wrong_pending += not (
                a.primary == PRIMARY_CAUSE_PENDING and MoneyLabel.CAUSE_PENDING in a.labels
            )
    labelled = sum(
        1 for a in all_assessments(data).values() if MoneyLabel.CAUSE_PENDING in a.labels
    )
    assert wrong_none == 0
    assert wrong_pending == 0
    assert pending == labelled == EXPECTATIONS["position"]["cause_pending"] == 0
    assert data.run.summary.cause_pending_count == pending


@pytest.mark.data
def test_assess_ac8_the_primary_is_the_first_finding_by_the_precedence_parameter(
    data: DataRun,
) -> None:
    wrong = 0
    for a in all_assessments(data).values():
        if not a.findings:
            continue
        first = min(a.findings, key=lambda f: PRECEDENCE.index(f.code))
        wrong += a.primary != first.code
    assert wrong == 0


@pytest.mark.data
def test_assess_ac8_the_run_names_the_implemented_codes(data: DataRun) -> None:
    assert set(data.run.implemented_codes) == set(IMPLEMENTED_CODES)
    assert len(data.run.implemented_codes) == 21
    assert set(data.run.summary.by_code) == set(IMPLEMENTED_CODES)
    for m in data.run.merchant_runs.values():
        assert set(m.implemented_codes) == set(IMPLEMENTED_CODES)


# --- assess AC-11 -------------------------------------------------------------------------------


@pytest.mark.data
def test_assess_ac11_a_full_run_finishes_in_under_60_seconds(
    data: DataRun, data_root: Path
) -> None:
    assert data.run.summary is not None
    assert timed_run_all(data_root) < 60.0


# --- assess AC-4 and AC-8: the order-level position, pinned ------------------------------------


def raw_orders(data_root: Path, test: Callable[[dict[str, str]], bool], name: str) -> set[OrderId]:
    return {OrderId(r["order_id"]) for r in read_rows(data_root, name) if test(r)}


@pytest.mark.data
def test_assess_ac8_the_orders_by_difference_type_equal_the_expectations(data: DataRun) -> None:
    counted = Counter(a.difference_type.value for a in all_assessments(data).values())
    assert dict(counted) == EXPECTATIONS["difference_types"]
    assert {
        t.value: n for t, n in data.run.summary.orders_by_difference_type.items() if n
    } == EXPECTATIONS["difference_types"]


@pytest.mark.data
def test_assess_ac8_no_order_is_cause_pending_and_the_summary_counts_none(data: DataRun) -> None:
    rows = by_primary(data, PRIMARY_CAUSE_PENDING)
    assert len(rows) == EXPECTATIONS["position"]["cause_pending"] == 0
    assert data.run.summary.cause_pending_count == 0


@pytest.mark.data
def test_assess_ac4_every_order_has_a_basis_and_the_pinned_labels_are_counted(
    data: DataRun, data_root: Path
) -> None:
    counted = Counter(
        "no_basis" if a.basis is None else a.basis.value for a in all_assessments(data).values()
    )
    assert counted["no_basis"] == 0
    assert sum(counted.values()) == EXPECTATIONS["orders"]["total"]
    assert counted["ZERO_CANCELLED"] == EXPECTATIONS["raw_status_counts"]["cancelled_orders"]
    assert counted["NET_AFTER_REFUND"] == EXPECTATIONS["raw_status_counts"]["returned_orders"]
    assert counted["PROJECTED_NET"] == (
        EXPECTATIONS["raw_status_counts"]["held_payment_orders"]
        + EXPECTATIONS["raw_status_counts"]["pending_cod_orders"]
    )
    assert dict(counted) == EXPECTATIONS["basis_labels"]


@pytest.mark.data
def test_assess_ac4_the_basis_labels_follow_from_the_raw_files_one_set_per_label(
    data: DataRun, data_root: Path
) -> None:
    raw = raw_facts(str(data_root))
    pays = read_rows(data_root, "data/payments.csv")
    pending_cod = {
        OrderId(r["order_id"])
        for r in pays
        if r["status"] == "pending" and r["method_code"] == "COD"
    }
    sets = {
        BasisLabel.ZERO_CANCELLED: {OrderId(o) for o in raw.cancelled},
        BasisLabel.NET_AFTER_REFUND: {OrderId(o) for o in raw.returned},
        BasisLabel.PROJECTED_NET: {OrderId(o) for o in raw.held} | pending_cod,
        BasisLabel.DRAWER_COUNT: {OrderId(o) for o in raw.cash_short},
        BasisLabel.CUSTOMER_PAYABLE: {OrderId(o) for o in raw.false_payment | raw.mapping_oms},
    }
    every = set(all_assessments(data))
    assert sum(len(s) for s in sets.values()) == len(set().union(*sets.values()))  # disjoint
    sets[BasisLabel.CONTRACTUAL_NET] = every - set().union(*sets.values())
    for label, orders in sets.items():
        assert len(orders) == EXPECTATIONS["basis_labels"][label.value], label
        assert {o for o, a in all_assessments(data).items() if a.basis is label} == orders, label


@pytest.mark.data
def test_assess_ac4_the_basis_of_cancelled_returned_and_held_orders_follows_the_raw_status(
    data: DataRun, data_root: Path
) -> None:
    raw = EXPECTATIONS["raw_status_counts"]
    cancelled = raw_orders(
        data_root, lambda r: r["fulfillment_status"] == "cancelled", "data/sales_orders.csv"
    )
    returned = raw_orders(
        data_root, lambda r: r["fulfillment_status"] == "returned", "data/sales_orders.csv"
    )
    held = raw_orders(data_root, lambda r: r["status"] == "held", "data/payments.csv")
    pending_cod = raw_orders(
        data_root,
        lambda r: r["status"] == "pending" and r["method_code"] == "COD",
        "data/payments.csv",
    )
    assert (len(cancelled), len(returned), len(held), len(pending_cod)) == (
        raw["cancelled_orders"],
        raw["returned_orders"],
        raw["held_payment_orders"],
        raw["pending_cod_orders"],
    )
    by_basis: dict[BasisLabel, set[OrderId]] = {}
    for order_id, a in all_assessments(data).items():
        if a.basis is not None:
            by_basis.setdefault(a.basis, set()).add(order_id)
    assert by_basis[BasisLabel.ZERO_CANCELLED] == cancelled
    assert by_basis[BasisLabel.NET_AFTER_REFUND] == returned
    assert by_basis[BasisLabel.PROJECTED_NET] == held | pending_cod
