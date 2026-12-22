"""The figures the list screens read: the amount due of an order row, the reason in place of a
blank payout date, the search by order code and the overview's tie-out."""

from typing import Any

import pytest
from fastapi import FastAPI

from tests.api.support import signed_in

Json = dict[str, Any]


def owner(app: FastAPI, merchant: str) -> Any:
    return signed_in(app, f"DEMO-OWNER-{merchant}")


def orders(app: FastAPI, merchant: str, **params: Any) -> list[Json]:
    response = owner(app, merchant).get(
        f"/api/merchants/{merchant}/orders", params={"pageSize": 100, **params}
    )
    assert response.status_code == 200, response.text
    rows: list[Json] = response.json()["data"]
    return rows


def test_a_row_shows_the_amount_due_of_the_case_file(engine_app: FastAPI) -> None:
    client = owner(engine_app, "MCH-018")
    rows = {row["orderId"]: row for row in orders(engine_app, "MCH-018")}
    for order_id in ("ORD-00085", "ORD-01676", "ORD-00017"):
        detail = client.get(f"/api/merchants/MCH-018/orders/{order_id}").json()
        assert rows[order_id]["amountDueVnd"] == detail["moneyPosition"]["entitlementVnd"]
    assert rows["ORD-00085"]["amountDueVnd"] == 263_000
    assert rows["ORD-00085"]["contractualNetVnd"] is None


def test_money_received_with_no_capture_is_not_said_to_be_unrecorded(engine_app: FastAPI) -> None:
    rows = {row["orderId"]: row for row in orders(engine_app, "MCH-018")}
    # ORD-01676 is a transfer paid in part; ORD-00085 is a gateway payment with no capture.
    assert rows["ORD-01676"]["blankReason"] == "PARTIAL_PAYMENT"
    assert rows["ORD-00085"]["blankReason"] == "NO_CAPTURE"


def test_a_direct_transfer_is_not_itself_why_a_date_is_blank(engine_app: FastAPI) -> None:
    rows = orders(engine_app, "MCH-018", provider="BANK_TRANSFER")
    assert any(row["expectedPayoutDate"] for row in rows)
    blank = {row["blankReason"] for row in rows if not row["expectedPayoutDate"]}
    assert blank <= {"TRANSFER_UNCONFIRMED", "PARTIAL_PAYMENT"}


@pytest.mark.parametrize("typed", ["ORD-00085", "ord-00085", "00085"])
def test_orders_are_found_by_a_part_of_their_code(engine_app: FastAPI, typed: str) -> None:
    assert [r["orderId"] for r in orders(engine_app, "MCH-018", orderId=typed)] == ["ORD-00085"]


def test_the_search_stays_inside_the_business(engine_app: FastAPI) -> None:
    assert orders(engine_app, "MCH-001", orderId="ORD-00085") == []


def test_the_overview_says_its_figures_tie_out(engine_app: FastAPI) -> None:
    body = owner(engine_app, "MCH-018").get("/api/merchants/MCH-018/overview").json()
    assert body["tiesOut"] is True
