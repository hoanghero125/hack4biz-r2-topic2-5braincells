"""The shape of the model's answer (agent-contracts 4).

One cause list, built from the loaded catalogue plus `UNDETERMINED`; component, recipient and owner
lists built from the core; strict parsing through `validate_result`; size limits read from
`AgentParams` and `RuleParams`; the cross-rules of agent-contracts 4; and the contract's JSON schema
block as the request sends it. This is the one place where outside JSON enters the agent.
"""

import json
import re
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from enum import StrEnum
from types import MappingProxyType
from typing import Annotated, Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    ValidationError,
    field_validator,
    model_validator,
)
from pydantic_core import ErrorDetails

from mra.core.params import DEFAULT_AGENT_PARAMS, DEFAULT_PARAMS
from mra.core.policy_table import Action, Recipient

type JsonValue = str | int | bool | None | list[JsonValue] | dict[str, JsonValue]


class CauseCode(StrEnum):
    """The one cause list: the catalogue's codes and `UNDETERMINED` (agent-contracts 4 order)."""

    NONE = "NONE"
    IN_TRANSIT = "IN_TRANSIT"
    FEE_NOT_ACCRUED = "FEE_NOT_ACCRUED"
    FEE_OVERCHARGE = "FEE_OVERCHARGE"
    STALE_FEE_SCHEDULE = "STALE_FEE_SCHEDULE"
    SETTLEMENT_LATE = "SETTLEMENT_LATE"
    REFUND_NOT_SYNCED = "REFUND_NOT_SYNCED"
    COD_NOT_REMITTED = "COD_NOT_REMITTED"
    TRANSFER_UNMATCHED = "TRANSFER_UNMATCHED"
    DUPLICATE_CAPTURE = "DUPLICATE_CAPTURE"
    PARTIAL_PAYMENT = "PARTIAL_PAYMENT"
    PLATFORM_SUBSIDY_MISSING = "PLATFORM_SUBSIDY_MISSING"
    COMMISSION_NOT_ACCRUED = "COMMISSION_NOT_ACCRUED"
    PROVIDER_HOLD = "PROVIDER_HOLD"
    SHIPPING_OMITTED = "SHIPPING_OMITTED"
    CHARGEBACK = "CHARGEBACK"
    CANCEL_NOT_REFUNDED = "CANCEL_NOT_REFUNDED"
    ORDER_MAPPING_ERROR = "ORDER_MAPPING_ERROR"
    FALSE_PAYMENT_SUCCESS = "FALSE_PAYMENT_SUCCESS"
    CASH_DRAWER_SHORT = "CASH_DRAWER_SHORT"
    WITHHOLDING_NOT_ACCRUED = "WITHHOLDING_NOT_ACCRUED"
    PAYOUT_NETTING = "PAYOUT_NETTING"
    UNDETERMINED = "UNDETERMINED"


# Action members in the order of agent-contracts 4.
COMPONENTS: tuple[Action, ...] = (
    Action.WAIT,
    Action.CLAIM,
    Action.PROVIDE_DOCUMENTS,
    Action.DISPUTE_CHARGEBACK,
    Action.REFUND_CUSTOMER,
    Action.COLLECT_FROM_CUSTOMER,
    Action.BOOK_CORRECTION,
    Action.LINK_CORRECTION,
    Action.APPLY_BANK_CREDIT,
    Action.INTERNAL_REVIEW,
)

# The recipient "nothing is sent"; every other use of the recipient goes through this name.
NO_RECIPIENT = "NONE"
RECIPIENTS: tuple[str, ...] = (
    Recipient.CARRIER.value,
    Recipient.PROVIDER.value,
    Recipient.MARKETPLACE.value,
    Recipient.CUSTOMER.value,
    Recipient.INTERNAL.value,
    NO_RECIPIENT,
)
OWNER_TEAMS: tuple[str, ...] = (
    "merchant_finance",
    "payment_ops",
    "marketplace_ops",
    "carrier_ops",
    "bank_recon",
    "store_ops",
)
# References the core resolves when a text is rendered (agent-contracts 4); the text writes them
# with the prefix `finding.`.
FINDING_REFERENCES: tuple[str, ...] = (
    "exposure_vnd",
    "action_amount_vnd",
    "book_gap_vnd",
    "recheck_date",
    "reference_deadline",
)

_TEXT_MAX = DEFAULT_AGENT_PARAMS.agent_text_max_length.value
_LIST_MAX = DEFAULT_AGENT_PARAMS.list_max_items.value
_ID_MAX = DEFAULT_PARAMS.identifier_max_length.value
# The first part of the id of each computed block the tools build from other records
# (agent-contracts 3.1), the cash day's orders included, with the number of identifiers that
# follow it (`price.{order}.{contract}` and `link_conflict.{order}.{payment}` have two).
COMPUTED_PREFIXES: Mapping[str, int] = MappingProxyType(
    {
        "calc": 1,
        "cash_day_orders": 1,
        "comparisons": 1,
        "fees": 1,
        "link_conflict": 2,
        "links": 1,
        "price": 2,
    }
)
# The longest record id is a computed prefix and its identifiers joined by dots; a reference adds a
# field name, each identifier and field at most `identifier_max_length` characters.
RECORD_ID_MAX = max(
    len(prefix) + count * (1 + _ID_MAX) for prefix, count in COMPUTED_PREFIXES.items()
)
_REFERENCE_MAX = RECORD_ID_MAX + 1 + _ID_MAX

TOKEN = r"[A-Za-z0-9_.:-]"  # one character of an identifier or code
REFERENCE_IN_TEXT = re.compile(r"\{\{(" + TOKEN + "{1," + str(_REFERENCE_MAX) + r"})\}\}")

_STRICT = ConfigDict(extra="forbid", frozen=True, strict=True)

_Text = Annotated[str, StringConstraints(min_length=1, max_length=_TEXT_MAX)]
_OrderId = Annotated[str, StringConstraints(pattern=f"^{TOKEN}{{1,{_ID_MAX}}}$")]
_Reference = Annotated[str, StringConstraints(pattern=f"^{TOKEN}{{1,{_REFERENCE_MAX}}}$")]


# The messages of the cross-rules (agent-contracts 4); each starts with the field it names. They
# hold no model value, and `_CROSS_RULES` below names the kind and path of each.
_NO_HYPOTHESES = "hypotheses: at least one hypothesis is required"
_PRIMARY_NOT_HYPOTHESIZED = "primary_cause: must be the cause of one of the hypotheses"
_PRIMARY_REPEATED = "additional_causes: must not repeat the primary cause"
_CAUSE_REPEATED = "additional_causes: each cause may appear once"
_QUESTION_MISMATCH = "human_determination: required exactly when a question is given"
_CONCLUSION_MISSING = "conclusion_under_all_hypotheses: required when a person must decide"
_COMPONENT_REPEATED = "proposed_action.components: each component may appear once"
_WAIT_NOT_ALONE = "proposed_action.components: WAIT stands alone"
_COMPONENTS_VS_NONE = "proposed_action.components: empty exactly when the primary cause is NONE"
_RECIPIENT_VS_SENDING = (
    "proposed_action.recipient: NONE exactly when nothing is sent (no component, or WAIT alone)"
)


class SchemaKind(StrEnum):
    """What kind of rule an answer broke: a closed list of fixed words, never model text."""

    NOT_JSON = "NOT_JSON"  # the answer is not JSON
    TOO_DEEP = "TOO_DEEP"  # the JSON nests too deeply to read
    NOT_OBJECT = "NOT_OBJECT"  # the JSON is not an object
    MISSING = "MISSING"  # a required field is absent
    EXTRA_KEY = "EXTRA_KEY"  # a key the schema does not have
    WRONG_TYPE = "WRONG_TYPE"  # a value of the wrong JSON type
    EMPTY_TEXT = "EMPTY_TEXT"  # a text shorter than its minimum
    TEXT_TOO_LONG = "TEXT_TOO_LONG"  # a text over the length limit
    LIST_TOO_LONG = "LIST_TOO_LONG"  # a list over the item limit
    NOT_LISTED = "NOT_LISTED"  # a value outside its list of allowed values
    BAD_PATTERN = "BAD_PATTERN"  # an identifier or reference of the wrong form
    UNKNOWN_CAUSE = "UNKNOWN_CAUSE"  # a cause that is not in this catalogue
    RULE_NO_HYPOTHESES = "RULE_NO_HYPOTHESES"  # hypotheses is empty
    # primary_cause has no hypothesis
    RULE_PRIMARY_NOT_HYPOTHESIZED = "RULE_PRIMARY_NOT_HYPOTHESIZED"
    RULE_PRIMARY_REPEATED = "RULE_PRIMARY_REPEATED"  # additional_causes holds the primary cause
    RULE_CAUSE_REPEATED = "RULE_CAUSE_REPEATED"  # additional_causes repeats a cause
    RULE_QUESTION_MISMATCH = "RULE_QUESTION_MISMATCH"  # required and question disagree
    RULE_CONCLUSION_MISSING = "RULE_CONCLUSION_MISSING"  # a person must decide, no conclusion
    RULE_COMPONENT_REPEATED = "RULE_COMPONENT_REPEATED"  # components repeats a component
    RULE_WAIT_NOT_ALONE = "RULE_WAIT_NOT_ALONE"  # WAIT together with another component
    RULE_COMPONENTS_VS_NONE = "RULE_COMPONENTS_VS_NONE"  # components empty and cause NONE disagree
    RULE_RECIPIENT_VS_SENDING = "RULE_RECIPIENT_VS_SENDING"  # recipient NONE and sending disagree
    OTHER = "OTHER"  # any other failure of the schema


# The unit a failure is reported by: a kind and a path of the schema's own field names and list
# positions. No value, no key the model chose, no message.
@dataclass(frozen=True, slots=True)
class SchemaFailure:
    kind: SchemaKind
    path: str


class SchemaError(ValueError):
    """A failed `validate_result`: the message as before, and the failures without any value."""

    def __init__(self, message: str, failures: tuple[SchemaFailure, ...]) -> None:
        super().__init__(message)
        self.failures = failures


class BilingualText(BaseModel):
    model_config = _STRICT

    vi: _Text
    en: _Text


class Hypothesis(BaseModel):
    model_config = _STRICT

    cause: CauseCode
    status: Literal["SUPPORTED", "REJECTED", "UNRESOLVED"]
    statement: BilingualText
    evidence_for: Annotated[tuple[_Reference, ...], Field(max_length=_LIST_MAX)]
    evidence_against: Annotated[tuple[_Reference, ...], Field(max_length=_LIST_MAX)]


class HumanDetermination(BaseModel):
    model_config = _STRICT

    required: bool
    question: BilingualText | None


class ProposedAction(BaseModel):
    model_config = _STRICT

    components: Annotated[tuple[Action, ...], Field(max_length=_LIST_MAX)]
    recipient: str
    owner_team: str
    plain_summary: BilingualText
    draft: BilingualText

    @field_validator("recipient")
    @classmethod
    def _recipient_is_listed(cls, value: str) -> str:
        if value not in RECIPIENTS:
            raise ValueError(f"{value!r} is not one of {list(RECIPIENTS)}")
        return value

    @field_validator("owner_team")
    @classmethod
    def _owner_team_is_listed(cls, value: str) -> str:
        if value not in OWNER_TEAMS:
            raise ValueError(f"{value!r} is not one of {list(OWNER_TEAMS)}")
        return value


class InvestigationResult(BaseModel):
    """Structured output of one order investigation (agent-contracts 4)."""

    model_config = _STRICT

    order_id: _OrderId
    primary_cause: CauseCode
    additional_causes: Annotated[tuple[CauseCode, ...], Field(max_length=_LIST_MAX)]
    confidence: Literal["HIGH", "MEDIUM", "LOW"]
    hypotheses: Annotated[tuple[Hypothesis, ...], Field(max_length=_LIST_MAX)]
    conclusion_under_all_hypotheses: BilingualText | None
    human_determination: HumanDetermination
    explanation: BilingualText
    proposed_action: ProposedAction

    @model_validator(mode="after")
    def _cross_rules(self) -> "InvestigationResult":
        """The cross-rules of agent-contracts 4; each message starts with the field it names."""
        action = self.proposed_action
        components = action.components
        asked = self.human_determination
        if not self.hypotheses:
            raise ValueError(_NO_HYPOTHESES)
        if self.primary_cause not in {h.cause for h in self.hypotheses}:
            raise ValueError(_PRIMARY_NOT_HYPOTHESIZED)
        if self.primary_cause in self.additional_causes:
            raise ValueError(_PRIMARY_REPEATED)
        if len(set(self.additional_causes)) != len(self.additional_causes):
            raise ValueError(_CAUSE_REPEATED)
        if asked.required != (asked.question is not None):
            raise ValueError(_QUESTION_MISMATCH)
        if asked.required and self.conclusion_under_all_hypotheses is None:
            raise ValueError(_CONCLUSION_MISSING)
        if len(set(components)) != len(components):
            raise ValueError(_COMPONENT_REPEATED)
        if Action.WAIT in components and len(components) > 1:
            raise ValueError(_WAIT_NOT_ALONE)
        if (not components) != (self.primary_cause is CauseCode.NONE):
            raise ValueError(_COMPONENTS_VS_NONE)
        sends_nothing = components in ((), (Action.WAIT,))
        if (action.recipient == NO_RECIPIENT) != sends_nothing:
            raise ValueError(_RECIPIENT_VS_SENDING)
        return self


def _strings(items: Iterable[str]) -> list[JsonValue]:
    return [*items]


def investigation_schema(cause_codes: Iterable[str]) -> dict[str, JsonValue]:
    """The block of agent-contracts 4 with the cause list set to `cause_codes` plus `UNDETERMINED`.

    Every call returns a new value, so no caller can change the schema for the next."""
    undetermined = CauseCode.UNDETERMINED.value
    causes = [*dict.fromkeys(code for code in cause_codes if code != undetermined), undetermined]

    def text() -> dict[str, JsonValue]:
        return {"$ref": "#/$defs/text"}

    def maybe_text() -> dict[str, JsonValue]:
        return {"anyOf": [text(), {"type": "null"}]}

    def cause() -> dict[str, JsonValue]:
        return {"$ref": "#/$defs/cause"}

    def strings() -> dict[str, JsonValue]:
        return {"type": "array", "items": {"type": "string"}}

    def listed(values: Iterable[str]) -> dict[str, JsonValue]:
        return {"type": "string", "enum": _strings(values)}

    hypothesis: dict[str, JsonValue] = {
        "type": "object",
        "additionalProperties": False,
        "required": ["cause", "status", "statement", "evidence_for", "evidence_against"],
        "properties": {
            "cause": cause(),
            "status": listed(("SUPPORTED", "REJECTED", "UNRESOLVED")),
            "statement": text(),
            "evidence_for": strings(),
            "evidence_against": strings(),
        },
    }
    determination: dict[str, JsonValue] = {
        "type": "object",
        "additionalProperties": False,
        "required": ["required", "question"],
        "properties": {"required": {"type": "boolean"}, "question": maybe_text()},
    }
    action: dict[str, JsonValue] = {
        "type": "object",
        "additionalProperties": False,
        "required": ["components", "recipient", "owner_team", "plain_summary", "draft"],
        "properties": {
            "components": {"type": "array", "items": listed(COMPONENTS)},
            "recipient": listed(RECIPIENTS),
            "owner_team": listed(OWNER_TEAMS),
            "plain_summary": text(),
            "draft": text(),
        },
    }
    return {
        "type": "object",
        "additionalProperties": False,
        "required": [
            "order_id",
            "primary_cause",
            "additional_causes",
            "confidence",
            "hypotheses",
            "conclusion_under_all_hypotheses",
            "human_determination",
            "explanation",
            "proposed_action",
        ],
        "properties": {
            "order_id": {"type": "string"},
            "primary_cause": cause(),
            "additional_causes": {"type": "array", "items": cause()},
            "confidence": listed(("HIGH", "MEDIUM", "LOW")),
            "hypotheses": {"type": "array", "items": hypothesis},
            "conclusion_under_all_hypotheses": maybe_text(),
            "human_determination": determination,
            "explanation": text(),
            "proposed_action": action,
        },
        "$defs": {
            "cause": {"type": "string", "enum": _strings(causes)},
            "text": {
                "type": "object",
                "additionalProperties": False,
                "required": ["vi", "en"],
                "properties": {"vi": {"type": "string"}, "en": {"type": "string"}},
            },
        },
    }


INVESTIGATION_SCHEMA: dict[str, JsonValue] = investigation_schema(code.value for code in CauseCode)


def _dotted(location: Iterable[str | int]) -> str:
    return ".".join(str(part) for part in location)


RESULT_PATH = "result"  # the path of a failure of the whole answer
_UNKNOWN_NAME = "unknown"  # printed in place of a key the schema does not have
_FIELD_NAMES = frozenset(
    name
    for model in (
        BilingualText,
        Hypothesis,
        HumanDetermination,
        ProposedAction,
        InvestigationResult,
    )
    for name in model.model_fields
)
_CROSS_RULES: Mapping[str, SchemaFailure] = MappingProxyType(
    {
        _NO_HYPOTHESES: SchemaFailure(SchemaKind.RULE_NO_HYPOTHESES, "hypotheses"),
        _PRIMARY_NOT_HYPOTHESIZED: SchemaFailure(
            SchemaKind.RULE_PRIMARY_NOT_HYPOTHESIZED, "primary_cause"
        ),
        _PRIMARY_REPEATED: SchemaFailure(SchemaKind.RULE_PRIMARY_REPEATED, "additional_causes"),
        _CAUSE_REPEATED: SchemaFailure(SchemaKind.RULE_CAUSE_REPEATED, "additional_causes"),
        _QUESTION_MISMATCH: SchemaFailure(SchemaKind.RULE_QUESTION_MISMATCH, "human_determination"),
        _CONCLUSION_MISSING: SchemaFailure(
            SchemaKind.RULE_CONCLUSION_MISSING, "conclusion_under_all_hypotheses"
        ),
        _COMPONENT_REPEATED: SchemaFailure(
            SchemaKind.RULE_COMPONENT_REPEATED, "proposed_action.components"
        ),
        _WAIT_NOT_ALONE: SchemaFailure(
            SchemaKind.RULE_WAIT_NOT_ALONE, "proposed_action.components"
        ),
        _COMPONENTS_VS_NONE: SchemaFailure(
            SchemaKind.RULE_COMPONENTS_VS_NONE, "proposed_action.components"
        ),
        _RECIPIENT_VS_SENDING: SchemaFailure(
            SchemaKind.RULE_RECIPIENT_VS_SENDING, "proposed_action.recipient"
        ),
    }
)
_KIND_OF_ERROR: Mapping[str, SchemaKind] = MappingProxyType(
    {
        "missing": SchemaKind.MISSING,
        "extra_forbidden": SchemaKind.EXTRA_KEY,
        "string_too_short": SchemaKind.EMPTY_TEXT,
        "string_too_long": SchemaKind.TEXT_TOO_LONG,
        "too_long": SchemaKind.LIST_TOO_LONG,
        "enum": SchemaKind.NOT_LISTED,
        "literal_error": SchemaKind.NOT_LISTED,
        "string_pattern_mismatch": SchemaKind.BAD_PATTERN,
    }
)


def schema_path(location: Iterable[str | int]) -> str:
    """The path of a place in the answer, like `hypotheses[2].evidence_for`. A name that is not a
    field of the result schema prints as a fixed word, never as itself."""
    path = ""
    for part in location:
        if isinstance(part, int):
            path += f"[{part}]"
        else:
            name = part if part in _FIELD_NAMES else _UNKNOWN_NAME
            path += f".{name}" if path else name
    return path or RESULT_PATH


def _failure_of(error: ErrorDetails) -> SchemaFailure:
    """Kind and path of one pydantic error, read from its type and location only; its message and
    input are never looked at, except to recognise the exact cross-rule messages of this module."""
    kind = _KIND_OF_ERROR.get(error["type"])
    if kind is not None:
        return SchemaFailure(kind, schema_path(error["loc"]))
    if error["type"] == "value_error":
        if error["loc"]:  # the validators of recipient and owner_team: a value outside the list
            return SchemaFailure(SchemaKind.NOT_LISTED, schema_path(error["loc"]))
        rule = _CROSS_RULES.get(error["msg"].removeprefix("Value error, "))
        return rule or SchemaFailure(SchemaKind.OTHER, RESULT_PATH)
    wrong_type = error["type"].endswith("_type") or error["type"] == "model_type"
    return SchemaFailure(
        SchemaKind.WRONG_TYPE if wrong_type else SchemaKind.OTHER, schema_path(error["loc"])
    )


def validate_result(
    value: Mapping[str, JsonValue], cause_codes: Iterable[str]
) -> InvestigationResult:
    """Parse the model's answer strictly; every cause must be in `cause_codes` or `UNDETERMINED`.

    Raises `SchemaError` (a `ValueError`) whose message starts with the dotted path of the first
    field that fails; its `failures` list every failure by kind and path, at most `list_max_items`
    of them, and the message is never to be logged or printed."""
    try:
        result = InvestigationResult.model_validate_json(json.dumps(value))
    except ValidationError as error:
        first = error.errors()[0]
        path = _dotted(first["loc"])
        message = f"{path}: {first['msg']}" if path else first["msg"].removeprefix("Value error, ")
        failures = tuple(_failure_of(e) for e in error.errors()[:_LIST_MAX])
        raise SchemaError(message, failures) from None
    allowed = {*cause_codes, CauseCode.UNDETERMINED.value}
    named: list[tuple[str, str, str]] = [("primary_cause", "primary_cause", result.primary_cause)]
    named += [
        (f"additional_causes.{i}", f"additional_causes[{i}]", c)
        for i, c in enumerate(result.additional_causes)
    ]
    named += [
        (f"hypotheses.{i}.cause", f"hypotheses[{i}].cause", h.cause)
        for i, h in enumerate(result.hypotheses)
    ]
    for path, safe_path, code in named:
        if code not in allowed:
            raise SchemaError(
                f"{path}: {code} is not a cause of this catalogue",
                (SchemaFailure(SchemaKind.UNKNOWN_CAUSE, safe_path),),
            )
    return result
