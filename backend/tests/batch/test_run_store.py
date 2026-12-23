"""What a batch run stores of each case (AC-108 to AC-111): the case as `run_case` returns it, no
text the checker did not accept unchanged, no error message, and the steps without what the model
or a tool said. The criteria are in `ACCEPTANCE_STORE.md` in this folder.

The model is a fake client that answers per order and the tools are the real ones over the mini
data set; every database is a file under a temporary folder."""

import json
import logging
from pathlib import Path

import pytest

from mra.agent.client import ModelResponse
from mra.batch.case import run_case
from mra.core.params import DEFAULT_PARAMS
from mra.core.policy import NoAction, ProposalPlan, Wait, decide
from mra.core.records import OrderId
from tests.agent.loop_support import ROUTINE_MODEL, UPPER_MODEL, text_block
from tests.batch.run_support import (
    EXCEPTIONS,
    GOOD_ORDERS,
    RUN_ID,
    SOME_ORDER,
    OrderClient,
    audit_payloads,
    bad_on_routine,
    batch,
    database_bytes,
    good_answer,
    investigation_rows,
    merchant_id,
    merchant_run,
    merchant_scope,
    open_store,
    other_cause_answer,
    partial_answer,
    runs_of_case,
    tool_turn_with,
    unknown_tool_block,
    with_explanation,
)
from tests.batch.test_case import body

KIND_OF = {NoAction: "NO_ACTION", Wait: "WAIT", ProposalPlan: "PROPOSAL_PLAN"}
STEP_KEYS = {
    "sequence",
    "kind",
    "model_served",
    "message_id",
    "stop_reason",
    "usage",
    "tool_name",
    "is_error",
    "error",
    "record_ids",
}


# --- AC-108: a case stored as run_case returns it -----------------------------------------------


def test_ac108_each_selected_order_has_a_case_equal_to_what_run_case_gives(tmp_path: Path) -> None:
    store = open_store(tmp_path)
    answers = {
        "ORD-0048": other_cause_answer("ORD-0048"),
        "ORD-0049": partial_answer("ORD-0049"),
    }
    report = batch(store, EXCEPTIONS, OrderClient(answers=answers), pool=1)
    assert report.run_id == RUN_ID and str(report.merchant_id) == merchant_id()
    assert report.selected == len(EXCEPTIONS) and report.not_started == 0
    assert report.stopped is None
    assert [str(o.order_id) for o in report.outcomes] == EXCEPTIONS

    seen_shown = set()
    for order in EXCEPTIONS:
        expected = run_case(
            merchant_run(), merchant_scope(), OrderId(order), client=OrderClient(answers=answers)
        )
        view = store.latest_case(merchant_id(), order, RUN_ID)
        assert view is not None, order
        assert view.shown.value == expected.shown.value
        assert view.agreement == expected.agreement.value
        assert tuple(view.escalation) == tuple(e.value for e in expected.escalation)
        decision = decide(merchant_run(), OrderId(order), DEFAULT_PARAMS)
        assert view.decision_kind.value == KIND_OF[type(decision)]
        runs = runs_of_case(tmp_path / "workflow.sqlite3", view.case_id)
        stored_order = [r["tier"] if r["source"] == "LIVE" else "rules" for r in runs]
        wanted = [str(r.investigation.tier) for r in expected.live_runs]
        wanted += ["rules"] if expected.rules_only is not None else []
        assert stored_order == wanted, order
        seen_shown.add(view.shown.value)
    assert seen_shown == {"LIVE", "RULES_ONLY"}


def test_ac108_the_case_of_an_order_that_needed_no_action_is_stored_too(tmp_path: Path) -> None:
    store = open_store(tmp_path)
    matched = "ORD-0044"
    assert isinstance(decide(merchant_run(), OrderId(matched), DEFAULT_PARAMS), NoAction)
    client = OrderClient(answers={matched: body(matched)})
    batch(store, [matched], client)
    view = store.latest_case(merchant_id(), matched, RUN_ID)
    assert view is not None
    assert view.decision_kind.value == "NO_ACTION" and view.shown.value == "NO_ACTION"
    assert view.shown_run is None


def test_ac108_a_case_escalated_for_a_bad_schema_is_stored_with_that_reason(
    tmp_path: Path,
) -> None:
    store = open_store(tmp_path)
    order = GOOD_ORDERS[0]
    client = OrderClient(hook=bad_on_routine)
    report = batch(store, [order], client)
    assert report.stopped is None
    view = store.latest_case(merchant_id(), order, RUN_ID)
    assert view is not None
    assert tuple(view.escalation) == ("BAD_SCHEMA",)
    assert view.shown.value == "LIVE" and view.agreement == "AGREE"
    assert client.models_for(order) == [ROUTINE_MODEL] * 2 + [UPPER_MODEL] * 2
    stored = runs_of_case(tmp_path / "workflow.sqlite3", view.case_id)
    assert [(r["tier"], r["status"]) for r in stored] == [
        ("routine", "FAILED"),
        ("upper", "COMPLETED"),
    ]
    rows = investigation_rows(tmp_path / "workflow.sqlite3", "source = 'LIVE'")
    assert sorted(r["failure_class"] or "" for r in rows) == ["", "BAD_SCHEMA"]


# --- AC-109: no text the checker did not accept unchanged ---------------------------------------

PHRASE = "quokka zebra sentinel phrase"


def test_ac109_a_rejected_answer_and_a_replaced_text_leave_no_text_in_the_database(
    tmp_path: Path,
) -> None:
    store = open_store(tmp_path)
    rejected, replaced = "ORD-0046", "ORD-0049"
    answers = {
        rejected: with_explanation(rejected, f"{PHRASE} {{{{{rejected}.nope}}}}."),
        replaced: with_explanation(replaced, f"{PHRASE}: we set aside a provision for it."),
    }
    batch(store, [rejected, replaced], OrderClient(answers=answers))
    raw = database_bytes(tmp_path)
    assert PHRASE.encode() not in raw and b"quokka" not in raw
    assert PHRASE not in audit_payloads(store) and "quokka" not in audit_payloads(store)

    for order, replaced_text in ((rejected, 0), (replaced, 1)):
        view = store.latest_case(merchant_id(), order, RUN_ID)
        assert view is not None
        stored = runs_of_case(tmp_path / "workflow.sqlite3", view.case_id)
        live = [r for r in stored if r["source"] == "LIVE"]
        assert live, order
        for run in live:
            assert run["result"] is None and run["facts"] is None
            assert run["servable"] == 0
            assert run["text_replaced"] == replaced_text
        assert view.shown.value == "RULES_ONLY"


# --- AC-110: no error message -----------------------------------------------------------------


def test_ac110_a_field_that_fails_validation_leaves_its_value_nowhere(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, capsys: pytest.CaptureFixture[str]
) -> None:
    sentinel = "SENTINELXYZ"
    bad = dict(good_answer("ORD-0046"))
    bad["confidence"] = sentinel
    caplog.set_level(logging.DEBUG)
    store = open_store(tmp_path)
    batch(store, ["ORD-0046"], OrderClient(answers={"ORD-0046": bad}))
    # the same answer comes from both tiers, so the case holds two failed runs: check every row
    rows = investigation_rows(tmp_path / "workflow.sqlite3", "source = 'LIVE'")
    assert sorted(r["tier"] for r in rows) == ["routine", "upper"]
    for row in rows:
        assert row["status"] == "FAILED" and row["failure_class"] == "BAD_SCHEMA"
        assert row["result"] is None
        assert sentinel not in str(tuple(row))
    assert sentinel.encode() not in database_bytes(tmp_path)
    assert sentinel not in audit_payloads(store)
    assert sentinel not in caplog.text
    assert not [r for r in caplog.records if sentinel in r.getMessage() or sentinel in str(r.args)]
    captured = capsys.readouterr()
    assert sentinel not in captured.out + captured.err


# --- AC-111: the steps --------------------------------------------------------------------------


def test_ac111_stored_steps_have_the_keys_of_the_design_and_hold_nothing_that_was_said(
    tmp_path: Path,
) -> None:
    said_by_model = "SENTINEL-ASSISTANT-TEXT"
    tool_input = "SENTINEL-TOOL-INPUT"

    def hook(order: str, stage: int, model: str) -> ModelResponse | None:
        if stage == 1:
            return tool_turn_with(order, text_block(said_by_model), unknown_tool_block(tool_input))
        return None

    store = open_store(tmp_path)
    batch(store, [SOME_ORDER], OrderClient(hook=hook))
    raw = database_bytes(tmp_path)
    for text in (said_by_model, tool_input, "no_such_tool"):
        assert text.encode() not in raw, text
    assert said_by_model not in audit_payloads(store) and tool_input not in audit_payloads(store)

    (row,) = investigation_rows(tmp_path / "workflow.sqlite3", "source = 'LIVE'")
    steps = json.loads(row["steps"])
    assert [s["sequence"] for s in steps] == list(range(1, len(steps) + 1))
    for step in steps:
        assert set(step) == STEP_KEYS
        assert step["kind"] in {"MODEL_TURN", "TOOL_CALL"}
        assert isinstance(step["usage"], list) and len(step["usage"]) == 4
    tools = [s for s in steps if s["kind"] == "TOOL_CALL"]
    assert sorted(s["tool_name"] for s in tools) == ["UNKNOWN", "get_order_dossier"]
    unknown = next(s for s in tools if s["tool_name"] == "UNKNOWN")
    assert unknown["is_error"] is True
    assert any(s["message_id"] == "msg_hook" for s in steps if s["kind"] == "MODEL_TURN")


def test_ac111_the_record_ids_of_a_step_are_ids_the_registry_of_the_run_holds(
    tmp_path: Path,
) -> None:
    def hook(order: str, stage: int, model: str) -> ModelResponse | None:
        return tool_turn_with(order, unknown_tool_block("x")) if stage == 1 else None

    store = open_store(tmp_path)
    batch(store, [SOME_ORDER], OrderClient(hook=hook))
    held = (
        run_case(
            merchant_run(),
            merchant_scope(),
            OrderId(SOME_ORDER),
            client=OrderClient(hook=hook),
        )
        .live_runs[0]
        .investigation.registry
    )
    ids = {r.record_id for r in held.records()}
    (row,) = investigation_rows(tmp_path / "workflow.sqlite3", "source = 'LIVE'")
    steps = json.loads(row["steps"])
    dossier = next(s for s in steps if s["tool_name"] == "get_order_dossier")
    assert dossier["record_ids"] and SOME_ORDER in dossier["record_ids"]
    assert len(dossier["record_ids"]) == len(set(dossier["record_ids"]))
    for step in steps:
        assert set(step["record_ids"]) <= ids
        if step["kind"] == "MODEL_TURN":
            assert step["record_ids"] == []
