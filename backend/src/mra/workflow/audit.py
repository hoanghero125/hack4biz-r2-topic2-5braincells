"""Checking the audit chain: from an open store, or straight from a file without changing it."""

import json
import sqlite3
from collections.abc import Iterable
from pathlib import Path
from typing import Any

from mra.workflow.db import (
    AUDIT_TRIGGER_SQL,
    MAX_JSON_DEPTH,
    MAX_JSON_INT_DIGITS,
    canonical_json,
    json_text_problem,
    normalised_sql,
    sha256_hex,
)
from mra.workflow.errors import DatabaseUnavailable, NotAWorkflowDatabase
from mra.workflow.types import ChainHead, ChainReport

Row = dict[str, Any]
TRAIL_CUT = "expected event is missing; the trail was cut"
TRAIL_REWRITTEN = "hash differs from the expected head; the trail was rewritten"
EVENT_COLUMNS = {
    "sequence",
    "occurred_at",
    "actor_kind",
    "actor_id",
    "actor_display_name",
    "actor_role",
    "merchant_id",
    "event_type",
    "subject_type",
    "subject_id",
    "payload",
    "previous_hash",
    "hash",
}


def query_rows(conn: sqlite3.Connection, sql: str, args: Iterable[object] = ()) -> list[Row]:
    """Every row of a query as a dict keyed by column name."""
    cursor = conn.execute(sql, tuple(args))
    names = [column[0] for column in cursor.description]
    return [dict(zip(names, values, strict=True)) for values in cursor.fetchall()]


def event_hash(row: Row, payload: object) -> str:
    """The hash of a stored event recomputed from its columns (every field but `hash`)."""
    body = {name: value for name, value in row.items() if name not in ("hash", "payload")}
    body["payload"] = payload
    return sha256_hex(canonical_json(body))


class _NumberTooLong(Exception):
    """An integer in stored text has more digits than any integer the store writes."""


def _bounded_int(token: str) -> int:
    """The decoder's integer parser: judges the token's length before converting it.

    Converting at most 19 digits never meets the interpreter's own limit on long integers.
    """
    if len(token.lstrip("-")) > MAX_JSON_INT_DIGITS:
        raise _NumberTooLong
    return int(token)


def _row_problem(row: Row, expected: int, previous_hash: str | None) -> str | None:
    if row["sequence"] != expected:
        return f"sequence gap: expected {expected}, found {row['sequence']}"
    if row["previous_hash"] != previous_hash:
        return "previous hash does not match the event before"
    text = row["payload"]
    if not isinstance(text, str):
        return "event cannot be read (payload is not text)"
    problem = json_text_problem(text, MAX_JSON_DEPTH)
    if problem is not None:  # never handed to the decoder
        return f"event cannot be read ({problem})"
    try:
        payload = json.loads(text, parse_int=_bounded_int)
    except _NumberTooLong:
        return f"event cannot be read (number longer than {MAX_JSON_INT_DIGITS} digits)"
    if canonical_json(payload) != text:  # e.g. a duplicate key, or added whitespace
        return "payload text is not in canonical form"
    if event_hash(row, payload) != row["hash"]:
        return "hash does not match the content of the event"
    return None


def check_chain(rows: Iterable[Row], expect: ChainHead | None = None) -> ChainReport:
    """Recompute every hash and check links and sequence numbers; never raises on a bad row.

    The report's head is the last event that checked out. When the chain checks out and a
    head recorded earlier is expected, that event must still be there with the same hash.
    """
    previous_hash: str | None = None
    head: ChainHead | None = None
    expected_found: str | None = None
    checked = 0
    for row in rows:
        try:
            problem = _row_problem(row, checked + 1, previous_hash)
        except Exception as exc:  # a row that cannot be read or hashed is a broken row
            problem = f"event cannot be read ({type(exc).__name__})"
        if problem is not None:
            sequence = row.get("sequence")
            found = sequence if isinstance(sequence, int) else checked + 1
            return ChainReport(False, checked, found, problem, head)
        previous_hash = str(row["hash"])
        checked += 1
        head = ChainHead(checked, previous_hash)
        if expect is not None and checked == expect.sequence:
            expected_found = previous_hash
    if expect is not None and expected_found is None:
        return ChainReport(False, checked, expect.sequence, TRAIL_CUT, head)
    if expect is not None and expected_found != expect.hash:
        return ChainReport(False, checked, expect.sequence, TRAIL_REWRITTEN, head)
    return ChainReport(True, checked, None, None, head)


def _trigger_problem(found: dict[str, str]) -> str | None:
    for name, expected in AUDIT_TRIGGER_SQL.items():
        if name not in found:
            return f"trigger {name} is missing"
        if found[name] != expected:
            return f"trigger {name} differs from the schema"
    extra = sorted(set(found) - set(AUDIT_TRIGGER_SQL))
    return f"unexpected trigger {extra[0]} on the audit events" if extra else None


def verify_file(path: Path, expect: ChainHead | None = None) -> ChainReport:
    """Check the audit chain of a database file, opening it read-only and changing nothing.

    `expect` is a head recorded earlier, checked as in `check_chain`. Besides the chain and
    the expected head, a missing, altered or extra trigger on the events is reported.
    Raises NotAWorkflowDatabase when the file cannot be read as a workflow database, and
    DatabaseUnavailable when SQLite cannot read it now (locked, busy, cannot be opened).
    """
    if not path.is_file():
        raise NotAWorkflowDatabase(str(path))
    try:
        conn = sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True, timeout=1.0)
    except sqlite3.OperationalError as exc:
        raise DatabaseUnavailable(str(path)) from exc
    except sqlite3.Error as exc:
        raise NotAWorkflowDatabase(str(path)) from exc
    try:
        columns = {c[1] for c in conn.execute("PRAGMA table_info(audit_events)")}
        if not columns >= EVENT_COLUMNS:
            raise NotAWorkflowDatabase(str(path))
        report = check_chain(
            query_rows(conn, "SELECT * FROM audit_events ORDER BY sequence"), expect
        )
        if not report.ok:
            return report
        triggers = {
            str(name): normalised_sql(str(sql))
            for name, sql in conn.execute(
                "SELECT name, sql FROM sqlite_master WHERE type = 'trigger'"
                " AND tbl_name = 'audit_events'"
            )
        }
        problem = _trigger_problem(triggers)
        if problem is not None:
            return ChainReport(False, report.events_checked, None, problem, report.head)
        return report
    except sqlite3.OperationalError as exc:
        raise DatabaseUnavailable(str(path)) from exc
    except sqlite3.Error as exc:
        raise NotAWorkflowDatabase(str(path)) from exc
    finally:
        conn.close()
