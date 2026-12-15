"""AC-2 and AC-8: snapshots and event payloads may be nested at most 32 levels, on any interpreter.

Depth: a scalar is 0; a dict or list is 1 plus the deepest of its values (an empty one is 1).
"""

import importlib
import re
import sqlite3
from dataclasses import replace
from typing import Any

import pytest

from mra.workflow import AuditEvent, AuditEventType, InvalidInput, SubjectType, WorkflowStore
from tests.workflow.conftest import Env
from tests.workflow.support import (
    AGENT,
    MERCHANT_A,
    SYSTEM,
    canonical,
    event_hash,
    head_of,
    n_events,
    new_proposal,
    snapshot_hash,
    without_triggers,
    workflow_attr,
)
from tests.workflow.test_ac_anchor import build_trail, check_chain, check_file, run

LIMIT = 32  # the deepest an event payload may be
SNAPSHOT_LIMIT = LIMIT - 1  # a snapshot travels one level down inside its creation event


def nested(depth: int, kind: str = "dict") -> dict[str, Any]:
    """A dict of exactly `depth` levels, built from dicts, lists or both."""
    value: Any = 0
    for level in range(depth):
        top = level == depth - 1
        if top or kind == "dict" or (kind == "mixed" and level % 2 == 0):
            value = {"k": value}
        else:
            value = [value]
    return value  # type: ignore[no-any-return]


def nested_from_empty(depth: int) -> dict[str, Any]:
    """A dict of exactly `depth` levels whose innermost value is an empty dict (depth 1)."""
    value: Any = {}
    for _ in range(depth - 1):
        value = {"k": value}
    return value  # type: ignore[no-any-return]


KINDS = ["dict", "list", "mixed"]


def test_ac2_the_limit_is_a_named_constant_of_the_database_module() -> None:
    db = importlib.import_module("mra.workflow.db")
    assert db.MAX_JSON_DEPTH == LIMIT == 32
    assert db.MAX_SNAPSHOT_DEPTH == db.MAX_JSON_DEPTH - 1 == SNAPSHOT_LIMIT == 31


# --- the finding snapshot -----------------------------------------------------------------------


@pytest.mark.parametrize("kind", KINDS)
def test_ac2_a_snapshot_nested_exactly_to_the_limit_is_stored(env: Env, kind: str) -> None:
    store = env.store()
    snapshot = nested(SNAPSHOT_LIMIT, kind)
    created = store.create_proposal(MERCHANT_A, new_proposal(finding_snapshot=snapshot), SYSTEM)
    assert created.finding_snapshot == snapshot
    assert created.finding_snapshot_hash == snapshot_hash(snapshot)
    assert store.get_proposal(MERCHANT_A, created.proposal_id).finding_snapshot == snapshot


def test_ac2_a_snapshot_whose_innermost_value_is_an_empty_object_counts_it_as_a_level(
    env: Env,
) -> None:
    store = env.store()
    created = store.create_proposal(
        MERCHANT_A, new_proposal(finding_snapshot=nested_from_empty(SNAPSHOT_LIMIT)), SYSTEM
    )
    assert created.proposal_id
    with pytest.raises(InvalidInput):
        store.create_proposal(
            MERCHANT_A,
            new_proposal(finding_snapshot=nested_from_empty(SNAPSHOT_LIMIT + 1)),
            SYSTEM,
        )


@pytest.mark.parametrize("kind", KINDS)
def test_ac2_a_snapshot_one_level_over_the_limit_is_refused_and_nothing_is_stored(
    env: Env, kind: str
) -> None:
    store = env.store()
    with pytest.raises(InvalidInput) as raised:
        store.create_proposal(
            MERCHANT_A, new_proposal(finding_snapshot=nested(SNAPSHOT_LIMIT + 1, kind)), SYSTEM
        )
    assert str(SNAPSHOT_LIMIT) in str(raised.value)
    assert store.list_proposals(MERCHANT_A) == ()
    assert n_events(store) == 0


def test_ac2_a_snapshot_thousands_of_levels_deep_is_refused_by_the_limit(env: Env) -> None:
    store = env.store()
    with pytest.raises(InvalidInput) as raised:
        store.create_proposal(MERCHANT_A, new_proposal(finding_snapshot=nested(5000)), SYSTEM)
    assert str(SNAPSHOT_LIMIT) in str(raised.value)
    assert n_events(store) == 0


@pytest.mark.parametrize("kind", KINDS)
def test_ac8_the_creation_event_of_the_deepest_allowed_snapshot_verifies(
    env: Env, kind: str
) -> None:
    store = env.store()
    snapshot = nested(SNAPSHOT_LIMIT, kind)
    created = store.create_proposal(MERCHANT_A, new_proposal(finding_snapshot=snapshot), AGENT)
    event = store.audit_events(MERCHANT_A)[-1]
    assert event.event_type is AuditEventType.PROPOSAL_CREATED
    assert event.subject_id == created.proposal_id
    assert event.payload["finding_snapshot"] == snapshot  # one level down inside the payload
    assert check_chain(store).ok is True
    store.close()
    report = check_file(env.path)
    assert report.ok is True
    assert report.events_checked == 1


def test_ac2_a_wide_but_shallow_snapshot_is_accepted(env: Env) -> None:
    store = env.store()
    snapshot: dict[str, object] = {f"key-{i}": [i, {"n": i}] for i in range(3000)}
    snapshot["flat"] = list(range(5000))
    created = store.create_proposal(MERCHANT_A, new_proposal(finding_snapshot=snapshot), AGENT)
    assert store.get_proposal(MERCHANT_A, created.proposal_id).finding_snapshot == snapshot


def test_ac2_a_snapshot_of_a_few_levels_is_accepted(env: Env) -> None:
    store = env.store()
    snapshot: dict[str, object] = {"a": {"b": [1]}, "c": [{"d": {"e": 2}}]}
    created = store.create_proposal(MERCHANT_A, new_proposal(finding_snapshot=snapshot), SYSTEM)
    assert created.finding_snapshot == snapshot


# --- the payload of an event --------------------------------------------------------------------


@pytest.mark.parametrize("kind", KINDS)
def test_ac8_a_payload_nested_exactly_to_the_limit_is_written(env: Env, kind: str) -> None:
    store = env.store()
    payload = nested(LIMIT, kind)
    written = store.append_event(
        MERCHANT_A,
        AGENT,
        AuditEventType.CHECK_REPORTED,
        SubjectType.INVESTIGATION,
        "INV-D-1",
        payload,
    )
    assert written.payload == payload
    assert store.audit_events(MERCHANT_A)[-1].payload == payload
    assert store.verify_chain().ok is True


@pytest.mark.parametrize("kind", KINDS)
def test_ac8_a_payload_one_level_over_the_limit_is_refused_and_no_event_is_written(
    env: Env, kind: str
) -> None:
    store = env.store()
    with pytest.raises(InvalidInput) as raised:
        store.append_event(
            MERCHANT_A,
            AGENT,
            AuditEventType.CHECK_REPORTED,
            SubjectType.INVESTIGATION,
            "INV-D-1",
            nested(LIMIT + 1, kind),
        )
    assert str(LIMIT) in str(raised.value)
    assert store.verify_chain().events_checked == 0


def test_ac8_a_wide_but_shallow_payload_is_written(env: Env) -> None:
    store = env.store()
    payload: dict[str, object] = {f"key-{i}": [i] for i in range(3000)}
    store.append_event(
        MERCHANT_A,
        AGENT,
        AuditEventType.CHECK_REPORTED,
        SubjectType.INVESTIGATION,
        "INV-D-2",
        payload,
    )
    assert store.audit_events(MERCHANT_A)[-1].payload == payload


# --- reading a stored payload back in the check -------------------------------------------------


def plant_payload(
    conn: sqlite3.Connection, events: tuple[AuditEvent, ...], sequence: int, payload: Any
) -> None:
    """Put `payload` (as canonical text) into one event and recompute every hash and link."""
    previous = events[sequence - 2].hash if sequence > 1 else None
    for event in events[sequence - 1 :]:
        changed = replace(event, previous_hash=previous)
        if event.sequence == sequence:
            changed = replace(changed, payload=payload)
        previous = event_hash(changed)
        conn.execute(
            "UPDATE audit_events SET payload = ?, previous_hash = ?, hash = ? WHERE sequence = ?",
            (canonical(changed.payload), changed.previous_hash, previous, event.sequence),
        )


def trail_with_payload(env: Env, payload: Any) -> WorkflowStore:
    store = build_trail(env)
    events = store.audit_events(MERCHANT_A)
    with without_triggers(env.path) as conn:
        plant_payload(conn, events, 3, payload)
    return store


def test_ac8_a_planted_payload_nested_over_the_limit_is_broken_at_its_sequence(env: Env) -> None:
    store = trail_with_payload(env, nested(LIMIT + 1))
    for report in (check_chain(store), check_file(env.path)):
        assert report.ok is False
        assert report.first_bad_sequence == 3
        assert report.reason is not None and str(LIMIT) in report.reason


def test_ac8_a_planted_payload_nested_over_the_limit_is_broken_even_with_an_expected_head(
    env: Env,
) -> None:
    store = build_trail(env)
    events = store.audit_events(MERCHANT_A)
    head = head_of(events[-1])
    with without_triggers(env.path) as conn:
        plant_payload(conn, events, 3, nested(LIMIT + 1, "list"))
    report = check_file(env.path, head)
    assert report.ok is False
    assert report.first_bad_sequence == 3
    assert report.reason is not None and str(LIMIT) in report.reason


def test_ac8_the_command_reports_a_planted_payload_nested_over_the_limit(
    env: Env, capsys: pytest.CaptureFixture[str]
) -> None:
    trail_with_payload(env, nested(LIMIT + 1)).close()
    code, out = run(capsys, "--db", str(env.path))
    assert code == 1
    assert re.fullmatch(r"AUDIT CHAIN BROKEN at sequence 3: .*\b32\b.*", out), out
    assert "Traceback" not in out


@pytest.mark.parametrize("kind", KINDS)
def test_ac8_a_planted_payload_nested_exactly_to_the_limit_stays_ok(env: Env, kind: str) -> None:
    store = trail_with_payload(env, nested(LIMIT, kind))
    for report in (check_chain(store), check_file(env.path)):
        assert report.ok is True
        assert report.events_checked == 7


def test_ac8_brackets_and_escaped_quotes_inside_strings_do_not_count_as_nesting(env: Env) -> None:
    # The only string holds 40 openers of each kind and an escaped quote, and nothing closes them,
    # so a scanner that counted brackets inside strings would see 80 levels.
    openers = "[" * 40 + ' \\" ' + "{" * 40
    store = trail_with_payload(env, {"note": openers})
    for report in (check_chain(store), check_file(env.path)):
        assert report.ok is True, report.reason


def test_ac8_a_genuine_trail_with_a_deep_but_allowed_snapshot_verifies(env: Env) -> None:
    store = env.store()
    store.append_event(
        MERCHANT_A,
        AGENT,
        AuditEventType.CHECK_REPORTED,
        SubjectType.INVESTIGATION,
        "INV-D-3",
        nested(LIMIT),
    )
    assert check_file(env.path).ok is True
    assert workflow_attr("verify_file")(env.path).events_checked == 1
