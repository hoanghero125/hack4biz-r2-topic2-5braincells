"""Unit and integration tests for guard/checker.py and guard/gate.py on the mini fixture.

No organisers' data package required. Covers C1–C11, agreement(), X-2, X-3, X-5,
X-12, X-13, X-14, X-21, W-14, W-15, W-17.
"""

from __future__ import annotations

import tempfile
from collections.abc import Sequence
from dataclasses import replace
from pathlib import Path
from typing import Any

import pytest

from mra.agent.investigator import investigate_order
from mra.agent.types import (
    ActionComponent,
    BilingualText,
    CauseCode,
    FactRegistry,
    HumanDetermination,
    Hypothesis,
    InvestigationResult,
    InvestigationStatus,
    OwnerTeam,
    ProposedAction,
    Recipient,
)
from mra.core.classify import Finding
from mra.core.loader import Dataset, DatasetError, load_dataset
from mra.core.params import DEFAULT_PARAMS
from mra.core.pipeline import run_merchant
from mra.core.policy import (
    ActionPolicy,
    NoAction,
    NoActionReason,
    ProposalPlan,
    Wait,
    decide,
)
from mra.core.records import OrderId
from mra.core.tie import Tie
from mra.guard.checker import (
    Agreement,
    CheckDisposition,
    agreement,
    check,
)
from mra.guard.gate import make_guard_gate

MINI_ROOT = Path(__file__).resolve().parents[1] / "fixtures" / "mini"


class _FakeClient:
    def __init__(self, responses: Sequence[dict[str, Any]]) -> None:
        self._responses = list(responses)

    def create_message(self, request: dict[str, Any]) -> dict[str, Any]:
        del request
        return self._responses.pop(0)


def _load_mini() -> Dataset:
    try:
        return load_dataset(MINI_ROOT)
    except DatasetError:
        with tempfile.TemporaryDirectory() as tmp:
            dst = Path(tmp)
            for src in MINI_ROOT.rglob("*"):
                rel = src.relative_to(MINI_ROOT)
                target = dst / rel
                if src.is_dir():
                    target.mkdir(parents=True, exist_ok=True)
                else:
                    target.parent.mkdir(parents=True, exist_ok=True)
                    target.write_bytes(src.read_bytes().replace(b"\r\n", b"\n"))
            return load_dataset(dst)


def _make_registry(order_id: str) -> FactRegistry:
    reg = FactRegistry()
    reg.register_field(order_id, "order_id", order_id, "id", table="orders")
    reg.register_field(order_id, "customer_payable_vnd", 500_000, "vnd", table="orders")
    return reg


def _make_result(
    order_id: str,
    *,
    cause: CauseCode = "COD_NOT_REMITTED",
    components: tuple[ActionComponent, ...] = ("CLAIM",),
    recipient: Recipient = "CARRIER",
    owner: OwnerTeam = "carrier_ops",
    vi: str | None = None,
    en: str | None = None,
    hypotheses: tuple[Hypothesis, ...] | None = None,
) -> InvestigationResult:
    default_vi = f"Đơn {{{{{order_id}.order_id}}}} cần xử lý theo quy tắc."
    default_en = f"Order {{{{{order_id}.order_id}}}} needs follow-up under policy."
    hyps = (
        hypotheses
        if hypotheses is not None
        else (
            Hypothesis(
                cause=cause,
                status="SUPPORTED",
                statement=BilingualText(vi="Đủ bằng chứng.", en="Sufficient evidence."),
                evidence_for=(f"{order_id}.order_id", f"{order_id}.customer_payable_vnd"),
                evidence_against=(),
            ),
        )
    )
    return InvestigationResult(
        order_id=order_id,
        primary_cause=cause,
        additional_causes=(),
        confidence="HIGH",
        hypotheses=hyps,
        conclusion_under_all_hypotheses=None,
        human_determination=HumanDetermination(required=False, question=None),
        explanation=BilingualText(vi=vi or default_vi, en=en or default_en),
        proposed_action=ProposedAction(
            components=components,
            recipient=recipient,
            owner_team=owner,
            plain_summary=BilingualText(vi="Tóm tắt hành động.", en="Action summary."),
            draft=BilingualText(vi=vi or default_vi, en=en or default_en),
        ),
    )


def _find_mini_case(ds: Dataset, predicate: Any) -> tuple[Any, Any, OrderId, Any, Any]:
    for mid in sorted(ds.merchant_ids()):
        sc = ds.scope(mid)
        mr = run_merchant(sc, DEFAULT_PARAMS)
        for oid in sorted(mr.assessments):
            a = mr.assessments[oid]
            dec = decide(mr, oid, DEFAULT_PARAMS)
            if predicate(a, dec):
                return sc, mr, oid, a, dec
    raise AssertionError("No matching order found in mini fixture")


def test_c1_order_id_mismatch_and_stop_reasons() -> None:
    ds = _load_mini()
    _sc, _mr, oid, a, dec = _find_mini_case(ds, lambda _a, d: isinstance(d, ProposalPlan))
    reg = _make_registry(oid)

    # Disallowed stop_reason -> FAILED
    r_refusal = check(None, reg, a, dec, stop_reason="refusal")
    assert r_refusal.disposition is CheckDisposition.FAILED

    # X-5 / W-15: result for another order_id -> REJECT
    wrong_id = _make_result("ORD-OTHER-999")
    r_wrong = check(wrong_id, reg, a, dec)
    assert r_wrong.disposition is CheckDisposition.REJECT
    assert any(i.rule == "C1" for i in r_wrong.issues)


def test_c2_and_c3_grounding_and_unicode_numerals() -> None:
    ds = _load_mini()
    _sc, _mr, oid, a, dec = _find_mini_case(
        ds, lambda a_, d: isinstance(d, ProposalPlan) and a_.primary == "COD_NOT_REMITTED"
    )
    reg = _make_registry(oid)

    # C2: ungrounded ref
    bad_ref = _make_result(oid, en="See {{UNKNOWN.amount_vnd}} for details.")
    r_c2 = check(bad_ref, reg, a, dec)
    assert r_c2.disposition is CheckDisposition.REJECT
    assert any(i.rule == "C2" for i in r_c2.issues)

    # C3: raw ASCII digit
    bad_digit = _make_result(oid, en="Amount is 500000 VND.")
    r_c3 = check(bad_digit, reg, a, dec)
    assert r_c3.disposition is CheckDisposition.REJECT
    assert any(i.rule == "C3" for i in r_c3.issues)

    # X-13: Unicode numeric characters (circled / Roman / CJK numerals)
    bad_uni = _make_result(oid, en="Step ② requires review.")
    r_uni = check(bad_uni, reg, a, dec)
    assert r_uni.disposition is CheckDisposition.REJECT
    assert any(i.rule == "C3" for i in r_uni.issues)


def test_c4_and_c11_in_window_rules_and_word_boundaries() -> None:
    ds = _load_mini()
    _sc, _mr, oid, a, dec = _find_mini_case(ds, lambda _a, d: isinstance(d, Wait))
    reg = _make_registry(oid)

    # C4: non-WAIT action on in-window order -> REJECT
    bad_act = _make_result(
        oid,
        cause="IN_TRANSIT",
        components=("CLAIM",),
        recipient="PROVIDER",
        owner="merchant_finance",
    )
    r_c4 = check(bad_act, reg, a, dec)
    assert r_c4.disposition is CheckDisposition.REJECT
    assert any(i.rule == "C4" for i in r_c4.issues)

    # C11 (X-3): loss wording on in-window order -> hard REJECT
    bad_words = _make_result(
        oid,
        cause="IN_TRANSIT",
        components=("WAIT",),
        recipient="NONE",
        owner="merchant_finance",
        en="This is a revenue loss and overdue.",
    )
    r_c11 = check(bad_words, reg, a, dec)
    assert r_c11.disposition is CheckDisposition.REJECT
    assert any(i.rule == "C11" for i in r_c11.issues)

    # W-17: "purchase" (contains "chase") and "not a loss" / "not overdue" MUST PASS
    ok_words = _make_result(
        oid,
        cause="IN_TRANSIT",
        components=("WAIT",),
        recipient="NONE",
        owner="merchant_finance",
        vi="Đơn hàng chưa quá hạn và không mất tiền.",
        en="Customer purchase is in transit, not overdue and not a revenue loss.",
    )
    r_ok = check(ok_words, reg, a, dec)
    assert r_ok.disposition is CheckDisposition.PASS


def test_x2_no_action_not_assessed_rejects_customer_collection() -> None:
    """X-2: NOT_ASSESSED / DEFERRED NoAction must reject COLLECT_FROM_CUSTOMER to CUSTOMER."""
    ds = _load_mini()
    _sc, _mr, oid, a, _dec = _find_mini_case(ds, lambda _a, d: isinstance(d, ProposalPlan))
    reg = _make_registry(oid)

    na_policy = ActionPolicy(
        cause_code="NOT_ASSESSED",
        allowed=(),
        required=(),
        one_of=(),
        never=(),
        customer_contact_forbidden=False,
        wait_only=False,
    )
    na_dec = NoAction(
        order_id=oid,
        cause_code="NOT_ASSESSED",
        policy=na_policy,
        reason=NoActionReason.NOT_ASSESSED,
        answer_changes_plan=False,
    )
    bad = _make_result(
        oid,
        cause="UNDETERMINED",
        components=("COLLECT_FROM_CUSTOMER",),
        recipient="CUSTOMER",
        owner="merchant_finance",
    )
    rep = check(bad, reg, a, na_dec)
    assert rep.disposition is CheckDisposition.REJECT
    assert any(i.rule == "C5" for i in rep.issues)


def test_c6_secondary_forbids_customer_contact_and_c7_replaces_owner() -> None:
    ds = _load_mini()
    _sc, _mr, oid, a, dec = _find_mini_case(
        ds, lambda a_, d: isinstance(d, ProposalPlan) and a_.primary == "COD_NOT_REMITTED"
    )
    reg = _make_registry(oid)

    # C7 (X-3): wrong owner is actually replaced on corrected_result
    wrong_owner = _make_result(oid, owner="store_ops")
    rep_c7 = check(wrong_owner, reg, a, dec)
    assert rep_c7.disposition is CheckDisposition.PASS_WITH_WARNINGS
    assert rep_c7.owner_replaced_with == "carrier_ops"
    assert rep_c7.corrected_result is not None
    assert rep_c7.corrected_result.proposed_action.owner_team == "carrier_ops"

    # W-14: secondary TRANSFER_UNMATCHED finding blocks customer contact even if primary allows it
    extra_finding = Finding(
        finding_id="F-SEC-1",
        code="TRANSFER_UNMATCHED",
        cause=None,
        orders=(oid,),
        evidence=(),
        explanatory_amount_vnd=None,
        book_gap_vnd=None,
        tie=Tie.STRUCTURAL,
        always_review=False,
    )
    a_with_sec = replace(a, findings=(*a.findings, extra_finding))
    contact_res = _make_result(
        oid, components=("COLLECT_FROM_CUSTOMER",), recipient="CUSTOMER", owner="carrier_ops"
    )
    rep_c6 = check(contact_res, reg, a_with_sec, dec)
    assert rep_c6.disposition is CheckDisposition.REJECT
    assert any(i.rule == "C6" for i in rep_c6.issues)


def test_c8_pii_c9_scope_and_c10_hypothesis_rules() -> None:
    ds = _load_mini()
    sc, _mr, oid, a, dec = _find_mini_case(
        ds, lambda a_, d: isinstance(d, ProposalPlan) and a_.primary == "COD_NOT_REMITTED"
    )
    reg = _make_registry(oid)

    # C8 (X-21): obviously invented placeholder name, diacritic-folded
    pii_res = _make_result(oid, vi="Khách hàng Test Placeholder Person chưa trả.")
    rep_c8 = check(pii_res, reg, a, dec, sensitive_values=("Test Placehôlder Pérson",))
    assert rep_c8.disposition is CheckDisposition.REJECT
    assert any(i.rule == "C8" for i in rep_c8.issues)

    # C9: out-of-scope record id
    reg_leak = _make_registry(oid)
    reg_leak.register_field(
        "ORD-OTHER-TENANT", "order_id", "ORD-OTHER-TENANT", "id", table="orders"
    )
    leak_res = _make_result(oid, en="Linked to {{ORD-OTHER-TENANT.order_id}}.")
    rep_c9 = check(leak_res, reg_leak, a, dec, scope_record_ids=frozenset({oid}))
    assert rep_c9.disposition is CheckDisposition.REJECT
    assert rep_c9.scope_violation is True
    assert any(i.rule == "C9" for i in rep_c9.issues)

    # C10 (X-14): no SUPPORTED hypothesis -> ROUTE_TO_PERSON
    no_hyp = _make_result(oid, hypotheses=())
    rep_c10 = check(no_hyp, reg, a, dec)
    assert rep_c10.disposition is CheckDisposition.ROUTE_TO_PERSON
    assert any(i.rule == "C10" for i in rep_c10.issues)

    # X-5: make_guard_gate refuses cross-merchant assessment
    other_mid = next(m for m in sorted(ds.merchant_ids()) if m != sc.merchant.merchant_id)
    with pytest.raises(ValueError):
        make_guard_gate(ds.scope(other_mid), a, dec)


def test_agreement_and_end_to_end_gate_with_investigate_order() -> None:
    ds = _load_mini()
    sc, _mr, oid, a, dec = _find_mini_case(
        ds, lambda a_, d: isinstance(d, ProposalPlan) and a_.primary == "COD_NOT_REMITTED"
    )

    ok_res = _make_result(oid, owner="store_ops")  # wrong owner -> C7 replaces with carrier_ops
    assert agreement(ok_res, a) is Agreement.AGREE
    assert agreement(None, a, failed=True) is Agreement.FAILED
    assert agreement(None, a, not_run=True) is Agreement.NOT_RUN

    client = _FakeClient(
        [
            {
                "id": "m1",
                "model": "claude-haiku-5-5",
                "stop_reason": "tool_use",
                "content": [
                    {
                        "type": "tool_use",
                        "id": "tu_1",
                        "name": "get_order_dossier",
                        "input": {"order_id": oid},
                    }
                ],
            },
            {
                "id": "m2",
                "model": "claude-haiku-5-5",
                "stop_reason": "end_turn",
                "content": [{"type": "text", "text": ok_res.model_dump_json()}],
            },
        ]
    )
    gate = make_guard_gate(sc, a, dec)
    outcome = investigate_order(client, sc, oid, gate=gate, tier="routine")
    assert outcome.investigation.status is InvestigationStatus.COMPLETED
    assert outcome.gate_disposition == "PASS_WITH_WARNINGS"
    assert outcome.investigation.result is not None
    # X-3: owner was actually replaced on the returned result!
    assert outcome.investigation.result.proposed_action.owner_team == "carrier_ops"
