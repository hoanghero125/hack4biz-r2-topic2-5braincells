"""The period revenue bridge on the organisers' package: it ties for every merchant. Every test
carries the `data` marker and is skipped without the package."""

from pathlib import Path

import pytest

from mra.core.entitlement import MoneyLabel
from mra.core.params import DEFAULT_PARAMS as P
from tests.core.assess_builders import DataRun, load_data_run
from tests.core.period_revenue_support import tie_failures

pytestmark = pytest.mark.data


@pytest.fixture(scope="module")
def data(data_root: Path) -> DataRun:
    return load_data_run(data_root)


def test_the_bridge_ties_for_every_merchant_of_the_package(data: DataRun) -> None:
    failures = {
        str(merchant_id): found
        for merchant_id, run in data.run.merchant_runs.items()
        if (found := tie_failures(data.dataset.scope(merchant_id), run, P))
    }
    assert len(data.run.merchant_runs) == 40
    assert failures == {}


def test_the_cash_day_convention_line_shows_where_a_drawer_day_holds_another_order(
    data: DataRun,
) -> None:
    from mra.core.period_revenue import BridgeLine, period_revenue

    totals = [
        period_revenue(data.dataset.scope(merchant_id), run, P).total
        for merchant_id, run in data.run.merchant_runs.items()
    ]
    shown = [t for t in totals if t.lines[BridgeLine.CASH_DAY_CONVENTION] != 0]
    assert all(t.lines[BridgeLine.CASH_DAY_CONVENTION] < 0 for t in shown)
    assert shown
    for t in shown:
        assert t.labels[BridgeLine.CASH_DAY_CONVENTION] == (MoneyLabel.REPORTING_CONVENTION,)
        assert MoneyLabel.REPORTING_CONVENTION in t.labels[BridgeLine.SALES_RECEIVED]


def test_each_open_line_is_made_of_whole_orders_of_one_status(data: DataRun) -> None:
    """The screen links money on the way to the orders inside their term, the shortfall to the
    shortfall orders and the overpayment to the overpaid ones: on the package each line is exactly
    the orders of that status, so the list a link opens adds up to the line."""
    from mra.core.period_revenue import BridgeLine, order_bridge
    from mra.core.sizing import DifferenceType

    status_of = {
        BridgeLine.ON_THE_WAY: DifferenceType.DELAY,
        BridgeLine.OPEN_OWED: DifferenceType.LOSS,
        BridgeLine.OPEN_HELD: DifferenceType.EXCESS,
    }
    mismatches = []
    for merchant_id, run in data.run.merchant_runs.items():
        scope = data.dataset.scope(merchant_id)
        for order_id, assessment in run.assessments.items():
            lines = order_bridge(scope, run, order_id, P).lines
            for line, status in status_of.items():
                if (lines[line] != 0) != (assessment.difference_type is status):
                    mismatches.append((str(order_id), line.value))
    assert mismatches == []


def test_the_bank_sales_credits_reconcile_to_the_sales_money_received_line_by_line(
    data: DataRun,
) -> None:
    """On the package every part of the gap between the statement's sales credits and the money
    received order by order is named: nothing is left unreconciled, and each part equals the
    figure the measures compute on their own."""
    from mra.core.measures import merchant_measures
    from mra.core.period_revenue import CreditToReceived, period_revenue

    left = {}
    apart = []
    for merchant_id, run in data.run.merchant_runs.items():
        scope = data.dataset.scope(merchant_id)
        lines = period_revenue(scope, run, P).credits.reconciling
        measures = merchant_measures(scope, run, P)
        if lines[CreditToReceived.NOT_RECONCILED_BY_LINE]:
            left[str(merchant_id)] = lines[CreditToReceived.NOT_RECONCILED_BY_LINE]
        expected = {
            CreditToReceived.REFUND_BATCHES: -measures.credits.refund_batches_vnd,
            CreditToReceived.CHARGEBACKS: -measures.credits.chargebacks_vnd,
            CreditToReceived.COSTS_NETTED_IN_PAYOUTS: measures.total.period_costs_vnd,
        }
        apart += [(str(merchant_id), k.value) for k, v in expected.items() if lines[k] != v]
        assert lines[CreditToReceived.CASH_AT_COUNTER] >= 0
    assert left == {}
    assert apart == []
