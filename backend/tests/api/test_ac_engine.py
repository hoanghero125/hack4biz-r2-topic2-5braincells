"""AC-7: with the data package the orders routes serve the engine's forecast."""

from datetime import datetime
from pathlib import Path
from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from mra.api.app import create_app
from mra.core.forecast import Forecast, forecast_scope
from mra.core.loader import Dataset, DatasetError, load_dataset
from mra.core.match import match_scope
from mra.core.params import DEFAULT_PARAMS
from mra.core.records import MerchantId
from tests.api.support import Json, all_pages, anonymous, assert_error, demo_users, signed_in

KNOWN = [
    ("ORD-00047", 418_460, "2026-09-14"),
    ("ORD-02186", 120_990, "2026-12-02"),
    ("ORD-00373", 922_807, "2026-09-15"),
    ("ORD-02095", 1_652_830, "2026-11-18"),
]
LATER_STAGE = ("rootCause", "differenceType", "exposureVnd", "isException")


@pytest.fixture(scope="module")
def dataset(data_root: Path) -> Dataset:
    return load_dataset(data_root)


@pytest.fixture(scope="module")
def owners(engine_app: FastAPI) -> dict[str, str]:
    return {
        u["merchantId"]: u["userId"]
        for u in demo_users(engine_app)
        if u["role"] == "MERCHANT_OWNER"
    }


def forecasts_of(dataset: Dataset, merchant_id: str) -> dict[str, Forecast]:
    scope = dataset.scope(MerchantId(merchant_id))
    return {f.order_id: f for f in forecast_scope(scope, match_scope(scope), DEFAULT_PARAMS)}


def owner_of_order(dataset: Dataset, order_id: str) -> str:
    for merchant_id in dataset.merchant_ids():
        if order_id in dataset.scope(merchant_id).orders:
            return str(merchant_id)
    raise AssertionError("order not in the data package")


# --- meta and users ---------------------------------------------------------------------------


def test_ac7_meta_says_the_source_is_the_engine(engine_app: FastAPI) -> None:
    response = anonymous(engine_app).get("/api/meta")
    assert response.status_code == 200
    assert response.json()["dataSource"] == "ENGINE"
    # the engine says which parts are real: the run, the rules and the data it answers from
    body = response.json()
    assert body["runId"] != "engine" and body["rulesVersion"] != "1"
    assert body["dataChecksum"] is not None
    assert body["availability"]["orders"] == "REAL"
    assert body["availability"]["overview"] == "REAL"
    assert body["availability"]["recommendation"] == "REAL"
    assert body["availability"]["writesStored"] is True


def test_ac7_meta_says_sample_without_the_data(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("MRA_DATA_DIR", "/some/folder/that/is/not/used")
    assert anonymous(create_app(None)).get("/api/meta").json()["dataSource"] == "SAMPLE"


def test_ac7_an_invalid_data_folder_stops_the_start(tmp_path: Path) -> None:
    with pytest.raises((DatasetError, OSError)):
        create_app(tmp_path / "no-such-folder", db_path=tmp_path / "workflow.sqlite3")


def test_ac7_demo_users_cover_every_merchant(engine_app: FastAPI, dataset: Dataset) -> None:
    users = demo_users(engine_app)
    assert len({u["userId"] for u in users}) == len(users)
    merchants = set(dataset.merchant_ids())
    owners = [u["merchantId"] for u in users if u["role"] == "MERCHANT_OWNER"]
    assert sorted(owners) == sorted(merchants)
    company = {m for m in merchants if dataset.scope(m).merchant.business_type == "company"}
    household = merchants - company
    assert company and household
    accountants = [u["merchantId"] for u in users if u["role"] == "MERCHANT_ACCOUNTANT"]
    seconds = [u["merchantId"] for u in users if u["role"] == "SECOND_APPROVER"]
    assert sorted(accountants) == sorted(company)
    assert sorted(seconds) == sorted(household)
    bank = [u for u in users if u["role"] == "BANK_STAFF"]
    assert len(bank) == 1 and bank[0]["merchantId"] is None
    assert all(u["displayName"] for u in users)


def test_ac7_no_merchant_has_granted_consent(engine_app: FastAPI, owners: dict[str, str]) -> None:
    # read from the store: on a database nothing has written, no merchant has granted anything
    bank = next(u["userId"] for u in demo_users(engine_app) if u["role"] == "BANK_STAFF")
    bank_client = signed_in(engine_app, bank)
    refused = 0
    for merchant_id in owners:
        response = bank_client.get(f"/api/bank/merchants/{merchant_id}/summary")
        refused += (
            response.status_code == 403 and response.json()["error"]["code"] == "CONSENT_REQUIRED"
        )
    assert refused == len(owners)


# --- orders -----------------------------------------------------------------------------------


def test_ac7_the_orders_list_counts_the_merchants_orders(
    engine_app: FastAPI, dataset: Dataset, owners: dict[str, str]
) -> None:
    wrong = 0
    for merchant_id, user_id in owners.items():
        response = signed_in(engine_app, user_id).get(
            f"/api/merchants/{merchant_id}/orders", params={"pageSize": 1}
        )
        assert response.status_code == 200
        total = response.json()["pagination"]["totalItems"]
        wrong += total != len(dataset.scope(MerchantId(merchant_id)).orders)
    assert wrong == 0


def test_ac7_every_listed_order_equals_the_engine_forecast(
    engine_app: FastAPI, dataset: Dataset, owners: dict[str, str]
) -> None:
    compared = mismatches = 0
    for merchant_id, user_id in owners.items():
        client = signed_in(engine_app, user_id)
        expected = forecasts_of(dataset, merchant_id)
        listed = all_pages(client, f"/api/merchants/{merchant_id}/orders")
        mismatches += len(listed) != len(expected)
        for row in listed:
            f = expected[row["orderId"]]
            compared += 1
            same = row["contractualNetVnd"] == f.contractual_net_vnd
            same = same and row["expectedPayoutDate"] == _iso(f.expected_payout_date)
            same = same and row["graceEnds"] == _iso(f.grace_ends)
            same = same and row["insideWindow"] is f.inside_window
            reason = f.reason.value if f.reason else None
            # with no capture a screen may say instead how the money came (core/evidence.py)
            said = {"TRANSFER_UNCONFIRMED", "PARTIAL_PAYMENT"} if reason == "NO_CAPTURE" else set()
            allowed = {reason} | said
            same = same and row["blankReason"] in allowed
            # an order shows the labels of its assessment, which include the forecast's
            same = same and set(row["labels"]) >= {label.value for label in f.labels}
            mismatches += not same
    assert compared == 2400
    assert mismatches == 0


def _iso(value: Any) -> str | None:
    return None if value is None else str(value.isoformat())


def test_ac7_the_known_orders(
    engine_app: FastAPI, dataset: Dataset, owners: dict[str, str]
) -> None:
    wrong = 0
    for order_id, net, expected_date in KNOWN:
        merchant_id = owner_of_order(dataset, order_id)
        client = signed_in(engine_app, owners[merchant_id])
        response = client.get(f"/api/merchants/{merchant_id}/orders/{order_id}")
        assert response.status_code == 200
        body = response.json()
        wrong += (body["contractualNetVnd"], body["expectedPayoutDate"]) != (net, expected_date)
    assert wrong == 0


@pytest.mark.parametrize(
    ("order_id", "expected"),
    [
        (
            "ORD-00047",
            {
                "contractualNetVnd": 418_460,
                "contractId": "CTR-0211",
                "clockStartedAt": "2026-09-02T11:05:28+07:00",
                "baseDay": "2026-09-03",  # 2 September is the sandbox holiday
                "baseDayMovedByCutoff": False,
                "baseDayMovedByNonBusinessDay": True,
                "expectedPayoutDate": "2026-09-14",
                "graceEnds": "2026-09-15",
                "insideWindow": False,
            },
        ),
        (
            "ORD-02186",
            {
                "contractualNetVnd": 120_990,
                "contractId": "CTR-0210",
                "clockStartedAt": "2026-11-21T18:58:13+07:00",  # a Saturday, after 17:00
                "baseDay": "2026-11-23",
                "baseDayMovedByCutoff": True,
                "baseDayMovedByNonBusinessDay": True,
                "expectedPayoutDate": "2026-12-02",
                "graceEnds": "2026-12-03",
                "insideWindow": True,
            },
        ),
    ],
)
def test_us01_the_panel_values_of_the_late_order_and_of_the_waiting_one(
    engine_app: FastAPI, owners: dict[str, str], order_id: str, expected: Json
) -> None:
    client = signed_in(engine_app, owners["MCH-018"])
    body = client.get(f"/api/merchants/MCH-018/orders/{order_id}").json()
    assert (body["cutoffHour"], body["slaBusinessDays"]) == (17, 7)
    assert {name: body[name] for name in expected} == expected


def check_detail(body: Json, f: Forecast) -> bool:
    ok: bool = (
        body["contractId"] == f.contract_id and body["capturePaymentId"] == f.capture_payment_id
    )
    ok = ok and body["baseDay"] == _iso(f.base_day)
    ok = ok and body["baseDayMovedByCutoff"] is f.base_day_moved_by_cutoff
    ok = ok and body["baseDayMovedByNonBusinessDay"] is f.base_day_moved_by_non_business_day
    ok = (
        ok
        and body["cutoffHour"] == f.cutoff_hour
        and body["slaBusinessDays"] == f.sla_business_days
    )
    if f.clock_started_at is None:
        ok = ok and body["clockStartedAt"] is None
    else:
        ok = ok and datetime.fromisoformat(body["clockStartedAt"]) == f.clock_started_at
    if f.fees is None:
        ok = ok and body["fees"] is None
    else:
        ok = ok and body["fees"] == {
            "processingFeeVnd": f.fees.processing_fee_vnd,
            "commissionVnd": f.fees.commission_vnd,
            "payoutDeductionVnd": f.fees.payout_deduction_vnd,
        }
    return bool(ok)


def test_ac7_the_detail_carries_the_engines_derivation(
    engine_app: FastAPI, dataset: Dataset, owners: dict[str, str]
) -> None:
    compared = mismatches = 0
    for merchant_id in sorted(owners)[:3]:
        client = signed_in(engine_app, owners[merchant_id])
        for order_id, f in forecasts_of(dataset, merchant_id).items():
            response = client.get(f"/api/merchants/{merchant_id}/orders/{order_id}")
            compared += 1
            mismatches += response.status_code != 200 or not check_detail(response.json(), f)
    assert compared > 100
    assert mismatches == 0


def test_ac7_blank_orders_carry_a_reason_in_every_merchant(
    engine_app: FastAPI, owners: dict[str, str]
) -> None:
    blanks = priced = 0
    for merchant_id, user_id in owners.items():
        for row in all_pages(
            signed_in(engine_app, user_id), f"/api/merchants/{merchant_id}/orders"
        ):
            if row["blankReason"] is None:
                priced += row["contractualNetVnd"] is not None
            else:
                blanks += row["contractualNetVnd"] is None and row["expectedPayoutDate"] is None
    assert blanks == 82
    assert priced == 2400 - 82


def test_ac7_the_orders_carry_the_engines_assessment_and_no_investigation(
    engine_app: FastAPI, dataset: Dataset, owners: dict[str, str]
) -> None:
    # the assessment is served from the run (it was null until then): every assessed order has
    # its cause, type, exposure and exception flag; nothing stores an investigation or a proposal
    unset = 0
    checked = 0
    for merchant_id in sorted(owners)[:3]:
        client = signed_in(engine_app, owners[merchant_id])
        for row in all_pages(client, f"/api/merchants/{merchant_id}/orders"):
            checked += 1
            unset += any(row[key] is None for key in LATER_STAGE)
    assert checked > 100
    assert unset == 0
    order_id = KNOWN[0][0]
    merchant_id = owner_of_order(dataset, order_id)
    body = (
        signed_in(engine_app, owners[merchant_id])
        .get(f"/api/merchants/{merchant_id}/orders/{order_id}")
        .json()
    )
    assert body["findings"] and body["moneyPosition"] is not None
    assert body["latestInvestigation"] is None
    assert body["proposal"] is None


def test_ac7_another_merchants_order_through_the_own_path_is_404(
    engine_app: FastAPI, dataset: Dataset, owners: dict[str, str]
) -> None:
    order_id = KNOWN[0][0]
    home = owner_of_order(dataset, order_id)
    other = next(m for m in sorted(owners) if m != home)
    client = signed_in(engine_app, owners[other])
    assert_error(client.get(f"/api/merchants/{other}/orders/{order_id}"), 404, "NOT_FOUND")
    assert_error(client.get(f"/api/merchants/{home}/orders/{order_id}"), 403, "FORBIDDEN_MERCHANT")


def test_ac7_an_unknown_order_is_404(engine_app: FastAPI, owners: dict[str, str]) -> None:
    merchant_id = sorted(owners)[0]
    client = signed_in(engine_app, owners[merchant_id])
    assert_error(client.get(f"/api/merchants/{merchant_id}/orders/NO-SUCH-ORDER"), 404, "NOT_FOUND")


def test_ac7_the_other_merchant_routes_answer_for_the_signed_in_merchant(
    engine_app: FastAPI, owners: dict[str, str]
) -> None:
    # the recommendation is computed from the data, not the sample's under a real merchant id
    for merchant_id in sorted(owners)[:3]:
        client: TestClient = signed_in(engine_app, owners[merchant_id])
        overview = client.get(f"/api/merchants/{merchant_id}/overview")
        assert overview.status_code == 200
        assert overview.json()["merchantId"] == merchant_id
        assert client.get(f"/api/merchants/{merchant_id}/proposals").status_code == 200
        assert client.get(f"/api/merchants/{merchant_id}/recommendation").status_code == 200
