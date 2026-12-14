"""AC-5: demo users, the signed cookie, sign-in and sign-out, one merchant per merchant user."""

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from mra.api import sample_data as sd
from mra.api.app import create_app
from tests.api.support import anonymous, assert_error, demo_users, signed_in

COOKIE = "mra_session"


def test_ac5_demo_users_list_the_three_roles(client: TestClient) -> None:
    response = client.get("/api/demo-users")
    assert response.status_code == 200
    users = response.json()["data"]
    roles = {u["role"] for u in users}
    assert {"MERCHANT_OWNER", "MERCHANT_ACCOUNTANT", "BANK_STAFF"} <= roles
    assert roles <= {"MERCHANT_OWNER", "MERCHANT_ACCOUNTANT", "SECOND_APPROVER", "BANK_STAFF"}


def test_ac5_demo_users_are_open_without_signing_in(client: TestClient) -> None:
    assert client.get("/api/demo-users").status_code == 200
    assert client.get("/api/meta").status_code == 200


def test_ac5_demo_users_carry_id_name_role_and_merchant(sample_app: FastAPI) -> None:
    users = demo_users(sample_app)
    assert len({u["userId"] for u in users}) == len(users)
    for user in users:
        assert set(user) == {"userId", "displayName", "role", "merchantId"}
        assert user["displayName"]
        assert (user["merchantId"] is None) == (user["role"] == "BANK_STAFF")


def test_ac5_the_sample_has_the_documented_users(sample_app: FastAPI) -> None:
    by_id = {u["userId"]: u for u in demo_users(sample_app)}
    company_owner = by_id[sd.USER_COMPANY_OWNER]
    company_accountant = by_id[sd.USER_COMPANY_ACCOUNTANT]
    household_owner = by_id[sd.USER_HOUSEHOLD_OWNER]
    second_approver = by_id[sd.USER_HOUSEHOLD_SECOND_APPROVER]
    assert company_owner["role"] == "MERCHANT_OWNER"
    assert company_accountant["role"] == "MERCHANT_ACCOUNTANT"
    assert household_owner["role"] == "MERCHANT_OWNER"
    assert second_approver["role"] == "SECOND_APPROVER"
    assert by_id[sd.USER_BANK_STAFF]["role"] == "BANK_STAFF"
    assert company_owner["merchantId"] == company_accountant["merchantId"] == sd.MERCHANT_COMPANY
    assert household_owner["merchantId"] == second_approver["merchantId"] == sd.MERCHANT_HOUSEHOLD


def test_ac5_signing_in_sets_an_http_only_signed_cookie(client: TestClient) -> None:
    response = client.post("/api/session", json={"userId": sd.USER_COMPANY_OWNER})
    assert response.status_code == 200
    header = response.headers["set-cookie"]
    assert header.startswith(f"{COOKIE}=")
    assert "httponly" in header.lower()
    assert "samesite=lax" in header.lower()
    assert "path=/" in header.lower()
    value = response.cookies[COOKIE]
    assert value != sd.USER_COMPANY_OWNER
    assert sd.USER_COMPANY_OWNER in value
    assert len(value) > len(sd.USER_COMPANY_OWNER) + 20, "no room for a signature"


def test_ac5_sign_in_answers_with_the_user(client: TestClient) -> None:
    body = client.post("/api/session", json={"userId": sd.USER_COMPANY_ACCOUNTANT}).json()
    assert body == {
        "userId": sd.USER_COMPANY_ACCOUNTANT,
        "displayName": body["displayName"],
        "role": "MERCHANT_ACCOUNTANT",
        "merchantId": sd.MERCHANT_COMPANY,
    }


def test_ac5_get_session_returns_the_signed_in_user(client: TestClient) -> None:
    client.post("/api/session", json={"userId": sd.USER_HOUSEHOLD_OWNER})
    body = client.get("/api/session").json()
    assert body["userId"] == sd.USER_HOUSEHOLD_OWNER
    assert body["role"] == "MERCHANT_OWNER"
    assert body["merchantId"] == sd.MERCHANT_HOUSEHOLD


def test_ac5_signing_in_again_switches_user(client: TestClient) -> None:
    client.post("/api/session", json={"userId": sd.USER_HOUSEHOLD_OWNER})
    client.post("/api/session", json={"userId": sd.USER_BANK_STAFF})
    body = client.get("/api/session").json()
    assert body["userId"] == sd.USER_BANK_STAFF
    assert body["merchantId"] is None


def test_ac5_sign_out_answers_204_and_the_next_get_is_401(sample_app: FastAPI) -> None:
    client = signed_in(sample_app, sd.USER_COMPANY_OWNER)
    response = client.delete("/api/session")
    assert response.status_code == 204
    assert response.content == b""
    assert COOKIE in response.headers["set-cookie"]
    assert_error(client.get("/api/session"), 401, "NOT_SIGNED_IN")


def test_ac5_sign_out_when_not_signed_in_is_still_204(client: TestClient) -> None:
    assert client.delete("/api/session").status_code == 204


def test_ac5_unknown_user_id_is_404(client: TestClient) -> None:
    assert_error(client.post("/api/session", json={"userId": "NO-SUCH-USER"}), 404, "NOT_FOUND")


@pytest.mark.parametrize("body", [{}, {"userId": 5}, {"userId": "x", "role": "BANK_STAFF"}])
def test_ac5_a_bad_sign_in_body_is_422(client: TestClient, body: dict[str, object]) -> None:
    assert_error(client.post("/api/session", json=body), 422, "VALIDATION_ERROR")


def test_ac5_a_merchant_user_opens_only_their_merchant(sample_app: FastAPI) -> None:
    for user_id, own, other in (
        (sd.USER_COMPANY_OWNER, sd.MERCHANT_COMPANY, sd.MERCHANT_HOUSEHOLD),
        (sd.USER_COMPANY_ACCOUNTANT, sd.MERCHANT_COMPANY, sd.MERCHANT_HOUSEHOLD),
        (sd.USER_HOUSEHOLD_OWNER, sd.MERCHANT_HOUSEHOLD, sd.MERCHANT_COMPANY),
    ):
        client = signed_in(sample_app, user_id)
        assert client.get(f"/api/merchants/{own}/overview").status_code == 200
        assert_error(client.get(f"/api/merchants/{other}/overview"), 403, "FORBIDDEN_MERCHANT")
        listed = client.get("/api/merchants").json()["data"]
        assert [m["merchantId"] for m in listed] == [own]


def test_ac5_a_cookie_signed_with_another_secret_is_refused(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("MRA_SESSION_SECRET", "first-secret-for-the-test")
    first = create_app(None)
    cookie = signed_in(first, sd.USER_COMPANY_OWNER).cookies[COOKIE]
    monkeypatch.setenv("MRA_SESSION_SECRET", "second-secret-for-the-test")
    second = create_app(None)
    refused = anonymous(second)
    refused.cookies.set(COOKIE, cookie)
    assert_error(refused.get("/api/session"), 401, "NOT_SIGNED_IN")


def test_ac5_a_cookie_signed_with_the_same_secret_is_accepted_by_another_app(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("MRA_SESSION_SECRET", "shared-secret-for-the-test")
    cookie = signed_in(create_app(None), sd.USER_COMPANY_OWNER).cookies[COOKIE]
    accepted = anonymous(create_app(None))
    accepted.cookies.set(COOKIE, cookie)
    assert accepted.get("/api/session").json()["userId"] == sd.USER_COMPANY_OWNER


def test_ac5_the_secret_is_not_in_the_cookie(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("MRA_SESSION_SECRET", "do-not-leak-this-secret")
    cookie = signed_in(create_app(None), sd.USER_COMPANY_OWNER).cookies[COOKIE]
    assert "do-not-leak-this-secret" not in cookie
