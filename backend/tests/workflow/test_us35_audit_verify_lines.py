"""US-35 AC-4: a trail of seven events with the third removed is reported at the event after the
gap, in exactly the words the story gives, and the command exits 1.
"""

import pytest

from mra.cli import main
from mra.workflow import (
    ConsentDecision,
    ConsentPurpose,
    Decision,
    ProposalState,
    WorkflowStore,
)
from tests.workflow.conftest import Env
from tests.workflow.support import (
    ACCOUNTANT_A,
    MERCHANT_A,
    OWNER_A,
    drop_all_triggers,
    make_state,
    n_events,
    raw_connect,
)

S = ProposalState


def seven_events(env: Env) -> WorkflowStore:
    """A trail of seven events from several kinds of change, by the store's public operations."""
    store = env.store()
    awaiting = make_state(store, S.AWAITING_SECOND, subject="F-CH-1")
    env.clock.advance()
    store.decide(MERCHANT_A, awaiting.proposal_id, ACCOUNTANT_A, Decision.APPROVE)
    env.clock.advance()
    store.record_consent(
        MERCHANT_A, ConsentPurpose.FINANCING_PRECHECK, ConsentDecision.GRANT, "v1", OWNER_A
    )
    env.clock.advance()
    make_state(store, S.EXPORTED, subject="F-CH-2")
    return store


def remove_event(env: Env, sequence: int) -> None:
    drop_all_triggers(env.path)
    conn = raw_connect(env.path)
    try:
        conn.execute("DELETE FROM audit_events WHERE sequence = ?", (sequence,))
    finally:
        conn.close()


def test_us35_ac4_a_trail_of_seven_with_the_third_removed_is_reported_at_the_fourth(
    env: Env, capsys: pytest.CaptureFixture[str]
) -> None:
    store = seven_events(env)
    assert n_events(store) == 7
    remove_event(env, 3)

    code = main(["audit", "verify", "--db", str(env.path)])

    captured = capsys.readouterr()
    assert code == 1
    assert captured.out == "AUDIT CHAIN BROKEN at sequence 4: sequence gap: expected 3, found 4\n"
    assert "AUDIT CHAIN OK" not in captured.out + captured.err


def test_us35_ac4_the_gap_is_reported_at_the_event_after_it_wherever_it_is(
    env: Env, capsys: pytest.CaptureFixture[str]
) -> None:
    seven_events(env).close()
    remove_event(env, 5)

    code = main(["audit", "verify", "--db", str(env.path)])

    assert code == 1
    assert capsys.readouterr().out == (
        "AUDIT CHAIN BROKEN at sequence 6: sequence gap: expected 5, found 6\n"
    )


def test_us35_ac4_the_same_trail_without_the_removal_verifies(
    env: Env, capsys: pytest.CaptureFixture[str]
) -> None:
    seven_events(env).close()
    assert main(["audit", "verify", "--db", str(env.path)]) == 0
    assert capsys.readouterr().out.startswith("AUDIT CHAIN OK: 7 events, head 7:")
