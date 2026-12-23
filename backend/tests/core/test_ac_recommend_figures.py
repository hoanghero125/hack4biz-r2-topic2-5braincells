"""The generated tables of the channel recommendation: the rule parameters in `rules.md` and the
section 9 of `figures.md` (AC-29 and AC-30 of `ACCEPTANCE_RECOMMEND.md`).

Mini tests export the mini data set into pytest's own folders and read the committed files only;
"data" tests carry the `data` marker and read the committed `figures.md`, which another test
(`test_ac14_figures_file_equals_a_fresh_run`) holds equal to a fresh run on the package. The
counts are those of `backend/tests/data_expectations.toml`. The modules under test are imported
inside each test or fixture.
"""

import tomllib
from collections import Counter
from pathlib import Path
from typing import Any

import pytest

from mra.cli import main
from mra.core.params import DEFAULT_PARAMS
from tests.core.measures_support import GENERATED, MINI, markdown_tables, split_row

HEADING = "## 9. Channel recommendation (rules only)"
COLUMNS = [
    "Scope",
    "Group",
    "Key",
    "Verdict",
    "Rule",
    "KEEP",
    "CHANGE_PROVIDER",
    "ADD",
    "DROP",
    "NOT_ENOUGH_DATA",
]
KINDS = COLUMNS[5:]
EXPECTED = tomllib.loads(
    (Path(__file__).resolve().parents[1] / "data_expectations.toml").read_text(encoding="utf-8")
)["recommendation"]
KIND_OF_RULE = {
    "NOT_ENOUGH_DATA_LOW_VOLUME": "NOT_ENOUGH_DATA",
    "DROP_SMALL_AND_COSTLY": "DROP",
    "CHANGE_PROVIDER_COD_TO_PREPAID": "CHANGE_PROVIDER",
    "ADD_PREPAID_AT_CHECKOUT": "ADD",
    "CHANGE_PROVIDER_FEWER_EXCEPTIONS": "CHANGE_PROVIDER",
    "ADD_ORDER_REFERENCE_QR": "ADD",
    "CHANGE_PROVIDER_CHEAPER_RAIL": "CHANGE_PROVIDER",
    "KEEP_SOUND": "KEEP",
    "KEEP_NO_SUPPORTED_ALTERNATIVE": "KEEP",
    "ADD_SEPARATE_BUSINESS_ACCOUNT": "ADD",
    "ADD_PER_ORDER_QR_FOR_UNTIED_CREDITS": "ADD",
}
# the channels each mini merchant lists (the mini README): orders and contracts together
MINI_CHANNELS = {
    "MCH-A": ["POS", "SHOPEE", "WEB"],
    "MCH-B": ["POS", "TIKTOK", "WEB"],
    "MCH-C": ["POS", "SHOPEE", "WEB"],
}


@pytest.fixture(scope="module")
def mini_export(tmp_path_factory: pytest.TempPathFactory) -> Path:
    out = tmp_path_factory.mktemp("figures-recommend") / "generated"
    assert main(["figures", "--out", str(out), "--data", str(MINI)]) == 0
    return out


def section(path: Path) -> list[list[str]]:
    tables = markdown_tables((path / "figures.md").read_text(encoding="utf-8"))
    assert HEADING in tables
    return tables[HEADING]


def key_of(row: list[str]) -> tuple[str, str, str]:
    return (row[0], row[1], row[2])


def counts(row: list[str]) -> list[int]:
    return [int(cell.replace(",", "")) for cell in row[5:]]


# --- AC-29: rules.md ------------------------------------------------------------------------------


def rule_rows(path: Path) -> tuple[list[str], list[list[str]]]:
    lines = (path / "rules.md").read_text(encoding="utf-8").split("\n")
    start = lines.index("| Key | Value | Kind | Source |")
    rows = [split_row(line) for line in lines[start + 2 :] if line.startswith("|")]
    return lines[:start], rows


@pytest.mark.parametrize("which", ["generated", "committed"])
def test_ac29_rules_md_lists_the_recommendation_rows_after_the_rule_rows(
    mini_export: Path, which: str
) -> None:
    import dataclasses

    from mra.core.params import DEFAULT_CREDIT_PARAMS, DEFAULT_RECOMMEND_PARAMS, parameter_rows

    folder = mini_export if which == "generated" else GENERATED
    above, rows = rule_rows(folder)
    assert "Recommendation version: `recommend-2`" in above
    names = [f.name for f in dataclasses.fields(DEFAULT_PARAMS)]
    names += [f.name for f in dataclasses.fields(DEFAULT_RECOMMEND_PARAMS)]
    names += [f.name for f in dataclasses.fields(DEFAULT_CREDIT_PARAMS)]
    assert [row[0] for row in rows] == names
    wanted = (
        parameter_rows(DEFAULT_PARAMS)
        + parameter_rows(DEFAULT_RECOMMEND_PARAMS)
        + parameter_rows(DEFAULT_CREDIT_PARAMS)
    )
    for row, (key, value, kind, source) in zip(rows, wanted, strict=True):
        assert (row[0], row[1], row[2], row[3]) == (key, value, kind.name, source), key
    assert {row[2] for row in rows} <= {"BINDING", "OURS"}
    text = (folder / "rules.md").read_text(encoding="utf-8")
    assert text.count("| Key | Value | Kind | Source |") == 1  # one table, not two


def test_ac29_the_committed_rules_file_is_the_generated_one() -> None:
    from mra.figures import rules_markdown

    assert rules_markdown(DEFAULT_PARAMS).encode("utf-8") == (GENERATED / "rules.md").read_bytes()


# --- AC-30 on the mini data set -------------------------------------------------------


def test_ac30_the_section_is_the_last_table_with_the_house_columns(mini_export: Path) -> None:
    rows = section(mini_export)
    assert rows[0] == COLUMNS
    text = (mini_export / "figures.md").read_text(encoding="utf-8")
    headings = [line for line in text.split("\n") if line.startswith("## ")]
    assert headings[-1] == HEADING


def test_ac30_a_merchant_row_then_its_channel_rows_then_the_totals(mini_export: Path) -> None:
    rows = section(mini_export)[1:]
    keys = [key_of(r) for r in rows]
    expected: list[tuple[str, str, str]] = []
    for merchant, channels in MINI_CHANNELS.items():
        expected.append((merchant, "all", "ALL"))
        expected += [(merchant, "channel", c) for c in channels]
    assert keys[: len(expected)] == expected
    tail = keys[len(expected) :]
    assert tail[0] == ("ALL", "all", "ALL")
    assert all(k[:2] == ("ALL", "rule") for k in tail[1:])
    assert len(tail) > 1
    assert len(set(keys)) == len(keys)


def test_ac30_the_kind_counts_of_a_merchant_sum_to_its_listed_channels(mini_export: Path) -> None:
    rows = {key_of(r): r for r in section(mini_export)[1:]}
    for merchant, channels in MINI_CHANNELS.items():
        assert sum(counts(rows[(merchant, "all", "ALL")])) == len(channels), merchant
        for channel in channels:
            row = rows[(merchant, "channel", channel)]
            assert sorted(counts(row)) == [0, 0, 0, 0, 1], (merchant, channel)
            assert row[3] in KINDS and row[4]  # its verdict and its rule
            assert counts(row)[KINDS.index(row[3])] == 1


def test_ac30_the_all_rows_are_the_sum_of_the_merchants_and_of_the_rules(
    mini_export: Path,
) -> None:
    rows = {key_of(r): r for r in section(mini_export)[1:]}
    total = counts(rows[("ALL", "all", "ALL")])
    for column in range(5):
        assert total[column] == sum(counts(rows[(m, "all", "ALL")])[column] for m in MINI_CHANNELS)
    assert sum(total) == 9  # the nine listed channels of the three merchants
    assert rows[("ALL", "all", "ALL")][3:5] == ["-", "-"]
    expected = Counter(
        rows[(m, "channel", c)][4] for m, channels in MINI_CHANNELS.items() for c in channels
    )
    # MCH-B's top-up and MCH-C's 350,000 of other credits
    expected["ADD_SEPARATE_BUSINESS_ACCOUNT"] = 2
    rule_rows = {k[2]: r for k, r in rows.items() if k[:2] == ("ALL", "rule")}
    assert set(rule_rows) == set(KIND_OF_RULE)  # one row per rule id, whatever its count
    for rule, row in rule_rows.items():
        assert row[3:5] == [KIND_OF_RULE[rule], rule], rule
        want = [0] * 5
        want[KINDS.index(KIND_OF_RULE[rule])] = expected[rule]
        assert counts(row) == want, rule


def test_ac30_a_merchants_own_verdict_row_shows_its_merchant_level_verdict(
    mini_export: Path,
) -> None:
    rows = {key_of(r): r for r in section(mini_export)[1:]}
    assert rows[("MCH-B", "all", "ALL")][3:5] == ["ADD", "ADD_SEPARATE_BUSINESS_ACCOUNT"]
    assert rows[("MCH-A", "all", "ALL")][3:5] == ["-", "-"]
    assert rows[("MCH-C", "all", "ALL")][3:5] == ["ADD", "ADD_SEPARATE_BUSINESS_ACCOUNT"]


def test_ac30_the_header_gains_the_version_and_the_digest(mini_export: Path) -> None:
    from mra.core.vpbank import packaged_reference

    text = (mini_export / "figures.md").read_text(encoding="utf-8")
    assert "| Recommendation version | recommend-2 |" in text
    assert f"| VPBank reference digest | {packaged_reference().digest} |" in text
    assert text.index("| Ageing buckets |") < text.index("| Recommendation version |")
    assert text.index("| Recommendation version |") < text.index("| VPBank reference digest |")
    assert text.index("| VPBank reference digest |") < text.index("\n## 1.")


# --- AC-30 on the package -------------------------------------------------------------


@pytest.fixture(scope="module")
def committed_section(data_root: Path) -> dict[tuple[str, str, str], list[str]]:
    """The committed section 9; skipped without the package, like the tests that read it."""
    assert data_root.is_dir()
    rows = section(GENERATED)
    assert rows[0] == COLUMNS
    return {key_of(r): r for r in rows[1:]}


@pytest.mark.data
def test_ac30_org_the_kind_counts_of_each_merchant_sum_to_its_listed_channels(
    committed_section: dict[tuple[str, str, str], list[str]], data_root: Path
) -> None:
    from tests.core.assess_builders import load_data_run

    dataset = load_data_run(data_root).dataset
    for merchant in dataset.merchant_ids():
        scope = dataset.scope(merchant)
        listed = set(scope.merchant.channels) | {o.channel_code for o in scope.orders.values()}
        assert sum(counts(committed_section[(str(merchant), "all", "ALL")])) == len(listed)
        assert {k[2] for k in committed_section if k[:2] == (str(merchant), "channel")} == listed


@pytest.mark.data
def test_ac30_org_the_all_row_and_the_rule_rows_equal_the_expected_counts(
    committed_section: dict[tuple[str, str, str], list[str]],
) -> None:
    total = dict(zip(KINDS, counts(committed_section[("ALL", "all", "ALL")]), strict=True))
    assert total == {**EXPECTED["by_kind"], "NOT_ENOUGH_DATA": EXPECTED["not_enough_data"]}
    assert sum(total.values()) == EXPECTED["listed_channels"]
    assert committed_section[("ALL", "all", "ALL")][3:5] == ["-", "-"]
    wanted = {
        **{rule: 0 for rule in KIND_OF_RULE},
        **EXPECTED["by_rule"],
        "ADD_SEPARATE_BUSINESS_ACCOUNT": len(EXPECTED["separate_account_merchants"]),
    }
    assert wanted["ADD_SEPARATE_BUSINESS_ACCOUNT"] == 4
    rule_keys = {k[2] for k in committed_section if k[:2] == ("ALL", "rule")}
    assert rule_keys == set(KIND_OF_RULE)
    for rule, n in wanted.items():
        row = committed_section[("ALL", "rule", rule)]
        want = [0] * 5
        want[KINDS.index(KIND_OF_RULE[rule])] = n
        assert row[3:5] == [KIND_OF_RULE[rule], rule] and counts(row) == want, rule


@pytest.mark.data
def test_ac30_org_the_merchant_rows_carry_the_separate_account_verdict(
    committed_section: dict[tuple[str, str, str], list[str]],
) -> None:
    with_verdict = sorted(
        k[0]
        for k, r in committed_section.items()
        if k[1:] == ("all", "ALL") and k[0] != "ALL" and r[4] == "ADD_SEPARATE_BUSINESS_ACCOUNT"
    )
    assert with_verdict == EXPECTED["separate_account_merchants"]
    dropped = sorted(
        [k[0], k[2]]
        for k, r in committed_section.items()
        if k[1] == "channel" and r[4] == "DROP_SMALL_AND_COSTLY"
    )
    assert dropped == sorted(EXPECTED["drop_channels"])


def test_ac30_the_committed_figures_header_names_the_version_and_the_digest() -> None:
    from mra.core.vpbank import packaged_reference

    text: Any = (GENERATED / "figures.md").read_text(encoding="utf-8")
    assert "| Recommendation version | recommend-2 |" in text
    assert f"| VPBank reference digest | {packaged_reference().digest} |" in text
