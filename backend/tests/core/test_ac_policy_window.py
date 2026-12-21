"""Waiting is not an action (design 3.6, 5.2, decision D-39): money still due inside its
payout window is a wait with a re-check date, never a proposal. The cases the mini data set does
not hold are built by altering a mini scope in memory; each asserts the assessment's preconditions
first, so a wrong construction fails there and not in the policy."""

import re
from dataclasses import fields, replace
from datetime import date, datetime

import pytest

from mra.core.params import DEFAULT_PARAMS, Param
from mra.core.pipeline import run_merchant
from mra.core.policy import (
    Action,
    Determination,
    NoRecheckReason,
    PolicyError,
    ProposalPlan,
    Wait,
    decide,
)
from mra.core.records import OrderId
from mra.core.scope import MerchantScope
from mra.core.sizing import DifferenceType, OrderAssessment
from tests.core.causes_support import scope_of
from tests.core.policy_support import (
    add_business_days,
    assessment_in,
    assessment_of,
    decide_mini,
    dmy,
    evidence_ids,
    line_tuples,
    mini_merchant_run,
    plan_in,
    vnd_en,
    vnd_vi,
    wait_in,
    wait_of,
)
from tests.core.test_ac_causes_window import with_line_changed

INSIDE = "ORD-0007"  # paid in full inside its window: 120,000 sale line, fee 1,056, owed 118,944
DATE_PATTERN = re.compile(r"\d{2}/\d{2}/\d{4}")

# order, money still due (entitlement less money received), re-check date (the day after grace
# ends: the expected date plus one business day for grace, plus one calendar day)
IN_TRANSIT_ORDERS = [
    # held, projected 1 Dec: net 220,000 - 1,936; grace ends 2 Dec (Wed)
    ("ORD-0015", 218_064, date(2026, 12, 3)),
    # expected 2 Dec (Wed): grace ends 3 Dec (Thu)
    ("ORD-0028", 158_592, date(2026, 12, 4)),
    # expected 1 Dec: grace ends 2 Dec
    ("ORD-0029", 89_208, date(2026, 12, 3)),
    # Friday 27 Nov at exactly 17:00 moves to Monday: expected 1 Dec
    ("ORD-0030", 99_120, date(2026, 12, 3)),
    # Saturday 28 Nov moves to Monday: expected 1 Dec
    ("ORD-0031", 99_120, date(2026, 12, 3)),
    # pending transfer initiated 1 Dec: its matching window (3 days) ends 4 Dec, the day after is 5
    ("ORD-0054", 120_000, date(2026, 12, 5)),
]


def finding_pair(a: OrderAssessment, code: str) -> tuple[str, str]:
    finding = next(f for f in a.findings if f.code == code)
    return (finding.finding_id, finding.code)


# --- the cases of rule 2 that the mini data set holds -------------------------------------------


@pytest.mark.parametrize(("order_id", "due", "recheck"), IN_TRANSIT_ORDERS)
def test_ac3_money_on_its_way_is_a_wait_with_the_day_after_grace_as_its_re_check_date(
    order_id: str, due: int, recheck: date
) -> None:
    a = assessment_of(order_id)
    assert (a.primary, a.difference_type.value) == ("IN_TRANSIT", "DELAY")
    w = wait_of(order_id)
    assert w.order_id == order_id
    assert w.cause_code == "IN_TRANSIT"
    assert w.waiting.still_due_vnd == due
    assert w.waiting.recheck_date == recheck
    assert w.waiting.no_recheck_reason is None
    assert w.owner_team == "merchant_finance"
    assert w.uncovered == ()
    assert w.needs_person is False


@pytest.mark.parametrize(("order_id", "due", "recheck"), IN_TRANSIT_ORDERS)
def test_ac3_the_wait_policy_allows_only_waiting(order_id: str, due: int, recheck: date) -> None:
    w = wait_of(order_id)
    assert w.policy.cause_code == "IN_TRANSIT"
    assert w.policy.allowed == (Action.WAIT,)
    assert w.policy.required == (Action.WAIT,)
    assert w.policy.one_of == ()
    assert set(w.policy.never) == set(Action) - {Action.WAIT}
    assert w.policy.wait_only is True


@pytest.mark.parametrize(("order_id", "due", "recheck"), IN_TRANSIT_ORDERS)
def test_ac3_the_note_states_the_re_check_date_and_the_sum_in_both_languages(
    order_id: str, due: int, recheck: date
) -> None:
    w = wait_of(order_id)
    assert w.note_vi and w.note_en and w.note_vi != w.note_en
    assert dmy(recheck) in w.note_vi and dmy(recheck) in w.note_en
    assert vnd_vi(due) in w.note_vi
    assert vnd_en(due) in w.note_en
    assert order_id in w.note_vi and order_id in w.note_en
    assert "{{" not in w.note_vi + w.note_en


@pytest.mark.parametrize(("order_id", "due", "recheck"), IN_TRANSIT_ORDERS)
def test_ac3_the_facts_of_a_wait(order_id: str, due: int, recheck: date) -> None:
    a = assessment_of(order_id)
    facts = wait_of(order_id).facts
    assert facts.cause_code == "IN_TRANSIT"
    assert facts.components == ("WAIT",)
    assert facts.recipient == "NONE"
    assert facts.dates == {"recheck_date": recheck}
    assert facts.references == evidence_ids(a)
    assert "action_amount_vnd" not in facts.amounts  # nothing is to be approved


def test_ac3_a_wait_has_no_component_no_amount_no_approval_and_no_draft() -> None:
    names = {f.name for f in fields(Wait)}
    assert {"order_id", "cause_code", "policy", "waiting", "owner_team"} <= names
    for absent in (
        "components",
        "action_amount_vnd",
        "approval",
        "journal_lines",
        "reference_dates",
        "finding_ids",
        "draft_vi",
        "draft_en",
    ):
        assert absent not in names
    w = wait_of("ORD-0028")
    assert not isinstance(w, ProposalPlan)
    assert not hasattr(w, "components")
    assert not hasattr(w, "approval")


def test_ac3_a_wait_takes_no_determination() -> None:
    for answer in (Determination.ACCEPT_RULES, Determination.DEFER):
        with pytest.raises(PolicyError):
            decide_mini("ORD-0028", determination=answer)


# --- cash on delivery not yet delivered has no grace end (design 3.7) ---------------------------


def test_ac3_cash_on_delivery_not_yet_delivered_has_no_date_and_says_why() -> None:
    a = assessment_of("ORD-0045")
    assert (a.primary, a.difference_type.value) == ("IN_TRANSIT", "DELAY")
    w = wait_of("ORD-0045")
    assert w.waiting.recheck_date is None
    assert w.waiting.no_recheck_reason is NoRecheckReason.AWAITING_DELIVERY
    assert w.waiting.still_due_vnd == 235_250  # 250,000 less 150 bps (3,750) and 11,000
    assert w.cause_code == "IN_TRANSIT"
    assert w.owner_team == "merchant_finance"


def test_ac3_the_note_without_a_date_says_in_words_that_nothing_has_started_the_clock() -> None:
    w = wait_of("ORD-0045")
    # no projected date is shown as if it were known
    assert not DATE_PATTERN.search(w.note_vi)
    assert not DATE_PATTERN.search(w.note_en)
    assert not re.search(r"\d{4}-\d{2}-\d{2}", w.note_vi + w.note_en)
    # the reason is delivery: the English note names it, and so does the Vietnamese
    assert "deliver" in w.note_en.lower()
    assert "giao" in w.note_vi.lower()
    assert vnd_vi(235_250) in w.note_vi
    assert vnd_en(235_250) in w.note_en
    assert w.note_vi != w.note_en


def test_ac3_without_a_re_check_date_the_facts_carry_none() -> None:
    facts = wait_of("ORD-0045").facts
    assert "recheck_date" not in facts.dates
    assert facts.components == ("WAIT",)
    assert facts.recipient == "NONE"


@pytest.mark.parametrize("order_id", [o for o, _, _ in IN_TRANSIT_ORDERS] + ["ORD-0045"])
def test_ac3_exactly_one_of_the_re_check_date_and_the_reason_is_set(order_id: str) -> None:
    waiting = wait_of(order_id).waiting
    assert (waiting.recheck_date is None) != (waiting.no_recheck_reason is None)


# --- the re-check offset and the grace are parameters -------------------------------------------


def test_ac3_the_re_check_offset_is_a_parameter() -> None:
    p = replace(
        DEFAULT_PARAMS,
        recheck_days_after_grace=replace(DEFAULT_PARAMS.recheck_days_after_grace, value=3),
    )
    # ORD-0028: grace ends 3 Dec; 3 calendar days after is 6 Dec
    assert wait_of("ORD-0028", p=p).waiting.recheck_date == date(2026, 12, 6)


def test_ac3_the_re_check_day_is_the_last_day_of_grace_plus_the_offset_in_calendar_days() -> None:
    p = replace(
        DEFAULT_PARAMS,
        grace_business_days=Param(2, DEFAULT_PARAMS.grace_business_days.kind, "a test value"),
    )
    # ORD-0028 is expected 2 Dec (Wed); two business days of grace end on Fri 4 Dec; the day
    # after, in calendar days, is Saturday 5 Dec
    ends = add_business_days(date(2026, 12, 2), 2)
    assert ends == date(2026, 12, 4)
    assert wait_of("ORD-0028", p=p).waiting.recheck_date == date(2026, 12, 5)


# --- money above what is owed is not waiting (D-39) ----------------------------------------------


@pytest.mark.parametrize("delta", [5_000, 1])
def test_ac3_money_above_what_is_owed_inside_the_window_follows_its_cause_row(delta: int) -> None:
    scope = with_line_changed(scope_of(INSIDE), INSIDE, "sale", delta)
    a = assessment_in(scope, INSIDE)
    assert a.difference_type.value == "EXCESS"
    assert a.primary == "CAUSE_PENDING"
    assert a.exposure_vnd == -delta
    plan = plan_in(scope, INSIDE)
    assert [c.kind for c in plan.components] == [Action.INTERNAL_REVIEW]
    assert plan.waiting is None
    assert plan.needs_person is True
    assert plan.action_amount_vnd == delta  # the exposure as a positive figure


# --- a chasing primary inside the window ---------------------------------------------------------


def chasing_inside_window() -> MerchantScope:
    """ORD-0007 with a fee line 3,000 above the contract: fee overcharge, 3,000 still due."""
    return with_line_changed(scope_of(INSIDE), INSIDE, "payment_fee", -3_000)


def test_ac3_a_chasing_primary_inside_the_window_is_a_wait_owned_by_finance() -> None:
    scope = chasing_inside_window()
    a = assessment_in(scope, INSIDE)
    # preconditions: the overcharge is primary, the money is still due, the type is DELAY
    assert a.primary == "FEE_OVERCHARGE"
    assert a.difference_type.value == "DELAY"
    assert {f.code for f in a.findings} == {"FEE_OVERCHARGE", "IN_TRANSIT"}
    assert (a.entitlement_vnd, a.money_received_vnd) == (118_944, 115_944)

    w = wait_in(scope, INSIDE)
    assert w.cause_code == "FEE_OVERCHARGE"
    assert w.owner_team == "merchant_finance"  # the wait row's owner, whatever the primary
    assert w.waiting.still_due_vnd == 3_000
    assert w.waiting.recheck_date == date(2026, 12, 3)  # expected 1 Dec, grace ends 2 Dec
    # the finding that the wait does not cover is named; the in-transit part is what it covers
    assert [(u.finding_id, u.code) for u in w.uncovered] == [finding_pair(a, "FEE_OVERCHARGE")]
    assert w.needs_person is True
    assert w.policy.wait_only is True
    assert w.policy.cause_code == "FEE_OVERCHARGE"
    assert w.policy.allowed == (Action.WAIT,)
    assert Action.CLAIM in w.policy.never


def test_ac3_the_note_of_a_wait_that_needs_a_person_names_what_it_does_not_cover() -> None:
    scope = chasing_inside_window()
    w = wait_in(scope, INSIDE)
    assert w.note_vi and w.note_en and w.note_vi != w.note_en
    # Changed (F20 review): named in words, not by the internal code
    assert "phí bị thu cao hơn hợp đồng" in w.note_vi.split("\n")[-1]
    assert "fee charged above the contract" in w.note_en.split("\n")[-1]
    assert "FEE_OVERCHARGE" not in w.note_vi + w.note_en


def part_payment_inside_window() -> MerchantScope:
    """ORD-0013 (200,000 payable, 140,000 paid in part) with its order and payment on 1 December."""
    scope = scope_of("ORD-0013")
    order_id = OrderId("ORD-0013")
    order = scope.orders[order_id]
    zone = order.order_time.tzinfo
    ordered = datetime(2026, 12, 1, 10, 0, tzinfo=zone)
    paid = datetime(2026, 12, 1, 10, 1, tzinfo=zone)
    return replace(
        scope,
        orders={
            **scope.orders,
            order_id: replace(
                order, order_time=ordered, delivered_at=datetime(2026, 12, 1, 13, 0, tzinfo=zone)
            ),
        },
        payments=tuple(
            replace(p, initiated_at=ordered, completed_at=paid) if p.order_id == order_id else p
            for p in scope.payments
        ),
    )


def test_ac3_a_part_payment_inside_its_window_is_a_wait_that_names_the_part_payment() -> None:
    scope = part_payment_inside_window()
    a = assessment_in(scope, "ORD-0013")
    # preconditions
    assert (a.primary, a.difference_type.value) == ("PARTIAL_PAYMENT", "DELAY")
    assert (a.entitlement_vnd, a.money_received_vnd) == (200_000, 140_000)
    w = wait_in(scope, "ORD-0013")
    assert w.cause_code == "PARTIAL_PAYMENT"
    assert w.waiting.still_due_vnd == 60_000
    # the projection: paid 1 Dec before 17:00, one business day: 2 Dec; grace ends 3 Dec
    assert w.waiting.recheck_date == date(2026, 12, 4)
    assert [(u.finding_id, u.code) for u in w.uncovered] == [finding_pair(a, "PARTIAL_PAYMENT")]
    assert w.needs_person is True
    assert w.owner_team == "merchant_finance"
    assert w.policy.wait_only is True


# --- a book-gap primary inside the window with money still due -----------------------------------


def book_gap_inside_window() -> MerchantScope:
    """ORD-0007 with the sale line 20,000 short (still due) and the fee line paid but not booked."""
    scope = with_line_changed(scope_of(INSIDE), INSIDE, "sale", -20_000)
    row = scope.receivables[OrderId(INSIDE)]
    return replace(
        scope,
        receivables={
            **scope.receivables,
            row.order_id: replace(row, fee_booked_vnd=0, open_ar_vnd=1_056),
        },
    )


def test_ac3_a_book_gap_inside_the_window_gives_the_book_entry_and_a_re_check_date() -> None:
    scope = book_gap_inside_window()
    a = assessment_in(scope, INSIDE)
    # preconditions
    assert a.primary == "FEE_NOT_ACCRUED"
    assert a.difference_type.value == "DELAY"
    assert {f.code for f in a.findings} == {"FEE_NOT_ACCRUED", "IN_TRANSIT"}
    assert (a.entitlement_vnd, a.money_received_vnd, a.book_gap_vnd) == (118_944, 98_944, 1_056)

    plan = plan_in(scope, INSIDE)
    assert [c.kind for c in plan.components] == [Action.BOOK_CORRECTION]
    assert plan.components[0].amount_vnd == 1_056
    # Dr 642 and Cr 131 for the gap (4.2)
    assert line_tuples(plan.journal_lines) == [
        (INSIDE, "131", 0, 1_056),
        (INSIDE, "642", 1_056, 0),
    ]
    assert plan.approval.approvals_required == 2
    assert plan.approval.rule == "CHANGES_BOOKS"
    assert plan.waiting is not None
    assert plan.waiting.still_due_vnd == 20_000
    assert plan.waiting.recheck_date == date(2026, 12, 3)
    assert [(u.finding_id, u.code) for u in plan.uncovered] == [finding_pair(a, "IN_TRANSIT")]
    assert plan.needs_person is True  # anything uncovered is sent to a person
    assert plan.owner_team == "merchant_finance"


def test_ac3_no_chasing_component_is_allowed_while_money_is_still_due() -> None:
    plan = plan_in(book_gap_inside_window(), INSIDE)
    chasing = {
        Action.CLAIM,
        Action.PROVIDE_DOCUMENTS,
        Action.DISPUTE_CHARGEBACK,
        Action.COLLECT_FROM_CUSTOMER,
    }
    assert not chasing & set(plan.policy.allowed)
    assert not chasing & set(plan.policy.required)
    assert not chasing & set(plan.policy.one_of)
    assert chasing <= set(plan.policy.never)
    assert plan.policy.allowed == (Action.BOOK_CORRECTION,)
    assert plan.policy.required == (Action.BOOK_CORRECTION,)
    assert plan.policy.cause_code == "FEE_NOT_ACCRUED"
    assert plan.policy.wait_only is False


def test_ac3_a_plan_with_money_still_due_says_so_in_its_draft() -> None:
    plan = plan_in(book_gap_inside_window(), INSIDE)
    assert vnd_vi(20_000) in plan.draft_vi
    assert vnd_en(20_000) in plan.draft_en
    assert dmy(date(2026, 12, 3)) in plan.draft_vi
    assert dmy(date(2026, 12, 3)) in plan.draft_en


# --- a cause-pending shortfall inside the window -------------------------------------------------


def cause_pending_shortfall_inside_window() -> MerchantScope:
    """ORD-0007 with a completed refund on a delivered order, deducted by a payout line: the
    money given back is a shortfall that no catalogue cause explains."""
    from datetime import datetime

    from mra.core.records import Refund, RefundId, SettlementLine, SettlementLineId

    scope = scope_of(INSIDE)
    pay = next(p for p in scope.payments if p.order_id == OrderId(INSIDE))
    sale = next(ln for ln in scope.settlement_lines if ln.provider_txn_id == pay.provider_txn_id)
    line = SettlementLine(
        line_id=SettlementLineId("X-REFUND-LINE"),
        settlement_id=sale.settlement_id,
        merchant_id=sale.merchant_id,
        provider_code=sale.provider_code,
        channel_order_ref_raw=sale.channel_order_ref_raw,
        channel_order_ref=sale.channel_order_ref,
        provider_txn_id=sale.provider_txn_id,
        line_type="refund",
        amount_vnd=-10_000,
    )
    day = pay.initiated_at.tzinfo
    refund = Refund(
        refund_id=RefundId("X-REFUND"),
        payment_id=pay.payment_id,
        order_id=OrderId(INSIDE),
        merchant_id=pay.merchant_id,
        provider_refund_id="X-PROVIDER-REFUND",
        requested_at=datetime(2026, 12, 1, 12, tzinfo=day),
        completed_at=datetime(2026, 12, 1, 13, tzinfo=day),
        status="completed",
        amount_vnd=10_000,
        reason_code="CUSTOMER_RETURN",
    )
    return replace(
        scope,
        settlement_lines=(*scope.settlement_lines, line),
        refunds=(*scope.refunds, refund),
    )


def test_ac3_a_cause_pending_shortfall_inside_the_window_gets_the_review_and_no_wait() -> None:
    scope = cause_pending_shortfall_inside_window()
    a = assessment_in(scope, INSIDE)
    # preconditions: no catalogue cause, DELAY, no finding
    assert a.primary == "CAUSE_PENDING"
    assert a.difference_type.value == "DELAY"
    assert a.findings == ()
    assert (a.entitlement_vnd, a.money_received_vnd) == (118_944, 108_944)

    plan = plan_in(scope, INSIDE)
    assert [c.kind for c in plan.components] == [Action.INTERNAL_REVIEW]
    assert plan.waiting is None  # a cause-pending shortfall is never in transit (3.6)
    assert plan.needs_person is True
    assert plan.determination_subject == INSIDE  # the order id: no finding
    assert plan.finding_ids == ()
    assert plan.owner_team == "merchant_finance"
    assert plan.policy.cause_code == "CAUSE_PENDING"


# --- the other orders of the mini data set are not waiting ---------------------------------------


@pytest.mark.parametrize(
    "order_id", ["ORD-0033", "ORD-0043", "ORD-0014", "ORD-0013", "ORD-0010", "ORD-0008"]
)
def test_ac3_an_order_outside_its_window_is_never_a_wait(order_id: str) -> None:
    decision = decide_mini(order_id)
    assert isinstance(decision, ProposalPlan)
    assert decision.waiting is None


def test_ac3_the_decision_for_a_run_that_does_not_hold_the_order_is_refused() -> None:
    run = run_merchant(scope_of("ORD-0028"), DEFAULT_PARAMS)
    with pytest.raises(PolicyError):
        decide(run, OrderId("ORD-NOT-IN-THE-RUN"), DEFAULT_PARAMS)


# --- rows with something to chase, inside the window ---------------------------------------------

CHASING_KINDS = {
    Action.CLAIM,
    Action.PROVIDE_DOCUMENTS,
    Action.DISPUTE_CHARGEBACK,
    Action.COLLECT_FROM_CUSTOMER,
}


def decide_as_if_inside_the_window(order_id: str) -> ProposalPlan:
    """The decision for a mini order whose assessment says money is still due inside the window."""
    run = mini_merchant_run(order_id)
    key = OrderId(order_id)
    inside = replace(run.assessments[key], difference_type=DifferenceType.DELAY)
    decision = decide(
        replace(run, assessments={**run.assessments, key: inside}), key, DEFAULT_PARAMS
    )
    assert isinstance(decision, ProposalPlan), type(decision).__name__
    return decision


@pytest.mark.parametrize(
    (
        "order_id",
        "cause",
        "outside_components",
        "outside_allowed",
        "outside_required",
        "inside_components",
        "inside_allowed",
        "inside_required",
    ),
    [
        # a chargeback: its row (4.7) plans the dispute and the book entry, allows both and
        # requires both; inside the window only the book entry is left
        (
            "ORD-0046",
            "CHARGEBACK",
            [Action.DISPUTE_CHARGEBACK, Action.BOOK_CORRECTION],
            {Action.DISPUTE_CHARGEBACK, Action.BOOK_CORRECTION},
            {Action.DISPUTE_CHARGEBACK, Action.BOOK_CORRECTION},
            [Action.BOOK_CORRECTION],
            {Action.BOOK_CORRECTION},
            {Action.BOOK_CORRECTION},
        ),
        # the system says paid and there is no money: the row plans the review, allows the
        # collection from the customer and the book entry, requires the review; the collection
        # goes while the money is still due
        (
            "ORD-0041",
            "FALSE_PAYMENT_SUCCESS",
            [Action.INTERNAL_REVIEW],
            {Action.INTERNAL_REVIEW, Action.COLLECT_FROM_CUSTOMER, Action.BOOK_CORRECTION},
            {Action.INTERNAL_REVIEW},
            [Action.INTERNAL_REVIEW],
            {Action.INTERNAL_REVIEW, Action.BOOK_CORRECTION},
            {Action.INTERNAL_REVIEW},
        ),
    ],
)
def test_ac3_nothing_that_chases_money_is_planned_or_allowed_inside_the_window_on_a_row_that_has_it(
    order_id: str,
    cause: str,
    outside_components: list[Action],
    outside_allowed: set[Action],
    outside_required: set[Action],
    inside_components: list[Action],
    inside_allowed: set[Action],
    inside_required: set[Action],
) -> None:
    # outside the window the row is untouched
    outside = decide_mini(order_id)
    assert isinstance(outside, ProposalPlan)
    assert outside.cause_code == cause
    assert outside.waiting is None
    assert [c.kind for c in outside.components] == outside_components
    assert set(outside.policy.allowed) == outside_allowed
    assert set(outside.policy.required) == outside_required
    assert CHASING_KINDS & outside_allowed  # the row has a chasing kind to take away

    inside = decide_as_if_inside_the_window(order_id)
    assert inside.cause_code == cause
    assert [c.kind for c in inside.components] == inside_components
    assert not CHASING_KINDS & {c.kind for c in inside.components}
    assert set(inside.policy.allowed) == inside_allowed
    assert set(inside.policy.required) == inside_required
    assert not CHASING_KINDS & set(inside.policy.allowed)
    assert not CHASING_KINDS & set(inside.policy.required)
    assert not CHASING_KINDS & set(inside.policy.one_of)
    assert set(inside.policy.never) >= CHASING_KINDS
    assert inside.policy.wait_only is False
