"""AC-162 to AC-172: recording a determination and, in the same transaction, creating the proposal
that results (`WorkflowStore.record_determination_and_propose`).

The example is a mis-linked payment: one finding spanning two orders, where the person says which
link holds and the proposal that follows is addressed to a customer, which the store refuses to hold
before an answer. The first three tests are the ones that must exist before anything is built:
the success, the proposal refused after the determination is written (nothing is kept), and the
chain that still verifies.
"""

import inspect
from typing import Any, cast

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
    InvalidState,
    NewProposal,
    ProposalState,
    Role,
    RoleNotAllowed,
    SubjectType,
    WorkflowStore,
    verify_file,
)
from tests.workflow.conftest import Env
from tests.workflow.support import (
    ACCOUNTANT_A,
    AGENT,
    AGENT_B,
    BANK,
    MERCHANT_A,
    MERCHANT_B,
    OWNER_A,
    OWNER_B,
    SECOND_A,
    SYSTEM_B,
    component,
    customer_component,
    mislinked_proposal,
    n_events,
    new_proposal,
)

S = ProposalState
QUESTION = "Which link holds: the gateway reference or the order link?"
SUBJECT = "F-MISLINK"
SYSTEM_ACTOR = Actor(ActorKind.SYSTEM, "system", "System", None, None)


def refund_proposal(**changes: Any) -> NewProposal:
    """A proposal addressed to a customer: the store refuses to hold one before an answer."""
    return mislinked_proposal(SUBJECT, components=(customer_component(),), **changes)


def invalid_proposal() -> NewProposal:
    """A proposal that passes `NewProposal`'s own checks and fails the store's validation: a book
    correction that asks for one approval."""
    return mislinked_proposal(
        SUBJECT,
        components=(component(kind=ComponentKind.BOOK_CORRECTION, changes_books=True),),
        approvals_required=1,
        approval_rule=ApprovalRule.SINGLE_APPROVAL,
    )


def propose(
    store: WorkflowStore,
    new: NewProposal | None,
    *,
    answer: DeterminationAnswer = DeterminationAnswer.ACCEPT_GATEWAY_LINK,
    actor: Actor = ACCOUNTANT_A,
    system: Actor = SYSTEM_ACTOR,
    merchant: str = MERCHANT_A,
    subject: str = SUBJECT,
) -> Any:
    """The new store function, looked up when the test runs."""
    return cast(Any, store).record_determination_and_propose(
        merchant, subject, QUESTION, answer, "Checked the statement", actor, new, system
    )


def kept(store: WorkflowStore) -> tuple[int, object]:
    """What a refusal must leave as it was: the number of events and the head of the trail."""
    report = store.verify_chain()
    assert report.ok
    return (report.events_checked, report.head)


# --- the three tests that come first ----------------------------------------------


def test_ac162_success_returns_the_determination_and_a_proposed_proposal(env: Env) -> None:
    store = env.store()
    before = n_events(store)

    determination, proposal = propose(store, refund_proposal())

    assert determination.subject_id == SUBJECT
    assert determination.answer is DeterminationAnswer.ACCEPT_GATEWAY_LINK
    assert determination.user_id == ACCOUNTANT_A.actor_id
    assert store.get_determination(MERCHANT_A, SUBJECT) == determination
    assert proposal.state is S.PROPOSED
    assert proposal.determination_subject == SUBJECT
    assert store.get_proposal(MERCHANT_A, proposal.proposal_id) == proposal
    assert [c.kind for c in proposal.components] == [ComponentKind.REFUND_CUSTOMER]

    events = store.audit_events(MERCHANT_A)
    assert len(events) == before + 2
    first, second = events[-2:]
    assert second.sequence == first.sequence + 1
    assert first.event_type is AuditEventType.DETERMINATION_RECORDED
    assert first.actor_kind is ActorKind.USER
    assert first.actor_id == ACCOUNTANT_A.actor_id
    assert first.actor_role is Role.MERCHANT_ACCOUNTANT
    assert first.subject_type is SubjectType.FINDING
    assert first.subject_id == SUBJECT
    assert second.event_type is AuditEventType.PROPOSAL_CREATED
    assert second.actor_kind is ActorKind.SYSTEM
    assert second.actor_id == "system"
    assert second.actor_role is None
    assert second.subject_type is SubjectType.PROPOSAL
    assert second.subject_id == proposal.proposal_id
    assert store.verify_chain().ok


def test_ac163_a_proposal_refused_after_the_determination_is_written_keeps_nothing(
    env: Env,
) -> None:
    store = env.store()
    before = kept(store)

    with pytest.raises(InvalidInput):
        propose(store, invalid_proposal())

    assert store.get_determination(MERCHANT_A, SUBJECT) is None
    assert store.list_proposals(MERCHANT_A) == ()
    assert kept(store) == before
    assert n_events(store) == 0

    # the same subject can still be answered, with a valid proposal, as in the success
    determination, proposal = propose(store, refund_proposal())
    assert determination.subject_id == SUBJECT
    assert proposal.state is S.PROPOSED
    assert n_events(store) == 2


def test_ac164_the_chain_still_verifies_after_both(env: Env) -> None:
    store = env.store()
    # a refused call, then a call that succeeds, on one database
    with pytest.raises(InvalidInput):
        propose(store, invalid_proposal())
    _, proposal = propose(store, refund_proposal())
    # an approval and a consent on another merchant, interleaved
    other = store.create_proposal(MERCHANT_B, new_proposal(finding_ids=("F-B",)), AGENT_B)
    store.decide(MERCHANT_B, other.proposal_id, OWNER_B, Decision.APPROVE)
    store.record_consent(
        MERCHANT_B, ConsentPurpose.BANK_ADVISORY, ConsentDecision.GRANT, "v1", OWNER_B
    )
    # and another answered finding on the first merchant after them
    propose(
        store,
        mislinked_proposal("F-SECOND", components=(customer_component(),)),
        subject="F-SECOND",
        answer=DeterminationAnswer.ACCEPT_OMS_LINK,
    )

    report = store.verify_chain()
    assert report.ok and report.first_bad_sequence is None
    last = max(
        (e for m in (MERCHANT_A, MERCHANT_B) for e in store.audit_events(m)),
        key=lambda e: e.sequence,
    )
    assert report.head is not None
    assert (report.head.sequence, report.head.hash) == (last.sequence, last.hash)
    assert report.events_checked == last.sequence
    from_file = verify_file(env.path)
    assert from_file.ok
    assert from_file.head == report.head
    assert proposal.state is S.PROPOSED


# --- the answer is never ACCEPT_AGENT ---------------------------------------------


@pytest.mark.parametrize(
    "sender", [ACCOUNTANT_A, OWNER_A, SECOND_A, BANK], ids=lambda a: a.actor_id
)
def test_ac165_accept_agent_is_refused_before_anything_is_kept(env: Env, sender: Actor) -> None:
    store = env.store()
    store.create_proposal(MERCHANT_A, mislinked_proposal("F-OTHER"), AGENT)
    before = kept(store)
    held_before = store.list_proposals(MERCHANT_A)

    with pytest.raises(InvalidInput):
        propose(
            store,
            refund_proposal(),
            answer=DeterminationAnswer.ACCEPT_AGENT,
            actor=sender,
        )

    assert store.get_determination(MERCHANT_A, SUBJECT) is None
    assert store.list_proposals(MERCHANT_A) == held_before
    # not even an ACCESS_DENIED event, whoever sent it
    assert kept(store) == before
    assert not [
        e for e in store.audit_events(MERCHANT_A) if e.event_type is AuditEventType.ACCESS_DENIED
    ]


def test_ac165_accept_agent_with_no_proposal_is_refused_too(env: Env) -> None:
    store = env.store()
    before = kept(store)
    with pytest.raises(InvalidInput):
        propose(store, None, answer=DeterminationAnswer.ACCEPT_AGENT)
    assert kept(store) == before
    assert store.get_determination(MERCHANT_A, SUBJECT) is None


def test_ac172_the_old_functions_still_take_accept_agent_from_direct_callers(env: Env) -> None:
    store = env.store()
    recorded = store.record_determination(
        MERCHANT_A, SUBJECT, QUESTION, DeterminationAnswer.ACCEPT_AGENT, "direct", OWNER_A
    )
    assert recorded.answer is DeterminationAnswer.ACCEPT_AGENT


# --- DEFER ------------------------------------------------------------------------


def test_ac166_defer_with_a_new_proposal_is_refused_before_anything_is_kept(env: Env) -> None:
    store = env.store()
    before = kept(store)
    with pytest.raises(InvalidInput):
        propose(store, refund_proposal(), answer=DeterminationAnswer.DEFER)
    assert store.get_determination(MERCHANT_A, SUBJECT) is None
    assert store.list_proposals(MERCHANT_A) == ()
    assert kept(store) == before


def test_ac167_defer_with_no_new_proposal_defers_the_held_one_and_creates_none(env: Env) -> None:
    store = env.store()
    held = store.create_proposal(MERCHANT_A, mislinked_proposal(SUBJECT), AGENT)
    assert held.state is S.NEEDS_DETERMINATION

    determination, proposal = propose(store, None, answer=DeterminationAnswer.DEFER, actor=OWNER_A)

    assert determination.answer is DeterminationAnswer.DEFER
    assert proposal is not None
    assert proposal.proposal_id == held.proposal_id
    assert proposal.state is S.DEFERRED
    listed = store.list_proposals(MERCHANT_A)
    assert [p.proposal_id for p in listed] == [held.proposal_id]
    assert listed[0].state is S.DEFERRED
    types = [e.event_type for e in store.audit_events(MERCHANT_A)]
    assert types.count(AuditEventType.PROPOSAL_CREATED) == 1  # the held one, from before
    assert types[-1] is AuditEventType.DETERMINATION_RECORDED


def test_ac167_defer_with_nothing_held_returns_no_proposal(env: Env) -> None:
    store = env.store()
    determination, proposal = propose(store, None, answer=DeterminationAnswer.DEFER)
    assert determination.answer is DeterminationAnswer.DEFER
    assert proposal is None
    assert store.list_proposals(MERCHANT_A) == ()


# --- a held proposal --------------------------------------------------------------


def test_ac168_a_held_proposal_is_released_and_the_new_one_is_not_created(env: Env) -> None:
    store = env.store()
    held = store.create_proposal(MERCHANT_A, mislinked_proposal(SUBJECT), AGENT)
    events = n_events(store)

    determination, proposal = propose(store, refund_proposal())

    assert proposal is not None
    assert proposal.proposal_id == held.proposal_id
    assert proposal.state is S.PROPOSED
    assert determination.subject_id == SUBJECT
    listed = store.list_proposals(MERCHANT_A)
    assert [p.proposal_id for p in listed] == [held.proposal_id]
    assert listed[0].state is S.PROPOSED
    assert n_events(store) == events + 1  # the determination only
    assert store.audit_events(MERCHANT_A)[-1].event_type is AuditEventType.DETERMINATION_RECORDED


def test_ac168_no_new_proposal_and_nothing_held_returns_the_determination_alone(
    env: Env,
) -> None:
    store = env.store()
    determination, proposal = propose(store, None, answer=DeterminationAnswer.ACCEPT_RULES)
    assert determination.subject_id == SUBJECT
    assert proposal is None
    assert store.list_proposals(MERCHANT_A) == ()
    assert n_events(store) == 1


# --- who may call it, who the system is -------------------------------------------


def test_ac169_a_second_approver_gets_role_not_allowed_and_one_access_denied_event(
    env: Env,
) -> None:
    store = env.store()
    with pytest.raises(RoleNotAllowed):
        propose(store, refund_proposal(), actor=SECOND_A)

    events = store.audit_events(MERCHANT_A)
    assert [e.event_type for e in events] == [AuditEventType.ACCESS_DENIED]
    assert events[0].actor_id == SECOND_A.actor_id
    assert store.get_determination(MERCHANT_A, SUBJECT) is None
    assert store.list_proposals(MERCHANT_A) == ()
    assert store.verify_chain().ok


def test_ac169_an_actor_of_another_merchant_is_refused_and_nothing_is_created(env: Env) -> None:
    store = env.store()
    with pytest.raises(RoleNotAllowed):
        propose(store, refund_proposal(), actor=OWNER_B)
    assert store.get_determination(MERCHANT_A, SUBJECT) is None
    assert store.list_proposals(MERCHANT_A) == ()


@pytest.mark.parametrize(
    "system",
    [
        ACCOUNTANT_A,
        OWNER_A,
        AGENT,
        SYSTEM_B,
    ],
    ids=["an accountant", "an owner", "an agent", "a system bound to another merchant"],
)
def test_ac170_a_system_that_is_not_the_system_of_this_merchant_is_refused(
    env: Env, system: Actor
) -> None:
    store = env.store()
    before = kept(store)
    with pytest.raises(InvalidInput):
        propose(store, refund_proposal(), system=system)
    assert store.get_determination(MERCHANT_A, SUBJECT) is None
    assert store.list_proposals(MERCHANT_A) == ()
    assert kept(store) == before


def test_ac170_a_new_proposal_for_another_subject_is_refused_before_anything_is_kept(
    env: Env,
) -> None:
    store = env.store()
    before = kept(store)
    other = mislinked_proposal("F-ANOTHER", components=(customer_component(),))
    with pytest.raises(InvalidInput):
        propose(store, other)
    assert store.get_determination(MERCHANT_A, SUBJECT) is None
    assert store.list_proposals(MERCHANT_A) == ()
    assert kept(store) == before


def test_ac170_a_system_with_no_merchant_is_accepted(env: Env) -> None:
    store = env.store()
    _, proposal = propose(store, refund_proposal(), system=SYSTEM_ACTOR)
    assert proposal is not None


# --- a second call ----------------------------------------------------------------


def test_ac171_a_second_call_on_the_same_subject_is_invalid_state_and_adds_nothing(
    env: Env,
) -> None:
    store = env.store()
    determination, proposal = propose(store, refund_proposal())
    before = kept(store)

    with pytest.raises(InvalidState) as raised:
        propose(
            store,
            refund_proposal(),
            answer=DeterminationAnswer.ACCEPT_OMS_LINK,
            actor=OWNER_A,
        )

    assert raised.value.code == "INVALID_STATE"
    assert store.get_determination(MERCHANT_A, SUBJECT) == determination
    assert [p.proposal_id for p in store.list_proposals(MERCHANT_A)] == [proposal.proposal_id]
    assert kept(store) == before


def test_ac171_a_subject_answered_by_the_old_function_refuses_the_new_one(env: Env) -> None:
    store = env.store()
    store.record_determination(
        MERCHANT_A, SUBJECT, QUESTION, DeterminationAnswer.ACCEPT_RULES, "n", OWNER_A
    )
    before = kept(store)
    with pytest.raises(InvalidState):
        propose(store, refund_proposal())
    assert store.list_proposals(MERCHANT_A) == ()
    assert kept(store) == before


# --- the existing functions stay as they are --------------------------------------


def test_ac172_the_two_existing_functions_keep_their_signatures() -> None:
    determine = inspect.signature(WorkflowStore.record_determination)
    assert list(determine.parameters) == [
        "self",
        "merchant_id",
        "subject_id",
        "question",
        "answer",
        "note",
        "actor",
    ]
    create = inspect.signature(WorkflowStore.create_proposal)
    assert list(create.parameters) == ["self", "merchant_id", "new", "actor"]


def test_ac172_the_new_function_has_the_signature_of_the_note() -> None:
    function: Any = WorkflowStore.__dict__.get("record_determination_and_propose")
    assert function is not None, "WorkflowStore has no record_determination_and_propose"
    signature = inspect.signature(function)
    assert list(signature.parameters) == [
        "self",
        "merchant_id",
        "subject_id",
        "question",
        "answer",
        "note",
        "actor",
        "new",
        "system",
    ]


def test_ac172_the_old_function_still_leaves_a_customer_proposal_to_its_callers(env: Env) -> None:
    """The old pair of calls keeps working for any other caller: answer, then create."""
    store = env.store()
    store.record_determination(
        MERCHANT_A, SUBJECT, QUESTION, DeterminationAnswer.ACCEPT_GATEWAY_LINK, "n", OWNER_A
    )
    created = store.create_proposal(MERCHANT_A, refund_proposal(), AGENT)
    assert created.state is S.PROPOSED
