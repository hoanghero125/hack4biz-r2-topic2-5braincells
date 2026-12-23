"""`GET /api/merchants/{merchantId}/period-revenue`: the period revenue bridge and the non-sales
credits (F13, F14), behind the same access check as every merchant route.

ENGINE mode answers the core's figures mapped field by field; SAMPLE mode answers invented figures
that tie the same way. The core module is imported inside the tests that need it.
"""

from typing import Any

import pytest
from fastapi import FastAPI

from tests.api.route_support import MINI_A, MINI_B, assert_error, bank_client, client_of
from tests.api.support import Json, anonymous, demo_users, signed_in

LINES = [
    "SALES_RECEIVED",
    "PAYMENT_FEE",
    "COMMISSION",
    "CONTRACT_DEDUCTION",
    "SELLER_SHIPPING",
    "LATE_DELIVERY_PENALTY",
    "PLATFORM_SUBSIDY",
    "BUYER_SHIPPING",
    "RETURNS_AND_CANCELLATIONS",
    "ON_THE_WAY",
    "OPEN_OWED",
    "OPEN_HELD",
    "CASH_DAY_CONVENTION",
    "NOT_ASSESSED",
]

RECONCILING = [
    "CASH_AT_COUNTER",
    "REFUND_BATCHES",
    "CHARGEBACKS",
    "COSTS_NETTED_IN_PAYOUTS",
    "PAYOUT_DIFFERENCES",
    "NOT_RECONCILED_BY_LINE",
]


def period(app: FastAPI, merchant: str) -> Json:
    response = client_of(app, "MERCHANT_OWNER", merchant).get(
        f"/api/merchants/{merchant}/period-revenue"
    )
    assert response.status_code == 200, f"the period revenue answered {response.status_code}"
    body: Json = response.json()
    return body


def assert_ties(body: Json) -> None:
    """Every column's lines, in reading order, add up to its gross; the columns add up to the
    total; the credits add up."""
    columns = [*body["channels"], body["total"]]
    for column in columns:
        assert [line["line"] for line in column["lines"]] == LINES
        assert sum(line["amountVnd"] for line in column["lines"]) == column["grossRevenueVnd"]
    for index, line in enumerate(LINES):
        across = sum(c["lines"][index]["amountVnd"] for c in body["channels"])
        assert across == body["total"]["lines"][index]["amountVnd"], line
    assert body["total"]["key"] == "ALL"
    credits = body["bankCredits"]
    assert credits["totalCreditsVnd"] == credits["salesCreditsVnd"] + credits["nonSalesCreditsVnd"]
    assert credits["nonSalesCreditsVnd"] == sum(i["amountVnd"] for i in credits["items"])
    # From the statement's sales credits to the sales money received of the first line.
    assert [r["line"] for r in credits["reconciling"]] == RECONCILING
    received = body["total"]["lines"][0]["amountVnd"]
    assert credits["salesReceivedVnd"] == received
    assert (
        credits["salesCreditsVnd"] + sum(r["amountVnd"] for r in credits["reconciling"]) == received
    )


def test_the_orders_behind_every_line_add_up_to_it(mini_app_shared: FastAPI) -> None:
    for merchant in (MINI_A, MINI_B):
        body = period(mini_app_shared, merchant)
        orders = body["orders"]
        assert len(orders) == body["total"]["orders"]
        assert orders == sorted(orders, key=lambda o: (o["orderDate"], o["orderId"]))
        for order in orders:
            assert all(line["amountVnd"] != 0 for line in order["lines"])
            read = [LINES.index(line["line"]) for line in order["lines"]]
            assert read == sorted(read)
            assert sum(line["amountVnd"] for line in order["lines"]) == order["grossRevenueVnd"]
        for column in [*body["channels"], body["total"]]:
            behind = [o for o in orders if column["key"] in ("ALL", o["channel"])]
            assert len(behind) == column["orders"]
            assert sum(1 for o in behind if o["standing"]) == column["standingOrders"]
            for line in column["lines"]:
                amounts = [
                    x["amountVnd"] for o in behind for x in o["lines"] if x["line"] == line["line"]
                ]
                assert sum(amounts) == line["amountVnd"], (column["key"], line["line"])


def test_the_route_answers_the_core_figures_on_mini(mini_app_shared: FastAPI) -> None:
    from mra.core.period_revenue import period_revenue
    from tests.core.measures_support import P, mini_run, mini_scope

    body = period(mini_app_shared, MINI_A)
    core = period_revenue(mini_scope(MINI_A), mini_run(MINI_A), P)
    assert_ties(body)
    assert body["merchantId"] == MINI_A
    assert body["periodTo"] == core.period_to.isoformat()
    assert [c["key"] for c in body["channels"]] == list(core.by_channel)
    total: dict[str, Any] = body["total"]
    assert total["grossRevenueVnd"] == core.total.gross_vnd
    assert total["orders"] == core.total.orders
    assert {line["line"]: line["amountVnd"] for line in total["lines"]} == {
        str(k): v for k, v in core.total.lines.items()
    }
    assert {line["line"]: line["labels"] for line in total["lines"]} == {
        str(k): [str(x) for x in v] for k, v in core.total.labels.items()
    }
    credits = body["bankCredits"]
    assert credits["salesCreditsVnd"] == core.credits.sales_credits_vnd
    assert {r["line"]: r["amountVnd"] for r in credits["reconciling"]} == {
        str(k): v for k, v in core.credits.reconciling.items()
    }
    assert [i["statementLineId"] for i in credits["items"]] == [
        c.statement_line_id for c in core.credits.non_sales
    ]


def test_the_route_answers_the_sample(sample_app: FastAPI) -> None:
    owners = [u for u in demo_users(sample_app) if u["role"] == "MERCHANT_OWNER"]
    assert owners
    for owner in owners:
        merchant = owner["merchantId"]
        response = signed_in(sample_app, owner["userId"]).get(
            f"/api/merchants/{merchant}/period-revenue"
        )
        assert response.status_code == 200
        body = response.json()
        assert_ties(body)
        assert any(i["needsVerification"] for i in body["bankCredits"]["items"])


def test_a_user_of_another_merchant_gets_403(mini_app_shared: FastAPI) -> None:
    other = client_of(mini_app_shared, "MERCHANT_OWNER", MINI_B)
    assert_error(other.get(f"/api/merchants/{MINI_A}/period-revenue"), 403, "FORBIDDEN_MERCHANT")


def test_bank_staff_get_403(mini_app_shared: FastAPI) -> None:
    bank = bank_client(mini_app_shared)
    response = bank.get(f"/api/merchants/{MINI_A}/period-revenue")
    assert response.status_code == 403


@pytest.mark.parametrize("merchant", [MINI_A])
def test_without_a_session_the_route_answers_401(mini_app_shared: FastAPI, merchant: str) -> None:
    response = anonymous(mini_app_shared).get(f"/api/merchants/{merchant}/period-revenue")
    assert_error(response, 401, "NOT_SIGNED_IN")
