"""AC-8: the chain head is an anchor kept outside the database.

A head is `<sequence>:<hash>` of one event. Given a head recorded earlier, the check reports an
event that was cut away or rewritten at or before it. Events written after the last recorded
head are protected by the triggers only.
"""

import dataclasses
import re
from dataclasses import replace
from pathlib import Path
from typing import Any, cast

import pytest

from mra.cli import main
from mra.workflow import (
    ConsentDecision,
    ConsentPurpose,
    Decision,
    InvalidInput,
    ProposalState,
    SubjectType,
    WorkflowStore,
)
from tests.workflow.conftest import Env
from tests.workflow.support import (
    ACCOUNTANT_A,
    AGENT,
    MERCHANT_A,
    OWNER_A,
    chain_head,
    file_digest,
    head_of,
    make_state,
    n_events,
    new_proposal,
    raw_connect,
    rewrite_trail,
    without_triggers,
    workflow_attr,
)

S = ProposalState
HASH = "ab" * 32
CUT = "expected event is missing; the trail was cut"
REWRITTEN = "hash differs from the expected head; the trail was rewritten"


def build_trail(env: Env) -> WorkflowStore:
    """A trail of seven events: two proposals walked to approval, export and consent."""
    store = env.store()
    awaiting = make_state(store, S.AWAITING_SECOND, subject="F-AN-1")
    env.clock.advance()
    store.decide(MERCHANT_A, awaiting.proposal_id, ACCOUNTANT_A, Decision.APPROVE)
    env.clock.advance()
    store.record_consent(
        MERCHANT_A, ConsentPurpose.FINANCING_PRECHECK, ConsentDecision.GRANT, "v1", OWNER_A
    )
    env.clock.advance()
    make_state(store, S.EXPORTED, subject="F-AN-2")
    return store


def check_chain(store: WorkflowStore, expect: Any = None) -> Any:
    return cast(Any, store).verify_chain(expect=expect)


def check_file(path: Path, expect: Any = None) -> Any:
    return workflow_attr("verify_file")(path, expect=expect)


# --- ChainHead ----------------------------------------------------------------------------------


def test_ac8_a_chain_head_prints_as_sequence_colon_hash() -> None:
    head = chain_head(12, HASH)
    assert head.sequence == 12
    assert head.hash == HASH
    assert str(head) == f"12:{HASH}"


def test_ac8_a_chain_head_is_a_frozen_value() -> None:
    head = chain_head(1, HASH)
    assert head == chain_head(1, HASH)
    assert head != chain_head(2, HASH)
    with pytest.raises(dataclasses.FrozenInstanceError):
        head.sequence = 5


@pytest.mark.parametrize("text", [f"1:{HASH}", f"7:{HASH}", f"1000:{'0' * 64}", f"10:{'f' * 64}"])
def test_ac8_parse_accepts_the_exact_form_and_round_trips(text: str) -> None:
    parsed = workflow_attr("ChainHead").parse(text)
    assert str(parsed) == text
    assert parsed.sequence == int(text.split(":")[0])
    assert parsed.hash == text.split(":")[1]


MALFORMED = {
    "empty": "",
    "no_colon": HASH,
    "no_sequence": f":{HASH}",
    "no_hash": "1:",
    "sequence_zero": f"0:{HASH}",
    "sequence_negative": f"-1:{HASH}",
    "sequence_plus_sign": f"+1:{HASH}",
    "sequence_leading_zero": f"01:{HASH}",
    "sequence_not_a_number": f"a:{HASH}",
    "sequence_decimal": f"1.5:{HASH}",
    "sequence_non_ascii_digit": f"١:{HASH}",
    "hash_short": f"1:{HASH[:-1]}",
    "hash_long": f"1:{HASH}0",
    "hash_upper_case": f"1:{HASH.upper()}",
    "hash_not_hex": f"1:{'g' * 64}",
    "space_before": f" 1:{HASH}",
    "space_after": f"1:{HASH} ",
    "space_after_colon": f"1: {HASH}",
    "newline_after": f"1:{HASH}\n",
    "two_colons": f"1:2:{HASH}",
}


@pytest.mark.parametrize("text", list(MALFORMED.values()), ids=list(MALFORMED))
def test_ac8_parse_refuses_a_malformed_head(text: str) -> None:
    with pytest.raises(InvalidInput):
        workflow_attr("ChainHead").parse(text)


# --- the head of a report -----------------------------------------------------------------------


def test_ac8_a_good_trail_reports_its_last_event_as_the_head(env: Env) -> None:
    store = build_trail(env)
    last = store.audit_events(MERCHANT_A)[-1]
    for report in (check_chain(store), check_file(env.path)):
        assert report.ok is True
        assert report.head == head_of(last)
        assert report.head.sequence == 7


def test_ac8_an_empty_trail_has_no_head(env: Env) -> None:
    store = env.store()
    assert check_chain(store).head is None
    assert check_chain(store).ok is True
    assert check_file(env.path).head is None


@pytest.mark.parametrize("broken_at", [1, 3, 6])
def test_ac8_a_trail_broken_at_a_sequence_has_the_event_before_it_as_head(
    env: Env, broken_at: int
) -> None:
    store = build_trail(env)
    events = store.audit_events(MERCHANT_A)
    with without_triggers(env.path) as conn:
        conn.execute(
            "UPDATE audit_events SET payload = '{\"tampered\":true}' WHERE sequence = ?",
            (broken_at,),
        )
    for report in (check_chain(store), check_file(env.path)):
        assert report.ok is False
        assert report.first_bad_sequence == broken_at
        if broken_at == 1:
            assert report.head is None
        else:
            assert report.head == head_of(events[broken_at - 2])


# --- a cut tail ---------------------------------------------------------------------------------


def cut_from(env: Env, sequence: int) -> None:
    with without_triggers(env.path) as conn:
        conn.execute("DELETE FROM audit_events WHERE sequence >= ?", (sequence,))


def append_more(store: WorkflowStore) -> None:
    store.create_proposal(MERCHANT_A, new_proposal(finding_ids=("F-LATE-1",)), AGENT)
    store.record_consent(
        MERCHANT_A, ConsentPurpose.BANK_ADVISORY, ConsentDecision.GRANT, "v1", OWNER_A
    )


@pytest.mark.parametrize("cut_to", [7, 5, 1])
def test_ac8_a_cut_tail_is_caught_only_with_the_recorded_head(env: Env, cut_to: int) -> None:
    store = build_trail(env)
    recorded = head_of(store.audit_events(MERCHANT_A)[-1])
    assert recorded.sequence == 7
    append_more(store)
    cut_from(env, cut_to)  # the recorded event and everything after it are gone
    assert n_events(store) == cut_to - 1

    for plain in (check_chain(store), check_file(env.path)):
        assert plain.ok is True  # without the anchor nothing is wrong
    for caught in (check_chain(store, recorded), check_file(env.path, recorded)):
        assert caught.ok is False
        assert caught.first_bad_sequence == 7
        assert caught.reason == CUT


def test_ac8_the_head_of_a_pack_is_found_missing_when_the_trail_is_cut_below_it(env: Env) -> None:
    store = build_trail(env)
    pack = store.export(
        MERCHANT_A, make_state(store, S.APPROVED, subject="F-AN-3").proposal_id, OWNER_A
    )
    append_more(store)
    cut_from(env, cast(Any, pack).head.sequence)
    report = check_file(env.path, cast(Any, pack).head)
    assert report.ok is False
    assert report.first_bad_sequence == cast(Any, pack).head.sequence
    assert report.reason == CUT


def test_ac8_events_cut_after_the_recorded_head_are_not_detected(env: Env) -> None:
    """The limit of the anchor: only what lies at or before the recorded head is pinned."""
    store = build_trail(env)
    recorded = head_of(store.audit_events(MERCHANT_A)[-1])
    append_more(store)
    cut_from(env, 8)
    for report in (check_chain(store, recorded), check_file(env.path, recorded)):
        assert report.ok is True


# --- a rewritten trail --------------------------------------------------------------------------


@pytest.mark.parametrize(("head_at", "rewrite_from"), [(7, 2), (7, 7), (4, 2), (4, 4), (2, 1)])
def test_ac8_a_rewritten_trail_passes_the_plain_check_but_not_the_recorded_head(
    env: Env, head_at: int, rewrite_from: int
) -> None:
    store = build_trail(env)
    events = store.audit_events(MERCHANT_A)
    recorded = head_of(events[head_at - 1])
    with without_triggers(env.path) as conn:
        rewrite_trail(conn, events, rewrite_from)

    for plain in (check_chain(store), check_file(env.path)):
        assert plain.ok is True  # every hash and link is valid again
    for caught in (check_chain(store, recorded), check_file(env.path, recorded)):
        assert caught.ok is False
        assert caught.first_bad_sequence == head_at
        assert caught.reason == REWRITTEN


def test_ac8_a_rewrite_after_the_recorded_head_is_not_detected(env: Env) -> None:
    """The limit of the anchor: events written after the recorded head are not pinned."""
    store = build_trail(env)
    events = store.audit_events(MERCHANT_A)
    recorded = head_of(events[3])
    with without_triggers(env.path) as conn:
        rewrite_trail(conn, events, 5)
    for report in (check_chain(store, recorded), check_file(env.path, recorded)):
        assert report.ok is True


# --- the expectation holds, and a chain break is reported first -------------------------------


def test_ac8_an_expected_head_that_holds_is_ok_even_after_more_events(env: Env) -> None:
    store = build_trail(env)
    recorded = head_of(store.audit_events(MERCHANT_A)[3])
    append_more(store)
    for report in (check_chain(store, recorded), check_file(env.path, recorded)):
        assert report.ok is True
        assert report.reason is None
        assert report.head.sequence == 9


def test_ac8_a_chain_break_is_reported_before_the_expectation(env: Env) -> None:
    store = build_trail(env)
    recorded = head_of(store.audit_events(MERCHANT_A)[-1])
    with without_triggers(env.path) as conn:
        conn.execute("UPDATE audit_events SET payload = '{\"tampered\":true}' WHERE sequence = 3")
    for report in (check_chain(store, recorded), check_file(env.path, recorded)):
        assert report.ok is False
        assert report.first_bad_sequence == 3
        assert report.reason != CUT
        assert report.reason != REWRITTEN


# --- the command --------------------------------------------------------------------------------

OK_LINE = re.compile(r"^AUDIT CHAIN OK: (\d+) events, head (\d+):([0-9a-f]{64})$")


def last_event(path: Path) -> tuple[int, str]:
    conn = raw_connect(path)
    try:
        row = conn.execute(
            "SELECT sequence, hash FROM audit_events ORDER BY sequence DESC LIMIT 1"
        ).fetchone()
    finally:
        conn.close()
    return int(row[0]), str(row[1])


def run(capsys: pytest.CaptureFixture[str], *args: str) -> tuple[int, str]:
    code = main(["audit", "verify", *args])
    captured = capsys.readouterr()
    return code, (captured.out + captured.err).strip()


def test_ac8_the_command_prints_the_head_of_a_good_trail(
    env: Env, capsys: pytest.CaptureFixture[str]
) -> None:
    build_trail(env).close()
    code, out = run(capsys, "--db", str(env.path))
    sequence, hash_ = last_event(env.path)
    assert code == 0
    found = OK_LINE.match(out)
    assert found, out
    assert (int(found[1]), int(found[2]), found[3]) == (sequence, sequence, hash_)


def test_ac8_the_command_says_there_is_no_head_for_an_empty_trail(
    env: Env, capsys: pytest.CaptureFixture[str]
) -> None:
    env.store().close()
    code, out = run(capsys, "--db", str(env.path))
    assert code == 0
    assert out == "AUDIT CHAIN OK: 0 events, no head"


def test_ac8_the_command_confirms_an_expected_head(
    env: Env, capsys: pytest.CaptureFixture[str]
) -> None:
    store = build_trail(env)
    recorded = head_of(store.audit_events(MERCHANT_A)[4])
    append_more(store)
    store.close()
    code, out = run(capsys, "--db", str(env.path), "--expect", str(recorded))
    sequence, hash_ = last_event(env.path)
    assert code == 0
    assert out == (
        f"AUDIT CHAIN OK: {sequence} events, head {sequence}:{hash_}, expected {recorded} found"
    )


def test_ac8_the_command_reports_a_cut_tail_and_leaves_the_file_alone(
    env: Env, capsys: pytest.CaptureFixture[str]
) -> None:
    store = build_trail(env)
    recorded = head_of(store.audit_events(MERCHANT_A)[-1])
    append_more(store)
    store.close()
    cut_from(env, 6)
    before = file_digest(env.path)
    code, out = run(capsys, "--db", str(env.path), "--expect", str(recorded))
    assert code == 1
    assert out == f"AUDIT CHAIN BROKEN at sequence 7: {CUT}"
    assert file_digest(env.path) == before


def test_ac8_the_command_reports_a_rewritten_trail_and_leaves_the_file_alone(
    env: Env, capsys: pytest.CaptureFixture[str]
) -> None:
    store = build_trail(env)
    events = store.audit_events(MERCHANT_A)
    recorded = head_of(events[-1])
    store.close()
    with without_triggers(env.path) as conn:
        rewrite_trail(conn, events, 2)
    before = file_digest(env.path)
    plain_code, plain_out = run(capsys, "--db", str(env.path))
    assert plain_code == 0, plain_out
    code, out = run(capsys, "--db", str(env.path), "--expect", str(recorded))
    assert code == 1
    assert out == f"AUDIT CHAIN BROKEN at sequence 7: {REWRITTEN}"
    assert file_digest(env.path) == before


@pytest.mark.parametrize(
    "value",
    ["nonsense", HASH, f"0:{HASH}", f"1:{HASH.upper()}", f"01:{HASH}", f"1:{HASH[:-1]}", ""],
)
def test_ac8_a_malformed_expectation_is_a_usage_error_and_the_file_is_not_opened(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], value: str
) -> None:
    missing = tmp_path / "nowhere" / "mra.sqlite3"
    with pytest.raises(SystemExit) as raised:
        main(["audit", "verify", "--db", str(missing), "--expect", value])
    assert raised.value.code == 2
    captured = capsys.readouterr()
    assert "usage" in captured.err.lower()
    assert "--expect" in captured.err
    assert "unrecognized" not in captured.err  # the option exists; its value is what is refused
    assert "no workflow database" not in captured.out + captured.err
    assert "Traceback" not in captured.err
    assert not missing.parent.exists()


def test_ac8_a_malformed_expectation_leaves_an_existing_file_untouched(
    env: Env, capsys: pytest.CaptureFixture[str]
) -> None:
    build_trail(env).close()
    before = file_digest(env.path)
    with pytest.raises(SystemExit) as raised:
        main(["audit", "verify", "--db", str(env.path), "--expect", "nonsense"])
    assert raised.value.code == 2
    assert file_digest(env.path) == before
    err = capsys.readouterr().err
    assert "Traceback" not in err
    assert "unrecognized" not in err


def test_ac8_a_well_formed_expectation_with_a_missing_file_still_says_so(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    missing = tmp_path / "mra.sqlite3"
    code, out = run(capsys, "--db", str(missing), "--expect", f"1:{HASH}")
    assert code == 2
    assert out == f"no workflow database at {missing}"
    assert not missing.exists()


# --- the export pack carries a head -------------------------------------------------------------


def exported_event(store: WorkflowStore, proposal_id: str) -> Any:
    events = store.audit_events(MERCHANT_A, SubjectType.PROPOSAL, proposal_id)
    return [e for e in events if e.event_type.value == "PROPOSAL_EXPORTED"][0]


def test_ac8_the_pack_head_is_the_export_event(env: Env) -> None:
    store = env.store()
    approved = make_state(store, S.APPROVED)
    pack = store.export(MERCHANT_A, approved.proposal_id, OWNER_A)
    event = exported_event(store, approved.proposal_id)
    assert cast(Any, pack).head == head_of(event)
    assert str(cast(Any, pack).head) == f"{event.sequence}:{event.hash}"


def test_ac8_a_repeated_export_returns_an_equal_pack_head_included_and_writes_no_event(
    env: Env,
) -> None:
    store = env.store()
    approved = make_state(store, S.APPROVED)
    first = store.export(MERCHANT_A, approved.proposal_id, OWNER_A)
    store.record_consent(
        MERCHANT_A, ConsentPurpose.BANK_ADVISORY, ConsentDecision.GRANT, "v1", OWNER_A
    )
    events = n_events(store)
    env.clock.advance(3600)
    again = store.export(MERCHANT_A, approved.proposal_id, ACCOUNTANT_A)
    assert again == first
    assert cast(Any, again).head == cast(Any, first).head
    assert cast(Any, again).head.sequence < events  # not the head of the trail as it is now
    assert n_events(store) == events


def test_ac8_the_head_of_a_pack_still_holds_after_more_events(env: Env) -> None:
    store = env.store()
    approved = make_state(store, S.APPROVED)
    pack = store.export(MERCHANT_A, approved.proposal_id, OWNER_A)
    append_more(store)
    store.create_proposal(MERCHANT_A, replace(new_proposal(), finding_ids=("F-LATE-2",)), AGENT)
    for report in (
        check_chain(store, cast(Any, pack).head),
        check_file(env.path, cast(Any, pack).head),
    ):
        assert report.ok is True


def test_ac8_a_pack_head_from_a_rewritten_trail_no_longer_holds(env: Env) -> None:
    store = env.store()
    approved = make_state(store, S.APPROVED)
    pack = store.export(MERCHANT_A, approved.proposal_id, OWNER_A)
    append_more(store)
    events = store.audit_events(MERCHANT_A)
    with without_triggers(env.path) as conn:
        rewrite_trail(conn, events, 1)
    report = check_file(env.path, cast(Any, pack).head)
    assert report.ok is False
    assert report.first_bad_sequence == cast(Any, pack).head.sequence
    assert report.reason == REWRITTEN
