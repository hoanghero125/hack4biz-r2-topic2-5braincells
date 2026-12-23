"""The export `mra figures --out <folder>` and the committed `docs/generated/` files.

The command is driven through `mra.cli.main`; every file is written under pytest's own folder,
never into `docs/generated/`. The committed files are read by the drift tests only.

Every value of a figures table on the mini data set is a literal worked out by hand from the
fixture's README and files (the arithmetic is in `test_ac_measures.py`, beside the same figures).
A percent is `numerator/denominator = bps // 100 . bps % 100 (two digits) %`, the bps rounded half
up: 18/25 is 7,200 bps, 72.00%; 18/19 is (360,000 + 19) // 38 = 9,474 bps, 94.74%.

The modules under test are imported inside each test or fixture.
"""

import hashlib
import os
import re
import shutil
from pathlib import Path
from typing import Any

import pytest

from mra.cli import main
from mra.core.params import DEFAULT_PARAMS
from mra.core.pipeline import RULES_VERSION
from tests.api.support import signed_in
from tests.core.measures_support import GENERATED, MINI, markdown_tables, split_row

TABLE_HEADINGS = (
    "## 1. Orders and match rates",
    "## 2. Deductions (breakdowns over paid orders)",
    "## 3. Fee rates (settled orders)",
    "## 4. Settlement speed",
    "## 5. Unresolved and open exposure",
    "## 6. Ageing",
    "## 7. Overview",
    "## 8. Credits (merchant level)",
    "## 9. Channel recommendation (rules only)",
)

SCOPES = ("ALL", "MCH-A", "MCH-B", "MCH-C")
CHANNELS = {
    "ALL": ("POS", "SHOPEE", "TIKTOK", "WEB"),
    "MCH-A": ("POS", "SHOPEE", "WEB"),
    "MCH-B": ("POS", "TIKTOK", "WEB"),
    "MCH-C": ("POS", "SHOPEE", "WEB"),
}
PROVIDERS = {
    "ALL": (
        "BANK_TRANSFER",
        "CASH",
        "JNT",
        "MOMO",
        "NO_PAYMENT",
        "ONEPAY",
        "SHOPEE",
        "TIKTOK",
        "VIETQR",
        "VNPAY",
    ),
    "MCH-A": ("CASH", "MOMO", "SHOPEE", "VIETQR", "VNPAY"),
    "MCH-B": ("NO_PAYMENT", "TIKTOK", "VIETQR", "VNPAY"),
    "MCH-C": ("BANK_TRANSFER", "JNT", "ONEPAY", "SHOPEE", "VNPAY"),
}


def run_command(argv: list[str], capsys: pytest.CaptureFixture[str]) -> tuple[int, str, str]:
    capsys.readouterr()
    code = main(argv)
    captured = capsys.readouterr()
    return code, captured.out, captured.err


def export_mini(out: Path, capsys: pytest.CaptureFixture[str]) -> tuple[str, str]:
    """Run the export on the mini data set into `out`; the exit code must be 0. Returns what the
    command printed on standard output."""
    code, stdout, stderr = run_command(["figures", "--out", str(out), "--data", str(MINI)], capsys)
    assert code == 0, stderr
    return stdout, stderr


@pytest.fixture(scope="module")
def mini_export(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """One export of the mini data set for the tests that only read it: its folder."""
    out = tmp_path_factory.mktemp("figures-mini") / "generated"
    code = main(["figures", "--out", str(out), "--data", str(MINI)])
    assert code == 0
    return out


def figures_text(out: Path) -> str:
    return (out / "figures.md").read_text(encoding="utf-8")


# --- AC-13 on mini: the files ------------------------------------------------------------------


def test_ac13_the_command_writes_both_files_and_prints_one_line(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    out = tmp_path / "generated"  # does not exist: the command creates it
    stdout, _ = export_mini(out, capsys)
    assert sorted(p.name for p in out.iterdir()) == ["figures.md", "rules.md"]
    lines = [line for line in stdout.split("\n") if line]
    assert len(lines) == 1
    assert re.fullmatch(r"FIGURES WRITTEN: 3 merchants, run [0-9a-f]{16}", lines[0]), lines[0]


def test_ac13_two_runs_give_byte_identical_files(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    first, second = tmp_path / "first", tmp_path / "second"
    export_mini(first, capsys)
    export_mini(second, capsys)
    for name in ("figures.md", "rules.md"):
        assert (first / name).read_bytes() == (second / name).read_bytes(), name


def test_ac13_running_again_into_the_same_folder_replaces_the_files_whole(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    out = tmp_path / "generated"
    export_mini(out, capsys)
    before = {name: (out / name).read_bytes() for name in ("figures.md", "rules.md")}
    (out / "figures.md").write_text("stale\n", encoding="utf-8")
    export_mini(out, capsys)
    assert {name: (out / name).read_bytes() for name in before} == before


@pytest.mark.parametrize("name", ["figures.md", "rules.md"])
def test_ac13_the_files_are_clean_text(mini_export: Path, name: str) -> None:
    raw = (mini_export / name).read_bytes()
    assert not raw.startswith(b"\xef\xbb\xbf"), "a byte-order mark"
    assert b"\r" not in raw
    text = raw.decode("utf-8")
    assert text.endswith("\n") and not text.endswith("\n\n")  # exactly one newline at the end
    assert [n for n, line in enumerate(text.split("\n"), 1) if line != line.rstrip(" \t")] == []


def test_ac13_the_figures_name_no_order(mini_export: Path) -> None:
    assert "ORD-" not in figures_text(mini_export)


def test_ac13_the_header_table_holds_the_checksum_rules_version_run_id_cutoff_and_limits(
    mini_export: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    text = figures_text(mini_export)
    assert text.startswith("# REVIA figures\n")
    header = text.split("\n## 1.")[0]
    rows = [split_row(line) for line in header.split("\n") if line.startswith("|")]
    rows = [row for row in rows if not set("".join(row)) <= set("-: ")]
    digest = hashlib.sha256((MINI / "data" / "_manifest.json").read_bytes()).hexdigest()
    from mra.core.vpbank import packaged_reference

    # sha256 of the terms file, a newline and the service map file
    reference_digest = packaged_reference().digest
    # the run id that `mra assess` prints for the same package
    code, stdout, stderr = run_command(
        ["assess", "--out", str(tmp_path / "assess.csv"), "--data", str(MINI)], capsys
    )
    assert code == 0, stderr
    match = re.match(r"Run ([0-9a-f]+):", stdout)
    assert match is not None
    assert rows == [
        ["Item", "Value"],
        ["Data checksum (sha256 of data/_manifest.json)", digest],
        ["Rules version", RULES_VERSION],
        ["Run id", match.group(1)],
        ["Cut-off date", "2026-12-02"],
        ["Minimum sample", "5 orders in a rate's sample; 5 settled orders for a row's low volume"],
        ["Ageing buckets", "0-30, 31-60, 61-90, 91+ days"],
        ["Recommendation version", "recommend-2"],
        ["VPBank reference digest", reference_digest],
    ]


def test_ac13_the_run_id_printed_is_the_run_id_of_the_header(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    out = tmp_path / "generated"
    stdout, _ = export_mini(out, capsys)
    printed = re.search(r"run ([0-9a-f]+)", stdout)
    assert printed is not None
    assert f"| Run id | {printed.group(1)} |" in figures_text(out)


def test_ac13_the_figures_have_eight_tables_in_order(mini_export: Path) -> None:
    text = figures_text(mini_export)
    headings = [line for line in text.split("\n") if line.startswith("## ")]
    assert tuple(headings) == TABLE_HEADINGS
    assert "Money is whole VND." in text  # the note on the figures' format after the header table


def test_ac13_every_table_starts_with_scope_group_key(mini_export: Path) -> None:
    tables = markdown_tables(figures_text(mini_export))
    assert tuple(tables) == TABLE_HEADINGS
    for heading, rows in tables.items():
        assert rows[0][:3] == ["Scope", "Group", "Key"], heading
        assert len(rows) > 1, heading


def _expected_keys() -> list[tuple[str, str, str]]:
    keys: list[tuple[str, str, str]] = []
    for scope in SCOPES:
        keys.append((scope, "all", "ALL"))
        keys += [(scope, "channel", key) for key in CHANNELS[scope]]
        keys += [(scope, "provider", key) for key in PROVIDERS[scope]]
    return keys


def test_ac13_the_rows_of_tables_one_to_seven_come_in_the_stated_order(
    mini_export: Path,
) -> None:
    tables = markdown_tables(figures_text(mini_export))
    expected = _expected_keys()
    for heading in TABLE_HEADINGS[:7]:
        rows = tables[heading][1:]
        assert [(r[0], r[1], r[2]) for r in rows] == expected, heading


def test_ac13_table_eight_has_one_row_per_scope(mini_export: Path) -> None:
    rows = markdown_tables(figures_text(mini_export))[TABLE_HEADINGS[7]][1:]
    assert [(r[0], r[1], r[2]) for r in rows] == [(scope, "all", "ALL") for scope in SCOPES]


def _row(out: Path, table: int, scope: str, group: str, key: str) -> list[str]:
    for cells in markdown_tables(figures_text(out))[TABLE_HEADINGS[table - 1]][1:]:
        if cells[:3] == [scope, group, key]:
            return cells[3:]
    raise AssertionError(f"no row {scope} {group} {key} in table {table}")


def test_ac13_table_one_orders_and_match_rates(mini_export: Path) -> None:
    out = mini_export
    # orders, in transit, not assessed, due, money matched, fully matched
    assert _row(out, 1, "MCH-A", "all", "ALL") == [
        "26", "1", "0", "25", "18/25 = 72.00%", "13/25 = 52.00%",
    ]  # fmt: skip
    assert _row(out, 1, "MCH-A", "channel", "SHOPEE") == [
        "6", "0", "0", "6", "5/6 = 83.33%", "4/6 = 66.67%",
    ]  # fmt: skip
    # a sample below 5 orders is marked: MCH-A's WEB channel has 2 orders, ORD-0002 matched
    assert _row(out, 1, "MCH-A", "channel", "WEB") == [
        "2", "0", "0", "2", "1/2 = 50.00% (low)", "1/2 = 50.00% (low)",
    ]  # fmt: skip
    assert _row(out, 1, "MCH-B", "all", "ALL") == [
        "16", "4", "0", "12", "4/12 = 33.33%", "3/12 = 25.00%",
    ]  # fmt: skip
    assert _row(out, 1, "ALL", "all", "ALL") == [
        "55", "7", "0", "48", "27/48 = 56.25%", "19/48 = 39.58%",
    ]  # fmt: skip


def test_ac13_table_two_deductions(mini_export: Path) -> None:
    out = mini_export
    # paid orders; payment fee, commission, withholding, shipping, penalties as taken and as the
    # contract says (pairs); total taken, total by contract; by contract on an assumed card rail;
    # second-capture fees; other deductions; period costs
    assert _row(out, 2, "MCH-A", "all", "ALL") == [
        "18",
        "41,526", "41,526",
        "102,400", "102,400",
        "19,200", "19,200",
        "15,000", "15,000",
        "30,000", "15,000",
        "208,126", "193,126",
        "0", "4,400", "0", "50,000",
    ]  # fmt: skip
    assert _row(out, 2, "MCH-A", "provider", "SHOPEE")[-1] == "50,000"
    assert _row(out, 2, "MCH-A", "channel", "SHOPEE")[-1] == "-"  # a period cost is no channel's
    assert _row(out, 2, "MCH-C", "all", "ALL")[12:14] == ["95,224", "3,520"]


def test_ac13_table_three_fee_rates(mini_export: Path) -> None:
    out = mini_export
    # settled orders, gross receivable, effective fee, contract fee, total deduction rate, low
    # volume
    assert _row(out, 3, "MCH-A", "all", "ALL") == [
        "16",
        "3,625,000",
        "143,926/3,625,000 = 3.97%",
        "143,926/3,625,000 = 3.97%",
        "208,126/3,625,000 = 5.74%",
        "no",
    ]
    # MCH-C's contract fee rests on the assumed card rail and says so
    assert _row(out, 3, "MCH-C", "all", "ALL") == [
        "7",
        "1,790,000",
        "99,204/1,790,000 = 5.54%",
        "95,224/1,790,000 = 5.32% ASSUMED_CARD_RAIL",
        "99,204/1,790,000 = 5.54%",
        "no",
    ]
    # two settled orders: below the minimum sample
    assert _row(out, 3, "MCH-A", "provider", "VIETQR") == [
        "2",
        "295,000",
        "0/295,000 = 0.00% (low)",
        "0/295,000 = 0.00% (low)",
        "0/295,000 = 0.00% (low)",
        "yes",
    ]


def test_ac13_table_four_settlement_speed(mini_export: Path) -> None:
    # paid orders, median days, max days, on time, unpaid past grace
    assert _row(mini_export, 4, "MCH-A", "all", "ALL") == ["18", "1.0", "4", "18/19 = 94.74%", "1"]


def test_ac13_table_five_unresolved_and_open_exposure(mini_export: Path) -> None:
    # LOSS, EXCESS, BOOKKEEPING, DELAY, then owed and its five parts' four labelled columns after
    # the contractual one, then held the same way
    assert _row(mini_export, 5, "MCH-A", "all", "ALL") == [
        "4", "3", "5", "0",
        "283,020", "75,000", "178,020", "0", "0", "30,000",
        "842,520", "842,520", "0", "0", "0", "0",
    ]  # fmt: skip


def test_ac13_table_six_ageing(mini_export: Path) -> None:
    out = mini_export
    # owed 0-30, 31-60, 61-90, 91+, oldest owed, held 0-30, 31-60, 61-90, 91+, oldest held
    assert _row(out, 6, "MCH-A", "all", "ALL") == [
        "0", "0", "283,020", "0", "85", "0", "0", "842,520", "0", "84",
    ]  # fmt: skip
    # nothing is held on the SHOPEE channel: the oldest held is written `-`
    assert _row(out, 6, "MCH-A", "channel", "SHOPEE") == [
        "0", "0", "15,000", "0", "79", "0", "0", "0", "0", "-",
    ]  # fmt: skip


def test_ac13_table_seven_overview(mini_export: Path) -> None:
    # earned and its labelled parts (projection, assumed rail, conflicting, convention), received,
    # matched orders and amount, on the way orders and amount, needs action orders and amount,
    # not assessed orders
    assert _row(mini_export, 7, "MCH-A", "all", "ALL") == [
        "4,381,038", "396,084", "0", "0", "320,000",
        "4,722,474",
        "13", "2,065,294", "1", "218,064", "12", "1,125,540", "0",
    ]  # fmt: skip


def test_ac13_table_eight_credits(mini_export: Path) -> None:
    out = mini_export
    # sales, refund batches, chargebacks, bank interest, owner top-ups, other credits
    assert _row(out, 8, "MCH-A", "all", "ALL") == [
        "4,182,474", "120,000", "0", "95,000", "0", "0",
    ]  # fmt: skip
    assert _row(out, 8, "ALL", "all", "ALL") == [
        "8,196,866", "120,000", "350,000", "435,000", "5,000,000", "350,000",
    ]  # fmt: skip


def test_ac13_the_rules_file_lists_every_parameter_in_field_order(
    mini_export: Path,
) -> None:
    import dataclasses

    from mra.core.params import DEFAULT_CREDIT_PARAMS, DEFAULT_RECOMMEND_PARAMS

    text = (mini_export / "rules.md").read_text(encoding="utf-8")
    lines = text.split("\n")
    assert lines[0] == "# REVIA rule parameters"
    assert f"Rules version: `{RULES_VERSION}`" in lines
    assert "Recommendation version: `recommend-2`" in lines
    start = lines.index("| Key | Value | Kind | Source |")
    rows = [split_row(line) for line in lines[start + 2 :] if line.startswith("|")]
    assert [row[0] for row in rows] == [
        *(f.name for f in dataclasses.fields(DEFAULT_PARAMS)),
        *(f.name for f in dataclasses.fields(DEFAULT_RECOMMEND_PARAMS)),
        *(f.name for f in dataclasses.fields(DEFAULT_CREDIT_PARAMS)),
    ]
    assert {row[2] for row in rows} <= {"BINDING", "OURS"}
    assert "| cutoff_date | 2026-12-02 | BINDING | Appendix A |" in lines


# --- AC-13 without data ------------------------------------------------------------------------


def test_ac13_without_data_the_command_exits_2_and_creates_nothing(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    empty = tmp_path / "empty"
    empty.mkdir()
    out = tmp_path / "does-not-exist"
    code, stdout, stderr = run_command(["figures", "--out", str(out), "--data", str(empty)], capsys)
    assert code == 2
    assert stderr.startswith("error:")
    assert "FIGURES WRITTEN" not in stdout
    assert not out.exists()


def test_ac13_without_data_an_existing_folder_is_left_as_it_was(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    empty = tmp_path / "empty"
    empty.mkdir()
    out = tmp_path / "generated"
    out.mkdir()
    (out / "notes.txt").write_text("keep me\n", encoding="utf-8")
    code, _, stderr = run_command(["figures", "--out", str(out), "--data", str(empty)], capsys)
    assert code == 2
    assert stderr.startswith("error:")
    assert sorted(p.name for p in out.iterdir()) == ["notes.txt"]  # not even rules.md
    assert (out / "notes.txt").read_text(encoding="utf-8") == "keep me\n"


def test_ac13_a_missing_data_folder_exits_2_and_creates_nothing(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    out = tmp_path / "does-not-exist"
    code, _, stderr = run_command(
        ["figures", "--out", str(out), "--data", str(tmp_path / "nowhere")], capsys
    )
    assert code == 2
    assert stderr.startswith("error:")
    assert not out.exists()


# --- AC-13: a failed write leaves both files as they were; a symlink is never written through ----

OLD_FIGURES = b"old figures\n"
OLD_RULES = b"old rules\n"


def test_ac13_when_rules_md_cannot_be_written_the_command_exits_3_and_figures_md_is_unchanged(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    out = tmp_path / "generated"
    out.mkdir()
    (out / "figures.md").write_bytes(OLD_FIGURES)
    (out / "rules.md").mkdir()  # a folder where the file belongs: it cannot be replaced by a file
    code, stdout, stderr = run_command(["figures", "--out", str(out), "--data", str(MINI)], capsys)
    assert code == 3
    assert stderr.startswith("error:")
    assert "FIGURES WRITTEN" not in stdout
    assert (out / "figures.md").read_bytes() == OLD_FIGURES
    assert (out / "rules.md").is_dir()


def _lookalike_temporaries(out: Path) -> dict[str, bytes]:
    """Put files in `out` whose names look like the export's temporary files, the exact names a
    run of this very process would use among them; returns each name with its content."""
    pid = os.getpid()
    names = [
        f".figures.md.{pid}.tmp",
        f".rules.md.{pid}.tmp",
        ".figures.md.1.tmp",
        ".rules.md.1.tmp",
        ".figures.md.abc123.tmp",
        ".rules.md.abc123.tmp",
    ]
    files = {name: f"keep {name}\n".encode() for name in names}
    for name, content in files.items():
        (out / name).write_bytes(content)
    return files


def _assert_lookalikes_kept(out: Path, files: dict[str, bytes], others: set[str]) -> None:
    for name, content in files.items():
        assert (out / name).is_file(), name
        assert (out / name).read_bytes() == content, name
    # nothing of the run's own is left behind
    assert {p.name for p in out.glob("*.tmp")} == set(files)
    assert {p.name for p in out.iterdir()} == set(files) | others


def test_ac13_files_already_named_like_temporary_files_are_left_as_they_were_after_a_run(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    out = tmp_path / "generated"
    out.mkdir()
    files = _lookalike_temporaries(out)
    code, _, stderr = run_command(["figures", "--out", str(out), "--data", str(MINI)], capsys)
    assert code == 0, stderr
    _assert_lookalikes_kept(out, files, {"figures.md", "rules.md"})


def test_ac13_files_already_named_like_temporary_files_are_left_as_they_were_after_a_failed_run(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    out = tmp_path / "generated"
    out.mkdir()
    (out / "figures.md").write_bytes(OLD_FIGURES)
    (out / "rules.md").mkdir()  # the run fails: a folder where the file belongs
    files = _lookalike_temporaries(out)
    code, _, _ = run_command(["figures", "--out", str(out), "--data", str(MINI)], capsys)
    assert code == 3
    assert (out / "figures.md").read_bytes() == OLD_FIGURES
    assert (out / "rules.md").is_dir()
    _assert_lookalikes_kept(out, files, {"figures.md", "rules.md"})


def test_ac13_files_named_like_temporary_files_survive_a_run_that_fails_while_moving_files(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    out = tmp_path / "generated"
    out.mkdir()
    (out / "figures.md").write_bytes(OLD_FIGURES)
    (out / "rules.md").write_bytes(OLD_RULES)
    files = _lookalike_temporaries(out)
    real_replace = os.replace
    calls: list[int] = []

    def second_move_fails(src: Any, dst: Any) -> None:
        calls.append(1)
        if len(calls) == 2:
            raise PermissionError("simulated")
        real_replace(src, dst)

    monkeypatch.setattr(os, "replace", second_move_fails)
    code, _, _ = run_command(["figures", "--out", str(out), "--data", str(MINI)], capsys)
    monkeypatch.undo()
    assert code == 3
    assert (out / "rules.md").read_bytes() == OLD_RULES
    _assert_lookalikes_kept(out, files, {"figures.md", "rules.md"})


@pytest.mark.parametrize("linked", ["figures.md", "rules.md"])
def test_ac13_a_symlinked_target_exits_3_and_nothing_is_written_through_it(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], linked: str
) -> None:
    out = tmp_path / "generated"
    out.mkdir()
    victim = tmp_path / "victim.txt"
    victim.write_bytes(b"not a figures file\n")
    plain = "rules.md" if linked == "figures.md" else "figures.md"
    (out / linked).symlink_to(victim)
    (out / plain).write_bytes(OLD_FIGURES)
    code, stdout, stderr = run_command(["figures", "--out", str(out), "--data", str(MINI)], capsys)
    assert code == 3
    assert stderr.startswith("error:")
    assert "FIGURES WRITTEN" not in stdout
    assert victim.read_bytes() == b"not a figures file\n"
    assert (out / linked).is_symlink()
    assert (out / plain).read_bytes() == OLD_FIGURES  # the other file is not replaced either


def test_ac13_after_a_successful_run_neither_file_is_a_symlink(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    out = tmp_path / "generated"
    out.mkdir()
    (out / "figures.md").write_bytes(OLD_FIGURES)
    (out / "rules.md").write_bytes(OLD_RULES)
    export_mini(out, capsys)
    for name in ("figures.md", "rules.md"):
        assert (out / name).is_file() and not (out / name).is_symlink(), name
        assert not (out / name).read_bytes().startswith(b"old "), name


# --- AC-13: a data value that could change the table is refused before anything is written -----

# A channel or provider code is a Key cell. Besides letters, digits, `_`, `.` and `-`, nothing may
# reach the file: a line break would end the table and a bracket or a space would add Markdown.
# `ZQX` marks the value so that the test can see that it is never printed.
BAD_KEYS = [
    "ZQX\n\n## Injected heading\n\n[click](http://example.invalid)",
    "ZQX\r\nrow",
    "ZQX[x](http://example.invalid)",
    "ZQX one",
    "ZQX|two",
    "ZQX<b>",
]


def _package_with(tmp_path: Path, name: str, column: str, value: str) -> Path:
    """A copy of the mini data set whose first order row (or payment row) of the file has `value`
    in `column`."""
    from tests.core.package_copy import edit_rows

    pkg = tmp_path / "package"
    shutil.copytree(MINI, pkg)

    def edit(rows: list[list[str]]) -> list[list[str]]:
        rows[1][rows[0].index(column)] = value
        return rows

    edit_rows(pkg, f"data/{name}.csv", edit)
    return pkg


@pytest.mark.parametrize("value", BAD_KEYS)
@pytest.mark.parametrize(
    ("file", "column"), [("sales_orders", "channel_code"), ("payments", "provider_code")]
)
def test_ac13_a_key_with_a_line_break_or_a_character_outside_the_set_exits_2_and_writes_nothing(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], file: str, column: str, value: str
) -> None:
    from tests.core.test_loader_input_rules import NOT_PLAIN

    pkg = _package_with(tmp_path, file, column, value)
    out = tmp_path / "generated"
    code, stdout, stderr = run_command(["figures", "--out", str(out), "--data", str(pkg)], capsys)
    assert code == 2
    # The loader refuses the cell first, for every command, and names the file, the row and the
    # column; the value itself is not printed.
    expected = f"error: data package invalid: data/{file}.csv row 1: column {column} {NOT_PLAIN}\n"
    assert stderr == expected
    assert stderr.count("\n") == 1 and stdout == ""  # one line
    for text in (stdout, stderr):
        assert "ZQX" not in text and "Injected" not in text  # the value is not printed
        assert "\r" not in text and "\n" not in text.rstrip("\n")
    assert not out.exists()


# A colon is a plain identifier for the loader but not a character the figures accept, so a key
# with one passes the loader and is stopped by the figures command's own guard.
@pytest.mark.parametrize(
    ("file", "column"), [("sales_orders", "channel_code"), ("payments", "provider_code")]
)
def test_ac13_a_key_with_a_colon_passes_the_loader_and_is_refused_by_the_command_before_writing(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], file: str, column: str
) -> None:
    pkg = _package_with(tmp_path, file, column, "ZQX:one")
    out = tmp_path / "generated"
    code, stdout, stderr = run_command(["figures", "--out", str(out), "--data", str(pkg)], capsys)
    assert code == 2
    assert stderr == "error: a key value has a character the figures refuse\n"
    assert stdout == ""
    assert "ZQX" not in stderr
    assert not out.exists()


def test_ac13_a_key_outside_the_set_is_refused_by_the_guard_called_below_the_loader() -> None:
    import dataclasses

    from mra.figures import unsafe_column

    m = _mini_measures()
    first, *rest = m.merchants
    for value in BAD_KEYS:
        by_channel = {**first.by_channel, value: next(iter(first.by_channel.values()))}
        changed = dataclasses.replace(
            m, merchants=(dataclasses.replace(first, by_channel=by_channel), *rest)
        )
        assert unsafe_column(changed) == "key", value
        by_provider = {**first.by_provider, value: next(iter(first.by_provider.values()))}
        changed = dataclasses.replace(
            m, merchants=(dataclasses.replace(first, by_provider=by_provider), *rest)
        )
        assert unsafe_column(changed) == "key", value
    by_channel = {**m.by_channel, BAD_KEYS[0]: next(iter(m.by_channel.values()))}
    assert unsafe_column(dataclasses.replace(m, by_channel=by_channel)) == "key"


def test_ac13_a_refused_key_leaves_an_existing_folder_as_it_was(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    pkg = _package_with(tmp_path, "sales_orders", "channel_code", BAD_KEYS[0])
    out = tmp_path / "generated"
    out.mkdir()
    (out / "figures.md").write_bytes(OLD_FIGURES)
    code, _, _ = run_command(["figures", "--out", str(out), "--data", str(pkg)], capsys)
    assert code == 2
    assert [p.name for p in out.iterdir()] == ["figures.md"]
    assert (out / "figures.md").read_bytes() == OLD_FIGURES


BAD_MERCHANT_IDS = ["MCH-A\n\n## Injected heading", "MCH|A", "MCH A", "MCH-Á"]


def _mini_measures() -> Any:
    from mra.figures import dataset_measures
    from tests.core.causes_support import mini_dataset

    return dataset_measures(mini_dataset(), DEFAULT_PARAMS)


def test_ac13_the_mini_measures_hold_no_unsafe_value() -> None:
    from mra.figures import unsafe_column

    assert unsafe_column(_mini_measures()) is None


@pytest.mark.parametrize("merchant_id", BAD_MERCHANT_IDS)
def test_ac13_a_merchant_id_outside_the_set_is_refused_as_scope(merchant_id: str) -> None:
    import dataclasses

    from mra.figures import unsafe_column

    m = _mini_measures()
    first, *rest = m.merchants
    changed = dataclasses.replace(
        m, merchants=(dataclasses.replace(first, merchant_id=merchant_id), *rest)
    )
    assert unsafe_column(changed) == "scope"


# --- AC-13: the ageing columns follow the bucket parameter --------------------------------------


def test_ac13_table_six_columns_and_cells_follow_other_bucket_bounds() -> None:
    import dataclasses

    from mra.figures import dataset_measures, figures_markdown
    from tests.core.causes_support import mini_dataset

    p = dataclasses.replace(
        DEFAULT_PARAMS,
        ageing_bucket_upper_days=dataclasses.replace(
            DEFAULT_PARAMS.ageing_bucket_upper_days, value=(15, 45)
        ),
    )
    text = figures_markdown(dataset_measures(mini_dataset(), p), p)
    rows = markdown_tables(text)["## 6. Ageing"]
    assert rows[0] == [
        "Scope", "Group", "Key",
        "Owed 0-15", "Owed 16-45", "Owed 46+", "Oldest owed (days)",
        "Held 0-15", "Held 16-45", "Held 46+", "Oldest held (days)",
    ]  # fmt: skip
    assert all(len(row) == len(rows[0]) for row in rows)
    # MCH-A: every owed and held amount is 61 days old or more (the default buckets put 283,020
    # and 842,520 in 61-90), so all of it is in the last bucket here; the oldest ages do not move
    row = next(r for r in rows if r[:3] == ["MCH-A", "all", "ALL"])
    assert row[3:] == ["0", "0", "283,020", "85", "0", "0", "842,520", "84"]


# --- AC-13 on the organisers' data -------------------------------------------------------------


@pytest.mark.data
def test_ac13_org_the_figures_name_no_order(
    data_root: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    out = tmp_path / "generated"
    argv = ["figures", "--out", str(out), "--data", str(data_root)]
    code, stdout, stderr = run_command(argv, capsys)
    assert code == 0, stderr
    assert re.fullmatch(r"FIGURES WRITTEN: 40 merchants, run [0-9a-f]{16}\n", stdout), stdout
    assert "ORD-" not in figures_text(out)


# --- AC-14: the committed files and the rules route --------------------------------------------


def test_ac14_rules_file_equals_the_parameters() -> None:
    from mra.figures import rules_markdown

    committed = (GENERATED / "rules.md").read_bytes()
    assert rules_markdown(DEFAULT_PARAMS).encode("utf-8") == committed, (
        "docs/generated/rules.md differs from the rule parameters; run `npm run gen:figures` "
        "and commit the result"
    )


@pytest.mark.data
def test_ac14_figures_file_equals_a_fresh_run(
    data_root: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    out = tmp_path / "generated"
    code, _, stderr = run_command(["figures", "--out", str(out), "--data", str(data_root)], capsys)
    assert code == 0, stderr
    committed = (GENERATED / "figures.md").read_bytes()
    assert (out / "figures.md").read_bytes() == committed, (
        "docs/generated/figures.md differs from a fresh run; run `npm run gen:figures` and "
        "commit the result"
    )


def test_ac14_parameter_rows_are_the_fields_in_order() -> None:
    import dataclasses

    from mra.core.params import Kind, parameter_rows

    rows = parameter_rows(DEFAULT_PARAMS)
    assert [row[0] for row in rows] == [f.name for f in dataclasses.fields(DEFAULT_PARAMS)]
    for key, value, kind, source in rows:
        param = getattr(DEFAULT_PARAMS, key)
        assert isinstance(value, str) and isinstance(kind, Kind)
        assert kind is param.kind and source == param.source


def test_ac14_the_rules_route_lists_exactly_the_parameter_rows() -> None:
    from mra.api.app import create_app
    from mra.core.params import DEFAULT_CREDIT_PARAMS, DEFAULT_RECOMMEND_PARAMS, parameter_rows

    client = signed_in(create_app(None), "DEMO-USER-A-OWNER")
    response = client.get("/api/reference/rules")
    assert response.status_code == 200
    items = response.json()["data"]
    rows = (
        parameter_rows(DEFAULT_PARAMS)
        + parameter_rows(DEFAULT_RECOMMEND_PARAMS)
        + parameter_rows(DEFAULT_CREDIT_PARAMS)
    )
    assert [item["key"] for item in items] == [row[0] for row in rows]
    for item, (key, value, kind, source) in zip(items, rows, strict=True):
        assert item["value"] == value, key
        assert item["kind"] == kind.name, key
        assert item["source"] == source, key


def test_ac14_every_row_of_the_committed_rules_file_is_the_routes_item() -> None:
    from mra.api.app import create_app

    client = signed_in(create_app(None), "DEMO-USER-A-OWNER")
    items = {item["key"]: item for item in client.get("/api/reference/rules").json()["data"]}
    lines = (GENERATED / "rules.md").read_text(encoding="utf-8").split("\n")
    start = lines.index("| Key | Value | Kind | Source |")
    rows = [split_row(line) for line in lines[start + 2 :] if line.startswith("|")]
    assert [row[0] for row in rows] == list(items)
    for key, value, kind, source in rows:
        assert (value, kind, source) == (
            items[key]["value"],
            items[key]["kind"],
            items[key]["source"],
        ), key
        assert kind in ("BINDING", "OURS")
