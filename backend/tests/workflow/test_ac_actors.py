"""AC-4 and AC-5: an actor is a named person (or the agent, or the system), and ids are exact."""

from collections.abc import Callable
from typing import Any, cast

import pytest

from mra.workflow import (
    Actor,
    ActorKind,
    ConsentDecision,
    ConsentPurpose,
    Decision,
    DeterminationAnswer,
    InvalidInput,
    ProposalState,
    Role,
    WorkflowStore,
)
from tests.workflow.conftest import Env
from tests.workflow.support import (
    AGENT,
    MERCHANT_A,
    OWNER_A,
    SYSTEM,
    make_state,
    n_events,
    new_proposal,
)

S = ProposalState


def build(**changes: Any) -> Actor:
    fields: dict[str, Any] = {
        "kind": ActorKind.USER,
        "actor_id": "U-X",
        "display_name": "Person X",
        "role": Role.MERCHANT_OWNER,
        "merchant_id": MERCHANT_A,
    }
    fields.update(changes)
    return Actor(**fields)


# --- the actor itself ---------------------------------------------------------------------------


def test_ac4_a_well_formed_actor_can_be_built() -> None:
    actor = build()
    assert actor.actor_id == "U-X"
    assert build(role=None, merchant_id=None, kind=ActorKind.SYSTEM).merchant_id is None


@pytest.mark.parametrize("field", ["actor_id", "display_name"])
@pytest.mark.parametrize("value", ["", " ", "   ", " U-X", "U-X ", "\tU-X", "U-X\n"])
def test_ac4_a_blank_or_space_padded_id_or_name_cannot_be_built(field: str, value: str) -> None:
    with pytest.raises(InvalidInput):
        build(**{field: value})


@pytest.mark.parametrize("value", ["", " ", " M-TEST-A", "M-TEST-A "])
def test_ac4_a_blank_or_space_padded_merchant_id_cannot_be_built(value: str) -> None:
    with pytest.raises(InvalidInput):
        build(merchant_id=value)


def test_ac4_one_person_cannot_become_two_by_padding_the_id() -> None:
    build(actor_id="U-X")
    with pytest.raises(InvalidInput):
        build(actor_id="U-X ")


def test_ac4_ids_are_exact_and_not_case_folded() -> None:
    assert build(actor_id="U-X").actor_id != build(actor_id="u-x").actor_id


def test_ac5_a_role_or_kind_given_as_its_value_is_converted() -> None:
    actor = build(kind="USER", role="MERCHANT_OWNER")
    assert actor.kind is ActorKind.USER
    assert actor.role is Role.MERCHANT_OWNER


@pytest.mark.parametrize("role", ["BOSS", "merchant_owner", 7, ""])
def test_ac5_an_unknown_role_is_refused(role: object) -> None:
    with pytest.raises(InvalidInput):
        build(role=role)


@pytest.mark.parametrize("kind", ["ROBOT", "user", None, 3])
def test_ac5_an_unknown_kind_is_refused(kind: object) -> None:
    with pytest.raises(InvalidInput):
        build(kind=kind)


def test_ac5_an_actor_built_from_values_can_decide(env: Env) -> None:
    store = env.store()
    proposal = make_state(store, S.PROPOSED)
    actor = build(kind="USER", role="MERCHANT_ACCOUNTANT", actor_id="U-ACC-X")
    approved = store.decide(MERCHANT_A, proposal.proposal_id, actor, Decision.APPROVE)
    assert approved.state is S.APPROVED


# --- the merchant id and the other ids on every store method -----------------------------------

BAD_MERCHANT_IDS: list[str | None] = ["", " ", " M-TEST-A", "M-TEST-A ", None]


def operations(store: WorkflowStore) -> dict[str, Callable[[Any], object]]:
    """Every method that takes a merchant id, each called with the id under test."""
    return {
        "create_proposal": lambda m: store.create_proposal(m, new_proposal(), SYSTEM),
        "get_proposal": lambda m: store.get_proposal(m, "P-1"),
        "list_proposals": lambda m: store.list_proposals(m),
        "decide": lambda m: store.decide(m, "P-1", OWNER_A, Decision.APPROVE),
        "export": lambda m: store.export(m, "P-1", OWNER_A),
        "supersede_if_changed": lambda m: store.supersede_if_changed(m, "P-1", "a" * 64, SYSTEM),
        "record_determination": lambda m: store.record_determination(
            m, "F-1", "q", DeterminationAnswer.ACCEPT_RULES, "n", OWNER_A
        ),
        "get_determination": lambda m: store.get_determination(m, "F-1"),
        "record_consent": lambda m: store.record_consent(
            m, ConsentPurpose.BANK_ADVISORY, ConsentDecision.GRANT, "v1", OWNER_A
        ),
        "consent_status": lambda m: store.consent_status(m, ConsentPurpose.BANK_ADVISORY),
        "list_consents": lambda m: store.list_consents(m),
        "has_active_consent": lambda m: store.has_active_consent(m, ConsentPurpose.BANK_ADVISORY),
        "audit_events": lambda m: store.audit_events(m),
    }


OPERATION_NAMES = [
    "create_proposal",
    "get_proposal",
    "list_proposals",
    "decide",
    "export",
    "supersede_if_changed",
    "record_determination",
    "get_determination",
    "record_consent",
    "consent_status",
    "list_consents",
    "has_active_consent",
    "audit_events",
]


@pytest.mark.parametrize("name", OPERATION_NAMES)
@pytest.mark.parametrize("merchant_id", BAD_MERCHANT_IDS, ids=repr)
def test_ac9_a_bad_merchant_id_is_invalid_input_and_writes_no_event(
    env: Env, name: str, merchant_id: str | None
) -> None:
    store = env.store()
    with pytest.raises(InvalidInput):
        operations(store)[name](cast(str, merchant_id))
    assert store.verify_chain().events_checked == 0


@pytest.mark.parametrize("name", ["get_proposal", "decide", "export", "supersede_if_changed"])
def test_ac9_an_empty_proposal_id_is_invalid_input(env: Env, name: str) -> None:
    store = env.store()
    calls: dict[str, Callable[[], object]] = {
        "get_proposal": lambda: store.get_proposal(MERCHANT_A, ""),
        "decide": lambda: store.decide(MERCHANT_A, "", OWNER_A, Decision.APPROVE),
        "export": lambda: store.export(MERCHANT_A, "", OWNER_A),
        "supersede_if_changed": lambda: store.supersede_if_changed(
            MERCHANT_A, "", "a" * 64, SYSTEM
        ),
    }
    with pytest.raises(InvalidInput):
        calls[name]()
    assert store.verify_chain().events_checked == 0


def test_ac9_an_empty_subject_id_is_invalid_input(env: Env) -> None:
    store = env.store()
    with pytest.raises(InvalidInput):
        store.record_determination(
            MERCHANT_A, "", "q", DeterminationAnswer.ACCEPT_RULES, "n", OWNER_A
        )
    with pytest.raises(InvalidInput):
        store.get_determination(MERCHANT_A, "")
    assert store.verify_chain().events_checked == 0


def test_ac3_an_empty_snapshot_hash_does_not_supersede(env: Env) -> None:
    store = env.store()
    proposal = make_state(store, S.PROPOSED)
    events = n_events(store)
    with pytest.raises(InvalidInput):
        store.supersede_if_changed(MERCHANT_A, proposal.proposal_id, "", SYSTEM)
    assert store.get_proposal(MERCHANT_A, proposal.proposal_id) == proposal
    assert n_events(store) == events


def test_ac4_agent_and_system_actors_can_still_be_built() -> None:
    assert AGENT.kind is ActorKind.AGENT
    assert SYSTEM.kind is ActorKind.SYSTEM
