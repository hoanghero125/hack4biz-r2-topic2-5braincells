"""F20 review: the text of a proposal still awaiting a decision follows the current wording.

When the rules' wording changes and nothing the proposal rests on has (the same finding snapshot
hash), the system rewords the stored draft of a proposal that no one has decided yet: same id,
same approvals, one audit event that records the hashes of the old and new texts. A decided
proposal keeps the words that were decided on.
"""

import hashlib
from dataclasses import replace

import pytest

from mra.workflow import (
    AuditEventType,
    DeterminationAnswer,
    InvalidState,
    ProposalState,
    RoleNotAllowed,
)
from tests.workflow.conftest import Env
from tests.workflow.support import (
    AGENT,
    MERCHANT_A,
    OWNER_A,
    SYSTEM,
    make_state,
    mislinked_proposal,
    n_events,
)

S = ProposalState
NEW_VI = "Đề xuất cho đơn hàng O-T-1: tiền thu hộ chưa được đơn vị vận chuyển chuyển về."
NEW_EN = "Proposal for order O-T-1: cash on delivery not handed over by the carrier."


def text_hash(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


@pytest.mark.parametrize("state", [S.PROPOSED, S.AWAITING_SECOND, S.NEEDS_DETERMINATION])
def test_an_undecided_proposal_is_reworded_in_place_with_one_event(
    env: Env, state: ProposalState
) -> None:
    store = env.store()
    before = make_state(store, state)
    events = n_events(store)

    after = store.reword_draft(
        MERCHANT_A, before.proposal_id, before.finding_snapshot_hash, NEW_VI, NEW_EN, SYSTEM
    )

    assert after is not None
    assert (after.draft_vi, after.draft_en) == (NEW_VI, NEW_EN)
    assert after.proposal_id == before.proposal_id and after.state is state
    assert after.approvals == before.approvals
    assert after.finding_snapshot_hash == before.finding_snapshot_hash
    assert n_events(store) == events + 1
    event = store.audit_events(MERCHANT_A)[-1]
    assert event.event_type is AuditEventType.PROPOSAL_DRAFT_REWORDED
    assert event.subject_id == before.proposal_id
    assert event.payload == {
        "previous_draft_vi_hash": text_hash(before.draft_vi),
        "previous_draft_en_hash": text_hash(before.draft_en),
        "draft_vi_hash": text_hash(NEW_VI),
        "draft_en_hash": text_hash(NEW_EN),
    }
    assert store.verify_chain().ok


def test_the_same_words_write_nothing(env: Env) -> None:
    store = env.store()
    before = make_state(store, S.PROPOSED)
    events = n_events(store)
    unchanged = store.reword_draft(
        MERCHANT_A,
        before.proposal_id,
        before.finding_snapshot_hash,
        before.draft_vi,
        before.draft_en,
        SYSTEM,
    )
    assert unchanged is None
    assert n_events(store) == events


@pytest.mark.parametrize("state", [S.APPROVED, S.EXPORTED, S.REJECTED, S.SUPERSEDED])
def test_a_decided_proposal_keeps_its_words(env: Env, state: ProposalState) -> None:
    store = env.store()
    before = make_state(store, state)
    events = n_events(store)
    with pytest.raises(InvalidState):
        store.reword_draft(
            MERCHANT_A, before.proposal_id, before.finding_snapshot_hash, NEW_VI, NEW_EN, SYSTEM
        )
    kept = store.get_proposal(MERCHANT_A, before.proposal_id)
    assert (kept.draft_vi, kept.draft_en) == (before.draft_vi, before.draft_en)
    assert n_events(store) == events


def test_a_proposal_whose_finding_changed_is_not_reworded(env: Env) -> None:
    store = env.store()
    before = make_state(store, S.PROPOSED)
    with pytest.raises(InvalidState):
        store.reword_draft(MERCHANT_A, before.proposal_id, "0" * 64, NEW_VI, NEW_EN, SYSTEM)
    kept = store.get_proposal(MERCHANT_A, before.proposal_id)
    assert kept.draft_vi == before.draft_vi


def test_only_the_system_rewords(env: Env) -> None:
    store = env.store()
    before = make_state(store, S.PROPOSED)
    with pytest.raises(RoleNotAllowed):
        store.reword_draft(
            MERCHANT_A, before.proposal_id, before.finding_snapshot_hash, NEW_VI, NEW_EN, OWNER_A
        )
    kept = store.get_proposal(MERCHANT_A, before.proposal_id)
    assert kept.draft_vi == before.draft_vi


# --- the line that asks for a determination, once one is recorded -----------------------------


HELD_VI = "Bản nháp. Cần ghi nhận một quyết định xác nhận trước khi đề xuất được phê duyệt."
HELD_EN = "Draft. A determination must be recorded before the proposal can be approved."


def test_a_release_by_an_answer_gives_the_released_proposal_the_answered_plans_words(
    env: Env,
) -> None:
    store = env.store()
    held = store.create_proposal(
        MERCHANT_A, mislinked_proposal("F-HELD", draft_vi=HELD_VI, draft_en=HELD_EN), AGENT
    )
    answered = mislinked_proposal("F-HELD", draft_vi="Bản nháp.", draft_en="Draft.")

    _, shown = store.record_determination_and_propose(
        MERCHANT_A,
        "F-HELD",
        "Which?",
        DeterminationAnswer.ACCEPT_RULES,
        "n",
        OWNER_A,
        answered,
        SYSTEM,
    )

    assert shown is not None and shown.proposal_id == held.proposal_id
    assert shown.state is S.PROPOSED
    assert (shown.draft_vi, shown.draft_en) == ("Bản nháp.", "Draft.")
    types = [e.event_type for e in store.audit_events(MERCHANT_A)][-2:]
    assert types == [
        AuditEventType.DETERMINATION_RECORDED,
        AuditEventType.PROPOSAL_DRAFT_REWORDED,
    ]
    assert store.audit_events(MERCHANT_A)[-1].actor_kind.value == "SYSTEM"
    assert store.verify_chain().ok


def test_a_release_keeps_the_words_when_the_answered_plan_rests_on_something_else(
    env: Env,
) -> None:
    store = env.store()
    store.create_proposal(
        MERCHANT_A, mislinked_proposal("F-HELD", draft_vi=HELD_VI, draft_en=HELD_EN), AGENT
    )
    other = replace(
        mislinked_proposal("F-HELD", draft_vi="Khác.", draft_en="Other."),
        finding_snapshot={"finding_id": "F-HELD", "orders": ["O-T-9"]},
    )
    _, shown = store.record_determination_and_propose(
        MERCHANT_A,
        "F-HELD",
        "Which?",
        DeterminationAnswer.ACCEPT_RULES,
        "n",
        OWNER_A,
        other,
        SYSTEM,
    )
    assert shown is not None and (shown.draft_vi, shown.draft_en) == (HELD_VI, HELD_EN)
    assert store.audit_events(MERCHANT_A)[-1].event_type is AuditEventType.DETERMINATION_RECORDED
