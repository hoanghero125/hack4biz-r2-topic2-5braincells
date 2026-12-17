"""One case from end to end (design 4.5, 4.6).

Investigate on the first tier, check, agreement, at most one more run on the upper tier chosen by
an allow-list, then the rules-only stand-in when no live answer can be shown. Every run is kept.
The record is returned and nothing is stored here; the caller stores it (design 4.5).
"""

from __future__ import annotations

import logging
import time
from collections.abc import Callable
from dataclasses import dataclass, replace
from datetime import UTC, datetime
from enum import StrEnum

from mra.agent.client import ModelClient
from mra.agent.deterministic import StandInFacts, stand_in
from mra.agent.investigator import investigate, investigation_key
from mra.agent.types import (
    FailureClass,
    Investigation,
    InvestigationStatus,
    Tier,
)
from mra.core.params import DEFAULT_AGENT_PARAMS, DEFAULT_PARAMS, AgentParams, RuleParams
from mra.core.pipeline import MerchantRun
from mra.core.policy import decide
from mra.core.policy_types import NoAction, ProposalPlan, Wait
from mra.core.records import MerchantId, OrderId
from mra.core.scope import MerchantScope, scope_record_ids
from mra.guard.checker import (
    Agreement,
    CheckReport,
    Disposition,
    PolicyDecision,
    Rule,
    RuleOutcome,
    agreement,
    check,
)

logger = logging.getLogger(__name__)


class EscalationReason(StrEnum):
    """Why a case got a second run; the declaration order is the order of the reasons."""

    REFUSAL = "REFUSAL"  # the routine run ended in a refusal
    # the routine run's answer did not fit the result schema, or the model stopped in a way that
    # gives none
    BAD_SCHEMA = "BAD_SCHEMA"
    CHECK_REJECTED = "CHECK_REJECTED"  # the checker rejected the routine run's answer
    PARTIAL = "PARTIAL"  # the routine answer's agreement with the core is PARTIAL
    DISAGREE = "DISAGREE"  # the routine answer's agreement with the core is DISAGREE
    NO_OPINION = "NO_OPINION"  # the routine answer's agreement with the core is NO_OPINION


class Shown(StrEnum):
    LIVE = "LIVE"  # the last live run's answer: completed, accepted, not replaced, in agreement
    RULES_ONLY = "RULES_ONLY"  # the rules-only stand-in's answer, which the checker accepted
    NO_ACTION = "NO_ACTION"  # the decision is that nothing is to be done: no answer is shown
    # no live answer can be shown and the checker did not accept the stand-in's answer
    NOTHING = "NOTHING"


@dataclass(frozen=True, slots=True)
class RunRecord:
    investigation: Investigation
    check: CheckReport  # `check(None, ...)` for a failed run, so every run has eleven outcomes
    agreement: Agreement  # FAILED for a failed live run; NOT_RUN for the stand-in and for FAILED C1
    reused: bool = False  # a stored investigation, checked again; no request was made
    started_at: datetime | None = None  # None for a reused run
    completed_at: datetime | None = None


@dataclass(frozen=True, slots=True)
class CaseRecord:
    order_id: OrderId
    merchant_id: MerchantId
    live_runs: tuple[RunRecord, ...]  # 0, 1 or 2, routine first; nothing is dropped
    escalation: tuple[EscalationReason, ...]  # why the second run happened; () when it did not
    rules_only: RunRecord | None  # the stand-in's run, when one was made
    shown: Shown
    agreement: Agreement  # the last live run's; NOT_RUN when there was none


# The agreements that send a routine answer to the upper tier (design 4.6).
_ESCALATING_AGREEMENTS = {
    Agreement.PARTIAL: EscalationReason.PARTIAL,
    Agreement.DISAGREE: EscalationReason.DISAGREE,
    Agreement.NO_OPINION: EscalationReason.NO_OPINION,
}


def escalation_reasons(run: RunRecord) -> tuple[EscalationReason, ...]:
    """The allow-list of design 4.6: only a routine live run, and only a refusal, an answer that
    did not fit the result schema, a rejected check, or an agreement that is PARTIAL, DISAGREE or
    NO_OPINION. Every other failure, and a check that failed, give nothing."""
    investigation = run.investigation
    if investigation.tier is not Tier.ROUTINE:
        return ()
    found: set[EscalationReason] = set()
    if investigation.failure_class is FailureClass.REFUSAL:
        found.add(EscalationReason.REFUSAL)
    elif investigation.failure_class is FailureClass.BAD_SCHEMA:
        found.add(EscalationReason.BAD_SCHEMA)
    elif investigation.status is InvestigationStatus.COMPLETED:
        if run.check.disposition is Disposition.FAILED:
            return ()
        if run.check.disposition is Disposition.REJECT:
            found.add(EscalationReason.CHECK_REJECTED)
        if run.agreement in _ESCALATING_AGREEMENTS:
            found.add(_ESCALATING_AGREEMENTS[run.agreement])
    return tuple(reason for reason in EscalationReason if reason in found)


def _log_c9(run: RunRecord, scope: MerchantScope, order_id: OrderId) -> None:
    if run.check.outcomes[Rule.C9] is RuleOutcome.FIRED:
        logger.warning(
            "C9: merchant %r order %r cites a record outside the merchant's",
            scope.merchant.merchant_id,
            order_id,
        )


def check_live_run(
    investigation: Investigation,
    decision: PolicyDecision,
    run: MerchantRun,
    ids: frozenset[str],
) -> RunRecord:
    """Check one live investigation and compare its cause with the core's."""
    report = check(investigation.result, investigation.registry, decision, scope_record_ids=ids)
    if investigation.result is None:
        return RunRecord(investigation, report, Agreement.FAILED)
    if report.disposition is Disposition.FAILED:
        return RunRecord(investigation, report, Agreement.NOT_RUN)
    return RunRecord(
        investigation,
        report,
        agreement(investigation.result, run.assessments[investigation.order_id]),
    )


def _stand_in_run(
    scope: MerchantScope,
    order_id: OrderId,
    decision: Wait | ProposalPlan,
    ids: frozenset[str],
) -> RunRecord:
    """The core's own answer, written by the stand-in and checked like any other."""
    facts = decision.facts
    standing = stand_in(
        scope,
        order_id,
        StandInFacts(
            facts.cause_code,
            facts.amounts,
            facts.dates,
            facts.references,
            facts.components,
            facts.recipient,
        ),
    )
    report = check(standing.result, standing.registry, decision, scope_record_ids=ids)
    return RunRecord(standing, report, Agreement.NOT_RUN)


def run_case(
    run: MerchantRun,
    scope: MerchantScope,
    order_id: OrderId,
    *,
    client: ModelClient | None,
    tier: Tier = Tier.ROUTINE,
    rule_params: RuleParams = DEFAULT_PARAMS,
    agent_params: AgentParams = DEFAULT_AGENT_PARAMS,
    clock: Callable[[], float] = time.monotonic,
    reuse: Callable[[str], Investigation | None] | None = None,
    now: Callable[[], datetime] = lambda: datetime.now(UTC),
) -> CaseRecord:
    """Run one case. The first live run is on `tier`, which is the routine tier unless the caller
    says otherwise; a batch run never does. Raises `ValueError`, before the model is asked, when
    the run and the scope are not one merchant's or the order is not in the run.

    `reuse` maps an investigation id to a stored investigation or None. A stored one is checked
    against today's decision and the model is not asked for it (design 4.5)."""
    merchant_id = scope.merchant.merchant_id
    if run.merchant_id != merchant_id:
        raise ValueError("the run and the scope belong to different merchants")
    if order_id not in run.assessments:
        raise ValueError("the order is not in the run")
    decision = decide(run, order_id, rule_params)
    ids = scope_record_ids(scope)

    def live_run(tier_asked: Tier, asked: ModelClient) -> RunRecord:
        if reuse is not None:
            key = investigation_key(
                scope, order_id, tier_asked, rule_params=rule_params, agent_params=agent_params
            )
            found = reuse(key)
            if found is not None:
                return replace(check_live_run(found, decision, run, ids), reused=True)
        started = now()
        investigation = investigate(
            scope,
            order_id,
            tier_asked,
            client=asked,
            rule_params=rule_params,
            agent_params=agent_params,
            clock=clock,
        )
        return replace(
            check_live_run(investigation, decision, run, ids),
            started_at=started,
            completed_at=now(),
        )

    live: list[RunRecord] = []
    escalation: tuple[EscalationReason, ...] = ()
    if client is not None:
        first = live_run(tier, client)
        live.append(first)
        escalation = escalation_reasons(first)
        if escalation:
            live.append(live_run(Tier.UPPER, client))

    last = live[-1] if live else None
    standing: RunRecord | None = None
    if isinstance(decision, NoAction):
        shown = Shown.NO_ACTION
    elif (
        last is not None
        and last.investigation.status is InvestigationStatus.COMPLETED
        and last.check.accepted
        and not last.check.text_replaced
        and last.agreement is Agreement.AGREE
    ):
        shown = Shown.LIVE
    else:
        started = now()
        standing = replace(
            _stand_in_run(scope, order_id, decision, ids), started_at=started, completed_at=now()
        )
        shown = Shown.RULES_ONLY if standing.check.accepted else Shown.NOTHING

    for kept in (*live, *([standing] if standing is not None else [])):
        _log_c9(kept, scope, order_id)
    return CaseRecord(
        order_id=order_id,
        merchant_id=merchant_id,
        live_runs=tuple(live),
        escalation=escalation,
        rules_only=standing,
        shown=shown,
        agreement=Agreement.NOT_RUN if last is None else last.agreement,
    )


__all__ = [
    "CaseRecord",
    "EscalationReason",
    "RunRecord",
    "Shown",
    "escalation_reasons",
    "check_live_run",
    "run_case",
]
