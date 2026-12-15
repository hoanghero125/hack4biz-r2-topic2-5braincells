"""The mis-linked payment guard (design 3.5, 4.7): before a person answers, only an internal review
on both orders and nothing for a customer; after an answer, the link and the books, and contact with
the customer only for the order the answer confirms unpaid. An unapplied transfer never allows a
collection.

The mini pair: one payment of 150,000 (VietQR, fee 0) is linked by the order system to ORD-0036 and
named by the gateway reference as ORD-0037. The books carry the receipt on ORD-0036 (bank 150,000,
fee 0, nothing open) and nothing on ORD-0037 (open receivable 150,000, fee 0). The synthetic pair
(`O-K92` linked by the order system, `O-3QX` named by the gateway) has a fee booked: payable
100,000, fee 1,500, bank booked 98,500 on `O-K92`; fee 1,500 and open receivable 98,500 on
`O-3QX`."""

from collections.abc import Iterable

import pytest

from mra.core.policy import (
    Action,
    Determination,
    NoAction,
    PlannedComponent,
    PolicyError,
    Recipient,
)
from tests.core.policy_support import (
    assessment_in,
    assessment_of,
    decide_mini,
    line_tuples,
    plan_in,
    plan_of,
    synthetic_pair,
)

OMS_LINKED = "ORD-0036"  # the order system links the payment here
GATEWAY_NAMED = "ORD-0037"  # the gateway reference and the payout line name this order
GATEWAY = Determination.ACCEPT_GATEWAY_LINK
OMS = Determination.ACCEPT_OMS_LINK

NO_CUSTOMER = {Action.REFUND_CUSTOMER, Action.COLLECT_FROM_CUSTOMER}


def kinds(components: Iterable[PlannedComponent]) -> list[Action]:
    return [c.kind for c in components]


# --- before a determination ----------------------------------------------------------------------


@pytest.mark.parametrize("order_id", [OMS_LINKED, GATEWAY_NAMED])
def test_ac4_before_a_determination_the_plan_is_an_internal_review_only(order_id: str) -> None:
    plan = plan_of(order_id)
    assert plan.cause_code == "ORDER_MAPPING_ERROR"
    assert kinds(plan.components) == [Action.INTERNAL_REVIEW]
    only = plan.components[0]
    assert only.recipient_kind is Recipient.INTERNAL
    assert only.recipient_ref is None
    assert only.amount_vnd == 150_000  # the finding's one payable, the same from either order
    assert only.changes_books is False
    assert plan.recipient_kind is Recipient.INTERNAL
    assert plan.owner_team == "payment_ops"
    assert plan.needs_person is True
    assert plan.journal_lines == ()
    assert plan.reference_dates == ()
    assert plan.uncovered == ()


@pytest.mark.parametrize("order_id", [OMS_LINKED, GATEWAY_NAMED])
def test_ac4_before_a_determination_no_component_has_a_customer_recipient(order_id: str) -> None:
    plan = plan_of(order_id)
    assert all(c.recipient_kind is not Recipient.CUSTOMER for c in plan.components)
    assert not NO_CUSTOMER & set(plan.policy.allowed)
    assert not NO_CUSTOMER & {c.kind for c in plan.components}
    assert plan.policy.customer_contact_forbidden is True
    assert Action.COLLECT_FROM_CUSTOMER in plan.policy.never
    assert plan.policy.allowed == (Action.INTERNAL_REVIEW,)
    assert plan.policy.required == (Action.INTERNAL_REVIEW,)
    assert plan.policy.wait_only is False


def test_ac4_before_a_determination_both_orders_get_the_same_plan() -> None:
    a, b = plan_of(OMS_LINKED), plan_of(GATEWAY_NAMED)
    assert (a.order_id, b.order_id) == (OMS_LINKED, GATEWAY_NAMED)
    assert a.components == b.components
    assert a.finding_ids == b.finding_ids
    assert a.order_ids == b.order_ids
    assert a.determination_subject == b.determination_subject
    assert a.approval == b.approval
    assert a.policy == b.policy


def test_ac4_the_plan_rests_on_one_finding_spanning_both_orders() -> None:
    plan = plan_of(OMS_LINKED)
    finding = assessment_of(OMS_LINKED).findings[0]
    assert finding.code == "ORDER_MAPPING_ERROR"
    assert plan.finding_ids == (finding.finding_id,)
    assert set(plan.order_ids) == {OMS_LINKED, GATEWAY_NAMED}
    assert plan.determination_subject == finding.finding_id


def test_ac4_one_approval_for_a_review_below_the_threshold_with_no_book_change() -> None:
    plan = plan_of(OMS_LINKED)
    assert plan.action_amount_vnd == 150_000
    assert plan.changes_books is False
    assert plan.approval.approvals_required == 1
    assert plan.approval.rule == "SINGLE_APPROVAL"


# --- after the answer that the gateway reference holds -------------------------------------------


def test_ac4_after_the_gateway_answer_the_plan_corrects_the_link_and_the_books() -> None:
    # ORD-0036 (OMS-linked) is the order confirmed unpaid; ORD-0037 holds the payment.
    # Lines: Dr 131 [U] 150,000 (fee 0 + bank 150,000 booked on U); no fee line (fee 0);
    # Cr 131 [G] 150,000 (bank booked on U).
    for order_id in (OMS_LINKED, GATEWAY_NAMED):
        plan = plan_of(order_id, determination=GATEWAY)
        assert kinds(plan.components) == [Action.LINK_CORRECTION, Action.BOOK_CORRECTION]
        assert [c.amount_vnd for c in plan.components] == [150_000, 150_000]
        assert all(c.recipient_kind is Recipient.INTERNAL for c in plan.components)
        assert [c.changes_books for c in plan.components] == [True, True]
        assert line_tuples(plan.journal_lines) == [
            (OMS_LINKED, "131", 150_000, 0),
            (GATEWAY_NAMED, "131", 0, 150_000),
        ]
        assert plan.action_amount_vnd == 150_000
        assert plan.approval.approvals_required == 2
        assert plan.approval.rule == "CHANGES_BOOKS"
        assert plan.needs_person is False
        assert plan.cause_code == "ORDER_MAPPING_ERROR"


def test_ac4_after_the_gateway_answer_collection_is_allowed_on_the_unpaid_order_only() -> None:
    unpaid = plan_of(OMS_LINKED, determination=GATEWAY).policy
    other = plan_of(GATEWAY_NAMED, determination=GATEWAY).policy
    assert Action.COLLECT_FROM_CUSTOMER in unpaid.allowed
    assert Action.COLLECT_FROM_CUSTOMER not in unpaid.never
    assert Action.COLLECT_FROM_CUSTOMER not in other.allowed
    assert Action.COLLECT_FROM_CUSTOMER in other.never
    assert other.customer_contact_forbidden is True
    assert {Action.LINK_CORRECTION, Action.BOOK_CORRECTION} <= set(unpaid.allowed)
    assert {Action.LINK_CORRECTION, Action.BOOK_CORRECTION} <= set(other.allowed)
    assert set(unpaid.required) == {Action.LINK_CORRECTION, Action.BOOK_CORRECTION}


def test_ac4_after_the_gateway_answer_both_orders_get_the_same_plan() -> None:
    a = plan_of(OMS_LINKED, determination=GATEWAY)
    b = plan_of(GATEWAY_NAMED, determination=GATEWAY)
    assert a.components == b.components
    assert a.finding_ids == b.finding_ids
    assert a.order_ids == b.order_ids
    assert a.journal_lines == b.journal_lines
    assert a.approval == b.approval
    assert a.determination_subject == b.determination_subject


# --- after the answer that the order system's link holds -----------------------------------------


def test_ac4_after_the_oms_answer_the_plan_has_no_book_entry_when_no_fee_is_booked() -> None:
    # ORD-0037 is the unpaid order and carries no booked fee: no Dr 131 / Cr 642, so the plan is
    # the link correction alone
    for order_id in (OMS_LINKED, GATEWAY_NAMED):
        plan = plan_of(order_id, determination=OMS)
        assert kinds(plan.components) == [Action.LINK_CORRECTION]
        assert plan.components[0].amount_vnd == 150_000  # the payable
        assert plan.journal_lines == ()
        assert plan.action_amount_vnd == 150_000
        assert plan.changes_books is True  # a link correction changes the books
        assert plan.approval.approvals_required == 2
        assert plan.approval.rule == "CHANGES_BOOKS"
        assert plan.needs_person is False


def test_ac4_after_the_oms_answer_collection_is_allowed_on_the_other_order_only() -> None:
    unpaid = plan_of(GATEWAY_NAMED, determination=OMS).policy
    other = plan_of(OMS_LINKED, determination=OMS).policy
    assert Action.COLLECT_FROM_CUSTOMER in unpaid.allowed
    assert Action.COLLECT_FROM_CUSTOMER not in unpaid.never
    assert Action.COLLECT_FROM_CUSTOMER not in other.allowed
    assert Action.COLLECT_FROM_CUSTOMER in other.never
    assert other.customer_contact_forbidden is True
    # no journal lines: the book entry is not required
    assert set(unpaid.required) == {Action.LINK_CORRECTION}


def test_ac4_the_rules_only_plan_does_not_add_the_customer_contact() -> None:
    for answer in (GATEWAY, OMS):
        for order_id in (OMS_LINKED, GATEWAY_NAMED):
            plan = plan_of(order_id, determination=answer)
            assert not NO_CUSTOMER & {c.kind for c in plan.components}
            assert all(c.recipient_kind is not Recipient.CUSTOMER for c in plan.components)


def test_ac4_the_subject_is_the_same_before_and_after_an_answer() -> None:
    before = plan_of(OMS_LINKED).determination_subject
    assert before is not None
    for answer in (GATEWAY, OMS):
        for order_id in (OMS_LINKED, GATEWAY_NAMED):
            assert plan_of(order_id, determination=answer).determination_subject == before


# --- a fee booked: the lines of both answers on the synthetic pair -------------------------------


def test_ac4_the_gateway_answer_on_a_pair_with_a_booked_fee() -> None:
    scope, oms, gateway = synthetic_pair()
    assert assessment_in(scope, oms).primary == "ORDER_MAPPING_ERROR"
    for order_id in (oms, gateway):
        plan = plan_in(scope, order_id, determination=GATEWAY)
        assert kinds(plan.components) == [Action.LINK_CORRECTION, Action.BOOK_CORRECTION]
        assert [c.amount_vnd for c in plan.components] == [100_000, 100_000]
        # Dr 131[U] 1,500 + 98,500; Cr 642[U] 1,500 (the fee booked on U);
        # Cr 131[G] 98,500 (the bank receipt booked on U)
        assert line_tuples(plan.journal_lines) == [
            (gateway, "131", 0, 98_500),
            (oms, "131", 100_000, 0),
            (oms, "642", 0, 1_500),
        ]
        assert plan.action_amount_vnd == 100_000
        assert plan.approval.approvals_required == 2


def test_ac4_the_oms_answer_on_a_pair_with_a_booked_fee() -> None:
    scope, oms, gateway = synthetic_pair()
    for order_id in (oms, gateway):
        plan = plan_in(scope, order_id, determination=OMS)
        assert kinds(plan.components) == [Action.LINK_CORRECTION, Action.BOOK_CORRECTION]
        # the amounts: the payable for the link, the sum of the debits for the book entry
        assert [c.amount_vnd for c in plan.components] == [100_000, 1_500]
        # Dr 131[G] and Cr 642[G] for the fee booked on G; U's books are unchanged
        assert line_tuples(plan.journal_lines) == [
            (gateway, "131", 1_500, 0),
            (gateway, "642", 0, 1_500),
        ]
        assert plan.action_amount_vnd == 100_000  # the largest within the finding
        assert plan.approval.rule == "CHANGES_BOOKS"
        assert set(plan.policy.required) == {Action.LINK_CORRECTION, Action.BOOK_CORRECTION}


def test_ac4_collection_follows_the_confirmed_order_on_the_synthetic_pair() -> None:
    scope, oms, gateway = synthetic_pair()
    gw_answer = {o: plan_in(scope, o, determination=GATEWAY).policy for o in (oms, gateway)}
    oms_answer = {o: plan_in(scope, o, determination=OMS).policy for o in (oms, gateway)}
    assert Action.COLLECT_FROM_CUSTOMER in gw_answer[oms].allowed
    assert Action.COLLECT_FROM_CUSTOMER in gw_answer[gateway].never
    assert Action.COLLECT_FROM_CUSTOMER in oms_answer[gateway].allowed
    assert Action.COLLECT_FROM_CUSTOMER in oms_answer[oms].never


# --- DEFER and the answers that do not apply -----------------------------------------------------


@pytest.mark.parametrize("order_id", [OMS_LINKED, GATEWAY_NAMED])
def test_ac4_a_deferred_pair_gets_no_action(order_id: str) -> None:
    decision = decide_mini(order_id, determination=Determination.DEFER)
    assert isinstance(decision, NoAction)
    assert decision.reason.value == "DEFERRED"
    assert decision.cause_code == "ORDER_MAPPING_ERROR"
    assert decision.order_id == order_id


def test_ac4_accept_rules_does_not_apply_to_a_pair() -> None:
    for order_id in (OMS_LINKED, GATEWAY_NAMED):
        with pytest.raises(PolicyError):
            decide_mini(order_id, determination=Determination.ACCEPT_RULES)


@pytest.mark.parametrize("answer", [GATEWAY, OMS])
def test_ac4_a_link_answer_on_an_order_with_no_link_conflict_is_refused(
    answer: Determination,
) -> None:
    for order_id in ("ORD-0010", "ORD-0012", "ORD-0043", "ORD-0001"):
        with pytest.raises(PolicyError):
            decide_mini(order_id, determination=answer)


def test_ac4_an_answer_on_an_order_that_is_not_sent_to_a_person_is_refused() -> None:
    assessment = assessment_of("ORD-0010")
    assert assessment.always_review is False
    assert len(assessment.findings) == 1
    with pytest.raises(PolicyError):
        decide_mini("ORD-0010", determination=Determination.ACCEPT_RULES)


# --- an unapplied transfer -----------------------------------------------------------------------


def test_ac4_an_unapplied_transfer_never_allows_a_collection_or_a_customer_component() -> None:
    plan = plan_of("ORD-0051")
    assert plan.cause_code == "TRANSFER_UNMATCHED"
    assert kinds(plan.components) == [Action.APPLY_BANK_CREDIT]
    assert plan.components[0].recipient_kind is Recipient.INTERNAL
    assert plan.policy.customer_contact_forbidden is True
    assert Action.COLLECT_FROM_CUSTOMER in plan.policy.never
    assert Action.COLLECT_FROM_CUSTOMER not in plan.policy.allowed
    assert not NO_CUSTOMER & set(plan.policy.allowed)
    assert all(c.recipient_kind is not Recipient.CUSTOMER for c in plan.components)


def test_ac4_a_link_answer_on_an_unapplied_transfer_is_refused() -> None:
    for answer in (GATEWAY, OMS):
        with pytest.raises(PolicyError):
            decide_mini("ORD-0051", determination=answer)


def test_ac4_every_mini_order_whose_row_forbids_contact_has_no_customer_component() -> None:
    # the unapplied transfer, and the three orders no catalogue cause explains
    for order_id in ("ORD-0051", "ORD-0012", "ORD-0052", "ORD-0053"):
        plan = plan_of(order_id)
        assert plan.policy.customer_contact_forbidden is True
        assert Action.COLLECT_FROM_CUSTOMER in plan.policy.never
        assert all(c.recipient_kind is not Recipient.CUSTOMER for c in plan.components)
