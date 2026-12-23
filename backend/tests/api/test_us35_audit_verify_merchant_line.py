"""US-35 AC-2: `mra audit verify --merchant <id> --expect <head>` on the head an export pack carries
prints one exact line and exits 0.

The figures of the line are read from the database file with plain SQL, not from the command.
"""

import sqlite3
from pathlib import Path

import pytest
from fastapi import FastAPI

from mra.cli import main
from tests.api.proposal_support import (
    MINI_A,
    MINI_B,
    MINI_ROOT,
    OWNER,
    SECOND,
    approve,
    client_of,
    seed_proposal,
)


def export_head_after_another_merchants_event(app: FastAPI, db: Path) -> str:
    """MCH-B's owner records a consent first, so that MCH-A's trail positions differ from the
    file's sequences; then MCH-A's double capture is approved twice and exported."""
    grant = {
        "purpose": "BANK_ADVISORY",
        "decision": "GRANT",
        "textVersion": "bank-advisory-2026-12-18-v2-vi",
    }
    assert (
        client_of(app, OWNER, MINI_B).post(f"/api/merchants/{MINI_B}/consents", json=grant)
    ).status_code == 201
    pid = seed_proposal(db, MINI_ROOT, "ORD-0008")
    second, owner = client_of(app, SECOND, MINI_A), client_of(app, OWNER, MINI_A)
    assert approve(second, MINI_A, pid).json()["state"] == "AWAITING_SECOND"
    assert approve(owner, MINI_A, pid).json()["state"] == "APPROVED"
    exported = owner.post(f"/api/merchants/{MINI_A}/proposals/{pid}/export")
    assert exported.status_code == 200, exported.text
    head: str = exported.json()["head"]
    return head


def file_facts(db: Path) -> tuple[int, int, str]:
    """(number of events, sequence of the last, hash of the last), by SQL on the file."""
    conn = sqlite3.connect(db.resolve().as_uri() + "?mode=ro", uri=True)
    try:
        (count,) = conn.execute("SELECT COUNT(*) FROM audit_events").fetchone()
        sequence, digest = conn.execute(
            "SELECT sequence, hash FROM audit_events ORDER BY sequence DESC LIMIT 1"
        ).fetchone()
    finally:
        conn.close()
    return int(count), int(sequence), str(digest)


def test_us35_ac2_the_merchants_head_is_confirmed_in_one_exact_line_and_the_exit_is_zero(
    mini_app: FastAPI, mini_db: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    head = export_head_after_another_merchants_event(mini_app, mini_db)
    count, sequence, digest = file_facts(mini_db)
    position, _, _ = head.partition(":")
    assert int(position) < sequence, "the merchant's position is not the file's sequence"
    capsys.readouterr()

    code = main(["audit", "verify", "--db", str(mini_db), "--merchant", MINI_A, "--expect", head])

    captured = capsys.readouterr()
    assert code == 0
    assert captured.out == (
        f"AUDIT CHAIN OK: {count} events, head {sequence}:{digest}, "
        f"expected {head} found in the trail of merchant {MINI_A}\n"
    )
    assert captured.err == ""
