"""Consent and the audit trail answer from the workflow store (AC-81 to AC-94, AC-99, AC-101,
AC-102), on mini and, for the grant and the bank list, on the organisers' package. Every test has a
database of its own."""

import json
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest
from fastapi import FastAPI

from mra.api import sample_data as sd
from mra.api.app import create_app
from mra.workflow import WorkflowStore
from tests.api.route_support import (
    MINI_A,
    MINI_B,
    MINI_C,
    MINI_ROOT,
    anonymous,
    assert_error,
    bank_client,
    build_app,
    client_of,
    db_rows,
    db_state,
    user_of,
)
from tests.api.support import Json, all_pages, signed_in

ADVISORY = "BANK_ADVISORY"
PRECHECK = "FINANCING_PRECHECK"


VERSIONS = {
    ADVISORY: "bank-advisory-2026-12-18-v2-vi",
    PRECHECK: "financing-precheck-2026-12-18-v2-vi",
}


def body(
    purpose: str = ADVISORY, decision: str = "GRANT", version: str | None = None
) -> dict[str, str]:
    chosen = VERSIONS[purpose] if version is None else version
    return {"purpose": purpose, "decision": decision, "textVersion": chosen}


def consents(app: FastAPI, merchant: str, role: str = "MERCHANT_OWNER") -> dict[str, Json]:
    client = client_of(app, role, merchant)
    rows = client.get(f"/api/merchants/{merchant}/consents").json()["data"]
    return {r["purpose"]: r for r in rows}


def events(app: FastAPI, merchant: str, **params: Any) -> list[Json]:
    client = client_of(app, "MERCHANT_OWNER", merchant)
    response = client.get(f"/api/merchants/{merchant}/audit-events", params=params)
    assert response.status_code == 200
    data: list[Json] = response.json()["data"]
    return data


def bank_list(app: FastAPI) -> list[str]:
    rows = bank_client(app).get("/api/merchants").json()["data"]
    return [r["merchantId"] for r in rows]


def grant(app: FastAPI, merchant: str, purpose: str = ADVISORY, decision: str = "GRANT") -> Any:
    owner = client_of(app, "MERCHANT_OWNER", merchant)
    return owner.post(f"/api/merchants/{merchant}/consents", json=body(purpose, decision))


# --- AC-81, AC-82, AC-83: grant, withdraw, list -------------------------------------------------


def test_ac81_mini_with_nothing_recorded_every_purpose_is_not_asked(mini_app: FastAPI) -> None:
    got = consents(mini_app, MINI_A)
    assert set(got) == {ADVISORY, PRECHECK}
    for row in got.values():
        assert row["status"] == "NOT_ASKED"
        assert row["userId"] is None and row["textVersion"] is None and row["recordedAt"] is None


def test_ac81_org_with_nothing_recorded_every_purpose_is_not_asked(
    org_app_factory: Callable[[], FastAPI],
) -> None:
    got = consents(org_app_factory(), "MCH-018")
    assert {r["status"] for r in got.values()} == {"NOT_ASKED"}


def test_ac82_the_owner_grants_and_the_next_read_and_a_restart_show_it(
    mini_app: FastAPI, mini_db: Path
) -> None:
    response = grant(mini_app, MINI_A)
    assert response.status_code == 201
    answer = response.json()
    owner_id = user_of(mini_app, "MERCHANT_OWNER", MINI_A)["userId"]
    assert answer["status"] == "GRANTED" and answer["purpose"] == ADVISORY
    assert answer["userId"] == owner_id and answer["textVersion"] == VERSIONS[ADVISORY]
    assert answer["recordedAt"] is not None
    assert consents(mini_app, MINI_A)[ADVISORY] == answer
    restarted = build_app(MINI_ROOT, mini_db)
    assert consents(restarted, MINI_A)[ADVISORY] == answer
    assert db_state(mini_db)[0] == 1


def test_ac82_org_the_owner_grants_and_it_is_stored(
    org_app_factory: Callable[[], FastAPI],
) -> None:
    app = org_app_factory()
    assert grant(app, "MCH-018").status_code == 201
    assert consents(app, "MCH-018")[ADVISORY]["status"] == "GRANTED"


def test_ac83_a_withdrawal_and_a_grant_after_it(mini_app: FastAPI) -> None:
    assert grant(mini_app, MINI_A).status_code == 201
    withdrawn = grant(mini_app, MINI_A, decision="WITHDRAW")
    assert withdrawn.status_code == 201 and withdrawn.json()["status"] == "WITHDRAWN"
    assert consents(mini_app, MINI_A)[ADVISORY]["status"] == "WITHDRAWN"
    again = grant(mini_app, MINI_A)
    assert again.json()["status"] == "GRANTED"
    kinds = [e["eventType"] for e in events(mini_app, MINI_A)]
    assert kinds == ["CONSENT_GRANTED", "CONSENT_WITHDRAWN", "CONSENT_GRANTED"]


def test_ac83_a_withdrawal_with_nothing_granted_is_recorded_as_withdrawn(
    mini_app: FastAPI,
) -> None:
    assert grant(mini_app, MINI_A, decision="WITHDRAW").json()["status"] == "WITHDRAWN"


# --- AC-84: roles ----------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("merchant", "role"), [(MINI_B, "MERCHANT_ACCOUNTANT"), (MINI_A, "SECOND_APPROVER")]
)
@pytest.mark.parametrize("decision", ["GRANT", "WITHDRAW"])
def test_ac84_an_accountant_or_second_approver_is_refused_with_one_access_denied_event(
    mini_app: FastAPI, merchant: str, role: str, decision: str
) -> None:
    user = user_of(mini_app, role, merchant)
    client = client_of(mini_app, role, merchant)
    response = client.post(f"/api/merchants/{merchant}/consents", json=body(decision=decision))
    assert_error(response, 403, "ROLE_NOT_ALLOWED")
    assert consents(mini_app, merchant)[ADVISORY]["status"] == "NOT_ASKED"
    trail = events(mini_app, merchant)
    assert [e["eventType"] for e in trail] == ["ACCESS_DENIED"]
    assert trail[0]["actorId"] == user["userId"]
    assert trail[0]["actorRole"] == role


# --- AC-85: input checked before the store -----------------------------------------------------


@pytest.mark.parametrize(
    "bad",
    [
        {"textVersion": ""},
        {"textVersion": "   "},
        {"textVersion": "v" * 65},
        {"textVersion": "v\x001"},  # a control character
        {"textVersion": "v‮1"},  # a format character (right-to-left override)
        {"textVersion": "v\t1"},
        {"textVersion": "v 1"},  # a space inside
        {"purpose": "NOPE"},
        {"decision": "NOPE"},
    ],
)
def test_ac85_a_body_the_model_refuses_is_422_and_nothing_changes(
    mini_app: FastAPI, mini_db: Path, bad: dict[str, str]
) -> None:
    owner = client_of(mini_app, "MERCHANT_OWNER", MINI_A)
    before = db_rows(mini_db)
    response = owner.post(f"/api/merchants/{MINI_A}/consents", json={**body(), **bad})
    assert_error(response, 422, "VALIDATION_ERROR")
    assert db_rows(mini_db) == before


def test_ac85_a_blank_text_version_names_its_field_and_message(mini_app: FastAPI) -> None:
    owner = client_of(mini_app, "MERCHANT_OWNER", MINI_A)
    for blank in ("", "   "):
        response = owner.post(f"/api/merchants/{MINI_A}/consents", json=body(version=blank))
        details = response.json()["error"]["details"]
        assert {"field": "textVersion", "message": "A text version is required."} in details


@pytest.mark.parametrize(
    "version", ["bank-advisory-2026-12-18-v2-vi", "bank-advisory-2026-12-18-v2-en"]
)
def test_ac85_a_known_text_version_is_accepted(mini_app: FastAPI, version: str) -> None:
    assert grant_with_version(mini_app, version).status_code == 201


def grant_with_version(app: FastAPI, version: str) -> Any:
    owner = client_of(app, "MERCHANT_OWNER", MINI_A)
    return owner.post(f"/api/merchants/{MINI_A}/consents", json=body(version=version))


# --- AC-86 to AC-90: purposes, the merchant list, the bank list and the gate --------------------


def test_ac86_the_two_purposes_are_independent_and_precheck_does_not_open_the_summary(
    mini_app: FastAPI,
) -> None:
    assert grant(mini_app, MINI_A, PRECHECK).status_code == 201
    got = consents(mini_app, MINI_A)
    assert got[PRECHECK]["status"] == "GRANTED" and got[ADVISORY]["status"] == "NOT_ASKED"
    assert_error(
        bank_client(mini_app).get(f"/api/bank/merchants/{MINI_A}/summary"), 403, "CONSENT_REQUIRED"
    )
    assert grant(mini_app, MINI_A, ADVISORY).status_code == 201
    assert grant(mini_app, MINI_A, PRECHECK, "WITHDRAW").status_code == 201
    got = consents(mini_app, MINI_A)
    assert got[ADVISORY]["status"] == "GRANTED" and got[PRECHECK]["status"] == "WITHDRAWN"


def test_us44_bank_advice_is_granted_and_withdrawn_without_touching_the_financing_consent(
    mini_app: FastAPI,
) -> None:
    assert grant(mini_app, MINI_A, ADVISORY).status_code == 201
    got = consents(mini_app, MINI_A)
    assert got[ADVISORY]["status"] == "GRANTED" and got[PRECHECK]["status"] == "NOT_ASKED"
    assert grant(mini_app, MINI_A, PRECHECK).status_code == 201
    assert grant(mini_app, MINI_A, ADVISORY, "WITHDRAW").status_code == 201
    got = consents(mini_app, MINI_A)
    assert got[ADVISORY]["status"] == "WITHDRAWN" and got[PRECHECK]["status"] == "GRANTED"
    assert_error(
        bank_client(mini_app).get(f"/api/bank/merchants/{MINI_A}/summary"), 403, "CONSENT_REQUIRED"
    )


def test_ac87_mini_shared_with_bank_follows_the_latest_advisory_record(mini_app: FastAPI) -> None:
    def shared(merchant: str) -> bool:
        owner = client_of(mini_app, "MERCHANT_OWNER", merchant)
        rows = owner.get("/api/merchants").json()["data"]
        assert [r["merchantId"] for r in rows] == [merchant]
        flag: bool = rows[0]["sharedWithBank"]
        return flag

    assert shared(MINI_A) is False and bank_list(mini_app) == []
    grant(mini_app, MINI_A)
    assert shared(MINI_A) is True and shared(MINI_B) is False
    assert bank_list(mini_app) == [MINI_A]
    grant(mini_app, MINI_C)
    assert bank_list(mini_app) == [MINI_A, MINI_C]
    grant(mini_app, MINI_A, decision="WITHDRAW")
    assert shared(MINI_A) is False and bank_list(mini_app) == [MINI_C]
    grant(mini_app, MINI_C, PRECHECK)
    assert bank_list(mini_app) == [MINI_C], "a pre-check grant shares nothing with the bank"


def test_ac87_org_the_bank_list_is_empty_then_holds_the_granting_merchant(
    org_app_factory: Callable[[], FastAPI],
) -> None:
    app = org_app_factory()
    assert bank_list(app) == []
    grant(app, "MCH-018")
    assert bank_list(app) == ["MCH-018"]
    grant(app, "MCH-018", decision="WITHDRAW")
    assert bank_list(app) == []


def test_ac88_the_summary_gate_follows_the_stored_grant(mini_app: FastAPI) -> None:
    bank = bank_client(mini_app)
    url = f"/api/bank/merchants/{MINI_A}/summary"
    assert_error(bank.get(url), 403, "CONSENT_REQUIRED")
    grant(mini_app, MINI_A)
    assert bank.get(url).status_code != 403
    grant(mini_app, MINI_A, decision="WITHDRAW")
    assert_error(bank.get(url), 403, "CONSENT_REQUIRED")


def test_ac88_org_the_gate_is_real_too(org_app_factory: Callable[[], FastAPI]) -> None:
    app = org_app_factory()
    url = "/api/bank/merchants/MCH-018/summary"
    assert_error(bank_client(app).get(url), 403, "CONSENT_REQUIRED")
    grant(app, "MCH-018")
    answered = bank_client(app).get(url)
    assert answered.status_code == 200
    assert answered.json()["merchant"]["merchantId"] == "MCH-018"


def test_ac89_the_summary_of_an_unknown_merchant_and_a_merchant_users_try(
    mini_app: FastAPI,
) -> None:
    assert_error(bank_client(mini_app).get("/api/bank/merchants/NO-SUCH/summary"), 404, "NOT_FOUND")
    owner = client_of(mini_app, "MERCHANT_OWNER", MINI_A)
    assert_error(owner.get(f"/api/bank/merchants/{MINI_A}/summary"), 403, "FORBIDDEN_MERCHANT")


def test_ac101_one_merchants_consent_does_not_open_another(mini_app: FastAPI) -> None:
    grant(mini_app, MINI_A)
    assert_error(
        bank_client(mini_app).get(f"/api/bank/merchants/{MINI_B}/summary"), 403, "CONSENT_REQUIRED"
    )
    assert consents(mini_app, MINI_B)[ADVISORY]["status"] == "NOT_ASKED"


# --- AC-91, AC-94: the trail ---------------------------------------------------------------------


def test_ac91_a_database_nothing_has_written_answers_an_empty_trail(
    mini_app: FastAPI, mini_db: Path
) -> None:
    for merchant in (MINI_A, MINI_B):
        assert events(mini_app, merchant) == []
    assert db_state(mini_db) == (0, None)


def test_ac91_each_event_carries_its_fields_in_sequence_order(mini_app: FastAPI) -> None:
    grant(mini_app, MINI_A)
    grant(mini_app, MINI_B)
    grant(mini_app, MINI_A, PRECHECK)
    a, b = events(mini_app, MINI_A), events(mini_app, MINI_B)
    # a merchant's list is its own trail: numbered from 1, whatever others wrote in between
    assert [e["sequence"] for e in a] == [1, 2]
    assert [e["sequence"] for e in b] == [1]
    assert b[0]["previousHash"] is None
    first = a[0]
    assert set(first) >= {
        "sequence",
        "occurredAt",
        "actorKind",
        "actorId",
        "actorDisplayName",
        "actorRole",
        "eventType",
        "subjectType",
        "subjectId",
        "payload",
        "previousHash",
        "hash",
    }
    assert first["previousHash"] is None
    assert first["eventType"] == "CONSENT_GRANTED" and first["subjectType"] == "CONSENT"
    assert first["actorKind"] == "USER" and first["actorRole"] == "MERCHANT_OWNER"
    assert first["actorDisplayName"] == "Owner MCH-A"
    assert ADVISORY in json.dumps(first["payload"]) and VERSIONS[ADVISORY] in json.dumps(
        first["payload"]
    )


FROZEN = datetime(2026, 12, 1, 9, 0, tzinfo=UTC)


def a_merchants_trail(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, name: str, others_write: bool
) -> list[Json]:
    """MCH-A's audit list after the same four steps of A, with or without MCH-B's writes between
    them. The store's clock is frozen so the time of an event is the same in both databases."""
    monkeypatch.setattr(WorkflowStore, "_now", lambda self: FROZEN)
    app = build_app(MINI_ROOT, tmp_path / f"{name}.sqlite3")
    grant(app, MINI_A)
    if others_write:
        grant(app, MINI_B)
    grant(app, MINI_A, PRECHECK)
    if others_write:
        grant(app, MINI_B, PRECHECK)
        grant(app, MINI_B, decision="WITHDRAW")
    grant(app, MINI_A, decision="WITHDRAW")
    if others_write:
        grant(app, MINI_B, PRECHECK, "WITHDRAW")
    grant(app, MINI_A, PRECHECK, "WITHDRAW")
    return events(app, MINI_A)


def test_ac91_a_merchants_list_is_the_same_whatever_other_merchants_wrote(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    alone = a_merchants_trail(tmp_path, monkeypatch, "alone", others_write=False)
    shared = a_merchants_trail(tmp_path, monkeypatch, "shared", others_write=True)
    assert len(alone) == 4
    assert shared == alone  # every field: sequence, previousHash and hash included


def test_ac91_a_merchants_list_is_numbered_from_1_and_chained_by_its_own_hashes(
    mini_app: FastAPI,
) -> None:
    for merchant, purpose in ((MINI_A, ADVISORY), (MINI_B, ADVISORY), (MINI_A, PRECHECK)):
        grant(mini_app, merchant, purpose)
    grant(mini_app, MINI_B, PRECHECK)
    grant(mini_app, MINI_A, decision="WITHDRAW")
    for merchant, count in ((MINI_A, 3), (MINI_B, 2)):
        trail = events(mini_app, merchant, sortBy="sequence")
        assert [e["sequence"] for e in trail] == list(range(1, count + 1))
        assert trail[0]["previousHash"] is None
        for before, after in zip(trail, trail[1:], strict=False):
            assert after["previousHash"] == before["hash"]
        assert len({e["hash"] for e in trail}) == count


def test_ac91_the_sample_trail_reads_as_one_merchants_trail() -> None:
    owner = signed_in(create_app(None), sd.USER_COMPANY_OWNER)
    trail = all_pages(
        owner, f"/api/merchants/{sd.MERCHANT_COMPANY}/audit-events", sortBy="sequence"
    )
    assert len(trail) > 1
    assert [e["sequence"] for e in trail] == list(range(1, len(trail) + 1))
    assert trail[0]["previousHash"] is None
    for before, after in zip(trail, trail[1:], strict=False):
        assert after["previousHash"] == before["hash"]


def test_ac91_org_a_database_nothing_has_written_answers_an_empty_trail(
    org_app_factory: Callable[[], FastAPI],
) -> None:
    assert events(org_app_factory(), "MCH-018") == []


def test_ac94_the_filters_and_paging_work_on_the_stored_events(mini_app: FastAPI) -> None:
    for decision in ("GRANT", "WITHDRAW", "GRANT"):
        grant(mini_app, MINI_A, decision=decision)
    grant(mini_app, MINI_A, PRECHECK)
    everything = events(mini_app, MINI_A)
    assert len(everything) == 4
    consent_events = events(mini_app, MINI_A, subjectType="CONSENT")
    assert len(consent_events) == 4
    assert events(mini_app, MINI_A, subjectType="PROPOSAL") == []
    one_subject = everything[0]["subjectId"]
    narrowed = events(mini_app, MINI_A, subjectId=one_subject)
    assert narrowed and all(e["subjectId"] == one_subject for e in narrowed)
    owner = client_of(mini_app, "MERCHANT_OWNER", MINI_A)
    page = owner.get(
        f"/api/merchants/{MINI_A}/audit-events", params={"pageSize": 3, "page": 2}
    ).json()
    assert [e["sequence"] for e in page["data"]] == [e["sequence"] for e in everything[3:]]
    assert page["pagination"]["totalItems"] == 4


def test_ac99_a_trail_filtered_on_another_merchants_subject_is_empty(mini_app: FastAPI) -> None:
    grant(mini_app, MINI_B)
    subject = events(mini_app, MINI_B)[0]["subjectId"]
    assert events(mini_app, MINI_A, subjectId=subject) == []
    assert events(mini_app, MINI_A, subjectType="CONSENT") == []


def test_ac101_the_trail_of_one_merchant_holds_no_row_stored_under_another(
    mini_app: FastAPI,
) -> None:
    grant(mini_app, MINI_B)
    assert events(mini_app, MINI_A) == []
    assert {e["merchantId"] for e in events(mini_app, MINI_B)} == {MINI_B}


# --- AC-93, AC-102: a refused request leaves no event ------------------------------------------


def test_ac102_a_401_or_a_403_forbidden_merchant_writes_nothing(
    mini_app: FastAPI, mini_db: Path
) -> None:
    grant(mini_app, MINI_A)
    before = (db_state(mini_db), db_rows(mini_db))
    intruder = client_of(mini_app, "MERCHANT_OWNER", MINI_B)
    bank = bank_client(mini_app)
    url = f"/api/merchants/{MINI_A}"
    for client, expected in ((anonymous(mini_app), 401), (intruder, 403), (bank, 403)):
        assert client.post(f"{url}/consents", json=body()).status_code == expected
        assert client.get(f"{url}/audit-events").status_code == expected
        assert client.get(f"{url}/consents").status_code == expected
    assert (db_state(mini_db), db_rows(mini_db)) == before


def test_ac93_every_other_refusal_leaves_no_event_either(mini_app: FastAPI, mini_db: Path) -> None:
    grant(mini_app, MINI_A)
    owner = client_of(mini_app, "MERCHANT_OWNER", MINI_A)
    before = db_state(mini_db)
    base = f"/api/merchants/{MINI_A}"
    refused = [
        owner.get(f"{base}/orders/NO-SUCH"),  # 404
        owner.post(f"{base}/consents", json={**body(), "textVersion": ""}),  # 422
        owner.get(f"{base}/measures", params={"groupBy": "NOPE"}),  # 422
        owner.post(f"{base}/recommendation/regenerate"),  # 501
        bank_client(mini_app).get(f"/api/bank/merchants/{MINI_B}/summary"),  # 403 consent
    ]
    assert [r.status_code for r in refused] == [404, 422, 422, 501, 403]
    assert db_state(mini_db) == before
