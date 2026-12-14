"""Builders, actors and recomputation helpers shared by the workflow store tests."""

import hashlib
import importlib
import json
import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any, cast

from mra.workflow import (
    Actor,
    ActorKind,
    ApprovalRule,
    AuditEvent,
    Component,
    ComponentKind,
    Decision,
    DeterminationAnswer,
    NewProposal,
    Proposal,
    ProposalSource,
    ProposalState,
    RecipientKind,
    Role,
    WorkflowStore,
)

MERCHANT_A = "M-TEST-A"
MERCHANT_B = "M-TEST-B"

START = datetime(2026, 1, 5, 9, 0, 0, tzinfo=UTC)

OWNER_A = Actor(ActorKind.USER, "U-OWNER-A", "Owner A", Role.MERCHANT_OWNER, MERCHANT_A)
ACCOUNTANT_A = Actor(
    ActorKind.USER, "U-ACCOUNTANT-A", "Accountant A", Role.MERCHANT_ACCOUNTANT, MERCHANT_A
)
SECOND_A = Actor(
    ActorKind.USER, "U-SECOND-A", "Second Approver A", Role.SECOND_APPROVER, MERCHANT_A
)
OWNER_B = Actor(ActorKind.USER, "U-OWNER-B", "Owner B", Role.MERCHANT_OWNER, MERCHANT_B)
ACCOUNTANT_B = Actor(
    ActorKind.USER, "U-ACCOUNTANT-B", "Accountant B", Role.MERCHANT_ACCOUNTANT, MERCHANT_B
)
BANK = Actor(ActorKind.USER, "U-BANK-1", "Bank Staff 1", Role.BANK_STAFF, None)
AGENT = Actor(ActorKind.AGENT, "AGENT-1", "Review Agent", None, MERCHANT_A)
SYSTEM = Actor(ActorKind.SYSTEM, "SYSTEM", "System", None, None)

AGENT_WITH_ROLE = Actor(ActorKind.AGENT, "AGENT-2", "Role Agent", Role.MERCHANT_OWNER, MERCHANT_A)
SYSTEM_WITH_ROLE = Actor(
    ActorKind.SYSTEM, "SYSTEM-2", "Role System", Role.MERCHANT_OWNER, MERCHANT_A
)
BANK_WITH_MERCHANT = Actor(ActorKind.USER, "U-BANK-2", "Bank Staff 2", Role.BANK_STAFF, MERCHANT_A)
AGENT_B = Actor(ActorKind.AGENT, "AGENT-B", "Agent B", None, MERCHANT_B)
SYSTEM_B = Actor(ActorKind.SYSTEM, "SYSTEM-B", "System B", None, MERCHANT_B)
OWNER_NO_MERCHANT = Actor(ActorKind.USER, "U-OWNER-X", "Owner X", Role.MERCHANT_OWNER, None)
ACCOUNTANT_NO_MERCHANT = Actor(
    ActorKind.USER, "U-ACCOUNTANT-X", "Accountant X", Role.MERCHANT_ACCOUNTANT, None
)
SECOND_NO_MERCHANT = Actor(
    ActorKind.USER, "U-SECOND-X", "Second Approver X", Role.SECOND_APPROVER, None
)
NO_ROLE_USER = Actor(ActorKind.USER, "U-NOROLE-A", "No Role A", None, MERCHANT_A)

RULE_TEXT = "Single approval: the amount is within the limit and the books are not changed."


class FixedClock:
    """A clock that returns one instant until it is advanced."""

    def __init__(self) -> None:
        self.now = START

    def __call__(self) -> datetime:
        return self.now

    def advance(self, seconds: int = 60) -> None:
        self.now = self.now + timedelta(seconds=seconds)


def component(**changes: Any) -> Component:
    base = Component(
        kind=ComponentKind.CLAIM,
        recipient_kind=RecipientKind.PROVIDER,
        recipient_ref="PROV-TEST",
        owner_team="Finance",
        amount_vnd=500_000,
        changes_books=False,
    )
    return replace(base, **changes)


def new_proposal(**changes: Any) -> NewProposal:
    base = NewProposal(
        finding_ids=("F-TEST-1",),
        components=(component(),),
        action_amount_vnd=500_000,
        approvals_required=1,
        approval_rule=ApprovalRule.SINGLE_APPROVAL,
        approval_rule_text=RULE_TEXT,
        finding_snapshot={"finding_id": "F-TEST-1", "shortfall_vnd": 500_000, "orders": ["O-T-1"]},
        draft_vi="Bản nháp thử nghiệm",
        draft_en="Test draft",
        source=ProposalSource.DETERMINISTIC,
    )
    changed = replace(base, **changes)
    # Unless the caller names the rule, give the rule that matches the count and the components.
    if "approval_rule" not in changes:
        books = any(c.changes_books for c in changed.components)
        if "approvals_required" not in changes and books:
            changed = replace(changed, approvals_required=2)
        if changed.approvals_required == 1:
            rule = ApprovalRule.SINGLE_APPROVAL
        else:
            rule = ApprovalRule.CHANGES_BOOKS if books else ApprovalRule.AMOUNT_ABOVE_THRESHOLD
        changed = replace(changed, approval_rule=rule)
    return changed


def mislinked_proposal(subject: str = "F-MISLINK", **changes: Any) -> NewProposal:
    """A proposal for one finding that spans two orders and needs a determination."""
    snapshot: dict[str, object] = {
        "finding_id": subject,
        "orders": ["O-T-1", "O-T-2"],
        "payment_ref": "PAY-T-1",
    }
    return new_proposal(
        finding_ids=(subject,),
        finding_snapshot=snapshot,
        determination_subject=subject,
        **changes,
    )


def customer_component(**changes: Any) -> Component:
    base: dict[str, Any] = {
        "kind": ComponentKind.REFUND_CUSTOMER,
        "recipient_kind": RecipientKind.CUSTOMER,
        "recipient_ref": "CUST-TEST-1",
        "owner_team": "Support",
    }
    base.update(changes)
    return component(**base)


def n_events(store: WorkflowStore, merchant_id: str = MERCHANT_A) -> int:
    return len(store.audit_events(merchant_id))


def agent_for(merchant_id: str) -> Actor:
    """The agent bound to the given merchant."""
    return AGENT if merchant_id == MERCHANT_A else AGENT_B


def make_state(
    store: WorkflowStore,
    state: ProposalState,
    merchant_id: str = MERCHANT_A,
    *,
    subject: str = "F-STATE",
    approvals_required: int = 1,
) -> Proposal:
    """Create a proposal and walk it to `state` by the public operations only."""
    owner = OWNER_A if merchant_id == MERCHANT_A else OWNER_B
    if state in (ProposalState.NEEDS_DETERMINATION, ProposalState.DEFERRED):
        waiting = store.create_proposal(
            merchant_id, mislinked_proposal(subject), agent_for(merchant_id)
        )
        if state is ProposalState.DEFERRED:
            store.record_determination(
                merchant_id,
                subject,
                "Which link holds?",
                DeterminationAnswer.DEFER,
                "Unsure",
                owner,
            )
        return store.get_proposal(merchant_id, waiting.proposal_id)
    required = 2 if state is ProposalState.AWAITING_SECOND else approvals_required
    proposal = store.create_proposal(
        merchant_id,
        new_proposal(
            approvals_required=required,
            finding_snapshot={"finding_id": subject, "v": 1},
            finding_ids=(subject,),
        ),
        agent_for(merchant_id),
    )
    pid = proposal.proposal_id
    if state is ProposalState.PROPOSED:
        return proposal
    if state is ProposalState.AWAITING_SECOND:
        return store.decide(merchant_id, pid, owner, Decision.APPROVE)
    if state is ProposalState.REJECTED:
        return store.decide(merchant_id, pid, owner, Decision.REJECT, "Not needed")
    if state is ProposalState.SUPERSEDED:
        return store.supersede_if_changed(merchant_id, pid, "0" * 64, SYSTEM)
    approved = store.decide(merchant_id, pid, owner, Decision.APPROVE)
    if state is ProposalState.APPROVED:
        return approved
    assert state is ProposalState.EXPORTED
    store.export(merchant_id, pid, owner)
    return store.get_proposal(merchant_id, pid)


def canonical(obj: object) -> str:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def sha256_hex(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def snapshot_hash(snapshot: dict[str, object]) -> str:
    return sha256_hex(canonical(snapshot))


def event_hash(event: AuditEvent) -> str:
    """The hash of an event recomputed from its fields, independently of the store."""
    body = {
        "sequence": event.sequence,
        "occurred_at": event.occurred_at.isoformat(),
        "actor_kind": event.actor_kind.value,
        "actor_id": event.actor_id,
        "actor_display_name": event.actor_display_name,
        "actor_role": event.actor_role.value if event.actor_role is not None else None,
        "merchant_id": event.merchant_id,
        "event_type": event.event_type.value,
        "subject_type": event.subject_type.value,
        "subject_id": event.subject_id,
        "payload": event.payload,
        "previous_hash": event.previous_hash,
    }
    return sha256_hex(canonical(body))


def raw_connect(path: Path) -> sqlite3.Connection:
    """A plain connection to the database file, in autocommit mode."""
    return sqlite3.connect(path, isolation_level=None)


def drop_all_triggers(path: Path) -> None:
    conn = raw_connect(path)
    try:
        names = [r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='trigger'")]
        for name in names:
            conn.execute(f'DROP TRIGGER "{name}"')
    finally:
        conn.close()


@contextmanager
def without_triggers(path: Path) -> Iterator[sqlite3.Connection]:
    """A raw connection with every trigger dropped; the triggers are put back as they were."""
    conn = raw_connect(path)
    saved = conn.execute("SELECT name, sql FROM sqlite_master WHERE type = 'trigger'").fetchall()
    try:
        for name, _ in saved:
            conn.execute(f'DROP TRIGGER "{name}"')
        yield conn
    finally:
        for _, sql in saved:
            conn.execute(sql)
        conn.close()


def rewrite_trail(conn: sqlite3.Connection, events: tuple[AuditEvent, ...], start: int) -> None:
    """Change the actor of the event at `start`, then recompute every later hash and link."""
    previous = events[start - 2].hash if start > 1 else None
    for event in events[start - 1 :]:
        changed = replace(event, previous_hash=previous)
        if event.sequence == start:
            changed = replace(changed, actor_id="U-REWRITTEN")
        previous = event_hash(changed)
        conn.execute(
            "UPDATE audit_events SET actor_id = ?, previous_hash = ?, hash = ? WHERE sequence = ?",
            (changed.actor_id, changed.previous_hash, previous, event.sequence),
        )


def chain_head(sequence: int, hash_: str) -> Any:
    """A `ChainHead`, looked up when the test runs."""
    return workflow_attr("ChainHead")(sequence, hash_)


def head_of(event: AuditEvent) -> Any:
    return chain_head(event.sequence, event.hash)


def workflow_attr(name: str) -> Any:
    """A public name of `mra.workflow`, looked up when the test runs."""
    return getattr(importlib.import_module("mra.workflow"), name)


def raw_insert_approval(path: Path, proposal_id: str, actor: Actor, decision: str) -> None:
    """Add an approvals row outside the store, as someone with write access to the file could."""
    conn = raw_connect(path)
    try:
        conn.execute(
            "INSERT INTO approvals (proposal_id, user_id, display_name, role, decision, note,"
            " decided_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (
                proposal_id,
                actor.actor_id,
                actor.display_name,
                actor.role.value if actor.role else "",
                decision,
                None if decision == "APPROVE" else "forged",
                START.isoformat(),
            ),
        )
    finally:
        conn.close()


def list_by_finding(
    store: WorkflowStore,
    merchant_id: str,
    finding_id: str,
    state: ProposalState | None = None,
) -> tuple[Proposal, ...]:
    """`list_proposals` narrowed to one finding."""
    listed: tuple[Proposal, ...] = cast(Any, store).list_proposals(
        merchant_id, state, finding_id=finding_id
    )
    return listed


def file_digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def count_rows(path: Path, table: str) -> int:
    conn = raw_connect(path)
    try:
        row = conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()
        return int(row[0])
    finally:
        conn.close()
