"""`mra assess`: the summary says every catalogue code is implemented, drops the caveats that no
longer apply, and prints the same totals as the run. Runs on the mini data set without the
package, and on the package where marked."""

import csv
import os
import re
import shutil
import subprocess
import sys
import tomllib
from collections import Counter, defaultdict
from pathlib import Path

import pytest

from mra.cli import EXIT_NO_DATA
from mra.core.classify import CATALOGUE_CODES
from tests.core.causes_support import EXPECTS, MINI
from tests.core.mini_scenarios import MERCHANT_LEVEL
from tests.core.package_copy import edit_rows

COMMAND = "import sys; from mra.cli import main; sys.exit(main())"
EXPECTATIONS = tomllib.loads(
    (Path(__file__).resolve().parents[1] / "data_expectations.toml").read_text(encoding="utf-8")
)
CAVEATS = (
    "not yet assessed",
    "not classified",
    "not checked",
    "not complete",
    "none means no difference found by the implemented codes",
)
LEVEL_WORDS = {
    "PERIOD_COST_ADJUSTMENT": ("period cost", "adjustment"),
    "BANK_INTEREST": ("bank interest", "interest"),
    "BANK_FEE": ("bank fee", "account fee"),
    "OWNER_TOPUP": ("owner top", "top-up", "topup"),
    "UNEXPLAINED": ("unexplained",),
    "SHORT_CASH_DAY": ("short cash day",),
}


def assess(data: Path, out: Path) -> subprocess.CompletedProcess[str]:
    env = {k: v for k, v in os.environ.items() if k != "MRA_DATA_DIR"}
    return subprocess.run(
        [sys.executable, "-c", COMMAND, "assess", "--data", str(data), "--out", str(out)],
        cwd=out.parent,
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=300,
        check=False,
    )


def lines_of(text: str) -> list[str]:
    return [re.sub(r"[\s_]+", " ", ln.lower()) for ln in text.splitlines()]


def shows(line: str, value: int) -> bool:
    plain, grouped = str(abs(value)), f"{abs(value):,}"
    return any(
        re.search(rf"(?<![\d,.]){re.escape(form)}(?![\d,])", line) for form in (plain, grouped)
    )


def has_line(lines: list[str], words: tuple[str, ...] | str, *values: int) -> bool:
    options = (words,) if isinstance(words, str) else words
    return any(any(w in ln for w in options) and all(shows(ln, v) for v in values) for ln in lines)


def check_summary(
    stdout: str,
    types: dict[str, int],
    codes: dict[str, tuple[int, int]],
    owed: int,
    held: int,
    labels: dict[str, tuple[int, int]],
    level: dict[str, tuple[int, int]],
) -> None:
    lines = lines_of(stdout)
    low = " ".join(lines)
    assert any(
        "implemented" in ln and ("all" in ln or "every" in ln) and "catalogue" in ln for ln in lines
    ), "the output must say that all catalogue codes are implemented"
    assert not [c for c in CAVEATS if c in low]
    assert not any("book only causes" in ln and "not" in ln for ln in lines)
    for kind, count in types.items():
        assert has_line([ln for ln in lines if kind.lower() in ln], kind.lower(), count), kind
    for code, (orders, exposure) in codes.items():
        want = [orders] if exposure == 0 else [orders, exposure]
        assert has_line(lines, code.lower().replace("_", " "), *want), code
    assert has_line(lines, "owed", owed)
    assert has_line(lines, "held", held)
    for label, (orders, exposure) in labels.items():
        want = [orders] if exposure == 0 else [orders, exposure]
        assert has_line(lines, label.lower().replace("_", " "), *want), label
    for kind, (items, amount) in level.items():
        want = [items] if amount == 0 else [items, amount]
        assert has_line(lines, LEVEL_WORDS[kind], *want), kind


def mini_totals() -> tuple[
    dict[str, int], dict[str, tuple[int, int]], int, int, dict[str, tuple[int, int]]
]:
    types = Counter(e.difference for e in EXPECTS.values())
    codes: dict[str, list[int]] = defaultdict(lambda: [0, 0])
    for e in EXPECTS.values():
        codes[e.primary][0] += 1
        codes[e.primary][1] += e.exposure or 0
    owed = sum(e.exposure or 0 for e in EXPECTS.values() if (e.exposure or 0) > 0)
    held = -sum(e.exposure or 0 for e in EXPECTS.values() if (e.exposure or 0) < 0)
    labels = {}
    for label in ("ASSUMED_CARD_RAIL", "CONFLICTING_EVIDENCE", "REPORTING_CONVENTION"):
        carrying = [e for e in EXPECTS.values() if label in e.labels]
        labels[label] = (len(carrying), sum(e.exposure or 0 for e in carrying))
    return (
        dict(types),
        {c: (v[0], v[1]) for c, v in codes.items() if c in CATALOGUE_CODES},
        owed,
        held,
        labels,
    )


def read(out: Path) -> tuple[list[str], list[list[str]]]:
    with out.open(encoding="utf-8", newline="") as handle:
        table = list(csv.reader(handle))
    return table[0], table[1:]


@pytest.fixture(scope="module")
def mini_result(
    tmp_path_factory: pytest.TempPathFactory,
) -> tuple[subprocess.CompletedProcess[str], Path]:
    out = tmp_path_factory.mktemp("assess-mini") / "assessments.csv"
    return assess(MINI, out), out


def test_the_command_runs_on_the_mini_data_set(
    mini_result: tuple[subprocess.CompletedProcess[str], Path],
) -> None:
    done, out = mini_result
    assert done.returncode == 0
    assert "Traceback" not in done.stderr
    header, rows = read(out)
    assert len(rows) == len(EXPECTS)
    by_order = {r[1]: r for r in rows}
    for e in EXPECTS.values():
        row = by_order[e.order]
        assert row[2] == e.primary
        assert row[3] == e.difference
        assert row[7] == ("" if e.exposure is None else str(e.exposure))


def test_the_summary_says_every_catalogue_code_is_implemented_and_drops_the_old_caveats(
    mini_result: tuple[subprocess.CompletedProcess[str], Path],
) -> None:
    done, _ = mini_result
    low = " ".join(lines_of(done.stdout))
    assert "implemented" in low
    assert not [c for c in CAVEATS if c in low]
    assert all(code.lower().replace("_", " ") in low for code in CATALOGUE_CODES)


def test_the_summary_totals_of_the_mini_data_set_equal_the_hand_worked_ones(
    mini_result: tuple[subprocess.CompletedProcess[str], Path],
) -> None:
    done, _ = mini_result
    types, codes, owed, held, labels = mini_totals()
    level = {k: (n, amount) for k, n, amount, _ in MERCHANT_LEVEL}
    check_summary(done.stdout, types, codes, owed, held, labels, level)


def count_after(lines: list[str], words: str) -> list[str]:
    return [ln for ln in lines if words in ln]


def test_the_summary_prints_the_cause_pending_and_the_not_assessed_counts(
    mini_result: tuple[subprocess.CompletedProcess[str], Path],
) -> None:
    done, _ = mini_result
    lines = lines_of(done.stdout)
    pending = sum(e.primary == "CAUSE_PENDING" for e in EXPECTS.values())
    assert pending > 0
    assert has_line(count_after(lines, "cause pending"), "cause pending", pending)
    assert has_line(count_after(lines, "not assessed"), "not assessed", 0)


def test_a_package_without_a_statement_column_is_an_error_line_and_the_no_data_exit_code(
    tmp_path: Path,
) -> None:
    package = tmp_path / "copy"
    shutil.copytree(MINI, package)
    edit_rows(
        package,
        "data/bank_statement.csv",
        lambda table: [
            [cell for k, cell in enumerate(row) if k != table[0].index("bank_name")]
            for row in table
        ],
    )
    done = assess(package, tmp_path / "out.csv")
    assert done.returncode == EXIT_NO_DATA
    assert "Traceback" not in done.stderr
    assert done.stderr.lower().startswith("error")
    assert "bank_name" in done.stderr
    assert not (tmp_path / "out.csv").exists()


def package_with_refunds_on_the_short_day(tmp_path: Path) -> Path:
    package = tmp_path / "copy"
    shutil.copytree(MINI, package)
    with (package / "data/payments.csv").open(encoding="utf-8-sig", newline="") as handle:
        payments = list(csv.reader(handle))

    def refunds(table: list[list[str]]) -> list[list[str]]:
        head = table[0]
        added = []
        for n, order in enumerate(("ORD-0022", "ORD-0023", "ORD-0024"), start=1):
            pay = next(r for r in payments if r[2] == order)
            row = {
                "refund_id": f"RFD-T{n}",
                "payment_id": pay[0],
                "order_id": order,
                "merchant_id": pay[1],
                "provider_refund_id": f"PRF-T{n}",
                "requested_at": "2026-09-08T18:00:00+07:00",
                "completed_at": "2026-09-08T18:30:00+07:00",
                "status": "completed",
                "amount_vnd": "10000",
                "reason_code": "CUSTOMER_RETURN",
                "reason_text": "",
            }
            added.append([row[c] for c in head])
        return [*table, *added]

    edit_rows(package, "data/refunds.csv", refunds)
    return package


def test_the_cause_pending_count_and_part_cover_every_order_carrying_the_label(
    tmp_path: Path,
) -> None:
    package = package_with_refunds_on_the_short_day(tmp_path)
    out = tmp_path / "out.csv"
    done = assess(package, out)
    assert done.returncode == 0
    header, rows = read(out)
    labelled = [r for r in rows if "CAUSE_PENDING" in r[header.index("labels")]]
    exposure = sum(int(r[header.index("exposure_vnd")] or 0) for r in labelled)
    # two unmatched transfers, a refund on a delivered order, ORD-0022, ORD-0023 and the carrier
    assert len(labelled) == 6
    count = re.findall(r"^Cause pending (\d+) orders", done.stdout, re.M)
    assert count == [str(len(labelled))]
    part = re.findall(r"^\s*CAUSE_PENDING: (\d+) orders, exposure (-?[\d,]+)", done.stdout, re.M)
    assert part == [(str(len(labelled)), f"{exposure:,}")]


def test_the_summary_counts_every_order_carrying_the_cause_pending_label(tmp_path: Path) -> None:
    from mra.core.loader import load_dataset
    from mra.core.params import DEFAULT_PARAMS
    from mra.core.pipeline import run_all
    from mra.core.sizing import MoneyLabel

    package = package_with_refunds_on_the_short_day(tmp_path)
    run = run_all(load_dataset(package), DEFAULT_PARAMS)
    carrying = [
        a
        for m in run.merchant_runs.values()
        for a in m.assessments.values()
        if MoneyLabel.CAUSE_PENDING in a.labels
    ]
    assert len(carrying) == 6
    assert run.summary.cause_pending_count == 6
    assert run.summary.by_label[MoneyLabel.CAUSE_PENDING].orders == 6


@pytest.fixture(scope="module")
def data_result(
    data_root: Path, tmp_path_factory: pytest.TempPathFactory
) -> tuple[subprocess.CompletedProcess[str], Path]:
    out = tmp_path_factory.mktemp("assess-data") / "assessments.csv"
    return assess(data_root, out), out


@pytest.mark.data
def test_the_summary_totals_on_the_package_equal_the_study(
    data_result: tuple[subprocess.CompletedProcess[str], Path],
) -> None:
    done, out = data_result
    assert done.returncode == 0
    totals = EXPECTATIONS["totals"]
    position = EXPECTATIONS["position"]
    codes = {c: (totals[c]["orders"], totals[c]["exposure_vnd"]) for c in CATALOGUE_CODES}
    labels = {k: (v["orders"], v["exposure_vnd"]) for k, v in EXPECTATIONS["labels"].items()}
    level = {k: (v["items"], v["amount_vnd"]) for k, v in EXPECTATIONS["merchant_level"].items()}
    check_summary(
        done.stdout,
        dict(EXPECTATIONS["difference_types"]),
        codes,
        position["owed_to_merchants_vnd"],
        position["held_for_customers_vnd"],
        labels,
        level,
    )
    _, rows = read(out)
    assert len(rows) == 2_400
    assert Counter(r[3] for r in rows) == EXPECTATIONS["difference_types"]


@pytest.mark.data
def test_the_summary_on_the_package_prints_zero_cause_pending_and_zero_not_assessed(
    data_result: tuple[subprocess.CompletedProcess[str], Path],
) -> None:
    done, _ = data_result
    lines = lines_of(done.stdout)
    assert has_line(count_after(lines, "cause pending"), "cause pending", 0)
    assert has_line(count_after(lines, "not assessed"), "not assessed", 0)
