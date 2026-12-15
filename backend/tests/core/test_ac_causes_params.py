"""The precedence parameter, the catalogue constants, exactness and repeatability."""

import tomllib
from pathlib import Path

import pytest

from mra.core import classify
from mra.core.classify import CATALOGUE_CODES, IMPLEMENTED_CODES
from mra.core.loader import load_dataset
from mra.core.params import DEFAULT_PARAMS
from mra.core.pipeline import run_all
from tests.core.assess_builders import DataRun, load_data_run, timed_run_all
from tests.core.causes_support import EXPECTS, MINI, shuffled_copy, snapshot
from tests.core.test_ac_money import core_sources

DECISION = (
    "ORDER_MAPPING_ERROR",
    "DUPLICATE_CAPTURE",
    "CANCEL_NOT_REFUNDED",
    "FALSE_PAYMENT_SUCCESS",
    "CHARGEBACK",
    "REFUND_NOT_SYNCED",
    "PAYOUT_NETTING",
    "SHIPPING_OMITTED",
    "FEE_OVERCHARGE",
    "PROVIDER_HOLD",
    "PARTIAL_PAYMENT",
    "TRANSFER_UNMATCHED",
    "COD_NOT_REMITTED",
    "SETTLEMENT_LATE",
    "CASH_DRAWER_SHORT",
    "STALE_FEE_SCHEDULE",
    "FEE_NOT_ACCRUED",
    "COMMISSION_NOT_ACCRUED",
    "WITHHOLDING_NOT_ACCRUED",
    "PLATFORM_SUBSIDY_MISSING",
    "IN_TRANSIT",
)


def test_the_precedence_lists_every_code_of_the_catalogue_exactly_once() -> None:
    listed = DEFAULT_PARAMS.primary_precedence.value
    assert len(listed) == len(set(listed)) == 21
    assert set(listed) == set(CATALOGUE_CODES)


def test_the_precedence_is_the_one_decided() -> None:
    assert DEFAULT_PARAMS.primary_precedence.value == DECISION


def test_the_catalogue_constants_are_the_twenty_one_codes_and_all_are_implemented() -> None:
    assert len(CATALOGUE_CODES) == len(set(CATALOGUE_CODES)) == 21
    assert set(IMPLEMENTED_CODES) == set(CATALOGUE_CODES)
    for code in CATALOGUE_CODES:
        assert getattr(classify, code) == code


def test_the_mini_catalogue_carries_the_packages_attributes() -> None:
    import csv

    with (MINI / "reference" / "root_causes.csv").open(encoding="utf-8-sig", newline="") as handle:
        table = {r["root_cause_code"]: r for r in csv.DictReader(handle)}
    assert set(table) == {*CATALOGUE_CODES, "NONE"}
    assert {c for c, r in table.items() if r["is_exception"] == "1"} == set(CATALOGUE_CODES) - {
        "IN_TRANSIT"
    }


@pytest.mark.parametrize("name", ["bank_lines.py", "tie.py"])
def test_the_new_modules_are_covered_by_the_no_float_test(name: str) -> None:
    assert name in {p.name for p in core_sources()}


def test_every_amount_of_the_mini_assessments_is_an_integer() -> None:
    from tests.core.causes_support import assessments, mini_run

    for a in assessments(mini_run()).values():
        for value in (a.entitlement_vnd, a.money_received_vnd, a.exposure_vnd, a.book_gap_vnd):
            assert value is None or type(value) is int
    assert len(EXPECTS) > 40


@pytest.fixture(scope="module")
def data(data_root: Path) -> DataRun:
    return load_data_run(data_root)


@pytest.mark.data
def test_a_full_run_on_the_package_takes_under_sixty_seconds(
    data: DataRun, data_root: Path
) -> None:
    assert data.run.summary is not None
    assert timed_run_all(data_root) < 60.0


@pytest.mark.data
def test_two_runs_on_the_package_are_identical(data: DataRun, data_root: Path) -> None:
    again = run_all(data.dataset, DEFAULT_PARAMS)
    assert snapshot(again) == snapshot(data.run)
    assert again.run_id == data.run.run_id


@pytest.mark.data
def test_shuffling_the_rows_of_the_package_changes_no_result(
    data: DataRun, data_root: Path, tmp_path: Path
) -> None:
    from tests.core.package_copy import copy_package

    source = copy_package(data_root, tmp_path / "source")
    copy = shuffled_copy(source, tmp_path / "shuffled", seed=11)
    after = run_all(load_dataset(copy), DEFAULT_PARAMS)
    assert snapshot(after) == snapshot(data.run)
    assert tomllib is not None
