"""Demo users: no trade name before sign-in, names made of a role and a merchant code, one user
list per data set, stable ids (AC-16 to AC-21).

AC-149 (two users of one merchant sharing a role get the user id in their name) calls
`mra.api.engine.name_users` directly, because no data set has such a pair.
"""

import csv
from pathlib import Path

import pytest
from fastapi import FastAPI

from mra.api import sample_data as sd
from tests.api.route_support import (
    MINI_A,
    MINI_B,
    MINI_C,
    MINI_ROOT,
    anonymous,
    assert_error,
    build_app,
    client_of,
    demo_users,
    signed_in,
    user_of,
)

SAMPLE_NAMES = {
    sd.USER_COMPANY_OWNER: "Owner DEMO-SHOP-A",
    sd.USER_COMPANY_ACCOUNTANT: "Accountant DEMO-SHOP-A",
    sd.USER_HOUSEHOLD_OWNER: "Owner DEMO-SHOP-B",
    sd.USER_HOUSEHOLD_SECOND_APPROVER: "Second approver DEMO-SHOP-B",
    sd.USER_BANK_STAFF: "Bank staff",
}
MINI_NAMES = {
    "DEMO-OWNER-MCH-A": "Owner MCH-A",
    "DEMO-SECOND-MCH-A": "Second approver MCH-A",  # MCH-A is a household
    "DEMO-OWNER-MCH-B": "Owner MCH-B",
    "DEMO-ACCOUNTANT-MCH-B": "Accountant MCH-B",
    "DEMO-OWNER-MCH-C": "Owner MCH-C",
    "DEMO-ACCOUNTANT-MCH-C": "Accountant MCH-C",
}


def merchants_file(root: Path) -> list[dict[str, str]]:
    with (root / "data" / "merchants.csv").open(encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def sample_trade_names() -> set[str]:
    return {m.ref.trade_name for m in sd.SAMPLE_MERCHANTS.values()}


# --- AC-16: no trade name before signing in --------------------------------------------------


def check_no_trade_name(app: FastAPI, trade_names: set[str]) -> None:
    response = anonymous(app).get("/api/demo-users")
    assert response.status_code == 200
    users = response.json()["data"]
    for user in users:
        assert set(user) == {"userId", "displayName", "role", "merchantId"}
    assert trade_names and not [n for n in trade_names if n and n in response.text]


def test_ac16_sample_the_list_carries_no_trade_name(sample_app: FastAPI) -> None:
    check_no_trade_name(sample_app, sample_trade_names())


def test_ac16_mini_the_list_carries_no_trade_name(mini_app: FastAPI) -> None:
    check_no_trade_name(mini_app, {r["trade_name"] for r in merchants_file(MINI_ROOT)})


def test_ac16_org_no_trade_name_of_the_40_merchants_is_in_the_body(
    engine_app: FastAPI, data_root: Path
) -> None:
    names = {r["trade_name"] for r in merchants_file(data_root)}
    assert len(merchants_file(data_root)) == 40
    check_no_trade_name(engine_app, names)


# --- AC-17: display names ---------------------------------------------------------------------


def test_ac17_sample_display_names(sample_app: FastAPI) -> None:
    assert {u["userId"]: u["displayName"] for u in demo_users(sample_app)} == SAMPLE_NAMES


def test_ac17_mini_display_names(mini_app: FastAPI) -> None:
    names = {u["userId"]: u["displayName"] for u in demo_users(mini_app)}
    assert {k: v for k, v in names.items() if k in MINI_NAMES} == MINI_NAMES
    assert names[user_of(mini_app, "BANK_STAFF")["userId"]] == "Bank staff"


def test_ac17_org_display_names(engine_app: FastAPI) -> None:
    assert user_of(engine_app, "MERCHANT_OWNER", "MCH-018")["displayName"] == "Owner MCH-018"
    assert (
        user_of(engine_app, "MERCHANT_ACCOUNTANT", "MCH-018")["displayName"] == "Accountant MCH-018"
    )
    assert (
        user_of(engine_app, "SECOND_APPROVER", "MCH-030")["displayName"]
        == "Second approver MCH-030"
    )


def test_ac17_the_session_carries_the_same_name(mini_app: FastAPI, sample_app: FastAPI) -> None:
    for app, user_id, name in (
        (mini_app, "DEMO-ACCOUNTANT-MCH-B", "Accountant MCH-B"),
        (sample_app, sd.USER_COMPANY_OWNER, "Owner DEMO-SHOP-A"),
    ):
        client = anonymous(app)
        assert client.post("/api/session", json={"userId": user_id}).json()["displayName"] == name
        assert client.get("/api/session").json()["displayName"] == name


def test_ac17_the_role_labels_are_the_only_names(mini_app: FastAPI) -> None:
    for user in demo_users(mini_app):
        merchant = user["merchantId"]
        label = (
            user["displayName"].removesuffix(f" {merchant}") if merchant else user["displayName"]
        )
        assert label in {"Owner", "Accountant", "Second approver", "Bank staff"}


# --- AC-18, AC-19: who is in the list ------------------------------------------------------------


def test_ac18_mini_seven_users(mini_app: FastAPI) -> None:
    users = demo_users(mini_app)
    assert len(users) == 7  # 3 owners + 2 accountants + 1 second approver + the bank user
    pairs = sorted((u["role"], u["merchantId"]) for u in users if u["merchantId"])
    assert pairs == [
        ("MERCHANT_ACCOUNTANT", MINI_B),
        ("MERCHANT_ACCOUNTANT", MINI_C),
        ("MERCHANT_OWNER", MINI_A),
        ("MERCHANT_OWNER", MINI_B),
        ("MERCHANT_OWNER", MINI_C),
        ("SECOND_APPROVER", MINI_A),
    ]
    assert [u["role"] for u in users].count("BANK_STAFF") == 1


def test_ac18_org_81_users(engine_app: FastAPI, data_root: Path) -> None:
    users = demo_users(engine_app)
    merchants = merchants_file(data_root)
    assert len(users) == 81  # 40 merchants x 2 + the bank user
    for row in merchants:
        second = "MERCHANT_ACCOUNTANT" if row["business_type"] == "company" else "SECOND_APPROVER"
        roles = sorted(u["role"] for u in users if u["merchantId"] == row["merchant_id"])
        assert roles == sorted(["MERCHANT_OWNER", second]), row["merchant_id"]


def test_ac19_ids_are_built_from_role_and_merchant_and_survive_a_restart(
    mini_app: FastAPI, mini_db: Path
) -> None:
    first = {u["userId"] for u in demo_users(mini_app)}
    assert set(MINI_NAMES) <= first
    assert len(first) == 7
    again = {u["userId"] for u in demo_users(build_app(MINI_ROOT, mini_db))}
    assert again == first


# --- AC-20, AC-21: sign-in --------------------------------------------------------------------


def test_ac20_mini_sign_in_session_and_sign_out(mini_app: FastAPI) -> None:
    client = anonymous(mini_app)
    assert_error(client.get("/api/session"), 401, "NOT_SIGNED_IN")
    assert_error(client.post("/api/session", json={"userId": "NO-SUCH"}), 404, "NOT_FOUND")
    response = client.post("/api/session", json={"userId": "DEMO-OWNER-MCH-A"})
    assert response.status_code == 200 and "mra_session" in response.headers["set-cookie"]
    assert client.get("/api/session").json()["merchantId"] == MINI_A
    assert client.delete("/api/session").status_code == 204
    assert_error(client.get("/api/session"), 401, "NOT_SIGNED_IN")


@pytest.mark.parametrize("merchant", [MINI_A, MINI_B, MINI_C])
def test_ac21_mini_a_merchant_user_sees_its_own_merchant_with_the_packages_identity(
    mini_app: FastAPI, merchant: str
) -> None:
    row = next(r for r in merchants_file(MINI_ROOT) if r["merchant_id"] == merchant)
    listed = client_of(mini_app, "MERCHANT_OWNER", merchant).get("/api/merchants").json()["data"]
    assert len(listed) == 1
    got = listed[0]
    assert got["merchantId"] == merchant
    assert got["tradeName"] == row["trade_name"]
    assert got["businessType"] == row["business_type"].upper()
    assert got["channels"] == row["channels"].split("|")


def test_ac21_org_a_merchant_user_sees_its_own_merchant_only(
    engine_app: FastAPI, data_root: Path
) -> None:
    row = next(r for r in merchants_file(data_root) if r["merchant_id"] == "MCH-018")
    listed = client_of(engine_app, "MERCHANT_OWNER", "MCH-018").get("/api/merchants").json()["data"]
    assert [m["merchantId"] for m in listed] == ["MCH-018"]
    assert listed[0]["tradeName"] == row["trade_name"]


def test_ac149_two_users_of_one_role_in_one_merchant_get_the_user_id_in_their_name() -> None:
    from mra.api.engine import name_users
    from mra.api.schemas import UserRole

    named = name_users(
        [
            ("U1", UserRole.MERCHANT_OWNER, "MCH-X"),
            ("U2", UserRole.MERCHANT_ACCOUNTANT, "MCH-X"),
            ("U3", UserRole.MERCHANT_ACCOUNTANT, "MCH-X"),
            ("U4", UserRole.MERCHANT_ACCOUNTANT, "MCH-Y"),
            ("U5", UserRole.BANK_STAFF, None),
        ]
    )

    assert [u.display_name for u in named] == [
        "Owner MCH-X",
        "Accountant MCH-X (U2)",
        "Accountant MCH-X (U3)",
        "Accountant MCH-Y",  # a role shared with another merchant's user is not shared here
        "Bank staff",
    ]
    assert [(u.user_id, u.role, u.merchant_id) for u in named] == [
        ("U1", UserRole.MERCHANT_OWNER, "MCH-X"),
        ("U2", UserRole.MERCHANT_ACCOUNTANT, "MCH-X"),
        ("U3", UserRole.MERCHANT_ACCOUNTANT, "MCH-X"),
        ("U4", UserRole.MERCHANT_ACCOUNTANT, "MCH-Y"),
        ("U5", UserRole.BANK_STAFF, None),
    ]
    assert len({u.display_name for u in named}) == len(named)


def test_ac122_sample_users_sign_in_as_before(sample_app: FastAPI) -> None:
    client = signed_in(sample_app, sd.USER_BANK_STAFF)
    assert client.get("/api/session").json()["displayName"] == "Bank staff"
