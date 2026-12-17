"""An order the rules refuse inside a batch run (AC-129 to AC-132): `run_batch` and the command
`mra agent run` leave that case out, store nothing for it, count it nowhere and go on with the
rest. The criteria are in `ACCEPTANCE_STORE.md` in this folder.

The refused order is built as in the single-case tests: one order's shipment carries an id that is
not one plain token, so deciding that order raises the core's `PolicyError`."""

import logging
from collections.abc import Callable
from dataclasses import replace
from pathlib import Path
from types import MappingProxyType
from typing import Any

import pytest

import mra.batch.run as run_module
from mra.core.params import DEFAULT_PARAMS
from mra.core.pipeline import run_merchant
from mra.core.policy import PolicyError
from mra.core.policy import decide as policy_decide
from mra.core.records import OrderId, ShipmentId
from mra.core.scope import MerchantScope
from mra.workflow import WorkflowStore
from tests.agent.test_client import FakeSdk
from tests.batch.run_support import (
    EXCEPTIONS,
    RUN_ID,
    OrderClient,
    audit_payloads,
    fixed_now,
    investigation_rows,
    merchant_id,
    merchant_run,
    merchant_scope,
    open_store,
    settings,
)
from tests.batch.test_agent_run_command import (
    KEY,
    argv,
    chain,
    code_of,
    db_counts,
    lines_of,
    queue,
    read,
)
from tests.batch.test_smoke import stand_in_sdk_module

REFUSED = "ORD-0043"  # the only exception of the merchant that has a shipment record
FIRST, LAST = "ORD-0046", "ORD-0048"
SENTINEL = "quokka-refusal-sentinel-text"


def refused_scope() -> MerchantScope:
    """The merchant's scope with one order's shipment carrying an id that is not one token."""
    scope = merchant_scope()
    shipment = replace(scope.shipments[OrderId(REFUSED)], shipment_id=ShipmentId("SHP 0043 note"))
    return replace(
        scope, shipments=MappingProxyType({**scope.shipments, OrderId(REFUSED): shipment})
    )


def go(
    store: WorkflowStore,
    orders: list[str],
    client: OrderClient,
    *,
    bad_run: bool = True,
    bad_scope: bool = True,
    **options: Any,
) -> Any:
    """`run_batch` over the merchant's run; with `bad_run` the run is built from the scope in which
    `REFUSED` cannot be decided, and with `bad_scope` that scope is the one the keys come from."""
    bad = refused_scope()
    run = run_merchant(bad, DEFAULT_PARAMS) if bad_run else merchant_run()
    report = run_module.run_batch(
        store,
        run,
        bad if bad_scope else merchant_scope(),
        [OrderId(o) for o in orders],
        client=client,
        run_id=RUN_ID,
        settings=settings(**options),
        now=fixed_now,
    )
    return report


def refused_of(report: Any) -> tuple[Any, ...]:
    refused: tuple[Any, ...] = report.refused
    return refused


def stored_orders(store: WorkflowStore, orders: list[str]) -> list[str]:
    return [o for o in orders if store.latest_case(merchant_id(), o, RUN_ID) is not None]


def asked(client: OrderClient) -> set[str]:
    return {call.order for call in client.log}


# --- AC-129: the case is left out, the run goes on ----------------------------------------------


@pytest.mark.parametrize("pool", [1, 4])
def test_ac129_a_refused_order_stores_nothing_and_the_others_are_stored(
    tmp_path: Path, pool: int
) -> None:
    store = open_store(tmp_path)
    client = OrderClient()
    orders = [FIRST, REFUSED, LAST]
    report = go(store, orders, client, pool=pool)
    path = tmp_path / "workflow.sqlite3"
    assert stored_orders(store, orders) == [FIRST, LAST]
    assert store.latest_case(merchant_id(), REFUSED, RUN_ID) is None
    assert db_counts(path)["investigation_cases"] == 2
    assert REFUSED not in asked(client)
    assert REFUSED not in audit_payloads(store)
    assert refused_of(report) == (OrderId(REFUSED),)
    assert [str(o.order_id) for o in report.outcomes] == [FIRST, LAST]
    assert report.stopped is None
    assert report.not_started == 0


def test_ac129_the_events_and_rows_are_those_of_the_good_orders_alone(tmp_path: Path) -> None:
    mixed = open_store(tmp_path, "mixed.sqlite3")
    go(mixed, [FIRST, REFUSED, LAST], OrderClient())
    alone = open_store(tmp_path, "alone.sqlite3")
    go(alone, [FIRST, LAST], OrderClient())
    assert len(mixed.audit_events(merchant_id())) == len(alone.audit_events(merchant_id()))
    assert db_counts(tmp_path / "mixed.sqlite3") == db_counts(tmp_path / "alone.sqlite3")
    assert len(investigation_rows(tmp_path / "mixed.sqlite3")) == len(
        investigation_rows(tmp_path / "alone.sqlite3")
    )


def test_ac129_no_refused_order_gives_an_empty_tuple(tmp_path: Path) -> None:
    store = open_store(tmp_path)
    report = go(store, [FIRST, LAST], OrderClient())
    assert refused_of(report) == ()


# --- AC-130: the refused order is not counted ---------------------------------------------------


def test_ac130_a_refused_order_does_not_count_toward_the_limit(tmp_path: Path) -> None:
    store = open_store(tmp_path)
    orders = [FIRST, REFUSED, LAST, "ORD-0049"]
    report = go(store, orders, OrderClient(), limit=2)
    assert stored_orders(store, orders) == [FIRST, LAST]
    assert refused_of(report) == (OrderId(REFUSED),)
    assert report.stopped is not None and report.stopped.value == "LIMIT"
    assert report.not_started == 1


def test_ac130_a_refused_order_does_not_count_toward_the_failures_in_a_row(
    tmp_path: Path,
) -> None:
    store = open_store(tmp_path)
    orders = [FIRST, REFUSED, LAST]
    report = go(store, orders, OrderClient(), stop_after=1)
    assert stored_orders(store, orders) == [FIRST, LAST]
    assert report.stopped is None
    assert refused_of(report) == (OrderId(REFUSED),)


def test_ac130_a_refused_order_costs_nothing_and_takes_no_budget(tmp_path: Path) -> None:
    store = open_store(tmp_path)
    alone = go(store, [FIRST, LAST], OrderClient(), bad_run=False, bad_scope=False)
    other = open_store(tmp_path, "other.sqlite3")
    mixed = go(other, [FIRST, REFUSED, LAST], OrderClient())
    assert mixed.cost_microcents == alone.cost_microcents
    assert mixed.usage == alone.usage
    assert mixed.over_reserve == 0 and mixed.stopped is None


def test_ac130_the_first_order_refused_still_lets_the_rest_run(tmp_path: Path) -> None:
    store = open_store(tmp_path)
    orders = [REFUSED, FIRST, LAST]
    report = go(store, orders, OrderClient(), pool=4)
    assert stored_orders(store, orders) == [FIRST, LAST]
    assert refused_of(report) == (OrderId(REFUSED),)
    assert report.stopped is None


# --- AC-131: refused while planning the reuse ---------------------------------------------------


def test_ac131_a_refused_order_whose_routine_run_is_stored_is_refused_not_a_crash(
    tmp_path: Path,
) -> None:
    store = open_store(tmp_path)
    orders = [FIRST, REFUSED, LAST]
    go(store, orders, OrderClient(), bad_run=False, bad_scope=False)
    assert stored_orders(store, orders) == orders
    silent = OrderClient(forbid=True)
    report = go(store, orders, silent, bad_scope=False)
    assert silent.log == []
    assert refused_of(report) == (OrderId(REFUSED),)
    assert [str(o.order_id) for o in report.outcomes] == [FIRST, LAST]
    assert report.stopped is None


def test_ac131_the_stored_case_of_the_refused_order_is_left_as_it_was(tmp_path: Path) -> None:
    store = open_store(tmp_path)
    orders = [FIRST, REFUSED, LAST]
    go(store, orders, OrderClient(), bad_run=False, bad_scope=False)
    before = store.latest_case(merchant_id(), REFUSED, RUN_ID)
    path = tmp_path / "workflow.sqlite3"
    counts_before = db_counts(path)
    go(store, orders, OrderClient(forbid=True), bad_scope=False)
    assert store.latest_case(merchant_id(), REFUSED, RUN_ID) == before
    assert db_counts(path) == counts_before


# --- AC-132: the command ------------------------------------------------------------------------


@pytest.fixture
def sdk(monkeypatch: pytest.MonkeyPatch) -> FakeSdk:
    fake = FakeSdk()
    stand_in_sdk_module(monkeypatch, fake)
    monkeypatch.setenv("ANTHROPIC_API_KEY", KEY)
    return fake


@pytest.fixture
def refusing(monkeypatch: pytest.MonkeyPatch) -> None:
    """Deciding `REFUSED` raises the core's error, with a message that no output may carry."""
    real: Callable[..., Any] = policy_decide

    def decide(run: Any, order: Any, *more: Any, **named: Any) -> Any:
        if str(order) == REFUSED:
            raise PolicyError(SENTINEL)
        return real(run, order, *more, **named)

    monkeypatch.setattr("mra.batch.case.decide", decide)
    monkeypatch.setattr("mra.batch.run.decide", decide)


def exceptions_without_the_refused() -> list[str]:
    return sorted(o for o in EXCEPTIONS if o != REFUSED)


def test_ac132_the_command_names_the_refused_order_summarises_it_and_exits_two(
    sdk: FakeSdk,
    refusing: None,
    capsys: pytest.CaptureFixture[str],
    caplog: pytest.LogCaptureFixture,
    tmp_path: Path,
) -> None:
    others = exceptions_without_the_refused()
    sdk.outcomes.extend(queue(others))
    db = tmp_path / "run.sqlite3"
    with caplog.at_level(logging.DEBUG):
        code = code_of(argv(db, "--pool", "1", order=None))
    out, err = read(capsys)
    assert code == 2
    lines = lines_of(out)
    assert f"case {REFUSED}: refused by the rules" in lines
    labels = [ln.split(": ", 1)[0] for ln in lines if not ln.startswith("case ")]
    assert labels[:4] == ["run", "merchant", "selected", "refused"]
    summary = dict(ln.split(": ", 1) for ln in lines if not ln.startswith("case "))
    assert summary["selected"] == str(len(others) + 1)
    assert summary["refused"] == "1"
    assert summary["stopped"] == "none"
    assert sdk.outcomes == []
    assert db_counts(db)["investigation_cases"] == len(others)
    with WorkflowStore(db) as store:
        for order in others:
            assert store.latest_case(merchant_id(), order, summary["run"]) is not None
        assert store.latest_case(merchant_id(), REFUSED, summary["run"]) is None
    assert SENTINEL not in err


def test_ac132_the_message_of_the_error_is_in_no_output_and_no_log(
    sdk: FakeSdk,
    refusing: None,
    capsys: pytest.CaptureFixture[str],
    caplog: pytest.LogCaptureFixture,
    tmp_path: Path,
) -> None:
    sdk.outcomes.extend(queue(exceptions_without_the_refused()))
    with caplog.at_level(logging.DEBUG):
        code_of(argv(tmp_path / "run.sqlite3", "--pool", "1", order=None))
    out, err = read(capsys)
    assert SENTINEL not in out and SENTINEL not in err
    for record in caplog.records:
        assert SENTINEL not in record.getMessage()
        assert SENTINEL not in str(record.args) and SENTINEL not in str(record.exc_info)
    assert SENTINEL not in caplog.text


def test_ac132_one_refused_order_named_alone_prints_its_line_and_exits_two(
    sdk: FakeSdk,
    refusing: None,
    capsys: pytest.CaptureFixture[str],
    tmp_path: Path,
) -> None:
    db = tmp_path / "run.sqlite3"
    assert code_of(argv(db, order=REFUSED)) == 2
    out, _ = read(capsys)
    lines = lines_of(out)
    assert lines[0] == f"case {REFUSED}: refused by the rules"
    summary = dict(ln.split(": ", 1) for ln in lines[1:])
    assert summary["selected"] == "1" and summary["refused"] == "1"
    assert summary["stored"].startswith("0")
    assert sdk.calls == []


def test_ac132_a_run_with_no_refused_order_prints_a_zero_and_exits_zero(
    sdk: FakeSdk, capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    sdk.outcomes.extend(chain(FIRST))
    assert code_of(argv(tmp_path / "run.sqlite3", order=FIRST)) == 0
    out, _ = read(capsys)
    lines = lines_of(out)
    assert [ln.split(": ", 1)[0] for ln in lines[1:5]] == ["run", "merchant", "selected", "refused"]
    assert dict(ln.split(": ", 1) for ln in lines[1:])["refused"] == "0"
