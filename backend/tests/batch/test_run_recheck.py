"""Checking a stored run again (AC-133, AC-134, AC-136, AC-142): a reused run is checked exactly as
it was the first time, including an owner the checker replaced, and a stored row that today's rules
cannot read is asked again instead of stopping the run. The criteria are in `ACCEPTANCE_STORE.md`
in this folder."""

import copy
import logging
from dataclasses import fields, replace
from pathlib import Path
from typing import Any

import pytest

from mra.agent.schema import _TEXT_MAX
from mra.batch.run import AGENT_ACTOR
from tests.batch.run_support import (
    GOOD_ORDERS,
    OrderClient,
    answer_with,
    batch,
    investigation_rows,
    merchant_id,
    open_store,
    with_explanation,
)
from tests.workflow.investigation_support import attr, case, case_run, counts

ORDER = GOOD_ORDERS[0]
SENTINEL = "quokka-stored-sentinel-text"
OLD_RUN = "run-old"


def replaced_owner_client(order: str = ORDER) -> OrderClient:
    return OrderClient(answers={order: answer_with(order, owner="store_ops")})


def check_of(view: Any) -> tuple[str, dict[str, str], str | None]:
    return view.check.disposition, dict(view.check.outcomes), view.check.owner_replaced_with


# --- AC-133: the owner the checker replaced is kept -----------------------------------------------


def test_ac133_a_replaced_owner_is_stored_with_the_run_and_the_check_says_so(
    tmp_path: Path,
) -> None:
    store = open_store(tmp_path)
    report = batch(store, [ORDER], replaced_owner_client())
    (outcome,) = report.outcomes
    (run,) = outcome.case.live_runs
    assert run.check.disposition.name == "PASS_WITH_WARNINGS"
    assert run.check.owner_replaced_with is not None
    assert run.check.owner_replaced_with != "store_ops"
    (row,) = investigation_rows(tmp_path / "workflow.sqlite3", "source = 'LIVE'")
    assert row["answered_owner"] == "store_ops"
    stored = row["result"]
    assert stored is not None and run.check.owner_replaced_with in stored
    assert "store_ops" not in stored


def test_ac133_a_run_whose_owner_was_not_replaced_stores_no_answered_owner(
    tmp_path: Path,
) -> None:
    store = open_store(tmp_path)
    batch(store, [ORDER], OrderClient())
    rows = investigation_rows(tmp_path / "workflow.sqlite3", "source = 'LIVE'")
    assert len(rows) == 1
    assert rows[0]["answered_owner"] is None


def test_ac133_a_run_that_is_not_servable_stores_no_answered_owner(tmp_path: Path) -> None:
    store = open_store(tmp_path)
    broken = with_explanation(ORDER, f"Zebra phrase {{{{{ORDER}.nope}}}}.")
    broken["proposed_action"]["owner_team"] = "store_ops"
    batch(store, [ORDER], OrderClient(answers={ORDER: broken}))
    rows = investigation_rows(tmp_path / "workflow.sqlite3", "source = 'LIVE'")
    assert rows and all(r["result"] is None for r in rows)
    assert all(r["answered_owner"] is None for r in rows)


# --- AC-134: run again after a replacement ----------------------------------------------------


def test_ac134_a_second_run_is_unchanged_and_the_check_still_says_the_owner_was_replaced(
    tmp_path: Path,
) -> None:
    store = open_store(tmp_path)
    path = tmp_path / "workflow.sqlite3"
    first = batch(store, [ORDER], replaced_owner_client())
    (first_outcome,) = first.outcomes
    assert first_outcome.recorded.stored
    investigation_id = first_outcome.case.live_runs[0].investigation.investigation_id
    before_view = store.get_investigation(merchant_id(), investigation_id)
    assert before_view is not None
    before = counts(path)
    events = len(store.audit_events(merchant_id()))

    for _ in range(2):
        silent = OrderClient(forbid=True)
        again = batch(store, [ORDER], silent)
        assert silent.log == []
        (outcome,) = again.outcomes
        assert outcome.recorded.stored is False
        assert outcome.recorded.case_id == first_outcome.recorded.case_id
        assert counts(path) == before
        assert len(store.audit_events(merchant_id())) == events

    view = store.get_investigation(merchant_id(), investigation_id)
    assert view is not None
    assert check_of(view) == check_of(before_view)
    disposition, outcomes, owner = check_of(view)
    assert disposition == "PASS_WITH_WARNINGS"
    assert outcomes["C7"] == "FIRED"
    assert owner is not None and owner != "store_ops"
    result: Any = view.investigation.result
    assert result is not None
    assert result["proposed_action"]["owner_team"] == owner


def test_ac134_another_run_id_checks_the_stored_run_to_the_same_result(tmp_path: Path) -> None:
    store = open_store(tmp_path)
    first = batch(store, [ORDER], replaced_owner_client())
    silent = OrderClient(forbid=True)
    second = batch(store, [ORDER], silent, run_id="run-two")
    assert silent.log == []
    old = first.outcomes[0].case.live_runs[0].check
    (new_outcome,) = second.outcomes
    (new_run,) = new_outcome.case.live_runs
    assert new_run.reused is True
    assert new_run.check.disposition is old.disposition
    assert new_run.check.owner_replaced_with == old.owner_replaced_with
    assert new_run.check.outcomes == old.outcomes


# --- AC-136: a stored row today's rules cannot read ---------------------------------------------


def corrupt_stored_run(tmp_path: Path, how: str) -> tuple[Any, str]:
    """A store holding, as the only attempt of the routine key of `ORDER`, a live completed run
    whose result or facts today's rules refuse. Returns the store and the key. The `action_`
    variants start from a run whose owner was replaced, so the row carries `answered_owner`."""
    seed = open_store(tmp_path, "seed.sqlite3")
    batch(seed, [ORDER], replaced_owner_client() if how.startswith("action_") else OrderClient())
    (stored,) = seed.reusable_investigations(merchant_id())
    result: Any = copy.deepcopy(stored.result)
    facts: Any = copy.deepcopy(list(stored.facts or ()))
    assert result is not None and facts
    if how == "text":
        result["explanation"]["en"] = SENTINEL + " " + "x" * _TEXT_MAX
    else:
        result["explanation"]["en"] = SENTINEL
        if how == "value_type":
            facts[0]["value_type"] = SENTINEL
        elif how == "missing_key":
            del facts[0]["table"]
        elif how == "wrong_type":
            facts[0]["sources"] = 7
        elif how == "action_list":
            result["proposed_action"] = ["not", "an", "object"]
        elif how == "action_string":
            result["proposed_action"] = "not an object"
        else:
            clash = copy.deepcopy(facts[0])
            clash["value"] = int(clash["value"]) + 1
            facts.append(clash)
    new = attr("NewInvestigation")(
        **{f.name: getattr(stored, f.name) for f in fields(attr("NewInvestigation"))}
    )
    new = replace(new, result=result, facts=tuple(facts))
    store = open_store(tmp_path)
    store.record_case(
        merchant_id(),
        case(order_id=ORDER, run_id=OLD_RUN, runs=(case_run(new=new),)),
        AGENT_ACTOR,
    )
    assert [i.investigation_id for i in store.reusable_investigations(merchant_id())] == [
        stored.investigation_id
    ]
    return store, stored.investigation_id


@pytest.mark.parametrize("how", ["text", "value_type", "clash"])
def test_ac136_a_row_the_rules_refuse_is_asked_again_and_appended(tmp_path: Path, how: str) -> None:
    store, investigation_id = corrupt_stored_run(tmp_path, how)
    client = OrderClient()
    report = batch(store, [ORDER], client)
    assert client.orders_asked == [ORDER]
    assert report.stopped is None and len(report.outcomes) == 1
    assert report.outcomes[0].recorded.stored
    found = investigation_rows(
        tmp_path / "workflow.sqlite3", "investigation_id = ?", (investigation_id,)
    )
    assert [(r["attempt"], r["status"]) for r in found] == [(1, "COMPLETED"), (2, "COMPLETED")]
    assert SENTINEL not in (found[1]["result"] or "")
    view = store.latest_case(merchant_id(), ORDER, "run-one")
    assert view is not None and view.shown.value == "LIVE"


def test_ac136_the_others_are_not_held_back_by_the_refused_row(tmp_path: Path) -> None:
    store, _ = corrupt_stored_run(tmp_path, "text")
    orders = GOOD_ORDERS[:3]
    client = OrderClient()
    report = batch(store, orders, client, pool=4)
    assert sorted(client.orders_asked) == sorted(orders)
    assert len(report.outcomes) == 3 and all(o.recorded.stored for o in report.outcomes)


@pytest.mark.parametrize("how", ["text", "value_type", "clash"])
def test_ac136_the_stored_text_is_in_no_log_record_and_no_output_stream(
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
    capsys: pytest.CaptureFixture[str],
    how: str,
) -> None:
    store, investigation_id = corrupt_stored_run(tmp_path, how)
    capsys.readouterr()
    with caplog.at_level(logging.DEBUG):
        batch(store, [ORDER], OrderClient())
    out, err = capsys.readouterr()
    assert SENTINEL not in out and SENTINEL not in err
    assert SENTINEL not in caplog.text
    for record in caplog.records:
        assert SENTINEL not in record.getMessage()
        assert SENTINEL not in str(record.args) and SENTINEL not in str(record.exc_info)
    warnings = [
        r
        for r in caplog.records
        if r.levelno == logging.WARNING and investigation_id in r.getMessage()
    ]
    assert len(warnings) == 1
    text = warnings[0].getMessage()
    assert merchant_id() in text
    assert {"text": "ValidationError", "value_type": "ValueError", "clash": "RegistryConflict"}[
        how
    ] in text
    assert warnings[0].exc_info is None


# --- AC-142: a stored row with a malformed fact -------------------------------------------------


@pytest.mark.parametrize("how", ["missing_key", "wrong_type"])
def test_ac142_a_row_with_a_malformed_fact_is_asked_again_and_appended(
    tmp_path: Path, how: str
) -> None:
    store, investigation_id = corrupt_stored_run(tmp_path, how)
    client = OrderClient()
    report = batch(store, [ORDER], client)
    assert client.orders_asked == [ORDER]
    assert report.stopped is None and len(report.outcomes) == 1
    assert report.outcomes[0].recorded.stored
    found = investigation_rows(
        tmp_path / "workflow.sqlite3", "investigation_id = ?", (investigation_id,)
    )
    assert [(r["attempt"], r["status"]) for r in found] == [(1, "COMPLETED"), (2, "COMPLETED")]


@pytest.mark.parametrize(
    ("how", "error"), [("missing_key", "KeyError"), ("wrong_type", "TypeError")]
)
def test_ac142_the_warning_names_the_investigation_and_the_class_only(
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
    capsys: pytest.CaptureFixture[str],
    how: str,
    error: str,
) -> None:
    store, investigation_id = corrupt_stored_run(tmp_path, how)
    capsys.readouterr()
    with caplog.at_level(logging.DEBUG):
        batch(store, [ORDER], OrderClient())
    out, err = capsys.readouterr()
    assert SENTINEL not in out + err + caplog.text
    warnings = [
        r
        for r in caplog.records
        if r.levelno == logging.WARNING and investigation_id in r.getMessage()
    ]
    assert len(warnings) == 1
    text = warnings[0].getMessage()
    assert merchant_id() in text and error in text
    assert warnings[0].exc_info is None
    assert "'table'" not in text


@pytest.mark.parametrize("how", ["action_list", "action_string"])
def test_ac142_a_row_whose_proposed_action_is_not_an_object_is_asked_again_and_appended(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, how: str
) -> None:
    store, investigation_id = corrupt_stored_run(tmp_path, how)
    (stored,) = store.reusable_investigations(merchant_id())
    assert stored.answered_owner == "store_ops"
    client = OrderClient()
    with caplog.at_level(logging.DEBUG):
        report = batch(store, [ORDER], client)
    assert client.orders_asked == [ORDER]
    assert report.stopped is None and report.outcomes[0].recorded.stored
    found = investigation_rows(
        tmp_path / "workflow.sqlite3", "investigation_id = ?", (investigation_id,)
    )
    assert [(r["attempt"], r["status"]) for r in found] == [(1, "COMPLETED"), (2, "COMPLETED")]
    warnings = [
        r
        for r in caplog.records
        if r.levelno == logging.WARNING and investigation_id in r.getMessage()
    ]
    assert len(warnings) == 1
    text = warnings[0].getMessage()
    assert merchant_id() in text
    assert any(name in text for name in ("TypeError", "ValueError", "KeyError"))
    assert "not an object" not in text and "not an object" not in str(warnings[0].args)
    assert warnings[0].exc_info is None


@pytest.mark.parametrize("how", ["action_list", "action_string"])
def test_ac142_a_later_run_after_such_a_row_does_not_fail_and_reuses_the_new_attempt(
    tmp_path: Path, how: str
) -> None:
    store, _ = corrupt_stored_run(tmp_path, how)
    batch(store, [ORDER], OrderClient())
    silent = OrderClient(forbid=True)
    again = batch(store, [ORDER], silent)
    assert silent.log == []
    assert [o.recorded.stored for o in again.outcomes] == [False]


def test_ac136_a_row_the_rules_accept_is_still_reused_and_not_logged(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    store = open_store(tmp_path)
    batch(store, [ORDER], OrderClient())
    silent = OrderClient(forbid=True)
    with caplog.at_level(logging.DEBUG):
        batch(store, [ORDER], silent)
    assert silent.log == []
    assert [r for r in caplog.records if r.levelno >= logging.WARNING] == []
