"""AC-76 to AC-80: the export pack, in engine mode over the mini data set.

The pack is one document: the store's pack (head, approvals, components, amount, hash, time) with
the journal lines, reference dates and evidence record ids read from the stored snapshot. The
figures come from the mini README and the policy's plan: ORD-0008 is a double capture of 300,000
(two approvals), ORD-0043 a carrier claim of 383,000 (one approval).
"""

import contextlib
import io
import json
import re
from pathlib import Path
from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from mra.cli import main
from mra.workflow import DeterminationAnswer
from tests.api.proposal_support import (
    ACCOUNTANT,
    MINI_A,
    MINI_B,
    MINI_C,
    MINI_ROOT,
    OWNER,
    SECOND,
    actor_for,
    approve,
    audit_events,
    build_app,
    changed_copy,
    client_of,
    seed_proposal,
    store_on,
    user_of,
)
from tests.api.route_support import db_rows, db_state
from tests.api.support import Json, assert_error

PACK_FIELDS = {
    "proposalId",
    "state",
    "title",
    "draft",
    "journalLines",
    "referenceDates",
    "evidenceRecordIds",
    "notice",
    "head",
    "approvals",
    "components",
    "actionAmountVnd",
    "findingIds",
    "findingSnapshotHash",
    "exportedAt",
}


def export(client: TestClient, merchant: str, pid: str) -> Any:
    return client.post(f"/api/merchants/{merchant}/proposals/{pid}/export")


def detail(client: TestClient, merchant: str, pid: str) -> Json:
    body: Json = client.get(f"/api/merchants/{merchant}/proposals/{pid}").json()
    return body


def approved_double_capture(app: FastAPI, db: Path) -> tuple[str, TestClient, TestClient]:
    """ORD-0008's proposal approved by MCH-A's second approver and then its owner."""
    pid = seed_proposal(db, MINI_ROOT, "ORD-0008")
    second, owner = client_of(app, SECOND, MINI_A), client_of(app, OWNER, MINI_A)
    assert approve(second, MINI_A, pid).json()["state"] == "AWAITING_SECOND"
    assert approve(owner, MINI_A, pid).json()["state"] == "APPROVED"
    return pid, owner, second


def exported_events(db: Path, merchant: str) -> list[Any]:
    with store_on(db) as store:
        return [
            e for e in store.audit_events(merchant) if e.event_type.value == "PROPOSAL_EXPORTED"
        ]


# --- AC-76: one pack --------------------------------------------------------------


def test_ac76_exporting_an_approved_proposal_answers_one_pack_and_moves_it_to_exported(
    mini_app: FastAPI, mini_db: Path
) -> None:
    pid, owner, _ = approved_double_capture(mini_app, mini_db)
    before = detail(owner, MINI_A, pid)

    response = export(owner, MINI_A, pid)

    assert response.status_code == 200, response.text
    pack = response.json()
    assert set(pack) == PACK_FIELDS
    assert pack["proposalId"] == pid
    assert pack["state"] == "EXPORTED"
    assert pack["title"] == f"Action pack for {pid}"
    assert pack["draft"] == before["draft"]
    assert pack["notice"] == {"vi": "Không có gì được gửi đi.", "en": "Nothing was sent."}
    assert pack["actionAmountVnd"] == 300_000
    assert pack["findingIds"] == before["findingIds"]
    assert pack["components"] == [
        {
            "kind": "REFUND_CUSTOMER",
            "recipientKind": "CUSTOMER",
            "recipientRef": None,
            "ownerTeam": "payment_ops",
            "amountVnd": 300_000,
            "changesBooks": False,
        },
        {
            "kind": "BOOK_CORRECTION",
            "recipientKind": "INTERNAL",
            "recipientRef": None,
            "ownerTeam": "payment_ops",
            "amountVnd": 300_000,
            "changesBooks": True,
        },
    ]
    assert pack["journalLines"] == before["journalLines"]
    assert [(j["account"], j["debitVnd"], j["creditVnd"]) for j in pack["journalLines"]] == [
        ("112", 297_360, 0),
        ("642", 2_640, 0),
        ("3387", 0, 300_000),
    ]
    assert pack["referenceDates"] == before["referenceDates"]
    assert pack["referenceDates"][0]["date"] == "2026-11-07"
    assert re.fullmatch(r"[0-9a-f]{64}", pack["findingSnapshotHash"])
    assert re.search(r"(Z|[+-]\d{2}:\d{2})$", pack["exportedAt"])
    assert detail(owner, MINI_A, pid)["state"] == "EXPORTED"


def test_ac76_the_pack_names_both_approvals_with_role_and_display_name(
    mini_app: FastAPI, mini_db: Path
) -> None:
    pid, owner, _ = approved_double_capture(mini_app, mini_db)
    pack = export(owner, MINI_A, pid).json()
    second_user, owner_user = user_of(mini_app, SECOND, MINI_A), user_of(mini_app, OWNER, MINI_A)
    assert [
        (a["userId"], a["displayName"], a["role"], a["decision"], a["note"])
        for a in pack["approvals"]
    ] == [
        (second_user["userId"], second_user["displayName"], SECOND, "APPROVE", None),
        (owner_user["userId"], owner_user["displayName"], OWNER, "APPROVE", None),
    ]
    assert second_user["displayName"] == "Second approver MCH-A"
    assert all(re.search(r"(Z|[+-]\d{2}:\d{2})$", a["decidedAt"]) for a in pack["approvals"])


def test_ac76_a_one_approval_proposal_exports_with_one_approval_and_no_entry(
    mini_app: FastAPI, mini_db: Path
) -> None:
    pid = seed_proposal(mini_db, MINI_ROOT, "ORD-0043")
    accountant = client_of(mini_app, ACCOUNTANT, MINI_C)
    approve(accountant, MINI_C, pid)

    pack = export(accountant, MINI_C, pid).json()

    assert set(pack) == PACK_FIELDS
    assert [a["role"] for a in pack["approvals"]] == [ACCOUNTANT]
    assert pack["journalLines"] == [] and pack["referenceDates"] == []
    assert pack["actionAmountVnd"] == 383_000
    assert [
        (c["kind"], c["recipientKind"], c["recipientRef"], c["ownerTeam"])
        for c in pack["components"]
    ] == [("CLAIM", "CARRIER", "JNT", "carrier_ops")]


def test_ac76_the_evidence_record_ids_are_those_of_the_stored_snapshot_in_order(
    mini_app: FastAPI, mini_db: Path
) -> None:
    pid = seed_proposal(mini_db, MINI_ROOT, "ORD-0043")
    owner = client_of(mini_app, OWNER, MINI_C)
    approve(owner, MINI_C, pid)
    pack = export(owner, MINI_C, pid).json()
    with store_on(mini_db) as store:
        snapshot = store.get_proposal(MINI_C, pid).finding_snapshot
        stored_hash = store.get_proposal(MINI_C, pid).finding_snapshot_hash
    evidence = snapshot["evidence"]
    assert isinstance(evidence, list) and evidence
    assert pack["evidenceRecordIds"] == [item["record_id"] for item in evidence]
    assert all(isinstance(i, str) and i for i in pack["evidenceRecordIds"])
    assert pack["findingSnapshotHash"] == stored_hash


# --- AC-77: the head --------------------------------------------------------------


def verify_expect(db: Path, head: str, merchant: str | None = None) -> tuple[int, str]:
    """`mra audit verify --expect <head>`, global, or with `--merchant` against that merchant's
    own trail."""
    out = io.StringIO()
    argv = ["audit", "verify", "--db", str(db), "--expect", head]
    if merchant is not None:
        argv += ["--merchant", merchant]
    with contextlib.redirect_stdout(out):
        code = main(argv)
    return code, out.getvalue().strip()


def test_ac77_the_head_is_the_export_event_of_the_merchants_list(
    mini_app: FastAPI, mini_db: Path
) -> None:
    pid, owner, _ = approved_double_capture(mini_app, mini_db)
    pack = export(owner, MINI_A, pid).json()

    assert re.fullmatch(r"\d+:[0-9a-f]{64}", pack["head"])
    (event,) = [e for e in audit_events(owner, MINI_A) if e["eventType"] == "PROPOSAL_EXPORTED"]
    assert event["subjectId"] == pid
    assert pack["head"] == f"{event['sequence']}:{event['hash']}"


def test_ac77_the_head_is_found_by_audit_verify_in_the_merchants_own_trail(
    mini_app: FastAPI, mini_db: Path
) -> None:
    pid, owner, _ = approved_double_capture(mini_app, mini_db)
    pack = export(owner, MINI_A, pid).json()

    code, printed = verify_expect(mini_db, pack["head"], MINI_A)

    assert code == 0, printed
    assert printed.startswith("AUDIT CHAIN OK")
    assert pack["head"] in printed and "found" in printed


def test_ac77_a_position_beyond_the_merchants_trail_is_refused_as_cut(
    mini_app: FastAPI, mini_db: Path
) -> None:
    pid, owner, _ = approved_double_capture(mini_app, mini_db)
    pack = export(owner, MINI_A, pid).json()
    position, _, digest = pack["head"].partition(":")

    code, printed = verify_expect(mini_db, f"{int(position) + 1}:{digest}", MINI_A)

    assert code == 1
    assert "BROKEN" in printed and "cut" in printed


def test_ac77_a_wrong_hash_at_an_existing_position_is_refused_as_changed(
    mini_app: FastAPI, mini_db: Path
) -> None:
    pid, owner, _ = approved_double_capture(mini_app, mini_db)
    pack = export(owner, MINI_A, pid).json()
    position, _, digest = pack["head"].partition(":")
    wrong = "0" * 64 if digest != "0" * 64 else "1" * 64

    code, printed = verify_expect(mini_db, f"{position}:{wrong}", MINI_A)

    assert code == 1
    assert "BROKEN" in printed and "changed" in printed
    assert "cut" not in printed


def test_ac77_the_global_expectation_is_still_the_head_of_the_whole_database(
    mini_app: FastAPI, mini_db: Path
) -> None:
    approved_double_capture(mini_app, mini_db)
    events, head = db_state(mini_db)
    assert head is not None

    code, printed = verify_expect(mini_db, head)
    assert code == 0
    assert printed == f"AUDIT CHAIN OK: {events} events, head {head}, expected {head} found"

    sequence, _, digest = head.partition(":")
    wrong = f"{sequence}:{'0' * 64 if digest != '0' * 64 else '1' * 64}"
    code, printed = verify_expect(mini_db, wrong)
    assert code == 1
    assert "BROKEN" in printed


def test_ac77_the_pack_and_the_list_show_no_number_or_hash_of_the_whole_database(
    mini_app: FastAPI, mini_db: Path
) -> None:
    """MCH-B writes between MCH-A's events, so the stored numbers of A's events are not 1, 2, 3 ...;
    none of the stored hashes (own or previous) appears in what A reads, nor the database's head."""
    seed_proposal(mini_db, MINI_ROOT, "ORD-0043")  # an event of MCH-C ahead of A's
    owner_b = client_of(mini_app, OWNER, MINI_B)
    pid = seed_proposal(mini_db, MINI_ROOT, "ORD-0008")
    second, owner = client_of(mini_app, SECOND, MINI_A), client_of(mini_app, OWNER, MINI_A)
    assert approve(second, MINI_A, pid).json()["state"] == "AWAITING_SECOND"
    assert (
        owner_b.post(
            f"/api/merchants/{MINI_B}/consents",
            json={
                "purpose": "BANK_ADVISORY",
                "decision": "GRANT",
                "textVersion": "bank-advisory-2026-12-18-v2-vi",
            },
        ).status_code
        == 201
    )
    assert approve(owner, MINI_A, pid).json()["state"] == "APPROVED"
    pack = export(owner, MINI_A, pid)
    listed = audit_events(owner, MINI_A)

    with store_on(mini_db) as store:
        stored = store.audit_events(MINI_A)
    assert [e.sequence for e in stored] != list(range(1, len(stored) + 1)), "no gap to hide"
    assert [e["sequence"] for e in listed] == list(range(1, len(listed) + 1))
    text = pack.text + json.dumps(listed)
    stored_hashes = {h for e in stored for h in (e.hash, e.previous_hash) if h}
    assert len(stored_hashes) > len(stored)
    assert [h for h in stored_hashes if h in text] == []
    assert pack.json()["head"] != db_state(mini_db)[1]


def test_ac77_the_head_is_the_same_whatever_other_merchants_wrote(
    mini_app: FastAPI, mini_db: Path
) -> None:
    pid, owner, _ = approved_double_capture(mini_app, mini_db)
    first = export(owner, MINI_A, pid).json()["head"]
    assert (
        client_of(mini_app, OWNER, MINI_B)
        .post(
            f"/api/merchants/{MINI_B}/consents",
            json={
                "purpose": "BANK_ADVISORY",
                "decision": "GRANT",
                "textVersion": "bank-advisory-2026-12-18-v2-vi",
            },
        )
        .status_code
        == 201
    )

    assert export(owner, MINI_A, pid).json()["head"] == first
    (event,) = [e for e in audit_events(owner, MINI_A) if e["eventType"] == "PROPOSAL_EXPORTED"]
    assert first == f"{event['sequence']}:{event['hash']}"


# --- AC-78: the same pack every time ----------------------------------------------


def test_ac78_exporting_again_by_any_approver_answers_the_same_pack_and_writes_nothing(
    mini_app: FastAPI, mini_db: Path
) -> None:
    pid, owner, second = approved_double_capture(mini_app, mini_db)
    first = export(owner, MINI_A, pid).json()
    state = db_state(mini_db)
    rows = db_rows(mini_db)

    for client in (owner, second, client_of(mini_app, OWNER, MINI_A)):
        again = export(client, MINI_A, pid)
        assert again.status_code == 200
        assert again.json() == first

    assert db_state(mini_db) == state
    assert db_rows(mini_db) == rows
    assert len(exported_events(mini_db, MINI_A)) == 1


def test_ac78_after_a_restart_the_pack_is_the_same(mini_app: FastAPI, mini_db: Path) -> None:
    pid, owner, _ = approved_double_capture(mini_app, mini_db)
    first = export(owner, MINI_A, pid).json()
    state = db_state(mini_db)
    restarted = client_of(build_app(MINI_ROOT, mini_db), OWNER, MINI_A)
    assert export(restarted, MINI_A, pid).json() == first
    assert db_state(mini_db) == state


def test_ac78_after_a_restart_on_changed_data_the_pack_is_still_the_first_one(
    mini_app: FastAPI, mini_db: Path, tmp_path: Path
) -> None:
    pid = seed_proposal(mini_db, MINI_ROOT, "ORD-0009")
    second, owner = client_of(mini_app, SECOND, MINI_A), client_of(mini_app, OWNER, MINI_A)
    approve(second, MINI_A, pid)
    approve(owner, MINI_A, pid)
    first = export(owner, MINI_A, pid).json()
    state = db_state(mini_db)

    changed = client_of(build_app(changed_copy(tmp_path / "changed"), mini_db), OWNER, MINI_A)
    again = export(changed, MINI_A, pid)

    assert again.status_code == 200, again.text
    assert again.json() == first
    assert db_state(mini_db) == state


# --- AC-79: what cannot be exported -----------------------------------------------


def prepare(app: FastAPI, db: Path, state: str) -> tuple[str, str, TestClient]:
    """A proposal in `state`; returns (merchant, proposal id, a client of the merchant)."""
    if state == "NEEDS_DETERMINATION":
        return MINI_A, seed_proposal(db, MINI_ROOT, "ORD-0012"), client_of(app, OWNER, MINI_A)
    if state == "DEFERRED":
        pid = seed_proposal(db, MINI_ROOT, "ORD-0052")
        with store_on(db) as store:
            store.record_determination(
                MINI_C,
                "ORD-0052",
                "CAUSE_PENDING",
                DeterminationAnswer.DEFER,
                "later",
                actor_for(app, OWNER, MINI_C),
            )
        return MINI_C, pid, client_of(app, OWNER, MINI_C)
    if state == "SUPERSEDED":
        from mra.proposals import SYSTEM_ACTOR

        pid = seed_proposal(db, MINI_ROOT, "ORD-0043")
        with store_on(db) as store:
            store.supersede_if_changed(MINI_C, pid, "f" * 64, SYSTEM_ACTOR)
        return MINI_C, pid, client_of(app, OWNER, MINI_C)
    if state == "AWAITING_SECOND":
        pid = seed_proposal(db, MINI_ROOT, "ORD-0009")
        client = client_of(app, SECOND, MINI_A)
        approve(client, MINI_A, pid)
        return MINI_A, pid, client
    pid = seed_proposal(db, MINI_ROOT, "ORD-0043")
    client = client_of(app, OWNER, MINI_C)
    if state == "REJECTED":
        approve(client, MINI_C, pid, "REJECT", "No")
    return MINI_C, pid, client


@pytest.mark.parametrize(
    "state",
    ["PROPOSED", "AWAITING_SECOND", "REJECTED", "NEEDS_DETERMINATION", "DEFERRED", "SUPERSEDED"],
)
def test_ac79_a_proposal_that_is_not_approved_cannot_be_exported(
    mini_app: FastAPI, mini_db: Path, state: str
) -> None:
    merchant, pid, client = prepare(mini_app, mini_db, state)
    rows, head = db_rows(mini_db), db_state(mini_db)
    response = export(client, merchant, pid)
    assert_error(response, 409, "INVALID_STATE")
    assert db_rows(mini_db) == rows and db_state(mini_db) == head


def test_ac79_a_proposal_id_the_merchant_does_not_have_is_404(
    mini_app: FastAPI, mini_db: Path
) -> None:
    owner = client_of(mini_app, OWNER, MINI_C)
    assert_error(export(owner, MINI_C, "no-such-proposal"), 404, "NOT_FOUND")


# --- AC-80: any approver may export -----------------------------------------------


@pytest.mark.parametrize(
    ("merchant", "order", "approver", "exporter"),
    [
        (MINI_C, "ORD-0043", OWNER, ACCOUNTANT),
        (MINI_C, "ORD-0043", ACCOUNTANT, OWNER),
        (MINI_A, "ORD-0016", OWNER, SECOND),
        (MINI_B, "ORD-0038", OWNER, ACCOUNTANT),
    ],
)
def test_ac80_an_approver_who_did_not_approve_may_export_and_one_event_is_written(
    mini_app: FastAPI, mini_db: Path, merchant: str, order: str, approver: str, exporter: str
) -> None:
    pid = seed_proposal(mini_db, MINI_ROOT, order)
    assert approve(client_of(mini_app, approver, merchant), merchant, pid).status_code == 201

    response = export(client_of(mini_app, exporter, merchant), merchant, pid)

    assert response.status_code == 200, response.text
    assert response.json()["state"] == "EXPORTED"
    (event,) = exported_events(mini_db, merchant)
    assert event.subject_id == pid
    assert event.actor_id == user_of(mini_app, exporter, merchant)["userId"]
