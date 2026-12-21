"""`GET /api/merchants/{merchantId}/receivables/holders`: who holds the money not yet received.

The totals tie to the receivables list the page shows: the overdue money is the orders with a
shortfall (difference type LOSS, `/orders`), the money not yet due is the findings still being
watched (`/findings?state=WATCHING`). mini: figures worked out from the mini data set's README
(see `test_ac_routes_orders.MINI_TABLE`). org: MCH-018, the merchant the overview and the
receivables list name (1,853,890 overdue over 7 orders, 1,511,869 not yet due over 6).
"""

from pathlib import Path

import pytest
from fastapi import FastAPI

from mra.api.sample_data import SAMPLE_MERCHANTS
from tests.api.route_support import MINI_A, MINI_B, MINI_C, assert_error, bank_client, client_of
from tests.api.support import Json, all_pages, anonymous

URL = "/api/merchants/{}/receivables/holders"


def holders(app: FastAPI, merchant: str) -> Json:
    response = client_of(app, "MERCHANT_OWNER", merchant).get(URL.format(merchant))
    assert response.status_code == 200
    body: Json = response.json()
    return body


def listed(app: FastAPI, merchant: str) -> tuple[list[Json], list[Json]]:
    """The orders with a shortfall and the findings still being watched, as the list reads them."""
    client = client_of(app, "MERCHANT_OWNER", merchant)
    loss = all_pages(client, f"/api/merchants/{merchant}/orders", differenceType="LOSS")
    watching = all_pages(client, f"/api/merchants/{merchant}/findings", state="WATCHING")
    return loss, watching


def assert_adds_up(body: Json) -> None:
    """Every total is the sum of its parts, in whole VND."""
    rows = body["holders"]
    assert body["overdueVnd"] == sum(r["overdueVnd"] for r in rows)
    assert body["notDueVnd"] == sum(r["notDueVnd"] for r in rows)
    assert body["overdueCount"] == sum(r["overdueCount"] for r in rows)
    assert body["notDueCount"] == sum(r["notDueCount"] for r in rows)
    assert sum(body["overdueByAgeVnd"]) == body["overdueVnd"]
    assert len(body["overdueByAgeVnd"]) == len(body["bands"])
    for r in rows:
        assert sum(r["overdueByAgeVnd"]) == r["overdueVnd"]
        assert len(r["overdueByAgeVnd"]) == len(body["bands"])
    items = body["items"]
    assert body["overdueVnd"] == sum(i["amountVnd"] for i in items if i["status"] == "OVERDUE")
    assert body["notDueVnd"] == sum(i["amountVnd"] for i in items if i["status"] == "IN_TERM")
    assert all((i["ageDays"] is not None) == (i["status"] == "OVERDUE") for i in items)


# --- access (the same checking point as every merchant route) -------------------------------------


def test_signed_out_user_is_refused(mini_app_shared: FastAPI) -> None:
    assert_error(anonymous(mini_app_shared).get(URL.format(MINI_B)), 401, "NOT_SIGNED_IN")


def test_another_merchants_owner_is_refused(mini_app_shared: FastAPI) -> None:
    other = client_of(mini_app_shared, "MERCHANT_OWNER", MINI_A)
    assert_error(other.get(URL.format(MINI_B)), 403, "FORBIDDEN_MERCHANT")


def test_bank_staff_do_not_open_it(mini_app_shared: FastAPI) -> None:
    assert_error(bank_client(mini_app_shared).get(URL.format(MINI_B)), 403, "FORBIDDEN_MERCHANT")


# --- mini ----------------------------------------------------------------------------------------


def test_mini_b_overdue_is_the_seven_shortfalls_by_holder(mini_app_shared: FastAPI) -> None:
    body = holders(mini_app_shared, MINI_B)
    # 99,120 + 356,832 (settlement late) + 5,000 (fee) + 30,000 (shipping) + 90,000 (false payment
    # success, one VIETQR payment), held by no known party, like the 150,000 + 130,000 on orders
    # with no payment
    assert (body["overdueVnd"], body["overdueCount"]) == (860_952, 7)
    unknown = [r for r in body["holders"] if r["kind"] == "UNKNOWN"]
    assert [(r["provider"], r["overdueVnd"], r["overdueCount"]) for r in unknown] == [
        (None, 370_000, 3)
    ]
    assert {r["kind"] for r in body["holders"]} == {"GATEWAY", "UNKNOWN"}
    assert_adds_up(body)


def test_mini_b_totals_tie_to_the_lists(mini_app_shared: FastAPI) -> None:
    body = holders(mini_app_shared, MINI_B)
    loss, watching = listed(mini_app_shared, MINI_B)
    assert body["overdueVnd"] == sum(abs(o["exposureVnd"]) for o in loss)
    assert body["overdueCount"] == len(loss)
    assert body["notDueVnd"] == sum(f["waiting"]["stillDueVnd"] for f in watching)
    assert body["notDueCount"] == len(watching) == 4  # ORD-0028 to ORD-0031
    assert {i["orderId"] for i in body["items"]} == {o["orderId"] for o in loss} | {
        f["orderId"] for f in watching
    }


def test_mini_c_cod_is_held_by_the_carrier(mini_app_shared: FastAPI) -> None:
    body = holders(mini_app_shared, MINI_C)
    carrier = [r for r in body["holders"] if r["kind"] == "CARRIER"]
    # ORD-0043 (383,000 overdue) and ORD-0045 (COD, still inside its window)
    assert sum(r["overdueVnd"] for r in carrier) == 383_000
    assert sum(r["notDueCount"] for r in carrier) == 1
    assert_adds_up(body)


def test_overdue_age_is_never_negative_and_lands_in_its_band(mini_app_shared: FastAPI) -> None:
    body = holders(mini_app_shared, MINI_C)
    uppers = [b["toDays"] for b in body["bands"]]
    assert uppers == [30, 60, 90, None]
    for item in body["items"]:
        if item["status"] == "OVERDUE":
            assert item["ageDays"] >= 0


# --- sample mode ---------------------------------------------------------------------------------


def test_sample_merchant_totals_tie_to_its_lists(sample_app: FastAPI) -> None:
    for merchant in SAMPLE_MERCHANTS:
        body = holders(sample_app, merchant)
        loss, _ = listed(sample_app, merchant)
        assert body["overdueVnd"] == sum(abs(o["exposureVnd"]) for o in loss)
        assert body["overdueCount"] == len(loss) > 0
        assert_adds_up(body)


# --- org -----------------------------------------------------------------------------------------


@pytest.mark.data
def test_org_mch_018_ties_to_the_overview_and_the_lists(engine_app: FastAPI) -> None:
    body = holders(engine_app, "MCH-018")
    overview = client_of(engine_app, "MERCHANT_OWNER", "MCH-018").get(
        "/api/merchants/MCH-018/overview"
    )
    # the overview's money still owed, the amount the page calls overdue
    assert body["overdueVnd"] == overview.json()["owed"]["totalVnd"] == 1_853_890
    assert (body["overdueCount"], body["notDueCount"]) == (7, 6)
    assert body["notDueVnd"] == 1_511_869
    # 13,801,399 earned - 10,435,640 received
    assert body["overdueVnd"] + body["notDueVnd"] == 3_365_759
    loss, watching = listed(engine_app, "MCH-018")
    assert body["overdueVnd"] == sum(abs(o["exposureVnd"]) for o in loss)
    assert body["notDueVnd"] == sum(f["waiting"]["stillDueVnd"] for f in watching)
    assert_adds_up(body)


@pytest.mark.data
def test_org_mch_018_age_bands_tie_to_the_measures(engine_app: FastAPI) -> None:
    body = holders(engine_app, "MCH-018")
    measures = client_of(engine_app, "MERCHANT_OWNER", "MCH-018").get(
        "/api/merchants/MCH-018/measures"
    )
    ageing = measures.json()["total"]["ageing"]
    assert body["overdueByAgeVnd"] == [b["owedVnd"] for b in ageing]
    assert [(b["fromDays"], b["toDays"]) for b in body["bands"]] == [
        (b["fromDays"], b["toDays"]) for b in ageing
    ]
    # 31 to 60 days: 743,510 + 335,920 + 35,000 + 23,000; 61 to 90 days: 418,460 + 263,000 + 35,000
    assert body["overdueByAgeVnd"] == [0, 1_137_430, 716_460, 0]
    ages = {i["orderId"]: i["ageDays"] for i in body["items"] if i["status"] == "OVERDUE"}
    assert max(ages.values()) == 89  # the overview's oldest owed day count
    assert ages["ORD-00047"] == 79


@pytest.mark.data
def test_org_mch_018_holders(engine_app: FastAPI) -> None:
    body = holders(engine_app, "MCH-018")
    rows = {(r["kind"], r["provider"]): r for r in body["holders"]}
    # ORD-00047 (JNT) and ORD-00710 (GHN) are cash on delivery, held by the carrier
    assert rows[("CARRIER", "JNT")]["overdueVnd"] == 418_460
    assert rows[("CARRIER", "GHN")]["overdueVnd"] == 743_510
    assert rows[("WALLET", "ZALOPAY")]["overdueVnd"] == 335_920
    assert rows[("GATEWAY", "ONEPAY")]["overdueVnd"] == 70_000
    # ORD-01676 is a bank transfer paid short: the customer still owes it
    assert rows[("CUSTOMER", None)]["overdueVnd"] == 23_000
    assert body["holders"][0]["provider"] == "GHN"  # the largest overdue first


@pytest.mark.data
def test_org_no_merchant_ties_badly(engine_app: FastAPI, data_root: Path) -> None:
    """Every merchant of the package: the totals are the lists' totals."""
    from tests.api.support import demo_users

    owners = [u["merchantId"] for u in demo_users(engine_app) if u["role"] == "MERCHANT_OWNER"]
    assert len(owners) > 1
    for merchant in owners:
        body = holders(engine_app, merchant)
        loss, watching = listed(engine_app, merchant)
        assert body["overdueVnd"] == sum(abs(o["exposureVnd"] or 0) for o in loss), merchant
        assert body["notDueVnd"] == sum(f["waiting"]["stillDueVnd"] for f in watching), merchant
        assert_adds_up(body)
