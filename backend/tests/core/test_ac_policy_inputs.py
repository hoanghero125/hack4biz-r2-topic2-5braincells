"""What `decide` accepts and what it refuses: an answer is read by its value, an input that makes no
sense is a `PolicyError` and never another exception, no amount is negative, an owner and an
identifier are plain tokens of a bounded length, a pair needs only its own order before an answer,
a book entry is sized by the primary finding's own gap, and no row of the table is written twice
(design 3.5, 4.1, 4.2, 4.7, 5.2)."""

from dataclasses import replace
from typing import Any

import pytest

from mra.core import policy_table
from mra.core.classify import Finding
from mra.core.params import DEFAULT_PARAMS, Kind, RuleParams
from mra.core.pipeline import MerchantRun
from mra.core.policy import (
    Action,
    Determination,
    NoAction,
    NoActionReason,
    PolicyError,
    ProposalPlan,
    Wait,
    approval_requirement,
    decide,
)
from mra.core.policy_table import POLICY_TABLE
from mra.core.records import OrderId
from mra.core.scope import MerchantScope
from mra.workflow.types import DeterminationAnswer
from tests.core.causes_support import scope_of
from tests.core.policy_support import (
    assessment_in,
    decide_in,
    decide_mini,
    line_tuples,
    mini_merchant_run,
    plan_in,
    plan_of,
    rename_provider,
    synthetic_pair,
    wait_in,
    wait_of,
)
from tests.core.test_ac_causes_window import with_line_changed

P = DEFAULT_PARAMS
LINK_ANSWERS = ["ACCEPT_GATEWAY_LINK", "ACCEPT_OMS_LINK"]
FOUR_ANSWERS = ["ACCEPT_GATEWAY_LINK", "ACCEPT_OMS_LINK", "DEFER"]  # the ones a pair accepts
# the answers of the four values: as the core's member, the workflow store's member, a plain string
FORMS = ["core", "store", "string"]


def as_form(name: str, form: str) -> Any:
    """The answer `name` written in one of the three forms."""
    if form == "core":
        return Determination(name)
    if form == "store":
        return DeterminationAnswer(name)
    return str(name)


# --- an answer is read by its value --------------------------------------------------------------


def pair_cases() -> list[tuple[str, str, str]]:
    """(which pair, order, answer) for the mini pair and the synthetic pair with a booked fee."""
    return [
        (pair, order, answer)
        for pair, orders in (("mini", ("ORD-0036", "ORD-0037")), ("synthetic", ("O-K92", "O-3QX")))
        for order in orders
        for answer in FOUR_ANSWERS
    ]


def decide_pair(pair: str, order: str, answer: Any) -> NoAction | Wait | ProposalPlan:
    if pair == "mini":
        return decide_mini(order, determination=answer)
    scope, _, _ = synthetic_pair()
    return decide_in(scope, order, determination=answer)


@pytest.mark.parametrize("form", ["store", "string"])
@pytest.mark.parametrize(("pair", "order", "answer"), pair_cases())
def test_ac4_an_answer_gives_the_same_decision_in_every_form(
    pair: str, order: str, answer: str, form: str
) -> None:
    expected = decide_pair(pair, order, Determination(answer))
    assert decide_pair(pair, order, as_form(answer, form)) == expected


@pytest.mark.parametrize("form", FORMS)
@pytest.mark.parametrize(("pair", "unpaid", "other"), [("mini", "ORD-0036", "ORD-0037")])
def test_ac4_the_gateway_answer_confirms_the_order_the_order_system_linked_in_every_form(
    pair: str, unpaid: str, other: str, form: str
) -> None:
    answer = as_form("ACCEPT_GATEWAY_LINK", form)
    confirmed = decide_pair(pair, unpaid, answer)
    not_confirmed = decide_pair(pair, other, answer)
    assert isinstance(confirmed, ProposalPlan) and isinstance(not_confirmed, ProposalPlan)
    assert Action.COLLECT_FROM_CUSTOMER in confirmed.policy.allowed
    assert Action.COLLECT_FROM_CUSTOMER in not_confirmed.policy.never
    assert not_confirmed.policy.customer_contact_forbidden is True
    # Dr 131 on the confirmed order, Cr 131 on the other (the mini pair has no fee booked)
    assert line_tuples(confirmed.journal_lines) == [
        ("ORD-0036", "131", 150_000, 0),
        ("ORD-0037", "131", 0, 150_000),
    ]


@pytest.mark.parametrize("form", FORMS)
@pytest.mark.parametrize(("pair", "order"), [("mini", "ORD-0036"), ("synthetic", "O-3QX")])
def test_ac4_a_deferred_pair_gets_no_action_in_every_form(pair: str, order: str, form: str) -> None:
    decision = decide_pair(pair, order, as_form("DEFER", form))
    assert isinstance(decision, NoAction)
    assert decision.reason is NoActionReason.DEFERRED


@pytest.mark.parametrize("form", FORMS)
def test_ac4_accept_rules_gives_the_same_plan_in_every_form(form: str) -> None:
    expected = decide_mini("ORD-0017", determination=Determination.ACCEPT_RULES)
    assert decide_mini("ORD-0017", determination=as_form("ACCEPT_RULES", form)) == expected


# the values that are not one of the four answers
REFUSED: list[tuple[str, Any]] = [
    ("the store's accept-agent member", DeterminationAnswer.ACCEPT_AGENT),
    ("the string accept-agent", "ACCEPT_AGENT"),
    ("an unknown string", "ACCEPT_EVERYTHING"),
    ("an empty string", ""),
    ("a lower-case value", "defer"),
    ("an integer", 0),
    ("bytes", b"DEFER"),
    ("a list", ["DEFER"]),
]


@pytest.mark.parametrize("order", ["ORD-0036", "ORD-0037", "ORD-0017"])
@pytest.mark.parametrize(("label", "value"), REFUSED, ids=[label for label, _ in REFUSED])
def test_ac4_a_value_that_is_not_an_answer_is_refused(order: str, label: str, value: Any) -> None:
    with pytest.raises(PolicyError):
        decide_mini(order, determination=value)


# --- inputs that make no sense are a PolicyError, never another exception -----------------------


@pytest.mark.parametrize("bad", [[], 5, None, ("ORD-0043",), {"id": "ORD-0043"}, b"ORD-0043"])
def test_ac2_an_order_id_that_is_not_a_string_is_a_policy_error(bad: Any) -> None:
    run = mini_merchant_run("ORD-0043")
    with pytest.raises(PolicyError):
        decide(run, bad, P)


def test_ac2_evidence_that_belongs_to_another_order_is_a_policy_error() -> None:
    run = mini_merchant_run("ORD-0043")  # merchant C: ORD-0044 is a matched order of the same run
    mine, other = OrderId("ORD-0043"), OrderId("ORD-0044")
    assert run.evidence[other].order_id == other  # precondition
    swapped = replace(run, evidence={**run.evidence, mine: run.evidence[other]})
    with pytest.raises(PolicyError):
        decide(swapped, mine, P)


def reversed_findings_run() -> tuple[MerchantRun, OrderId]:
    run = mini_merchant_run("ORD-0017")
    order = OrderId("ORD-0017")
    a = run.assessments[order]
    flipped = replace(a, findings=tuple(reversed(a.findings)))
    # preconditions: the primary is still the duplicate capture; the first finding is the other
    assert flipped.primary == "DUPLICATE_CAPTURE"
    assert [f.code for f in flipped.findings] == ["CANCEL_NOT_REFUNDED", "DUPLICATE_CAPTURE"]
    return replace(run, assessments={**run.assessments, order: flipped}), order


def test_ac2_a_first_finding_that_is_not_the_primary_cause_is_a_policy_error() -> None:
    run, order = reversed_findings_run()
    with pytest.raises(PolicyError):
        decide(run, order, P)


def test_ac2_a_duplicate_capture_with_no_unrefunded_capture_is_a_policy_error() -> None:
    run = mini_merchant_run("ORD-0008")
    order = OrderId("ORD-0008")
    ev = run.evidence[order]
    assert run.assessments[order].primary == "DUPLICATE_CAPTURE"  # preconditions
    assert len(ev.unrefunded_captures) == 2
    bare = replace(run, evidence={**run.evidence, order: replace(ev, unrefunded_captures=())})
    with pytest.raises(PolicyError):
        decide(bare, order, P)


# --- no negative amount --------------------------------------------------------------------------


def negative_payments_scope() -> MerchantScope:
    scope = scope_of("ORD-0016")
    order = OrderId("ORD-0016")
    return replace(
        scope,
        payments=tuple(
            replace(p, amount_vnd=-p.amount_vnd, net_vnd=-p.net_vnd, fee_vnd=-p.fee_vnd)
            if p.order_id == order
            else p
            for p in scope.payments
        ),
    )


def test_ac5_a_component_amount_below_zero_is_a_policy_error() -> None:
    scope = negative_payments_scope()
    a = assessment_in(scope, "ORD-0016")
    # preconditions: still a cancelled order not refunded, and the customer's money owed back is
    # now negative (the payments are)
    assert a.primary == "CANCEL_NOT_REFUNDED"
    assert a.customer_money_owed_back_vnd == -150_000
    with pytest.raises(PolicyError):
        decide_in(scope, "ORD-0016")


def test_ac5_a_negative_component_beside_a_larger_positive_one_is_a_policy_error() -> None:
    # ORD-0008, a double charge: two captures of 300,000, refund of the second and a book entry
    # (Dr 112 297,360 and Dr 642 2,640 against Cr 3387 300,000)
    real = plan_of("ORD-0008")
    assert [(c.kind, c.amount_vnd) for c in real.components] == [
        (Action.REFUND_CUSTOMER, 300_000),
        (Action.BOOK_CORRECTION, 300_000),
    ]
    # the fact sheet of the run with the second unrefunded capture's amount set to -100,000: the
    # refund is then -100,000 and the book entry, built from the other records, stays 300,000, so
    # the plan has a negative component beside a larger positive one and its sum is 200,000
    order = OrderId("ORD-0008")
    run = mini_merchant_run("ORD-0008")
    evidence = run.evidence[order]
    assert [p.amount_vnd for p in evidence.unrefunded_captures] == [300_000, 300_000]
    first, second = evidence.unrefunded_captures
    altered = replace(
        run,
        evidence={
            **run.evidence,
            order: replace(
                evidence,
                unrefunded_captures=(first, replace(second, amount_vnd=-100_000)),
            ),
        },
    )
    assert run.assessments[order].primary == "DUPLICATE_CAPTURE"
    with pytest.raises(PolicyError, match="below 0"):
        decide(altered, order, DEFAULT_PARAMS)


def test_ac5_the_same_order_with_its_real_payments_is_planned() -> None:
    plan = plan_of("ORD-0016")
    assert [c.amount_vnd for c in plan.components] == [150_000]


@pytest.mark.parametrize("changes_books", [False, True])
def test_ac5_a_negative_action_amount_has_no_approval_requirement(changes_books: bool) -> None:
    with pytest.raises(PolicyError):
        approval_requirement(-1, changes_books, P)


@pytest.mark.parametrize("changes_books", [False, True])
def test_ac5_an_action_amount_of_zero_is_accepted(changes_books: bool) -> None:
    got = approval_requirement(0, changes_books, P)
    assert got.approvals_required == (2 if changes_books else 1)


# --- the owner is a plain token ------------------------------------------------------------------


def with_owner(owner: str) -> MerchantScope:
    scope = scope_of("ORD-0010")  # fee not accrued: the catalogue names the owner
    rows = tuple(
        replace(row, default_owner=owner) if row.root_cause_code == "FEE_NOT_ACCRUED" else row
        for row in scope.reference.root_causes
    )
    return replace(scope, reference=replace(scope.reference, root_causes=rows))


@pytest.mark.parametrize("bad", ["pay ops", "pay{ops", "pay\nops", "{{owner}}", "pay/ops", "ops'"])
def test_ac5_an_owner_that_is_not_a_plain_token_is_a_policy_error(bad: str) -> None:
    with pytest.raises(PolicyError):
        decide_in(with_owner(bad), "ORD-0010")


def test_ac5_a_plain_owner_is_used() -> None:
    plan = plan_in(with_owner("ops_team.2:a-b"), "ORD-0010")
    assert plan.owner_team == "ops_team.2:a-b"
    assert [c.owner_team for c in plan.components] == ["ops_team.2:a-b"]


# --- a token has a length limit ------------------------------------------------------------------


def test_ac5_the_identifier_length_limit_is_a_parameter_of_48_with_a_source() -> None:
    param = P.identifier_max_length
    assert param.value == 48
    assert param.kind is Kind.OURS
    assert param.source.strip()


def late_claim_with_provider(code: str) -> MerchantScope:
    return rename_provider(scope_of("ORD-0033"), "VNPAY", code)


def test_ac5_a_provider_code_of_48_characters_is_accepted() -> None:
    plan = plan_in(late_claim_with_provider("P" * 48), "ORD-0033")
    assert plan.components[0].recipient_ref == "P" * 48


def test_ac5_a_provider_code_of_49_characters_is_refused() -> None:
    with pytest.raises(PolicyError):
        decide_in(late_claim_with_provider("P" * 49), "ORD-0033")


def with_limit(value: int) -> RuleParams:
    return replace(P, identifier_max_length=replace(P.identifier_max_length, value=value))


def test_ac5_changing_the_parameter_moves_the_limit() -> None:
    # every token of ORD-0033 is 12 characters or fewer: the order id and its records are 8, the
    # owner "payment_ops" is 11
    p = with_limit(12)
    assert plan_in(late_claim_with_provider("P" * 12), "ORD-0033", p=p).components[0].recipient_ref
    with pytest.raises(PolicyError):
        decide_in(late_claim_with_provider("P" * 13), "ORD-0033", p=p)
    # and a limit above the default lets a longer code through
    roomy = replace(P, identifier_max_length=replace(P.identifier_max_length, value=80))
    plan = plan_in(late_claim_with_provider("P" * 70), "ORD-0033", p=roomy)
    assert plan.components[0].recipient_ref == "P" * 70


def test_ac5_an_owner_of_48_characters_is_accepted_and_one_of_49_is_refused() -> None:
    assert plan_in(with_owner("o" * 48), "ORD-0010").owner_team == "o" * 48
    with pytest.raises(PolicyError):
        decide_in(with_owner("o" * 49), "ORD-0010")


def test_ac5_the_limit_applies_to_the_owner_of_a_plan() -> None:
    # "payment_ops" has 11 characters and every other token of the order is shorter
    assert plan_in(scope_of("ORD-0033"), "ORD-0033", p=with_limit(11)).owner_team == "payment_ops"
    with pytest.raises(PolicyError):
        decide_in(scope_of("ORD-0033"), "ORD-0033", p=with_limit(10))


def test_ac5_the_limit_applies_to_the_owner_of_a_wait() -> None:
    # the wait's owner "merchant_finance" has 16 characters; the order id and its records have 8
    assert isinstance(decide_mini("ORD-0028", p=with_limit(16)), Wait)
    with pytest.raises(PolicyError):
        decide_mini("ORD-0028", p=with_limit(15))


# --- the pair before an answer needs only its own order ------------------------------------------


@pytest.mark.parametrize(("order", "missing"), [("ORD-0036", "ORD-0037"), ("ORD-0037", "ORD-0036")])
def test_ac4_a_run_that_lacks_the_other_order_still_gives_the_review(
    order: str, missing: str
) -> None:
    run = mini_merchant_run(order)
    assert OrderId(missing) in run.evidence  # precondition
    alone = replace(run, evidence={k: v for k, v in run.evidence.items() if k != OrderId(missing)})
    got = decide(alone, OrderId(order), P)
    assert isinstance(got, ProposalPlan)
    assert [(c.kind, c.amount_vnd) for c in got.components] == [(Action.INTERNAL_REVIEW, 150_000)]
    assert got.needs_person is True
    assert got.determination_subject is not None


@pytest.mark.parametrize("answer", LINK_ANSWERS)
@pytest.mark.parametrize(("order", "missing"), [("ORD-0036", "ORD-0037"), ("ORD-0037", "ORD-0036")])
def test_ac4_after_a_link_answer_a_missing_other_order_is_a_policy_error(
    order: str, missing: str, answer: str
) -> None:
    run = mini_merchant_run(order)
    alone = replace(run, evidence={k: v for k, v in run.evidence.items() if k != OrderId(missing)})
    with pytest.raises(PolicyError):
        decide(alone, OrderId(order), P, determination=Determination(answer))


# --- a book entry is sized by the primary finding's own gap --------------------------------------


def two_gaps_scope() -> MerchantScope:
    """ORD-0018 (withholding not booked, gap 3,000) with its commission of 16,000 also not booked:
    the commission is primary by the precedence, the withholding follows."""
    scope = scope_of("ORD-0018")
    order = OrderId("ORD-0018")
    row = scope.receivables[order]
    assert (row.commission_booked_vnd, row.open_ar_vnd) == (16_000, 3_000)  # the mini rows
    return replace(
        scope,
        receivables={
            **scope.receivables,
            order: replace(row, commission_booked_vnd=0, open_ar_vnd=19_000),
        },
    )


def test_ac4_a_book_entry_carries_the_primary_findings_gap_only() -> None:
    scope = two_gaps_scope()
    a = assessment_in(scope, "ORD-0018")
    # preconditions: two findings, two gaps, the assessment's gap is their sum
    assert [(f.code, f.book_gap_vnd) for f in a.findings] == [
        ("COMMISSION_NOT_ACCRUED", 16_000),
        ("WITHHOLDING_NOT_ACCRUED", 3_000),
    ]
    assert a.book_gap_vnd == 19_000
    plan = plan_in(scope, "ORD-0018")
    assert [(c.kind, c.amount_vnd) for c in plan.components] == [(Action.BOOK_CORRECTION, 16_000)]
    # Dr 6422 gap, Cr 131 gap, the primary's account and the primary's gap
    assert line_tuples(plan.journal_lines) == [
        ("ORD-0018", "131", 0, 16_000),
        ("ORD-0018", "6422", 16_000, 0),
    ]
    assert plan.action_amount_vnd == 16_000
    assert plan.facts.amounts["book_gap_vnd"] == 16_000
    assert [(u.finding_id, u.code) for u in plan.uncovered] == [
        (a.findings[1].finding_id, "WITHHOLDING_NOT_ACCRUED")
    ]
    assert plan.needs_person is True


def run_with_primary_gap(gap: int | None) -> tuple[MerchantRun, OrderId]:
    """The mini run with the fee-not-accrued finding of ORD-0010 carrying another gap."""
    run = mini_merchant_run("ORD-0010")
    order = OrderId("ORD-0010")
    a = run.assessments[order]
    assert a.findings[0].code == "FEE_NOT_ACCRUED" and a.findings[0].book_gap_vnd == 2_200
    first: Finding = replace(a.findings[0], book_gap_vnd=gap)
    changed = replace(a, findings=(first, *a.findings[1:]))
    return replace(run, assessments={**run.assessments, order: changed}), order


@pytest.mark.parametrize("gap", [None, 0, -1, -2_200])
def test_ac4_a_book_gap_cause_whose_primary_finding_has_no_positive_gap_is_a_policy_error(
    gap: int | None,
) -> None:
    run, order = run_with_primary_gap(gap)
    with pytest.raises(PolicyError):
        decide(run, order, P)


def test_ac4_the_same_run_with_its_real_gap_is_planned() -> None:
    run, order = run_with_primary_gap(2_200)
    plan = decide(run, order, P)
    assert isinstance(plan, ProposalPlan)
    assert [c.amount_vnd for c in plan.components] == [2_200]


# --- no row is written twice ---------------------------------------------------------------------


def test_ac8_a_waits_owner_and_policy_are_the_in_transit_rows() -> None:
    row = POLICY_TABLE["IN_TRANSIT"]
    w = wait_of("ORD-0028")
    assert w.owner_team == row.owner_team
    assert w.policy.allowed == row.allowed
    assert w.policy.required == row.required
    assert w.policy.one_of == row.one_of
    assert set(w.policy.never) == set(row.never)
    assert w.policy.customer_contact_forbidden is row.customer_contact_forbidden
    assert w.policy.wait_only is True


def test_ac8_a_wait_under_another_primary_has_the_same_owner_and_policy() -> None:
    row = POLICY_TABLE["IN_TRANSIT"]
    scope = with_line_changed(scope_of("ORD-0007"), "ORD-0007", "payment_fee", -3_000)
    w = wait_in(scope, "ORD-0007")
    assert w.cause_code == "FEE_OVERCHARGE"
    assert w.owner_team == row.owner_team
    assert (w.policy.allowed, w.policy.required) == (row.allowed, row.required)
    assert set(w.policy.never) == set(row.never)


def test_ac8_the_table_exposes_no_separate_owner_for_the_wait() -> None:
    assert not hasattr(policy_table, "WAIT_OWNER")


def test_ac8_the_table_has_no_second_name_for_a_row_key() -> None:
    # the constant for the mis-linked row's key, if there is one, is the core's own name for it
    assert not hasattr(policy_table, "MAPPING_ERROR")


def test_ac8_the_not_assessed_policy_is_its_rows() -> None:
    row = POLICY_TABLE["NOT_ASSESSED"]
    scope = replace(scope_of("ORD-0025"), cash_days=())
    got = decide_in(scope, "ORD-0025")
    assert isinstance(got, NoAction)
    assert set(got.policy.never) == set(row.never)
    assert got.policy.allowed == row.allowed
    assert got.policy.customer_contact_forbidden is row.customer_contact_forbidden
