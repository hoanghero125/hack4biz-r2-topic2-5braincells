"""AC-3: every allowed transition, and every other one refused."""

from collections.abc import Callable

import pytest

from mra.workflow import (
    AuditEventType,
    Decision,
    DeterminationAnswer,
    DeterminationRequired,
    ExportPack,
    InvalidInput,
    InvalidState,
    Proposal,
    ProposalState,
    StaleFinding,
    WorkflowError,
    WorkflowStore,
)
from tests.workflow.conftest import Env
from tests.workflow.support import (
    ACCOUNTANT_A,
    AGENT,
    MERCHANT_A,
    OWNER_A,
    SECOND_A,
    SYSTEM,
    make_state,
    n_events,
    new_proposal,
)

S = ProposalState


# --- approval paths -----------------------------------------------------------------------------


def test_ac3_one_approval_required_goes_proposed_to_approved(env: Env) -> None:
    store = env.store()
    created = store.create_proposal(MERCHANT_A, new_proposal(approvals_required=1), AGENT)
    approved = store.decide(MERCHANT_A, created.proposal_id, OWNER_A, Decision.APPROVE)
    assert approved.state is S.APPROVED
    assert len(approved.approvals) == 1
    assert approved.approvals[0].user_id == OWNER_A.actor_id
    assert approved.approvals[0].decision is Decision.APPROVE
    assert store.get_proposal(MERCHANT_A, created.proposal_id) == approved


def test_ac3_two_approvals_required_goes_through_awaiting_second(env: Env) -> None:
    store = env.store()
    created = store.create_proposal(MERCHANT_A, new_proposal(approvals_required=2), AGENT)
    pid = created.proposal_id
    first = store.decide(MERCHANT_A, pid, OWNER_A, Decision.APPROVE)
    assert first.state is S.AWAITING_SECOND
    second = store.decide(MERCHANT_A, pid, ACCOUNTANT_A, Decision.APPROVE)
    assert second.state is S.APPROVED
    assert [a.user_id for a in second.approvals] == [OWNER_A.actor_id, ACCOUNTANT_A.actor_id]
    assert [a.display_name for a in second.approvals] == ["Owner A", "Accountant A"]


def test_ac3_the_designated_second_approver_can_give_the_second_approval(env: Env) -> None:
    store = env.store()
    awaiting = make_state(store, S.AWAITING_SECOND)
    approved = store.decide(MERCHANT_A, awaiting.proposal_id, SECOND_A, Decision.APPROVE)
    assert approved.state is S.APPROVED


def test_ac3_an_approval_may_carry_a_note_or_none(env: Env) -> None:
    store = env.store()
    created = store.create_proposal(MERCHANT_A, new_proposal(), AGENT)
    approved = store.decide(MERCHANT_A, created.proposal_id, OWNER_A, Decision.APPROVE, "Checked")
    assert approved.approvals[0].note == "Checked"
    assert approved.approvals[0].decided_at == env.clock.now


# --- rejection ----------------------------------------------------------------------------------


@pytest.mark.parametrize("start", [S.PROPOSED, S.AWAITING_SECOND])
def test_ac3_reject_from_proposed_and_awaiting_second(env: Env, start: ProposalState) -> None:
    store = env.store()
    proposal = make_state(store, start)
    rejected = store.decide(
        MERCHANT_A, proposal.proposal_id, SECOND_A, Decision.REJECT, "Amount is wrong"
    )
    assert rejected.state is S.REJECTED
    last = rejected.approvals[-1]
    assert last.decision is Decision.REJECT
    assert last.note == "Amount is wrong"
    assert last.user_id == SECOND_A.actor_id


@pytest.mark.parametrize("note", [None, "", "   ", "\t\n"], ids=["none", "empty", "spaces", "tabs"])
@pytest.mark.parametrize("start", [S.PROPOSED, S.AWAITING_SECOND])
def test_ac3_reject_without_a_reason_is_refused(
    env: Env, start: ProposalState, note: str | None
) -> None:
    store = env.store()
    proposal = make_state(store, start)
    before_events = n_events(store)
    with pytest.raises(InvalidInput):
        store.decide(MERCHANT_A, proposal.proposal_id, SECOND_A, Decision.REJECT, note)
    assert store.get_proposal(MERCHANT_A, proposal.proposal_id) == proposal
    assert n_events(store) == before_events


# --- export -------------------------------------------------------------------------------------


def test_ac3_export_of_an_approved_proposal_returns_the_pack_and_sends_nothing(env: Env) -> None:
    store = env.store()
    approved = make_state(store, S.APPROVED)
    env.clock.advance()
    pack = store.export(MERCHANT_A, approved.proposal_id, OWNER_A)
    assert isinstance(pack, ExportPack)
    assert pack.state is S.EXPORTED
    assert pack.proposal_id == approved.proposal_id
    assert pack.merchant_id == MERCHANT_A
    assert pack.finding_ids == approved.finding_ids
    assert pack.components == approved.components
    assert pack.action_amount_vnd == approved.action_amount_vnd
    assert pack.draft_vi == approved.draft_vi
    assert pack.draft_en == approved.draft_en
    assert pack.approvals == approved.approvals
    assert pack.finding_snapshot_hash == approved.finding_snapshot_hash
    assert pack.exported_at == env.clock.now
    assert pack.notice_en == "Nothing was sent."
    assert pack.notice_vi == "Không có gì được gửi đi."
    assert store.get_proposal(MERCHANT_A, approved.proposal_id).state is S.EXPORTED


def test_ac3_export_writes_one_event(env: Env) -> None:
    store = env.store()
    approved = make_state(store, S.APPROVED)
    before = n_events(store)
    store.export(MERCHANT_A, approved.proposal_id, OWNER_A)
    events = store.audit_events(MERCHANT_A)
    assert len(events) == before + 1
    assert events[-1].event_type is AuditEventType.PROPOSAL_EXPORTED


def test_ac3_a_repeat_export_returns_the_same_pack_with_no_new_event(env: Env) -> None:
    store = env.store()
    approved = make_state(store, S.APPROVED)
    first = store.export(MERCHANT_A, approved.proposal_id, OWNER_A)
    before = n_events(store)
    env.clock.advance(3600)
    again = store.export(MERCHANT_A, approved.proposal_id, ACCOUNTANT_A)
    assert again == first
    assert again.exported_at == first.exported_at
    assert n_events(store) == before


@pytest.mark.parametrize(
    "state",
    [S.NEEDS_DETERMINATION, S.PROPOSED, S.AWAITING_SECOND, S.REJECTED, S.DEFERRED, S.SUPERSEDED],
)
def test_ac3_export_from_every_state_but_approved_is_refused(
    env: Env, state: ProposalState
) -> None:
    store = env.store()
    proposal = make_state(store, state)
    before = n_events(store)
    with pytest.raises(InvalidState) as raised:
        store.export(MERCHANT_A, proposal.proposal_id, OWNER_A)
    assert raised.value.code == "INVALID_STATE"
    assert store.get_proposal(MERCHANT_A, proposal.proposal_id) == proposal
    assert n_events(store) == before


# --- the whole transition table -----------------------------------------------------------------

ALL_STATES = [
    S.NEEDS_DETERMINATION,
    S.PROPOSED,
    S.AWAITING_SECOND,
    S.APPROVED,
    S.REJECTED,
    S.DEFERRED,
    S.SUPERSEDED,
    S.EXPORTED,
]

APPROVE_RESULT: dict[ProposalState, ProposalState | type[WorkflowError]] = {
    S.NEEDS_DETERMINATION: DeterminationRequired,
    S.PROPOSED: S.APPROVED,
    S.AWAITING_SECOND: S.APPROVED,
    S.APPROVED: InvalidState,
    S.REJECTED: InvalidState,
    S.DEFERRED: InvalidState,
    S.SUPERSEDED: InvalidState,
    S.EXPORTED: InvalidState,
}
REJECT_RESULT: dict[ProposalState, ProposalState | type[WorkflowError]] = {
    **APPROVE_RESULT,
    S.PROPOSED: S.REJECTED,
    S.AWAITING_SECOND: S.REJECTED,
}
SUPERSEDE_RESULT: dict[ProposalState, ProposalState | type[WorkflowError]] = {
    S.NEEDS_DETERMINATION: InvalidState,
    S.PROPOSED: S.SUPERSEDED,
    S.AWAITING_SECOND: S.SUPERSEDED,
    S.APPROVED: InvalidState,
    S.REJECTED: InvalidState,
    S.DEFERRED: InvalidState,
    S.SUPERSEDED: InvalidState,
    S.EXPORTED: InvalidState,
}


def assert_outcome(
    store: WorkflowStore,
    before: Proposal,
    expected: ProposalState | type[WorkflowError],
    run: Callable[[], Proposal],
) -> None:
    events_before = n_events(store)
    if isinstance(expected, ProposalState):
        result = run()
        assert result.state is expected
        assert store.get_proposal(MERCHANT_A, before.proposal_id).state is expected
        assert n_events(store) == events_before + 1
    else:
        with pytest.raises(expected):
            run()
        assert store.get_proposal(MERCHANT_A, before.proposal_id) == before
        assert n_events(store) == events_before


@pytest.mark.parametrize("state", ALL_STATES)
def test_ac3_approve_from_each_state(env: Env, state: ProposalState) -> None:
    store = env.store()
    before = make_state(store, state)
    assert_outcome(
        store,
        before,
        APPROVE_RESULT[state],
        lambda: store.decide(MERCHANT_A, before.proposal_id, SECOND_A, Decision.APPROVE),
    )


@pytest.mark.parametrize("state", ALL_STATES)
def test_ac3_reject_from_each_state(env: Env, state: ProposalState) -> None:
    store = env.store()
    before = make_state(store, state)
    assert_outcome(
        store,
        before,
        REJECT_RESULT[state],
        lambda: store.decide(
            MERCHANT_A, before.proposal_id, SECOND_A, Decision.REJECT, "Reason given"
        ),
    )


@pytest.mark.parametrize("state", ALL_STATES)
def test_ac3_supersede_with_a_changed_hash_from_each_state(env: Env, state: ProposalState) -> None:
    store = env.store()
    before = make_state(store, state)
    changed = "f" * 64
    assert_outcome(
        store,
        before,
        SUPERSEDE_RESULT[state],
        lambda: store.supersede_if_changed(MERCHANT_A, before.proposal_id, changed, SYSTEM),
    )


def test_ac3_a_waiting_proposal_moves_only_through_a_determination(env: Env) -> None:
    store = env.store()
    waiting = make_state(store, S.NEEDS_DETERMINATION, subject="F-DET")
    released = store.record_determination(
        MERCHANT_A, "F-DET", "Which link holds?", DeterminationAnswer.ACCEPT_RULES, "ok", OWNER_A
    )
    assert released.subject_id == "F-DET"
    assert store.get_proposal(MERCHANT_A, waiting.proposal_id).state is S.PROPOSED


# --- supersede ----------------------------------------------------------------------------------


@pytest.mark.parametrize("state", [S.PROPOSED, S.AWAITING_SECOND, S.APPROVED, S.EXPORTED])
def test_ac3_supersede_with_the_same_hash_changes_nothing(env: Env, state: ProposalState) -> None:
    store = env.store()
    before = make_state(store, state)
    events = n_events(store)
    result = store.supersede_if_changed(
        MERCHANT_A, before.proposal_id, before.finding_snapshot_hash, SYSTEM
    )
    assert result == before
    assert store.get_proposal(MERCHANT_A, before.proposal_id) == before
    assert n_events(store) == events


@pytest.mark.parametrize("state", [S.PROPOSED, S.AWAITING_SECOND])
def test_ac3_supersede_writes_an_event_with_both_hashes(env: Env, state: ProposalState) -> None:
    store = env.store()
    before = make_state(store, state)
    changed = "a" * 64
    result = store.supersede_if_changed(MERCHANT_A, before.proposal_id, changed, SYSTEM)
    assert result.state is S.SUPERSEDED
    event = store.audit_events(MERCHANT_A)[-1]
    assert event.event_type is AuditEventType.PROPOSAL_SUPERSEDED
    text = str(event.payload)
    assert before.finding_snapshot_hash in text
    assert changed in text


# --- stale finding ------------------------------------------------------------------------------


@pytest.mark.parametrize("decision", [Decision.APPROVE, Decision.REJECT])
def test_ac3_a_stale_snapshot_hash_refuses_the_decision_and_changes_nothing(
    env: Env, decision: Decision
) -> None:
    store = env.store()
    before = make_state(store, S.PROPOSED)
    events = n_events(store)
    with pytest.raises(StaleFinding) as raised:
        store.decide(
            MERCHANT_A,
            before.proposal_id,
            OWNER_A,
            decision,
            "Because",
            current_snapshot_hash="e" * 64,
        )
    assert raised.value.code == "STALE_FINDING"
    assert store.get_proposal(MERCHANT_A, before.proposal_id) == before
    assert n_events(store) == events


def test_ac3_a_matching_snapshot_hash_lets_the_decision_through(env: Env) -> None:
    store = env.store()
    before = make_state(store, S.PROPOSED)
    approved = store.decide(
        MERCHANT_A,
        before.proposal_id,
        OWNER_A,
        Decision.APPROVE,
        current_snapshot_hash=before.finding_snapshot_hash,
    )
    assert approved.state is S.APPROVED


def test_ac3_after_a_stale_refusal_the_proposal_can_be_superseded(env: Env) -> None:
    store = env.store()
    before = make_state(store, S.PROPOSED)
    new_hash = "d" * 64
    with pytest.raises(StaleFinding):
        store.decide(
            MERCHANT_A,
            before.proposal_id,
            OWNER_A,
            Decision.APPROVE,
            current_snapshot_hash=new_hash,
        )
    result = store.supersede_if_changed(MERCHANT_A, before.proposal_id, new_hash, SYSTEM)
    assert result.state is S.SUPERSEDED
