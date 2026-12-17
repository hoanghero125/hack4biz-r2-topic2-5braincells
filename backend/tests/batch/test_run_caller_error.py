"""An error on the calling thread (AC-138 to AC-141): when the callback of a finished case, the
planning of a case or a store write raises, or the run is interrupted, no further case starts,
every case already running is stored, and the first error is raised again. The criteria are in
`ACCEPTANCE_STORE.md` in this folder."""

import importlib
import logging
import sqlite3
import threading
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from mra.batch.run import BatchReport, CaseOutcome, run_batch
from mra.core.records import OrderId
from tests.batch.run_support import (
    GOOD_ORDERS,
    LIVE_ORDERS,
    RUN_ID,
    OrderClient,
    WatchedStore,
    fixed_now,
    merchant_id,
    merchant_run,
    merchant_scope,
    open_store,
    settings,
)

SENTINEL = "quokka-caller-sentinel-text"
WAIT = 20.0  # an upper bound for a wait that the code under test ends at once; never a sample


def run(
    store: WatchedStore,
    orders: list[str],
    client: OrderClient,
    on_case: Callable[[CaseOutcome], None] | None = None,
) -> BatchReport:
    return run_batch(
        store,
        merchant_run(),
        merchant_scope(),
        [OrderId(o) for o in orders],
        client=client,
        run_id=RUN_ID,
        settings=settings(pool=4),
        now=fixed_now,
        on_case=on_case,
    )


def stored(store: WatchedStore, orders: list[str]) -> list[str]:
    return [o for o in orders if store.latest_case(merchant_id(), o, RUN_ID) is not None]


# --- AC-138: the callback raises ---------------------------------------------------------------


def test_ac138_a_callback_error_starts_no_case_and_stores_every_case_that_was_running(
    tmp_path: Path,
) -> None:
    store = open_store(tmp_path)
    orders = LIVE_ORDERS  # six: the first runs alone, four more start at once, one waits
    running, released = threading.Event(), threading.Event()
    seen: list[CaseOutcome] = []

    def hold(order: str, stage: int) -> None:
        # the cases after the second wait inside their first request until the callback has raised
        if order in orders[2:5] and stage == 1:
            running.set()
            assert released.wait(WAIT)

    def on_case(outcome: CaseOutcome) -> None:
        seen.append(outcome)
        if len(seen) == 2:
            assert running.wait(WAIT)
            released.set()
            raise BrokenPipeError("stdout closed")

    client = OrderClient(gate=hold)
    with pytest.raises(BrokenPipeError):
        run(store, orders, client, on_case)
    asked = client.orders_asked
    assert orders[5] not in asked
    assert set(orders[:5]) == set(asked)
    assert stored(store, orders) == orders[:5]
    assert len(seen) == 2


def test_ac138_every_asked_order_has_a_case_row_and_its_investigation_rows(tmp_path: Path) -> None:
    store = open_store(tmp_path)
    release = threading.Event()

    def hold(order: str, stage: int) -> None:
        if order in GOOD_ORDERS[2:] and stage == 1:
            assert release.wait(WAIT)

    def on_case(outcome: CaseOutcome) -> None:
        if str(outcome.order_id) == GOOD_ORDERS[1]:
            release.set()
            raise RuntimeError(SENTINEL)

    client = OrderClient(gate=hold)
    with pytest.raises(RuntimeError):
        run(store, GOOD_ORDERS, client, on_case)
    path = tmp_path / "workflow.sqlite3"
    conn = sqlite3.connect(path)
    try:
        cases = {r[0] for r in conn.execute("SELECT order_id FROM investigation_cases")}
        found = conn.execute("SELECT order_id FROM investigations WHERE source = 'LIVE'")
        live = {r[0] for r in found}
    finally:
        conn.close()
    assert set(client.orders_asked) == cases == live


def test_ac138_the_first_error_is_the_one_raised(tmp_path: Path) -> None:
    store = open_store(tmp_path)
    calls: list[str] = []

    def on_case(outcome: CaseOutcome) -> None:
        calls.append(str(outcome.order_id))
        if len(calls) >= 2:
            raise ValueError(f"callback {len(calls)}")

    client = OrderClient()
    with pytest.raises(ValueError, match="callback 2"):
        run(store, GOOD_ORDERS, client, on_case)
    assert set(stored(store, GOOD_ORDERS)) == set(client.orders_asked)
    assert len(client.orders_asked) >= 2


# --- AC-140, AC-141: any error on the calling thread ---------------------------------------------


def test_ac140_an_error_while_planning_a_case_starts_no_case_and_stores_the_running_ones(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    store = open_store(tmp_path)
    run_module: Any = importlib.import_module("mra.batch.run")
    orders = LIVE_ORDERS  # the sixth is planned once a slot frees; three others wait in a worker
    release = threading.Event()
    calling = threading.get_ident()
    real = run_module.investigation_key

    def hold(order: str, stage: int) -> None:
        if order in orders[1:4] and stage == 1:
            assert release.wait(WAIT)

    def key(scope: Any, order: Any, tier: Any, **options: Any) -> str:
        if threading.get_ident() == calling and str(order) == orders[5]:
            release.set()
            raise RuntimeError(SENTINEL)
        found: str = real(scope, order, tier, **options)
        return found

    monkeypatch.setattr(run_module, "investigation_key", key)
    client = OrderClient(gate=hold)
    with pytest.raises(RuntimeError, match=SENTINEL):
        run(store, orders, client)
    asked = client.orders_asked
    assert orders[5] not in asked
    assert set(orders[1:4]) <= set(asked)
    assert stored(store, orders) == [o for o in orders if o in asked]


def test_ac141_an_interrupt_in_the_callback_stores_every_case_that_was_running(
    tmp_path: Path,
) -> None:
    store = open_store(tmp_path)
    release = threading.Event()

    def hold(order: str, stage: int) -> None:
        if order in GOOD_ORDERS[2:] and stage == 1:
            assert release.wait(WAIT)

    def on_case(outcome: CaseOutcome) -> None:
        if str(outcome.order_id) == GOOD_ORDERS[1]:
            release.set()
            raise KeyboardInterrupt  # what Ctrl-C does while the calling thread prints

    client = OrderClient(gate=hold)
    with pytest.raises(KeyboardInterrupt):
        run(store, GOOD_ORDERS, client, on_case)
    asked = client.orders_asked
    assert set(GOOD_ORDERS[:4]) <= set(asked)
    assert stored(store, GOOD_ORDERS) == [o for o in GOOD_ORDERS if o in asked]


def test_ac141_an_interrupt_leaves_no_case_without_its_investigation_rows(tmp_path: Path) -> None:
    store = open_store(tmp_path)
    release = threading.Event()

    def hold(order: str, stage: int) -> None:
        if order in GOOD_ORDERS[2:] and stage == 1:
            assert release.wait(WAIT)

    def on_case(outcome: CaseOutcome) -> None:
        if str(outcome.order_id) == GOOD_ORDERS[1]:
            release.set()
            raise KeyboardInterrupt

    client = OrderClient(gate=hold)
    with pytest.raises(KeyboardInterrupt):
        run(store, GOOD_ORDERS, client, on_case)
    conn = sqlite3.connect(tmp_path / "workflow.sqlite3")
    try:
        cases = {r[0] for r in conn.execute("SELECT order_id FROM investigation_cases")}
        found = conn.execute("SELECT order_id FROM investigations WHERE source = 'LIVE'")
        live = {r[0] for r in found}
    finally:
        conn.close()
    assert set(client.orders_asked) == cases == live


# --- AC-139: a store write fails ---------------------------------------------------------------


class FailingStore(WatchedStore):
    """A store whose `fail_on`-th `record_case` raises once, its message holding a sentinel."""

    def __init__(self, path: Path, fail_on: int) -> None:
        super().__init__(path)
        self.fail_on = fail_on
        self.calls = 0
        self.failed_order: str | None = None

    def record_case(self, *args: Any, **kwargs: Any) -> Any:
        self.calls += 1
        if self.calls == self.fail_on:
            self.failed_order = str(args[1].order_id)
            raise sqlite3.OperationalError(f"database is locked {SENTINEL}")
        return super().record_case(*args, **kwargs)


def test_ac139_a_failing_store_write_loses_no_other_case_and_the_error_is_raised(
    tmp_path: Path,
) -> None:
    store = FailingStore(tmp_path / "workflow.sqlite3", fail_on=2)
    client = OrderClient()
    with pytest.raises(sqlite3.OperationalError):
        run(store, GOOD_ORDERS, client)
    assert store.failed_order is not None
    asked = client.orders_asked
    assert store.failed_order in asked
    expected = [o for o in asked if o != store.failed_order]
    assert sorted(stored(store, GOOD_ORDERS)) == sorted(expected)
    assert len(expected) >= 3


def test_ac139_the_failed_write_is_one_log_record_with_the_merchant_the_order_and_the_class(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, capsys: pytest.CaptureFixture[str]
) -> None:
    store = FailingStore(tmp_path / "workflow.sqlite3", fail_on=2)
    capsys.readouterr()
    with caplog.at_level(logging.DEBUG), pytest.raises(sqlite3.OperationalError):
        run(store, GOOD_ORDERS, OrderClient())
    out, err = capsys.readouterr()
    assert SENTINEL not in out and SENTINEL not in err
    assert SENTINEL not in caplog.text
    for record in caplog.records:
        assert SENTINEL not in record.getMessage() and SENTINEL not in str(record.args)
        assert record.exc_info is None
    problems = [r for r in caplog.records if r.levelno >= logging.WARNING]
    assert len(problems) == 1
    text = problems[0].getMessage()
    assert merchant_id() in text
    assert store.failed_order is not None and store.failed_order in text
    assert "OperationalError" in text


def test_ac139_a_store_that_fails_every_time_logs_each_case_and_raises_the_first_error(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    class AlwaysFailing(WatchedStore):
        def record_case(self, *args: Any, **kwargs: Any) -> Any:
            raise sqlite3.OperationalError(f"database is locked {SENTINEL}")

    store = AlwaysFailing(tmp_path / "workflow.sqlite3")
    with caplog.at_level(logging.DEBUG), pytest.raises(sqlite3.OperationalError):
        run(store, GOOD_ORDERS, OrderClient())
    assert SENTINEL not in caplog.text
    problems = [r for r in caplog.records if r.levelno >= logging.WARNING]
    assert len(problems) >= 1
    assert all("OperationalError" in r.getMessage() for r in problems)


# --- AC-143: an interrupt inside a store write -------------------------------------------------


class InterruptedStore(WatchedStore):
    """A store whose second `record_case` is interrupted after its first write has been made."""

    def __init__(self, path: Path) -> None:
        super().__init__(path)
        self.calls = 0
        self.interrupted_order: str | None = None
        self._current: str | None = None

    def _insert_event(self, *args: Any, **kwargs: Any) -> Any:
        if self.calls == 2 and self.interrupted_order is None:
            self.interrupted_order = self._current
            raise KeyboardInterrupt
        return super()._insert_event(*args, **kwargs)

    def record_case(self, *args: Any, **kwargs: Any) -> Any:
        self.calls += 1
        self._current = str(args[1].order_id)
        return super().record_case(*args, **kwargs)


def test_ac143_an_interrupt_inside_a_store_write_is_named_once_and_the_others_are_stored(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    store = InterruptedStore(tmp_path / "workflow.sqlite3")
    client = OrderClient()
    with caplog.at_level(logging.DEBUG), pytest.raises(KeyboardInterrupt):
        run(store, GOOD_ORDERS, client)
    interrupted = store.interrupted_order
    assert interrupted is not None
    asked = client.orders_asked
    assert interrupted in asked
    assert stored(store, GOOD_ORDERS) == [o for o in GOOD_ORDERS if o in asked and o != interrupted]
    assert len(asked) >= 3
    conn = sqlite3.connect(tmp_path / "workflow.sqlite3")
    try:
        found = conn.execute("SELECT order_id FROM investigations").fetchall()
        cases = conn.execute("SELECT order_id FROM investigation_cases").fetchall()
    finally:
        conn.close()
    assert interrupted not in {r[0] for r in found} | {r[0] for r in cases}
    problems = [r for r in caplog.records if r.levelno >= logging.WARNING]
    assert len(problems) == 1
    text = problems[0].getMessage()
    assert merchant_id() in text and interrupted in text and "KeyboardInterrupt" in text
    assert problems[0].exc_info is None
