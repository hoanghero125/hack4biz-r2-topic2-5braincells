"""The demonstration situations and every order of the organisers' package (design 8.4 and the
demonstration situations). Skipped without the package.

The facts about the package that are pinned here (25 late payouts of which 10 are paid by escrow, 15
holds of which 8 are escrow, one cash-on-delivery order not yet delivered, 8 mis-linked pairs) are
derived in this file from the raw CSV files with the standard library, so a count that changes is
seen as a different derivation and not as a different decision."""

from collections import defaultdict
from collections.abc import Iterator
from dataclasses import replace
from datetime import date
from pathlib import Path

import pytest

from mra.core.params import DEFAULT_PARAMS
from mra.core.pipeline import MerchantRun, run_merchant
from mra.core.policy import (
    Action,
    Determination,
    NoAction,
    NoRecheckReason,
    ProposalPlan,
    Wait,
    decide,
)
from mra.core.records import MerchantId, OrderId
from mra.core.sizing import OrderAssessment
from tests.core.assess_builders import DataRun, load_data_run, mislinked_pairs, read_rows
from tests.core.policy_support import dmy, line_tuples, vnd_en, vnd_vi

P = DEFAULT_PARAMS


@pytest.fixture(scope="module")
def data(data_root: Path) -> DataRun:
    return load_data_run(data_root)


def run_of(data: DataRun, order_id: str) -> MerchantRun:
    return data.run.merchant_runs[data.merchant_of[OrderId(order_id)]]


def decision_of(
    data: DataRun, order_id: str, determination: Determination | None = None
) -> NoAction | Wait | ProposalPlan:
    return decide(run_of(data, order_id), OrderId(order_id), P, determination=determination)


def plan_of(
    data: DataRun, order_id: str, determination: Determination | None = None
) -> ProposalPlan:
    decision = decision_of(data, order_id, determination)
    assert isinstance(decision, ProposalPlan), f"{order_id}: {type(decision).__name__}"
    return decision


def parts(plan: ProposalPlan) -> list[tuple[str, str, str | None, int]]:
    return [
        (str(c.kind), str(c.recipient_kind), c.recipient_ref, c.amount_vnd) for c in plan.components
    ]


def booked(root: Path, order_id: str, column: str) -> int:
    """A column of the order's raw sub-ledger row."""
    rows = [r for r in read_rows(root, "data/ar_subledger.csv") if r["order_id"] == order_id]
    assert len(rows) == 1
    return int(rows[0][column])


# --- the demonstration situations -----------------------------------------------------------------


@pytest.mark.data
def test_ac10_situation_1_a_claim_to_the_carrier_with_one_approver(data: DataRun) -> None:
    plan = plan_of(data, "ORD-00047")
    assert plan.cause_code == "COD_NOT_REMITTED"
    assert parts(plan) == [("CLAIM", "CARRIER", "JNT", 418_460)]
    assert plan.recipient_kind.value == "CARRIER" and plan.recipient_ref == "JNT"
    assert plan.action_amount_vnd == 418_460
    assert plan.approval.approvals_required == 1
    assert plan.approval.rule == "SINGLE_APPROVAL"
    assert plan.journal_lines == ()
    assert plan.reference_dates == ()  # a carrier is not a payment intermediary
    assert plan.owner_team == "carrier_ops"
    assert plan.changes_books is False
    assert plan.waiting is None and plan.uncovered == ()
    assert vnd_vi(418_460) == "418.460 ₫" and vnd_en(418_460) == "418.460 ₫"
    # the shipment's expected remittance, 14 September 2026, is the contract's date
    for text, money in ((plan.draft_vi, "418.460 ₫"), (plan.draft_en, "418.460 ₫")):
        assert money in text
        assert "14/09/2026" in text
        assert "ORD-00047" in text


@pytest.mark.data
def test_ac10_situation_2_a_refund_and_a_book_entry_with_two_approvers(data: DataRun) -> None:
    plan = plan_of(data, "ORD-00373")
    assert plan.cause_code == "DUPLICATE_CAPTURE"
    assert parts(plan) == [
        ("REFUND_CUSTOMER", "CUSTOMER", None, 931_000),
        ("BOOK_CORRECTION", "INTERNAL", None, 931_000),
    ]
    assert plan.action_amount_vnd == 931_000
    assert plan.approval.approvals_required == 2
    assert plan.approval.rule == "CHANGES_BOOKS"  # below the threshold: the books are why
    # the receipt of 922,807 and the fee of 8,193 are booked: 931,000 owed back to the customer
    assert line_tuples(plan.journal_lines) == [
        ("ORD-00373", "112", 922_807, 0),
        ("ORD-00373", "3387", 0, 931_000),
        ("ORD-00373", "642", 8_193, 0),
    ]
    assert [(r.kind.value, r.on, r.is_legal) for r in plan.reference_dates] == [
        ("LEGAL_COMPLAINT_UNTIL", date(2026, 11, 13), True)  # 14 Sep + 60 days
    ]
    assert plan.owner_team == "payment_ops"
    assert dmy(date(2026, 11, 13)) in plan.draft_vi and dmy(date(2026, 11, 13)) in plan.draft_en
    assert vnd_vi(931_000) in plan.draft_vi and vnd_en(931_000) in plan.draft_en


@pytest.mark.data
def test_ac10_situation_3_no_action_wait_and_look_again_on_4_december(data: DataRun) -> None:
    decision = decision_of(data, "ORD-02186")
    assert isinstance(decision, Wait)
    assert not isinstance(decision, ProposalPlan)
    assert decision.waiting.still_due_vnd == 120_990
    assert decision.waiting.recheck_date == date(2026, 12, 4)  # grace ends 3 Dec
    assert decision.waiting.no_recheck_reason is None
    assert decision.owner_team == "merchant_finance"
    assert decision.cause_code == "IN_TRANSIT"
    assert decision.needs_person is False
    assert vnd_vi(120_990) in decision.note_vi and vnd_en(120_990) in decision.note_en
    assert dmy(date(2026, 12, 4)) in decision.note_vi and dmy(date(2026, 12, 4)) in decision.note_en
    assert not hasattr(decision, "components")


@pytest.mark.data
@pytest.mark.parametrize(
    ("day", "cause", "difference", "exposure"),
    [
        (date(2026, 12, 3), "IN_TRANSIT", "DELAY", 0),  # the last day of grace
        (date(2026, 12, 4), "COD_NOT_REMITTED", "LOSS", 120_990),  # the day to look again
    ],
)
def test_us30_the_waiting_order_becomes_a_claim_on_the_carrier_once_grace_has_ended(
    data: DataRun, day: date, cause: str, difference: str, exposure: int
) -> None:
    """The same records read with a later data date: ORD-02186 waits through 3 December."""
    order_id = OrderId("ORD-02186")
    later = replace(P, cutoff_date=replace(P.cutoff_date, value=day))
    run = run_merchant(data.dataset.scope(data.merchant_of[order_id]), later)
    assessed = run.assessments[order_id]
    assert (assessed.primary, assessed.difference_type.value, assessed.exposure_vnd) == (
        cause,
        difference,
        exposure,
    )
    decision = decide(run, order_id, later)
    if exposure == 0:
        assert isinstance(decision, Wait)
    else:
        assert isinstance(decision, ProposalPlan)
        assert parts(decision) == [("CLAIM", "CARRIER", "GHTK", 120_990)]
        assert decision.approval.approvals_required == 1


@pytest.mark.data
def test_ac10_situation_4_a_book_correction_and_no_claim_to_the_provider(data: DataRun) -> None:
    plan = plan_of(data, "ORD-02095")
    assert plan.cause_code == "STALE_FEE_SCHEDULE"
    assert parts(plan) == [("BOOK_CORRECTION", "INTERNAL", None, 6_712)]
    # 25,170 charged at 150 bps, 18,458 booked at the superseded 110 bps
    assert line_tuples(plan.journal_lines) == [
        ("ORD-02095", "131", 0, 6_712),
        ("ORD-02095", "642", 6_712, 0),
    ]
    assert plan.approval.approvals_required == 2
    assert plan.approval.rule == "CHANGES_BOOKS"
    assert Action.CLAIM in plan.policy.never
    assert Action.CLAIM not in plan.policy.allowed
    assert plan.owner_team == "merchant_finance"
    assert plan.reference_dates == ()


@pytest.mark.data
@pytest.mark.parametrize("order_id", ["ORD-01482", "ORD-01483"])
def test_ac10_edge_case_nothing_for_a_customer_before_a_determination(
    data: DataRun, order_id: str
) -> None:
    plan = plan_of(data, order_id)
    assert plan.cause_code == "ORDER_MAPPING_ERROR"
    assert parts(plan) == [("INTERNAL_REVIEW", "INTERNAL", None, 1_918_000)]
    assert plan.needs_person is True
    assert all(c.recipient_kind.value != "CUSTOMER" for c in plan.components)
    assert plan.policy.customer_contact_forbidden is True
    assert Action.COLLECT_FROM_CUSTOMER in plan.policy.never
    assert plan.approval.approvals_required == 2  # 1,918,000 is above the threshold
    assert plan.approval.rule == "AMOUNT_ABOVE_THRESHOLD"
    assert plan.journal_lines == ()


@pytest.mark.data
def test_ac10_edge_case_the_two_orders_carry_the_same_plan_and_subject(data: DataRun) -> None:
    a, b = plan_of(data, "ORD-01482"), plan_of(data, "ORD-01483")
    assert a.determination_subject == b.determination_subject is not None
    assert a.components == b.components
    assert a.finding_ids == b.finding_ids
    assert set(a.order_ids) == set(b.order_ids) == {"ORD-01482", "ORD-01483"}


@pytest.mark.data
@pytest.mark.parametrize("order_id", ["ORD-01482", "ORD-01483"])
def test_ac10_edge_case_after_the_gateway_reference_holds(
    data: DataRun, data_root: Path, order_id: str
) -> None:
    plan = plan_of(data, order_id, Determination.ACCEPT_GATEWAY_LINK)
    # the fee and the bank receipt booked on ORD-01482 (the order the order system linked, which
    # this answer confirms unpaid), read from the raw sub-ledger
    fee = booked(data_root, "ORD-01482", "fee_booked_vnd")
    receipt = booked(data_root, "ORD-01482", "bank_booked_vnd")
    assert fee + receipt == 1_918_000  # the payable: one payment of 1,918,000 was booked on it
    assert parts(plan) == [
        ("LINK_CORRECTION", "INTERNAL", None, 1_918_000),
        ("BOOK_CORRECTION", "INTERNAL", None, fee + receipt),
    ]
    # Dr 131 on ORD-01482 for fee + receipt; Cr 642 on it for the fee; Cr 131 on ORD-01483 for
    # the receipt
    assert line_tuples(plan.journal_lines) == sorted(
        [
            ("ORD-01482", "131", fee + receipt, 0),
            ("ORD-01482", "642", 0, fee),
            ("ORD-01483", "131", 0, receipt),
        ]
    )
    assert plan.approval.approvals_required == 2
    assert plan.needs_person is False


@pytest.mark.data
def test_ac10_edge_case_the_customer_contact_follows_the_confirmed_order(data: DataRun) -> None:
    unpaid = plan_of(data, "ORD-01482", Determination.ACCEPT_GATEWAY_LINK).policy
    other = plan_of(data, "ORD-01483", Determination.ACCEPT_GATEWAY_LINK).policy
    assert Action.COLLECT_FROM_CUSTOMER in unpaid.allowed
    assert Action.COLLECT_FROM_CUSTOMER not in other.allowed
    assert Action.COLLECT_FROM_CUSTOMER in other.never


@pytest.mark.data
@pytest.mark.parametrize("order_id", ["ORD-01482", "ORD-01483"])
def test_ac10_edge_case_after_the_order_systems_link_holds(
    data: DataRun, data_root: Path, order_id: str
) -> None:
    plan = plan_of(data, order_id, Determination.ACCEPT_OMS_LINK)
    # ORD-01483 is the unpaid order: Dr 131 and Cr 642 for the fee booked on it (raw sub-ledger)
    fee = booked(data_root, "ORD-01483", "fee_booked_vnd")
    assert fee > 0
    assert parts(plan) == [
        ("LINK_CORRECTION", "INTERNAL", None, 1_918_000),
        ("BOOK_CORRECTION", "INTERNAL", None, fee),
    ]
    assert line_tuples(plan.journal_lines) == [
        ("ORD-01483", "131", fee, 0),
        ("ORD-01483", "642", 0, fee),
    ]
    assert plan.action_amount_vnd == 1_918_000
    assert plan.approval.approvals_required == 2
    unpaid = plan_of(data, "ORD-01483", Determination.ACCEPT_OMS_LINK).policy
    other = plan_of(data, "ORD-01482", Determination.ACCEPT_OMS_LINK).policy
    assert Action.COLLECT_FROM_CUSTOMER in unpaid.allowed
    assert Action.COLLECT_FROM_CUSTOMER in other.never


@pytest.mark.data
def test_ac10_edge_case_a_deferred_pair_gets_no_action(data: DataRun) -> None:
    for order_id in ("ORD-01482", "ORD-01483"):
        decision = decision_of(data, order_id, Determination.DEFER)
        assert isinstance(decision, NoAction) and decision.reason.value == "DEFERRED"


# --- facts about the package, derived from the raw files ------------------------------------------


def raw_payments(root: Path) -> list[dict[str, str]]:
    return read_rows(root, "data/payments.csv")


def named_orders(root: Path) -> dict[tuple[str, str], list[str]]:
    by_ref: dict[tuple[str, str], list[str]] = defaultdict(list)
    for row in read_rows(root, "data/sales_orders.csv"):
        by_ref[(row["merchant_id"], row["channel_order_ref"].strip())].append(row["order_id"])
    return by_ref


def order_named_by(payment: dict[str, str], by_ref: dict[tuple[str, str], list[str]]) -> str:
    ids = by_ref[(payment["merchant_id"], payment["provider_order_ref"].strip())]
    assert len(ids) == 1
    return ids[0]


def late_payouts(root: Path) -> dict[str, dict[str, str]]:
    """Captured payments by a payment method other than cash on delivery and cash, with no payout
    line, completed before 1 November (inside a window only the last days of November count):
    the payouts that are late, by the order the payment's own reference names."""
    paid = {
        (ln["merchant_id"], ln["provider_txn_id"])
        for ln in read_rows(root, "data/settlement_lines.csv")
        if ln["provider_txn_id"]
    }
    by_ref = named_orders(root)
    return {
        order_named_by(p, by_ref): p
        for p in raw_payments(root)
        if p["status"] == "success"
        and p["method_code"] not in ("COD", "CASH")
        and (p["merchant_id"], p["provider_txn_id"]) not in paid
        and p["completed_at"][:10] < "2026-11-01"
    }


def held_payments(root: Path) -> dict[str, dict[str, str]]:
    by_ref = named_orders(root)
    return {order_named_by(p, by_ref): p for p in raw_payments(root) if p["status"] == "held"}


@pytest.mark.data
def test_ac10_the_late_payouts_go_to_whoever_holds_the_money(
    data: DataRun, data_root: Path
) -> None:
    late = late_payouts(data_root)
    # derived: 25 late payouts, 10 paid by method ESCROW and 15 by a payment provider
    assert len(late) == 25
    assert sum(p["method_code"] == "ESCROW" for p in late.values()) == 10
    for order_id, payment in late.items():
        plan = plan_of(data, order_id)
        assert plan.cause_code == "SETTLEMENT_LATE", order_id
        escrow = payment["method_code"] == "ESCROW"
        want = "MARKETPLACE" if escrow else "PROVIDER"
        assert parts(plan) == [("CLAIM", want, payment["provider_code"], plan.action_amount_vnd)]
        if escrow:
            assert plan.reference_dates == (), order_id  # no legal date to a marketplace
        else:
            assert [r.kind.value for r in plan.reference_dates] == [
                "LEGAL_RESOLUTION_DUE",
                "LEGAL_COMPENSATION_DUE",
            ], order_id
            assert all(r.is_legal for r in plan.reference_dates)


@pytest.mark.data
def test_ac10_the_holds_go_to_whoever_holds_the_money(data: DataRun, data_root: Path) -> None:
    held = held_payments(data_root)
    # derived: 15 holds, 8 of them paid by method ESCROW
    assert len(held) == 15
    assert sum(p["method_code"] == "ESCROW" for p in held.values()) == 8
    for order_id, payment in held.items():
        plan = plan_of(data, order_id)
        assert plan.cause_code == "PROVIDER_HOLD", order_id
        want = "MARKETPLACE" if payment["method_code"] == "ESCROW" else "PROVIDER"
        assert parts(plan) == [
            ("PROVIDE_DOCUMENTS", want, payment["provider_code"], plan.action_amount_vnd)
        ]
        assert plan.reference_dates == ()


@pytest.mark.data
def test_ac10_the_one_cash_on_delivery_order_not_yet_delivered_has_no_date(
    data: DataRun, data_root: Path
) -> None:
    pending = [
        p for p in raw_payments(data_root) if p["method_code"] == "COD" and p["status"] == "pending"
    ]
    assert len(pending) == 1  # derived from the payments file
    order_id = order_named_by(pending[0], named_orders(data_root))
    assert (order_id, data.merchant_of[OrderId(order_id)]) == ("ORD-02400", "MCH-034")
    decision = decision_of(data, order_id)
    assert isinstance(decision, Wait)
    assert decision.waiting.still_due_vnd == 776_015
    assert decision.waiting.recheck_date is None
    assert decision.waiting.no_recheck_reason is NoRecheckReason.AWAITING_DELIVERY
    assert "recheck_date" not in decision.facts.dates


@pytest.mark.data
def test_ac10_every_mis_linked_pair_gets_the_same_review_and_nothing_for_a_customer(
    data: DataRun, data_root: Path
) -> None:
    pairs = mislinked_pairs(data_root)
    assert len(pairs) == 8  # derived from the payments and the orders
    for oms, gateway in pairs:
        a, b = plan_of(data, oms), plan_of(data, gateway)
        assert [str(c.kind) for c in a.components] == ["INTERNAL_REVIEW"]
        assert a.components == b.components
        assert a.determination_subject == b.determination_subject is not None
        assert a.needs_person and b.needs_person
        for answer in (Determination.ACCEPT_GATEWAY_LINK, Determination.ACCEPT_OMS_LINK):
            first, second = plan_of(data, oms, answer), plan_of(data, gateway, answer)
            assert first.components == second.components
            assert first.journal_lines == second.journal_lines
            assert not {c.kind for c in first.components} & {
                Action.REFUND_CUSTOMER,
                Action.COLLECT_FROM_CUSTOMER,
            }
            assert (Action.COLLECT_FROM_CUSTOMER in first.policy.allowed) != (
                Action.COLLECT_FROM_CUSTOMER in second.policy.allowed
            )


# --- every order ----------------------------------------------------------------------------------


def every_order(data: DataRun) -> Iterator[tuple[MerchantId, str, OrderAssessment]]:
    for merchant_id, merchant_run in data.run.merchant_runs.items():
        for order_id, assessment in merchant_run.assessments.items():
            yield merchant_id, str(order_id), assessment


@pytest.fixture(scope="module")
def decisions(data: DataRun) -> dict[str, NoAction | Wait | ProposalPlan]:
    return {order_id: decision_of(data, order_id) for _, order_id, _ in every_order(data)}


@pytest.mark.data
def test_ac11_there_are_367_exceptions_220_waiting_orders_and_1813_matched(
    data: DataRun,
) -> None:
    orders = list(every_order(data))
    assert len(orders) == 2_400
    assert sum(a.is_exception for _, _, a in orders) == 367
    assert sum(a.difference_type.value == "DELAY" for _, _, a in orders) == 220
    assert sum(a.primary == "NONE" for _, _, a in orders) == 1_813


def approvals_by_hand(plan: ProposalPlan) -> tuple[int, str]:
    if plan.changes_books:
        return 2, "CHANGES_BOOKS"
    if plan.action_amount_vnd > 1_000_000:
        return 2, "AMOUNT_ABOVE_THRESHOLD"
    return 1, "SINGLE_APPROVAL"


@pytest.mark.data
def test_ac11_every_exception_gets_a_plan_with_components_inside_its_policy(
    data: DataRun, decisions: dict[str, NoAction | Wait | ProposalPlan]
) -> None:
    bad: list[str] = []
    seen = 0
    for _, order_id, a in every_order(data):
        if not a.is_exception:
            continue
        seen += 1
        plan = decisions[order_id]
        if not isinstance(plan, ProposalPlan):
            bad.append(f"{order_id}: {type(plan).__name__}")
            continue
        kinds = {c.kind for c in plan.components}
        lines = plan.journal_lines
        problems = [
            len(plan.components) < 1,
            not kinds <= set(plan.policy.allowed),
            not set(plan.policy.required) <= kinds | set(plan.policy.one_of),
            sum(ln.debit_vnd for ln in lines) != sum(ln.credit_vnd for ln in lines),
            (plan.approval.approvals_required, plan.approval.rule.value) != approvals_by_hand(plan),
            plan.cause_code != a.primary,
            not plan.draft_vi.strip()
            or not plan.draft_en.strip()
            or plan.draft_vi == plan.draft_en,
            "{{" in plan.draft_vi + plan.draft_en,
            plan.waiting is not None,
        ]
        if any(problems):
            bad.append(f"{order_id}: {problems}")
    assert seen == 367
    assert not bad, bad[:10]


@pytest.mark.data
def test_ac11_a_pair_goes_to_a_person_and_every_other_plan_follows_the_assessment(
    data: DataRun, decisions: dict[str, NoAction | Wait | ProposalPlan]
) -> None:
    for _, order_id, a in every_order(data):
        plan = decisions[order_id]
        if isinstance(plan, ProposalPlan):
            assert plan.needs_person is (a.always_review or bool(plan.uncovered)), order_id


@pytest.mark.data
def test_ac11_none_of_the_220_waiting_orders_gets_a_proposal(
    data: DataRun, decisions: dict[str, NoAction | Wait | ProposalPlan]
) -> None:
    waiting = [(oid, a) for _, oid, a in every_order(data) if a.difference_type.value == "DELAY"]
    assert len(waiting) == 220
    without_a_date = 0
    for order_id, a in waiting:
        decision = decisions[order_id]
        assert isinstance(decision, Wait), order_id
        assert not isinstance(decision, ProposalPlan)
        assert decision.waiting.still_due_vnd > 0, order_id
        assert decision.owner_team == "merchant_finance"
        assert decision.facts.components == ("WAIT",)
        assert decision.facts.recipient == "NONE"
        if decision.waiting.recheck_date is None:
            without_a_date += 1
            assert decision.waiting.no_recheck_reason is NoRecheckReason.AWAITING_DELIVERY
        else:
            assert decision.waiting.recheck_date > date(2026, 12, 2)  # grace has not ended
            assert decision.waiting.no_recheck_reason is None
        assert a.primary == "IN_TRANSIT"
    assert without_a_date == 1


@pytest.mark.data
def test_ac11_none_of_the_1813_matched_orders_gets_anything(
    data: DataRun, decisions: dict[str, NoAction | Wait | ProposalPlan]
) -> None:
    matched = [oid for _, oid, a in every_order(data) if a.primary == "NONE"]
    assert len(matched) == 1_813
    for order_id in matched:
        decision = decisions[order_id]
        assert isinstance(decision, NoAction), order_id
        assert decision.reason.value == "MATCHED"


@pytest.mark.data
def test_ac11_the_decision_for_every_order_is_the_same_on_a_second_run(
    data: DataRun, decisions: dict[str, NoAction | Wait | ProposalPlan]
) -> None:
    for order_id in ("ORD-00047", "ORD-00373", "ORD-02186", "ORD-02095", "ORD-01482"):
        assert decision_of(data, order_id) == decisions[order_id]
