"""assess AC-9: `mra assess --out <file>` on the data package. Skipped without it."""

import csv
import os
import re
import subprocess
import sys
from pathlib import Path

import pytest

from mra.core.classify import IMPLEMENTED_CODES
from mra.core.sizing import DifferenceType
from tests.core.assess_builders import DataRun, load_data_run, read_rows

COMMAND = "import sys; from mra.cli import main; sys.exit(main())"

# One column per concept; the header names are matched by the word that names the concept.
COLUMN_PATTERNS = {
    "merchant": r"^merchant",
    "order": r"^order",
    "primary": r"primary",
    "difference": r"difference",
    "entitlement": r"entitlement",
    "basis": r"basis",
    "received": r"received",
    "exposure": r"exposure",
    "labels": r"^labels?$",
    "review": r"review",
}
PERSONAL_COLUMNS = (
    ("data/sales_orders.csv", "customer_name"),
    ("data/sales_orders.csv", "customer_phone_masked"),
    ("data/payments.csv", "payer_name"),
    ("data/bank_accounts.csv", "account_no"),
    ("data/bank_accounts.csv", "account_name"),
    ("data/merchants.csv", "bank_account_no"),
    ("data/merchants.csv", "bank_account_name"),
    ("data/settlements.csv", "bank_account_no"),
    ("data/bank_statement.csv", "account_no"),
    # free-text and address columns
    ("data/sales_orders.csv", "note"),
    ("data/sales_orders.csv", "ship_city"),
    ("data/payments.csv", "description"),
    ("data/payments.csv", "failure_reason"),
    ("data/settlement_lines.csv", "description"),
    ("data/bank_statement.csv", "description"),
    ("data/bank_statement.csv", "counterparty"),
    ("data/gl_journal.csv", "memo"),
    ("data/refunds.csv", "reason_text"),
    ("data/ops_tickets.csv", "symptom"),
    ("data/ops_tickets.csv", "latest_note"),
    ("data/cash_drawer_daily.csv", "note"),
)


def run_assess(out: Path, data_root: Path) -> subprocess.CompletedProcess[str]:
    env = {k: v for k, v in os.environ.items() if k != "MRA_DATA_DIR"}
    env["MRA_DATA_DIR"] = str(data_root)
    return subprocess.run(
        [sys.executable, "-c", COMMAND, "assess", "--out", str(out)],
        cwd=out.parent,
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=300,
        check=False,
    )


@pytest.fixture(scope="module")
def result(
    data_root: Path, tmp_path_factory: pytest.TempPathFactory
) -> tuple[subprocess.CompletedProcess[str], Path]:
    out = tmp_path_factory.mktemp("assess") / "assessments.csv"
    return run_assess(out, data_root), out


@pytest.fixture(scope="module")
def data(data_root: Path) -> DataRun:
    return load_data_run(data_root)


def rows_of(out: Path) -> tuple[list[str], list[list[str]]]:
    with out.open(encoding="utf-8", newline="") as handle:
        table = list(csv.reader(handle))
    return table[0], table[1:]


def normalised(text: str) -> str:
    return re.sub(r"[\s_]+", " ", text.lower())


def column(header: list[str], concept: str) -> int:
    hits = [i for i, name in enumerate(header) if re.search(COLUMN_PATTERNS[concept], name.lower())]
    assert len(hits) == 1, concept
    return hits[0]


@pytest.mark.data
def test_assess_ac9_the_command_succeeds(
    result: tuple[subprocess.CompletedProcess[str], Path],
) -> None:
    done, out = result
    code = done.returncode
    traceback = "Traceback" in done.stderr
    assert code == 0
    assert not traceback
    assert out.is_file()


@pytest.mark.data
def test_assess_ac9_the_file_has_one_row_per_order_with_the_ten_columns(
    result: tuple[subprocess.CompletedProcess[str], Path],
) -> None:
    _, out = result
    header, rows = rows_of(out)
    indexes = {concept: column(header, concept) for concept in COLUMN_PATTERNS}
    assert len(header) == 10
    assert len(set(indexes.values())) == 10
    assert len(rows) == 2_400
    assert all(len(r) == 10 for r in rows)
    orders = [r[indexes["order"]] for r in rows]
    assert len(set(orders)) == 2_400
    assert all(r[indexes["merchant"]] for r in rows)


@pytest.mark.data
def test_assess_ac9_the_rows_agree_with_the_run(
    result: tuple[subprocess.CompletedProcess[str], Path], data: DataRun
) -> None:
    _, out = result
    header, rows = rows_of(out)
    ix = {concept: column(header, concept) for concept in COLUMN_PATTERNS}
    by_order = {r[ix["order"]].lstrip("'"): r for r in rows}
    assessments = {o: a for m in data.run.merchant_runs.values() for o, a in m.assessments.items()}
    assert set(by_order) == set(assessments)
    wrong = 0
    for order_id, a in assessments.items():
        row = by_order[order_id]
        exposure = "" if a.exposure_vnd is None else str(a.exposure_vnd)
        wrong += row[ix["primary"]].lstrip("'") != a.primary
        wrong += row[ix["difference"]] != a.difference_type.value
        wrong += row[ix["exposure"]].lstrip("'") != exposure
        wrong += row[ix["review"]].lower() not in (
            {"true", "1", "yes"} if a.always_review else {"false", "0", "no"}
        )
    assert wrong == 0


@pytest.mark.data
def test_assess_ac9_the_fixed_orders_appear_with_their_figures(
    result: tuple[subprocess.CompletedProcess[str], Path],
) -> None:
    _, out = result
    header, rows = rows_of(out)
    ix = {concept: column(header, concept) for concept in COLUMN_PATTERNS}
    by_order = {r[ix["order"]]: r for r in rows}
    cod = by_order["ORD-00047"]
    assert cod[ix["primary"]] == "COD_NOT_REMITTED"
    assert cod[ix["difference"]] == "LOSS"
    assert cod[ix["exposure"]] == "418460"
    assert by_order["ORD-02186"][ix["difference"]] == "DELAY"
    assert by_order["ORD-01482"][ix["review"]].lower() in {"true", "1", "yes"}


@pytest.mark.data
def test_assess_ac9_the_summary_counts_by_difference_type_and_by_implemented_code(
    result: tuple[subprocess.CompletedProcess[str], Path], data: DataRun
) -> None:
    done, _ = result
    lines = done.stdout.splitlines()
    summary = data.run.summary

    def has_line(name: str, count: int) -> bool:
        return any(
            re.search(rf"\b{re.escape(name)}\b", ln)
            and re.search(rf"(?<![\d,]){count}(?![\d,])", ln)
            for ln in lines
        )

    missing_types = [
        t.value
        for t in DifferenceType
        if summary.orders_by_difference_type.get(t, 0)
        and not has_line(t.value, summary.orders_by_difference_type[t])
    ]
    missing_codes = [c for c in IMPLEMENTED_CODES if not has_line(c, summary.by_code[c].orders)]
    assert missing_types == []
    assert missing_codes == []


@pytest.mark.data
def test_assess_ac9_the_summary_prints_the_pending_and_unassessed_counts(
    result: tuple[subprocess.CompletedProcess[str], Path], data: DataRun
) -> None:
    done, _ = result
    lines = [normalised(ln) for ln in done.stdout.splitlines()]
    pending = data.run.summary.cause_pending_count
    unassessed = data.run.summary.not_yet_assessed_count

    def counted(words: str, count: int) -> bool:
        return any(words in ln and re.search(rf"(?<![\d,]){count}(?![\d,])", ln) for ln in lines)

    assert pending > 0
    assert unassessed > 0
    assert counted("cause pending", pending)
    assert counted("not yet assessed", unassessed)


@pytest.mark.data
def test_assess_ac9_the_output_names_the_implemented_codes_and_says_bank_lines_are_not_classified(
    result: tuple[subprocess.CompletedProcess[str], Path],
) -> None:
    done, _ = result
    text = normalised(done.stdout)
    missing = [c for c in IMPLEMENTED_CODES if c not in done.stdout]
    assert missing == []
    assert "implemented" in text
    assert "bank line" in text
    assert "not classified" in text
    assert "complete" in text


@pytest.mark.data
def test_assess_ac9_no_buyer_personal_data_is_in_the_file_or_the_output(
    result: tuple[subprocess.CompletedProcess[str], Path], data_root: Path
) -> None:
    done, out = result
    produced = out.read_text(encoding="utf-8") + "\n" + done.stdout + "\n" + done.stderr
    values: set[str] = set()
    for name, field in PERSONAL_COLUMNS:
        values |= {
            r[field].strip() for r in read_rows(data_root, name) if len(r[field].strip()) >= 6
        }
    leaked = sum(1 for value in values if value in produced)
    assert len(values) > 1_000
    assert leaked == 0


@pytest.mark.data
def test_assess_ac8_the_output_says_what_none_covers(
    result: tuple[subprocess.CompletedProcess[str], Path],
) -> None:
    done, _ = result
    said = "NONE means no difference found by the implemented codes" in done.stdout
    assert said
