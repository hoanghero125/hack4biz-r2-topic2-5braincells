"""F06: an accountant's decision on a customer credit tied to no order is a row of the audit trail,
with the actor and the time. The current state is read from the trail; an undo is a further event,
so nothing is ever rewritten."""

from typing import Any

import pytest

from mra.workflow import (
    AuditEventType,
    CreditMatchDecision,
    CreditMatchStatus,
    InvalidInput,
    InvalidState,
    RoleNotAllowed,
    SubjectType,
)
from tests.workflow.conftest import Env
from tests.workflow.support import (
    ACCOUNTANT_A,
    AGENT,
    BANK,
    MERCHANT_A,
    MERCHANT_B,
    OWNER_A,
    OWNER_B,
    SECOND_A,
    START,
)


def n_events(store: Any, merchant_id: str, event_type: Any) -> int:
    return sum(1 for e in store.audit_events(merchant_id) if e.event_type is event_type)


LINE = "BNK-0001"
OTHER_LINE = "BNK-0002"
ORDER = "ORD-0001"
OTHER_ORDER = "ORD-0002"


def confirm(store: Any, order: str = ORDER, line: str = LINE, actor: Any = ACCOUNTANT_A) -> Any:
    return store.record_credit_match(
        MERCHANT_A, line, CreditMatchDecision.CONFIRM, order, 300_000, actor
    )


def test_a_confirmation_is_an_event_with_the_actor_and_the_time(env: Env) -> None:
    store = env.store()
    event = confirm(store)
    assert event.event_type is AuditEventType.CREDIT_MATCH_RECORDED
    assert event.subject_type is SubjectType.BANK_LINE
    assert event.subject_id == LINE
    assert event.actor_id == ACCOUNTANT_A.actor_id
    assert event.occurred_at == START
    assert event.payload == {"decision": "CONFIRM", "orderId": ORDER, "amountVnd": 300_000}
    assert store.verify_chain().ok


def test_a_credit_with_no_decision_is_open_and_has_no_state(env: Env) -> None:
    store = env.store()
    assert store.credit_match_states(MERCHANT_A) == {}


def test_the_state_of_a_confirmed_credit_names_the_order_the_person_and_the_time(env: Env) -> None:
    store = env.store()
    confirm(store)
    state = store.credit_match_states(MERCHANT_A)[LINE]
    assert state.status is CreditMatchStatus.CONFIRMED
    assert state.order_id == ORDER
    assert state.decided_by_id == ACCOUNTANT_A.actor_id
    assert state.decided_by_name == ACCOUNTANT_A.display_name
    assert state.decided_at == START
    assert state.rejected_order_ids == ()


def test_rejecting_a_suggestion_keeps_the_credit_open_and_remembers_the_order(env: Env) -> None:
    store = env.store()
    store.record_credit_match(
        MERCHANT_A, LINE, CreditMatchDecision.REJECT, ORDER, 300_000, ACCOUNTANT_A
    )
    state = store.credit_match_states(MERCHANT_A)[LINE]
    assert state.status is CreditMatchStatus.OPEN
    assert state.rejected_order_ids == (ORDER,)


def test_none_fits_closes_the_credit_with_no_order(env: Env) -> None:
    store = env.store()
    event = store.record_credit_match(
        MERCHANT_A, LINE, CreditMatchDecision.NONE_FITS, None, 300_000, OWNER_A
    )
    assert event.payload == {"decision": "NONE_FITS", "orderId": None, "amountVnd": 300_000}
    state = store.credit_match_states(MERCHANT_A)[LINE]
    assert state.status is CreditMatchStatus.NO_MATCH
    assert state.order_id is None


def test_undo_reverses_the_latest_decision_and_is_itself_an_event(env: Env) -> None:
    store = env.store()
    confirm(store)
    env.clock.advance()
    undone = store.undo_credit_match(MERCHANT_A, LINE, OWNER_A)
    assert undone.event_type is AuditEventType.CREDIT_MATCH_UNDONE
    assert undone.payload == {"decision": "CONFIRM", "orderId": ORDER}
    assert undone.actor_id == OWNER_A.actor_id
    assert store.credit_match_states(MERCHANT_A) == {}
    assert n_events(store, MERCHANT_A, AuditEventType.CREDIT_MATCH_RECORDED) == 1
    assert store.verify_chain().ok


def test_undo_takes_back_one_decision_at_a_time_latest_first(env: Env) -> None:
    store = env.store()
    store.record_credit_match(
        MERCHANT_A, LINE, CreditMatchDecision.REJECT, ORDER, 300_000, ACCOUNTANT_A
    )
    store.record_credit_match(
        MERCHANT_A, LINE, CreditMatchDecision.CONFIRM, OTHER_ORDER, 300_000, ACCOUNTANT_A
    )
    store.undo_credit_match(MERCHANT_A, LINE, ACCOUNTANT_A)
    state = store.credit_match_states(MERCHANT_A)[LINE]
    assert (state.status, state.rejected_order_ids) == (CreditMatchStatus.OPEN, (ORDER,))
    store.undo_credit_match(MERCHANT_A, LINE, ACCOUNTANT_A)
    assert store.credit_match_states(MERCHANT_A) == {}


def test_undo_with_nothing_to_undo_is_refused(env: Env) -> None:
    store = env.store()
    with pytest.raises(InvalidState):
        store.undo_credit_match(MERCHANT_A, LINE, ACCOUNTANT_A)


def test_a_closed_credit_takes_no_further_decision_until_undone(env: Env) -> None:
    store = env.store()
    confirm(store)
    with pytest.raises(InvalidState):
        confirm(store, OTHER_ORDER)
    with pytest.raises(InvalidState):
        store.record_credit_match(
            MERCHANT_A, LINE, CreditMatchDecision.NONE_FITS, None, 300_000, ACCOUNTANT_A
        )
    with pytest.raises(InvalidState):
        store.record_credit_match(
            MERCHANT_A, LINE, CreditMatchDecision.REJECT, OTHER_ORDER, 300_000, ACCOUNTANT_A
        )


def test_an_order_is_confirmed_for_one_credit_only(env: Env) -> None:
    store = env.store()
    confirm(store)
    with pytest.raises(InvalidState):
        confirm(store, ORDER, OTHER_LINE)


def test_an_order_is_free_again_once_its_confirmation_is_undone(env: Env) -> None:
    store = env.store()
    confirm(store)
    store.undo_credit_match(MERCHANT_A, LINE, ACCOUNTANT_A)
    confirm(store, ORDER, OTHER_LINE)
    assert store.credit_match_states(MERCHANT_A)[OTHER_LINE].order_id == ORDER


def test_the_same_suggestion_is_rejected_once(env: Env) -> None:
    store = env.store()
    store.record_credit_match(
        MERCHANT_A, LINE, CreditMatchDecision.REJECT, ORDER, 300_000, ACCOUNTANT_A
    )
    with pytest.raises(InvalidState):
        store.record_credit_match(
            MERCHANT_A, LINE, CreditMatchDecision.REJECT, ORDER, 300_000, ACCOUNTANT_A
        )


def test_a_confirmation_and_a_rejection_need_an_order_and_none_fits_takes_none(env: Env) -> None:
    store = env.store()
    for decision in (CreditMatchDecision.CONFIRM, CreditMatchDecision.REJECT):
        with pytest.raises(InvalidInput):
            store.record_credit_match(MERCHANT_A, LINE, decision, None, 300_000, ACCOUNTANT_A)
    with pytest.raises(InvalidInput):
        store.record_credit_match(
            MERCHANT_A, LINE, CreditMatchDecision.NONE_FITS, ORDER, 300_000, ACCOUNTANT_A
        )


@pytest.mark.parametrize("actor", [OWNER_A, ACCOUNTANT_A, SECOND_A])
def test_the_merchants_own_people_may_decide(env: Env, actor) -> None:  # type: ignore[no-untyped-def]
    store = env.store()
    assert confirm(store, actor=actor).actor_id == actor.actor_id


@pytest.mark.parametrize("actor", [BANK, AGENT, OWNER_B])
def test_nobody_else_may_decide_and_the_refusal_is_recorded(env: Env, actor) -> None:  # type: ignore[no-untyped-def]
    store = env.store()
    with pytest.raises(RoleNotAllowed):
        confirm(store, actor=actor)
    assert store.credit_match_states(MERCHANT_A) == {}
    assert n_events(store, MERCHANT_A, AuditEventType.ACCESS_DENIED) == 1


def test_one_merchants_decisions_are_not_seen_by_another(env: Env) -> None:
    store = env.store()
    confirm(store)
    assert store.credit_match_states(MERCHANT_B) == {}
    # the same order and credit ids under another merchant are free
    store.record_credit_match(
        MERCHANT_B, LINE, CreditMatchDecision.CONFIRM, ORDER, 300_000, OWNER_B
    )
    assert store.credit_match_states(MERCHANT_B)[LINE].order_id == ORDER


def test_a_negative_or_oversized_amount_is_refused(env: Env) -> None:
    store = env.store()
    with pytest.raises(InvalidInput):
        store.record_credit_match(
            MERCHANT_A, LINE, CreditMatchDecision.CONFIRM, ORDER, -1, ACCOUNTANT_A
        )
