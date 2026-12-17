"""Read the stored runs of the agent for the evaluation report, and nothing else.

The database is opened read-only (SQLite `mode=ro`, `query_only`), so a reader cannot change it or
create it. Only the columns the report counts are selected: never a stored answer, a fact, a step,
an issue, or an input hash. Order and merchant ids are read to join a case with the core's finding
and are not written anywhere.
"""

from __future__ import annotations

import json
import sqlite3
from collections.abc import Mapping
from datetime import datetime, timedelta
from pathlib import Path

from mra.agent.types import FailureClass, Tier
from mra.agent_eval import CaseFacts, RunFacts
from mra.guard.checker import Agreement, Disposition, Rule, RuleOutcome
from mra.workflow import CaseShown, InvestigationStatus, ProposalSource

TABLES = ("investigations", "investigation_cases", "investigation_case_runs")
_ONE_MICROSECOND = timedelta(microseconds=1)


class StoreUnreadable(Exception):
    """The file is not a workflow database, or holds a value this version does not know."""


class StoreRead:
    """What the store holds for one rule run: the run ids it holds, the latest case of each order
    of the run, and the earlier cases of an order that a later case replaced."""

    def __init__(
        self,
        run_ids: frozenset[str],
        latest: Mapping[tuple[str, str], CaseFacts],
        earlier: tuple[CaseFacts, ...],
    ) -> None:
        self.run_ids = run_ids
        self.latest = latest
        self.earlier = earlier


def _connect(path: Path) -> sqlite3.Connection:
    connection = sqlite3.connect(f"{path.resolve().as_uri()}?mode=ro", uri=True)
    connection.execute("PRAGMA query_only = ON")
    connection.row_factory = sqlite3.Row
    return connection


def _duration_us(started: str, completed: str) -> int:
    return (datetime.fromisoformat(completed) - datetime.fromisoformat(started)) // _ONE_MICROSECOND


def _run(row: sqlite3.Row) -> RunFacts:
    outcomes = json.loads(row["outcomes"])
    failure = row["failure_class"]
    tier = row["tier"]
    return RunFacts(
        source=ProposalSource(row["source"]),
        status=InvestigationStatus(row["status"]),
        failure_class=None if failure is None else FailureClass(failure),
        tier=None if tier is None else Tier(tier),
        model_asked=row["model_asked"],
        model_served=row["model_served"],
        effort=row["effort"],
        prompt_version=row["prompt_version"],
        input_tokens=row["input_tokens"],
        output_tokens=row["output_tokens"],
        cache_write_tokens=row["cache_write_tokens"],
        cache_read_tokens=row["cache_read_tokens"],
        cost_microcents=row["cost_microcents"],
        duration_us=_duration_us(row["started_at"], row["completed_at"]),
        run_key=(row["merchant_id"], row["investigation_id"], row["attempt"]),
        disposition=Disposition(row["disposition"]),
        outcomes={Rule(rule): RuleOutcome(outcome) for rule, outcome in outcomes.items()},
        text_replaced=bool(row["text_replaced"]),
        agreement=Agreement(row["run_agreement"]),
    )


def read_store(path: Path, run_id: str) -> StoreRead:
    """The stored cases of rule run `run_id`. A case of an order is the latest when no case of the
    same order and run was recorded after it (by time, then by row, as the store orders them)."""
    try:
        connection = _connect(path)
    except sqlite3.Error as error:
        raise StoreUnreadable("the workflow database cannot be opened") from error
    try:
        present = {
            row["name"]
            for row in connection.execute("SELECT name FROM sqlite_master WHERE type = 'table'")
        }
        if not set(TABLES) <= present:
            raise StoreUnreadable("not a workflow database")
        run_ids = frozenset(
            row["run_id"]
            for row in connection.execute("SELECT DISTINCT run_id FROM investigation_cases")
        )
        runs: dict[str, list[RunFacts]] = {}
        for row in connection.execute(
            "SELECT r.case_id, r.disposition, r.outcomes, r.text_replaced,"
            " r.agreement AS run_agreement, i.merchant_id,"
            " i.investigation_id, i.attempt, i.source, i.status, i.failure_class, i.tier,"
            " i.model_asked, i.model_served, i.effort, i.prompt_version, i.input_tokens,"
            " i.output_tokens, i.cache_write_tokens, i.cache_read_tokens, i.cost_microcents,"
            " i.started_at, i.completed_at"
            " FROM investigation_case_runs r JOIN investigations i"
            " ON i.merchant_id = r.merchant_id AND i.investigation_id = r.investigation_id"
            " AND i.attempt = r.attempt ORDER BY r.case_id, r.position"
        ):
            runs.setdefault(row["case_id"], []).append(_run(row))
        cases = connection.execute(
            "SELECT case_id, merchant_id, order_id, shown, agreement, escalation"
            " FROM investigation_cases WHERE run_id = ? ORDER BY recorded_at, rowid",
            (run_id,),
        ).fetchall()
    except (sqlite3.Error, ValueError, KeyError, TypeError) as error:
        # the class name only: a stored value is not echoed
        raise StoreUnreadable(f"the stored runs cannot be read ({type(error).__name__})") from error
    finally:
        connection.close()
    ordered: dict[tuple[str, str], list[CaseFacts]] = {}
    for row in cases:
        key = (row["merchant_id"], row["order_id"])
        try:
            fact = CaseFacts(
                key=key,
                shown=CaseShown(row["shown"]),
                agreement=Agreement(row["agreement"]),
                escalation=tuple(str(item) for item in json.loads(row["escalation"])),
                runs=tuple(runs.get(row["case_id"], ())),
            )
        except (ValueError, TypeError) as error:
            raise StoreUnreadable(
                f"the stored cases cannot be read ({type(error).__name__})"
            ) from error
        ordered.setdefault(key, []).append(fact)
    return StoreRead(
        run_ids,
        {key: found[-1] for key, found in ordered.items()},
        tuple(case for found in ordered.values() for case in found[:-1]),
    )
