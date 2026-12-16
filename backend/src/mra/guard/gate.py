"""Guard gate adapter injected into `mra.agent.investigator` (D-37).

Lives in `mra.guard` so `mra.agent` never imports `mra.guard` or any verdict/policy
module. Wires C1–C11 (including C8 sensitive_values, C9 scope_record_ids, C7 owner
correction, X-5 merchant/order binding) and agreement-based escalation.
"""

from __future__ import annotations

from collections.abc import Iterable

from mra.agent.investigator import GateDecision, GateDisposition, InvestigationGate
from mra.agent.tools import scope_record_ids
from mra.agent.types import FactRegistry, InvestigationResult
from mra.core.scope import MerchantScope
from mra.core.sizing import OrderAssessment
from mra.guard.checker import (
    Agreement,
    CheckDisposition,
    PolicyDecision,
    agreement,
    check,
)

ESCALATE_AGREEMENTS: frozenset[Agreement] = frozenset(
    {Agreement.PARTIAL, Agreement.DISAGREE, Agreement.NO_OPINION}
)

_DISPOSITION_MAP: dict[CheckDisposition, GateDisposition] = {
    CheckDisposition.PASS: "PASS",
    CheckDisposition.PASS_WITH_WARNINGS: "PASS_WITH_WARNINGS",
    CheckDisposition.ROUTE_TO_PERSON: "ROUTE_TO_PERSON",
    CheckDisposition.REJECT: "REJECT",
    CheckDisposition.FAILED: "FAILED",
}


def make_guard_gate(
    scope: MerchantScope,
    assessment: OrderAssessment,
    decision: PolicyDecision,
    *,
    sensitive_values: Iterable[str] = (),
    escalate_on_disagreement: bool = True,
) -> InvestigationGate:
    """Build an InvestigationGate backed by `mra.core.policy.decide` and C1–C11."""
    # X-5: refuse mismatched merchant or order up front
    if assessment.merchant_id != scope.merchant.merchant_id:
        raise ValueError("assessment.merchant_id does not match scope.merchant.merchant_id")
    if decision.order_id != assessment.order_id:
        raise ValueError("decision.order_id does not match assessment.order_id")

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
            decision,
            stop_reason=stop_reason,
            sensitive_values=sensitive,
            scope_record_ids=allowed_ids,
        )
        disp = _DISPOSITION_MAP[report.disposition]
        if report.disposition in (CheckDisposition.REJECT, CheckDisposition.FAILED):
            return GateDecision(
                disposition=disp,
                should_escalate=True,
                failure_class="CHECKER_REJECTED",
                report=report,
                corrected_result=None,
            )

        ag = agreement(result, assessment)
        should_escalate = escalate_on_disagreement and (ag in ESCALATE_AGREEMENTS)
        return GateDecision(
            disposition=disp,
            should_escalate=should_escalate,
            failure_class=None,
            report=report,
            corrected_result=report.corrected_result,
        )

    return _gate
