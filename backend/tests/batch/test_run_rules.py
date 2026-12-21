"""What a batch run may do and what it reports (AC-121, AC-122): it writes investigations as the
agent and nothing else of the workflow (no proposal, approval, determination or consent), and its
report adds up the cost and the tokens of the runs it made. The criteria are in
`ACCEPTANCE_STORE.md` in this folder."""

import ast
import sqlite3
from pathlib import Path

from mra.workflow import ActorKind, AuditEventType
from mra.workflow.types import Actor
from tests.batch.run_support import (
    GOOD_ORDERS,
    OTHER_RUN_ID,
    RUN_ID,
    OrderClient,
    batch,
    case_cost,
    good_answer,
    investigation_rows,
    merchant_id,
    open_store,
    other_cause_answer,
    partial_answer,
)
from tests.workflow.support import new_proposal

SRC = Path(__file__).resolve().parents[2] / "src" / "mra"
TABLES = ("proposals", "approvals", "determinations", "consents")
INVESTIGATION_EVENTS = {
    AuditEventType.INVESTIGATION_COMPLETED,
    AuditEventType.CHECK_REPORTED,
    AuditEventType.AGREEMENT_COMPUTED,
}
FORBIDDEN = {
    "record_determination",
    "record_determination_and_propose",
    "create_proposal",
    "create_proposal_unless_live",
    "export",
    "append_event",
    "supersede_if_changed",
    "record_consent",
    "DeterminationAnswer",
}
ALLOWED_STORE_CALLS = {"record_case", "reusable_investigations", "latest_case"}


def snapshot(path: Path) -> dict[str, list[tuple[object, ...]]]:
    conn = sqlite3.connect(path, isolation_level=None)
    try:
        return {
            t: [tuple(r) for r in conn.execute(f"SELECT * FROM {t} ORDER BY rowid")] for t in TABLES
        }
    finally:
        conn.close()


# --- AC-121: only what it may ---------------------------------------------------------------------


def test_ac121_every_event_of_a_run_is_the_agents_and_no_other_table_changes(
    tmp_path: Path,
) -> None:
    store = open_store(tmp_path)
    owner = Actor(ActorKind.AGENT, "AGENT-SETUP", "Setup Agent", None, merchant_id())
    store.create_proposal(merchant_id(), new_proposal(), owner)
    before_events = len(store.audit_events(merchant_id()))
    before = snapshot(tmp_path / "workflow.sqlite3")
    assert before["proposals"]

    answers = {
        GOOD_ORDERS[1]: other_cause_answer(GOOD_ORDERS[1]),
        GOOD_ORDERS[2]: partial_answer(GOOD_ORDERS[2]),
    }
    report = batch(store, GOOD_ORDERS[:4], OrderClient(answers=answers))
    views = [store.latest_case(merchant_id(), str(o.order_id), RUN_ID) for o in report.outcomes]
    assert {v.agreement for v in views if v is not None} >= {"AGREE", "DISAGREE", "PARTIAL"}

    events = store.audit_events(merchant_id())[before_events:]
    assert events and {e.event_type for e in events} <= INVESTIGATION_EVENTS
    assert {e.actor_kind for e in events} == {ActorKind.AGENT}
    assert {e.merchant_id for e in events} == {merchant_id()}
    assert snapshot(tmp_path / "workflow.sqlite3") == before
    assert store.verify_chain().ok


def names_in(path: Path) -> set[str]:
    found: set[str] = set()
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Name):
            found.add(node.id)
        elif isinstance(node, ast.Attribute):
            found.add(node.attr)
        elif isinstance(node, ast.alias):
            found.add(node.name.split(".")[-1])
        elif isinstance(node, ast.FunctionDef | ast.ClassDef):
            found.add(node.name)
    return found


def store_calls_in(path: Path) -> set[str]:
    """The attributes taken from anything that is called `store`."""
    calls: set[str] = set()
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if not isinstance(node, ast.Attribute):
            continue
        holder = node.value
        if (isinstance(holder, ast.Name) and holder.id == "store") or (
            isinstance(holder, ast.Attribute) and holder.attr in ("store", "_store")
        ):
            calls.add(node.attr)
    return calls


def test_ac121_no_file_of_the_batch_names_a_function_that_decides_or_proposes_or_exports() -> None:
    files = sorted((SRC / "batch").glob("*.py"))
    assert {f.name for f in files} >= {"case.py", "smoke.py", "run.py", "stored.py"}
    for path in files:
        assert names_in(path) & FORBIDDEN == set(), path.name


def test_ac121_the_only_store_methods_the_batch_calls_are_those_of_the_investigations() -> None:
    used: set[str] = set()
    for path in sorted((SRC / "batch").glob("*.py")):
        used |= store_calls_in(path)
    assert used == ALLOWED_STORE_CALLS


# --- AC-122: the report's cost ------------------------------------------------------


def test_ac122_the_cost_and_the_tokens_are_the_sums_over_the_new_live_runs(tmp_path: Path) -> None:
    store = open_store(tmp_path)
    # an answer about another order fails (WRONG_ORDER) after a whole conversation, so it costs,
    # and a failure of that kind is not run again
    broken = good_answer("ORD-0043")
    client = OrderClient(answers={"ORD-0046": broken})
    report = batch(store, ["ORD-0043", "ORD-0046"], client)
    path = tmp_path / "workflow.sqlite3"
    live = investigation_rows(path, "source = 'LIVE'")
    assert len(live) == 2 and sorted(r["status"] for r in live) == ["COMPLETED", "FAILED"]
    assert [r["failure_class"] for r in live if r["status"] == "FAILED"] == ["WRONG_ORDER"]
    assert [o.cost_microcents for o in report.outcomes] == [case_cost(), case_cost()]
    assert report.cost_microcents == sum(r["cost_microcents"] for r in live) == 2 * case_cost()
    assert report.usage.input_tokens == sum(r["input_tokens"] for r in live) == 400
    assert report.usage.output_tokens == sum(r["output_tokens"] for r in live) == 40
    assert report.usage.cache_creation_input_tokens == 0
    assert report.usage.cache_read_input_tokens == 0
    assert sum(o.usage.output_tokens for o in report.outcomes) == 40


def test_ac122_a_reused_run_costs_nothing_and_adds_no_tokens(tmp_path: Path) -> None:
    store = open_store(tmp_path)
    # an answer about another order: WRONG_ORDER, not run again
    answers = {"ORD-0046": good_answer("ORD-0043")}
    batch(store, ["ORD-0043", "ORD-0046"], OrderClient(answers=answers))
    failed = investigation_rows(tmp_path / "workflow.sqlite3", "status = 'FAILED'")
    assert [r["failure_class"] for r in failed] == ["WRONG_ORDER"]
    client = OrderClient(answers=answers)
    report = batch(store, ["ORD-0043", "ORD-0046"], client, run_id=OTHER_RUN_ID)
    assert client.orders_asked == ["ORD-0046"]
    reused, asked = report.outcomes
    assert reused.cost_microcents == 0 and reused.usage.input_tokens == 0
    assert asked.cost_microcents == case_cost()
    assert report.cost_microcents == case_cost()
    assert report.usage.input_tokens == 200 and report.usage.output_tokens == 20
    second_attempts = investigation_rows(tmp_path / "workflow.sqlite3", "attempt = 2")
    assert [r["cost_microcents"] for r in second_attempts] == [case_cost()]
