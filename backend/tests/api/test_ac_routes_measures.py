"""The overview, the measures sheet and the bank summary answer from the engine's figures in engine
mode (AC-9, AC-10, AC-11, the bank summary's half of AC-16 and the sample's half of AC-17).

mini: every figure is a literal worked out from the mini data set's README (its order table lists
the result of every order), with the arithmetic beside it, or a core figure that
`tests/core/test_ac_measures.py` pins by hand (the test is named in the comment). Where a test says
"the core figures mapped", it compares the route's answer with the mapping functions applied to the
core's results; at least one test per route also pins literals. org: the figures the criteria name,
for MCH-018 and MCH-011.

`mra.api.measures_assembly` and `mra.core.measures` are imported inside the tests that need them,
so that each test fails alone and the module always collects.

The `test_acN_` numbers in this file are the criteria AC-1 to AC-22 of the table in
`backend/tests/core/ACCEPTANCE_MEASURES.md`, not the ids of `ACCEPTANCE_ROUTES.md` here.
"""

from pathlib import Path
from typing import Any

import pytest
from fastapi import FastAPI

from mra.api.schemas import MeasureGroupBy
from tests.api.route_support import (
    MINI_A,
    MINI_B,
    MINI_C,
    assert_error,
    bank_client,
    client_of,
    db_rows,
    db_state,
    demo_users,
)
from tests.api.support import Json, signed_in

ADVISORY = "BANK_ADVISORY"
OPEN_STATES = {"OPEN", "AWAITING_DETERMINATION", "PROPOSED"}
# How many next things to do the overview lists: architecture.md section 8.3 has the merchant home
# list the next things to do, customer money first; the list is cut at five.
HEAD = 5

PARTS_KEYS = (
    "contractualVnd",
    "projectedVnd",
    "assumedCardRailVnd",
    "conflictingEvidenceVnd",
    "reportingConventionVnd",
)


def consent(app: FastAPI, merchant: str, decision: str = "GRANT") -> None:
    owner = client_of(app, "MERCHANT_OWNER", merchant)
    body = {
        "purpose": ADVISORY,
        "decision": decision,
        "textVersion": "bank-advisory-2026-12-18-v2-vi",
    }
    assert owner.post(f"/api/merchants/{merchant}/consents", json=body).status_code == 201


def overview(app: FastAPI, merchant: str, role: str = "MERCHANT_OWNER") -> Json:
    response = client_of(app, role, merchant).get(f"/api/merchants/{merchant}/overview")
    assert response.status_code == 200, f"the overview answered {response.status_code}"
    body: Json = response.json()
    return body


def sheet(app: FastAPI, merchant: str, group_by: str, role: str = "MERCHANT_OWNER") -> Json:
    response = client_of(app, role, merchant).get(
        f"/api/merchants/{merchant}/measures", params={"groupBy": group_by}
    )
    assert response.status_code == 200, f"the measures answered {response.status_code}"
    body: Json = response.json()
    return body


def parts(total: int, **named: int) -> dict[str, int]:
    """An exposure breakdown as the route writes it; the parts not named are 0."""
    return {"totalVnd": total, **{key: named.get(key, 0) for key in PARTS_KEYS}}


def core_measures(merchant: str) -> Any:
    """The core's figures of one mini merchant (a mapping's input, never an expectation)."""
    from mra.core.measures import merchant_measures
    from tests.core.measures_support import P, mini_run, mini_scope

    return merchant_measures(mini_scope(merchant), mini_run(merchant), P)


def dump(model: Any) -> Json:
    return model.model_dump(mode="json", by_alias=True)


def first_open_findings(app: FastAPI, merchant: str) -> list[Json]:
    """The first five entries of the findings route (default order) in an open state, written as
    the overview's priority items."""
    client = client_of(app, "MERCHANT_OWNER", merchant)
    listed = client.get(f"/api/merchants/{merchant}/findings", params={"pageSize": 100}).json()
    wanted = [e for e in listed["data"] if e["state"] in OPEN_STATES][:HEAD]
    keys = ("findingId", "orderId", "rootCause", "priority", "exposureVnd", "labels")
    return [{key: entry[key] for key in keys} for entry in wanted]


# --- AC-9: the overview on mini ------------------------------------------------------------------

# MCH-A holds ORD-0001 to ORD-0026 (26 orders). The figures below are the core's, pinned by hand in
# tests/core/test_ac_measures.py: test_ac2_a_owed_and_held_with_their_parts,
# test_ac2_a_earned_and_received, test_ac2_a_the_four_piles.
MINI_A_OVERVIEW: dict[str, Any] = {
    "merchantId": MINI_A,
    "cutoffDate": "2026-12-02",
    # earned 4,381,038 = contractual 3,664,954 + projected 396,084 (ORD-0014 178,020 and ORD-0015
    # 218,064) + reporting convention 320,000 (ORD-0024, the cash day's expected cash)
    "earnedVnd": 4_381_038,
    "earnedParts": parts(
        4_381_038,
        contractualVnd=3_664_954,
        projectedVnd=396_084,
        reportingConventionVnd=320_000,
    ),
    # received: the sum of the money recorded on the 26 orders
    "receivedVnd": 4_722_474,
    "piles": {
        # the 13 clean orders; the money received on them, all contractual
        "matched": {
            "orderCount": 13,
            "amountVnd": 2_065_294,
            "parts": parts(2_065_294, contractualVnd=2_065_294),
        },
        # ORD-0015, inside its window: entitlement 218,064 - received 0 - exposure 0, a projection
        "onTheWay": {
            "orderCount": 1,
            "amountVnd": 218_064,
            "parts": parts(218_064, projectedVnd=218_064),
        },
        # 12 orders: owed 283,020 + held 842,520 = 1,125,540, never netted
        "needsAction": {
            "orderCount": 12,
            "amountVnd": 1_125_540,
            "parts": parts(
                1_125_540,
                contractualVnd=917_520,
                projectedVnd=178_020,
                reportingConventionVnd=30_000,
            ),
        },
        "notAssessed": {"orderCount": 0, "amountVnd": 0, "parts": parts(0)},
    },
    # owed 60,000 (ORD-0013) + 15,000 (ORD-0019) contractual, 178,020 (ORD-0014) projected,
    # 30,000 (ORD-0024) by the cash day's reporting convention
    "owed": parts(
        283_020, contractualVnd=75_000, projectedVnd=178_020, reportingConventionVnd=30_000
    ),
    # held 297,360 (ORD-0008) + 148,680 (ORD-0016) + 396,480 (ORD-0017), all contractual
    "tiesOut": True,
    "held": parts(842_520, contractualVnd=842_520),
}


def test_ac9_mini_the_overview_of_mch_a_pins_the_figures(mini_app_shared: FastAPI) -> None:
    body = overview(mini_app_shared, MINI_A)
    assert {key: value for key, value in body.items() if key != "priorities"} == MINI_A_OVERVIEW


def test_ac9_mini_the_overview_equals_the_core_figures_mapped(mini_app_shared: FastAPI) -> None:
    from mra.api.measures_assembly import totals_of
    from tests.core.measures_support import P

    for merchant in (MINI_A, MINI_B, MINI_C):
        body = overview(mini_app_shared, merchant)
        mapped = dump(totals_of(merchant, core_measures(merchant), P))
        assert {k: v for k, v in body.items() if k != "priorities"} == mapped, merchant


def test_ac9_mini_the_priorities_are_the_head_of_the_open_findings(
    mini_app_shared: FastAPI,
) -> None:
    # MCH-A has 13 findings and 5 other entries: far more than five are open or awaiting a person
    for merchant in (MINI_A, MINI_B, MINI_C):
        expected = first_open_findings(mini_app_shared, merchant)
        assert len(expected) == HEAD, merchant
        assert overview(mini_app_shared, merchant)["priorities"] == expected, merchant


def test_ac9_mini_a_waiting_finding_is_never_a_priority(mini_app_shared: FastAPI) -> None:
    # ORD-0015 is a wait (state WATCHING, exposure 0): it waits by rule and needs nothing
    client = client_of(mini_app_shared, "MERCHANT_OWNER", MINI_A)
    listed = client.get(f"/api/merchants/{MINI_A}/findings", params={"pageSize": 100}).json()
    watching = {e["findingId"] for e in listed["data"] if e["state"] == "WATCHING"}
    assert watching, "the data set has a wait to leave out"
    named = {item["findingId"] for item in overview(mini_app_shared, MINI_A)["priorities"]}
    assert named.isdisjoint(watching)


def test_ac9_mini_every_priority_has_the_five_fields_and_a_label_list(
    mini_app_shared: FastAPI,
) -> None:
    for item in overview(mini_app_shared, MINI_A)["priorities"]:
        assert set(item) == {
            "findingId",
            "orderId",
            "rootCause",
            "priority",
            "exposureVnd",
            "labels",
        }
        assert isinstance(item["labels"], list)


@pytest.mark.parametrize(
    ("merchant", "orders", "owed", "held", "owed_parts"),
    [
        # tests/core/test_ac_measures.py::test_ac2_b_counts_rates_and_money: 16 orders; owed
        # 99,120 + 356,832 + 150,000 + 5,000 + 30,000 + 130,000 + 90,000 = 860,952, of which
        # 150,000 (ORD-0036, a mis-linked pair's provisional exposure) is conflicting evidence
        (MINI_B, 16, 860_952, 0, {"contractualVnd": 710_952, "conflictingEvidenceVnd": 150_000}),
        # ::test_ac2_c_counts_rates_money_and_the_assumed_card_rail: 13 orders; owed 1,061,980, of
        # which 980 (ORD-0048) rests on the assumed card rail
        (MINI_C, 13, 1_061_980, 0, {"contractualVnd": 1_061_000, "assumedCardRailVnd": 980}),
    ],
)
def test_ac9_mini_owed_and_held_of_the_other_merchants_with_their_labelled_parts(
    mini_app_shared: FastAPI,
    merchant: str,
    orders: int,
    owed: int,
    held: int,
    owed_parts: dict[str, int],
) -> None:
    body = overview(mini_app_shared, merchant)
    assert body["owed"] == parts(owed, **owed_parts)
    assert body["held"] == parts(held)
    assert sum(body["piles"][pile]["orderCount"] for pile in body["piles"]) == orders


def test_ac9_mini_earned_less_received_is_owed_less_held_plus_on_the_way(
    mini_app_shared: FastAPI,
) -> None:
    for merchant in (MINI_A, MINI_B, MINI_C):
        body = overview(mini_app_shared, merchant)
        gap = body["earnedVnd"] - body["receivedVnd"]
        explained = (
            body["owed"]["totalVnd"]
            - body["held"]["totalVnd"]
            + body["piles"]["onTheWay"]["amountVnd"]
        )
        assert gap == explained, merchant
    # MCH-A: 4,381,038 - 4,722,474 = -341,436 = 283,020 - 842,520 + 218,064
    a = overview(mini_app_shared, MINI_A)
    assert a["earnedVnd"] - a["receivedVnd"] == -341_436


def test_ac9_mini_every_breakdown_adds_up_to_its_total(mini_app_shared: FastAPI) -> None:
    for merchant in (MINI_A, MINI_B, MINI_C):
        body = overview(mini_app_shared, merchant)
        blocks = [body["earnedParts"], body["owed"], body["held"]]
        blocks += [pile["parts"] for pile in body["piles"].values()]
        for block in blocks:
            assert block["totalVnd"] == sum(block[key] for key in PARTS_KEYS), merchant
        assert body["earnedParts"]["totalVnd"] == body["earnedVnd"]
        for pile in body["piles"].values():
            assert pile["parts"]["totalVnd"] == pile["amountVnd"]


# --- AC-9: the overview on the organisers' package ------------------------------------------------


@pytest.mark.data
def test_ac9_org_mch_018_piles_earned_and_received(engine_app: FastAPI) -> None:
    body = overview(engine_app, "MCH-018")
    piles = body["piles"]
    # docs/requirements/use-cases.md US-05 AC-1: 45 matched, 6 on the way, 8 needing action
    assert (piles["matched"]["orderCount"], piles["matched"]["amountVnd"]) == (45, 10_079_994)
    assert (piles["onTheWay"]["orderCount"], piles["onTheWay"]["amountVnd"]) == (6, 1_511_869)
    assert (piles["needsAction"]["orderCount"], piles["needsAction"]["amountVnd"]) == (8, 1_853_890)
    assert (piles["notAssessed"]["orderCount"], piles["notAssessed"]["amountVnd"]) == (0, 0)
    assert body["earnedVnd"] == 13_801_399
    assert body["receivedVnd"] == 10_435_640
    assert body["owed"]["totalVnd"] == 1_853_890 and body["held"]["totalVnd"] == 0
    # 13,801,399 - 10,435,640 = 3,365,759 = 1,853,890 - 0 + 1,511,869
    assert body["earnedVnd"] - body["receivedVnd"] == 3_365_759


@pytest.mark.data
def test_ac9_org_mch_011_owed_and_held_are_never_netted(engine_app: FastAPI) -> None:
    body = overview(engine_app, "MCH-011")
    # US-06 AC-1: owed 1,838,585 and held for customers 1,720,047, all contractual
    assert body["owed"] == parts(1_838_585, contractualVnd=1_838_585)
    assert body["held"] == parts(1_720_047, contractualVnd=1_720_047)
    piles = body["piles"]
    assert (piles["matched"]["orderCount"], piles["matched"]["amountVnd"]) == (46, 42_981_095)
    assert (piles["onTheWay"]["orderCount"], piles["onTheWay"]["amountVnd"]) == (5, 3_614_346)
    assert (piles["needsAction"]["orderCount"], piles["needsAction"]["amountVnd"]) == (8, 3_558_632)
    assert (body["earnedVnd"], body["receivedVnd"]) == (52_189_103, 48_456_219)
    # received exceeds earned on TIKTOK only because of the money held for a customer
    assert body["receivedVnd"] < body["earnedVnd"]


@pytest.mark.data
def test_ac9_org_mch_011_priorities_start_with_ord_00373_then_ord_00700(
    engine_app: FastAPI,
) -> None:
    items = overview(engine_app, "MCH-011")["priorities"]
    # US-05 AC-3
    assert [item["orderId"] for item in items[:2]] == ["ORD-00373", "ORD-00700"]
    assert len(items) <= HEAD
    client = client_of(engine_app, "MERCHANT_OWNER", "MCH-011")
    listed = client.get("/api/merchants/MCH-011/findings", params={"pageSize": 100}).json()["data"]
    expected = [e["findingId"] for e in listed if e["state"] in OPEN_STATES][:HEAD]
    assert [item["findingId"] for item in items] == expected


# --- AC-10: the measures sheet on mini ------------------------------------------------------------

MINI_KEYS = {
    (MINI_A, "CHANNEL"): ["POS", "SHOPEE", "WEB"],
    (MINI_A, "PROVIDER"): ["CASH", "MOMO", "SHOPEE", "VIETQR", "VNPAY"],
    # tests/core/test_ac_measures.py::test_ac2_b_providers_hold_the_orders_without_a_payment_apart
    (MINI_B, "CHANNEL"): ["POS", "TIKTOK", "WEB"],
    (MINI_B, "PROVIDER"): ["NO_PAYMENT", "TIKTOK", "VIETQR", "VNPAY"],
}


@pytest.mark.parametrize("merchant", [MINI_A, MINI_B, MINI_C])
@pytest.mark.parametrize("group_by", ["CHANNEL", "PROVIDER"])
def test_ac10_mini_the_sheet_equals_the_core_figures_mapped(
    mini_app_shared: FastAPI, merchant: str, group_by: str
) -> None:
    from mra.api.measures_assembly import sheet_of
    from tests.core.measures_support import P

    mapped = dump(sheet_of(merchant, core_measures(merchant), MeasureGroupBy(group_by), P))
    assert sheet(mini_app_shared, merchant, group_by) == mapped


@pytest.mark.parametrize(("merchant", "group_by"), sorted(MINI_KEYS))
def test_ac10_mini_the_rows_come_in_ascending_key_order_and_the_total_is_all(
    mini_app_shared: FastAPI, merchant: str, group_by: str
) -> None:
    body = sheet(mini_app_shared, merchant, group_by)
    assert body["merchantId"] == merchant and body["groupBy"] == group_by
    assert [row["key"] for row in body["rows"]] == MINI_KEYS[(merchant, group_by)]
    assert body["total"]["key"] == "ALL"


def test_ac10_mini_period_costs_are_on_provider_rows_and_the_total_only(
    mini_app_shared: FastAPI,
) -> None:
    channels = sheet(mini_app_shared, MINI_A, "CHANNEL")
    assert [row["periodCostsVnd"] for row in channels["rows"]] == [None, None, None]
    providers = sheet(mini_app_shared, MINI_A, "PROVIDER")
    # the one adjustment line of the SHOPEE batch, -50,000, is a cost of 50,000 on that provider
    assert {row["key"]: row["periodCostsVnd"] for row in providers["rows"]} == {
        "CASH": 0,
        "MOMO": 0,
        "SHOPEE": 50_000,
        "VIETQR": 0,
        "VNPAY": 0,
    }
    assert providers["total"]["periodCostsVnd"] == 50_000
    assert channels["total"]["periodCostsVnd"] == 50_000
    for merchant in (MINI_B, MINI_C):  # no period cost: a number (0), not null, on the total
        assert sheet(mini_app_shared, merchant, "PROVIDER")["total"]["periodCostsVnd"] == 0


@pytest.mark.parametrize("group_by", ["CHANNEL", "PROVIDER"])
def test_ac10_mini_the_rows_add_up_to_the_total_row(
    mini_app_shared: FastAPI, group_by: str
) -> None:
    body = sheet(mini_app_shared, MINI_A, group_by)
    rows, total = body["rows"], body["total"]
    for field in (
        "orders",
        "inTransitOrders",
        "notAssessedOrders",
        "dueOrders",
        "settledOrders",
        "grossReceivableVnd",
        "secondCaptureFeesVnd",
        "otherDeductionsVnd",
    ):
        assert sum(row[field] for row in rows) == total[field], field
    assert total["orders"] == 26  # ORD-0001 to ORD-0026
    for block in ("deductionsAsTaken", "deductionsByContract"):
        for field in total[block]:
            assert sum(row[block][field] for row in rows) == total[block][field], (block, field)
    for block in ("openOwed", "openHeld"):
        for field in total[block]:
            assert sum(row[block][field] for row in rows) == total[block][field], (block, field)
    if group_by == "PROVIDER":
        assert sum(row["periodCostsVnd"] for row in rows) == total["periodCostsVnd"]


def test_ac10_mini_the_total_row_of_mch_a_pins_the_literals(mini_app_shared: FastAPI) -> None:
    total = sheet(mini_app_shared, MINI_A, "CHANNEL")["total"]
    # the core figures of tests/core/test_ac_measures.py, test_ac2_a_*
    assert (total["orders"], total["inTransitOrders"], total["notAssessedOrders"]) == (26, 1, 0)
    assert total["dueOrders"] == 25
    assert total["fullyMatched"] == {
        "numerator": 13,
        "denominator": 25,
        "sampleOrders": 25,
        "bps": 5200,
        "lowVolume": False,
    }  # 13 clean orders of 25 due
    assert total["moneyMatched"] == {
        "numerator": 18,
        "denominator": 25,
        "sampleOrders": 25,
        "bps": 7200,
        "lowVolume": False,
    }  # and 5 bookkeeping orders
    assert (total["fullyMatchedBps"], total["moneyMatchedBps"]) == (5200, 7200)
    assert total["deductionsAsTaken"] == {
        "paymentFeeVnd": 41_526,
        "commissionVnd": 102_400,
        "withholdingVnd": 19_200,
        "shippingMerchantVnd": 15_000,
        "penaltiesVnd": 30_000,
        "totalVnd": 208_126,  # 41,526 + 102,400 + 19,200 + 15,000 + 30,000
        "assumedCardRailVnd": 0,
    }
    assert total["deductionsByContract"] == {
        "paymentFeeVnd": 41_526,
        "commissionVnd": 102_400,
        "withholdingVnd": 19_200,
        "shippingMerchantVnd": 15_000,
        "penaltiesVnd": 15_000,  # the penalty on ORD-0019 (delivered early) is not contractual
        "totalVnd": 193_126,
        "assumedCardRailVnd": 0,
    }
    assert (total["settledOrders"], total["grossReceivableVnd"]) == (16, 3_625_000)
    # fee 41,526 + commission 102,400 = 143,926 of 3,625,000:
    # (20000 * 143,926 + 3,625,000) // 7,250,000
    assert total["effectiveFee"] == {
        "numerator": 143_926,
        "denominator": 3_625_000,
        "sampleOrders": 16,
        "bps": 397,
        "lowVolume": False,
    }
    assert total["contractFee"]["numerator"] == 143_926 and total["contractFee"]["bps"] == 397
    assert total["totalDeductionRate"] == {
        "numerator": 208_126,
        "denominator": 3_625_000,
        "sampleOrders": 16,
        "bps": 574,
        "lowVolume": False,
    }
    assert total["effectiveFeeBps"] == 397
    assert total["contractFeeBps"] == 397
    assert total["totalDeductionRateBps"] == 574
    assert total["contractFeeLabels"] == []
    assert (total["secondCaptureFeesVnd"], total["otherDeductionsVnd"]) == (4_400, 0)
    assert total["lowVolume"] is False  # 16 settled orders
    assert total["settlement"] == {
        "medianDays": "1.0",  # 18 values: the 9th and 10th are 1 and 1
        "paidCount": 18,
        "maxDays": 4,
        # 18 paid by their date of 19 (18 paid + ORD-0014 unpaid past grace):
        # (20000 * 18 + 19) // 38
        "onTimeRateBps": 9474,
        "onTime": {
            "numerator": 18,
            "denominator": 19,
            "sampleOrders": 19,
            "bps": 9474,
            "lowVolume": False,
        },
        "unpaidPastGrace": 1,
    }
    assert total["unresolved"] == [
        {"differenceType": "LOSS", "count": 4},
        {"differenceType": "EXCESS", "count": 3},
        {"differenceType": "BOOKKEEPING", "count": 5},
        {"differenceType": "DELAY", "count": 0},
    ]
    assert total["openOwed"] == MINI_A_OVERVIEW["owed"]
    assert total["openHeld"] == MINI_A_OVERVIEW["held"]
    # owed ages from 79 to 85 days and held from 82 to 84: all in 61 to 90 days
    assert total["ageing"] == [
        {"fromDays": 0, "toDays": 30, "owedVnd": 0, "heldVnd": 0},
        {"fromDays": 31, "toDays": 60, "owedVnd": 0, "heldVnd": 0},
        {"fromDays": 61, "toDays": 90, "owedVnd": 283_020, "heldVnd": 842_520},
        {"fromDays": 91, "toDays": None, "owedVnd": 0, "heldVnd": 0},
    ]
    assert (total["oldestOwedDays"], total["oldestHeldDays"]) == (85, 84)


@pytest.mark.parametrize("group_by", ["CHANNEL", "PROVIDER"])
def test_ac10_mini_the_shopee_row_pins_the_literals(
    mini_app_shared: FastAPI, group_by: str
) -> None:
    rows = {row["key"]: row for row in sheet(mini_app_shared, MINI_A, group_by)["rows"]}
    row = rows["SHOPEE"]
    # tests/core/test_ac_measures.py::_assert_shopee_row: ORD-0003, 0004, 0018, 0019, 0020, 0021
    assert (row["orders"], row["inTransitOrders"], row["dueOrders"]) == (6, 0, 6)
    assert row["fullyMatched"]["numerator"] == 4 and row["moneyMatched"]["numerator"] == 5
    assert row["deductionsAsTaken"]["totalVnd"] == 185_350
    assert row["deductionsAsTaken"]["paymentFeeVnd"] == 18_750
    assert row["deductionsByContract"]["totalVnd"] == 170_350
    assert (row["settledOrders"], row["grossReceivableVnd"]) == (6, 1_310_000)
    assert row["effectiveFee"]["numerator"] == 121_150  # 18,750 + 102,400
    assert row["effectiveFeeBps"] == 925  # (20000 * 121,150 + 1,310,000) // 2,620,000
    assert row["totalDeductionRateBps"] == 1415
    assert row["settlement"]["medianDays"] == "2.0" and row["settlement"]["maxDays"] == 4
    assert row["settlement"]["onTime"]["numerator"] == 6
    assert row["settlement"]["unpaidPastGrace"] == 0
    assert row["openOwed"]["totalVnd"] == 15_000 and row["openHeld"]["totalVnd"] == 0
    assert (row["oldestOwedDays"], row["oldestHeldDays"]) == (79, None)
    assert row["periodCostsVnd"] == (None if group_by == "CHANNEL" else 50_000)


def test_ac10_mini_a_provider_without_a_payment_has_its_own_row(
    mini_app_shared: FastAPI,
) -> None:
    rows = {row["key"]: row for row in sheet(mini_app_shared, MINI_B, "PROVIDER")["rows"]}
    # ORD-0036 and ORD-0041 have no payment by their reference
    assert rows["NO_PAYMENT"]["orders"] == 2
    assert {key: row["orders"] for key, row in rows.items()} == {
        "NO_PAYMENT": 2,
        "TIKTOK": 1,
        "VIETQR": 2,
        "VNPAY": 11,
    }


def test_ac10_mini_the_contract_fee_carries_the_assumed_card_rail_label(
    mini_app_shared: FastAPI,
) -> None:
    # MCH-C: ORD-0048 is priced on the assumed domestic card rail (tests/core ::test_ac2_c_*)
    c = sheet(mini_app_shared, MINI_C, "CHANNEL")
    assert c["total"]["contractFeeLabels"] == ["ASSUMED_CARD_RAIL"]
    assert c["total"]["deductionsByContract"]["assumedCardRailVnd"] == 3_520
    assert c["total"]["deductionsAsTaken"]["assumedCardRailVnd"] == 0
    for merchant in (MINI_A, MINI_B):
        assert sheet(mini_app_shared, merchant, "CHANNEL")["total"]["contractFeeLabels"] == []


def test_ac10_mini_the_conflicting_evidence_part_is_on_the_total_of_mch_b(
    mini_app_shared: FastAPI,
) -> None:
    total = sheet(mini_app_shared, MINI_B, "CHANNEL")["total"]
    # ORD-0036's 150,000 is a mis-linked pair's provisional exposure
    assert total["openOwed"] == parts(
        860_952, contractualVnd=710_952, conflictingEvidenceVnd=150_000
    )
    # fully matched 3 of 12 due; money matched 4 of 12 (ORD-0037, the pair's gateway-named order,
    # is bookkeeping with conflicting evidence and is left out)
    assert total["fullyMatched"]["numerator"] == 3 and total["moneyMatched"]["numerator"] == 4
    assert total["dueOrders"] == 12 and total["inTransitOrders"] == 4


@pytest.mark.parametrize("group_by", ["CHANNEL", "PROVIDER"])
@pytest.mark.parametrize(
    ("merchant", "credits"),
    [
        # tests/core/test_ac_measures.py ::test_ac2_a_credits, ::test_ac2_b_counts_rates_and_money,
        # ::test_ac2_c_counts_rates_money_and_the_assumed_card_rail
        (
            MINI_A,
            {
                "salesCreditsVnd": 4_182_474,
                "refundBatchesVnd": 120_000,
                "chargebacksVnd": 0,
                "bankInterestVnd": 95_000,
                "ownerTopupsVnd": 0,
                "otherCreditsVnd": 0,
            },
        ),
        (
            MINI_B,
            {
                "salesCreditsVnd": 2_123_596,
                "refundBatchesVnd": 0,
                "chargebacksVnd": 0,
                "bankInterestVnd": 95_000,
                "ownerTopupsVnd": 5_000_000,
                "otherCreditsVnd": 0,
            },
        ),
        (
            MINI_C,
            {
                "salesCreditsVnd": 1_890_796,
                "refundBatchesVnd": 0,
                "chargebacksVnd": 350_000,
                "bankInterestVnd": 245_000,
                "ownerTopupsVnd": 0,
                "otherCreditsVnd": 350_000,
            },
        ),
    ],
)
def test_ac10_mini_the_credits_are_the_merchants_own_in_both_groupings(
    mini_app_shared: FastAPI, merchant: str, credits: dict[str, int], group_by: str
) -> None:
    assert sheet(mini_app_shared, merchant, group_by)["credits"] == credits


@pytest.mark.parametrize("group_by", ["CHANNEL", "PROVIDER"])
def test_ac10_mini_each_bps_equals_its_rate_and_each_rate_marks_its_own_sample(
    mini_app_shared: FastAPI, group_by: str
) -> None:
    for merchant in (MINI_A, MINI_B, MINI_C):
        body = sheet(mini_app_shared, merchant, group_by)
        for row in [*body["rows"], body["total"]]:
            pairs = [
                ("moneyMatchedBps", row["moneyMatched"]),
                ("fullyMatchedBps", row["fullyMatched"]),
                ("effectiveFeeBps", row["effectiveFee"]),
                ("contractFeeBps", row["contractFee"]),
                ("totalDeductionRateBps", row["totalDeductionRate"]),
                ("onTimeRateBps", None),
            ]
            for name, rate in pairs:
                if rate is None:
                    rate, value = row["settlement"]["onTime"], row["settlement"]["onTimeRateBps"]
                else:
                    value = row[name]
                assert value == rate["bps"], (merchant, row["key"], name)
                assert rate["lowVolume"] is (rate["sampleOrders"] < 5), (merchant, row["key"], name)
                assert (rate["bps"] is None) == (rate["denominator"] == 0)


@pytest.mark.parametrize("group_by", ["CHANNEL", "PROVIDER"])
def test_ac10_mini_every_row_lists_four_types_and_four_buckets(
    mini_app_shared: FastAPI, group_by: str
) -> None:
    for merchant in (MINI_A, MINI_B, MINI_C):
        body = sheet(mini_app_shared, merchant, group_by)
        for row in [*body["rows"], body["total"]]:
            assert [c["differenceType"] for c in row["unresolved"]] == [
                "LOSS",
                "EXCESS",
                "BOOKKEEPING",
                "DELAY",
            ]
            assert [(b["fromDays"], b["toDays"]) for b in row["ageing"]] == [
                (0, 30),
                (31, 60),
                (61, 90),
                (91, None),
            ]


def test_ac10_mini_a_group_by_the_model_refuses_is_422(mini_app_shared: FastAPI) -> None:
    client = client_of(mini_app_shared, "MERCHANT_OWNER", MINI_A)
    for params in ({"groupBy": "NOPE"}, {"groupBy": "channel"}):
        response = client.get(f"/api/merchants/{MINI_A}/measures", params=params)
        assert_error(response, 422, "VALIDATION_ERROR")


# --- AC-10: the measures sheet on the organisers' package -----------------------------------------


@pytest.mark.data
def test_ac10_org_mch_018_by_channel(engine_app: FastAPI) -> None:
    body = sheet(engine_app, "MCH-018", "CHANNEL")
    assert [row["key"] for row in body["rows"]] == ["POS", "WEB"]
    pos, web = body["rows"]
    total = body["total"]
    # docs/research/08-dataset-study.md F.2: orders 27 / 32 / 59, in transit 4 / 2 / 6
    assert (pos["orders"], web["orders"], total["orders"]) == (27, 32, 59)
    assert (pos["inTransitOrders"], web["inTransitOrders"], total["inTransitOrders"]) == (4, 2, 6)
    assert (total["fullyMatched"]["numerator"], total["fullyMatched"]["denominator"]) == (45, 53)
    assert total["fullyMatchedBps"] == 8491  # (20000 * 45 + 53) // 106
    assert (total["moneyMatched"]["numerator"], total["moneyMatchedBps"]) == (46, 8679)
    assert (web["openOwed"]["totalVnd"], pos["openOwed"]["totalVnd"]) == (1_853_890, 0)
    assert total["openOwed"]["totalVnd"] == 1_853_890 and total["openHeld"]["totalVnd"] == 0
    assert total["effectiveFeeBps"] == total["totalDeductionRateBps"] == 194
    assert (total["settledOrders"], total["grossReceivableVnd"]) == (39, 9_171_000)
    assert total["settlement"]["medianDays"] == "2.0" and total["settlement"]["maxDays"] == 11
    assert total["oldestOwedDays"] == 89 and total["oldestHeldDays"] is None
    assert body["credits"]["salesCreditsVnd"] == 8_993_640
    assert body["credits"]["bankInterestVnd"] == 235_000
    assert body["credits"]["ownerTopupsVnd"] == 80_000_000


@pytest.mark.data
def test_ac10_org_mch_011_by_provider(engine_app: FastAPI) -> None:
    body = sheet(engine_app, "MCH-011", "PROVIDER")
    rows = {row["key"]: row for row in body["rows"]}
    total = body["total"]
    # the changed definitions of architecture.md section 6: the period cost on SHOPEE's row and the
    # total, the second capture's fee on VNPAY's row, held ageing 61 to 90 days
    assert rows["SHOPEE"]["periodCostsVnd"] == 1_800_000 and total["periodCostsVnd"] == 1_800_000
    assert [r["key"] for r in body["rows"] if r["periodCostsVnd"]] == ["SHOPEE"]
    assert rows["VNPAY"]["secondCaptureFeesVnd"] == 8_193 and total["secondCaptureFeesVnd"] == 8_193
    assert total["openOwed"]["totalVnd"] == 1_838_585
    assert total["openHeld"]["totalVnd"] == 1_720_047
    assert [b["heldVnd"] for b in total["ageing"]] == [0, 0, 1_720_047, 0]
    assert total["oldestHeldDays"] == 78
    assert rows["SHOPEE"]["effectiveFeeBps"] == 979
    assert rows["SHOPEE"]["totalDeductionRateBps"] == 1_087
    assert rows["TIKTOK"]["effectiveFeeBps"] == 1_191
    assert total["effectiveFeeBps"] == 724 and total["totalDeductionRateBps"] == 781
    assert (
        total["deductionsAsTaken"]["penaltiesVnd"] - total["deductionsByContract"]["penaltiesVnd"]
    ) == 15_000
    assert body["credits"]["salesCreditsVnd"] == 46_656_219
    assert body["credits"]["bankInterestVnd"] == 380_000


# --- AC-11: tenant isolation on the three routes --------------------------------------------------


@pytest.mark.parametrize("tail", ["/overview", "/measures"])
def test_ac11_a_user_of_another_merchant_gets_403_on_the_overview_and_the_measures(
    mini_app_shared: FastAPI, tail: str
) -> None:
    other = client_of(mini_app_shared, "MERCHANT_OWNER", MINI_B)
    response = other.get(f"/api/merchants/{MINI_A}{tail}", params={"groupBy": "CHANNEL"})
    assert_error(response, 403, "FORBIDDEN_MERCHANT")


@pytest.mark.parametrize("tail", ["/overview", "/measures"])
def test_ac11_bank_staff_get_403_on_the_overview_and_the_measures_with_or_without_consent(
    mini_app: FastAPI, tail: str
) -> None:
    bank = bank_client(mini_app)
    url = f"/api/merchants/{MINI_A}{tail}"
    assert_error(bank.get(url, params={"groupBy": "CHANNEL"}), 403, "FORBIDDEN_MERCHANT")
    consent(mini_app, MINI_A)
    assert_error(bank.get(url, params={"groupBy": "CHANNEL"}), 403, "FORBIDDEN_MERCHANT")


def test_ac11_the_bank_summary_is_refused_until_the_grant_and_again_after_the_withdrawal(
    mini_app: FastAPI,
) -> None:
    bank = bank_client(mini_app)
    url = f"/api/bank/merchants/{MINI_A}/summary"
    other = f"/api/bank/merchants/{MINI_B}/summary"
    assert_error(bank.get(url), 403, "CONSENT_REQUIRED")
    consent(mini_app, MINI_A)
    assert bank.get(url).status_code == 200
    assert_error(bank.get(other), 403, "CONSENT_REQUIRED")  # MINI_A's grant is not MINI_B's
    consent(mini_app, MINI_A, "WITHDRAW")
    assert_error(bank.get(url), 403, "CONSENT_REQUIRED")
    assert_error(bank.get(other), 403, "CONSENT_REQUIRED")


def test_ac11_the_bank_summary_fails_closed_when_the_consent_is_withdrawn_after_the_gate(
    mini_app: FastAPI, mini_db: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The owner's withdrawal lands after the consent check has passed, while the figures are
    being built: the answer is 403 and holds no figure, never 200 with a withdrawn consent."""
    import sqlite3

    import mra.api.deps as deps

    consent(mini_app, MINI_A)
    bank = bank_client(mini_app)
    url = f"/api/bank/merchants/{MINI_A}/summary"
    assert bank.get(url).status_code == 200  # the gate passes while the grant stands
    original = deps._engine_merchant

    def withdraw_then_build(merchant_id: str, state: Any) -> Any:
        connection = sqlite3.connect(mini_db)
        connection.execute(
            "INSERT INTO consents (merchant_id, purpose, status, user_id, display_name, role,"
            " text_version, recorded_at) SELECT merchant_id, purpose, 'WITHDRAWN', user_id,"
            " display_name, role, text_version, recorded_at FROM consents"
            " ORDER BY consent_id DESC LIMIT 1"
        )
        connection.commit()
        connection.close()
        return original(merchant_id, state)

    monkeypatch.setattr(deps, "_engine_merchant", withdraw_then_build)
    response = bank.get(url)
    assert_error(response, 403, "CONSENT_REQUIRED")
    assert "totals" not in response.text and "earnedVnd" not in response.text


def test_ac11_a_bank_read_of_a_known_merchant_without_a_database_file_creates_none(
    mini_app: FastAPI, mini_db: Path
) -> None:
    """With no workflow database there is no consent: 403 CONSENT_REQUIRED, and the read writes
    nothing, so no file appears."""
    bank = bank_client(mini_app)
    assert not mini_db.exists()  # the precondition: signing in made no file
    response = bank.get(f"/api/bank/merchants/{MINI_A}/summary")
    assert_error(response, 403, "CONSENT_REQUIRED")
    assert not mini_db.exists()


def test_ac11_a_refused_bank_summary_request_builds_no_run_of_the_merchant(
    mini_app: FastAPI,
) -> None:
    """The refusal comes before any figure is computed: the process keeps each merchant's run once
    built, so a refused request leaves no run of that merchant in the app's cache (a later granted
    request does build it, which shows the cache is the thing that fills)."""
    cache = mini_app.state.api_state.merchants
    bank = bank_client(mini_app)
    url = f"/api/bank/merchants/{MINI_A}/summary"
    assert MINI_A not in cache  # the precondition: signing in built nothing
    assert_error(bank.get(url), 403, "CONSENT_REQUIRED")
    assert MINI_A not in cache
    consent(mini_app, MINI_A)
    assert bank.get(url).status_code == 200
    assert MINI_A in cache


def test_ac11_the_answers_of_mch_a_hold_mch_a_figures_only(mini_app_shared: FastAPI) -> None:
    body = overview(mini_app_shared, MINI_A)
    assert body["merchantId"] == MINI_A
    # 13 + 1 + 12 + 0 = 26 orders of MCH-A, not the 55 of the whole mini data set
    assert sum(pile["orderCount"] for pile in body["piles"].values()) == 26
    for group_by in ("CHANNEL", "PROVIDER"):
        measures = sheet(mini_app_shared, MINI_A, group_by)
        assert measures["merchantId"] == MINI_A
        assert measures["total"]["orders"] == 26
        assert sum(row["orders"] for row in measures["rows"]) == 26
    assert overview(mini_app_shared, MINI_B)["owed"] != body["owed"]


def test_ac11_every_user_of_the_merchant_gets_the_same_answers(mini_app_shared: FastAPI) -> None:
    for merchant in (MINI_A, MINI_B):
        users = [
            u
            for u in demo_users(mini_app_shared)
            if u["merchantId"] == merchant and u["role"] != "BANK_STAFF"
        ]
        assert len(users) >= 2
        baseline = {
            "overview": overview(mini_app_shared, merchant),
            "CHANNEL": sheet(mini_app_shared, merchant, "CHANNEL"),
            "PROVIDER": sheet(mini_app_shared, merchant, "PROVIDER"),
        }
        for user in users:
            client = signed_in(mini_app_shared, user["userId"])
            base = f"/api/merchants/{merchant}"
            assert client.get(f"{base}/overview").json() == baseline["overview"], user["role"]
            for group_by in ("CHANNEL", "PROVIDER"):
                got = client.get(f"{base}/measures", params={"groupBy": group_by}).json()
                assert got == baseline[group_by], (user["role"], group_by)


def test_ac11_the_bank_summarys_totals_equal_the_owners_overview_without_the_priorities(
    mini_app: FastAPI,
) -> None:
    consent(mini_app, MINI_A)
    summary = bank_client(mini_app).get(f"/api/bank/merchants/{MINI_A}/summary").json()
    owner = overview(mini_app, MINI_A)
    assert summary["totals"] == {k: v for k, v in owner.items() if k != "priorities"}
    assert summary["totals"] == {k: v for k, v in MINI_A_OVERVIEW.items()}
    assert "priorities" not in summary["totals"]
    assert summary["merchant"]["merchantId"] == MINI_A
    assert summary["merchant"]["sharedWithBank"] is True
    assert summary["consent"]["purpose"] == ADVISORY and summary["consent"]["status"] == "GRANTED"


def test_ac11_the_bank_summary_holds_only_the_consenting_merchants_figures(
    mini_app: FastAPI,
) -> None:
    consent(mini_app, MINI_A)
    consent(mini_app, MINI_B)
    bank = bank_client(mini_app)
    a = bank.get(f"/api/bank/merchants/{MINI_A}/summary").json()
    b = bank.get(f"/api/bank/merchants/{MINI_B}/summary").json()
    assert a["totals"]["merchantId"] == MINI_A and b["totals"]["merchantId"] == MINI_B
    assert sum(p["orderCount"] for p in a["totals"]["piles"].values()) == 26
    assert sum(p["orderCount"] for p in b["totals"]["piles"].values()) == 16
    assert b["totals"]["owed"]["conflictingEvidenceVnd"] == 150_000


def test_ac11_reads_of_the_three_routes_write_nothing(mini_app: FastAPI, mini_db: Path) -> None:
    consent(mini_app, MINI_A)
    owner = client_of(mini_app, "MERCHANT_OWNER", MINI_A)
    bank = bank_client(mini_app)
    before = (db_state(mini_db), db_rows(mini_db))
    for _ in range(2):
        assert owner.get(f"/api/merchants/{MINI_A}/overview").status_code == 200
        for group_by in ("CHANNEL", "PROVIDER"):
            response = owner.get(f"/api/merchants/{MINI_A}/measures", params={"groupBy": group_by})
            assert response.status_code == 200
        assert bank.get(f"/api/bank/merchants/{MINI_A}/summary").status_code == 200
    assert (db_state(mini_db), db_rows(mini_db)) == before


# --- AC-16: the bank summary's recommendation -----------------------------------------------------


def test_ac16_the_bank_summarys_recommendation_is_the_engine_result_in_engine_mode(
    mini_app: FastAPI,
) -> None:
    consent(mini_app, MINI_A)
    body = bank_client(mini_app).get(f"/api/bank/merchants/{MINI_A}/summary").json()
    assert set(body) == {"merchant", "consent", "totals", "recommendation"}
    owner = client_of(mini_app, "MERCHANT_OWNER", MINI_A)
    own = owner.get(f"/api/merchants/{MINI_A}/recommendation").json()
    assert body["recommendation"] == {**own, "merchantVerdicts": []}


def test_ac16_the_bank_summary_equals_the_core_figures_mapped(mini_app: FastAPI) -> None:
    from mra.api.measures_assembly import totals_of
    from tests.core.measures_support import P

    consent(mini_app, MINI_A)
    body = bank_client(mini_app).get(f"/api/bank/merchants/{MINI_A}/summary").json()
    assert body["totals"] == dump(totals_of(MINI_A, core_measures(MINI_A), P))


@pytest.mark.data
def test_ac16_org_the_bank_summary_totals_are_the_owners_figures(
    org_app_factory: Any,
) -> None:
    app = org_app_factory()
    consent(app, "MCH-018")
    body = bank_client(app).get("/api/bank/merchants/MCH-018/summary").json()
    assert body["recommendation"] is not None
    assert body["totals"]["merchantId"] == "MCH-018"
    assert (body["totals"]["earnedVnd"], body["totals"]["receivedVnd"]) == (13_801_399, 10_435_640)
    assert body["totals"] == {
        k: v for k, v in overview(app, "MCH-018").items() if k != "priorities"
    }


# --- AC-17: the sample's measures are consistent in themselves ------------------------------------


def _sample_rows(group_by: str) -> list[tuple[str, Json]]:
    """Every row and the total of every sample merchant's sheet, with its merchant's id."""
    from mra.api.app import create_app

    app = create_app(None)  # no data folder: the sample
    owners = [u for u in demo_users(app) if u["role"] == "MERCHANT_OWNER"]
    assert owners, "no sample merchant"
    found: list[tuple[str, Json]] = []
    for owner in owners:
        merchant = owner["merchantId"]
        client = signed_in(app, owner["userId"])
        response = client.get(f"/api/merchants/{merchant}/measures", params={"groupBy": group_by})
        assert response.status_code == 200
        body = response.json()
        found += [(f"{merchant} {row['key']}", row) for row in [*body["rows"], body["total"]]]
    return found


_ADDITIVE_TOP = (
    "orders",
    "inTransitOrders",
    "notAssessedOrders",
    "dueOrders",
    "settledOrders",
    "grossReceivableVnd",
    "secondCaptureFeesVnd",
    "otherDeductionsVnd",
    "periodCostsVnd",
)
_ADDITIVE_RATES = (
    "moneyMatched",
    "fullyMatched",
    "effectiveFee",
    "contractFee",
    "totalDeductionRate",
)
_ADDITIVE_BREAKDOWN = (
    "paymentFeeVnd",
    "commissionVnd",
    "withholdingVnd",
    "shippingMerchantVnd",
    "penaltiesVnd",
    "totalVnd",
    "assumedCardRailVnd",
)
_ADDITIVE_PARTS = (
    "totalVnd",
    "contractualVnd",
    "projectedVnd",
    "assumedCardRailVnd",
    "conflictingEvidenceVnd",
    "reportingConventionVnd",
)


def _additive_figures(row: Json) -> dict[str, int | None]:
    """Every count and amount of a row that adds up across rows, by name; None when absent."""
    figures: dict[str, int | None] = {name: row.get(name) for name in _ADDITIVE_TOP}
    for rate in _ADDITIVE_RATES:
        figures[f"{rate}.numerator"] = row[rate]["numerator"]
        figures[f"{rate}.denominator"] = row[rate]["denominator"]
    for side in ("deductionsAsTaken", "deductionsByContract"):
        for field in _ADDITIVE_BREAKDOWN:
            figures[f"{side}.{field}"] = row[side][field]
    settlement = row["settlement"]
    figures["settlement.paidCount"] = settlement["paidCount"]
    figures["settlement.unpaidPastGrace"] = settlement["unpaidPastGrace"]
    figures["settlement.onTime.numerator"] = settlement["onTime"]["numerator"]
    figures["settlement.onTime.denominator"] = settlement["onTime"]["denominator"]
    for kind in ("unresolved",):
        for entry in row[kind]:
            figures[f"{kind}.{entry['differenceType']}"] = entry["count"]
    for side in ("openOwed", "openHeld"):
        for field in _ADDITIVE_PARTS:
            figures[f"{side}.{field}"] = row[side][field]
    for bucket in row["ageing"]:
        label = f"{bucket['fromDays']}-{bucket['toDays']}"
        figures[f"ageing.{label}.owed"] = bucket["owedVnd"]
        figures[f"ageing.{label}.held"] = bucket["heldVnd"]
    return figures


@pytest.mark.parametrize("group_by", ["CHANNEL", "PROVIDER"])
def test_ac17_sample_every_additive_figure_of_the_rows_sums_to_the_total_row(
    group_by: str,
) -> None:
    from mra.api.app import create_app

    app = create_app(None)  # no data folder: the sample
    owners = [u for u in demo_users(app) if u["role"] == "MERCHANT_OWNER"]
    assert owners, "no sample merchant"
    for owner in owners:
        merchant = owner["merchantId"]
        client = signed_in(app, owner["userId"])
        response = client.get(f"/api/merchants/{merchant}/measures", params={"groupBy": group_by})
        assert response.status_code == 200
        body = response.json()
        total = _additive_figures(body["total"])
        rows = [_additive_figures(row) for row in body["rows"]]
        names = set(total).union(*rows)
        for name in sorted(names):
            if name == "periodCostsVnd" and group_by == "CHANNEL":
                continue  # period costs sit at provider level: channel rows carry none
            parts = [value for r in rows if (value := r.get(name)) is not None]
            if not parts and total.get(name) is None:
                continue  # the figure is shown on neither side (a unresolved type with no order)
            # a type or figure missing from a row counts as zero
            assert sum(parts) == (total.get(name) or 0), (merchant, name, parts, total.get(name))
        if group_by == "CHANNEL":
            # the merchant total carries the period costs in both groupings
            by_provider = client.get(
                f"/api/merchants/{merchant}/measures", params={"groupBy": "PROVIDER"}
            ).json()
            channel_costs = body["total"].get("periodCostsVnd")
            assert isinstance(channel_costs, int), (merchant, channel_costs)
            assert channel_costs == by_provider["total"]["periodCostsVnd"], merchant


@pytest.mark.parametrize("group_by", ["CHANNEL", "PROVIDER"])
def test_ac17_sample_each_rate_counts_its_own_sample_and_gives_the_bps_shown(group_by: str) -> None:
    for where, row in _sample_rows(group_by):
        settlement = row["settlement"]
        own = [
            ("moneyMatched", row["moneyMatched"], row["dueOrders"], row["moneyMatchedBps"]),
            ("fullyMatched", row["fullyMatched"], row["dueOrders"], row["fullyMatchedBps"]),
            ("effectiveFee", row["effectiveFee"], row["settledOrders"], row["effectiveFeeBps"]),
            ("contractFee", row["contractFee"], row["settledOrders"], row["contractFeeBps"]),
            (
                "totalDeductionRate",
                row["totalDeductionRate"],
                row["settledOrders"],
                row["totalDeductionRateBps"],
            ),
            (
                "onTime",
                settlement["onTime"],
                settlement["paidCount"] + settlement["unpaidPastGrace"],
                settlement["onTimeRateBps"],
            ),
        ]
        for name, rate, sample, shown in own:
            assert rate["sampleOrders"] == sample, (where, name)
            assert rate["bps"] == shown, (where, name)
            n, d = rate["numerator"], rate["denominator"]
            # the bps are the counts' ratio, half up: (20000 * n + d) // (2 * d)
            assert rate["bps"] == (None if d == 0 else (20_000 * n + d) // (2 * d)), (where, name)
            assert rate["lowVolume"] is (sample < 5), (where, name)
            if name in ("moneyMatched", "fullyMatched", "onTime"):
                # a count rate is counted over its own sample: orders matched (or paid on time)
                # out of the orders in the sample
                assert d == sample and 0 <= n <= d, (where, name)


@pytest.mark.parametrize("group_by", ["CHANNEL", "PROVIDER"])
def test_ac17_sample_the_effective_fee_counts_the_payment_fee_and_the_commission_taken(
    group_by: str,
) -> None:
    for where, row in _sample_rows(group_by):
        taken = row["deductionsAsTaken"]
        fee_and_commission = taken["paymentFeeVnd"] + taken["commissionVnd"]
        assert row["effectiveFee"]["numerator"] == fee_and_commission, where


@pytest.mark.parametrize("group_by", ["CHANNEL", "PROVIDER"])
def test_ac17_sample_a_row_is_low_volume_when_fewer_than_five_orders_settled(
    group_by: str,
) -> None:
    for where, row in _sample_rows(group_by):
        assert row["lowVolume"] is (row["settledOrders"] < 5), where
        for name in ("effectiveFee", "contractFee", "totalDeductionRate"):
            assert row[name]["lowVolume"] is row["lowVolume"], (where, name)


@pytest.mark.parametrize("group_by", ["CHANNEL", "PROVIDER"])
def test_ac17_sample_each_sides_ageing_buckets_add_up_to_what_is_open(group_by: str) -> None:
    for where, row in _sample_rows(group_by):
        assert sum(b["owedVnd"] for b in row["ageing"]) == row["openOwed"]["totalVnd"], where
        assert sum(b["heldVnd"] for b in row["ageing"]) == row["openHeld"]["totalVnd"], where
