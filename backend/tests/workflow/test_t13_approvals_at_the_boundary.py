"""Test T13 (architecture section 9): the workflow at the approval boundary.

One approval at exactly VND 1,000,000 with no change to the books; two at 1,000,001; two for any
change to the books; the same person twice is refused; a mis-linked payment cannot reach a customer
action before a determination; audit rows cannot be changed or deleted; the chain verifies; consent
gates. The store refuses a proposal whose count of approvals contradicts the amount or the books,
whatever produced it, so the rule holds below the rule engine too.
"""

import sqlite3

import pytest

from mra.core.params import DEFAULT_PARAMS
from mra.workflow import (
    ApprovalRule,
    ConsentDecision,
    ConsentPurpose,
    Decision,
    DeterminationRequired,
    InvalidInput,
    NewProposal,
    ProposalState,
    RoleNotAllowed,
    SecondApproverMustDiffer,
)
from tests.workflow.conftest import Env
from tests.workflow.support import (
    ACCOUNTANT_A,
    AGENT,
    MERCHANT_A,
    OWNER_A,
    SYSTEM,
    component,
    customer_component,
    mislinked_proposal,
    n_events,
    new_proposal,
    raw_connect,
)

THRESHOLD = DEFAULT_PARAMS.second_approver_threshold_vnd.value


def amount_of(amount: int, approvals: int, *, books: bool = False) -> NewProposal:
    rule = (
        ApprovalRule.SINGLE_APPROVAL
        if approvals == 1
        else ApprovalRule.CHANGES_BOOKS
        if books
        else ApprovalRule.AMOUNT_ABOVE_THRESHOLD
    )
    return new_proposal(
        components=(component(amount_vnd=amount, changes_books=books),),
        action_amount_vnd=amount,
        approvals_required=approvals,
        approval_rule=rule,
    )


def test_t13_the_threshold_is_one_million() -> None:
    assert THRESHOLD == 1_000_000


def test_t13_one_approval_at_exactly_one_million_with_no_book_change(env: Env) -> None:
    store = env.store()
    made = store.create_proposal(MERCHANT_A, amount_of(1_000_000, 1), AGENT)
    after = store.decide(MERCHANT_A, made.proposal_id, OWNER_A, Decision.APPROVE)
    assert after.state is ProposalState.APPROVED


def test_t13_a_single_approval_above_one_million_is_refused_by_the_store(env: Env) -> None:
    store = env.store()
    with pytest.raises(InvalidInput):
        store.create_proposal(MERCHANT_A, amount_of(1_000_001, 1), AGENT)
    assert store.list_proposals(MERCHANT_A) == ()
    assert n_events(store) == 0


def test_t13_two_approvals_at_one_million_and_one(env: Env) -> None:
    store = env.store()
    made = store.create_proposal(MERCHANT_A, amount_of(1_000_001, 2), AGENT)
    first = store.decide(MERCHANT_A, made.proposal_id, OWNER_A, Decision.APPROVE)
    assert first.state is ProposalState.AWAITING_SECOND
    second = store.decide(MERCHANT_A, made.proposal_id, ACCOUNTANT_A, Decision.APPROVE)
    assert second.state is ProposalState.APPROVED
    assert [a.display_name for a in second.approvals] == ["Owner A", "Accountant A"]


def test_t13_any_change_to_the_books_needs_two_approvals_whatever_the_amount(env: Env) -> None:
    store = env.store()
    with pytest.raises(InvalidInput):
        store.create_proposal(MERCHANT_A, amount_of(1, 1, books=True), AGENT)
    made = store.create_proposal(MERCHANT_A, amount_of(1, 2, books=True), AGENT)
    assert made.approvals_required == 2


def test_t13_the_same_person_cannot_give_both_approvals(env: Env) -> None:
    store = env.store()
    made = store.create_proposal(MERCHANT_A, amount_of(1_000_001, 2), AGENT)
    store.decide(MERCHANT_A, made.proposal_id, OWNER_A, Decision.APPROVE)
    with pytest.raises(SecondApproverMustDiffer):
        store.decide(MERCHANT_A, made.proposal_id, OWNER_A, Decision.APPROVE)
    assert store.get_proposal(MERCHANT_A, made.proposal_id).state is (ProposalState.AWAITING_SECOND)


def test_t13_a_mislinked_payment_reaches_no_customer_before_a_determination(env: Env) -> None:
    store = env.store()
    with pytest.raises(DeterminationRequired):
        store.create_proposal(
            MERCHANT_A, mislinked_proposal(components=(customer_component(),)), AGENT
        )


def test_t13_audit_rows_cannot_be_changed_or_deleted_and_the_chain_verifies(env: Env) -> None:
    store = env.store()
    made = store.create_proposal(MERCHANT_A, amount_of(500_000, 1), AGENT)
    store.decide(MERCHANT_A, made.proposal_id, OWNER_A, Decision.APPROVE)
    conn = raw_connect(env.path)
    try:
        with pytest.raises(sqlite3.IntegrityError):
            conn.execute("UPDATE audit_events SET actor_id = 'X' WHERE sequence = 1")
        with pytest.raises(sqlite3.IntegrityError):
            conn.execute("DELETE FROM audit_events WHERE sequence = 1")
    finally:
        conn.close()
    report = store.verify_chain()
    assert report.ok and report.events_checked == 2


def test_t13_consent_gates(env: Env) -> None:
    store = env.store()
    purpose = ConsentPurpose.BANK_ADVISORY
    assert not store.has_active_consent(MERCHANT_A, purpose)
    store.record_consent(MERCHANT_A, purpose, ConsentDecision.GRANT, "v1", OWNER_A)
    assert store.has_active_consent(MERCHANT_A, purpose)
    store.record_consent(MERCHANT_A, purpose, ConsentDecision.WITHDRAW, "v1", OWNER_A)
    assert not store.has_active_consent(MERCHANT_A, purpose)


def test_t13_the_system_cannot_approve(env: Env) -> None:
    store = env.store()
    made = store.create_proposal(MERCHANT_A, amount_of(500_000, 1), AGENT)
    with pytest.raises(RoleNotAllowed):
        store.decide(MERCHANT_A, made.proposal_id, SYSTEM, Decision.APPROVE)
