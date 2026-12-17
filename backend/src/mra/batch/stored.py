"""What a case keeps of its runs, and a stored run read back (design 4.5).

`new_case` turns the record `run_case` returns into the value the store takes: a result and the
facts it cites only for a run the checker accepted without replacing its text, the steps without
what the model or a tool said, and nothing else of a rejected or failed run but its outcome, its
check, its usage and its cost. `rebuilt` goes the other way for a stored run that is checked again.
No input or output here; the caller stores.
"""

from __future__ import annotations

import copy
import json
import logging
from collections.abc import Mapping

from pydantic import ValidationError

from mra.agent.schema import FINDING_REFERENCES, InvestigationResult
from mra.agent.tools import TOOL_DEFINITIONS
from mra.agent.types import (
    FactRegistry,
    Investigation,
    InvestigationSource,
    Step,
    StepKind,
    Tier,
    Usage,
    ValueType,
)
from mra.agent.types import InvestigationStatus as RunStatus
from mra.batch.case import CaseRecord, RunRecord, Shown
from mra.batch.smoke import cost_microcents, priced_model
from mra.core.params import DEFAULT_AGENT_PARAMS, AgentParams
from mra.core.policy_types import NoAction, ProposalPlan, Wait
from mra.core.records import MerchantId, OrderId
from mra.guard.checker import cited_references
from mra.workflow import (
    CaseShown,
    DecisionKind,
    InvestigationStatus,
    NewCase,
    NewCaseRun,
    NewInvestigation,
    ProposalSource,
    StoredInvestigation,
    StoredRef,
)

logger = logging.getLogger(__name__)
UNKNOWN_TOOL = "UNKNOWN"
_TOOL_NAMES = frozenset(tool.name for tool in TOOL_DEFINITIONS)
_KIND_OF: Mapping[type, DecisionKind] = {
    NoAction: DecisionKind.NO_ACTION,
    Wait: DecisionKind.WAIT,
    ProposalPlan: DecisionKind.PROPOSAL_PLAN,
}


def servable(run: RunRecord) -> bool:
    """A run's text may be shown, and so stored, only when the run completed, the checker accepted
    it and the checker did not replace its text with the stand-in's."""
    return (
        run.investigation.status is RunStatus.COMPLETED
        and run.check.accepted
        and not run.check.text_replaced
    )


def _record_ids(output: str | None, held: frozenset[str]) -> list[str]:
    """The ids of the records and computed blocks a tool returned that the registry holds, in the
    order of the output, once each."""
    if output is None:
        return []
    try:
        payload = json.loads(output)
    except ValueError:
        return []
    found: list[str] = []
    if not isinstance(payload, dict):
        return found
    for key in ("records", "computed"):
        entries = payload.get(key)
        if not isinstance(entries, list):
            continue
        for entry in entries:
            block = entry.get("id") if isinstance(entry, dict) else None
            if isinstance(block, str) and block in held and block not in found:
                found.append(block)
    return found


def _step(step: Step, held: frozenset[str]) -> dict[str, object]:
    is_tool = step.kind is StepKind.TOOL_CALL
    usage = step.usage
    return {
        "sequence": step.sequence,
        "kind": step.kind.value,
        "model_served": step.model_served,
        "message_id": step.message_id,
        "stop_reason": step.stop_reason,
        "usage": [
            usage.input_tokens,
            usage.output_tokens,
            usage.cache_creation_input_tokens,
            usage.cache_read_input_tokens,
        ],
        "tool_name": (step.tool_name if step.tool_name in _TOOL_NAMES else UNKNOWN_TOOL)
        if is_tool
        else None,
        "is_error": step.is_error,
        "error": step.error,
        "record_ids": _record_ids(step.tool_output, held) if is_tool else [],
    }


def _facts(result: InvestigationResult, registry: FactRegistry) -> tuple[dict[str, object], ...]:
    """One entry per distinct reference the result cites that the registry resolves."""
    found: dict[str, dict[str, object]] = {}
    for _, reference in cited_references(result):
        resolved = registry.resolve(reference)
        if resolved is None or reference in found:
            continue
        entry = resolved.field
        found[reference] = {
            "reference": reference,
            "record_id": resolved.record.record_id,
            "table": resolved.record.table,
            "sources": list(resolved.record.sources),
            "field": None if entry is None else entry.field,
            "value": None if entry is None else entry.value,
            "value_type": None if entry is None else entry.value_type.value,
            "names_record": False if entry is None else entry.names_record,
            "labels": [] if entry is None else list(entry.labels),
        }
    return tuple(found[reference] for reference in sorted(found))


def _new_investigation(run: RunRecord, agent_params: AgentParams) -> NewInvestigation:
    investigation = run.investigation
    shown = run.check.shown_result if servable(run) else None
    cost = 0
    if investigation.source is InvestigationSource.LIVE:
        cost = cost_microcents(
            investigation.usage, priced_model(investigation, agent_params), agent_params
        )
    held = frozenset(entry.record_id for entry in investigation.registry.records())
    usage = investigation.usage
    assert run.started_at is not None and run.completed_at is not None
    answered_owner = None
    if shown is not None and run.check.owner_replaced_with is not None:
        # the shown result carries the corrected owner; the model's own is kept so that a stored
        # run is checked again as it was first checked
        assert investigation.result is not None
        answered_owner = investigation.result.proposed_action.owner_team
    return NewInvestigation(
        investigation_id=investigation.investigation_id,
        order_id=str(investigation.order_id),
        source=ProposalSource(investigation.source.value),
        status=InvestigationStatus(investigation.status.value),
        failure_class=None
        if investigation.failure_class is None
        else investigation.failure_class.value,
        tier=None if investigation.tier is None else investigation.tier.value,
        model_asked=investigation.model_asked,
        model_served=investigation.model_served,
        effort=investigation.effort,
        prompt_version=investigation.prompt_version,
        input_hash=investigation.input_hash,
        input_tokens=usage.input_tokens,
        output_tokens=usage.output_tokens,
        cache_write_tokens=usage.cache_creation_input_tokens,
        cache_read_tokens=usage.cache_read_input_tokens,
        cost_microcents=cost,
        result=None if shown is None else shown.model_dump(mode="json"),
        facts=None if shown is None else _facts(shown, investigation.registry),
        steps=tuple(_step(step, held) for step in investigation.trace),
        started_at=run.started_at,
        completed_at=run.completed_at,
        answered_owner=answered_owner,
    )


def _case_run(run: RunRecord, attempts: Mapping[str, int], agent_params: AgentParams) -> NewCaseRun:
    report = run.check
    reused = run.reused
    investigation_id = run.investigation.investigation_id
    return NewCaseRun(
        new=None if reused else _new_investigation(run, agent_params),
        reused=StoredRef(investigation_id, attempts[investigation_id]) if reused else None,
        servable=servable(run),
        disposition=report.disposition.value,
        outcomes={rule.value: outcome.value for rule, outcome in report.outcomes.items()},
        issues=tuple((issue.rule.value, issue.field, issue.code) for issue in report.issues),
        owner_replaced_with=report.owner_replaced_with,
        text_replaced=report.text_replaced,
        agreement=run.agreement.value,
    )


def _finding_facts(decision: NoAction | Wait | ProposalPlan) -> dict[str, int | str]:
    if isinstance(decision, NoAction):
        return {}
    facts: dict[str, int | str] = {}
    for name in FINDING_REFERENCES:
        if name in decision.facts.amounts:
            facts[name] = decision.facts.amounts[name]
        elif name in decision.facts.dates:
            facts[name] = decision.facts.dates[name].isoformat()
    return facts


def new_case(
    case: CaseRecord,
    decision: NoAction | Wait | ProposalPlan,
    run_id: str,
    attempts: Mapping[str, int],
    agent_params: AgentParams = DEFAULT_AGENT_PARAMS,
) -> NewCase:
    """The case as the store takes it. `attempts` maps the id of each stored run that was reused
    to its attempt; a reused run is named, not copied."""
    runs = [*case.live_runs, *([case.rules_only] if case.rules_only is not None else [])]
    position: int | None = None
    if case.shown is Shown.LIVE:
        position = len(case.live_runs)
    elif case.shown is Shown.RULES_ONLY:
        position = len(runs)
    return NewCase(
        order_id=str(case.order_id),
        run_id=run_id,
        decision_kind=_KIND_OF[type(decision)],
        shown=CaseShown(case.shown.value),
        agreement=case.agreement.value,
        escalation=tuple(reason.value for reason in case.escalation),
        finding_facts=_finding_facts(decision),
        runs=tuple(_case_run(run, attempts, agent_params) for run in runs),
        shown_position=position,
    )


def rebuilt(stored: StoredInvestigation, merchant_id: MerchantId) -> Investigation | None:
    """Rebuilds a stored live run as an `Investigation` to be checked again: its result from the
    stored text with the owner the model named put back, a registry of the facts it cited, no
    trace. None when today's schema or registry refuses the stored row."""
    try:
        return _rebuilt(stored, merchant_id)
    except (ValidationError, ValueError, KeyError, TypeError) as error:
        # `RegistryConflict` is a `ValueError`; a missing key or a wrong type is a row the
        # current code cannot read
        # the class name only: the message of the error can hold the stored text
        logger.warning(
            "a stored investigation was not reused: %s, merchant %s, investigation %s",
            type(error).__name__,
            merchant_id,
            stored.investigation_id,
        )
        return None


def _rebuilt(stored: StoredInvestigation, merchant_id: MerchantId) -> Investigation:
    assert stored.result is not None and stored.facts is not None
    registry = FactRegistry()
    for fact in stored.facts:
        registry.add_record(
            str(fact["record_id"]),
            str(fact["table"]),
            tuple(map(str, fact["sources"])),  # type: ignore[call-overload]
        )
        if fact["field"] is not None:
            registry.add_field(
                str(fact["record_id"]),
                str(fact["field"]),
                fact["value"],  # type: ignore[arg-type]
                ValueType(str(fact["value_type"])),
                names_record=bool(fact["names_record"]),
                labels=tuple(map(str, fact["labels"])),  # type: ignore[call-overload]
            )
    stored_result = copy.deepcopy(stored.result)
    if stored.answered_owner is not None:
        action = stored_result["proposed_action"]
        if not isinstance(action, dict):
            raise TypeError("stored proposed_action is not an object")
        action["owner_team"] = stored.answered_owner
    return Investigation(
        investigation_id=stored.investigation_id,
        order_id=OrderId(stored.order_id),
        merchant_id=merchant_id,
        source=InvestigationSource(stored.source.value),
        status=RunStatus(stored.status.value),
        result=InvestigationResult.model_validate_json(json.dumps(stored_result)),
        failure_class=None,
        tier=None if stored.tier is None else Tier(stored.tier),
        model_asked=stored.model_asked,
        model_served=stored.model_served,
        effort=stored.effort,
        prompt_version=stored.prompt_version,
        input_hash=stored.input_hash,
        usage=Usage(
            stored.input_tokens,
            stored.output_tokens,
            stored.cache_write_tokens,
            stored.cache_read_tokens,
        ),
        trace=(),
        registry=registry,
    )


__all__ = ["UNKNOWN_TOOL", "new_case", "rebuilt", "servable"]
