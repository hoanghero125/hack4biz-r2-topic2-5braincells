"""The seam between the routes and the workflow store: reads and starts write nothing, a database
that cannot be used stops the start, and no test touches a developer's database (AC-48, AC-49,
AC-97, AC-154 to AC-156, AC-176)."""

import ast
import inspect
import sqlite3
import stat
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
    bank_client,
    build_app,
    client_of,
    db_rows,
    db_state,
    user_of,
)
from tests.api.support import all_pages, signed_in

API_TESTS = Path(__file__).resolve().parent
SRC_API = Path(__file__).resolve().parents[2] / "src" / "mra" / "api"
GRANT = {
    "purpose": "BANK_ADVISORY",
    "decision": "GRANT",
    "textVersion": "bank-advisory-2026-12-18-v2-vi",
}


def read_everything(app: FastAPI, merchant: str, role: str) -> None:
    """Every GET route a user may call on a merchant, whatever it answers."""
    client = client_of(app, role, merchant)
    base = f"/api/merchants/{merchant}"
    for tail in (
        "overview",
        "orders",
        "findings",
        "proposals",
        "measures",
        "recommendation",
        "consents",
        "audit-events",
        "investigations/X",
    ):
        client.get(f"{base}/{tail}")
    client.get("/api/merchants")
    client.get("/api/reference/root-causes")
    client.get("/api/reference/rules")
    for order in all_pages(client, f"{base}/orders")[:5]:
        client.get(f"{base}/orders/{order['orderId']}")


# --- AC-48: a GET writes nothing -----------------------------------------------------------------


def test_ac48_reads_leave_every_row_unchanged(mini_app: FastAPI, mini_db: Path) -> None:
    owner = client_of(mini_app, "MERCHANT_OWNER", MINI_A)
    assert owner.post(f"/api/merchants/{MINI_A}/consents", json=GRANT).status_code == 201
    before = (db_state(mini_db), db_rows(mini_db))
    for merchant, role in (
        (MINI_A, "MERCHANT_OWNER"),
        (MINI_A, "SECOND_APPROVER"),
        (MINI_B, "MERCHANT_ACCOUNTANT"),
    ):
        read_everything(mini_app, merchant, role)
    bank = bank_client(mini_app)
    bank.get("/api/merchants")
    bank.get(f"/api/bank/merchants/{MINI_A}/summary")
    assert (db_state(mini_db), db_rows(mini_db)) == before


def test_ac48_sample_reads_open_no_database(sample_app: FastAPI, tmp_path: Path) -> None:
    owner = signed_in(sample_app, sd.USER_COMPANY_OWNER)
    for tail in ("overview", "orders", "findings", "proposals", "consents", "audit-events"):
        assert owner.get(f"/api/merchants/{sd.MERCHANT_COMPANY}/{tail}").status_code == 200
    assert list(tmp_path.iterdir()) == []


# --- AC-49, AC-155: a start writes nothing; the first request creates an empty database ----------


def test_ac49_starting_in_engine_mode_creates_no_file_and_no_folder(tmp_path: Path) -> None:
    path = tmp_path / "var" / "workflow.sqlite3"
    app = build_app(MINI_ROOT, path)
    anonymous(app).get("/api/meta")
    anonymous(app).get("/api/demo-users")
    assert not path.parent.exists()


def test_ac49_starting_on_an_existing_database_changes_nothing(
    mini_app: FastAPI, mini_db: Path
) -> None:
    client_of(mini_app, "MERCHANT_OWNER", MINI_A).post(
        f"/api/merchants/{MINI_A}/consents", json=GRANT
    )
    before = (db_state(mini_db), db_rows(mini_db), mini_db.read_bytes())
    for _ in range(2):
        build_app(MINI_ROOT, mini_db)
    assert (db_state(mini_db), db_rows(mini_db), mini_db.read_bytes()) == before


def test_ac49_sample_mode_opens_no_database_even_when_given_a_path(tmp_path: Path) -> None:
    from mra.api.app import create_app

    path = tmp_path / "var" / "workflow.sqlite3"
    app = create_app(None, db_path=path)
    signed_in(app, sd.USER_COMPANY_OWNER).get(f"/api/merchants/{sd.MERCHANT_COMPANY}/consents")
    assert list(tmp_path.iterdir()) == []


def test_ac155_the_first_request_that_opens_the_store_creates_it_empty(tmp_path: Path) -> None:
    path = tmp_path / "var" / "workflow.sqlite3"
    app = build_app(MINI_ROOT, path)
    owner = client_of(app, "MERCHANT_OWNER", MINI_A)
    response = owner.get(f"/api/merchants/{MINI_A}/consents")
    assert response.status_code == 200
    assert {c["status"] for c in response.json()["data"]} == {"NOT_ASKED"}
    assert owner.get(f"/api/merchants/{MINI_A}/audit-events").json()["data"] == []
    assert stat.S_IMODE(path.parent.stat().st_mode) == 0o700
    assert stat.S_IMODE(path.stat().st_mode) == 0o600
    assert db_state(path) == (0, None)
    assert all(rows == [] for rows in db_rows(path).values())
    assert db_rows(path), "the schema exists"


# --- AC-154: a database that cannot be used stops the start ------------------------------------


def corrupt_database(app: FastAPI, path: Path) -> None:
    client_of(app, "MERCHANT_OWNER", MINI_A).post(f"/api/merchants/{MINI_A}/consents", json=GRANT)
    assert path.is_file()


def test_ac154_a_file_that_is_not_a_workflow_database_stops_the_start(tmp_path: Path) -> None:
    from mra.workflow import NotAWorkflowDatabase

    path = tmp_path / "workflow.sqlite3"
    path.write_bytes(b"this is not a database, only text\n" * 20)
    before = path.read_bytes()
    with pytest.raises(NotAWorkflowDatabase):
        build_app(MINI_ROOT, path)
    assert path.read_bytes() == before


def test_ac154_an_altered_event_stops_the_start_and_names_its_sequence(
    mini_app: FastAPI, mini_db: Path
) -> None:
    from mra.workflow import NotAWorkflowDatabase

    corrupt_database(mini_app, mini_db)
    conn = sqlite3.connect(mini_db)
    for (name,) in conn.execute("SELECT name FROM sqlite_master WHERE type = 'trigger'").fetchall():
        conn.execute(f'DROP TRIGGER "{name}"')
    conn.execute("UPDATE audit_events SET actor_id = 'someone-else' WHERE sequence = 1")
    conn.commit()
    conn.close()
    before = mini_db.read_bytes()
    with pytest.raises(NotAWorkflowDatabase) as raised:
        build_app(MINI_ROOT, mini_db)
    message = str(raised.value)
    assert message.startswith("audit chain broken at sequence 1: ")
    assert "someone-else" not in message and str(mini_db) not in message
    assert mini_db.read_bytes() == before


def test_ac154_a_dropped_trigger_stops_the_start_without_a_sequence(
    mini_app: FastAPI, mini_db: Path
) -> None:
    from mra.workflow import NotAWorkflowDatabase

    corrupt_database(mini_app, mini_db)
    conn = sqlite3.connect(mini_db)
    name = conn.execute("SELECT name FROM sqlite_master WHERE type = 'trigger'").fetchone()[0]
    conn.execute(f'DROP TRIGGER "{name}"')
    conn.commit()
    conn.close()
    with pytest.raises(NotAWorkflowDatabase) as raised:
        build_app(MINI_ROOT, mini_db)
    message = str(raised.value)
    assert message.startswith("audit chain broken: ")
    assert "sequence" not in message.split(":", 1)[0]
    assert str(mini_db) not in message and "CREATE" not in message and "SELECT" not in message


# --- AC-97: one merchant never reaches another on any route ------------------------------------


MERCHANT_ROUTES = [
    ("get", "overview", None),
    ("get", "orders", None),
    ("get", "orders/ORD-0027", None),
    ("get", "orders/NO-SUCH", None),
    ("get", "findings", None),
    ("get", "investigations/X", None),
    ("get", "proposals", None),
    ("get", "proposals/X", None),
    ("get", "measures", None),
    ("get", "recommendation", None),
    ("get", "consents", None),
    ("get", "audit-events", None),
    ("post", "findings/X/determinations", {"answer": "DEFER", "note": "n"}),
    ("post", "proposals/X/approvals", {"decision": "APPROVE"}),
    ("post", "proposals/X/export", None),
    ("post", "recommendation/regenerate", None),
    ("post", "consents", GRANT),
]


@pytest.mark.parametrize(("method", "tail", "payload"), MERCHANT_ROUTES)
def test_ac97_mini_a_user_of_another_merchant_gets_403_and_nothing_changes(
    mini_app: FastAPI, mini_db: Path, method: str, tail: str, payload: dict[str, str] | None
) -> None:
    intruder = client_of(mini_app, "MERCHANT_OWNER", MINI_C)
    before = (db_state(mini_db), db_rows(mini_db))
    response = intruder.request(method, f"/api/merchants/{MINI_B}/{tail}", json=payload)
    assert_error(response, 403, "FORBIDDEN_MERCHANT")
    assert (db_state(mini_db), db_rows(mini_db)) == before


def test_ac97_a_user_of_a_merchant_that_does_not_exist_is_refused_too(mini_app: FastAPI) -> None:
    owner = client_of(mini_app, "MERCHANT_OWNER", MINI_A)
    assert_error(owner.get("/api/merchants/NO-SUCH/orders"), 403, "FORBIDDEN_MERCHANT")


def test_ac97_the_other_merchants_user_is_still_the_other_merchants(mini_app: FastAPI) -> None:
    user = user_of(mini_app, "MERCHANT_OWNER", MINI_B)
    assert user["merchantId"] == MINI_B


# --- AC-156: no test uses a developer's database --------------------------------------------------


def create_app_calls_without_a_database(source: str) -> list[int]:
    """Line numbers of calls of `create_app` on a data folder that pass no `db_path`."""
    lines: list[int] = []
    for node in ast.walk(ast.parse(source)):
        if not isinstance(node, ast.Call):
            continue
        name = node.func.id if isinstance(node.func, ast.Name) else getattr(node.func, "attr", "")
        if name != "create_app" or not node.args:
            continue
        first = node.args[0]
        if isinstance(first, ast.Constant) and first.value is None:
            continue
        if not any(k.arg == "db_path" for k in node.keywords):
            lines.append(node.lineno)
    return lines


def test_ac156_the_scan_finds_a_call_without_a_database() -> None:
    assert create_app_calls_without_a_database("create_app(root)\n") == [1]
    assert create_app_calls_without_a_database("create_app(root, db_path=p)\n") == []
    assert create_app_calls_without_a_database("create_app(None)\n") == []


def test_ac156_every_create_app_on_a_data_folder_in_the_api_tests_passes_db_path() -> None:
    offenders = {
        f"{path.name}:{line}"
        for path in sorted(API_TESTS.glob("*.py"))
        for line in create_app_calls_without_a_database(path.read_text(encoding="utf-8"))
    }
    assert offenders == set()


# --- AC-176: every store call in the API passes the merchant of the context -----------------------


def store_methods_with_a_merchant() -> set[str]:
    from mra.workflow import WorkflowStore

    names = set()
    for name, member in inspect.getmembers(WorkflowStore, inspect.isfunction):
        if name.startswith("_"):
            continue
        params = [p for p in inspect.signature(member).parameters if p != "self"]
        if params and params[0] == "merchant_id":
            names.add(name)
    return names


def store_calls_with_another_merchant(source: str, methods: set[str]) -> list[int]:
    lines: list[int] = []
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
            if node.func.attr not in methods:
                continue
            first = (
                node.args[0]
                if node.args
                else next((k.value for k in node.keywords if k.arg == "merchant_id"), None)
            )
            ok = (
                isinstance(first, ast.Attribute)
                and first.attr == "merchant_id"
                and isinstance(first.value, ast.Name)
                and first.value.id == "ctx"
            )
            if not ok:
                lines.append(node.lineno)
    return lines


def test_ac176_the_scan_knows_the_stores_merchant_methods_and_finds_a_stray_call() -> None:
    methods = store_methods_with_a_merchant()
    assert {"list_consents", "record_consent", "audit_events", "list_proposals"} <= methods
    assert store_calls_with_another_merchant("store.list_consents(other)\n", methods) == [1]
    assert (
        store_calls_with_another_merchant("store.list_consents(ctx.merchant_id)\n", methods) == []
    )


def test_ac176_every_store_call_in_mra_api_passes_the_contexts_merchant() -> None:
    methods = store_methods_with_a_merchant()
    offenders = {
        f"{path.name}:{line}"
        for path in sorted(SRC_API.glob("*.py"))
        if path.name != "deps.py"  # the bank's loop over merchants lives there
        for line in store_calls_with_another_merchant(path.read_text(encoding="utf-8"), methods)
    }
    assert offenders == set()
