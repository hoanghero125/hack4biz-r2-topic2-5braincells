"""Guard gate adapter injected into `mra.agent.investigator` (D-37).

Lives in `mra.guard` so `mra.agent.investigator` never imports `mra.guard` or any
verdict/sizing/classify module — not even transitively. Wires C8 (`sensitive_values`),
C9 (`scope_record_ids`), and agreement-based escalation (`PARTIAL`/`DISAGREE`/`NO_OPINION`).
"""

from __future__ import annotations

from collections.abc import Iterable
from typing import Literal

from mra.agent.investigator import GateDecision, InvestigationGate
from mra.agent.tools import scope_record_ids
from mra.agent.types import FactRegistry, InvestigationResult
from mra.core.scope import MerchantScope
from mra.core.sizing import OrderAssessment
from mra.guard.checker import Agreement, CheckDisposition, agreement, check
from mra.guard.policy import ActionPolicy, default_action_policy

Disposition = Literal["PASS", "PASS_WITH_WARNINGS", "ROUTE_TO_PERSON", "REJECT", "FAILED"]


def _dispo(d: CheckDisposition) -> Disposition:
    return d.value


ESCALATE_AGREEMENTS: frozenset[Agreement] = frozenset(
    {Agreement.PARTIAL, Agreement.DISAGREE, Agreement.NO_OPINION}
)


def make_guard_gate(
    scope: MerchantScope,
    assessment: OrderAssessment,
    policy: ActionPolicy | None = None,
    *,
    sensitive_values: Iterable[str] = (),
    determination_recorded: bool = False,
    escalate_on_disagreement: bool = True,
) -> InvestigationGate:
    """Build an InvestigationGate that runs C1–C11 (including C8/C9) and agreement."""
    active_policy = policy if policy is not None else default_action_policy()
    allowed_ids = scope_record_ids(scope)
    sensitive = tuple(sensitive_values)

    def _gate(
        result: InvestigationResult,
        registry: FactRegistry,
        stop_reason: str | None,
    ) -> GateDecision:
        report = check(
            result,
            registry,
            assessment,
            active_policy,
            stop_reason=stop_reason,
            sensitive_values=sensitive,
            scope_record_ids=allowed_ids,
            determination_recorded=determination_recorded,
        )
        if report.disposition in (CheckDisposition.REJECT, CheckDisposition.FAILED):
            return GateDecision(
                disposition=_dispo(report.disposition),
                should_escalate=True,
                failure_class="CHECKER_REJECTED",
                report=report,
            )

        ag = agreement(result, assessment)
        should_escalate = escalate_on_disagreement and (ag in ESCALATE_AGREEMENTS)
        return GateDecision(
            disposition=_dispo(report.disposition),
            should_escalate=should_escalate,
            failure_class=None,
            report=report,
        )

    return _gate
