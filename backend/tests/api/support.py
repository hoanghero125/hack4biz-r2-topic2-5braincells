"""Helpers shared by the API acceptance tests: sign in, find sample cases, walk responses."""

import math
import re
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from typing import Any

from fastapi import FastAPI
from fastapi.testclient import TestClient
from httpx import Response

Json = Any

DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
TIMESTAMP = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(\.\d+)?(Z|[+-]\d{2}:\d{2})$")
UPPER_SNAKE = re.compile(r"^[A-Z][A-Z0-9]*(_[A-Z0-9]+)*$")
CAMEL = re.compile(r"^[a-z][A-Za-z0-9]*$")


def signed_in(app: FastAPI, user_id: str, *, raise_server_exceptions: bool = True) -> TestClient:
    """A new client with `user_id` signed in."""
    client = TestClient(app, raise_server_exceptions=raise_server_exceptions)
    response = client.post("/api/session", json={"userId": user_id})
    assert response.status_code == 200, f"sign-in answered {response.status_code}"
    return client


def anonymous(app: FastAPI) -> TestClient:
    return TestClient(app)


def demo_users(app: FastAPI) -> list[Json]:
    response = TestClient(app).get("/api/demo-users")
    assert response.status_code == 200
    users: list[Json] = response.json()["data"]
    return users


def merchant_owners(app: FastAPI) -> dict[str, str]:
    """merchantId -> user id of that merchant's owner."""
    return {u["merchantId"]: u["userId"] for u in demo_users(app) if u["role"] == "MERCHANT_OWNER"}


def merchant_users(app: FastAPI) -> list[Json]:
    return [u for u in demo_users(app) if u["merchantId"] is not None]


def assert_error(response: Response, status: int, code: str) -> None:
    """The one error shape, with this status and code."""
    assert response.status_code == status, f"answered {response.status_code}, wanted {status}"
    body = response.json()
    assert set(body) == {"error"}
    assert set(body["error"]) == {"code", "message", "details"}
    assert body["error"]["code"] == code
    assert isinstance(body["error"]["message"], str) and body["error"]["message"]


def all_pages(client: TestClient, url: str, **params: Any) -> list[Json]:
    """Every item of a paginated list, 100 at a time."""
    items: list[Json] = []
    page = 1
    while True:
        response = client.get(url, params={**params, "page": page, "pageSize": 100})
        assert response.status_code == 200, f"{url} answered {response.status_code}"
        body = response.json()
        items.extend(body["data"])
        if page >= body["pagination"]["totalPages"]:
            return items
        page += 1


def expected_pages(total: int, page_size: int) -> int:
    return math.ceil(total / page_size)


# --- Finding sample cases through the API ----------------------------------------------------


@dataclass(frozen=True)
class Case:
    """An item of the sample and the user that sees it."""

    user: Json
    item: Json

    @property
    def merchant_id(self) -> str:
        merchant: str = self.user["merchantId"]
        return merchant

    @property
    def base(self) -> str:
        return f"/api/merchants/{self.merchant_id}"


def proposal_cases(app: FastAPI, wanted: Callable[[Case], bool] = lambda _: True) -> list[Case]:
    """Every proposal, once for every merchant user that may open its merchant."""
    cases: list[Case] = []
    for user in merchant_users(app):
        client = signed_in(app, user["userId"])
        for item in all_pages(client, f"/api/merchants/{user['merchantId']}/proposals"):
            case = Case(user, item)
            if wanted(case):
                cases.append(case)
    return cases


def finding_cases(app: FastAPI, wanted: Callable[[Case], bool] = lambda _: True) -> list[Case]:
    cases: list[Case] = []
    for user in merchant_users(app):
        if user["role"] != "MERCHANT_OWNER":
            continue
        client = signed_in(app, user["userId"])
        for item in all_pages(client, f"/api/merchants/{user['merchantId']}/findings"):
            case = Case(user, item)
            if wanted(case):
                cases.append(case)
    return cases


def order_cases(app: FastAPI, wanted: Callable[[Case], bool] = lambda _: True) -> list[Case]:
    """Every order of every merchant as its detail, seen by the merchant's owner."""
    cases: list[Case] = []
    for merchant_id, owner_id in merchant_owners(app).items():
        client = signed_in(app, owner_id)
        owner = next(u for u in demo_users(app) if u["userId"] == owner_id)
        for summary in all_pages(client, f"/api/merchants/{merchant_id}/orders"):
            response = client.get(f"/api/merchants/{merchant_id}/orders/{summary['orderId']}")
            assert response.status_code == 200
            case = Case(owner, response.json())
            if wanted(case):
                cases.append(case)
    return cases


def owner_case(case: Case, app: FastAPI) -> TestClient:
    """A client signed in as the merchant's owner (the user of the case for orders)."""
    return signed_in(app, merchant_owners(app)[case.merchant_id])


# --- Walking JSON ----------------------------------------------------------------------------


def items(node: Json) -> Iterator[tuple[str, Json]]:
    """Every (key, value) pair of every object in `node`; free-form `payload` objects are not
    entered."""
    if isinstance(node, dict):
        for key, value in node.items():
            yield key, value
            if key != "payload":
                yield from items(value)
    elif isinstance(node, list):
        for element in node:
            yield from items(element)


def strings(node: Json) -> Iterator[str]:
    if isinstance(node, str):
        yield node
    elif isinstance(node, dict):
        for value in node.values():
            yield from strings(value)
    elif isinstance(node, list):
        for element in node:
            yield from strings(element)


def sample_responses(app: FastAPI) -> list[tuple[str, Json]]:
    """The body of every route of the sample that answers with data, labelled by route."""
    found: list[tuple[str, Json]] = []

    def take(label: str, response: Response) -> Json:
        assert response.status_code in (200, 201, 202), f"{label} answered {response.status_code}"
        body = response.json()
        found.append((label, body))
        return body

    anon = anonymous(app)
    take("meta", anon.get("/api/meta"))
    users = take("demo-users", anon.get("/api/demo-users"))["data"]
    bank_user = next(u for u in users if u["role"] == "BANK_STAFF")
    for user in users:
        if user["merchantId"] is None:
            continue
        client = signed_in(app, user["userId"])
        mid = user["merchantId"]
        base = f"/api/merchants/{mid}"
        take("session", client.get("/api/session"))
        take("merchants", client.get("/api/merchants"))
        take("overview", client.get(f"{base}/overview"))
        for group in ("CHANNEL", "PROVIDER"):
            take("measures", client.get(f"{base}/measures", params={"groupBy": group}))
        take("recommendation", client.get(f"{base}/recommendation"))
        take("regenerate", client.post(f"{base}/recommendation/regenerate"))
        take("consents", client.get(f"{base}/consents"))
        take("audit-events", client.get(f"{base}/audit-events", params={"pageSize": 100}))
        take("root-causes", client.get("/api/reference/root-causes"))
        take("rules", client.get("/api/reference/rules"))
        take("orders", client.get(f"{base}/orders", params={"pageSize": 100}))
        for summary in all_pages(client, f"{base}/orders"):
            detail = take("order", client.get(f"{base}/orders/{summary['orderId']}"))
            latest = detail["latestInvestigation"]
            if latest is not None:
                take(
                    "investigation",
                    client.get(f"{base}/investigations/{latest['investigationId']}"),
                )
        take("findings", client.get(f"{base}/findings", params={"pageSize": 100}))
        for proposal in all_pages(client, f"{base}/proposals"):
            take("proposal", client.get(f"{base}/proposals/{proposal['proposalId']}"))
            exported = client.post(f"{base}/proposals/{proposal['proposalId']}/export")
            if exported.status_code == 200:
                found.append(("export", exported.json()))
    bank = signed_in(app, bank_user["userId"])
    for merchant_id in {u["merchantId"] for u in users if u["merchantId"] is not None}:
        response = bank.get(f"/api/bank/merchants/{merchant_id}/summary")
        if response.status_code == 200:
            found.append(("bank-summary", response.json()))
    return found
