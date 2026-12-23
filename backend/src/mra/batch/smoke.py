"""The first real call per tier: one order through the routine tier and then the upper tier, or
through one of them alone.

Each tier is one investigation on the client it is given, checked and compared with the core's cause
by the helper `run_case` uses. There is no escalation and no rules-only answer, so at most two
chains of requests are made. The report holds the figures of each run and the cost in US dollars
from the tokens used; it holds no text the model wrote and no value of a record, only record ids.
This module reads no environment: the caller builds the client (design 4.5).
"""

from __future__ import annotations

import time
from collections.abc import Callable
from dataclasses import dataclass
from decimal import Decimal

from mra.agent.client import ModelClient
from mra.agent.investigator import investigate_observed
from mra.agent.schema import COMPUTED_PREFIXES, FINDING_REFERENCES, SchemaFailure
from mra.agent.types import FactRegistry, Investigation, StepKind, Tier, Usage
from mra.batch.case import check_live_run
from mra.core.params import (
    DEFAULT_AGENT_PARAMS,
    DEFAULT_PARAMS,
    MICROCENTS_PER_CENT,
    AgentParams,
    RuleParams,
)
from mra.core.pipeline import MerchantRun
from mra.core.policy import decide
from mra.core.records import MerchantId, OrderId
from mra.core.scope import MerchantScope, scope_record_ids
from mra.guard.checker import Rule, RuleOutcome, unresolved_references

# The prices are whole US cents per million tokens: a cost in dollars is cents times tokens over
# these two units (both in the parameter block).
_NONE = "none"
BOTH_TIERS = (Tier.ROUTINE, Tier.UPPER)


@dataclass(frozen=True, slots=True)
class TierReport:
    tier: Tier
    model_asked: str
    model_served: str
    stop_reason: str  # of the last model turn
    tool_calls: int
    usage: Usage
    cost_usd: Decimal
    validated: bool  # a result exists and C1 (the result schema) did not fire
    disposition: str
    fired: tuple[str, ...]  # the rules that fired, empty for a run that gave no answer
    issues: tuple[tuple[str, str, str], ...]  # (rule, where, code) of each issue of the check
    unresolved: tuple[tuple[str, str, str, str], ...]  # (where, cause, kind, field) per reference
    schema: tuple[tuple[str, str], ...]  # (kind, path) per failure of the result schema
    agreement: str
    failure_class: str  # `none` when the run gave an answer


@dataclass(frozen=True, slots=True)
class SmokeReport:
    order_id: OrderId
    merchant_id: MerchantId
    tiers: tuple[TierReport, ...]
    total_cost_usd: Decimal


def _token_cents(usage: Usage, model: str, agent_params: AgentParams) -> int:
    """The tokens a run used, priced at the model's row of `model_prices`, as a whole number:
    tokens times cents per `tokens_per_price_unit` tokens, which is the cost in cents multiplied
    by `tokens_per_price_unit`. A cache write is priced as input; `cache_write_bps` holds the
    published rate, and the evaluation report states the difference."""
    for name, price_in, price_out, price_cache_read in agent_params.model_prices.value:
        if name == model:
            return (
                (usage.input_tokens + usage.cache_creation_input_tokens) * price_in
                + usage.output_tokens * price_out
                + usage.cache_read_input_tokens * price_cache_read
            )
    raise ValueError(f"no price is set for the model {model!r}")


def cost_usd(usage: Usage, model: str, agent_params: AgentParams = DEFAULT_AGENT_PARAMS) -> Decimal:
    """The cost in US dollars of the tokens a run used, at the prices of its model in the
    parameter block."""
    cents = _token_cents(usage, model, agent_params)
    unit = agent_params.tokens_per_price_unit.value * agent_params.cents_per_dollar.value
    return Decimal(cents) / Decimal(unit)


def cost_microcents(
    usage: Usage, model: str, agent_params: AgentParams = DEFAULT_AGENT_PARAMS
) -> int:
    """The same cost in whole micro-cents (a millionth of a US cent), as an int (design 4.5):
    tokens times cents times micro-cents per cent, over the tokens of a price unit. Whole
    micro-cents hold the cost exactly while the unit is a divisor of that product, as it is at the
    million tokens the prices are written for."""
    return (
        _token_cents(usage, model, agent_params)
        * MICROCENTS_PER_CENT
        // agent_params.tokens_per_price_unit.value
    )


def priced_model(investigation: Investigation, agent_params: AgentParams) -> str:
    """The model whose price a run is charged at: the one that served it when it has a price, else
    the one asked for."""
    priced = {row[0] for row in agent_params.model_prices.value}
    served = investigation.model_served
    return served if served in priced and served is not None else str(investigation.model_asked)


def _explain(
    reference: str, registry: FactRegistry, record_ids: frozenset[str]
) -> tuple[str, str, str]:
    """Why a reference did not resolve, as (cause, kind, field): fixed words and names the tools
    wrote, never the reference itself."""
    if reference.startswith("finding."):
        known = reference.removeprefix("finding.") in FINDING_REFERENCES
        return ("FINDING_NOT_IN_DECISION" if known else "FINDING_UNKNOWN"), "finding", _NONE
    tables = {entry.record_id: entry.table for entry in registry.records()}
    head, dot, name = reference.rpartition(".")
    registered_names = {entry.field for entry in registry.fields()}
    field = name if dot and name in registered_names else _NONE
    prefix = reference.split(".")[0]
    if dot and head in tables:
        return "FIELD_NOT_REGISTERED", tables[head], field
    kind = prefix if prefix in COMPUTED_PREFIXES else _NONE
    if reference in record_ids or (dot and head in record_ids):
        return "RECORD_IN_SCOPE_NOT_REGISTERED", kind, field
    return "RECORD_UNKNOWN", kind, field


def run_smoke(
    run: MerchantRun,
    scope: MerchantScope,
    order_id: OrderId,
    *,
    client: ModelClient,
    tiers: tuple[Tier, ...] = BOTH_TIERS,
    rule_params: RuleParams = DEFAULT_PARAMS,
    agent_params: AgentParams = DEFAULT_AGENT_PARAMS,
    clock: Callable[[], float] = time.monotonic,
    on_tier: Callable[[TierReport], None] | None = None,
) -> SmokeReport:
    """Run the order once on each of `tiers` (both by default); `on_tier` is given each tier's
    report as soon as that tier ends, before the next one starts. `ValueError` when the run and the
    scope are not one merchant's or the order is not in the run; the model is not asked in that
    case."""
    merchant_id = scope.merchant.merchant_id
    if run.merchant_id != merchant_id:
        raise ValueError("the run and the scope belong to different merchants")
    if order_id not in run.assessments:
        raise ValueError("the order is not in the run")
    decision = decide(run, order_id, rule_params)
    ids = scope_record_ids(scope)

    reports: list[TierReport] = []
    for tier in tiers:
        broken: list[SchemaFailure] = []
        investigation = investigate_observed(
            scope,
            order_id,
            tier,
            client=client,
            rule_params=rule_params,
            agent_params=agent_params,
            clock=clock,
            on_schema_failure=broken.extend,
        )
        record = check_live_run(investigation, decision, run, ids)
        turns = [s for s in investigation.trace if s.kind is StepKind.MODEL_TURN]
        failure = investigation.failure_class
        report = TierReport(
            tier=tier,
            model_asked=str(investigation.model_asked),
            model_served=investigation.model_served or _NONE,
            stop_reason=(turns[-1].stop_reason if turns else None) or _NONE,
            tool_calls=sum(1 for s in investigation.trace if s.kind is StepKind.TOOL_CALL),
            usage=investigation.usage,
            cost_usd=cost_usd(
                investigation.usage, priced_model(investigation, agent_params), agent_params
            ),
            validated=investigation.result is not None
            and record.check.outcomes[Rule.C1] is not RuleOutcome.FIRED,
            disposition=record.check.disposition.value,
            fired=(
                ()
                if investigation.result is None
                else tuple(
                    rule.value
                    for rule, outcome in record.check.outcomes.items()
                    if outcome is RuleOutcome.FIRED
                )
            ),
            issues=tuple((i.rule.value, i.field, i.code) for i in record.check.issues),
            unresolved=(
                ()
                if investigation.result is None
                else tuple(
                    (where, *_explain(reference, investigation.registry, ids))
                    for where, reference in unresolved_references(
                        investigation.result, investigation.registry, decision
                    )
                )
            ),
            schema=tuple((f.kind.value, f.path) for f in broken),
            agreement=record.agreement.value,
            failure_class=_NONE if failure is None else failure.value,
        )
        reports.append(report)
        if on_tier is not None:
            on_tier(report)
    total = sum((t.cost_usd for t in reports), Decimal(0))
    return SmokeReport(order_id, merchant_id, tuple(reports), total)


def _money(amount: Decimal) -> str:
    return f"{amount:.8f}"


def render_header(order_id: OrderId, merchant_id: MerchantId) -> str:
    """The lines that name the order and its merchant."""
    return f"order: {order_id}\nmerchant: {merchant_id}"


def render_tier(t: TierReport) -> str:
    """One tier's block, after a blank line."""
    u = t.usage
    lines = [
        "",
        f"tier: {t.tier.value}",
        f"model asked: {t.model_asked}",
        f"model served: {t.model_served}",
        f"stop reason: {t.stop_reason}",
        f"tool calls: {t.tool_calls}",
        f"usage: input {u.input_tokens}, output {u.output_tokens}, "
        f"cache read {u.cache_read_input_tokens}, cache write {u.cache_creation_input_tokens}",
        f"cost USD: {_money(t.cost_usd)}",
        f"validated: {'yes' if t.validated else 'no'}",
        f"check: {t.disposition}",
        f"fired: {', '.join(t.fired) or _NONE}",
        *(f"issue: {' '.join(i)}" for i in t.issues or [(_NONE,)]),
        *(f"unresolved: {' '.join(u)}" for u in t.unresolved or [(_NONE,)]),
        *(f"schema: {' '.join(s)}" for s in t.schema or [(_NONE,)]),
        f"agreement: {t.agreement}",
        f"failure: {t.failure_class}",
    ]
    return "\n".join(lines)


def render_total(total_cost_usd: Decimal) -> str:
    """The total cost, after a blank line, and how cache writes are priced."""
    return "\n".join(
        [
            "",
            f"total cost USD: {_money(total_cost_usd)}",
            "note: cache writes are priced at the input price",
        ]
    )


def render_report(report: SmokeReport) -> str:
    """The report as lines of a label, a colon and a short plain value: the header, each tier's
    block and the total."""
    return "\n".join(
        [
            render_header(report.order_id, report.merchant_id),
            *(render_tier(t) for t in report.tiers),
            render_total(report.total_cost_usd),
        ]
    )


__all__ = [
    "BOTH_TIERS",
    "SmokeReport",
    "TierReport",
    "cost_microcents",
    "cost_usd",
    "priced_model",
    "render_header",
    "render_report",
    "render_tier",
    "render_total",
    "run_smoke",
]
