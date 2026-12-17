"""The investigation loop: one order, one tier (agent-contracts 1 and 2).

The loop knows nothing of the checker, the stand-in or the core's verdict, and never runs itself
again on another tier. It builds the system text and the input hash before any request, enforces
every limit of `AgentParams`, records every step, and turns each way a case can go wrong into a
`FAILED` investigation: the client's typed `ModelCallError`, the model's
answer, the limits, and an exception raised inside one tool call. Every other exception is a
defect and propagates.
"""

from __future__ import annotations

import contextlib
import hashlib
import json
import logging
import re
import time
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass

from mra.agent.client import ModelCallError, ModelClient, ModelErrorKind, ModelResponse
from mra.agent.prompt import SystemPrompt, system_prompt
from mra.agent.schema import (
    RESULT_PATH,
    TOKEN,
    InvestigationResult,
    JsonValue,
    SchemaError,
    SchemaFailure,
    SchemaKind,
    investigation_schema,
    validate_result,
)
from mra.agent.tools import TOOL_DEFINITIONS, MerchantToolbox, is_tool_error
from mra.agent.types import (
    ZERO_USAGE,
    FactRegistry,
    FailureClass,
    Investigation,
    InvestigationSource,
    InvestigationStatus,
    Step,
    StepKind,
    Tier,
    Usage,
    canonical_json,
    investigation_id,
)
from mra.core.params import DEFAULT_AGENT_PARAMS, DEFAULT_PARAMS, AgentParams, RuleParams
from mra.core.records import OrderId
from mra.core.scope import MerchantScope

logger = logging.getLogger(__name__)

# agent-contracts 1: the routine tier is the small model; the upper tier adds the server-side
# fallback beta.
TIERS: Mapping[Tier, Mapping[str, JsonValue]] = {
    Tier.ROUTINE: {"model": "claude-haiku-5-5"},
    Tier.UPPER: {
        "model": "claude-opus-5-5",
        "betas": ["server-side-fallback-2026-07-01"],
        "fallbacks": "default",
    },
}

_EPHEMERAL: dict[str, JsonValue] = {"type": "ephemeral"}


def build_request(
    tier: Tier,
    system: SystemPrompt,
    schema: Mapping[str, JsonValue],
    messages: Sequence[Mapping[str, JsonValue]],
    *,
    max_tokens: int,
    agent_params: AgentParams,
) -> dict[str, JsonValue]:
    """One Messages API request (agent-contracts 1). The system block is exactly the text whose
    hash is the prompt version (agent-contracts 5); two cache breakpoints, one on it and one on
    top."""
    tools: list[JsonValue] = [
        tool.to_anthropic_dict() for tool in sorted(TOOL_DEFINITIONS, key=lambda t: t.name)
    ]
    conversation: list[JsonValue] = [dict(message) for message in messages]
    request: dict[str, JsonValue] = dict(TIERS[tier])
    request["max_tokens"] = max_tokens
    request["system"] = [{"type": "text", "text": system.text, "cache_control": dict(_EPHEMERAL)}]
    request["tools"] = tools
    request["cache_control"] = dict(_EPHEMERAL)
    request["thinking"] = {"type": "adaptive"}
    request["output_config"] = {
        "effort": agent_params.effort.value,
        "format": {"type": "json_schema", "schema": dict(schema)},
    }
    request["messages"] = conversation
    return request


def _digest(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _first_message(scope: MerchantScope, order_id: OrderId, rule_params: RuleParams) -> str:
    """The first user message of an investigation: it names the order (written with `json.dumps`,
    and nothing else is built from the id), the merchant's business type and its channels. A value
    that is not one plain token, as the tools return one, is sent as `null`."""
    token = re.compile(f"{TOKEN}{{1,{rule_params.identifier_max_length.value}}}")

    def plain(value: str) -> str:
        return value if token.fullmatch(value) else "null"

    business_type = plain(scope.merchant.business_type)
    channels = ", ".join(map(plain, scope.merchant.channels)) or "unknown"
    return (
        f"Investigate the order {json.dumps(order_id)} for this merchant "
        f"(business type: {business_type}; channels: {channels}). "
        "Start by calling get_order_dossier, gather any supporting records you need, "
        "and return the structured result."
    )


def _re_ask(order_id: OrderId) -> str:
    """The message sent once when the model ends its turn without having called any tool: it
    names the dossier call. A second such ending fails the case as `NO_TOOL_CALL`."""
    return (
        "You have not called any tool yet. Call get_order_dossier for the order "
        f"{json.dumps(order_id)} before you return your result."
    )


def _tool_uses(content: Sequence[Mapping[str, JsonValue]]) -> list[Mapping[str, JsonValue]]:
    return [block for block in content if block.get("type") == "tool_use"]


def _answer_text(content: Sequence[Mapping[str, JsonValue]]) -> str:
    parts = [
        block["text"]
        for block in content
        if block.get("type") == "text" and isinstance(block.get("text"), str)
    ]
    return "".join(part for part in parts if isinstance(part, str))


class _Run:
    """What one investigation has gathered so far, and how it ends."""

    def __init__(
        self,
        scope: MerchantScope,
        order_id: OrderId,
        tier: Tier,
        system: SystemPrompt,
        input_hash: str,
        registry: FactRegistry,
        agent_params: AgentParams,
    ) -> None:
        self.scope = scope
        self.order_id = order_id
        self.tier = tier
        self.system = system
        self.input_hash = input_hash
        self.registry = registry
        self.agent_params = agent_params
        self.model_asked = str(TIERS[tier]["model"])
        self.model_served: str | None = None
        self.usage = ZERO_USAGE
        self.steps: list[Step] = []

    def _step(
        self,
        kind: StepKind,
        *,
        model_served: str | None = None,
        message_id: str | None = None,
        stop_reason: str | None = None,
        usage: Usage = ZERO_USAGE,
        tool_name: str | None = None,
        tool_input: str | None = None,
        tool_output: str | None = None,
        is_error: bool = False,
        error: str | None = None,
    ) -> None:
        self.steps.append(
            Step(
                sequence=len(self.steps) + 1,
                kind=kind,
                model_served=model_served,
                message_id=message_id,
                stop_reason=stop_reason,
                usage=usage,
                tool_name=tool_name,
                tool_input=tool_input,
                tool_output=tool_output,
                is_error=is_error,
                error=error,
            )
        )

    def model_turn(self, response: ModelResponse) -> None:
        self.model_served = response.model
        self.usage = self.usage.plus(response.usage)
        self._step(
            StepKind.MODEL_TURN,
            model_served=response.model,
            message_id=response.message_id,
            stop_reason=response.stop_reason,
            usage=response.usage,
        )

    def request_failed(self, error: ModelCallError) -> None:
        """A failed request is a model step whose `error` holds the status as text, or the kind
        when there is none."""
        status = error.status_code
        self._step(StepKind.MODEL_TURN, error=error.kind.value if status is None else str(status))

    def tool_call(
        self,
        name: str,
        tool_input: str,
        tool_output: str | None,
        *,
        is_error: bool,
        error: str | None = None,
    ) -> None:
        self._step(
            StepKind.TOOL_CALL,
            tool_name=name,
            tool_input=tool_input,
            tool_output=tool_output,
            is_error=is_error,
            error=error,
        )

    def failed(self, failure_class: FailureClass) -> Investigation:
        """Every failed investigation keeps its trace, registry, usage and serving model."""
        return self._build(None, failure_class)

    def completed(self, result: InvestigationResult) -> Investigation:
        return self._build(result, None)

    def key(self) -> str:
        """The id this run's investigation gets, whatever its outcome."""
        return investigation_id(
            source=InvestigationSource.LIVE,
            tier=self.tier,
            model_asked=self.model_asked,
            effort=self.agent_params.effort.value,
            prompt_version=self.system.version,
            input_hash=self.input_hash,
            order_id=self.order_id,
            agent_params=self.agent_params,
        )

    def _build(
        self, result: InvestigationResult | None, failure_class: FailureClass | None
    ) -> Investigation:
        effort = self.agent_params.effort.value
        return Investigation(
            investigation_id=self.key(),
            order_id=self.order_id,
            merchant_id=self.scope.merchant.merchant_id,
            source=InvestigationSource.LIVE,
            status=InvestigationStatus.FAILED if result is None else InvestigationStatus.COMPLETED,
            result=result,
            failure_class=failure_class,
            tier=self.tier,
            model_asked=self.model_asked,
            model_served=self.model_served,
            effort=effort,
            prompt_version=self.system.version,
            input_hash=self.input_hash,
            usage=self.usage,
            trace=tuple(self.steps),
            registry=self.registry,
        )


@dataclass(frozen=True, slots=True)
class _Prepared:
    """Steps 0 to 2 of an investigation: what is known before any request."""

    run: _Run
    codes: list[str]
    schema: Mapping[str, JsonValue]
    first_message: str
    toolbox: MerchantToolbox | None
    failure: FailureClass | None  # set when the case ends before any request


def _prepare(
    scope: MerchantScope,
    order_id: OrderId,
    tier: Tier,
    rule_params: RuleParams,
    agent_params: AgentParams,
) -> _Prepared:
    # Step 0.
    system = system_prompt(scope.reference.root_causes, agent_params)
    codes = [row.root_cause_code for row in scope.reference.root_causes]
    schema = investigation_schema(codes)

    # Step 1: an order outside the scope ends before any request.
    if order_id not in scope.orders:
        logger.warning("scope probe: merchant=%s tool=investigate", scope.merchant.merchant_id)
        run = _Run(
            scope,
            order_id,
            tier,
            system,
            _digest(system.text + json.dumps(order_id)),
            FactRegistry(),
            agent_params,
        )
        return _Prepared(run, codes, schema, "", None, FailureClass.OUT_OF_SCOPE)

    # Step 2: the input hash comes from a throw-away toolbox and registry, before any request;
    # the run's own toolbox starts empty, so the model's calls are registered as they happen. A
    # failure here (a loaded record id that is not one plain token) ends the case before any
    # request.
    first_message = _first_message(scope, order_id, rule_params)
    try:
        dossier = MerchantToolbox(scope, FactRegistry(), rule_params, agent_params).call(
            "get_order_dossier", {"order_id": order_id}
        )
    except Exception as exc:  # the dossier could not be built (design 4.8)
        logger.warning(
            "dossier failed: merchant=%s error=%s", scope.merchant.merchant_id, type(exc).__name__
        )
        run = _Run(
            scope,
            order_id,
            tier,
            system,
            _digest(system.text + first_message),
            FactRegistry(),
            agent_params,
        )
        return _Prepared(run, codes, schema, first_message, None, FailureClass.TOOL_ERROR)
    registry = FactRegistry()
    run = _Run(
        scope,
        order_id,
        tier,
        system,
        _digest(system.text + first_message + canonical_json(dossier)),
        registry,
        agent_params,
    )
    toolbox = MerchantToolbox(scope, registry, rule_params, agent_params)
    return _Prepared(run, codes, schema, first_message, toolbox, None)


def investigation_key(
    scope: MerchantScope,
    order_id: OrderId,
    tier: Tier,
    *,
    rule_params: RuleParams = DEFAULT_PARAMS,
    agent_params: AgentParams = DEFAULT_AGENT_PARAMS,
) -> str:
    """The id `investigate` gives the same inputs, worked out without any request (design 4.5)."""
    return _prepare(scope, order_id, tier, rule_params, agent_params).run.key()


def _report(
    on_schema_failure: Callable[[tuple[SchemaFailure, ...]], None] | None, kind: SchemaKind
) -> None:
    _notify(on_schema_failure, (SchemaFailure(kind, RESULT_PATH),))


def _notify(
    on_schema_failure: Callable[[tuple[SchemaFailure, ...]], None] | None,
    failures: tuple[SchemaFailure, ...],
) -> None:
    """Tell the observer once; what it raises never changes the outcome."""
    if on_schema_failure is None:
        return
    with contextlib.suppress(Exception):
        on_schema_failure(failures)


def investigate(
    scope: MerchantScope,
    order_id: OrderId,
    tier: Tier,
    *,
    client: ModelClient,
    rule_params: RuleParams = DEFAULT_PARAMS,
    agent_params: AgentParams = DEFAULT_AGENT_PARAMS,
    clock: Callable[[], float] = time.monotonic,
) -> Investigation:
    """Investigate one order on one tier.

    An answer cut off at the token limit (stop reason `max_tokens`) is asked again once, with
    twice `max_tokens_per_request` or what the output-token ceiling still leaves if that is less;
    if that is less than the limit of the request that was cut off, the case fails as `BUDGET`.
    A second cut-off fails it as `TRUNCATED`."""
    return investigate_observed(
        scope,
        order_id,
        tier,
        client=client,
        rule_params=rule_params,
        agent_params=agent_params,
        clock=clock,
    )


def investigate_observed(
    scope: MerchantScope,
    order_id: OrderId,
    tier: Tier,
    *,
    client: ModelClient,
    rule_params: RuleParams = DEFAULT_PARAMS,
    agent_params: AgentParams = DEFAULT_AGENT_PARAMS,
    clock: Callable[[], float] = time.monotonic,
    on_schema_failure: Callable[[tuple[SchemaFailure, ...]], None] | None = None,
) -> Investigation:
    """`investigate`, and when the answer fails the result schema `on_schema_failure` is given what
    it broke by kind and path only; it never changes the outcome."""
    prepared = _prepare(scope, order_id, tier, rule_params, agent_params)
    run, codes, schema = prepared.run, prepared.codes, prepared.schema
    first_message = prepared.first_message
    system = run.system
    if prepared.failure is not None or prepared.toolbox is None:
        return run.failed(prepared.failure or FailureClass.TOOL_ERROR)
    toolbox = prepared.toolbox
    messages: list[dict[str, JsonValue]] = [{"role": "user", "content": first_message}]
    deadline = clock() + agent_params.investigation_seconds.value
    base_tokens = agent_params.max_tokens_per_request.value
    ceiling = agent_params.max_output_tokens_per_investigation.value
    max_turns = agent_params.max_model_turns.value
    tool_calls = 0
    retrying = False  # the next request repeats a truncated one with doubled `max_tokens`
    truncated = False
    re_asked = False
    last_max_tokens = 0

    # Step 3.
    for turn in range(1, max_turns + 1):
        remaining = deadline - clock()
        if remaining <= 0:
            return run.failed(FailureClass.TIMEOUT)
        planned = 2 * base_tokens if retrying else base_tokens
        max_tokens = min(planned, ceiling - run.usage.output_tokens)
        if max_tokens <= 0 or (retrying and max_tokens < last_max_tokens):
            return run.failed(FailureClass.BUDGET)
        last_max_tokens = max_tokens
        request = build_request(
            tier,
            system,
            schema,
            messages,
            max_tokens=max_tokens,
            agent_params=agent_params,
        )
        retrying = False
        try:
            response = client.create(
                request, timeout=min(float(agent_params.request_timeout_seconds.value), remaining)
            )
        except ModelCallError as error:
            run.request_failed(error)
            timed_out = error.kind is ModelErrorKind.TIMEOUT
            return run.failed(FailureClass.TIMEOUT if timed_out else FailureClass.API_ERROR)
        run.model_turn(response)
        if run.usage.output_tokens > ceiling:
            return run.failed(FailureClass.BUDGET)

        # Step 4: by stop reason, before any content is read.
        content = response.content
        stop_reason = response.stop_reason
        if stop_reason == "refusal":
            return run.failed(FailureClass.REFUSAL)
        if stop_reason == "max_tokens":
            if truncated:
                return run.failed(FailureClass.TRUNCATED)
            truncated = True
            retrying = True
            continue
        if stop_reason == "pause_turn":
            if not content:
                return run.failed(FailureClass.BAD_SCHEMA)
            messages.append({"role": "assistant", "content": list(content)})
            continue
        if stop_reason == "tool_use":
            calls = _tool_uses(content)
            if turn == max_turns or tool_calls + len(calls) > agent_params.max_tool_calls.value:
                return run.failed(FailureClass.BUDGET)
            if not calls:
                return run.failed(FailureClass.BAD_SCHEMA)
            messages.append({"role": "assistant", "content": list(content)})
            results: list[JsonValue] = []
            for block in calls:
                tool_calls += 1
                raw_name, raw_input, raw_id = block.get("name"), block.get("input"), block.get("id")
                name = raw_name if isinstance(raw_name, str) else ""
                arguments = raw_input if isinstance(raw_input, dict) else {}
                tool_input = canonical_json(arguments)
                try:
                    payload = toolbox.call(name, arguments)
                except Exception as exc:  # an exception inside one tool call (design 4.8)
                    run.tool_call(name, tool_input, None, is_error=True, error=type(exc).__name__)
                    return run.failed(FailureClass.TOOL_ERROR)
                output = canonical_json(payload)
                is_error = is_tool_error(payload)
                run.tool_call(name, tool_input, output, is_error=is_error)
                results.append(
                    {
                        "type": "tool_result",
                        "tool_use_id": raw_id if isinstance(raw_id, str) else "",
                        "content": output,
                        "is_error": is_error,
                    }
                )
            messages.append({"role": "user", "content": results})
            continue
        if stop_reason != "end_turn" or not content:
            return run.failed(FailureClass.BAD_SCHEMA)
        if tool_calls == 0:
            if re_asked:
                return run.failed(FailureClass.NO_TOOL_CALL)
            re_asked = True
            messages.append({"role": "assistant", "content": list(content)})
            messages.append({"role": "user", "content": _re_ask(order_id)})
            continue
        try:
            parsed = json.loads(_answer_text(content))
            result = validate_result(parsed, codes) if isinstance(parsed, dict) else None
        except SchemaError as error:
            _notify(on_schema_failure, error.failures)
            return run.failed(FailureClass.BAD_SCHEMA)
        except RecursionError:
            _report(on_schema_failure, SchemaKind.TOO_DEEP)
            return run.failed(FailureClass.BAD_SCHEMA)
        except ValueError:
            _report(on_schema_failure, SchemaKind.NOT_JSON)
            return run.failed(FailureClass.BAD_SCHEMA)
        if result is None:
            _report(on_schema_failure, SchemaKind.NOT_OBJECT)
            return run.failed(FailureClass.BAD_SCHEMA)
        if result.order_id != order_id:
            return run.failed(FailureClass.WRONG_ORDER)
        return run.completed(result)

    # Step 5.
    return run.failed(FailureClass.BUDGET)
