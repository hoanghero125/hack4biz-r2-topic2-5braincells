"""The control test of the agent (design 4.10): which orders are asked, how a call is recorded, and
what the report counts. Over the mini data set, with a stand-in model client."""

from __future__ import annotations

from collections import Counter
from pathlib import Path
from typing import Any

import pytest

from mra.agent_controls import (
    CASES_PER_CAUSE,
    LOOKALIKES,
    REPEATS,
    Ask,
    compute,
    markdown,
    select,
)
from mra.batch.controls import ask_all, read_results
from mra.core.loader import load_dataset
from mra.core.params import DEFAULT_PARAMS
from mra.core.pipeline import run_all
from mra.core.records import MerchantId, OrderId
from tests.batch.run_support import GOOD_ORDERS, OrderClient, merchant_id, other_cause_answer
from tests.core.causes_support import mini_dataset, mini_run
from tests.core.measures_support import GENERATED

ASKS = select(mini_run().merchant_runs, mini_dataset().scope)


def _primary(ask: Ask) -> str:
    return mini_run().merchant_runs[ask.merchant_id].assessments[ask.order_id].primary


def _good_asks(turns: int = 1) -> list[Ask]:
    merchant = MerchantId(merchant_id())
    return [
        Ask("repeat", "SOME_CAUSE", merchant, OrderId(order), turn)
        for order in GOOD_ORDERS
        for turn in range(1, turns + 1)
    ]


def test_every_waiting_order_is_asked_once_and_clean_orders_are_clean() -> None:
    assessments = [a for run in mini_run().merchant_runs.values() for a in run.assessments.values()]
    waiting = [a for a in ASKS if a.group == "waiting"]
    assert len(waiting) == sum(1 for a in assessments if a.primary == "IN_TRANSIT") > 0
    assert {_primary(a) for a in ASKS if a.group == "clean"} == {"NONE"}
    once = [(a.merchant_id, a.order_id) for a in ASKS if a.group != "repeat"]
    assert len(once) == len(set(once))


def test_an_exception_is_asked_three_times_and_no_cause_more_than_three_cases() -> None:
    turns: dict[tuple[str, str], set[int]] = {}
    for ask in ASKS:
        if ask.group == "repeat":
            turns.setdefault((ask.kind, ask.order_id), set()).add(ask.turn)
            assert _primary(ask) == ask.kind
    assert turns and all(t == set(range(1, REPEATS + 1)) for t in turns.values())
    assert max(Counter(cause for cause, _ in turns).values()) <= CASES_PER_CAUSE


def test_a_call_is_recorded_once_and_a_finished_call_is_not_made_again(tmp_path: Path) -> None:
    file = tmp_path / "calls.jsonl"
    asks = _good_asks()
    ask_all(asks, mini_run(), mini_dataset().scope, OrderClient(), file, pool=2, budget_cents=100)
    rows = read_results(file)
    assert set(rows) == {a.key for a in asks}
    for row in rows.values():
        assert row["cause"] == row["core"] and row["accepted"] and row["failure"] is None
        assert int(row["cost_microcents"] or 0) > 0
        assert not {"explanation", "draft", "result", "facts"} & set(row)  # no text of an answer
    silent = OrderClient(forbid=True)
    ask_all(asks, mini_run(), mini_dataset().scope, silent, file, pool=2, budget_cents=100)
    assert read_results(file) == rows


def test_no_call_starts_once_the_budget_is_spent(tmp_path: Path) -> None:
    file = tmp_path / "calls.jsonl"
    dear = OrderClient(tokens=(10_000_000, 0))
    ask_all(_good_asks(), mini_run(), mini_dataset().scope, dear, file, pool=1, budget_cents=1)
    assert len(read_results(file)) == 1


def test_a_cause_the_rules_did_not_find_is_recorded_as_the_agent_said_it(tmp_path: Path) -> None:
    order = GOOD_ORDERS[0]
    client = OrderClient(answers={order: other_cause_answer(order)})
    file = tmp_path / "calls.jsonl"
    ask_all(
        _good_asks()[:1], mini_run(), mini_dataset().scope, client, file, pool=1, budget_cents=100
    )
    (row,) = read_results(file).values()
    assert row["cause"] == "PAYOUT_NETTING" != row["core"]


def _row(ask: Ask, core: str, cause: str | None, **changes: Any) -> dict[str, Any]:
    row = {
        "key": ask.key,
        "group": ask.group,
        "kind": ask.kind,
        "order_id": ask.order_id,
        "turn": ask.turn,
        "core": core,
        "cause": cause,
        "confidence": "HIGH",
        "chases": False,
        "accepted": cause is not None,
        "failure": None if cause else "BAD_SCHEMA",
        "model": "model-a",
        "prompt_version": "p1",
        "cost_microcents": 1_000_000,
    }
    return row | changes


def test_the_report_counts_what_was_answered_invented_chased_and_changed() -> None:
    m = MerchantId("M")
    kind = LOOKALIKES[0][0]
    one = [Ask("waiting", "", m, OrderId(f"W{i}")) for i in range(4)]
    two = [Ask("clean", kind, m, OrderId(f"C{i}")) for i in range(3)]
    three = [Ask("repeat", "X", m, OrderId(f"R{i}"), t) for i in range(3) for t in (1, 2, 3)]
    rows = [
        _row(one[0], "IN_TRANSIT", "IN_TRANSIT"),
        _row(one[1], "IN_TRANSIT", "UNDETERMINED"),
        _row(one[2], "IN_TRANSIT", "COD_NOT_REMITTED", chases=True, accepted=False),
        _row(two[0], "NONE", "NONE"),
        _row(two[1], "NONE", None),
        *(_row(a, "X", "X") for a in three[:3]),
        *(_row(a, "X", cause) for a, cause in zip(three[3:6], ("X", "Y", "X"), strict=True)),
        *(_row(a, "X", cause) for a, cause in zip(three[6:], ("X", None, "X"), strict=True)),
    ]
    report = compute([*one, *two, *three], {r["key"]: r for r in rows}, "run-1")
    waiting, clean, repeats = report["waiting"], report["clean"], report["repeats"]
    assert (waiting["planned"], waiting["asked"], waiting["answered"]) == (4, 3, 3)
    assert (waiting["expected_cause"], waiting["undetermined"]) == (1, 1)
    assert waiting["other_causes"] == {"COD_NOT_REMITTED": 1} and waiting["invented"] == ["W2"]
    assert (waiting["chases"], waiting["chases_accepted"], waiting["accepted"]) == (1, 0, 2)
    assert (clean["planned"], clean["asked"], clean["answered"]) == (3, 2, 1)
    assert clean["failures"] == {"BAD_SCHEMA": 1} and clean["invented"] == []
    assert report["clean_groups"][0] == {"group": kind, "asked": 2, "none": 1}
    assert (repeats["cases"], repeats["same_cause_every_time"]) == (3, 1)
    assert repeats["changed"] == ["R1"] and repeats["no_answer_on_a_turn"] == ["R2"]
    assert repeats["agrees_by_turn"] == [3, 1, 3]
    assert (repeats["turns"], repeats["valid_answers"], repeats["valid_and_agree"]) == (9, 8, 7)
    assert (report["calls"], report["cost_microcents"]) == (14, 14_000_000)
    text = markdown(report)
    assert "| Orders planned | 4 | 3 |" in text
    assert "Orders where a cause was invented: W2." in text
    assert "without being told" in text


@pytest.mark.data
def test_the_selection_over_the_organisers_data(data_root: Path) -> None:
    dataset = load_dataset(data_root)
    asks = select(run_all(dataset, DEFAULT_PARAMS).merchant_runs, dataset.scope)
    assert Counter(a.group for a in asks) == {"waiting": 220, "clean": 100, "repeat": 180}
    assert Counter(a.kind for a in asks if a.group == "clean") == dict(LOOKALIKES)


@pytest.mark.data
def test_the_committed_report_is_the_one_the_committed_calls_give(data_root: Path) -> None:
    dataset = load_dataset(data_root)
    assurance = run_all(dataset, DEFAULT_PARAMS)
    asks = select(assurance.merchant_runs, dataset.scope)
    results = read_results(GENERATED / "agent-controls-calls.jsonl")
    assert set(results) == {ask.key for ask in asks}  # every planned call was made, no other
    report = compute(asks, results, assurance.run_id)
    assert markdown(report) == (GENERATED / "agent-controls.md").read_text(encoding="utf-8")
    assert report["waiting"]["chases"] == report["clean"]["chases"] == 0
