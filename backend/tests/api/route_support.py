"""Helpers shared by the tests of the routes behind the rule engine, the action policy and the
workflow store: building an app on a data set with its own database, finding a demo user by role
and merchant, reading the database without writing to it, and the answers that must never appear.

Rules every test of these routes keeps:

- An app on a data folder is always built with its own `db_path` under the test's scratch folder,
  never through the environment (`mini_app`, `org_app` and `build_app` below).
- A figure asserted in a test is a literal worked out from the mini data set's README or from the
  criterion it checks, never computed by the code under test.
- Nothing printed or asserted carries personal data of the organisers' package: ids, codes and
  counts only.
"""

import functools
import sqlite3
from pathlib import Path
from typing import Any

from fastapi import FastAPI
from fastapi.testclient import TestClient
from httpx2 import Response

from tests.api.support import (
    Json,
    all_pages,
    anonymous,
    assert_error,
    demo_users,
    items,
    sample_responses,
    signed_in,
)

__all__ = [
    "MINI_A",
    "MINI_B",
    "MINI_C",
    "MINI_ROOT",
    "NOT_AVAILABLE_MESSAGE",
    "ROLES",
    "all_pages",
    "anonymous",
    "assess_run",
    "assert_error",
    "assert_not_available",
    "bank_client",
    "build_app",
    "client_of",
    "db_rows",
    "db_state",
    "demo_users",
    "meta_of",
    "sample_markers",
    "signed_in",
    "user_of",
]

MINI_ROOT = Path(__file__).resolve().parents[1] / "fixtures" / "mini"

# The mini data set's merchants (its README): A a household business, B and C companies.
MINI_A = "MCH-A"
MINI_B = "MCH-B"
MINI_C = "MCH-C"

OWNER = "MERCHANT_OWNER"
ACCOUNTANT = "MERCHANT_ACCOUNTANT"
SECOND = "SECOND_APPROVER"
BANK = "BANK_STAFF"
ROLES = (OWNER, ACCOUNTANT, SECOND, BANK)

NOT_AVAILABLE_MESSAGE = "This version does not compute this from the merchant's data yet."


def build_app(data_root: Path, db_path: Path) -> FastAPI:
    """An ENGINE app on a data folder with its own workflow database (never the environment's)."""
    from mra.api.app import create_app

    return create_app(data_root, db_path=db_path)


# --- Users ------------------------------------------------------------------------------------


def user_of(app: FastAPI, role: str, merchant_id: str | None = None) -> Json:
    """The demo user with this role (and this merchant, for a merchant user), from the list the
    app answers without signing in."""
    found = [
        u
        for u in demo_users(app)
        if u["role"] == role and (merchant_id is None or u["merchantId"] == merchant_id)
    ]
    assert found, f"no demo user with role {role} for {merchant_id}"
    assert len(found) == 1 or merchant_id is None, f"several demo users: {role} {merchant_id}"
    user: Json = found[0]
    return user


def client_of(app: FastAPI, role: str, merchant_id: str | None = None) -> TestClient:
    """A client signed in as the user with this role and merchant."""
    return signed_in(app, user_of(app, role, merchant_id)["userId"])


def bank_client(app: FastAPI) -> TestClient:
    """A client signed in as the one bank user."""
    return client_of(app, BANK)


def meta_of(app: FastAPI) -> Json:
    """The body of `GET /api/meta` (open: no sign-in)."""
    response = anonymous(app).get("/api/meta")
    assert response.status_code == 200
    body: Json = response.json()
    return body


# --- The database, read without writing -------------------------------------------------------


def db_state(db_path: Path) -> tuple[int, str | None]:
    """(number of audit events, head as `<sequence>:<hash>`) of a workflow database file; (0, None)
    when there is no file or no event. Read-only: the file is opened with `mode=ro`."""
    from mra.workflow import verify_file

    if not db_path.is_file():
        return (0, None)
    report = verify_file(db_path)
    assert report.ok, f"the audit chain does not verify: {report.reason}"
    head = report.head
    return (report.events_checked, None if head is None else f"{head.sequence}:{head.hash}")


def db_rows(db_path: Path) -> dict[str, list[tuple[Any, ...]]]:
    """Every row of every table of the workflow database, by table, in a fixed order, for
    "nothing changed" comparisons; {} when there is no file. Read-only (`mode=ro`)."""
    if not db_path.is_file():
        return {}
    conn = sqlite3.connect(db_path.resolve().as_uri() + "?mode=ro", uri=True)
    try:
        names = [
            r[0]
            for r in conn.execute(
                "SELECT name FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%'"
                " ORDER BY name"
            )
        ]
        return {n: sorted(conn.execute(f'SELECT * FROM "{n}"').fetchall(), key=repr) for n in names}
    finally:
        conn.close()


# --- The command line's own assessment, the oracle for what the routes answer -------------------


@functools.cache
def assess_run(data_root: Path) -> tuple[str, dict[str, dict[str, str]]]:
    """Run `mra assess --out` on a package once per process: (the run id it prints, its rows by
    order id with the columns of the file: merchant_id, primary_code, difference_type,
    exposure_vnd, labels, ...). The command is the independent source of what the orders routes
    must say."""
    import contextlib
    import csv
    import io
    import re
    import tempfile

    from mra.cli import main

    out = Path(tempfile.mkdtemp(prefix="assess-")) / "assess.csv"
    printed = io.StringIO()
    with contextlib.redirect_stdout(printed):
        code = main(["assess", "--data", str(data_root), "--out", str(out)])
    assert code == 0, "mra assess failed"
    match = re.match(r"Run ([0-9a-f]{16}): ", printed.getvalue())
    assert match, "mra assess did not print its run id"
    with out.open(encoding="utf-8", newline="") as handle:
        rows = {r["order_id"]: r for r in csv.DictReader(handle)}
    return match.group(1), rows


# --- Answers --------------------------------------------------------------------------------


def assert_not_available(response: Response) -> None:
    """`501 NOT_AVAILABLE_YET` in the one error shape, with `details` null and the approved
    message."""
    assert_error(response, 501, "NOT_AVAILABLE_YET")
    error = response.json()["error"]
    assert error["details"] is None
    assert error["message"] == NOT_AVAILABLE_MESSAGE


@functools.cache
def sample_markers() -> frozenset[str]:
    """Every identifier of the sample module (order, finding, proposal, investigation, merchant,
    payment and user ids) and every constant string it names; none may be served for a real
    merchant in ENGINE mode."""
    from mra.api import sample_data
    from mra.api.app import create_app

    id_keys = ("orderId", "merchantId", "findingId", "proposalId", "investigationId", "paymentId")
    markers = {
        value
        for name, value in vars(sample_data).items()
        if name.isupper() and isinstance(value, str) and len(value) >= 4
    }
    for _, body in sample_responses(create_app(None)):
        for key, value in items(body):
            if key in id_keys and isinstance(value, str) and len(value) >= 4:
                markers.add(value)
    assert len(markers) >= 10, "the walk of the sample found too few ids"
    return frozenset(markers)
