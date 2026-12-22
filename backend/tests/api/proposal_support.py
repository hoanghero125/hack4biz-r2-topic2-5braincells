"""Helpers for the tests of approvals, determinations, the export pack and the creation command:
seeding a proposal from the action policy's plan, running `mra proposals create`, a changed copy of
the mini data set, and reads of the findings, proposals and audit trail through the API.

Rules every test using these keeps:

- A proposal a test reads through the API is stored by `mra.proposals.new_proposal` and
  `WorkflowStore.create_proposal` from the plan `decide` gives on the same data, or by the creation
  command; no test builds a snapshot by hand for a proposal it reads (one test does so on purpose
  to give a proposal a key the product never writes, and says so).
- A figure asserted in a test is a literal worked out from the mini README or the criterion,
  never computed by the code under test.
- Every database and every package copy is under the test's scratch folder.
- Nothing printed or asserted carries personal data of the organisers' package: ids, codes, counts
  and amounts only.
"""

import contextlib
import functools
import io
import re
import shutil
import subprocess
import sys
from collections.abc import Iterator, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from fastapi import FastAPI
from fastapi.testclient import TestClient

from mra.workflow import Actor, ActorKind, Role, WorkflowStore
from tests.api.route_support import (
    ACCOUNTANT,
    MINI_A,
    MINI_B,
    MINI_C,
    MINI_ROOT,
    OWNER,
    SECOND,
    all_pages,
    assess_run,
    build_app,
    client_of,
    user_of,
)
from tests.api.support import Json
from tests.core.package_copy import edit_rows

ONE_APPROVER = (
    "The amount is not above 1.000.000 ₫ and the books do not change, so one approver is required."
)

__all__ = [
    "ACCOUNTANT",
    "MINI_A",
    "MINI_B",
    "MINI_C",
    "MINI_ROOT",
    "ONE_APPROVER",
    "OWNER",
    "SECOND",
    "CommandRun",
    "Report",
    "actor_for",
    "approve",
    "audit_events",
    "build_app",
    "changed_copy",
    "client_of",
    "edit_cells",
    "finding_of",
    "findings_of",
    "flatten_strings",
    "merchant_of",
    "merchant_run",
    "orphan_copy",
    "plan_of",
    "proposals_in_store",
    "record_answer",
    "report_of",
    "run_create",
    "run_id_of",
    "seed_proposal",
    "store_on",
    "subprocess_create",
    "user_of",
]

SYSTEM_ID = "system"


# --- The core's own results on a package: the policy's plan, the run, the run id -----------------


@functools.cache
def _dataset(root: Path) -> Any:
    from mra.core.loader import load_dataset

    return load_dataset(root)


@functools.cache
def merchant_run(root: Path, merchant_id: str) -> Any:
    """`run_merchant` over one merchant's scope, once per process."""
    from mra.core.params import DEFAULT_PARAMS
    from mra.core.pipeline import run_merchant

    return run_merchant(_dataset(root).scope(merchant_id), DEFAULT_PARAMS)


def run_id_of(root: Path) -> str:
    """The run id `mra assess` prints for the package: the independent source of the run id."""
    return assess_run(root)[0]


def merchant_of(root: Path, order_id: str) -> str:
    """The merchant an order belongs to, read from the package's own order table."""
    for merchant_id in _dataset(root).merchant_ids():
        if order_id in {str(o) for o in merchant_run(root, str(merchant_id)).assessments}:
            return str(merchant_id)
    raise KeyError(order_id)


def plan_of(root: Path, order_id: str, answer: str | None = None) -> Any:
    """The policy's plan for an order (a `ProposalPlan`), with a person's answer when given."""
    from mra.core.params import DEFAULT_PARAMS
    from mra.core.policy import ProposalPlan, decide
    from mra.core.policy_table import Determination
    from mra.core.records import OrderId

    run = merchant_run(root, merchant_of(root, order_id))
    decision = decide(
        run,
        OrderId(order_id),
        DEFAULT_PARAMS,
        determination=None if answer is None else Determination[answer],
    )
    assert isinstance(decision, ProposalPlan), f"{order_id}: {type(decision).__name__}"
    return decision


# --- The store, opened on a test's own database -------------------------------------------------


@contextlib.contextmanager
def store_on(db: Path) -> Iterator[WorkflowStore]:
    """The workflow store on the test's database file, closed after the block."""
    store = WorkflowStore(db)
    try:
        yield store
    finally:
        store.close()


def actor_for(app: FastAPI, role: str, merchant_id: str | None = None) -> Actor:
    """The store's actor for the demo user with this role and merchant."""
    user = user_of(app, role, merchant_id)
    return Actor(
        kind=ActorKind.USER,
        actor_id=user["userId"],
        display_name=user["displayName"],
        role=Role(user["role"]),
        merchant_id=user["merchantId"],
    )


def system_actor() -> Actor:
    return Actor(ActorKind.SYSTEM, SYSTEM_ID, "System", None, None)


def seed_proposal(
    db: Path,
    root: Path,
    order_id: str,
    *,
    answer_by: Actor | None = None,
    answer: str | None = None,
) -> str:
    """Store the proposal the policy plans for an order, through `new_proposal` and the store, with
    the system as actor. When `answer` is given, a person's answer is recorded first (`answer_by`
    is who records it) and the plan is the one decided with it. Returns the proposal id."""
    from mra.proposals import SYSTEM_ACTOR, new_proposal

    merchant_id = merchant_of(root, order_id)
    plan = plan_of(root, order_id, answer)
    new = new_proposal(plan, merchant_run(root, merchant_id), run_id_of(root))
    with store_on(db) as store:
        if answer is not None:
            assert answer_by is not None
            subject = plan.determination_subject
            store.record_determination(
                merchant_id, subject, plan.cause_code, _answer_enum(answer), "seeded", answer_by
            )
        return store.create_proposal(merchant_id, new, SYSTEM_ACTOR).proposal_id


def _answer_enum(answer: str) -> Any:
    from mra.workflow import DeterminationAnswer

    return DeterminationAnswer[answer]


def record_answer(
    db: Path, merchant_id: str, subject_id: str, answer: str, by: Actor, question: str = "Q"
) -> None:
    """A determination written straight into the store (the store's own function), as a direct
    caller of the store could, outside the product's routes."""
    with store_on(db) as store:
        store.record_determination(
            merchant_id, subject_id, question, _answer_enum(answer), "direct", by
        )


def proposals_in_store(db: Path, merchant_id: str) -> tuple[Any, ...]:
    """Every proposal the store holds for a merchant, oldest first."""
    with store_on(db) as store:
        return store.list_proposals(merchant_id)


# --- Reads through the API ------------------------------------------------------------------------


def base_of(merchant_id: str) -> str:
    return f"/api/merchants/{merchant_id}"


def findings_of(client: TestClient, merchant_id: str, **params: Any) -> list[Json]:
    return all_pages(client, f"{base_of(merchant_id)}/findings", **params)


def finding_of(client: TestClient, merchant_id: str, key: str) -> Json:
    """The one finding entry whose `findingId` is `key`, or whose `orderId` is `key` and that is
    the order's primary finding (the entry the order's action rests on)."""
    entries = findings_of(client, merchant_id)
    exact = [e for e in entries if e["findingId"] == key]
    if exact:
        return exact[0]
    primary = [e for e in entries if e["orderId"] == key and e["isPrimary"]]
    assert len(primary) == 1, f"{len(primary)} primary entries for {key}"
    return primary[0]


def audit_events(client: TestClient, merchant_id: str, **params: Any) -> list[Json]:
    return all_pages(client, f"{base_of(merchant_id)}/audit-events", sortBy="sequence", **params)


def approve(
    client: TestClient,
    merchant_id: str,
    proposal_id: str,
    decision: str = "APPROVE",
    note: str | None = None,
) -> Any:
    body: dict[str, Any] = {"decision": decision}
    if note is not None:
        body["note"] = note
    return client.post(f"{base_of(merchant_id)}/proposals/{proposal_id}/approvals", json=body)


def flatten_strings(value: Any) -> Iterator[str]:
    """Every string inside a JSON value, keys excluded."""
    if isinstance(value, str):
        yield value
    elif isinstance(value, Mapping):
        for inner in value.values():
            yield from flatten_strings(inner)
    elif isinstance(value, list | tuple):
        for inner in value:
            yield from flatten_strings(inner)


# --- The creation command -------------------------------------------------------------------------


@dataclass(frozen=True)
class CommandRun:
    code: int
    out: str
    err: str


@dataclass(frozen=True)
class Report:
    """The command's printed lines, read back."""

    run_id: str
    merchants: int
    created: int
    held: int
    superseded: int
    replaced: int
    unchanged: int
    waits: int
    awaiting: int
    deferred: int
    closed: int
    reworded: int
    refused: int
    refusals: tuple[tuple[str, str, str], ...]


def run_create(data: Path, db: Path) -> CommandRun:
    """`mra proposals create --data <data> --db <db>` in this process."""
    from mra.cli import main

    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = main(["proposals", "create", "--data", str(data), "--db", str(db)])
    return CommandRun(code, out.getvalue(), err.getvalue())


def subprocess_create(data: Path, db: Path, cwd: Path) -> subprocess.CompletedProcess[str]:
    """The same command as a separate process, with a scratch working folder and no environment
    path to a database or a package."""
    import os

    env = {k: v for k, v in os.environ.items() if k not in ("MRA_DATA_DIR", "MRA_DB_PATH")}
    return subprocess.run(
        [
            sys.executable,
            "-m",
            "mra.cli",
            "proposals",
            "create",
            "--data",
            str(data),
            "--db",
            str(db),
        ],
        capture_output=True,
        text=True,
        cwd=cwd,
        env=env,
        check=False,
        timeout=600,
    )


_LINES = (
    ("run", re.compile(r"^Run ([0-9a-f]{16}): (\d+) merchants$")),
    ("created", re.compile(r"^Created (\d+) proposals, (\d+) of them held for a determination$")),
    (
        "superseded",
        re.compile(
            r"^Superseded (\d+) proposals whose finding changed or is no longer found"
            r" \((\d+) of them replaced\)$"
        ),
    ),
    ("unchanged", re.compile(r"^Already stored and unchanged: (\d+)$")),
    (
        "not_stored",
        re.compile(r"^Not stored: (\d+) waits, (\d+) awaiting a person's answer, (\d+) deferred$"),
    ),
    ("closed", re.compile(r"^Closed (\d+) sent claims on a matching bank credit$")),
    ("reworded", re.compile(r"^Reworded the draft of (\d+) proposals awaiting a decision$")),
    ("refused", re.compile(r"^Refused: (\d+)$")),
)
_REFUSAL = re.compile(r"^\s+(\S+) (\S+): (\w+)$")


def report_of(out: str) -> Report:
    """Read the command's lines back; each of the seven lines must be there exactly once, in the
    order the command documents, with no other line but the refusals after `Refused`."""
    lines = out.rstrip("\n").split("\n")
    found: dict[str, tuple[str, ...]] = {}
    refusals: list[tuple[str, str, str]] = []
    expected = iter(_LINES)
    pending = next(expected, None)
    for line in lines:
        if pending is not None:
            name, pattern = pending
            match = pattern.match(line)
            assert match, f"the line {line!r} is not the expected {name} line"
            found[name] = match.groups()
            pending = next(expected, None)
            continue
        refusal = _REFUSAL.match(line)
        assert refusal, f"an unexpected line after Refused: {line!r}"
        refusals.append((refusal[1], refusal[2], refusal[3]))
    assert pending is None, f"the output ends before the {pending[0]} line"
    run, created, superseded = found["run"], found["created"], found["superseded"]
    not_stored = found["not_stored"]
    return Report(
        run_id=run[0],
        merchants=int(run[1]),
        created=int(created[0]),
        held=int(created[1]),
        superseded=int(superseded[0]),
        replaced=int(superseded[1]),
        unchanged=int(found["unchanged"][0]),
        waits=int(not_stored[0]),
        awaiting=int(not_stored[1]),
        deferred=int(not_stored[2]),
        closed=int(found["closed"][0]),
        reworded=int(found["reworded"][0]),
        refused=int(found["refused"][0]),
        refusals=tuple(refusals),
    )


# --- A changed copy of the mini data set ----------------------------------------------


def edit_cells(dst: Path, file: str, key_column: str, key: str, changes: Mapping[str, str]) -> Path:
    """Change cells of the one row of `file` (under `data/`, found by `key_column`, never by
    position) in a copy of the mini data set at `dst`, and write the file's new MD5 into the copy's
    manifest, so the loader accepts it. The folder is made on the first call."""
    if not dst.exists():
        shutil.copytree(MINI_ROOT, dst)

    def edit(rows: list[list[str]]) -> list[list[str]]:
        header = rows[0]
        key_at = header.index(key_column)
        hit = [row for row in rows[1:] if row[key_at] == key]
        assert len(hit) == 1, f"{len(hit)} rows with {key_column} {key} in {file}"
        for column, value in changes.items():
            hit[0][header.index(column)] = value
        return rows

    edit_rows(dst, file, edit)
    return dst


def changed_copy(dst: Path) -> Path:
    """A copy of mini in which the books of ORD-0009 are stamped one hour later (the last update of
    its receivable row); no amount changes. Every order keeps its finding and its plan, and none is
    sent to a person. The package's manifest digest, and so the run id, differs from mini's, which
    is what makes a stored proposal read changed."""
    return edit_cells(
        dst,
        "data/ar_subledger.csv",
        "order_id",
        "ORD-0009",
        {"updated_at": "2026-12-02T21:00:00+07:00"},
    )


def orphan_copy(dst: Path) -> Path:
    """A copy of mini in which the books of ORD-0009 carry the fee the provider charged (6,000
    booked, no open receivable): the order is matched and its finding no longer holds."""
    edit_cells(
        dst,
        "data/ar_subledger.csv",
        "order_id",
        "ORD-0009",
        {"fee_booked_vnd": "6000", "open_ar_vnd": "0"},
    )
    return dst
