"""Investigation Agent loop over the Anthropic Messages API.

Matches docs/proposal/agent-contracts.md sections 1, 2, 4, 6, and 7.
Imports NOTHING from mra.guard, mra.workflow, mra.core.classify, mra.core.sizing,
or mra.core.pipeline (D-37 isolation: gate and stand-in are injected by the caller).
"""

from __future__ import annotations

import hashlib
import json
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal, Protocol

from pydantic import ValidationError

from mra.agent.tools import TOOL_DEFINITIONS, MerchantToolbox, is_tool_error
from mra.agent.types import (
    RULES_ONLY_LABEL,
    FactRegistry,
    Investigation,
    InvestigationResult,
    InvestigationSource,
    InvestigationStatus,
    StandInFacts,
    investigation_json_schema,
)
from mra.core.params import DEFAULT_PARAMS, RuleParams
from mra.core.records import OrderId
from mra.core.scope import MerchantScope

PROMPT_PATH = Path(__file__).resolve().parent / "prompts" / "investigator.system.md"

TierName = Literal["routine", "upper"]
GateDisposition = Literal["PASS", "PASS_WITH_WARNINGS", "ROUTE_TO_PERSON", "REJECT", "FAILED"]

TIERS: dict[TierName, dict[str, Any]] = {
    "routine": {
        "model": "claude-haiku-5-5",
    },
    "upper": {
        "model": "claude-opus-5-5",
        "betas": ["server-side-fallback-2026-07-01"],
        "fallbacks": "default",
    },
}

DEFAULT_MAX_TOKENS = 16_000
CLIENT_TIMEOUT_SECONDS = 180.0
MAX_TURNS = 8
MAX_TOOL_CALLS = 12
WALL_CLOCK_SECONDS = 300.0
MAX_OUTPUT_TOKENS_PER_CASE = 32_000
OUTPUT_EFFORT = "medium"

NON_ESCALATING_FAILURES: frozenset[str] = frozenset({"TIMEOUT", "BUDGET", "OUT_OF_SCOPE"})


def live_mode_enabled(api_key: str | None) -> bool:
    """Explicit switch: an empty or missing key means rules-only mode (X-9)."""
    return bool(api_key and api_key.strip())


def load_system_prompt() -> str:
    """Read the frozen system prompt from disk."""
    return PROMPT_PATH.read_text(encoding="utf-8")


def prompt_version() -> str:
    """Short deterministic SHA-256 hash of the frozen system prompt."""
    digest = hashlib.sha256(load_system_prompt().encode("utf-8")).hexdigest()
    return digest[:12]


@dataclass(frozen=True, slots=True)
class GateDecision:
    """Outcome returned by an injected `InvestigationGate`."""

    disposition: GateDisposition
    should_escalate: bool = False
    failure_class: str | None = None
    report: Any = None
    corrected_result: InvestigationResult | None = None

    @property
    def accepted(self) -> bool:
        """PASS, PASS_WITH_WARNINGS, and ROUTE_TO_PERSON are valid non-failed outcomes."""
        return self.disposition in ("PASS", "PASS_WITH_WARNINGS", "ROUTE_TO_PERSON")


class InvestigationGate(Protocol):
    """Injected output verifier (required by investigate_order, X-4)."""

    def __call__(
        self,
        result: InvestigationResult,
        registry: FactRegistry,
        stop_reason: str | None,
    ) -> GateDecision: ...


StandInBuilder = Callable[[MerchantScope, OrderId, StandInFacts], Investigation]


@dataclass(frozen=True, slots=True)
class TokenUsage:
    """Cumulative token usage across turns."""

    input_tokens: int = 0
    output_tokens: int = 0
    cache_creation_input_tokens: int = 0
    cache_read_input_tokens: int = 0


@dataclass(frozen=True, slots=True)
class TurnRecord:
    """Audit record of one model turn (W-19: preserved across escalation)."""

    tier: TierName
    turn: int
    model_asked: str
    model_served: str | None
    message_id: str | None
    stop_reason: str | None
    tool_calls_in_turn: int
    usage: TokenUsage


@dataclass(frozen=True, slots=True)
class InvestigationOutcome:
    """Full outcome returned by `investigate_order`."""

    investigation: Investigation
    check_result: Any
    tier_used: TierName
    escalated: bool
    turns: int
    tool_calls: int
    usage: TokenUsage
    gate_disposition: GateDisposition | None = None
    transcript: tuple[TurnRecord, ...] = ()
    not_found_count: int = 0


class MessagesClient(Protocol):
    """Transport protocol implemented by AnthropicMessagesClient and test doubles."""

    def create_message(self, request: dict[str, Any]) -> dict[str, Any]:
        """Send one Messages API request dict and return a normalized response dict."""
        ...


class AnthropicMessagesClient:
    """Live Anthropic Messages API client (requires explicit non-empty api_key, X-9)."""

    def __init__(self, api_key: str) -> None:
        if not live_mode_enabled(api_key):
            raise ValueError(
                "AnthropicMessagesClient requires a non-empty api_key; "
                "empty key selects rules-only mode."
            )
        try:
            import anthropic  # type: ignore[import-not-found]
        except ImportError as exc:
            raise RuntimeError(
                "The 'anthropic' package is not installed. Install it to run live investigations."
            ) from exc
        self._client: Any = anthropic.Anthropic(
            api_key=api_key.strip(), timeout=CLIENT_TIMEOUT_SECONDS
        )

    def create_message(self, request: dict[str, Any]) -> dict[str, Any]:
        req = dict(request)
        betas = req.pop("betas", None)
        if betas:
            resp = self._client.beta.messages.create(betas=betas, **req)
        else:
            resp = self._client.messages.create(**req)
        if hasattr(resp, "to_dict"):
            return dict(resp.to_dict())
        return dict(resp.model_dump(by_alias=True))


def build_base_request(
    *,
    tier: TierName,
    messages: list[dict[str, Any]],
    max_tokens: int = DEFAULT_MAX_TOKENS,
    system_prompt: str | None = None,
) -> dict[str, Any]:
    """Assemble the Anthropic Messages API request per agent-contracts.md section 1."""
    tier_cfg = TIERS[tier]
    prompt_text = system_prompt if system_prompt is not None else load_system_prompt()
    tools = [td.to_anthropic_dict() for td in sorted(TOOL_DEFINITIONS, key=lambda t: t.name)]

    req: dict[str, Any] = {
        "model": tier_cfg["model"],
        "max_tokens": max_tokens,
        "system": [
            {
                "type": "text",
                "text": prompt_text,
                "cache_control": {"type": "ephemeral"},
            }
        ],
        "tools": tools,
        "cache_control": {"type": "ephemeral"},
        "thinking": {"type": "adaptive"},
        "output_config": {
            "effort": OUTPUT_EFFORT,
            "format": {
                "type": "json_schema",
                "schema": investigation_json_schema(),
            },
        },
        "messages": messages,
    }
    if "betas" in tier_cfg:
        req["betas"] = list(tier_cfg["betas"])
    if "fallbacks" in tier_cfg:
        req["fallbacks"] = tier_cfg["fallbacks"]
    return req


def _extract_text_blocks(content: Sequence[dict[str, Any]]) -> str:
    parts: list[str] = []
    for block in content:
        if block.get("type") == "text" and isinstance(block.get("text"), str):
            parts.append(block["text"])
    return "\n".join(parts).strip()


def _extract_tool_uses(content: Sequence[dict[str, Any]]) -> list[dict[str, Any]]:
    return [b for b in content if b.get("type") == "tool_use"]


def _safe_int(value: Any) -> int:
    return int(value or 0)


def _turn_usage(raw: Any) -> TokenUsage:
    if not isinstance(raw, dict):
        return TokenUsage()
    return TokenUsage(
        input_tokens=_safe_int(raw.get("input_tokens")),
        output_tokens=_safe_int(raw.get("output_tokens")),
        cache_creation_input_tokens=_safe_int(raw.get("cache_creation_input_tokens")),
        cache_read_input_tokens=_safe_int(raw.get("cache_read_input_tokens")),
    )


def _sum_usage(a: TokenUsage, b: TokenUsage) -> TokenUsage:
    return TokenUsage(
        input_tokens=a.input_tokens + b.input_tokens,
        output_tokens=a.output_tokens + b.output_tokens,
        cache_creation_input_tokens=a.cache_creation_input_tokens + b.cache_creation_input_tokens,
        cache_read_input_tokens=a.cache_read_input_tokens + b.cache_read_input_tokens,
    )


def _failed_investigation(
    *,
    order_id: OrderId,
    merchant_id: str,
    stop_reason: str | None,
    failure_class: str,
    model_asked: str | None,
    model_served: str | None,
    prompt_ver: str,
    registry: FactRegistry | None,
) -> Investigation:
    """Build a FAILED Investigation (never keeps rejected text in result, X-1)."""
    return Investigation(
        order_id=order_id,
        merchant_id=merchant_id,
        source=InvestigationSource.LIVE,
        status=InvestigationStatus.FAILED,
        result=None,
        stop_reason=stop_reason,
        failure_class=failure_class,
        model_asked=model_asked,
        model_served=model_served,
        prompt_version=prompt_ver,
        registry=registry,
    )


def _initial_user_message(scope: MerchantScope, order_id: OrderId) -> str:
    """Case prompt including merchant business_type and channels (no PII/trade name, W-41)."""
    channels = ", ".join(scope.merchant.channels) if scope.merchant.channels else "unknown"
    return (
        f"Investigate order {order_id} for this merchant "
        f"(business_type={scope.merchant.business_type}, channels={channels}). "
        "Start by calling get_order_dossier, gather any needed supporting records, "
        "and return the structured InvestigationResult JSON."
    )


def _run_single_tier(
    client: MessagesClient,
    scope: MerchantScope,
    order_id: OrderId,
    *,
    tier: TierName,
    params: RuleParams,
    gate: InvestigationGate,
    deadline: float,
    max_turns: int,
    max_tool_calls: int,
    max_output_tokens: int,
    system_prompt: str,
    p_version: str,
) -> tuple[Investigation, GateDecision | None, int, int, TokenUsage, list[TurnRecord], int]:
    toolbox = MerchantToolbox(scope, params=params)
    messages: list[dict[str, Any]] = [
        {"role": "user", "content": _initial_user_message(scope, order_id)}
    ]

    turns = 0
    tool_calls = 0
    usage = TokenUsage()
    transcript: list[TurnRecord] = []
    max_tokens = DEFAULT_MAX_TOKENS
    retried_max_tokens = False
    reasked_no_tool = False
    model_asked = str(TIERS[tier]["model"])
    model_served: str | None = None
    last_stop_reason: str | None = None
    mid = scope.merchant.merchant_id

    while turns < max_turns:
        if time.monotonic() > deadline:
            inv = _failed_investigation(
                order_id=order_id,
                merchant_id=mid,
                stop_reason="timeout",
                failure_class="TIMEOUT",
                model_asked=model_asked,
                model_served=model_served,
                prompt_ver=p_version,
                registry=toolbox.registry,
            )
            return inv, None, turns, tool_calls, usage, transcript, toolbox.not_found_count

        turns += 1
        req = build_base_request(
            tier=tier,
            messages=messages,
            max_tokens=max_tokens,
            system_prompt=system_prompt,
        )
        try:
            resp = client.create_message(req)
        except Exception:
            inv = _failed_investigation(
                order_id=order_id,
                merchant_id=mid,
                stop_reason="error",
                failure_class="API_ERROR",
                model_asked=model_asked,
                model_served=model_served,
                prompt_ver=p_version,
                registry=toolbox.registry,
            )
            return inv, None, turns, tool_calls, usage, transcript, toolbox.not_found_count

        t_usage = _turn_usage(resp.get("usage"))
        usage = _sum_usage(usage, t_usage)
        model_served = str(resp.get("model", model_asked))
        msg_id = resp.get("id")
        last_stop_reason = str(resp.get("stop_reason", ""))
        content = resp.get("content", [])
        if not isinstance(content, list):
            content = []

        tool_uses = _extract_tool_uses(content)
        transcript.append(
            TurnRecord(
                tier=tier,
                turn=turns,
                model_asked=model_asked,
                model_served=model_served,
                message_id=str(msg_id) if msg_id is not None else None,
                stop_reason=last_stop_reason,
                tool_calls_in_turn=len(tool_uses),
                usage=t_usage,
            )
        )

        # W-30 & X-18: check shared case deadline immediately after response too
        if time.monotonic() > deadline:
            inv = _failed_investigation(
                order_id=order_id,
                merchant_id=mid,
                stop_reason="timeout",
                failure_class="TIMEOUT",
                model_asked=model_asked,
                model_served=model_served,
                prompt_ver=p_version,
                registry=toolbox.registry,
            )
            return inv, None, turns, tool_calls, usage, transcript, toolbox.not_found_count

        # X-17: per-case output token ceiling
        if usage.output_tokens > max_output_tokens:
            inv = _failed_investigation(
                order_id=order_id,
                merchant_id=mid,
                stop_reason="token_budget",
                failure_class="BUDGET",
                model_asked=model_asked,
                model_served=model_served,
                prompt_ver=p_version,
                registry=toolbox.registry,
            )
            return inv, None, turns, tool_calls, usage, transcript, toolbox.not_found_count

        if last_stop_reason == "refusal":
            inv = _failed_investigation(
                order_id=order_id,
                merchant_id=mid,
                stop_reason="refusal",
                failure_class="REFUSAL",
                model_asked=model_asked,
                model_served=model_served,
                prompt_ver=p_version,
                registry=toolbox.registry,
            )
            return inv, None, turns, tool_calls, usage, transcript, toolbox.not_found_count

        if last_stop_reason == "max_tokens":
            if not retried_max_tokens:
                retried_max_tokens = True
                max_tokens *= 2
                continue
            inv = _failed_investigation(
                order_id=order_id,
                merchant_id=mid,
                stop_reason="max_tokens",
                failure_class="TRUNCATED",
                model_asked=model_asked,
                model_served=model_served,
                prompt_ver=p_version,
                registry=toolbox.registry,
            )
            return inv, None, turns, tool_calls, usage, transcript, toolbox.not_found_count

        # W-31: only enter tool execution when tool_use blocks actually exist
        if tool_uses:
            if tool_calls + len(tool_uses) > max_tool_calls:
                inv = _failed_investigation(
                    order_id=order_id,
                    merchant_id=mid,
                    stop_reason="tool_limit",
                    failure_class="BUDGET",
                    model_asked=model_asked,
                    model_served=model_served,
                    prompt_ver=p_version,
                    registry=toolbox.registry,
                )
                return inv, None, turns, tool_calls, usage, transcript, toolbox.not_found_count

            messages.append({"role": "assistant", "content": content})
            tool_results: list[dict[str, Any]] = []
            for tu in tool_uses:
                tu_id = str(tu.get("id", ""))
                tu_name = str(tu.get("name", ""))
                tu_input = tu.get("input", {})
                tool_calls += 1
                result_payload = toolbox.call(
                    tu_name, tu_input if isinstance(tu_input, dict) else {}
                )
                tool_results.append(
                    {
                        "type": "tool_result",
                        "tool_use_id": tu_id,
                        "content": json.dumps(result_payload, ensure_ascii=False, sort_keys=True),
                        "is_error": is_tool_error(result_payload),
                    }
                )
            messages.append({"role": "user", "content": tool_results})
            continue

        # Re-ask once if the model ended without calling any tool (§2)
        if tool_calls == 0 and not reasked_no_tool:
            reasked_no_tool = True
            messages.append({"role": "assistant", "content": content})
            messages.append(
                {
                    "role": "user",
                    "content": (
                        f"You have not called any tool yet. Call get_order_dossier for "
                        f"{order_id} before returning your InvestigationResult JSON."
                    ),
                }
            )
            continue

        raw_text = _extract_text_blocks(content)
        try:
            parsed_json = json.loads(raw_text)
            result = InvestigationResult.model_validate(parsed_json)
        except (json.JSONDecodeError, ValidationError, ValueError, RecursionError):
            inv = _failed_investigation(
                order_id=order_id,
                merchant_id=mid,
                stop_reason=last_stop_reason,
                failure_class="BAD_SCHEMA",
                model_asked=model_asked,
                model_served=model_served,
                prompt_ver=p_version,
                registry=toolbox.registry,
            )
            return inv, None, turns, tool_calls, usage, transcript, toolbox.not_found_count

        decision = gate(result, toolbox.registry, last_stop_reason)
        if not decision.accepted:
            inv = _failed_investigation(
                order_id=order_id,
                merchant_id=mid,
                stop_reason=last_stop_reason,
                failure_class=decision.failure_class or "CHECKER_REJECTED",
                model_asked=model_asked,
                model_served=model_served,
                prompt_ver=p_version,
                registry=toolbox.registry,
            )
            return inv, decision, turns, tool_calls, usage, transcript, toolbox.not_found_count

        final_result = (
            decision.corrected_result if decision.corrected_result is not None else result
        )
        return (
            Investigation(
                order_id=order_id,
                merchant_id=mid,
                source=InvestigationSource.LIVE,
                status=InvestigationStatus.COMPLETED,
                result=final_result,
                stop_reason=last_stop_reason,
                failure_class=None,
                model_asked=model_asked,
                model_served=model_served,
                prompt_version=p_version,
                registry=toolbox.registry,
            ),
            decision,
            turns,
            tool_calls,
            usage,
            transcript,
            toolbox.not_found_count,
        )

    inv = _failed_investigation(
        order_id=order_id,
        merchant_id=mid,
        stop_reason=last_stop_reason or "turn_limit",
        failure_class="BUDGET",
        model_asked=model_asked,
        model_served=model_served,
        prompt_ver=p_version,
        registry=toolbox.registry,
    )
    return inv, None, turns, tool_calls, usage, transcript, toolbox.not_found_count


def investigate_order(
    client: MessagesClient,
    scope: MerchantScope,
    order_id: OrderId,
    *,
    gate: InvestigationGate,
    tier: TierName = "routine",
    params: RuleParams = DEFAULT_PARAMS,
    retry_on_upper: bool = True,
    stand_in_fn: StandInBuilder | None = None,
    stand_in_facts: StandInFacts | None = None,
    max_turns: int = MAX_TURNS,
    max_tool_calls: int = MAX_TOOL_CALLS,
    wall_clock_seconds: float = WALL_CLOCK_SECONDS,
    max_output_tokens: int = MAX_OUTPUT_TOKENS_PER_CASE,
) -> InvestigationOutcome:
    """Run one order investigation with required gate, escalation, and gated fallback."""
    mid = scope.merchant.merchant_id
    p_version = prompt_version()

    # X-6: refuse out-of-scope orders before any model call or stand-in build
    if order_id not in scope.orders:
        inv = _failed_investigation(
            order_id=order_id,
            merchant_id=mid,
            stop_reason="out_of_scope",
            failure_class="OUT_OF_SCOPE",
            model_asked=None,
            model_served=None,
            prompt_ver=p_version,
            registry=None,
        )
        return InvestigationOutcome(
            investigation=inv,
            check_result=None,
            tier_used=tier,
            escalated=False,
            turns=0,
            tool_calls=0,
            usage=TokenUsage(),
            gate_disposition=None,
            transcript=(),
            not_found_count=1,
        )

    system_prompt = load_system_prompt()
    deadline = time.monotonic() + wall_clock_seconds

    inv, decision, turns, tool_calls, usage, transcript, nf_count = _run_single_tier(
        client,
        scope,
        order_id,
        tier=tier,
        params=params,
        gate=gate,
        deadline=deadline,
        max_turns=max_turns,
        max_tool_calls=max_tool_calls,
        max_output_tokens=max_output_tokens,
        system_prompt=system_prompt,
        p_version=p_version,
    )

    # W-32: do not escalate TIMEOUT or BUDGET failures to upper tier
    can_escalate = (
        tier == "routine"
        and retry_on_upper
        and inv.failure_class not in NON_ESCALATING_FAILURES
        and (
            inv.status is InvestigationStatus.FAILED
            or (decision is not None and decision.should_escalate)
        )
    )
    escalated = False
    tier_used: TierName = tier
    if can_escalate:
        escalated = True
        tier_used = "upper"
        inv2, dec2, turns2, tc2, usage2, tr2, nf2 = _run_single_tier(
            client,
            scope,
            order_id,
            tier="upper",
            params=params,
            gate=gate,
            deadline=deadline,
            max_turns=max_turns,
            max_tool_calls=max_tool_calls,
            max_output_tokens=max(max_output_tokens - usage.output_tokens, 0),
            system_prompt=system_prompt,
            p_version=p_version,
        )
        inv = inv2
        decision = dec2
        turns += turns2
        tool_calls += tc2
        usage = _sum_usage(usage, usage2)
        transcript.extend(tr2)
        nf_count += nf2

    # X-1: fallback stand-in MUST pass the gate; rejected stand-in returns FAILED with result=None
    if (
        inv.status is InvestigationStatus.FAILED
        and stand_in_fn is not None
        and stand_in_facts is not None
    ):
        fallback = stand_in_fn(scope, order_id, stand_in_facts)
        if fallback.result is None or fallback.registry is None:
            fb_failed = _failed_investigation(
                order_id=order_id,
                merchant_id=mid,
                stop_reason="stand_in_empty",
                failure_class="STAND_IN_INVALID",
                model_asked=inv.model_asked,
                model_served=inv.model_served,
                prompt_ver=p_version,
                registry=fallback.registry,
            )
            return InvestigationOutcome(
                investigation=fb_failed,
                check_result=None,
                tier_used=tier_used,
                escalated=escalated,
                turns=turns,
                tool_calls=tool_calls,
                usage=usage,
                gate_disposition=None,
                transcript=tuple(transcript),
                not_found_count=nf_count,
            )

        fb_decision = gate(fallback.result, fallback.registry, None)
        if not fb_decision.accepted:
            fb_failed = _failed_investigation(
                order_id=order_id,
                merchant_id=mid,
                stop_reason="stand_in_rejected",
                failure_class=fb_decision.failure_class or "CHECKER_REJECTED",
                model_asked=inv.model_asked,
                model_served=inv.model_served,
                prompt_ver=p_version,
                registry=fallback.registry,
            )
            return InvestigationOutcome(
                investigation=fb_failed,
                check_result=fb_decision.report,
                tier_used=tier_used,
                escalated=escalated,
                turns=turns,
                tool_calls=tool_calls,
                usage=usage,
                gate_disposition=fb_decision.disposition,
                transcript=tuple(transcript),
                not_found_count=nf_count,
            )

        fb_result = (
            fb_decision.corrected_result
            if fb_decision.corrected_result is not None
            else fallback.result
        )
        accepted_fb = Investigation(
            order_id=fallback.order_id,
            merchant_id=fallback.merchant_id,
            source=InvestigationSource.DETERMINISTIC,
            status=InvestigationStatus.COMPLETED,
            result=fb_result,
            stop_reason=fallback.stop_reason,
            failure_class=None,
            model_asked=inv.model_asked,
            model_served=inv.model_served,
            prompt_version=p_version,
            registry=fallback.registry,
            rules_only_label=fallback.rules_only_label or RULES_ONLY_LABEL,
        )
        return InvestigationOutcome(
            investigation=accepted_fb,
            check_result=fb_decision.report,
            tier_used=tier_used,
            escalated=escalated,
            turns=turns,
            tool_calls=tool_calls,
            usage=usage,
            gate_disposition=fb_decision.disposition,
            transcript=tuple(transcript),
            not_found_count=nf_count,
        )

    return InvestigationOutcome(
        investigation=inv,
        check_result=None if decision is None else decision.report,
        tier_used=tier_used,
        escalated=escalated,
        turns=turns,
        tool_calls=tool_calls,
        usage=usage,
        gate_disposition=None if decision is None else decision.disposition,
        transcript=tuple(transcript),
        not_found_count=nf_count,
    )
