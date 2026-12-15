"""Tests for the 6 merchant-scoped tools, Messages API loop, and routing (AI-05)."""

from __future__ import annotations

import json
from pathlib import Path

from mra.agent.investigator import (
    TIERS,
    ScriptedFakeClient,
    build_base_request,
    investigate_order,
    prompt_version,
)
from mra.agent.routing import (
    EvalCandidate,
    RoutingSignals,
    is_hard_case,
    routing_reasons,
    select_eval_cases,
    select_tier,
)
from mra.agent.tools import MAX_LIST_LIMIT, TOOL_DEFINITIONS, MerchantToolbox, is_tool_error
from mra.agent.types import (
    InvestigationSource,
    InvestigationStatus,
    StandInFacts,
)
from mra.core.loader import load_dataset
from mra.core.match import match_scope
from mra.core.params import DEFAULT_PARAMS
from mra.core.pipeline import run_all
from mra.core.records import MerchantId, OrderId
from mra.core.sizing import MoneyLabel
from mra.guard.gate import make_guard_gate


def _valid_cod_json(order_id: str) -> str:
    payload = {
        "order_id": order_id,
        "primary_cause": "COD_NOT_REMITTED",
        "additional_causes": [],
        "confidence": "HIGH",
        "hypotheses": [
            {
                "cause": "COD_NOT_REMITTED",
                "status": "SUPPORTED",
                "statement": {
                    "vi": "Đơn hàng đã giao nhưng đối tác vận chuyển chưa đối soát.",
                    "en": "Order was delivered but carrier remittance is overdue.",
                },
                "evidence_for": [f"{order_id}.order_id", f"{order_id}.customer_payable_vnd"],
                "evidence_against": [],
            }
        ],
        "conclusion_under_all_hypotheses": None,
        "human_determination": {"required": False, "question": None},
        "explanation": {
            "vi": (
                f"Đơn {{{{{order_id}.order_id}}}} có giá trị "
                f"{{{{{order_id}.customer_payable_vnd}}}} chưa được đối soát."
            ),
            "en": (
                f"Order {{{{{order_id}.order_id}}}} for "
                f"{{{{{order_id}.customer_payable_vnd}}}} has overdue COD remittance."
            ),
        },
        "proposed_action": {
            "components": ["CLAIM"],
            "recipient": "CARRIER",
            "owner_team": "carrier_ops",
            "plain_summary": {
                "vi": "Gửi yêu cầu đối soát tới đơn vị vận chuyển sau khi phê duyệt.",
                "en": "Send remittance claim to carrier after human approval.",
            },
            "draft": {
                "vi": (
                    f"Đề nghị đối soát đơn {{{{{order_id}.order_id}}}} (cần duyệt trước khi gửi)."
                ),
                "en": (
                    f"Please remit COD for order {{{{{order_id}.order_id}}}} "
                    "(pending human approval)."
                ),
            },
        },
    }
    return json.dumps(payload, ensure_ascii=False)


def test_tool_definitions_sorted_and_strict() -> None:
    names = [td.name for td in TOOL_DEFINITIONS]
    assert names == sorted(names)
    assert len(names) == 6
    assert MAX_LIST_LIMIT == 20
    by_name = {td.name: td.to_anthropic_dict() for td in TOOL_DEFINITIONS}
    for d in by_name.values():
        assert d["strict"] is True
        assert d["input_schema"]["additionalProperties"] is False
        assert "merchant_id" not in d["input_schema"]["properties"]

    bank_props = by_name["list_unlinked_bank_lines"]["input_schema"]["properties"]
    assert bank_props["date_from"]["type"] == "string"
    assert bank_props["date_to"]["type"] == "string"
    assert bank_props["direction"]["enum"] == ["CREDIT", "DEBIT", "ANY"]

    search_props = by_name["search_orders"]["input_schema"]["properties"]
    assert search_props["payment_state"]["enum"] == [
        "ANY",
        "NO_CAPTURE",
        "PENDING_TRANSFER",
        "CAPTURED_NOT_PAID_OUT",
        "PAID_OUT",
    ]


def test_base_request_contract() -> None:
    req = build_base_request(tier="upper", messages=[{"role": "user", "content": "hi"}])
    assert req["model"] == TIERS["upper"]["model"]
    assert req["betas"] == TIERS["upper"]["betas"]
    assert req["fallbacks"] == "default"
    assert req["thinking"] == {"type": "adaptive"}
    assert req["output_config"]["effort"] == "medium"
    assert req["system"][0]["cache_control"] == {"type": "ephemeral"}
    assert req["cache_control"] == {"type": "ephemeral"}
    assert all("cache_control" not in t for t in req["tools"])
    assert "temperature" not in req
    assert "top_p" not in req
    assert "tool_choice" not in req
    assert len(prompt_version()) == 12


def test_routing_signals_and_reasons() -> None:
    routine = RoutingSignals(False, False, False, 500_000)
    assert not is_hard_case(routine)
    assert select_tier(routine) == "routine"

    hard = RoutingSignals(True, False, False, 1_500_000)
    assert is_hard_case(hard)
    assert select_tier(hard) == "upper"
    assert routing_reasons(hard) == ("LINK_CONFLICT", "HIGH_EXPOSURE")


def test_toolbox_tenant_isolation_and_no_verdict_leak(data_root: Path) -> None:
    ds = load_dataset(data_root)
    tb = MerchantToolbox(ds.scope(MerchantId("MCH-018")))

    # Cross-merchant order ID (MCH-011's ORD-00373) must return §3.1 NOT_FOUND error envelope
    err = tb.call("get_order_dossier", {"order_id": "ORD-00373"})
    assert is_tool_error(err)
    assert err["error"]["code"] == "NOT_FOUND"

    # Broad search exceeding 20 records returns LIMIT_EXCEEDED
    too_many = tb.call(
        "search_orders",
        {"amount_vnd": None, "date_from": None, "date_to": None, "payment_state": "ANY"},
    )
    assert is_tool_error(too_many)
    assert too_many["error"]["code"] == "LIMIT_EXCEEDED"

    # Own order works, uses §3.1 nested fields envelope, and contains no verdict/exposure keys
    dossier = tb.call("get_order_dossier", {"order_id": "ORD-00047"})
    assert "records" in dossier and "computed" in dossier
    assert "fields" in dossier["records"][0] and "table" in dossier["records"][0]
    assert "fields" in dossier["computed"][0] and "table" not in dossier["computed"][0]
    raw = json.dumps(dossier)
    for forbidden in ("primary_cause", "exposure_vnd", "COD_NOT_REMITTED", "entitlement_vnd"):
        assert forbidden not in raw


def test_scripted_loop_happy_path_and_tool_use(data_root: Path) -> None:
    ds = load_dataset(data_root)
    run = run_all(ds, DEFAULT_PARAMS)
    scope = ds.scope(MerchantId("MCH-018"))
    assessment = run.merchant_runs[MerchantId("MCH-018")].assessments[OrderId("ORD-00047")]

    client = ScriptedFakeClient(
        [
            {
                "model": "claude-haiku-5-5",
                "stop_reason": "tool_use",
                "content": [
                    {
                        "type": "tool_use",
                        "id": "tu_1",
                        "name": "get_order_dossier",
                        "input": {"order_id": "ORD-00047"},
                    }
                ],
                "usage": {"input_tokens": 1000, "output_tokens": 120},
            },
            {
                "model": "claude-haiku-5-5",
                "stop_reason": "end_turn",
                "content": [{"type": "text", "text": _valid_cod_json("ORD-00047")}],
                "usage": {"input_tokens": 1400, "output_tokens": 350},
            },
        ]
    )
    outcome = investigate_order(
        client,
        scope,
        OrderId("ORD-00047"),
        tier="routine",
        gate=make_guard_gate(scope, assessment),
    )
    assert outcome.investigation.status is InvestigationStatus.COMPLETED
    assert outcome.investigation.source is InvestigationSource.LIVE
    assert outcome.check_result is not None and outcome.check_result.passed
    assert outcome.gate_disposition == "PASS"
    assert outcome.tier_used == "routine"
    assert outcome.escalated is False
    assert outcome.tool_calls == 1
    assert outcome.turns == 2


def test_scripted_loop_escalates_on_refusal_and_falls_back_to_stand_in(data_root: Path) -> None:
    ds = load_dataset(data_root)
    run = run_all(ds, DEFAULT_PARAMS)
    scope = ds.scope(MerchantId("MCH-018"))
    assessment = run.merchant_runs[MerchantId("MCH-018")].assessments[OrderId("ORD-00047")]

    # Routine refuses -> escalates to upper -> upper hits max_tokens twice -> falls back to stand_in
    client = ScriptedFakeClient(
        [
            {"model": "claude-haiku-5-5", "stop_reason": "refusal", "content": []},
            {"model": "claude-opus-5-5", "stop_reason": "max_tokens", "content": []},
            {"model": "claude-opus-5-5", "stop_reason": "max_tokens", "content": []},
        ]
    )
    facts = StandInFacts(
        cause_code="COD_NOT_REMITTED",
        amounts={"exposure_vnd": assessment.exposure_vnd or 0},
        dates={"recheck_date": DEFAULT_PARAMS.cutoff_date.value},
        references=("ORD-00047",),
    )
    outcome = investigate_order(
        client,
        scope,
        OrderId("ORD-00047"),
        tier="routine",
        gate=make_guard_gate(scope, assessment),
        stand_in_facts=facts,
    )
    assert outcome.escalated is True
    assert outcome.tier_used == "upper"
    assert outcome.investigation.source is InvestigationSource.DETERMINISTIC
    assert outcome.investigation.status is InvestigationStatus.COMPLETED
    assert outcome.check_result is not None and outcome.check_result.passed
    # Verify max_tokens was doubled on retry
    assert client.requests[2]["max_tokens"] == client.requests[1]["max_tokens"] * 2


def test_loop_reasks_no_tool_and_enforces_budget_and_c8_c9(data_root: Path) -> None:
    ds = load_dataset(data_root)
    run = run_all(ds, DEFAULT_PARAMS)
    scope = ds.scope(MerchantId("MCH-018"))
    assessment = run.merchant_runs[MerchantId("MCH-018")].assessments[OrderId("ORD-00047")]

    # 1) Model ends turn without calling any tool -> loop re-asks once -> model calls tool -> PASS
    client = ScriptedFakeClient(
        [
            {
                "model": "claude-haiku-5-5",
                "stop_reason": "end_turn",
                "content": [{"type": "text", "text": _valid_cod_json("ORD-00047")}],
            },
            {
                "model": "claude-haiku-5-5",
                "stop_reason": "tool_use",
                "content": [
                    {
                        "type": "tool_use",
                        "id": "tu_1",
                        "name": "get_order_dossier",
                        "input": {"order_id": "ORD-00047"},
                    }
                ],
            },
            {
                "model": "claude-haiku-5-5",
                "stop_reason": "end_turn",
                "content": [{"type": "text", "text": _valid_cod_json("ORD-00047")}],
            },
        ]
    )
    outcome = investigate_order(
        client,
        scope,
        OrderId("ORD-00047"),
        tier="routine",
        gate=make_guard_gate(scope, assessment, sensitive_values=("Nguyen Van A",)),
    )
    assert outcome.investigation.status is InvestigationStatus.COMPLETED
    assert outcome.tool_calls == 1
    assert outcome.turns == 3

    # 2) Exceeding max_tool_calls fails immediately with failure_class == "BUDGET"
    budget_client = ScriptedFakeClient(
        [
            {
                "model": "claude-haiku-5-5",
                "stop_reason": "tool_use",
                "content": [
                    {
                        "type": "tool_use",
                        "id": f"tu_{i}",
                        "name": "get_order_dossier",
                        "input": {"order_id": "ORD-00047"},
                    }
                    for i in range(3)
                ],
            }
        ]
    )
    budget_outcome = investigate_order(
        budget_client,
        scope,
        OrderId("ORD-00047"),
        tier="routine",
        retry_on_upper=False,
        max_tool_calls=2,
    )
    assert budget_outcome.investigation.status is InvestigationStatus.FAILED
    assert budget_outcome.investigation.failure_class == "BUDGET"


def test_real_dataset_49_hard_cases_and_467_eval_set(data_root: Path) -> None:
    ds = load_dataset(data_root)
    run = run_all(ds, DEFAULT_PARAMS)
    exc = 0
    hard = 0
    cands: list[EvalCandidate] = []
    for mid, mr in run.merchant_runs.items():
        scope = ds.scope(mid)
        links = match_scope(scope)
        for oid, a in mr.assessments.items():
            if a.is_exception:
                exc += 1
                sig = RoutingSignals(
                    has_link_conflict=bool(links.conflicts_by_order.get(oid)),
                    assumed_card_rail=(MoneyLabel.ASSUMED_CARD_RAIL in a.labels),
                    is_projection=(MoneyLabel.PROJECTION in a.labels),
                    exposure_vnd=a.exposure_vnd or 0,
                )
                if is_hard_case(sig):
                    hard += 1
                cands.append(
                    EvalCandidate(mid, oid, "EXCEPTION", scope.orders[oid].customer_payable_vnd)
                )
            elif a.difference_type.value == "DELAY":
                cands.append(
                    EvalCandidate(mid, oid, "IN_TRANSIT", scope.orders[oid].customer_payable_vnd)
                )
            else:
                cands.append(
                    EvalCandidate(mid, oid, "CLEAN", scope.orders[oid].customer_payable_vnd)
                )

    assert exc == 367
    assert hard == 49
    sel = select_eval_cases(cands)
    assert len(sel.exceptions) == 367
    assert len(sel.in_transit_controls) == 50
    assert len(sel.clean_controls) == 50
    assert len(sel.all_cases) == 467
