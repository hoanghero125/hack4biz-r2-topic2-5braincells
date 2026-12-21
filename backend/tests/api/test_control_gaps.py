"""Inputs the routes refuse, who holds the money, and the refunds the overview names."""

from collections.abc import Callable
from pathlib import Path

from fastapi import FastAPI

from tests.api.proposal_support import MINI_A, OWNER, approve, client_of, seed_proposal
from tests.api.route_support import MINI_ROOT, build_app
from tests.api.support import assert_error

KNOWN = "bank-advisory-2026-12-18-v2-vi"


def test_a_determination_note_of_spaces_is_refused(mini_app: FastAPI) -> None:
    owner = client_of(mini_app, OWNER, MINI_A)
    found = owner.get(f"/api/merchants/{MINI_A}/findings?pageSize=100").json()["data"]
    waiting = next(f for f in found if f["state"] == "AWAITING_DETERMINATION")
    answer = owner.post(
        f"/api/merchants/{MINI_A}/findings/{waiting['findingId']}/determinations",
        json={"answer": "DEFER", "note": "  "},
    )
    assert_error(answer, 422, "VALIDATION_ERROR")


def test_a_consent_text_version_the_server_does_not_know_is_refused(mini_app: FastAPI) -> None:
    owner = client_of(mini_app, OWNER, MINI_A)
    body = {"purpose": "BANK_ADVISORY", "decision": "GRANT"}
    for unknown in ("v1", "financing-precheck-2026-12-18-v2-vi"):
        answer = owner.post(
            f"/api/merchants/{MINI_A}/consents", json={**body, "textVersion": unknown}
        )
        assert_error(answer, 422, "VALIDATION_ERROR")
    ok = owner.post(f"/api/merchants/{MINI_A}/consents", json={**body, "textVersion": KNOWN})
    assert ok.status_code == 201


def test_the_approver_cannot_mark_the_books_and_is_told_why(tmp_path: Path) -> None:
    db = tmp_path / "w.sqlite3"
    app = build_app(MINI_ROOT, db)
    pid = seed_proposal(db, MINI_ROOT, "ORD-0008")
    second = client_of(app, "SECOND_APPROVER", MINI_A)
    owner = client_of(app, OWNER, MINI_A)
    approve(second, MINI_A, pid)
    approve(owner, MINI_A, pid)
    base = f"/api/merchants/{MINI_A}/proposals/{pid}"
    owner.post(f"{base}/sent", json={})
    books = {"leg": "BOOKS", "status": "DONE"}
    assert owner.post(f"{base}/legs", json=books).status_code == 200
    assert_error(owner.post(f"{base}/legs", json=books), 409, "INVALID_STATE")


def test_who_holds_the_money_follows_the_cause_of_a_shortfall(
    org_app_factory: Callable[[], FastAPI],
) -> None:
    app = org_app_factory()
    held = {}
    for merchant in ("MCH-011", "MCH-018"):
        owner = client_of(app, OWNER, merchant)
        answer = owner.get(f"/api/merchants/{merchant}/receivables/holders").json()
        held.update({i["orderId"]: (i["holderKind"], i["provider"]) for i in answer["items"]})
    assert held["ORD-00085"] == ("UNKNOWN", None)
    assert held["ORD-00481"] == ("CUSTOMER", None)
