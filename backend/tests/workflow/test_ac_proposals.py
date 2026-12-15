"""AC-2: what a proposal stores, how it starts, and which inputs are refused."""

import sqlite3
from dataclasses import replace
from pathlib import Path
from typing import Any, cast

import pytest

from mra.workflow import (
    ApprovalRule,
    ComponentKind,
    InvalidInput,
    ProposalSource,
    ProposalState,
    RecipientKind,
)
from tests.workflow.conftest import Env
from tests.workflow.support import (
    AGENT,
    AGENT_B,
    MERCHANT_A,
    MERCHANT_B,
    SYSTEM,
    component,
    list_by_finding,
    make_state,
    mislinked_proposal,
    n_events,
    new_proposal,
    snapshot_hash,
)


def test_ac2_every_stored_field_round_trips(env: Env) -> None:
    store = env.store()
    snapshot: dict[str, object] = {
        "finding_id": "F-RT-1",
        "orders": ["O-T-1", "O-T-2"],
        "nested": {"gap_vnd": 1_250_000, "note": "chênh lệch"},
        "flag": True,
        "none": None,
    }
    components = (
        component(
            kind=ComponentKind.CLAIM,
            recipient_kind=RecipientKind.PROVIDER,
            recipient_ref="PROV-T-1",
            owner_team="Finance",
            amount_vnd=700_000,
        ),
        component(
            kind=ComponentKind.INTERNAL_REVIEW,
            recipient_kind=RecipientKind.INTERNAL,
            recipient_ref=None,
            owner_team="Operations",
            amount_vnd=550_000,
        ),
    )
    new = new_proposal(
        finding_ids=("F-RT-1", "F-RT-2"),
        components=components,
        action_amount_vnd=1_250_000,
        approvals_required=2,
        approval_rule=ApprovalRule.AMOUNT_ABOVE_THRESHOLD,
        approval_rule_text="Two approvals: the amount is above the limit.",
        finding_snapshot=snapshot,
        draft_vi="Kính gửi đối tác, đề nghị kiểm tra khoản thanh toán.",
        draft_en="Dear partner, please check the payment.",
        source=ProposalSource.LIVE,
        investigation_id="INV-T-1",
    )
    created = store.create_proposal(MERCHANT_A, new, AGENT)
    loaded = store.get_proposal(MERCHANT_A, created.proposal_id)

    assert loaded == created
    assert loaded.merchant_id == MERCHANT_A
    assert loaded.finding_ids == ("F-RT-1", "F-RT-2")
    assert loaded.components == components
    assert loaded.action_amount_vnd == 1_250_000
    assert loaded.approvals_required == 2
    assert loaded.approval_rule is ApprovalRule.AMOUNT_ABOVE_THRESHOLD
    assert loaded.approval_rule_text == "Two approvals: the amount is above the limit."
    assert loaded.finding_snapshot == snapshot
    assert loaded.draft_vi == new.draft_vi
    assert loaded.draft_en == new.draft_en
    assert loaded.source is ProposalSource.LIVE
    assert loaded.investigation_id == "INV-T-1"
    assert loaded.determination_subject is None
    assert loaded.approvals == ()
    assert loaded.created_at == env.clock.now
    assert loaded.created_by_id == AGENT.actor_id
    assert loaded.proposal_id


@pytest.mark.parametrize(
    ("flags", "expected"),
    [((False, False), False), ((False, True), True), ((True, True), True)],
)
def test_ac2_changes_books_is_true_when_any_component_changes_them(
    env: Env, flags: tuple[bool, bool], expected: bool
) -> None:
    store = env.store()
    components = tuple(
        component(
            kind=ComponentKind.BOOK_CORRECTION if flag else ComponentKind.INTERNAL_REVIEW,
            changes_books=flag,
        )
        for flag in flags
    )
    created = store.create_proposal(MERCHANT_A, new_proposal(components=components), SYSTEM)
    assert created.changes_books is expected
    assert store.get_proposal(MERCHANT_A, created.proposal_id).changes_books is expected


def test_ac2_snapshot_hash_is_the_sha256_of_the_canonical_json(env: Env) -> None:
    store = env.store()
    snapshot: dict[str, object] = {"b": 2, "a": {"z": [3, 1], "y": "chênh lệch"}, "c": None}
    created = store.create_proposal(MERCHANT_A, new_proposal(finding_snapshot=snapshot), SYSTEM)
    assert created.finding_snapshot_hash == snapshot_hash(snapshot)
    assert len(created.finding_snapshot_hash) == 64


def test_ac2_same_snapshot_same_hash_different_snapshot_different_hash(env: Env) -> None:
    store = env.store()
    one = store.create_proposal(MERCHANT_A, new_proposal(finding_snapshot={"a": 1, "b": 2}), SYSTEM)
    same = store.create_proposal(
        MERCHANT_A, new_proposal(finding_snapshot={"b": 2, "a": 1}), SYSTEM
    )
    other = store.create_proposal(
        MERCHANT_A, new_proposal(finding_snapshot={"a": 1, "b": 3}), SYSTEM
    )
    assert one.finding_snapshot_hash == same.finding_snapshot_hash
    assert one.finding_snapshot_hash != other.finding_snapshot_hash


def test_ac2_a_new_proposal_starts_proposed(env: Env) -> None:
    store = env.store()
    created = store.create_proposal(MERCHANT_A, new_proposal(), AGENT)
    assert created.state is ProposalState.PROPOSED
    assert created.determination_subject is None


def test_ac2_a_proposal_that_needs_a_determination_starts_waiting(env: Env) -> None:
    store = env.store()
    created = store.create_proposal(MERCHANT_A, mislinked_proposal("F-WAIT"), AGENT)
    assert created.state is ProposalState.NEEDS_DETERMINATION
    assert created.determination_subject == "F-WAIT"
    assert store.get_determination(MERCHANT_A, "F-WAIT") is None


@pytest.mark.parametrize(
    ("amount", "required"),
    [(1_000_000, 1), (1_000_001, 2), (1_000_001, 1), (0, 1)],
)
def test_ac2_the_store_keeps_the_number_of_approvals_it_is_given(
    env: Env, amount: int, required: int
) -> None:
    store = env.store()
    created = store.create_proposal(
        MERCHANT_A,
        new_proposal(
            action_amount_vnd=amount,
            components=(component(amount_vnd=amount),),
            approvals_required=required,
        ),
        SYSTEM,
    )
    assert created.approvals_required == required
    assert created.action_amount_vnd == amount


def test_ac2_a_book_change_with_two_approvals_is_stored_as_given(env: Env) -> None:
    store = env.store()
    created = store.create_proposal(
        MERCHANT_A,
        new_proposal(
            components=(component(kind=ComponentKind.BOOK_CORRECTION, changes_books=True),),
            approvals_required=2,
            approval_rule=ApprovalRule.CHANGES_BOOKS,
        ),
        SYSTEM,
    )
    assert created.changes_books is True
    assert created.approvals_required == 2
    assert created.approval_rule is ApprovalRule.CHANGES_BOOKS


def test_ac2_proposals_list_oldest_first_and_filter_by_state(env: Env) -> None:
    store = env.store()
    first = store.create_proposal(MERCHANT_A, new_proposal(), SYSTEM)
    env.clock.advance()
    second = store.create_proposal(MERCHANT_A, new_proposal(), SYSTEM)
    env.clock.advance()
    waiting = store.create_proposal(MERCHANT_A, mislinked_proposal("F-L"), SYSTEM)
    assert [p.proposal_id for p in store.list_proposals(MERCHANT_A)] == [
        first.proposal_id,
        second.proposal_id,
        waiting.proposal_id,
    ]
    only_waiting = store.list_proposals(MERCHANT_A, ProposalState.NEEDS_DETERMINATION)
    assert [p.proposal_id for p in only_waiting] == [waiting.proposal_id]
    assert store.list_proposals(MERCHANT_A, ProposalState.APPROVED) == ()


# --- input validation: refused with InvalidInput and nothing stored --------------------


def deep_snapshot() -> dict[str, object]:
    snapshot: dict[str, object] = {}
    for _ in range(5000):
        snapshot = {"n": snapshot}
    return snapshot


BAD_INPUTS: list[tuple[str, dict[str, Any]]] = [
    ("approvals_zero", {"approvals_required": 0}),
    ("approvals_three", {"approvals_required": 3}),
    ("approvals_negative", {"approvals_required": -1}),
    ("amount_float", {"action_amount_vnd": cast(int, 1000.5)}),
    ("amount_text", {"action_amount_vnd": cast(int, "1000")}),
    ("amount_bool", {"action_amount_vnd": True}),
    ("amount_negative", {"action_amount_vnd": -1}),
    ("component_amount_float", {"components": (component(amount_vnd=cast(int, 10.0)),)}),
    ("component_amount_bool", {"components": (component(amount_vnd=True),)}),
    ("component_amount_negative", {"components": (component(amount_vnd=-5),)}),
    ("no_findings", {"finding_ids": ()}),
    ("no_components", {"components": ()}),
    ("empty_rule_text", {"approval_rule_text": ""}),
    ("snapshot_not_json", {"finding_snapshot": {"bad": object()}}),
    ("snapshot_set", {"finding_snapshot": {"bad": {1, 2}}}),
    ("snapshot_nested_too_deep", {"finding_snapshot": deep_snapshot()}),
]


@pytest.mark.parametrize(("changes"), [c for _, c in BAD_INPUTS], ids=[i for i, _ in BAD_INPUTS])
def test_ac2_invalid_input_is_refused_and_nothing_is_stored(
    env: Env, changes: dict[str, Any]
) -> None:
    store = env.store()
    with pytest.raises(InvalidInput) as raised:
        store.create_proposal(MERCHANT_A, new_proposal(**changes), SYSTEM)
    assert raised.value.code == "VALIDATION_ERROR"
    assert isinstance(raised.value, ValueError)
    assert store.list_proposals(MERCHANT_A) == ()
    assert n_events(store) == 0


def test_ac2_an_empty_merchant_id_is_refused_and_nothing_is_stored(env: Env) -> None:
    store = env.store()
    with pytest.raises(InvalidInput):
        store.create_proposal("", new_proposal(), SYSTEM)
    assert store.verify_chain().events_checked == 0


def test_ac2_a_valid_input_next_to_refused_ones_is_still_accepted(env: Env) -> None:
    store = env.store()
    with pytest.raises(InvalidInput):
        store.create_proposal(MERCHANT_A, replace(new_proposal(), approvals_required=3), SYSTEM)
    created = store.create_proposal(MERCHANT_A, new_proposal(), SYSTEM)
    assert store.list_proposals(MERCHANT_A) == (created,)


# --- the approval count must agree with the rule and the books ---------------------------------

BOOK = component(kind=ComponentKind.BOOK_CORRECTION, changes_books=True)

INCONSISTENT: list[tuple[str, dict[str, Any]]] = [
    (
        "single_rule_two_approvals",
        {"approval_rule": ApprovalRule.SINGLE_APPROVAL, "approvals_required": 2},
    ),
    (
        "threshold_rule_one_approval",
        {"approval_rule": ApprovalRule.AMOUNT_ABOVE_THRESHOLD, "approvals_required": 1},
    ),
    (
        "books_rule_one_approval",
        {"approval_rule": ApprovalRule.CHANGES_BOOKS, "approvals_required": 1},
    ),
    (
        "book_change_one_approval_single_rule",
        {
            "components": (BOOK,),
            "approval_rule": ApprovalRule.SINGLE_APPROVAL,
            "approvals_required": 1,
        },
    ),
    (
        "book_change_one_approval_threshold_rule",
        {
            "components": (component(), BOOK),
            "approval_rule": ApprovalRule.AMOUNT_ABOVE_THRESHOLD,
            "approvals_required": 1,
        },
    ),
]


@pytest.mark.parametrize("changes", [c for _, c in INCONSISTENT], ids=[i for i, _ in INCONSISTENT])
def test_ac2_a_count_that_contradicts_the_rule_or_the_books_is_refused(
    env: Env, changes: dict[str, Any]
) -> None:
    store = env.store()
    with pytest.raises(InvalidInput):
        store.create_proposal(MERCHANT_A, new_proposal(**changes), SYSTEM)
    assert store.list_proposals(MERCHANT_A) == ()
    assert n_events(store) == 0


CONSISTENT: list[tuple[str, dict[str, Any]]] = [
    ("single_one", {"approval_rule": ApprovalRule.SINGLE_APPROVAL, "approvals_required": 1}),
    (
        "threshold_two",
        {"approval_rule": ApprovalRule.AMOUNT_ABOVE_THRESHOLD, "approvals_required": 2},
    ),
    (
        "books_two",
        {
            "components": (BOOK,),
            "approval_rule": ApprovalRule.CHANGES_BOOKS,
            "approvals_required": 2,
        },
    ),
    (
        "book_change_with_threshold_rule_two",
        {
            "components": (BOOK,),
            "approval_rule": ApprovalRule.AMOUNT_ABOVE_THRESHOLD,
            "approvals_required": 2,
        },
    ),
]


@pytest.mark.parametrize("changes", [c for _, c in CONSISTENT], ids=[i for i, _ in CONSISTENT])
def test_ac2_a_count_that_agrees_with_the_rule_and_the_books_is_accepted(
    env: Env, changes: dict[str, Any]
) -> None:
    store = env.store()
    created = store.create_proposal(MERCHANT_A, new_proposal(**changes), SYSTEM)
    assert created.approvals_required == changes["approvals_required"]
    assert created.approval_rule is changes["approval_rule"]


def test_ac8_the_creation_event_carries_the_snapshot_and_its_hash(env: Env) -> None:
    store = env.store()
    snapshot: dict[str, object] = {"finding_id": "F-SN-1", "orders": ["O-T-1"], "gap_vnd": 90_000}
    created = store.create_proposal(MERCHANT_A, new_proposal(finding_snapshot=snapshot), AGENT)
    payload = store.audit_events(MERCHANT_A)[-1].payload
    assert payload["finding_snapshot"] == snapshot
    assert (
        payload["finding_snapshot_hash"] == created.finding_snapshot_hash == snapshot_hash(snapshot)
    )


# --- listing the proposals of one finding -------------------------------------------------------


def test_ac2_finding_ids_keep_the_order_they_were_given_in(env: Env) -> None:
    store = env.store()
    created = store.create_proposal(
        MERCHANT_A, new_proposal(finding_ids=("F-Z", "F-A", "F-M")), SYSTEM
    )
    assert created.finding_ids == ("F-Z", "F-A", "F-M")
    assert store.get_proposal(MERCHANT_A, created.proposal_id).finding_ids == ("F-Z", "F-A", "F-M")


def test_ac2_proposals_can_be_listed_by_finding_oldest_first(env: Env) -> None:
    store = env.store()
    first = store.create_proposal(MERCHANT_A, new_proposal(finding_ids=("F-X",)), SYSTEM)
    env.clock.advance()
    store.create_proposal(MERCHANT_A, new_proposal(finding_ids=("F-OTHER",)), SYSTEM)
    env.clock.advance()
    second = store.create_proposal(MERCHANT_A, new_proposal(finding_ids=("F-X",)), SYSTEM)
    listed = list_by_finding(store, MERCHANT_A, "F-X")
    assert [p.proposal_id for p in listed] == [first.proposal_id, second.proposal_id]
    assert list_by_finding(store, MERCHANT_A, "F-NONE") == ()


def test_ac2_a_proposal_with_two_findings_is_found_by_either(env: Env) -> None:
    store = env.store()
    both = store.create_proposal(MERCHANT_A, new_proposal(finding_ids=("F-1", "F-2")), SYSTEM)
    for finding in ("F-1", "F-2"):
        assert [p.proposal_id for p in list_by_finding(store, MERCHANT_A, finding)] == [
            both.proposal_id
        ]


def test_ac9_listing_by_finding_never_returns_another_merchants_proposal(env: Env) -> None:
    store = env.store()
    mine = store.create_proposal(MERCHANT_A, new_proposal(finding_ids=("F-SAME",)), SYSTEM)
    theirs = store.create_proposal(MERCHANT_B, new_proposal(finding_ids=("F-SAME",)), AGENT_B)
    assert [p.proposal_id for p in list_by_finding(store, MERCHANT_A, "F-SAME")] == [
        mine.proposal_id
    ]
    assert [p.proposal_id for p in list_by_finding(store, MERCHANT_B, "F-SAME")] == [
        theirs.proposal_id
    ]


def test_ac2_listing_by_finding_can_also_filter_by_state(env: Env) -> None:
    store = env.store()
    store.create_proposal(MERCHANT_A, new_proposal(finding_ids=("F-S",)), SYSTEM)
    waiting = store.create_proposal(MERCHANT_A, mislinked_proposal("F-S"), SYSTEM)
    only = list_by_finding(store, MERCHANT_A, "F-S", ProposalState.NEEDS_DETERMINATION)
    assert [p.proposal_id for p in only] == [waiting.proposal_id]


@pytest.mark.parametrize("finding_id", ["", " F-1", "F-1 ", "F\u200b1", "F\n1"])
def test_ac9_a_bad_finding_id_in_a_listing_is_invalid_input(env: Env, finding_id: str) -> None:
    store = env.store()
    with pytest.raises(InvalidInput):
        list_by_finding(store, MERCHANT_A, finding_id)


def test_ac2_the_finding_links_have_their_own_table_with_a_composite_key(env: Env) -> None:
    store = env.store()
    store.create_proposal(MERCHANT_A, new_proposal(finding_ids=("F-1", "F-2")), SYSTEM)
    conn = sqlite3.connect(env.path)
    try:
        columns = {row[1]: row[5] for row in conn.execute("PRAGMA table_info(proposal_findings)")}
        rows = conn.execute("SELECT finding_id, position FROM proposal_findings").fetchall()
    finally:
        conn.close()
    assert {"proposal_id", "finding_id", "position"} <= set(columns)
    assert columns["proposal_id"] > 0
    assert columns["finding_id"] > 0
    assert [finding for finding, _ in sorted(rows, key=lambda r: r[1])] == ["F-1", "F-2"]


# --- listing does not query once per proposal ---------------------------------------------------


def statements_for_listing(env: Env, monkeypatch: pytest.MonkeyPatch, proposals: int) -> int:
    opened: list[sqlite3.Connection] = []
    real_connect = sqlite3.connect

    def spy(*args: object, **kwargs: object) -> sqlite3.Connection:
        conn: sqlite3.Connection = real_connect(*args, **kwargs)  # type: ignore[call-overload]
        opened.append(conn)
        return conn

    monkeypatch.setattr(sqlite3, "connect", spy)
    store = env.store()
    for number in range(proposals):
        make_state(store, ProposalState.AWAITING_SECOND, subject=f"F-Q-{number}")
    seen: list[str] = []
    for conn in opened:
        conn.set_trace_callback(seen.append)
    assert len(store.list_proposals(MERCHANT_A)) == proposals
    for conn in opened:
        conn.set_trace_callback(None)
    env.close_all()
    return len(seen)


def test_ac2_listing_many_proposals_takes_no_more_queries_than_listing_few(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    few = statements_for_listing(Env(tmp_path / "few.sqlite3"), monkeypatch, 2)
    many = statements_for_listing(Env(tmp_path / "many.sqlite3"), monkeypatch, 12)
    assert many == few


@pytest.mark.parametrize("finding_ids", [("F-1", "F-1"), ("F-1", "F-2", "F-1")])
def test_ac2_duplicate_finding_ids_are_refused_and_nothing_is_stored(
    env: Env, finding_ids: tuple[str, ...]
) -> None:
    store = env.store()
    with pytest.raises(InvalidInput):
        store.create_proposal(MERCHANT_A, new_proposal(finding_ids=finding_ids), SYSTEM)
    assert store.list_proposals(MERCHANT_A) == ()
    assert n_events(store) == 0
