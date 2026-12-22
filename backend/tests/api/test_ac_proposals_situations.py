"""AC-70 (on the package), AC-109 to AC-118: the four demonstration situations and the edge case,
end to end through the API, on the organisers' package and on their twins in the mini data set.

Each starts from a database with nothing in it on which the creation command has run once: the
finding, the proposal, the approvals by two different people where two are needed, the export pack,
the audit trail and its verification. The organisers' package is used through `data_root` (the
tests skip without it); the mini twins run everywhere. The figures are the ones of the situations'
write-up and of the mini README, worked out in the comments beside them. Only ids, codes, counts and
amounts are asserted; no personal data of the package is read or printed.
"""

import contextlib
import io
import re
from pathlib import Path
from typing import Any, NamedTuple

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from mra.cli import main
from tests.api.proposal_support import (
    ACCOUNTANT,
    MINI_A,
    MINI_B,
    MINI_C,
    MINI_ROOT,
    OWNER,
    SECOND,
    approve,
    audit_events,
    build_app,
    client_of,
    finding_of,
    findings_of,
    report_of,
    run_create,
    store_on,
    user_of,
)
from tests.api.route_support import db_rows, db_state
from tests.api.support import Json, assert_error
from tests.core.assess_builders import load_data_run


class World(NamedTuple):
    """An app over a package, its database, and the package folder; the command has run once."""

    app: FastAPI
    db: Path
    root: Path


@pytest.fixture
def mini_world(mini_app: FastAPI, mini_db: Path) -> World:
    run = run_create(MINI_ROOT, mini_db)
    assert run.code == 0, run.out + run.err
    return World(mini_app, mini_db, MINI_ROOT)


@pytest.fixture(scope="module")
def org_world(data_root: Path, tmp_path_factory: pytest.TempPathFactory) -> World:
    """The package with a database of its own for this module, the command run once. The
    situations below use different merchants and different proposals, so they share it."""
    db = tmp_path_factory.mktemp("org-situations") / "workflow.sqlite3"
    run = run_create(data_root, db)
    assert run.code == 0, run.err
    return World(build_app(data_root, db), db, data_root)


# --- helpers --------------------------------------------------------------------------------------


def order_of(client: TestClient, merchant: str, order: str) -> Json:
    response = client.get(f"/api/merchants/{merchant}/orders/{order}")
    assert response.status_code == 200, response.text
    body: Json = response.json()
    return body


def proposal_of(client: TestClient, merchant: str, pid: str) -> Json:
    response = client.get(f"/api/merchants/{merchant}/proposals/{pid}")
    assert response.status_code == 200
    body: Json = response.json()
    return body


def export(client: TestClient, merchant: str, pid: str) -> Json:
    response = client.post(f"/api/merchants/{merchant}/proposals/{pid}/export")
    assert response.status_code == 200, response.text
    pack: Json = response.json()
    return pack


def trail(client: TestClient, merchant: str, pid: str) -> list[Json]:
    return audit_events(client, merchant, subjectType="PROPOSAL", subjectId=pid)


def kinds(events: list[Json]) -> list[tuple[str, str]]:
    return [(e["eventType"], e["actorKind"]) for e in events]


def verify_head(db: Path, head: str, merchant: str) -> None:
    """The pack's head is a position and hash of the merchant's own trail."""
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        code = main(["audit", "verify", "--db", str(db), "--merchant", merchant, "--expect", head])
    assert code == 0, out.getvalue()
    assert out.getvalue().startswith("AUDIT CHAIN OK")
    assert head in out.getvalue() and "found" in out.getvalue()


def lines_of(proposal: Json) -> list[tuple[str, str, int, int]]:
    return [
        (j["orderId"], j["account"], j["debitVnd"], j["creditVnd"])
        for j in proposal["journalLines"]
    ]


def determine(client: TestClient, merchant: str, finding: str, answer: str) -> Any:
    return client.post(
        f"/api/merchants/{merchant}/findings/{finding}/determinations",
        json={"answer": answer, "note": "Checked against the bank statement"},
    )


def proposal_id_of(client: TestClient, merchant: str, order: str) -> str:
    pid = order_of(client, merchant, order)["proposal"]["proposalId"]
    assert isinstance(pid, str)
    return pid


# --- situation 1: money at risk -------------------------------------------------------------------


SITUATION_1: dict[str, dict[str, Any]] = {
    # org MCH-018 ORD-00047: net 418,460, expected 14 September, grace 15 September
    "org": dict(
        world="org_world",
        merchant="MCH-018",
        order="ORD-00047",
        amount=418_460,
        expected="2026-09-14",
        grace="2026-09-15",
        date_text="14/09/2026",
    ),
    # mini MCH-C ORD-0043: net 383,000, 8 September + 7 business days = 17 September, grace 18
    "mini": dict(
        world="mini_world",
        merchant=MINI_C,
        order="ORD-0043",
        amount=383_000,
        expected="2026-09-17",
        grace="2026-09-18",
        date_text="17/09/2026",
    ),
}


@pytest.mark.parametrize("name", list(SITUATION_1))
def test_ac109_and_ac114_money_at_risk_from_finding_to_verified_export(
    name: str, request: pytest.FixtureRequest
) -> None:
    spec = SITUATION_1[name]
    world: World = request.getfixturevalue(str(spec["world"]))
    merchant, order, amount = str(spec["merchant"]), str(spec["order"]), int(spec["amount"])
    accountant = client_of(world.app, ACCOUNTANT, merchant)

    detail = order_of(accountant, merchant, order)
    assert (detail["rootCause"], detail["differenceType"], detail["exposureVnd"]) == (
        "COD_NOT_REMITTED",
        "LOSS",
        amount,
    )
    assert (detail["expectedPayoutDate"], detail["graceEnds"], detail["insideWindow"]) == (
        spec["expected"],
        spec["grace"],
        False,
    )
    assert detail["proposal"]["state"] == "PROPOSED"
    pid = detail["proposal"]["proposalId"]

    proposal = proposal_of(accountant, merchant, pid)
    assert proposal["components"] == ["CLAIM"]
    assert (proposal["recipientKind"], proposal["recipientRef"], proposal["ownerTeam"]) == (
        "CARRIER",
        "JNT",
        "carrier_ops",
    )
    assert proposal["actionAmountVnd"] == amount
    assert proposal["changesBooks"] is False
    assert (proposal["approvalsRequired"], proposal["approvalRule"]) == (1, "SINGLE_APPROVAL")
    assert proposal["journalLines"] == [] and proposal["referenceDates"] == []
    assert str(spec["date_text"]) in proposal["draft"]["en"]  # the contract's expected date

    result = approve(accountant, merchant, pid)
    assert result.status_code == 201 and result.json()["state"] == "APPROVED"
    pack = export(accountant, merchant, pid)
    assert len(pack["approvals"]) == 1
    assert pack["approvals"][0]["role"] == ACCOUNTANT
    assert pack["actionAmountVnd"] == amount

    events = trail(accountant, merchant, pid)
    assert kinds(events) == [
        ("PROPOSAL_CREATED", "SYSTEM"),
        ("APPROVAL_GRANTED", "USER"),
        ("PROPOSAL_EXPORTED", "USER"),
    ]
    with store_on(world.db) as store:
        granted = [
            e for e in store.audit_events(merchant) if e.event_type.value == "APPROVAL_GRANTED"
        ][0]
    assert granted.payload["action_amount_vnd"] == amount
    assert granted.payload["approval_rule"] == "SINGLE_APPROVAL"
    assert pack["head"] == f"{events[-1]['sequence']}:{events[-1]['hash']}"
    verify_head(world.db, pack["head"], merchant)


# --- situation 2: customer money ----------------------------------------------------


def test_ac110_customer_money_with_two_different_approvers_on_the_organisers_package(
    org_world: World,
) -> None:
    merchant, order = "MCH-011", "ORD-00373"
    accountant, owner = (client_of(org_world.app, r, merchant) for r in (ACCOUNTANT, OWNER))

    detail = order_of(accountant, merchant, order)
    assert (detail["rootCause"], detail["differenceType"]) == ("DUPLICATE_CAPTURE", "EXCESS")
    position = detail["moneyPosition"]
    # 1,845,614 received against 922,807 owed: exposure 922,807 - 1,845,614
    assert (position["entitlementVnd"], position["moneyReceivedVnd"], position["exposureVnd"]) == (
        922_807,
        1_845_614,
        -922_807,
    )
    queue = findings_of(accountant, merchant)
    assert [f["orderId"] for f in queue[:2]] == [
        order,
        "ORD-00700",
    ]  # customer money first (922,807; 797,240)

    pid = detail["proposal"]["proposalId"]
    proposal = proposal_of(accountant, merchant, pid)
    assert proposal["components"] == ["REFUND_CUSTOMER", "BOOK_CORRECTION"]
    assert (proposal["recipientKind"], proposal["recipientRef"], proposal["ownerTeam"]) == (
        "CUSTOMER",
        None,
        "payment_ops",
    )
    assert proposal["actionAmountVnd"] == 931_000  # 922,807 refunded + 8,193 fee
    assert (proposal["approvalsRequired"], proposal["approvalRule"]) == (2, "CHANGES_BOOKS")
    assert lines_of(proposal) == [
        (order, "112", 922_807, 0),
        (order, "642", 8_193, 0),
        (order, "3387", 0, 931_000),
    ]
    (reference,) = proposal["referenceDates"]
    # the second capture's day, 14 September 2026, plus 60 calendar days
    assert (reference["kind"], reference["date"], reference["isLegal"]) == (
        "LEGAL_COMPLAINT_UNTIL",
        "2026-11-13",
        True,
    )
    assert reference["source"].startswith("Circular 15/2024/TT-NHNN, Article 6")

    first = approve(accountant, merchant, pid)
    assert first.json()["state"] == "AWAITING_SECOND"
    again = approve(accountant, merchant, pid)
    assert_error(again, 409, "SECOND_APPROVER_MUST_DIFFER")
    second = approve(owner, merchant, pid)
    assert second.json()["state"] == "APPROVED"

    pack = export(owner, merchant, pid)
    names = {u: user_of(org_world.app, u, merchant) for u in (ACCOUNTANT, OWNER)}
    assert [(a["userId"], a["role"]) for a in pack["approvals"]] == [
        (names[ACCOUNTANT]["userId"], ACCOUNTANT),
        (names[OWNER]["userId"], OWNER),
    ]
    events = trail(owner, merchant, pid)
    assert [e["eventType"] for e in events] == [
        "PROPOSAL_CREATED",
        "APPROVAL_GRANTED",
        "APPROVAL_GRANTED",
        "PROPOSAL_EXPORTED",
    ]
    assert len({e["actorId"] for e in events if e["eventType"] == "APPROVAL_GRANTED"}) == 2
    verify_head(org_world.db, pack["head"], merchant)


def test_ac115_the_double_capture_on_mini_is_approved_by_two_people_in_either_order(
    mini_world: World,
) -> None:
    owner, second = (
        client_of(mini_world.app, OWNER, MINI_A),
        client_of(mini_world.app, SECOND, MINI_A),
    )
    detail = order_of(owner, MINI_A, "ORD-0008")
    assert (detail["rootCause"], detail["differenceType"], detail["exposureVnd"]) == (
        "DUPLICATE_CAPTURE",
        "EXCESS",
        -297_360,
    )  # 297,360 owed - 594,720 received
    pid = detail["proposal"]["proposalId"]
    proposal = proposal_of(owner, MINI_A, pid)
    assert proposal["components"] == ["REFUND_CUSTOMER", "BOOK_CORRECTION"]
    assert proposal["actionAmountVnd"] == 300_000  # one capture's amount
    assert (proposal["approvalsRequired"], proposal["approvalRule"]) == (2, "CHANGES_BOOKS")
    assert (
        sum(j["debitVnd"] for j in proposal["journalLines"])
        == 300_000
        == sum(j["creditVnd"] for j in proposal["journalLines"])
    )
    (reference,) = proposal["referenceDates"]
    assert (reference["kind"], reference["isLegal"]) == ("LEGAL_COMPLAINT_UNTIL", True)

    assert approve(second, MINI_A, pid).json()["state"] == "AWAITING_SECOND"
    assert_error(approve(second, MINI_A, pid), 409, "SECOND_APPROVER_MUST_DIFFER")
    assert approve(owner, MINI_A, pid).json()["state"] == "APPROVED"
    pack = export(owner, MINI_A, pid)
    assert [a["role"] for a in pack["approvals"]] == [SECOND, OWNER]
    verify_head(mini_world.db, pack["head"], MINI_A)


def test_ac115_the_owner_may_go_first_and_the_second_approver_second(mini_world: World) -> None:
    owner, second = (
        client_of(mini_world.app, OWNER, MINI_A),
        client_of(mini_world.app, SECOND, MINI_A),
    )
    pid = proposal_id_of(owner, MINI_A, "ORD-0008")
    assert approve(owner, MINI_A, pid).json()["state"] == "AWAITING_SECOND"
    assert_error(approve(owner, MINI_A, pid), 409, "SECOND_APPROVER_MUST_DIFFER")
    assert approve(second, MINI_A, pid).json()["state"] == "APPROVED"


# --- situation 3: no loss, no chase -------------------------------------------------


def test_ac111_a_payment_still_inside_its_window_is_watched_and_never_proposed(
    data_root: Path, tmp_path: Path
) -> None:
    merchant, order = "MCH-018", "ORD-02186"
    db = tmp_path / "workflow.sqlite3"
    app = build_app(data_root, db)
    accountant = client_of(app, ACCOUNTANT, merchant)
    detail = order_of(accountant, merchant, order)
    assert detail["rootCause"] == "IN_TRANSIT" and detail["differenceType"] == "DELAY"
    assert detail["exposureVnd"] == 0
    assert (detail["contractualNetVnd"], detail["expectedPayoutDate"], detail["graceEnds"]) == (
        120_990,
        "2026-12-02",
        "2026-12-03",
    )
    assert detail["insideWindow"] is True
    assert detail["proposal"] is None  # before the command
    run = run_create(data_root, db)
    assert run.code == 0, run.err
    assert order_of(accountant, merchant, order)["proposal"] is None  # and after it


def test_ac111_the_waiting_order_is_in_the_watch_list_with_the_date_to_look_again(
    org_world: World,
) -> None:
    merchant = "MCH-018"
    client = client_of(org_world.app, ACCOUNTANT, merchant)
    watching = findings_of(client, merchant, state="WATCHING")
    assert len(watching) == 6
    (entry,) = [f for f in watching if f["orderId"] == "ORD-02186"]
    assert (entry["exposureVnd"], entry["proposalId"]) == (0, None)
    assert entry["waiting"] == {
        "stillDueVnd": 120_990,
        "recheckDate": "2026-12-04",
        "noRecheckReason": None,
    }
    # nothing about it can be decided: no proposal, a determination is refused, no event names it
    assert_error(
        determine(client, merchant, entry["findingId"], "ACCEPT_RULES"), 409, "INVALID_STATE"
    )
    assert_error(approve(client, merchant, "no-proposal-for-it"), 404, "NOT_FOUND")
    for event in audit_events(client, merchant):
        assert "ORD-02186" not in str(event) and entry["findingId"] not in str(event)


def test_ac116_the_mini_waits_are_watched_and_have_no_proposal_and_no_event(
    mini_world: World,
) -> None:
    for merchant, order in ((MINI_B, "ORD-0028"), (MINI_C, "ORD-0054"), (MINI_C, "ORD-0045")):
        client = client_of(mini_world.app, OWNER, merchant)
        detail = order_of(client, merchant, order)
        assert (detail["rootCause"], detail["differenceType"], detail["exposureVnd"]) == (
            "IN_TRANSIT",
            "DELAY",
            0,
        )
        assert detail["proposal"] is None
        entry = finding_of(client, merchant, order)
        assert entry["state"] == "WATCHING" and entry["proposalId"] is None
        for event in audit_events(client, merchant):
            assert order not in str(event) and entry["findingId"] not in str(event)


# --- situation 4: books wrong, money right ------------------------------------------


SITUATION_4: dict[str, dict[str, Any]] = {
    # org MCH-030 (a household) ORD-02095: book gap 6,712
    "org": dict(world="org_world", merchant="MCH-030", order="ORD-02095", gap=6_712),
    # mini MCH-A (a household) ORD-0009: 6,000 charged less 4,400 booked
    "mini": dict(world="mini_world", merchant=MINI_A, order="ORD-0009", gap=1_600),
}


@pytest.mark.parametrize("name", list(SITUATION_4))
def test_ac112_and_ac117_books_wrong_money_right_second_approver_first_then_the_owner(
    name: str, request: pytest.FixtureRequest
) -> None:
    spec = SITUATION_4[name]
    world: World = request.getfixturevalue(str(spec["world"]))
    merchant, order, gap = str(spec["merchant"]), str(spec["order"]), int(spec["gap"])
    second, owner = client_of(world.app, SECOND, merchant), client_of(world.app, OWNER, merchant)

    detail = order_of(owner, merchant, order)
    assert (detail["rootCause"], detail["differenceType"], detail["exposureVnd"]) == (
        "STALE_FEE_SCHEDULE",
        "BOOKKEEPING",
        0,
    )
    assert detail["findings"][0]["bookGapVnd"] == gap
    pid = detail["proposal"]["proposalId"]
    proposal = proposal_of(owner, merchant, pid)
    assert proposal["components"] == ["BOOK_CORRECTION"]  # and no CLAIM
    assert (proposal["recipientKind"], proposal["ownerTeam"]) == ("INTERNAL", "merchant_finance")
    assert proposal["actionAmountVnd"] == gap
    assert (proposal["approvalsRequired"], proposal["approvalRule"]) == (2, "CHANGES_BOOKS")
    assert lines_of(proposal) == [(order, "642", gap, 0), (order, "131", 0, gap)]
    assert proposal["referenceDates"] == []

    first = approve(second, merchant, pid)
    assert first.status_code == 201 and first.json()["state"] == "AWAITING_SECOND"  # not a refusal
    assert approve(owner, merchant, pid).json()["state"] == "APPROVED"

    pack = export(owner, merchant, pid)
    second_user, owner_user = (
        user_of(world.app, SECOND, merchant),
        user_of(world.app, OWNER, merchant),
    )
    assert [(a["displayName"], a["role"]) for a in pack["approvals"]] == [
        (f"Second approver {merchant}", SECOND),
        (f"Owner {merchant}", OWNER),
    ]
    assert [a["userId"] for a in pack["approvals"]] == [second_user["userId"], owner_user["userId"]]
    events = trail(owner, merchant, pid)
    assert [e["eventType"] for e in events] == [
        "PROPOSAL_CREATED",
        "APPROVAL_GRANTED",
        "APPROVAL_GRANTED",
        "PROPOSAL_EXPORTED",
    ]
    verify_head(world.db, pack["head"], merchant)


# --- the edge case: two identifiers disagree ----------------------------------------


EDGE: dict[str, dict[str, Any]] = {
    # org MCH-031: exposure 1,918,000 on ORD-01482, none on ORD-01483
    "org": dict(
        world="org_world",
        merchant="MCH-031",
        deciding="ORD-01482",
        other="ORD-01483",
        exposure=1_918_000,
        journal=[
            ("ORD-01482", "131", 1_918_000, 0),
            ("ORD-01482", "642", 0, 28_770),
            ("ORD-01483", "131", 0, 1_889_230),
        ],
    ),
    # mini MCH-B: exposure 150,000 on ORD-0036, none on ORD-0037
    "mini": dict(
        world="mini_world",
        merchant=MINI_B,
        deciding="ORD-0036",
        other="ORD-0037",
        exposure=150_000,
        journal=[
            ("ORD-0036", "131", 150_000, 0),
            ("ORD-0037", "131", 0, 150_000),
        ],
    ),
}


@pytest.mark.parametrize("name", list(EDGE))
def test_ac113_and_ac118_two_identifiers_disagree_a_person_answers_and_the_proposal_follows(
    name: str, request: pytest.FixtureRequest
) -> None:
    spec = EDGE[name]
    world: World = request.getfixturevalue(str(spec["world"]))
    merchant, one, other = str(spec["merchant"]), str(spec["deciding"]), str(spec["other"])
    accountant, owner = (
        client_of(world.app, ACCOUNTANT, merchant),
        client_of(world.app, OWNER, merchant),
    )

    for order, exposure in ((one, int(spec["exposure"])), (other, 0)):
        detail = order_of(accountant, merchant, order)
        assert detail["rootCause"] == "ORDER_MAPPING_ERROR"
        assert detail["exposureVnd"] == exposure
        assert "CONFLICTING_EVIDENCE" in detail["labels"]
        assert detail["findings"][0]["tie"] == "CONFLICTING"
        assert detail["relatedOrderIds"] == [one if order == other else other]
        assert detail["proposal"] is None  # nothing stored before the answer
    entry = finding_of(accountant, merchant, one)
    key = entry["findingId"]
    assert (entry["orderId"], entry["state"], entry["proposalId"]) == (
        one,
        "AWAITING_DETERMINATION",
        None,
    )
    # after the command and before the answer, no proposal of the merchant lists the finding
    page = accountant.get(f"/api/merchants/{merchant}/proposals", params={"pageSize": 100}).json()
    assert not [p for p in page["data"] if key in p["findingIds"]]

    response = determine(accountant, merchant, key, "ACCEPT_GATEWAY_LINK")
    assert response.status_code == 201, response.text
    body = response.json()
    assert (body["findingState"], body["proposal"]["state"]) == ("PROPOSED", "PROPOSED")
    pid = body["proposal"]["proposalId"]
    assert_error(determine(accountant, merchant, key, "ACCEPT_OMS_LINK"), 409, "INVALID_STATE")

    proposal = proposal_of(accountant, merchant, pid)
    assert proposal["components"] == ["LINK_CORRECTION", "BOOK_CORRECTION"]
    assert proposal["recipientKind"] == "INTERNAL"
    assert proposal["actionAmountVnd"] == spec["exposure"]
    assert (proposal["approvalsRequired"], proposal["approvalRule"]) == (2, "CHANGES_BOOKS")
    assert lines_of(proposal) == spec["journal"]
    assert sum(j["debitVnd"] for j in proposal["journalLines"]) == sum(
        j["creditVnd"] for j in proposal["journalLines"]
    )
    english = proposal["draft"]["en"]
    assert f"belongs to order {other}" in english
    assert f"order {one} is confirmed unpaid" in english
    for order in (one, other):
        assert order_of(accountant, merchant, order)["proposal"] == {
            "proposalId": pid,
            "state": "PROPOSED",
        }

    assert approve(accountant, merchant, pid).json()["state"] == "AWAITING_SECOND"
    assert approve(owner, merchant, pid).json()["state"] == "APPROVED"
    pack = export(owner, merchant, pid)
    assert len(pack["approvals"]) == 2

    history = [e for e in audit_events(owner, merchant) if e["subjectId"] in (key, pid)]
    assert [e["eventType"] for e in history] == [
        "DETERMINATION_RECORDED",
        "PROPOSAL_CREATED",
        "APPROVAL_GRANTED",
        "APPROVAL_GRANTED",
        "PROPOSAL_EXPORTED",
    ]
    assert history[1]["sequence"] == history[0]["sequence"] + 1
    verify_head(world.db, pack["head"], merchant)

    state = db_state(world.db)
    again = run_create(world.root, world.db)
    assert again.code == 0, again.err
    report = report_of(again.out)
    assert (report.created, report.superseded) == (0, 0)
    assert db_state(world.db) == state
    assert re.fullmatch(r"\d+:[0-9a-f]{64}", pack["head"])
    assert db_rows(world.db)  # the database still holds what the walk wrote


# --- AC-70 on the organisers' package -----------------------------------------------


def test_ac70_the_second_approver_of_a_household_with_a_pair_is_refused_on_the_package(
    org_world: World,
) -> None:
    merchant = "MCH-007"  # a household whose orders hold one mis-linked pair
    owner = client_of(org_world.app, OWNER, merchant)
    (entry,) = [f for f in findings_of(owner, merchant) if f["state"] == "AWAITING_DETERMINATION"]
    second = client_of(org_world.app, SECOND, merchant)
    before = len(audit_events(second, merchant))

    response = determine(second, merchant, entry["findingId"], "ACCEPT_GATEWAY_LINK")

    assert_error(response, 403, "ROLE_NOT_ALLOWED")
    events = audit_events(second, merchant)
    assert [e["eventType"] for e in events[before:]] == ["ACCESS_DENIED"]
    assert events[-1]["actorId"] == user_of(org_world.app, SECOND, merchant)["userId"]
    assert finding_of(owner, merchant, entry["findingId"])["state"] == "AWAITING_DETERMINATION"


# --- the number of approvals of every stored proposal of the package ------------------------------


def test_us19_two_approvals_exactly_when_the_books_change_or_the_amount_is_above_a_million(
    org_world: World,
) -> None:
    seen: dict[tuple[bool, bool], int] = {}
    merchants = load_data_run(org_world.root).dataset.merchant_ids()
    with store_on(org_world.db) as store:
        stored = [p for m in merchants for p in store.list_proposals(m)]
    for p in stored:
        above = p.action_amount_vnd > 1_000_000
        assert p.approvals_required == (2 if p.changes_books or above else 1), p.proposal_id
        seen[p.changes_books, above] = seen.get((p.changes_books, above), 0) + 1
    # every combination is met on real orders; the command stored 351, and a determination recorded
    # by another test of this module may have added its own
    assert set(seen) == {(books, above) for books in (False, True) for above in (False, True)}
    assert sum(seen.values()) >= 351
