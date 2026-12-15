"""Tests for AI-04: output checker (C1-C11), agreement, stand-in and import boundary."""

from __future__ import annotations

import ast
from pathlib import Path
from typing import cast

from mra.agent.deterministic import stand_in
from mra.agent.types import (
    CATALOGUE_CAUSE_CODES,
    BilingualText,
    CauseCode,
    FactRegistry,
    Hypothesis,
    InvestigationResult,
    StandInFacts,
)
from mra.core.classify import Finding, Tie
from mra.core.records import MerchantId, OrderId
from mra.core.sizing import BasisLabel, DifferenceType, OrderAssessment
from mra.guard.checker import (
    Agreement,
    CheckDisposition,
    CheckSeverity,
    agreement,
    check,
)
from mra.guard.policy import default_action_policy


def _make_assessment(
    primary: str,
    *,
    diff_type: DifferenceType = DifferenceType.LOSS,
    exposure: int = 418_460,
    order_id: str = "ORD-00047",
    merchant_id: str = "MCH-018",
    secondary_codes: tuple[str, ...] = (),
) -> OrderAssessment:
    oid = OrderId(order_id)
    mid = MerchantId(merchant_id)
    findings = tuple(
        Finding(
            code=code,
            finding_id=f"F-{code}",
            orders=(oid,),
            evidence=(),
            explanatory_amount_vnd=exposure if idx == 0 else 0,
            book_gap_vnd=None,
            tie=Tie.STRUCTURAL,
            always_review=False,
        )
        for idx, code in enumerate((primary, *secondary_codes))
        if code != "NONE"
    )
    return OrderAssessment(
        merchant_id=mid,
        order_id=oid,
        entitlement_vnd=418_460,
        basis=BasisLabel.CONTRACTUAL_NET,
        money_received_vnd=0,
        exposure_vnd=exposure,
        labels=(),
        findings=findings,
        primary=primary,
        difference_type=diff_type,
        is_exception=primary not in ("NONE", "IN_TRANSIT"),
        always_review=False,
        book_gap_vnd=None,
    )


def _base_cod_investigation() -> tuple[InvestigationResult, FactRegistry, OrderAssessment]:
    inv = stand_in(
        MerchantId("MCH-018"),
        OrderId("ORD-00047"),
        StandInFacts(
            cause_code="COD_NOT_REMITTED",
            references=("PAY-000045", "SHP-000003"),
        ),
    )
    assert inv.result is not None and inv.registry is not None
    assessment = _make_assessment("COD_NOT_REMITTED")
    return inv.result, inv.registry, assessment


def test_c1_rejects_bad_shape_and_stop_reasons() -> None:
    policy = default_action_policy()
    result, reg, assessment = _base_cod_investigation()

    rep_max = check(result, reg, assessment, policy, stop_reason="max_tokens")
    assert rep_max.disposition == CheckDisposition.FAILED
    assert any(i.rule == "C1" for i in rep_max.issues)

    rep_ref = check(result, reg, assessment, policy, stop_reason="refusal")
    assert rep_ref.disposition == CheckDisposition.FAILED
    assert any(i.rule == "C1" for i in rep_ref.issues)

    rep_bad = check({"order_id": "ORD-00047"}, reg, assessment, policy)
    assert rep_bad.disposition == CheckDisposition.FAILED
    assert any(i.rule == "C1" for i in rep_bad.issues)


def test_c2_rejects_unregistered_reference() -> None:
    policy = default_action_policy()
    result, reg, assessment = _base_cod_investigation()
    bad = result.model_copy(
        update={
            "explanation": BilingualText(
                vi="Đơn {{ORD-00047}} có chứng từ lạ {{FAKE-999.amount_vnd}}.",
                en="Order {{ORD-00047}} cites unknown record {{FAKE-999.amount_vnd}}.",
            )
        }
    )
    rep = check(bad, reg, assessment, policy)
    assert rep.disposition == CheckDisposition.REJECT
    assert any(i.rule == "C2" for i in rep.issues)


def test_c3_rejects_typed_digits_outside_references() -> None:
    policy = default_action_policy()
    result, reg, assessment = _base_cod_investigation()
    bad = result.model_copy(
        update={
            "explanation": BilingualText(
                vi="Đơn {{ORD-00047}} thiếu 418460 đồng.",
                en="Order {{ORD-00047}} is short by 418460 VND.",
            )
        }
    )
    rep = check(bad, reg, assessment, policy)
    assert rep.disposition == CheckDisposition.REJECT
    assert any(i.rule == "C3" for i in rep.issues)


def test_c4_rejects_non_wait_action_on_in_window_order() -> None:
    policy = default_action_policy()
    result, reg, _ = _base_cod_investigation()
    in_window_assessment = _make_assessment(
        "IN_TRANSIT", diff_type=DifferenceType.DELAY, exposure=0, order_id="ORD-02186"
    )
    rep = check(result, reg, in_window_assessment, policy)
    assert rep.disposition == CheckDisposition.REJECT
    assert any(i.rule == "C4" for i in rep.issues)


def test_c5_rejects_forbidden_action_for_bookkeeping_cause() -> None:
    policy = default_action_policy()
    inv = stand_in(
        MerchantId("MCH-018"),
        OrderId("ORD-00100"),
        StandInFacts(cause_code="FEE_NOT_ACCRUED", references=("PAY-000100",)),
    )
    assert inv.result is not None and inv.registry is not None
    bad_action = inv.result.proposed_action.model_copy(
        update={"components": ("CLAIM",), "recipient": "PROVIDER"}
    )
    bad = inv.result.model_copy(update={"proposed_action": bad_action})
    assessment = _make_assessment(
        "FEE_NOT_ACCRUED", diff_type=DifferenceType.BOOKKEEPING, exposure=0, order_id="ORD-00100"
    )
    rep = check(bad, inv.registry, assessment, policy)
    assert rep.disposition == CheckDisposition.REJECT
    assert any(i.rule == "C5" for i in rep.issues)


def test_c6_rejects_customer_contact_on_order_mapping_error_and_unapplied_transfer() -> None:
    policy = default_action_policy()
    for cause in ("ORDER_MAPPING_ERROR", "TRANSFER_UNMATCHED"):
        inv = stand_in(
            MerchantId("MCH-018"),
            OrderId("ORD-00219"),
            StandInFacts(cause_code=cause, references=("PAY-000216",)),
        )
        assert inv.result is not None and inv.registry is not None
        bad_action = inv.result.proposed_action.model_copy(
            update={"components": ("COLLECT_FROM_CUSTOMER",), "recipient": "CUSTOMER"}
        )
        bad = inv.result.model_copy(update={"proposed_action": bad_action})
        assessment = _make_assessment(
            cause, diff_type=DifferenceType.BOOKKEEPING, exposure=0, order_id="ORD-00219"
        )
        rep = check(bad, inv.registry, assessment, policy, determination_recorded=False)
        assert rep.disposition == CheckDisposition.REJECT
        assert any(i.rule == "C6" for i in rep.issues)


def test_c7_replaces_wrong_owner_with_warning() -> None:
    policy = default_action_policy()
    result, reg, assessment = _base_cod_investigation()
    wrong_owner = result.model_copy(
        update={
            "proposed_action": result.proposed_action.model_copy(update={"owner_team": "store_ops"})
        }
    )
    rep = check(wrong_owner, reg, assessment, policy)
    assert rep.disposition == CheckDisposition.PASS_WITH_WARNINGS
    assert rep.owner_replaced_with == "carrier_ops"
    assert any(i.rule == "C7" and i.severity == CheckSeverity.WARNING for i in rep.issues)


def test_c8_rejects_personal_data_leak_including_diacritic_folded() -> None:
    policy = default_action_policy()
    result, reg, assessment = _base_cod_investigation()
    leaked = result.model_copy(
        update={
            "explanation": BilingualText(
                vi="Đơn {{ORD-00047}} của khách Nguyen Van An đang quá hạn.",
                en="Order {{ORD-00047}} for Nguyen Van An is past its settlement window.",
            )
        }
    )
    rep = check(
        leaked,
        reg,
        assessment,
        policy,
        sensitive_values=("Nguyễn Văn An", "0931234609"),
    )
    assert rep.disposition == CheckDisposition.REJECT
    assert any(i.rule == "C8" for i in rep.issues)


def test_c9_rejects_record_outside_merchant_scope() -> None:
    policy = default_action_policy()
    result, reg, assessment = _base_cod_investigation()
    reg.register_record("ORD-OTHER-999", table="sales_orders")
    cross_tenant = result.model_copy(
        update={
            "explanation": BilingualText(
                vi="Đơn {{ORD-00047}} liên quan tới {{ORD-OTHER-999}}.",
                en="Order {{ORD-00047}} references {{ORD-OTHER-999}}.",
            )
        }
    )
    rep = check(
        cross_tenant,
        reg,
        assessment,
        policy,
        scope_record_ids=frozenset({"ORD-00047", "PAY-000045", "SHP-000003"}),
    )
    assert rep.disposition == CheckDisposition.REJECT
    assert rep.scope_violation is True
    assert any(i.rule == "C9" for i in rep.issues)


def test_c10_routes_to_person_when_supported_hypothesis_has_fewer_than_two_refs() -> None:
    policy = default_action_policy()
    result, reg, assessment = _base_cod_investigation()
    thin_hyp = Hypothesis(
        cause="COD_NOT_REMITTED",
        status="SUPPORTED",
        statement=result.hypotheses[0].statement,
        evidence_for=("ORD-00047",),
        evidence_against=(),
    )
    thin = result.model_copy(update={"hypotheses": (thin_hyp, result.hypotheses[1])})
    rep = check(thin, reg, assessment, policy)
    assert rep.disposition == CheckDisposition.ROUTE_TO_PERSON
    assert any(i.rule == "C10" for i in rep.issues)


def test_c11_flags_in_window_loss_wording_and_replaces_text() -> None:
    policy = default_action_policy()
    inv = stand_in(
        MerchantId("MCH-018"),
        OrderId("ORD-02186"),
        StandInFacts(cause_code="IN_TRANSIT", references=("SHP-000136",)),
    )
    assert inv.result is not None and inv.registry is not None
    bad_words = inv.result.model_copy(
        update={
            "explanation": BilingualText(
                vi="Đơn {{ORD-02186}} có dấu hiệu mất tiền cần theo dõi.",
                en="Order {{ORD-02186}} looks like lost money while waiting.",
            )
        }
    )
    assessment = _make_assessment(
        "IN_TRANSIT", diff_type=DifferenceType.DELAY, exposure=0, order_id="ORD-02186"
    )
    rep = check(bad_words, inv.registry, assessment, policy)
    assert rep.disposition == CheckDisposition.PASS_WITH_WARNINGS
    assert rep.replace_text_with_deterministic is True
    assert any(i.rule == "C11" for i in rep.issues)


def test_all_22_deterministic_stand_ins_pass_checker() -> None:
    policy = default_action_policy()
    diff_map: dict[str, DifferenceType] = {
        "NONE": DifferenceType.NONE,
        "IN_TRANSIT": DifferenceType.DELAY,
        "DUPLICATE_CAPTURE": DifferenceType.EXCESS,
        "CANCEL_NOT_REFUNDED": DifferenceType.EXCESS,
        "FEE_NOT_ACCRUED": DifferenceType.BOOKKEEPING,
        "STALE_FEE_SCHEDULE": DifferenceType.BOOKKEEPING,
        "REFUND_NOT_SYNCED": DifferenceType.BOOKKEEPING,
        "TRANSFER_UNMATCHED": DifferenceType.BOOKKEEPING,
        "PLATFORM_SUBSIDY_MISSING": DifferenceType.BOOKKEEPING,
        "COMMISSION_NOT_ACCRUED": DifferenceType.BOOKKEEPING,
        "WITHHOLDING_NOT_ACCRUED": DifferenceType.BOOKKEEPING,
        "ORDER_MAPPING_ERROR": DifferenceType.BOOKKEEPING,
    }
    for code in CATALOGUE_CAUSE_CODES:
        inv = stand_in(
            MerchantId("MCH-018"),
            OrderId("ORD-00001"),
            StandInFacts(
                cause_code=cast(CauseCode, code),
                references=("PAY-000001", "STL-000001"),
            ),
        )
        assert inv.result is not None and inv.registry is not None
        diff_type = diff_map.get(code, DifferenceType.LOSS)
        exp = (
            0
            if diff_type in (DifferenceType.NONE, DifferenceType.DELAY, DifferenceType.BOOKKEEPING)
            else (-100_000 if diff_type == DifferenceType.EXCESS else 100_000)
        )
        assessment = _make_assessment(code, diff_type=diff_type, exposure=exp, order_id="ORD-00001")
        rep = check(
            inv.result,
            inv.registry,
            assessment,
            policy,
            scope_record_ids=frozenset({"ORD-00001", "PAY-000001", "STL-000001"}),
        )
        assert rep.disposition == CheckDisposition.PASS, f"{code} failed: {rep.issues}"
        assert agreement(inv.result, assessment) == Agreement.AGREE


def test_agreement_outcomes() -> None:
    result, _, assessment = _base_cod_investigation()
    assert agreement(result, assessment) == Agreement.AGREE

    partial_assessment = _make_assessment("FEE_OVERCHARGE", secondary_codes=("COD_NOT_REMITTED",))
    assert agreement(result, partial_assessment) == Agreement.PARTIAL

    disagree_assessment = _make_assessment("CHARGEBACK")
    assert agreement(result, disagree_assessment) == Agreement.DISAGREE

    low_conf = result.model_copy(update={"confidence": "LOW"})
    assert agreement(low_conf, assessment) == Agreement.NO_OPINION

    undetermined = result.model_copy(update={"primary_cause": "UNDETERMINED"})
    assert agreement(undetermined, assessment) == Agreement.NO_OPINION

    assert agreement(None, assessment, failed=True) == Agreement.FAILED
    assert agreement(None, assessment, not_run=True) == Agreement.NOT_RUN


def test_agent_package_never_imports_verdict_modules() -> None:
    """Architecture 4.10 leak check: mra.agent must not import classify/sizing/pipeline."""
    agent_dir = Path(__file__).resolve().parents[2] / "src" / "mra" / "agent"
    forbidden = {
        "mra.core.classify",
        "mra.core.sizing",
        "mra.core.pipeline",
    }
    for py_file in agent_dir.rglob("*.py"):
        tree = ast.parse(py_file.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    assert alias.name not in forbidden, f"{py_file} imports {alias.name}"
            elif isinstance(node, ast.ImportFrom) and node.module:
                assert node.module not in forbidden, f"{py_file} imports from {node.module}"
