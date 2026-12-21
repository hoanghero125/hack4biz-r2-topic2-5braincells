"""What a draft says (design 5.5): the book-entry sentence names the orders its lines are on, a pair
says which order the payment belongs to and which is confirmed unpaid, a decision sent to a person
says a determination must be recorded before the proposal can be approved, the heading names the
cause in words, an action amount of 0 says no money is at stake, a cancellation with no time says
so, and a legal date names its source. The tests use the fixed phrases of the design, compared
without regard to case, and nothing else of the wording."""

import re
from dataclasses import replace
from datetime import date, datetime

import pytest

from mra.core.params import DEFAULT_PARAMS, Kind, RuleParams
from mra.core.policy import (
    Determination,
    NoAction,
    ProposalPlan,
    Wait,
)
from mra.core.records import OrderId
from mra.core.scope import MerchantScope
from tests.core.causes_support import BY_ORDER, scope_of
from tests.core.policy_support import (
    decide_in,
    decide_mini,
    dmy,
    plan_in,
    plan_of,
    synthetic_pair,
    vnd_en,
    vnd_vi,
    wait_in,
    wait_of,
)
from tests.core.test_ac_causes_window import with_line_changed

P = DEFAULT_PARAMS
GATEWAY = Determination.ACCEPT_GATEWAY_LINK
OMS = Determination.ACCEPT_OMS_LINK

# the fixed phrases (English, Vietnamese)
BOOK_START = ("Correct the books", "Điều chỉnh sổ sách")
SENT = ("before the proposal can be approved", "trước khi đề xuất được phê duyệt")
NOT_CREATED = "before the proposal is created"
NO_MONEY = ("no money is at stake", "không có khoản tiền nào")
NO_TIME = ("cancellation time is not recorded", "chưa ghi nhận thời điểm hủy")
SOURCE = ("Circular 15/2024/TT-NHNN, Article 6", "Thông tư 15/2024/TT-NHNN, Điều 6")


def both(decision: ProposalPlan | Wait) -> tuple[str, str]:
    """The Vietnamese and the English text of a decision: a plan's draft, a wait's note."""
    if isinstance(decision, ProposalPlan):
        return decision.draft_vi, decision.draft_en
    return decision.note_vi, decision.note_en


def has(text: str, phrase: str) -> bool:
    return phrase.lower() in text.lower()


def head(text: str) -> str:
    return text.split("\n")[0]


def entry_sentence(text: str, start: str) -> str:
    """The line that starts with the fixed phrase of the book-entry sentence."""
    lines = [ln for ln in text.split("\n") if ln.lower().startswith(start.lower())]
    assert len(lines) == 1, f"{len(lines)} lines start with {start!r}"
    return lines[0]


def with_params(**changes: object) -> RuleParams:
    p = P
    for name, value in changes.items():
        p = replace(p, **{name: replace(getattr(P, name), value=value)})
    return p


# --- the book-entry sentence names the orders its lines are on (design 4.2) -----------------------


@pytest.mark.parametrize("order", ["O-K92", "O-3QX"])
def test_ac9_after_the_order_systems_link_holds_the_entry_names_the_order_it_is_on(
    order: str,
) -> None:
    scope, oms, gateway = synthetic_pair()
    plan = plan_in(scope, order, determination=OMS)
    # the lines are on the gateway-named order only
    assert {str(ln.order_id) for ln in plan.journal_lines} == {gateway}
    for text, start in zip(both(plan), (BOOK_START[1], BOOK_START[0]), strict=True):
        line = entry_sentence(text, start)
        assert gateway in line
        assert oms not in line
        assert line.count(gateway) == 1


@pytest.mark.parametrize("order", ["O-K92", "O-3QX"])
def test_ac9_after_the_gateway_link_holds_the_entry_names_both_orders_once_in_line_order(
    order: str,
) -> None:
    scope, oms, gateway = synthetic_pair()
    plan = plan_in(scope, order, determination=GATEWAY)
    # the lines are on the order-system-linked order first, then the gateway-named order
    assert [str(ln.order_id) for ln in plan.journal_lines] == [oms, oms, gateway]
    for text, start in zip(both(plan), (BOOK_START[1], BOOK_START[0]), strict=True):
        line = entry_sentence(text, start)
        assert line.count(oms) == 1 and line.count(gateway) == 1
        assert line.index(oms) < line.index(gateway)


@pytest.mark.parametrize("order", ["ORD-0036", "ORD-0037"])
def test_ac9_the_mini_pair_after_the_gateway_answer_names_both_orders_in_the_entry(
    order: str,
) -> None:
    plan = plan_of(order, determination=GATEWAY)
    for text, start in zip(both(plan), (BOOK_START[1], BOOK_START[0]), strict=True):
        line = entry_sentence(text, start)
        assert line.count("ORD-0036") == 1 and line.count("ORD-0037") == 1
        assert line.index("ORD-0036") < line.index("ORD-0037")


def test_ac9_the_entry_of_a_single_order_names_that_order() -> None:
    plan = plan_of("ORD-0010")
    for text, start in zip(both(plan), (BOOK_START[1], BOOK_START[0]), strict=True):
        line = entry_sentence(text, start)
        assert line.count("ORD-0010") == 1


# --- a pair after an answer says which order the payment belongs to -------------------------------


@pytest.mark.parametrize("order", ["O-K92", "O-3QX"])
@pytest.mark.parametrize(
    ("answer", "paid", "unpaid"),
    [(GATEWAY, "O-3QX", "O-K92"), (OMS, "O-K92", "O-3QX")],
    ids=["gateway", "oms"],
)
def test_ac9_a_pair_after_an_answer_says_which_order_is_paid_and_which_is_unpaid(
    order: str, answer: Determination, paid: str, unpaid: str
) -> None:
    scope, _, _ = synthetic_pair()
    plan = plan_in(scope, order, determination=answer)
    vi, en = both(plan)
    assert has(en, f"belongs to order {paid}")
    assert has(en, f"order {unpaid} is confirmed unpaid")
    assert has(vi, f"thuộc về đơn hàng {paid}")
    assert has(vi, f"đơn hàng {unpaid} được xác nhận chưa thanh toán")
    # and never with the two orders swapped
    assert not has(en, f"belongs to order {unpaid}")
    assert not has(en, f"order {paid} is confirmed unpaid")
    assert not has(vi, f"thuộc về đơn hàng {unpaid}")
    assert not has(vi, f"đơn hàng {paid} được xác nhận chưa thanh toán")


# --- a decision sent to a person ------------------------------------------------------------------


def chasing_wait_scope() -> MerchantScope:
    """ORD-0007 with a fee line 3,000 above the contract inside its window: a wait that needs a
    person because the overcharge is not covered by it."""
    return with_line_changed(scope_of("ORD-0007"), "ORD-0007", "payment_fee", -3_000)


def sent_decisions() -> list[tuple[str, ProposalPlan]]:
    plans = [plan_of(o) for o in ("ORD-0036", "ORD-0037", "ORD-0017", "ORD-0050")]
    plans += [plan_of(o) for o in ("ORD-0012", "ORD-0052", "ORD-0053")]
    scope, oms, gateway = synthetic_pair()
    plans += [plan_in(scope, oms), plan_in(scope, gateway)]
    return [(str(p.order_id), p) for p in plans]


SENT_IDS = [label for label, _ in sent_decisions()]


@pytest.mark.parametrize("index", range(len(SENT_IDS)), ids=SENT_IDS)
def test_ac9_a_decision_sent_to_a_person_says_it_must_be_determined_before_approval(
    index: int,
) -> None:
    label, decision = sent_decisions()[index]
    assert decision.needs_person is True, label  # precondition
    vi, en = both(decision)
    assert has(en, SENT[0])
    assert has(vi, SENT[1])
    assert not has(en, NOT_CREATED)


@pytest.mark.parametrize("order", ["ORD-0010", "ORD-0043", "ORD-0008", "ORD-0016", "ORD-0013"])
def test_ac9_a_plan_not_sent_to_a_person_does_not_say_so(order: str) -> None:
    plan = plan_of(order)
    assert plan.needs_person is False  # precondition
    vi, en = both(plan)
    assert not has(en, SENT[0]) and not has(vi, SENT[1])
    assert not has(en, NOT_CREATED)


def part_payment_wait_scope() -> MerchantScope:
    """ORD-0013 (140,000 of 200,000 paid in part) with its order and payment on 1 December."""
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


NEED_A_PERSON = ("need a person to look at them", "cần một người xem xét")
NOT_FOR_A_WAIT = (SENT[0], SENT[1], "This action")  # a wait has no proposal and no determination


# Changed (F20 review): the findings a wait leaves to a person are named in words, without
# their internal code or finding id.
@pytest.mark.parametrize(
    ("scope", "order", "names"),
    [
        (
            chasing_wait_scope(),
            "ORD-0007",
            ("fee charged above the contract", "phí bị thu cao hơn hợp đồng"),
        ),
        (
            part_payment_wait_scope(),
            "ORD-0013",
            ("customer paid only part", "khách mới thanh toán một phần"),
        ),
    ],
    ids=["overcharge", "part-payment"],
)
def test_ac9_a_wait_with_uncovered_findings_says_they_need_a_person_and_names_them(
    scope: MerchantScope, order: str, names: tuple[str, str]
) -> None:
    w = wait_in(scope, order)
    assert w.uncovered  # precondition
    vi, en = both(w)
    assert has(en, NEED_A_PERSON[0]) and has(vi, NEED_A_PERSON[1])
    last_en, last_vi = en.split("\n")[-1], vi.split("\n")[-1]
    assert has(last_en, names[0]) and has(last_vi, names[1])
    for item in w.uncovered:
        for text in (en, vi):
            assert item.code not in text and item.finding_id not in text
    for text in (vi, en):
        for phrase in NOT_FOR_A_WAIT:
            assert not has(text, phrase), phrase


@pytest.mark.parametrize("order", ["ORD-0028", "ORD-0015", "ORD-0045"])
def test_ac9_a_wait_with_nothing_uncovered_says_none_of_that(order: str) -> None:
    w = wait_of(order)
    assert w.uncovered == ()
    vi, en = both(w)
    for text in (vi, en):
        for phrase in (*NOT_FOR_A_WAIT, *NEED_A_PERSON):
            assert not has(text, phrase), phrase


# --- the heading names the cause in words ---------------------------------------------------------


def all_decisions() -> list[tuple[str, str, ProposalPlan | Wait]]:
    """(kind, label, decision) for every mini plan and wait, the pair after each answer and the
    wait under another primary."""
    out: list[tuple[str, str, ProposalPlan | Wait]] = []
    for order_id, expect in sorted(BY_ORDER.items()):
        if expect.primary == "NONE":
            continue
        decision = decide_mini(order_id)
        assert not isinstance(decision, NoAction)
        out.append(("wait" if isinstance(decision, Wait) else "plan", order_id, decision))
    for answer in (GATEWAY, OMS):
        for order_id in ("ORD-0036", "ORD-0037"):
            decision = decide_mini(order_id, determination=answer)
            assert isinstance(decision, ProposalPlan)
            out.append(("plan", f"{order_id}/{answer.value}", decision))
    out.append(("wait", "ORD-0007/overcharge", wait_in(chasing_wait_scope(), "ORD-0007")))
    return out


def name_of(line: str, order_id: str, code: str) -> str:
    """The heading with the order and the code taken out: what is left names the cause."""
    return re.sub(r"\s+", " ", line.replace(order_id, "").replace(code, "")).strip()


# Changed (F20 review): the text is read by the merchant, so it names the cause in words and
# shows no internal code (it used to put the cause code in brackets after the name).
INTERNAL_CODE = re.compile(r"\b[A-Z]+(?:_[A-Z]+)+\b")


def test_ac9_no_text_shows_an_internal_code_in_either_language() -> None:
    for _, label, decision in all_decisions():
        for text in both(decision):
            assert decision.cause_code not in text, label
            assert INTERNAL_CODE.search(text) is None, (label, INTERNAL_CODE.findall(text))


def test_ac9_the_heading_names_each_cause_in_its_own_words_in_each_language() -> None:
    names: dict[tuple[str, int], dict[str, str]] = {}
    for kind, label, decision in all_decisions():
        order_id = str(decision.order_id)
        for index, text in enumerate(both(decision)):
            name = name_of(head(text), order_id, decision.cause_code)
            seen = names.setdefault((kind, index), {})
            # the same cause always has the same name
            assert seen.setdefault(decision.cause_code, name) == name, label
    for (kind, index), by_cause in names.items():
        # two different causes never get the same name
        assert len(set(by_cause.values())) == len(by_cause), (kind, index, by_cause)


def test_ac9_the_name_differs_between_the_two_languages() -> None:
    for _, label, decision in all_decisions():
        order_id = str(decision.order_id)
        vi, en = (name_of(head(t), order_id, decision.cause_code) for t in both(decision))
        assert vi != en, label


def test_ac9_the_vietnamese_uses_neither_word_the_design_rules_out() -> None:
    for _, label, decision in all_decisions():
        vi, _ = both(decision)
        assert not has(vi, "truy thu"), label
        assert not has(vi, "được nhả"), label


# --- an action amount of 0 ------------------------------------------------------------------------


def test_ac9_an_action_amount_of_zero_says_no_money_is_at_stake() -> None:
    plan = plan_of("ORD-0012")
    assert plan.action_amount_vnd == 0  # precondition
    assert has(plan.draft_en, NO_MONEY[0])
    assert has(plan.draft_vi, NO_MONEY[1])
    # the formatted figure still appears (every plan's amount is in its draft), only beside that
    assert vnd_en(0) in plan.draft_en and vnd_vi(0) in plan.draft_vi


def test_ac9_a_zero_amount_is_not_an_amount_to_approve_or_an_amount_involved() -> None:
    plan = plan_of("ORD-0012")
    assert not re.search(r"amount to approve:?\s*" + re.escape(vnd_en(0)), plan.draft_en, re.I)
    assert not has(plan.draft_en, "amount involved")
    assert not re.search(r"số tiền cần phê duyệt:?\s*" + re.escape(vnd_vi(0)), plan.draft_vi, re.I)


@pytest.mark.parametrize("order", ["ORD-0041", "ORD-0043", "ORD-0010", "ORD-0052"])
def test_ac9_a_positive_amount_does_not_say_no_money_is_at_stake(order: str) -> None:
    plan = plan_of(order)
    assert plan.action_amount_vnd > 0
    assert not has(plan.draft_en, NO_MONEY[0])
    assert not has(plan.draft_vi, NO_MONEY[1])


# --- a cancellation with no time ------------------------------------------------------------------


def cancelled_without_a_time() -> MerchantScope:
    scope = scope_of("ORD-0016")
    order = OrderId("ORD-0016")
    return replace(
        scope, orders={**scope.orders, order: replace(scope.orders[order], cancelled_at=None)}
    )


def test_ac9_a_cancellation_with_no_time_has_no_target_date_and_says_so() -> None:
    plan = plan_in(cancelled_without_a_time(), "ORD-0016")
    assert [c.amount_vnd for c in plan.components] == [150_000]  # the refund is still proposed
    assert plan.reference_dates == ()
    assert "reference_deadline" not in plan.facts.dates
    assert has(plan.draft_en, NO_TIME[0])
    assert has(plan.draft_vi, NO_TIME[1])
    assert dmy(date(2026, 9, 17)) not in plan.draft_en


def test_ac9_a_cancellation_with_its_time_has_the_target_date_and_no_such_sentence() -> None:
    plan = plan_of("ORD-0016")
    assert [(r.kind.value, r.on) for r in plan.reference_dates] == [
        ("OUR_TARGET", date(2026, 9, 17))
    ]
    assert dmy(date(2026, 9, 17)) in plan.draft_en and dmy(date(2026, 9, 17)) in plan.draft_vi
    assert not has(plan.draft_en, NO_TIME[0])
    assert not has(plan.draft_vi, NO_TIME[1])


# --- a legal date names its source ----------------------------------------------------------------


@pytest.mark.parametrize("order", ["ORD-0008", "ORD-0033", "ORD-0046", "ORD-0038"])
def test_ac9_every_legal_sentence_names_its_source_in_each_language(order: str) -> None:
    plan = plan_of(order)
    legal = [r for r in plan.reference_dates if r.is_legal]
    assert legal  # precondition
    for text, source in zip(both(plan), (SOURCE[1], SOURCE[0]), strict=True):
        assert has(text, source)
        for ref in legal:
            lines = [ln for ln in text.split("\n") if dmy(ref.on) in ln]
            assert lines, ref
            assert all(has(ln, source) for ln in lines), (ref.kind, lines)


@pytest.mark.parametrize("order", ["ORD-0043", "ORD-0016", "ORD-0010", "ORD-0019", "ORD-0050"])
def test_ac9_a_draft_with_no_legal_date_does_not_name_the_circular(order: str) -> None:
    plan = plan_of(order)
    assert not [r for r in plan.reference_dates if r.is_legal]
    for text in both(plan):
        assert "15/2024/TT-NHNN" not in text


def test_ac9_a_wait_note_does_not_name_the_circular() -> None:
    for text in both(wait_of("ORD-0028")):
        assert "15/2024/TT-NHNN" not in text


# --- the complaint sentence (design 5.5) ----------------------------------------------------------


# ORD-0008's complaint window ends on 7 November; the mini data's cut-off is later, so these
# sentences are read on a day the window is still open.
WINDOW_ENDS = date(2026, 11, 7)


def test_ac9_the_complaint_sentence_says_the_customer_can_complain_until_at_least_the_date() -> (
    None
):
    plan = plan_of("ORD-0008", as_of=WINDOW_ENDS)
    until = dmy(WINDOW_ENDS)
    assert has(plan.draft_en, f"until at least {until}")
    assert has(plan.draft_vi, f"ít nhất đến ngày {until}")


# Added (complaint window over): a window that ended before the data date is never written as a
# date the customer can still complain until; the draft says it ended and that the refund stands.
def test_ac9_a_complaint_window_over_before_the_data_date_is_said_to_have_ended() -> None:
    plan = plan_of("ORD-0008", as_of=date(2026, 11, 8))
    until = dmy(WINDOW_ENDS)
    assert has(
        plan.draft_en,
        "Legal deadline: the customer's window to raise a payment complaint ended on "
        f"{until}, before the data date",
    )
    assert has(
        plan.draft_en, "the excess is still owed back to the customer, so the refund stands."
    )
    assert has(
        plan.draft_vi,
        "Hạn pháp lý: thời hạn khiếu nại về thanh toán của khách hàng đã kết thúc ngày "
        f"{until}, trước ngày chốt số liệu",
    )
    assert has(
        plan.draft_vi,
        "khoản thu thừa vẫn là tiền phải trả lại khách, nên đề xuất hoàn tiền giữ nguyên.",
    )
    for text in both(plan):
        assert "at least" not in text and "ít nhất" not in text
        assert "working days" not in text and "ngày làm việc" not in text


def test_ac9_the_complaint_window_is_still_open_on_its_last_day() -> None:
    plan = plan_of("ORD-0008", as_of=WINDOW_ENDS)
    assert "ended on" not in plan.draft_en and "đã kết thúc" not in plan.draft_vi


def test_ac9_the_compensation_counts_from_the_result() -> None:
    plan = plan_of("ORD-0008", as_of=WINDOW_ENDS)
    assert has(plan.draft_en, "of giving the result")
    assert has(plan.draft_vi, "kể từ khi thông báo kết quả")


def test_ac9_the_citation_is_a_binding_parameter_with_the_two_texts() -> None:
    param = P.legal_clock_citation
    assert param.kind is Kind.BINDING
    assert param.source.strip()
    assert tuple(param.value) == (
        ("vi", "Thông tư 15/2024/TT-NHNN, Điều 6"),
        ("en", "Circular 15/2024/TT-NHNN, Article 6"),
    )


@pytest.mark.parametrize("order", ["ORD-0008", "ORD-0033"])
def test_ac9_a_draft_takes_its_citation_from_the_parameter(order: str) -> None:
    p = replace(
        P,
        legal_clock_citation=replace(
            P.legal_clock_citation, value=(("vi", "Nguồn thử"), ("en", "Test source"))
        ),
    )
    plan = plan_of(order, p=p)
    assert has(plan.draft_en, "Test source") and has(plan.draft_vi, "Nguồn thử")
    for text in both(plan):
        assert "15/2024/TT-NHNN" not in text


def test_ac9_a_penalty_on_an_on_time_order_is_named_so() -> None:
    plan = plan_of("ORD-0019")
    assert plan.cause_code == "PAYOUT_NETTING"
    assert has(head(plan.draft_en), "on time")
    assert has(head(plan.draft_vi), "đúng hạn")


def numbers_in(text: str) -> set[str]:
    return set(re.findall(r"(?<![\d.,/])\d{1,2}(?![\d.,/])", text))


def test_ac9_the_complaint_sentence_gives_the_default_resolution_and_compensation_days() -> None:
    plan = plan_of("ORD-0008", as_of=WINDOW_ENDS)
    for text in both(plan):
        assert {"30", "5"} <= numbers_in(text)


def test_ac9_the_complaint_sentence_takes_its_days_from_the_parameters() -> None:
    p = with_params(complaint_resolution_working_days=31, complaint_compensation_working_days=6)
    plan = plan_of("ORD-0008", p=p, as_of=WINDOW_ENDS)
    for text in both(plan):
        found = numbers_in(text)
        assert {"31", "6"} <= found
        assert not {"30", "5"} & found


def test_ac9_a_claim_to_a_provider_shows_its_two_dates_counted_by_the_parameters() -> None:
    p = with_params(complaint_resolution_working_days=31, complaint_compensation_working_days=6)
    plan = plan_of("ORD-0033", p=p)
    assert [r.kind.value for r in plan.reference_dates] == [
        "LEGAL_RESOLUTION_DUE",
        "LEGAL_COMPENSATION_DUE",
    ]
    for text in both(plan):
        for ref in plan.reference_dates:
            assert dmy(ref.on) in text


def test_ac9_the_wording_tests_have_a_decision_to_check() -> None:
    # a guard on the helpers: a wait and a plan are told apart, and a decision is never a no-action
    assert isinstance(decide_in(chasing_wait_scope(), "ORD-0007"), Wait)
    assert isinstance(decide_mini("ORD-0010"), ProposalPlan)
