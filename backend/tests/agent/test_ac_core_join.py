"""The join between the core's decision and the deterministic stand-in: the facts of the core's
draft and the facts the stand-in takes have the same six fields in the same order, and on the
organisers' package every exception and every waiting order gets a stand-in result that validates
against the investigation schema from the facts of the core's own decision, and that the checker
accepts for that decision. The data test is skipped without the package."""

from collections.abc import Iterator
from dataclasses import fields
from pathlib import Path

import pytest

from mra.agent.deterministic import StandInFacts, stand_in
from mra.agent.schema import validate_result
from mra.agent.tools import MerchantToolbox, is_tool_error
from mra.core.params import DEFAULT_PARAMS
from mra.core.pipeline import MerchantRun
from mra.core.policy import DraftFacts, NoAction, ProposalPlan, Wait, decide
from mra.core.records import MerchantId, OrderId
from mra.core.scope import MerchantScope, scope_record_ids
from mra.core.sizing import OrderAssessment
from mra.guard.checker import Disposition, Rule, RuleOutcome, check
from tests.agent.schema_support import document_schema, texts, validate, without_references
from tests.core.assess_builders import DataRun, load_data_run
from tests.core.causes_support import BY_ORDER, scope_of
from tests.core.policy_support import decide_mini, plan_in
from tests.core.test_ac_policy_window import (
    INSIDE,
    book_gap_inside_window,
    decide_as_if_inside_the_window,
)

P = DEFAULT_PARAMS

SIX_FIELDS = ["cause_code", "amounts", "dates", "references", "components", "recipient"]
ACCEPTED = {Disposition.PASS, Disposition.ROUTE_TO_PERSON}  # a warning does not count here


@pytest.fixture(scope="module")
def data(data_root: Path) -> DataRun:
    return load_data_run(data_root)


def run_of(data: DataRun, order_id: str) -> MerchantRun:
    return data.run.merchant_runs[data.merchant_of[OrderId(order_id)]]


def decision_of(data: DataRun, order_id: str) -> NoAction | Wait | ProposalPlan:
    return decide(run_of(data, order_id), OrderId(order_id), P)


def every_order(data: DataRun) -> Iterator[tuple[MerchantId, str, OrderAssessment]]:
    for merchant_id, merchant_run in data.run.merchant_runs.items():
        for order_id, assessment in merchant_run.assessments.items():
            yield merchant_id, str(order_id), assessment


@pytest.fixture(scope="module")
def decisions(data: DataRun) -> dict[str, NoAction | Wait | ProposalPlan]:
    return {order_id: decision_of(data, order_id) for _, order_id, _ in every_order(data)}


def accepted_by_the_checker(
    scope: MerchantScope, order_id: str, decision: NoAction | Wait | ProposalPlan
) -> list[str]:
    """What keeps the stand-in's result for this decision from being accepted (empty: nothing)."""
    assert isinstance(decision, ProposalPlan | Wait)
    f = decision.facts
    facts = StandInFacts(f.cause_code, f.amounts, f.dates, f.references, f.components, f.recipient)
    investigation = stand_in(scope, OrderId(order_id), facts)
    report = check(
        investigation.result,
        investigation.registry,
        decision,
        scope_record_ids=scope_record_ids(scope),
    )
    problems: list[str] = []
    if report.outcomes[Rule.C8] is not RuleOutcome.PASSED:
        problems.append(f"C8 {report.outcomes[Rule.C8].value}")
    if report.outcomes[Rule.C11] not in (RuleOutcome.PASSED, RuleOutcome.NOT_APPLICABLE):
        problems.append(f"C11 {report.outcomes[Rule.C11].value}")
    if report.disposition not in ACCEPTED:
        problems.append(f"{report.disposition.value} {[i.rule.value for i in report.issues]}")
    return problems


def test_ac1_draft_facts_and_stand_in_facts_have_the_same_six_fields_in_the_same_order() -> None:
    assert [f.name for f in fields(DraftFacts)] == SIX_FIELDS
    assert [f.name for f in fields(StandInFacts)] == SIX_FIELDS


@pytest.mark.data
def test_ac54_every_exception_gets_a_stand_in_result_that_validates(
    data: DataRun, decisions: dict[str, NoAction | Wait | ProposalPlan]
) -> None:
    schema = document_schema()
    bad: list[str] = []
    checked = 0
    for merchant_id, order_id, a in every_order(data):
        decision = decisions[order_id]
        if not isinstance(decision, ProposalPlan | Wait) or not (
            a.is_exception or a.difference_type.value == "DELAY"
        ):
            continue
        scope = data.dataset.scope(merchant_id)
        f = decision.facts
        facts = StandInFacts(
            f.cause_code, f.amounts, f.dates, f.references, f.components, f.recipient
        )
        investigation = stand_in(scope, OrderId(order_id), facts)
        assert investigation.result is not None
        result = investigation.result.model_dump(mode="json")
        checked += 1
        errors = validate(result, schema, schema)
        for text in texts(result):
            errors += (
                [f"digit in {text!r}"]
                if any(ch.isdigit() for ch in without_references(text))
                else []
            )
        try:
            validate_result(result, [r.root_cause_code for r in scope.reference.root_causes])
        except ValueError as error:
            errors.append(str(error))
        if errors:
            bad.append(f"{order_id}: {errors[:2]}")
    assert checked == 367 + 220
    assert not bad, bad[:5]


@pytest.mark.data
def test_ac54_the_checker_accepts_every_stand_in_result_for_its_own_decision(
    data: DataRun, decisions: dict[str, NoAction | Wait | ProposalPlan]
) -> None:
    """On the organisers' package: for each of the 367 plans and 220 waits the result validates and
    `check` gives C8 `PASSED`, C11 `PASSED` or `NOT_APPLICABLE`, and a disposition of `PASS` or
    `ROUTE_TO_PERSON`."""
    bad: list[str] = []
    checked = 0
    for merchant_id, order_id, a in every_order(data):
        decision = decisions[order_id]
        if not isinstance(decision, ProposalPlan | Wait) or not (
            a.is_exception or a.difference_type.value == "DELAY"
        ):
            continue
        checked += 1
        problems = accepted_by_the_checker(data.dataset.scope(merchant_id), order_id, decision)
        if problems:
            bad.append(f"{order_id}: {problems}")
    assert checked == 367 + 220
    assert not bad, bad[:5]


@pytest.mark.data
def test_ac99_every_registered_source_is_a_loaded_record_for_every_order_of_every_merchant(
    data: DataRun,
) -> None:
    """On the organisers' package, one toolbox per merchant asked, with all six tools, for the
    dossier, the contract comparison and the journal of every order, every cash day, the orders
    that share each order's payable and the unlinked bank lines of every booking day: every record
    it registers, computed blocks included, names only records of the merchant's scope as its
    sources."""
    outside: list[str] = []
    orders = 0
    blocks = 0
    searches = 0
    listings = 0
    for merchant_id, merchant_run in data.run.merchant_runs.items():
        scope = data.dataset.scope(merchant_id)
        loaded = scope_record_ids(scope)
        toolbox = MerchantToolbox(scope)
        for order_id in merchant_run.assessments:
            orders += 1
            for tool in ("get_order_dossier", "compare_contract_rows", "get_journal"):
                result = toolbox.call(tool, {"order_id": str(order_id)})
                assert not is_tool_error(result), (tool, str(order_id))
            found = toolbox.call(
                "search_orders",
                {
                    "amount_vnd": scope.orders[order_id].customer_payable_vnd,
                    "date_from": None,
                    "date_to": None,
                    "payment_state": "ANY",
                },
            )
            searches += 0 if is_tool_error(found) else 1
        for day in scope.cash_days:
            toolbox.call("get_cash_drawer_day", {"business_date": day.business_date.isoformat()})
        for booked in sorted({line.booking_date for line in scope.bank_lines}):
            found = toolbox.call(
                "list_unlinked_bank_lines",
                {
                    "date_from": booked.isoformat(),
                    "date_to": booked.isoformat(),
                    "direction": "ANY",
                    "amount_vnd": None,
                },
            )
            listings += 0 if is_tool_error(found) else 1
        for record in toolbox.registry.records():
            blocks += 1
            outside += [
                f"{record.record_id} <- {source}"
                for source in record.sources
                if source not in loaded
            ]
    assert orders == 2_400
    assert blocks > 2_400
    assert searches > 0 and listings > 0, "the two search tools answered nothing"
    assert len(outside) == 0, (len(outside), outside[:5])


# --- the same on the mini data set (AC-79), with no data package ------------------------------


@pytest.mark.parametrize("order_id", sorted(o for o, e in BY_ORDER.items() if e.primary != "NONE"))
def test_ac79_the_checker_accepts_the_stand_in_result_for_every_mini_decision(
    order_id: str,
) -> None:
    decision = decide_mini(order_id)
    assert isinstance(decision, ProposalPlan | Wait)
    assert accepted_by_the_checker(scope_of(order_id), order_id, decision) == []


def test_ac79_the_stand_in_is_clear_of_loss_wording_on_the_two_orders_inside_their_window() -> None:
    inside = plan_in(book_gap_inside_window(), INSIDE)
    assert inside.policy.in_window
    chargeback = decide_as_if_inside_the_window("ORD-0046")
    assert chargeback.policy.in_window
    for scope, order_id, decision in (
        (book_gap_inside_window(), INSIDE, inside),
        (scope_of("ORD-0046"), "ORD-0046", chargeback),
    ):
        f = decision.facts
        facts = StandInFacts(
            f.cause_code, f.amounts, f.dates, f.references, f.components, f.recipient
        )
        investigation = stand_in(scope, OrderId(order_id), facts)
        report = check(
            investigation.result,
            investigation.registry,
            decision,
            scope_record_ids=scope_record_ids(scope),
        )
        assert report.outcomes[Rule.C11] is RuleOutcome.PASSED
        assert report.outcomes[Rule.C8] is RuleOutcome.PASSED
        assert report.disposition in ACCEPTED
