"""Doubles and builders for the loop tests (design 4.1, 4.8): a scripted model client that records
every request with the timeout it was given, a clock that only the client moves, the answers a
model can give, and a counter over the tools' `call`. The tools themselves are the real ones, over
the mini data set."""

from __future__ import annotations

import copy
import json
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any

import pytest

from mra.agent.client import ModelCallError, ModelResponse
from mra.agent.investigator import investigate
from mra.agent.schema import JsonValue, validate_result
from mra.agent.tools import MerchantToolbox
from mra.agent.types import Investigation, Tier, Usage
from mra.core.params import DEFAULT_AGENT_PARAMS, AgentParams
from mra.core.records import OrderId
from mra.core.scope import MerchantScope
from tests.agent.tool_support import scope_holding

ORDER = OrderId("ORD-0001")
OTHER_ORDER = OrderId("ORD-0002")
ROUTINE_MODEL = "claude-haiku-5-5"
UPPER_MODEL = "claude-opus-5-5"
START = 1000.0


def scope() -> MerchantScope:
    found = scope_holding(ORDER)
    assert OTHER_ORDER in found.orders  # a second order of the same merchant
    return found


def catalogue_codes(of: MerchantScope) -> list[str]:
    return [row.root_cause_code for row in of.reference.root_causes]


class FakeClock:
    """A clock that stands still until the scripted client moves it."""

    def __init__(self, start: float = START) -> None:
        self.now = start

    def __call__(self) -> float:
        return self.now


@dataclass(frozen=True, slots=True)
class Scripted:
    """One scripted reply: what the client returns or raises, and how long the call "takes"."""

    item: ModelResponse | BaseException
    takes: float = 0.0


@dataclass(slots=True)
class Seen:
    request: dict[str, Any]
    timeout: float


@dataclass
class ScriptedClient:
    """The model client of the tests: a queue of replies, in order, each request kept as it was
    when sent (a later change to the conversation does not alter it)."""

    script: list[Any]  # each item is a Scripted, a ModelResponse or an exception to raise
    clock: FakeClock = field(default_factory=FakeClock)
    seen: list[Seen] = field(default_factory=list)

    def create(self, request: Mapping[str, JsonValue], *, timeout: float) -> ModelResponse:
        frozen: dict[str, Any] = copy.deepcopy(dict(request))
        for message in frozen["messages"]:
            if message["role"] == "assistant":
                assert message["content"], "an assistant message with empty content was sent"
        self.seen.append(Seen(frozen, timeout))
        if not self.script:
            raise AssertionError("the model was asked more often than the script allows")
        entry = self.script.pop(0)
        scripted = entry if isinstance(entry, Scripted) else Scripted(entry)
        self.clock.now += scripted.takes
        if isinstance(scripted.item, BaseException):
            raise scripted.item
        return scripted.item

    @property
    def requests(self) -> list[dict[str, Any]]:
        return [s.request for s in self.seen]

    @property
    def timeouts(self) -> list[float]:
        return [s.timeout for s in self.seen]


def run(
    script: Sequence[object],
    *,
    order_id: str = ORDER,
    tier: Tier = Tier.ROUTINE,
    of: MerchantScope | None = None,
    agent_params: AgentParams = DEFAULT_AGENT_PARAMS,
) -> tuple[Investigation, ScriptedClient]:
    client = ScriptedClient(list(script))
    investigation = investigate(
        of or scope(),
        OrderId(order_id),
        tier,
        client=client,
        agent_params=agent_params,
        clock=client.clock,
    )
    return investigation, client


# --- what a model can say ----------------------------------------------------------------------


def usage(out: int = 10, inp: int = 100, created: int = 0, read: int = 0) -> Usage:
    return Usage(inp, out, created, read)


def reply(
    stop_reason: str,
    content: Sequence[dict[str, JsonValue]],
    *,
    out: int = 10,
    message_id: str = "msg_x",
    model: str = ROUTINE_MODEL,
    token_usage: Usage | None = None,
) -> ModelResponse:
    return ModelResponse(
        message_id=message_id,
        model=model,
        stop_reason=stop_reason,
        content=tuple(content),
        usage=token_usage or usage(out),
    )


def call_block(
    name: str, arguments: Mapping[str, JsonValue], call_id: str = "toolu_1"
) -> dict[str, JsonValue]:
    return {"type": "tool_use", "id": call_id, "name": name, "input": dict(arguments)}


def dossier_call(order_id: str = ORDER, call_id: str = "toolu_1") -> dict[str, JsonValue]:
    return call_block("get_order_dossier", {"order_id": order_id}, call_id)


def tools_turn(
    *blocks: dict[str, JsonValue],
    out: int = 10,
    message_id: str = "msg_t",
    model: str = ROUTINE_MODEL,
) -> ModelResponse:
    return reply(
        "tool_use", blocks or (dossier_call(),), out=out, message_id=message_id, model=model
    )


def many_dossier_calls(count: int, prefix: str = "toolu") -> list[dict[str, JsonValue]]:
    return [dossier_call(ORDER, f"{prefix}_{i}") for i in range(count)]


def result_json(order_id: str = ORDER, cause: str = "COD_NOT_REMITTED") -> dict[str, Any]:
    return {
        "order_id": order_id,
        "primary_cause": cause,
        "additional_causes": [],
        "confidence": "HIGH",
        "hypotheses": [
            {
                "cause": cause,
                "status": "SUPPORTED",
                "statement": {"vi": "Đủ bằng chứng.", "en": "Sufficient evidence."},
                "evidence_for": [f"{order_id}.order_id", f"{order_id}.customer_payable_vnd"],
                "evidence_against": [],
            }
        ],
        "conclusion_under_all_hypotheses": None,
        "human_determination": {"required": False, "question": None},
        "explanation": {
            "vi": f"Đơn {{{{{order_id}.order_id}}}} chưa được đối soát.",
            "en": f"Order {{{{{order_id}.order_id}}}} has not been remitted.",
        },
        "proposed_action": {
            "components": ["CLAIM"],
            "recipient": "CARRIER",
            "owner_team": "carrier_ops",
            "plain_summary": {"vi": "Gửi yêu cầu.", "en": "Send a claim."},
            "draft": {
                "vi": f"Đề nghị đối soát {{{{{order_id}.order_id}}}}.",
                "en": f"Please remit {{{{{order_id}.order_id}}}}.",
            },
        },
    }


def answer_text(order_id: str = ORDER) -> str:
    return json.dumps(result_json(order_id), ensure_ascii=False)


def text_block(text: str) -> dict[str, JsonValue]:
    return {"type": "text", "text": text}


def answer_turn(
    order_id: str = ORDER, *, out: int = 10, message_id: str = "msg_a", model: str = ROUTINE_MODEL
) -> ModelResponse:
    return reply(
        "end_turn", [text_block(answer_text(order_id))], out=out, message_id=message_id, model=model
    )


def a_valid_result(order_id: str = ORDER) -> Any:
    return validate_result(result_json(order_id), catalogue_codes(scope()))


def ok_conversation() -> list[ModelResponse]:
    """The shortest run that completes: one dossier, then the answer."""
    return [tools_turn(), answer_turn()]


def api_error(status: int = 503) -> ModelCallError:
    from mra.agent.client import ModelErrorKind

    return ModelCallError(ModelErrorKind.STATUS, status)


# --- the tools' call, counted -------------------------------------------------------------------


class CallLog:
    def __init__(self) -> None:
        self.names: list[str] = []


def count_tool_calls(monkeypatch: pytest.MonkeyPatch) -> CallLog:
    """Every `MerchantToolbox.call` of the test, by tool name; the tools still run."""
    log = CallLog()
    original = MerchantToolbox.call

    def counting(
        self: MerchantToolbox, name: str, arguments: Mapping[str, JsonValue]
    ) -> dict[str, JsonValue]:
        log.names.append(name)
        return original(self, name, arguments)

    monkeypatch.setattr(MerchantToolbox, "call", counting)
    return log


def raising_tool(
    monkeypatch: pytest.MonkeyPatch, tool: str, error: Callable[[], Exception]
) -> None:
    """Make one tool raise `error()` when called; every other tool runs as it does."""
    original = MerchantToolbox.call

    def call(
        self: MerchantToolbox, name: str, arguments: Mapping[str, JsonValue]
    ) -> dict[str, JsonValue]:
        if name == tool:
            raise error()
        return original(self, name, arguments)

    monkeypatch.setattr(MerchantToolbox, "call", call)


def message_text(message: Mapping[str, Any]) -> str:
    content = message["content"]
    if isinstance(content, str):
        return content
    return "".join(block.get("text", "") for block in content)
