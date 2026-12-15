"""AC-4: two different named people, safe retries, and the two-connection race."""

import sqlite3
import threading
from pathlib import Path

import pytest

from mra.workflow import (
    Actor,
    AlreadyDecided,
    AuditEventType,
    Decision,
    InvalidState,
    Proposal,
    ProposalState,
    SecondApproverMustDiffer,
    SubjectType,
    WorkflowStore,
)
from tests.workflow.conftest import Env
from tests.workflow.support import (
    ACCOUNTANT_A,
    AGENT,
    MERCHANT_A,
    OWNER_A,
    SECOND_A,
    FixedClock,
    make_state,
    n_events,
    new_proposal,
    raw_connect,
)

S = ProposalState


# --- the unique constraint ----------------------------------------------------------------------


def test_ac4_approvals_are_unique_per_proposal_and_user_in_the_schema(env: Env) -> None:
    env.store()
    conn = raw_connect(env.path)
    try:
        unique_columns: list[tuple[str, ...]] = []
        for row in conn.execute("PRAGMA index_list(approvals)").fetchall():
            name, is_unique = row[1], row[2]
            if is_unique:
                info = conn.execute(f'PRAGMA index_info("{name}")').fetchall()
                unique_columns.append(tuple(sorted(col[2] for col in info)))
    finally:
        conn.close()
    assert ("proposal_id", "user_id") in unique_columns


def test_ac4_the_same_user_cannot_give_both_decisions_of_a_two_approval_proposal(env: Env) -> None:
    """The first approver turning to reject is a second decision by the same person."""
    store = env.store()
    awaiting = make_state(store, S.AWAITING_SECOND)
    events = n_events(store)
    with pytest.raises(SecondApproverMustDiffer) as raised:
        store.decide(MERCHANT_A, awaiting.proposal_id, OWNER_A, Decision.REJECT, "Changed my mind")
    assert raised.value.code == "SECOND_APPROVER_MUST_DIFFER"
    assert store.get_proposal(MERCHANT_A, awaiting.proposal_id) == awaiting
    assert n_events(store) == events


def test_ac4_the_same_user_approving_twice_is_refused_and_gives_no_second_approval(
    env: Env,
) -> None:
    store = env.store()
    awaiting = make_state(store, S.AWAITING_SECOND)
    events = n_events(store)
    with pytest.raises(SecondApproverMustDiffer) as raised:
        store.decide(MERCHANT_A, awaiting.proposal_id, OWNER_A, Decision.APPROVE)
    assert raised.value.code == "SECOND_APPROVER_MUST_DIFFER"
    after = store.get_proposal(MERCHANT_A, awaiting.proposal_id)
    assert after == awaiting
    assert after.state is S.AWAITING_SECOND
    assert len(after.approvals) == 1
    assert n_events(store) == events


def test_ac4_a_different_user_still_completes_the_approval_after_a_refusal(env: Env) -> None:
    store = env.store()
    awaiting = make_state(store, S.AWAITING_SECOND)
    with pytest.raises(SecondApproverMustDiffer):
        store.decide(MERCHANT_A, awaiting.proposal_id, OWNER_A, Decision.APPROVE)
    approved = store.decide(MERCHANT_A, awaiting.proposal_id, ACCOUNTANT_A, Decision.APPROVE)
    assert approved.state is S.APPROVED
    assert len(approved.approvals) == 2


# --- identical repeats --------------------------------------------------------------------------


def test_ac4_repeating_an_approval_on_a_two_approval_proposal_is_second_approver_must_differ(
    env: Env,
) -> None:
    store = env.store()
    awaiting = make_state(store, S.AWAITING_SECOND)
    events = n_events(store)
    with pytest.raises(SecondApproverMustDiffer) as raised:
        store.decide(MERCHANT_A, awaiting.proposal_id, OWNER_A, Decision.APPROVE)
    assert raised.value.code == "SECOND_APPROVER_MUST_DIFFER"
    assert store.get_proposal(MERCHANT_A, awaiting.proposal_id) == awaiting
    assert n_events(store) == events


def test_ac4_repeating_an_approval_after_the_proposal_is_approved_reports_already_decided(
    env: Env,
) -> None:
    store = env.store()
    approved = make_state(store, S.APPROVED)
    events = n_events(store)
    with pytest.raises(AlreadyDecided):
        store.decide(MERCHANT_A, approved.proposal_id, OWNER_A, Decision.APPROVE)
    assert store.get_proposal(MERCHANT_A, approved.proposal_id) == approved
    assert n_events(store) == events


def test_ac4_repeating_a_rejection_after_the_proposal_is_rejected_reports_already_decided(
    env: Env,
) -> None:
    store = env.store()
    rejected = make_state(store, S.REJECTED)  # rejected by the owner, reason "Not needed"
    events = n_events(store)
    with pytest.raises(AlreadyDecided) as raised:
        store.decide(MERCHANT_A, rejected.proposal_id, OWNER_A, Decision.REJECT, "Not needed")
    assert raised.value.code == "ALREADY_DECIDED"
    assert store.get_proposal(MERCHANT_A, rejected.proposal_id) == rejected
    assert n_events(store) == events


def test_ac4_repeating_an_approval_after_export_reports_already_decided(env: Env) -> None:
    store = env.store()
    exported = make_state(store, S.EXPORTED)
    with pytest.raises(AlreadyDecided):
        store.decide(MERCHANT_A, exported.proposal_id, OWNER_A, Decision.APPROVE)
    assert store.get_proposal(MERCHANT_A, exported.proposal_id) == exported


def test_ac4_the_opposite_decision_after_the_proposal_is_decided_is_invalid_state(
    env: Env,
) -> None:
    store = env.store()
    approved = make_state(store, S.APPROVED)
    events = n_events(store)
    with pytest.raises(InvalidState):
        store.decide(MERCHANT_A, approved.proposal_id, OWNER_A, Decision.REJECT, "Too late")
    assert store.get_proposal(MERCHANT_A, approved.proposal_id) == approved
    assert n_events(store) == events


def test_ac4_a_retry_is_safe_after_a_one_approval_proposal_was_approved(env: Env) -> None:
    store = env.store()
    created = store.create_proposal(MERCHANT_A, new_proposal(), AGENT)
    store.decide(MERCHANT_A, created.proposal_id, OWNER_A, Decision.APPROVE)
    after_first = store.get_proposal(MERCHANT_A, created.proposal_id)
    events = n_events(store)
    for _ in range(3):
        with pytest.raises(AlreadyDecided):
            store.decide(MERCHANT_A, created.proposal_id, OWNER_A, Decision.APPROVE)
    assert store.get_proposal(MERCHANT_A, created.proposal_id) == after_first
    assert n_events(store) == events


# --- the two-connection race --------------------------------------------------------------------

REPEATS = 10


def race(
    path: Path,
    clock: FixedClock,
    proposal_id: str,
    contenders: list[Actor],
) -> list[Proposal | BaseException]:
    """Each contender opens its own store on the file, then all decide at the same moment."""
    barrier = threading.Barrier(len(contenders))
    outcomes: list[Proposal | BaseException] = [RuntimeError("not run")] * len(contenders)

    def work(index: int, actor: Actor) -> None:
        try:
            with WorkflowStore(path, clock=clock) as store:
                barrier.wait(timeout=20)
                outcomes[index] = store.decide(MERCHANT_A, proposal_id, actor, Decision.APPROVE)
        except BaseException as exc:  # reported to the test, which judges it
            outcomes[index] = exc

    threads = [threading.Thread(target=work, args=(i, a)) for i, a in enumerate(contenders)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=60)
    return outcomes


def count_grants(store: WorkflowStore, proposal_id: str) -> int:
    events = store.audit_events(MERCHANT_A, SubjectType.PROPOSAL, proposal_id)
    return sum(1 for e in events if e.event_type is AuditEventType.APPROVAL_GRANTED)


def approval_rows(path: Path, proposal_id: str) -> int:
    conn = raw_connect(path)
    try:
        row = conn.execute(
            "SELECT COUNT(*) FROM approvals WHERE proposal_id = ?", (proposal_id,)
        ).fetchone()
        return int(row[0])
    finally:
        conn.close()


def test_ac4_race_the_same_user_on_two_connections_records_one_approval(env: Env) -> None:
    store = env.store()
    for _ in range(REPEATS):
        created = store.create_proposal(MERCHANT_A, new_proposal(approvals_required=1), AGENT)
        pid = created.proposal_id
        outcomes = race(env.path, env.clock, pid, [OWNER_A, OWNER_A])

        wins = [o for o in outcomes if isinstance(o, Proposal)]
        losses = [o for o in outcomes if not isinstance(o, Proposal)]
        assert len(wins) == 1, outcomes
        assert len(losses) == 1
        assert isinstance(losses[0], AlreadyDecided), losses[0]
        assert not isinstance(losses[0], sqlite3.Error)
        assert approval_rows(env.path, pid) == 1
        assert count_grants(store, pid) == 1
        assert store.get_proposal(MERCHANT_A, pid).state is S.APPROVED
    assert store.verify_chain().ok


def test_ac4_race_two_users_on_a_one_approval_proposal_record_one_decision(env: Env) -> None:
    store = env.store()
    for _ in range(REPEATS):
        created = store.create_proposal(MERCHANT_A, new_proposal(approvals_required=1), AGENT)
        pid = created.proposal_id
        outcomes = race(env.path, env.clock, pid, [OWNER_A, ACCOUNTANT_A])

        wins = [o for o in outcomes if isinstance(o, Proposal)]
        losses = [o for o in outcomes if not isinstance(o, Proposal)]
        assert len(wins) == 1, outcomes
        assert len(losses) == 1
        assert isinstance(losses[0], InvalidState), losses[0]
        assert not isinstance(losses[0], sqlite3.Error)
        assert approval_rows(env.path, pid) == 1
        assert count_grants(store, pid) == 1
        final = store.get_proposal(MERCHANT_A, pid)
        assert final.state is S.APPROVED
        assert len(final.approvals) == 1
    assert store.verify_chain().ok


def test_ac4_race_two_users_on_a_two_approval_proposal_both_count(env: Env) -> None:
    store = env.store()
    created = store.create_proposal(MERCHANT_A, new_proposal(approvals_required=2), AGENT)
    pid = created.proposal_id
    outcomes = race(env.path, env.clock, pid, [OWNER_A, SECOND_A])
    assert all(isinstance(o, Proposal) for o in outcomes), outcomes
    final = store.get_proposal(MERCHANT_A, pid)
    assert final.state is S.APPROVED
    assert {a.user_id for a in final.approvals} == {OWNER_A.actor_id, SECOND_A.actor_id}
    assert count_grants(store, pid) == 2


def test_ac4_race_the_same_user_on_a_two_approval_proposal_records_one_approval(env: Env) -> None:
    store = env.store()
    for _ in range(REPEATS):
        created = store.create_proposal(MERCHANT_A, new_proposal(approvals_required=2), AGENT)
        pid = created.proposal_id
        outcomes = race(env.path, env.clock, pid, [OWNER_A, OWNER_A])

        wins = [o for o in outcomes if isinstance(o, Proposal)]
        losses = [o for o in outcomes if not isinstance(o, Proposal)]
        assert len(wins) == 1, outcomes
        assert len(losses) == 1
        assert isinstance(losses[0], SecondApproverMustDiffer), losses[0]
        assert approval_rows(env.path, pid) == 1
        assert count_grants(store, pid) == 1
        assert store.get_proposal(MERCHANT_A, pid).state is S.AWAITING_SECOND
    assert store.verify_chain().ok
