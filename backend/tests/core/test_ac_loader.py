"""AC-2 (and AC-12 for the policy table): the loader, on the data package."""

import csv
import dataclasses
import json
import shutil
from collections.abc import Iterator
from dataclasses import FrozenInstanceError
from datetime import date, datetime
from pathlib import Path
from typing import Any

import pytest

from mra.core.loader import Dataset, DatasetError, load_dataset, load_practice_set
from mra.core.params import DEFAULT_PARAMS
from mra.core.records import MerchantId, OrderId
from mra.core.scope import MerchantScope

pytestmark = pytest.mark.data


@pytest.fixture(scope="module")
def dataset(data_root: Path) -> Dataset:
    return load_dataset(data_root)


def scopes(dataset: Dataset) -> Iterator[MerchantScope]:
    for merchant_id in dataset.merchant_ids():
        yield dataset.scope(merchant_id)


def records(scope: MerchantScope) -> Iterator[Any]:
    yield scope.merchant
    yield from scope.orders.values()
    yield from scope.payments
    yield from scope.settlements.values()
    yield from scope.settlement_lines
    yield from scope.bank_lines
    yield from scope.journal
    yield from scope.receivables.values()
    yield from scope.shipments.values()
    yield from scope.refunds
    yield from scope.cash_days
    yield from scope.contracts


def manifest_rows(root: Path) -> dict[str, int]:
    manifest = json.loads((root / "data" / "_manifest.json").read_text(encoding="utf-8"))
    return {name: int(info["rows"]) for name, info in manifest["files"].items()}


# --- shape ----------------------------------------------------------------------------------


def test_ac2_forty_merchants(dataset: Dataset) -> None:
    ids = dataset.merchant_ids()
    assert len(ids) == 40
    assert len(set(ids)) == 40


def test_ac2_every_record_in_a_scope_belongs_to_that_merchant(dataset: Dataset) -> None:
    for merchant_id in dataset.merchant_ids():
        scope = dataset.scope(merchant_id)
        assert scope.merchant.merchant_id == merchant_id
        for record in records(scope):
            assert record.merchant_id == merchant_id


def test_ac2_scope_mappings_are_keyed_by_the_record_order_id(dataset: Dataset) -> None:
    for scope in scopes(dataset):
        for order_id, order in scope.orders.items():
            assert order.order_id == order_id
        for order_id, shipment in scope.shipments.items():
            assert shipment.order_id == order_id
        for order_id, receivable in scope.receivables.items():
            assert receivable.order_id == order_id


def test_ac2_orders_over_all_scopes_total_2400_without_overlap(dataset: Dataset) -> None:
    seen: list[OrderId] = []
    for scope in scopes(dataset):
        seen.extend(scope.orders)
    assert len(seen) == 2_400
    assert len(set(seen)) == 2_400


def test_ac2_no_row_is_lost_across_the_scopes(data_root: Path, dataset: Dataset) -> None:
    expected = manifest_rows(data_root)
    totals = {
        "data/payments.csv": 0,
        "data/refunds.csv": 0,
        "data/cod_shipments.csv": 0,
        "data/settlements.csv": 0,
        "data/settlement_lines.csv": 0,
        "data/bank_statement.csv": 0,
        "data/gl_journal.csv": 0,
        "data/ar_subledger.csv": 0,
        "data/cash_drawer_daily.csv": 0,
        "reference/merchant_provider_contracts.csv": 0,
    }
    for scope in scopes(dataset):
        totals["data/payments.csv"] += len(scope.payments)
        totals["data/refunds.csv"] += len(scope.refunds)
        totals["data/cod_shipments.csv"] += len(scope.shipments)
        totals["data/settlements.csv"] += len(scope.settlements)
        totals["data/settlement_lines.csv"] += len(scope.settlement_lines)
        totals["data/bank_statement.csv"] += len(scope.bank_lines)
        totals["data/gl_journal.csv"] += len(scope.journal)
        totals["data/ar_subledger.csv"] += len(scope.receivables)
        totals["data/cash_drawer_daily.csv"] += len(scope.cash_days)
        totals["reference/merchant_provider_contracts.csv"] += len(scope.contracts)
    for name, count in totals.items():
        assert count == expected[name], name


def test_ac2_reference_tables_are_loaded(data_root: Path, dataset: Dataset) -> None:
    expected = manifest_rows(data_root)
    assert len(dataset.reference.sla_policies) == expected["reference/sla_policies.csv"]
    assert len(dataset.reference.root_causes) == expected["reference/root_causes.csv"]
    assert len(dataset.reference.accounts) == expected["reference/chart_of_accounts.csv"]


# --- types ----------------------------------------------------------------------------------


def test_ac2_money_is_int(dataset: Dataset) -> None:
    checked = 0
    for scope in scopes(dataset):
        for record in records(scope):
            for field in dataclasses.fields(record):
                if field.name.endswith("_vnd"):
                    value = getattr(record, field.name)
                    assert value is None or type(value) is int, (type(record), field.name)
                    checked += 1
    assert checked > 10_000


def test_ac2_timestamps_are_timezone_aware(dataset: Dataset) -> None:
    checked = 0
    for scope in scopes(dataset):
        for record in records(scope):
            for field in dataclasses.fields(record):
                value = getattr(record, field.name)
                if field.name.endswith("_at") or isinstance(value, datetime):
                    assert value is None or (
                        isinstance(value, datetime) and value.utcoffset() is not None
                    ), (type(record), field.name)
                    checked += 1
    assert checked > 10_000


def test_ac2_dates_are_dates_not_datetimes(dataset: Dataset) -> None:
    checked = 0
    for scope in scopes(dataset):
        for record in records(scope):
            for field in dataclasses.fields(record):
                if field.name.endswith("_date") or field.name in {"effective_from", "effective_to"}:
                    value = getattr(record, field.name)
                    if value is not None:
                        assert type(value) is date, (type(record), field.name)
                        checked += 1
    assert checked > 5_000


def test_ac2_empty_cells_are_none_never_empty_strings(dataset: Dataset) -> None:
    for scope in scopes(dataset):
        for record in records(scope):
            for field in dataclasses.fields(record):
                assert getattr(record, field.name) != "", (type(record), field.name)


def test_ac2_empty_cells_do_occur_as_none(dataset: Dataset) -> None:
    payments = [p for scope in scopes(dataset) for p in scope.payments]
    assert any(p.completed_at is None for p in payments)
    assert any(p.failure_reason is None for p in payments)


def test_ac2_records_are_frozen(dataset: Dataset) -> None:
    scope = dataset.scope(dataset.merchant_ids()[0])
    order = next(iter(scope.orders.values()))
    with pytest.raises(FrozenInstanceError):
        order.gmv_vnd = 1  # type: ignore[misc]


def test_ac2_scope_mappings_are_read_only(dataset: Dataset) -> None:
    scope = dataset.scope(dataset.merchant_ids()[0])
    order = next(iter(scope.orders.values()))
    with pytest.raises(TypeError):
        scope.orders[order.order_id] = order  # type: ignore[index]


def test_ac2_practice_set_rows(data_root: Path) -> None:
    rows = load_practice_set(data_root)
    assert len(rows) == 50
    assert len({r.order_id for r in rows}) == 50
    by_id = {r.order_id: r for r in rows}
    blank = by_id[OrderId("ORD-00060")]
    assert blank.contractual_net_vnd is None
    assert blank.expected_payout_date is None
    row = by_id[OrderId("ORD-00107")]
    assert row.contractual_net_vnd == 672_034
    assert row.expected_payout_date == date(2026, 9, 7)


def test_ac12_contract_sla_and_cutoff_agree_with_the_policy_table(dataset: Dataset) -> None:
    policies = {(p.provider_code, p.method_code): p for p in dataset.reference.sla_policies}
    assert policies
    for scope in scopes(dataset):
        for row in scope.contracts:
            policy = policies[(row.provider_code, row.method_code)]
            assert row.sla_business_days == policy.sla_business_days
            assert row.cutoff_hour == policy.cutoff_hour_local
    for policy in policies.values():
        assert policy.grace_business_days == DEFAULT_PARAMS.grace_business_days.value


# --- integrity ------------------------------------------------------------------------------


def copy_package(root: Path, dest: Path) -> Path:
    """Copy the manifest, every file it lists and the practice set; never the original."""
    names = [*manifest_rows(root), "data/_manifest.json", "practice_set/practice_t2_payouts.csv"]
    for name in names:
        target = dest / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(root / name, target)
    return dest


def test_ac2_an_unaltered_copy_loads(data_root: Path, tmp_path: Path) -> None:
    copy = copy_package(data_root, tmp_path / "pkg")
    assert len(load_dataset(copy).merchant_ids()) == 40


@pytest.mark.parametrize(
    "name",
    ["data/payments.csv", "data/sales_orders.csv", "reference/merchant_provider_contracts.csv"],
)
def test_ac2_one_altered_byte_raises_dataset_error(
    data_root: Path, tmp_path: Path, name: str
) -> None:
    copy = copy_package(data_root, tmp_path / "pkg")
    target = copy / name
    content = bytearray(target.read_bytes())
    position = next(i for i in range(len(content) // 2, len(content)) if 0x30 <= content[i] <= 0x38)
    content[position] += 1  # a digit stays a digit; the row count does not change
    target.write_bytes(bytes(content))
    with pytest.raises(DatasetError):
        load_dataset(copy)


@pytest.mark.parametrize(
    "name",
    ["data/refunds.csv", "data/sales_orders.csv", "reference/sla_policies.csv"],
)
def test_ac2_a_missing_file_raises_dataset_error(
    data_root: Path, tmp_path: Path, name: str
) -> None:
    copy = copy_package(data_root, tmp_path / "pkg")
    (copy / name).unlink()
    with pytest.raises(DatasetError):
        load_dataset(copy)


def test_ac2_a_missing_manifest_raises_dataset_error(data_root: Path, tmp_path: Path) -> None:
    copy = copy_package(data_root, tmp_path / "pkg")
    (copy / "data" / "_manifest.json").unlink()
    with pytest.raises(DatasetError):
        load_dataset(copy)


def test_ac2_a_row_removed_from_a_file_raises_dataset_error(
    data_root: Path, tmp_path: Path
) -> None:
    copy = copy_package(data_root, tmp_path / "pkg")
    target = copy / "data" / "refunds.csv"
    with target.open(encoding="utf-8-sig", newline="") as handle:
        rows = list(csv.reader(handle))
    with target.open("w", encoding="utf-8", newline="") as handle:
        csv.writer(handle).writerows(rows[:-1])
    with pytest.raises(DatasetError):
        load_dataset(copy)


def test_ac2_a_missing_folder_raises_dataset_error(tmp_path: Path) -> None:
    with pytest.raises(DatasetError):
        load_dataset(tmp_path / "nowhere")


def test_ac2_merchant_ids_are_merchant_ids(dataset: Dataset) -> None:
    assert all(isinstance(m, str) and m for m in dataset.merchant_ids())
    first: MerchantId = dataset.merchant_ids()[0]
    assert dataset.scope(first).merchant.merchant_id == first
