"""The reference routes: the loaded package's catalogue of causes, and the rule parameters
(AC-14, AC-15)."""

import csv
from dataclasses import fields
from pathlib import Path

from fastapi import FastAPI

from mra.core.params import DEFAULT_PARAMS
from tests.api.route_support import MINI_A, MINI_B, MINI_C, MINI_ROOT, client_of, signed_in
from tests.api.support import Json, all_pages

MERCHANT_KINDS = {
    "PERIOD_COST_ADJUSTMENT",
    "BANK_INTEREST",
    "BANK_FEE",
    "OWNER_TOPUP",
    "SHORT_CASH_DAY",
    "UNEXPLAINED",
}


def package_rows(root: Path) -> list[dict[str, str]]:
    with (root / "reference" / "root_causes.csv").open(encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def served(app: FastAPI, merchant: str) -> list[Json]:
    client = client_of(app, "MERCHANT_OWNER", merchant)
    body = client.get("/api/reference/root-causes").json()
    rows: list[Json] = body["data"]
    return rows


def check_catalogue(rows: list[Json], root: Path) -> None:
    written = package_rows(root)
    assert len(rows) == len(written) == 22  # 21 causes and NONE
    for got, row in zip(rows, written, strict=True):
        assert got["code"] == row["root_cause_code"]
        assert got["nameVi"] == row["name_vi"]
        assert got["nameEn"] is None
        assert got["isException"] is (row["is_exception"].strip().lower() in ("1", "true"))
        assert got["difficulty"] == row["difficulty"]
        assert got["lossStage"] == row["loss_stage"]
        assert got["defaultOwner"] == (row["default_owner"] or None)


def test_ac14_mini_the_catalogue_is_the_packages_22_rows(mini_app_shared: FastAPI) -> None:
    check_catalogue(served(mini_app_shared, MINI_A), MINI_ROOT)


def test_ac14_org_the_catalogue_is_the_packages_22_rows(
    engine_app: FastAPI, data_root: Path
) -> None:
    check_catalogue(served(engine_app, "MCH-018"), data_root)


def test_ac14_sample_the_catalogue_is_the_samples_ten_codes(sample_app: FastAPI) -> None:
    body = signed_in(sample_app, "DEMO-USER-A-OWNER").get("/api/reference/root-causes").json()
    assert len(body["data"]) == 10


def test_ac14_mini_every_cause_served_is_in_the_catalogue_or_named_by_the_rule(
    mini_app_shared: FastAPI,
) -> None:
    catalogue = {r["code"] for r in served(mini_app_shared, MINI_A)}
    allowed = catalogue | {"CAUSE_PENDING"} | MERCHANT_KINDS
    for merchant in (MINI_A, MINI_B, MINI_C):
        client = client_of(mini_app_shared, "MERCHANT_OWNER", merchant)
        base = f"/api/merchants/{merchant}"
        for row in all_pages(client, f"{base}/orders"):
            assert row["rootCause"] is None or row["rootCause"] in allowed - MERCHANT_KINDS
        for entry in all_pages(client, f"{base}/findings"):
            assert entry["rootCause"] in allowed


def test_ac14_the_catalogue_needs_a_signed_in_user(mini_app_shared: FastAPI) -> None:
    from tests.api.route_support import anonymous, assert_error

    assert_error(anonymous(mini_app_shared).get("/api/reference/root-causes"), 401, "NOT_SIGNED_IN")


def test_ac15_the_rules_list_every_parameter_with_the_two_new_ones(
    sample_app: FastAPI, mini_app_shared: FastAPI
) -> None:
    from mra.core.params import DEFAULT_CREDIT_PARAMS, DEFAULT_RECOMMEND_PARAMS

    names = (
        {f.name for f in fields(DEFAULT_PARAMS)}
        | {f.name for f in fields(DEFAULT_RECOMMEND_PARAMS)}
        | {f.name for f in fields(DEFAULT_CREDIT_PARAMS)}
    )
    assert {"queue_levels", "queue_priority_by_level"} <= names
    for user in (
        signed_in(sample_app, "DEMO-USER-A-OWNER"),
        client_of(mini_app_shared, "MERCHANT_OWNER", MINI_A),
    ):
        rows = {r["key"]: r for r in user.get("/api/reference/rules").json()["data"]}
        assert set(rows) == names
        for key in ("queue_levels", "queue_priority_by_level"):
            assert rows[key]["kind"] == "OURS"
            assert rows[key]["source"].strip()
