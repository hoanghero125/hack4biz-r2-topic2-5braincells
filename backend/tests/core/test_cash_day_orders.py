"""The orders and the total of one cash day come from one function (design 3.6): the evidence
reads its day total from it and the agent's drawer tool reads the same figures, so a day is counted
the same way in both. A day holds the captured cash payments that have a gateway link and that
were completed on that day in package time (UTC+7); an order that paid on two days belongs to
both, and each day counts only that day's payment.

The criteria are in `ACCEPTANCE_AGENT.md` in this folder."""

import ast
from dataclasses import fields, replace
from datetime import UTC, date, datetime
from pathlib import Path

from mra.core.evidence import CashDayOrders, cash_day_orders
from mra.core.match import match_scope
from mra.core.params import DEFAULT_PARAMS
from mra.core.pipeline import run_merchant
from mra.core.records import PACKAGE_TZ, OrderId, Payment, PaymentId
from mra.core.scope import MerchantScope
from tests.core.causes_support import EXPECTS, mini_dataset, mini_run, scope_of

CORE = Path(__file__).resolve().parents[2] / "src" / "mra" / "core"
SHORT_DAY = date(2026, 9, 8)
EXACT_DAY = date(2026, 9, 9)
EMPTY_DAY = date(2026, 9, 10)
SHORT_TAGS = ("cash_day_other_order_1", "cash_day_other_order_2", "cash_drawer_short")
EXACT_TAGS = ("cash_exact_day_1", "cash_exact_day_2")
EXTRA_PAYMENT = PaymentId("PAY-EXTRA-CASH")


def order_of(tag: str) -> OrderId:
    return OrderId(EXPECTS[tag].order)


def mini_cash_scope() -> MerchantScope:
    return scope_of(order_of("cash_drawer_short"))


def sorted_orders(tags: tuple[str, ...]) -> tuple[OrderId, ...]:
    return tuple(sorted(order_of(tag) for tag in tags))


# --- the mini cash days ---------------------------------------------------------------------------


def test_ac3_the_short_day_has_its_three_orders_and_its_total() -> None:
    scope = mini_cash_scope()
    day = cash_day_orders(scope, match_scope(scope), SHORT_DAY)
    assert day.business_date == SHORT_DAY
    assert day.order_ids == sorted_orders(SHORT_TAGS)
    assert day.total_vnd == 320_000


def test_ac3_the_exact_day_has_its_two_orders_and_only_its_own_total() -> None:
    scope = mini_cash_scope()
    day = cash_day_orders(scope, match_scope(scope), EXACT_DAY)
    assert day.business_date == EXACT_DAY
    assert day.order_ids == sorted_orders(EXACT_TAGS)
    assert day.total_vnd == 120_000


def test_ac3_the_drawer_is_the_row_of_that_date() -> None:
    scope = mini_cash_scope()
    links = match_scope(scope)
    rows = {row.business_date: row for row in scope.cash_days}
    assert set(rows) >= {SHORT_DAY, EXACT_DAY}
    for day in (SHORT_DAY, EXACT_DAY):
        assert cash_day_orders(scope, links, day).drawer == rows[day]


def test_ac3_a_day_with_no_cash_payment_and_no_drawer_row_is_empty() -> None:
    scope = mini_cash_scope()
    assert EMPTY_DAY not in {row.business_date for row in scope.cash_days}
    day = cash_day_orders(scope, match_scope(scope), EMPTY_DAY)
    assert day == CashDayOrders(business_date=EMPTY_DAY, drawer=None, order_ids=(), total_vnd=0)


def test_ac3_the_result_is_a_frozen_value_with_the_four_fields_in_order() -> None:
    assert [f.name for f in fields(CashDayOrders)] == [
        "business_date",
        "drawer",
        "order_ids",
        "total_vnd",
    ]
    scope = mini_cash_scope()
    day = cash_day_orders(scope, match_scope(scope), SHORT_DAY)
    assert isinstance(day.order_ids, tuple)
    assert type(day.total_vnd) is int
    assert len(set(day.order_ids)) == len(day.order_ids)


def test_ac3_every_mini_cash_order_has_its_evidence_day_total_from_the_function() -> None:
    """The evidence's own day total and drawer are what the function returns for its day."""
    dataset = mini_dataset()
    checked = 0
    for merchant_id, merchant_run in mini_run().merchant_runs.items():
        scope = dataset.scope(merchant_id)
        links = match_scope(scope)
        for ev in merchant_run.evidence.values():
            if ev.cash_day is None:
                continue
            day = cash_day_orders(scope, links, ev.cash_day.business_date)
            assert ev.cash_day.day_cash_payments_vnd == day.total_vnd
            assert day.drawer is not None
            assert day.drawer.expected_cash_vnd == ev.cash_day.expected_cash_vnd
            assert day.drawer.counted_cash_vnd == ev.cash_day.counted_cash_vnd
            assert day.drawer.variance_vnd == ev.cash_day.variance_vnd
            assert str(ev.order_id) in day.order_ids
            checked += 1
    assert checked == len(SHORT_TAGS) + len(EXACT_TAGS)


def test_ac3_the_evidence_takes_its_day_total_from_the_function() -> None:
    """One selection: the evidence's cash-day step calls the function (design 3.6)."""
    tree = ast.parse((CORE / "evidence.py").read_text(encoding="utf-8"))
    (step,) = [
        n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef) and n.name == "_cash_day"
    ]
    called = [
        n.func.id
        for n in ast.walk(step)
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Name)
    ]
    assert "cash_day_orders" in called


# --- scenarios edited in memory -------------------------------------------------------------------


def with_extra_payment(scope: MerchantScope, order_id: OrderId, **changes: object) -> MerchantScope:
    """The scope with one more payment: a copy of a captured cash payment of `order_id`, so it is
    linked to the same order by its gateway reference, with `changes` applied."""
    reference = scope.orders[order_id].channel_order_ref
    base = next(
        pay
        for pay in scope.payments
        if pay.method_code == "CASH" and pay.provider_order_ref == reference
    )
    extra = replace(base, payment_id=EXTRA_PAYMENT, **changes)  # type: ignore[arg-type]
    return replace(scope, payments=(*scope.payments, extra))


def extra_of(scope: MerchantScope) -> Payment:
    return next(pay for pay in scope.payments if pay.payment_id == EXTRA_PAYMENT)


def package_time(day: date, hour: int) -> datetime:
    return datetime(day.year, day.month, day.day, hour, 0, tzinfo=PACKAGE_TZ)


def test_ac3_an_order_that_paid_on_two_days_counts_only_each_days_own_payment() -> None:
    """The short day holds 320,000 and the exact day 120,000. A second payment of 201,000 by one
    order of the short day, completed on the exact day, adds to the exact day only."""
    order_id = order_of("cash_day_other_order_2")
    later = package_time(EXACT_DAY, 14)
    scope = with_extra_payment(
        mini_cash_scope(),
        order_id,
        amount_vnd=201_000,
        initiated_at=later,
        completed_at=later,
    )
    links = match_scope(scope)
    # the scenario holds: the order has captured cash on both days, linked by gateway reference
    cash = [p for p in links.payments_by_order[order_id] if p.method_code == "CASH"]
    assert sorted(p.completed_at.date() for p in cash if p.completed_at) == [SHORT_DAY, EXACT_DAY]
    assert extra_of(scope).status == "success"

    short = cash_day_orders(scope, links, SHORT_DAY)
    exact = cash_day_orders(scope, links, EXACT_DAY)
    assert short.total_vnd == 320_000
    assert short.order_ids == sorted_orders(SHORT_TAGS)
    assert exact.total_vnd == 120_000 + 201_000
    assert exact.order_ids == tuple(sorted({*sorted_orders(EXACT_TAGS), order_id}))


def test_ac3_the_evidence_of_the_two_day_order_counts_its_first_day_only() -> None:
    order_id = order_of("cash_day_other_order_2")
    later = package_time(EXACT_DAY, 14)
    scope = with_extra_payment(
        mini_cash_scope(), order_id, amount_vnd=201_000, initiated_at=later, completed_at=later
    )
    ev = run_merchant(scope, DEFAULT_PARAMS).evidence[order_id]
    assert ev.cash_day is not None
    assert ev.cash_day.business_date == SHORT_DAY
    assert ev.cash_day.day_cash_payments_vnd == 320_000


def test_ac3_a_payment_just_after_midnight_in_package_time_belongs_to_the_next_day() -> None:
    """Completed at 17:30 UTC on the 8th is 00:30 on the 9th in package time."""
    order_id = order_of("cash_day_other_order_2")
    moment = datetime(2026, 9, 8, 17, 30, tzinfo=UTC)
    scope = with_extra_payment(
        mini_cash_scope(), order_id, amount_vnd=5_000, initiated_at=moment, completed_at=moment
    )
    links = match_scope(scope)
    assert extra_of(scope) in links.payments_by_order[order_id]
    assert cash_day_orders(scope, links, SHORT_DAY).total_vnd == 320_000
    assert cash_day_orders(scope, links, EXACT_DAY).total_vnd == 125_000


def test_ac3_a_payment_just_before_midnight_in_package_time_belongs_to_that_day() -> None:
    """Completed at 16:59 UTC on the 8th is 23:59 on the 8th in package time."""
    order_id = order_of("cash_day_other_order_2")
    moment = datetime(2026, 9, 8, 16, 59, tzinfo=UTC)
    scope = with_extra_payment(
        mini_cash_scope(), order_id, amount_vnd=5_000, initiated_at=moment, completed_at=moment
    )
    links = match_scope(scope)
    assert extra_of(scope) in links.payments_by_order[order_id]
    assert cash_day_orders(scope, links, SHORT_DAY).total_vnd == 325_000
    assert cash_day_orders(scope, links, EXACT_DAY).total_vnd == 120_000


def test_ac3_a_cash_payment_with_no_gateway_link_is_not_counted() -> None:
    order_id = order_of("cash_day_other_order_2")
    noon = package_time(SHORT_DAY, 13)
    scope = with_extra_payment(
        mini_cash_scope(),
        order_id,
        amount_vnd=9_000,
        initiated_at=noon,
        completed_at=noon,
        provider_order_ref="",
        provider_order_ref_raw="",
    )
    links = match_scope(scope)
    assert EXTRA_PAYMENT in {p.payment_id for p in links.unattached}
    day = cash_day_orders(scope, links, SHORT_DAY)
    assert day.total_vnd == 320_000
    assert day.order_ids == sorted_orders(SHORT_TAGS)


def test_ac3_a_cash_payment_that_was_not_captured_is_not_counted() -> None:
    order_id = order_of("cash_day_other_order_2")
    noon = package_time(SHORT_DAY, 13)
    scope = with_extra_payment(
        mini_cash_scope(),
        order_id,
        amount_vnd=9_000,
        initiated_at=noon,
        completed_at=None,
        status="pending",
    )
    links = match_scope(scope)
    assert extra_of(scope) in links.payments_by_order[order_id]
    assert cash_day_orders(scope, links, SHORT_DAY).total_vnd == 320_000


def test_ac3_a_payment_by_another_method_on_the_same_day_is_not_counted() -> None:
    order_id = order_of("cash_day_other_order_2")
    noon = package_time(SHORT_DAY, 13)
    scope = with_extra_payment(
        mini_cash_scope(),
        order_id,
        amount_vnd=9_000,
        initiated_at=noon,
        completed_at=noon,
        method_code="TRANSFER",
    )
    links = match_scope(scope)
    assert extra_of(scope) in links.payments_by_order[order_id]
    assert cash_day_orders(scope, links, SHORT_DAY).total_vnd == 320_000
