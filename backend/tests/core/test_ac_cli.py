"""AC-6, AC-7 and AC-8 through the command line; AC-6 and AC-9 when the data is absent."""

import csv
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

COMMAND = "import sys; from mra.cli import main; sys.exit(main())"
GATE_LINE = "PRACTICE SET GATE: net 50 of 50, date 50 of 50"
HEADER = "order_id,merchant_id,contractual_net_vnd,expected_payout_date,reason,labels"


def run_mra(
    args: list[str], cwd: Path, data_dir: Path | None = None
) -> subprocess.CompletedProcess[str]:
    env = {k: v for k, v in os.environ.items() if k != "MRA_DATA_DIR"}
    if data_dir is not None:
        env["MRA_DATA_DIR"] = str(data_dir)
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


def says_data_is_absent(text: str) -> bool:
    lowered = text.lower()
    return "data" in lowered and any(
        w in lowered for w in ("not found", "absent", "missing", "does not exist")
    )


# --- no data (AC-6, AC-9) ---------------------------------------------------------------------


def test_ac6_check_without_data_exits_2_and_says_the_data_is_absent(tmp_path: Path) -> None:
    result = run_mra(["check"], tmp_path)
    assert result.returncode == 2
    assert says_data_is_absent(result.stderr)
    assert GATE_LINE not in result.stdout


def test_ac6_check_with_a_missing_folder_exits_2(tmp_path: Path) -> None:
    result = run_mra(["check", "--data", str(tmp_path / "nowhere")], tmp_path)
    assert result.returncode == 2
    assert says_data_is_absent(result.stderr)


def test_ac6_check_with_data_dir_naming_a_missing_folder_exits_2(tmp_path: Path) -> None:
    result = run_mra(["check"], tmp_path, data_dir=tmp_path / "nowhere")
    assert result.returncode == 2
    assert says_data_is_absent(result.stderr)


def test_ac7_forecast_without_data_exits_2(tmp_path: Path) -> None:
    result = run_mra(["forecast", "--out", str(tmp_path / "out.csv")], tmp_path)
    assert result.returncode == 2
    assert says_data_is_absent(result.stderr)


# --- check on the data (AC-6) -----------------------------------------------------------------


@pytest.mark.data
def test_ac6_check_prints_the_gate_line_first_and_exits_0(data_root: Path, tmp_path: Path) -> None:
    result = run_mra(["check"], tmp_path, data_dir=data_root)
    assert result.returncode == 0, result.stderr
    assert result.stdout.splitlines()[0] == GATE_LINE


@pytest.mark.data
def test_ac6_check_accepts_the_data_option(data_root: Path, tmp_path: Path) -> None:
    result = run_mra(["check", "--data", str(data_root)], tmp_path)
    assert result.returncode == 0, result.stderr
    assert result.stdout.splitlines()[0] == GATE_LINE


@pytest.mark.data
def test_ac6_check_on_a_package_that_fails_its_manifest_exits_2(
    data_root: Path, tmp_path: Path
) -> None:
    copy = tmp_path / "pkg"
    for name in ("data/_manifest.json", "data/payments.csv"):
        (copy / name).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(data_root / name, copy / name)
    content = bytearray((copy / "data" / "payments.csv").read_bytes())
    position = next(i for i in range(len(content) // 2, len(content)) if 0x30 <= content[i] <= 0x38)
    content[position] += 1
    (copy / "data" / "payments.csv").write_bytes(bytes(content))
    result = run_mra(["check", "--data", str(copy)], tmp_path)
    assert result.returncode == 2
    assert result.stderr.strip() != ""
    assert GATE_LINE not in result.stdout


# --- forecast on the data (AC-7, AC-8) --------------------------------------------------------


@pytest.fixture(scope="module")
def forecast_file(data_root: Path, tmp_path_factory: pytest.TempPathFactory) -> Path:
    folder = tmp_path_factory.mktemp("forecast")
    out = folder / "forecast.csv"
    result = run_mra(["forecast", "--out", str(out)], folder, data_dir=data_root)
    assert result.returncode == 0, result.stderr
    return out


@pytest.fixture(scope="module")
def forecast_rows(forecast_file: Path) -> dict[str, dict[str, str]]:
    with forecast_file.open(encoding="utf-8", newline="") as handle:
        return {row["order_id"]: row for row in csv.DictReader(handle)}


@pytest.mark.data
def test_ac7_header_is_exact(forecast_file: Path) -> None:
    first_line = forecast_file.read_text(encoding="utf-8").splitlines()[0]
    assert first_line.lstrip("﻿") == HEADER


@pytest.mark.data
def test_ac7_one_row_per_order(
    forecast_file: Path, forecast_rows: dict[str, dict[str, str]]
) -> None:
    with forecast_file.open(encoding="utf-8", newline="") as handle:
        total = sum(1 for _ in csv.reader(handle)) - 1
    assert total == 2_400
    assert len(forecast_rows) == 2_400


@pytest.mark.data
@pytest.mark.parametrize(
    ("order_id", "net", "day"),
    [
        ("ORD-00047", "418460", "2026-09-14"),
        ("ORD-02186", "120990", "2026-12-02"),
        ("ORD-00373", "922807", "2026-09-15"),
        ("ORD-02095", "1652830", "2026-11-18"),
    ],
)
def test_ac8_known_orders_in_the_file(
    forecast_rows: dict[str, dict[str, str]], order_id: str, net: str, day: str
) -> None:
    row = forecast_rows[order_id]
    assert row["contractual_net_vnd"] == net
    assert row["expected_payout_date"] == day


@pytest.mark.data
def test_ac8_82_rows_have_a_blank_net_and_each_says_why(
    forecast_rows: dict[str, dict[str, str]],
) -> None:
    blanks = [r for r in forecast_rows.values() if r["contractual_net_vnd"] == ""]
    assert len(blanks) == 82
    for row in blanks:
        assert row["reason"] != ""
        assert row["expected_payout_date"] == ""


@pytest.mark.data
@pytest.mark.parametrize("order_id", ["ORD-00223", "ORD-01267", "ORD-01475", "ORD-02156"])
def test_ac7_assumed_card_rail_is_labelled_in_the_file(
    forecast_rows: dict[str, dict[str, str]], order_id: str
) -> None:
    row = forecast_rows[order_id]
    assert "ASSUMED_CARD_RAIL" in row["labels"]
    assert row["contractual_net_vnd"] != ""
    assert row["expected_payout_date"] != ""


@pytest.mark.data
def test_ac7_no_buyer_name_phone_or_free_text_in_the_file(
    data_root: Path, forecast_file: Path
) -> None:
    text = forecast_file.read_text(encoding="utf-8")
    with (data_root / "data" / "sales_orders.csv").open(encoding="utf-8-sig", newline="") as handle:
        orders = list(csv.DictReader(handle))
    forbidden = {
        value
        for row in orders
        for column in ("customer_name", "customer_phone_masked", "note")
        if (value := row[column])
    }
    distinct = len(forbidden)
    assert distinct > 1_000
    leaked_count = sum(1 for value in forbidden if value in text)
    assert leaked_count == 0, f"{leaked_count} buyer values found in the output"
