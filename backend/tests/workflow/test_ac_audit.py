"""AC-8: the audit trail, its hash chain, its triggers and tamper detection."""

import sqlite3
from dataclasses import replace

import pytest

from mra.workflow import (
    ActorKind,
    AuditEvent,
    AuditEventType,
    ConsentDecision,
    ConsentPurpose,
    Decision,
    DeterminationAnswer,
    InvalidInput,
    InvalidState,
    ProposalState,
    Role,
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
    SYSTEM,
    drop_all_triggers,
    event_hash,
    make_state,
    mislinked_proposal,
    n_events,
    new_proposal,
    raw_connect,
    raw_insert_approval,
    workflow_attr,
)

S = ProposalState


def only_new_event(store: WorkflowStore, before: int) -> AuditEvent:
    events = store.audit_events(MERCHANT_A)
    assert len(events) == before + 1
    assert events[-1].sequence == before + 1  # one merchant in the file: sequences run 1, 2, 3
    return events[-1]


def test_ac8_create_proposal_writes_one_event(env: Env) -> None:
    store = env.store()
    created = store.create_proposal(MERCHANT_A, new_proposal(), AGENT)
    event = only_new_event(store, 0)
    assert event.event_type is AuditEventType.PROPOSAL_CREATED
    assert event.actor_kind is ActorKind.AGENT
    assert event.actor_id == AGENT.actor_id
    assert event.actor_display_name == "Review Agent"
    assert event.actor_role is None
    assert event.merchant_id == MERCHANT_A
    assert event.subject_type is SubjectType.PROPOSAL
    assert event.subject_id == created.proposal_id
    assert event.occurred_at == env.clock.now
    assert event.previous_hash is None


def test_ac8_approval_writes_one_event_with_the_actor_as_it_was(env: Env) -> None:
    store = env.store()
    proposal = make_state(store, S.PROPOSED)
    before = n_events(store)
    store.decide(MERCHANT_A, proposal.proposal_id, OWNER_A, Decision.APPROVE)
    event = only_new_event(store, before)
    assert event.event_type is AuditEventType.APPROVAL_GRANTED
    assert event.actor_kind is ActorKind.USER
    assert event.actor_id == OWNER_A.actor_id
    assert event.actor_display_name == "Owner A"
    assert event.actor_role is Role.MERCHANT_OWNER
    assert event.merchant_id == MERCHANT_A
    assert event.subject_type is SubjectType.PROPOSAL
    assert event.subject_id == proposal.proposal_id


def test_ac8_approval_payload_carries_the_rule_and_the_new_state(env: Env) -> None:
    store = env.store()
    proposal = make_state(store, S.PROPOSED, approvals_required=2)
    store.decide(MERCHANT_A, proposal.proposal_id, OWNER_A, Decision.APPROVE)
    payload_text = str(store.audit_events(MERCHANT_A)[-1].payload)
    assert "AWAITING_SECOND" in payload_text
    assert proposal.approval_rule_text in payload_text
    assert proposal.approval_rule.value in payload_text
    assert str(proposal.action_amount_vnd) in payload_text


def test_ac8_rejection_writes_one_event_with_the_reason(env: Env) -> None:
    store = env.store()
    proposal = make_state(store, S.PROPOSED)
    before = n_events(store)
    store.decide(MERCHANT_A, proposal.proposal_id, ACCOUNTANT_A, Decision.REJECT, "Wrong amount")
    event = only_new_event(store, before)
    assert event.event_type is AuditEventType.APPROVAL_REJECTED
    assert event.actor_id == ACCOUNTANT_A.actor_id
    assert event.actor_role is Role.MERCHANT_ACCOUNTANT
    assert "Wrong amount" in str(event.payload)


def test_ac8_supersede_writes_one_event_by_the_system(env: Env) -> None:
    store = env.store()
    proposal = make_state(store, S.PROPOSED)
    before = n_events(store)
    store.supersede_if_changed(MERCHANT_A, proposal.proposal_id, "b" * 64, SYSTEM)
    event = only_new_event(store, before)
    assert event.event_type is AuditEventType.PROPOSAL_SUPERSEDED
    assert event.actor_kind is ActorKind.SYSTEM
    assert event.actor_role is None
    assert event.subject_id == proposal.proposal_id


def test_ac8_export_writes_one_event(env: Env) -> None:
    store = env.store()
    proposal = make_state(store, S.APPROVED)
    before = n_events(store)
    store.export(MERCHANT_A, proposal.proposal_id, ACCOUNTANT_A)
    event = only_new_event(store, before)
    assert event.event_type is AuditEventType.PROPOSAL_EXPORTED
    assert event.actor_id == ACCOUNTANT_A.actor_id
    assert event.subject_type is SubjectType.PROPOSAL
    assert event.subject_id == proposal.proposal_id


def test_ac8_determination_writes_one_event_about_the_finding(env: Env) -> None:
    store = env.store()
    store.create_proposal(MERCHANT_A, mislinked_proposal("F-AUD"), AGENT)
    before = n_events(store)
    store.record_determination(
        MERCHANT_A, "F-AUD", "q", DeterminationAnswer.ACCEPT_GATEWAY_LINK, "n", OWNER_A
    )
    event = only_new_event(store, before)
    assert event.event_type is AuditEventType.DETERMINATION_RECORDED
    assert event.subject_type is SubjectType.FINDING
    assert event.subject_id == "F-AUD"
    assert event.actor_id == OWNER_A.actor_id


def test_ac8_consent_writes_one_event(env: Env) -> None:
    store = env.store()
    store.record_consent(
        MERCHANT_A, ConsentPurpose.BANK_ADVISORY, ConsentDecision.GRANT, "v1", OWNER_A
    )
    event = only_new_event(store, 0)
    assert event.event_type is AuditEventType.CONSENT_GRANTED
    assert event.subject_type is SubjectType.CONSENT
    assert event.subject_id == "BANK_ADVISORY"


def test_ac8_append_event_writes_one_event_with_the_payload_it_is_given(env: Env) -> None:
    store = env.store()
    written = store.append_event(
        MERCHANT_A,
        AGENT,
        AuditEventType.INVESTIGATION_COMPLETED,
        SubjectType.INVESTIGATION,
        "INV-T-1",
        {"steps": 3, "label": "chênh lệch"},
    )
    event = only_new_event(store, 0)
    assert event == written
    assert event.payload == {"steps": 3, "label": "chênh lệch"}
    assert event.subject_id == "INV-T-1"
    assert store.verify_chain().ok


# --- the chain ----------------------------------------------------------------------------------


def busy_trail(env: Env) -> WorkflowStore:
    """A trail with several kinds of event, from several actors, at several times."""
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


def test_ac8_sequences_run_one_two_three_without_gaps(env: Env) -> None:
    store = busy_trail(env)
    events = store.audit_events(MERCHANT_A)
    assert len(events) == 7
    assert [e.sequence for e in events] == list(range(1, len(events) + 1))


def test_ac8_every_hash_matches_an_independent_recomputation(env: Env) -> None:
    store = busy_trail(env)
    for event in store.audit_events(MERCHANT_A):
        assert event.hash == event_hash(event), f"sequence {event.sequence}"


def test_ac8_each_event_links_to_the_hash_of_the_one_before(env: Env) -> None:
    store = busy_trail(env)
    events = store.audit_events(MERCHANT_A)
    assert events[0].previous_hash is None
    for earlier, later in zip(events, events[1:], strict=False):
        assert later.previous_hash == earlier.hash


def test_ac8_a_good_chain_verifies(env: Env) -> None:
    store = busy_trail(env)
    report = store.verify_chain()
    assert report.ok is True
    assert report.events_checked == len(store.audit_events(MERCHANT_A))
    assert report.first_bad_sequence is None
    assert report.reason is None


def test_ac8_an_empty_trail_verifies(env: Env) -> None:
    report = env.store().verify_chain()
    assert report.ok is True
    assert report.events_checked == 0


def test_ac8_the_trail_of_one_subject_reads_in_order(env: Env) -> None:
    store = env.store()
    first = make_state(store, S.PROPOSED, subject="F-TR-1", approvals_required=2)
    other = make_state(store, S.PROPOSED, subject="F-TR-2")
    store.decide(MERCHANT_A, first.proposal_id, OWNER_A, Decision.APPROVE)
    store.decide(MERCHANT_A, other.proposal_id, OWNER_A, Decision.APPROVE)
    store.decide(MERCHANT_A, first.proposal_id, ACCOUNTANT_A, Decision.APPROVE)
    store.export(MERCHANT_A, first.proposal_id, OWNER_A)

    trail = store.audit_events(MERCHANT_A, SubjectType.PROPOSAL, first.proposal_id)
    assert [e.event_type for e in trail] == [
        AuditEventType.PROPOSAL_CREATED,
        AuditEventType.APPROVAL_GRANTED,
        AuditEventType.APPROVAL_GRANTED,
        AuditEventType.PROPOSAL_EXPORTED,
    ]
    assert [e.sequence for e in trail] == sorted(e.sequence for e in trail)
    assert {e.subject_id for e in trail} == {first.proposal_id}


# --- the triggers -------------------------------------------------------------------------------


def test_ac8_update_of_an_event_is_refused(env: Env) -> None:
    store = busy_trail(env)
    before = store.audit_events(MERCHANT_A)
    conn = raw_connect(env.path)
    try:
        with pytest.raises(sqlite3.DatabaseError):
            conn.execute("UPDATE audit_events SET payload = '{}' WHERE sequence = 1")
        with pytest.raises(sqlite3.DatabaseError):
            conn.execute("UPDATE audit_events SET actor_display_name = 'Someone Else'")
    finally:
        conn.close()
    assert store.audit_events(MERCHANT_A) == before
    assert store.verify_chain().ok


def test_ac8_delete_of_an_event_is_refused(env: Env) -> None:
    store = busy_trail(env)
    before = store.audit_events(MERCHANT_A)
    conn = raw_connect(env.path)
    try:
        with pytest.raises(sqlite3.DatabaseError):
            conn.execute("DELETE FROM audit_events WHERE sequence = 2")
        with pytest.raises(sqlite3.DatabaseError):
            conn.execute("DELETE FROM audit_events")
    finally:
        conn.close()
    assert store.audit_events(MERCHANT_A) == before


# --- tampering is caught ------------------------------------------------------------------------


def test_ac8_a_changed_payload_is_caught_at_its_sequence(env: Env) -> None:
    store = busy_trail(env)
    drop_all_triggers(env.path)
    conn = raw_connect(env.path)
    try:
        conn.execute("UPDATE audit_events SET payload = '{\"tampered\":true}' WHERE sequence = 3")
    finally:
        conn.close()
    report = store.verify_chain()
    assert report.ok is False
    assert report.first_bad_sequence == 3
    assert report.reason


def test_ac8_a_changed_actor_is_caught(env: Env) -> None:
    store = busy_trail(env)
    drop_all_triggers(env.path)
    conn = raw_connect(env.path)
    try:
        conn.execute("UPDATE audit_events SET actor_id = 'U-FORGED' WHERE sequence = 2")
    finally:
        conn.close()
    report = store.verify_chain()
    assert report.ok is False
    assert report.first_bad_sequence == 2


def test_ac8_a_deleted_middle_event_is_caught(env: Env) -> None:
    store = busy_trail(env)
    drop_all_triggers(env.path)
    conn = raw_connect(env.path)
    try:
        conn.execute("DELETE FROM audit_events WHERE sequence = 3")
    finally:
        conn.close()
    report = store.verify_chain()
    assert report.ok is False
    assert report.first_bad_sequence in (3, 4)
    assert report.reason


# --- atomic with the change ---------------------------------------------------------------------


def test_ac8_a_refused_decision_leaves_neither_a_change_nor_an_event(env: Env) -> None:
    store = env.store()
    awaiting = make_state(store, S.AWAITING_SECOND)
    events = store.audit_events(MERCHANT_A)
    with pytest.raises(SecondApproverMustDiffer):
        store.decide(MERCHANT_A, awaiting.proposal_id, OWNER_A, Decision.REJECT, "Changed my mind")
    assert store.get_proposal(MERCHANT_A, awaiting.proposal_id) == awaiting
    assert store.audit_events(MERCHANT_A) == events
    assert store.verify_chain().ok


def test_ac8_a_refused_creation_leaves_neither_a_proposal_nor_an_event(env: Env) -> None:
    store = env.store()
    with pytest.raises(InvalidInput):
        store.create_proposal(MERCHANT_A, new_proposal(approvals_required=5), AGENT)
    assert store.list_proposals(MERCHANT_A) == ()
    assert store.verify_chain().events_checked == 0


def test_ac8_a_forged_event_with_a_valid_own_hash_breaks_the_link_to_the_next(env: Env) -> None:
    """Changing an event and recomputing its own hash still leaves the next event pointing at
    the old hash, so the chain is reported broken at the next sequence."""
    store = busy_trail(env)
    original = store.audit_events(MERCHANT_A)[1]
    forged = replace(original, actor_id="U-FORGED")
    drop_all_triggers(env.path)
    conn = raw_connect(env.path)
    try:
        conn.execute(
            "UPDATE audit_events SET actor_id = ?, hash = ? WHERE sequence = ?",
            (forged.actor_id, event_hash(forged), original.sequence),
        )
    finally:
        conn.close()
    stored = store.audit_events(MERCHANT_A)[1]
    assert stored.hash == event_hash(stored)  # the forged event is valid on its own
    report = store.verify_chain()
    assert report.ok is False
    assert report.first_bad_sequence == original.sequence + 1


UNREADABLE_PAYLOADS = {
    "not_json": "not json",
    "nan": '{"a": NaN}',
    "blob": b"\xff\xfe\x00",
    "nested_too_deep": "[" * 100_000 + "]" * 100_000,
}


@pytest.mark.parametrize(
    "payload", list(UNREADABLE_PAYLOADS.values()), ids=list(UNREADABLE_PAYLOADS)
)
def test_ac8_an_unreadable_payload_is_reported_broken_at_its_sequence(
    env: Env, payload: str | bytes
) -> None:
    store = busy_trail(env)
    drop_all_triggers(env.path)
    conn = raw_connect(env.path)
    try:
        conn.execute("UPDATE audit_events SET payload = ? WHERE sequence = 2", (payload,))
    finally:
        conn.close()
    report = store.verify_chain()
    assert report.ok is False
    assert report.first_bad_sequence == 2
    if isinstance(payload, str) and payload.startswith("[" * 10):
        assert report.reason is not None and "32" in report.reason  # the nesting limit is named
    if isinstance(payload, bytes):
        assert report.reason is not None and "not text" in report.reason


# --- append_event takes only the event types meant for investigations, checks and advice -------

APPENDABLE = [
    AuditEventType.INVESTIGATION_COMPLETED,
    AuditEventType.CHECK_REPORTED,
    AuditEventType.AGREEMENT_COMPUTED,
    AuditEventType.RECOMMENDATION_GENERATED,
]


@pytest.mark.parametrize("event_type", APPENDABLE)
def test_ac8_append_event_accepts_the_event_types_for_later_stages(
    env: Env, event_type: AuditEventType
) -> None:
    store = env.store()
    store.append_event(MERCHANT_A, AGENT, event_type, SubjectType.INVESTIGATION, "S-1", {"n": 1})
    assert n_events(store) == 1


@pytest.mark.parametrize(
    "event_type", [t for t in AuditEventType if t not in APPENDABLE], ids=lambda t: t.value
)
def test_ac8_append_event_refuses_every_other_event_type(
    env: Env, event_type: AuditEventType
) -> None:
    store = env.store()
    with pytest.raises(InvalidInput):
        store.append_event(MERCHANT_A, AGENT, event_type, SubjectType.PROPOSAL, "S-1", {})
    assert store.verify_chain().events_checked == 0


# --- the other append-only tables ---------------------------------------------------------------


def seed_rows(env: Env) -> WorkflowStore:
    store = env.store()
    make_state(store, S.AWAITING_SECOND, subject="F-APP-1")
    store.record_determination(
        MERCHANT_A, "F-DET-1", "q", DeterminationAnswer.ACCEPT_RULES, "n", OWNER_A
    )
    for answer in (DeterminationAnswer.DEFER, DeterminationAnswer.ACCEPT_RULES):
        store.record_determination(MERCHANT_A, "F-DET-2", "q", answer, "n", OWNER_A)
    store.record_consent(
        MERCHANT_A, ConsentPurpose.BANK_ADVISORY, ConsentDecision.GRANT, "v1", OWNER_A
    )
    return store


@pytest.mark.parametrize(
    "table",
    [
        "approvals",
        "determinations",
        "determinations_after_deferral",
        "consents",
        "proposal_findings",
    ],
)
def test_ac8_rows_of_the_append_only_tables_cannot_be_updated_or_deleted(
    env: Env, table: str
) -> None:
    seed_rows(env)
    conn = raw_connect(env.path)
    try:
        column = conn.execute(f"PRAGMA table_info({table})").fetchall()[0][1]
        before = conn.execute(f"SELECT * FROM {table}").fetchall()
        assert before
        with pytest.raises(sqlite3.DatabaseError):
            conn.execute(f"UPDATE {table} SET {column} = {column}")
        with pytest.raises(sqlite3.DatabaseError):
            conn.execute(f"DELETE FROM {table}")
        assert conn.execute(f"SELECT * FROM {table}").fetchall() == before
    finally:
        conn.close()


# --- export does not follow a state forged outside the store -------------------------------------


def force_state(env: Env, proposal_id: str, state: str) -> None:
    conn = raw_connect(env.path)
    try:
        conn.execute("UPDATE proposals SET state = ? WHERE proposal_id = ?", (state, proposal_id))
    finally:
        conn.close()


def test_ac3_export_is_refused_when_the_state_was_forced_to_approved_without_approvals(
    env: Env,
) -> None:
    store = env.store()
    proposal = make_state(store, S.PROPOSED)
    force_state(env, proposal.proposal_id, "APPROVED")
    events = n_events(store)
    with pytest.raises(InvalidState):
        store.export(MERCHANT_A, proposal.proposal_id, OWNER_A)
    assert n_events(store) == events


def test_ac3_export_is_refused_when_one_of_two_approvals_is_missing(env: Env) -> None:
    store = env.store()
    proposal = make_state(store, S.AWAITING_SECOND)
    force_state(env, proposal.proposal_id, "APPROVED")
    events = n_events(store)
    with pytest.raises(InvalidState):
        store.export(MERCHANT_A, proposal.proposal_id, OWNER_A)
    assert n_events(store) == events


def test_ac3_export_is_refused_when_the_proposal_was_rejected_and_forced_to_approved(
    env: Env,
) -> None:
    store = env.store()
    proposal = make_state(store, S.REJECTED)
    force_state(env, proposal.proposal_id, "APPROVED")
    with pytest.raises(InvalidState):
        store.export(MERCHANT_A, proposal.proposal_id, OWNER_A)


def test_ac3_export_still_works_when_the_approvals_are_all_there(env: Env) -> None:
    store = env.store()
    proposal = make_state(store, S.AWAITING_SECOND)
    store.decide(MERCHANT_A, proposal.proposal_id, ACCOUNTANT_A, Decision.APPROVE)
    assert store.export(MERCHANT_A, proposal.proposal_id, OWNER_A).state is S.EXPORTED


def test_ac3_export_is_refused_when_a_rejection_row_sits_beside_enough_approvals(env: Env) -> None:
    store = env.store()
    proposal = make_state(store, S.APPROVED)
    raw_insert_approval(env.path, proposal.proposal_id, ACCOUNTANT_A, "REJECT")
    events = n_events(store)
    with pytest.raises(InvalidState):
        store.export(MERCHANT_A, proposal.proposal_id, OWNER_A)
    assert n_events(store) == events


def test_ac3_export_is_refused_when_the_approval_rows_have_no_matching_events_in_the_trail(
    env: Env,
) -> None:
    """A second approval row added outside the store is not backed by the audit trail."""
    store = env.store()
    proposal = make_state(store, S.AWAITING_SECOND)
    raw_insert_approval(env.path, proposal.proposal_id, ACCOUNTANT_A, "APPROVE")
    force_state(env, proposal.proposal_id, "APPROVED")
    events = n_events(store)
    with pytest.raises(InvalidState):
        store.export(MERCHANT_A, proposal.proposal_id, OWNER_A)
    assert n_events(store) == events
    assert store.audit_events(MERCHANT_A)[-1].event_type is not AuditEventType.PROPOSAL_EXPORTED


def test_ac8_a_deleted_middle_event_with_every_later_event_re_linked_is_caught_at_the_gap(
    env: Env,
) -> None:
    store = busy_trail(env)
    events = store.audit_events(MERCHANT_A)
    drop_all_triggers(env.path)
    conn = raw_connect(env.path)
    try:
        conn.execute("DELETE FROM audit_events WHERE sequence = 2")
        previous = events[0].hash
        for event in events[2:]:
            relinked = replace(event, previous_hash=previous)
            previous = event_hash(relinked)
            conn.execute(
                "UPDATE audit_events SET previous_hash = ?, hash = ? WHERE sequence = ?",
                (relinked.previous_hash, previous, event.sequence),
            )
    finally:
        conn.close()
    for later in store.audit_events(MERCHANT_A)[1:]:
        assert later.hash == event_hash(later)  # every remaining event is valid on its own
    report = store.verify_chain()
    assert report.ok is False
    assert report.first_bad_sequence == 3
    assert report.reason is not None and "gap" in report.reason
    from_file = workflow_attr("verify_file")(env.path)
    assert from_file.ok is False
    assert from_file.first_bad_sequence == 3
    assert from_file.reason is not None and "gap" in from_file.reason
