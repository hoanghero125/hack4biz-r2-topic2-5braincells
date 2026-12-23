"""F20 and the F11 return through the API, in engine mode over the mini data set.

ORD-0043 (MCH-C) is a carrier claim of VND 383,000 with one approval; ORD-0008 (MCH-A) is a
double capture of VND 300,000 refunded with a book entry, two approvals (mini README). A claim
closes on an approver's reason here (the mini statement has no later credit); the reversal closes
on its four legs. Every step is in the merchant's audit trail with the person who took it.
"""

from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from fastapi import FastAPI
from fastapi.testclient import TestClient

from mra.api.assembly import days_open
from tests.api.proposal_support import (
    ACCOUNTANT,
    MINI_A,
    MINI_C,
    MINI_ROOT,
    OWNER,
    SECOND,
    approve,
    audit_events,
    build_app,
    client_of,
    finding_of,
    seed_proposal,
)
from tests.api.route_support import BANK, assert_not_available
from tests.api.support import assert_error, signed_in

LEGS = ["CUSTOMER_REFUND", "FEES", "BOOKS", "CHARGEBACK"]


def path(merchant: str, pid: str, step: str = "") -> str:
    return f"/api/merchants/{merchant}/proposals/{pid}" + (f"/{step}" if step else "")


def setup(tmp_path: Path) -> tuple[FastAPI, Path]:
    db = tmp_path / "w.sqlite3"
    return build_app(MINI_ROOT, db), db


def approved_claim(app: FastAPI, db: Path) -> tuple[str, TestClient]:
    pid = seed_proposal(db, MINI_ROOT, "ORD-0043")
    owner = client_of(app, OWNER, MINI_C)
    assert approve(owner, MINI_C, pid).json()["state"] == "APPROVED"
    return pid, owner


def approved_reversal(app: FastAPI, db: Path) -> str:
    pid = seed_proposal(db, MINI_ROOT, "ORD-0008")
    assert approve(client_of(app, SECOND, MINI_A), MINI_A, pid).json()["state"] == (
        "AWAITING_SECOND"
    )
    assert approve(client_of(app, OWNER, MINI_A), MINI_A, pid).json()["state"] == "APPROVED"
    return pid


def events_of(client: TestClient, merchant: str, pid: str) -> list[tuple[str, str]]:
    return [
        (e["eventType"], e["actorDisplayName"])
        for e in audit_events(client, merchant, subjectId=pid)
    ]


# --- the lifecycle on every proposal ----------------------------------------------------------


def test_a_proposal_carries_its_lifecycle_stage_its_kind_of_closing_and_days_open(
    tmp_path: Path,
) -> None:
    app, db = setup(tmp_path)
    pid = seed_proposal(db, MINI_ROOT, "ORD-0043")
    body = client_of(app, OWNER, MINI_C).get(path(MINI_C, pid)).json()
    assert body["state"] == "PROPOSED"
    assert body["lifecycle"] == "AWAITING_APPROVAL"
    assert body["closureKind"] == "CLAIM"
    assert body["daysOpen"] == 0
    assert body["legs"] == [] and body["replies"] == []
    assert body["sentAt"] is None and body["closedAt"] is None


def test_days_open_counts_calendar_days_in_package_time_until_closing_or_now() -> None:
    created = datetime(2026, 12, 18, 16, 30, tzinfo=UTC)  # 23:30 on 18 December, package time
    assert days_open(created, None, datetime(2026, 12, 18, 17, 30, tzinfo=UTC)) == 1
    assert days_open(created, None, datetime(2026, 12, 21, 2, 0, tzinfo=UTC)) == 3
    closed = datetime(2026, 12, 19, 1, 0, tzinfo=UTC)
    assert days_open(created, closed, datetime(2026, 12, 30, tzinfo=UTC)) == 1


# --- a claim: sent, the partner's reply, closed by an approver with a reason ------------------


def test_a_claim_is_sent_answered_and_closed_with_every_step_in_the_trail(tmp_path: Path) -> None:
    app, db = setup(tmp_path)
    pid, owner = approved_claim(app, db)
    accountant = client_of(app, ACCOUNTANT, MINI_C)

    sent = accountant.post(path(MINI_C, pid, "sent"), json={"note": "Gửi qua cổng của hãng"})
    assert sent.status_code == 200
    assert (sent.json()["state"], sent.json()["lifecycle"]) == ("SENT", "SENT")
    assert sent.json()["sentBy"]

    reply = accountant.post(
        path(MINI_C, pid, "replies"),
        json={"outcome": "ACCEPTED", "note": "Hãng xác nhận chuyển trong 5 ngày làm việc"},
    )
    assert reply.status_code == 200
    (recorded,) = reply.json()["replies"]
    assert recorded["outcome"] == "ACCEPTED"
    assert recorded["displayName"] and recorded["recordedAt"]

    assert_error(owner.post(path(MINI_C, pid, "close"), json={}), 422, "VALIDATION_ERROR")
    closed = owner.post(path(MINI_C, pid, "close"), json={"reason": "Đã nhận đủ tiền"})
    assert closed.status_code == 200
    body = closed.json()
    assert (body["state"], body["lifecycle"], body["closeBasis"]) == (
        "CLOSED",
        "CLOSED",
        "APPROVER",
    )
    assert body["closeReason"] == "Đã nhận đủ tiền" and body["closedBy"]

    kinds = [kind for kind, _ in events_of(owner, MINI_C, pid)]
    assert kinds[-3:] == ["PROPOSAL_SENT", "PARTNER_REPLY_RECORDED", "PROPOSAL_CLOSED"]
    assert all(name for _, name in events_of(owner, MINI_C, pid))
    assert finding_of(owner, MINI_C, "ORD-0043")["state"] == "CLOSED"


def test_an_approved_claim_keeps_its_finding_in_hand_until_closed(tmp_path: Path) -> None:
    app, db = setup(tmp_path)
    pid, owner = approved_claim(app, db)
    owner.post(path(MINI_C, pid, "export"))
    assert finding_of(owner, MINI_C, "ORD-0043")["state"] == "PROPOSED"
    client_of(app, ACCOUNTANT, MINI_C).post(path(MINI_C, pid, "sent"), json={})
    assert finding_of(owner, MINI_C, "ORD-0043")["state"] == "PROPOSED"


def test_a_case_that_is_not_approved_cannot_be_marked_sent(tmp_path: Path) -> None:
    app, db = setup(tmp_path)
    pid = seed_proposal(db, MINI_ROOT, "ORD-0043")
    response = client_of(app, ACCOUNTANT, MINI_C).post(path(MINI_C, pid, "sent"), json={})
    assert_error(response, 409, "INVALID_STATE")


def test_the_bank_cannot_take_a_step_of_a_merchants_case(tmp_path: Path) -> None:
    app, db = setup(tmp_path)
    pid, owner = approved_claim(app, db)
    response = client_of(app, BANK).post(path(MINI_C, pid, "sent"), json={})
    assert_error(response, 403, "FORBIDDEN_MERCHANT")
    owner.post(path(MINI_C, pid, "sent"), json={})
    for outsider in (client_of(app, BANK), client_of(app, OWNER, MINI_A)):
        response = outsider.post(path(MINI_C, pid, "close"), json={"reason": "x"})
        assert_error(response, 403, "FORBIDDEN_MERCHANT")
    assert owner.get(path(MINI_C, pid)).json()["state"] == "SENT"


# --- a reversal: four legs, then closed -----------------------------------------------------


def test_a_reversal_closes_only_when_its_four_legs_are_marked(tmp_path: Path) -> None:
    app, db = setup(tmp_path)
    pid = approved_reversal(app, db)
    # MCH-A has an owner and a second approver: the owner prepares, the second approver closes.
    owner, second = client_of(app, OWNER, MINI_A), client_of(app, SECOND, MINI_A)
    body = owner.post(path(MINI_A, pid, "sent"), json={}).json()
    assert body["closureKind"] == "REVERSAL"
    assert [(g["leg"], g["status"]) for g in body["legs"]] == [(leg, "OPEN") for leg in LEGS]

    assert_error(second.post(path(MINI_A, pid, "close"), json={}), 409, "INVALID_STATE")
    for leg in LEGS[:3]:
        marked = owner.post(path(MINI_A, pid, "legs"), json={"leg": leg, "status": "DONE"})
        assert marked.status_code == 200
    last = owner.post(
        path(MINI_A, pid, "legs"),
        json={"leg": "CHARGEBACK", "status": "NOT_APPLICABLE", "note": "Không phát sinh"},
    ).json()
    legs = {g["leg"]: g for g in last["legs"]}
    assert legs["CHARGEBACK"]["status"] == "NOT_APPLICABLE"
    assert legs["CHARGEBACK"]["note"] == "Không phát sinh"
    assert legs["CHARGEBACK"]["displayName"] and legs["CHARGEBACK"]["recordedAt"]

    closed = second.post(path(MINI_A, pid, "close"), json={}).json()
    assert (closed["state"], closed["closeBasis"]) == ("CLOSED", "LEGS")
    kinds = [kind for kind, _ in events_of(owner, MINI_A, pid)]
    assert kinds.count("LEG_RECORDED") == 4 and kinds[-1] == "PROPOSAL_CLOSED"


def test_a_refund_step_already_done_is_refused_a_second_time(tmp_path: Path) -> None:
    app, db = setup(tmp_path)
    pid = approved_reversal(app, db)
    owner = client_of(app, OWNER, MINI_A)
    owner.post(path(MINI_A, pid, "sent"), json={})
    refunded = {"leg": "CUSTOMER_REFUND", "status": "DONE"}
    assert owner.post(path(MINI_A, pid, "legs"), json=refunded).status_code == 200
    before = events_of(owner, MINI_A, pid)
    assert_error(owner.post(path(MINI_A, pid, "legs"), json=refunded), 409, "INVALID_STATE")
    assert events_of(owner, MINI_A, pid) == before


def test_an_unknown_leg_is_refused(tmp_path: Path) -> None:
    app, db = setup(tmp_path)
    pid = approved_reversal(app, db)
    owner = client_of(app, OWNER, MINI_A)
    owner.post(path(MINI_A, pid, "sent"), json={})
    response = owner.post(path(MINI_A, pid, "legs"), json={"leg": "TAX", "status": "DONE"})
    assert_error(response, 422, "VALIDATION_ERROR")


# --- a return sends the case back to drafting; the preparer resubmits it --------------------


def test_a_returned_case_is_back_in_drafting_and_is_resubmitted_as_a_new_proposal(
    tmp_path: Path,
) -> None:
    app, db = setup(tmp_path)
    pid = seed_proposal(db, MINI_ROOT, "ORD-0043")
    owner, accountant = client_of(app, OWNER, MINI_C), client_of(app, ACCOUNTANT, MINI_C)
    returned = approve(owner, MINI_C, pid, "REJECT", "Thiếu biên bản đối soát của hãng")
    assert returned.json()["state"] == "REJECTED"
    assert owner.get(path(MINI_C, pid)).json()["lifecycle"] == "DRAFT"
    # it still waits for a person, so it stays among the cases to act on
    assert finding_of(owner, MINI_C, "ORD-0043")["state"] == "PROPOSED"

    again = accountant.post(path(MINI_C, pid, "resubmit"), json={"note": "Đã bổ sung biên bản"})
    assert again.status_code == 201
    fresh: dict[str, Any] = again.json()
    assert fresh["proposalId"] != pid
    assert (fresh["state"], fresh["approvalsGiven"]) == ("PROPOSED", [])
    assert owner.get(path(MINI_C, pid)).json()["state"] == "SUPERSEDED"
    finding = finding_of(owner, MINI_C, "ORD-0043")
    assert (finding["state"], finding["proposalId"]) == ("PROPOSED", fresh["proposalId"])
    assert events_of(owner, MINI_C, pid)[-1][0] == "PROPOSAL_RESUBMITTED"
    # the order names both, so the case's history can show the returned one too
    order = owner.get(f"/api/merchants/{MINI_C}/orders/ORD-0043").json()
    assert order["proposalIds"] == [pid, fresh["proposalId"]]


def test_only_a_returned_case_can_be_resubmitted(tmp_path: Path) -> None:
    app, db = setup(tmp_path)
    pid = seed_proposal(db, MINI_ROOT, "ORD-0043")
    response = client_of(app, ACCOUNTANT, MINI_C).post(path(MINI_C, pid, "resubmit"), json={})
    assert_error(response, 409, "INVALID_STATE")


# --- the open cases, sorted by how long they have been open ---------------------------------


def test_the_open_cases_list_leaves_out_closed_ones_and_sorts_by_days_open(
    tmp_path: Path,
) -> None:
    app, db = setup(tmp_path)
    pid, owner = approved_claim(app, db)
    other = seed_proposal(db, MINI_ROOT, "ORD-0048")
    client_of(app, ACCOUNTANT, MINI_C).post(path(MINI_C, pid, "sent"), json={})
    owner.post(path(MINI_C, pid, "close"), json={"reason": "Đã nhận đủ tiền"})
    opened = owner.get(
        f"/api/merchants/{MINI_C}/proposals", params={"open": "true", "sortBy": "daysOpen"}
    ).json()["data"]
    ids = {p["proposalId"] for p in opened}
    assert pid not in ids and other in ids
    assert all(p["lifecycle"] in ("DRAFT", "AWAITING_APPROVAL", "APPROVED", "SENT") for p in opened)


# --- sample mode stores nothing ----------------------------------------------------------------


def test_every_new_step_answers_not_available_in_sample_mode(sample_app: Any) -> None:
    owner = signed_in(sample_app, "DEMO-USER-A-OWNER")
    pid = owner.get("/api/merchants/DEMO-SHOP-A/proposals").json()["data"][0]["proposalId"]
    for step, body in (
        ("sent", {}),
        ("replies", {"outcome": "ACCEPTED", "note": "x"}),
        ("legs", {"leg": "FEES", "status": "DONE"}),
        ("close", {"reason": "x"}),
        ("resubmit", {}),
    ):
        assert_not_available(owner.post(path("DEMO-SHOP-A", pid, step), json=body))


def test_a_step_marked_not_applicable_needs_a_note(tmp_path: Path) -> None:
    app, db = setup(tmp_path)
    pid = approved_reversal(app, db)
    owner = client_of(app, OWNER, MINI_A)
    owner.post(path(MINI_A, pid, "sent"), json={})
    for body in (
        {"leg": "FEES", "status": "NOT_APPLICABLE"},
        {"leg": "FEES", "status": "NOT_APPLICABLE", "note": "   "},
    ):
        response = owner.post(path(MINI_A, pid, "legs"), json=body)
        assert_error(response, 422, "VALIDATION_ERROR")
