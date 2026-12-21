"""Every order of the mini data set gets the decision worked out by hand from the data set's README
(`tests/fixtures/mini/README.md`), the policy table (design 4.7) and the action policy's rules: the
kind of decision, the components, the recipient, the amounts, the approvals and the owner. The
orders with two findings (ORD-0017, ORD-0050) name the other finding and go to a person."""

from dataclasses import dataclass, replace

import pytest

from mra.core.policy import (
    Action,
    Determination,
    NoAction,
    PolicyError,
    ProposalPlan,
    Wait,
)
from mra.core.records import OrderId
from tests.core.causes_support import BY_ORDER, scope_of
from tests.core.policy_support import (
    assessment_in,
    assessment_of,
    decide_in,
    decide_mini,
    evidence_ids,
    plan_of,
)
from tests.core.test_ac_policy_table import EXPECTED

Part = tuple[str, str, str | None, int, bool]  # kind, recipient kind, recipient ref, amount, books

CLAIM, REFUND, BOOK = "CLAIM", "REFUND_CUSTOMER", "BOOK_CORRECTION"
REVIEW, COLLECT, DOCS = "INTERNAL_REVIEW", "COLLECT_FROM_CUSTOMER", "PROVIDE_DOCUMENTS"
BANK_CREDIT, DISPUTE = "APPLY_BANK_CREDIT", "DISPUTE_CHARGEBACK"


@dataclass(frozen=True)
class Want:
    cause: str
    parts: tuple[Part, ...]
    approvals: int
    rule: str
    owner: str


def books(amount: int) -> Part:
    return (BOOK, "INTERNAL", None, amount, True)


def one(cause: str, part: Part, approvals: int, owner: str) -> Want:
    rule = "SINGLE_APPROVAL" if approvals == 1 else "CHANGES_BOOKS"
    return Want(cause, (part,), approvals, rule, owner)


# the arithmetic of each order is in the README of the mini data set; the amounts of a book entry
# are the sum of its debits (design 4.2)
WANT: dict[str, Want] = {
    # two captures of 300,000: 600,000 captured above the payable 300,000 is owed back
    "ORD-0008": Want(
        "DUPLICATE_CAPTURE",
        ((REFUND, "CUSTOMER", None, 300_000, False), books(300_000)),
        2,
        "CHANGES_BOOKS",
        "payment_ops",
    ),
    "ORD-0009": one("STALE_FEE_SCHEDULE", books(1_600), 2, "merchant_finance"),
    "ORD-0010": one("FEE_NOT_ACCRUED", books(2_200), 2, "merchant_finance"),
    "ORD-0011": one("REFUND_NOT_SYNCED", books(120_000), 2, "merchant_finance"),
    # no clean shape: a refund on a delivered order; the exposure is 0
    "ORD-0012": one("CAUSE_PENDING", (REVIEW, "INTERNAL", None, 0, False), 1, "merchant_finance"),
    "ORD-0013": one(
        "PARTIAL_PAYMENT", (COLLECT, "CUSTOMER", None, 60_000, False), 1, "merchant_finance"
    ),
    "ORD-0014": one("PROVIDER_HOLD", (DOCS, "PROVIDER", "MOMO", 178_020, False), 1, "payment_ops"),
    "ORD-0016": one(
        "CANCEL_NOT_REFUNDED", (REFUND, "CUSTOMER", None, 150_000, False), 1, "merchant_finance"
    ),
    "ORD-0018": one("WITHHOLDING_NOT_ACCRUED", books(3_000), 2, "merchant_finance"),
    "ORD-0019": one(
        "PAYOUT_NETTING", (CLAIM, "MARKETPLACE", "SHOPEE", 15_000, False), 1, "marketplace_ops"
    ),
    "ORD-0024": one("CASH_DRAWER_SHORT", (REVIEW, "INTERNAL", None, 30_000, False), 1, "store_ops"),
    "ORD-0032": one(
        "SETTLEMENT_LATE", (CLAIM, "PROVIDER", "VNPAY", 99_120, False), 1, "payment_ops"
    ),
    "ORD-0033": one(
        "SETTLEMENT_LATE", (CLAIM, "PROVIDER", "VNPAY", 356_832, False), 1, "payment_ops"
    ),
    "ORD-0038": one("FEE_OVERCHARGE", (CLAIM, "PROVIDER", "VNPAY", 5_000, False), 1, "payment_ops"),
    "ORD-0039": one(
        "SHIPPING_OMITTED", (CLAIM, "PROVIDER", "VNPAY", 30_000, False), 1, "payment_ops"
    ),
    "ORD-0040": one("COMMISSION_NOT_ACCRUED", books(47_500), 2, "merchant_finance"),
    "ORD-0041": one(
        "FALSE_PAYMENT_SUCCESS", (REVIEW, "INTERNAL", None, 130_000, False), 1, "payment_ops"
    ),
    "ORD-0042": one(
        "FALSE_PAYMENT_SUCCESS", (REVIEW, "INTERNAL", None, 90_000, False), 1, "payment_ops"
    ),
    "ORD-0043": one(
        "COD_NOT_REMITTED", (CLAIM, "CARRIER", "JNT", 383_000, False), 1, "carrier_ops"
    ),
    "ORD-0046": Want(
        "CHARGEBACK",
        ((DISPUTE, "PROVIDER", "ONEPAY", 350_000, False), books(350_000)),
        2,
        "CHANGES_BOOKS",
        "payment_ops",
    ),
    "ORD-0048": one("FEE_OVERCHARGE", (CLAIM, "PROVIDER", "ONEPAY", 980, False), 1, "payment_ops"),
    "ORD-0049": one("PLATFORM_SUBSIDY_MISSING", books(40_000), 2, "merchant_finance"),
    "ORD-0051": one(
        "TRANSFER_UNMATCHED", (BANK_CREDIT, "INTERNAL", None, 200_000, True), 2, "bank_recon"
    ),
    # no catalogue cause: an internal review, the exposure as the amount
    "ORD-0052": one(
        "CAUSE_PENDING", (REVIEW, "INTERNAL", None, 150_000, False), 1, "merchant_finance"
    ),
    "ORD-0053": one(
        "CAUSE_PENDING", (REVIEW, "INTERNAL", None, 175_000, False), 1, "merchant_finance"
    ),
    # the mis-linked pair before an answer: the review alone, the finding's one payable
    "ORD-0036": one(
        "ORDER_MAPPING_ERROR", (REVIEW, "INTERNAL", None, 150_000, False), 1, "payment_ops"
    ),
    "ORD-0037": one(
        "ORDER_MAPPING_ERROR", (REVIEW, "INTERNAL", None, 150_000, False), 1, "payment_ops"
    ),
}
# two findings: the primary decides; the other is named; the order goes to a person
TWO_FINDINGS = ("ORD-0017", "ORD-0050")
MATCHED = sorted(o for o, e in BY_ORDER.items() if e.primary == "NONE")
WAITING = sorted(o for o, e in BY_ORDER.items() if e.primary == "IN_TRANSIT")


def parts_of(plan: ProposalPlan) -> tuple[Part, ...]:
    return tuple(
        (str(c.kind), str(c.recipient_kind), c.recipient_ref, c.amount_vnd, c.changes_books)
        for c in plan.components
    )


def test_ac13_every_mini_order_is_covered_by_a_decision_below() -> None:
    covered = set(WANT) | set(TWO_FINDINGS) | set(MATCHED) | set(WAITING)
    assert covered == set(BY_ORDER)
    assert len(BY_ORDER) == 55


@pytest.mark.parametrize("order_id", sorted(WANT))
def test_ac13_the_plan_of_each_exception(order_id: str) -> None:
    want = WANT[order_id]
    plan = plan_of(order_id)
    assert plan.order_id == order_id
    assert plan.cause_code == want.cause
    assert parts_of(plan) == want.parts
    assert plan.approval.approvals_required == want.approvals
    assert plan.approval.rule == want.rule
    assert plan.owner_team == want.owner
    assert all(c.owner_team == want.owner for c in plan.components)
    lead = plan.components[0]
    assert (plan.recipient_kind, plan.recipient_ref) == (lead.recipient_kind, lead.recipient_ref)
    assert plan.action_amount_vnd == max(c.amount_vnd for c in plan.components)
    assert plan.changes_books is any(c.changes_books for c in plan.components)
    assert plan.waiting is None
    assert plan.uncovered == ()


@pytest.mark.parametrize("order_id", sorted(WANT))
def test_ac13_the_plan_rests_on_the_primary_finding(order_id: str) -> None:
    plan = plan_of(order_id)
    a = assessment_of(order_id)
    if a.findings:
        assert plan.finding_ids == (a.findings[0].finding_id,)
    else:
        assert plan.finding_ids == ()  # a cause-pending order has no finding
    if plan.cause_code != "ORDER_MAPPING_ERROR":
        assert plan.order_ids == (OrderId(order_id),)
    else:
        assert set(plan.order_ids) == {"ORD-0036", "ORD-0037"}


@pytest.mark.parametrize("order_id", sorted(WANT) + list(TWO_FINDINGS))
def test_ac13_an_order_is_sent_to_a_person_when_the_assessment_says_so_or_something_is_uncovered(
    order_id: str,
) -> None:
    plan = plan_of(order_id)
    a = assessment_of(order_id)
    sent = a.always_review or bool(plan.uncovered)
    assert plan.needs_person is sent
    if sent:
        # the primary finding's id, or the order id when the order has no finding
        assert plan.determination_subject == (a.findings[0].finding_id if a.findings else order_id)
    else:
        assert plan.determination_subject is None


@pytest.mark.parametrize("order_id", sorted(WANT) + list(TWO_FINDINGS))
def test_ac13_the_policy_is_the_row_of_the_cause_with_the_books_the_order_needs(
    order_id: str,
) -> None:
    plan = plan_of(order_id)
    row = EXPECTED[plan.cause_code]
    policy = plan.policy
    assert policy.cause_code == plan.cause_code
    assert set(policy.allowed) == row.allowed
    assert set(policy.never) == row.never
    assert set(policy.one_of) == row.one_of
    assert policy.wait_only is False
    if row.forbidden is not None:
        assert policy.customer_contact_forbidden is row.forbidden
    kinds = {c.kind for c in plan.components}
    assert kinds <= set(policy.allowed)
    assert set(policy.required) <= kinds | set(policy.one_of)
    assert row.required <= set(policy.required)
    # the order's own policy adds the book entry whenever its journal lines are not empty
    if Action.BOOK_CORRECTION in row.default:
        assert (Action.BOOK_CORRECTION in policy.required) is bool(plan.journal_lines)


@pytest.mark.parametrize("order_id", sorted(WANT) + list(TWO_FINDINGS))
def test_ac13_the_facts_of_each_plan(order_id: str) -> None:
    plan = plan_of(order_id)
    a = assessment_of(order_id)
    facts = plan.facts
    assert facts.cause_code == plan.cause_code
    assert facts.components == tuple(str(c.kind) for c in plan.components)
    assert facts.recipient == str(plan.recipient_kind)
    assert facts.references == evidence_ids(a)
    assert set(facts.amounts) <= {"exposure_vnd", "action_amount_vnd", "book_gap_vnd"}
    assert facts.amounts.get("action_amount_vnd", 0) == plan.action_amount_vnd
    assert set(facts.dates) <= {"recheck_date", "reference_deadline"}
    if plan.reference_dates:
        assert facts.dates["reference_deadline"] == plan.reference_dates[0].on
    if a.exposure_vnd is not None and a.exposure_vnd > 0:
        assert facts.amounts["exposure_vnd"] == a.exposure_vnd


# --- two findings ------------------------------------------------------------------------------


def test_ac13_a_duplicate_capture_on_a_cancelled_order_names_the_other_finding() -> None:
    a = assessment_of("ORD-0017")
    # precondition
    assert [f.code for f in a.findings] == ["DUPLICATE_CAPTURE", "CANCEL_NOT_REFUNDED"]
    plan = plan_of("ORD-0017")
    assert plan.cause_code == "DUPLICATE_CAPTURE"
    assert [(u.finding_id, u.code) for u in plan.uncovered] == [
        (a.findings[1].finding_id, "CANCEL_NOT_REFUNDED")
    ]
    assert plan.needs_person is True
    assert plan.determination_subject == a.findings[0].finding_id
    assert plan.finding_ids == (a.findings[0].finding_id,)
    # the row's default: the refund of the capture beyond the first (the cancellation is the other,
    # uncovered, finding) and the book entry (Dr 112 198,240 + Dr 642 1,760)
    assert parts_of(plan) == (
        (REFUND, "CUSTOMER", None, 200_000, False),
        (BOOK, "INTERNAL", None, 200_000, True),
    )
    assert plan.action_amount_vnd == 200_000
    assert plan.owner_team == "payment_ops"
    assert plan.approval.approvals_required == 2


def test_ac13_a_fee_overcharge_with_a_missing_subsidy_names_the_subsidy() -> None:
    a = assessment_of("ORD-0050")
    assert [f.code for f in a.findings] == ["FEE_OVERCHARGE", "PLATFORM_SUBSIDY_MISSING"]
    plan = plan_of("ORD-0050")
    assert [(u.finding_id, u.code) for u in plan.uncovered] == [
        (a.findings[1].finding_id, "PLATFORM_SUBSIDY_MISSING")
    ]
    assert plan.needs_person is True
    assert plan.determination_subject == a.findings[0].finding_id
    # the subsidy gets no component here; the fee was overcharged on an escrow payment, so the
    # marketplace holds the money (design 5.5): the claim goes to it, by the provider code
    assert parts_of(plan) == ((CLAIM, "MARKETPLACE", "SHOPEE", 3_000, False),)
    assert plan.owner_team == "payment_ops"
    assert plan.approval.approvals_required == 1


# Changed (F20 review): the other finding is named in words, not by its internal code.
OTHER_FINDING_NAME = {
    "ORD-0017": ("đơn đã hủy nhưng chưa hoàn tiền", "cancelled order not refunded"),
    "ORD-0050": ("trợ giá của sàn chưa ghi sổ", "platform subsidy not booked"),
}


@pytest.mark.parametrize("order_id", TWO_FINDINGS)
def test_ac13_an_order_with_two_findings_names_the_other_in_its_draft(order_id: str) -> None:
    plan = plan_of(order_id)
    vi, en = OTHER_FINDING_NAME[order_id]
    assert vi in plan.draft_vi and en in plan.draft_en
    for item in plan.uncovered:
        assert item.code not in plan.draft_vi + plan.draft_en


@pytest.mark.parametrize("order_id", TWO_FINDINGS)
def test_ac13_accept_rules_releases_a_plan_that_a_person_confirmed(order_id: str) -> None:
    before = plan_of(order_id)
    after = plan_of(order_id, determination=Determination.ACCEPT_RULES)
    assert before.needs_person is True
    assert after.needs_person is False
    assert after.components == before.components
    assert after.determination_subject == before.determination_subject


# --- orders no catalogue cause explains -----------------------------------------------------------


@pytest.mark.parametrize("order_id", ["ORD-0012", "ORD-0052", "ORD-0053"])
def test_ac13_a_cause_pending_order_goes_to_a_person_and_the_answer_releases_it(
    order_id: str,
) -> None:
    before = plan_of(order_id)
    assert before.cause_code == "CAUSE_PENDING"
    assert before.needs_person is True
    assert before.determination_subject == order_id
    assert before.finding_ids == ()
    assert before.policy.allowed == (Action.INTERNAL_REVIEW,)
    after = plan_of(order_id, determination=Determination.ACCEPT_RULES)
    assert after.needs_person is False
    assert after.components == before.components
    assert after.determination_subject == order_id


@pytest.mark.parametrize("order_id", ["ORD-0012", "ORD-0050", "ORD-0036"])
def test_ac13_a_deferred_order_gets_no_action(order_id: str) -> None:
    decision = decide_mini(order_id, determination=Determination.DEFER)
    assert isinstance(decision, NoAction)
    assert decision.reason.value == "DEFERRED"
    assert decision.order_id == order_id
    assert not hasattr(decision, "draft_vi")


# --- matched, waiting, not assessed ---------------------------------------------------------------


@pytest.mark.parametrize("order_id", MATCHED)
def test_ac13_a_matched_order_gets_no_action(order_id: str) -> None:
    decision = decide_mini(order_id)
    assert isinstance(decision, NoAction)
    assert decision.reason.value == "MATCHED"
    assert decision.order_id == order_id
    assert decision.cause_code == "NONE"
    assert not hasattr(decision, "facts")
    assert not hasattr(decision, "components")


@pytest.mark.parametrize("order_id", WAITING)
def test_ac13_an_order_inside_its_window_waits(order_id: str) -> None:
    decision = decide_mini(order_id)
    assert isinstance(decision, Wait)
    assert decision.cause_code == "IN_TRANSIT"


def test_ac13_an_order_that_is_not_assessed_gets_no_action() -> None:
    # a cash order with no drawer count is not assessed (design 3.6)
    scope = replace(scope_of("ORD-0025"), cash_days=())
    assert assessment_in(scope, "ORD-0025").primary == "NOT_ASSESSED"  # precondition
    decision = decide_in(scope, "ORD-0025")
    assert isinstance(decision, NoAction)
    assert decision.reason.value == "NOT_ASSESSED"
    assert decision.cause_code == "NOT_ASSESSED"
    assert not hasattr(decision, "facts")


def test_ac13_a_link_answer_on_a_matched_order_is_refused() -> None:
    for answer in (Determination.ACCEPT_GATEWAY_LINK, Determination.ACCEPT_OMS_LINK):
        with pytest.raises(PolicyError):
            decide_mini("ORD-0001", determination=answer)


@pytest.mark.parametrize("answer", [Determination.ACCEPT_RULES, Determination.DEFER])
def test_ac13_an_answer_on_a_plan_that_is_not_sent_to_a_person_is_refused(
    answer: Determination,
) -> None:
    a = assessment_of("ORD-0010")
    assert a.always_review is False and len(a.findings) == 1  # precondition
    with pytest.raises(PolicyError):
        decide_mini("ORD-0010", determination=answer)


@pytest.mark.parametrize("answer", [Determination.ACCEPT_RULES, Determination.DEFER])
def test_ac13_an_answer_on_a_matched_order_is_refused(answer: Determination) -> None:
    with pytest.raises(PolicyError):
        decide_mini("ORD-0001", determination=answer)


# --- a default book entry the books do not need is left out -------------------------------------


def test_ac13_a_book_entry_with_no_lines_is_left_out_of_a_duplicate_capture() -> None:
    scope = scope_of("ORD-0008")
    order = OrderId("ORD-0008")
    row = scope.receivables[order]
    # the books already carry both receipts (2 x 297,360) and both fees (2 x 2,640)
    scope = replace(
        scope,
        receivables={
            **scope.receivables,
            order: replace(row, bank_booked_vnd=594_720, fee_booked_vnd=5_280),
        },
    )
    a = assessment_in(scope, "ORD-0008")
    assert a.primary == "DUPLICATE_CAPTURE"  # precondition
    plan = decide_in(scope, "ORD-0008")
    assert isinstance(plan, ProposalPlan)
    assert parts_of(plan) == ((REFUND, "CUSTOMER", None, 300_000, False),)
    assert plan.journal_lines == ()
    assert plan.changes_books is False
    assert plan.approval.approvals_required == 1
    assert plan.approval.rule == "SINGLE_APPROVAL"
    assert plan.policy.required == (Action.REFUND_CUSTOMER,)
    assert Action.BOOK_CORRECTION in plan.policy.allowed
    # the draft says the books may need an entry
    assert "books" in plan.draft_en.lower() and "entry" in plan.draft_en.lower()


# --- the figures the stand-in is given ------------------------------------------------------------


def test_ac13_the_facts_carry_the_book_gap_only_when_the_assessment_has_one() -> None:
    assert plan_of("ORD-0010").facts.amounts["book_gap_vnd"] == 2_200
    assert assessment_of("ORD-0043").book_gap_vnd is None  # precondition
    assert "book_gap_vnd" not in plan_of("ORD-0043").facts.amounts


def test_ac13_the_exposure_in_the_facts_is_signed_and_zero_is_present() -> None:
    assert plan_of("ORD-0008").facts.amounts["exposure_vnd"] == -297_360  # held for a customer
    assert plan_of("ORD-0010").facts.amounts["exposure_vnd"] == 0  # books wrong, money right
    assert plan_of("ORD-0043").facts.amounts["exposure_vnd"] == 383_000
