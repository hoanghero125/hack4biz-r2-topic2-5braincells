"""Command line behaviour beyond the acceptance tests."""

import csv
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from mra.cli import safe_cell
from tests.core.package_copy import MANIFEST, PRACTICE, copy_package, edit_bytes, edit_rows

COMMAND = "import sys; from mra.cli import main; sys.exit(main())"
GATE_PREFIX = "PRACTICE SET GATE:"


def run_mra(
    args: list[str], cwd: Path, data: Path | None = None
) -> subprocess.CompletedProcess[str]:
    env = {k: v for k, v in os.environ.items() if k != "MRA_DATA_DIR"}
    if data is not None:
        env["MRA_DATA_DIR"] = str(data)
    return subprocess.run(
        [sys.executable, "-c", COMMAND, *args],
        cwd=cwd,
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=300,
        check=False,
    )


def has(text: str, needle: str) -> bool:
    """Whether `needle` is in `text`. Bind the result to a name and assert the name: pytest
    prints the arguments of a call made inside a failing assert, and `text` may hold file
    content."""
    return needle in text


@pytest.mark.parametrize("text", ["=1+1", "+1", "-1", "@SUM", "\tx", "\rx"])
def test_text_that_a_spreadsheet_would_run_gets_a_leading_quote(text: str) -> None:
    assert safe_cell(text) == "'" + text


@pytest.mark.parametrize("text", ["ORD-00001", "MCH-001", "", "418460"])
def test_ordinary_text_is_written_as_it_is(text: str) -> None:
    assert safe_cell(text) == text


@pytest.mark.data
def test_forecast_into_a_missing_folder_is_an_error_not_a_traceback(
    data_root: Path, tmp_path: Path
) -> None:
    out = tmp_path / "nowhere" / "out.csv"
    result = run_mra(["forecast", "--out", str(out)], tmp_path, data_root)
    code = result.returncode
    cannot_write = result.stderr.startswith("error: cannot write")
    traceback = has(result.stderr, "Traceback")
    assert code == 3
    assert cannot_write
    assert not traceback


@pytest.mark.data
def test_a_changed_practice_row_fails_the_gate_with_exit_1(data_root: Path, tmp_path: Path) -> None:
    pkg = copy_package(data_root, tmp_path / "pkg")

    def change_first_net(rows: list[list[str]]) -> list[list[str]]:
        col = rows[0].index("contractual_net_vnd")
        target = next(r for r in rows[1:] if r[col])
        target[col] = str(int(target[col]) + 1)
        return rows

    edit_rows(pkg, PRACTICE, change_first_net)
    result = run_mra(["check", "--data", str(pkg)], tmp_path)
    code = result.returncode
    lines = result.stdout.splitlines()
    count = len(lines)
    gate_line = count > 0 and lines[0] == f"{GATE_PREFIX} net 49 of 50, date 50 of 50"
    mismatch_line = count > 1 and lines[1].startswith("MISMATCH ORD-")
    assert code == 1
    assert gate_line
    assert count == 2
    assert mismatch_line


@pytest.mark.data
def test_a_practice_order_that_is_not_in_the_data_is_a_mismatch(
    data_root: Path, tmp_path: Path
) -> None:
    pkg = copy_package(data_root, tmp_path / "pkg")
    edit_rows(pkg, PRACTICE, lambda rows: [*rows, ["ORD-99999", "", ""]])
    result = run_mra(["check", "--data", str(pkg)], tmp_path)
    code = result.returncode
    lines = result.stdout.splitlines()
    gate_line = len(lines) > 0 and lines[0] == f"{GATE_PREFIX} net 50 of 51, date 50 of 51"
    missing_line = len(lines) > 1 and lines[1] == "MISMATCH ORD-99999: not in the data"
    assert code == 1
    assert gate_line
    assert missing_line


@pytest.mark.data
def test_an_empty_practice_set_is_invalid_data_with_exit_2(data_root: Path, tmp_path: Path) -> None:
    pkg = copy_package(data_root, tmp_path / "pkg")
    edit_rows(pkg, PRACTICE, lambda rows: rows[:1])
    result = run_mra(["check", "--data", str(pkg)], tmp_path)
    code = result.returncode
    gate = has(result.stdout, GATE_PREFIX)
    named = has(result.stderr, "practice set")
    assert code == 2
    assert not gate
    assert named


@pytest.mark.data
def test_a_file_that_is_not_utf8_exits_2_without_printing_its_content(
    data_root: Path, tmp_path: Path
) -> None:
    pkg = copy_package(data_root, tmp_path / "pkg")
    edit_bytes(pkg, "data/sales_orders.csv", lambda raw: raw + b"\xff\n")
    names: set[str] = set()
    with data_root.joinpath("data/sales_orders.csv").open(encoding="utf-8-sig", newline="") as fh:
        names = {row["customer_name"] for row in csv.DictReader(fh)}
    result = run_mra(["check", "--data", str(pkg)], tmp_path)
    code = result.returncode
    size = len(result.stderr.encode("utf-8"))
    leaked = any(has(result.stderr, name) for name in names if len(name) > 5)
    assert code == 2
    assert size < 300
    assert not leaked


@pytest.mark.data
def test_a_word_in_an_amount_cell_exits_2_without_printing_the_word(
    data_root: Path, tmp_path: Path
) -> None:
    pkg = copy_package(data_root, tmp_path / "pkg")

    def break_amount(rows: list[list[str]]) -> list[list[str]]:
        rows[5][rows[0].index("amount_vnd")] = "SECRETWORD"
        return rows

    edit_rows(pkg, "data/payments.csv", break_amount)
    result = run_mra(["check", "--data", str(pkg)], tmp_path)
    code = result.returncode
    echoed = has(result.stderr, "SECRETWORD")
    named = has(result.stderr, "data/payments.csv")
    assert code == 2
    assert not echoed
    assert named


@pytest.mark.data
def test_the_forecast_file_quotes_an_id_that_a_spreadsheet_would_run(
    data_root: Path, tmp_path: Path
) -> None:
    pkg = copy_package(data_root, tmp_path / "pkg")

    def rename_last_order(rows: list[list[str]]) -> list[list[str]]:
        rows[-1][rows[0].index("order_id")] = "=EVIL1"
        return rows

    edit_rows(pkg, "data/sales_orders.csv", rename_last_order)
    with pkg.joinpath("data/merchants.csv").open(encoding="utf-8-sig", newline="") as handle:
        merchant = list(csv.DictReader(handle))[-1]["merchant_id"]

    def rename_merchant(rows: list[list[str]]) -> list[list[str]]:
        col = rows[0].index("merchant_id")
        for row in rows[1:]:
            if row[col] == merchant:
                row[col] = "=" + merchant
        return rows

    manifest = json.loads(pkg.joinpath(MANIFEST).read_text(encoding="utf-8"))
    for name in manifest["files"]:
        with pkg.joinpath(name).open(encoding="utf-8-sig", newline="") as handle:
            header = next(csv.reader(handle))
        if "merchant_id" in header:
            edit_rows(pkg, name, rename_merchant)
    out = tmp_path / "out.csv"
    result = run_mra(["forecast", "--out", str(out), "--data", str(pkg)], tmp_path)
    code = result.returncode
    assert code == 0
    with out.open(encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle))
    order_ids = {row["order_id"] for row in rows}
    merchant_ids = {row["merchant_id"] for row in rows}
    quoted_order = "'=EVIL1" in order_ids
    bare_order = "=EVIL1" in order_ids
    quoted_merchant = "'=" + merchant in merchant_ids
    bare_merchant = "=" + merchant in merchant_ids
    assert quoted_order
    assert not bare_order
    assert quoted_merchant
    assert not bare_merchant


@pytest.mark.data
def test_a_row_with_too_few_columns_exits_2_with_file_and_row(
    data_root: Path, tmp_path: Path
) -> None:
    pkg = copy_package(data_root, tmp_path / "pkg")
    edit_rows(pkg, "data/payments.csv", lambda rows: [*rows[:5], rows[5][:-1], *rows[6:]])
    result = run_mra(["check", "--data", str(pkg)], tmp_path)
    code = result.returncode
    named = has(result.stderr, "data/payments.csv")
    row = has(result.stderr, "row 5")
    traceback = has(result.stderr, "Traceback")
    assert code == 2
    assert named
    assert row
    assert not traceback
