"""What stops a run or shapes it (AC-116 to AC-120): the budget with a reserve per case, a budget of
zero over stored cases, the limit, the stop after failed cases in a row, and the pool. The criteria
are in `ACCEPTANCE_STORE.md` in this folder.

The pool tests make four cases meet inside the fake client, so they read the overlap and never
sample it with timers."""

import importlib
import threading
from pathlib import Path
from typing import Any

import pytest

from mra.batch.run import service_failed
from tests.batch.run_support import (
    EXCEPTIONS,
    GOOD_ORDERS,
    LIVE_ORDERS,
    OTHER_RUN_ID,
    RUN_ID,
    OrderClient,
    bad_on_routine,
    bad_then_down,
    batch,
    case_cost,
    investigation_rows,
    merchant_id,
    open_store,
)


class _StopReasons:
    """The members of `mra.batch.run.StopReason`, looked up when a test reads one."""

    def __getattr__(self, name: str) -> Any:
        return getattr(importlib.import_module("mra.batch.run").StopReason, name)


StopReason = _StopReasons()
COST = case_cost()
RESERVE = 5_000
assert COST < RESERVE


# --- AC-116: the budget -----------------------------------------------------------------------


@pytest.mark.parametrize(
    ("budget", "started"),
    [
        (RESERVE - 1, 0),
        (RESERVE, 1),
        (2 * COST + RESERVE - 1, 2),  # the third needs 2 * COST + RESERVE
        (2 * COST + RESERVE, 3),
        (3 * COST + RESERVE - 1, 3),
        (3 * COST + RESERVE, 4),
    ],
)
def test_ac116_a_case_starts_only_while_spent_plus_the_reserves_fit_the_budget(
    tmp_path: Path, budget: int, started: int
) -> None:
    store = open_store(tmp_path)
    client = OrderClient()
    report = batch(store, GOOD_ORDERS, client, budget=budget, reserve=RESERVE)
    assert len(report.outcomes) == started
    assert client.orders_asked == GOOD_ORDERS[:started]
    assert report.not_started == len(GOOD_ORDERS) - started
    assert report.selected == len(GOOD_ORDERS)
    assert report.stopped is StopReason.BUDGET
    assert report.cost_microcents == started * COST <= budget
    assert report.over_reserve == 0


def test_ac116_a_case_that_costs_more_than_the_reserve_is_counted_and_nothing_starts_after_it(
    tmp_path: Path,
) -> None:
    store = open_store(tmp_path)
    client = OrderClient()
    report = batch(store, GOOD_ORDERS, client, budget=10**9, reserve=COST - 1)
    assert len(report.outcomes) == 1
    assert report.over_reserve == 1
    assert report.stopped is StopReason.BUDGET
    assert report.not_started == len(GOOD_ORDERS) - 1
    assert client.orders_asked == GOOD_ORDERS[:1]
    assert report.cost_microcents == COST


def test_ac116_a_case_that_costs_exactly_the_reserve_is_not_over_it(tmp_path: Path) -> None:
    store = open_store(tmp_path)
    report = batch(store, GOOD_ORDERS[:2], OrderClient(), budget=10**9, reserve=COST)
    assert report.over_reserve == 0 and len(report.outcomes) == 2 and report.stopped is None


def test_ac116_with_a_pool_the_cost_stays_within_the_budget_and_at_most_two_cases_are_in_flight(
    tmp_path: Path,
) -> None:
    store = open_store(tmp_path)
    client = OrderClient()
    budget = 2 * RESERVE + 2_000  # two reserves and a little: never three cases in flight
    report = batch(store, LIVE_ORDERS, client, pool=4, budget=budget, reserve=RESERVE)
    assert report.stopped is StopReason.BUDGET
    assert report.cost_microcents <= budget
    assert client.max_cases_at_once <= 2
    assert len(report.outcomes) + report.not_started == report.selected
    assert 1 <= len(report.outcomes) < len(LIVE_ORDERS)


# --- AC-117: budget zero --------------------------------------------------------------------------


def test_ac117_with_every_key_stored_a_budget_of_zero_runs_every_case_from_the_store(
    tmp_path: Path,
) -> None:
    store = open_store(tmp_path)
    batch(store, GOOD_ORDERS, OrderClient())
    silent = OrderClient(forbid=True)
    report = batch(store, GOOD_ORDERS, silent, run_id=OTHER_RUN_ID, budget=0, reserve=RESERVE)
    assert silent.log == []
    assert len(report.outcomes) == len(GOOD_ORDERS) and report.not_started == 0
    assert report.stopped is None and report.cost_microcents == 0 and report.over_reserve == 0


def test_ac117_with_nothing_stored_a_budget_of_zero_starts_no_case(tmp_path: Path) -> None:
    store = open_store(tmp_path)
    client = OrderClient()
    report = batch(store, GOOD_ORDERS, client, budget=0, reserve=RESERVE)
    assert client.log == [] and report.outcomes == ()
    assert report.stopped is StopReason.BUDGET and report.not_started == len(GOOD_ORDERS)


# --- AC-118: the limit ----------------------------------------------------------------------------


def test_ac118_a_limit_counts_the_cases_that_needed_the_model_and_the_next_run_moves_on(
    tmp_path: Path,
) -> None:
    store = open_store(tmp_path)
    first_client = OrderClient()
    first = batch(store, GOOD_ORDERS, first_client, limit=2)
    assert first_client.orders_asked == GOOD_ORDERS[:2]
    assert len(first.outcomes) == 2 and first.not_started == 3
    assert first.stopped is StopReason.LIMIT

    second_client = OrderClient()
    second = batch(store, GOOD_ORDERS, second_client, limit=2)
    assert second_client.orders_asked == GOOD_ORDERS[2:4]
    assert len(second.outcomes) == 4 and second.not_started == 1
    assert [o.recorded.stored for o in second.outcomes] == [False, False, True, True]
    assert second.stopped is StopReason.LIMIT

    third_client = OrderClient()
    third = batch(store, GOOD_ORDERS, third_client, limit=2)
    assert third_client.orders_asked == GOOD_ORDERS[4:]
    assert len(third.outcomes) == 5 and third.not_started == 0
    assert third.stopped is None


# --- AC-119: failures in a row ------------------------------------------------------


def test_ac119_three_failed_cases_in_a_row_stop_the_run(tmp_path: Path) -> None:
    store = open_store(tmp_path)
    client = OrderClient(fail_all=True)
    report = batch(store, GOOD_ORDERS, client, pool=1, stop_after=3)
    assert report.stopped is StopReason.FAILURES
    assert len(report.outcomes) == 3 and report.not_started == 2
    assert client.orders_asked == GOOD_ORDERS[:3]
    path = tmp_path / "workflow.sqlite3"
    live = investigation_rows(path, "source = 'LIVE'")
    assert [(r["status"], r["failure_class"]) for r in live] == [("FAILED", "API_ERROR")] * 3
    for order in GOOD_ORDERS[:3]:
        view = store.latest_case(merchant_id(), order, RUN_ID)
        assert view is not None and view.shown.value == "RULES_ONLY"
        assert view.shown_run is not None
        assert view.shown_run.investigation.source.value == "DETERMINISTIC"
    assert store.latest_case(merchant_id(), GOOD_ORDERS[3], RUN_ID) is None


def test_ac119_a_case_that_gets_an_answer_resets_the_count(tmp_path: Path) -> None:
    store = open_store(tmp_path)
    failing = [o for i, o in enumerate(GOOD_ORDERS) if i != 2]
    report = batch(store, GOOD_ORDERS, OrderClient(fail_orders=failing), pool=1, stop_after=3)
    assert report.stopped is None
    assert len(report.outcomes) == len(GOOD_ORDERS) and report.not_started == 0


def test_ac119_a_bad_schema_followed_by_a_good_upper_run_is_not_a_failed_case(
    tmp_path: Path,
) -> None:
    store = open_store(tmp_path)
    client = OrderClient(hook=bad_on_routine)
    report = batch(store, GOOD_ORDERS[:3], client, pool=1, stop_after=1)
    assert report.stopped is None and report.not_started == 0
    assert len(report.outcomes) == 3
    for outcome in report.outcomes:
        assert [str(r.investigation.tier) for r in outcome.case.live_runs] == ["routine", "upper"]
        assert not service_failed(outcome.case)


def test_ac119_a_bad_schema_followed_by_a_service_failure_is_a_failed_case(
    tmp_path: Path,
) -> None:
    store = open_store(tmp_path)
    client = OrderClient(hook=bad_then_down)
    report = batch(store, GOOD_ORDERS[:3], client, pool=1, stop_after=1)
    assert report.stopped is StopReason.FAILURES
    assert len(report.outcomes) == 1 and report.not_started == 2
    (outcome,) = report.outcomes
    assert tuple(e.value for e in outcome.case.escalation) == ("BAD_SCHEMA",)
    assert service_failed(outcome.case)


# --- AC-120: the pool ---------------------------------------------------------------


class Rendezvous:
    """Holds the first request of the first four cases after the first until all four are inside
    the client, which proves they overlap; nothing else waits."""

    def __init__(self, first: str, parties: int = 4) -> None:
        self.first = first
        self.parties = parties
        self.barrier = threading.Barrier(parties, timeout=20.0)
        self.joined: set[str] = set()
        self.lock = threading.Lock()

    def __call__(self, order: str, stage: int) -> None:
        if order == self.first or stage != 1:
            return
        with self.lock:
            if order in self.joined or len(self.joined) >= self.parties:
                return
            self.joined.add(order)
        self.barrier.wait()


def test_ac120_four_cases_overlap_and_no_more_the_first_runs_alone_and_stores_stay_on_one_thread(
    tmp_path: Path,
) -> None:
    store = open_store(tmp_path)
    client = OrderClient(gate=Rendezvous(EXCEPTIONS[0]))
    me = threading.get_ident()
    report = batch(store, LIVE_ORDERS, client, pool=4)
    assert len(report.outcomes) == 6 and report.stopped is None
    assert client.max_cases_at_once == 4

    first = [c for c in client.log if c.order == EXCEPTIONS[0]]
    others = [c for c in client.log if c.order != EXCEPTIONS[0]]
    assert first and others
    assert max(c.end for c in first) < min(c.start for c in others)

    assert store.threads and set(store.threads) == {me}
    assert {c.thread for c in others} != {me}


def test_ac120_a_pool_of_one_never_overlaps(tmp_path: Path) -> None:
    store = open_store(tmp_path)
    client = OrderClient()
    batch(store, GOOD_ORDERS, client, pool=1)
    assert client.max_cases_at_once == 1
    assert client.orders_asked == GOOD_ORDERS
