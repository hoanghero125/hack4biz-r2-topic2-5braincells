"""Typed contracts for AI investigations and the fact registry.

Matches docs/proposal/agent-contracts.md sections 3.1 and 7, and docs/proposal/architecture.md
sections 2.2 and 4.9. The model's output types live in `mra.agent.schema` (agent-contracts 4); the
stand-in's input lives in `mra.agent.deterministic` (agent-contracts 7).
Imports nothing from mra.guard, mra.workflow, mra.core.classify, mra.core.sizing,
or mra.core.pipeline.
"""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass
from datetime import date, datetime
from enum import StrEnum

from mra.agent.schema import RECORD_ID_MAX, TOKEN, BilingualText, InvestigationResult
from mra.core.params import DEFAULT_AGENT_PARAMS, DEFAULT_PARAMS, AgentParams
from mra.core.records import MerchantId, OrderId

_ID_MAX = DEFAULT_PARAMS.identifier_max_length.value
_RECORD_ID = re.compile(f"{TOKEN}{{1,{RECORD_ID_MAX}}}")
_VALUE_TOKEN = re.compile(f"{TOKEN}{{1,{_ID_MAX}}}")
_FIELD_NAME = re.compile(f"[a-z0-9_]{{1,{_ID_MAX}}}")


class Tier(StrEnum):
    """Which model runs a case (agent-contracts 1, design 4.1)."""

    ROUTINE = "routine"
    UPPER = "upper"


class InvestigationSource(StrEnum):
    LIVE = "LIVE"
    DETERMINISTIC = "DETERMINISTIC"


class InvestigationStatus(StrEnum):
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"


class FailureClass(StrEnum):
    """The ways a case can fail (design 4.8, agent-contracts 2)."""

    OUT_OF_SCOPE = "OUT_OF_SCOPE"  # the order is not the merchant's: no request is made
    TIMEOUT = "TIMEOUT"  # the investigation's wall clock ran out, or a request timed out
    API_ERROR = "API_ERROR"  # a request failed for a reason of the service other than a timeout
    # a limit was reached: the turns, the tool calls or the output-token ceiling
    BUDGET = "BUDGET"
    REFUSAL = "REFUSAL"  # the model stopped with a refusal
    # a model turn was cut off at the token limit for the second time in the investigation
    TRUNCATED = "TRUNCATED"
    # the answer is not a result that fits the schema, or the model stopped in a way that gives
    # none
    BAD_SCHEMA = "BAD_SCHEMA"
    WRONG_ORDER = "WRONG_ORDER"  # the result is for another order than the one asked
    # the model ended its turn without a tool call, and again after being asked to call one
    NO_TOOL_CALL = "NO_TOOL_CALL"
    # an exception was raised inside a tool call, or the dossier could not be built before any
    # request
    TOOL_ERROR = "TOOL_ERROR"


class StepKind(StrEnum):
    MODEL_TURN = "MODEL_TURN"
    TOOL_CALL = "TOOL_CALL"


class ValueType(StrEnum):
    """The eight value types of agent-contracts 3.1."""

    VND = "vnd"
    DATE = "date"
    DATETIME = "datetime"
    INT = "int"
    BPS = "bps"
    CODE = "code"
    BOOL = "bool"
    ID = "id"


RULES_ONLY_LABEL = BilingualText(vi="Chỉ theo quy tắc", en="Rules only")


@dataclass(frozen=True, slots=True)
class Usage:
    """Token counts of one or more model turns."""

    input_tokens: int
    output_tokens: int
    cache_creation_input_tokens: int
    cache_read_input_tokens: int

    def plus(self, other: Usage) -> Usage:
        return Usage(
            self.input_tokens + other.input_tokens,
            self.output_tokens + other.output_tokens,
            self.cache_creation_input_tokens + other.cache_creation_input_tokens,
            self.cache_read_input_tokens + other.cache_read_input_tokens,
        )


ZERO_USAGE = Usage(0, 0, 0, 0)


@dataclass(frozen=True, slots=True)
class Step:
    """One row of the trace (design 2.3, 4.10)."""

    sequence: int  # 1, 2, ... within the investigation
    kind: StepKind
    model_served: str | None  # MODEL_TURN only
    message_id: str | None  # MODEL_TURN only
    stop_reason: str | None  # MODEL_TURN only
    usage: Usage  # MODEL_TURN; ZERO_USAGE on a TOOL_CALL
    tool_name: str | None  # TOOL_CALL only
    tool_input: str | None  # TOOL_CALL: canonical JSON
    tool_output: str | None  # TOOL_CALL: the exact JSON sent back to the model
    is_error: bool  # TOOL_CALL: the result was an error envelope
    error: str | None  # the exception's class name or the status; never a message


class RegistryConflict(ValueError):
    """A second registration of a record or field with different content."""


@dataclass(frozen=True, slots=True)
class RecordEntry:
    record_id: str
    table: str
    sources: tuple[str, ...]  # the loaded records it was built from


@dataclass(frozen=True, slots=True)
class FactEntry:
    """One (record_id, field) value registered when returned by a tool."""

    record_id: str
    field: str
    value: int | str | bool
    value_type: ValueType
    names_record: bool  # the value is the id of a loaded record
    labels: tuple[str, ...]  # e.g. ASSUMED_CARD_RAIL, PROJECTION


@dataclass(frozen=True, slots=True)
class Resolved:
    record: RecordEntry
    field: FactEntry | None


def _fits(value: object, value_type: ValueType) -> bool:
    """Whether `value` is a value of `value_type`; no list is ever a value."""
    if value_type in (ValueType.VND, ValueType.INT, ValueType.BPS):
        return type(value) is int
    if value_type is ValueType.BOOL:
        return type(value) is bool
    if not isinstance(value, str):
        return False
    try:
        if value_type is ValueType.DATE:
            return date.fromisoformat(value).isoformat() == value
        if value_type is ValueType.DATETIME:
            datetime.fromisoformat(value)
            return True
    except ValueError:
        return False
    return _VALUE_TOKEN.fullmatch(value) is not None


class FactRegistry:
    """Per-investigation registry of every record and (record, field) exposed to the agent.

    A reference resolves from what was registered and never from the shape of an identifier."""

    def __init__(self) -> None:
        self._records: dict[str, RecordEntry] = {}
        self._fields: dict[tuple[str, str], FactEntry] = {}

    def add_record(self, record_id: str, table: str, sources: tuple[str, ...]) -> None:
        if _RECORD_ID.fullmatch(record_id) is None:
            raise ValueError("a record id is a run of identifier characters of bounded length")
        entry = RecordEntry(record_id, table, tuple(sources))
        known = self._records.get(record_id)
        if known is None:
            self._records[record_id] = entry
        elif known != entry:
            raise RegistryConflict(f"record {record_id!r} is already registered differently")

    def add_field(
        self,
        record_id: str,
        field: str,
        value: int | str | bool,
        value_type: ValueType,
        *,
        names_record: bool = False,
        labels: tuple[str, ...] = (),
    ) -> None:
        if record_id not in self._records:
            raise ValueError(f"record {record_id!r} was never added")
        if _FIELD_NAME.fullmatch(field) is None:
            raise ValueError("a field name is lower-case letters, digits and underscores")
        kind = ValueType(value_type)
        if not _fits(value, kind):
            raise ValueError(f"the value of {record_id}.{field} does not fit the type {kind.value}")
        entry = FactEntry(record_id, field, value, kind, names_record, tuple(labels))
        known = self._fields.get((record_id, field))
        if known is None:
            self._fields[(record_id, field)] = entry
        elif known != entry:
            raise RegistryConflict(f"field {record_id}.{field} is already registered differently")

    def resolve(self, reference: str) -> Resolved | None:
        """The registered record, or the registered field of one, that `reference` names.

        The whole text is tried as a record id first, then split at the last dot (a field name
        has none). Nothing else is read from the text."""
        whole = self._records.get(reference)
        if whole is not None:
            return Resolved(whole, None)
        head, dot, name = reference.rpartition(".")
        if not dot:
            return None
        record = self._records.get(head)
        entry = self._fields.get((head, name))
        if record is None or entry is None:
            return None
        return Resolved(record, entry)

    def records(self) -> tuple[RecordEntry, ...]:
        return tuple(self._records[key] for key in sorted(self._records))

    def fields(self) -> tuple[FactEntry, ...]:
        return tuple(self._fields[key] for key in sorted(self._fields))

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, FactRegistry):
            return NotImplemented
        return self._records == other._records and self._fields == other._fields

    __hash__ = None  # type: ignore[assignment]


def canonical_json(value: object) -> str:
    """Canonical JSON: sorted keys, no spaces, characters as they are. The canonical form of the
    input is what the input hashes are taken over; `investigation_id` keeps its own form."""
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def investigation_id(
    *,
    source: InvestigationSource,
    tier: Tier | None,
    model_asked: str | None,
    effort: str | None,
    prompt_version: str | None,
    input_hash: str,
    order_id: str,
    agent_params: AgentParams = DEFAULT_AGENT_PARAMS,
) -> str:
    """The id of an investigation: equal inputs give the same id, the cache key of design 2.3."""
    parts = [source.value, tier, model_asked, effort, prompt_version, input_hash, order_id]
    digest = hashlib.sha256(json.dumps(parts).encode("utf-8")).hexdigest()
    return "inv-" + digest[: agent_params.investigation_id_hex_length.value]


@dataclass(frozen=True, slots=True)
class Investigation:
    """One completed or failed investigation.

    No field has a default, and a state the design forbids is refused when the value is built."""

    investigation_id: str
    order_id: OrderId
    merchant_id: MerchantId
    source: InvestigationSource
    status: InvestigationStatus
    result: InvestigationResult | None
    failure_class: FailureClass | None
    tier: Tier | None
    model_asked: str | None
    model_served: str | None
    effort: str | None
    prompt_version: str | None
    input_hash: str
    usage: Usage
    trace: tuple[Step, ...]
    registry: FactRegistry

    def __post_init__(self) -> None:
        completed = self.status is InvestigationStatus.COMPLETED
        if completed and self.result is None:
            raise ValueError("a completed investigation has a result")
        if not completed and self.result is not None:
            raise ValueError("a failed investigation has no result")
        if not completed and self.failure_class is None:
            raise ValueError("a failed investigation names its failure class")
        if completed and self.failure_class is not None:
            raise ValueError("a completed investigation has no failure class")
        if self.result is not None and self.result.order_id != self.order_id:
            raise ValueError("the result is about another order")
        if self.source is InvestigationSource.DETERMINISTIC:
            if not completed:
                raise ValueError("a rules-only investigation does not fail")
            run_fields = (
                self.tier,
                self.model_asked,
                self.model_served,
                self.effort,
                self.prompt_version,
            )
            if any(value is not None for value in run_fields):
                raise ValueError("a rules-only investigation has no model fields")
            if self.trace or self.usage != ZERO_USAGE:
                raise ValueError("a rules-only investigation has no trace and no usage")
        else:
            required = (self.tier, self.model_asked, self.effort, self.prompt_version)
            if any(value is None for value in required):
                raise ValueError("a live investigation names its tier, model, effort and prompt")

    @property
    def label(self) -> BilingualText | None:
        """The rules-only label, derived from the source and never stored (agent-contracts 7)."""
        return RULES_ONLY_LABEL if self.source is InvestigationSource.DETERMINISTIC else None
