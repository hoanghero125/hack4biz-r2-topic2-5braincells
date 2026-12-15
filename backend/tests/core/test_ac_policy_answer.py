"""Whether the answer changes the plan: every decision says whether it holds only until a person
answers. True only for a plan whose cause has another form after a determination (the mis-linked
pair) when no determination was passed; false for everything else, a deferral included."""

from dataclasses import MISSING, fields, replace
from typing import Any

import pytest

from mra.core import policy as policy_module
from mra.core.params import DEFAULT_PARAMS
from mra.core.policy import (
    POLICY_TABLE,
    Determination,
    NoAction,
    NoActionReason,
    PolicyError,
    ProposalPlan,
    Wait,
    decide,
    policy_row,
)
from mra.core.policy_table import PolicyRow
from mra.core.records import OrderId
from mra.workflow.types import DeterminationAnswer
from tests.core.causes_support import BY_ORDER, scope_of
from tests.core.policy_support import (
    Decision,
    decide_in,
    decide_mini,
    mini_merchant_run,
    plan_of,
    synthetic_pair,
    wait_in,
)
from tests.core.test_ac_causes_window import with_line_changed

FIELD = "answer_changes_plan"
FORMS = ["core", "store", "string"]
LINK_ANSWERS = ["ACCEPT_GATEWAY_LINK", "ACCEPT_OMS_LINK"]
ALL_ANSWERS = [*LINK_ANSWERS, "ACCEPT_RULES", "DEFER"]
PAIRS = [("mini", "ORD-0036"), ("mini", "ORD-0037"), ("synthetic", "O-K92"), ("synthetic", "O-3QX")]
# sent to a person and the same before and after the answer
SAME_BEFORE_AND_AFTER = ["ORD-0012", "ORD-0052", "ORD-0053", "ORD-0017", "ORD-0050"]
MINI_ORDERS = sorted(BY_ORDER)


def as_form(name: str, form: str) -> Any:
    """The answer `name` written as the core's member, the store's member or a plain string."""
    if form == "core":
        return Determination(name)
    if form == "store":
        return DeterminationAnswer(name)
    return str(name)


def decide_pair(pair: str, order: str, determination: Any = None) -> Decision:
    if pair == "mini":
        return decide_mini(order, determination=determination)
    scope, _, _ = synthetic_pair()
    return decide_in(scope, order, determination=determination)


def chasing_wait_scope() -> Any:
    """ORD-0007 with a fee line 3,000 above the contract inside its window: a wait that needs a
    person."""
    return with_line_changed(scope_of("ORD-0007"), "ORD-0007", "payment_fee", -3_000)


# --- the field -----------------------------------------------------------------------------------


@pytest.mark.parametrize("result_type", [NoAction, Wait, ProposalPlan])
def test_ac4_the_field_is_the_last_field_of_each_result(result_type: type) -> None:
    assert fields(result_type)[-1].name == FIELD


@pytest.mark.parametrize("result_type", [NoAction, Wait, ProposalPlan])
def test_ac4_the_field_has_no_default_on_any_result(result_type: type) -> None:
    last = fields(result_type)[-1]
    assert last.name == FIELD
    assert last.default is MISSING
    assert last.default_factory is MISSING


@pytest.mark.parametrize("order", ["ORD-0001", "ORD-0028", "ORD-0010", "ORD-0036"])
def test_ac4_the_field_is_a_bool_on_a_real_decision(order: str) -> None:
    decision = decide_mini(order)
    assert type(getattr(decision, FIELD)) is bool


# --- a mis-linked pair before an answer ----------------------------------------------------------


@pytest.mark.parametrize(("pair", "order"), PAIRS)
def test_ac4_a_pair_before_an_answer_holds_only_until_a_person_answers(
    pair: str, order: str
) -> None:
    decision = decide_pair(pair, order)
    assert isinstance(decision, ProposalPlan)
    assert decision.answer_changes_plan is True
    assert decision.needs_person is True
    assert decision.determination_subject is not None


# --- a pair after an answer ----------------------------------------------------------------------


@pytest.mark.parametrize("form", FORMS)
@pytest.mark.parametrize("answer", LINK_ANSWERS)
@pytest.mark.parametrize(("pair", "order"), PAIRS)
def test_ac4_a_pair_after_a_link_answer_has_used_the_answer_in_every_form(
    pair: str, order: str, answer: str, form: str
) -> None:
    decision = decide_pair(pair, order, as_form(answer, form))
    assert isinstance(decision, ProposalPlan)
    assert decision.answer_changes_plan is False


@pytest.mark.parametrize("form", FORMS)
@pytest.mark.parametrize(("pair", "order"), PAIRS)
def test_ac4_a_deferred_pair_has_no_plan_for_an_answer_to_change(
    pair: str, order: str, form: str
) -> None:
    decision = decide_pair(pair, order, as_form("DEFER", form))
    assert isinstance(decision, NoAction)
    assert decision.reason is NoActionReason.DEFERRED
    assert decision.answer_changes_plan is False


# --- plans sent to a person that are the same before and after the answer ------------------------


@pytest.mark.parametrize("order", SAME_BEFORE_AND_AFTER)
def test_ac4_a_plan_that_is_the_same_before_and_after_the_answer_does_not_change_with_it(
    order: str,
) -> None:
    before = plan_of(order)
    assert before.needs_person is True
    assert before.answer_changes_plan is False
    after = plan_of(order, determination=Determination.ACCEPT_RULES)
    assert after.answer_changes_plan is False


@pytest.mark.parametrize("order", SAME_BEFORE_AND_AFTER)
def test_ac4_the_plan_after_accept_rules_has_the_same_content_as_before_it(order: str) -> None:
    before = plan_of(order)
    after = plan_of(order, determination=Determination.ACCEPT_RULES)
    assert after.components == before.components  # kinds, recipients, owners, amounts
    assert after.action_amount_vnd == before.action_amount_vnd
    assert after.journal_lines == before.journal_lines
    assert after.determination_subject == before.determination_subject
    assert after.approval == before.approval


# --- every other decision ------------------------------------------------------------------------

OTHERS = [
    o for o in MINI_ORDERS if o not in SAME_BEFORE_AND_AFTER and o not in ("ORD-0036", "ORD-0037")
]


@pytest.mark.parametrize("order", OTHERS)
def test_ac4_every_other_mini_order_holds_without_an_answer(order: str) -> None:
    decision = decide_mini(order)
    assert isinstance(decision, NoAction | Wait | ProposalPlan)
    assert decision.answer_changes_plan is False


def test_ac4_the_other_mini_orders_include_plans_waits_and_matched_orders() -> None:
    # a guard on the test itself
    kinds = {type(decide_mini(o)) for o in OTHERS}
    assert kinds == {NoAction, Wait, ProposalPlan}


def test_ac4_a_wait_that_needs_a_person_holds() -> None:
    w = wait_in(chasing_wait_scope(), "ORD-0007")
    assert w.needs_person is True  # precondition
    assert w.answer_changes_plan is False


def test_ac4_a_not_assessed_order_holds() -> None:
    scope = replace(scope_of("ORD-0025"), cash_days=())
    decision = decide_in(scope, "ORD-0025")
    assert isinstance(decision, NoAction)
    assert decision.reason is NoActionReason.NOT_ASSESSED
    assert decision.answer_changes_plan is False


# --- derived from the table ----------------------------------------------------------------------


def codes_with_a_second_form() -> set[str]:
    return {
        code
        for code in POLICY_TABLE
        if policy_row(code, determined=True) != policy_row(code, determined=False)
    }


def test_ac4_today_exactly_one_code_has_another_form_after_a_determination() -> None:
    assert len(codes_with_a_second_form()) == 1


def all_unanswered_decisions() -> list[tuple[str, Decision]]:
    out = [(order, decide_mini(order)) for order in MINI_ORDERS]
    scope, oms, gateway = synthetic_pair()
    out += [(order, decide_in(scope, order)) for order in (oms, gateway)]
    out.append(("ORD-0007/wait", wait_in(chasing_wait_scope(), "ORD-0007")))
    return out


def test_ac4_the_field_is_true_exactly_for_a_plan_whose_row_changes_with_the_answer() -> None:
    changes = codes_with_a_second_form()
    seen_true = 0
    for label, decision in all_unanswered_decisions():
        expected = isinstance(decision, ProposalPlan) and decision.cause_code in changes
        assert decision.answer_changes_plan is expected, label
        seen_true += expected
    assert seen_true == 4  # ORD-0036, ORD-0037 and the two orders of the synthetic pair


def test_ac4_the_field_follows_the_table_and_not_one_cause_code(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # ORD-0012 is cause-pending: a plan sent to a person whose row is the same after an answer
    before = plan_of("ORD-0012")
    assert before.needs_person is True
    assert before.answer_changes_plan is False
    other_code = before.cause_code
    assert other_code not in codes_with_a_second_form()
    real_row = policy_row

    def table_with_one_more_second_form(code: str, *, determined: bool = False) -> PolicyRow:
        row = real_row(code, determined=determined)
        if determined and code == other_code:
            return replace(row, owner_team="a_team_the_table_does_not_name")
        return row

    monkeypatch.setattr(policy_module, "policy_row", table_with_one_more_second_form)
    assert table_with_one_more_second_form(other_code, determined=True) != real_row(other_code)
    patched = plan_of("ORD-0012")
    assert patched.answer_changes_plan is True
    assert patched.needs_person is True
    assert patched.determination_subject is not None
    pair = plan_of("ORD-0036")
    assert pair.answer_changes_plan is True
    assert pair.needs_person is True


def test_ac4_a_code_whose_row_no_longer_changes_has_the_field_false(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    before = plan_of("ORD-0036")
    assert before.answer_changes_plan is True
    pair_code = before.cause_code
    real_row = policy_row

    def table_without_the_second_form(code: str, *, determined: bool = False) -> PolicyRow:
        if code == pair_code:
            return real_row(code, determined=False)
        return real_row(code, determined=determined)

    monkeypatch.setattr(policy_module, "policy_row", table_without_the_second_form)
    assert table_without_the_second_form(pair_code, determined=True) == real_row(pair_code)
    patched = plan_of("ORD-0036")
    assert isinstance(patched, ProposalPlan)
    assert patched.needs_person is True
    assert patched.determination_subject is not None
    assert patched.answer_changes_plan is False


def test_ac4_a_pair_that_is_not_sent_to_a_person_is_refused_before_an_answer() -> None:
    run = mini_merchant_run("ORD-0036")
    order_id = OrderId("ORD-0036")
    original = run.assessments[order_id]
    # preconditions: the pair is sent to a person only by its own review flag
    assert original.always_review is True
    assert original.findings[0].always_review is True
    assert len(original.findings) == 1
    real = plan_of("ORD-0036")
    assert real.uncovered == ()
    assert real.answer_changes_plan is True
    assert real.needs_person is True
    assert real.determination_subject is not None
    quiet = replace(
        original,
        always_review=False,
        findings=(replace(original.findings[0], always_review=False),),
    )
    run = replace(run, assessments={**run.assessments, order_id: quiet})
    with pytest.raises(PolicyError):
        decide(run, order_id, DEFAULT_PARAMS)


@pytest.mark.parametrize("answer", ALL_ANSWERS)
def test_ac4_with_a_determination_passed_the_field_is_false(answer: str) -> None:
    attempted = 0
    for order in MINI_ORDERS:
        try:
            decision = decide_mini(order, determination=Determination(answer))
        except PolicyError:
            continue  # the answer does not apply to this order
        attempted += 1
        assert decision.answer_changes_plan is False, order
    assert attempted >= 2


# --- true implies the order is sent to a person --------------------------------------------------


def test_ac4_a_true_field_implies_needs_person_and_a_subject_on_every_decision() -> None:
    checked = 0
    for label, decision in all_unanswered_decisions():
        if decision.answer_changes_plan:
            checked += 1
            assert isinstance(decision, ProposalPlan), label
            assert decision.needs_person is True, label
            assert decision.determination_subject is not None, label
    assert checked == 4


def test_ac4_a_pair_with_an_accepted_answer_in_every_form_has_the_field_false() -> None:
    checked = 0
    for pair, order in PAIRS:
        for answer in [*LINK_ANSWERS, "DEFER"]:
            for form in FORMS:
                decision = decide_pair(pair, order, as_form(answer, form))
                expected_type = NoAction if answer == "DEFER" else ProposalPlan
                assert isinstance(decision, expected_type), (order, answer, form)
                assert decision.answer_changes_plan is False, (order, answer, form)
                checked += 1
    # 4 pair orders x 3 answers a pair accepts (the two link answers and DEFER) x 3 forms = 36;
    # nothing is refused: only ACCEPT_RULES is, for a pair, and it is not in the list
    assert checked == 36
