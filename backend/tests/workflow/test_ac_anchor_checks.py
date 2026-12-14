"""AC-8: what the chain check reads and what a head accepts.

The stored text of an event is part of the check, a head holds only values SQLite can hold, and a
report broken by a trigger problem still says where the chain last checked out.
"""

import json
from pathlib import Path
from typing import Any

import pytest

from mra.cli import main
from mra.workflow import InvalidInput
from tests.workflow.conftest import Env
from tests.workflow.support import (
    MERCHANT_A,
    chain_head,
    file_digest,
    head_of,
    raw_connect,
    without_triggers,
    workflow_attr,
)
from tests.workflow.test_ac_anchor import HASH, build_trail, check_chain, check_file, run

NOT_CANONICAL = "payload text is not in canonical form"
SQLITE_MAX = 2**63 - 1  # the largest integer SQLite holds


# --- the stored text of an event is part of the check -------------------------------------------


def stored_payload(path: Path, sequence: int) -> str:
    conn = raw_connect(path)
    try:
        row = conn.execute(
            "SELECT payload FROM audit_events WHERE sequence = ?", (sequence,)
        ).fetchone()
    finally:
        conn.close()
    return str(row[0])


def duplicate_key_first(text: str) -> str:
    """The same value, but with an earlier copy of the first key holding another value."""
    first_key = str(next(iter(json.loads(text))))
    return '{"' + first_key + '":"FORGED",' + text[1:]


def with_spaces(text: str) -> str:
    spaced: str = json.dumps(json.loads(text), sort_keys=True, ensure_ascii=False)
    return spaced


def padded(text: str) -> str:
    return " " + text + "\n"


FORGERIES = {
    "duplicate_key_ahead_of_the_real_one": duplicate_key_first,
    "added_whitespace": with_spaces,
    "leading_and_trailing_whitespace": padded,
}


@pytest.mark.parametrize("forge", list(FORGERIES.values()), ids=list(FORGERIES))
def test_ac8_payload_text_that_parses_to_the_same_value_is_still_a_change(
    env: Env, forge: Any
) -> None:
    store = build_trail(env)
    head = head_of(store.audit_events(MERCHANT_A)[-1])
    original = stored_payload(env.path, 3)
    forged = forge(original)
    assert forged != original
    assert json.loads(forged) == json.loads(original)  # the value read back is unchanged
    with without_triggers(env.path) as conn:
        conn.execute("UPDATE audit_events SET payload = ? WHERE sequence = 3", (forged,))

    reports = (
        check_chain(store),
        check_file(env.path),
        check_chain(store, head),
        check_file(env.path, head),
    )
    for report in reports:
        assert report.ok is False
        assert report.first_bad_sequence == 3
        assert report.reason == NOT_CANONICAL


def test_ac8_the_command_reports_payload_text_that_is_not_canonical(
    env: Env, capsys: pytest.CaptureFixture[str]
) -> None:
    store = build_trail(env)
    head = head_of(store.audit_events(MERCHANT_A)[-1])
    store.close()
    with without_triggers(env.path) as conn:
        forged = duplicate_key_first(stored_payload(env.path, 3))
        conn.execute("UPDATE audit_events SET payload = ? WHERE sequence = 3", (forged,))
    before = file_digest(env.path)
    for args in (("--db", str(env.path)), ("--db", str(env.path), "--expect", str(head))):
        code, out = run(capsys, *args)
        assert code == 1
        assert out == f"AUDIT CHAIN BROKEN at sequence 3: {NOT_CANONICAL}"
    assert file_digest(env.path) == before


def test_ac8_genuine_rows_are_in_canonical_form(env: Env) -> None:
    store = build_trail(env)
    assert check_chain(store).ok is True
    assert check_file(env.path).ok is True


# --- a head holds only a sequence that SQLite can hold --------------------------------------------

TOO_BIG = {
    "twenty_digits": "1" * 20,
    "five_thousand_digits": "7" * 5000,
    "nineteen_digits_just_above_the_largest": str(SQLITE_MAX + 1),
    "nineteen_nines": "9" * 19,
}


@pytest.mark.parametrize("digits", list(TOO_BIG.values()), ids=list(TOO_BIG))
def test_ac8_parse_refuses_a_sequence_beyond_what_the_database_can_hold(digits: str) -> None:
    with pytest.raises(InvalidInput):
        workflow_attr("ChainHead").parse(f"{digits}:{HASH}")


def test_ac8_parse_accepts_the_largest_sequence_the_database_can_hold() -> None:
    parsed = workflow_attr("ChainHead").parse(f"{SQLITE_MAX}:{HASH}")
    assert parsed.sequence == SQLITE_MAX


@pytest.mark.parametrize("sequence", [2**63, 2**80, SQLITE_MAX + 1])
def test_ac8_a_head_with_a_sequence_beyond_the_database_is_refused(sequence: int) -> None:
    with pytest.raises(InvalidInput):
        chain_head(sequence, HASH)


def test_ac8_a_head_with_the_largest_sequence_is_accepted() -> None:
    assert chain_head(SQLITE_MAX, HASH).sequence == SQLITE_MAX


@pytest.mark.parametrize("sequence", [True, False, 1.0, "1", None])
def test_ac8_a_head_with_a_sequence_that_is_not_an_integer_is_refused(sequence: Any) -> None:
    with pytest.raises(InvalidInput):
        chain_head(sequence, HASH)


@pytest.mark.parametrize("sequence", [0, -1])
def test_ac8_a_head_with_a_sequence_below_one_is_refused(sequence: int) -> None:
    with pytest.raises(InvalidInput):
        chain_head(sequence, HASH)


def test_ac8_a_head_with_a_sequence_of_one_is_accepted() -> None:
    assert chain_head(1, HASH).sequence == 1


def test_ac8_a_five_thousand_digit_expectation_is_a_usage_error_naming_the_option(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    missing = tmp_path / "nowhere" / "mra.sqlite3"
    with pytest.raises(SystemExit) as raised:
        main(["audit", "verify", "--db", str(missing), "--expect", f"{'7' * 5000}:{HASH}"])
    assert raised.value.code == 2
    err = capsys.readouterr().err
    assert "--expect" in err
    assert "Traceback" not in err
    assert "_chain_head" not in err
    assert not missing.parent.exists()


# --- a report broken by a trigger problem still says where the chain checked out ---------------


@pytest.mark.parametrize("trigger", ["audit_events_no_update", "audit_events_no_delete"])
def test_ac8_a_missing_trigger_leaves_the_head_of_the_last_event(env: Env, trigger: str) -> None:
    store = build_trail(env)
    last = store.audit_events(MERCHANT_A)[-1]
    conn = raw_connect(env.path)
    try:
        conn.execute(f"DROP TRIGGER {trigger}")
    finally:
        conn.close()
    report = check_file(env.path)
    assert report.ok is False
    assert report.first_bad_sequence is None
    assert report.head == head_of(last)
    assert report.events_checked == 7


def test_ac8_an_extra_trigger_leaves_the_head_of_the_last_event(env: Env) -> None:
    store = build_trail(env)
    last = store.audit_events(MERCHANT_A)[-1]
    conn = raw_connect(env.path)
    try:
        conn.execute(
            "CREATE TRIGGER audit_events_extra AFTER INSERT ON audit_events BEGIN SELECT 1; END"
        )
    finally:
        conn.close()
    report = check_file(env.path)
    assert report.ok is False
    assert report.head == head_of(last)
