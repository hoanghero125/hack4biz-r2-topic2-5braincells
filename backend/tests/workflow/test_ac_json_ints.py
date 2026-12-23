"""AC-2 and AC-8: integers have a fixed range, whatever the interpreter's own setting.

Money and every integer inside a snapshot or an event payload must fit SQLite's integer
(absolute value at most 2**63 - 1). The check does not depend on `int_max_str_digits`.
"""

import importlib
import json
import random
import re
import sys
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import replace
from typing import Any

import pytest

from mra.workflow import AuditEventType, InvalidInput, SubjectType, WorkflowStore
from tests.workflow.conftest import Env
from tests.workflow.support import (
    AGENT,
    MERCHANT_A,
    SYSTEM,
    component,
    event_hash,
    n_events,
    new_proposal,
    without_triggers,
)
from tests.workflow.test_ac_anchor import build_trail, check_chain, check_file, run
from tests.workflow.test_ac_json_depth import trail_with_payload

MAX_INT = 2**63 - 1


@contextmanager
def digits_limit(raised: bool) -> Iterator[None]:
    """Run with the interpreter's integer-to-text limit lifted, or as it is."""
    previous = sys.get_int_max_str_digits()
    if raised:
        sys.set_int_max_str_digits(0)
    try:
        yield
    finally:
        sys.set_int_max_str_digits(previous)


MODES = [False, True]
MODE_IDS = ["default_digit_limit", "digit_limit_lifted"]


def test_ac2_the_largest_integer_is_a_named_constant_of_the_database_module() -> None:
    assert importlib.import_module("mra.workflow.db").MAX_JSON_INT == MAX_INT


# --- money --------------------------------------------------------------------------------------


@pytest.mark.parametrize("amount", [2**63, 2**64, 2**70, 10**30])
def test_ac2_an_action_amount_beyond_the_database_is_invalid_input(env: Env, amount: int) -> None:
    store = env.store()
    with pytest.raises(InvalidInput):  # not an OverflowError from the database
        store.create_proposal(MERCHANT_A, new_proposal(action_amount_vnd=amount), SYSTEM)
    assert store.list_proposals(MERCHANT_A) == ()
    assert n_events(store) == 0


def test_ac2_the_largest_action_amount_is_accepted(env: Env) -> None:
    store = env.store()
    created = store.create_proposal(
        MERCHANT_A, new_proposal(action_amount_vnd=MAX_INT, approvals_required=2), SYSTEM
    )
    assert store.get_proposal(MERCHANT_A, created.proposal_id).action_amount_vnd == MAX_INT


@pytest.mark.parametrize("amount", [2**63, 2**70])
def test_ac2_a_component_amount_beyond_the_database_is_invalid_input(env: Env, amount: int) -> None:
    store = env.store()
    with pytest.raises(InvalidInput):
        store.create_proposal(
            MERCHANT_A, new_proposal(components=(component(amount_vnd=amount),)), SYSTEM
        )
    assert store.list_proposals(MERCHANT_A) == ()
    assert n_events(store) == 0


def test_ac2_the_largest_component_amount_is_accepted(env: Env) -> None:
    store = env.store()
    created = store.create_proposal(
        MERCHANT_A, new_proposal(components=(component(amount_vnd=MAX_INT),)), SYSTEM
    )
    assert created.components[0].amount_vnd == MAX_INT


# --- integers inside a snapshot or a payload ----------------------------------------------------

TOO_LARGE: dict[str, int] = {
    "just_above": MAX_INT + 1,
    "just_below_minus": -(MAX_INT + 1),
    "two_to_the_seventieth": 2**70,
    "twenty_digits": 10**19,
    "five_thousand_digits": 10**5000,
}


def names_the_bound(message: str) -> bool:
    return str(MAX_INT) in message or "2**63" in message


@pytest.mark.parametrize("raised", MODES, ids=MODE_IDS)
@pytest.mark.parametrize("number", list(TOO_LARGE.values()), ids=list(TOO_LARGE))
def test_ac2_an_integer_beyond_the_database_in_a_snapshot_is_refused(
    env: Env, number: int, raised: bool
) -> None:
    store = env.store()
    snapshot: dict[str, Any] = {"deep": [{"n": number}]}
    with digits_limit(raised), pytest.raises(InvalidInput) as refused:
        store.create_proposal(MERCHANT_A, new_proposal(finding_snapshot=snapshot), SYSTEM)
    assert names_the_bound(str(refused.value))
    assert store.list_proposals(MERCHANT_A) == ()
    assert n_events(store) == 0


@pytest.mark.parametrize("raised", MODES, ids=MODE_IDS)
@pytest.mark.parametrize("number", list(TOO_LARGE.values()), ids=list(TOO_LARGE))
def test_ac8_an_integer_beyond_the_database_in_a_payload_is_refused(
    env: Env, number: int, raised: bool
) -> None:
    store = env.store()
    with digits_limit(raised), pytest.raises(InvalidInput) as refused:
        store.append_event(
            MERCHANT_A,
            AGENT,
            AuditEventType.CHECK_REPORTED,
            SubjectType.INVESTIGATION,
            "INV-I-1",
            {"outer": {"n": number}},
        )
    assert names_the_bound(str(refused.value))
    assert store.verify_chain().events_checked == 0


@pytest.mark.parametrize("raised", MODES, ids=MODE_IDS)
@pytest.mark.parametrize("number", [MAX_INT, -MAX_INT, 0, -1])
def test_ac2_the_largest_integers_are_accepted_in_a_snapshot_and_a_payload(
    env: Env, number: int, raised: bool
) -> None:
    store = env.store()
    snapshot: dict[str, Any] = {"n": number, "list": [number], "flag": True}
    with digits_limit(raised):
        created = store.create_proposal(MERCHANT_A, new_proposal(finding_snapshot=snapshot), SYSTEM)
        written = store.append_event(
            MERCHANT_A,
            AGENT,
            AuditEventType.CHECK_REPORTED,
            SubjectType.INVESTIGATION,
            "INV-I-2",
            {"n": number, "list": [number]},
        )
    assert store.get_proposal(MERCHANT_A, created.proposal_id).finding_snapshot == snapshot
    assert written.payload == {"n": number, "list": [number]}
    assert store.verify_chain().ok is True


# --- reading a stored payload back --------------------------------------------------------------


@pytest.mark.parametrize("raised", MODES, ids=MODE_IDS)
def test_ac8_a_planted_integer_of_twenty_digits_is_broken_at_its_sequence(
    env: Env, raised: bool
) -> None:
    store = trail_with_payload(env, {"n": 10**19})
    with digits_limit(raised):
        reports = (check_chain(store), check_file(env.path))
    for report in reports:
        assert report.ok is False
        assert report.first_bad_sequence == 3
        assert report.reason is not None and "19 digits" in report.reason


@pytest.mark.parametrize("raised", MODES, ids=MODE_IDS)
def test_ac8_the_command_reports_a_planted_integer_of_twenty_digits(
    env: Env, capsys: pytest.CaptureFixture[str], raised: bool
) -> None:
    trail_with_payload(env, {"n": 10**19}).close()
    with digits_limit(raised):
        code, out = run(capsys, "--db", str(env.path))
    assert code == 1
    assert re.fullmatch(r"AUDIT CHAIN BROKEN at sequence 3: .*19 digits.*", out), out


@pytest.mark.parametrize("raised", MODES, ids=MODE_IDS)
def test_ac8_a_planted_integer_of_nineteen_digits_and_a_float_stay_ok(
    env: Env, raised: bool
) -> None:
    payload = {"big": MAX_INT, "small": -MAX_INT, "ratio": 1 / 300000.0}  # written as 3.33...e-06
    store = trail_with_payload(env, payload)
    with digits_limit(raised):
        reports = (check_chain(store), check_file(env.path))
    for report in reports:
        assert report.ok is True, report.reason


def test_ac8_a_long_run_of_digits_inside_a_string_is_not_a_number(env: Env) -> None:
    store = trail_with_payload(env, {"note": "1" * 25})
    for report in (check_chain(store), check_file(env.path)):
        assert report.ok is True, report.reason


# --- the digit rule is for integers, not for the fraction of a float ----------------------------
# A float between 1e-4 and 1e-3 is written with up to three zeros and 17 significant digits, so
# the digits after its point can run past 19. The store writes such rows, so they must verify.


def float_from_parts(*parts: str) -> float:
    return float("".join(parts))


LOW_FLOATS = [
    1 / 7000,
    1 / 9000,
    1 / 3000,
    float_from_parts("0.0001", "2345", "6789", "0123", "4567"),
    float_from_parts("0.0009", "9999", "9999", "9999", "99"),
    float_from_parts("0.0001"),
]


def test_ac8_floats_with_a_long_fraction_are_written_with_more_than_nineteen_digits() -> None:
    """The case under test is real: such a float's text holds a run of 20 digits."""
    assert re.search(r"\d{20}", repr(1 / 7000))


def test_ac8_genuine_rows_holding_floats_just_above_one_ten_thousandth_verify(
    env: Env, capsys: pytest.CaptureFixture[str]
) -> None:
    store = env.store()
    store.create_proposal(MERCHANT_A, new_proposal(finding_snapshot={"floats": LOW_FLOATS}), SYSTEM)
    store.append_event(
        MERCHANT_A,
        AGENT,
        AuditEventType.CHECK_REPORTED,
        SubjectType.INVESTIGATION,
        "INV-F-1",
        {"floats": LOW_FLOATS, "one": 1 / 7000},
    )
    assert store.audit_events(MERCHANT_A)[-1].payload["floats"] == LOW_FLOATS
    for report in (check_chain(store), check_file(env.path)):
        assert report.ok is True, report.reason
        assert report.events_checked == 2
    store.close()
    code, out = run(capsys, "--db", str(env.path))
    assert code == 0, out


def test_ac8_genuine_rows_holding_thousands_of_floats_of_every_magnitude_verify(env: Env) -> None:
    rng = random.Random(20261215)
    sample = [
        rng.choice([1, -1]) * rng.uniform(1, 10) * 10 ** rng.randint(-6, 20) for _ in range(3000)
    ]
    assert any(1e-4 <= abs(x) < 1e-3 for x in sample)
    store = env.store()
    for start in range(0, len(sample), 500):
        store.append_event(
            MERCHANT_A,
            AGENT,
            AuditEventType.CHECK_REPORTED,
            SubjectType.INVESTIGATION,
            f"INV-F-{start}",
            {"floats": sample[start : start + 500]},
        )
    assert store.audit_events(MERCHANT_A)[-1].payload["floats"] == sample[2500:]
    for report in (check_chain(store), check_file(env.path)):
        assert report.ok is True, report.reason
        assert report.events_checked == 6


@pytest.mark.parametrize("raised", MODES, ids=MODE_IDS)
def test_ac8_a_planted_float_with_a_large_exponent_stays_ok(env: Env, raised: bool) -> None:
    store = trail_with_payload(env, {"x": 1e300, "y": 1.5e-300, "z": 2.5e20, "w": -1e22})
    with digits_limit(raised):
        reports = (check_chain(store), check_file(env.path))
    for report in reports:
        assert report.ok is True, report.reason


def test_ac8_a_float_written_with_a_long_fraction_is_not_judged_by_the_integer_rule(
    env: Env,
) -> None:
    """Text with 25 digits after the point is not what the store writes, so the row is broken,
    but as text that is not canonical, never as an integer of more than 19 digits."""
    store = env.store()
    store.append_event(
        MERCHANT_A, AGENT, AuditEventType.CHECK_REPORTED, SubjectType.INVESTIGATION, "INV-F-9", {}
    )
    events = store.audit_events(MERCHANT_A)
    text = '{"x":0.' + "1234" * 6 + "5}"  # 25 digits after the point
    parsed = json.loads(text)
    forged = replace(events[0], payload=parsed)
    with without_triggers(env.path) as conn:
        conn.execute(
            "UPDATE audit_events SET payload = ?, hash = ? WHERE sequence = 1",
            (text, event_hash(forged)),
        )
    for report in (check_chain(store), check_file(env.path)):
        assert report.ok is False
        assert report.first_bad_sequence == 1
        assert report.reason is not None and "19 digits" not in report.reason


# --- a long integer is judged the same way whatever the interpreter's digit limit --------------

TOO_LONG = "event cannot be read (number longer than 19 digits)"
LIMIT_SETTINGS = [None, 0, 640]  # as it is, lifted, and at its lowest
LIMIT_IDS = ["default", "lifted", "lowest"]


@contextmanager
def digit_setting(value: int | None) -> Iterator[None]:
    previous = sys.get_int_max_str_digits()
    if value is not None:
        sys.set_int_max_str_digits(value)
    try:
        yield
    finally:
        sys.set_int_max_str_digits(previous)


LONG_INTEGER_TEXTS = {
    "integer_then_a_stray_e_in_a_list": "[" + "7" * 5000 + "e]",
    "integer_then_a_stray_e_in_an_object": '{"a":[' + "7" * 5000 + "e]}",
    "object_cut_off_after_a_long_integer": '{"a":' + "1" * 25,
    "bare_long_integer_as_the_whole_payload": "1" * 25,
    "negative_long_integer_as_the_whole_payload": "-" + "1" * 25,
    "negative_long_integer_in_an_object": '{"a":-' + "1" * 25 + "}",
    "long_integer_in_a_list": "[" + "1" * 25 + "]",
}


def plant_text(env: Env, text: str) -> WorkflowStore:
    """A trail whose third event holds `text` as its stored payload, as a file writer could."""
    store = build_trail(env)
    with without_triggers(env.path) as conn:
        conn.execute("UPDATE audit_events SET payload = ? WHERE sequence = 3", (text,))
    return store


@pytest.mark.parametrize("setting", LIMIT_SETTINGS, ids=LIMIT_IDS)
@pytest.mark.parametrize("text", list(LONG_INTEGER_TEXTS.values()), ids=list(LONG_INTEGER_TEXTS))
def test_ac8_a_long_integer_in_stored_text_is_reported_the_same_way_on_any_digit_limit(
    env: Env, text: str, setting: int | None
) -> None:
    store = plant_text(env, text)
    with digit_setting(setting):
        reports = (check_chain(store), check_file(env.path))
    for report in reports:
        assert report.ok is False
        assert report.first_bad_sequence == 3
        assert report.reason == TOO_LONG


@pytest.mark.parametrize("setting", LIMIT_SETTINGS, ids=LIMIT_IDS)
def test_ac8_the_command_reports_a_long_integer_in_the_same_words_on_any_digit_limit(
    env: Env, capsys: pytest.CaptureFixture[str], setting: int | None
) -> None:
    plant_text(env, "[" + "7" * 5000 + "e]").close()
    with digit_setting(setting):
        code, out = run(capsys, "--db", str(env.path))
    assert code == 1
    assert out == f"AUDIT CHAIN BROKEN at sequence 3: {TOO_LONG}"


# --- an integer used as a dictionary key has the same range ------------------------------------

BAD_KEYS = {
    "just_above": MAX_INT + 1,
    "just_below_minus": -(MAX_INT + 1),
    "two_to_the_seventieth": 2**70,
}


@pytest.mark.parametrize("raised", MODES, ids=MODE_IDS)
@pytest.mark.parametrize("key", list(BAD_KEYS.values()), ids=list(BAD_KEYS))
def test_ac2_an_integer_key_beyond_the_database_in_a_snapshot_is_refused(
    env: Env, key: int, raised: bool
) -> None:
    store = env.store()
    snapshot: dict[str, Any] = {"outer": {key: "x"}}
    with digits_limit(raised), pytest.raises(InvalidInput) as refused:
        store.create_proposal(MERCHANT_A, new_proposal(finding_snapshot=snapshot), SYSTEM)
    assert names_the_bound(str(refused.value))
    assert store.list_proposals(MERCHANT_A) == ()
    assert n_events(store) == 0


@pytest.mark.parametrize("raised", MODES, ids=MODE_IDS)
@pytest.mark.parametrize("key", list(BAD_KEYS.values()), ids=list(BAD_KEYS))
def test_ac8_an_integer_key_beyond_the_database_in_a_payload_is_refused(
    env: Env, key: int, raised: bool
) -> None:
    store = env.store()
    payload: Any = {key: "x"}
    with digits_limit(raised), pytest.raises(InvalidInput) as refused:
        store.append_event(
            MERCHANT_A,
            AGENT,
            AuditEventType.CHECK_REPORTED,
            SubjectType.INVESTIGATION,
            "INV-K-1",
            payload,
        )
    assert names_the_bound(str(refused.value))
    assert store.verify_chain().events_checked == 0


@pytest.mark.parametrize("key", [MAX_INT, -MAX_INT, 0])
def test_ac8_an_integer_key_within_the_range_is_accepted(env: Env, key: int) -> None:
    store = env.store()
    payload: Any = {key: "x"}
    written = store.append_event(
        MERCHANT_A,
        AGENT,
        AuditEventType.CHECK_REPORTED,
        SubjectType.INVESTIGATION,
        "INV-K-2",
        payload,
    )
    assert written.sequence == 1
    assert store.verify_chain().ok is True
