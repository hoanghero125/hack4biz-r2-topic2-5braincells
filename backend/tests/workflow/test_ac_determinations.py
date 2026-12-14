"""AC-6: determinations and the gate on proposals addressed to a customer.

The example is a mis-linked payment: one finding spanning two orders, where the person says
which link holds.
"""

import pytest

from mra.workflow import (
    AuditEventType,
    ComponentKind,
    Decision,
    DeterminationAnswer,
    DeterminationRequired,
    InvalidState,
    ProposalState,
    RecipientKind,
    Role,
    SubjectType,
)
from tests.workflow.conftest import Env
from tests.workflow.support import (
    ACCOUNTANT_A,
    AGENT,
    AGENT_B,
    MERCHANT_A,
    MERCHANT_B,
    OWNER_A,
    OWNER_B,
    component,
    customer_component,
    mislinked_proposal,
    n_events,
    new_proposal,
)

S = ProposalState
QUESTION = "Which link holds: the gateway reference or the order link?"


def test_ac6_a_determination_round_trips(env: Env) -> None:
    store = env.store()
    recorded = store.record_determination(
        MERCHANT_A,
        "F-MISLINK",
        QUESTION,
        DeterminationAnswer.ACCEPT_GATEWAY_LINK,
        "Gateway ok",
        OWNER_A,
    )
    assert recorded.merchant_id == MERCHANT_A
    assert recorded.subject_id == "F-MISLINK"
    assert recorded.question == QUESTION
    assert recorded.answer is DeterminationAnswer.ACCEPT_GATEWAY_LINK
    assert recorded.note == "Gateway ok"
    assert recorded.user_id == OWNER_A.actor_id
    assert recorded.display_name == "Owner A"
    assert recorded.role is Role.MERCHANT_OWNER
    assert recorded.recorded_at == env.clock.now
    assert recorded.determination_id
    assert store.get_determination(MERCHANT_A, "F-MISLINK") == recorded


def test_ac6_no_determination_is_none(env: Env) -> None:
    store = env.store()
    assert store.get_determination(MERCHANT_A, "F-MISLINK") is None


@pytest.mark.parametrize(
    "answer",
    [
        DeterminationAnswer.ACCEPT_RULES,
        DeterminationAnswer.ACCEPT_AGENT,
        DeterminationAnswer.ACCEPT_GATEWAY_LINK,
        DeterminationAnswer.ACCEPT_OMS_LINK,
    ],
)
def test_ac6_an_answer_releases_the_waiting_proposal_to_proposed(
    env: Env, answer: DeterminationAnswer
) -> None:
    store = env.store()
    waiting = store.create_proposal(MERCHANT_A, mislinked_proposal(), AGENT)
    assert waiting.state is S.NEEDS_DETERMINATION
    store.record_determination(MERCHANT_A, "F-MISLINK", QUESTION, answer, "n", ACCOUNTANT_A)
    assert store.get_proposal(MERCHANT_A, waiting.proposal_id).state is S.PROPOSED


def test_ac6_defer_moves_the_waiting_proposal_to_deferred(env: Env) -> None:
    store = env.store()
    waiting = store.create_proposal(MERCHANT_A, mislinked_proposal(), AGENT)
    store.record_determination(
        MERCHANT_A, "F-MISLINK", QUESTION, DeterminationAnswer.DEFER, "Cannot tell", OWNER_A
    )
    assert store.get_proposal(MERCHANT_A, waiting.proposal_id).state is S.DEFERRED


def test_ac6_one_event_lists_every_proposal_that_moved(env: Env) -> None:
    store = env.store()
    one = store.create_proposal(MERCHANT_A, mislinked_proposal(), AGENT)
    two = store.create_proposal(MERCHANT_A, mislinked_proposal(), AGENT)
    other_subject = store.create_proposal(MERCHANT_A, mislinked_proposal("F-OTHER"), AGENT)
    other_merchant = store.create_proposal(MERCHANT_B, mislinked_proposal(), AGENT_B)
    before = n_events(store)

    store.record_determination(
        MERCHANT_A, "F-MISLINK", QUESTION, DeterminationAnswer.ACCEPT_OMS_LINK, "n", OWNER_A
    )

    events = store.audit_events(MERCHANT_A)
    assert len(events) == before + 1
    event = events[-1]
    assert event.event_type is AuditEventType.DETERMINATION_RECORDED
    assert event.subject_type is SubjectType.FINDING
    assert event.subject_id == "F-MISLINK"
    assert event.actor_id == OWNER_A.actor_id
    text = str(event.payload)
    assert one.proposal_id in text
    assert two.proposal_id in text
    assert other_subject.proposal_id not in text
    assert store.get_proposal(MERCHANT_A, one.proposal_id).state is S.PROPOSED
    assert store.get_proposal(MERCHANT_A, two.proposal_id).state is S.PROPOSED
    assert store.get_proposal(MERCHANT_A, other_subject.proposal_id).state is S.NEEDS_DETERMINATION
    assert store.get_proposal(MERCHANT_B, other_merchant.proposal_id).state is S.NEEDS_DETERMINATION


def test_ac6_a_determination_with_nothing_waiting_still_writes_one_event(env: Env) -> None:
    store = env.store()
    before = n_events(store)
    store.record_determination(
        MERCHANT_A, "F-NONE", QUESTION, DeterminationAnswer.ACCEPT_RULES, "n", OWNER_A
    )
    events = store.audit_events(MERCHANT_A)
    assert len(events) == before + 1
    assert events[-1].event_type is AuditEventType.DETERMINATION_RECORDED


def test_ac6_a_second_determination_on_the_same_subject_is_refused(env: Env) -> None:
    store = env.store()
    first = store.record_determination(
        MERCHANT_A, "F-MISLINK", QUESTION, DeterminationAnswer.ACCEPT_GATEWAY_LINK, "n", OWNER_A
    )
    events = n_events(store)
    with pytest.raises(InvalidState) as raised:
        store.record_determination(
            MERCHANT_A,
            "F-MISLINK",
            QUESTION,
            DeterminationAnswer.ACCEPT_OMS_LINK,
            "n2",
            ACCOUNTANT_A,
        )
    assert raised.value.code == "INVALID_STATE"
    assert store.get_determination(MERCHANT_A, "F-MISLINK") == first
    assert n_events(store) == events


# --- the gate on a waiting proposal ---------------------------------------------------------------


def test_ac6_a_waiting_proposal_cannot_be_approved(env: Env) -> None:
    store = env.store()
    waiting = store.create_proposal(MERCHANT_A, mislinked_proposal(), AGENT)
    events = n_events(store)
    with pytest.raises(DeterminationRequired) as raised:
        store.decide(MERCHANT_A, waiting.proposal_id, OWNER_A, Decision.APPROVE)
    assert raised.value.code == "DETERMINATION_REQUIRED"
    assert store.get_proposal(MERCHANT_A, waiting.proposal_id) == waiting
    assert n_events(store) == events


def test_ac6_a_waiting_proposal_cannot_be_exported(env: Env) -> None:
    store = env.store()
    waiting = store.create_proposal(MERCHANT_A, mislinked_proposal(), AGENT)
    with pytest.raises(InvalidState):
        store.export(MERCHANT_A, waiting.proposal_id, OWNER_A)
    assert store.get_proposal(MERCHANT_A, waiting.proposal_id) == waiting


def test_ac6_after_the_determination_the_proposal_can_be_approved(env: Env) -> None:
    store = env.store()
    waiting = store.create_proposal(MERCHANT_A, mislinked_proposal(), AGENT)
    store.record_determination(
        MERCHANT_A, "F-MISLINK", QUESTION, DeterminationAnswer.ACCEPT_RULES, "n", OWNER_A
    )
    approved = store.decide(MERCHANT_A, waiting.proposal_id, OWNER_A, Decision.APPROVE)
    assert approved.state is S.APPROVED


# --- the store refuses a customer-addressed proposal with no determination ----------------------

CUSTOMER_COMPONENTS = {
    "recipient_customer": component(
        kind=ComponentKind.INTERNAL_REVIEW, recipient_kind=RecipientKind.CUSTOMER
    ),
    "refund_customer": component(
        kind=ComponentKind.REFUND_CUSTOMER, recipient_kind=RecipientKind.INTERNAL
    ),
    "collect_from_customer": component(
        kind=ComponentKind.COLLECT_FROM_CUSTOMER, recipient_kind=RecipientKind.INTERNAL
    ),
    "refund_to_customer": customer_component(),
}


@pytest.mark.parametrize("name", list(CUSTOMER_COMPONENTS))
def test_ac6_a_customer_addressed_proposal_without_a_determination_is_refused(
    env: Env, name: str
) -> None:
    store = env.store()
    new = mislinked_proposal(components=(component(), CUSTOMER_COMPONENTS[name]))
    with pytest.raises(DeterminationRequired) as raised:
        store.create_proposal(MERCHANT_A, new, AGENT)
    assert raised.value.code == "DETERMINATION_REQUIRED"
    assert store.list_proposals(MERCHANT_A) == ()
    assert n_events(store) == 0


def test_ac6_a_proposal_not_addressed_to_a_customer_waits_instead_of_being_refused(
    env: Env,
) -> None:
    store = env.store()
    created = store.create_proposal(
        MERCHANT_A,
        mislinked_proposal(components=(component(recipient_kind=RecipientKind.PROVIDER),)),
        AGENT,
    )
    assert created.state is S.NEEDS_DETERMINATION


@pytest.mark.parametrize("name", list(CUSTOMER_COMPONENTS))
@pytest.mark.parametrize(
    "answer",
    [DeterminationAnswer.ACCEPT_GATEWAY_LINK, DeterminationAnswer.ACCEPT_OMS_LINK],
)
def test_ac6_after_a_determination_the_customer_addressed_proposal_starts_proposed(
    env: Env, name: str, answer: DeterminationAnswer
) -> None:
    store = env.store()
    store.record_determination(MERCHANT_A, "F-MISLINK", QUESTION, answer, "n", OWNER_A)
    created = store.create_proposal(
        MERCHANT_A, mislinked_proposal(components=(CUSTOMER_COMPONENTS[name],)), AGENT
    )
    assert created.state is S.PROPOSED
    assert created.determination_subject == "F-MISLINK"


def test_ac6_after_a_deferral_the_same_proposal_is_refused_as_invalid_state(env: Env) -> None:
    store = env.store()
    store.record_determination(
        MERCHANT_A, "F-MISLINK", QUESTION, DeterminationAnswer.DEFER, "Cannot tell", OWNER_A
    )
    events = n_events(store)
    with pytest.raises(InvalidState):
        store.create_proposal(
            MERCHANT_A, mislinked_proposal(components=(customer_component(),)), AGENT
        )
    assert store.list_proposals(MERCHANT_A) == ()
    assert n_events(store) == events


def test_ac6_a_proposal_with_no_determination_subject_is_never_gated(env: Env) -> None:
    store = env.store()
    created = store.create_proposal(
        MERCHANT_A, new_proposal(components=(customer_component(),)), AGENT
    )
    assert created.state is S.PROPOSED


def test_ac6_another_merchants_determination_does_not_open_the_gate(env: Env) -> None:
    store = env.store()
    store.record_determination(
        MERCHANT_B, "F-MISLINK", QUESTION, DeterminationAnswer.ACCEPT_RULES, "n", OWNER_B
    )
    with pytest.raises(DeterminationRequired):
        store.create_proposal(
            MERCHANT_A, mislinked_proposal(components=(customer_component(),)), AGENT
        )
