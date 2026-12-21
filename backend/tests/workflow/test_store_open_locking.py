"""#85: a store that meets another connection's read never stays locked.

The store file uses SQLite's rollback journal, where a write transaction can commit only when no
other connection is reading. Each test holds a read transaction on the file from a second
connection, as a concurrent request or another process does, with the store's busy wait cut short.
"""

import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

import pytest

import mra.workflow.store as store_module
from mra.workflow import ConsentDecision, ConsentPurpose, ConsentStatus, WorkflowStore
from tests.workflow.conftest import Env
from tests.workflow.support import MERCHANT_A, OWNER_A

SHORT_WAIT_SECONDS = 0.2
NOT_ASKED = ConsentStatus.NOT_ASKED


@pytest.fixture(autouse=True)
def short_busy_wait(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(store_module, "BUSY_TIMEOUT_SECONDS", SHORT_WAIT_SECONDS)


@contextmanager
def reader_on(path: Path) -> Iterator[None]:
    """A second connection holding a read transaction (a SHARED lock) on the file."""
    reader = sqlite3.connect(path, isolation_level=None)
    try:
        reader.execute("BEGIN")
        reader.execute("SELECT count(*) FROM sqlite_master").fetchone()
        yield
        reader.execute("COMMIT")
    finally:
        reader.close()


def grant(store: WorkflowStore) -> None:
    store.record_consent(
        MERCHANT_A, ConsentPurpose.BANK_ADVISORY, ConsentDecision.GRANT, "terms-v3", OWNER_A
    )


def test_opening_a_current_store_takes_no_write_lock(env: Env) -> None:
    """A page load opens the store once per request; a reader elsewhere must not fail the open."""
    env.store().close()  # the schema is made once
    with reader_on(env.path):
        store = env.store()
        assert store.consent_status(MERCHANT_A, ConsentPurpose.BANK_ADVISORY).status is NOT_ASKED


def test_an_open_that_fails_leaves_no_lock_behind(tmp_path: Path) -> None:
    """An open that must create the schema and cannot commit closes its connection: once the
    reader is gone the file opens and takes a write, even while the failed open's traceback, and
    so the half-made store, is still referenced (in the API a reference cycle keeps it)."""
    path = tmp_path / "workflow.sqlite3"
    seed = sqlite3.connect(path)
    seed.execute("CREATE TABLE unrelated (x)")
    seed.commit()
    seed.close()
    with reader_on(path), pytest.raises(sqlite3.OperationalError) as failed:
        WorkflowStore(path)
    with WorkflowStore(path) as store:
        grant(store)
        consent = store.consent_status(MERCHANT_A, ConsentPurpose.BANK_ADVISORY)
    assert consent is not None and consent.status is ConsentStatus.GRANTED
    assert failed.value is not None


def test_a_write_whose_commit_fails_is_rolled_back(env: Env) -> None:
    """A write that cannot commit is undone at once and holds nothing: the same store writes
    again afterwards, and the failed write left no row and no audit event."""
    store = env.store()
    with reader_on(env.path), pytest.raises(sqlite3.OperationalError, match="locked"):
        grant(store)
    assert store.consent_status(MERCHANT_A, ConsentPurpose.BANK_ADVISORY).status is NOT_ASKED
    assert len(store.audit_events(MERCHANT_A)) == 0
    grant(store)
    events = store.audit_events(MERCHANT_A)
    assert [e.sequence for e in events] == [1]
    assert store.verify_chain().ok
