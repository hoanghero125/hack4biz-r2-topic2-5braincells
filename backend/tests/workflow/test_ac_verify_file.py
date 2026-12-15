"""AC-8: `verify_file` and `mra audit verify` only read, and answer in one line for any file."""

import os
import re
import sqlite3
from collections.abc import Callable
from pathlib import Path

import pytest

from mra.cli import main
from mra.workflow import ConsentDecision, ConsentPurpose, Decision, WorkflowError
from tests.workflow.conftest import Env
from tests.workflow.support import (
    AGENT,
    MERCHANT_A,
    OWNER_A,
    count_rows,
    drop_all_triggers,
    file_digest,
    new_proposal,
    raw_connect,
    workflow_attr,
)


def populate(env: Env) -> int:
    """A closed file holding a few events; returns how many."""
    store = env.store()
    created = store.create_proposal(MERCHANT_A, new_proposal(), AGENT)
    store.decide(MERCHANT_A, created.proposal_id, OWNER_A, Decision.APPROVE)
    store.record_consent(
        MERCHANT_A, ConsentPurpose.BANK_ADVISORY, ConsentDecision.GRANT, "v1", OWNER_A
    )
    store.close()
    return count_rows(env.path, "audit_events")


def trigger_names(path: Path, table: str) -> set[str]:
    conn = raw_connect(path)
    try:
        rows = conn.execute(
            "SELECT name FROM sqlite_master WHERE type = 'trigger' AND tbl_name = ?", (table,)
        ).fetchall()
    finally:
        conn.close()
    return {r[0] for r in rows}


def drop_one_trigger(path: Path, keyword: str) -> None:
    conn = raw_connect(path)
    try:
        rows = conn.execute(
            "SELECT name, sql FROM sqlite_master "
            "WHERE type = 'trigger' AND tbl_name = 'audit_events'"
        ).fetchall()
        name = next(n for n, sql in rows if keyword in sql.upper())
        conn.execute(f'DROP TRIGGER "{name}"')
    finally:
        conn.close()


def run(capsys: pytest.CaptureFixture[str], *args: str) -> tuple[int, str]:
    code = main(["audit", "verify", *args])
    captured = capsys.readouterr()
    return code, captured.out + captured.err


# --- verify_file --------------------------------------------------------------------------------


def test_ac8_verify_file_reports_a_good_chain_and_changes_nothing(env: Env) -> None:
    total = populate(env)
    before = file_digest(env.path)
    report = workflow_attr("verify_file")(env.path)
    assert report.ok is True
    assert report.events_checked == total
    assert report.first_bad_sequence is None
    assert file_digest(env.path) == before


def test_ac8_verify_file_reports_a_changed_payload_at_its_sequence(env: Env) -> None:
    populate(env)
    drop_all_triggers(env.path)
    conn = raw_connect(env.path)
    try:
        conn.execute("UPDATE audit_events SET payload = '{\"tampered\":true}' WHERE sequence = 2")
    finally:
        conn.close()
    report = workflow_attr("verify_file")(env.path)
    assert report.ok is False
    assert report.first_bad_sequence == 2


@pytest.mark.parametrize("keyword", ["UPDATE", "DELETE"])
def test_ac8_verify_file_reports_a_missing_trigger_and_does_not_put_it_back(
    env: Env, keyword: str
) -> None:
    populate(env)
    drop_one_trigger(env.path, keyword)
    remaining = trigger_names(env.path, "audit_events")
    report = workflow_attr("verify_file")(env.path)
    assert report.ok is False
    assert report.first_bad_sequence is None
    assert report.reason
    assert trigger_names(env.path, "audit_events") == remaining


def test_ac8_the_command_reports_a_missing_trigger_without_a_sequence(
    env: Env, capsys: pytest.CaptureFixture[str]
) -> None:
    populate(env)
    drop_one_trigger(env.path, "UPDATE")
    remaining = trigger_names(env.path, "audit_events")
    code, out = run(capsys, "--db", str(env.path))
    assert code == 1
    assert re.search(r"^AUDIT CHAIN BROKEN: \S", out), out
    assert "at sequence" not in out
    assert trigger_names(env.path, "audit_events") == remaining


@pytest.mark.parametrize(
    "payload",
    ["not json", '{"a": NaN}', b"\xff\xfe\x00", "[" * 100_000 + "]" * 100_000],
    ids=["not_json", "nan", "blob", "nested_too_deep"],
)
def test_ac8_the_command_reports_an_unreadable_payload_at_its_sequence(
    env: Env, capsys: pytest.CaptureFixture[str], payload: str | bytes
) -> None:
    populate(env)
    drop_all_triggers(env.path)
    conn = raw_connect(env.path)
    try:
        conn.execute("UPDATE audit_events SET payload = ? WHERE sequence = 2", (payload,))
    finally:
        conn.close()
    report = workflow_attr("verify_file")(env.path)
    assert report.ok is False
    assert report.first_bad_sequence == 2
    code, out = run(capsys, "--db", str(env.path))
    assert code == 1
    assert re.search(r"AUDIT CHAIN BROKEN at sequence 2: \S", out), out
    assert "Traceback" not in out
    if isinstance(payload, str) and payload.startswith("[" * 10):
        assert report.reason is not None and "32" in report.reason  # the nesting limit is named
        assert "32" in out
    if isinstance(payload, bytes):
        assert report.reason is not None and "not text" in report.reason
        assert "not text" in out


def test_ac8_the_good_file_is_unchanged_by_the_command(
    env: Env, capsys: pytest.CaptureFixture[str]
) -> None:
    total = populate(env)
    before = file_digest(env.path)
    code, out = run(capsys, "--db", str(env.path))
    assert code == 0
    assert f"AUDIT CHAIN OK: {total} events" in out
    assert file_digest(env.path) == before


# --- files that are not a workflow database -----------------------------------------------------


def make_empty(path: Path) -> None:
    path.write_bytes(b"")


def make_text(path: Path) -> None:
    path.write_text("this is only some text, not a database\n" * 20, encoding="utf-8")


def make_foreign(path: Path) -> None:
    conn = sqlite3.connect(path)
    try:
        conn.execute("CREATE TABLE notes (id INTEGER PRIMARY KEY, body TEXT)")
        conn.execute("INSERT INTO notes (body) VALUES ('hello')")
        conn.commit()
    finally:
        conn.close()


NOT_DATABASES: dict[str, Callable[[Path], None]] = {
    "zero_byte": make_empty,
    "text": make_text,
    "foreign_sqlite": make_foreign,
}


@pytest.mark.parametrize("kind", list(NOT_DATABASES))
def test_ac8_the_command_says_not_a_workflow_database_and_leaves_the_file_alone(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], kind: str
) -> None:
    target = tmp_path / "other.sqlite3"
    NOT_DATABASES[kind](target)
    before = file_digest(target)
    code, out = run(capsys, "--db", str(target))
    assert code == 2
    assert f"not a workflow database: {target}" in out
    assert "Traceback" not in out
    assert len(out.strip().splitlines()) == 1
    assert file_digest(target) == before


@pytest.mark.parametrize("kind", list(NOT_DATABASES))
def test_ac8_verify_file_raises_not_a_workflow_database_for_such_files(
    tmp_path: Path, kind: str
) -> None:
    target = tmp_path / "other.sqlite3"
    NOT_DATABASES[kind](target)
    error_type = workflow_attr("NotAWorkflowDatabase")
    with pytest.raises(error_type):
        workflow_attr("verify_file")(target)


def test_ac8_not_a_workflow_database_is_a_workflow_error_with_its_code() -> None:
    error_type = workflow_attr("NotAWorkflowDatabase")
    assert issubclass(error_type, WorkflowError)
    assert error_type.code == "NOT_A_WORKFLOW_DATABASE"


# --- only the two exact triggers are accepted ---------------------------------------------------

NOT_THE_TRIGGER: dict[str, str] = {
    "no_op_after_trigger": (
        "CREATE TRIGGER audit_events_no_update AFTER UPDATE ON audit_events BEGIN SELECT 1; END"
    ),
    "guarded_by_when_zero": (
        "CREATE TRIGGER audit_events_no_update BEFORE UPDATE ON audit_events WHEN 0 "
        "BEGIN SELECT RAISE(ABORT, 'audit events cannot be changed'); END"
    ),
    "limited_to_one_column": (
        "CREATE TRIGGER audit_events_no_update BEFORE UPDATE OF hash ON audit_events "
        "BEGIN SELECT RAISE(ABORT, 'audit events cannot be changed'); END"
    ),
    "raise_only_in_a_string": (
        "CREATE TRIGGER audit_events_no_update BEFORE UPDATE ON audit_events "
        "BEGIN SELECT 'RAISE(ABORT, no)'; END"
    ),
}


@pytest.mark.parametrize("replacement", list(NOT_THE_TRIGGER.values()), ids=list(NOT_THE_TRIGGER))
def test_ac8_verify_file_reports_a_look_alike_trigger_as_broken(env: Env, replacement: str) -> None:
    populate(env)
    conn = raw_connect(env.path)
    try:
        conn.execute("DROP TRIGGER audit_events_no_update")
        conn.execute(replacement)
    finally:
        conn.close()
    report = workflow_attr("verify_file")(env.path)
    assert report.ok is False
    assert report.first_bad_sequence is None
    assert "audit_events_no_update" in report.reason


def test_ac8_verify_file_reports_an_extra_trigger_as_broken(env: Env) -> None:
    populate(env)
    conn = raw_connect(env.path)
    try:
        conn.execute(
            "CREATE TRIGGER audit_events_extra AFTER INSERT ON audit_events BEGIN SELECT 1; END"
        )
    finally:
        conn.close()
    report = workflow_attr("verify_file")(env.path)
    assert report.ok is False
    assert report.first_bad_sequence is None
    assert report.reason


def test_ac8_the_command_reports_a_look_alike_trigger(
    env: Env, capsys: pytest.CaptureFixture[str]
) -> None:
    populate(env)
    conn = raw_connect(env.path)
    try:
        conn.execute("DROP TRIGGER audit_events_no_delete")
        conn.execute(
            "CREATE TRIGGER audit_events_no_delete AFTER DELETE ON audit_events BEGIN SELECT 1; END"
        )
    finally:
        conn.close()
    code, out = run(capsys, "--db", str(env.path))
    assert code == 1
    assert re.search(r"^AUDIT CHAIN BROKEN: \S", out), out


def test_ac8_the_same_triggers_written_with_other_spacing_are_accepted(env: Env) -> None:
    total = populate(env)
    conn = raw_connect(env.path)
    try:
        rows = conn.execute(
            "SELECT name, sql FROM sqlite_master "
            "WHERE type = 'trigger' AND tbl_name = 'audit_events'"
        ).fetchall()
        for name, sql in rows:
            conn.execute(f'DROP TRIGGER "{name}"')
            conn.execute("\n  ".join(sql.split(" ")))
    finally:
        conn.close()
    report = workflow_attr("verify_file")(env.path)
    assert report.ok is True
    assert report.events_checked == total


# --- verify_file never creates a file -----------------------------------------------------------


def test_ac8_verify_file_on_a_missing_path_raises_and_creates_nothing(tmp_path: Path) -> None:
    target = tmp_path / "missing.sqlite3"
    with pytest.raises(workflow_attr("NotAWorkflowDatabase")):
        workflow_attr("verify_file")(target)
    assert not target.exists()


def test_ac8_verify_file_on_a_missing_folder_creates_neither_folder_nor_file(
    tmp_path: Path,
) -> None:
    target = tmp_path / "nowhere" / "missing.sqlite3"
    with pytest.raises(workflow_attr("NotAWorkflowDatabase")):
        workflow_attr("verify_file")(target)
    assert not target.parent.exists()


# --- a busy file is not "not a workflow database" -----------------------------------------------


def test_ac8_database_unavailable_is_a_workflow_error_with_its_code() -> None:
    error_type = workflow_attr("DatabaseUnavailable")
    assert issubclass(error_type, WorkflowError)
    assert error_type.code == "DATABASE_UNAVAILABLE"
    assert not issubclass(error_type, workflow_attr("NotAWorkflowDatabase"))


def hold_exclusive_lock(path: Path) -> sqlite3.Connection:
    holder = sqlite3.connect(path, isolation_level=None)
    holder.execute("BEGIN EXCLUSIVE")
    return holder


def test_ac8_verify_file_on_a_file_held_by_another_connection_is_database_unavailable(
    env: Env,
) -> None:
    populate(env)
    before = file_digest(env.path)
    holder = hold_exclusive_lock(env.path)
    try:
        with pytest.raises(workflow_attr("DatabaseUnavailable")):
            workflow_attr("verify_file")(env.path)
    finally:
        holder.execute("ROLLBACK")
        holder.close()
    assert file_digest(env.path) == before


def test_ac8_the_command_says_a_held_file_cannot_be_read_now(
    env: Env, capsys: pytest.CaptureFixture[str]
) -> None:
    populate(env)
    before = file_digest(env.path)
    holder = hold_exclusive_lock(env.path)
    try:
        code, out = run(capsys, "--db", str(env.path))
    finally:
        holder.execute("ROLLBACK")
        holder.close()
    assert code == 2
    assert f"workflow database cannot be read now: {env.path}" in out
    assert "not a workflow database" not in out
    assert "Traceback" not in out
    assert len(out.strip().splitlines()) == 1
    assert file_digest(env.path) == before


def test_ac8_a_text_file_is_still_not_a_workflow_database(tmp_path: Path) -> None:
    target = tmp_path / "other.sqlite3"
    make_text(target)
    with pytest.raises(workflow_attr("NotAWorkflowDatabase")):
        workflow_attr("verify_file")(target)


def test_ac8_the_file_can_be_verified_again_once_the_lock_is_released(env: Env) -> None:
    total = populate(env)
    holder = hold_exclusive_lock(env.path)
    holder.execute("ROLLBACK")
    holder.close()
    assert workflow_attr("verify_file")(env.path).events_checked == total


posix_not_root = pytest.mark.skipif(
    os.name != "posix" or (hasattr(os, "geteuid") and os.geteuid() == 0),
    reason="needs a POSIX system and a user that file modes apply to",
)


@posix_not_root
def test_ac8_verify_file_on_a_file_that_cannot_be_opened_for_reading_is_database_unavailable(
    env: Env,
) -> None:
    populate(env)
    env.path.chmod(0o000)
    try:
        with pytest.raises(workflow_attr("DatabaseUnavailable")):
            workflow_attr("verify_file")(env.path)
    finally:
        env.path.chmod(0o600)


@posix_not_root
def test_ac8_the_command_says_a_file_that_cannot_be_opened_cannot_be_read_now(
    env: Env, capsys: pytest.CaptureFixture[str]
) -> None:
    populate(env)
    env.path.chmod(0o000)
    try:
        code, out = run(capsys, "--db", str(env.path))
    finally:
        env.path.chmod(0o600)
    assert code == 2
    assert f"workflow database cannot be read now: {env.path}" in out
    assert "not a workflow database" not in out
    assert "Traceback" not in out
