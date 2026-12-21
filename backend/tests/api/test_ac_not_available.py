"""501 NOT_AVAILABLE_YET: what this version does not compute from real data, and the writes that
sample mode refuses (it stores nothing). One test per route family proves the order of the
checks: not signed in 401, then the wrong merchant or bank staff 403 FORBIDDEN_MERCHANT, then a
body or query the request model refuses 422, and only then the answer: 501 for the
regeneration of the recommendation, the figures for the overview, the measures and the
recommendation. The investigation read answers 404 while nothing is stored.

The sample half covers the five write routes of sample mode; the engine half covers the merchant
reads that are not stored over the loaded data, on the mini data set.
"""

from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from mra.api import sample_data as sd
from tests.api.route_support import (
    MINI_A,
    MINI_B,
    assert_error,
    assert_not_available,
    bank_client,
    client_of,
    db_rows,
    db_state,
)
from tests.api.support import anonymous, signed_in

SA, SB = sd.MERCHANT_COMPANY, sd.MERCHANT_HOUSEHOLD

GRANT = {
    "purpose": "BANK_ADVISORY",
    "decision": "GRANT",
    "textVersion": "bank-advisory-2026-12-18-v2-vi",
}
ANSWER = {"answer": "ACCEPT_RULES", "note": "agreed"}
APPROVE = {"decision": "APPROVE"}

# name, method, path tail after /api/merchants/{id}, valid body, query
SAMPLE_WRITES: list[tuple[str, str, str, dict[str, Any] | None, dict[str, str]]] = [
    ("determinations", "post", "/findings/X/determinations", ANSWER, {}),
    ("approvals", "post", "/proposals/X/approvals", APPROVE, {}),
    ("export", "post", "/proposals/X/export", None, {}),
    ("consents", "post", "/consents", GRANT, {}),
    ("regenerate", "post", "/recommendation/regenerate", None, {}),
]
ENGINE_ROUTES: list[tuple[str, str, str, dict[str, Any] | None, dict[str, str]]] = [
    ("overview", "get", "/overview", None, {}),
    ("measures-channel", "get", "/measures", None, {"groupBy": "CHANNEL"}),
    ("measures-provider", "get", "/measures", None, {"groupBy": "PROVIDER"}),
    ("recommendation", "get", "/recommendation", None, {}),
    ("regenerate", "post", "/recommendation/regenerate", None, {}),
]
# the merchant reads that still answer 501 in engine mode: the others answer the figures
ENGINE_NOT_AVAILABLE = [
    r
    for r in ENGINE_ROUTES
    if r[0] not in {"overview", "measures-channel", "measures-provider", "recommendation"}
]
ENGINE_FIGURES = [r for r in ENGINE_ROUTES if r not in ENGINE_NOT_AVAILABLE]

# a body or query the request model refuses, by route: 422 before the 501
SAMPLE_BAD: list[tuple[str, str, dict[str, Any]]] = [
    ("/findings/X/determinations", "unknown answer", {"answer": "NOPE", "note": "n"}),
    ("/findings/X/determinations", "no note", {"answer": "ACCEPT_RULES"}),
    ("/findings/X/determinations", "long note", {"answer": "ACCEPT_RULES", "note": "n" * 2001}),
    ("/proposals/X/approvals", "unknown decision", {"decision": "NOPE"}),
    ("/proposals/X/approvals", "long note", {"decision": "APPROVE", "note": "n" * 2001}),
    ("/proposals/X/approvals", "reject without note", {"decision": "REJECT"}),
    ("/proposals/X/approvals", "reject empty note", {"decision": "REJECT", "note": ""}),
    ("/proposals/X/approvals", "reject spaces", {"decision": "REJECT", "note": "   "}),
    ("/consents", "unknown purpose", {**GRANT, "purpose": "NOPE"}),
    ("/consents", "unknown decision", {**GRANT, "decision": "NOPE"}),
    ("/consents", "empty version", {**GRANT, "textVersion": ""}),
    ("/consents", "blank version", {**GRANT, "textVersion": "   "}),
    ("/consents", "long version", {**GRANT, "textVersion": "v" * 65}),
]


def call(
    client: TestClient,
    route: tuple[str, str, str, dict[str, Any] | None, dict[str, str]],
    base: str,
) -> Any:
    _, method, tail, body, query = route
    return client.request(method, f"{base}{tail}", json=body, params=query)


def sample_owner(app: FastAPI) -> TestClient:
    return signed_in(app, sd.USER_COMPANY_OWNER)


# --- 401 ---------------------------------------------------------------------------------------


@pytest.mark.parametrize("route", SAMPLE_WRITES, ids=lambda r: r[0])
def test_ac147_sample_no_cookie_gets_401_never_501(sample_app: FastAPI, route: Any) -> None:
    assert_error(call(anonymous(sample_app), route, f"/api/merchants/{SA}"), 401, "NOT_SIGNED_IN")


@pytest.mark.parametrize("route", ENGINE_ROUTES, ids=lambda r: r[0])
def test_ac145_engine_no_cookie_gets_401_never_501(mini_app: FastAPI, route: Any) -> None:
    assert_error(call(anonymous(mini_app), route, f"/api/merchants/{MINI_A}"), 401, "NOT_SIGNED_IN")


def test_ac148_the_bank_summary_without_a_cookie_is_401(mini_app: FastAPI) -> None:
    response = anonymous(mini_app).get(f"/api/bank/merchants/{MINI_A}/summary")
    assert_error(response, 401, "NOT_SIGNED_IN")


# --- 403: another merchant's user --------------------------------------------------------------


@pytest.mark.parametrize("route", SAMPLE_WRITES, ids=lambda r: r[0])
def test_ac147_sample_another_merchants_user_gets_403_never_501(
    sample_app: FastAPI, route: Any
) -> None:
    other = signed_in(sample_app, sd.USER_HOUSEHOLD_OWNER)
    assert_error(call(other, route, f"/api/merchants/{SA}"), 403, "FORBIDDEN_MERCHANT")


@pytest.mark.parametrize("route", ENGINE_ROUTES, ids=lambda r: r[0])
def test_ac145_engine_another_merchants_user_gets_403_never_501(
    mini_app: FastAPI, route: Any
) -> None:
    other = client_of(mini_app, "MERCHANT_OWNER", MINI_B)
    assert_error(call(other, route, f"/api/merchants/{MINI_A}"), 403, "FORBIDDEN_MERCHANT")


def test_ac148_a_merchant_user_on_the_bank_summary_gets_403_never_501(mini_app: FastAPI) -> None:
    for merchant in (MINI_A, MINI_B):  # its own merchant included
        owner = client_of(mini_app, "MERCHANT_OWNER", merchant)
        response = owner.get(f"/api/bank/merchants/{merchant}/summary")
        assert_error(response, 403, "FORBIDDEN_MERCHANT")


# --- 403: bank staff ---------------------------------------------------------------------------


@pytest.mark.parametrize("route", SAMPLE_WRITES, ids=lambda r: r[0])
def test_ac147_sample_bank_staff_gets_403_never_501(sample_app: FastAPI, route: Any) -> None:
    bank = signed_in(sample_app, sd.USER_BANK_STAFF)
    assert_error(call(bank, route, f"/api/merchants/{SA}"), 403, "FORBIDDEN_MERCHANT")


@pytest.mark.parametrize("route", ENGINE_ROUTES, ids=lambda r: r[0])
def test_ac145_engine_bank_staff_gets_403_never_501(mini_app: FastAPI, route: Any) -> None:
    assert_error(
        call(bank_client(mini_app), route, f"/api/merchants/{MINI_A}"), 403, "FORBIDDEN_MERCHANT"
    )


@pytest.mark.parametrize("route", ENGINE_ROUTES, ids=lambda r: r[0])
def test_ac145_engine_bank_staff_with_the_merchants_consent_still_gets_403(
    mini_app: FastAPI, route: Any
) -> None:
    # the grant is a stored consent: this needs the consent routes to store
    owner = client_of(mini_app, "MERCHANT_OWNER", MINI_A)
    assert owner.post(f"/api/merchants/{MINI_A}/consents", json=GRANT).status_code == 201
    assert_error(
        call(bank_client(mini_app), route, f"/api/merchants/{MINI_A}"), 403, "FORBIDDEN_MERCHANT"
    )


# --- 422 ---------------------------------------------------------------------------------------


@pytest.mark.parametrize(("tail", "why", "body"), SAMPLE_BAD, ids=lambda v: str(v)[:24])
def test_ac147_sample_a_body_the_model_refuses_is_422_never_501(
    sample_app: FastAPI, tail: str, why: str, body: dict[str, Any]
) -> None:
    del why
    response = sample_owner(sample_app).post(f"/api/merchants/{SA}{tail}", json=body)
    assert_error(response, 422, "VALIDATION_ERROR")


def test_ac145_engine_measures_with_a_bad_group_by_is_422_never_501(mini_app: FastAPI) -> None:
    owner = client_of(mini_app, "MERCHANT_OWNER", MINI_A)
    response = owner.get(f"/api/merchants/{MINI_A}/measures", params={"groupBy": "NOPE"})
    assert_error(response, 422, "VALIDATION_ERROR")


def test_ac147_the_export_and_regenerate_routes_take_no_body_so_have_no_422_step(
    sample_app: FastAPI,
) -> None:
    owner = sample_owner(sample_app)
    assert_not_available(owner.post(f"/api/merchants/{SA}/proposals/X/export"))
    assert_not_available(owner.post(f"/api/merchants/{SA}/recommendation/regenerate"))


# --- the bank summary: gate, then 501 -----------------------------------------------------------


def test_ac148_the_bank_summary_gate_comes_first(mini_app: FastAPI) -> None:
    bank = bank_client(mini_app)
    assert_error(bank.get("/api/bank/merchants/NO-SUCH-MERCHANT/summary"), 404, "NOT_FOUND")
    no_grant = bank.get(f"/api/bank/merchants/{MINI_A}/summary")
    assert_error(no_grant, 403, "CONSENT_REQUIRED")


def test_ac148_only_after_the_owners_grant_does_the_bank_summary_answer(
    mini_app: FastAPI, mini_db: Any
) -> None:
    # the grant is a stored consent
    owner = client_of(mini_app, "MERCHANT_OWNER", MINI_A)
    assert owner.post(f"/api/merchants/{MINI_A}/consents", json=GRANT).status_code == 201
    overview = owner.get(f"/api/merchants/{MINI_A}/overview")
    assert overview.status_code == 200
    bank = bank_client(mini_app)
    before = (db_state(mini_db), db_rows(mini_db))
    response = bank.get(f"/api/bank/merchants/{MINI_A}/summary")
    assert response.status_code == 200
    body = response.json()
    assert body["merchant"]["merchantId"] == MINI_A
    assert body["merchant"]["sharedWithBank"] is True
    assert body["consent"]["status"] == "GRANTED"
    assert body["totals"] == {k: v for k, v in overview.json().items() if k != "priorities"}
    own = owner.get(f"/api/merchants/{MINI_A}/recommendation").json()
    assert body["recommendation"] == {**own, "merchantVerdicts": []}
    assert (db_state(mini_db), db_rows(mini_db)) == before
    assert_error(
        bank.get(f"/api/bank/merchants/{MINI_B}/summary"), 403, "CONSENT_REQUIRED"
    )  # another merchant's grant is not this one's


# --- the own merchant's user gets 501 ----------------------------------------------------------


@pytest.mark.parametrize("route", SAMPLE_WRITES, ids=lambda r: r[0])
def test_ac121_sample_a_valid_write_by_the_merchants_owner_is_501_and_nothing_changes(
    sample_app: FastAPI, route: Any
) -> None:
    owner = sample_owner(sample_app)
    base = f"/api/merchants/{SA}"
    before = {t: owner.get(f"{base}/{t}").json() for t in ("consents", "proposals", "findings")}
    assert_not_available(call(owner, route, base))
    after = {t: owner.get(f"{base}/{t}").json() for t in ("consents", "proposals", "findings")}
    assert after == before


@pytest.mark.parametrize("role", ["MERCHANT_OWNER", "MERCHANT_ACCOUNTANT"])
def test_ac146_sample_regenerate_by_any_user_of_the_merchant_is_501(
    sample_app: FastAPI, role: str
) -> None:
    user = {
        "MERCHANT_OWNER": sd.USER_COMPANY_OWNER,
        "MERCHANT_ACCOUNTANT": sd.USER_COMPANY_ACCOUNTANT,
    }
    client = signed_in(sample_app, user[role])
    assert_not_available(client.post(f"/api/merchants/{SA}/recommendation/regenerate"))


@pytest.mark.parametrize("route", ENGINE_NOT_AVAILABLE, ids=lambda r: r[0])
def test_ac145_engine_the_own_merchants_owner_gets_501_and_nothing_is_written(
    mini_app: FastAPI, mini_db: Any, route: Any
) -> None:
    owner = client_of(mini_app, "MERCHANT_OWNER", MINI_A)
    before = (db_state(mini_db), db_rows(mini_db))
    assert_not_available(call(owner, route, f"/api/merchants/{MINI_A}"))
    assert (db_state(mini_db), db_rows(mini_db)) == before


@pytest.mark.parametrize("route", ENGINE_FIGURES, ids=lambda r: r[0])
def test_ac145_engine_the_own_merchants_owner_gets_the_figures_and_nothing_is_written(
    mini_app: FastAPI, mini_db: Any, route: Any
) -> None:
    owner = client_of(mini_app, "MERCHANT_OWNER", MINI_A)
    before = (db_state(mini_db), db_rows(mini_db))
    response = call(owner, route, f"/api/merchants/{MINI_A}")
    assert response.status_code == 200
    assert response.json()["merchantId"] == MINI_A
    assert (db_state(mini_db), db_rows(mini_db)) == before


@pytest.mark.parametrize(
    "investigation_id", ["DEMO-INVESTIGATION-A-01", "NO-SUCH-INVESTIGATION", "a b", "0", "ä" * 40]
)
def test_ac10_the_investigation_read_is_404_for_every_id_while_nothing_is_stored(
    mini_app: FastAPI, mini_db: Any, investigation_id: str
) -> None:
    owner = client_of(mini_app, "MERCHANT_OWNER", MINI_A)
    response = owner.get(f"/api/merchants/{MINI_A}/investigations/{investigation_id}")
    assert_error(response, 404, "NOT_FOUND")
    assert not mini_db.exists()


@pytest.mark.parametrize("role", ["MERCHANT_OWNER", "MERCHANT_ACCOUNTANT", "SECOND_APPROVER"])
def test_ac13_the_overview_answers_every_user_of_the_merchant_with_its_own_figures(
    mini_app: FastAPI, role: str
) -> None:
    for merchant in (MINI_A, MINI_B):
        users = [
            u
            for u in anonymous(mini_app).get("/api/demo-users").json()["data"]
            if u["role"] == role and u["merchantId"] == merchant
        ]
        owner_body = (
            client_of(mini_app, "MERCHANT_OWNER", merchant)
            .get(f"/api/merchants/{merchant}/overview")
            .json()
        )
        for user in users:
            response = signed_in(mini_app, user["userId"]).get(
                f"/api/merchants/{merchant}/overview"
            )
            assert response.status_code == 200
            assert response.json()["merchantId"] == merchant
            assert response.json() == owner_body  # the same body for every user of one merchant


@pytest.mark.parametrize("route", ENGINE_ROUTES, ids=lambda r: r[0])
def test_ac8_an_engine_answer_never_carries_the_samples_content(
    mini_app: FastAPI, route: Any
) -> None:
    from tests.api.route_support import sample_markers

    owner = client_of(mini_app, "MERCHANT_OWNER", MINI_A)
    response = call(owner, route, f"/api/merchants/{MINI_A}")
    assert not any(marker in response.text for marker in sample_markers())
