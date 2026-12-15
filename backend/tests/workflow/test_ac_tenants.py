"""AC-9: every read and write is scoped to one merchant."""

import pytest

from mra.workflow import (
    ConsentDecision,
    ConsentPurpose,
    ConsentStatus,
    Decision,
    DeterminationAnswer,
    NotFound,
    Proposal,
    ProposalState,
    SubjectType,
    WorkflowStore,
)
from tests.workflow.conftest import Env
from tests.workflow.support import (
    AGENT,
    AGENT_B,
    MERCHANT_A,
    MERCHANT_B,
    OWNER_A,
    OWNER_B,
    SYSTEM,
    make_state,
    mislinked_proposal,
    n_events,
    new_proposal,
)

S = ProposalState


def two_merchants(store: WorkflowStore) -> tuple[Proposal, Proposal]:
    """Each merchant has a proposal, a waiting proposal, a determination and a consent."""
    a = store.create_proposal(MERCHANT_A, new_proposal(finding_ids=("F-A-1",)), AGENT)
    b = store.create_proposal(MERCHANT_B, new_proposal(finding_ids=("F-B-1",)), AGENT_B)
    store.create_proposal(MERCHANT_A, mislinked_proposal("F-A-WAIT"), AGENT)
    store.create_proposal(MERCHANT_B, mislinked_proposal("F-B-WAIT"), AGENT_B)
    store.record_determination(
        MERCHANT_A, "F-A-DET", "Which link holds?", DeterminationAnswer.ACCEPT_RULES, "a", OWNER_A
    )
    store.record_determination(
        MERCHANT_B, "F-B-DET", "Which link holds?", DeterminationAnswer.ACCEPT_AGENT, "b", OWNER_B
    )
    store.record_consent(
        MERCHANT_B, ConsentPurpose.BANK_ADVISORY, ConsentDecision.GRANT, "v1", OWNER_B
    )
    store.record_consent(
        MERCHANT_A, ConsentPurpose.FINANCING_PRECHECK, ConsentDecision.GRANT, "v1", OWNER_A
    )
    return a, b


def test_ac9_proposal_lists_hold_only_the_merchants_own(env: Env) -> None:
    store = env.store()
    a, b = two_merchants(store)
    listed_a = store.list_proposals(MERCHANT_A)
    listed_b = store.list_proposals(MERCHANT_B)
    assert len(listed_a) == 2
    assert len(listed_b) == 2
    assert all(p.merchant_id == MERCHANT_A for p in listed_a)
    assert all(p.merchant_id == MERCHANT_B for p in listed_b)
    assert b.proposal_id not in {p.proposal_id for p in listed_a}
    assert a.proposal_id not in {p.proposal_id for p in listed_b}
    assert all(
        p.state is S.NEEDS_DETERMINATION
        for p in store.list_proposals(MERCHANT_A, S.NEEDS_DETERMINATION)
    )


def test_ac9_determinations_are_not_shared(env: Env) -> None:
    store = env.store()
    two_merchants(store)
    assert store.get_determination(MERCHANT_A, "F-A-DET") is not None
    assert store.get_determination(MERCHANT_A, "F-B-DET") is None
    assert store.get_determination(MERCHANT_B, "F-A-DET") is None


def test_ac9_the_same_subject_id_has_one_determination_per_merchant(env: Env) -> None:
    store = env.store()
    store.record_determination(
        MERCHANT_A, "F-SHARED", "q", DeterminationAnswer.ACCEPT_RULES, "a", OWNER_A
    )
    store.record_determination(
        MERCHANT_B, "F-SHARED", "q", DeterminationAnswer.ACCEPT_OMS_LINK, "b", OWNER_B
    )
    seen_a = store.get_determination(MERCHANT_A, "F-SHARED")
    seen_b = store.get_determination(MERCHANT_B, "F-SHARED")
    assert seen_a is not None and seen_a.answer is DeterminationAnswer.ACCEPT_RULES
    assert seen_b is not None and seen_b.answer is DeterminationAnswer.ACCEPT_OMS_LINK


def test_ac9_consents_are_not_shared(env: Env) -> None:
    store = env.store()
    two_merchants(store)
    assert store.has_active_consent(MERCHANT_B, ConsentPurpose.BANK_ADVISORY) is True
    assert store.has_active_consent(MERCHANT_A, ConsentPurpose.BANK_ADVISORY) is False
    assert (
        store.consent_status(MERCHANT_A, ConsentPurpose.BANK_ADVISORY).status
        is ConsentStatus.NOT_ASKED
    )
    listed_a = {c.purpose: c for c in store.list_consents(MERCHANT_A)}
    assert listed_a[ConsentPurpose.BANK_ADVISORY].status is ConsentStatus.NOT_ASKED
    assert listed_a[ConsentPurpose.FINANCING_PRECHECK].user_id == OWNER_A.actor_id
    assert all(c.merchant_id == MERCHANT_A for c in listed_a.values())


def test_ac9_audit_events_are_not_shared(env: Env) -> None:
    store = env.store()
    a, b = two_merchants(store)
    events_a = store.audit_events(MERCHANT_A)
    events_b = store.audit_events(MERCHANT_B)
    assert events_a and events_b
    assert all(e.merchant_id == MERCHANT_A for e in events_a)
    assert all(e.merchant_id == MERCHANT_B for e in events_b)
    assert b.proposal_id not in {e.subject_id for e in events_a}
    assert a.proposal_id not in {e.subject_id for e in events_b}
    assert store.audit_events(MERCHANT_A, SubjectType.PROPOSAL, b.proposal_id) == ()
    assert store.audit_events(MERCHANT_A, SubjectType.FINDING, "F-B-DET") == ()


def test_ac9_get_proposal_of_another_merchant_is_not_found(env: Env) -> None:
    store = env.store()
    _, b = two_merchants(store)
    with pytest.raises(NotFound) as raised:
        store.get_proposal(MERCHANT_A, b.proposal_id)
    assert raised.value.code == "NOT_FOUND"


def test_ac9_an_unknown_proposal_id_is_not_found(env: Env) -> None:
    store = env.store()
    with pytest.raises(NotFound):
        store.get_proposal(MERCHANT_A, "no-such-proposal")


def test_ac9_decide_on_another_merchants_proposal_is_not_found_and_changes_nothing(
    env: Env,
) -> None:
    store = env.store()
    _, b = two_merchants(store)
    events_b = n_events(store, MERCHANT_B)
    events_a = n_events(store, MERCHANT_A)
    with pytest.raises(NotFound):
        store.decide(MERCHANT_A, b.proposal_id, OWNER_A, Decision.APPROVE)
    with pytest.raises(NotFound):
        store.decide(MERCHANT_A, b.proposal_id, OWNER_A, Decision.REJECT, "A reason")
    assert store.get_proposal(MERCHANT_B, b.proposal_id) == b
    assert n_events(store, MERCHANT_B) == events_b
    assert n_events(store, MERCHANT_A) == events_a


def test_ac9_export_of_another_merchants_proposal_is_not_found_and_changes_nothing(
    env: Env,
) -> None:
    store = env.store()
    approved_b = make_state(store, S.APPROVED, MERCHANT_B, subject="F-B-EXP")
    events_b = n_events(store, MERCHANT_B)
    with pytest.raises(NotFound):
        store.export(MERCHANT_A, approved_b.proposal_id, OWNER_A)
    assert store.get_proposal(MERCHANT_B, approved_b.proposal_id) == approved_b
    assert n_events(store, MERCHANT_B) == events_b


def test_ac9_supersede_of_another_merchants_proposal_is_not_found_and_changes_nothing(
    env: Env,
) -> None:
    store = env.store()
    _, b = two_merchants(store)
    events_b = n_events(store, MERCHANT_B)
    with pytest.raises(NotFound):
        store.supersede_if_changed(MERCHANT_A, b.proposal_id, "c" * 64, SYSTEM)
    assert store.get_proposal(MERCHANT_B, b.proposal_id) == b
    assert n_events(store, MERCHANT_B) == events_b


def test_ac9_a_determination_for_one_merchant_releases_only_that_merchants_proposals(
    env: Env,
) -> None:
    store = env.store()
    a = store.create_proposal(MERCHANT_A, mislinked_proposal("F-SAME"), AGENT)
    b = store.create_proposal(MERCHANT_B, mislinked_proposal("F-SAME"), AGENT_B)
    store.record_determination(
        MERCHANT_A, "F-SAME", "q", DeterminationAnswer.ACCEPT_RULES, "n", OWNER_A
    )
    assert store.get_proposal(MERCHANT_A, a.proposal_id).state is S.PROPOSED
    assert store.get_proposal(MERCHANT_B, b.proposal_id).state is S.NEEDS_DETERMINATION
