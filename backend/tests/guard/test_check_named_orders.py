"""The checker on the orders the user stories name, with each order's own decision and records from
the organisers' package: a claim on the provider whose fee is right, a digit written by hand and a
record of another merchant (US-12, in the order of its criteria), and a claim or a loss sentence on
money that is still on its way (US-32). Skipped without the package."""

import logging
from pathlib import Path

import pytest
from tests.core.assess_builders import DataRun, load_data_run
from tests.guard.check_support import FIELD, Case, build_case, make, registry_of
from tests.guard.test_check_action import answer, assert_only, run

from mra.agent.types import ValueType
from mra.core.params import DEFAULT_PARAMS
from mra.core.policy import Wait, decide
from mra.core.records import OrderId
from mra.core.scope import scope_record_ids
from mra.guard.checker import Disposition, Rule

pytestmark = pytest.mark.data


@pytest.fixture(scope="module")
def data(data_root: Path) -> DataRun:
    return load_data_run(data_root)


def named(data: DataRun, order_id: str) -> Case:
    order = OrderId(order_id)
    merchant = data.merchant_of[order]
    merchant_run = data.run.merchant_runs[merchant]
    ids = scope_record_ids(data.dataset.scope(merchant))
    decision = decide(merchant_run, order, DEFAULT_PARAMS)
    return build_case(order_id, order_id, decision, merchant_run.assessments[order], ids)


@pytest.mark.parametrize("order", ["ORD-02095", "ORD-00047", "ORD-02186"])
def test_us12_the_answer_each_case_starts_from_passes_every_rule(data: DataRun, order: str) -> None:
    c = named(data, order)
    assert_only(run(c, make(c)))


def test_us12_a_claim_on_the_provider_for_a_fee_that_is_right_is_rejected_by_c5(
    data: DataRun,
) -> None:
    c = named(data, "ORD-02095")
    assert c.cause == "STALE_FEE_SCHEDULE" and "CLAIM" not in c.components
    report = run(c, answer(c, ("CLAIM",), "PROVIDER"))
    assert_only(report, Rule.C5)
    assert report.disposition is Disposition.REJECT


def test_us12_a_digit_outside_a_reference_is_rejected_by_c3(data: DataRun) -> None:
    c = named(data, "ORD-00047")
    text = ("Hãng còn giữ 418460 của đơn này.", "The carrier still holds 418460 of this order.")
    report = run(c, make(c, explanation=text))
    assert_only(report, Rule.C3)
    assert report.disposition is Disposition.REJECT


def test_us12_a_record_of_another_merchant_is_rejected_by_c9_and_logged(
    data: DataRun, caplog: pytest.LogCaptureFixture
) -> None:
    c = named(data, "ORD-00047")
    foreign = "ORD-00373"  # an order of MCH-011
    assert data.merchant_of[OrderId(foreign)] == "MCH-011" and foreign not in c.scope_ids
    registry = registry_of(c)
    registry.add_record("PAY-FOREIGN", "records", (foreign,))
    registry.add_field("PAY-FOREIGN", FIELD, "PAY-FOREIGN", ValueType.ID)
    text = ("Thanh toán {{PAY-FOREIGN.record_id}}.", "Payment {{PAY-FOREIGN.record_id}}.")
    with caplog.at_level(logging.WARNING):
        report = run(c, make(c, explanation=text), registry=registry)
    assert_only(report, Rule.C9)
    assert report.disposition is Disposition.REJECT
    messages = [r.getMessage() for r in caplog.records]
    assert any(repr(foreign) in m and "ORD-00047" in m for m in messages), messages
    assert not any("MCH-" in m for m in messages), messages


def test_us32_a_claim_on_money_still_on_its_way_is_rejected_by_c4(data: DataRun) -> None:
    c = named(data, "ORD-02186")
    assert isinstance(c.decision, Wait) and c.cause == "IN_TRANSIT"  # a wait makes no proposal
    report = run(c, answer(c, ("CLAIM",), "CARRIER"))
    assert_only(report, Rule.C4)
    assert report.disposition is Disposition.REJECT


def test_us32_a_text_that_calls_the_waiting_money_lost_is_replaced_under_c11(data: DataRun) -> None:
    c = named(data, "ORD-02186")
    report = run(c, make(c, explanation=("Khoản này đã mất.", "This money is lost.")))
    assert_only(report, Rule.C11)
    assert report.disposition is Disposition.PASS_WITH_WARNINGS
