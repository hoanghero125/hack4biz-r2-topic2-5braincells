"""Offline evaluation harness and routed saved-run assembler (AI-06).

Matches docs/proposal/architecture.md section 6.
Strictly imports NOTHING from mra.core.classify, mra.core.sizing, or mra.core.pipeline.
"""

from __future__ import annotations

import ast
import math
from collections import defaultdict
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal

from mra.agent.deterministic import stand_in
from mra.agent.routing import RoutingSignals, is_hard_case
from mra.agent.tools import MerchantToolbox
from mra.agent.types import (
    BilingualText,
    CauseCode,
    HumanDetermination,
    Hypothesis,
    InvestigationResult,
    ProposedAction,
    StandInFacts,
)
from mra.core.records import OrderId
from mra.core.scope import MerchantScope
from mra.guard.checker import Agreement, agreement, check
from mra.guard.policy import ActionPolicy, default_action_policy

FORBIDDEN_AGENT_IMPORTS: frozenset[str] = frozenset(
    {
        "mra.core.classify",
        "mra.core.sizing",
        "mra.core.pipeline",
    }
)

# Token pricing (USD per 1M tokens), architecture.md section 4.5: haiku 0.10 / 0.50,
# opus 4 / 20. Cache read/write rates (0.01 / 0.125 and 0.20 / 5) are not in SavedRunRecord, so
# estimates are uncached input + output: an upper bound until measured tokens are saved.
COST_PER_M_INPUT_USD: dict[str, float] = {
    "routine": 0.10,
    "upper": 4.00,
}
COST_PER_M_OUTPUT_USD: dict[str, float] = {
    "routine": 0.50,
    "upper": 20.00,
}


@dataclass(frozen=True, slots=True)
class EvalCase:
    """One ground-truth evaluation case supplied from outside mra.agent."""

    merchant_id: str
    order_id: OrderId
    cohort: Literal["EXCEPTION", "IN_TRANSIT", "CLEAN"]
    expected_primary: CauseCode
    expected_additional: tuple[CauseCode, ...]
    signals: RoutingSignals
    stand_in_facts: StandInFacts
    assessment: Any


@dataclass(frozen=True, slots=True)
class SavedRunRecord:
    """One saved model run for offline routed assembly without extra API calls."""

    order_id: str
    tier: Literal["routine", "upper"]
    result: InvestigationResult | None
    checker_passed: bool
    input_tokens: int = 0
    output_tokens: int = 0


@dataclass(frozen=True, slots=True)
class CauseScore:
    cause: str
    total: int
    agreed: int
    rate: float
    ci_low: float
    ci_high: float


@dataclass(frozen=True, slots=True)
class EvalSummary:
    """Aggregate evaluation metrics."""

    mode: str
    total_cases: int
    checker_passed: int
    agreed_count: int
    agreement_rate: float
    ci_low: float
    ci_high: float
    in_window_action_violations: int
    hard_routed_count: int
    escalated_count: int
    estimated_cost_per_case_usd: float
    by_cause: tuple[CauseScore, ...]


def wilson_ci(successes: int, total: int, z: float = 1.959964) -> tuple[float, float]:
    """95% Wilson score confidence interval for a binomial proportion."""
    if total <= 0:
        return (0.0, 0.0)
    p = successes / total
    z2 = z * z
    denom = 1.0 + z2 / total
    center = (p + z2 / (2.0 * total)) / denom
    half = (z * math.sqrt((p * (1.0 - p) + z2 / (4.0 * total)) / total)) / denom
    return (round(max(0.0, center - half), 4), round(min(1.0, center + half), 4))


RUNTIME_AGENT_MODULES: frozenset[str] = frozenset(
    {
        "types.py",
        "tools.py",
        "routing.py",
        "deterministic.py",
        "investigator.py",
    }
)


def check_no_verdict_imports(agent_dir: Path) -> list[str]:
    """AST scan verifying no module in mra/agent imports verdict modules (and D-37: no guard)."""
    violations: list[str] = []
    for py_file in sorted(agent_dir.rglob("*.py")):
        tree = ast.parse(py_file.read_text(encoding="utf-8"), filename=str(py_file))
        forbidden_set = set(FORBIDDEN_AGENT_IMPORTS)
        if py_file.name in RUNTIME_AGENT_MODULES:
            forbidden_set.add("mra.guard")
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    for forbidden in forbidden_set:
                        if alias.name == forbidden or alias.name.startswith(f"{forbidden}."):
                            violations.append(f"{py_file.name}: imports {alias.name}")
            elif isinstance(node, ast.ImportFrom) and node.module is not None:
                for forbidden in forbidden_set:
                    if node.module == forbidden or node.module.startswith(f"{forbidden}."):
                        violations.append(f"{py_file.name}: imports from {node.module}")
    return violations


def _build_null_result(order_id: str) -> InvestigationResult:
    """Trivial null baseline: always outputs NONE / WAIT (must fail every exception)."""
    return InvestigationResult(
        order_id=order_id,
        primary_cause="NONE",
        additional_causes=(),
        confidence="LOW",
        hypotheses=(
            Hypothesis(
                cause="NONE",
                status="SUPPORTED",
                statement=BilingualText(
                    vi="Đơn hàng không có chênh lệch.",
                    en="Order has no discrepancy.",
                ),
                evidence_for=(f"{order_id}.order_id", f"{order_id}.customer_payable_vnd"),
                evidence_against=(),
            ),
        ),
        conclusion_under_all_hypotheses=None,
        human_determination=HumanDetermination(required=False, question=None),
        explanation=BilingualText(
            vi=f"Đơn hàng {{{{{order_id}.order_id}}}} không có chênh lệch.",
            en=f"Order {{{{{order_id}.order_id}}}} has no discrepancy.",
        ),
        proposed_action=ProposedAction(
            components=("WAIT",),
            recipient="NONE",
            owner_team="merchant_finance",
            plain_summary=BilingualText(
                vi="Không cần hành động.",
                en="No action needed.",
            ),
            draft=BilingualText(
                vi=f"Không cần hành động cho đơn {{{{{order_id}.order_id}}}}.",
                en=f"No action needed for order {{{{{order_id}.order_id}}}}.",
            ),
        ),
    )


def _summarize(
    mode: str,
    cases: Sequence[EvalCase],
    results: Sequence[tuple[InvestigationResult | None, bool]],
    *,
    hard_routed_count: int = 0,
    escalated_count: int = 0,
    total_cost_usd: float = 0.0,
) -> EvalSummary:
    total = len(cases)
    checker_passed = 0
    agreed_count = 0
    in_window_violations = 0
    per_cause_total: dict[str, int] = defaultdict(int)
    per_cause_agreed: dict[str, int] = defaultdict(int)

    for case, (res, passed) in zip(cases, results, strict=True):
        cause_key = str(case.expected_primary)
        per_cause_total[cause_key] += 1
        if passed:
            checker_passed += 1
        if res is not None:
            ag = agreement(res, case.assessment)
            if ag is Agreement.AGREE and passed:
                agreed_count += 1
                per_cause_agreed[cause_key] += 1
            if case.cohort == "IN_TRANSIT" and any(
                c != "WAIT" for c in res.proposed_action.components
            ):
                in_window_violations += 1

    ci_lo, ci_hi = wilson_ci(agreed_count, total)
    by_cause = tuple(
        CauseScore(
            cause=c,
            total=per_cause_total[c],
            agreed=per_cause_agreed[c],
            rate=round(per_cause_agreed[c] / per_cause_total[c], 4),
            ci_low=wilson_ci(per_cause_agreed[c], per_cause_total[c])[0],
            ci_high=wilson_ci(per_cause_agreed[c], per_cause_total[c])[1],
        )
        for c in sorted(per_cause_total)
    )
    return EvalSummary(
        mode=mode,
        total_cases=total,
        checker_passed=checker_passed,
        agreed_count=agreed_count,
        agreement_rate=round(agreed_count / total, 4) if total else 0.0,
        ci_low=ci_lo,
        ci_high=ci_hi,
        in_window_action_violations=in_window_violations,
        hard_routed_count=hard_routed_count,
        escalated_count=escalated_count,
        estimated_cost_per_case_usd=round(total_cost_usd / total, 5) if total else 0.0,
        by_cause=by_cause,
    )


def run_oracle_eval(
    scopes: Mapping[str, MerchantScope],
    cases: Sequence[EvalCase],
    policy: ActionPolicy | None = None,
) -> EvalSummary:
    """Offline wiring test: deterministic stand-in oracle MUST score 100% & pass checker."""
    active_policy = policy if policy is not None else default_action_policy()
    results: list[tuple[InvestigationResult | None, bool]] = []
    hard_cnt = 0
    for case in cases:
        if is_hard_case(case.signals):
            hard_cnt += 1
        scope = scopes[case.merchant_id]
        inv = stand_in(scope, case.order_id, case.stand_in_facts)
        passed = False
        if inv.result is not None and inv.registry is not None:
            chk = check(
                inv.result,
                inv.registry,
                case.assessment,
                active_policy,
                determination_recorded=case.stand_in_facts.determination_recorded,
            )
            passed = chk.passed
        results.append((inv.result, passed))
    return _summarize("ORACLE_DETERMINISTIC", cases, results, hard_routed_count=hard_cnt)


def run_null_eval(
    scopes: Mapping[str, MerchantScope],
    cases: Sequence[EvalCase],
    policy: ActionPolicy | None = None,
) -> EvalSummary:
    """Offline wiring test: null agent MUST fail every exception case."""
    active_policy = policy if policy is not None else default_action_policy()
    results: list[tuple[InvestigationResult | None, bool]] = []
    for case in cases:
        scope = scopes[case.merchant_id]
        tb = MerchantToolbox(scope)
        tb.call("get_order_dossier", {"order_id": case.order_id})
        res = _build_null_result(case.order_id)
        chk = check(res, tb.registry, case.assessment, active_policy)
        results.append((res, chk.passed))
    return _summarize("NULL_BASELINE", cases, results)


def _record_cost_usd(rec: SavedRunRecord) -> float:
    return (
        rec.input_tokens * COST_PER_M_INPUT_USD[rec.tier]
        + rec.output_tokens * COST_PER_M_OUTPUT_USD[rec.tier]
    ) / 1_000_000.0


def assemble_routed_eval(
    cases: Sequence[EvalCase],
    routine_runs: Mapping[str, SavedRunRecord],
    upper_runs: Mapping[str, SavedRunRecord],
) -> EvalSummary:
    """Assemble routed two-tier evaluation from saved runs with zero extra API calls."""
    results: list[tuple[InvestigationResult | None, bool]] = []
    hard_cnt = 0
    esc_cnt = 0
    total_cost = 0.0

    for case in cases:
        oid = str(case.order_id)
        if is_hard_case(case.signals):
            hard_cnt += 1
            rec = upper_runs.get(oid)
            if rec is not None:
                total_cost += _record_cost_usd(rec)
                results.append((rec.result, rec.checker_passed))
            else:
                results.append((None, False))
            continue

        r_rec = routine_runs.get(oid)
        if r_rec is not None:
            total_cost += _record_cost_usd(r_rec)
            if r_rec.checker_passed and r_rec.result is not None:
                results.append((r_rec.result, True))
                continue

        # Escalate once to upper saved run on routine failure
        esc_cnt += 1
        u_rec = upper_runs.get(oid)
        if u_rec is not None:
            total_cost += _record_cost_usd(u_rec)
            results.append((u_rec.result, u_rec.checker_passed))
        else:
            results.append((None, False))

    return _summarize(
        "ROUTED_TWO_TIER",
        cases,
        results,
        hard_routed_count=hard_cnt,
        escalated_count=esc_cnt,
        total_cost_usd=total_cost,
    )


def render_eval_report_markdown(
    oracle: EvalSummary,
    null_baseline: EvalSummary,
    import_violations: Sequence[str],
    routed: EvalSummary | None = None,
) -> str:
    """Render deterministic Markdown report for docs/generated/agent-eval.md."""
    lines: list[str] = [
        "# Investigation Agent Evaluation Report",
        "",
        "> Generated deterministically by `mra.agent.eval`.",
        "",
        "## 1. Offline Wiring & Isolation Checks",
        "",
        "| Check | Total Cases | Checker Passed | Agreed | Agreement Rate | 95% Wilson CI | "
        "In-Window Action Violations | Hard-Routed |",
        "|---|---:|---:|---:|---:|---|---:|---:|",
        (
            f"| Oracle (`deterministic.stand_in`) | {oracle.total_cases} | {oracle.checker_passed} "
            f"| {oracle.agreed_count} | {oracle.agreement_rate * 100:.2f}% "
            f"| [{oracle.ci_low * 100:.2f}%, {oracle.ci_high * 100:.2f}%] "
            f"| {oracle.in_window_action_violations} | {oracle.hard_routed_count} |"
        ),
        (
            f"| Null Baseline (`NONE`/`WAIT`) | {null_baseline.total_cases} | "
            f"{null_baseline.checker_passed} "
            f"| {null_baseline.agreed_count} | {null_baseline.agreement_rate * 100:.2f}% "
            f"| [{null_baseline.ci_low * 100:.2f}%, {null_baseline.ci_high * 100:.2f}%] "
            f"| {null_baseline.in_window_action_violations} | 0 |"
        ),
    ]
    if routed is not None:
        lines.append(
            f"| Routed Two-Tier (Saved Runs) | {routed.total_cases} | {routed.checker_passed} "
            f"| {routed.agreed_count} | {routed.agreement_rate * 100:.2f}% "
            f"| [{routed.ci_low * 100:.2f}%, {routed.ci_high * 100:.2f}%] "
            f"| {routed.in_window_action_violations} | {routed.hard_routed_count} "
            f"(+{routed.escalated_count} escalated, "
            f"${routed.estimated_cost_per_case_usd:.4f}/case) |"
        )

    lines.extend(
        [
            "",
            "- **AST Verdict-Import Leak Check (`mra.agent`):** "
            + (
                "PASS (0 violations)"
                if not import_violations
                else "FAIL: " + "; ".join(import_violations)
            ),
            "",
            "## 2. Per-Cause Breakdown (Oracle Verification on 467-Case Eval Set)",
            "",
            "| Cause Code | Cases | Agreed | Rate | 95% Wilson CI |",
            "|---|---:|---:|---:|---|",
        ]
    )
    for cs in oracle.by_cause:
        lines.append(
            f"| `{cs.cause}` | {cs.total} | {cs.agreed} | {cs.rate * 100:.1f}% "
            f"| [{cs.ci_low * 100:.1f}%, {cs.ci_high * 100:.1f}%] |"
        )
    lines.append("")
    return "\n".join(lines)
