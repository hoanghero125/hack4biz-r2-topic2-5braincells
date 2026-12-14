"""Where the workflow database lives, its schema, and the canonical JSON used for hashes."""

import hashlib
import json
import os
import re
from pathlib import Path

DEFAULT_DB_PATH = Path("var/mra.sqlite3")


def default_db_path() -> Path:
    """`MRA_DB_PATH` when set and not empty, else `var/mra.sqlite3`."""
    value = os.environ.get("MRA_DB_PATH")
    return Path(value) if value else DEFAULT_DB_PATH


def canonical_json(value: object) -> str:
    """The one JSON text of a value: sorted keys, no spaces, non-ASCII kept."""
    return json.dumps(
        value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False
    )


def sha256_hex(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


SCHEMA = (
    """
    CREATE TABLE IF NOT EXISTS proposals (
        proposal_id TEXT PRIMARY KEY,
        merchant_id TEXT NOT NULL,
        state TEXT NOT NULL,
        components TEXT NOT NULL,
        action_amount_vnd INTEGER NOT NULL CHECK (action_amount_vnd >= 0),
        changes_books INTEGER NOT NULL,
        approvals_required INTEGER NOT NULL CHECK (approvals_required IN (1, 2)),
        approval_rule TEXT NOT NULL,
        approval_rule_text TEXT NOT NULL,
        finding_snapshot TEXT NOT NULL,
        finding_snapshot_hash TEXT NOT NULL,
        draft_vi TEXT NOT NULL,
        draft_en TEXT NOT NULL,
        source TEXT NOT NULL,
        investigation_id TEXT,
        determination_subject TEXT,
        created_at TEXT NOT NULL,
        created_by_id TEXT NOT NULL,
        exported_at TEXT
    )
    """,
    "CREATE INDEX IF NOT EXISTS idx_proposals_merchant ON proposals (merchant_id, state)",
    """
    CREATE INDEX IF NOT EXISTS idx_proposals_subject
        ON proposals (merchant_id, determination_subject, state)
    """,
    """
    CREATE TABLE IF NOT EXISTS proposal_findings (
        proposal_id TEXT NOT NULL REFERENCES proposals (proposal_id),
        finding_id TEXT NOT NULL,
        position INTEGER NOT NULL,
        PRIMARY KEY (proposal_id, finding_id)
    )
    """,
    "CREATE INDEX IF NOT EXISTS idx_findings_finding ON proposal_findings (finding_id)",
    """
    CREATE TABLE IF NOT EXISTS approvals (
        approval_id INTEGER PRIMARY KEY,
        proposal_id TEXT NOT NULL REFERENCES proposals (proposal_id),
        user_id TEXT NOT NULL,
        display_name TEXT NOT NULL,
        role TEXT NOT NULL,
        decision TEXT NOT NULL,
        note TEXT,
        decided_at TEXT NOT NULL,
        UNIQUE (proposal_id, user_id)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS determinations (
        determination_id TEXT PRIMARY KEY,
        merchant_id TEXT NOT NULL,
        subject_id TEXT NOT NULL,
        question TEXT NOT NULL,
        answer TEXT NOT NULL,
        note TEXT NOT NULL,
        user_id TEXT NOT NULL,
        display_name TEXT NOT NULL,
        role TEXT NOT NULL,
        recorded_at TEXT NOT NULL,
        UNIQUE (merchant_id, subject_id)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS consents (
        consent_id INTEGER PRIMARY KEY,
        merchant_id TEXT NOT NULL,
        purpose TEXT NOT NULL,
        status TEXT NOT NULL,
        user_id TEXT NOT NULL,
        display_name TEXT NOT NULL,
        role TEXT NOT NULL,
        text_version TEXT NOT NULL,
        recorded_at TEXT NOT NULL
    )
    """,
    "CREATE INDEX IF NOT EXISTS idx_consents_merchant ON consents (merchant_id, purpose)",
    """
    CREATE TABLE IF NOT EXISTS audit_events (
        sequence INTEGER PRIMARY KEY,
        occurred_at TEXT NOT NULL,
        actor_kind TEXT NOT NULL,
        actor_id TEXT NOT NULL,
        actor_display_name TEXT NOT NULL,
        actor_role TEXT,
        merchant_id TEXT,
        event_type TEXT NOT NULL,
        subject_type TEXT NOT NULL,
        subject_id TEXT NOT NULL,
        payload TEXT NOT NULL,
        previous_hash TEXT,
        hash TEXT NOT NULL
    )
    """,
    """
    CREATE INDEX IF NOT EXISTS idx_audit_merchant
        ON audit_events (merchant_id, subject_type, subject_id)
    """,
    """
    CREATE TRIGGER IF NOT EXISTS audit_events_no_update BEFORE UPDATE ON audit_events
    BEGIN SELECT RAISE(ABORT, 'audit events cannot be changed'); END
    """,
    """
    CREATE TRIGGER IF NOT EXISTS audit_events_no_delete BEFORE DELETE ON audit_events
    BEGIN SELECT RAISE(ABORT, 'audit events cannot be deleted'); END
    """,
    """
    CREATE TRIGGER IF NOT EXISTS approvals_no_update BEFORE UPDATE ON approvals
    BEGIN SELECT RAISE(ABORT, 'approvals rows cannot be changed'); END
    """,
    """
    CREATE TRIGGER IF NOT EXISTS approvals_no_delete BEFORE DELETE ON approvals
    BEGIN SELECT RAISE(ABORT, 'approvals rows cannot be deleted'); END
    """,
    """
    CREATE TRIGGER IF NOT EXISTS determinations_no_update BEFORE UPDATE ON determinations
    BEGIN SELECT RAISE(ABORT, 'determinations rows cannot be changed'); END
    """,
    """
    CREATE TRIGGER IF NOT EXISTS determinations_no_delete BEFORE DELETE ON determinations
    BEGIN SELECT RAISE(ABORT, 'determinations rows cannot be deleted'); END
    """,
    """
    CREATE TRIGGER IF NOT EXISTS consents_no_update BEFORE UPDATE ON consents
    BEGIN SELECT RAISE(ABORT, 'consents rows cannot be changed'); END
    """,
    """
    CREATE TRIGGER IF NOT EXISTS consents_no_delete BEFORE DELETE ON consents
    BEGIN SELECT RAISE(ABORT, 'consents rows cannot be deleted'); END
    """,
    """
    CREATE TRIGGER IF NOT EXISTS proposal_findings_no_update BEFORE UPDATE ON proposal_findings
    BEGIN SELECT RAISE(ABORT, 'proposal_findings rows cannot be changed'); END
    """,
    """
    CREATE TRIGGER IF NOT EXISTS proposal_findings_no_delete BEFORE DELETE ON proposal_findings
    BEGIN SELECT RAISE(ABORT, 'proposal_findings rows cannot be deleted'); END
    """,
)


def normalised_sql(sql: str) -> str:
    """A statement with every run of whitespace collapsed to one space."""
    return " ".join(sql.split())


AUDIT_TRIGGER_SQL = {
    match.group(1): normalised_sql(statement.replace(" IF NOT EXISTS", "", 1))
    for statement in SCHEMA
    if (match := re.search(r"CREATE TRIGGER IF NOT EXISTS (audit_events_no_\w+)", statement))
}
