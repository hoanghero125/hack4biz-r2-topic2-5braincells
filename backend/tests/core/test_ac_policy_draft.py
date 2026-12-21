"""A draft a person can read: Vietnamese and English, every figure through the product's formats,
every date as dd/MM/yyyy, the identifiers of the records, no reference syntax and no model. The
oracle for the formats is written out in `policy_support`."""

import functools
import re
from dataclasses import replace
from datetime import date, datetime

import pytest

from mra.core.names import display_name
from mra.core.params import DEFAULT_PARAMS
from mra.core.pipeline import run_merchant
from mra.core.policy import (
    Action,
    Determination,
    NoAction,
    PolicyError,
    ProposalPlan,
    Wait,
    decide,
    format_day,
)
from mra.core.records import OrderId, PaymentId
from mra.core.scope import MerchantScope
from tests.core.causes_support import BY_ORDER, scope_of
from tests.core.policy_support import (
    Decision,
    decide_in,
    decide_mini,
    dmy,
    plan_of,
    rename_provider,
    vnd_en,
    vnd_vi,
    wait_of,
)

SLASHED = re.compile(r"\d+/\d+/\d+")
ISO = re.compile(r"\d{4}-\d{2}-\d{2}")


# The keys are an order id, or an order id and a determination for the mis-linked pair. Which are
# plans and which are waits comes from the mini data set's own hand-worked expectations.
PAIR = ("ORD-0036", "ORD-0037")
ANSWERS = (Determination.ACCEPT_GATEWAY_LINK, Determination.ACCEPT_OMS_LINK)
WAIT_KEYS = sorted(o for o, e in BY_ORDER.items() if e.primary == "IN_TRANSIT")
PLAN_KEYS = sorted(o for o, e in BY_ORDER.items() if e.primary not in ("NONE", "IN_TRANSIT")) + [
    f"{o}/{a.value}" for a in ANSWERS for o in PAIR
]


@functools.cache
def decision_of(key: str) -> Decision:
    order_id = key.split("/")[0]
    answer = Determination(key.split("/")[1]) if "/" in key else None
    return decide_mini(order_id, determination=answer)


@functools.cache
def plan_for(key: str) -> ProposalPlan:
    decision = decision_of(key)
    assert isinstance(decision, ProposalPlan), key
    return decision


@functools.cache
def wait_for(key: str) -> Wait:
    decision = decision_of(key)
    assert isinstance(decision, Wait), key
    return decision


def test_ac9_the_mini_set_has_plans_waits_and_matched_orders() -> None:
    # a guard on the test itself: the loops below must not be empty
    assert len(PLAN_KEYS) >= 30
    assert len(WAIT_KEYS) == 7


# --- every plan -----------------------------------------------------------------------------------


@pytest.mark.parametrize("key", PLAN_KEYS)
def test_ac9_a_plan_has_a_vietnamese_and_an_english_draft_that_differ(key: str) -> None:
    plan = plan_for(key)
    assert plan.draft_vi.strip() and plan.draft_en.strip()
    assert plan.draft_vi != plan.draft_en
    assert str(plan.order_id) in plan.draft_vi and str(plan.order_id) in plan.draft_en
    for text in (plan.draft_vi, plan.draft_en):
        assert "{{" not in text and "}}" not in text


@pytest.mark.parametrize("key", PLAN_KEYS)
def test_ac9_every_component_amount_is_written_in_the_products_format(key: str) -> None:
    plan = plan_for(key)
    for component in plan.components:
        assert vnd_vi(component.amount_vnd) in plan.draft_vi
        assert vnd_en(component.amount_vnd) in plan.draft_en
    for line in plan.journal_lines:
        for amount in (line.debit_vnd, line.credit_vnd):
            if amount:
                assert vnd_vi(amount) in plan.draft_vi
                assert vnd_en(amount) in plan.draft_en
    assert vnd_vi(plan.action_amount_vnd) in plan.draft_vi
    assert vnd_en(plan.action_amount_vnd) in plan.draft_en


@pytest.mark.parametrize("key", PLAN_KEYS)
def test_ac9_every_date_is_day_month_year_with_slashes(key: str) -> None:
    plan = plan_for(key)
    for text in (plan.draft_vi, plan.draft_en):
        assert not ISO.search(text)
        for found in SLASHED.findall(text):
            assert re.fullmatch(r"\d{2}/\d{2}/\d{4}", found), found
            datetime.strptime(found, "%d/%m/%Y")  # a real date
    for ref in plan.reference_dates:
        assert dmy(ref.on) in plan.draft_vi and dmy(ref.on) in plan.draft_en
    if plan.waiting is not None and plan.waiting.recheck_date is not None:
        assert dmy(plan.waiting.recheck_date) in plan.draft_vi
        assert dmy(plan.waiting.recheck_date) in plan.draft_en


@pytest.mark.parametrize("key", PLAN_KEYS)
def test_ac9_the_draft_carries_the_approval_text_the_recipient_and_the_findings_not_covered(
    key: str,
) -> None:
    plan = plan_for(key)
    assert plan.approval.text_vi in plan.draft_vi
    assert plan.approval.text_en in plan.draft_en
    # Changed (demo wording): the recipient is named as the merchant knows it, never by its code
    for component in plan.components:
        if component.recipient_ref is not None:
            assert display_name(component.recipient_ref, "vi") in plan.draft_vi
            assert display_name(component.recipient_ref, "en") in plan.draft_en
    # Changed (F20 review): the findings not covered are named in words (their names are checked
    # in test_ac_policy_mini.py), never by their internal code
    if plan.uncovered:
        assert "cần người xem xét" in plan.draft_vi and "need a person" in plan.draft_en
    for item in plan.uncovered:
        assert item.code not in plan.draft_vi + plan.draft_en


@pytest.mark.parametrize("key", PLAN_KEYS)
def test_ac9_the_same_input_gives_the_same_bytes(key: str) -> None:
    order_id = key.split("/")[0]
    answer = Determination(key.split("/")[1]) if "/" in key else None
    again = decide_mini(order_id, determination=answer)
    assert isinstance(again, ProposalPlan)
    assert again.draft_vi.encode("utf-8") == plan_for(key).draft_vi.encode("utf-8")
    assert again.draft_en.encode("utf-8") == plan_for(key).draft_en.encode("utf-8")


def test_ac9_the_same_input_gives_the_same_bytes_from_a_fresh_run() -> None:
    scope = scope_of("ORD-0008")
    first = decide_in(scope, "ORD-0008")
    second = decide(run_merchant(scope, DEFAULT_PARAMS), OrderId("ORD-0008"), DEFAULT_PARAMS)
    assert isinstance(first, ProposalPlan) and isinstance(second, ProposalPlan)
    assert (first.draft_vi, first.draft_en) == (second.draft_vi, second.draft_en)
    assert first == second


# --- what the draft says about particular actions ------------------------------------------------

# a row that allows a book entry which the plan does not contain: the draft says the books may need
# one once the action is done (only a row's default components are planned)
BOOK_ENTRY_ALLOWED_NOT_PLANNED = [
    "ORD-0038",  # FEE_OVERCHARGE
    "ORD-0048",  # FEE_OVERCHARGE
    "ORD-0050",  # FEE_OVERCHARGE
    "ORD-0039",  # SHIPPING_OMITTED
    "ORD-0016",  # CANCEL_NOT_REFUNDED
    "ORD-0013",  # PARTIAL_PAYMENT
    "ORD-0041",  # FALSE_PAYMENT_SUCCESS
    "ORD-0042",  # FALSE_PAYMENT_SUCCESS
    "ORD-0024",  # CASH_DRAWER_SHORT
]


@pytest.mark.parametrize("order_id", BOOK_ENTRY_ALLOWED_NOT_PLANNED)
def test_ac9_where_the_row_allows_a_book_entry_the_plan_lacks_the_draft_says_the_books_may_need_one(
    order_id: str,
) -> None:
    plan = plan_of(order_id)
    assert Action.BOOK_CORRECTION in plan.policy.allowed
    assert Action.BOOK_CORRECTION not in {c.kind for c in plan.components}
    assert "books" in plan.draft_en.lower() and "entry" in plan.draft_en.lower()
    assert "sổ" in plan.draft_vi.lower()


def test_ac9_a_chargeback_draft_describes_a_handling_charge_and_a_receivable_not_a_provision() -> (
    None
):
    plan = plan_of("ORD-0046")
    for text in (plan.draft_vi, plan.draft_en):
        assert "provision" not in text.lower()
        assert "dự phòng" not in text.lower()
    assert "handling" in plan.draft_en.lower()
    assert "receivable" in plan.draft_en.lower()
    assert "expense" in plan.draft_en.lower()


def test_ac9_a_carrier_claim_names_the_carrier_and_the_waybill_records() -> None:
    plan = plan_of("ORD-0043")
    # Changed (demo wording): the carrier by its name; its code JNT is never shown
    assert "J&T Express" in plan.draft_vi and "J&T Express" in plan.draft_en
    assert "JNT" not in plan.draft_vi and "JNT" not in plan.draft_en
    assert vnd_vi(383_000) in plan.draft_vi
    assert vnd_en(383_000) in plan.draft_en


def test_ac9_the_draft_of_a_wait_is_its_note() -> None:
    w = wait_of("ORD-0028")
    assert w.note_vi.strip() and w.note_en.strip()
    assert "ORD-0028" in w.note_vi and "ORD-0028" in w.note_en
    assert vnd_vi(158_592) in w.note_vi and vnd_en(158_592) in w.note_en
    assert dmy(date(2026, 12, 4)) in w.note_vi and dmy(date(2026, 12, 4)) in w.note_en
    assert not ISO.search(w.note_vi + w.note_en)
    assert "{{" not in w.note_vi + w.note_en


@pytest.mark.parametrize("key", WAIT_KEYS)
def test_ac9_the_note_of_every_wait_is_in_both_languages_and_repeatable(key: str) -> None:
    w = wait_for(key)
    assert w.note_vi != w.note_en
    again = decide_mini(key)
    assert isinstance(again, Wait)
    assert (again.note_vi, again.note_en) == (w.note_vi, w.note_en)
    assert vnd_vi(w.waiting.still_due_vnd) in w.note_vi
    assert vnd_en(w.waiting.still_due_vnd) in w.note_en


def test_ac9_a_matched_order_has_no_draft() -> None:
    decision = decide_mini("ORD-0001")
    assert isinstance(decision, NoAction)
    assert not hasattr(decision, "draft_vi")
    assert not hasattr(decision, "facts")


# --- the two formats -----------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("day", "text"),
    [
        (date(2026, 9, 14), "14/09/2026"),
        (date(2026, 11, 13), "13/11/2026"),
        (date(2026, 1, 5), "05/01/2026"),
        (date(2027, 12, 31), "31/12/2027"),
    ],
)
def test_ac9_a_day_is_day_month_year_in_both_languages(day: date, text: str) -> None:
    assert format_day(day) == text


# --- an identifier that is not a plain token -----------------------------------------------------


def with_carrier(code: str) -> MerchantScope:
    scope = scope_of("ORD-0043")
    order = OrderId("ORD-0043")
    shipment = scope.shipments[order]
    return replace(scope, shipments={**scope.shipments, order: replace(shipment, carrier=code)})


@pytest.mark.parametrize("bad", ["J NT", "J{NT", "{{JNT}}", "J/NT", "JNT\n", "J NT 9", "J'NT"])
def test_ac9_a_carrier_code_that_is_not_a_plain_token_is_refused(bad: str) -> None:
    scope = with_carrier(bad)
    with pytest.raises(PolicyError):
        decide_in(scope, "ORD-0043")


def test_ac9_a_code_of_letters_digits_and_the_four_marks_is_accepted() -> None:
    code = "J-N_T.1:2"
    scope = with_carrier(code)
    plan = decide_in(scope, "ORD-0043")
    assert isinstance(plan, ProposalPlan)
    assert plan.components[0].recipient_ref == code
    assert code in plan.draft_vi and code in plan.draft_en


@pytest.mark.parametrize("bad", ["VN PAY", "VN{PAY", "{{VNPAY"])
def test_ac9_a_provider_code_that_is_not_a_plain_token_is_refused(bad: str) -> None:
    scope = rename_provider(scope_of("ORD-0033"), "VNPAY", bad)
    with pytest.raises(PolicyError):
        decide_in(scope, "ORD-0033")


@pytest.mark.parametrize("bad", ["PAY 0043", "PAY{0043", "{{PAY-0043}}"])
def test_ac9_a_payment_id_that_is_not_a_plain_token_is_refused(bad: str) -> None:
    scope = scope_of("ORD-0043")
    payments = tuple(
        replace(p, payment_id=PaymentId(bad)) if p.order_id == OrderId("ORD-0043") else p
        for p in scope.payments
    )
    with pytest.raises(PolicyError):
        decide_in(replace(scope, payments=payments), "ORD-0043")


def test_ac9_a_refusal_is_a_value_error_with_a_message() -> None:
    scope = rename_provider(scope_of("ORD-0033"), "VNPAY", "VN PAY")
    with pytest.raises(ValueError, match=r".+"):
        decide_in(scope, "ORD-0033")
