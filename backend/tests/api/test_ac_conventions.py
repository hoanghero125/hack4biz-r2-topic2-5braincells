"""AC-3: camelCase, enums, money, dates, timestamps, and paging on every list."""

import math
from datetime import datetime
from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from mra.api import sample_data as sd
from mra.api.app import create_app
from tests.api.support import (
    CAMEL,
    DATE,
    TIMESTAMP,
    UPPER_SNAKE,
    Json,
    expected_pages,
    items,
    sample_responses,
    signed_in,
)

BASE = f"/api/merchants/{sd.MERCHANT_COMPANY}"
PAGED = [
    ("orders", f"{BASE}/orders", "expectedPayoutDate"),
    ("findings", f"{BASE}/findings", "exposureVnd"),
    ("proposals", f"{BASE}/proposals", "actionAmountVnd"),
    ("audit-events", f"{BASE}/audit-events", "occurredAt"),
]


@pytest.fixture
def owner(sample_app: FastAPI) -> TestClient:
    return signed_in(sample_app, sd.USER_COMPANY_OWNER)


def is_date_key(key: str) -> bool:
    return key in ("date", "graceEnds", "baseDay") or key.endswith("Date")


def is_timestamp_key(key: str) -> bool:
    return key == "orderTime" or key.endswith("At")


# --- keys, money, dates, timestamps: walked over every response of the sample ------------------


def test_ac3_every_key_of_every_response_is_camel_case(sample_app: FastAPI) -> None:
    bad = {key for _, body in sample_responses(sample_app) for key, _ in items(body)}
    offenders = sorted(k for k in bad if "_" in k or not CAMEL.match(k))
    assert offenders == []


def test_ac3_money_fields_are_integers(sample_app: FastAPI) -> None:
    checked = 0
    for _, body in sample_responses(sample_app):
        for key, value in items(body):
            if key.endswith("Vnd") and value is not None:
                checked += 1
                assert isinstance(value, int) and not isinstance(value, bool), key
    assert checked > 20


def test_ac3_dates_are_year_month_day(sample_app: FastAPI) -> None:
    checked = 0
    for _, body in sample_responses(sample_app):
        for key, value in items(body):
            if is_date_key(key) and value is not None:
                checked += 1
                assert DATE.match(value), key
    assert checked > 10


def test_ac3_timestamps_are_iso_8601_with_an_explicit_offset(sample_app: FastAPI) -> None:
    checked = 0
    for _, body in sample_responses(sample_app):
        for key, value in items(body):
            if is_timestamp_key(key) and value is not None:
                checked += 1
                assert isinstance(value, str) and TIMESTAMP.match(value), key
    assert checked > 10


def test_ac3_enum_values_in_the_document_are_upper_snake_case() -> None:
    schemas = create_app(None).openapi()["components"]["schemas"]
    enums = {n: s["enum"] for n, s in schemas.items() if "enum" in s}
    assert len(enums) > 10
    bad = sorted(
        f"{n}.{v}" for n, values in enums.items() for v in values if not UPPER_SNAKE.match(v)
    )
    assert bad == []


def test_ac3_property_names_in_the_document_are_camel_case() -> None:
    schemas = create_app(None).openapi()["components"]["schemas"]
    names = {p for s in schemas.values() for p in s.get("properties", {})}
    assert len(names) > 50
    assert sorted(n for n in names if not CAMEL.match(n)) == []


def test_ac3_query_parameters_in_the_document_are_camel_case() -> None:
    paths = create_app(None).openapi()["paths"]
    names = {
        p["name"]
        for ops in paths.values()
        for op in ops.values()
        for p in op.get("parameters", [])
        if p["in"] == "query"
    }
    assert {"page", "pageSize", "sortBy", "sortOrder"} <= names
    assert sorted(n for n in names if not CAMEL.match(n)) == []


def test_ac3_enum_values_in_responses_are_upper_snake_case(sample_app: FastAPI) -> None:
    enum_keys = {"role", "state", "priority", "verdict", "status", "differenceType", "blankReason"}
    seen = 0
    for _, body in sample_responses(sample_app):
        for key, value in items(body):
            if key in enum_keys and isinstance(value, str):
                seen += 1
                assert UPPER_SNAKE.match(value), f"{key}"
    assert seen > 20


# --- paging -----------------------------------------------------------------------------------


@pytest.mark.parametrize(("name", "url", "sort_key"), PAGED)
def test_ac3_default_page_size_is_25_and_the_page_is_1(
    owner: TestClient, name: str, url: str, sort_key: str
) -> None:
    del sort_key
    body = owner.get(url).json()
    assert set(body) == {"data", "pagination"}, name
    pagination = body["pagination"]
    assert set(pagination) == {"page", "pageSize", "totalItems", "totalPages"}
    assert pagination["page"] == 1
    assert pagination["pageSize"] == 25
    assert len(body["data"]) == min(25, pagination["totalItems"])


@pytest.mark.parametrize(("name", "url", "sort_key"), PAGED)
def test_ac3_total_pages_follows_total_items(
    owner: TestClient, name: str, url: str, sort_key: str
) -> None:
    del sort_key
    for size in (1, 2, 7, 100):
        pagination = owner.get(url, params={"pageSize": size}).json()["pagination"]
        assert pagination["pageSize"] == size, name
        assert pagination["totalPages"] == expected_pages(pagination["totalItems"], size)


@pytest.mark.parametrize(("name", "url", "sort_key"), PAGED)
def test_ac3_page_2_differs_from_page_1(
    owner: TestClient, name: str, url: str, sort_key: str
) -> None:
    del sort_key
    first = owner.get(url, params={"pageSize": 1, "page": 1}).json()
    second = owner.get(url, params={"pageSize": 1, "page": 2}).json()
    assert first["pagination"]["totalItems"] > 1, f"the sample has too few {name} to page"
    assert len(first["data"]) == len(second["data"]) == 1
    assert first["data"] != second["data"]
    assert second["pagination"]["page"] == 2


@pytest.mark.parametrize(("name", "url", "sort_key"), PAGED)
def test_ac3_paging_covers_every_item_once(
    owner: TestClient, name: str, url: str, sort_key: str
) -> None:
    del sort_key
    total = owner.get(url).json()["pagination"]["totalItems"]
    seen: list[Json] = []
    for page in range(1, math.ceil(total / 3) + 1):
        seen.extend(owner.get(url, params={"pageSize": 3, "page": page}).json()["data"])
    assert len(seen) == total, name
    assert len({repr(x) for x in seen}) == total


@pytest.mark.parametrize(("name", "url", "sort_key"), PAGED)
@pytest.mark.parametrize(
    "params", [{"pageSize": 101}, {"pageSize": 0}, {"page": 0}, {"page": -1}, {"pageSize": "many"}]
)
def test_ac3_a_page_or_size_out_of_range_is_422(
    owner: TestClient, name: str, url: str, sort_key: str, params: dict[str, Any]
) -> None:
    del name, sort_key
    response = owner.get(url, params=params)
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"


@pytest.mark.parametrize(("name", "url", "sort_key"), PAGED)
def test_ac3_page_size_100_is_allowed(
    owner: TestClient, name: str, url: str, sort_key: str
) -> None:
    del name, sort_key
    assert owner.get(url, params={"pageSize": 100}).status_code == 200


@pytest.mark.parametrize(("name", "url", "sort_key"), PAGED)
def test_ac3_an_unknown_sort_by_is_422(
    owner: TestClient, name: str, url: str, sort_key: str
) -> None:
    del name, sort_key
    response = owner.get(url, params={"sortBy": "nonsense"})
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"


@pytest.mark.parametrize(("name", "url", "sort_key"), PAGED)
def test_ac3_an_unknown_sort_order_is_422(
    owner: TestClient, name: str, url: str, sort_key: str
) -> None:
    del name, sort_key
    assert owner.get(url, params={"sortOrder": "SIDEWAYS"}).status_code == 422


@pytest.mark.parametrize(("name", "url", "sort_key"), PAGED)
def test_ac3_sort_by_and_sort_order_order_the_data(
    owner: TestClient, name: str, url: str, sort_key: str
) -> None:
    def column(order: str) -> list[Any]:
        response = owner.get(url, params={"sortBy": sort_key, "sortOrder": order, "pageSize": 100})
        assert response.status_code == 200
        values = [row[sort_key] for row in response.json()["data"] if row[sort_key] is not None]
        if sort_key.endswith("At"):
            return [datetime.fromisoformat(v) for v in values]
        return values

    ascending = column("ASC")
    descending = column("DESC")
    assert len(ascending) > 1, f"the sample has too few {name} with a {sort_key}"
    assert ascending == sorted(ascending)
    assert descending == sorted(descending, reverse=True)
    assert sorted(ascending) == sorted(descending)
    assert ascending != descending, f"{name} are not ordered by {sort_key}"


def test_ac3_orders_sort_by_status_most_urgent_first_and_unassessed_rows_last(
    owner: TestClient,
) -> None:
    priority = ["LOSS", "EXCESS", "BOOKKEEPING", "DELAY", "NONE", "NOT_ASSESSED"]
    url = f"{BASE}/orders"

    def kinds(order: str) -> list[str | None]:
        params = {"sortBy": "differenceType", "sortOrder": order, "pageSize": 100}
        response = owner.get(url, params=params)
        assert response.status_code == 200
        return [row["differenceType"] for row in response.json()["data"]]

    ascending = kinds("ASC")
    descending = kinds("DESC")
    assert len(set(ascending)) > 1, "the sample has one status only"
    for result in (ascending, descending):
        blanks = result.count(None)
        assert blanks == 0 or set(result[-blanks:]) == {None}
    ranks = [priority.index(k) for k in ascending if k is not None]
    assert ranks == sorted(ranks)
    reverse = [priority.index(k) for k in descending if k is not None]
    assert reverse == sorted(reverse, reverse=True)


def test_ac3_sort_order_defaults_to_ascending(owner: TestClient) -> None:
    url = f"{BASE}/orders"
    default = owner.get(url, params={"sortBy": "contractualNetVnd", "pageSize": 100}).json()
    explicit = owner.get(
        url, params={"sortBy": "contractualNetVnd", "sortOrder": "ASC", "pageSize": 100}
    ).json()
    assert default["data"] == explicit["data"]


def test_ac3_unpaginated_lists_answer_only_data(owner: TestClient) -> None:
    for url in (
        "/api/demo-users",
        "/api/merchants",
        f"{BASE}/consents",
        "/api/reference/root-causes",
        "/api/reference/rules",
    ):
        body = owner.get(url).json()
        assert set(body) == {"data"}, url
        assert isinstance(body["data"], list)


def _proposals(client: TestClient, merchant_id: str, **params: Any) -> list[Json]:
    response = client.get(
        f"/api/merchants/{merchant_id}/proposals", params={"pageSize": 100, **params}
    )
    assert response.status_code == 200, response.text
    return list(response.json()["data"])


@pytest.mark.parametrize(
    ("user_id", "merchant_id", "is_second_approver"),
    [
        (sd.USER_COMPANY_OWNER, sd.MERCHANT_COMPANY, False),
        (sd.USER_COMPANY_ACCOUNTANT, sd.MERCHANT_COMPANY, False),
        (sd.USER_HOUSEHOLD_OWNER, sd.MERCHANT_HOUSEHOLD, False),
        (sd.USER_HOUSEHOLD_SECOND_APPROVER, sd.MERCHANT_HOUSEHOLD, True),
    ],
)
def test_ac3_awaiting_me_splits_the_proposals_by_who_can_act_now(
    sample_app: FastAPI, user_id: str, merchant_id: str, is_second_approver: bool
) -> None:
    client = signed_in(sample_app, user_id)
    everything = _proposals(client, merchant_id)

    def can_act(proposal: Json) -> bool:
        if proposal["findingChangedSinceSnapshot"]:
            return False
        if any(given["userId"] == user_id for given in proposal["approvalsGiven"]):
            return False
        if proposal["state"] == "AWAITING_SECOND":
            return True
        # a designated second approver decides like the other deciding roles
        return bool(proposal["state"] == "PROPOSED")

    mine = _proposals(client, merchant_id, awaitingMe="true")
    rest = _proposals(client, merchant_id, awaitingMe="false")

    assert [p["proposalId"] for p in mine] == [p["proposalId"] for p in everything if can_act(p)]
    assert [p["proposalId"] for p in rest] == [
        p["proposalId"] for p in everything if not can_act(p)
    ]
    assert sorted(p["proposalId"] for p in mine + rest) == sorted(
        p["proposalId"] for p in everything
    )


def test_ac3_awaiting_me_is_not_vacuous_for_the_company_owner(sample_app: FastAPI) -> None:
    client = signed_in(sample_app, sd.USER_COMPANY_OWNER)
    everything = _proposals(client, sd.MERCHANT_COMPANY)
    mine = _proposals(client, sd.MERCHANT_COMPANY, awaitingMe="true")
    assert 0 < len(mine) < len(everything)
