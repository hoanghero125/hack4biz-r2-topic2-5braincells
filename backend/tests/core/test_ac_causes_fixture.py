"""The mini data set: it loads, it is what its builder writes, it holds no personal data, and no
result changes when the rows of a file are shuffled. No data package needed, except where marked."""

import csv
import filecmp
import json
from pathlib import Path

import pytest

from mra.core.loader import load_dataset
from mra.core.params import DEFAULT_PARAMS
from mra.core.pipeline import run_all
from tests.core.causes_support import (
    EXPECTS,
    MINI,
    assessments,
    mini_dataset,
    mini_run,
    rows,
    shuffled_copy,
    snapshot,
)
from tests.core.mini_scenarios import build_mini, readme
from tests.core.mini_world import COLUMNS

FREE_TEXT = (
    ("data/sales_orders.csv", "customer_name"),
    ("data/sales_orders.csv", "customer_phone_masked"),
    ("data/sales_orders.csv", "ship_city"),
    ("data/sales_orders.csv", "note"),
    ("data/payments.csv", "payer_name"),
    ("data/payments.csv", "description"),
    ("data/merchants.csv", "address"),
    ("data/merchants.csv", "contact_email"),
    ("data/merchants.csv", "bank_account_no"),
    ("data/bank_statement.csv", "account_no"),
    ("data/bank_accounts.csv", "account_no"),
    ("data/settlements.csv", "bank_account_no"),
    ("data/settlement_lines.csv", "description"),
    ("data/gl_journal.csv", "memo"),
    ("data/refunds.csv", "reason_text"),
    ("data/cash_drawer_daily.csv", "note"),
)


def test_the_loader_reads_the_mini_data_set() -> None:
    dataset = mini_dataset()
    assert dataset.merchant_ids() == ("MCH-A", "MCH-B", "MCH-C")
    orders = sum(len(dataset.scope(m).orders) for m in dataset.merchant_ids())
    assert 40 <= orders <= 60
    assert orders == len(EXPECTS)


def test_the_manifest_has_the_md5_and_row_count_of_every_file() -> None:
    manifest = json.loads((MINI / "data" / "_manifest.json").read_text(encoding="utf-8"))
    assert set(manifest["files"]) == set(COLUMNS)
    import hashlib

    for name, info in manifest["files"].items():
        raw = (MINI / name).read_bytes()
        assert hashlib.md5(raw).hexdigest() == info["md5"], name
        assert len(rows(MINI, name)) == info["rows"], name


def test_the_files_are_what_the_builder_writes(tmp_path: Path) -> None:
    builder = build_mini()
    builder.write(tmp_path)
    (tmp_path / "README.md").write_text(readme(builder), encoding="utf-8")
    differing = []
    for path in sorted(tmp_path.rglob("*")):
        if path.is_file():
            other = MINI / path.relative_to(tmp_path)
            if not other.is_file() or not filecmp.cmp(path, other, shallow=False):
                differing.append(path.relative_to(tmp_path).as_posix())
    assert differing == []


def test_no_file_is_kept_under_the_mini_set_that_its_builder_does_not_write(tmp_path: Path) -> None:
    builder = build_mini()
    builder.write(tmp_path)
    (tmp_path / "README.md").write_text(readme(builder), encoding="utf-8")
    written = {p.relative_to(tmp_path).as_posix() for p in tmp_path.rglob("*") if p.is_file()}
    kept = {p.relative_to(MINI).as_posix() for p in MINI.rglob("*") if p.is_file()}
    assert kept == written


def test_the_readme_names_every_order_and_its_expected_result() -> None:
    text = (MINI / "README.md").read_text(encoding="utf-8")
    missing = [e.order for e in EXPECTS.values() if e.order not in text]
    assert missing == []
    assert "Merchant level" in text


def test_every_order_has_an_expected_result_and_every_code_is_covered() -> None:
    from mra.core.classify import CATALOGUE_CODES

    ordered = {o for m in mini_dataset().merchant_ids() for o in mini_dataset().scope(m).orders}
    assert {e.order for e in EXPECTS.values()} == {str(o) for o in ordered}
    primaries = {e.primary for e in EXPECTS.values()}
    assert set(CATALOGUE_CODES) <= primaries
    assert {"NONE", "CAUSE_PENDING"} <= primaries


@pytest.mark.parametrize(("name", "column"), FREE_TEXT)
def test_no_personal_or_free_text_value_is_written(name: str, column: str) -> None:
    values = {r[column] for r in rows(MINI, name)}
    assert values <= {""}, (name, column)


def test_the_few_free_text_cells_of_the_bank_statement_are_neutral() -> None:
    allowed = ("PAYOUT", "INTEREST", "ACCOUNT FEE", "CAPITAL", "TRANSFER", "CHARGEBACK C-")
    texts = [r["description"] for r in rows(MINI, "data/bank_statement.csv")]
    assert all(t.startswith(allowed) for t in texts)
    counterparties = {r["counterparty"] for r in rows(MINI, "data/bank_statement.csv")}
    assert all(
        c.startswith(("DEMO BANK", "OWNER ACCOUNT"))
        or c in {"THIRD PARTY", "OTHER PARTY", "ONEPAY"}
        or c in {"VIETQR", "VNPAY", "MOMO", "SHOPEE", "TIKTOK", "JNT", "BANK_TRANSFER"}
        for c in counterparties
    )


def test_the_headers_equal_the_packages_schema_by_construction() -> None:
    for name, header in COLUMNS.items():
        with (MINI / name).open(encoding="utf-8-sig", newline="") as handle:
            assert next(csv.reader(handle)) == header.split(","), name


@pytest.mark.data
def test_the_headers_equal_the_organisers_files(data_root: Path) -> None:
    for name in COLUMNS:
        with (data_root / name).open(encoding="utf-8-sig", newline="") as handle:
            theirs = next(csv.reader(handle))
        with (MINI / name).open(encoding="utf-8-sig", newline="") as handle:
            assert next(csv.reader(handle)) == theirs, name


@pytest.mark.data
def test_no_row_is_copied_from_the_organisers_data(data_root: Path) -> None:
    for name in (
        "data/sales_orders.csv",
        "data/payments.csv",
        "data/settlements.csv",
        "data/bank_statement.csv",
        "reference/merchant_provider_contracts.csv",
    ):
        theirs = {tuple(sorted(r.items())) for r in rows(data_root, name)}
        ours = {tuple(sorted(r.items())) for r in rows(MINI, name)}
        assert theirs & ours == set(), name


# --- a result does not depend on the order of rows -----


@pytest.mark.parametrize("name", sorted(COLUMNS))
def test_shuffling_the_rows_of_one_file_changes_no_result(name: str, tmp_path: Path) -> None:
    copy = shuffled_copy(MINI, tmp_path / "copy", seed=17, only=name)
    after = run_all(load_dataset(copy), DEFAULT_PARAMS)
    assert snapshot(after) == snapshot(mini_run())


def test_shuffling_the_rows_of_every_file_changes_no_result(tmp_path: Path) -> None:
    copy = shuffled_copy(MINI, tmp_path / "copy", seed=3)
    after = run_all(load_dataset(copy), DEFAULT_PARAMS)
    before = assessments(mini_run())
    now = assessments(after)
    assert {
        o: (a.primary, a.exposure_vnd, a.difference_type, [f.finding_id for f in a.findings])
        for o, a in now.items()
    } == {
        o: (a.primary, a.exposure_vnd, a.difference_type, [f.finding_id for f in a.findings])
        for o, a in before.items()
    }
    assert snapshot(after) == snapshot(mini_run())


@pytest.mark.parametrize("seed", [1, 2, 5, 11, 29, 101, 2026, 90210])
def test_shuffling_every_file_under_any_seed_changes_no_result(seed: int, tmp_path: Path) -> None:
    copy = shuffled_copy(MINI, tmp_path / "copy", seed=seed)
    assert snapshot(run_all(load_dataset(copy), DEFAULT_PARAMS)) == snapshot(mini_run())


def test_two_runs_over_the_same_data_are_identical() -> None:
    again = run_all(mini_dataset(), DEFAULT_PARAMS)
    assert snapshot(again) == snapshot(mini_run())
