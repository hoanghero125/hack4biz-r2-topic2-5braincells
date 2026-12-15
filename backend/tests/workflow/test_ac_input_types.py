"""AC-2, AC-4 and AC-9: input types are checked, enum values given as text are converted, and
ids carry no hidden characters."""

from collections.abc import Callable
from typing import Any

import pytest

from mra.workflow import (
    Actor,
    ActorKind,
    ApprovalRule,
    AuditEventType,
    ComponentKind,
    ConsentDecision,
    ConsentPurpose,
    Decision,
    DeterminationAnswer,
    InvalidInput,
    ProposalSource,
    ProposalState,
    RecipientKind,
    Role,
    SubjectType,
)
from tests.workflow.conftest import Env
from tests.workflow.support import (
    AGENT,
    MERCHANT_A,
    OWNER_A,
    SYSTEM,
    component,
    make_state,
    n_events,
    new_proposal,
)

S = ProposalState


def refused(build: Callable[[], object]) -> None:
    with pytest.raises(InvalidInput):
        build()


# --- enum values given as text are converted ----------------------------------------------------


def test_ac2_a_decision_given_as_its_value_is_converted(env: Env) -> None:
    store = env.store()
    proposal = make_state(store, S.PROPOSED)
    approved = store.decide(MERCHANT_A, proposal.proposal_id, OWNER_A, "APPROVE")  # type: ignore[arg-type]
    assert approved.state is S.APPROVED
    assert approved.approvals[0].decision is Decision.APPROVE


def test_ac7_consent_values_given_as_text_are_converted(env: Env) -> None:
    store = env.store()
    granted = store.record_consent(
        MERCHANT_A,
        "BANK_ADVISORY",  # type: ignore[arg-type]
        "GRANT",  # type: ignore[arg-type]
        "v1",
        OWNER_A,
    )
    assert granted.purpose is ConsentPurpose.BANK_ADVISORY
    assert store.has_active_consent(MERCHANT_A, ConsentPurpose.BANK_ADVISORY)


def test_ac6_a_determination_answer_given_as_its_value_is_converted(env: Env) -> None:
    store = env.store()
    answer: Any = "ACCEPT_RULES"
    recorded = store.record_determination(MERCHANT_A, "F-T-1", "q", answer, "n", OWNER_A)
    assert recorded.answer is DeterminationAnswer.ACCEPT_RULES


def test_ac2_proposal_and_component_values_given_as_text_are_converted(env: Env) -> None:
    store = env.store()
    new = new_proposal(
        components=(component(kind="CLAIM", recipient_kind="PROVIDER"),),
        approval_rule="SINGLE_APPROVAL",
        source="LIVE",
    )
    created = store.create_proposal(MERCHANT_A, new, SYSTEM)
    assert created.approval_rule is ApprovalRule.SINGLE_APPROVAL
    assert created.source is ProposalSource.LIVE
    assert created.components[0].kind is ComponentKind.CLAIM
    assert created.components[0].recipient_kind is RecipientKind.PROVIDER


def test_ac8_event_type_and_subject_type_given_as_text_are_converted(env: Env) -> None:
    store = env.store()
    written = store.append_event(
        MERCHANT_A,
        AGENT,
        "CHECK_REPORTED",  # type: ignore[arg-type]
        "INVESTIGATION",  # type: ignore[arg-type]
        "INV-T-1",
        {"n": 1},
    )
    assert written.event_type is AuditEventType.CHECK_REPORTED
    assert written.subject_type is SubjectType.INVESTIGATION


def test_ac2_finding_ids_given_as_a_list_are_accepted(env: Env) -> None:
    store = env.store()
    created = store.create_proposal(MERCHANT_A, new_proposal(finding_ids=["F-A", "F-B"]), SYSTEM)
    assert created.finding_ids == ("F-A", "F-B")


# --- wrong types and wrong values are refused --------------------------------------------------


@pytest.mark.parametrize("decision", ["MAYBE", "approve", None, 3])
def test_ac2_a_decision_that_is_not_a_decision_is_refused(env: Env, decision: Any) -> None:
    store = env.store()
    proposal = make_state(store, S.PROPOSED)
    events = n_events(store)
    refused(lambda: store.decide(MERCHANT_A, proposal.proposal_id, OWNER_A, decision, "r"))
    assert store.get_proposal(MERCHANT_A, proposal.proposal_id) == proposal
    assert n_events(store) == events


def test_ac2_a_note_that_is_not_text_is_refused(env: Env) -> None:
    store = env.store()
    proposal = make_state(store, S.PROPOSED)
    refused(lambda: store.decide(MERCHANT_A, proposal.proposal_id, OWNER_A, Decision.APPROVE, 5))  # type: ignore[arg-type]
    assert store.get_proposal(MERCHANT_A, proposal.proposal_id) == proposal


@pytest.mark.parametrize(
    ("purpose", "decision", "version"),
    [
        ("NOPE", ConsentDecision.GRANT, "v1"),
        (None, ConsentDecision.GRANT, "v1"),
        (ConsentPurpose.BANK_ADVISORY, "MAYBE", "v1"),
        (ConsentPurpose.BANK_ADVISORY, 3, "v1"),
        (ConsentPurpose.BANK_ADVISORY, ConsentDecision.GRANT, 5),
        (ConsentPurpose.BANK_ADVISORY, ConsentDecision.GRANT, None),
    ],
)
def test_ac7_consent_arguments_of_the_wrong_kind_are_refused(
    env: Env, purpose: Any, decision: Any, version: Any
) -> None:
    store = env.store()
    refused(lambda: store.record_consent(MERCHANT_A, purpose, decision, version, OWNER_A))
    assert n_events(store) == 0


@pytest.mark.parametrize(
    ("question", "answer", "note"),
    [
        (None, DeterminationAnswer.ACCEPT_RULES, "n"),
        (5, DeterminationAnswer.ACCEPT_RULES, "n"),
        ("q", "NOPE", "n"),
        ("q", None, "n"),
        ("q", DeterminationAnswer.ACCEPT_RULES, None),
        ("q", DeterminationAnswer.ACCEPT_RULES, 7),
    ],
)
def test_ac6_determination_arguments_of_the_wrong_kind_are_refused(
    env: Env, question: Any, answer: Any, note: Any
) -> None:
    store = env.store()
    refused(
        lambda: store.record_determination(MERCHANT_A, "F-T-1", question, answer, note, OWNER_A)
    )
    assert store.get_determination(MERCHANT_A, "F-T-1") is None
    assert n_events(store) == 0


PROPOSAL_FIELDS: dict[str, Callable[[], object]] = {
    "unknown_rule": lambda: new_proposal(approval_rule="OTHER"),
    "rule_none": lambda: new_proposal(approval_rule=None),
    "unknown_source": lambda: new_proposal(source="GUESS"),
    "source_none": lambda: new_proposal(source=None),
    "rule_text_not_text": lambda: new_proposal(approval_rule_text=5),
    "draft_vi_not_text": lambda: new_proposal(draft_vi=None),
    "draft_en_not_text": lambda: new_proposal(draft_en=5),
    "finding_ids_bare_string": lambda: new_proposal(finding_ids="F-1"),
    "finding_id_empty": lambda: new_proposal(finding_ids=("F-1", "")),
    "finding_id_padded": lambda: new_proposal(finding_ids=(" F-1",)),
    "finding_id_not_text": lambda: new_proposal(finding_ids=(5,)),
    "determination_subject_empty": lambda: new_proposal(determination_subject=""),
    "determination_subject_padded": lambda: new_proposal(determination_subject="F-1 "),
    "component_kind_unknown": lambda: new_proposal(components=(component(kind="DANCE"),)),
    "component_recipient_unknown": lambda: new_proposal(
        components=(component(recipient_kind="MARS"),)
    ),
    "component_books_flag_not_bool": lambda: new_proposal(components=(component(changes_books=1),)),
    "component_books_flag_text": lambda: new_proposal(components=(component(changes_books="yes"),)),
    "component_owner_team_not_text": lambda: new_proposal(components=(component(owner_team=None),)),
    "book_correction_not_marked_as_changing_the_books": lambda: new_proposal(
        components=(component(kind=ComponentKind.BOOK_CORRECTION, changes_books=False),)
    ),
}


@pytest.mark.parametrize("name", list(PROPOSAL_FIELDS))
def test_ac2_a_proposal_input_of_the_wrong_kind_is_refused_and_nothing_is_stored(
    env: Env, name: str
) -> None:
    store = env.store()

    def attempt() -> object:
        return store.create_proposal(MERCHANT_A, PROPOSAL_FIELDS[name](), SYSTEM)  # type: ignore[arg-type]

    refused(attempt)
    assert store.list_proposals(MERCHANT_A) == ()
    assert n_events(store) == 0


@pytest.mark.parametrize(
    ("event_type", "subject_type", "payload"),
    [
        ("NOPE", SubjectType.INVESTIGATION, {}),
        (None, SubjectType.INVESTIGATION, {}),
        (AuditEventType.CHECK_REPORTED, "NOPE", {}),
        (AuditEventType.CHECK_REPORTED, None, {}),
        (AuditEventType.CHECK_REPORTED, SubjectType.INVESTIGATION, [1, 2]),
        (AuditEventType.CHECK_REPORTED, SubjectType.INVESTIGATION, None),
        (AuditEventType.CHECK_REPORTED, SubjectType.INVESTIGATION, "text"),
    ],
)
def test_ac8_append_event_arguments_of_the_wrong_kind_are_refused(
    env: Env, event_type: Any, subject_type: Any, payload: Any
) -> None:
    store = env.store()
    refused(
        lambda: store.append_event(MERCHANT_A, AGENT, event_type, subject_type, "INV-T-1", payload)
    )
    assert store.verify_chain().events_checked == 0


# --- ids with a hidden character anywhere are refused -------------------------------------------

HIDDEN = {
    "zero_width_space": "​",
    "no_break_space": " ",
    "newline": "\n",
    "tab": "\t",
    "line_separator": " ",
    "paragraph_separator": " ",
    "control_character": "\x01",
    "right_to_left_mark": "‏",
    "ideographic_space": "　",
}


@pytest.mark.parametrize("char", list(HIDDEN.values()), ids=list(HIDDEN))
@pytest.mark.parametrize("where", ["inside", "end"])
def test_ac4_an_actor_id_with_a_hidden_character_cannot_be_built(char: str, where: str) -> None:
    value = f"U-X{char}Y" if where == "inside" else f"U-X{char}"
    with pytest.raises(InvalidInput):
        Actor(ActorKind.USER, value, "Person X", Role.MERCHANT_OWNER, MERCHANT_A)


def test_ac4_one_person_cannot_become_two_by_adding_a_zero_width_space() -> None:
    Actor(ActorKind.USER, "U-X", "Person X", Role.MERCHANT_OWNER, MERCHANT_A)
    with pytest.raises(InvalidInput):
        Actor(ActorKind.USER, "U-X​", "Person X", Role.MERCHANT_OWNER, MERCHANT_A)


@pytest.mark.parametrize("char", list(HIDDEN.values()), ids=list(HIDDEN))
def test_ac9_an_actors_merchant_id_with_a_hidden_character_cannot_be_built(char: str) -> None:
    with pytest.raises(InvalidInput):
        Actor(ActorKind.USER, "U-X", "Person X", Role.MERCHANT_OWNER, f"M-TEST{char}A")


@pytest.mark.parametrize("char", list(HIDDEN.values()), ids=list(HIDDEN))
def test_ac9_ids_given_to_the_store_with_a_hidden_character_are_refused(
    env: Env, char: str
) -> None:
    store = env.store()
    bad_merchant = f"M-TEST{char}A"
    refused(lambda: store.list_proposals(bad_merchant))
    refused(lambda: store.get_proposal(bad_merchant, "P-1"))
    refused(lambda: store.get_proposal(MERCHANT_A, f"P{char}1"))
    refused(lambda: store.get_determination(MERCHANT_A, f"F{char}1"))
    refused(
        lambda: store.record_determination(
            MERCHANT_A, f"F{char}1", "q", DeterminationAnswer.ACCEPT_RULES, "n", OWNER_A
        )
    )
    refused(
        lambda: store.create_proposal(MERCHANT_A, new_proposal(finding_ids=(f"F{char}1",)), SYSTEM)
    )
    refused(
        lambda: store.create_proposal(
            MERCHANT_A, new_proposal(determination_subject=f"F{char}1"), SYSTEM
        )
    )
    assert store.verify_chain().events_checked == 0


def test_ac4_a_display_name_may_contain_ordinary_spaces() -> None:
    actor = Actor(ActorKind.USER, "U-X", "Nguyen Van A", Role.MERCHANT_OWNER, MERCHANT_A)
    assert actor.display_name == "Nguyen Van A"
    with pytest.raises(InvalidInput):
        Actor(ActorKind.USER, "U-X", " Nguyen Van A", Role.MERCHANT_OWNER, MERCHANT_A)
    with pytest.raises(InvalidInput):
        Actor(ActorKind.USER, "U-X", "Nguyen Van A ", Role.MERCHANT_OWNER, MERCHANT_A)
