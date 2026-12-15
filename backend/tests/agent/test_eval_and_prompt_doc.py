"""Tests for evaluation harness (AI-06) and Prompt Engineering Document (AI-08)."""

from __future__ import annotations

from pathlib import Path
from typing import Literal, cast

from mra.agent.deterministic import stand_in
from mra.agent.eval import (
    EvalCase,
    SavedRunRecord,
    assemble_routed_eval,
    check_no_verdict_imports,
    run_null_eval,
    run_oracle_eval,
    wilson_ci,
)
from mra.agent.prompt_doc import DEFAULT_DOC_PATH, generate_prompt_engineering_doc
from mra.agent.routing import EvalCandidate, RoutingSignals, select_eval_cases
from mra.agent.types import CauseCode, StandInFacts
from mra.core.loader import load_dataset
from mra.core.match import match_scope
from mra.core.params import DEFAULT_PARAMS
from mra.core.pipeline import run_all
from mra.core.scope import MerchantScope
from mra.core.sizing import MoneyLabel

REPO_ROOT = Path(__file__).resolve().parents[3]
AGENT_DIR = REPO_ROOT / "backend" / "src" / "mra" / "agent"


def test_ast_no_verdict_imports_in_agent() -> None:
    violations = check_no_verdict_imports(AGENT_DIR)
    assert violations == [], f"Forbidden imports in mra.agent: {violations}"


def test_wilson_ci_bounds() -> None:
    lo, hi = wilson_ci(467, 467)
    assert 0.99 < lo <= hi <= 1.0
    assert wilson_ci(0, 0) == (0.0, 0.0)


def test_prompt_engineering_doc_is_deterministic_and_in_sync() -> None:
    generated = generate_prompt_engineering_doc()
    assert DEFAULT_DOC_PATH.exists(), f"Missing committed doc at {DEFAULT_DOC_PATH}"
    committed = DEFAULT_DOC_PATH.read_text(encoding="utf-8")
    assert generated == committed, "docs/prompt-engineering.md is out of sync with code!"
    assert "Deliverable #8" in generated
    assert "get_order_dossier" in generated
    assert "ORDER_MAPPING_ERROR" in generated


def test_oracle_100_null_0_and_routed_assembler(data_root: Path) -> None:
    ds = load_dataset(data_root)
    run = run_all(ds, DEFAULT_PARAMS)
    scopes: dict[str, MerchantScope] = {str(mid): ds.scope(mid) for mid in run.merchant_runs}

    cands: list[EvalCandidate] = []
    case_map: dict[tuple[str, str], EvalCase] = {}
    for mid, mr in run.merchant_runs.items():
        scope = scopes[str(mid)]
        links = match_scope(scope)
        for oid, a in mr.assessments.items():
            cohort: Literal["EXCEPTION", "IN_TRANSIT", "CLEAN"]
            if a.is_exception:
                cohort = "EXCEPTION"
            elif a.difference_type.value == "DELAY":
                cohort = "IN_TRANSIT"
            else:
                cohort = "CLEAN"
            primary = cast(
                CauseCode,
                str(a.primary)
                if a.primary is not None
                else ("IN_TRANSIT" if cohort == "IN_TRANSIT" else "NONE"),
            )
            additional = tuple(
                cast(CauseCode, str(f.code)) for f in a.findings if str(f.code) != primary
            )
            sig = RoutingSignals(
                has_link_conflict=bool(links.conflicts_by_order.get(oid)),
                assumed_card_rail=(MoneyLabel.ASSUMED_CARD_RAIL in a.labels),
                is_projection=(MoneyLabel.PROJECTION in a.labels),
                exposure_vnd=a.exposure_vnd or 0,
            )
            facts = StandInFacts(
                cause_code=primary,
                amounts={"exposure_vnd": a.exposure_vnd or 0, "book_gap_vnd": a.book_gap_vnd or 0},
                dates={"recheck_date": DEFAULT_PARAMS.cutoff_date.value},
                references=(oid,),
            )
            cands.append(
                EvalCandidate(str(mid), oid, cohort, scope.orders[oid].customer_payable_vnd)
            )
            case_map[(str(mid), oid)] = EvalCase(
                str(mid),
                oid,
                cohort,
                primary,
                additional,
                sig,
                facts,
                a,
            )

    sel = select_eval_cases(cands)
    eval_cases = [case_map[(c.merchant_id, c.order_id)] for c in sel.all_cases]

    oracle = run_oracle_eval(scopes, eval_cases)
    assert oracle.total_cases == 467
    assert oracle.checker_passed == 467
    assert oracle.agreed_count == 467
    assert oracle.in_window_action_violations == 0
    assert oracle.hard_routed_count == 49

    null_res = run_null_eval(scopes, eval_cases)
    assert null_res.agreed_count == 0

    # Test routed assembler on first 10 cases with 1 simulated routine failure -> upper escalation
    sample = eval_cases[:10]
    routine_runs: dict[str, SavedRunRecord] = {}
    upper_runs: dict[str, SavedRunRecord] = {}
    for idx, case in enumerate(sample):
        inv = stand_in(scopes[case.merchant_id], case.order_id, case.stand_in_facts)
        key = str(case.order_id)
        if idx == 0:
            routine_runs[key] = SavedRunRecord(key, "routine", None, False, 1500, 300)
        else:
            routine_runs[key] = SavedRunRecord(key, "routine", inv.result, True, 1500, 300)
        upper_runs[key] = SavedRunRecord(key, "upper", inv.result, True, 2000, 500)

    routed = assemble_routed_eval(sample, routine_runs, upper_runs)
    assert routed.agreed_count == 10
    assert routed.estimated_cost_per_case_usd > 0
