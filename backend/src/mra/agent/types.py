"""Typed contracts for AI investigations, fact registries, and deterministic stand-ins.

Matches docs/proposal/agent-contracts.md sections 3.1, 4, and 7, and
docs/proposal/architecture.md sections 2.2 and 4.9.
Imports nothing from mra.guard, mra.workflow, mra.core.classify, mra.core.sizing,
or mra.core.pipeline.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import date
from enum import StrEnum
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

MAX_ID_LENGTH = 128
MAX_TEXT_LENGTH = 4_000
MAX_LIST_ITEMS = 64

CATALOGUE_CAUSE_CODES: tuple[str, ...] = (
    "NONE",
    "IN_TRANSIT",
    "FEE_NOT_ACCRUED",
    "FEE_OVERCHARGE",
    "STALE_FEE_SCHEDULE",
    "SETTLEMENT_LATE",
    "REFUND_NOT_SYNCED",
    "COD_NOT_REMITTED",
    "TRANSFER_UNMATCHED",
    "DUPLICATE_CAPTURE",
    "PARTIAL_PAYMENT",
    "PLATFORM_SUBSIDY_MISSING",
    "COMMISSION_NOT_ACCRUED",
    "PROVIDER_HOLD",
    "SHIPPING_OMITTED",
    "CHARGEBACK",
    "CANCEL_NOT_REFUNDED",
    "ORDER_MAPPING_ERROR",
    "FALSE_PAYMENT_SUCCESS",
    "CASH_DRAWER_SHORT",
    "WITHHOLDING_NOT_ACCRUED",
    "PAYOUT_NETTING",
)

INVESTIGATION_CAUSE_CODES: tuple[str, ...] = (*CATALOGUE_CAUSE_CODES, "UNDETERMINED")

ALLOWED_FINDING_REFS: frozenset[str] = frozenset(
    {
        "finding.exposure_vnd",
        "finding.action_amount_vnd",
        "finding.book_gap_vnd",
        "finding.recheck_date",
        "finding.reference_deadline",
    }
)

CauseCode = Literal[
    "NONE",
    "IN_TRANSIT",
    "FEE_NOT_ACCRUED",
    "FEE_OVERCHARGE",
    "STALE_FEE_SCHEDULE",
    "SETTLEMENT_LATE",
    "REFUND_NOT_SYNCED",
    "COD_NOT_REMITTED",
    "TRANSFER_UNMATCHED",
    "DUPLICATE_CAPTURE",
    "PARTIAL_PAYMENT",
    "PLATFORM_SUBSIDY_MISSING",
    "COMMISSION_NOT_ACCRUED",
    "PROVIDER_HOLD",
    "SHIPPING_OMITTED",
    "CHARGEBACK",
    "CANCEL_NOT_REFUNDED",
    "ORDER_MAPPING_ERROR",
    "FALSE_PAYMENT_SUCCESS",
    "CASH_DRAWER_SHORT",
    "WITHHOLDING_NOT_ACCRUED",
    "PAYOUT_NETTING",
    "UNDETERMINED",
]

ActionComponent = Literal[
    "WAIT",
    "CLAIM",
    "PROVIDE_DOCUMENTS",
    "DISPUTE_CHARGEBACK",
    "REFUND_CUSTOMER",
    "COLLECT_FROM_CUSTOMER",
    "BOOK_CORRECTION",
    "LINK_CORRECTION",
    "APPLY_BANK_CREDIT",
    "INTERNAL_REVIEW",
]

Recipient = Literal[
    "CARRIER",
    "PROVIDER",
    "MARKETPLACE",
    "CUSTOMER",
    "INTERNAL",
    "NONE",
]

OwnerTeam = Literal[
    "merchant_finance",
    "payment_ops",
    "marketplace_ops",
    "carrier_ops",
    "bank_recon",
    "store_ops",
]

Confidence = Literal["HIGH", "MEDIUM", "LOW"]
HypothesisStatus = Literal["SUPPORTED", "REJECTED", "UNRESOLVED"]


class InvestigationSource(StrEnum):
    LIVE = "LIVE"
    DETERMINISTIC = "DETERMINISTIC"


class InvestigationStatus(StrEnum):
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"


class BilingualText(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    vi: str = Field(min_length=1, max_length=MAX_TEXT_LENGTH)
    en: str = Field(min_length=1, max_length=MAX_TEXT_LENGTH)


RULES_ONLY_LABEL = BilingualText(vi="Chỉ dùng quy tắc", en="Rules only")


class Hypothesis(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    cause: CauseCode
    status: HypothesisStatus
    statement: BilingualText
    evidence_for: tuple[str, ...] = Field(max_length=MAX_LIST_ITEMS)
    evidence_against: tuple[str, ...] = Field(max_length=MAX_LIST_ITEMS)


class HumanDetermination(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    required: bool
    question: BilingualText | None


class ProposedAction(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    components: tuple[ActionComponent, ...] = Field(max_length=MAX_LIST_ITEMS)
    recipient: Recipient
    owner_team: OwnerTeam
    plain_summary: BilingualText
    draft: BilingualText


class InvestigationResult(BaseModel):
    """Structured output of one order investigation (agent-contracts.md section 4)."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    order_id: str = Field(min_length=1, max_length=MAX_ID_LENGTH)
    primary_cause: CauseCode
    additional_causes: tuple[CauseCode, ...] = Field(max_length=MAX_LIST_ITEMS)
    confidence: Confidence
    hypotheses: tuple[Hypothesis, ...] = Field(max_length=MAX_LIST_ITEMS)
    conclusion_under_all_hypotheses: BilingualText | None
    human_determination: HumanDetermination
    explanation: BilingualText
    proposed_action: ProposedAction


@dataclass(frozen=True, slots=True)
class FactEntry:
    """One (record_id, field) value registered when returned by a tool."""

    record_id: str
    field: str
    value: Any
    value_type: str  # vnd, date, datetime, int, bps, code, bool, id
    table: str | None = None
    labels: tuple[str, ...] = ()


class FactRegistry:
    """Per-investigation registry of every record and (record, field) exposed to the agent."""

    def __init__(self) -> None:
        self._records: set[str] = set()
        self._entries: dict[tuple[str, str], FactEntry] = {}

    def register_record(self, record_id: str, table: str | None = None) -> None:
        self._records.add(record_id)
        if table is not None:
            self._entries.setdefault(
                (record_id, "id"),
                FactEntry(
                    record_id=record_id,
                    field="id",
                    value=record_id,
                    value_type="id",
                    table=table,
                ),
            )

    def register_field(
        self,
        record_id: str,
        field_name: str,
        value: Any,
        value_type: str,
        table: str | None = None,
        labels: tuple[str, ...] = (),
    ) -> None:
        self._records.add(record_id)
        self._entries[(record_id, field_name)] = FactEntry(
            record_id=record_id,
            field=field_name,
            value=value,
            value_type=value_type,
            table=table,
            labels=labels,
        )

    def has_ref(self, ref: str) -> bool:
        """Return True if ref ('ID' or 'ID.field') exists in this registry."""
        if "." in ref:
            rec_id, field_name = ref.split(".", 1)
            return (rec_id, field_name) in self._entries
        return ref in self._records

    def get(self, record_id: str, field_name: str) -> FactEntry | None:
        return self._entries.get((record_id, field_name))

    def labels_for(self, record_id: str, field_name: str) -> tuple[str, ...]:
        entry = self._entries.get((record_id, field_name))
        return () if entry is None else entry.labels

    @property
    def record_ids(self) -> frozenset[str]:
        return frozenset(self._records)

    @property
    def entries(self) -> Mapping[tuple[str, str], FactEntry]:
        return self._entries


@dataclass(frozen=True, slots=True)
class StandInFacts:
    """Plain six-field input handed to the deterministic stand-in (architecture.md 2.2).

    The caller populates `components` and `recipient` from `core.policy.decide`; the stand-in
    never re-infers actions from `cause_code`.
    """

    cause_code: CauseCode
    amounts: Mapping[str, int] = field(default_factory=dict)
    dates: Mapping[str, date] = field(default_factory=dict)
    references: tuple[str, ...] = ()
    components: tuple[ActionComponent, ...] = ()
    recipient: Recipient = "NONE"


@dataclass(frozen=True, slots=True)
class Investigation:
    """One completed or failed investigation record."""

    order_id: str
    merchant_id: str
    source: InvestigationSource
    status: InvestigationStatus
    result: InvestigationResult | None
    stop_reason: str | None = None
    failure_class: str | None = None
    model_asked: str | None = None
    model_served: str | None = None
    prompt_version: str | None = None
    registry: FactRegistry | None = None
    rules_only_label: BilingualText | None = None


_UNSUPPORTED_SCHEMA_KEYS: frozenset[str] = frozenset(
    {"minLength", "maxLength", "minItems", "maxItems"}
)


def _strip_unsupported_schema_keys(node: Any) -> Any:
    """Strip JSON Schema constraints unsupported by Anthropic constrained outputs."""
    if isinstance(node, dict):
        return {
            k: _strip_unsupported_schema_keys(v)
            for k, v in node.items()
            if k not in _UNSUPPORTED_SCHEMA_KEYS
        }
    if isinstance(node, list):
        return [_strip_unsupported_schema_keys(item) for item in node]
    return node


def investigation_json_schema() -> dict[str, Any]:
    """Return the JSON schema for Anthropic structured output."""
    schema = _strip_unsupported_schema_keys(InvestigationResult.model_json_schema())
    assert isinstance(schema, dict)
    return schema
