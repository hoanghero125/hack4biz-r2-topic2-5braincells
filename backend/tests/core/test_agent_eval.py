"""The evaluation report of the agent, from stored runs (design 4.10), over the mini data set.

A small store is built with the batch runner and a stand-in model client (no model is called):
eight orders of one merchant, one of them run twice. Every figure of the report is compared with a
count worked out by hand from that scenario:

  ORD-0043  routine tier answers, accepted, agrees                      -> LIVE
  ORD-0046  routine answer rejected by the checker, upper tier accepted -> LIVE
  ORD-0048  both tiers rejected                                         -> RULES_ONLY
  ORD-0049  routine run fails on the schema (escalates), upper accepted -> LIVE
  ORD-0050  accepted with a warning, the text is replaced (C11)         -> RULES_ONLY
  ORD-0051  two cases: first both tiers fail on the schema, then the
            routine tier answers and is accepted                        -> LIVE
  ORD-0052  routine run is about another order (WRONG_ORDER, which does
            not escalate)                                               -> RULES_ONLY
  ORD-0053  both tiers fail on the schema                               -> RULES_ONLY

Each stand-in run costs two requests of 100 input and 10 output tokens: 3,000 micro-cents on the
routine model and 120,000 on the upper one (prices in `AgentParams.model_prices`), and takes one
second on the stepping clock.
"""

from __future__ import annotations

import hashlib
import itertools
import json
import re
import shutil
import sqlite3
from collections.abc import Callable
from dataclasses import dataclass, replace
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest

from mra import cli
from mra.agent.client import ModelResponse
from mra.agent.types import FailureClass, Tier, Usage
from mra.agent_eval import (
    JSON_NAME,
    MARKDOWN_NAME,
    CaseFacts,
    Cell,
    Column,
    CoreView,
    EvalError,
    EvalInput,
    Kind,
    Rate,
    RunFacts,
    Table,
    _cache_write_gap,
    compute,
    format_cell,
    microcents_text,
    micros_text,
    percent_text,
    rate_text,
    refusal,
    render_json,
    render_markdown,
    report_from_json,
    wilson_bps,
)
from mra.agent_eval_store import StoreUnreadable, read_store
from mra.batch.case import EscalationReason
from mra.batch.run import run_batch
from mra.core.params import DEFAULT_AGENT_PARAMS, DEFAULT_PARAMS, MICROCENTS_PER_CENT
from mra.core.records import OrderId
from mra.guard.checker import Agreement, Disposition, Rule, RuleOutcome
from mra.workflow import CaseShown, InvestigationStatus, ProposalSource
from tests.agent.loop_support import ROUTINE_MODEL, UPPER_MODEL, reply, text_block
from tests.batch.run_support import (
    OrderClient,
    WatchedStore,
    good_answer,
    merchant_run,
    merchant_scope,
    settings,
    with_explanation,
)
from tests.core.causes_support import MINI, mini_dataset, mini_run

AGENT = DEFAULT_AGENT_PARAMS
PHRASE = "quokka zebra sentinel phrase"
PASS_ORDER = "ORD-0043"
ESCALATED_ORDER = "ORD-0046"
BOTH_REJECTED_ORDER = "ORD-0048"
SCHEMA_ESCALATED_ORDER = "ORD-0049"
REPLACED_ORDER = "ORD-0050"
TWICE_ORDER = "ORD-0051"
WRONG_ORDER_ORDER = "ORD-0052"
BOTH_FAILED_ORDER = "ORD-0053"
ORDERS = [
    PASS_ORDER,
    ESCALATED_ORDER,
    BOTH_REJECTED_ORDER,
    SCHEMA_ESCALATED_ORDER,
    REPLACED_ORDER,
    TWICE_ORDER,
    WRONG_ORDER_ORDER,
    BOTH_FAILED_ORDER,
]
ROUTINE_RUN = 3_000
UPPER_RUN = 120_000


def _rejected(order: str) -> dict[str, Any]:
    return with_explanation(order, f"{PHRASE} {{{{{order}.nope}}}}.")


def _bad_schema(order: str) -> dict[str, Any]:
    answer = dict(good_answer(order))
    answer["confidence"] = "SENTINEL"
    return answer


def _routine_only_hook(order: str, stage: int, model: str) -> ModelResponse | None:
    """The routine tier's final answer is rejected for one order and fails the schema for
    another; the upper tier's answer for both is the good one."""
    routine_answers = {
        ESCALATED_ORDER: _rejected(order),
        SCHEMA_ESCALATED_ORDER: _bad_schema(order),
    }
    if order in routine_answers and stage == 2 and model == ROUTINE_MODEL:
        return reply(
            "end_turn",
            [text_block(json.dumps(routine_answers[order]))],
            model=model,
            message_id="msg_hook",
            token_usage=Usage(100, 10, 0, 0),
        )
    return None


def _stepping_clock() -> Callable[[], datetime]:
    """One second per call: a run asks for its start and then its end, so each lasts a second."""
    steps = itertools.count()
    base = datetime(2026, 3, 1, 9, 0, 0, tzinfo=UTC)
    return lambda: base + timedelta(seconds=next(steps))


def _run(store: WatchedStore, orders: list[str], client: OrderClient, run_id: str) -> None:
    run_batch(
        store,
        merchant_run(),
        merchant_scope(),
        [OrderId(order) for order in orders],
        client=client,
        run_id=run_id,
        settings=settings(),
        now=_stepping_clock(),
    )


def build_store(path: Path, run_id: str) -> None:
    """The scenario of the module docstring, stored under `run_id`."""
    store = WatchedStore(path)
    answers = {
        PASS_ORDER: with_explanation(PASS_ORDER, PHRASE),
        BOTH_REJECTED_ORDER: _rejected(BOTH_REJECTED_ORDER),
        REPLACED_ORDER: with_explanation(
            REPLACED_ORDER, f"{PHRASE}: we set aside a provision for it."
        ),
        TWICE_ORDER: _bad_schema(TWICE_ORDER),  # both tiers, in the first case
        WRONG_ORDER_ORDER: good_answer(PASS_ORDER),  # an answer about another order
        BOTH_FAILED_ORDER: _bad_schema(BOTH_FAILED_ORDER),
    }
    client = OrderClient(answers=answers, hook=_routine_only_hook)
    _run(store, ORDERS, client, run_id)
    _run(store, [TWICE_ORDER], OrderClient(), run_id)  # the second attempt answers well
    store.close()


CURRENT = mini_run().run_id
REASONS = tuple(reason.value for reason in EscalationReason)


@dataclass(frozen=True)
class Scenario:
    db: Path
    out: Path
    document: dict[str, Any]
    markdown: str


def _write(db: Path, out: Path, capsys: pytest.CaptureFixture[str] | None = None) -> int:
    return cli.main(["agent", "eval", "--data", str(MINI), "--db", str(db), "--out", str(out)])


@pytest.fixture(scope="module")
def scenario(tmp_path_factory: pytest.TempPathFactory) -> Scenario:
    folder = tmp_path_factory.mktemp("agent-eval")
    db = folder / "workflow.sqlite3"
    build_store(db, CURRENT)
    out = folder / "out"
    assert _write(db, out) == 0
    return Scenario(
        db,
        out,
        json.loads((out / JSON_NAME).read_text(encoding="utf-8")),
        (out / MARKDOWN_NAME).read_text(encoding="utf-8"),
    )


def table(scenario: Scenario, table_id: str) -> dict[str, Any]:
    (found,) = [t for t in scenario.document["tables"] if t["id"] == table_id]
    return found  # type: ignore[no-any-return]


def counts(scenario: Scenario, table_id: str, label: str, value: str) -> dict[str, Any]:
    """The cells of a table as {row label: count}, the total row under 'TOTAL'."""
    found = table(scenario, table_id)
    result = {row[label]: row[value] for row in found["rows"]}
    if found["total"] is not None:
        result["TOTAL"] = found["total"][value]
    return result


def rate(numerator: int, denominator: int) -> dict[str, Any]:
    return {
        "numerator": numerator,
        "denominator": denominator,
        "bps": None if denominator == 0 else (20000 * numerator + denominator) // (2 * denominator),
    }


def exception_count() -> int:
    return sum(
        found.is_exception
        for each in mini_run().merchant_runs.values()
        for found in each.assessments.values()
    )


# --- coverage and what is shown -----------------------------------------------------------------


def test_coverage_counts_the_exception_orders_the_stored_cases_and_the_rest(
    scenario: Scenario,
) -> None:
    exceptions = exception_count()
    assert exceptions == 29  # the mini data set, counted from the engine's own flags
    assert counts(scenario, "coverage", "label", "cases") == {
        "Cases with a stored latest attempt": 8,
        "Cases not stored": exceptions - 8,
        "TOTAL": exceptions,
    }
    assert counts(scenario, "outside_the_set", "label", "cases") == {
        "Stored cases outside the exception set": 0
    }


def test_what_is_shown_is_live_rules_only_no_action_nothing(scenario: Scenario) -> None:
    assert counts(scenario, "shown", "label", "cases") == {
        "LIVE": 4,  # 0043, 0046, 0049 (answered by the upper tier after a failed routine run), 0051
        "RULES_ONLY": 4,  # 0048, 0050, 0052, 0053
        "NO_ACTION": 0,
        "NOTHING": 0,
        "TOTAL": 8,
    }
    shares = {r["label"]: r["share"] for r in table(scenario, "shown")["rows"]}
    assert shares["LIVE"] == rate(4, 8) and shares["RULES_ONLY"] == rate(4, 8)


# --- agreement ----------------------------------------------------------------------------------


def test_the_headline_agreement_names_its_denominator_and_carries_the_interval(
    scenario: Scenario,
) -> None:
    rows = table(scenario, "agreement_headline")["rows"]
    # 6 agree of 6 answers (0043, 0046, 0048, 0049, 0050, 0051); 6 of the 8 stored cases (0052 and
    # 0053 have no answer). Wilson, z = 1.96, worked out apart from the code: 6 of 6 is
    # 6 / (6 + 3.8416) = 0.60966 to 1; 6 of 8 is 0.40927 to 0.92852; basis points, half up
    # The first row is the routine tier's first answer of each case, before any second run. The
    # first runs of the stored cases agree in 0043, 0046 (rejected by the checker but agreeing),
    # 0048, 0050 and 0051: 5 of 5, and 0049, 0052 and 0053 failed (no answer). Wilson for 5 of 5
    # is 5 / (5 + 3.8416) = 0.56551 to 1, in basis points 5655.
    assert rows[0]["label"].startswith("Routine tier, first answer")
    assert (rows[0]["rate"], rows[0]["low"], rows[0]["high"]) == (rate(5, 5), 5655, 10_000)
    assert rows[1] == {
        "label": "Latest answer, cases with an answer",
        "rate": rate(6, 6),
        "low": 6097,
        "high": 10_000,
    }
    assert rows[2]["label"].startswith("Latest answer, all stored cases")
    assert (rows[2]["rate"], rows[2]["low"], rows[2]["high"]) == (rate(6, 8), 4093, 9285)
    # of the 6 agreeing latest answers, 0048 and 0050 are not shown live
    assert rows[3]["rate"] == rate(2, 6) and rows[3]["low"] is None and rows[3]["high"] is None
    assert "table of why a case is not shown live" in rows[3]["label"]
    assert len(rows) == 4
    assert "does not fit the schema" in table(scenario, "agreement_headline")["note"]


def test_the_routine_first_answers_add_up_to_the_stored_cases(scenario: Scenario) -> None:
    assert counts(scenario, "routine_first_answers", "label", "cases") == {
        "AGREE": 5,  # 0043, 0046, 0048, 0050, 0051
        "PARTIAL": 0,
        "DISAGREE": 0,
        "NO_OPINION": 0,
        "No answer: BAD_SCHEMA": 2,  # 0049, 0053
        "No answer: WRONG_ORDER": 1,  # 0052
        "TOTAL": 8,
    }
    shares = {r["label"]: r["share"] for r in table(scenario, "routine_first_answers")["rows"]}
    assert shares["AGREE"] == rate(5, 8)


def test_the_first_answer_counts_disagreement_and_no_opinion_before_the_second_run() -> None:
    exceptions = {("M", f"O{n}"): CoreView("A", "LOSS") for n in range(1, 7)}

    def routine(agreement: Agreement) -> RunFacts:
        return _run_facts(agreement=agreement)

    def upper() -> RunFacts:
        return _run_facts(tier=Tier.UPPER, agreement=Agreement.AGREE, run_key=("M", "i", 2))

    latest = {
        ("M", "O1"): _case("O1", Agreement.AGREE, CaseShown.LIVE, routine(Agreement.AGREE)),
        ("M", "O2"): _case(
            "O2", Agreement.AGREE, CaseShown.LIVE, routine(Agreement.DISAGREE), upper()
        ),
        ("M", "O3"): _case(
            "O3", Agreement.AGREE, CaseShown.RULES_ONLY, routine(Agreement.NO_OPINION), upper()
        ),
        ("M", "O4"): _case(
            "O4", Agreement.AGREE, CaseShown.LIVE, routine(Agreement.PARTIAL), upper()
        ),
        ("M", "O5"): _case("O5", Agreement.AGREE, CaseShown.LIVE, routine(Agreement.AGREE)),
        ("M", "O6"): _case("O6", Agreement.NOT_RUN, CaseShown.NO_ACTION),
    }
    report = compute(EvalInput("r", exceptions, latest, (), REASONS), DEFAULT_PARAMS, AGENT)
    tables = {t.id: t for t in report.tables}
    first = {r["label"]: r["cases"] for r in tables["routine_first_answers"].rows}
    assert first == {
        "AGREE": 2,
        "PARTIAL": 1,
        "DISAGREE": 1,
        "NO_OPINION": 1,
        "No routine run": 1,
    }
    head = tables["agreement_headline"].rows
    # first answers: 2 agree of 5 answered; Wilson 2 of 5 (z = 1.96): 0.11762 to 0.76927
    assert head[0]["rate"] == Rate(2, 5) and (head[0]["low"], head[0]["high"]) == (1176, 7693)
    # latest answers: all 5 stored answers agree; O3 is the one not shown live
    assert head[1]["rate"] == Rate(5, 5)
    assert head[3]["rate"] == Rate(1, 5)


def test_the_answers_by_agreement_add_up_to_the_cases_with_an_answer(scenario: Scenario) -> None:
    assert counts(scenario, "agreement_values", "label", "cases") == {
        "AGREE": 6,
        "PARTIAL": 0,
        "DISAGREE": 0,
        "NO_OPINION": 0,
        "TOTAL": 6,
    }
    assert counts(scenario, "no_answer", "label", "cases") == {
        "Live run failed: BAD_SCHEMA": 1,  # 0053, whose last run is the failed upper run
        "Live run failed: WRONG_ORDER": 1,  # 0052
        "TOTAL": 2,
    }


def test_agreement_per_cause_has_a_row_per_core_cause_and_marks_small_groups(
    scenario: Scenario,
) -> None:
    found = table(scenario, "agreement_by_cause")
    by_cause = {row["group"]: row for row in found["rows"]}
    pending = by_cause["CAUSE_PENDING"]  # ORD-0052 and ORD-0053 stored, no answer; a third not
    assert (pending["exceptions"], pending["not_stored"], pending["no_answer"]) == (3, 1, 2)
    assert pending["answered"] == 0 and pending["reading"] == "no answers"
    assert pending["rate"] == rate(0, 0)
    # ORD-0048 and ORD-0050 are the two stored of three fee overcharges, both agreeing
    overcharge = by_cause["FEE_OVERCHARGE"]
    assert (overcharge["exceptions"], overcharge["not_stored"], overcharge["agree"]) == (3, 1, 2)
    assert overcharge["rate"] == rate(2, 2) and overcharge["reading"] == "low volume"
    # the platform subsidy order was answered by the upper tier after a failed routine run
    subsidy = by_cause["PLATFORM_SUBSIDY_MISSING"]
    assert (subsidy["not_stored"], subsidy["no_answer"], subsidy["agree"]) == (0, 0, 1)
    assert found["total"]["exceptions"] == exception_count()
    assert (found["total"]["answered"], found["total"]["agree"]) == (6, 6)
    assert found["total"]["no_answer"] == 2
    for row in found["rows"]:  # every row adds up to the orders of its cause
        assert row["exceptions"] == row["not_stored"] + row["no_answer"] + row["answered"]
        assert row["answered"] == (
            row["agree"] + row["partial"] + row["disagree"] + row["no_opinion"]
        )


def test_agreement_per_difference_type_adds_up_like_the_per_cause_table(
    scenario: Scenario,
) -> None:
    found = table(scenario, "agreement_by_difference_type")
    assert found["total"]["exceptions"] == exception_count()
    assert (found["total"]["answered"], found["total"]["no_answer"]) == (6, 2)
    assert sum(row["answered"] for row in found["rows"]) == 6


# --- not mixed into the score, and the latest-attempt rule -------------------------------------


def test_failed_runs_are_counted_by_class_apart_from_the_score(scenario: Scenario) -> None:
    # runs of the latest cases: 0049 routine BAD_SCHEMA; 0052 routine WRONG_ORDER; 0053 routine and
    # upper BAD_SCHEMA. The failed first runs of 0051 are in an earlier case, not here.
    found = table(scenario, "failed_runs")
    assert found["rows"] == [
        {"label": "BAD_SCHEMA", "routine": 2, "upper": 1, "all": 3},
        {"label": "WRONG_ORDER", "routine": 1, "upper": 0, "all": 1},
    ]
    assert found["total"] == {"label": "Failed live runs", "routine": 3, "upper": 1, "all": 4}


def test_failed_runs_and_cases_with_a_failed_run_have_their_own_denominators(
    scenario: Scenario,
) -> None:
    # four failed runs in three cases: 0049 has an answer (from the upper tier), 0052 and 0053 not
    assert counts(scenario, "failed_cases", "label", "cases") == {
        "A failed run, and an answer from another run": 1,
        "A failed run, and no answer": 2,
        "TOTAL": 3,
    }
    # the cases shown live (0049 among them) are not in the not-shown table: it adds up to the
    # rules-only cases alone
    assert table(scenario, "not_live")["total"]["cases"] == 4


def test_a_case_with_two_attempts_counts_once_and_the_earlier_one_apart(
    scenario: Scenario,
) -> None:
    # ORD-0051 has two cases: both tiers failed in the first, the second was accepted
    assert counts(scenario, "earlier_attempts", "label", "cases") == {
        "Live run failed: BAD_SCHEMA": 1,
        "TOTAL": 1,
    }
    assert counts(scenario, "shown", "label", "cases")["TOTAL"] == 8  # eight orders, not nine cases
    stored = read_store(scenario.db, CURRENT)
    assert len(stored.latest) == 8 and len(stored.earlier) == 1
    latest = next(case for key, case in stored.latest.items() if key[1] == TWICE_ORDER)
    assert latest.shown is CaseShown.LIVE and latest.agreement is Agreement.AGREE
    (earlier,) = stored.earlier
    assert earlier.key[1] == TWICE_ORDER and earlier.shown is CaseShown.RULES_ONLY
    assert earlier.agreement is Agreement.FAILED
    assert [run.tier for run in earlier.live] == [Tier.ROUTINE, Tier.UPPER]
    assert all(run.status is InvestigationStatus.FAILED for run in earlier.live)
    # the stored investigation of the order has two attempts; the case that was kept uses the later
    conn = sqlite3.connect(f"{scenario.db.as_uri()}?mode=ro", uri=True)
    try:
        attempts = conn.execute(
            "SELECT attempt FROM investigations WHERE order_id = ? AND source = 'LIVE'"
            " ORDER BY attempt",
            (TWICE_ORDER,),
        ).fetchall()
    finally:
        conn.close()
    assert attempts == [(1,), (1,), (2,)]  # attempt 1: routine and upper run; attempt 2: routine
    assert {run.run_key[2] for run in latest.live} == {2}


# --- tiers --------------------------------------------------------------------------------------


def test_tiers_split_the_cases_and_the_escalations(scenario: Scenario) -> None:
    assert counts(scenario, "tier_cases", "label", "cases") == {
        "Routine tier alone, answered": 3,  # 0043, 0050, 0051
        "Routine tier alone, no answer": 1,  # 0052 (WRONG_ORDER does not escalate)
        "Escalated to the upper tier": 4,  # 0046, 0048, 0049, 0053
        "No live run": 0,
        "Another shape": 0,
        "TOTAL": 8,
    }
    assert counts(scenario, "escalation_reasons", "label", "cases") == {
        "BAD_SCHEMA": 2,  # 0049, 0053
        "CHECK_REJECTED": 2,  # 0046, 0048
        "TOTAL": 4,
    }
    assert counts(scenario, "escalation_mentions", "label", "cases") == {
        "REFUSAL": 0,
        "BAD_SCHEMA": 2,
        "CHECK_REJECTED": 2,
        "PARTIAL": 0,
        "DISAGREE": 0,
        "NO_OPINION": 0,
    }
    assert counts(scenario, "upper_outcome", "label", "cases") == {
        "Accepted": 2,  # 0046, 0049
        "Accepted with warnings": 0,
        "Accepted, routed to a person": 0,
        "Rejected": 1,  # 0048
        "Failed (no usable result)": 1,  # 0053
        "No upper run stored": 0,
        "TOTAL": 4,
    }
    # every reason of the code is a row of the mentions table, in the code's order
    assert list(counts(scenario, "escalation_mentions", "label", "cases")) == list(REASONS)


def test_the_model_that_served_each_tier_is_the_model_asked(scenario: Scenario) -> None:
    found = table(scenario, "models")
    assert found["rows"] == [
        {
            "tier": "routine",
            "asked": ROUTINE_MODEL,
            "effort": "medium",
            "runs": 8,
            "as_asked": 8,
            "other": 0,
            "none": 0,
        },
        {
            "tier": "upper",
            "asked": UPPER_MODEL,
            "effort": "medium",
            "runs": 4,
            "as_asked": 4,
            "other": 0,
            "none": 0,
        },
    ]
    assert table(scenario, "model_differences")["rows"] == []


def test_the_stamp_names_the_run_the_prompt_the_models_and_the_cases(scenario: Scenario) -> None:
    conn = sqlite3.connect(f"{scenario.db.as_uri()}?mode=ro", uri=True)
    try:
        (version,) = {
            r[0] for r in conn.execute("SELECT prompt_version FROM investigations") if r[0]
        }
    finally:
        conn.close()
    items = {row["item"]: row["value"] for row in table(scenario, "stamp")["rows"]}
    assert items == {
        "Rule run": CURRENT,
        "Cases": "8",
        "Prompt version": version,
        "Routine tier: model asked": f"{ROUTINE_MODEL} (effort medium)",
        "Upper tier: model asked": f"{UPPER_MODEL} (effort medium)",
    }


# --- checker ------------------------------------------------------------------------------------


def test_checker_rules_fired_per_tier(scenario: Scenario) -> None:
    fired = {
        row["rule"]: (row["routine"], row["upper"])
        for row in table(scenario, "checker_fired")["rows"]
    }
    assert list(fired) == [rule.value for rule in Rule]  # C1 to C11, in order
    # C1 (no usable answer) fires on each failed run: routine 0049, 0052, 0053, upper 0053;
    # C2 on the rejected runs: routine 0046, 0048, upper 0048; C11 on the replaced text of 0050
    expected = {"C1": (3, 1), "C2": (2, 1), "C11": (1, 0)}  # all other rules fired on no run
    for name, (routine, upper) in fired.items():
        assert routine == rate(*[expected.get(name, (0, 0))[0], 8]), name
        assert upper == rate(*[expected.get(name, (0, 0))[1], 4]), name


def test_the_disposition_of_each_live_run_per_tier(scenario: Scenario) -> None:
    found = table(scenario, "checker_disposition")
    cells = {row["label"]: (row["routine"], row["upper"], row["all"]) for row in found["rows"]}
    assert cells == {
        "PASS": (2, 2, 4),  # routine 0043, 0051; upper 0046, 0049
        "PASS_WITH_WARNINGS": (1, 0, 1),  # routine 0050
        "ROUTE_TO_PERSON": (0, 0, 0),
        "REJECT": (2, 1, 3),  # routine 0046, 0048; upper 0048
        "FAILED": (3, 1, 4),  # routine 0049, 0052, 0053; upper 0053
    }
    assert found["total"] == {"label": "Live runs", "routine": 8, "upper": 4, "all": 12}


# --- why a case is not shown live ---------------------------------------------------------------


def test_the_reasons_a_case_is_not_shown_live_add_up_to_the_rules_only_count(
    scenario: Scenario,
) -> None:
    found = table(scenario, "not_live")
    # 0049 is shown live (answered by the upper tier) and is not in this table although its routine
    # run failed; the cases here are 0052, 0053, 0048 and 0050
    assert [(r["group"], r["detail"], r["cases"]) for r in found["rows"]] == [
        ("Routine run failed, not escalated", "WRONG_ORDER", 1),
        ("Failed on both tiers", "Routine BAD_SCHEMA, upper BAD_SCHEMA", 1),
        ("Rejected on both tiers", "Both runs rejected", 1),
        ("Text replaced after a warning", "C11", 1),
    ]
    assert found["total"]["cases"] == 4 == counts(scenario, "shown", "label", "cases")["RULES_ONLY"]


# --- cost, tokens and time ----------------------------------------------------------------------


def test_cost_per_tier_and_per_case_from_the_stored_micro_cents(scenario: Scenario) -> None:
    found = table(scenario, "cost")
    stat = ("number", "total", "mean", "median", "max")
    assert [tuple(row[key] for key in stat) for row in found["rows"]] == [
        (8, 8 * ROUTINE_RUN, ROUTINE_RUN, ROUTINE_RUN, ROUTINE_RUN),
        (4, 4 * UPPER_RUN, UPPER_RUN, UPPER_RUN, UPPER_RUN),
    ]
    # four cases cost one routine run, four a routine and an upper run
    whole = 4 * ROUTINE_RUN + 4 * (ROUTINE_RUN + UPPER_RUN)
    assert tuple(found["total"][key] for key in stat) == (
        8,
        whole,
        whole // 8,
        (ROUTINE_RUN + (ROUTINE_RUN + UPPER_RUN) + 1) // 2,
        ROUTINE_RUN + UPPER_RUN,
    )
    assert counts(scenario, "cost_attempts", "label", "total") == {
        "Latest cases (the report)": whole,
        # the first case of ORD-0051: its routine and upper runs both failed
        "Earlier attempts (not in the score)": ROUTINE_RUN + UPPER_RUN,
        "TOTAL": whole + ROUTINE_RUN + UPPER_RUN,  # the row "All stored runs of these orders"
    }


def test_tokens_by_kind_and_tier(scenario: Scenario) -> None:
    cells = {
        row["label"]: (row["routine"], row["upper"], row["all"])
        for row in table(scenario, "tokens")["rows"]
    }
    assert cells == {
        "Input": (1600, 800, 2400),  # 12 runs of two requests of 100 tokens
        "Output": (160, 80, 240),
        "Cache write": (0, 0, 0),
        "Cache read": (0, 0, 0),
    }


def test_time_per_run_and_per_case_from_the_stored_times(scenario: Scenario) -> None:
    found = table(scenario, "time")
    stat = ("number", "total", "mean", "median", "max")
    assert [tuple(row[key] for key in stat) for row in found["rows"]] == [
        (8, 8_000_000, 1_000_000, 1_000_000, 1_000_000),
        (4, 4_000_000, 1_000_000, 1_000_000, 1_000_000),
    ]
    assert tuple(found["total"][key] for key in stat) == (
        8,
        12_000_000,
        1_500_000,
        1_500_000,
        2_000_000,
    )


# --- what the two files hold --------------------------------------------------------------------


def test_every_table_states_the_total_its_rows_add_up_to(scenario: Scenario) -> None:
    report = report_from_json(json.dumps(scenario.document))  # builds each Table: sums asserted
    assert [t.id for t in report.tables] == [t["id"] for t in scenario.document["tables"]]
    assert any(t.sum_columns for t in report.tables)


def test_the_outputs_hold_no_order_id_no_merchant_id_no_case_id_and_no_answer_text(
    scenario: Scenario,
) -> None:
    conn = sqlite3.connect(f"{scenario.db.as_uri()}?mode=ro", uri=True)
    try:
        stored = b"".join(
            str(value).encode()
            for row in conn.execute("SELECT * FROM investigations")
            for value in row
        )
        case_ids = [row[0] for row in conn.execute("SELECT case_id FROM investigation_cases")]
    finally:
        conn.close()
    # the sentinel is in the store, so its absence from the outputs means something
    assert PHRASE.encode() in stored
    dataset = mini_dataset()
    ids = {str(m) for m in dataset.merchant_ids()}
    for merchant in dataset.merchant_ids():
        ids |= {str(order) for order in dataset.scope(merchant).orders}
    assert ids and case_ids
    for name in (MARKDOWN_NAME, JSON_NAME):
        text = (scenario.out / name).read_text(encoding="utf-8")
        for found in (*ids, *case_ids, PHRASE, "quokka", "SENTINEL"):
            assert found not in text, (name, found)
        assert not re.search(r"ORD-\d", text) and not re.search(r"MCH-", text)


def test_the_two_files_are_the_same_figures_and_are_byte_stable(
    scenario: Scenario, tmp_path: Path
) -> None:
    assert _write(scenario.db, tmp_path / "again") == 0
    for name in (MARKDOWN_NAME, JSON_NAME):
        assert (tmp_path / "again" / name).read_bytes() == (scenario.out / name).read_bytes()
    report = report_from_json((scenario.out / JSON_NAME).read_text(encoding="utf-8"))
    assert render_markdown(report, AGENT) == scenario.markdown
    assert render_json(report) == (scenario.out / JSON_NAME).read_text(encoding="utf-8")
    assert scenario.markdown.splitlines()[0] == "# Agent evaluation"
    first = scenario.markdown.split("\n\n")[1]
    assert "agreement with the rule engine, not accuracy against an outside truth" in first
    assert "never counted as a wrong answer" in first
    assert "\n  " not in scenario.markdown and "\t" not in scenario.markdown
    assert "/home" not in scenario.markdown + json.dumps(scenario.document)


def test_the_command_prints_one_line_and_exits_zero(
    scenario: Scenario, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert _write(scenario.db, tmp_path / "x") == 0
    assert capsys.readouterr().out == f"AGENT EVALUATION WRITTEN: 8 of 29 cases, run {CURRENT}\n"


# --- the store is only read ---------------------------------------------------------------------


def _digest(folder: Path) -> dict[str, str]:
    return {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(folder.iterdir())}


def test_the_store_is_opened_read_only_and_not_a_byte_changes(
    scenario: Scenario, tmp_path: Path
) -> None:
    copy = tmp_path / "store"
    copy.mkdir()
    shutil.copy(scenario.db, copy / "workflow.sqlite3")
    before = _digest(copy)
    assert _write(copy / "workflow.sqlite3", tmp_path / "out") == 0
    assert _digest(copy) == before  # no byte of the file, no journal, no new file beside it


def test_a_reader_cannot_write_even_when_asked_to(scenario: Scenario) -> None:
    from mra.agent_eval_store import _connect

    connection = _connect(scenario.db)
    try:
        with pytest.raises(sqlite3.OperationalError):
            connection.execute("DELETE FROM investigation_cases")
    finally:
        connection.close()


def test_a_missing_database_is_refused_and_not_created(tmp_path: Path) -> None:
    missing = tmp_path / "none.sqlite3"
    assert _write(missing, tmp_path / "out") == 2
    assert not missing.exists() and not (tmp_path / "out").exists()
    with pytest.raises(StoreUnreadable):
        read_store(missing, CURRENT)
    assert not missing.exists()


def test_a_file_that_is_not_a_workflow_database_is_refused(tmp_path: Path) -> None:
    other = tmp_path / "other.sqlite3"
    conn = sqlite3.connect(other)
    conn.execute("CREATE TABLE unrelated (x INTEGER)")
    conn.commit()
    conn.close()
    before = other.read_bytes()
    assert _write(other, tmp_path / "out") == 2
    assert other.read_bytes() == before and not (tmp_path / "out").exists()


# --- one consistent run -------------------------------------------------------------------------


def test_a_store_of_another_rule_run_is_refused_and_nothing_is_written(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    db = tmp_path / "stale.sqlite3"
    build_store(db, "an-older-run")
    assert _write(db, tmp_path / "out") == 2
    error = capsys.readouterr().err
    assert "an-older-run" in error and CURRENT in error and "0 of 29" in error
    assert not (tmp_path / "out").exists()


def test_the_refusal_rule() -> None:
    mine, other = "run-now", "run-before"
    # the run's cases are not all stored and the store holds another run: refused
    assert refusal(mine, frozenset({other}), 10, 0) is not None
    assert refusal(mine, frozenset({mine, other}), 10, 9) is not None
    assert refusal(mine, frozenset(), 10, 0) is not None  # nothing stored at all
    # every exception order of the current run has a stored latest case: another run may be there
    assert refusal(mine, frozenset({mine, other}), 10, 10) is None
    assert refusal(mine, frozenset({other}), 10, 10) is None
    # a store of this run alone may be partly covered; the coverage table says how much
    assert refusal(mine, frozenset({mine}), 10, 4) is None
    # no exception orders and nothing of this run: nothing to report
    assert refusal(mine, frozenset({other}), 0, 0) is not None


def test_cases_of_another_run_in_the_store_are_left_out(tmp_path: Path) -> None:
    db = tmp_path / "mixed.sqlite3"
    build_store(db, CURRENT)
    store = WatchedStore(db)
    _run(store, [PASS_ORDER], OrderClient(), "an-older-run")
    store.close()
    stored = read_store(db, CURRENT)
    assert stored.run_ids == {CURRENT, "an-older-run"}
    assert len(stored.latest) == 8 and len(stored.earlier) == 1


# --- the committed files -------------------------------------------------------------------------

ROOT = Path(__file__).resolve().parents[3]
COMMITTED = ROOT / "docs" / "generated"


def test_the_committed_markdown_and_json_hold_the_same_figures() -> None:
    document = (COMMITTED / JSON_NAME).read_text(encoding="utf-8")
    report = report_from_json(document)  # the structure of the code, and every sum again
    assert render_json(report) == document
    assert render_markdown(report, AGENT) == (COMMITTED / MARKDOWN_NAME).read_text(encoding="utf-8")


def test_the_committed_json_has_the_tables_columns_and_kinds_the_code_makes(
    scenario: Scenario,
) -> None:
    committed = report_from_json((COMMITTED / JSON_NAME).read_text(encoding="utf-8"))
    fresh = report_from_json(json.dumps(scenario.document))
    assert [t.id for t in committed.tables] == [t.id for t in fresh.tables]
    for old, new in zip(committed.tables, fresh.tables, strict=True):
        assert (old.section, old.title, old.note, old.columns, old.sum_columns) == (
            new.section,
            new.title,
            new.note,
            new.columns,
            new.sum_columns,
        ), old.id
        assert (old.total is None) == (new.total is None), old.id


def test_the_committed_report_is_free_of_ids_and_paths() -> None:
    for name in (MARKDOWN_NAME, JSON_NAME):
        text = (COMMITTED / name).read_text(encoding="utf-8")
        assert not re.search(r"ORD-|MCH-|/home|/tmp", text), name


def test_a_document_that_does_not_fit_the_structure_is_refused(scenario: Scenario) -> None:
    good = json.dumps(scenario.document)
    report_from_json(good)
    assert scenario.document["tables"][3]["id"] == "shown"
    tampered = json.loads(good)
    tampered["tables"][3]["rows"][0]["cases"] += 1  # the rows no longer add up to the total
    with pytest.raises(EvalError):
        report_from_json(json.dumps(tampered))
    extra = json.loads(good)
    extra["tables"][0]["rows"][0]["invented"] = 1
    with pytest.raises(EvalError):
        report_from_json(json.dumps(extra))
    wrong_kind = json.loads(good)
    wrong_kind["tables"][3]["rows"][0]["cases"] = "3"
    with pytest.raises(EvalError):
        report_from_json(json.dumps(wrong_kind))
    bad_rate = json.loads(good)
    bad_rate["tables"][3]["rows"][0]["share"]["bps"] += 1
    with pytest.raises(EvalError):
        report_from_json(json.dumps(bad_rate))
    with pytest.raises(EvalError):
        report_from_json("[]")


# --- the pure functions -------------------------------------------------------------------------


def test_wilson_interval_matches_known_values() -> None:
    assert wilson_bps(8, 10, 196) == (4902, 9433)  # the textbook interval for 8 of 10
    assert wilson_bps(5, 7, 196) == (3589, 9178)
    assert wilson_bps(0, 10, 196) == (0, 2775)  # upper bound: z squared over n plus z squared
    assert wilson_bps(0, 0, 196) is None


@pytest.mark.parametrize("n", [1, 5, 339, 5000])
def test_wilson_lower_bound_at_one_hundred_percent_is_n_over_n_plus_z_squared(n: int) -> None:
    low, high = wilson_bps(n, n, 196) or (0, 0)
    z_squared = 38416  # 1.96 squared, in ten-thousandths
    assert low == (2 * n * 10_000 * 10_000 + (n * 10_000 + z_squared)) // (
        2 * (n * 10_000 + z_squared)
    )
    assert high == 10_000


def test_wilson_interval_of_larger_counts() -> None:
    assert wilson_bps(339, 339, 196) == (9888, 10_000)  # 339 / 342.8416 = 98.8795%
    assert wilson_bps(367, 367, 196) == (9896, 10_000)  # 367 / 370.8416 = 98.9641%
    assert wilson_bps(335, 360, 196) == (8995, 9525)  # 0.89950 to 0.95252


def test_figures_are_formatted_by_integer_arithmetic() -> None:
    assert percent_text(9888) == "98.88%" and percent_text(5) == "0.05%"
    assert percent_text(None) == "n/a"
    assert rate_text(Rate(339, 367)) == "339/367 = 92.37%"
    assert rate_text(Rate(0, 0)) == "0/0 = n/a"
    assert rate_text(Rate(1234, 5678)) == "1,234/5,678 = 21.73%"
    assert microcents_text(507_000, AGENT) == "0.005070"
    assert microcents_text(956_340_000_000, AGENT) == "9563.400000"
    assert microcents_text(49, AGENT) == "0.000000" and microcents_text(50, AGENT) == "0.000001"
    assert micros_text(1_500_000) == "1.50" and micros_text(1_004_999) == "1.00"
    assert micros_text(1_005_000) == "1.01"
    assert format_cell(Column("c", "C", Kind.COUNT), 1234567, AGENT) == "1,234,567"
    assert format_cell(Column("c", "C", Kind.COUNT), None, AGENT) == "-"


def test_a_table_whose_rows_do_not_add_up_to_its_total_cannot_be_built() -> None:
    columns = (Column("label", "L", Kind.TEXT), Column("n", "N", Kind.COUNT))
    rows: tuple[dict[str, Cell], ...] = ({"label": "a", "n": 1}, {"label": "b", "n": 2})
    Table("t", "s", "T", "", columns, rows, {"label": "all", "n": 3}, ("n",))
    with pytest.raises(AssertionError):
        Table("t", "s", "T", "", columns, rows, {"label": "all", "n": 4}, ("n",))
    with pytest.raises(AssertionError):
        Table("t", "s", "T", "", columns, ({"label": "a"},))  # a row without a column
    with pytest.raises(AssertionError):
        Table("t", "s", "T", "", columns, rows, None, ("n",))  # sums but no total


def _run_facts(**changes: Any) -> RunFacts:
    base: dict[str, Any] = {
        "source": ProposalSource.LIVE,
        "status": InvestigationStatus.COMPLETED,
        "failure_class": None,
        "tier": Tier.ROUTINE,
        "model_asked": "model-a",
        "model_served": "model-a",
        "effort": "medium",
        "prompt_version": "p1",
        "input_tokens": 10,
        "output_tokens": 5,
        "cache_write_tokens": 2,
        "cache_read_tokens": 1,
        "cost_microcents": 100,
        "duration_us": 2_000_000,
        "run_key": ("M", "inv-1", 1),
        "disposition": Disposition.PASS,
        "outcomes": {rule: RuleOutcome.PASSED for rule in Rule},
        "text_replaced": False,
    }
    base.update(changes)
    return RunFacts(**base)


def _case(
    order: str, agreement: Agreement, shown: CaseShown, *runs: RunFacts, **more: Any
) -> CaseFacts:
    return CaseFacts(
        key=("M", order),
        shown=shown,
        agreement=agreement,
        escalation=more.get("escalation", ()),
        runs=runs,
    )


def test_the_report_says_what_cache_writes_cost_more_at_their_published_price() -> None:
    name, price_in, _, _ = DEFAULT_AGENT_PARAMS.model_prices.value[0]
    assert price_in == 10  # cents per million tokens, so a quarter more is 2.5 cents per million
    runs = [
        _run_facts(model_asked=name, model_served=name, cache_write_tokens=2_000_000),
        # a served model without a price is charged as the one asked for
        _run_facts(model_asked=name, model_served="unpriced", cache_write_tokens=1_200_000),
    ]
    assert _cache_write_gap(runs, DEFAULT_AGENT_PARAMS) == 8 * MICROCENTS_PER_CENT


def test_a_served_model_that_differs_and_a_missing_one_are_reported() -> None:
    exceptions = {("M", "O1"): CoreView("A", "LOSS"), ("M", "O2"): CoreView("A", "LOSS")}
    latest = {
        ("M", "O1"): _case(
            "O1",
            Agreement.AGREE,
            CaseShown.LIVE,
            _run_facts(model_served="model-b", run_key=("M", "i1", 1)),
        ),
        ("M", "O2"): _case(
            "O2",
            Agreement.AGREE,
            CaseShown.LIVE,
            _run_facts(model_served=None, run_key=("M", "i2", 1)),
        ),
    }
    report = compute(EvalInput("r", exceptions, latest, (), REASONS), DEFAULT_PARAMS, AGENT)
    tables = {t.id: t for t in report.tables}
    (models,) = tables["models"].rows
    assert (models["runs"], models["as_asked"], models["other"], models["none"]) == (2, 0, 1, 1)
    (different,) = tables["model_differences"].rows
    assert different == {"tier": "routine", "asked": "model-a", "served": "model-b", "runs": 1}


def test_cases_without_a_live_run_and_orders_outside_the_set_have_their_own_rows() -> None:
    exceptions = {("M", "O1"): CoreView("A", "LOSS"), ("M", "O2"): CoreView("B", "NONE")}
    latest = {
        ("M", "O1"): _case("O1", Agreement.NOT_RUN, CaseShown.NO_ACTION),
        ("M", "OUT"): _case("OUT", Agreement.NOT_RUN, CaseShown.NO_ACTION),
    }
    report = compute(EvalInput("r", exceptions, latest, (), REASONS), DEFAULT_PARAMS, AGENT)
    tables = {t.id: t for t in report.tables}
    assert tables["outside_the_set"].rows[0]["cases"] == 1
    assert tables["coverage"].rows[0]["cases"] == 1 and tables["coverage"].rows[1]["cases"] == 1
    assert {r["label"]: r["cases"] for r in tables["tier_cases"].rows}["No live run"] == 1
    assert {r["label"]: r["cases"] for r in tables["no_answer"].rows} == {"No live run": 1}
    assert tables["not_live"].rows == ()  # a NO_ACTION case is not a rules-only case
    stats = tables["cost"].total
    assert stats is not None and stats["number"] == 0 and stats["mean"] is None
    render_markdown(report, AGENT)  # a report with empty groups still renders
    assert report_from_json(render_json(report)).tables == report.tables


def test_an_escalated_case_with_no_upper_run_and_a_refusal_are_in_their_own_rows() -> None:
    exceptions = {("M", "O1"): CoreView("A", "LOSS")}
    refused = _run_facts(
        status=InvestigationStatus.FAILED,
        failure_class=FailureClass.REFUSAL,
        disposition=Disposition.FAILED,
    )
    latest = {
        ("M", "O1"): _case(
            "O1",
            Agreement.FAILED,
            CaseShown.RULES_ONLY,
            refused,
            escalation=(EscalationReason.REFUSAL.value,),
        )
    }
    report = compute(EvalInput("r", exceptions, latest, (), REASONS), DEFAULT_PARAMS, AGENT)
    tables = {t.id: t for t in report.tables}
    outcomes = {r["label"]: r["cases"] for r in tables["upper_outcome"].rows}
    assert outcomes["No upper run stored"] == 1
    assert tables["failed_runs"].rows[0]["label"] == "REFUSAL"
    assert replace(refused).is_live
    unknown = replace(latest[("M", "O1")], escalation=("A_REASON_FROM_THE_FUTURE",))
    with pytest.raises(EvalError):
        compute(
            EvalInput("r", exceptions, {("M", "O1"): unknown}, (), REASONS),
            DEFAULT_PARAMS,
            AGENT,
        )


def test_disagreeing_and_undecided_answers_and_a_failed_routine_run_with_an_upper_answer() -> None:
    exceptions = {
        ("M", "O1"): CoreView("A", "LOSS"),
        ("M", "O2"): CoreView("A", "LOSS"),
        ("M", "O3"): CoreView("B", "LOSS"),
    }
    disagree, undecided = Agreement.DISAGREE, Agreement.NO_OPINION
    failed_routine = _run_facts(
        status=InvestigationStatus.FAILED,
        failure_class=FailureClass.BAD_SCHEMA,
        disposition=Disposition.FAILED,
    )
    upper = {"tier": Tier.UPPER, "run_key": ("M", "i", 2)}
    latest = {
        ("M", "O1"): _case(
            "O1",
            disagree,
            CaseShown.RULES_ONLY,
            _run_facts(),
            _run_facts(**upper),
            escalation=(EscalationReason.DISAGREE.value,),
        ),
        ("M", "O2"): _case(
            "O2",
            undecided,
            CaseShown.RULES_ONLY,
            _run_facts(),
            _run_facts(**upper),
            escalation=(EscalationReason.NO_OPINION.value,),
        ),
        # a failed routine run, escalated because of it, and an accepted upper run that is shown:
        # the case has an answer, the run failed
        ("M", "O3"): _case(
            "O3",
            Agreement.AGREE,
            CaseShown.LIVE,
            failed_routine,
            _run_facts(**upper),
            escalation=(EscalationReason.BAD_SCHEMA.value,),
        ),
    }
    report = compute(EvalInput("r", exceptions, latest, (), REASONS), DEFAULT_PARAMS, AGENT)
    tables = {t.id: t for t in report.tables}
    values = {r["label"]: r["cases"] for r in tables["agreement_values"].rows}
    assert values == {"AGREE": 1, "PARTIAL": 0, "DISAGREE": 1, "NO_OPINION": 1}
    total = tables["agreement_values"].total
    assert total is not None and total["cases"] == 3
    assert [(r["group"], r["detail"]) for r in tables["not_live"].rows] == [
        ("Anything else", "Last live run (upper tier): PASS, agreement DISAGREE"),
        ("Anything else", "Last live run (upper tier): PASS, agreement NO_OPINION"),
    ]
    assert [(r["label"], r["cases"]) for r in tables["failed_cases"].rows] == [
        ("A failed run, and an answer from another run", 1),
        ("A failed run, and no answer", 0),
    ]
    assert tables["failed_runs"].rows == (
        {"label": "BAD_SCHEMA", "routine": 1, "upper": 0, "all": 1},
    )
    assert {r["label"]: r["cases"] for r in tables["escalation_reasons"].rows} == {
        "DISAGREE": 1,
        "NO_OPINION": 1,
        "BAD_SCHEMA": 1,
    }


def test_times_keep_the_stored_precision_and_only_the_display_rounds() -> None:
    exceptions = {("M", "O1"): CoreView("A", "LOSS"), ("M", "O2"): CoreView("A", "LOSS")}
    latest = {
        ("M", order): _case(
            order,
            Agreement.AGREE,
            CaseShown.LIVE,
            _run_facts(duration_us=1_000_400, run_key=("M", order, 1)),
        )
        for order in ("O1", "O2")
    }
    report = compute(EvalInput("r", exceptions, latest, (), REASONS), DEFAULT_PARAMS, AGENT)
    found = {t.id: t for t in report.tables}["time"]
    (routine, _upper) = found.rows
    assert routine["total"] == 2_000_800  # not 2,000,000: no run is cut to whole milliseconds
    column = next(c for c in found.columns if c.key == "total")
    assert format_cell(column, routine["total"], AGENT) == "2.00"
    assert format_cell(column, 3_001_200 + 4_000, AGENT) == "3.01"


def test_the_opening_text_says_what_of_the_design_is_not_in_the_report(scenario: Scenario) -> None:
    sentence = (
        "Not in this report (architecture 4.10): the control orders and the repeated runs, which"
        " have their own report (`docs/generated/agent-controls.md`), the model comparison and"
        " the routed result, the oracle and null-agent wiring checks, the hand-verified cases,"
        " the separate metrics other than those below, and the commit in the stamp."
    )
    assert re.sub(r"\s+", " ", scenario.markdown).count(sentence) == 1
    assert scenario.document["about"].count(sentence) == 1


def test_an_edited_total_of_any_summed_column_is_refused(scenario: Scenario) -> None:
    good = json.dumps(scenario.document)
    ids = [t["id"] for t in scenario.document["tables"]]
    cause = ids.index("agreement_by_cause")
    for column in ("exceptions", "not_stored", "no_answer", "answered", "agree", "no_opinion"):
        tampered = json.loads(good)
        tampered["tables"][cause]["total"][column] += 1
        with pytest.raises(EvalError):
            report_from_json(json.dumps(tampered))
