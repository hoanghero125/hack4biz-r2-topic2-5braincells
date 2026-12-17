"""Recording a case (AC-173 to AC-177 and AC-185): the tables, the stored values, the audit events,
who may record, what is refused and the times. The criteria are in
`ACCEPTANCE_INVESTIGATIONS.md` in this folder."""

import json
import sqlite3
from collections.abc import Callable
from dataclasses import replace
from datetime import datetime
from pathlib import Path

import pytest

from mra.workflow import (
    AuditEventType,
    InvalidInput,
    RoleNotAllowed,
    SubjectType,
    verify_file,
)
from mra.workflow.types import ActorKind
from tests.workflow.conftest import Env
from tests.workflow.investigation_support import (
    INV_ID,
    ORDER,
    OTHER_ORDER,
    RUN_ID,
    T_END,
    T_START,
    TABLES,
    attr,
    case,
    case_run,
    counts,
    event_types,
    events_of,
    fact_of,
    failed_inv,
    inv,
    result_of,
    rows,
    rules_only_inv,
    step_of,
)
from tests.workflow.support import (
    ACCOUNTANT_A,
    AGENT,
    AGENT_B,
    BANK,
    BANK_WITH_MERCHANT,
    MERCHANT_A,
    OWNER_A,
    SECOND_A,
    START,
    SYSTEM,
    canonical,
    new_proposal,
    raw_connect,
)

INVESTIGATION_KEYS = {
    "order_id",
    "attempt",
    "source",
    "status",
    "failure_class",
    "tier",
    "model_asked",
    "model_served",
    "effort",
    "prompt_version",
    "input_hash",
    "message_ids",
    "usage",
    "cost_microcents",
}
CHECK_KEYS = {
    "case_id",
    "position",
    "order_id",
    "attempt",
    "run_id",
    "reused",
    "disposition",
    "fired",
    "issues",
    "owner_replaced_with",
    "text_replaced",
    "shown",
}
AGREEMENT_KEYS = {"case_id", "position", "order_id", "attempt", "run_id", "agreement", "escalation"}


# --- AC-173: the tables --------------------------------------------------------------------


def table_names(path: Path) -> set[str]:
    conn = raw_connect(path)
    try:
        return {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
    finally:
        conn.close()


def test_ac173_a_new_database_holds_the_three_tables(env: Env) -> None:
    env.store()
    assert set(TABLES) <= table_names(env.path)


def test_ac173_a_database_of_the_earlier_tables_gains_them_and_keeps_its_rows(env: Env) -> None:
    store = env.store()
    store.create_proposal(MERCHANT_A, new_proposal(), AGENT)
    env.close_all()
    conn = raw_connect(env.path)
    try:
        for table in reversed(TABLES):
            conn.execute(f"DROP TABLE IF EXISTS {table}")
        before = {
            t: [tuple(r) for r in conn.execute(f"SELECT * FROM {t} ORDER BY rowid")]
            for t in ("proposals", "audit_events")
        }
    finally:
        conn.close()
    assert not set(TABLES) & table_names(env.path)
    assert before["proposals"] and before["audit_events"]

    reopened = env.store()
    assert set(TABLES) <= table_names(env.path)
    conn = raw_connect(env.path)
    try:
        after = {
            t: [tuple(r) for r in conn.execute(f"SELECT * FROM {t} ORDER BY rowid")]
            for t in ("proposals", "audit_events")
        }
    finally:
        conn.close()
    assert after == before
    assert reopened.verify_chain().ok
    assert verify_file(env.path).ok


def test_ac173_an_update_and_a_delete_on_each_table_is_refused(env: Env) -> None:
    env.store().record_case(MERCHANT_A, case(), AGENT)
    changes = {
        "investigations": "order_id = 'X'",
        "investigation_cases": "run_id = 'X'",
        "investigation_case_runs": "agreement = 'X'",
    }
    conn = raw_connect(env.path)
    try:
        for table, assignment in changes.items():
            with pytest.raises(sqlite3.DatabaseError):
                conn.execute(f"UPDATE {table} SET {assignment}")
            with pytest.raises(sqlite3.DatabaseError):
                conn.execute(f"DELETE FROM {table}")
    finally:
        conn.close()
    assert all(n == 1 for t, n in counts(env.path).items() if t in TABLES)


def test_ac173_after_a_case_is_recorded_the_file_verifies(env: Env) -> None:
    env.store().record_case(MERCHANT_A, case(), AGENT)
    report = verify_file(env.path)
    assert report.ok and report.events_checked == 3


# --- AC-174: one case recorded -------------------------------------------------------------


def test_ac174_every_column_of_the_run_is_the_input(env: Env) -> None:
    new = case()
    recorded = env.store().record_case(MERCHANT_A, new, AGENT)
    assert recorded == attr("RecordedCase")(recorded.case_id, True)
    (row,) = rows(env.path, "investigations")
    run = new.runs[0].new
    assert run is not None
    assert dict(row) == {
        "merchant_id": MERCHANT_A,
        "investigation_id": INV_ID,
        "attempt": 1,
        "order_id": ORDER,
        "source": "LIVE",
        "status": "COMPLETED",
        "failure_class": None,
        "tier": run.tier,
        "model_asked": run.model_asked,
        "model_served": run.model_served,
        "effort": run.effort,
        "prompt_version": run.prompt_version,
        "input_hash": run.input_hash,
        "input_tokens": 1200,
        "output_tokens": 300,
        "cache_write_tokens": 50,
        "cache_read_tokens": 700,
        "cost_microcents": 123_456,
        "result": canonical(run.result),
        "facts": canonical(list(run.facts or ())),
        "steps": canonical(list(run.steps)),
        "started_at": T_START.isoformat(),
        "answered_owner": None,
        "completed_at": T_END.isoformat(),
        "recorded_at": START.isoformat(),
        "recorded_by_id": AGENT.actor_id,
    }


def test_ac174_the_case_and_its_case_run_are_as_given(env: Env) -> None:
    new = case(escalation=("PARTIAL",))
    recorded = env.store().record_case(MERCHANT_A, new, AGENT)
    (stored,) = rows(env.path, "investigation_cases")
    assert stored["case_id"] == recorded.case_id
    assert {k: stored[k] for k in ("merchant_id", "order_id", "run_id")} == {
        "merchant_id": MERCHANT_A,
        "order_id": ORDER,
        "run_id": RUN_ID,
    }
    assert (stored["decision_kind"], stored["shown"], stored["agreement"]) == (
        "PROPOSAL_PLAN",
        "LIVE",
        "AGREE",
    )
    assert json.loads(stored["escalation"]) == ["PARTIAL"]
    assert json.loads(stored["finding_facts"]) == dict(new.finding_facts)
    assert stored["shown_position"] == 1
    (linked,) = rows(env.path, "investigation_case_runs")
    assert linked["case_id"] == recorded.case_id and linked["position"] == 1
    assert (linked["investigation_id"], linked["attempt"]) == (INV_ID, 1)
    assert (linked["reused"], linked["servable"], linked["text_replaced"]) == (0, 1, 0)
    assert linked["disposition"] == "PASS" and linked["agreement"] == "AGREE"
    assert linked["owner_replaced_with"] is None
    assert json.loads(linked["outcomes"]) == dict(new.runs[0].outcomes)
    assert json.loads(linked["issues"]) == []


def test_ac174_three_events_in_order_each_by_the_actor_and_the_chain_verifies(env: Env) -> None:
    store = env.store()
    store.record_case(MERCHANT_A, case(), AGENT)
    events = events_of(store)
    assert event_types(events) == [
        AuditEventType.INVESTIGATION_COMPLETED,
        AuditEventType.CHECK_REPORTED,
        AuditEventType.AGREEMENT_COMPUTED,
    ]
    for event in events:
        assert event.subject_type is SubjectType.INVESTIGATION
        assert event.subject_id == INV_ID
        assert event.merchant_id == MERCHANT_A
        assert event.actor_kind is ActorKind.AGENT
    assert len(store.audit_events(MERCHANT_A)) == 3
    assert store.verify_chain().ok


# --- AC-175: what the events hold ----------------------------------------------------------


def test_ac175_the_payload_keys_of_each_event_are_those_of_the_design(env: Env) -> None:
    store = env.store()
    store.record_case(MERCHANT_A, case(), AGENT)
    completed, checked, agreed = (e.payload for e in events_of(store))
    assert set(completed) == INVESTIGATION_KEYS
    assert set(checked) == CHECK_KEYS
    assert set(agreed) == AGREEMENT_KEYS
    assert completed["usage"] == {
        "input": 1200,
        "output": 300,
        "cache_write": 50,
        "cache_read": 700,
    }
    assert completed["message_ids"] == ["msg_1"]
    assert completed["cost_microcents"] == 123_456
    assert checked["shown"] == "LIVE" and agreed["escalation"] == []


def test_ac175_no_payload_holds_the_result_a_fact_value_or_a_step(env: Env) -> None:
    sentinels = ("SENTINEL-TEXT-ONE", "SENTINEL-FACT-TWO", "SENTINEL-STEP-THREE")
    planted = inv(
        result=result_of(text=sentinels[0]),
        facts=(fact_of(value=sentinels[1]),),
        steps=(step_of(1, record_ids=[sentinels[2]], error=sentinels[2]),),
    )
    store = env.store()
    store.record_case(MERCHANT_A, case(runs=(case_run(new=planted),)), AGENT)
    text = json.dumps([e.payload for e in store.audit_events(MERCHANT_A)], ensure_ascii=False)
    for sentinel in sentinels:
        assert sentinel not in text
    assert "explanation" not in text and "tool_name" not in text


# --- AC-176: who may record ----------------------------------------------------------------


@pytest.mark.parametrize(
    "actor",
    [OWNER_A, ACCOUNTANT_A, SECOND_A, BANK, BANK_WITH_MERCHANT, AGENT_B],
    ids=["owner", "accountant", "second", "bank", "bank-with-merchant", "agent-of-another"],
)
def test_ac176_a_user_or_an_agent_of_another_merchant_is_refused(env: Env, actor: object) -> None:
    store = env.store()
    with pytest.raises(RoleNotAllowed):
        store.record_case(MERCHANT_A, case(), actor)  # type: ignore[arg-type]
    denied = store.audit_events(MERCHANT_A)
    assert [e.event_type for e in denied] == [AuditEventType.ACCESS_DENIED]
    assert counts(env.path) == {**dict.fromkeys(TABLES, 0), "events": 1}


def test_ac176_a_system_actor_may_record(env: Env) -> None:
    recorded = env.store().record_case(MERCHANT_A, case(), SYSTEM)
    assert recorded.stored is True


# --- AC-177: what is refused ---------------------------------------------------------------


def naive() -> datetime:
    return datetime(2026, 1, 5, 8, 0, 0)


def shown(name: str) -> object:
    return getattr(attr("CaseShown"), name)


BAD: dict[str, Callable[[], object]] = {
    "result-but-not-servable": lambda: case(runs=(case_run(servable=False),)),
    "servable-without-a-result": lambda: case(runs=(case_run(new=inv(result=None, facts=None)),)),
    "failed-with-a-result": lambda: case(
        runs=(case_run(new=failed_inv(result=result_of(), facts=(fact_of(),)), servable=False),)
    ),
    "failed-without-a-class": lambda: case(
        runs=(case_run(new=failed_inv(failure_class=None), servable=False),)
    ),
    "completed-with-a-class": lambda: case(runs=(case_run(new=inv(failure_class="API_ERROR")),)),
    "result-without-facts": lambda: case(runs=(case_run(new=inv(facts=None)),)),
    "facts-without-a-result": lambda: case(runs=(case_run(new=inv(result=None), servable=False),)),
    "live-without-a-position": lambda: case(shown_position=None),
    "rules-only-without-a-position": lambda: case(
        shown=shown("RULES_ONLY"),
        runs=(case_run(new=rules_only_inv()),),
        shown_position=None,
    ),
    "no-action-with-a-position": lambda: case(shown=shown("NO_ACTION"), shown_position=1),
    "nothing-with-a-position": lambda: case(shown=shown("NOTHING"), shown_position=1),
    "naive-start": lambda: case(runs=(case_run(new=inv(started_at=naive())),)),
    "naive-end": lambda: case(runs=(case_run(new=inv(completed_at=naive())),)),
    "negative-count": lambda: case(runs=(case_run(new=inv(input_tokens=-1)),)),
    "negative-cost": lambda: case(runs=(case_run(new=inv(cost_microcents=-1)),)),
    "run-of-another-order": lambda: case(runs=(case_run(new=inv(order_id=OTHER_ORDER)),)),
    "no-run": lambda: case(runs=()),
    "four-runs": lambda: case(runs=(case_run(),) * 4),
    "a-run-with-both": lambda: case(
        runs=(replace(case_run(), reused=attr("StoredRef")(INV_ID, 1)),)
    ),
}


@pytest.mark.parametrize("name", list(BAD))
def test_ac177_the_case_is_refused_and_nothing_is_written(env: Env, name: str) -> None:
    store = env.store()
    with pytest.raises(InvalidInput):
        store.record_case(MERCHANT_A, BAD[name](), AGENT)  # type: ignore[arg-type]
    assert counts(env.path) == {**dict.fromkeys(TABLES, 0), "events": 0}


# --- AC-185: times ---------------------------------------------------------------------------


def test_ac185_recorded_at_is_the_clock_and_the_run_times_are_as_given(env: Env) -> None:
    store = env.store()
    env.clock.advance(3600)
    now = env.clock.now.isoformat()
    store.record_case(MERCHANT_A, case(), AGENT)
    for table in TABLES[:2]:
        assert {r["recorded_at"] for r in rows(env.path, table)} == {now}
    assert {e.occurred_at.isoformat() for e in store.audit_events(MERCHANT_A)} == {now}
    (row,) = rows(env.path, "investigations")
    assert (row["started_at"], row["completed_at"]) == (T_START.isoformat(), T_END.isoformat())
