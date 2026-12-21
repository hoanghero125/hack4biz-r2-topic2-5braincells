"""The casebook of the agent: the stored runs of named orders told as text, from the store the
evaluation's tests build (no model is called)."""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from mra import cli
from mra.agent_cases import FILE_NAME, RULE_WORDS, _filled
from mra.guard.checker import Rule
from tests.core.causes_support import MINI, mini_run
from tests.core.test_agent_eval import (
    BOTH_FAILED_ORDER,
    BOTH_REJECTED_ORDER,
    COMMITTED,
    ESCALATED_ORDER,
    PASS_ORDER,
    PHRASE,
    REPLACED_ORDER,
    TWICE_ORDER,
    build_store,
)

ASKED = [
    PASS_ORDER,
    ESCALATED_ORDER,
    BOTH_REJECTED_ORDER,
    REPLACED_ORDER,
    TWICE_ORDER,
    BOTH_FAILED_ORDER,
]
NOT_ASKED = min(
    str(order)
    for found in mini_run().merchant_runs.values()
    for order, seen in found.assessments.items()
    if not seen.is_exception
)


def _write(db: Path, out: Path, *orders: str) -> int:
    named = [part for order in orders for part in ("--order", order)]
    return cli.main(
        ["agent", "cases", "--data", str(MINI), "--db", str(db), *named, "--out", str(out)]
    )


@pytest.fixture(scope="module")
def store(tmp_path_factory: pytest.TempPathFactory) -> Path:
    db = tmp_path_factory.mktemp("agent-cases") / "workflow.sqlite3"
    build_store(db, mini_run().run_id)
    return db


@pytest.fixture(scope="module")
def book(store: Path) -> str:
    out = store.parent / "out"
    assert _write(store, out, *ASKED, NOT_ASKED) == 0
    return (out / FILE_NAME).read_text(encoding="utf-8")


def section(book: str, order: str) -> str:
    (found,) = [part for part in book.split("\n## ")[1:] if part.startswith(f"{order}, ")]
    return found


def test_an_accepted_answer_is_told_with_what_it_read_weighed_and_drafted(book: str) -> None:
    text = section(book, PASS_ORDER)
    assert "`get_order_dossier`: `ORD-0043`" in text
    assert "**The checker:** accepted (" in text
    assert "**Causes it weighed**" in text and "**Its answer:** `" in text
    assert f"> {PHRASE}" in text
    assert "**The action it drafted:** `" in text and "*In Vietnamese:*" in text


def test_every_named_fact_is_written_as_its_value(book: str) -> None:
    assert "{{" not in book and "}}" not in book and ": not stored" not in book
    assert re.search(r"`[^`]+\.[a-z_]+`: \S", section(book, PASS_ORDER))


def test_a_refused_answer_is_told_with_the_reason_and_without_its_text(book: str) -> None:
    text = section(book, ESCALATED_ORDER)
    first, second = text.split("### Run ")[1:]
    assert f"refused. The answer {RULE_WORDS[Rule.C2]} (C2: `UNRESOLVED_REFERENCE` in" in first
    assert "The text of this run is not stored" in first and PHRASE not in first
    assert "**The checker:** accepted (" in second and "**Its answer:**" in second


@pytest.mark.parametrize("order", [BOTH_REJECTED_ORDER, REPLACED_ORDER, BOTH_FAILED_ORDER])
def test_when_no_answer_can_be_shown_the_book_says_the_rules_text_is(book: str, order: str) -> None:
    text = section(book, order)
    assert "the rules' own text" in text.split("### Run ")[-1]
    assert PHRASE not in text and "**Its answer:**" not in text


def test_a_replaced_wording_and_a_failed_answer_say_so(book: str) -> None:
    assert "the cause was accepted, the wording was not (" in section(book, REPLACED_ORDER)
    assert "no usable answer (`BAD_SCHEMA`)" in section(book, BOTH_FAILED_ORDER)


def test_the_latest_case_of_an_order_is_the_one_told(book: str) -> None:
    text = section(book, TWICE_ORDER)
    assert "BAD_SCHEMA" not in text and "**The checker:** accepted (" in text


def test_an_order_with_nothing_to_investigate_says_the_agent_was_not_asked(book: str) -> None:
    text = section(book, NOT_ASKED)
    assert "**The agent was not asked.**" in text and "### Run" not in text


def test_the_table_at_the_top_links_to_every_case(book: str) -> None:
    head = book.split("\n## ")[0]
    for order in (*ASKED, NOT_ASKED):
        merchant = section(book, order).split("\n")[0].split(", ")[1]
        assert f"[{order}](#{order.lower()}-{merchant.lower()})" in head


def test_an_order_outside_the_data_is_refused_and_nothing_is_written(
    store: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert _write(store, tmp_path / "out", PASS_ORDER, "ORD-NONE") == cli.EXIT_NO_DATA
    assert "not in the data package: ORD-NONE" in capsys.readouterr().err
    assert not (tmp_path / "out").exists()


def test_a_missing_database_is_refused_and_not_created(tmp_path: Path) -> None:
    missing = tmp_path / "none.sqlite3"
    assert _write(missing, tmp_path / "out", PASS_ORDER) == cli.EXIT_NO_DATA
    assert not missing.exists()


def test_an_amount_drops_its_minus_where_the_words_say_the_direction() -> None:
    values = {"a.b": "-10.000 ₫"}
    assert _filled("the extra {{a.b}} is held", values, "en") == "the extra 10.000 ₫ is held"
    assert _filled("a difference of {{a.b}}", values, "en") == "a difference of -10.000 ₫"
    assert _filled("a difference of {{a.b}}", values, "en", unsigned=True).endswith("of 10.000 ₫")


def test_every_rule_of_the_checker_has_its_words() -> None:
    assert set(RULE_WORDS) == set(Rule)


def test_the_committed_casebook_is_of_the_run_the_evaluation_describes() -> None:
    text = (COMMITTED / FILE_NAME).read_text(encoding="utf-8")
    (run_id,) = re.findall(r"^Rule run `([0-9a-f]+)`", text, re.MULTILINE)
    assert f"| Rule run | {run_id} |" in (COMMITTED / "agent-eval.md").read_text(encoding="utf-8")
    assert not re.search(r"\{\{|: not stored|/home|/tmp|@", text)
