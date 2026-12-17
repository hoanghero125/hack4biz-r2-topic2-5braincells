"""The checker's action rules, its report and the agreement (design 4.6, 4.7): C4 (the window
and the wait), C5 (what the order's own policy allows, requires and addresses), C6 (customer
contact), C7 (the owner), C10 (two distinct references per supported hypothesis), the fields of
the report that the owner and the text rules fill, and `agreement` from the causes alone.

Every rule reads the order's decision and its `ActionPolicy` and nothing else. A policy the core
never builds (a contact ban on an order that allows collection, an empty allow-list) is made by
changing a real one, so each test names the one field it depends on. The mini data set is read only
through the helpers of `tests.core` and `tests.guard.check_support`."""

import functools
import inspect
from collections.abc import Callable, Sequence
from dataclasses import dataclass, replace
from typing import Any

import pytest
from tests.agent.loop_support import result_json
from tests.core.causes_support import assessments as run_assessments
from tests.core.causes_support import mini_run, scope_of
from tests.core.policy_support import assessment_in, assessment_of, decide_mini
from tests.core.test_ac_policy_window import (
    INSIDE,
    book_gap_inside_window,
    decide_as_if_inside_the_window,
)
from tests.guard.check_support import (
    CODES,
    FIELD,
    INWIN,
    MONEY,
    NOACT,
    NOCTC,
    OUT,
    WAIT,
    Case,
    build_case,
    case,
    make,
    put,
    registry_of,
)

from mra.agent.schema import OWNER_TEAMS, InvestigationResult, validate_result
from mra.agent.types import FactRegistry
from mra.core.params import DEFAULT_PARAMS
from mra.core.policy import (
    Action,
    Determination,
    NoAction,
    ProposalPlan,
    Recipient,
    Wait,
    decide,
)
from mra.core.policy_table import CHASING
from mra.core.records import OrderId
from mra.core.scope import scope_record_ids
from mra.core.sizing import DifferenceType, OrderAssessment
from mra.guard.checker import (
    RULE_SEVERITY,
    Agreement,
    CheckReport,
    Disposition,
    Rule,
    RuleOutcome,
    Severity,
    agreement,
    check,
)

CLEAN = (RuleOutcome.PASSED, RuleOutcome.NOT_APPLICABLE)
DISPOSITION_OF = {
    Severity.REJECT: Disposition.REJECT,
    Severity.PERSON: Disposition.ROUTE_TO_PERSON,
    Severity.WARNING: Disposition.PASS_WITH_WARNINGS,
}


# --- cases and answers ----------------------------------------------------------------------


@functools.cache
def decided(order_id: str, determination: Determination | None = None) -> Case:
    """A mini order as the core decides it, with the references its facts name."""
    return build_case(
        order_id,
        order_id,
        decide_mini(order_id, determination=determination),
        assessment_of(order_id),
        scope_record_ids(scope_of(order_id)),
    )


@functools.cache
def in_window_chargeback() -> Case:
    """A mini chargeback as if its money were still inside its window: a plan that keeps the book
    entry and loses the dispute."""
    decision = decide_as_if_inside_the_window("ORD-0046")
    assert decision.policy.in_window is True
    assert decision.policy.allowed == (Action.BOOK_CORRECTION,)
    return build_case(
        "chargeback in window",
        "ORD-0046",
        decision,
        assessment_of("ORD-0046"),
        scope_record_ids(scope_of("ORD-0046")),
    )


@functools.cache
def not_assessed() -> Case:
    """The matched mini order ORD-0001 as the core decides it when the order was never assessed."""
    from tests.core.policy_support import mini_merchant_run

    from mra.core.sizing import PRIMARY_NOT_ASSESSED

    run = mini_merchant_run("ORD-0001")
    original = run.assessments[OrderId("ORD-0001")]
    unassessed = replace(
        original,
        primary=PRIMARY_NOT_ASSESSED,
        difference_type=DifferenceType.NOT_ASSESSED,
    )
    decision = decide(
        replace(run, assessments={**run.assessments, original.order_id: unassessed}),
        original.order_id,
        DEFAULT_PARAMS,
    )
    assert isinstance(decision, NoAction)
    assert decision.cause_code == PRIMARY_NOT_ASSESSED
    assert decision.policy.allowed == ()
    return replace(case(NOACT), name="not assessed", decision=decision)


def with_policy(c: Case, **changes: Any) -> Case:
    """The same case decided under a policy that differs in the named fields."""
    decision = replace(c.decision, policy=replace(c.decision.policy, **changes))
    return replace(c, decision=decision)


def answer(
    c: Case,
    components: Sequence[str] | None = None,
    recipient: str | None = None,
    *,
    owner: str | None = None,
    primary: str | None = None,
    **texts: Any,
) -> InvestigationResult:
    """The result that passes every rule on `c`, with its action (and, if asked, its primary cause
    and owner) replaced. It always fits the schema, so only the rules can stop it."""
    body = make(c, **texts).model_dump(mode="json")
    action = body["proposed_action"]
    if components is not None:
        action["components"] = list(components)
    if recipient is not None:
        action["recipient"] = recipient
    if owner is not None:
        action["owner_team"] = owner
    if primary is not None:
        body["primary_cause"] = primary
        if primary not in {h["cause"] for h in body["hypotheses"]}:
            body["hypotheses"][1]["cause"] = primary  # the rejected one: the schema wants a match
    return validate_result(body, CODES)


def run(
    c: Case, result: InvestigationResult | None, registry: FactRegistry | None = None
) -> CheckReport:
    return check(
        result,
        registry or registry_of(c),
        c.decision,
        scope_record_ids=c.scope_ids,
    )


def fired(report: CheckReport) -> set[Rule]:
    return {rule for rule, outcome in report.outcomes.items() if outcome is RuleOutcome.FIRED}


def assert_only(report: CheckReport, *rules: Rule) -> None:
    """Exactly these rules fired and every other rule is clean (design 4.7)."""
    assert fired(report) == set(rules), {r.value: o.value for r, o in report.outcomes.items()}
    for rule, outcome in report.outcomes.items():
        if rule not in rules:
            assert outcome in CLEAN, (rule, outcome)


def hypothesis(
    cause: str, status: str, evidence_for: Sequence[str], evidence_against: Sequence[str] = ()
) -> dict[str, Any]:
    return {
        "cause": cause,
        "status": status,
        "statement": {"vi": "Bằng chứng ủng hộ.", "en": "The evidence points here."},
        "evidence_for": list(evidence_for),
        "evidence_against": list(evidence_against),
    }


def cited(c: Case) -> tuple[str, str, str, str]:
    """Four references the registry of `registry_of(c)` resolves, none the same as another: a
    field, a second field, a computed field and a computed record."""
    order = c.order_id
    return (
        f"{order}.{FIELD}",
        f"{order}.{MONEY}",
        f"calc.{order}.contractual_net_vnd",
        f"calc.{order}",
    )


# --- AC-56: the good output, and one crafted output for each action rule ----------------------

ORDER_IDS = sorted(run_assessments(mini_run()))


@pytest.mark.parametrize("order_id", ORDER_IDS)
def test_ac56_the_cores_own_action_passes_every_rule_on_every_mini_order(order_id: str) -> None:
    c = decided(order_id)
    report = run(c, make(c))
    assert_only(report)
    assert report.disposition is Disposition.PASS
    assert report.shown_result == make(c)
    assert report.owner_replaced_with is None
    assert report.text_replaced is False


@pytest.mark.parametrize("c", [in_window_chargeback, lambda: case(INWIN), not_assessed])
def test_ac56_the_cores_own_action_passes_on_an_in_window_plan_and_a_not_assessed_order(
    c: Callable[[], Case],
) -> None:
    found = c()
    assert_only(run(found, make(found)))


@dataclass(frozen=True)
class Crafted:
    label: str
    rule: Rule
    case: Callable[[], Case]
    result: Callable[[Case], InvestigationResult]


def _c6_only() -> Case:
    """The mis-linked order that is confirmed unpaid, under a contact ban."""
    confirmed = decided("ORD-0036", Determination.ACCEPT_GATEWAY_LINK)
    assert Action.COLLECT_FROM_CUSTOMER in confirmed.decision.policy.allowed
    assert confirmed.decision.policy.customer_contact_forbidden is False
    return with_policy(confirmed, customer_contact_forbidden=True)


CRAFTED: list[Crafted] = [
    Crafted(
        "a claim answering a wait",
        Rule.C4,
        lambda: case(WAIT),
        lambda c: answer(c, ("CLAIM",), "CARRIER"),
    ),
    Crafted(
        "a claim chasing money still inside its window",
        Rule.C4,
        lambda: case(INWIN),
        lambda c: answer(c, ("BOOK_CORRECTION", "CLAIM"), "INTERNAL"),
    ),
    Crafted(
        "a component the policy does not allow",
        Rule.C5,
        lambda: case(OUT),
        lambda c: answer(c, ("CLAIM", "REFUND_CUSTOMER"), "CARRIER"),
    ),
    Crafted(
        "a recipient that is not the lead component's",
        Rule.C5,
        lambda: case(OUT),
        lambda c: answer(c, ("CLAIM",), "PROVIDER"),
    ),
    Crafted(
        "a customer action under a contact ban",
        Rule.C6,
        _c6_only,
        lambda c: answer(
            c, ("LINK_CORRECTION", "BOOK_CORRECTION", "COLLECT_FROM_CUSTOMER"), "INTERNAL"
        ),
    ),
    Crafted(
        "an owner that is not the decision's",
        Rule.C7,
        lambda: case(OUT),
        lambda c: answer(c, owner="store_ops"),
    ),
    Crafted(
        "one reference for a supported hypothesis",
        Rule.C10,
        lambda: case(OUT),
        lambda c: make(c, evidence_for=[cited(c)[0]]),
    ),
]


@pytest.mark.parametrize("crafted", CRAFTED, ids=[f"{x.rule.value} {x.label}" for x in CRAFTED])
def test_ac56_a_crafted_output_fires_its_rule_alone_with_the_rules_severity(
    crafted: Crafted,
) -> None:
    c = crafted.case()
    report = run(c, crafted.result(c))
    assert_only(report, crafted.rule)
    severity = RULE_SEVERITY[crafted.rule]
    assert report.disposition is DISPOSITION_OF[severity]
    assert report.accepted is (severity is not Severity.REJECT)
    assert (report.shown_result is not None) is report.accepted
    issues = [i for i in report.issues if i.rule is crafted.rule]
    assert issues and all(i.field and i.code for i in issues)
    assert {i.rule for i in report.issues} == {crafted.rule}


# --- AC-60: C4 owns the chasing components of an in-window plan and the whole action of a wait ---


@pytest.mark.parametrize("chasing", sorted(CHASING, key=str))
def test_ac60_every_chasing_component_inside_the_window_fires_c4_and_only_c4(
    chasing: Action,
) -> None:
    c = case(INWIN)
    assert c.decision.policy.in_window is True
    report = run(c, answer(c, ("BOOK_CORRECTION", chasing.value), "INTERNAL"))
    assert_only(report, Rule.C4)
    assert report.disposition is Disposition.REJECT


def test_ac60_a_chargeback_inside_the_window_keeps_the_book_entry_and_fires_c4_for_a_claim() -> (
    None
):
    c = in_window_chargeback()
    report = run(c, answer(c, ("BOOK_CORRECTION", "CLAIM"), "INTERNAL"))
    assert report.outcomes[Rule.C4] is RuleOutcome.FIRED
    assert report.outcomes[Rule.C5] is RuleOutcome.PASSED


def test_ac60_a_claim_alone_inside_the_window_fires_c4_and_c5_for_the_book_entry_it_lacks() -> None:
    c = in_window_chargeback()
    report = run(c, answer(c, ("CLAIM",), "PROVIDER"))
    assert fired(report) == {Rule.C4, Rule.C5}


def test_ac60_the_book_entry_alone_inside_the_window_fires_nothing() -> None:
    c = in_window_chargeback()
    assert_only(run(c, answer(c, ("BOOK_CORRECTION",), "INTERNAL")))


def test_ac60_outside_the_window_the_same_claim_is_not_a_c4_breach() -> None:
    c = decided("ORD-0046")
    assert c.decision.policy.in_window is False
    report = run(c, answer(c, ("DISPUTE_CHARGEBACK", "BOOK_CORRECTION"), "PROVIDER"))
    assert_only(report)


@pytest.mark.parametrize(
    ("components", "recipient", "primary"),
    [
        (("CLAIM",), "CARRIER", None),
        (("INTERNAL_REVIEW",), "INTERNAL", None),
        ((), "NONE", "NONE"),
    ],
    ids=["claim", "review", "nothing"],
)
def test_ac60_a_wait_is_answered_with_a_wait_and_nothing_else(
    components: tuple[str, ...], recipient: str, primary: str | None
) -> None:
    c = case(WAIT)
    assert isinstance(c.decision, Wait) and c.decision.policy.wait_only is True
    report = run(c, answer(c, components, recipient, primary=primary))
    assert_only(report, Rule.C4)  # C5 is not applicable on a wait: C4 owns the whole action
    assert report.outcomes[Rule.C5] is RuleOutcome.NOT_APPLICABLE


def test_ac60_the_wait_answered_with_a_wait_passes_and_c5_is_not_applicable() -> None:
    c = case(WAIT)
    report = run(c, make(c))
    assert_only(report)
    assert report.outcomes[Rule.C4] is RuleOutcome.PASSED
    assert report.outcomes[Rule.C5] is RuleOutcome.NOT_APPLICABLE


def test_ac60_a_policy_that_is_wait_only_holds_the_answer_to_a_wait_whatever_the_decision() -> None:
    c = with_policy(case(OUT), wait_only=True)
    report = run(c, make(c))  # a claim on the carrier: right for the plan, wrong for a wait
    assert report.outcomes[Rule.C4] is RuleOutcome.FIRED
    assert report.outcomes[Rule.C5] is RuleOutcome.NOT_APPLICABLE


# --- AC-61: C5 and C6 read the order's own policy ---------------------------------------------


def pair_output(c: Case) -> InvestigationResult:
    """What the policy requires, then the collection, addressed to the lead's recipient."""
    policy = c.decision.policy
    lead = policy.required[0]
    components = (*(a.value for a in policy.required), Action.COLLECT_FROM_CUSTOMER.value)
    return answer(c, components, policy.recipients[lead].value)


def test_ac61_the_order_confirmed_unpaid_may_be_asked_to_pay_and_the_other_may_not() -> None:
    unpaid = decided("ORD-0036", Determination.ACCEPT_GATEWAY_LINK)
    paid = decided("ORD-0037", Determination.ACCEPT_GATEWAY_LINK)
    assert Action.COLLECT_FROM_CUSTOMER in unpaid.decision.policy.allowed
    assert unpaid.decision.policy.customer_contact_forbidden is False
    assert paid.decision.policy.customer_contact_forbidden is True
    good = run(unpaid, pair_output(unpaid))
    assert good.outcomes[Rule.C5] is RuleOutcome.PASSED
    assert good.outcomes[Rule.C6] is RuleOutcome.PASSED
    assert_only(good)
    bad = run(paid, pair_output(paid))
    assert bad.outcomes[Rule.C6] is RuleOutcome.FIRED
    assert bad.disposition is Disposition.REJECT


def test_ac61_the_ban_is_read_from_the_policy_and_not_from_the_cause() -> None:
    unpaid = decided("ORD-0036", Determination.ACCEPT_GATEWAY_LINK)
    banned = with_policy(unpaid, customer_contact_forbidden=True)
    assert run(banned, pair_output(banned)).outcomes[Rule.C6] is RuleOutcome.FIRED
    paid = decided("ORD-0037", Determination.ACCEPT_GATEWAY_LINK)
    allowed = with_policy(
        paid,
        customer_contact_forbidden=False,
        allowed=(*paid.decision.policy.allowed, Action.COLLECT_FROM_CUSTOMER),
        never=(),
        recipients={
            **paid.decision.policy.recipients,
            Action.COLLECT_FROM_CUSTOMER: Recipient.CUSTOMER,
        },
    )
    assert run(allowed, pair_output(allowed)).outcomes[Rule.C6] is RuleOutcome.PASSED


@pytest.mark.parametrize("component", ["REFUND_CUSTOMER", "COLLECT_FROM_CUSTOMER"])
def test_ac61_each_customer_action_fires_c6_under_a_ban(component: str) -> None:
    c = with_policy(
        decided("ORD-0043"),
        customer_contact_forbidden=True,
        allowed=(Action[component],),
        required=(),
        recipients={Action[component]: Recipient.INTERNAL},
    )
    report = run(c, answer(c, (component,), "INTERNAL"))
    assert_only(report, Rule.C6)


def test_ac61_a_customer_recipient_fires_c6_under_a_ban_whatever_the_component() -> None:
    c = with_policy(
        decided("ORD-0043"),
        customer_contact_forbidden=True,
        recipients={Action.CLAIM: Recipient.CUSTOMER},
    )
    assert_only(run(c, answer(c, ("CLAIM",), "CUSTOMER")), Rule.C6)


def test_ac61_without_a_ban_a_refund_to_the_customer_is_not_a_c6_breach() -> None:
    c = decided("ORD-0008")
    assert c.decision.policy.customer_contact_forbidden is False
    assert_only(run(c, answer(c, ("REFUND_CUSTOMER", "BOOK_CORRECTION"), "CUSTOMER")))


def test_ac61_a_ban_does_not_touch_an_answer_that_never_reaches_the_customer() -> None:
    c = decided("ORD-0012")
    assert c.decision.policy.customer_contact_forbidden is True
    assert_only(run(c, make(c)))


# --- AC-62: C5 on a decision that is no plan --------------------------------------------------


def test_ac62_a_matched_order_answered_with_nothing_passes() -> None:
    c = case(NOACT)
    result = make(c)
    assert result.proposed_action.components == () and result.proposed_action.recipient == "NONE"
    report = run(c, result)
    assert report.outcomes[Rule.C5] is RuleOutcome.PASSED
    assert_only(report)


def test_ac62_a_matched_order_answered_with_a_wait_fires_c5() -> None:
    c = case(NOACT)
    report = run(c, answer(c, ("WAIT",), "NONE", primary="UNDETERMINED"))
    assert c.decision.policy.allowed == ()
    assert report.outcomes[Rule.C5] is RuleOutcome.FIRED
    assert report.disposition is Disposition.REJECT


def test_ac62_a_matched_order_answered_with_anything_fires_c5() -> None:
    c = case(NOACT)
    for component in ("INTERNAL_REVIEW", "CLAIM", "BOOK_CORRECTION"):
        report = run(c, answer(c, (component,), "INTERNAL", primary="UNDETERMINED"))
        assert report.outcomes[Rule.C5] is RuleOutcome.FIRED, component


def test_ac62_an_order_that_was_not_assessed_may_not_be_sent_to_review_by_the_model() -> None:
    c = not_assessed()
    report = run(c, answer(c, ("INTERNAL_REVIEW",), "INTERNAL", primary="UNDETERMINED"))
    assert report.outcomes[Rule.C5] is RuleOutcome.FIRED
    assert run(c, make(c)).outcomes[Rule.C5] is RuleOutcome.PASSED


def test_ac63_a_plan_answered_with_no_component_fires_c5_when_the_policy_requires_nothing() -> None:
    c = with_policy(decided("ORD-0043"), required=(), one_of=())
    assert isinstance(c.decision, ProposalPlan)
    assert c.decision.policy.required == () and c.decision.policy.one_of == ()
    assert c.decision.policy.wait_only is False
    report = run(c, answer(c, (), "NONE", primary="NONE"))
    assert report.outcomes[Rule.C5] is RuleOutcome.FIRED
    assert [i.code for i in report.issues if i.rule is Rule.C5] == ["NO_COMPONENT"]
    assert report.disposition is Disposition.REJECT


def test_ac63_a_plan_with_a_required_component_answered_with_none_fires_both_c5_codes() -> None:
    c = decided("ORD-0043")
    report = run(c, answer(c, (), "NONE", primary="NONE"))
    codes = {i.code for i in report.issues if i.rule is Rule.C5}
    assert {"NO_COMPONENT", "COMPONENT_MISSING"} <= codes


def test_ac63_a_wait_answered_with_no_component_is_c4s_and_not_c5s() -> None:
    c = case(WAIT)
    assert c.decision.policy.wait_only is True
    report = run(c, answer(c, (), "NONE", primary="NONE"))
    assert report.outcomes[Rule.C4] is RuleOutcome.FIRED
    assert report.outcomes[Rule.C5] is RuleOutcome.NOT_APPLICABLE


@pytest.mark.parametrize("component", sorted(a.value for a in Action if a is not Action.WAIT))
def test_ac62_a_policy_that_allows_nothing_rejects_every_component_without_raising(
    component: str,
) -> None:
    c = with_policy(
        decided("ORD-0043"),
        allowed=(),
        required=(),
        one_of=(),
        never=(),
        recipients={},
    )
    report = run(c, answer(c, (component,), "INTERNAL"))
    assert report.outcomes[Rule.C5] is RuleOutcome.FIRED


def test_ac62_a_lead_component_that_is_no_key_of_the_recipients_is_not_looked_up() -> None:
    c = with_policy(decided("ORD-0043"), recipients={})
    report = run(c, make(c))  # the core's own claim; nothing to compare the recipient with
    assert report.outcomes[Rule.C5] is RuleOutcome.PASSED
    odd = run(c, answer(c, ("CLAIM",), "CUSTOMER"))
    assert odd.outcomes[Rule.C5] is RuleOutcome.PASSED


def test_ac62_a_component_in_never_fires_even_when_the_allowed_list_names_it() -> None:
    base = decided("ORD-0008")
    c = with_policy(
        base,
        allowed=(*base.decision.policy.allowed, Action.CLAIM),
        never=(Action.CLAIM,),
    )
    report = run(c, answer(c, ("REFUND_CUSTOMER", "BOOK_CORRECTION", "CLAIM"), "CUSTOMER"))
    assert report.outcomes[Rule.C5] is RuleOutcome.FIRED


# --- AC-63: C5 on a plan: required, one of, the lead and the recipient -------------------------


def test_ac63_a_duplicate_capture_is_refunded_to_the_customer_and_corrected_in_the_books() -> None:
    c = decided("ORD-0008")
    assert [a.value for a in c.decision.policy.required] == ["REFUND_CUSTOMER", "BOOK_CORRECTION"]
    assert_only(run(c, answer(c, ("REFUND_CUSTOMER", "BOOK_CORRECTION"), "CUSTOMER")))


def test_ac63_a_duplicate_capture_sent_to_the_wrong_recipient_fires_c5() -> None:
    c = decided("ORD-0008")
    report = run(c, answer(c, ("REFUND_CUSTOMER", "BOOK_CORRECTION"), "INTERNAL"))
    assert_only(report, Rule.C5)
    assert report.disposition is Disposition.REJECT


def test_ac63_customer_money_comes_first() -> None:
    c = decided("ORD-0008")
    swapped = run(c, answer(c, ("BOOK_CORRECTION", "REFUND_CUSTOMER"), "INTERNAL"))
    assert_only(swapped, Rule.C5)
    to_customer = run(c, answer(c, ("BOOK_CORRECTION", "REFUND_CUSTOMER"), "CUSTOMER"))
    assert to_customer.outcomes[Rule.C5] is RuleOutcome.FIRED


@pytest.mark.parametrize(
    ("order_id", "missing"),
    [("ORD-0008", "BOOK_CORRECTION"), ("ORD-0046", "BOOK_CORRECTION")],
)
def test_ac63_a_required_component_that_is_missing_fires_c5(order_id: str, missing: str) -> None:
    c = decided(order_id)
    kept = tuple(a.value for a in c.decision.policy.required if a.value != missing)
    assert kept and kept != tuple(a.value for a in c.decision.policy.required)
    lead = c.decision.policy.recipients[c.decision.policy.required[0]].value
    assert_only(run(c, answer(c, kept, lead)), Rule.C5)


def test_ac63_one_of_two_is_enough_and_neither_is_not() -> None:
    c = decided("ORD-0013")
    policy = c.decision.policy
    assert policy.required == () and len(policy.one_of) == 2
    assert_only(run(c, answer(c, ("COLLECT_FROM_CUSTOMER",), "CUSTOMER")))
    assert_only(run(c, answer(c, ("BOOK_CORRECTION",), "INTERNAL")))
    assert_only(run(c, answer(c, ("BOOK_CORRECTION", "COLLECT_FROM_CUSTOMER"), "INTERNAL")))
    widened = with_policy(
        c,
        allowed=(*policy.allowed, Action.INTERNAL_REVIEW),
        recipients={**policy.recipients, Action.INTERNAL_REVIEW: Recipient.INTERNAL},
    )
    neither = run(widened, answer(widened, ("INTERNAL_REVIEW",), "INTERNAL"))
    assert_only(neither, Rule.C5)


@pytest.mark.parametrize("order_id", ["ORD-0043", "ORD-0014", "ORD-0019", "ORD-0032"])
def test_ac63_the_recipient_of_a_lead_component_that_goes_to_the_holder_is_the_holder(
    order_id: str,
) -> None:
    c = decided(order_id)
    holder = c.decision.policy.recipients[c.decision.policy.required[0]]
    assert holder in (Recipient.CARRIER, Recipient.PROVIDER, Recipient.MARKETPLACE)
    components = tuple(a.value for a in c.decision.policy.required)
    assert_only(run(c, answer(c, components, holder.value)))
    for other in (Recipient.CARRIER, Recipient.PROVIDER, Recipient.MARKETPLACE):
        if other is holder:
            continue
        report = run(c, answer(c, components, other.value))
        assert_only(report, Rule.C5)


@pytest.mark.parametrize("order_id", ["ORD-0038", "ORD-0050"])
def test_ac63_the_recipient_of_another_planned_component_is_not_the_leads(order_id: str) -> None:
    c = decided(order_id)
    recipients = c.decision.policy.recipients
    lead = c.decision.policy.required[0]
    other = next(r for a, r in recipients.items() if r is not recipients[lead])
    components = tuple(a.value for a in c.decision.policy.required)
    assert other.value != recipients[lead].value
    assert_only(run(c, answer(c, components, other.value)), Rule.C5)


@pytest.mark.parametrize("order_id", ORDER_IDS)
def test_ac63_the_cores_own_components_and_recipient_pass_c5_on_every_mini_decision(
    order_id: str,
) -> None:
    c = decided(order_id)
    assert run(c, make(c)).outcomes[Rule.C5] in CLEAN


@pytest.mark.parametrize("c", [in_window_chargeback, lambda: case(INWIN)])
def test_ac63_the_cores_own_components_pass_c5_on_the_in_window_plans(
    c: Callable[[], Case],
) -> None:
    found = c()
    assert run(found, make(found)).outcomes[Rule.C5] is RuleOutcome.PASSED


# --- AC-79 (the action rules): the stand-in's answer is the core's action -----------------------


ACTED_ON = [o for o in ORDER_IDS if not isinstance(decided(o).decision, NoAction)]


@pytest.mark.parametrize("order_id", ACTED_ON)
def test_ac79_the_stand_ins_answer_breaks_no_action_rule(order_id: str) -> None:
    from mra.agent.deterministic import StandInFacts, stand_in
    from mra.core.records import OrderId

    c = decided(order_id)
    decision = c.decision
    assert isinstance(decision, ProposalPlan | Wait)
    f = decision.facts
    facts = StandInFacts(f.cause_code, f.amounts, f.dates, f.references, f.components, f.recipient)
    investigation = stand_in(scope_of(c.order_id), OrderId(c.order_id), facts)
    report = check(
        investigation.result,
        investigation.registry,
        decision,
        scope_record_ids=c.scope_ids,
    )
    for rule in (Rule.C4, Rule.C5, Rule.C6, Rule.C7):
        assert report.outcomes[rule] is not RuleOutcome.FIRED, rule
    assert report.disposition in (Disposition.PASS, Disposition.ROUTE_TO_PERSON)
    assert report.owner_replaced_with is None


@pytest.mark.parametrize("build", [in_window_chargeback, lambda: case(INWIN)])
def test_ac79_the_stand_ins_answer_to_an_in_window_plan_breaks_no_rule(
    build: Callable[[], Case],
) -> None:
    from mra.agent.deterministic import StandInFacts, stand_in
    from mra.core.records import OrderId

    c = build()
    decision = c.decision
    assert isinstance(decision, ProposalPlan)
    f = decision.facts
    facts = StandInFacts(f.cause_code, f.amounts, f.dates, f.references, f.components, f.recipient)
    scope = book_gap_inside_window() if c.order_id == INSIDE else scope_of(c.order_id)
    investigation = stand_in(scope, OrderId(c.order_id), facts)
    report = check(
        investigation.result,
        investigation.registry,
        decision,
        scope_record_ids=scope_record_ids(scope),
    )
    assert fired(report) == set()
    assert report.outcomes[Rule.C11] is RuleOutcome.PASSED
    assert report.disposition in (Disposition.PASS, Disposition.ROUTE_TO_PERSON)


# --- AC-71 and C7: the owner ------------------------------------------------------------------


def owned_by(c: Case, owner: str) -> ProposalPlan | Wait:
    """The case's decision with another owner team."""
    decision = c.decision
    assert isinstance(decision, ProposalPlan | Wait)
    return replace(decision, owner_team=owner)


def test_ac71_an_owner_the_schema_does_not_know_raises_a_value_error_that_names_it() -> None:
    c = case(OUT)
    unknown = owned_by(c, "treasury_desk")
    with pytest.raises(ValueError, match="treasury_desk"):
        check(make(c), registry_of(c), unknown, scope_record_ids=c.scope_ids)


def test_ac71_the_same_holds_for_a_wait() -> None:
    c = case(WAIT)
    unknown = owned_by(c, "treasury_desk")
    with pytest.raises(ValueError, match="treasury_desk"):
        check(make(c), registry_of(c), unknown, scope_record_ids=c.scope_ids)


@pytest.mark.parametrize("owner", OWNER_TEAMS)
def test_ac71_every_owner_the_schema_knows_is_accepted(owner: str) -> None:
    c = case(OUT)
    known = owned_by(c, owner)
    report = check(make(c), registry_of(c), known, scope_record_ids=c.scope_ids)
    assert report.outcomes[Rule.C7] in (RuleOutcome.PASSED, RuleOutcome.FIRED)


def test_c7_an_owner_that_is_not_the_decisions_is_replaced_with_a_warning() -> None:
    c = case(OUT)
    result = answer(c, owner="store_ops")
    assert result.proposed_action.owner_team != c.owner
    report = run(c, result)
    assert_only(report, Rule.C7)
    assert report.disposition is Disposition.PASS_WITH_WARNINGS
    assert report.accepted is True
    assert report.owner_replaced_with == c.owner
    assert report.text_replaced is False
    shown = report.shown_result
    assert shown is not None
    assert shown.proposed_action.owner_team == c.owner
    assert result.proposed_action.owner_team == "store_ops"  # the answer itself is not changed
    left = shown.model_dump(mode="json")
    left["proposed_action"]["owner_team"] = "store_ops"
    assert left == result.model_dump(mode="json")  # nothing else is touched


def test_c7_the_decisions_owner_is_kept_and_nothing_is_replaced() -> None:
    c = case(OUT)
    result = make(c)
    report = run(c, result)
    assert report.outcomes[Rule.C7] is RuleOutcome.PASSED
    assert report.owner_replaced_with is None
    assert report.shown_result == result


def test_c7_a_wait_owner_is_replaced_too() -> None:
    c = case(WAIT)
    report = run(c, answer(c, owner="store_ops"))
    assert_only(report, Rule.C7)
    assert report.owner_replaced_with == c.owner
    assert report.shown_result is not None
    assert report.shown_result.proposed_action.owner_team == c.owner


def test_c7_a_matched_order_has_no_owner_to_apply() -> None:
    c = case(NOACT)
    report = run(c, answer(c, owner="store_ops"))
    assert report.outcomes[Rule.C7] is RuleOutcome.NOT_APPLICABLE
    assert report.owner_replaced_with is None
    assert report.shown_result is not None
    assert report.shown_result.proposed_action.owner_team == "store_ops"


def test_c7_a_replaced_owner_is_never_shown_with_a_rejected_answer() -> None:
    c = case(OUT)
    report = run(c, answer(c, ("CLAIM", "REFUND_CUSTOMER"), "CARRIER", owner="store_ops"))
    assert report.disposition is Disposition.REJECT
    assert report.shown_result is None


def test_c7_with_a_text_replacement_the_owner_is_still_applied() -> None:
    c = case(INWIN)
    result = answer(c, owner="store_ops", **put(c, "explanation", "en", "The money is lost."))
    report = run(c, result)
    assert fired(report) == {Rule.C7, Rule.C11}
    assert report.disposition is Disposition.PASS_WITH_WARNINGS
    assert report.text_replaced is True
    assert report.owner_replaced_with == c.owner
    assert report.shown_result is not None
    assert report.shown_result.proposed_action.owner_team == c.owner


# --- AC-67: the report's fields ----------------------------------------------------------------


def test_ac67_a_text_replacement_is_a_warning_and_keeps_the_result_to_show() -> None:
    c = case(INWIN)
    report = run(c, make(c, **put(c, "explanation", "en", "This is a loss and overdue.")))
    assert_only(report, Rule.C11)
    assert report.disposition is Disposition.PASS_WITH_WARNINGS
    assert report.text_replaced is True
    assert report.shown_result is not None
    assert report.owner_replaced_with is None


def test_ac67_a_clean_answer_replaces_no_text() -> None:
    c = case(INWIN)
    report = run(c, make(c))
    assert report.text_replaced is False
    assert report.shown_result is not None


@pytest.mark.parametrize(
    ("severity", "disposition"),
    [
        (Severity.REJECT, Disposition.REJECT),
        (Severity.PERSON, Disposition.ROUTE_TO_PERSON),
        (Severity.WARNING, Disposition.PASS_WITH_WARNINGS),
    ],
)
def test_ac67_the_disposition_of_one_rule_follows_its_severity(
    severity: Severity, disposition: Disposition
) -> None:
    pick = next(x for x in CRAFTED if RULE_SEVERITY[x.rule] is severity)
    c = pick.case()
    assert run(c, pick.result(c)).disposition is disposition


def test_ac67_a_rejection_outranks_a_warning_and_a_person() -> None:
    c = case(OUT)
    all_three = answer(
        c,
        ("CLAIM", "REFUND_CUSTOMER"),
        "CARRIER",
        owner="store_ops",
        evidence_for=[cited(c)[0]],
    )
    report = run(c, all_three)
    assert fired(report) == {Rule.C5, Rule.C7, Rule.C10}
    assert report.disposition is Disposition.REJECT
    assert report.shown_result is None


def test_ac67_a_person_outranks_a_warning() -> None:
    c = case(OUT)
    result = answer(c, owner="store_ops", evidence_for=[cited(c)[0]])
    report = run(c, result)
    assert fired(report) == {Rule.C7, Rule.C10}
    assert report.disposition is Disposition.ROUTE_TO_PERSON
    assert report.shown_result is not None
    assert report.owner_replaced_with == c.owner


# --- AC-65 and AC-66: C10 ----------------------------------------------------------------------


def test_ac66_two_supported_hypotheses_with_one_reference_each_fire_c10() -> None:
    c = case(OUT)
    one, two, *_ = cited(c)
    result = make(
        c,
        hypotheses=[
            hypothesis(c.cause, "SUPPORTED", [one]),
            hypothesis("PAYOUT_NETTING", "SUPPORTED", [two]),
        ],
    )
    report = run(c, result)
    assert_only(report, Rule.C10)
    assert report.disposition is Disposition.ROUTE_TO_PERSON


def test_ac66_two_supported_hypotheses_each_with_two_references_pass() -> None:
    c = case(OUT)
    one, two, three, four = cited(c)
    result = make(
        c,
        hypotheses=[
            hypothesis(c.cause, "SUPPORTED", [one, two]),
            hypothesis("PAYOUT_NETTING", "SUPPORTED", [three, four]),
        ],
    )
    assert_only(run(c, result))


def test_ac66_the_first_hypothesis_fails_alone_even_when_another_has_plenty() -> None:
    c = case(OUT)
    one, two, three, _ = cited(c)
    result = make(
        c,
        hypotheses=[
            hypothesis(c.cause, "SUPPORTED", [one]),
            hypothesis("PAYOUT_NETTING", "SUPPORTED", [one, two, three]),
        ],
    )
    assert_only(run(c, result), Rule.C10)


def test_ac66_the_same_reference_twice_is_one_reference() -> None:
    c = case(OUT)
    one = cited(c)[0]
    assert_only(run(c, make(c, evidence_for=[one, one])), Rule.C10)


def test_ac66_two_distinct_references_are_enough() -> None:
    c = case(OUT)
    one, two, *_ = cited(c)
    assert_only(run(c, make(c, evidence_for=[one, two])))
    assert_only(run(c, make(c, evidence_for=[one, cited(c)[3]])))


def test_ac66_no_reference_at_all_fires_c10() -> None:
    c = case(OUT)
    assert_only(run(c, make(c, evidence_for=[])), Rule.C10)


def test_ac66_fewer_than_two_hypotheses_fire_c10() -> None:
    c = case(OUT)
    one, two, *_ = cited(c)
    result = make(c, hypotheses=[hypothesis(c.cause, "SUPPORTED", [one, two])])
    assert len(result.hypotheses) == 1
    report = run(c, result)
    assert_only(report, Rule.C10)
    assert report.disposition is Disposition.ROUTE_TO_PERSON


def test_ac66_two_hypotheses_and_no_supported_one_pass() -> None:
    c = case(NOCTC)
    assert c.cause == "UNDETERMINED"
    result = make(c, evidence_for=[])
    assert [h.status for h in result.hypotheses] == ["UNRESOLVED", "REJECTED"]
    assert_only(run(c, result))


def test_ac66_a_rejected_hypothesis_is_not_held_to_two_references() -> None:
    c = case(OUT)
    one, two, *_ = cited(c)
    result = make(
        c,
        hypotheses=[
            hypothesis(c.cause, "SUPPORTED", [one, two]),
            hypothesis("PAYOUT_NETTING", "REJECTED", [], [one]),
        ],
    )
    assert_only(run(c, result))


def test_ac66_a_reference_that_does_not_resolve_is_not_counted() -> None:
    c = case(OUT)
    one = cited(c)[0]
    result = make(c, evidence_for=[one, f"{c.order_id}.nothing"])
    report = run(c, result)
    assert Rule.C10 in fired(report) and Rule.C2 in fired(report)
    assert report.disposition is Disposition.REJECT


def test_ac65_two_finding_references_do_not_make_two_references() -> None:
    c = case(OUT)
    facts = c.decision.facts  # type: ignore[union-attr]
    assert {"exposure_vnd", "action_amount_vnd"} <= set(facts.amounts)
    result = make(c, evidence_for=["finding.exposure_vnd", "finding.action_amount_vnd"])
    assert_only(run(c, result), Rule.C10)


def test_ac65_a_finding_reference_beside_one_real_reference_is_still_one() -> None:
    c = case(OUT)
    result = make(c, evidence_for=[cited(c)[0], "finding.exposure_vnd"])
    assert_only(run(c, result), Rule.C10)


def test_ac65_a_finding_reference_beside_two_real_references_changes_nothing() -> None:
    c = case(OUT)
    result = make(c, evidence_for=[cited(c)[0], cited(c)[1], "finding.exposure_vnd"])
    assert_only(run(c, result))


# --- C10 on the answer "nothing to do", and a wait that names a recipient -----------------------


def test_ac66_a_none_answer_with_one_hypothesis_is_not_held_to_two_hypotheses() -> None:
    c = case(NOACT)
    assert c.cause == "NONE" and isinstance(c.decision, NoAction)
    result = make(c, hypotheses=[hypothesis("NONE", "SUPPORTED", [cited(c)[0]])])
    assert result.primary_cause == "NONE" and len(result.hypotheses) == 1
    report = run(c, result)
    assert report.outcomes[Rule.C10] is RuleOutcome.NOT_APPLICABLE
    assert report.disposition is Disposition.PASS
    assert_only(report)


def test_ac66_a_none_answer_with_two_hypotheses_and_one_reference_is_not_held_to_two() -> None:
    c = case(NOACT)
    one = cited(c)[0]
    result = make(
        c,
        hypotheses=[
            hypothesis("NONE", "SUPPORTED", [one]),
            hypothesis("UNDETERMINED", "REJECTED", [], [one]),
        ],
    )
    assert result.primary_cause == "NONE" and len(result.hypotheses) == 2
    report = run(c, result)
    assert report.outcomes[Rule.C10] is RuleOutcome.NOT_APPLICABLE
    assert report.disposition is Disposition.PASS
    assert_only(report)


def test_ac66_the_same_one_reference_fires_c10_when_the_primary_cause_is_not_none() -> None:
    """The exemption belongs to the answer `NONE` alone: with a real cause, one reference fires."""
    c = case(OUT)
    result = make(c, hypotheses=[hypothesis(c.cause, "SUPPORTED", [cited(c)[0]])])
    assert result.primary_cause != "NONE"
    assert_only(run(c, result), Rule.C10)


def wait_answer_with_a_recipient(recipient: str) -> tuple[Case, dict[str, Any]]:
    c = case(WAIT)
    good = make(c)
    assert good.proposed_action.components == ("WAIT",)
    assert good.proposed_action.recipient == "NONE"
    body = good.model_dump(mode="json")
    body["proposed_action"]["recipient"] = recipient
    return c, body


@pytest.mark.parametrize("recipient", ["CARRIER", "INTERNAL", "CUSTOMER", "PROVIDER"])
def test_ac62_a_wait_only_answer_with_a_recipient_is_refused_by_the_schema(recipient: str) -> None:
    _, body = wait_answer_with_a_recipient(recipient)
    with pytest.raises(ValueError, match=r"proposed_action\.recipient"):
        validate_result(body, CODES)


@pytest.mark.parametrize("recipient", ["CARRIER", "INTERNAL", "CUSTOMER", "PROVIDER"])
def test_ac62_a_wait_only_answer_with_a_recipient_that_reaches_check_fires_c1_and_stops(
    recipient: str,
) -> None:
    c, _ = wait_answer_with_a_recipient(recipient)
    good = make(c)
    action = good.proposed_action.model_copy(update={"recipient": recipient})
    broken = good.model_copy(update={"proposed_action": action})  # no validation on a copy
    assert broken.proposed_action.components == ("WAIT",)
    assert broken.proposed_action.recipient == recipient
    report = run(c, broken)
    assert report.outcomes[Rule.C1] is RuleOutcome.FIRED
    assert report.disposition is Disposition.FAILED
    for rule in Rule:
        if rule is not Rule.C1:
            assert report.outcomes[rule] is RuleOutcome.NOT_RUN, rule


# --- the pins of two readings of C8 and C2 ------------------------------------------------------


@pytest.mark.parametrize(
    "text",
    [
        "{{ORD-0043.record_id}} + {{ORD-0043.customer_payable_vnd}}",
        "{{ORD-0043.record_id}} = {{ORD-0043.customer_payable_vnd}}",
        "{{ORD-0043.record_id}}+{{ORD-0043.customer_payable_vnd}}",
        "{{ORD-0043.record_id}}=ok",
        "  {{ORD-0043.record_id}} + ok",
    ],
)
@pytest.mark.parametrize("language", ["vi", "en"])
def test_c8_a_text_that_starts_with_a_reference_is_not_a_formula(text: str, language: str) -> None:
    c = case(OUT)
    assert c.order_id == "ORD-0043"
    report = run(c, make(c, **put(c, "summary", language, text)))
    assert report.outcomes[Rule.C8] is RuleOutcome.PASSED
    assert_only(report)


@pytest.mark.parametrize(
    "text",
    ["=SUM(A)", "+cmd|x", "  =SUM(A)", "\t+cmd|x", "=A", "+x"],
)
@pytest.mark.parametrize("language", ["vi", "en"])
def test_c8_a_text_that_starts_with_a_sign_is_a_formula_even_without_a_digit(
    text: str, language: str
) -> None:
    c = case(OUT)
    report = run(c, make(c, **put(c, "summary", language, text)))
    assert_only(report, Rule.C8)
    assert report.disposition is Disposition.REJECT


@pytest.mark.parametrize(
    "text",
    [
        "{{{ORD-0043.record_id}}",
        "{{ORD-0043.record_id}}}",
        "{record}",
        "{{ORD-0043.record_id}} and }",
        "an open { brace",
        "a close } brace",
    ],
)
@pytest.mark.parametrize("language", ["vi", "en"])
def test_c2_any_brace_left_after_the_references_are_removed_fires(text: str, language: str) -> None:
    c = case(OUT)
    registry = registry_of(c)
    assert registry.resolve("ORD-0043.record_id") is not None
    report = run(c, make(c, **put(c, "summary", language, text)), registry)
    assert_only(report, Rule.C2)


def test_c2_a_text_with_only_whole_references_has_no_brace_to_report() -> None:
    c = case(OUT)
    text = "Đơn {{ORD-0043.record_id}} và {{ORD-0043.customer_payable_vnd}}."
    assert_only(run(c, make(c, summary=(text, text))))


# --- AC-77: agreement, from the causes alone ----------------------------------------------------


def agent_result(
    order_id: str,
    primary: str,
    *,
    additional: Sequence[str] = (),
    confidence: str = "HIGH",
) -> InvestigationResult:
    """An answer whose only interesting parts are its primary cause, its other causes and its
    confidence."""
    body = result_json(order_id, cause=primary)
    body["additional_causes"] = list(additional)
    body["confidence"] = confidence
    if primary == "NONE":
        body["proposed_action"]["components"] = []
        body["proposed_action"]["recipient"] = "NONE"
    if primary == "UNDETERMINED":
        body["hypotheses"][0]["status"] = "UNRESOLVED"
    return validate_result(body, CODES)


@functools.cache
def core_pair() -> tuple[OrderAssessment, OrderAssessment, OrderAssessment, OrderAssessment]:
    """The core's assessments: a cash-on-delivery order with one finding, a matched order, an
    order whose cause is still pending, and a book gap that is also still in transit."""
    two = assessment_in(book_gap_inside_window(), INSIDE)
    assert [f.code for f in two.findings] == ["FEE_NOT_ACCRUED", "IN_TRANSIT"]
    return (
        assessment_of("ORD-0043"),
        assessment_of("ORD-0001"),
        assessment_of("ORD-0012"),
        two,
    )


def test_ac77_the_signature_is_the_result_and_the_assessment() -> None:
    assert list(inspect.signature(agreement).parameters) == ["result", "assessment"]


def test_ac77_the_same_primary_cause_agrees() -> None:
    cod, matched, _, two = core_pair()
    assert cod.primary == "COD_NOT_REMITTED" and two.primary == "FEE_NOT_ACCRUED"
    assert agreement(agent_result("ORD-0043", "COD_NOT_REMITTED"), cod) is Agreement.AGREE
    assert (
        agreement(agent_result("ORD-0043", "COD_NOT_REMITTED", confidence="MEDIUM"), cod)
        is Agreement.AGREE
    )
    assert agreement(agent_result("ORD-0007", "FEE_NOT_ACCRUED"), two) is Agreement.AGREE
    assert matched.primary == "NONE"
    assert agreement(agent_result("ORD-0001", "NONE"), matched) is Agreement.AGREE


def test_ac77_a_pending_cause_and_an_undetermined_answer_have_no_opinion() -> None:
    _, _, pending, _ = core_pair()
    assert pending.primary == "CAUSE_PENDING"
    undetermined = agent_result("ORD-0012", "UNDETERMINED", confidence="LOW")
    assert agreement(undetermined, pending) is Agreement.NO_OPINION


def test_ac77_an_undetermined_answer_has_no_opinion_even_when_confident() -> None:
    cod, _, pending, _ = core_pair()
    sure = agent_result("ORD-0043", "UNDETERMINED", confidence="HIGH")
    assert agreement(sure, cod) is Agreement.NO_OPINION
    assert agreement(sure, pending) is Agreement.NO_OPINION


@pytest.mark.parametrize("primary", ["COD_NOT_REMITTED", "PAYOUT_NETTING"])
def test_ac77_low_confidence_has_no_opinion_whatever_the_cause(primary: str) -> None:
    cod, *_ = core_pair()
    low = agent_result("ORD-0043", primary, confidence="LOW")
    assert agreement(low, cod) is Agreement.NO_OPINION


def test_ac77_the_agents_primary_among_the_cores_other_findings_is_partial() -> None:
    *_, two = core_pair()
    assert agreement(agent_result("ORD-0007", "IN_TRANSIT"), two) is Agreement.PARTIAL


def test_ac77_the_cores_primary_among_the_agents_other_causes_is_partial() -> None:
    cod, *_ = core_pair()
    seen = agent_result("ORD-0043", "PAYOUT_NETTING", additional=["COD_NOT_REMITTED"])
    assert agreement(seen, cod) is Agreement.PARTIAL


def test_ac77_the_cores_other_finding_among_the_agents_other_causes_is_not_enough() -> None:
    *_, two = core_pair()
    result = agent_result("ORD-0007", "PAYOUT_NETTING", additional=["IN_TRANSIT"])
    assert agreement(result, two) is Agreement.DISAGREE


def test_ac77_any_other_primary_cause_disagrees() -> None:
    cod, matched, pending, two = core_pair()
    assert agreement(agent_result("ORD-0043", "PAYOUT_NETTING"), cod) is Agreement.DISAGREE
    assert (
        agreement(agent_result("ORD-0043", "PAYOUT_NETTING", additional=["SETTLEMENT_LATE"]), cod)
        is Agreement.DISAGREE
    )
    assert agreement(agent_result("ORD-0001", "COD_NOT_REMITTED"), matched) is Agreement.DISAGREE
    assert agreement(agent_result("ORD-0012", "COD_NOT_REMITTED"), pending) is Agreement.DISAGREE
    assert agreement(agent_result("ORD-0007", "PAYOUT_NETTING"), two) is Agreement.DISAGREE


def test_ac77_agreement_answers_with_one_of_the_first_four_values() -> None:
    cod, *_ = core_pair()
    for primary in ("COD_NOT_REMITTED", "PAYOUT_NETTING", "UNDETERMINED"):
        assert agreement(agent_result("ORD-0043", primary), cod) in (
            Agreement.AGREE,
            Agreement.PARTIAL,
            Agreement.DISAGREE,
            Agreement.NO_OPINION,
        )


def test_ac77_agreement_does_not_depend_on_what_the_action_would_have_been() -> None:
    cod, *_ = core_pair()
    good = agent_result("ORD-0043", "COD_NOT_REMITTED")
    body = good.model_dump(mode="json")
    body["proposed_action"]["components"] = ["REFUND_CUSTOMER"]
    body["proposed_action"]["recipient"] = "CUSTOMER"
    wrong_action = validate_result(body, CODES)
    assert agreement(wrong_action, cod) is Agreement.AGREE
