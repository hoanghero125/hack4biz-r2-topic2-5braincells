"""The period revenue bridge on the organisers' package: it ties for every merchant. Every test
carries the `data` marker and is skipped without the package."""

from datetime import date
from pathlib import Path

import pytest

from mra.core.entitlement import MoneyLabel
from mra.core.params import DEFAULT_PARAMS as P
from mra.core.period_revenue import RevenueBridge
from mra.core.records import MerchantId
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


def test_us49_the_lines_of_mch_018_add_up_to_each_columns_revenue(data: DataRun) -> None:
    from mra.core.period_revenue import BridgeLine, period_revenue

    mch_018 = MerchantId("MCH-018")
    revenue = period_revenue(data.dataset.scope(mch_018), data.run.merchant_runs[mch_018], P)
    assert (revenue.period_from, revenue.period_to) == (date(2026, 9, 1), date(2026, 12, 2))

    def lines(column: RevenueBridge) -> dict[BridgeLine, int]:
        return {line: amount for line, amount in column.lines.items() if amount}

    web, pos = revenue.by_channel["WEB"], revenue.by_channel["POS"]
    assert lines(web) == {
        BridgeLine.SALES_RECEIVED: 5_849_025,
        BridgeLine.PAYMENT_FEE: 211_095,
        BridgeLine.BUYER_SHIPPING: -830_000,
        BridgeLine.ON_THE_WAY: 341_990,
        BridgeLine.OPEN_OWED: 1_853_890,
    }
    assert lines(pos) == {
        BridgeLine.SALES_RECEIVED: 4_586_615,
        BridgeLine.PAYMENT_FEE: 42_506,
        BridgeLine.ON_THE_WAY: 1_169_879,
    }
    assert (web.gross_vnd, pos.gross_vnd, revenue.total.gross_vnd) == (
        7_426_000,
        5_799_000,
        13_225_000,
    )
    for column in (web, pos, revenue.total):
        assert sum(column.lines.values()) == column.gross_vnd


def test_us50_the_owner_top_up_and_the_interest_of_mch_018_are_credits_apart(
    data: DataRun,
) -> None:
    from mra.core.period_revenue import CreditKind, period_revenue

    mch_018 = MerchantId("MCH-018")
    credits = period_revenue(
        data.dataset.scope(mch_018), data.run.merchant_runs[mch_018], P
    ).credits.non_sales
    assert {kind: sum(c.amount_vnd for c in credits if c.kind is kind) for kind in CreditKind} == {
        **dict.fromkeys(CreditKind, 0),
        CreditKind.OWNER_TOPUP: 80_000_000,
        CreditKind.BANK_INTEREST: 235_000,
    }


def test_us51_the_150_bps_deduction_of_mch_001_is_a_contract_deduction_line(data: DataRun) -> None:
    from mra.core.period_revenue import BridgeLine, period_revenue

    mch_001 = MerchantId("MCH-001")
    scope = data.dataset.scope(mch_001)
    (contract,) = [c for c in scope.contracts if c.contract_id == "CTR-0010"]
    assert (contract.provider_code, contract.withholding_bps) == ("GRABFOOD", 150)
    revenue = period_revenue(scope, data.run.merchant_runs[mch_001], P)
    assert revenue.by_channel["GRAB"].lines[BridgeLine.CONTRACT_DEDUCTION] == 80_985
