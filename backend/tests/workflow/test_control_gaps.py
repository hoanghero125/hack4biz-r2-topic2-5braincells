"""Controls on following a case: a step is done once, the books need a second person, and a case
marked sent can still be exported."""

import pytest

from mra.workflow import (
    Actor,
    AuditEventType,
    BooksNeedSecondPerson,
    Decision,
    InvalidState,
    LegStatus,
    ProposalState,
    RoleNotAllowed,
    WorkflowStore,
)
from tests.workflow.conftest import Env
from tests.workflow.support import (
    ACCOUNTANT_A,
    AGENT,
    MERCHANT_A,
    OWNER_A,
    SECOND_A,
    customer_component,
    new_proposal,
)
from tests.workflow.test_ac_case_closure import LEGS, claim, reversal, sent


def refund_approved_by_one(store: WorkflowStore) -> str:
    made = store.create_proposal(
        MERCHANT_A,
        new_proposal(
            finding_ids=("F-ONE",),
            components=(customer_component(amount_vnd=923_000),),
            action_amount_vnd=923_000,
            finding_snapshot={"finding_id": "F-ONE", "cause_code": "CANCEL_NOT_REFUNDED"},
        ),
        AGENT,
    )
    store.decide(MERCHANT_A, made.proposal_id, OWNER_A, Decision.APPROVE)
    return made.proposal_id


@pytest.mark.parametrize("leg", LEGS)
@pytest.mark.parametrize("again", [LegStatus.DONE, LegStatus.NOT_APPLICABLE])
def test_a_done_leg_is_marked_again_only_after_it_is_reopened(
    env: Env, leg: str, again: LegStatus
) -> None:
    store = env.store()
    pid = sent(store, reversal(store))
    store.record_leg(MERCHANT_A, pid, ACCOUNTANT_A, leg, LegStatus.DONE)
    events = len(store.audit_events(MERCHANT_A))
    with pytest.raises(InvalidState):
        store.record_leg(MERCHANT_A, pid, ACCOUNTANT_A, leg, again, "x")
    assert len(store.audit_events(MERCHANT_A)) == events
    store.record_leg(MERCHANT_A, pid, ACCOUNTANT_A, leg, LegStatus.OPEN)
    store.record_leg(MERCHANT_A, pid, ACCOUNTANT_A, leg, LegStatus.DONE)


@pytest.mark.parametrize("status", [LegStatus.DONE, LegStatus.NOT_APPLICABLE])
@pytest.mark.parametrize("other", [ACCOUNTANT_A, SECOND_A])
def test_the_only_approver_cannot_mark_the_books(env: Env, status: LegStatus, other: Actor) -> None:
    store = env.store()
    pid = sent(store, refund_approved_by_one(store))
    with pytest.raises(BooksNeedSecondPerson):
        store.record_leg(MERCHANT_A, pid, OWNER_A, "BOOKS", status, "x")
    store.record_leg(MERCHANT_A, pid, OWNER_A, "FEES", LegStatus.DONE)
    after = store.record_leg(MERCHANT_A, pid, other, "BOOKS", status, "x")
    assert {m.leg: m.status for m in after.legs}["BOOKS"] is status


def test_the_second_approver_marks_the_books_and_no_other_leg(env: Env) -> None:
    store = env.store()
    pid = sent(store, refund_approved_by_one(store))
    with pytest.raises(RoleNotAllowed):
        store.record_leg(MERCHANT_A, pid, SECOND_A, "FEES", LegStatus.DONE)


def test_with_two_approvals_either_approver_marks_the_books(env: Env) -> None:
    store = env.store()
    pid = sent(store, reversal(store))
    store.record_leg(MERCHANT_A, pid, OWNER_A, "BOOKS", LegStatus.DONE)


@pytest.mark.parametrize("closed", [False, True])
def test_a_case_marked_sent_can_still_be_exported_without_changing_its_state(
    env: Env, closed: bool
) -> None:
    store = env.store()
    pid = sent(store, claim(store))
    if closed:
        store.close_case(MERCHANT_A, pid, OWNER_A, "Đã nhận đủ")
    state = ProposalState.CLOSED if closed else ProposalState.SENT
    first = store.export(MERCHANT_A, pid, OWNER_A)
    assert store.export(MERCHANT_A, pid, OWNER_A) == first
    assert store.get_proposal(MERCHANT_A, pid).state is state
    exported = [
        e
        for e in store.audit_events(MERCHANT_A)
        if e.event_type is AuditEventType.PROPOSAL_EXPORTED
    ]
    assert len(exported) == 1
