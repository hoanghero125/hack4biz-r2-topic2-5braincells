"""Where the workflow database lives, its schema, and the canonical JSON used for hashes."""

import hashlib
import json
import os
import re
import sqlite3
from collections.abc import Mapping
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


# The snapshots and payloads the store writes are a few levels deep (an object holding lists of
# objects), so 32 levels leave ample headroom. Both limits are far below any interpreter's own
# recursion limit (about 1,000), so neither the JSON encoder nor the decoder ever reaches it and
# the answer is the same on every interpreter.
MAX_JSON_DEPTH = 32
# A finding snapshot travels one level down, inside the payload of its creation event.
MAX_SNAPSHOT_DEPTH = MAX_JSON_DEPTH - 1
# SQLite's largest integer. Money and every integer in a snapshot or payload stay within it, so
# the interpreter's own limit on converting long integers to text never decides.
MAX_JSON_INT = 2**63 - 1
MAX_JSON_INT_DIGITS = len(str(MAX_JSON_INT))  # 19


def json_value_problem(value: object, depth_limit: int) -> str | None:
    """What makes a value unfit to store, walked with a stack instead of recursion, or None.

    A scalar is depth 0; a dict, list or tuple is 1 plus the deepest of its values. An integer
    (a bool is not one) beyond MAX_JSON_INT either way is refused, dict keys included.
    """
    stack: list[tuple[object, int]] = [(value, 0)]
    while stack:
        item, depth = stack.pop()
        if isinstance(item, int) and not isinstance(item, bool) and abs(item) > MAX_JSON_INT:
            return f"holds an integer beyond ±{MAX_JSON_INT}"
        if isinstance(item, dict | list | tuple):
            depth += 1
            if depth > depth_limit:
                return f"is nested deeper than {depth_limit} levels"
            children = [*item.keys(), *item.values()] if isinstance(item, dict) else item
            stack.extend((child, depth) for child in children)
    return None


def json_text_problem(text: str, depth_limit: int) -> str | None:
    """What makes stored JSON text unfit to decode, read character by character, or None.

    Text opening more than `depth_limit` levels is refused, so it never reaches the decoder.
    Brackets inside strings do not count; a backslash escapes the character after it. The
    length of integers is judged while decoding, in the audit check.
    """
    depth = 0
    in_string = escaped = False
    for char in text:
        if in_string:
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == '"':
                in_string = False
        elif char == '"':
            in_string = True
        elif char in "[{":
            depth += 1
            if depth > depth_limit:
                return f"nested deeper than {depth_limit} levels"
        elif char in "]}":
            depth -= 1
    return None


def sha256_hex(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def snapshot_identity_hash(snapshot: Mapping[str, object]) -> str:
    """The hash of what a finding snapshot rests on: the snapshot without its wording.

    The wording is the approval sentence in each language (`approval.text_vi`, `approval.text_en`)
    and the source cited beside each reference date (`reference_dates[].source`): how the rules
    word the substance, not the substance. A change of wording therefore never reads as a changed
    finding: the system rewords the stored proposal in place and supersedes nothing. A snapshot
    without these keys hashes as its whole canonical JSON."""
    body = dict(snapshot)
    approval = body.get("approval")
    if isinstance(approval, Mapping):
        body["approval"] = {k: v for k, v in approval.items() if k not in ("text_vi", "text_en")}
    dates = body.get("reference_dates")
    if isinstance(dates, list):
        body["reference_dates"] = [
            {k: v for k, v in d.items() if k != "source"} if isinstance(d, Mapping) else d
            for d in dates
        ]
    return sha256_hex(canonical_json(body))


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
    # The answers given after a deferral. The first answer of a subject stays the one row above.
    """
    CREATE TABLE IF NOT EXISTS determinations_after_deferral (
        answer_id INTEGER PRIMARY KEY,
        determination_id TEXT NOT NULL,
        merchant_id TEXT NOT NULL,
        subject_id TEXT NOT NULL,
        question TEXT NOT NULL,
        answer TEXT NOT NULL,
        note TEXT NOT NULL,
        user_id TEXT NOT NULL,
        display_name TEXT NOT NULL,
        role TEXT NOT NULL,
        recorded_at TEXT NOT NULL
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
    CREATE TRIGGER IF NOT EXISTS determinations_after_deferral_no_update
        BEFORE UPDATE ON determinations_after_deferral
    BEGIN SELECT RAISE(ABORT, 'determinations_after_deferral rows cannot be changed'); END
    """,
    """
    CREATE TRIGGER IF NOT EXISTS determinations_after_deferral_no_delete
        BEFORE DELETE ON determinations_after_deferral
    BEGIN SELECT RAISE(ABORT, 'determinations_after_deferral rows cannot be deleted'); END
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
    """
    CREATE TABLE IF NOT EXISTS case_legs (
        mark_id INTEGER PRIMARY KEY,
        proposal_id TEXT NOT NULL REFERENCES proposals (proposal_id),
        leg TEXT NOT NULL,
        status TEXT NOT NULL,
        note TEXT,
        user_id TEXT NOT NULL,
        display_name TEXT NOT NULL,
        role TEXT NOT NULL,
        recorded_at TEXT NOT NULL
    )
    """,
    "CREATE INDEX IF NOT EXISTS idx_case_legs_proposal ON case_legs (proposal_id)",
    """
    CREATE TRIGGER IF NOT EXISTS case_legs_no_update BEFORE UPDATE ON case_legs
    BEGIN SELECT RAISE(ABORT, 'case_legs rows cannot be changed'); END
    """,
    """
    CREATE TRIGGER IF NOT EXISTS case_legs_no_delete BEFORE DELETE ON case_legs
    BEGIN SELECT RAISE(ABORT, 'case_legs rows cannot be deleted'); END
    """,
    """
    CREATE TABLE IF NOT EXISTS partner_replies (
        reply_id INTEGER PRIMARY KEY,
        proposal_id TEXT NOT NULL REFERENCES proposals (proposal_id),
        outcome TEXT NOT NULL,
        note TEXT NOT NULL,
        user_id TEXT NOT NULL,
        display_name TEXT NOT NULL,
        role TEXT NOT NULL,
        recorded_at TEXT NOT NULL
    )
    """,
    "CREATE INDEX IF NOT EXISTS idx_partner_replies_proposal ON partner_replies (proposal_id)",
    """
    CREATE TRIGGER IF NOT EXISTS partner_replies_no_update BEFORE UPDATE ON partner_replies
    BEGIN SELECT RAISE(ABORT, 'partner_replies rows cannot be changed'); END
    """,
    """
    CREATE TRIGGER IF NOT EXISTS partner_replies_no_delete BEFORE DELETE ON partner_replies
    BEGIN SELECT RAISE(ABORT, 'partner_replies rows cannot be deleted'); END
    """,
    """
    CREATE TABLE IF NOT EXISTS investigations (
        merchant_id TEXT NOT NULL,
        investigation_id TEXT NOT NULL,
        attempt INTEGER NOT NULL CHECK (attempt >= 1),
        order_id TEXT NOT NULL,
        source TEXT NOT NULL,
        status TEXT NOT NULL,
        failure_class TEXT,
        tier TEXT,
        model_asked TEXT,
        model_served TEXT,
        effort TEXT,
        prompt_version TEXT,
        input_hash TEXT NOT NULL,
        input_tokens INTEGER NOT NULL CHECK (input_tokens >= 0),
        output_tokens INTEGER NOT NULL CHECK (output_tokens >= 0),
        cache_write_tokens INTEGER NOT NULL CHECK (cache_write_tokens >= 0),
        cache_read_tokens INTEGER NOT NULL CHECK (cache_read_tokens >= 0),
        cost_microcents INTEGER NOT NULL CHECK (cost_microcents >= 0),
        result TEXT,
        facts TEXT,
        steps TEXT NOT NULL,
        answered_owner TEXT,
        started_at TEXT NOT NULL,
        completed_at TEXT NOT NULL,
        recorded_at TEXT NOT NULL,
        recorded_by_id TEXT NOT NULL,
        PRIMARY KEY (merchant_id, investigation_id, attempt),
        CHECK ((result IS NULL) = (facts IS NULL)),
        CHECK (answered_owner IS NULL OR result IS NOT NULL)
    )
    """,
    """
    CREATE INDEX IF NOT EXISTS idx_investigations_order
        ON investigations (merchant_id, order_id)
    """,
    """
    CREATE TABLE IF NOT EXISTS investigation_cases (
        case_id TEXT PRIMARY KEY,
        merchant_id TEXT NOT NULL,
        order_id TEXT NOT NULL,
        run_id TEXT NOT NULL,
        decision_kind TEXT NOT NULL,
        shown TEXT NOT NULL,
        agreement TEXT NOT NULL,
        escalation TEXT NOT NULL,
        finding_facts TEXT NOT NULL,
        shown_position INTEGER,
        recorded_at TEXT NOT NULL,
        recorded_by_id TEXT NOT NULL
    )
    """,
    """
    CREATE INDEX IF NOT EXISTS idx_cases_order
        ON investigation_cases (merchant_id, order_id, run_id)
    """,
    "CREATE INDEX IF NOT EXISTS idx_cases_run ON investigation_cases (run_id)",
    """
    CREATE TABLE IF NOT EXISTS investigation_case_runs (
        case_id TEXT NOT NULL REFERENCES investigation_cases (case_id),
        position INTEGER NOT NULL CHECK (position IN (1, 2, 3)),
        merchant_id TEXT NOT NULL,
        investigation_id TEXT NOT NULL,
        attempt INTEGER NOT NULL,
        reused INTEGER NOT NULL CHECK (reused IN (0, 1)),
        servable INTEGER NOT NULL CHECK (servable IN (0, 1)),
        disposition TEXT NOT NULL,
        outcomes TEXT NOT NULL,
        issues TEXT NOT NULL,
        owner_replaced_with TEXT,
        text_replaced INTEGER NOT NULL CHECK (text_replaced IN (0, 1)),
        agreement TEXT NOT NULL,
        PRIMARY KEY (case_id, position),
        FOREIGN KEY (merchant_id, investigation_id, attempt)
            REFERENCES investigations (merchant_id, investigation_id, attempt)
    )
    """,
    """
    CREATE TRIGGER IF NOT EXISTS investigations_no_update BEFORE UPDATE ON investigations
    BEGIN SELECT RAISE(ABORT, 'investigations rows cannot be changed'); END
    """,
    """
    CREATE TRIGGER IF NOT EXISTS investigations_no_delete BEFORE DELETE ON investigations
    BEGIN SELECT RAISE(ABORT, 'investigations rows cannot be deleted'); END
    """,
    """
    CREATE TRIGGER IF NOT EXISTS investigation_cases_no_update BEFORE UPDATE ON investigation_cases
    BEGIN SELECT RAISE(ABORT, 'investigation_cases rows cannot be changed'); END
    """,
    """
    CREATE TRIGGER IF NOT EXISTS investigation_cases_no_delete BEFORE DELETE ON investigation_cases
    BEGIN SELECT RAISE(ABORT, 'investigation_cases rows cannot be deleted'); END
    """,
    """
    CREATE TRIGGER IF NOT EXISTS investigation_case_runs_no_update
        BEFORE UPDATE ON investigation_case_runs
    BEGIN SELECT RAISE(ABORT, 'investigation_case_runs rows cannot be changed'); END
    """,
    """
    CREATE TRIGGER IF NOT EXISTS investigation_case_runs_no_delete
        BEFORE DELETE ON investigation_case_runs
    BEGIN SELECT RAISE(ABORT, 'investigation_case_runs rows cannot be deleted'); END
    """,
)


# Columns added to `proposals` after its first release (feature list F20: following a case until
# it is closed). A store made before has them added when it is opened; a new store gets them the
# same way, so there is one definition. Each is nullable: an older proposal has none of them.
PROPOSAL_COLUMNS_ADDED = (
    "closure_kind",
    "sent_at",
    "sent_by_id",
    "sent_by_name",
    "closed_at",
    "closed_by_id",
    "closed_by_name",
    "close_basis",
    "close_reason",
    "closing_credit_id",
)


# The name of every table, index and trigger SCHEMA creates. A file holding all of them, with no
# added column missing, needs no schema work when it is opened.
SCHEMA_OBJECTS = frozenset(
    match.group(1)
    for statement in SCHEMA
    if (match := re.search(r"CREATE (?:TABLE|INDEX|TRIGGER) IF NOT EXISTS (\w+)", statement))
)


def missing_proposal_columns(conn: sqlite3.Connection) -> list[str]:
    """The added columns `proposals` does not have yet, in the order they are added."""
    have = {str(row[1]) for row in conn.execute("PRAGMA table_info(proposals)")}
    return [name for name in PROPOSAL_COLUMNS_ADDED if name not in have]


def normalised_sql(sql: str) -> str:
    """A statement with every run of whitespace collapsed to one space."""
    return " ".join(sql.split())


AUDIT_TRIGGER_SQL = {
    match.group(1): normalised_sql(statement.replace(" IF NOT EXISTS", "", 1))
    for statement in SCHEMA
    if (match := re.search(r"CREATE TRIGGER IF NOT EXISTS (audit_events_no_\w+)", statement))
}


# How long the meta read waits for a store write to finish (the store's own wait is longer). A page
# load must not stall on a write: during one, the answer is false.
META_BUSY_TIMEOUT_SECONDS = 0.1


def holds_model_investigation(path: Path | None, run_id: str) -> bool:
    """Whether a case file of this rule run shows an investigation the model wrote: the latest case
    of some order under the run is shown live, and its shown run is source LIVE, completed, with a
    result. One indexed existence query on a read-only connection: nothing is created or changed.
    A missing or unreadable file, or a store busy with a write, answers False."""
    if path is None or not path.is_file():
        return False
    try:
        conn = sqlite3.connect(
            path.resolve().as_uri() + "?mode=ro", uri=True, timeout=META_BUSY_TIMEOUT_SECONDS
        )
    except sqlite3.Error:
        return False
    try:
        found = conn.execute(
            "SELECT 1 FROM investigation_cases c"
            " JOIN investigation_case_runs r ON r.case_id = c.case_id"
            "  AND r.position = c.shown_position"
            " JOIN investigations i ON i.merchant_id = r.merchant_id"
            "  AND i.investigation_id = r.investigation_id AND i.attempt = r.attempt"
            " WHERE c.run_id = ? AND c.shown = 'LIVE'"
            " AND i.source = 'LIVE' AND i.status = 'COMPLETED' AND i.result IS NOT NULL"
            " AND NOT EXISTS (SELECT 1 FROM investigation_cases n"
            "  WHERE n.merchant_id = c.merchant_id AND n.order_id = c.order_id"
            "  AND n.run_id = c.run_id AND (n.recorded_at > c.recorded_at"
            "   OR (n.recorded_at = c.recorded_at AND n.rowid > c.rowid)))"
            " LIMIT 1",
            (run_id,),
        ).fetchone()
    except sqlite3.Error:
        return False
    finally:
        conn.close()
    return found is not None
