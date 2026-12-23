"""AC-4: the one error shape and every status and code of the table."""

from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from mra.api import sample_data as sd
from tests.api.route_support import assert_not_available
from tests.api.support import (
    Case,
    anonymous,
    assert_error,
    finding_cases,
    order_cases,
    proposal_cases,
    signed_in,
)

A = sd.MERCHANT_COMPANY
B = sd.MERCHANT_HOUSEHOLD
BASE_A = f"/api/merchants/{A}"
BASE_B = f"/api/merchants/{B}"
CANARY = "LEAK-CANARY-123"
APPROVE = {"decision": "APPROVE"}
REJECT = {"decision": "REJECT", "note": "not agreed"}
FIRST_APPROVER_ROLES = ("MERCHANT_OWNER", "MERCHANT_ACCOUNTANT")

# method, url, json body: every route that needs a signed-in user, with ids that need not exist
# (the investigation start is not a route: the command `mra agent run` starts them)
GUARDED: list[tuple[str, str, dict[str, Any] | None]] = [
    ("get", "/api/session", None),
    ("get", "/api/merchants", None),
    ("get", f"{BASE_A}/overview", None),
    ("get", f"{BASE_A}/orders", None),
    ("get", f"{BASE_A}/orders/X", None),
    ("get", f"{BASE_A}/findings", None),
    ("get", f"{BASE_A}/investigations/X", None),
    ("get", f"{BASE_A}/proposals", None),
    ("get", f"{BASE_A}/proposals/X", None),
    ("get", f"{BASE_A}/measures", None),
    ("get", f"{BASE_A}/recommendation", None),
    ("get", f"{BASE_A}/consents", None),
    ("get", f"{BASE_A}/audit-events", None),
    ("get", f"/api/bank/merchants/{A}/summary", None),
    ("get", "/api/reference/root-causes", None),
    ("get", "/api/reference/rules", None),
    ("post", f"{BASE_A}/findings/X/determinations", {"answer": "DEFER", "note": "n"}),
    ("post", f"{BASE_A}/proposals/X/approvals", APPROVE),
    ("post", f"{BASE_A}/proposals/X/export", None),
    ("post", f"{BASE_A}/recommendation/regenerate", None),
    (
        "post",
        f"{BASE_A}/consents",
        {
            "purpose": "BANK_ADVISORY",
            "decision": "GRANT",
            "textVersion": "bank-advisory-2026-12-18-v2-vi",
        },
    ),
]


def decided_by_first_approvers(case: Case) -> bool:
    return case.user["role"] in FIRST_APPROVER_ROLES


def approval_url(case: Case) -> str:
    return f"{case.base}/proposals/{case.item['proposalId']}/approvals"


def post_as(app: FastAPI, case: Case, url: str, body: dict[str, Any] | None = None) -> Any:
    return signed_in(app, case.user["userId"]).post(url, json=body)


# --- 401 --------------------------------------------------------------------------------------


@pytest.mark.parametrize(("method", "url", "body"), GUARDED)
def test_ac4_no_cookie_is_401_not_signed_in(
    sample_app: FastAPI, method: str, url: str, body: dict[str, Any] | None
) -> None:
    response = anonymous(sample_app).request(method, url, json=body)
    assert_error(response, 401, "NOT_SIGNED_IN")


@pytest.mark.parametrize(
    "damage", ["flip_last", "drop_last_part", "other_user", "garbage", "empty"]
)
def test_ac4_a_malformed_or_tampered_cookie_is_401(sample_app: FastAPI, damage: str) -> None:
    good = signed_in(sample_app, sd.USER_COMPANY_OWNER).cookies["mra_session"]
    cookies = {
        "flip_last": good[:-1] + ("0" if good[-1] != "0" else "1"),
        "drop_last_part": good[:-8],
        "other_user": good.replace(sd.USER_COMPANY_OWNER, sd.USER_BANK_STAFF),
        "garbage": "not-a-cookie",
        "empty": "",
    }
    client = anonymous(sample_app)
    client.cookies.set("mra_session", cookies[damage])
    assert_error(client.get("/api/session"), 401, "NOT_SIGNED_IN")
    assert_error(client.get(f"{BASE_A}/overview"), 401, "NOT_SIGNED_IN")


# --- 403 --------------------------------------------------------------------------------------


@pytest.mark.parametrize("user_id", [sd.USER_COMPANY_OWNER, sd.USER_COMPANY_ACCOUNTANT])
def test_ac4_another_merchant_is_403_forbidden_merchant(sample_app: FastAPI, user_id: str) -> None:
    client = signed_in(sample_app, user_id)
    for url in (f"{BASE_B}/overview", f"{BASE_B}/orders", f"{BASE_B}/proposals"):
        assert_error(client.get(url), 403, "FORBIDDEN_MERCHANT")


def test_ac4_an_unknown_merchant_is_403_for_a_merchant_user(sample_app: FastAPI) -> None:
    client = signed_in(sample_app, sd.USER_COMPANY_OWNER)
    assert_error(client.get("/api/merchants/NO-SUCH-MERCHANT/overview"), 403, "FORBIDDEN_MERCHANT")


def test_ac4_writes_on_another_merchant_are_403_too(sample_app: FastAPI) -> None:
    client = signed_in(sample_app, sd.USER_COMPANY_OWNER)
    consent = {
        "purpose": "BANK_ADVISORY",
        "decision": "GRANT",
        "textVersion": "bank-advisory-2026-12-18-v2-vi",
    }
    assert_error(client.post(f"{BASE_B}/consents", json=consent), 403, "FORBIDDEN_MERCHANT")
    assert_error(
        client.post(f"{BASE_B}/proposals/X/approvals", json=APPROVE), 403, "FORBIDDEN_MERCHANT"
    )


@pytest.mark.parametrize("merchant_id", [A, B, "NO-SUCH-MERCHANT"])
def test_ac4_bank_staff_on_a_merchant_route_is_403_forbidden_merchant(
    sample_app: FastAPI, merchant_id: str
) -> None:
    client = signed_in(sample_app, sd.USER_BANK_STAFF)
    for tail in ("overview", "orders", "findings", "proposals", "consents", "recommendation"):
        assert_error(client.get(f"/api/merchants/{merchant_id}/{tail}"), 403, "FORBIDDEN_MERCHANT")


@pytest.mark.parametrize("user_id", [sd.USER_COMPANY_OWNER, sd.USER_HOUSEHOLD_OWNER])
def test_ac4_a_merchant_user_on_a_bank_route_is_403_forbidden_merchant(
    sample_app: FastAPI, user_id: str
) -> None:
    client = signed_in(sample_app, user_id)
    for merchant_id in (A, B):
        response = client.get(f"/api/bank/merchants/{merchant_id}/summary")
        assert_error(response, 403, "FORBIDDEN_MERCHANT")


def test_ac4_bank_staff_gets_the_summary_of_a_consenting_merchant(sample_app: FastAPI) -> None:
    response = signed_in(sample_app, sd.USER_BANK_STAFF).get(f"/api/bank/merchants/{A}/summary")
    assert response.status_code == 200
    body = response.json()
    assert set(body) == {"merchant", "consent", "totals", "recommendation"}
    assert body["merchant"]["merchantId"] == A
    assert body["consent"]["purpose"] == "BANK_ADVISORY"
    assert body["consent"]["status"] == "GRANTED"


def test_ac4_a_merchant_that_has_not_consented_is_403_consent_required(
    sample_app: FastAPI,
) -> None:
    client = signed_in(sample_app, sd.USER_BANK_STAFF)
    assert_error(client.get(f"/api/bank/merchants/{B}/summary"), 403, "CONSENT_REQUIRED")


def test_ac4_the_consent_state_the_summary_depends_on_is_visible_to_the_merchant(
    sample_app: FastAPI,
) -> None:
    def advisory_status(user_id: str, merchant_id: str) -> str:
        rows = signed_in(sample_app, user_id).get(f"/api/merchants/{merchant_id}/consents").json()
        status: str = next(c for c in rows["data"] if c["purpose"] == "BANK_ADVISORY")["status"]
        return status

    assert advisory_status(sd.USER_COMPANY_OWNER, A) == "GRANTED"
    assert advisory_status(sd.USER_HOUSEHOLD_OWNER, B) != "GRANTED"


# The first-approval rule of the old stub (a designated second approver cannot give the first
# approval) is gone: any approver of the merchant may give either approval.


# --- 404 --------------------------------------------------------------------------------------


def test_ac4_unknown_ids_in_the_own_merchant_are_404(sample_app: FastAPI) -> None:
    client = signed_in(sample_app, sd.USER_COMPANY_OWNER)
    for response in (
        client.get(f"{BASE_A}/orders/NO-SUCH-ORDER"),
        client.get(f"{BASE_A}/proposals/NO-SUCH-PROPOSAL"),
        client.get(f"{BASE_A}/investigations/NO-SUCH-INVESTIGATION"),
        # the path of the removed investigation start answers 404 like any unknown path
        client.post(f"{BASE_A}/orders/NO-SUCH-ORDER/investigations", json={}),
    ):
        assert_error(response, 404, "NOT_FOUND")


def test_ac4_another_merchants_order_through_the_own_path_is_404(sample_app: FastAPI) -> None:
    own = {c.item["orderId"] for c in order_cases(sample_app) if c.merchant_id == A}
    others = [c.item["orderId"] for c in order_cases(sample_app) if c.merchant_id == B]
    foreign = [o for o in others if o not in own]
    assert foreign, "the sample holds no order of the household merchant that is not the company's"
    client = signed_in(sample_app, sd.USER_COMPANY_OWNER)
    for order_id in foreign:
        assert_error(client.get(f"{BASE_A}/orders/{order_id}"), 404, "NOT_FOUND")
        # the path of the removed investigation start answers 404 like any unknown path
        assert_error(
            client.post(f"{BASE_A}/orders/{order_id}/investigations", json={}), 404, "NOT_FOUND"
        )


def test_ac4_another_merchants_proposal_through_the_own_path_is_404(sample_app: FastAPI) -> None:
    own = {c.item["proposalId"] for c in proposal_cases(sample_app) if c.merchant_id == A}
    foreign = {c.item["proposalId"] for c in proposal_cases(sample_app) if c.merchant_id == B} - own
    assert foreign, (
        "the sample holds no proposal of the household merchant that is not the company's"
    )
    client = signed_in(sample_app, sd.USER_COMPANY_OWNER)
    for proposal_id in foreign:
        assert_error(client.get(f"{BASE_A}/proposals/{proposal_id}"), 404, "NOT_FOUND")


def test_ac4_an_unknown_merchant_is_404_for_bank_staff(sample_app: FastAPI) -> None:
    client = signed_in(sample_app, sd.USER_BANK_STAFF)
    assert_error(client.get("/api/bank/merchants/NO-SUCH-MERCHANT/summary"), 404, "NOT_FOUND")


@pytest.mark.parametrize("signed", [True, False])
@pytest.mark.parametrize(
    ("method", "url"),
    [
        ("get", "/api/no-such-route"),
        ("get", "/nothing"),
        ("get", "/api/bank/portfolio"),
        ("post", f"{BASE_A}/questions"),
        ("get", f"{BASE_A}/questions"),
        ("post", f"{BASE_A}/orders/X/investigations"),
    ],
)
def test_ac4_an_unknown_route_is_404(
    sample_app: FastAPI, signed: bool, method: str, url: str
) -> None:
    client = signed_in(sample_app, sd.USER_COMPANY_OWNER) if signed else anonymous(sample_app)
    assert_error(client.request(method, url), 404, "NOT_FOUND")


def test_ac4_a_wrong_method_is_405_in_the_same_shape(sample_app: FastAPI) -> None:
    client = signed_in(sample_app, sd.USER_COMPANY_OWNER)
    assert_error(client.delete("/api/meta"), 405, "METHOD_NOT_ALLOWED")
    assert_error(client.put(f"{BASE_A}/orders"), 405, "METHOD_NOT_ALLOWED")


# --- 501: sample mode stores nothing, so its writes are refused -------------------------------
# Each of these was a sample-mode write that answered "what the change would produce"; now it
# answers 501 NOT_AVAILABLE_YET and the next read is what it was. The behaviour they described
# (409 states, the two approvals, the export pack) is tested on stored proposals.


def unchanged(app: FastAPI, case: Case) -> None:
    after = signed_in(app, case.user["userId"]).get(
        f"{case.base}/proposals/{case.item['proposalId']}"
    )
    assert after.json() == case.item


def test_ac4_a_decision_on_a_proposal_in_any_state_is_501_and_nothing_changes(
    sample_app: FastAPI,
) -> None:
    cases = proposal_cases(sample_app, decided_by_first_approvers)
    states = {c.item["state"] for c in cases}
    assert states >= {"PROPOSED", "AWAITING_SECOND", "APPROVED", "REJECTED", "EXPORTED"}
    assert states >= {"SUPERSEDED", "DEFERRED", "NEEDS_DETERMINATION"}
    for case in cases:
        assert_not_available(post_as(sample_app, case, approval_url(case), APPROVE))
        assert_not_available(post_as(sample_app, case, approval_url(case), REJECT))
        unchanged(sample_app, case)


def test_ac4_approving_twice_is_501_twice_and_stores_nothing(sample_app: FastAPI) -> None:
    case = proposal_cases(
        sample_app, lambda c: c.item["state"] == "PROPOSED" and decided_by_first_approvers(c)
    )[0]
    client = signed_in(sample_app, case.user["userId"])
    for _ in range(2):
        assert_not_available(client.post(approval_url(case), json=APPROVE))
    unchanged(sample_app, case)


def test_ac4_a_rejection_without_a_reason_is_still_422_not_501(sample_app: FastAPI) -> None:
    case = proposal_cases(
        sample_app, lambda c: c.item["state"] == "PROPOSED" and decided_by_first_approvers(c)
    )[0]
    bodies = [
        {"decision": "REJECT"},
        {"decision": "REJECT", "note": ""},
        {"decision": "REJECT", "note": "  "},
    ]
    for body in bodies:
        response = post_as(sample_app, case, approval_url(case), body)
        assert_error(response, 422, "VALIDATION_ERROR")
        details = response.json()["error"]["details"]
        assert {"field": "note", "message": "A rejection needs a reason."} in details


def test_ac4_exporting_a_proposal_in_any_state_is_501_and_nothing_changes(
    sample_app: FastAPI,
) -> None:
    cases = proposal_cases(sample_app)
    assert {c.item["state"] for c in cases} >= {"APPROVED", "EXPORTED", "PROPOSED", "REJECTED"}
    for case in cases:
        url = f"{case.base}/proposals/{case.item['proposalId']}/export"
        assert_not_available(post_as(sample_app, case, url))
        unchanged(sample_app, case)


def test_ac4_a_determination_on_any_finding_is_501_and_nothing_changes(
    sample_app: FastAPI,
) -> None:
    cases = finding_cases(sample_app)
    assert {c.item["state"] for c in cases} >= {"AWAITING_DETERMINATION", "WATCHING", "OPEN"}
    body = {"answer": "ACCEPT_RULES", "note": "agreed"}
    for case in cases:
        url = f"{case.base}/findings/{case.item['findingId']}/determinations"
        assert_not_available(post_as(sample_app, case, url, body))
    after = {c.item["findingId"]: c.item for c in finding_cases(sample_app)}
    assert after == {c.item["findingId"]: c.item for c in cases}


def test_ac4_a_write_on_an_unknown_id_is_501_in_sample_mode_after_the_body_is_checked(
    sample_app: FastAPI,
) -> None:
    client = signed_in(sample_app, sd.USER_COMPANY_OWNER)
    determination = {"answer": "DEFER", "note": "n"}
    for response in (
        client.post(f"{BASE_A}/findings/NO-SUCH-FINDING/determinations", json=determination),
        client.post(f"{BASE_A}/proposals/NO-SUCH-PROPOSAL/approvals", json=APPROVE),
        client.post(f"{BASE_A}/proposals/NO-SUCH-PROPOSAL/export"),
    ):
        assert_not_available(response)


# --- 422 --------------------------------------------------------------------------------------


def assert_validation_error(response: Any) -> None:
    assert_error(response, 422, "VALIDATION_ERROR")
    details = response.json()["error"]["details"]
    assert isinstance(details, list) and details
    for entry in details:
        assert set(entry) == {"field", "message"}
        assert isinstance(entry["field"], str) and isinstance(entry["message"], str)
    assert CANARY not in response.text, "the submitted value is echoed"


def test_ac4_a_bad_enum_in_a_body_is_422_and_not_echoed(sample_app: FastAPI) -> None:
    client = signed_in(sample_app, sd.USER_COMPANY_OWNER)
    assert_validation_error(
        client.post(f"{BASE_A}/proposals/X/approvals", json={"decision": CANARY})
    )
    assert_validation_error(
        client.post(f"{BASE_A}/findings/X/determinations", json={"answer": CANARY, "note": "n"})
    )


def test_ac4_a_missing_field_is_422(sample_app: FastAPI) -> None:
    client = signed_in(sample_app, sd.USER_COMPANY_OWNER)
    assert_validation_error(client.post(f"{BASE_A}/findings/X/determinations", json={}))
    assert_validation_error(client.post(f"{BASE_A}/consents", json={"purpose": "BANK_ADVISORY"}))


def test_ac4_an_unknown_field_is_422_and_not_echoed(sample_app: FastAPI) -> None:
    client = signed_in(sample_app, sd.USER_COMPANY_OWNER)
    response = client.post(f"{BASE_A}/proposals/X/approvals", json={**APPROVE, CANARY: CANARY})
    assert_validation_error(response)


def test_ac4_a_bad_query_value_is_422_and_not_echoed(sample_app: FastAPI) -> None:
    client = signed_in(sample_app, sd.USER_COMPANY_OWNER)
    assert_validation_error(client.get(f"{BASE_A}/orders", params={"pageSize": CANARY}))
    assert_validation_error(client.get(f"{BASE_A}/measures", params={"groupBy": CANARY}))
    assert_validation_error(client.get(f"{BASE_A}/proposals", params={"state": CANARY}))


def test_ac4_a_body_that_is_not_json_is_422(sample_app: FastAPI) -> None:
    client = signed_in(sample_app, sd.USER_COMPANY_OWNER)
    response = client.post(
        f"{BASE_A}/proposals/X/approvals",
        content=f"{{{CANARY}",
        headers={"content-type": "application/json"},
    )
    assert_validation_error(response)


# --- 500 --------------------------------------------------------------------------------------


def test_ac4_an_unhandled_exception_is_500_internal_without_its_text(sample_app: FastAPI) -> None:
    @sample_app.get("/api/test-only-boom")
    def boom() -> None:
        raise RuntimeError("secret-internal-text /home/some/path")

    client = TestClient(sample_app, raise_server_exceptions=False)
    response = client.get("/api/test-only-boom")
    assert_error(response, 500, "INTERNAL")
    assert response.json()["error"]["details"] is None
    for leak in ("secret-internal-text", "RuntimeError", "Traceback", "/home/", ".py"):
        assert leak not in response.text
