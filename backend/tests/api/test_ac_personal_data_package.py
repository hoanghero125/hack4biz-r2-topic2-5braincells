"""AC-107: no answer of any merchant route, before and after the writes, holds a clear value of a
personal or free-text column of the data package (engine mode over the mini data set).

The columns are listed by hand from the project rules ("Tenants and personal data": names, phone,
account numbers, addresses, notes, descriptions, memos). A value is looked for only when it is at
least 8 characters long and is not one plain word: shorter ones (a provider code such as a
four-letter wallet name) and single words (a bank line's kind, which is also a cause code's name)
are too common to say anything. The mini package keeps most of these cells empty; what it does
hold is neutral invented text, which is enough to catch a field that copies a cell through.
"""

import csv
from pathlib import Path

from fastapi import FastAPI
from fastapi.testclient import TestClient

from tests.api.proposal_support import MINI_ROOT, run_create
from tests.api.support import Json, demo_users, signed_in

SENSITIVE_COLUMNS: dict[str, tuple[str, ...]] = {
    "bank_accounts.csv": ("account_no", "account_name"),
    "bank_statement.csv": ("account_no", "counterparty", "description"),
    "cash_drawer_daily.csv": ("note",),
    "gl_journal.csv": ("memo",),
    "merchants.csv": (
        "legal_name",
        "mst",
        "address",
        "bank_account_no",
        "bank_account_name",
        "contact_email",
    ),
    "payments.csv": ("payer_name", "description"),
    "refunds.csv": ("reason_text",),
    "sales_orders.csv": ("customer_name", "customer_phone_masked", "note"),
    "settlement_lines.csv": ("description",),
    "settlements.csv": ("bank_account_no",),
}
MIN_LENGTH = 8


def sensitive_values(root: Path) -> set[str]:
    found: set[str] = set()
    for name, columns in SENSITIVE_COLUMNS.items():
        with (root / "data" / name).open(encoding="utf-8-sig", newline="") as handle:
            for row in csv.DictReader(handle):
                for column in columns:
                    value = (row.get(column) or "").strip()
                    if len(value) >= MIN_LENGTH and not value.isalpha():
                        found.add(value)
    return found


class Walk:
    """Every answer a walk through the merchant routes got, as text."""

    def __init__(self) -> None:
        self.texts: list[str] = []
        self.writes = 0

    def get(self, client: TestClient, url: str, **params: str | int) -> Json:
        response = client.get(url, params=params)
        self.texts.append(response.text)
        body: Json = response.json() if response.status_code == 200 else {}
        return body

    def pages(self, client: TestClient, url: str) -> list[Json]:
        items: list[Json] = []
        page = 1
        while True:
            body = self.get(client, url, page=page, pageSize=100)
            items += body.get("data", [])
            if not body or page >= body["pagination"]["totalPages"]:
                return items
            page += 1

    def post(self, client: TestClient, url: str, body: Json, ok: int) -> None:
        response = client.post(url, json=body)
        self.texts.append(response.text)
        self.writes += response.status_code == ok

    def walk_merchant(self, app: FastAPI, users: list[Json], merchant: str) -> None:
        by_role = {u["role"]: u["userId"] for u in users if u["merchantId"] == merchant}
        owner = signed_in(app, by_role["MERCHANT_OWNER"])
        base = f"/api/merchants/{merchant}"
        grant = {
            "purpose": "BANK_ADVISORY",
            "decision": "GRANT",
            "textVersion": "bank-advisory-2026-12-18-v2-vi",
        }
        self.post(owner, f"{base}/consents", grant, 201)
        for order in self.pages(owner, f"{base}/orders"):
            self.get(owner, f"{base}/orders/{order['orderId']}")
        for finding in self.pages(owner, f"{base}/findings"):
            if finding["state"] == "AWAITING_DETERMINATION":
                answer = {"answer": "ACCEPT_RULES", "note": "checked"}
                self.post(
                    owner, f"{base}/findings/{finding['findingId']}/determinations", answer, 201
                )
        for proposal in self.pages(owner, f"{base}/proposals"):
            pid = proposal["proposalId"]
            self.get(owner, f"{base}/proposals/{pid}")
            if proposal["state"] == "PROPOSED":
                approve = {"decision": "APPROVE", "note": "ok"}
                self.post(owner, f"{base}/proposals/{pid}/approvals", approve, 201)
                if "SECOND_APPROVER" in by_role:
                    second = signed_in(app, by_role["SECOND_APPROVER"])
                    self.post(second, f"{base}/proposals/{pid}/approvals", approve, 201)
            self.post(owner, f"{base}/proposals/{pid}/export", {}, 200)
        for part in ("overview", "measures", "recommendation", "consents"):
            self.get(owner, f"{base}/{part}")
        self.get(owner, f"{base}/measures", groupBy="PROVIDER")
        for part in ("orders", "findings", "proposals", "audit-events"):
            self.pages(owner, f"{base}/{part}")
        bank = [u["userId"] for u in users if u["role"] == "BANK_STAFF"]
        if bank:
            staff = signed_in(app, bank[0])
            self.get(staff, "/api/merchants")
            self.get(staff, f"/api/bank/merchants/{merchant}/summary")


def test_ac107_no_answer_before_or_after_the_writes_holds_a_value_of_a_personal_column(
    mini_app: FastAPI, mini_db: Path
) -> None:
    forbidden = sensitive_values(MINI_ROOT)
    assert len(forbidden) >= 6, "the package has no personal value to look for"
    users = demo_users(mini_app)
    walk = Walk()
    for merchant in sorted({u["merchantId"] for u in users if u["merchantId"]}):
        walk.walk_merchant(mini_app, users, merchant)  # before the command: nothing stored
    assert run_create(MINI_ROOT, mini_db).code == 0
    for merchant in sorted({u["merchantId"] for u in users if u["merchantId"]}):
        walk.walk_merchant(mini_app, users, merchant)  # after it, with the writes of the walk
    blob = "\n".join(walk.texts)

    assert len(walk.texts) > 200 and walk.writes > 10
    assert sorted(v for v in forbidden if v in blob) == []
