"""AC-43: `WorkflowStore.create_proposal_unless_live(merchant_id, new, actor, *, answer_seen)`.

It is `create_proposal` that checks, inside the one write transaction, that no live proposal
already stands for the same finding or the same determination subject, and that the answer the
caller decided with is still the stored one. It answers `None`, writing nothing, when one of these
fails, so two writers (the creation command and the determination route, or two commands) cannot
leave two live proposals for one key.
"""

from typing import Any, cast

import pytest

from mra.workflow import (
    AuditEventType,
    Decision,
    DeterminationAnswer,
    ProposalState,
    RoleNotAllowed,
    WorkflowStore,
)
from tests.workflow.conftest import Env
from tests.workflow.support import (
    MERCHANT_A,
    OWNER_A,
    OWNER_B,
    SYSTEM,
    mislinked_proposal,
    n_events,
    new_proposal,
)


def create_unless_live(
    store: WorkflowStore, new: Any, answer_seen: DeterminationAnswer | None = None
) -> Any:
    """The function under test, looked up when called so each test fails on its own."""
    return cast(Any, store).create_proposal_unless_live(
        MERCHANT_A, new, SYSTEM, answer_seen=answer_seen
    )


def live_proposals(store: WorkflowStore) -> list[Any]:
    return [p for p in store.list_proposals(MERCHANT_A) if p.state is not ProposalState.SUPERSEDED]


def test_ac43_a_live_proposal_for_the_same_findings_gives_none_and_writes_nothing(
    env: Env,
) -> None:
    store = env.store()
    first = store.create_proposal(MERCHANT_A, new_proposal(), SYSTEM)
    events = n_events(store)

    again = create_unless_live(store, new_proposal())

    assert again is None
    assert n_events(store) == events
    assert [p.proposal_id for p in store.list_proposals(MERCHANT_A)] == [first.proposal_id]


def test_ac43_a_live_proposal_for_the_same_subject_gives_none_even_for_other_findings(
    env: Env,
) -> None:
    store = env.store()
    store.create_proposal(MERCHANT_A, mislinked_proposal("F-ONE"), SYSTEM)
    events = n_events(store)
    other = new_proposal(
        finding_ids=("F-OTHER",),
        finding_snapshot={"finding_id": "F-OTHER", "orders": ["O-T-1", "O-T-2"]},
        determination_subject="F-ONE",
    )

    assert create_unless_live(store, other) is None
    assert n_events(store) == events
    assert len(store.list_proposals(MERCHANT_A)) == 1


def test_ac43_a_different_finding_with_no_subject_in_common_is_created(env: Env) -> None:
    store = env.store()
    store.create_proposal(MERCHANT_A, new_proposal(), SYSTEM)
    other = new_proposal(
        finding_ids=("F-TEST-2",),
        finding_snapshot={"finding_id": "F-TEST-2", "shortfall_vnd": 1, "orders": ["O-T-2"]},
    )

    made = create_unless_live(store, other)

    assert made is not None and made.finding_ids == ("F-TEST-2",)
    assert len(live_proposals(store)) == 2


def test_ac43_a_stored_answer_the_caller_did_not_see_gives_none_and_writes_nothing(
    env: Env,
) -> None:
    store = env.store()
    store.record_determination(
        MERCHANT_A, "F-MISLINK", "Which link holds?", DeterminationAnswer.ACCEPT_RULES, "n", OWNER_A
    )
    events = n_events(store)

    assert create_unless_live(store, mislinked_proposal(), answer_seen=None) is None
    assert (
        create_unless_live(
            store, mislinked_proposal(), answer_seen=DeterminationAnswer.ACCEPT_GATEWAY_LINK
        )
        is None
    )
    assert n_events(store) == events
    assert store.list_proposals(MERCHANT_A) == ()


def test_ac43_the_answer_the_caller_saw_lets_it_create_a_proposed_proposal(env: Env) -> None:
    store = env.store()
    store.record_determination(
        MERCHANT_A, "F-MISLINK", "Which link holds?", DeterminationAnswer.ACCEPT_RULES, "n", OWNER_A
    )

    made = create_unless_live(
        store, mislinked_proposal(), answer_seen=DeterminationAnswer.ACCEPT_RULES
    )

    assert made is not None and made.state is ProposalState.PROPOSED


def test_ac43_with_nothing_live_it_stores_exactly_what_create_proposal_stores(
    env: Env, tmp_path: Any
) -> None:
    through_the_function = env.store()
    made = create_unless_live(through_the_function, mislinked_proposal())

    other = WorkflowStore(tmp_path / "other.sqlite3", clock=env.clock)
    try:
        plain = other.create_proposal(MERCHANT_A, mislinked_proposal(), SYSTEM)
        assert made is not None
        assert made.state is plain.state is ProposalState.NEEDS_DETERMINATION
        assert (made.finding_ids, made.determination_subject, made.finding_snapshot_hash) == (
            plain.finding_ids,
            plain.determination_subject,
            plain.finding_snapshot_hash,
        )
        assert [
            (e.event_type, e.subject_type, e.actor_kind)
            for e in through_the_function.audit_events(MERCHANT_A)
        ] == [(e.event_type, e.subject_type, e.actor_kind) for e in other.audit_events(MERCHANT_A)]
    finally:
        other.close()


def test_ac43_a_superseded_proposal_is_not_live(env: Env) -> None:
    store = env.store()
    first = store.create_proposal(MERCHANT_A, new_proposal(), SYSTEM)
    store.supersede_if_changed(MERCHANT_A, first.proposal_id, "f" * 64, SYSTEM)

    again = create_unless_live(store, new_proposal())

    assert again is not None and again.proposal_id != first.proposal_id
    assert [p.proposal_id for p in live_proposals(store)] == [again.proposal_id]


def test_ac43_another_merchants_actor_is_refused_with_one_access_denied_event_though_one_is_live(
    env: Env,
) -> None:
    store = env.store()
    store.create_proposal(MERCHANT_A, new_proposal(), SYSTEM)
    before = n_events(store)

    with pytest.raises(RoleNotAllowed):
        cast(Any, store).create_proposal_unless_live(
            MERCHANT_A, new_proposal(), OWNER_B, answer_seen=None
        )

    after = store.audit_events(MERCHANT_A)
    assert len(after) == before + 1
    assert after[-1].event_type is AuditEventType.ACCESS_DENIED
    assert len(live_proposals(store)) == 1


def test_ac43_a_deferred_or_decided_proposal_is_live_too(env: Env) -> None:
    store = env.store()
    first = store.create_proposal(MERCHANT_A, new_proposal(), SYSTEM)
    store.decide(MERCHANT_A, first.proposal_id, OWNER_A, Decision.APPROVE)
    assert store.get_proposal(MERCHANT_A, first.proposal_id).state is ProposalState.APPROVED

    assert create_unless_live(store, new_proposal()) is None
