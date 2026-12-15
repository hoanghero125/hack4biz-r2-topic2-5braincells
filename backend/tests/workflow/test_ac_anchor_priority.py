"""AC-8: a head holds only lower-case hex, and a failed expectation is reported before a trigger
problem in the same file."""

import pytest

from mra.workflow import InvalidInput
from tests.workflow.conftest import Env
from tests.workflow.support import (
    MERCHANT_A,
    chain_head,
    head_of,
    raw_connect,
    rewrite_trail,
    without_triggers,
)
from tests.workflow.test_ac_anchor import (
    CUT,
    REWRITTEN,
    append_more,
    build_trail,
    check_file,
    cut_from,
    run,
)

# --- the hash of a head is lower-case hex, however the head is built ----------------------------

BAD_HASHES = {
    "upper_case": "A" * 64,
    "mixed_case": "aB" * 32,
    "one_upper_case_letter": "a" * 63 + "F",
    "not_hex": "g" * 64,
    "too_short": "a" * 63,
    "too_long": "a" * 65,
}


@pytest.mark.parametrize("hash_", list(BAD_HASHES.values()), ids=list(BAD_HASHES))
def test_ac8_a_head_built_directly_refuses_a_hash_that_is_not_lower_case_hex(hash_: str) -> None:
    with pytest.raises(InvalidInput):
        chain_head(1, hash_)


# --- a failed expectation comes before a trigger problem ----------------------------------------


def drop_trigger(env: Env, name: str) -> None:
    conn = raw_connect(env.path)
    try:
        conn.execute(f"DROP TRIGGER {name}")
    finally:
        conn.close()


def add_extra_trigger(env: Env) -> None:
    conn = raw_connect(env.path)
    try:
        conn.execute(
            "CREATE TRIGGER audit_events_extra AFTER INSERT ON audit_events BEGIN SELECT 1; END"
        )
    finally:
        conn.close()


@pytest.mark.parametrize("trigger", ["audit_events_no_update", "audit_events_no_delete"])
def test_ac8_a_cut_tail_is_reported_before_a_missing_trigger(env: Env, trigger: str) -> None:
    store = build_trail(env)
    recorded = head_of(store.audit_events(MERCHANT_A)[-1])
    append_more(store)
    cut_from(env, recorded.sequence)
    drop_trigger(env, trigger)

    plain = check_file(env.path)
    assert plain.ok is False  # the trigger problem is there on its own
    assert plain.first_bad_sequence is None

    report = check_file(env.path, recorded)
    assert report.ok is False
    assert report.first_bad_sequence == recorded.sequence
    assert report.reason == CUT


def test_ac8_a_rewritten_trail_is_reported_before_an_extra_trigger(env: Env) -> None:
    store = build_trail(env)
    events = store.audit_events(MERCHANT_A)
    recorded = head_of(events[-1])
    with without_triggers(env.path) as conn:
        rewrite_trail(conn, events, 2)
    add_extra_trigger(env)

    plain = check_file(env.path)
    assert plain.ok is False  # the trigger problem is there on its own
    assert plain.first_bad_sequence is None

    report = check_file(env.path, recorded)
    assert report.ok is False
    assert report.first_bad_sequence == recorded.sequence
    assert report.reason == REWRITTEN


def test_ac8_the_command_reports_the_cut_before_a_missing_trigger(
    env: Env, capsys: pytest.CaptureFixture[str]
) -> None:
    store = build_trail(env)
    recorded = head_of(store.audit_events(MERCHANT_A)[-1])
    append_more(store)
    store.close()
    cut_from(env, recorded.sequence)
    drop_trigger(env, "audit_events_no_update")

    code, out = run(capsys, "--db", str(env.path), "--expect", str(recorded))
    assert code == 1
    assert out == f"AUDIT CHAIN BROKEN at sequence {recorded.sequence}: {CUT}"


def test_ac8_the_command_reports_the_rewrite_before_an_extra_trigger(
    env: Env, capsys: pytest.CaptureFixture[str]
) -> None:
    store = build_trail(env)
    events = store.audit_events(MERCHANT_A)
    recorded = head_of(events[-1])
    store.close()
    with without_triggers(env.path) as conn:
        rewrite_trail(conn, events, 2)
    add_extra_trigger(env)

    code, out = run(capsys, "--db", str(env.path), "--expect", str(recorded))
    assert code == 1
    assert out == f"AUDIT CHAIN BROKEN at sequence {recorded.sequence}: {REWRITTEN}"
