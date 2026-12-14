"""AC-5: who may decide, determine, consent and export, and what a refusal leaves behind."""

from collections.abc import Callable
from dataclasses import dataclass

import pytest

from mra.workflow import (
    Actor,
    AuditEventType,
    ConsentDecision,
    ConsentPurpose,
    Decision,
    DeterminationAnswer,
    ProposalState,
    RoleNotAllowed,
    SubjectType,
    WorkflowStore,
)
from tests.workflow.conftest import Env
from tests.workflow.support import (
    ACCOUNTANT_A,
    ACCOUNTANT_NO_MERCHANT,
    AGENT,
    AGENT_B,
    AGENT_WITH_ROLE,
    BANK,
    BANK_WITH_MERCHANT,
    MERCHANT_A,
    NO_ROLE_USER,
    OWNER_A,
    OWNER_B,
    OWNER_NO_MERCHANT,
    SECOND_A,
    SECOND_NO_MERCHANT,
    SYSTEM,
    SYSTEM_B,
    SYSTEM_WITH_ROLE,
    make_state,
    n_events,
    new_proposal,
)

S = ProposalState

ACTORS: dict[str, Actor] = {
    "owner": OWNER_A,
    "accountant": ACCOUNTANT_A,
    "second_approver": SECOND_A,
    "bank_staff": BANK,
    "agent": AGENT,
    "system": SYSTEM,
    "other_merchant_owner": OWNER_B,
    "agent_carrying_owner_role": AGENT_WITH_ROLE,
    "system_carrying_owner_role": SYSTEM_WITH_ROLE,
    "bank_staff_carrying_the_merchant_id": BANK_WITH_MERCHANT,
    "agent_bound_to_another_merchant": AGENT_B,
    "system_bound_to_another_merchant": SYSTEM_B,
    "owner_without_a_merchant": OWNER_NO_MERCHANT,
    "accountant_without_a_merchant": ACCOUNTANT_NO_MERCHANT,
    "second_approver_without_a_merchant": SECOND_NO_MERCHANT,
}


@dataclass
class Scenario:
    """One operation ready to be tried by an actor, and a probe of everything it could change."""

    act: Callable[[Actor], object]
    probe: Callable[[], object]
    subject_type: SubjectType
    subject_id: str


def decide_scenario(store: WorkflowStore, decision: Decision) -> Scenario:
    proposal = make_state(store, S.PROPOSED)
    pid = proposal.proposal_id
    return Scenario(
        act=lambda actor: store.decide(MERCHANT_A, pid, actor, decision, "A stated reason"),
        probe=lambda: store.get_proposal(MERCHANT_A, pid),
        subject_type=SubjectType.PROPOSAL,
        subject_id=pid,
    )


def determination_scenario(store: WorkflowStore) -> Scenario:
    waiting = make_state(store, S.NEEDS_DETERMINATION, subject="F-ROLE")
    return Scenario(
        act=lambda actor: store.record_determination(
            MERCHANT_A,
            "F-ROLE",
            "Which link holds?",
            DeterminationAnswer.ACCEPT_OMS_LINK,
            "n",
            actor,
        ),
        probe=lambda: (
            store.get_determination(MERCHANT_A, "F-ROLE"),
            store.get_proposal(MERCHANT_A, waiting.proposal_id),
        ),
        subject_type=SubjectType.FINDING,
        subject_id="F-ROLE",
    )


def consent_scenario(store: WorkflowStore) -> Scenario:
    purpose = ConsentPurpose.BANK_ADVISORY
    return Scenario(
        act=lambda actor: store.record_consent(
            MERCHANT_A, purpose, ConsentDecision.GRANT, "v1", actor
        ),
        probe=lambda: (store.consent_status(MERCHANT_A, purpose), store.list_consents(MERCHANT_A)),
        subject_type=SubjectType.CONSENT,
        subject_id=purpose.value,
    )


def export_scenario(store: WorkflowStore) -> Scenario:
    approved = make_state(store, S.APPROVED)
    pid = approved.proposal_id
    return Scenario(
        act=lambda actor: store.export(MERCHANT_A, pid, actor),
        probe=lambda: store.get_proposal(MERCHANT_A, pid),
        subject_type=SubjectType.PROPOSAL,
        subject_id=pid,
    )


def build(store: WorkflowStore, operation: str) -> Scenario:
    if operation == "approve":
        return decide_scenario(store, Decision.APPROVE)
    if operation == "reject":
        return decide_scenario(store, Decision.REJECT)
    if operation == "determination":
        return determination_scenario(store)
    if operation == "consent":
        return consent_scenario(store)
    assert operation == "export"
    return export_scenario(store)


DECIDERS = {"owner", "accountant", "second_approver"}
DETERMINERS = {"owner", "accountant"}
CONSENTERS = {"owner"}
EXPORTERS = {"owner", "accountant", "second_approver"}

ALLOWED: dict[str, set[str]] = {
    "approve": DECIDERS,
    "reject": DECIDERS,
    "determination": DETERMINERS,
    "consent": CONSENTERS,
    "export": EXPORTERS,
}

TABLE = [(op, who) for op in ALLOWED for who in ACTORS]


@pytest.mark.parametrize(("operation", "who"), TABLE, ids=[f"{o}-{w}" for o, w in TABLE])
def test_ac5_role_table(env: Env, operation: str, who: str) -> None:
    store = env.store()
    scenario = build(store, operation)
    actor = ACTORS[who]
    before = scenario.probe()
    events_before = n_events(store)

    if who in ALLOWED[operation]:
        scenario.act(actor)
        assert scenario.probe() != before
        assert n_events(store) == events_before + 1
        assert store.audit_events(MERCHANT_A)[-1].event_type is not AuditEventType.ACCESS_DENIED
        return

    with pytest.raises(RoleNotAllowed) as raised:
        scenario.act(actor)
    assert raised.value.code == "ROLE_NOT_ALLOWED"
    assert scenario.probe() == before

    events = store.audit_events(MERCHANT_A)
    assert len(events) == events_before + 1
    denied = events[-1]
    assert denied.event_type is AuditEventType.ACCESS_DENIED
    assert denied.actor_kind is actor.kind
    assert denied.actor_id == actor.actor_id
    assert denied.actor_display_name == actor.display_name
    assert denied.actor_role == actor.role
    assert denied.merchant_id == MERCHANT_A
    assert store.verify_chain().ok


@pytest.mark.parametrize(
    "who", ["bank_staff", "agent", "system", "other_merchant_owner", "agent_carrying_owner_role"]
)
def test_ac5_a_refused_decision_names_the_proposal_as_its_subject(env: Env, who: str) -> None:
    store = env.store()
    scenario = build(store, "approve")
    with pytest.raises(RoleNotAllowed):
        scenario.act(ACTORS[who])
    denied = store.audit_events(MERCHANT_A)[-1]
    assert denied.subject_type is scenario.subject_type
    assert denied.subject_id == scenario.subject_id


def test_ac5_the_role_is_checked_before_the_proposal_is_looked_up(env: Env) -> None:
    store = env.store()
    with pytest.raises(RoleNotAllowed):
        store.decide(MERCHANT_A, "no-such-proposal", BANK, Decision.APPROVE)
    denied = store.audit_events(MERCHANT_A)[-1]
    assert denied.event_type is AuditEventType.ACCESS_DENIED
    assert denied.actor_id == BANK.actor_id


def test_ac5_each_refusal_writes_exactly_one_event(env: Env) -> None:
    store = env.store()
    scenario = build(store, "approve")
    before = n_events(store)
    for attempt in range(1, 4):
        with pytest.raises(RoleNotAllowed):
            scenario.act(AGENT)
        assert n_events(store) == before + attempt


# --- who may create and supersede a proposal ----------------------------------------------------

MAY_CREATE = {
    "agent": AGENT,
    "system": SYSTEM,
    "owner": OWNER_A,
    "accountant": ACCOUNTANT_A,
    "second_approver": SECOND_A,
}
MAY_NOT_CREATE = {
    "agent_bound_to_another_merchant": AGENT_B,
    "system_bound_to_another_merchant": SYSTEM_B,
    "owner_without_a_merchant": OWNER_NO_MERCHANT,
    "accountant_without_a_merchant": ACCOUNTANT_NO_MERCHANT,
    "bank_staff": BANK,
    "other_merchant_owner": OWNER_B,
    "user_without_a_role": NO_ROLE_USER,
    "bank_staff_carrying_the_merchant_id": BANK_WITH_MERCHANT,
}


def assert_denied(store: WorkflowStore, events_before: int, actor: Actor) -> None:
    events = store.audit_events(MERCHANT_A)
    assert len(events) == events_before + 1
    assert events[-1].event_type is AuditEventType.ACCESS_DENIED
    assert events[-1].actor_id == actor.actor_id
    assert events[-1].merchant_id == MERCHANT_A


@pytest.mark.parametrize("who", list(MAY_CREATE))
def test_ac5_these_actors_may_create_a_proposal(env: Env, who: str) -> None:
    store = env.store()
    created = store.create_proposal(MERCHANT_A, new_proposal(), MAY_CREATE[who])
    assert created.state is S.PROPOSED


@pytest.mark.parametrize("who", list(MAY_NOT_CREATE))
def test_ac5_these_actors_may_not_create_a_proposal(env: Env, who: str) -> None:
    store = env.store()
    actor = MAY_NOT_CREATE[who]
    with pytest.raises(RoleNotAllowed) as raised:
        store.create_proposal(MERCHANT_A, new_proposal(), actor)
    assert raised.value.code == "ROLE_NOT_ALLOWED"
    assert store.list_proposals(MERCHANT_A) == ()
    assert_denied(store, 0, actor)


@pytest.mark.parametrize("who", list(MAY_CREATE))
def test_ac5_these_actors_may_supersede_a_proposal(env: Env, who: str) -> None:
    store = env.store()
    proposal = make_state(store, S.AWAITING_SECOND)
    result = store.supersede_if_changed(MERCHANT_A, proposal.proposal_id, "9" * 64, MAY_CREATE[who])
    assert result.state is S.SUPERSEDED


@pytest.mark.parametrize("who", list(MAY_NOT_CREATE))
def test_ac5_these_actors_may_not_supersede_a_proposal(env: Env, who: str) -> None:
    store = env.store()
    proposal = make_state(store, S.AWAITING_SECOND)
    actor = MAY_NOT_CREATE[who]
    events = n_events(store)
    with pytest.raises(RoleNotAllowed):
        store.supersede_if_changed(MERCHANT_A, proposal.proposal_id, "9" * 64, actor)
    assert store.get_proposal(MERCHANT_A, proposal.proposal_id) == proposal
    assert_denied(store, events, actor)


# --- append_event follows the same actor rule ---------------------------------------------------


@pytest.mark.parametrize("who", list(MAY_CREATE))
def test_ac5_these_actors_may_append_an_event(env: Env, who: str) -> None:
    store = env.store()
    written = store.append_event(
        MERCHANT_A,
        MAY_CREATE[who],
        AuditEventType.CHECK_REPORTED,
        SubjectType.INVESTIGATION,
        "INV-T-9",
        {"ok": True},
    )
    assert written.actor_id == MAY_CREATE[who].actor_id
    assert n_events(store) == 1


@pytest.mark.parametrize("who", list(MAY_NOT_CREATE))
def test_ac5_these_actors_may_not_append_an_event(env: Env, who: str) -> None:
    store = env.store()
    actor = MAY_NOT_CREATE[who]
    with pytest.raises(RoleNotAllowed) as raised:
        store.append_event(
            MERCHANT_A,
            actor,
            AuditEventType.CHECK_REPORTED,
            SubjectType.INVESTIGATION,
            "INV-T-9",
            {"ok": True},
        )
    assert raised.value.code == "ROLE_NOT_ALLOWED"
    events = store.audit_events(MERCHANT_A)
    assert len(events) == 1
    assert events[0].event_type is AuditEventType.ACCESS_DENIED
    assert events[0].actor_id == actor.actor_id
    assert events[0].subject_type is SubjectType.INVESTIGATION
    assert events[0].subject_id == "INV-T-9"


def test_ac8_a_refused_creation_names_the_first_finding_as_the_subject_of_the_denial(
    env: Env,
) -> None:
    store = env.store()
    with pytest.raises(RoleNotAllowed):
        store.create_proposal(MERCHANT_A, new_proposal(finding_ids=("F-FIRST", "F-SECOND")), BANK)
    denied = store.audit_events(MERCHANT_A)[-1]
    assert denied.event_type is AuditEventType.ACCESS_DENIED
    assert denied.subject_type is SubjectType.FINDING
    assert denied.subject_id == "F-FIRST"
