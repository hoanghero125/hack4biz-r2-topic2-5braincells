"""The SQLite store behind proposals, approvals, determinations, consent and the audit trail."""

import json
import os
import sqlite3
import uuid
from collections.abc import Callable, Iterator, Mapping
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path
from types import TracebackType
from typing import Self

from mra.core.calendar import local_time
from mra.core.closure import closure_kind as core_closure_kind
from mra.core.params import DEFAULT_CASE_PARAMS, DEFAULT_PARAMS
from mra.workflow.audit import Row, check_chain, query_rows
from mra.workflow.audit import event_of_row as _event
from mra.workflow.credit_match import (
    CreditMatchDecision,
    CreditMatchState,
    standing_decisions,
    states_of,
)
from mra.workflow.db import (
    MAX_JSON_DEPTH,
    MAX_JSON_INT,
    MAX_SNAPSHOT_DEPTH,
    SCHEMA,
    SCHEMA_OBJECTS,
    canonical_json,
    default_db_path,
    json_value_problem,
    missing_proposal_columns,
    sha256_hex,
    snapshot_identity_hash,
)
from mra.workflow.errors import (
    AlreadyDecided,
    BooksNeedSecondPerson,
    DeterminationRequired,
    InvalidInput,
    InvalidState,
    NotAWorkflowDatabase,
    NotFound,
    RoleNotAllowed,
    SecondApproverMustDiffer,
    StaleFinding,
    WorkflowError,
)
from mra.workflow.types import (
    Actor,
    ActorKind,
    Approval,
    ApprovalRule,
    AuditEvent,
    AuditEventType,
    CaseShown,
    CaseView,
    ChainHead,
    ChainReport,
    CloseBasis,
    ClosureKind,
    Component,
    ComponentKind,
    Consent,
    ConsentDecision,
    ConsentPurpose,
    ConsentStatus,
    CreditSeen,
    Decision,
    DecisionKind,
    Determination,
    DeterminationAnswer,
    ExportPack,
    InvestigationStatus,
    InvestigationView,
    LegRecord,
    LegStatus,
    NewCase,
    NewCaseRun,
    NewInvestigation,
    NewProposal,
    Proposal,
    ProposalSource,
    ProposalState,
    RecipientKind,
    RecordedCase,
    ReplyOutcome,
    ReplyRecord,
    Role,
    StoredCheck,
    StoredInvestigation,
    SubjectType,
    as_enum,
    check_id,
    check_text,
)

BUSY_TIMEOUT_SECONDS = 5.0
DECIDERS = (Role.MERCHANT_OWNER, Role.MERCHANT_ACCOUNTANT, Role.SECOND_APPROVER)
DETERMINERS = (Role.MERCHANT_OWNER, Role.MERCHANT_ACCOUNTANT)
# Who prepares and follows a case: sends it, records the partner's reply, marks the legs, resubmits.
PREPARERS = (Role.MERCHANT_OWNER, Role.MERCHANT_ACCOUNTANT)
SENDABLE = (ProposalState.APPROVED, ProposalState.EXPORTED)
CONSENTERS = (Role.MERCHANT_OWNER,)
CUSTOMER_KINDS = (ComponentKind.REFUND_CUSTOMER, ComponentKind.COLLECT_FROM_CUSTOMER)
OPEN_STATES = (ProposalState.PROPOSED, ProposalState.AWAITING_SECOND)
APPENDABLE = (
    AuditEventType.INVESTIGATION_COMPLETED,
    AuditEventType.CHECK_REPORTED,
    AuditEventType.AGREEMENT_COMPUTED,
    AuditEventType.RECOMMENDATION_GENERATED,
)


class _CommitThenRaise(Exception):
    """Inside a write: commit what was written so far, then raise `error`."""

    def __init__(self, error: WorkflowError) -> None:
        super().__init__(str(error))
        self.error = error


def _iso(moment: datetime) -> str:
    return moment.isoformat()


def _is_money(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool) and 0 <= value <= MAX_JSON_INT


def _merchant(value: object) -> None:
    check_id("merchant_id", value)


def _nonempty(name: str, value: object) -> None:
    if not isinstance(value, str) or not value:
        raise InvalidInput(f"{name} is empty")


def _validate_new(new: NewProposal) -> None:
    if type(new.approvals_required) is not int or new.approvals_required not in (1, 2):
        raise InvalidInput("approvals_required must be 1 or 2")
    if not _is_money(new.action_amount_vnd):
        raise InvalidInput(
            f"action_amount_vnd must be a whole number of VND from 0 to {MAX_JSON_INT}"
        )
    if not new.components:
        raise InvalidInput("components is empty")
    if len(set(new.finding_ids)) != len(new.finding_ids):
        raise InvalidInput("finding_ids has a duplicate")
    if any(not _is_money(c.amount_vnd) for c in new.components):
        raise InvalidInput(
            f"a component amount must be a whole number of VND from 0 to {MAX_JSON_INT}"
        )
    if not new.approval_rule_text.strip():
        raise InvalidInput("approval_rule_text is empty")
    if new.approval_rule is ApprovalRule.SINGLE_APPROVAL and new.approvals_required != 1:
        raise InvalidInput("SINGLE_APPROVAL needs approvals_required 1")
    if new.approval_rule is not ApprovalRule.SINGLE_APPROVAL and new.approvals_required != 2:
        raise InvalidInput(f"{new.approval_rule.value} needs approvals_required 2")
    if any(c.kind is ComponentKind.BOOK_CORRECTION and not c.changes_books for c in new.components):
        raise InvalidInput("a book correction must be marked as changing the books")
    if new.approvals_required == 1 and any(c.changes_books for c in new.components):
        raise InvalidInput("a change to the books needs two approvals")
    threshold = DEFAULT_PARAMS.second_approver_threshold_vnd.value
    if new.approvals_required == 1 and new.action_amount_vnd > threshold:
        raise InvalidInput(f"an action above VND {threshold:,} needs two approvals")
    if not isinstance(new.finding_snapshot, dict):
        raise InvalidInput("finding_snapshot must be an object")
    problem = json_value_problem(new.finding_snapshot, MAX_SNAPSHOT_DEPTH)
    if problem is not None:
        raise InvalidInput(f"finding_snapshot {problem}")
    try:
        canonical_json(new.finding_snapshot)
    except (TypeError, ValueError, RecursionError) as exc:
        raise InvalidInput(f"finding_snapshot is not JSON: {type(exc).__name__}") from exc


def _addressed_to_customer(component: Component) -> bool:
    return component.recipient_kind is RecipientKind.CUSTOMER or component.kind in CUSTOMER_KINDS


def _components_json(components: tuple[Component, ...]) -> str:
    return json.dumps(
        [
            {
                "kind": c.kind.value,
                "recipient_kind": c.recipient_kind.value,
                "recipient_ref": c.recipient_ref,
                "owner_team": c.owner_team,
                "amount_vnd": c.amount_vnd,
                "changes_books": c.changes_books,
            }
            for c in components
        ],
        ensure_ascii=False,
    )


def _components_from(text: str) -> tuple[Component, ...]:
    return tuple(
        Component(
            kind=ComponentKind(d["kind"]),
            recipient_kind=RecipientKind(d["recipient_kind"]),
            recipient_ref=d["recipient_ref"],
            owner_team=d["owner_team"],
            amount_vnd=d["amount_vnd"],
            changes_books=d["changes_books"],
        )
        for d in json.loads(text)
    )


def _approval(row: Row) -> Approval:
    return Approval(
        proposal_id=str(row["proposal_id"]),
        user_id=str(row["user_id"]),
        display_name=str(row["display_name"]),
        role=Role(row["role"]),
        decision=Decision(row["decision"]),
        note=row["note"],
        decided_at=datetime.fromisoformat(row["decided_at"]),
    )


def _leg(row: Row) -> LegRecord:
    return LegRecord(
        leg=str(row["leg"]),
        status=LegStatus(row["status"]),
        note=row["note"],
        user_id=str(row["user_id"]),
        display_name=str(row["display_name"]),
        role=Role(row["role"]),
        recorded_at=datetime.fromisoformat(row["recorded_at"]),
    )


def _reply(row: Row) -> ReplyRecord:
    return ReplyRecord(
        outcome=ReplyOutcome(row["outcome"]),
        note=str(row["note"]),
        user_id=str(row["user_id"]),
        display_name=str(row["display_name"]),
        role=Role(row["role"]),
        recorded_at=datetime.fromisoformat(row["recorded_at"]),
    )


def _closure_kind(components: tuple[Component, ...], snapshot: object) -> ClosureKind:
    """How a proposal closes, decided by the core from its cause and its components."""
    cause = snapshot.get("cause_code") if isinstance(snapshot, dict) else None
    kind = core_closure_kind(
        cause if isinstance(cause, str) else None,
        [c.kind.value for c in components],
        DEFAULT_CASE_PARAMS,
    )
    return ClosureKind(kind.value)


def _when(text: object) -> datetime | None:
    return None if text is None else datetime.fromisoformat(str(text))


def _determination(row: Row) -> Determination:
    return Determination(
        determination_id=str(row["determination_id"]),
        merchant_id=str(row["merchant_id"]),
        subject_id=str(row["subject_id"]),
        question=str(row["question"]),
        answer=DeterminationAnswer(row["answer"]),
        note=str(row["note"]),
        user_id=str(row["user_id"]),
        display_name=str(row["display_name"]),
        role=Role(row["role"]),
        recorded_at=datetime.fromisoformat(row["recorded_at"]),
    )


def _consent(row: Row) -> Consent:
    return Consent(
        merchant_id=str(row["merchant_id"]),
        purpose=ConsentPurpose(row["purpose"]),
        status=ConsentStatus(row["status"]),
        user_id=str(row["user_id"]),
        display_name=str(row["display_name"]),
        text_version=str(row["text_version"]),
        recorded_at=datetime.fromisoformat(row["recorded_at"]),
    )


RUN_COLUMNS = (
    "order_id",
    "source",
    "status",
    "failure_class",
    "tier",
    "model_asked",
    "model_served",
    "effort",
    "prompt_version",
    "input_hash",
    "input_tokens",
    "output_tokens",
    "cache_write_tokens",
    "cache_read_tokens",
    "cost_microcents",
    "result",
    "facts",
    "steps",
    "answered_owner",
)
CHECK_COLUMNS = (
    "investigation_id",
    "attempt",
    "reused",
    "servable",
    "disposition",
    "outcomes",
    "issues",
    "owner_replaced_with",
    "text_replaced",
    "agreement",
)
MAX_CASE_RUNS = 3
LATEST_CASE_ORDER = "ORDER BY c.recorded_at DESC, c.rowid DESC LIMIT 1"


def _canon(name: str, value: object) -> str:
    """The canonical JSON of a value, or InvalidInput when it cannot be stored."""
    problem = json_value_problem(value, MAX_JSON_DEPTH)
    if problem is not None:
        raise InvalidInput(f"{name} {problem}")
    try:
        return canonical_json(value)
    except (TypeError, ValueError, RecursionError) as exc:
        raise InvalidInput(f"{name} is not JSON: {type(exc).__name__}") from exc


def _canon_or_none(name: str, value: object) -> str | None:
    return None if value is None else _canon(name, value)


def _check_optional_id(name: str, value: object) -> None:
    if value is not None:
        check_id(name, value)


def _check_count(name: str, value: object) -> None:
    if not _is_money(value):
        raise InvalidInput(f"{name} must be a whole number from 0 to {MAX_JSON_INT}")


def _check_aware(name: str, value: object) -> None:
    if not isinstance(value, datetime) or value.tzinfo is None or value.utcoffset() is None:
        raise InvalidInput(f"{name} must be an aware datetime")


def _check_run(order_id: str, run: NewInvestigation) -> None:
    """A new run as the store accepts it (design 4.5)."""
    check_id("investigation_id", run.investigation_id)
    check_id("order_id", run.order_id)
    if run.order_id != order_id:
        raise InvalidInput("a run belongs to another order than its case")
    as_enum(ProposalSource, run.source, "source")
    status = as_enum(InvestigationStatus, run.status, "status")
    for name in ("failure_class", "tier", "model_asked", "model_served", "effort"):
        _check_optional_id(name, getattr(run, name))
    _check_optional_id("prompt_version", run.prompt_version)
    _check_optional_id("answered_owner", run.answered_owner)
    if run.answered_owner is not None and run.result is None:
        raise InvalidInput("an answered owner is stored only with a result")
    check_id("input_hash", run.input_hash)
    for name in (
        "input_tokens",
        "output_tokens",
        "cache_write_tokens",
        "cache_read_tokens",
        "cost_microcents",
    ):
        _check_count(name, getattr(run, name))
    if status is InvestigationStatus.COMPLETED:
        if run.failure_class is not None:
            raise InvalidInput("a completed run has no failure class")
    elif run.failure_class is None or run.result is not None:
        raise InvalidInput("a failed run has a failure class and no result")
    if (run.result is None) != (run.facts is None):
        raise InvalidInput("result and facts are given together or not at all")
    if run.result is not None and not isinstance(run.result, dict):
        raise InvalidInput("result must be an object")
    if run.facts is not None and (
        not isinstance(run.facts, tuple | list) or any(not isinstance(f, dict) for f in run.facts)
    ):
        raise InvalidInput("facts must be a list of objects")
    if not isinstance(run.steps, tuple | list) or any(not isinstance(s, dict) for s in run.steps):
        raise InvalidInput("steps must be a list of objects")
    _canon("result", run.result)
    _canon("facts", None if run.facts is None else list(run.facts))
    _canon("steps", list(run.steps))
    _check_aware("started_at", run.started_at)
    _check_aware("completed_at", run.completed_at)


def _check_case_run(order_id: str, run: NewCaseRun) -> None:
    if (run.new is None) == (run.reused is None):
        raise InvalidInput("a case run holds exactly one of a new run and a reused one")
    if run.new is not None:
        if not isinstance(run.new, NewInvestigation):
            raise InvalidInput("new must be a NewInvestigation")
        _check_run(order_id, run.new)
        if (run.new.result is not None) != run.servable:
            raise InvalidInput("a run is servable exactly when it has a result")
    elif run.reused is not None:
        check_id("investigation_id", run.reused.investigation_id)
        attempt = run.reused.attempt
        if type(attempt) is not int or not 1 <= attempt <= MAX_JSON_INT:
            raise InvalidInput("a reused attempt is a whole number from 1")
    if not isinstance(run.servable, bool) or not isinstance(run.text_replaced, bool):
        raise InvalidInput("servable and text_replaced must be true or false")
    check_id("disposition", run.disposition)
    check_id("agreement", run.agreement)
    _check_optional_id("owner_replaced_with", run.owner_replaced_with)
    if not isinstance(run.outcomes, Mapping):
        raise InvalidInput("outcomes must be a mapping")
    for rule, outcome in run.outcomes.items():
        check_id("rule", rule)
        check_id("outcome", outcome)
    for issue in run.issues:
        if len(issue) != 3:
            raise InvalidInput("an issue is (rule, field, code)")
        for part in issue:
            check_id("issue", part)
    _canon("outcomes", dict(run.outcomes))
    _canon("issues", [list(issue) for issue in run.issues])


def _check_case(merchant_id: str, new: NewCase) -> tuple[DecisionKind, CaseShown]:
    _merchant(merchant_id)
    check_id("order_id", new.order_id)
    check_id("run_id", new.run_id)
    kind = as_enum(DecisionKind, new.decision_kind, "decision_kind")
    shown = as_enum(CaseShown, new.shown, "shown")
    check_id("agreement", new.agreement)
    for reason in new.escalation:
        check_id("escalation", reason)
    if not isinstance(new.finding_facts, Mapping):
        raise InvalidInput("finding_facts must be a mapping")
    for name, value in new.finding_facts.items():
        check_id("finding fact name", name)
        if isinstance(value, bool) or not isinstance(value, int | str):
            raise InvalidInput("a finding fact is a whole number or a date text")
    _canon("finding_facts", dict(new.finding_facts))
    _canon("escalation", list(new.escalation))
    if not 1 <= len(new.runs) <= MAX_CASE_RUNS:
        raise InvalidInput("a case holds one to three runs")
    for run in new.runs:
        _check_case_run(new.order_id, run)
    has_run = shown in (CaseShown.LIVE, CaseShown.RULES_ONLY)
    position = new.shown_position
    if has_run:
        if type(position) is not int or not 1 <= position <= len(new.runs):
            raise InvalidInput("shown_position names one of the runs")
    elif position is not None:
        raise InvalidInput("shown_position is set only when a run is shown")
    return kind, shown


def _run_content(run: NewInvestigation) -> tuple[object, ...]:
    """The values that make two runs the same work: everything but the times and the recorder."""
    return (
        run.order_id,
        as_enum(ProposalSource, run.source, "source").value,
        as_enum(InvestigationStatus, run.status, "status").value,
        run.failure_class,
        run.tier,
        run.model_asked,
        run.model_served,
        run.effort,
        run.prompt_version,
        run.input_hash,
        run.input_tokens,
        run.output_tokens,
        run.cache_write_tokens,
        run.cache_read_tokens,
        run.cost_microcents,
        _canon_or_none("result", run.result),
        _canon_or_none("facts", None if run.facts is None else list(run.facts)),
        _canon("steps", list(run.steps)),
        run.answered_owner,
    )


def _stored_investigation(row: Row) -> StoredInvestigation:
    return StoredInvestigation(
        investigation_id=str(row["investigation_id"]),
        order_id=str(row["order_id"]),
        source=ProposalSource(row["source"]),
        status=InvestigationStatus(row["status"]),
        failure_class=row["failure_class"],
        tier=row["tier"],
        model_asked=row["model_asked"],
        model_served=row["model_served"],
        effort=row["effort"],
        prompt_version=row["prompt_version"],
        input_hash=str(row["input_hash"]),
        input_tokens=int(row["input_tokens"]),
        output_tokens=int(row["output_tokens"]),
        cache_write_tokens=int(row["cache_write_tokens"]),
        cache_read_tokens=int(row["cache_read_tokens"]),
        cost_microcents=int(row["cost_microcents"]),
        result=None if row["result"] is None else json.loads(row["result"]),
        facts=None if row["facts"] is None else tuple(json.loads(row["facts"])),
        steps=tuple(json.loads(row["steps"])),
        answered_owner=row["answered_owner"],
        started_at=datetime.fromisoformat(row["started_at"]),
        completed_at=datetime.fromisoformat(row["completed_at"]),
        attempt=int(row["attempt"]),
        recorded_at=datetime.fromisoformat(row["recorded_at"]),
        recorded_by_id=str(row["recorded_by_id"]),
    )


def _stored_check(row: Row) -> StoredCheck:
    return StoredCheck(
        case_id=str(row["case_id"]),
        position=int(row["position"]),
        reused=bool(row["reused"]),
        servable=bool(row["servable"]),
        disposition=str(row["disposition"]),
        outcomes=json.loads(row["outcomes"]),
        issues=tuple((i[0], i[1], i[2]) for i in json.loads(row["issues"])),
        owner_replaced_with=row["owner_replaced_with"],
        text_replaced=bool(row["text_replaced"]),
        agreement=str(row["agreement"]),
    )


def _make_private_folder(folder: Path) -> None:
    """Create the folder and any missing parent with mode 0o700; existing ones are left alone."""
    if folder.exists():
        return
    _make_private_folder(folder.parent)
    folder.mkdir(mode=0o700, exist_ok=True)


class WorkflowStore:
    """One SQLite connection; every write is one transaction with its audit event."""

    def __init__(
        self,
        path: Path | str | None = None,
        *,
        clock: Callable[[], datetime] | None = None,
    ) -> None:
        """Open the database, creating the folder and the schema when missing.

        A store whose schema is current is opened with reads only. The schema is written in a
        transaction only when something is missing: in SQLite's rollback journal a write commits
        only once no other connection is reading, so a write on every open would make every
        request wait on every reader. If opening fails, the connection is closed before the
        error is raised, so a failed open holds no lock."""
        self._clock = clock if clock is not None else (lambda: datetime.now(UTC))
        target = default_db_path() if path is None else Path(path)
        _make_private_folder(target.parent)
        if not target.exists():
            os.close(os.open(target, os.O_WRONLY | os.O_CREAT, 0o600))
        elif target.is_file() and target.stat().st_size == 0:
            raise NotAWorkflowDatabase(f"the file is empty, not a workflow database: {target}")
        self._conn = sqlite3.connect(target, isolation_level=None, timeout=BUSY_TIMEOUT_SECONDS)
        try:
            self._conn.execute("PRAGMA foreign_keys = ON")
            self._conn.execute(f"PRAGMA busy_timeout = {int(BUSY_TIMEOUT_SECONDS * 1000)}")
            if not self._schema_is_current():
                with self._tx():
                    for statement in SCHEMA:
                        self._conn.execute(statement)
                    self._migrate()
        except BaseException:
            self._conn.close()
            raise

    def _schema_is_current(self) -> bool:
        """Whether the file holds every schema object, every added column of `proposals` and a
        kind of closing on every proposal, so that opening has nothing to write."""
        names = {str(row["name"]) for row in self._all("SELECT name FROM sqlite_master")}
        return (
            names >= SCHEMA_OBJECTS
            and not missing_proposal_columns(self._conn)
            and self._one("SELECT 1 FROM proposals WHERE closure_kind IS NULL LIMIT 1") is None
        )

    def _migrate(self) -> None:
        """Inside the opening transaction: add the case-closing columns a store made before them
        lacks, and give every proposal without one its kind of closing."""
        for name in missing_proposal_columns(self._conn):
            self._conn.execute(f"ALTER TABLE proposals ADD COLUMN {name} TEXT")
        for row in self._all(
            "SELECT proposal_id, components, finding_snapshot FROM proposals"
            " WHERE closure_kind IS NULL"
        ):
            kind = _closure_kind(
                _components_from(row["components"]), json.loads(row["finding_snapshot"])
            )
            self._conn.execute(
                "UPDATE proposals SET closure_kind = ? WHERE proposal_id = ?",
                (kind.value, row["proposal_id"]),
            )

    def close(self) -> None:
        """Close the connection."""
        self._conn.close()

    def __enter__(self) -> Self:
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        tb: TracebackType | None,
    ) -> None:
        self.close()

    def _all(self, sql: str, args: tuple[object, ...] | list[object] = ()) -> list[Row]:
        return query_rows(self._conn, sql, args)

    def _one(self, sql: str, args: tuple[object, ...] = ()) -> Row | None:
        rows = self._all(sql, args)
        return rows[0] if rows else None

    # --- plumbing ---------------------------------------------------------------------------

    def _now(self) -> datetime:
        moment = self._clock()
        if moment.tzinfo is None:
            raise InvalidInput("the clock must return an aware datetime")
        return moment.astimezone(UTC)

    @contextmanager
    def _tx(self) -> Iterator[None]:
        """One `BEGIN IMMEDIATE` transaction: commit on success, roll back on any error."""
        self._conn.execute("BEGIN IMMEDIATE")
        try:
            yield
        except _CommitThenRaise as stop:
            self._commit()
            raise stop.error from None
        except BaseException:
            self._conn.execute("ROLLBACK")
            raise
        self._commit()

    def _commit(self) -> None:
        """COMMIT, or ROLLBACK and raise when the commit fails. SQLite keeps a transaction whose
        COMMIT failed (a reader outlasted the busy wait) open with its write lock held; rolled
        back, the write is not kept and the lock is let go."""
        try:
            self._conn.execute("COMMIT")
        except BaseException:
            if self._conn.in_transaction:
                self._conn.execute("ROLLBACK")
            raise

    def _insert_event(
        self,
        now: datetime,
        merchant_id: str | None,
        actor: Actor,
        event_type: AuditEventType,
        subject_type: SubjectType,
        subject_id: str,
        payload: dict[str, object],
    ) -> AuditEvent:
        problem = json_value_problem(payload, MAX_JSON_DEPTH)
        if problem is not None:
            raise InvalidInput(f"payload {problem}")
        last = self._one("SELECT sequence, hash FROM audit_events ORDER BY sequence DESC LIMIT 1")
        sequence = 1 if last is None else int(last["sequence"]) + 1
        previous_hash = None if last is None else str(last["hash"])
        fields: dict[str, object] = {
            "sequence": sequence,
            "occurred_at": _iso(now),
            "actor_kind": actor.kind.value,
            "actor_id": actor.actor_id,
            "actor_display_name": actor.display_name,
            "actor_role": None if actor.role is None else actor.role.value,
            "merchant_id": merchant_id,
            "event_type": event_type.value,
            "subject_type": subject_type.value,
            "subject_id": subject_id,
            "payload": payload,
            "previous_hash": previous_hash,
        }
        try:
            payload_text = canonical_json(payload)
            stored_payload = json.loads(payload_text)
            digest = sha256_hex(canonical_json(fields))
        except (TypeError, ValueError, RecursionError) as exc:
            raise InvalidInput(f"payload is not JSON: {type(exc).__name__}") from exc
        self._conn.execute(
            "INSERT INTO audit_events (sequence, occurred_at, actor_kind, actor_id,"
            " actor_display_name, actor_role, merchant_id, event_type, subject_type, subject_id,"
            " payload, previous_hash, hash) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                sequence,
                fields["occurred_at"],
                fields["actor_kind"],
                actor.actor_id,
                actor.display_name,
                fields["actor_role"],
                merchant_id,
                event_type.value,
                subject_type.value,
                subject_id,
                payload_text,
                previous_hash,
                digest,
            ),
        )
        return AuditEvent(
            sequence=sequence,
            occurred_at=now,
            actor_kind=actor.kind,
            actor_id=actor.actor_id,
            actor_display_name=actor.display_name,
            actor_role=actor.role,
            merchant_id=merchant_id,
            event_type=event_type,
            subject_type=subject_type,
            subject_id=subject_id,
            payload=stored_payload,
            previous_hash=previous_hash,
            hash=digest,
        )

    def _require_role(
        self,
        now: datetime,
        merchant_id: str | None,
        actor: Actor,
        allowed: tuple[Role, ...],
        action: str,
        subject_type: SubjectType,
        subject_id: str,
        also_kinds: tuple[ActorKind, ...] = (),
    ) -> None:
        """Inside a write: refuse an actor outside `allowed`, keeping one ACCESS_DENIED event.

        An actor bound to another merchant is refused whatever its kind.
        """
        bound_here = actor.merchant_id is None or actor.merchant_id == merchant_id
        user_here = (
            actor.kind is ActorKind.USER
            and actor.role in allowed
            and actor.merchant_id == merchant_id
        )
        if bound_here and (actor.kind in also_kinds or user_here):
            return
        self._insert_event(
            now,
            merchant_id,
            actor,
            AuditEventType.ACCESS_DENIED,
            subject_type,
            subject_id,
            {"action": action},
        )
        raise _CommitThenRaise(RoleNotAllowed(f"{action} is not allowed for this actor"))

    def _load_proposal(self, merchant_id: str, proposal_id: str) -> Proposal:
        found = self._proposals(merchant_id, proposal_id=proposal_id)
        if not found:
            raise NotFound("proposal not found")
        return found[0]

    def _proposals(
        self,
        merchant_id: str,
        *,
        proposal_id: str | None = None,
        state: ProposalState | None = None,
        finding_id: str | None = None,
    ) -> tuple[Proposal, ...]:
        """This merchant's matching proposals, oldest first, read in a fixed number of queries."""
        join, where = "", "p.merchant_id = ?"
        args: list[object] = []
        if finding_id is not None:
            join = (
                "JOIN proposal_findings pf ON pf.proposal_id = p.proposal_id AND pf.finding_id = ?"
            )
            args.append(finding_id)
        args.append(merchant_id)
        if proposal_id is not None:
            where += " AND p.proposal_id = ?"
            args.append(proposal_id)
        if state is not None:
            where += " AND p.state = ?"
            args.append(state.value)
        ids = f"SELECT p.proposal_id FROM proposals p {join} WHERE {where}"
        rows = self._all(
            f"SELECT * FROM proposals WHERE proposal_id IN ({ids}) ORDER BY rowid", args
        )
        approvals: dict[str, list[Approval]] = {}
        for a in self._all(
            f"SELECT * FROM approvals WHERE proposal_id IN ({ids}) ORDER BY approval_id",
            args,
        ):
            approvals.setdefault(a["proposal_id"], []).append(_approval(a))
        legs: dict[str, list[LegRecord]] = {}
        for g in self._all(
            f"SELECT * FROM case_legs WHERE proposal_id IN ({ids}) ORDER BY mark_id", args
        ):
            legs.setdefault(g["proposal_id"], []).append(_leg(g))
        replies: dict[str, list[ReplyRecord]] = {}
        for r in self._all(
            f"SELECT * FROM partner_replies WHERE proposal_id IN ({ids}) ORDER BY reply_id", args
        ):
            replies.setdefault(r["proposal_id"], []).append(_reply(r))
        findings: dict[str, list[str]] = {}
        for f in self._all(
            "SELECT proposal_id, finding_id FROM proposal_findings"
            f" WHERE proposal_id IN ({ids}) ORDER BY position",
            args,
        ):
            findings.setdefault(f["proposal_id"], []).append(str(f["finding_id"]))
        return tuple(
            self._proposal_from(
                row,
                tuple(approvals.get(row["proposal_id"], ())),
                tuple(findings[row["proposal_id"]]),
                tuple(legs.get(row["proposal_id"], ())),
                tuple(replies.get(row["proposal_id"], ())),
            )
            for row in rows
        )

    def _proposal_from(
        self,
        row: Row,
        approvals: tuple[Approval, ...],
        finding_ids: tuple[str, ...],
        legs: tuple[LegRecord, ...] = (),
        replies: tuple[ReplyRecord, ...] = (),
    ) -> Proposal:
        return Proposal(
            proposal_id=str(row["proposal_id"]),
            merchant_id=str(row["merchant_id"]),
            state=ProposalState(row["state"]),
            finding_ids=finding_ids,
            components=_components_from(row["components"]),
            action_amount_vnd=int(row["action_amount_vnd"]),
            changes_books=bool(row["changes_books"]),
            approvals_required=int(row["approvals_required"]),
            approval_rule=ApprovalRule(row["approval_rule"]),
            approval_rule_text=str(row["approval_rule_text"]),
            finding_snapshot=json.loads(row["finding_snapshot"]),
            finding_snapshot_hash=str(row["finding_snapshot_hash"]),
            draft_vi=str(row["draft_vi"]),
            draft_en=str(row["draft_en"]),
            source=ProposalSource(row["source"]),
            investigation_id=row["investigation_id"],
            determination_subject=row["determination_subject"],
            approvals=approvals,
            created_at=datetime.fromisoformat(row["created_at"]),
            created_by_id=str(row["created_by_id"]),
            closure_kind=ClosureKind(row["closure_kind"]),
            sent_at=_when(row["sent_at"]),
            sent_by=row["sent_by_name"],
            closed_at=_when(row["closed_at"]),
            closed_by=row["closed_by_name"],
            close_basis=None if row["close_basis"] is None else CloseBasis(row["close_basis"]),
            close_reason=row["close_reason"],
            closing_credit_id=row["closing_credit_id"],
            legs=legs,
            replies=replies,
        )

    def _set_state(self, proposal_id: str, state: ProposalState) -> None:
        self._conn.execute(
            "UPDATE proposals SET state = ? WHERE proposal_id = ?", (state.value, proposal_id)
        )

    def _determination_row(self, merchant_id: str, subject_id: str) -> Row | None:
        """The answer that stands for a subject: the one given after a deferral, else the first."""
        after = self._one(
            "SELECT * FROM determinations_after_deferral WHERE merchant_id = ? AND subject_id = ?"
            " ORDER BY answer_id DESC LIMIT 1",
            (merchant_id, subject_id),
        )
        return after or self._one(
            "SELECT * FROM determinations WHERE merchant_id = ? AND subject_id = ?",
            (merchant_id, subject_id),
        )

    # --- proposals --------------------------------------------------------------------------

    def create_proposal(self, merchant_id: str, new: NewProposal, actor: Actor) -> Proposal:
        """Validate and store a proposal, applying the determination gate."""
        _merchant(merchant_id)
        with self._tx():
            proposal_id = self._create_in_tx(self._now(), merchant_id, new, actor)
        return self.get_proposal(merchant_id, proposal_id)

    def create_proposal_unless_live(
        self,
        merchant_id: str,
        new: NewProposal,
        actor: Actor,
        *,
        answer_seen: DeterminationAnswer | None,
    ) -> Proposal | None:
        """`create_proposal`, but in the one write transaction it checks first that nothing makes it
        redundant, and answers None, writing nothing, when something does: the merchant has a
        proposal that is not superseded for the same findings (or for the same determination
        subject), or a determination is stored for the subject that is not the one the caller
        decided with (`answer_seen`, None for none), so a person answered in the meantime."""
        _merchant(merchant_id)
        if answer_seen is not None:
            answer_seen = as_enum(DeterminationAnswer, answer_seen, "answer_seen")
        with self._tx():
            now = self._now()
            self._require_role(
                now,
                merchant_id,
                actor,
                DECIDERS,
                "CREATE",
                SubjectType.FINDING,
                new.finding_ids[0],
                (ActorKind.AGENT, ActorKind.SYSTEM),
            )
            for found in self._proposals(merchant_id, finding_id=new.finding_ids[0]):
                if found.finding_ids == new.finding_ids and found.state is not (
                    ProposalState.SUPERSEDED
                ):
                    return None
            if new.determination_subject is not None:
                if self._has_live_proposal(merchant_id, new.determination_subject):
                    return None
                stored = self._determination_row(merchant_id, new.determination_subject)
                stored_answer = None if stored is None else str(stored["answer"])
                if stored_answer != (None if answer_seen is None else answer_seen.value):
                    return None
            proposal_id = self._create_in_tx(now, merchant_id, new, actor)
        return self.get_proposal(merchant_id, proposal_id)

    def _create_in_tx(
        self,
        now: datetime,
        merchant_id: str,
        new: NewProposal,
        actor: Actor,
        *,
        proposal_id: str | None = None,
    ) -> str:
        """The body of `create_proposal`, inside a transaction the caller opened; returns the id."""
        proposal_id = uuid.uuid4().hex if proposal_id is None else proposal_id
        self._require_role(
            now,
            merchant_id,
            actor,
            DECIDERS,
            "CREATE",
            SubjectType.FINDING,
            new.finding_ids[0],
            (ActorKind.AGENT, ActorKind.SYSTEM),
        )
        _validate_new(new)
        snapshot_hash = snapshot_identity_hash(new.finding_snapshot)
        state = ProposalState.PROPOSED
        if new.determination_subject is not None:
            found = self._determination_row(merchant_id, new.determination_subject)
            if found is None:
                if any(_addressed_to_customer(c) for c in new.components):
                    raise DeterminationRequired("a determination is required first")
                state = ProposalState.NEEDS_DETERMINATION
            elif found["answer"] == DeterminationAnswer.DEFER.value:
                raise InvalidState("the matter was deferred")
        self._conn.execute(
            "INSERT INTO proposals (proposal_id, merchant_id, state, components,"
            " action_amount_vnd, changes_books, approvals_required, approval_rule,"
            " approval_rule_text, finding_snapshot, finding_snapshot_hash, draft_vi, draft_en,"
            " source, investigation_id, determination_subject, created_at, created_by_id,"
            " closure_kind)"
            " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                proposal_id,
                merchant_id,
                state.value,
                _components_json(new.components),
                new.action_amount_vnd,
                int(any(c.changes_books for c in new.components)),
                new.approvals_required,
                new.approval_rule.value,
                new.approval_rule_text,
                canonical_json(new.finding_snapshot),
                snapshot_hash,
                new.draft_vi,
                new.draft_en,
                new.source.value,
                new.investigation_id,
                new.determination_subject,
                _iso(now),
                actor.actor_id,
                _closure_kind(new.components, new.finding_snapshot).value,
            ),
        )
        self._conn.executemany(
            "INSERT INTO proposal_findings (proposal_id, finding_id, position) VALUES (?, ?, ?)",
            [(proposal_id, finding, n) for n, finding in enumerate(new.finding_ids)],
        )
        self._insert_event(
            now,
            merchant_id,
            actor,
            AuditEventType.PROPOSAL_CREATED,
            SubjectType.PROPOSAL,
            proposal_id,
            {
                "state": state.value,
                "finding_ids": list(new.finding_ids),
                "action_amount_vnd": new.action_amount_vnd,
                "approvals_required": new.approvals_required,
                "finding_snapshot": new.finding_snapshot,
                "finding_snapshot_hash": snapshot_hash,
                "source": new.source.value,
            },
        )
        return proposal_id

    def get_proposal(self, merchant_id: str, proposal_id: str) -> Proposal:
        """Return one proposal of this merchant, or raise NotFound."""
        _merchant(merchant_id)
        check_id("proposal_id", proposal_id)
        return self._load_proposal(merchant_id, proposal_id)

    def list_proposals(
        self,
        merchant_id: str,
        state: ProposalState | None = None,
        finding_id: str | None = None,
    ) -> tuple[Proposal, ...]:
        """Return this merchant's proposals, oldest first, by state and by finding when given."""
        _merchant(merchant_id)
        if state is not None:
            state = as_enum(ProposalState, state, "state")
        if finding_id is not None:
            check_id("finding_id", finding_id)
        return self._proposals(merchant_id, state=state, finding_id=finding_id)

    def decide(
        self,
        merchant_id: str,
        proposal_id: str,
        actor: Actor,
        decision: Decision,
        note: str | None = None,
        *,
        current_snapshot_hash: str | None = None,
    ) -> Proposal:
        """Record one approval or rejection and return the proposal after the change."""
        _merchant(merchant_id)
        check_id("proposal_id", proposal_id)
        decision = as_enum(Decision, decision, "decision")
        if note is not None:
            check_text("note", note)
        with self._tx():
            now = self._now()
            self._require_role(
                now, merchant_id, actor, DECIDERS, "DECIDE", SubjectType.PROPOSAL, proposal_id
            )
            if decision is Decision.REJECT and (note is None or not note.strip()):
                raise InvalidInput("a rejection needs a reason")
            proposal = self._load_proposal(merchant_id, proposal_id)
            if proposal.state is ProposalState.NEEDS_DETERMINATION:
                raise DeterminationRequired("a determination is required first")
            if proposal.state not in OPEN_STATES:
                same = self._conn.execute(
                    "SELECT 1 FROM approvals WHERE proposal_id = ? AND user_id = ?"
                    " AND decision = ?",
                    (proposal_id, actor.actor_id, decision.value),
                ).fetchone()
                if same is not None:
                    raise AlreadyDecided("this decision is already recorded")
                raise InvalidState(f"the proposal is {proposal.state.value}")
            if (
                current_snapshot_hash is not None
                and current_snapshot_hash != proposal.substance_hash
            ):
                raise StaleFinding("the finding has changed since the proposal was made")
            assert actor.role is not None  # the role check above admits only roles
            try:
                self._conn.execute(
                    "INSERT INTO approvals (proposal_id, user_id, display_name, role, decision,"
                    " note, decided_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
                    (
                        proposal_id,
                        actor.actor_id,
                        actor.display_name,
                        actor.role.value,
                        decision.value,
                        note,
                        _iso(now),
                    ),
                )
            except sqlite3.IntegrityError as exc:
                if "UNIQUE" not in str(exc):
                    raise
                raise SecondApproverMustDiffer(
                    "this person has already decided on the proposal"
                ) from exc
            if decision is Decision.REJECT:
                new_state = ProposalState.REJECTED
                event_type = AuditEventType.APPROVAL_REJECTED
                payload: dict[str, object] = {"note": note, "new_state": new_state.value}
            else:
                given = self._conn.execute(
                    "SELECT COUNT(*) FROM approvals WHERE proposal_id = ? AND decision = ?",
                    (proposal_id, Decision.APPROVE.value),
                ).fetchone()[0]
                new_state = (
                    ProposalState.APPROVED
                    if given >= proposal.approvals_required
                    else ProposalState.AWAITING_SECOND
                )
                event_type = AuditEventType.APPROVAL_GRANTED
                payload = {
                    "action_amount_vnd": proposal.action_amount_vnd,
                    "approvals_required": proposal.approvals_required,
                    "approval_rule": proposal.approval_rule.value,
                    "approval_rule_text": proposal.approval_rule_text,
                    "new_state": new_state.value,
                }
            self._set_state(proposal_id, new_state)
            self._insert_event(
                now, merchant_id, actor, event_type, SubjectType.PROPOSAL, proposal_id, payload
            )
        return self.get_proposal(merchant_id, proposal_id)

    def _approvals_support(self, merchant_id: str, proposal: Proposal) -> bool:
        """Whether the approvals table and the trail both hold enough distinct approvals for the
        proposal and no rejection."""
        proposal_id = proposal.proposal_id
        counted = self._all(
            "SELECT COUNT(DISTINCT CASE WHEN decision = ? THEN user_id END) AS approved,"
            " COUNT(CASE WHEN decision = ? THEN 1 END) AS rejected"
            " FROM approvals WHERE proposal_id = ?",
            (Decision.APPROVE.value, Decision.REJECT.value, proposal_id),
        )[0]
        trail = self._all(
            "SELECT COUNT(DISTINCT CASE WHEN event_type = ? THEN actor_id END) AS granted,"
            " COUNT(CASE WHEN event_type = ? THEN 1 END) AS rejected FROM audit_events"
            " WHERE merchant_id = ? AND subject_type = ? AND subject_id = ?",
            (
                AuditEventType.APPROVAL_GRANTED.value,
                AuditEventType.APPROVAL_REJECTED.value,
                merchant_id,
                SubjectType.PROPOSAL.value,
                proposal_id,
            ),
        )[0]
        return not (
            counted["approved"] < proposal.approvals_required
            or counted["rejected"]
            or trail["granted"] < proposal.approvals_required
            or trail["rejected"]
        )

    def export(self, merchant_id: str, proposal_id: str, actor: Actor) -> ExportPack:
        """Move an approved proposal to EXPORTED and return its pack; sends nothing. A case already
        sent or closed gets the same pack and keeps its state."""
        _merchant(merchant_id)
        check_id("proposal_id", proposal_id)
        with self._tx():
            now = self._now()
            self._require_role(
                now, merchant_id, actor, DECIDERS, "EXPORT", SubjectType.PROPOSAL, proposal_id
            )
            proposal = self._load_proposal(merchant_id, proposal_id)
            followed = proposal.state in (ProposalState.SENT, ProposalState.CLOSED)
            if not followed and proposal.state not in SENDABLE:
                raise InvalidState(f"the proposal is {proposal.state.value}")
            first = self._one(
                "SELECT exported_at FROM proposals WHERE proposal_id = ?", (proposal_id,)
            )
            assert first is not None
            if proposal.state is ProposalState.APPROVED or first["exported_at"] is None:
                if not self._approvals_support(merchant_id, proposal):
                    raise InvalidState("the approvals on record do not support this export")
                state = proposal.state if followed else ProposalState.EXPORTED
                self._conn.execute(
                    "UPDATE proposals SET state = ?, exported_at = ? WHERE proposal_id = ?",
                    (state.value, _iso(now), proposal_id),
                )
                self._insert_event(
                    now,
                    merchant_id,
                    actor,
                    AuditEventType.PROPOSAL_EXPORTED,
                    SubjectType.PROPOSAL,
                    proposal_id,
                    {"finding_snapshot_hash": proposal.finding_snapshot_hash},
                )
            row = self._one(
                "SELECT exported_at FROM proposals WHERE proposal_id = ?", (proposal_id,)
            )
            exported = self._one(
                "SELECT sequence, hash FROM audit_events WHERE merchant_id = ?"
                " AND event_type = ? AND subject_type = ? AND subject_id = ?"
                " ORDER BY sequence LIMIT 1",
                (
                    merchant_id,
                    AuditEventType.PROPOSAL_EXPORTED.value,
                    SubjectType.PROPOSAL.value,
                    proposal_id,
                ),
            )
            assert row is not None and exported is not None
        return ExportPack(
            proposal_id=proposal.proposal_id,
            merchant_id=proposal.merchant_id,
            state=ProposalState.EXPORTED,
            finding_ids=proposal.finding_ids,
            components=proposal.components,
            action_amount_vnd=proposal.action_amount_vnd,
            draft_vi=proposal.draft_vi,
            draft_en=proposal.draft_en,
            approvals=proposal.approvals,
            finding_snapshot_hash=proposal.finding_snapshot_hash,
            exported_at=datetime.fromisoformat(row["exported_at"]),
            head=ChainHead(int(exported["sequence"]), str(exported["hash"])),
        )

    def supersede_if_changed(
        self, merchant_id: str, proposal_id: str, current_snapshot_hash: str, actor: Actor
    ) -> Proposal:
        """Supersede an open proposal whose finding snapshot hash has changed."""
        _merchant(merchant_id)
        check_id("proposal_id", proposal_id)
        _nonempty("current_snapshot_hash", current_snapshot_hash)
        with self._tx():
            now = self._now()
            self._require_role(
                now,
                merchant_id,
                actor,
                DECIDERS,
                "SUPERSEDE",
                SubjectType.PROPOSAL,
                proposal_id,
                (ActorKind.AGENT, ActorKind.SYSTEM),
            )
            proposal = self._load_proposal(merchant_id, proposal_id)
            if current_snapshot_hash != proposal.substance_hash:
                if proposal.state not in OPEN_STATES:
                    raise InvalidState(f"the proposal is {proposal.state.value}")
                self._set_state(proposal_id, ProposalState.SUPERSEDED)
                self._insert_event(
                    now,
                    merchant_id,
                    actor,
                    AuditEventType.PROPOSAL_SUPERSEDED,
                    SubjectType.PROPOSAL,
                    proposal_id,
                    {
                        "previous_snapshot_hash": proposal.finding_snapshot_hash,
                        "current_snapshot_hash": current_snapshot_hash,
                    },
                )
        return self.get_proposal(merchant_id, proposal_id)

    def reword_draft(
        self,
        merchant_id: str,
        proposal_id: str,
        snapshot_hash: str,
        draft_vi: str,
        draft_en: str,
        actor: Actor,
        *,
        approval_rule_text: str | None = None,
        finding_snapshot: dict[str, object] | None = None,
    ) -> Proposal | None:
        """Give a proposal no one has decided yet the rules' current wording of the same plan.

        Only the system rewords, only while the proposal is undecided and what it rests on is still
        `snapshot_hash` (its `substance_hash`, which leaves wording out); a decided proposal keeps
        the words that were decided on. The words are the drafts and, when given, the approval
        sentence and the snapshot with its current wording, which must rest on the same substance.
        Same id, same approvals; one event with the hashes of the old and new texts. None, and
        nothing written, when the words are already these."""
        _merchant(merchant_id)
        check_id("proposal_id", proposal_id)
        _nonempty("snapshot_hash", snapshot_hash)
        _nonempty("draft_vi", draft_vi)
        _nonempty("draft_en", draft_en)
        if approval_rule_text is not None:
            _nonempty("approval_rule_text", approval_rule_text)
        if finding_snapshot is not None:
            if not isinstance(finding_snapshot, dict):
                raise InvalidInput("finding_snapshot must be an object")
            problem = json_value_problem(finding_snapshot, MAX_SNAPSHOT_DEPTH)
            if problem is not None:
                raise InvalidInput(f"finding_snapshot {problem}")
            if snapshot_identity_hash(finding_snapshot) != snapshot_hash:
                raise InvalidInput("the new snapshot rests on something else")
        with self._tx():
            now = self._now()
            self._require_role(
                now,
                merchant_id,
                actor,
                (),
                "REWORD_DRAFT",
                SubjectType.PROPOSAL,
                proposal_id,
                (ActorKind.SYSTEM,),
            )
            proposal = self._load_proposal(merchant_id, proposal_id)
            if proposal.state not in (*OPEN_STATES, ProposalState.NEEDS_DETERMINATION):
                raise InvalidState(f"the proposal is {proposal.state.value}")
            if proposal.substance_hash != snapshot_hash:
                raise InvalidState("what the proposal rests on has changed")
            if not self._reword_in_tx(
                now,
                merchant_id,
                actor,
                proposal,
                draft_vi,
                draft_en,
                approval_rule_text=approval_rule_text,
                finding_snapshot=finding_snapshot,
            ):
                return None
        return self.get_proposal(merchant_id, proposal_id)

    def _reword_in_tx(
        self,
        now: datetime,
        merchant_id: str,
        actor: Actor,
        proposal: Proposal,
        draft_vi: str,
        draft_en: str,
        *,
        approval_rule_text: str | None = None,
        finding_snapshot: dict[str, object] | None = None,
    ) -> bool:
        """Inside a write: put these words in the proposal (its drafts and, when given, its approval
        sentence and the wording of its snapshot) with one event; False, and nothing written, when
        they are already its words. The snapshot hash is kept as the hash of the substance, so a
        proposal stored when wording was still in that hash takes the current one."""
        rule_text = (
            proposal.approval_rule_text if approval_rule_text is None else approval_rule_text
        )
        snapshot = proposal.finding_snapshot if finding_snapshot is None else finding_snapshot
        snapshot_hash = snapshot_identity_hash(snapshot)
        before = (
            proposal.draft_vi,
            proposal.draft_en,
            proposal.approval_rule_text,
            canonical_json(proposal.finding_snapshot),
            proposal.finding_snapshot_hash,
        )
        after = (draft_vi, draft_en, rule_text, canonical_json(snapshot), snapshot_hash)
        if before == after:
            return False
        self._conn.execute(
            "UPDATE proposals SET draft_vi = ?, draft_en = ?, approval_rule_text = ?,"
            " finding_snapshot = ?, finding_snapshot_hash = ? WHERE proposal_id = ?",
            (*after, proposal.proposal_id),
        )
        payload: dict[str, object] = {
            "previous_draft_vi_hash": sha256_hex(proposal.draft_vi),
            "previous_draft_en_hash": sha256_hex(proposal.draft_en),
            "draft_vi_hash": sha256_hex(draft_vi),
            "draft_en_hash": sha256_hex(draft_en),
        }
        if rule_text != proposal.approval_rule_text:
            payload["previous_approval_rule_text_hash"] = sha256_hex(proposal.approval_rule_text)
            payload["approval_rule_text_hash"] = sha256_hex(rule_text)
        if before[3:] != after[3:]:
            payload["previous_finding_snapshot_text_hash"] = sha256_hex(before[3])
            payload["finding_snapshot_text_hash"] = sha256_hex(after[3])
            payload["previous_finding_snapshot_hash"] = proposal.finding_snapshot_hash
            payload["finding_snapshot_hash"] = snapshot_hash
        self._insert_event(
            now,
            merchant_id,
            actor,
            AuditEventType.PROPOSAL_DRAFT_REWORDED,
            SubjectType.PROPOSAL,
            proposal.proposal_id,
            payload,
        )
        return True

    # --- following a case until it is closed (feature list F20) ------------------------------

    def _proposal_event(
        self,
        now: datetime,
        merchant_id: str,
        actor: Actor,
        kind: AuditEventType,
        pid: str,
        payload: dict[str, object],
    ) -> None:
        self._insert_event(now, merchant_id, actor, kind, SubjectType.PROPOSAL, pid, payload)

    def _note(self, name: str, note: str | None, *, required: bool) -> str | None:
        if note is not None:
            check_text(name, note)
        if required and (note is None or not note.strip()):
            raise InvalidInput(f"{name} is empty")
        return note

    def mark_sent(
        self, merchant_id: str, proposal_id: str, actor: Actor, note: str | None = None
    ) -> Proposal:
        """A person confirms they sent an approved (or exported) case; the system sends nothing.
        The approvals on record must still support it."""
        _merchant(merchant_id)
        check_id("proposal_id", proposal_id)
        self._note("note", note, required=False)
        with self._tx():
            now = self._now()
            self._require_role(
                now, merchant_id, actor, PREPARERS, "SEND", SubjectType.PROPOSAL, proposal_id
            )
            proposal = self._load_proposal(merchant_id, proposal_id)
            if proposal.state not in SENDABLE:
                raise InvalidState(f"the proposal is {proposal.state.value}")
            if not self._approvals_support(merchant_id, proposal):
                raise InvalidState("the approvals on record do not support sending it")
            self._conn.execute(
                "UPDATE proposals SET state = ?, sent_at = ?, sent_by_id = ?, sent_by_name = ?"
                " WHERE proposal_id = ?",
                (
                    ProposalState.SENT.value,
                    _iso(now),
                    actor.actor_id,
                    actor.display_name,
                    proposal_id,
                ),
            )
            self._proposal_event(
                now,
                merchant_id,
                actor,
                AuditEventType.PROPOSAL_SENT,
                proposal_id,
                {"from_state": proposal.state.value, "note": note},
            )
        return self.get_proposal(merchant_id, proposal_id)

    def _sent_proposal(self, now: datetime, merchant_id: str, proposal_id: str) -> Proposal:
        proposal = self._load_proposal(merchant_id, proposal_id)
        if proposal.state is not ProposalState.SENT:
            raise InvalidState(f"the proposal is {proposal.state.value}")
        return proposal

    def record_reply(
        self,
        merchant_id: str,
        proposal_id: str,
        actor: Actor,
        outcome: ReplyOutcome,
        note: str,
    ) -> Proposal:
        """A person records the partner's reply to a sent case, with what was said."""
        _merchant(merchant_id)
        check_id("proposal_id", proposal_id)
        outcome = as_enum(ReplyOutcome, outcome, "outcome")
        self._note("note", note, required=True)
        with self._tx():
            now = self._now()
            self._require_role(
                now, merchant_id, actor, PREPARERS, "REPLY", SubjectType.PROPOSAL, proposal_id
            )
            self._sent_proposal(now, merchant_id, proposal_id)
            assert actor.role is not None
            self._conn.execute(
                "INSERT INTO partner_replies (proposal_id, outcome, note, user_id, display_name,"
                " role, recorded_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
                (
                    proposal_id,
                    outcome.value,
                    note,
                    actor.actor_id,
                    actor.display_name,
                    actor.role.value,
                    _iso(now),
                ),
            )
            self._proposal_event(
                now,
                merchant_id,
                actor,
                AuditEventType.PARTNER_REPLY_RECORDED,
                proposal_id,
                {"outcome": outcome.value, "note": note},
            )
        return self.get_proposal(merchant_id, proposal_id)

    def record_leg(
        self,
        merchant_id: str,
        proposal_id: str,
        actor: Actor,
        leg: str,
        status: LegStatus,
        note: str | None = None,
    ) -> Proposal:
        """A person marks one leg of a sent reversal done, not applicable, or open again."""
        _merchant(merchant_id)
        check_id("proposal_id", proposal_id)
        status = as_enum(LegStatus, status, "status")
        if leg not in DEFAULT_CASE_PARAMS.reversal_legs.value:
            raise InvalidInput("leg is not a leg of a reversal")
        self._note("note", note, required=False)
        with self._tx():
            now = self._now()
            # the second approver marks the books only: with one approval, someone other than the
            # approver has to, and a merchant may have no other preparer
            markers = DECIDERS if leg == "BOOKS" else PREPARERS
            self._require_role(
                now, merchant_id, actor, markers, "MARK_LEG", SubjectType.PROPOSAL, proposal_id
            )
            proposal = self._sent_proposal(now, merchant_id, proposal_id)
            if proposal.closure_kind is not ClosureKind.REVERSAL:
                raise InvalidState("only a reversal has legs")
            latest = {mark.leg: mark.status for mark in proposal.legs}
            if latest.get(leg) is LegStatus.DONE and status is not LegStatus.OPEN:
                raise InvalidState(f"the leg {leg} is already done; reopen it first")
            if leg == "BOOKS" and status is not LegStatus.OPEN:
                approvers = {
                    a.user_id for a in proposal.approvals if a.decision is Decision.APPROVE
                }
                if len(approvers) < 2 and actor.actor_id in approvers:
                    raise BooksNeedSecondPerson("a correction of the books needs a second person")
            assert actor.role is not None
            self._conn.execute(
                "INSERT INTO case_legs (proposal_id, leg, status, note, user_id, display_name,"
                " role, recorded_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    proposal_id,
                    leg,
                    status.value,
                    note,
                    actor.actor_id,
                    actor.display_name,
                    actor.role.value,
                    _iso(now),
                ),
            )
            self._proposal_event(
                now,
                merchant_id,
                actor,
                AuditEventType.LEG_RECORDED,
                proposal_id,
                {"leg": leg, "status": status.value, "note": note},
            )
        return self.get_proposal(merchant_id, proposal_id)

    def _set_closed(
        self,
        now: datetime,
        merchant_id: str,
        proposal_id: str,
        actor: Actor,
        basis: CloseBasis,
        reason: str | None,
        credit_id: str | None,
        payload: dict[str, object],
    ) -> None:
        self._conn.execute(
            "UPDATE proposals SET state = ?, closed_at = ?, closed_by_id = ?, closed_by_name = ?,"
            " close_basis = ?, close_reason = ?, closing_credit_id = ? WHERE proposal_id = ?",
            (
                ProposalState.CLOSED.value,
                _iso(now),
                actor.actor_id,
                actor.display_name,
                basis.value,
                reason,
                credit_id,
                proposal_id,
            ),
        )
        self._proposal_event(
            now,
            merchant_id,
            actor,
            AuditEventType.PROPOSAL_CLOSED,
            proposal_id,
            {"basis": basis.value, **payload},
        )

    def close_case(
        self, merchant_id: str, proposal_id: str, actor: Actor, reason: str | None = None
    ) -> Proposal:
        """A person who may approve closes a sent case. A reversal closes only when every leg's
        latest mark is done or not applicable; a claim or any other action needs a reason."""
        _merchant(merchant_id)
        check_id("proposal_id", proposal_id)
        self._note("reason", reason, required=False)
        with self._tx():
            now = self._now()
            self._require_role(
                now, merchant_id, actor, DECIDERS, "CLOSE", SubjectType.PROPOSAL, proposal_id
            )
            proposal = self._sent_proposal(now, merchant_id, proposal_id)
            if proposal.closure_kind is ClosureKind.REVERSAL:
                latest = {mark.leg: mark.status for mark in proposal.legs}
                still_open = [
                    leg
                    for leg in DEFAULT_CASE_PARAMS.reversal_legs.value
                    if latest.get(leg, LegStatus.OPEN) is LegStatus.OPEN
                ]
                if still_open:
                    raise InvalidState(f"legs still open: {', '.join(still_open)}")
                basis = CloseBasis.LEGS
                legs: dict[str, object] = {leg: latest[leg].value for leg in latest}
                payload: dict[str, object] = {"reason": reason, "legs": legs}
            else:
                self._note("reason", reason, required=True)
                basis = CloseBasis.APPROVER
                payload = {"reason": reason}
            self._set_closed(now, merchant_id, proposal_id, actor, basis, reason, None, payload)
        return self.get_proposal(merchant_id, proposal_id)

    def close_by_credit(
        self, merchant_id: str, proposal_id: str, actor: Actor, credit: CreditSeen
    ) -> Proposal:
        """Close a sent claim on the bank credit the caller found: its amount must be the claimed
        amount, it must be booked on or after the local day the claim was sent, and no other case
        of the merchant may have closed on it."""
        _merchant(merchant_id)
        check_id("proposal_id", proposal_id)
        check_id("statement_line_id", credit.statement_line_id)
        with self._tx():
            now = self._now()
            self._require_role(
                now,
                merchant_id,
                actor,
                DECIDERS,
                "CLOSE",
                SubjectType.PROPOSAL,
                proposal_id,
                (ActorKind.SYSTEM,),
            )
            proposal = self._sent_proposal(now, merchant_id, proposal_id)
            if proposal.closure_kind is not ClosureKind.CLAIM:
                raise InvalidState("only a claim closes on a bank credit")
            claimed = next(c for c in proposal.components if c.kind is ComponentKind.CLAIM)
            assert proposal.sent_at is not None
            if credit.amount_vnd != claimed.amount_vnd:
                raise InvalidInput("the credit is not the claimed amount")
            if credit.booking_date < local_time(proposal.sent_at).date():
                raise InvalidInput("the credit was booked before the claim was sent")
            used = self._one(
                "SELECT 1 AS one FROM proposals WHERE merchant_id = ? AND closing_credit_id = ?",
                (merchant_id, credit.statement_line_id),
            )
            if used is not None:
                raise InvalidInput("the credit already closed another case")
            self._set_closed(
                now,
                merchant_id,
                proposal_id,
                actor,
                CloseBasis.BANK_CREDIT,
                None,
                credit.statement_line_id,
                {
                    "statement_line_id": credit.statement_line_id,
                    "amount_vnd": credit.amount_vnd,
                    "booking_date": credit.booking_date.isoformat(),
                },
            )
        return self.get_proposal(merchant_id, proposal_id)

    def resubmit(
        self,
        merchant_id: str,
        proposal_id: str,
        new: NewProposal,
        actor: Actor,
        note: str | None = None,
    ) -> Proposal:
        """The preparer resubmits a returned proposal: it is superseded and `new`, for the same
        findings, is created in its place, with no approval carried over."""
        _merchant(merchant_id)
        check_id("proposal_id", proposal_id)
        self._note("note", note, required=False)
        with self._tx():
            now = self._now()
            self._require_role(
                now, merchant_id, actor, PREPARERS, "RESUBMIT", SubjectType.PROPOSAL, proposal_id
            )
            returned = self._load_proposal(merchant_id, proposal_id)
            if returned.state is not ProposalState.REJECTED:
                raise InvalidState(f"the proposal is {returned.state.value}")
            if new.finding_ids != returned.finding_ids:
                raise InvalidInput("a resubmission is for the same findings")
            self._set_state(proposal_id, ProposalState.SUPERSEDED)
            # The new id is chosen first, so the resubmission event names it.
            new_id = uuid.uuid4().hex
            self._proposal_event(
                now,
                merchant_id,
                actor,
                AuditEventType.PROPOSAL_RESUBMITTED,
                proposal_id,
                {"note": note, "new_proposal_id": new_id},
            )
            self._create_in_tx(now, merchant_id, new, actor, proposal_id=new_id)
        return self.get_proposal(merchant_id, new_id)

    # --- determinations ---------------------------------------------------------------------

    def record_determination(
        self,
        merchant_id: str,
        subject_id: str,
        question: str,
        answer: DeterminationAnswer,
        note: str,
        actor: Actor,
    ) -> Determination:
        """Record the determination of a subject and release waiting proposals. One answer stands;
        only a deferral can be followed by another."""
        _merchant(merchant_id)
        check_id("subject_id", subject_id)
        answer = as_enum(DeterminationAnswer, answer, "answer")
        check_text("question", question)
        check_text("note", note)
        with self._tx():
            self._determine_in_tx(
                self._now(), merchant_id, subject_id, question, answer, note, actor
            )
        recorded = self.get_determination(merchant_id, subject_id)
        assert recorded is not None
        return recorded

    def _determine_in_tx(
        self,
        now: datetime,
        merchant_id: str,
        subject_id: str,
        question: str,
        answer: DeterminationAnswer,
        note: str,
        actor: Actor,
    ) -> tuple[str, list[str]]:
        """The body of `record_determination`, inside a transaction the caller opened; returns the
        determination id and the ids of the proposals it moved."""
        determination_id = uuid.uuid4().hex
        self._require_role(
            now, merchant_id, actor, DETERMINERS, "DETERMINE", SubjectType.FINDING, subject_id
        )
        defers = answer is DeterminationAnswer.DEFER
        standing = self._determination_row(merchant_id, subject_id)
        deferred = standing is not None and standing["answer"] == DeterminationAnswer.DEFER.value
        if standing is not None and (defers or not deferred):
            raise InvalidState("a determination is already recorded for this subject")
        assert actor.role is not None  # the role check above admits only roles
        table = "determinations_after_deferral" if deferred else "determinations"
        self._conn.execute(
            f"INSERT INTO {table} (determination_id, merchant_id, subject_id, question,"
            " answer, note, user_id, display_name, role, recorded_at)"
            " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                determination_id,
                merchant_id,
                subject_id,
                question,
                answer.value,
                note,
                actor.actor_id,
                actor.display_name,
                actor.role.value,
                _iso(now),
            ),
        )
        target = ProposalState.DEFERRED if defers else ProposalState.PROPOSED
        held = ProposalState.DEFERRED if deferred else ProposalState.NEEDS_DETERMINATION
        waiting = [
            str(r["proposal_id"])
            for r in self._all(
                "SELECT proposal_id FROM proposals WHERE merchant_id = ?"
                " AND determination_subject = ? AND state = ? ORDER BY rowid",
                (merchant_id, subject_id, held.value),
            )
        ]
        for waiting_id in waiting:
            self._set_state(waiting_id, target)
        self._insert_event(
            now,
            merchant_id,
            actor,
            AuditEventType.DETERMINATION_RECORDED,
            SubjectType.FINDING,
            subject_id,
            {
                "answer": answer.value,
                "note": note,
                "proposals": [{"proposal_id": p, "new_state": target.value} for p in waiting],
            },
        )
        return determination_id, waiting

    def record_determination_and_propose(
        self,
        merchant_id: str,
        subject_id: str,
        question: str,
        answer: DeterminationAnswer,
        note: str,
        actor: Actor,
        new: NewProposal | None,
        system: Actor,
    ) -> tuple[Determination, Proposal | None]:
        """Record the determination of a subject and, in the same transaction, release the
        proposals waiting on it or create `new`. Both audit events are written in order: the
        person's DETERMINATION_RECORDED, then the system's PROPOSAL_CREATED. A released proposal
        that rests on what `new` rests on takes `new`'s words, which no longer ask for the answer
        just recorded (the system's PROPOSAL_DRAFT_REWORDED). If any step fails, nothing of
        either is kept (an ACCESS_DENIED event for a refused role excepted)."""
        _merchant(merchant_id)
        check_id("subject_id", subject_id)
        answer = as_enum(DeterminationAnswer, answer, "answer")
        check_text("question", question)
        check_text("note", note)
        if answer is DeterminationAnswer.ACCEPT_AGENT:
            raise InvalidInput("ACCEPT_AGENT cannot be the basis of an action")
        if system.kind is not ActorKind.SYSTEM or system.merchant_id not in (None, merchant_id):
            raise InvalidInput("the proposal's actor must be a system actor of this merchant")
        if new is not None and new.determination_subject != subject_id:
            raise InvalidInput("the proposal is not about the subject answered")
        if new is not None and answer is DeterminationAnswer.DEFER:
            raise InvalidInput("a deferral creates no proposal")
        created_id: str | None = None
        with self._tx():
            now = self._now()
            _, moved = self._determine_in_tx(
                now, merchant_id, subject_id, question, answer, note, actor
            )
            if (
                new is not None
                and not moved
                and not self._has_live_proposal(merchant_id, subject_id)
            ):
                created_id = self._create_in_tx(now, merchant_id, new, system)
            if new is not None:
                new_hash = snapshot_identity_hash(new.finding_snapshot)
                for moved_id in moved:
                    released = self._load_proposal(merchant_id, moved_id)
                    if released.substance_hash == new_hash:
                        self._reword_in_tx(
                            now,
                            merchant_id,
                            system,
                            released,
                            new.draft_vi,
                            new.draft_en,
                            approval_rule_text=new.approval_rule_text,
                            finding_snapshot=dict(new.finding_snapshot),
                        )
        determination = self.get_determination(merchant_id, subject_id)
        assert determination is not None
        shown = created_id if created_id is not None else (moved[0] if moved else None)
        return determination, None if shown is None else self.get_proposal(merchant_id, shown)

    def _has_live_proposal(self, merchant_id: str, subject_id: str) -> bool:
        """Whether the merchant has a proposal about the subject that is not superseded."""
        found = self._conn.execute(
            "SELECT 1 FROM proposals WHERE merchant_id = ? AND determination_subject = ?"
            " AND state != ? LIMIT 1",
            (merchant_id, subject_id, ProposalState.SUPERSEDED.value),
        ).fetchone()
        return found is not None

    def get_determination(self, merchant_id: str, subject_id: str) -> Determination | None:
        """Return the determination recorded for a subject, if any."""
        _merchant(merchant_id)
        check_id("subject_id", subject_id)
        row = self._determination_row(merchant_id, subject_id)
        return None if row is None else _determination(row)

    # --- consent ----------------------------------------------------------------------------

    def record_consent(
        self,
        merchant_id: str,
        purpose: ConsentPurpose,
        decision: ConsentDecision,
        text_version: str,
        actor: Actor,
    ) -> Consent:
        """Append a grant or withdrawal of consent for a purpose."""
        _merchant(merchant_id)
        purpose = as_enum(ConsentPurpose, purpose, "purpose")
        decision = as_enum(ConsentDecision, decision, "decision")
        check_text("text_version", text_version)
        with self._tx():
            now = self._now()
            self._require_role(
                now, merchant_id, actor, CONSENTERS, "CONSENT", SubjectType.CONSENT, purpose.value
            )
            if not text_version.strip():
                raise InvalidInput("text_version is empty")
            assert actor.role is not None  # the role check above admits only roles
            granted = decision is ConsentDecision.GRANT
            status = ConsentStatus.GRANTED if granted else ConsentStatus.WITHDRAWN
            self._conn.execute(
                "INSERT INTO consents (merchant_id, purpose, status, user_id, display_name, role,"
                " text_version, recorded_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    merchant_id,
                    purpose.value,
                    status.value,
                    actor.actor_id,
                    actor.display_name,
                    actor.role.value,
                    text_version,
                    _iso(now),
                ),
            )
            self._insert_event(
                now,
                merchant_id,
                actor,
                AuditEventType.CONSENT_GRANTED if granted else AuditEventType.CONSENT_WITHDRAWN,
                SubjectType.CONSENT,
                purpose.value,
                {"purpose": purpose.value, "text_version": text_version},
            )
        return self.consent_status(merchant_id, purpose)

    def consent_status(self, merchant_id: str, purpose: ConsentPurpose) -> Consent:
        """Return the latest consent record for a purpose, or NOT_ASKED."""
        _merchant(merchant_id)
        purpose = as_enum(ConsentPurpose, purpose, "purpose")
        row = self._one(
            "SELECT * FROM consents WHERE merchant_id = ? AND purpose = ?"
            " ORDER BY consent_id DESC LIMIT 1",
            (merchant_id, purpose.value),
        )
        if row is None:
            return Consent(merchant_id, purpose, ConsentStatus.NOT_ASKED, None, None, None, None)
        return _consent(row)

    def list_consents(self, merchant_id: str) -> tuple[Consent, ...]:
        """Return one consent per purpose, in the enum's order."""
        _merchant(merchant_id)
        return tuple(self.consent_status(merchant_id, purpose) for purpose in ConsentPurpose)

    def has_active_consent(self, merchant_id: str, purpose: ConsentPurpose) -> bool:
        """True only when the latest record for the purpose is a grant."""
        _merchant(merchant_id)
        return self.consent_status(merchant_id, purpose).status is ConsentStatus.GRANTED

    # --- investigations ---------------------------------------------------------------------

    def _latest_attempt(self, merchant_id: str, investigation_id: str) -> Row | None:
        return self._one(
            "SELECT * FROM investigations WHERE merchant_id = ? AND investigation_id = ?"
            " ORDER BY attempt DESC LIMIT 1",
            (merchant_id, investigation_id),
        )

    def _resolve_runs(
        self, merchant_id: str, new: NewCase
    ) -> list[tuple[str, int, NewInvestigation | None, str]]:
        """Per run: (id, attempt, the run to insert or None, source), refusing a bad reference."""
        resolved: list[tuple[str, int, NewInvestigation | None, str]] = []
        for run in new.runs:
            if run.new is not None:
                latest = self._latest_attempt(merchant_id, run.new.investigation_id)
                content = _run_content(run.new)
                source = str(content[1])
                # only the rules-only run, which sends no request, is stored once for equal work;
                # every live run is an attempt of its own (design 4.5)
                if (
                    latest is not None
                    and source == ProposalSource.DETERMINISTIC.value
                    and tuple(latest[c] for c in RUN_COLUMNS) == content
                ):
                    attempt = int(latest["attempt"])
                    resolved.append((run.new.investigation_id, attempt, None, source))
                else:
                    attempt = 1 if latest is None else int(latest["attempt"]) + 1
                    resolved.append((run.new.investigation_id, attempt, run.new, source))
            elif run.reused is not None:
                row = self._one(
                    "SELECT * FROM investigations"
                    " WHERE merchant_id = ? AND investigation_id = ? AND attempt = ?",
                    (merchant_id, run.reused.investigation_id, run.reused.attempt),
                )
                if (
                    row is None
                    or row["order_id"] != new.order_id
                    or row["status"] != InvestigationStatus.COMPLETED.value
                    or row["result"] is None
                ):
                    raise InvalidInput("a reused run is a completed, accepted run of this order")
                resolved.append(
                    (run.reused.investigation_id, run.reused.attempt, None, str(row["source"]))
                )
        return resolved

    def _check_values(
        self, run: NewCaseRun, resolved: tuple[str, int, NewInvestigation | None, str]
    ) -> tuple[object, ...]:
        """The values of a case run's row, in `CHECK_COLUMNS` order."""
        return (
            resolved[0],
            resolved[1],
            0 if run.new is not None else 1,
            int(run.servable),
            run.disposition,
            _canon("outcomes", dict(run.outcomes)),
            _canon("issues", [list(issue) for issue in run.issues]),
            run.owner_replaced_with,
            int(run.text_replaced),
            run.agreement,
        )

    def _unchanged_case(
        self,
        merchant_id: str,
        new: NewCase,
        kind: DecisionKind,
        shown: CaseShown,
        values: list[tuple[object, ...]],
    ) -> str | None:
        """The id of the latest case of this run when `new` equals it in every value, else None."""
        latest = self._one(
            "SELECT c.* FROM investigation_cases c"
            " WHERE c.merchant_id = ? AND c.order_id = ? AND c.run_id = ? " + LATEST_CASE_ORDER,
            (merchant_id, new.order_id, new.run_id),
        )
        if latest is None:
            return None
        same = (
            latest["decision_kind"] == kind.value
            and latest["shown"] == shown.value
            and latest["agreement"] == new.agreement
            and latest["escalation"] == _canon("escalation", list(new.escalation))
            and latest["finding_facts"] == _canon("finding_facts", dict(new.finding_facts))
            and latest["shown_position"] == new.shown_position
        )
        if not same:
            return None
        stored = self._all(
            "SELECT * FROM investigation_case_runs WHERE case_id = ? ORDER BY position",
            (latest["case_id"],),
        )
        # whether a run was reused is how this case came about, not what it found: two cases that
        # agree in everything else are the same case
        compared = [c for c in CHECK_COLUMNS if c != "reused"]
        skip = CHECK_COLUMNS.index("reused")
        if [tuple(r[c] for c in compared) for r in stored] != [
            (*v[:skip], *v[skip + 1 :]) for v in values
        ]:
            return None
        return str(latest["case_id"])

    def record_case(self, merchant_id: str, new: NewCase, actor: Actor) -> RecordedCase:
        """Store one case with its runs and write its audit events, in one transaction.

        Investigation rows are only ever appended: a changed run of a stored id is the next
        attempt (design 4.5). An agent or system actor records; a user does not.
        """
        kind, shown = _check_case(merchant_id, new)
        with self._tx():
            now = self._now()
            self._require_role(
                now,
                merchant_id,
                actor,
                (),
                "RECORD_CASE",
                SubjectType.ORDER,
                new.order_id,
                (ActorKind.AGENT, ActorKind.SYSTEM),
            )
            resolved = self._resolve_runs(merchant_id, new)
            values = [self._check_values(r, p) for r, p in zip(new.runs, resolved, strict=True)]
            if all(p[2] is None for p in resolved):
                existing = self._unchanged_case(merchant_id, new, kind, shown, values)
                if existing is not None:
                    return RecordedCase(existing, False)
            stamp = _iso(now)
            for _, attempt, fresh, _ in resolved:
                if fresh is None:
                    continue
                run = fresh
                self._conn.execute(
                    "INSERT INTO investigations (merchant_id, investigation_id, attempt,"
                    f" {', '.join(RUN_COLUMNS)}, started_at, completed_at, recorded_at,"
                    " recorded_by_id) VALUES (?, ?, ?" + ", ?" * (len(RUN_COLUMNS) + 4) + ")",
                    (
                        merchant_id,
                        run.investigation_id,
                        attempt,
                        *_run_content(run),
                        _iso(run.started_at),
                        _iso(run.completed_at),
                        stamp,
                        actor.actor_id,
                    ),
                )
                self._insert_event(
                    now,
                    merchant_id,
                    actor,
                    AuditEventType.INVESTIGATION_COMPLETED,
                    SubjectType.INVESTIGATION,
                    run.investigation_id,
                    {
                        "order_id": run.order_id,
                        "attempt": attempt,
                        "source": as_enum(ProposalSource, run.source, "source").value,
                        "status": as_enum(InvestigationStatus, run.status, "status").value,
                        "failure_class": run.failure_class,
                        "tier": run.tier,
                        "model_asked": run.model_asked,
                        "model_served": run.model_served,
                        "effort": run.effort,
                        "prompt_version": run.prompt_version,
                        "input_hash": run.input_hash,
                        "message_ids": [
                            s["message_id"] for s in run.steps if s.get("message_id") is not None
                        ],
                        "usage": {
                            "input": run.input_tokens,
                            "output": run.output_tokens,
                            "cache_write": run.cache_write_tokens,
                            "cache_read": run.cache_read_tokens,
                        },
                        "cost_microcents": run.cost_microcents,
                    },
                )
            case_id = uuid.uuid4().hex
            self._conn.execute(
                "INSERT INTO investigation_cases (case_id, merchant_id, order_id, run_id,"
                " decision_kind, shown, agreement, escalation, finding_facts, shown_position,"
                " recorded_at, recorded_by_id) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    case_id,
                    merchant_id,
                    new.order_id,
                    new.run_id,
                    kind.value,
                    shown.value,
                    new.agreement,
                    _canon("escalation", list(new.escalation)),
                    _canon("finding_facts", dict(new.finding_facts)),
                    new.shown_position,
                    stamp,
                    actor.actor_id,
                ),
            )
            for position, (case_run, plan, row) in enumerate(
                zip(new.runs, resolved, values, strict=True), start=1
            ):
                self._conn.execute(
                    "INSERT INTO investigation_case_runs (case_id, position, merchant_id,"
                    f" {', '.join(CHECK_COLUMNS)}) VALUES (?, ?, ?"
                    + ", ?" * len(CHECK_COLUMNS)
                    + ")",
                    (case_id, position, merchant_id, *row),
                )
                investigation_id, attempt, _, source = plan
                self._insert_event(
                    now,
                    merchant_id,
                    actor,
                    AuditEventType.CHECK_REPORTED,
                    SubjectType.INVESTIGATION,
                    investigation_id,
                    {
                        "case_id": case_id,
                        "position": position,
                        "order_id": new.order_id,
                        "attempt": attempt,
                        "run_id": new.run_id,
                        "reused": case_run.reused is not None,
                        "disposition": case_run.disposition,
                        "fired": [r for r, o in case_run.outcomes.items() if o == "FIRED"],
                        "issues": [list(issue) for issue in case_run.issues],
                        "owner_replaced_with": case_run.owner_replaced_with,
                        "text_replaced": case_run.text_replaced,
                        "shown": shown.value,
                    },
                )
                if source == ProposalSource.LIVE.value:
                    self._insert_event(
                        now,
                        merchant_id,
                        actor,
                        AuditEventType.AGREEMENT_COMPUTED,
                        SubjectType.INVESTIGATION,
                        investigation_id,
                        {
                            "case_id": case_id,
                            "position": position,
                            "order_id": new.order_id,
                            "attempt": attempt,
                            "run_id": new.run_id,
                            "agreement": case_run.agreement,
                            "escalation": list(new.escalation),
                        },
                    )
            return RecordedCase(case_id, True)

    def reusable_investigations(self, merchant_id: str) -> tuple[StoredInvestigation, ...]:
        """The stored investigations of this merchant that a later run may reuse: per investigation
        id the latest attempt, kept only when it is live, completed and has a result."""
        _merchant(merchant_id)
        rows = self._all(
            "SELECT i.* FROM investigations i WHERE i.merchant_id = ? AND i.attempt ="
            " (SELECT MAX(attempt) FROM investigations"
            "  WHERE merchant_id = i.merchant_id AND investigation_id = i.investigation_id)"
            " AND i.source = ? AND i.status = ? AND i.result IS NOT NULL"
            " ORDER BY i.investigation_id",
            (merchant_id, ProposalSource.LIVE.value, InvestigationStatus.COMPLETED.value),
        )
        return tuple(_stored_investigation(r) for r in rows)

    def _view(self, case_row: Row, check_row: Row) -> InvestigationView:
        found = self._one(
            "SELECT * FROM investigations"
            " WHERE merchant_id = ? AND investigation_id = ? AND attempt = ?",
            (case_row["merchant_id"], check_row["investigation_id"], check_row["attempt"]),
        )
        if found is None:
            raise NotFound("investigation not found")
        return InvestigationView(
            investigation=_stored_investigation(found),
            check=_stored_check(check_row),
            finding_facts=json.loads(case_row["finding_facts"]),
        )

    def get_investigation(
        self, merchant_id: str, investigation_id: str
    ) -> InvestigationView | None:
        """The latest attempt of an id with the check of the latest case that used it."""
        _merchant(merchant_id)
        try:
            check_id("investigation_id", investigation_id)
        except InvalidInput:
            return None
        latest = self._latest_attempt(merchant_id, investigation_id)
        if latest is None:
            return None
        check_row = self._one(
            "SELECT r.* FROM investigation_case_runs r"
            " JOIN investigation_cases c ON c.case_id = r.case_id"
            " WHERE r.merchant_id = ? AND r.investigation_id = ? AND r.attempt = ? "
            + LATEST_CASE_ORDER,
            (merchant_id, investigation_id, latest["attempt"]),
        )
        case_row = (
            None
            if check_row is None
            else self._one(
                "SELECT * FROM investigation_cases WHERE case_id = ?", (check_row["case_id"],)
            )
        )
        if check_row is None or case_row is None:
            return None
        return self._view(case_row, check_row)

    def case_runs(self, merchant_id: str, case_id: str) -> tuple[InvestigationView, ...]:
        """Every run of a case in the order they were made, the shown one among them."""
        _merchant(merchant_id)
        case_row = self._one(
            "SELECT * FROM investigation_cases WHERE merchant_id = ? AND case_id = ?",
            (merchant_id, case_id),
        )
        if case_row is None:
            return ()
        checks = self._all(
            "SELECT * FROM investigation_case_runs WHERE case_id = ? ORDER BY position",
            (case_id,),
        )
        return tuple(self._view(case_row, check) for check in checks)

    def latest_case(
        self, merchant_id: str, order_id: str, run_id: str, *, until: datetime | None = None
    ) -> CaseView | None:
        """The most recently recorded case of an order under a rule run, with its shown run; with
        `until`, the one that stood at that moment."""
        _merchant(merchant_id)
        try:
            check_id("order_id", order_id)
            check_id("run_id", run_id)
        except InvalidInput:
            return None
        row = self._one(
            "SELECT c.* FROM investigation_cases c"
            " WHERE c.merchant_id = ? AND c.order_id = ? AND c.run_id = ?"
            " AND (? IS NULL OR c.recorded_at <= ?) " + LATEST_CASE_ORDER,
            (merchant_id, order_id, run_id, *([None if until is None else _iso(until)] * 2)),
        )
        if row is None:
            return None
        shown_run = None
        if row["shown_position"] is not None:
            check_row = self._one(
                "SELECT * FROM investigation_case_runs WHERE case_id = ? AND position = ?",
                (row["case_id"], row["shown_position"]),
            )
            if check_row is not None:
                shown_run = self._view(row, check_row)
        return CaseView(
            case_id=str(row["case_id"]),
            order_id=str(row["order_id"]),
            run_id=str(row["run_id"]),
            decision_kind=DecisionKind(row["decision_kind"]),
            shown=CaseShown(row["shown"]),
            agreement=str(row["agreement"]),
            escalation=tuple(json.loads(row["escalation"])),
            recorded_at=datetime.fromisoformat(row["recorded_at"]),
            shown_run=shown_run,
        )

    # --- audit ------------------------------------------------------------------------------

    def append_event(
        self,
        merchant_id: str | None,
        actor: Actor,
        event_type: AuditEventType,
        subject_type: SubjectType,
        subject_id: str,
        payload: dict[str, object],
    ) -> AuditEvent:
        """Append one audit event of a kind later work reports, in its own transaction."""
        if merchant_id is not None:
            _merchant(merchant_id)
        check_id("subject_id", subject_id)
        event_type = as_enum(AuditEventType, event_type, "event_type")
        subject_type = as_enum(SubjectType, subject_type, "subject_type")
        if not isinstance(payload, dict):
            raise InvalidInput("payload must be an object")
        if event_type not in APPENDABLE:
            raise InvalidInput(f"{event_type.value} events are written by the store itself")
        with self._tx():
            now = self._now()
            self._require_role(
                now,
                merchant_id,
                actor,
                DECIDERS,
                "APPEND_EVENT",
                subject_type,
                subject_id,
                (ActorKind.AGENT, ActorKind.SYSTEM),
            )
            return self._insert_event(
                now, merchant_id, actor, event_type, subject_type, subject_id, payload
            )

    # --- decisions on a customer credit tied to no order (F06) -----------------------------

    def record_credit_match(
        self,
        merchant_id: str,
        statement_line_id: str,
        decision: CreditMatchDecision,
        order_id: str | None,
        amount_vnd: int,
        actor: Actor,
    ) -> AuditEvent:
        """Record that a person confirmed an order for a credit, rejected a suggested order, or
        found that no order fits. One audit event; the credit's state is read back from the trail.
        The caller has checked that the line and the order belong to the merchant."""
        _merchant(merchant_id)
        check_id("statement_line_id", statement_line_id)
        decision = as_enum(CreditMatchDecision, decision, "decision")
        if decision is CreditMatchDecision.NONE_FITS:
            if order_id is not None:
                raise InvalidInput("no order is named when none fits")
        else:
            check_id("order_id", order_id)
        if not _is_money(amount_vnd):
            raise InvalidInput("amount_vnd must be a whole number of VND, not negative")
        with self._tx():
            now = self._now()
            self._require_role(
                now,
                merchant_id,
                actor,
                DECIDERS,
                "RECORD_CREDIT_MATCH",
                SubjectType.BANK_LINE,
                statement_line_id,
            )
            standing = standing_decisions(self._credit_match_events(merchant_id))
            stack = standing.get(statement_line_id, [])
            if any(s.decision is not CreditMatchDecision.REJECT for s in stack):
                raise InvalidState("the credit already has a decision; undo it first")
            if decision is CreditMatchDecision.REJECT and any(
                s.order_id == order_id for s in stack
            ):
                raise InvalidState("this order is already rejected for the credit")
            if decision is CreditMatchDecision.CONFIRM and any(
                s.decision is CreditMatchDecision.CONFIRM and s.order_id == order_id
                for other in standing.values()
                for s in other
            ):
                raise InvalidState("this order is already confirmed for a credit")
            return self._insert_event(
                now,
                merchant_id,
                actor,
                AuditEventType.CREDIT_MATCH_RECORDED,
                SubjectType.BANK_LINE,
                statement_line_id,
                {"decision": decision.value, "orderId": order_id, "amountVnd": amount_vnd},
            )

    def undo_credit_match(
        self, merchant_id: str, statement_line_id: str, actor: Actor
    ) -> AuditEvent:
        """Take back the latest decision of a credit that still stands: one audit event."""
        _merchant(merchant_id)
        check_id("statement_line_id", statement_line_id)
        with self._tx():
            now = self._now()
            self._require_role(
                now,
                merchant_id,
                actor,
                DECIDERS,
                "UNDO_CREDIT_MATCH",
                SubjectType.BANK_LINE,
                statement_line_id,
            )
            stack = standing_decisions(self._credit_match_events(merchant_id)).get(
                statement_line_id, []
            )
            if not stack:
                raise InvalidState("the credit has no decision to undo")
            latest = stack[-1]
            return self._insert_event(
                now,
                merchant_id,
                actor,
                AuditEventType.CREDIT_MATCH_UNDONE,
                SubjectType.BANK_LINE,
                statement_line_id,
                {"decision": latest.decision.value, "orderId": latest.order_id},
            )

    def _credit_match_events(self, merchant_id: str) -> tuple[AuditEvent, ...]:
        return tuple(
            e
            for e in self.audit_events(merchant_id, SubjectType.BANK_LINE)
            if e.event_type
            in (AuditEventType.CREDIT_MATCH_RECORDED, AuditEventType.CREDIT_MATCH_UNDONE)
        )

    def credit_match_states(self, merchant_id: str) -> dict[str, CreditMatchState]:
        """The standing decision state of every bank line of the merchant that has one."""
        _merchant(merchant_id)
        return states_of(self._credit_match_events(merchant_id))

    def audit_events(
        self,
        merchant_id: str,
        subject_type: SubjectType | None = None,
        subject_id: str | None = None,
    ) -> tuple[AuditEvent, ...]:
        """Return this merchant's audit events in sequence order, optionally filtered."""
        _merchant(merchant_id)
        sql = "SELECT * FROM audit_events WHERE merchant_id = ?"
        args: list[object] = [merchant_id]
        if subject_type is not None:
            sql += " AND subject_type = ?"
            args.append(subject_type.value)
        if subject_id is not None:
            sql += " AND subject_id = ?"
            args.append(subject_id)
        return tuple(_event(row) for row in self._all(sql + " ORDER BY sequence", args))

    def verify_chain(self, expect: ChainHead | None = None) -> ChainReport:
        """Recompute every event hash and check links and sequence numbers.

        `expect` is a head recorded earlier; the event it names must still hold that hash.
        """
        return check_chain(self._all("SELECT * FROM audit_events ORDER BY sequence"), expect)
