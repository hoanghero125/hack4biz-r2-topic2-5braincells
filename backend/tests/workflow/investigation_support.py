"""Builders and readers for the stored-investigation tests (design 2.3, 4.5): values for
`WorkflowStore.record_case`, raw reads of the three tables, and the events of one investigation.

The names of `mra.workflow` that hold investigations are looked up when a builder runs, so each
test fails by itself while they do not exist."""

from __future__ import annotations

import importlib
import sqlite3
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path
from typing import TYPE_CHECKING, Any

from mra.workflow import AuditEvent, AuditEventType, SubjectType, WorkflowStore
from tests.workflow.support import MERCHANT_A, raw_connect

if TYPE_CHECKING:
    from mra.workflow import NewCase, NewCaseRun, NewInvestigation

ORDER = "O-T-1"
OTHER_ORDER = "O-T-2"
INV_ID = "inv-01234abcde56"
OTHER_INV_ID = "inv-ba98f7654e32"
RUN_ID = "run-aaaa"
OTHER_RUN_ID = "run-bbbb"
T_START = datetime(2026, 1, 5, 8, 0, 0, tzinfo=UTC)
T_END = datetime(2026, 1, 5, 8, 0, 30, tzinfo=UTC)
RULES = ("C1", "C2", "C3", "C4", "C5", "C6", "C7", "C8", "C9", "C10", "C11")
TABLES = ("investigations", "investigation_cases", "investigation_case_runs")


def attr(name: str) -> Any:
    """A public name of `mra.workflow`, looked up when the test runs."""
    return getattr(importlib.import_module("mra.workflow"), name)


def result_of(
    order: str = ORDER, text: str = "The records show a missing remittance."
) -> dict[str, object]:
    return {
        "order_id": order,
        "primary_cause": "COD_NOT_REMITTED",
        "explanation": {"vi": "Chưa đối soát.", "en": text},
    }


def fact_of(order: str = ORDER, value: object = "COD") -> dict[str, object]:
    return {
        "reference": f"{order}.payment_method",
        "record_id": order,
        "table": "orders",
        "sources": [order],
        "field": "payment_method",
        "value": value,
        "value_type": "code",
        "names_record": False,
        "labels": [],
    }


def step_of(sequence: int = 1, **changes: object) -> dict[str, object]:
    base: dict[str, object] = {
        "sequence": sequence,
        "kind": "TOOL_CALL",
        "model_served": None,
        "message_id": None,
        "stop_reason": None,
        "usage": [0, 0, 0, 0],
        "tool_name": "get_order_dossier",
        "is_error": False,
        "error": None,
        "record_ids": [ORDER],
    }
    base.update(changes)
    return base


def inv(**changes: Any) -> NewInvestigation:
    """A live, completed, servable run of `ORDER` for the tests to change."""
    order = changes.get("order_id", ORDER)
    base: dict[str, Any] = {
        "investigation_id": INV_ID,
        "order_id": order,
        "source": attr("ProposalSource").LIVE,
        "status": attr("InvestigationStatus").COMPLETED,
        "failure_class": None,
        "tier": "routine",
        "model_asked": "claude-haiku-5-5",
        "model_served": "claude-haiku-5-5",
        "effort": "medium",
        "prompt_version": "abcdef012345",
        "input_hash": "f" * 64,
        "input_tokens": 1200,
        "output_tokens": 300,
        "cache_write_tokens": 50,
        "cache_read_tokens": 700,
        "cost_microcents": 123_456,
        "result": result_of(order),
        "facts": (fact_of(order),),
        "steps": (step_of(1), step_of(2, kind="MODEL_TURN", tool_name=None, message_id="msg_1")),
        "started_at": T_START,
        "completed_at": T_END,
    }
    base.update(changes)
    made: NewInvestigation = attr("NewInvestigation")(**base)
    return made


def failed_inv(**changes: Any) -> NewInvestigation:
    base: dict[str, Any] = {
        "status": attr("InvestigationStatus").FAILED,
        "failure_class": "API_ERROR",
        "result": None,
        "facts": None,
    }
    base.update(changes)
    return inv(**base)


def rejected_inv(**changes: Any) -> NewInvestigation:
    """Completed, but the checker did not accept it: metadata only."""
    return inv(**{"result": None, "facts": None, **changes})


def rules_only_inv(**changes: Any) -> NewInvestigation:
    base: dict[str, Any] = {
        "investigation_id": "inv-rulesonly001",
        "source": attr("ProposalSource").DETERMINISTIC,
        "tier": None,
        "model_asked": None,
        "model_served": None,
        "effort": None,
        "prompt_version": None,
        "input_tokens": 0,
        "output_tokens": 0,
        "cache_write_tokens": 0,
        "cache_read_tokens": 0,
        "cost_microcents": 0,
        "steps": (),
    }
    base.update(changes)
    return inv(**base)


def case_run(**changes: Any) -> NewCaseRun:
    """A case run holding a new live run that passed and is servable."""
    base: dict[str, Any] = {
        "new": inv(),
        "reused": None,
        "servable": True,
        "disposition": "PASS",
        "outcomes": dict.fromkeys(RULES, "PASSED"),
        "issues": (),
        "owner_replaced_with": None,
        "text_replaced": False,
        "agreement": "AGREE",
    }
    base.update(changes)
    made: NewCaseRun = attr("NewCaseRun")(**base)
    return made


def unserved_run(new: NewInvestigation, **changes: Any) -> NewCaseRun:
    """A case run of a run whose text is not kept (failed or rejected)."""
    base: dict[str, Any] = {
        "new": new,
        "servable": False,
        "disposition": "REJECT",
        "outcomes": {**dict.fromkeys(RULES, "PASSED"), "C2": "FIRED"},
        "issues": (("C2", "explanation.en", "UNRESOLVED_REFERENCE"),),
        "agreement": "NOT_RUN",
    }
    base.update(changes)
    return case_run(**base)


def reused_run(investigation_id: str = INV_ID, attempt: int = 1, **changes: Any) -> NewCaseRun:
    base: dict[str, Any] = {"new": None, "reused": attr("StoredRef")(investigation_id, attempt)}
    base.update(changes)
    return case_run(**base)


def case(**changes: Any) -> NewCase:
    """A case shown live from one new live run."""
    base: dict[str, Any] = {
        "order_id": ORDER,
        "run_id": RUN_ID,
        "decision_kind": attr("DecisionKind").PROPOSAL_PLAN,
        "shown": attr("CaseShown").LIVE,
        "agreement": "AGREE",
        "escalation": (),
        "finding_facts": {"exposure_vnd": 500_000, "recheck_date": "2026-01-20"},
        "runs": (case_run(),),
        "shown_position": 1,
    }
    base.update(changes)
    made: NewCase = attr("NewCase")(**base)
    return made


def with_run(new_case: NewCase, **changes: Any) -> NewCase:
    return replace(new_case, **changes)


# --- raw reads -------------------------------------------------------------------------------


def rows(path: Path, table: str, where: str = "1 = 1", args: tuple[object, ...] = ()) -> list[Any]:
    conn = raw_connect(path)
    conn.row_factory = sqlite3.Row
    try:
        return list(conn.execute(f"SELECT * FROM {table} WHERE {where} ORDER BY rowid", args))
    finally:
        conn.close()


def counts(path: Path) -> dict[str, int]:
    conn = raw_connect(path)
    try:
        found = {t: int(conn.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]) for t in TABLES}
        found["events"] = int(conn.execute("SELECT COUNT(*) FROM audit_events").fetchone()[0])
        return found
    finally:
        conn.close()


def events_of(
    store: WorkflowStore, investigation_id: str = INV_ID, merchant: str = MERCHANT_A
) -> tuple[AuditEvent, ...]:
    return store.audit_events(merchant, SubjectType.INVESTIGATION, investigation_id)


def event_types(events: tuple[AuditEvent, ...]) -> list[AuditEventType]:
    return [e.event_type for e in events]
