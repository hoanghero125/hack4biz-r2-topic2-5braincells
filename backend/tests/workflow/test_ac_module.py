"""AC-1: the module, its database file, its schema, and the import boundaries."""

import ast
import os
import shutil
import sqlite3
import stat
import subprocess
import sys
from pathlib import Path

import pytest

import mra.workflow as workflow
from mra.workflow import (
    ConsentDecision,
    ConsentPurpose,
    NotAWorkflowDatabase,
    WorkflowStore,
    default_db_path,
)
from tests.workflow.conftest import Env
from tests.workflow.support import (
    MERCHANT_A,
    OWNER_A,
    SYSTEM,
    count_rows,
    new_proposal,
)

SRC = Path(workflow.__file__).resolve().parent.parent
WORKFLOW_DIR = SRC / "workflow"
CORE_DIR = SRC / "core"


def imported_modules(path: Path) -> set[str]:
    """Every absolute dotted module a source file imports (`from mra import x` gives `mra.x`)."""
    tree = ast.parse(path.read_text(encoding="utf-8"))
    found: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            found.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
            found.add(node.module)
            found.update(f"{node.module}.{alias.name}" for alias in node.names)
    return found


def test_ac1_package_exports_the_public_names() -> None:
    for name in workflow.__all__:
        assert hasattr(workflow, name), name
    assert callable(workflow.WorkflowStore)


# --- the default path ---------------------------------------------------------------------------


def test_ac1_default_db_path_honours_mra_db_path(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setenv("MRA_DB_PATH", str(tmp_path / "elsewhere.sqlite3"))
    assert default_db_path() == tmp_path / "elsewhere.sqlite3"


def test_ac1_default_db_path_is_var_mra_sqlite3_when_unset(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("MRA_DB_PATH", raising=False)
    assert default_db_path() == Path("var/mra.sqlite3")


def test_ac1_default_db_path_ignores_an_empty_value(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("MRA_DB_PATH", "")
    assert default_db_path() == Path("var/mra.sqlite3")


def test_ac1_store_without_a_path_uses_mra_db_path(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    target = tmp_path / "from-env.sqlite3"
    monkeypatch.setenv("MRA_DB_PATH", str(target))
    with WorkflowStore() as store:
        store.create_proposal(MERCHANT_A, new_proposal(), SYSTEM)
    assert target.is_file()


def test_ac1_store_without_a_path_or_variable_creates_var_in_the_working_folder(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.delenv("MRA_DB_PATH", raising=False)
    monkeypatch.chdir(tmp_path)
    with WorkflowStore():
        pass
    assert (tmp_path / "var" / "mra.sqlite3").is_file()


def test_ac1_store_creates_the_missing_parent_folder(tmp_path: Path) -> None:
    target = tmp_path / "a" / "b" / "mra.sqlite3"
    with WorkflowStore(target):
        pass
    assert target.is_file()


# --- schema -------------------------------------------------------------------------------------


def test_ac1_schema_creation_twice_changes_nothing(env: Env) -> None:
    first = env.store()
    created = first.create_proposal(MERCHANT_A, new_proposal(), SYSTEM)
    events = first.audit_events(MERCHANT_A)
    first.close()

    second = env.store()
    third = env.store()  # opened while the second is still open
    assert second.get_proposal(MERCHANT_A, created.proposal_id) == created
    assert third.audit_events(MERCHANT_A) == events
    assert count_rows(env.path, "audit_events") == len(events)


def test_ac1_data_survives_close_and_reopen(env: Env) -> None:
    store = env.store()
    store.record_consent(
        MERCHANT_A, ConsentPurpose.BANK_ADVISORY, ConsentDecision.GRANT, "v1", OWNER_A
    )
    store.close()
    reopened = env.store()
    assert reopened.has_active_consent(MERCHANT_A, ConsentPurpose.BANK_ADVISORY)
    assert reopened.verify_chain().ok


def test_ac1_foreign_keys_are_on_for_the_connection(
    env: Env, monkeypatch: pytest.MonkeyPatch
) -> None:
    opened: list[sqlite3.Connection] = []
    real_connect = sqlite3.connect

    def spy(*args: object, **kwargs: object) -> sqlite3.Connection:
        conn: sqlite3.Connection = real_connect(*args, **kwargs)  # type: ignore[call-overload]
        opened.append(conn)
        return conn

    monkeypatch.setattr(sqlite3, "connect", spy)
    env.store()
    assert opened, "the store opened no sqlite3 connection through sqlite3.connect"
    for conn in opened:
        assert conn.execute("PRAGMA foreign_keys").fetchone() == (1,)


def test_ac1_approvals_reference_their_proposal(env: Env) -> None:
    env.store()
    conn = sqlite3.connect(env.path)
    try:
        keys = conn.execute("PRAGMA foreign_key_list(approvals)").fetchall()
    finally:
        conn.close()
    assert any(row[2] == "proposals" or "proposal" in str(row[2]) for row in keys)


# --- import boundaries --------------------------------------------------------------------------


def test_ac1_workflow_does_not_import_the_api() -> None:
    offenders = {
        f"{path.name}: {module}"
        for path in WORKFLOW_DIR.rglob("*.py")
        for module in imported_modules(path)
        if module == "mra.api" or module.startswith("mra.api.")
    }
    assert not offenders


def test_ac1_workflow_imports_only_the_standard_library_and_mra() -> None:
    allowed = set(sys.stdlib_module_names) | {"mra"}
    offenders = {
        f"{path.name}: {module}"
        for path in WORKFLOW_DIR.rglob("*.py")
        for module in imported_modules(path)
        if module.split(".")[0] not in allowed
    }
    assert not offenders


def test_ac1_core_does_not_import_the_workflow() -> None:
    offenders = {
        f"{path.name}: {module}"
        for path in CORE_DIR.rglob("*.py")
        for module in imported_modules(path)
        if module == "mra.workflow" or module.startswith("mra.workflow.")
    }
    assert not offenders


# --- file and folder modes ----------------------------------------------------------------------

posix_only = pytest.mark.skipif(os.name != "posix", reason="file modes are a POSIX notion")


def mode_of(path: Path) -> int:
    return stat.S_IMODE(path.stat().st_mode)


@posix_only
def test_ac1_a_new_database_file_is_private_to_its_owner(tmp_path: Path) -> None:
    target = tmp_path / "newdir" / "mra.sqlite3"
    with WorkflowStore(target):
        pass
    assert mode_of(target) == 0o600


@posix_only
def test_ac1_a_new_database_folder_is_private_to_its_owner(tmp_path: Path) -> None:
    target = tmp_path / "newdir" / "mra.sqlite3"
    with WorkflowStore(target):
        pass
    assert mode_of(target.parent) == 0o700


@posix_only
def test_ac1_an_existing_folder_and_file_keep_their_modes(tmp_path: Path) -> None:
    folder = tmp_path / "shared"
    folder.mkdir()
    folder.chmod(0o755)
    target = folder / "mra.sqlite3"
    with WorkflowStore(target):
        pass
    target.chmod(0o640)
    with WorkflowStore(target):
        pass
    assert mode_of(folder) == 0o755
    assert mode_of(target) == 0o640


# --- the repository ignores the database wherever it is created --------------------------------


@pytest.mark.parametrize("relative", ["var/mra.sqlite3", "backend/var/mra.sqlite3"])
def test_ac1_the_database_file_is_ignored_by_git(relative: str) -> None:
    if shutil.which("git") is None:
        pytest.skip("git is not available")
    root = Path(__file__).resolve().parents[3]
    done = subprocess.run(
        ["git", "check-ignore", "-q", relative],
        cwd=root,
        capture_output=True,
        check=False,
        timeout=60,
    )
    if done.returncode not in (0, 1):
        pytest.skip("not inside a git work tree")
    assert done.returncode == 0


def test_an_existing_empty_file_is_refused_and_left_empty(tmp_path: Path) -> None:
    target = tmp_path / "mra.sqlite3"
    target.write_bytes(b"")
    with pytest.raises(NotAWorkflowDatabase, match="mra.sqlite3"):
        WorkflowStore(target)
    assert target.stat().st_size == 0


def test_a_missing_file_and_an_existing_store_still_open(tmp_path: Path) -> None:
    target = tmp_path / "mra.sqlite3"
    with WorkflowStore(target):
        pass
    assert target.stat().st_size > 0
    with WorkflowStore(target):
        pass
