"""Two facts the action policy now carries for the checker (design 3.6, 4.7): whether the
order's money is still inside its settlement window, and to whom each allowed component goes for
this order. The checker reads both from the policy and from nothing else, so the policy must hold
them for every kind of decision: a plan, a wait, a matched order, an order no row explains, and an
answer that was deferred.

The criteria are in `ACCEPTANCE_AGENT.md` in this folder."""

import functools
from dataclasses import MISSING, fields, replace
from types import MappingProxyType

import pytest

from mra.core.evidence import OrderEvidence
from mra.core.params import DEFAULT_PARAMS, Kind, Param
from mra.core.pipeline import MerchantRun, run_merchant
from mra.core.policy import (
    Action,
    ActionPolicy,
    Determination,
    NoAction,
    NoActionReason,
    ProposalPlan,
    Recipient,
    Wait,
    decide,
    holder_of,
)
from mra.core.policy_table import HOLDER, POLICY_TABLE
from mra.core.records import OrderId
from mra.core.sizing import PRIMARY_NOT_ASSESSED, DifferenceType
from tests.core.causes_support import EXPECTS, mini_run, scope_of
from tests.core.policy_support import decide_in, decide_mini, plan_in, synthetic_pair
from tests.core.test_ac_policy_window import (
    INSIDE,
    book_gap_inside_window,
    decide_as_if_inside_the_window,
)

Decision = NoAction | Wait | ProposalPlan


@functools.cache
def mini_decisions() -> tuple[tuple[Decision, OrderEvidence, DifferenceType], ...]:
    """Every mini order's decision, with its fact sheet and its assessment's difference type."""
    found: list[tuple[Decision, OrderEvidence, DifferenceType]] = []
    for run in mini_run().merchant_runs.values():
        for order_id, ev in run.evidence.items():
            decision = decide(run, order_id, DEFAULT_PARAMS)
            found.append((decision, ev, run.assessments[order_id].difference_type))
    return tuple(found)


def in_window_plans() -> list[tuple[ProposalPlan, OrderEvidence]]:
    """Plans decided inside the window, built from the mini data set in memory (it holds none)."""
    order_id = OrderId(EXPECTS["chargeback"].order)
    chargeback = decide_as_if_inside_the_window(order_id)
    ev = mini_run().merchant_runs[scope_of(order_id).merchant.merchant_id].evidence[order_id]
    scope = book_gap_inside_window()
    run = run_merchant(scope, DEFAULT_PARAMS)
    # the scenario holds: this plan's money is still due inside its window
    assert run.assessments[OrderId(INSIDE)].difference_type is DifferenceType.DELAY
    book_gap = plan_in(scope, INSIDE)
    return [(chargeback, ev), (book_gap, run.evidence[OrderId(INSIDE)])]


def mini_plans() -> list[tuple[ProposalPlan, OrderEvidence]]:
    return [(d, ev) for d, ev, _ in mini_decisions() if isinstance(d, ProposalPlan)]


def mini_waits() -> list[Wait]:
    return [d for d, _, _ in mini_decisions() if isinstance(d, Wait)]


# --- the two new fields ---------------------------------------------------------------------------


def test_ac5_the_policy_ends_with_in_window_and_recipients_and_neither_has_a_default() -> None:
    policy_fields = fields(ActionPolicy)
    assert [f.name for f in policy_fields][-3:] == ["wait_only", "in_window", "recipients"]
    for f in policy_fields:
        assert f.default is MISSING and f.default_factory is MISSING, f.name


# --- in_window ------------------------------------------------------------------------------------


def test_ac5_in_window_is_true_exactly_when_the_difference_is_a_delay_on_every_mini_order() -> None:
    seen: set[tuple[str, bool]] = set()
    for decision, _, difference in mini_decisions():
        assert decision.policy.in_window is (difference is DifferenceType.DELAY)
        seen.add((type(decision).__name__, decision.policy.in_window))
    # the data holds both answers, and the waits are the ones that are in the window
    assert seen >= {("Wait", True), ("ProposalPlan", False), ("NoAction", False)}


def test_ac5_a_plan_decided_inside_the_window_has_in_window_true() -> None:
    """A wait alone is not the window: a plan whose money is still due is in the window too."""
    for plan, _ in in_window_plans():
        assert plan.policy.in_window is True
        assert plan.policy.wait_only is False


def test_ac5_the_same_chargeback_decided_outside_the_window_has_in_window_false() -> None:
    order_id = EXPECTS["chargeback"].order
    decision = decide_mini(order_id)
    assert isinstance(decision, ProposalPlan)
    assert decision.policy.in_window is False


def test_ac5_a_matched_order_is_not_in_the_window() -> None:
    matched = [d for d, _, _ in mini_decisions() if isinstance(d, NoAction)]
    assert matched and all(d.reason is NoActionReason.MATCHED for d in matched)
    assert all(d.policy.in_window is False for d in matched)


def not_assessed_decision() -> NoAction:
    """A mini order whose assessment says no row of the entitlement table covers it."""
    order_id = OrderId(EXPECTS["fee_overcharge"].order)
    run = mini_run().merchant_runs[scope_of(order_id).merchant.merchant_id]
    changed = replace(
        run.assessments[order_id],
        primary=PRIMARY_NOT_ASSESSED,
        difference_type=DifferenceType.NOT_ASSESSED,
    )
    edited = replace(run, assessments={**run.assessments, order_id: changed})
    decision = decide(edited, order_id, DEFAULT_PARAMS)
    assert isinstance(decision, NoAction)
    assert decision.reason is NoActionReason.NOT_ASSESSED
    return decision


def test_ac5_an_order_that_is_not_assessed_is_not_in_the_window() -> None:
    assert not_assessed_decision().policy.in_window is False


# --- recipients on a plan -------------------------------------------------------------------------


def test_ac5_each_planned_component_goes_to_the_recipient_the_policy_names() -> None:
    plans = mini_plans() + in_window_plans()
    assert len(plans) > 0
    for plan, _ in plans:
        assert plan.components
        for component in plan.components:
            assert plan.policy.recipients[component.kind] is component.recipient_kind


def test_ac5_the_recipients_are_exactly_the_allowed_components_other_than_a_wait() -> None:
    """Restricted to the final allowed set: inside the window the chasing components are gone from
    both, and WAIT is never a key."""
    for plan, _ in mini_plans() + in_window_plans():
        policy = plan.policy
        assert set(policy.recipients) == set(policy.allowed) - {Action.WAIT}
        assert Action.WAIT not in policy.recipients


def test_ac5_a_chasing_component_is_not_a_recipient_inside_the_window() -> None:
    """The static row of a chargeback names a dispute; decided inside the window it is not allowed,
    so it has no recipient."""
    chargeback = decide_as_if_inside_the_window(EXPECTS["chargeback"].order)
    assert Action.DISPUTE_CHARGEBACK in POLICY_TABLE[chargeback.cause_code].recipients
    assert Action.DISPUTE_CHARGEBACK not in chargeback.policy.recipients
    assert chargeback.policy.recipients[Action.BOOK_CORRECTION] is Recipient.INTERNAL


def test_ac5_the_recipients_are_recipient_values_and_never_the_holder_marker() -> None:
    for plan, _ in mini_plans() + in_window_plans():
        for recipient in plan.policy.recipients.values():
            assert isinstance(recipient, Recipient)
            assert recipient != HOLDER


def static_holder_kinds(plan: ProposalPlan) -> list[Action]:
    row = POLICY_TABLE[plan.cause_code]
    return [kind for kind, who in row.recipients.items() if who == HOLDER]


def test_ac5_a_holder_row_resolves_to_who_holds_the_money_of_this_order() -> None:
    resolved: set[Recipient] = set()
    for plan, ev in mini_plans() + in_window_plans():
        holder, _ = holder_of([pay.method_code for pay in ev.payments], DEFAULT_PARAMS)
        for kind in static_holder_kinds(plan):
            if kind in plan.policy.recipients:
                assert plan.policy.recipients[kind] is holder
                resolved.add(holder)
    # the mini plans reach the provider and the marketplace
    assert resolved >= {Recipient.PROVIDER, Recipient.MARKETPLACE}


def test_ac5_a_holder_row_resolves_to_the_carrier_when_the_carrier_holds_the_money() -> None:
    """The mini data holds no carrier case. The method of a mini fee overcharge is made a carrier
    method for this order in the parameters, so the same plan has a carrier to claim from."""
    order_id = EXPECTS["fee_overcharge"].order
    ev = (
        mini_run()
        .merchant_runs[scope_of(order_id).merchant.merchant_id]
        .evidence[OrderId(order_id)]
    )
    methods = {pay.method_code for pay in ev.payments}
    assert len(methods) == 1
    p = DEFAULT_PARAMS
    carrier_params = replace(
        p,
        carrier_methods=Param(p.carrier_methods.value | methods, Kind.OURS, "test"),
        payment_provider_methods=Param(
            p.payment_provider_methods.value - methods, Kind.OURS, "test"
        ),
    )
    assert holder_of(sorted(methods), carrier_params) == (Recipient.CARRIER, False)
    plan = decide_mini(order_id, p=carrier_params)
    assert isinstance(plan, ProposalPlan)
    assert plan.cause_code == "FEE_OVERCHARGE"
    assert Action.CLAIM in static_holder_kinds(plan)
    assert plan.policy.recipients[Action.CLAIM] is Recipient.CARRIER
    claim = next(c for c in plan.components if c.kind is Action.CLAIM)
    assert claim.recipient_kind is Recipient.CARRIER


def test_ac5_the_carrier_holds_the_money_of_a_cash_on_delivery_method() -> None:
    assert holder_of(["COD"], DEFAULT_PARAMS) == (Recipient.CARRIER, False)


# --- recipients where nothing is sent -------------------------------------------------------------


def test_ac5_a_wait_has_no_recipients() -> None:
    waits = mini_waits()
    assert len(waits) > 0
    for wait in waits:
        assert wait.policy.wait_only is True
        assert dict(wait.policy.recipients) == {}


def test_ac5_a_matched_order_has_no_recipients() -> None:
    matched = [d for d, _, _ in mini_decisions() if isinstance(d, NoAction)]
    assert matched
    for decision in matched:
        assert dict(decision.policy.recipients) == {}


def test_ac5_an_order_that_is_not_assessed_has_no_recipients() -> None:
    """Its row allows an internal review, but a not-assessed order sends nothing to anyone."""
    decision = not_assessed_decision()
    assert dict(decision.policy.recipients) == {}


def test_ac5_a_deferred_answer_keeps_the_plans_policy_with_its_recipients() -> None:
    scope, oms_linked, _ = synthetic_pair()
    plan = decide_in(scope, oms_linked)
    assert isinstance(plan, ProposalPlan)
    assert plan.answer_changes_plan is True
    deferred = decide_in(scope, oms_linked, determination=Determination.DEFER)
    assert isinstance(deferred, NoAction)
    assert deferred.reason is NoActionReason.DEFERRED
    assert dict(plan.policy.recipients) != {}
    assert deferred.policy.recipients == plan.policy.recipients
    assert deferred.policy.in_window == plan.policy.in_window
    assert deferred.policy == plan.policy


def test_ac5_a_deferred_answer_keeps_the_in_window_value_of_its_plan() -> None:
    """The deferred decision carries the plan's `in_window`, not a fixed false: decided as if the
    pair were inside the window, both the plan and the deferral say true."""
    scope, oms_linked, _ = synthetic_pair()
    run = run_merchant(scope, DEFAULT_PARAMS)
    key = OrderId(oms_linked)
    inside = replace(run.assessments[key], difference_type=DifferenceType.DELAY)
    edited: MerchantRun = replace(run, assessments={**run.assessments, key: inside})
    plan = decide(edited, key, DEFAULT_PARAMS)
    deferred = decide(edited, key, DEFAULT_PARAMS, determination=Determination.DEFER)
    assert isinstance(plan, ProposalPlan) and isinstance(deferred, NoAction)
    assert plan.policy.in_window is True
    assert deferred.policy.in_window is True
    assert deferred.policy.recipients == plan.policy.recipients


# --- read only ------------------------------------------------------------------------------------


def test_ac5_the_recipients_of_every_decision_cannot_be_changed() -> None:
    decisions: list[Decision] = [d for d, _, _ in mini_decisions()]
    decisions += [plan for plan, _ in in_window_plans()]
    decisions.append(not_assessed_decision())
    assert len(decisions) > 0
    for decision in decisions:
        recipients = decision.policy.recipients
        assert not hasattr(recipients, "__setitem__")
        assert not hasattr(recipients, "update")
        with pytest.raises(TypeError):
            recipients[Action.CLAIM] = Recipient.CUSTOMER  # type: ignore[index]


def test_ac5_the_mapping_is_a_read_only_view() -> None:
    plan, _ = mini_plans()[0]
    assert isinstance(plan.policy.recipients, MappingProxyType)
