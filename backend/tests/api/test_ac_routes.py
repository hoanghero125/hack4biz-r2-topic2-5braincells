"""AC-2: every route answers in SAMPLE mode with its status and a body of its response model."""

from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import BaseModel

from mra.api import sample_data as sd
from mra.api import schemas as m
from tests.api.route_support import assert_not_available
from tests.api.support import (
    all_pages,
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


def valid(model: type[BaseModel], body: Any) -> None:
    """The body parses as the model, by its camelCase names, with nothing left over."""
    parsed = model.model_validate(body)
    again = parsed.model_dump(mode="json", by_alias=True)
    assert set(again) == set(body), f"{model.__name__}: keys differ"


@pytest.fixture
def owner(sample_app: FastAPI) -> TestClient:
    return signed_in(sample_app, sd.USER_COMPANY_OWNER)


# --- open routes ------------------------------------------------------------------------------


def test_ac2_meta(sample_app: FastAPI) -> None:
    response = anonymous(sample_app).get("/api/meta")
    assert response.status_code == 200
    valid(m.Meta, response.json())
    assert response.json()["dataSource"] == "SAMPLE"
    # sample mode says every part is sample content and that nothing is stored
    assert response.json()["availability"] == {
        **{
            part: "SAMPLE"
            for part in (
                "orders",
                "findings",
                "proposals",
                "consents",
                "auditEvents",
                "overview",
                "measures",
                "recommendation",
                "investigations",
                "bankSummary",
                "rootCauses",
            )
        },
        "writesStored": False,
    }


def test_ac2_demo_users(sample_app: FastAPI) -> None:
    response = anonymous(sample_app).get("/api/demo-users")
    assert response.status_code == 200
    valid(m.DemoUserList, response.json())


def test_ac2_session_routes(sample_app: FastAPI) -> None:
    client = anonymous(sample_app)
    signed = client.post("/api/session", json={"userId": sd.USER_COMPANY_OWNER})
    assert signed.status_code == 200
    valid(m.SessionUser, signed.json())
    got = client.get("/api/session")
    assert got.status_code == 200
    valid(m.SessionUser, got.json())
    assert client.delete("/api/session").status_code == 204


# --- GET routes of a company merchant ---------------------------------------------------------


def test_ac2_merchants_and_overview(owner: TestClient) -> None:
    listed = owner.get("/api/merchants")
    assert listed.status_code == 200
    valid(m.MerchantList, listed.json())
    overview = owner.get(f"{BASE_A}/overview")
    assert overview.status_code == 200
    valid(m.MerchantOverview, overview.json())
    assert overview.json()["merchantId"] == A


def test_ac2_orders_and_order_detail(owner: TestClient) -> None:
    page = owner.get(f"{BASE_A}/orders")
    assert page.status_code == 200
    valid(m.OrderSummaryPage, page.json())
    assert page.json()["data"], "the sample has orders"
    order_id = page.json()["data"][0]["orderId"]
    detail = owner.get(f"{BASE_A}/orders/{order_id}")
    assert detail.status_code == 200
    valid(m.OrderDetail, detail.json())
    assert detail.json()["orderId"] == order_id


def test_ac2_findings(owner: TestClient) -> None:
    response = owner.get(f"{BASE_A}/findings")
    assert response.status_code == 200
    valid(m.FindingPage, response.json())
    assert response.json()["data"]


def test_ac2_proposals_and_proposal_detail(owner: TestClient) -> None:
    page = owner.get(f"{BASE_A}/proposals")
    assert page.status_code == 200
    valid(m.ProposalPage, page.json())
    assert page.json()["data"]
    proposal_id = page.json()["data"][0]["proposalId"]
    detail = owner.get(f"{BASE_A}/proposals/{proposal_id}")
    assert detail.status_code == 200
    valid(m.Proposal, detail.json())
    assert detail.json() == page.json()["data"][0]


@pytest.mark.parametrize("group_by", ["CHANNEL", "PROVIDER"])
def test_ac2_measures(owner: TestClient, group_by: str) -> None:
    response = owner.get(f"{BASE_A}/measures", params={"groupBy": group_by})
    assert response.status_code == 200
    valid(m.MeasureSheet, response.json())
    assert response.json()["groupBy"] == group_by
    assert response.json()["merchantId"] == A


def test_ac2_measures_default_to_channel(owner: TestClient) -> None:
    assert owner.get(f"{BASE_A}/measures").json()["groupBy"] == "CHANNEL"


def test_ac2_recommendation_and_regenerate(owner: TestClient) -> None:
    got = owner.get(f"{BASE_A}/recommendation")
    assert got.status_code == 200
    valid(m.Recommendation, got.json())
    # sample mode stores nothing, so regenerating is refused (the recommendation is not computed)
    assert_not_available(owner.post(f"{BASE_A}/recommendation/regenerate"))
    assert owner.get(f"{BASE_A}/recommendation").json() == got.json()


def test_ac2_consents_list_and_record(owner: TestClient) -> None:
    listed = owner.get(f"{BASE_A}/consents")
    assert listed.status_code == 200
    valid(m.ConsentList, listed.json())
    # sample mode stores nothing, so recording a consent is refused
    body = {
        "purpose": "BANK_ADVISORY",
        "decision": "WITHDRAW",
        "textVersion": "bank-advisory-2026-12-18-v2-vi",
    }
    assert_not_available(owner.post(f"{BASE_A}/consents", json=body))


def test_ac2_recording_a_consent_answers_501_and_nothing_changes(
    sample_app: FastAPI, owner: TestClient
) -> None:
    before = owner.get(f"{BASE_A}/consents").json()
    body = {
        "purpose": "BANK_ADVISORY",
        "decision": "WITHDRAW",
        "textVersion": "bank-advisory-2026-12-18-v2-vi",
    }
    assert_not_available(owner.post(f"{BASE_A}/consents", json=body))
    assert owner.get(f"{BASE_A}/consents").json() == before
    bank = signed_in(sample_app, sd.USER_BANK_STAFF)
    assert bank.get(f"/api/bank/merchants/{A}/summary").status_code == 200


def test_ac2_audit_events(owner: TestClient) -> None:
    response = owner.get(f"{BASE_A}/audit-events")
    assert response.status_code == 200
    valid(m.AuditEventPage, response.json())
    assert response.json()["data"]


def test_ac2_reference_routes(owner: TestClient) -> None:
    roots = owner.get("/api/reference/root-causes")
    assert roots.status_code == 200
    valid(m.RootCauseList, roots.json())
    assert roots.json()["data"]
    rules = owner.get("/api/reference/rules")
    assert rules.status_code == 200
    valid(m.RuleParameterList, rules.json())
    assert rules.json()["data"]


def test_ac2_a_stored_investigation_is_served(sample_app: FastAPI) -> None:
    cases = order_cases(sample_app, lambda c: c.item["latestInvestigation"] is not None)
    assert cases, "the sample holds no order with an investigation"
    for case in cases:
        investigation_id = case.item["latestInvestigation"]["investigationId"]
        response = signed_in(sample_app, case.user["userId"]).get(
            f"{case.base}/investigations/{investigation_id}"
        )
        assert response.status_code == 200
        valid(m.Investigation, response.json())
        assert response.json()["orderId"] == case.item["orderId"]


def test_ac2_the_household_merchant_answers_too(sample_app: FastAPI) -> None:
    client = signed_in(sample_app, sd.USER_HOUSEHOLD_OWNER)
    base = f"/api/merchants/{B}"
    for tail, model in (
        ("overview", m.MerchantOverview),
        ("orders", m.OrderSummaryPage),
        ("findings", m.FindingPage),
        ("proposals", m.ProposalPage),
        ("recommendation", m.Recommendation),
        ("consents", m.ConsentList),
        ("audit-events", m.AuditEventPage),
    ):
        response = client.get(f"{base}/{tail}")
        assert response.status_code == 200, tail
        valid(model, response.json())


# --- POST routes ------------------------------------------------------------------------------


# An investigation is started by the command `mra agent run`, not by a route.


def test_ac2_record_a_determination(sample_app: FastAPI) -> None:
    # sample mode stores nothing, so a determination is refused and the finding stays as it was
    cases = finding_cases(sample_app, lambda c: c.item["state"] == "AWAITING_DETERMINATION")
    assert cases
    case = cases[0]
    client = signed_in(sample_app, case.user["userId"])
    response = client.post(
        f"{case.base}/findings/{case.item['findingId']}/determinations",
        json={"answer": "ACCEPT_RULES", "note": "agreed"},
    )
    assert_not_available(response)
    after = all_pages(client, f"{case.base}/findings")
    assert case.item in after


def test_ac2_approve_a_proposal(sample_app: FastAPI) -> None:
    cases = proposal_cases(
        sample_app,
        lambda c: (
            c.item["state"] == "PROPOSED"
            and not c.item["findingChangedSinceSnapshot"]
            and c.user["role"] == "MERCHANT_OWNER"
        ),
    )
    assert cases
    case = cases[0]
    client = signed_in(sample_app, case.user["userId"])
    url = f"{case.base}/proposals/{case.item['proposalId']}"
    # sample mode stores nothing, so an approval is refused and the proposal stays as it was
    assert_not_available(client.post(f"{url}/approvals", json={"decision": "APPROVE"}))
    assert client.get(url).json() == case.item


def test_ac2_export_an_approved_proposal(sample_app: FastAPI) -> None:
    cases = proposal_cases(
        sample_app, lambda c: c.item["state"] == "APPROVED" and c.user["role"] == "MERCHANT_OWNER"
    )
    assert cases
    case = cases[0]
    client = signed_in(sample_app, case.user["userId"])
    url = f"{case.base}/proposals/{case.item['proposalId']}"
    # sample mode stores nothing, so there is no export pack to hand over
    assert_not_available(client.post(f"{url}/export"))
    assert client.get(url).json() == case.item


# --- bank staff -------------------------------------------------------------------------------


def test_ac2_the_bank_summary_replaces_the_portfolio(sample_app: FastAPI) -> None:
    bank = signed_in(sample_app, sd.USER_BANK_STAFF)
    response = bank.get(f"/api/bank/merchants/{A}/summary")
    assert response.status_code == 200
    valid(m.BankMerchantSummary, response.json())
    assert response.json()["totals"]["merchantId"] == A
    assert_error(bank.get("/api/bank/portfolio"), 404, "NOT_FOUND")


def test_ac2_there_is_no_questions_route(owner: TestClient) -> None:
    assert_error(owner.post(f"{BASE_A}/questions", json={"question": "why"}), 404, "NOT_FOUND")
