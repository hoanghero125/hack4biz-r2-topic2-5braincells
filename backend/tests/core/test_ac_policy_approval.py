"""The number of approvals (design 5.2): two when the action amount is above
1.000.000 ₫ or any component changes the books, otherwise one; the amount of each kind of
component; the sum for a bundle; the threshold is a parameter."""

from dataclasses import replace

import pytest

from mra.core.params import DEFAULT_PARAMS, RuleParams
from mra.core.policy import (
    Action,
    ApprovalRule,
    Determination,
    PolicyError,
    approval_requirement,
    bundle_amount,
    format_vnd,
)
from tests.core.policy_support import plan_of, vnd_en, vnd_vi

P = DEFAULT_PARAMS


def with_threshold(value: int) -> RuleParams:
    return replace(
        P, second_approver_threshold_vnd=replace(P.second_approver_threshold_vnd, value=value)
    )


# --- the rule ------------------------------------------------------------------------------------


def test_ac5_the_threshold_is_one_million_with_its_kind_and_source() -> None:
    param = P.second_approver_threshold_vnd
    assert param.value == 1_000_000
    assert param.kind.value == "Binding"
    assert param.source


@pytest.mark.parametrize(
    ("amount", "changes_books", "approvals", "rule"),
    [
        (0, False, 1, "SINGLE_APPROVAL"),
        (1, False, 1, "SINGLE_APPROVAL"),
        (418_460, False, 1, "SINGLE_APPROVAL"),
        (999_999, False, 1, "SINGLE_APPROVAL"),
        (1_000_000, False, 1, "SINGLE_APPROVAL"),  # exactly the threshold is one
        (1_000_001, False, 2, "AMOUNT_ABOVE_THRESHOLD"),  # one dong above is two
        (50_000_000, False, 2, "AMOUNT_ABOVE_THRESHOLD"),
        (0, True, 2, "CHANGES_BOOKS"),
        (1, True, 2, "CHANGES_BOOKS"),
        (931_000, True, 2, "CHANGES_BOOKS"),
        (1_000_000, True, 2, "CHANGES_BOOKS"),
        # both conditions: the rule shown is the books (design 8.4, situation 2)
        (1_000_001, True, 2, "CHANGES_BOOKS"),
        (50_000_000, True, 2, "CHANGES_BOOKS"),
    ],
)
def test_ac5_the_number_of_approvals_and_the_rule(
    amount: int, changes_books: bool, approvals: int, rule: str
) -> None:
    got = approval_requirement(amount, changes_books, P)
    assert got.approvals_required == approvals
    assert got.rule == rule
    assert got.rule is ApprovalRule(rule)


def test_ac5_the_texts_are_in_both_languages_and_differ_per_rule() -> None:
    texts = {
        "SINGLE_APPROVAL": approval_requirement(1_000_000, False, P),
        "AMOUNT_ABOVE_THRESHOLD": approval_requirement(1_000_001, False, P),
        "CHANGES_BOOKS": approval_requirement(1, True, P),
    }
    for got in texts.values():
        assert got.text_vi.strip() and got.text_en.strip()
        assert got.text_vi != got.text_en
    assert len({t.text_vi for t in texts.values()}) == 3
    assert len({t.text_en for t in texts.values()}) == 3


def test_ac5_the_text_of_the_single_approval_gives_both_reasons_with_the_threshold() -> None:
    got = approval_requirement(418_460, False, P)
    assert vnd_vi(1_000_000) in got.text_vi and "sổ sách không thay đổi" in got.text_vi
    assert vnd_en(1_000_000) in got.text_en and "the books do not change" in got.text_en
    assert vnd_vi(500) in approval_requirement(400, False, with_threshold(500)).text_vi


def test_ac5_the_text_of_the_threshold_rule_shows_the_threshold_from_the_parameter() -> None:
    got = approval_requirement(1_000_001, False, P)
    assert vnd_vi(1_000_000) in got.text_vi
    assert vnd_en(1_000_000) in got.text_en
    moved = approval_requirement(600, False, with_threshold(500))
    assert vnd_vi(500) in moved.text_vi
    assert vnd_en(500) in moved.text_en


def test_ac5_changing_the_parameter_moves_the_boundary() -> None:
    p = with_threshold(500)
    assert approval_requirement(500, False, p).approvals_required == 1
    assert approval_requirement(501, False, p).approvals_required == 2
    assert approval_requirement(501, False, p).rule == "AMOUNT_ABOVE_THRESHOLD"
    # the default boundary no longer applies
    assert approval_requirement(1_000_000, False, p).approvals_required == 2
    # and a high one lets a large amount stay with one approver
    high = with_threshold(5_000_000)
    assert approval_requirement(5_000_000, False, high).approvals_required == 1
    assert approval_requirement(5_000_001, False, high).approvals_required == 2


# --- the sum for a bundle ------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("amounts", "total"),
    [
        ([[7]], 7),
        ([[100, 100]], 100),  # a refund and the entry that records it: the same money, once
        ([[5, 9]], 9),  # the largest within a finding
        ([[5, 9], [3]], 12),  # added across findings
        ([[5, 9], [3, 4], [10]], 9 + 4 + 10),
        ([[931_000, 931_000]], 931_000),
        ([[500_000], [500_000]], 1_000_000),
        ([[500_000], [500_001]], 1_000_001),
        ([[0, 0]], 0),
        ([], 0),  # no finding: nothing to approve
        ([[]], 0),  # a finding with no amount counts 0
        ([[], [7]], 7),
    ],
)
def test_ac5_the_amount_of_a_bundle_is_the_largest_within_a_finding_added_across(
    amounts: list[list[int]], total: int
) -> None:
    assert bundle_amount(amounts) == total


def test_ac5_a_bundle_of_two_findings_at_the_boundary_without_a_book_change() -> None:
    exactly = bundle_amount([[500_000], [500_000]])
    over = bundle_amount([[500_000], [500_001]])
    assert approval_requirement(exactly, False, P).approvals_required == 1
    assert approval_requirement(over, False, P).approvals_required == 2
    assert approval_requirement(over, False, P).rule == "AMOUNT_ABOVE_THRESHOLD"


# --- the formats the texts use -------------------------------------------------------------------


@pytest.mark.parametrize(
    ("amount", "vi", "en"),
    [
        (418_460, "418.460 ₫", "418.460 ₫"),
        (1_000_000, "1.000.000 ₫", "1.000.000 ₫"),
        (1_918_000, "1.918.000 ₫", "1.918.000 ₫"),
        (999, "999 ₫", "999 ₫"),
        (6_712, "6.712 ₫", "6.712 ₫"),
        (0, "0 ₫", "0 ₫"),
    ],
)
def test_ac5_whole_vnd_with_separators_in_both_languages(amount: int, vi: str, en: str) -> None:
    assert format_vnd(amount, "vi") == vi
    assert format_vnd(amount, "en") == en


@pytest.mark.parametrize(
    ("amount", "vi", "en"),
    [(-1_500, "-1.500 ₫", "-1.500 ₫"), (-418_460, "-418.460 ₫", "-418.460 ₫")],
)
def test_ac5_a_negative_amount_keeps_the_sign_before_the_digits(
    amount: int, vi: str, en: str
) -> None:
    assert format_vnd(amount, "vi") == vi
    assert format_vnd(amount, "en") == en


def test_ac5_an_unknown_language_is_refused() -> None:
    for language in ("fr", "", "VI", "vi-VN"):  # the languages are "vi" and "en", exactly
        with pytest.raises(PolicyError):
            format_vnd(1_000, language)


# --- the amount of each kind of component (design 5.2) -------------------------------------------


@pytest.mark.parametrize(
    ("order_id", "kind", "amount"),
    [
        # the exposure as a positive figure
        ("ORD-0043", Action.CLAIM, 383_000),
        ("ORD-0046", Action.DISPUTE_CHARGEBACK, 350_000),
        ("ORD-0014", Action.PROVIDE_DOCUMENTS, 178_020),
        ("ORD-0013", Action.COLLECT_FROM_CUSTOMER, 60_000),
        ("ORD-0041", Action.INTERNAL_REVIEW, 130_000),
        # a pair's one payable, from either order
        ("ORD-0036", Action.INTERNAL_REVIEW, 150_000),
        ("ORD-0037", Action.INTERNAL_REVIEW, 150_000),
        # the customer's money owed back on a cancelled order: 150,000 captured, none refunded
        ("ORD-0016", Action.REFUND_CUSTOMER, 150_000),
        # a standing order captured twice: 600,000 captured above the payable of 300,000
        ("ORD-0008", Action.REFUND_CUSTOMER, 300_000),
        # the sum of the debits of the lines
        ("ORD-0011", Action.BOOK_CORRECTION, 120_000),  # Dr 511 120,000
        ("ORD-0009", Action.BOOK_CORRECTION, 1_600),  # Dr 642 1,600
        ("ORD-0046", Action.BOOK_CORRECTION, 350_000),  # Dr 138 250,000 + Dr 642 100,000
        ("ORD-0051", Action.APPLY_BANK_CREDIT, 200_000),  # Dr 112 200,000
    ],
)
def test_ac5_the_amount_of_each_kind_of_component(order_id: str, kind: Action, amount: int) -> None:
    plan = plan_of(order_id)
    mine = [c for c in plan.components if c.kind is kind]
    assert len(mine) == 1
    assert mine[0].amount_vnd == amount


def test_ac5_a_link_correction_is_the_payable() -> None:
    plan = plan_of("ORD-0036", determination=Determination.ACCEPT_GATEWAY_LINK)
    link = next(c for c in plan.components if c.kind is Action.LINK_CORRECTION)
    assert link.amount_vnd == 150_000


@pytest.mark.parametrize(
    "order_id",
    [
        "ORD-0043",
        "ORD-0046",
        "ORD-0014",
        "ORD-0013",
        "ORD-0041",
        "ORD-0016",
        "ORD-0008",
        "ORD-0011",
        "ORD-0051",
        "ORD-0036",
        "ORD-0010",
        "ORD-0050",
    ],
)
def test_ac5_a_component_changes_the_books_exactly_when_its_kind_does(order_id: str) -> None:
    books = {Action.BOOK_CORRECTION, Action.LINK_CORRECTION, Action.APPLY_BANK_CREDIT}
    plan = plan_of(order_id)
    for c in plan.components:
        assert c.changes_books is (c.kind in books)
    assert plan.changes_books is any(c.changes_books for c in plan.components)


@pytest.mark.parametrize(
    "order_id",
    [
        "ORD-0043",
        "ORD-0046",
        "ORD-0014",
        "ORD-0013",
        "ORD-0041",
        "ORD-0016",
        "ORD-0008",
        "ORD-0011",
        "ORD-0051",
        "ORD-0036",
        "ORD-0010",
        "ORD-0050",
        "ORD-0017",
        "ORD-0012",
    ],
)
def test_ac5_the_plan_amount_is_the_largest_component_and_its_approval_follows_the_rule(
    order_id: str,
) -> None:
    plan = plan_of(order_id)
    largest = bundle_amount([[c.amount_vnd for c in plan.components]])
    assert plan.action_amount_vnd == largest == max(c.amount_vnd for c in plan.components)
    refund = any(c.kind is Action.REFUND_CUSTOMER for c in plan.components)
    expected = approval_requirement(largest, plan.changes_books, P, refund=refund)
    assert plan.approval == expected


def test_ac5_a_small_refund_does_not_say_the_books_do_not_change() -> None:
    # ORD-0016: a cancelled order whose money is paid back
    got = plan_of("ORD-0016").approval
    assert (got.approvals_required, got.rule) == (1, "SINGLE_APPROVAL")
    assert got.text_vi == (
        f"Số tiền hoàn không vượt {vnd_vi(1_000_000)}, nên cần một người phê duyệt. "
        "Bút toán điều chỉnh sổ sách, nếu có, cần thêm người phê duyệt thứ hai."
    )
    assert got.text_en == (
        f"The refund is not above {vnd_vi(1_000_000)}, so one approver. "
        "A correction of the books, if needed, takes a second approver."
    )
    moved = plan_of("ORD-0016", p=with_threshold(500_000)).approval
    assert vnd_vi(500_000) in moved.text_vi


def test_ac5_the_number_of_approvals_of_the_mini_decisions() -> None:
    one = ["ORD-0043", "ORD-0014", "ORD-0013", "ORD-0041", "ORD-0016", "ORD-0050", "ORD-0036"]
    two = ["ORD-0008", "ORD-0009", "ORD-0011", "ORD-0046", "ORD-0051", "ORD-0017"]
    for order_id in one:
        assert plan_of(order_id).approval.approvals_required == 1, order_id
        assert plan_of(order_id).approval.rule == "SINGLE_APPROVAL", order_id
    for order_id in two:
        assert plan_of(order_id).approval.approvals_required == 2, order_id
        assert plan_of(order_id).approval.rule == "CHANGES_BOOKS", order_id


# --- the threshold through the decision ----------------------------------------------------------


def test_ac5_an_amount_just_above_the_threshold_with_no_book_change_needs_two() -> None:
    # ORD-0043: a claim of 383,000, nothing in the books changes
    assert plan_of("ORD-0043", p=with_threshold(383_000)).approval.approvals_required == 1
    over = plan_of("ORD-0043", p=with_threshold(382_999))
    assert over.approval.approvals_required == 2
    assert over.approval.rule == "AMOUNT_ABOVE_THRESHOLD"


def test_ac5_a_book_change_needs_two_whatever_the_threshold() -> None:
    plan = plan_of("ORD-0010", p=with_threshold(10_000_000_000))
    assert plan.action_amount_vnd == 2_200
    assert plan.approval.approvals_required == 2
    assert plan.approval.rule == "CHANGES_BOOKS"
