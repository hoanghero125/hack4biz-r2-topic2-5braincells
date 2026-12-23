"""A refused order among others with a pool (AC-135): the case gives back the limit slot and the
reserve it held while it was in flight, so the next case starts in its place. The criteria are in
`ACCEPTANCE_STORE.md` in this folder."""

from pathlib import Path

import pytest

from mra.batch.run import StopReason
from mra.core.records import OrderId
from tests.batch.run_support import GOOD_ORDERS, OrderClient, case_cost, open_store
from tests.batch.test_run_refused import FIRST, LAST, REFUSED, go, refused_of, stored_orders

FOURTH = "ORD-0049"
ORDERS = [FIRST, REFUSED, LAST, FOURTH]
RESERVE = 5_000
assert case_cost() < RESERVE
assert {FIRST, LAST, FOURTH} <= set(GOOD_ORDERS)


@pytest.mark.parametrize("pool", [1, 4])
def test_ac135_a_refused_order_takes_no_limit_slot_whatever_the_pool(
    tmp_path: Path, pool: int
) -> None:
    store = open_store(tmp_path)
    client = OrderClient()
    report = go(store, ORDERS, client, limit=2, pool=pool)
    assert stored_orders(store, ORDERS) == [FIRST, LAST]
    assert refused_of(report) == (OrderId(REFUSED),)
    assert report.stopped is StopReason.LIMIT
    assert report.not_started == 1
    assert len(report.outcomes) == 2
    assert {call.order for call in client.log} == {FIRST, LAST}


@pytest.mark.parametrize("pool", [1, 4])
def test_ac135_a_refused_order_holds_no_reserve_whatever_the_pool(
    tmp_path: Path, pool: int
) -> None:
    store = open_store(tmp_path)
    client = OrderClient()
    report = go(store, ORDERS, client, pool=pool, budget=2 * RESERVE, reserve=RESERVE)
    assert stored_orders(store, ORDERS) == [FIRST, LAST]
    assert refused_of(report) == (OrderId(REFUSED),)
    assert report.stopped is StopReason.BUDGET
    assert report.not_started == 1
    assert report.over_reserve == 0
    assert {call.order for call in client.log} == {FIRST, LAST}


def test_ac135_two_refused_orders_in_flight_take_nothing_either(tmp_path: Path) -> None:
    store = open_store(tmp_path)
    orders = [REFUSED, FIRST, LAST, FOURTH]
    report = go(store, orders, OrderClient(), limit=2, pool=4)
    assert stored_orders(store, orders) == [FIRST, LAST]
    assert refused_of(report) == (OrderId(REFUSED),)
    assert report.stopped is StopReason.LIMIT and report.not_started == 1


def test_ac135_without_a_refused_order_the_limit_still_stops_the_run(tmp_path: Path) -> None:
    store = open_store(tmp_path)
    orders = [FIRST, LAST, FOURTH]
    report = go(store, orders, OrderClient(), limit=2, pool=4)
    assert stored_orders(store, orders) == [FIRST, LAST]
    assert report.stopped is StopReason.LIMIT and report.not_started == 1
    assert refused_of(report) == ()
