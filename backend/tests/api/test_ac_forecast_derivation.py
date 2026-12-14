"""AC-6 and AC-7 (forecast derivation): how the expected date was reached.

Unit cases build a few records by hand; the data cases walk every forecast of the package; the
sample cases read the order routes of the API.
"""

from dataclasses import fields
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any

import pytest
from fastapi import FastAPI

from mra.core.calendar import Calendar, is_overdue, local_time
from mra.core.forecast import Forecast, forecast_scope
from mra.core.loader import Dataset, load_dataset
from mra.core.match import match_scope
from mra.core.params import DEFAULT_PARAMS
from tests.api.support import Json, order_cases, signed_in
from tests.core.test_ac_forecast import at, make_contract, make_order, make_payment, run

CAL = Calendar()
DERIVATION = (
    "clock_started_at",
    "base_day",
    "base_day_moved_by_cutoff",
    "base_day_moved_by_non_business_day",
    "cutoff_hour",
    "sla_business_days",
)


def captured(completed: datetime, *, cutoff: int = 15, sla: int = 3) -> Forecast:
    """A card order captured at `completed`, under a contract with this cut-off and SLA."""
    order = make_order("O-1", "R-1")
    pay = make_payment("P-1", "O-1", "R-1", initiated_at=completed, completed_at=completed)
    return run(order, [pay], [make_contract(cutoff_hour=cutoff, sla_business_days=sla)])


def assert_derived(f: Forecast, base: date, *, by_cutoff: bool, by_non_business_day: bool) -> None:
    assert f.reason is None
    assert f.base_day == base
    assert f.base_day_moved_by_cutoff is by_cutoff
    assert f.base_day_moved_by_non_business_day is by_non_business_day
    assert f.sla_business_days is not None and f.base_day is not None
    assert CAL.add_business_days(f.base_day, f.sla_business_days) == f.expected_payout_date


# --- AC-7: the fields exist, after the old ones -------------------------------------------------


def test_ac7_forecast_has_the_six_derivation_fields_after_the_existing_ones() -> None:
    names = [f.name for f in fields(Forecast)]
    assert tuple(names[-6:]) == DERIVATION
    assert names[:10] == [
        "order_id",
        "capture_payment_id",
        "contract_id",
        "fees",
        "contractual_net_vnd",
        "expected_payout_date",
        "grace_ends",
        "inside_window",
        "reason",
        "labels",
    ]


# --- AC-7, hand-built: the six fields -----------------------------------------------------------


def test_ac7_before_the_cutoff_on_a_business_day_the_base_day_is_the_capture_day() -> None:
    completed = at(2026, 9, 7, 10, 0)  # Monday
    f = captured(completed, cutoff=15, sla=3)
    assert f.clock_started_at == completed
    assert f.cutoff_hour == 15
    assert f.sla_business_days == 3
    assert_derived(f, date(2026, 9, 7), by_cutoff=False, by_non_business_day=False)
    assert f.expected_payout_date == date(2026, 9, 10)


def test_ac7_after_the_cutoff_the_base_day_is_the_next_business_day() -> None:
    f = captured(at(2026, 9, 7, 18, 0), cutoff=17)  # Monday evening
    assert_derived(f, date(2026, 9, 8), by_cutoff=True, by_non_business_day=False)


def test_ac7_the_cutoff_hour_itself_is_already_after_the_cutoff() -> None:
    f = captured(at(2026, 9, 7, 17, 0), cutoff=17)
    assert_derived(f, date(2026, 9, 8), by_cutoff=True, by_non_business_day=False)


def test_ac7_one_minute_before_the_cutoff_is_not_moved() -> None:
    f = captured(at(2026, 9, 7, 16, 59), cutoff=17)
    assert_derived(f, date(2026, 9, 7), by_cutoff=False, by_non_business_day=False)


def test_ac7_friday_evening_moves_to_monday_by_the_cutoff() -> None:
    f = captured(at(2026, 9, 4, 18, 0), cutoff=17)
    assert_derived(f, date(2026, 9, 7), by_cutoff=True, by_non_business_day=False)


def test_ac7_a_weekend_capture_is_moved_by_the_non_business_day() -> None:
    f = captured(at(2026, 9, 5, 10, 0), cutoff=17)  # Saturday morning
    assert_derived(f, date(2026, 9, 7), by_cutoff=False, by_non_business_day=True)


def test_ac7_the_holiday_is_a_non_business_day() -> None:
    f = captured(at(2026, 9, 2, 10, 0), cutoff=17)  # Wednesday 2 September 2026
    assert_derived(f, date(2026, 9, 3), by_cutoff=False, by_non_business_day=True)


def test_ac7_the_cutoff_is_read_in_package_time_not_utc() -> None:
    completed = datetime(2026, 9, 7, 11, 0, tzinfo=UTC)  # 18:00 in UTC+7
    f = captured(completed, cutoff=17)
    assert f.clock_started_at == completed
    assert_derived(f, date(2026, 9, 8), by_cutoff=True, by_non_business_day=False)


def test_ac7_the_base_day_is_a_date_and_the_clock_start_is_aware() -> None:
    f = captured(at(2026, 9, 7, 10, 0))
    assert type(f.base_day) is date
    assert f.clock_started_at is not None and f.clock_started_at.tzinfo is not None
    assert type(f.cutoff_hour) is int and type(f.sla_business_days) is int


def test_ac7_a_cod_order_starts_its_clock_at_the_order_time() -> None:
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
    contract = make_contract(
        provider_code="GHN", method_code="COD", sla_business_days=7, cutoff_hour=17
    )
    f = run(order, [pay], [contract])
    assert f.clock_started_at == at(2026, 9, 4, 18, 0)
    assert_derived(f, date(2026, 9, 7), by_cutoff=True, by_non_business_day=False)
    assert f.cutoff_hour == 17 and f.sla_business_days == 7


@pytest.mark.parametrize("case", ["no_payment", "no_capture", "no_contract"])
def test_ac7_a_blank_forecast_has_all_six_fields_none(case: str) -> None:
    order = make_order("O-1", "R-1")
    payments = {
        "no_payment": [],
        "no_capture": [make_payment("P-1", "O-1", "R-1", status="failed")],
        "no_contract": [make_payment("P-1", "O-1", "R-1")],
    }[case]
    contracts = [] if case == "no_contract" else [make_contract()]
    f = run(order, payments, contracts)
    assert f.reason is not None
    assert [getattr(f, name) for name in DERIVATION] == [None] * 6


# --- AC-7, on the data -------------------------------------------------------------------------


@pytest.fixture(scope="module")
def dataset(data_root: Path) -> Dataset:
    return load_dataset(data_root)


def all_forecasts(dataset: Dataset) -> list[tuple[Any, Forecast]]:
    result: list[tuple[Any, Forecast]] = []
    for merchant_id in dataset.merchant_ids():
        scope = dataset.scope(merchant_id)
        result.extend((scope, f) for f in forecast_scope(scope, match_scope(scope), DEFAULT_PARAMS))
    return result


@pytest.fixture(scope="module")
def forecasts(dataset: Dataset) -> list[tuple[Any, Forecast]]:
    return all_forecasts(dataset)


def test_ac7_data_base_day_plus_sla_is_the_expected_date_for_every_priced_forecast(
    forecasts: list[tuple[Any, Forecast]],
) -> None:
    priced = [f for _, f in forecasts if f.reason is None]
    assert len(priced) == len(forecasts) - 82
    missing = sum(f.base_day is None or f.sla_business_days is None for f in priced)
    assert missing == 0
    wrong = sum(
        CAL.add_business_days(f.base_day, f.sla_business_days) != f.expected_payout_date
        for f in priced
        if f.base_day is not None and f.sla_business_days is not None
    )
    assert wrong == 0


def test_ac7_data_the_moved_flags_agree_with_the_clock_start(
    forecasts: list[tuple[Any, Forecast]],
) -> None:
    wrong = 0
    moved_by_cutoff = moved_by_day = 0
    for _, f in forecasts:
        if f.reason is not None:
            continue
        assert f.clock_started_at is not None and f.base_day is not None
        assert f.cutoff_hour is not None
        local = local_time(f.clock_started_at)
        business = CAL.is_business_day(local.date())
        late = local.hour >= f.cutoff_hour
        moved = f.base_day != local.date()
        ok = f.base_day_moved_by_non_business_day is (not business)
        ok = ok and moved == (not business or late)
        ok = ok and (not (business and late) or f.base_day_moved_by_cutoff is True)
        ok = ok and (late or f.base_day_moved_by_cutoff is False)
        ok = ok and CAL.is_business_day(f.base_day)
        wrong += not ok
        moved_by_cutoff += f.base_day_moved_by_cutoff is True
        moved_by_day += f.base_day_moved_by_non_business_day is True
    assert wrong == 0
    assert moved_by_cutoff > 0 and moved_by_day > 0


def test_ac7_data_the_sla_and_cutoff_hour_are_the_contract_rows(
    forecasts: list[tuple[Any, Forecast]],
) -> None:
    wrong = 0
    for scope, f in forecasts:
        if f.reason is not None:
            continue
        row = next(c for c in scope.contracts if c.contract_id == f.contract_id)
        wrong += (row.sla_business_days, row.cutoff_hour) != (f.sla_business_days, f.cutoff_hour)
    assert wrong == 0


def test_ac7_data_a_blank_forecast_has_all_six_fields_none(
    forecasts: list[tuple[Any, Forecast]],
) -> None:
    blanks = [f for _, f in forecasts if f.reason is not None]
    assert len(blanks) == 82
    not_none = sum(any(getattr(f, name) is not None for name in DERIVATION) for f in blanks)
    assert not_none == 0


# --- AC-6, on the sample ------------------------------------------------------------------------


@pytest.fixture
def details(sample_app: FastAPI) -> list[Json]:
    found = [c.item for c in order_cases(sample_app)]
    assert len(found) >= 6
    return found


def test_ac6_sample_the_summary_fields_are_in_every_order(details: list[Json]) -> None:
    summary = {
        "orderId",
        "orderTime",
        "channel",
        "provider",
        "contractualNetVnd",
        "expectedPayoutDate",
        "graceEnds",
        "insideWindow",
        "blankReason",
        "labels",
        "rootCause",
        "differenceType",
        "exposureVnd",
        "isException",
    }
    derivation = {
        "contractId",
        "capturePaymentId",
        "clockStartedAt",
        "baseDay",
        "baseDayMovedByCutoff",
        "baseDayMovedByNonBusinessDay",
        "cutoffHour",
        "slaBusinessDays",
        "fees",
    }
    for order in details:
        assert summary | derivation <= set(order)


def test_ac6_sample_the_list_agrees_with_the_detail(sample_app: FastAPI) -> None:
    for case in order_cases(sample_app):
        client = signed_in(sample_app, case.user["userId"])
        page = client.get(f"{case.base}/orders", params={"pageSize": 100}).json()["data"]
        listed = next(o for o in page if o["orderId"] == case.item["orderId"])
        assert {k: case.item[k] for k in listed} == listed


def test_ac6_sample_an_order_moved_by_the_cutoff_exists(details: list[Json]) -> None:
    assert any(o["baseDayMovedByCutoff"] is True for o in details)


def test_ac6_sample_an_order_moved_by_a_non_business_day_exists(details: list[Json]) -> None:
    assert any(o["baseDayMovedByNonBusinessDay"] is True for o in details)


def test_ac6_sample_an_order_not_moved_at_all_exists(details: list[Json]) -> None:
    assert any(
        o["baseDayMovedByCutoff"] is False and o["baseDayMovedByNonBusinessDay"] is False
        for o in details
    )


def test_ac6_sample_a_blank_order_has_a_reason_and_no_derivation(details: list[Json]) -> None:
    blanks = [o for o in details if o["blankReason"] is not None]
    assert blanks
    for order in blanks:
        for key in (
            "contractualNetVnd",
            "expectedPayoutDate",
            "graceEnds",
            "insideWindow",
            "contractId",
            "capturePaymentId",
            "clockStartedAt",
            "baseDay",
            "baseDayMovedByCutoff",
            "baseDayMovedByNonBusinessDay",
            "cutoffHour",
            "slaBusinessDays",
            "fees",
        ):
            assert order[key] is None, key


def test_ac6_sample_an_order_has_the_assumed_card_rail_label(details: list[Json]) -> None:
    assert any("ASSUMED_CARD_RAIL" in o["labels"] for o in details)


def test_ac6_sample_orders_inside_and_outside_the_window_exist(details: list[Json]) -> None:
    inside = {o["insideWindow"] for o in details if o["blankReason"] is None}
    assert inside == {True, False}


def test_ac6_sample_a_priced_order_carries_the_whole_derivation(details: list[Json]) -> None:
    priced = [o for o in details if o["blankReason"] is None]
    assert priced
    for order in priced:
        assert order["blankReason"] is None
        assert isinstance(order["contractualNetVnd"], int)
        assert order["contractId"] and order["capturePaymentId"]
        assert set(order["fees"]) == {"processingFeeVnd", "commissionVnd", "payoutDeductionVnd"}
        assert all(isinstance(v, int) for v in order["fees"].values())
        assert isinstance(order["cutoffHour"], int) and isinstance(order["slaBusinessDays"], int)


def test_ac6_sample_the_derivation_is_consistent_with_the_calendar(details: list[Json]) -> None:
    checked = 0
    for order in details:
        if order["blankReason"] is not None:
            continue
        checked += 1
        base = date.fromisoformat(order["baseDay"])
        expected = date.fromisoformat(order["expectedPayoutDate"])
        assert CAL.add_business_days(base, order["slaBusinessDays"]) == expected
        grace = date.fromisoformat(order["graceEnds"])
        assert grace == CAL.add_business_days(expected, DEFAULT_PARAMS.grace_business_days.value)
        overdue = is_overdue(
            expected,
            DEFAULT_PARAMS.grace_business_days.value,
            DEFAULT_PARAMS.cutoff_date.value,
            CAL,
        )
        assert order["insideWindow"] is (not overdue)
        local = local_time(datetime.fromisoformat(order["clockStartedAt"]))
        business = CAL.is_business_day(local.date())
        late = local.hour >= order["cutoffHour"]
        assert order["baseDayMovedByNonBusinessDay"] is (not business)
        assert (base != local.date()) == (not business or late)
        if business:
            assert order["baseDayMovedByCutoff"] is late
        elif not late:
            assert order["baseDayMovedByCutoff"] is False
    assert checked >= 5
