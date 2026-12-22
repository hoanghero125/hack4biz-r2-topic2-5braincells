"""AC-57 to AC-68, AC-97, AC-98, AC-103, AC-105, AC-108, AC-188, AC-189 and AC-193: approvals and
rejections on stored proposals, in engine mode over the mini data set.

The proposals are seeded from the action policy's plan through `mra.proposals.new_proposal` and
`WorkflowStore.create_proposal` (the creation command has its own tests). Figures come from the
mini README: ORD-0043 (MCH-C) is a carrier claim of 383,000 with one approval; ORD-0016 (MCH-A) a
refund of 150,000 with one approval; ORD-0009 (MCH-A) a book correction of 1,600 with two
approvals; ORD-0038, ORD-0039 and ORD-0041 (MCH-B) single-approval claims and reviews.
"""

import threading
from collections.abc import Callable
from dataclasses import replace
from pathlib import Path
from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from mra.workflow import (
    ConsentDecision,
    ConsentPurpose,
    InvalidInput,
    ProposalState,
    WorkflowStore,
)
from tests.api.proposal_support import (
    ACCOUNTANT,
    MINI_A,
    MINI_B,
    MINI_C,
    MINI_ROOT,
    ONE_APPROVER,
    OWNER,
    SECOND,
    actor_for,
    approve,
    audit_events,
    build_app,
    client_of,
    merchant_run,
    plan_of,
    run_id_of,
    seed_proposal,
    store_on,
    user_of,
)
from tests.api.route_support import bank_client, db_rows, db_state
from tests.api.support import Json, anonymous, assert_error, signed_in


def detail(client: TestClient, merchant: str, pid: str) -> Json:
    response = client.get(f"/api/merchants/{merchant}/proposals/{pid}")
    assert response.status_code == 200, response.text
    body: Json = response.json()
    return body


def types_of(db: Path, merchant: str, pid: str) -> list[str]:
    """The event types written for one proposal, in order, read from the store."""
    with store_on(db) as store:
        return [
            e.event_type.value
            for e in store.audit_events(merchant)
            if e.subject_id == pid and e.event_type.value != "PROPOSAL_CREATED"
        ]


def nothing_changed(db: Path, action: Callable[[], Any]) -> Any:
    """Run `action` and check that no row of the database and no event changed."""
    rows, state = db_rows(db), db_state(db)
    result = action()
    assert db_rows(db) == rows
    assert db_state(db) == state
    return result


# --- AC-57: one approval ---------------------------------------------------------


@pytest.mark.parametrize(
    ("merchant", "order", "role"),
    [
        (MINI_C, "ORD-0043", OWNER),
        (MINI_C, "ORD-0043", ACCOUNTANT),
        (MINI_A, "ORD-0016", OWNER),
        (MINI_A, "ORD-0016", SECOND),
    ],
)
def test_ac57_any_approver_gives_the_one_approval_a_proposal_needs(
    mini_app: FastAPI, mini_db: Path, merchant: str, order: str, role: str
) -> None:
    pid = seed_proposal(mini_db, MINI_ROOT, order)
    client = client_of(mini_app, role, merchant)
    user = client.get("/api/session").json()

    response = approve(client, merchant, pid)

    assert response.status_code == 201, response.text
    body = response.json()
    assert set(body) == {"proposalId", "approval", "state"}
    assert body["proposalId"] == pid
    assert body["state"] == "APPROVED"
    approval = body["approval"]
    assert set(approval) == {"userId", "displayName", "role", "decision", "decidedAt", "note"}
    assert approval["userId"] == user["userId"]
    assert approval["displayName"] == user["displayName"]
    assert approval["role"] == role
    assert approval["decision"] == "APPROVE"
    assert approval["note"] is None
    # stored: the next read answers it, and one APPROVAL_GRANTED event was written
    assert detail(client, merchant, pid)["state"] == "APPROVED"
    assert types_of(mini_db, merchant, pid) == ["APPROVAL_GRANTED"]


def test_ac57_the_granted_event_carries_the_amount_the_number_and_the_rule(
    mini_app: FastAPI, mini_db: Path
) -> None:
    pid = seed_proposal(mini_db, MINI_ROOT, "ORD-0043")
    approve(client_of(mini_app, ACCOUNTANT, MINI_C), MINI_C, pid)
    with store_on(mini_db) as store:
        (event,) = [
            e for e in store.audit_events(MINI_C) if e.event_type.value == "APPROVAL_GRANTED"
        ]
    assert event.payload["action_amount_vnd"] == 383_000  # README: ORD-0043 net 383,000
    assert event.payload["approvals_required"] == 1
    assert event.payload["approval_rule"] == "SINGLE_APPROVAL"
    assert event.payload["approval_rule_text"] == ONE_APPROVER
    assert event.actor_role is not None and event.actor_role.value == ACCOUNTANT


# --- AC-58: two approvals --------------------------------------------------------


@pytest.mark.parametrize(
    ("merchant", "order", "first", "second"),
    [
        (MINI_A, "ORD-0009", SECOND, OWNER),  # the designated second approver may go first
        (MINI_A, "ORD-0009", OWNER, SECOND),
        (MINI_B, "ORD-0040", ACCOUNTANT, OWNER),  # commission 47,500 booked: two approvals
        (MINI_B, "ORD-0040", OWNER, ACCOUNTANT),
    ],
)
def test_ac58_two_approvals_by_two_different_approvers_in_either_order(
    mini_app: FastAPI, mini_db: Path, merchant: str, order: str, first: str, second: str
) -> None:
    pid = seed_proposal(mini_db, MINI_ROOT, order)
    one, two = client_of(mini_app, first, merchant), client_of(mini_app, second, merchant)

    first_answer = approve(one, merchant, pid)
    assert first_answer.status_code == 201
    assert first_answer.json()["state"] == "AWAITING_SECOND"
    assert detail(one, merchant, pid)["state"] == "AWAITING_SECOND"

    second_answer = approve(two, merchant, pid)
    assert second_answer.status_code == 201
    assert second_answer.json()["state"] == "APPROVED"

    with store_on(mini_db) as store:
        granted = [
            e for e in store.audit_events(merchant) if e.event_type.value == "APPROVAL_GRANTED"
        ]
    assert len(granted) == 2
    assert len({e.actor_id for e in granted}) == 2
    assert [e.actor_role.value for e in granted if e.actor_role] == [first, second]


# --- AC-59: the same person twice ------------------------------------------------


@pytest.mark.parametrize("decision", ["APPROVE", "REJECT"])
def test_ac59_the_person_who_gave_the_first_approval_cannot_decide_again(
    mini_app: FastAPI, mini_db: Path, decision: str
) -> None:
    pid = seed_proposal(mini_db, MINI_ROOT, "ORD-0009")
    client = client_of(mini_app, SECOND, MINI_A)
    assert approve(client, MINI_A, pid).json()["state"] == "AWAITING_SECOND"

    response = nothing_changed(
        mini_db,
        lambda: approve(
            client, MINI_A, pid, decision, "Changed my mind" if decision == "REJECT" else None
        ),
    )

    assert_error(response, 409, "SECOND_APPROVER_MUST_DIFFER")
    assert detail(client, MINI_A, pid)["state"] == "AWAITING_SECOND"


# --- US-26: a business with one user who may approve -----------------------------


def test_us26_a_lone_approver_is_told_that_a_second_one_must_be_named(
    mini_app: FastAPI, mini_db: Path
) -> None:
    pid = seed_proposal(mini_db, MINI_ROOT, "ORD-0009")
    state = mini_app.state.api_state
    client = client_of(mini_app, OWNER, MINI_A)
    assert detail(client, MINI_A, pid)["secondApproverMissing"] is False  # nothing is awaited yet
    assert approve(client, MINI_A, pid).json()["state"] == "AWAITING_SECOND"
    assert detail(client, MINI_A, pid)["secondApproverMissing"] is False  # another user may approve

    alone = tuple(u for u in state.users if u.merchant_id != MINI_A or u.role.value == OWNER)
    mini_app.state.api_state = replace(state, users=alone)

    shown = detail(client, MINI_A, pid)
    assert (shown["state"], shown["secondApproverMissing"]) == ("AWAITING_SECOND", True)
    listed = client.get(f"/api/merchants/{MINI_A}/proposals?state=AWAITING_SECOND").json()["data"]
    assert [p["secondApproverMissing"] for p in listed if p["proposalId"] == pid] == [True]


# --- AC-60: a rejection ----------------------------------------------------------


@pytest.mark.parametrize("role", [OWNER, ACCOUNTANT])
def test_ac60_a_rejection_with_a_reason_from_proposed(
    mini_app: FastAPI, mini_db: Path, role: str
) -> None:
    pid = seed_proposal(mini_db, MINI_ROOT, "ORD-0043")
    client = client_of(mini_app, role, MINI_C)

    response = approve(client, MINI_C, pid, "REJECT", "The carrier already paid")

    assert response.status_code == 201
    body = response.json()
    assert body["state"] == "REJECTED"
    assert body["approval"]["decision"] == "REJECT"
    assert body["approval"]["note"] == "The carrier already paid"
    assert types_of(mini_db, MINI_C, pid) == ["APPROVAL_REJECTED"]


def test_ac60_a_rejection_from_awaiting_second_by_an_approver_who_has_not_decided(
    mini_app: FastAPI, mini_db: Path
) -> None:
    pid = seed_proposal(mini_db, MINI_ROOT, "ORD-0009")
    approve(client_of(mini_app, SECOND, MINI_A), MINI_A, pid)
    owner = client_of(mini_app, OWNER, MINI_A)

    response = approve(owner, MINI_A, pid, "REJECT", "The fee schedule was right")

    assert response.status_code == 201
    assert response.json()["state"] == "REJECTED"
    assert types_of(mini_db, MINI_A, pid) == ["APPROVAL_GRANTED", "APPROVAL_REJECTED"]


# --- AC-61: a rejection needs a reason -------------------------------------------


@pytest.mark.parametrize("note", [None, "", "   ", "\t\n "])
def test_ac61_a_rejection_with_no_reason_is_422_and_changes_nothing(
    mini_app: FastAPI, mini_db: Path, note: str | None
) -> None:
    pid = seed_proposal(mini_db, MINI_ROOT, "ORD-0043")
    client = client_of(mini_app, OWNER, MINI_C)

    response = nothing_changed(mini_db, lambda: approve(client, MINI_C, pid, "REJECT", note))

    assert_error(response, 422, "VALIDATION_ERROR")
    details = response.json()["error"]["details"]
    on_note = [d for d in details if d["field"] == "note"]
    assert len(on_note) == 1
    assert on_note[0]["message"] == "A rejection needs a reason."
    if note and note.strip() == "":
        assert f'"{note}"' not in response.text  # the submitted note is not repeated
    assert detail(client, MINI_C, pid)["state"] == "PROPOSED"


def test_ac61_an_approval_needs_no_note(mini_app: FastAPI, mini_db: Path) -> None:
    pid = seed_proposal(mini_db, MINI_ROOT, "ORD-0043")
    client = client_of(mini_app, OWNER, MINI_C)
    assert approve(client, MINI_C, pid).status_code == 201


# --- AC-62: a decided proposal ---------------------------------------------------


def to_state(app: FastAPI, db: Path, state: str) -> tuple[str, TestClient, TestClient]:
    """ORD-0043's proposal of MCH-C taken to APPROVED, REJECTED or EXPORTED by the owner; returns
    its id, the owner's client and the accountant's."""
    pid = seed_proposal(db, MINI_ROOT, "ORD-0043")
    owner, accountant = client_of(app, OWNER, MINI_C), client_of(app, ACCOUNTANT, MINI_C)
    if state == "REJECTED":
        assert approve(owner, MINI_C, pid, "REJECT", "No").status_code == 201
    else:
        assert approve(owner, MINI_C, pid).status_code == 201
    if state == "EXPORTED":
        assert owner.post(f"/api/merchants/{MINI_C}/proposals/{pid}/export").status_code == 200
    return pid, owner, accountant


@pytest.mark.parametrize("state", ["APPROVED", "REJECTED", "EXPORTED"])
def test_ac62_the_same_person_repeating_the_same_decision_is_already_decided(
    mini_app: FastAPI, mini_db: Path, state: str
) -> None:
    pid, owner, _ = to_state(mini_app, mini_db, state)
    again = ("REJECT", "No") if state == "REJECTED" else ("APPROVE", None)
    response = nothing_changed(mini_db, lambda: approve(owner, MINI_C, pid, *again))
    assert_error(response, 409, "ALREADY_DECIDED")


@pytest.mark.parametrize("state", ["APPROVED", "REJECTED", "EXPORTED"])
def test_ac62_anyone_else_and_the_opposite_decision_are_invalid_state(
    mini_app: FastAPI, mini_db: Path, state: str
) -> None:
    pid, owner, accountant = to_state(mini_app, mini_db, state)
    same = ("REJECT", "No") if state == "REJECTED" else ("APPROVE", None)
    opposite = ("APPROVE", None) if state == "REJECTED" else ("REJECT", "Too late")

    by_other = nothing_changed(mini_db, lambda: approve(accountant, MINI_C, pid, *same))
    assert_error(by_other, 409, "INVALID_STATE")
    opposite_by_the_person = nothing_changed(
        mini_db, lambda: approve(owner, MINI_C, pid, *opposite)
    )
    assert_error(opposite_by_the_person, 409, "INVALID_STATE")


# --- AC-63: a proposal that cannot be decided ------------------------------------


def test_ac63_a_proposal_that_needs_a_determination_is_determination_required(
    mini_app: FastAPI, mini_db: Path
) -> None:
    pid = seed_proposal(mini_db, MINI_ROOT, "ORD-0012")  # held: nothing is stored without an answer
    with store_on(mini_db) as store:
        assert store.get_proposal(MINI_A, pid).state is ProposalState.NEEDS_DETERMINATION
    client = client_of(mini_app, OWNER, MINI_A)
    for decision, note in (("APPROVE", None), ("REJECT", "No")):
        response = nothing_changed(
            mini_db,
            lambda d=decision, n=note: approve(client, MINI_A, pid, d, n),  # type: ignore[misc]
        )
        assert_error(response, 409, "DETERMINATION_REQUIRED")


def test_ac63_a_superseded_proposal_is_invalid_state(mini_app: FastAPI, mini_db: Path) -> None:
    from mra.proposals import SYSTEM_ACTOR

    pid = seed_proposal(mini_db, MINI_ROOT, "ORD-0043")
    with store_on(mini_db) as store:
        store.supersede_if_changed(MINI_C, pid, "f" * 64, SYSTEM_ACTOR)
    client = client_of(mini_app, OWNER, MINI_C)
    response = nothing_changed(mini_db, lambda: approve(client, MINI_C, pid))
    assert_error(response, 409, "INVALID_STATE")


def test_ac63_a_deferred_proposal_is_invalid_state(mini_app: FastAPI, mini_db: Path) -> None:
    pid = seed_proposal(mini_db, MINI_ROOT, "ORD-0052")
    with store_on(mini_db) as store:
        from mra.workflow import DeterminationAnswer

        store.record_determination(
            MINI_C,
            "ORD-0052",
            "CAUSE_PENDING",
            DeterminationAnswer.DEFER,
            "later",
            actor_for(mini_app, OWNER, MINI_C),
        )
        assert store.get_proposal(MINI_C, pid).state is ProposalState.DEFERRED
    client = client_of(mini_app, OWNER, MINI_C)
    response = nothing_changed(mini_db, lambda: approve(client, MINI_C, pid))
    assert_error(response, 409, "INVALID_STATE")


# --- AC-64: a finding that changed -----------------------------------------------


def test_ac64_a_seeded_proposal_reads_unchanged_and_is_awaited_by_the_approver(
    mini_app: FastAPI, mini_db: Path
) -> None:
    pid = seed_proposal(mini_db, MINI_ROOT, "ORD-0009")
    client = client_of(mini_app, OWNER, MINI_A)
    assert detail(client, MINI_A, pid)["findingChangedSinceSnapshot"] is False
    listed = client.get(f"/api/merchants/{MINI_A}/proposals", params={"awaitingMe": "true"}).json()
    assert [p["proposalId"] for p in listed["data"]] == [pid]


def test_ac64_after_a_restart_on_a_changed_copy_the_proposal_reads_changed_and_cannot_be_decided(
    mini_app: FastAPI, mini_db: Path, tmp_path: Path
) -> None:
    from tests.api.proposal_support import changed_copy

    pid = seed_proposal(mini_db, MINI_ROOT, "ORD-0009")
    copy = changed_copy(tmp_path / "changed")
    restarted = build_app(copy, mini_db)
    client = client_of(restarted, OWNER, MINI_A)

    assert detail(client, MINI_A, pid)["findingChangedSinceSnapshot"] is True
    listed = client.get(f"/api/merchants/{MINI_A}/proposals", params={"awaitingMe": "true"}).json()
    assert listed["data"] == []

    for decision, note in (("APPROVE", None), ("REJECT", "No")):
        response = nothing_changed(
            mini_db,
            lambda d=decision, n=note: approve(client, MINI_A, pid, d, n),  # type: ignore[misc]
        )
        assert_error(response, 409, "STALE_FINDING")
    assert detail(client, MINI_A, pid)["state"] == "PROPOSED"


# --- AC-65: bad requests ---------------------------------------------------------


def test_ac65_a_proposal_the_merchant_does_not_have_is_404(
    mini_app: FastAPI, mini_db: Path
) -> None:
    client = client_of(mini_app, OWNER, MINI_C)
    response = nothing_changed(mini_db, lambda: approve(client, MINI_C, "no-such-proposal"))
    assert_error(response, 404, "NOT_FOUND")


@pytest.mark.parametrize(
    ("body", "secret"),
    [
        ({"decision": "MAYBE-LATER"}, "MAYBE-LATER"),
        ({"decision": "APPROVE", "colour": "BLUE-FIELD"}, "BLUE-FIELD"),
        ({"decision": "APPROVE", "note": "n" * 2001}, "n" * 2001),
    ],
    ids=["unknown decision", "unknown field", "note above 2,000 characters"],
)
def test_ac65_a_body_the_request_model_refuses_is_422_without_repeating_the_value(
    mini_app: FastAPI, mini_db: Path, body: dict[str, Any], secret: str
) -> None:
    pid = seed_proposal(mini_db, MINI_ROOT, "ORD-0043")
    client = client_of(mini_app, OWNER, MINI_C)
    response = nothing_changed(
        mini_db,
        lambda: client.post(f"/api/merchants/{MINI_C}/proposals/{pid}/approvals", json=body),
    )
    assert_error(response, 422, "VALIDATION_ERROR")
    assert secret not in response.text


def test_ac65_a_note_of_2000_characters_is_accepted(mini_app: FastAPI, mini_db: Path) -> None:
    pid = seed_proposal(mini_db, MINI_ROOT, "ORD-0043")
    client = client_of(mini_app, OWNER, MINI_C)
    assert approve(client, MINI_C, pid, "REJECT", "n" * 2000).status_code == 201


# --- AC-66: two at the same moment -----------------------------------------------


@pytest.mark.parametrize("order", ["ORD-0038", "ORD-0039", "ORD-0041"])
def test_ac66_two_approvers_at_once_on_a_one_approval_proposal_record_exactly_one(
    mini_app: FastAPI, mini_db: Path, order: str
) -> None:
    pid = seed_proposal(mini_db, MINI_ROOT, order)
    owner, accountant = client_of(mini_app, OWNER, MINI_B), client_of(mini_app, ACCOUNTANT, MINI_B)
    barrier = threading.Barrier(2)
    answers: list[Any] = []

    def go(client: TestClient) -> None:
        barrier.wait()
        answers.append(approve(client, MINI_B, pid))

    threads = [threading.Thread(target=go, args=(c,)) for c in (owner, accountant)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()

    assert sorted(a.status_code for a in answers) == [201, 409]
    loser = next(a for a in answers if a.status_code == 409)
    assert loser.json()["error"]["code"] == "INVALID_STATE"  # decided, and by someone else
    assert types_of(mini_db, MINI_B, pid) == ["APPROVAL_GRANTED"]
    assert detail(owner, MINI_B, pid)["state"] == "APPROVED"


# --- AC-67: awaitingMe -----------------------------------------------------------


def awaiting(client: TestClient, merchant: str) -> set[str]:
    page = client.get(
        f"/api/merchants/{merchant}/proposals", params={"awaitingMe": "true", "pageSize": 100}
    )
    assert page.status_code == 200
    return {p["proposalId"] for p in page.json()["data"]}


def test_ac67_a_designated_second_approver_sees_a_proposed_proposal_in_its_queue(
    mini_app: FastAPI, mini_db: Path
) -> None:
    pid = seed_proposal(mini_db, MINI_ROOT, "ORD-0016")
    second = client_of(mini_app, SECOND, MINI_A)
    assert awaiting(second, MINI_A) == {pid}
    assert awaiting(client_of(mini_app, OWNER, MINI_A), MINI_A) == {pid}


def test_ac67_a_person_who_has_decided_no_longer_awaits_the_proposal_the_other_still_does(
    mini_app: FastAPI, mini_db: Path
) -> None:
    pid = seed_proposal(mini_db, MINI_ROOT, "ORD-0009")
    second, owner = client_of(mini_app, SECOND, MINI_A), client_of(mini_app, OWNER, MINI_A)
    assert approve(second, MINI_A, pid).json()["state"] == "AWAITING_SECOND"
    assert awaiting(second, MINI_A) == set()
    assert awaiting(owner, MINI_A) == {pid}
    assert approve(owner, MINI_A, pid).json()["state"] == "APPROVED"
    assert awaiting(owner, MINI_A) == set()


def test_ac67_a_held_decided_and_closed_proposal_is_not_awaited_and_state_filters(
    mini_app: FastAPI, mini_db: Path
) -> None:
    held = seed_proposal(mini_db, MINI_ROOT, "ORD-0012")
    open_one = seed_proposal(mini_db, MINI_ROOT, "ORD-0013")
    rejected = seed_proposal(mini_db, MINI_ROOT, "ORD-0019")
    owner = client_of(mini_app, OWNER, MINI_A)
    assert approve(owner, MINI_A, rejected, "REJECT", "No").status_code == 201

    assert awaiting(owner, MINI_A) == {open_one}
    by_state = {
        s: {
            p["proposalId"]
            for p in owner.get(f"/api/merchants/{MINI_A}/proposals", params={"state": s}).json()[
                "data"
            ]
        }
        for s in ("NEEDS_DETERMINATION", "PROPOSED", "REJECTED")
    }
    assert by_state == {
        "NEEDS_DETERMINATION": {held},
        "PROPOSED": {open_one},
        "REJECTED": {rejected},
    }


# --- AC-68: after a restart ------------------------------------------------------


def test_ac68_approvals_rejections_and_states_are_the_same_after_a_restart(
    mini_app: FastAPI, mini_db: Path
) -> None:
    two = seed_proposal(mini_db, MINI_ROOT, "ORD-0009")
    one = seed_proposal(mini_db, MINI_ROOT, "ORD-0016")
    refused = seed_proposal(mini_db, MINI_ROOT, "ORD-0019")
    owner = client_of(mini_app, OWNER, MINI_A)
    approve(client_of(mini_app, SECOND, MINI_A), MINI_A, two)
    approve(owner, MINI_A, one)
    approve(owner, MINI_A, refused, "REJECT", "Not owed")
    before = {p: detail(owner, MINI_A, p) for p in (two, one, refused)}

    restarted = client_of(build_app(MINI_ROOT, mini_db), OWNER, MINI_A)
    after = {p: detail(restarted, MINI_A, p) for p in (two, one, refused)}

    assert after == before
    assert [after[p]["state"] for p in (two, one, refused)] == [
        "AWAITING_SECOND",
        "APPROVED",
        "REJECTED",
    ]
    assert len(after[two]["approvalsGiven"]) == 1


# --- AC-108: a reason as typed ---------------------------------------------------


def test_ac108_a_rejection_reason_is_stored_and_answered_exactly_as_typed(
    mini_app: FastAPI, mini_db: Path
) -> None:
    note = "  Không khớp hợp đồng: đã nhận đủ tiền  "
    pid = seed_proposal(mini_db, MINI_ROOT, "ORD-0043")
    owner = client_of(mini_app, OWNER, MINI_C)

    result = approve(owner, MINI_C, pid, "REJECT", note)

    assert result.status_code == 201
    assert result.json()["approval"]["note"] == note
    (record,) = detail(owner, MINI_C, pid)["approvalsGiven"]
    assert record["note"] == note
    with store_on(mini_db) as store:
        (event,) = [
            e for e in store.audit_events(MINI_C) if e.event_type.value == "APPROVAL_REJECTED"
        ]
    assert event.payload["note"] == note
    api_events = [e for e in audit_events(owner, MINI_C) if e["eventType"] == "APPROVAL_REJECTED"]
    assert api_events[0]["payload"]["note"] == note


# --- AC-188 and AC-189: nothing of the store reaches an answer -------------------


def test_ac188_an_invalid_input_from_the_store_is_a_500_with_no_store_text(
    mini_app: FastAPI, mini_db: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    pid = seed_proposal(mini_db, MINI_ROOT, "ORD-0043")
    user = user_of(mini_app, OWNER, MINI_C)

    def refuse(*args: object, **kwargs: object) -> None:
        raise InvalidInput("approval_rule is not a valid ApprovalRule (a hidden internal)")

    monkeypatch.setattr(WorkflowStore, "decide", refuse)
    client = signed_in(mini_app, user["userId"], raise_server_exceptions=False)
    response = approve(client, MINI_C, pid)

    assert_error(response, 500, "INTERNAL")
    error = response.json()["error"]
    assert error["message"] == "Something went wrong."
    assert error["details"] is None
    assert "hidden internal" not in response.text
    assert "ApprovalRule" not in response.text


@pytest.mark.parametrize("bad_id", ["bad%20id", "bad%09id", "bad%E2%80%8Bid", "bad%00id"])
def test_ac189_a_path_id_the_store_refuses_is_404_before_any_store_call(
    mini_app: FastAPI, mini_db: Path, monkeypatch: pytest.MonkeyPatch, bad_id: str
) -> None:
    user = user_of(mini_app, OWNER, MINI_C)
    seed_proposal(mini_db, MINI_ROOT, "ORD-0043")

    def must_not_be_called(*args: object, **kwargs: object) -> None:
        raise RuntimeError("the store was called for a path id it cannot hold")

    for name in ("get_proposal", "decide", "export", "record_determination_and_propose"):
        monkeypatch.setattr(WorkflowStore, name, must_not_be_called, raising=False)
    client = signed_in(mini_app, user["userId"], raise_server_exceptions=False)
    base = f"/api/merchants/{MINI_C}"

    def attempts() -> list[Any]:
        return [
            client.get(f"{base}/proposals/{bad_id}"),
            client.post(f"{base}/proposals/{bad_id}/approvals", json={"decision": "APPROVE"}),
            client.post(f"{base}/proposals/{bad_id}/export"),
            client.post(
                f"{base}/findings/{bad_id}/determinations",
                json={"answer": "ACCEPT_RULES", "note": "n"},
            ),
        ]

    for response in nothing_changed(mini_db, attempts):
        assert_error(response, 404, "NOT_FOUND")


# --- AC-193: a key of two ids ----------------------------------------------------


def seeded_with_two_ids(db: Path) -> str:
    """The one place a test builds a proposal the product never writes: the plan of ORD-0043 with a
    second finding id added to its key, stored through the store."""
    from mra.proposals import SYSTEM_ACTOR, new_proposal

    plan = plan_of(MINI_ROOT, "ORD-0043")
    new = new_proposal(plan, merchant_run(MINI_ROOT, MINI_C), run_id_of(MINI_ROOT))
    two_ids = replace(new, finding_ids=(*new.finding_ids, "ANOTHER-FINDING-ID"))
    with store_on(db) as store:
        return store.create_proposal(MINI_C, two_ids, SYSTEM_ACTOR).proposal_id


def test_ac193_a_proposal_with_a_two_id_key_reads_changed_and_cannot_be_approved(
    mini_app: FastAPI, mini_db: Path
) -> None:
    pid = seeded_with_two_ids(mini_db)
    client = client_of(mini_app, OWNER, MINI_C)
    assert detail(client, MINI_C, pid)["findingChangedSinceSnapshot"] is True
    response = nothing_changed(mini_db, lambda: approve(client, MINI_C, pid))
    assert_error(response, 409, "STALE_FINDING")


def test_ac193_plan_for_takes_the_first_id_of_a_key_of_exactly_one_id() -> None:
    from mra.core.params import DEFAULT_PARAMS
    from mra.proposals import plan_for

    run = merchant_run(MINI_ROOT, MINI_C)
    plan = plan_of(MINI_ROOT, "ORD-0043")
    (finding_id,) = plan.finding_ids
    assert plan_for(run, (finding_id,), None, DEFAULT_PARAMS) == plan
    assert plan_for(run, (finding_id, "ANOTHER-FINDING-ID"), None, DEFAULT_PARAMS) is None
    assert plan_for(run, (), None, DEFAULT_PARAMS) is None
    assert plan_for(run, ("NO-SUCH-FINDING",), None, DEFAULT_PARAMS) is None


# --- AC-97, AC-98, AC-103, AC-105: who may write ---------------------------------


def test_ac98_a_proposal_of_another_merchant_is_404_through_the_users_own_path(
    mini_app: FastAPI, mini_db: Path
) -> None:
    other = seed_proposal(mini_db, MINI_ROOT, "ORD-0043")  # MCH-C's
    owner_a = client_of(mini_app, OWNER, MINI_A)

    def attempts() -> list[Any]:
        base = f"/api/merchants/{MINI_A}"
        return [
            owner_a.get(f"{base}/proposals/{other}"),
            approve(owner_a, MINI_A, other),
            owner_a.post(f"{base}/proposals/{other}/export"),
        ]

    for response in nothing_changed(mini_db, attempts):
        assert_error(response, 404, "NOT_FOUND")


def test_ac97_a_user_of_another_merchant_is_forbidden_on_the_write_routes(
    mini_app: FastAPI, mini_db: Path
) -> None:
    pid = seed_proposal(mini_db, MINI_ROOT, "ORD-0043")
    owner_a = client_of(mini_app, OWNER, MINI_A)
    base = f"/api/merchants/{MINI_C}"

    def attempts() -> list[Any]:
        return [
            approve(owner_a, MINI_C, pid),
            owner_a.post(f"{base}/proposals/{pid}/export"),
            owner_a.post(
                f"{base}/findings/ORD-0012/determinations",
                json={"answer": "ACCEPT_RULES", "note": "n"},
            ),
        ]

    for response in nothing_changed(mini_db, attempts):
        assert_error(response, 403, "FORBIDDEN_MERCHANT")


@pytest.mark.parametrize("granted", [False, True], ids=["no consent", "consent granted"])
def test_ac103_bank_staff_are_forbidden_on_every_write_route_with_or_without_consent(
    mini_app: FastAPI, mini_db: Path, granted: bool
) -> None:
    pid = seed_proposal(mini_db, MINI_ROOT, "ORD-0043")
    if granted:
        with store_on(mini_db) as store:
            store.record_consent(
                MINI_C,
                ConsentPurpose.BANK_ADVISORY,
                ConsentDecision.GRANT,
                "v1",
                actor_for(mini_app, OWNER, MINI_C),
            )
    bank = bank_client(mini_app)
    base = f"/api/merchants/{MINI_C}"

    def attempts() -> list[Any]:
        return [
            approve(bank, MINI_C, pid),
            approve(bank, MINI_C, pid, "REJECT", "No"),
            approve(bank, MINI_C, "no-such-proposal"),
            bank.post(f"{base}/proposals/{pid}/export"),
            bank.post(
                f"{base}/findings/ORD-0012/determinations",
                json={"answer": "ACCEPT_RULES", "note": "n"},
            ),
        ]

    for response in nothing_changed(mini_db, attempts):
        assert_error(response, 403, "FORBIDDEN_MERCHANT")


def test_ac105_a_visitor_with_no_cookie_is_401_on_the_proposal_routes(
    mini_app: FastAPI, mini_db: Path
) -> None:
    pid = seed_proposal(mini_db, MINI_ROOT, "ORD-0043")
    visitor = anonymous(mini_app)
    base = f"/api/merchants/{MINI_C}"

    def attempts() -> list[Any]:
        return [
            visitor.get(f"{base}/proposals"),
            visitor.get(f"{base}/proposals/{pid}"),
            visitor.post(f"{base}/proposals/{pid}/approvals", json={"decision": "APPROVE"}),
            visitor.post(f"{base}/proposals/{pid}/export"),
            visitor.post(
                f"{base}/findings/ORD-0012/determinations",
                json={"answer": "ACCEPT_RULES", "note": "n"},
            ),
        ]

    for response in nothing_changed(mini_db, attempts):
        assert_error(response, 401, "NOT_SIGNED_IN")
