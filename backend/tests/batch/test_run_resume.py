"""Running again (AC-112 to AC-115, AC-137): a completed, accepted investigation is not asked again,
a failed or rejected one is, `force` asks every tier, another run id re-checks what is stored, and
every request that is sent is recorded as an attempt. The criteria are in `ACCEPTANCE_STORE.md` in
this folder."""

import importlib
from pathlib import Path

from mra.agent.types import Tier
from mra.core.records import OrderId
from mra.workflow import AuditEventType, SubjectType, WorkflowStore
from tests.agent.loop_support import ROUTINE_MODEL
from tests.batch.run_support import (
    GOOD_ORDERS,
    OTHER_RUN_ID,
    RUN_ID,
    OrderClient,
    bad_on_routine,
    batch,
    investigation_rows,
    merchant_id,
    merchant_scope,
    open_store,
    other_cause_answer,
    runs_of_case,
    with_explanation,
)
from tests.workflow.investigation_support import counts

ORDERS = ["ORD-0043", "ORD-0046", "ORD-0048"]
DISAGREEING = {"ORD-0048": other_cause_answer("ORD-0048")}


def key(order: str, tier: Tier = Tier.ROUTINE) -> str:
    module = importlib.import_module("mra.agent.investigator")
    found: str = module.investigation_key(merchant_scope(), OrderId(order), tier)
    return found


def attempts_of(path: Path, investigation_id: str) -> list[tuple[int, str]]:
    found = investigation_rows(path, "investigation_id = ?", (investigation_id,))
    return [(r["attempt"], r["status"]) for r in found]


# --- AC-112: run again -------------------------------------------------------------------------


def test_ac112_a_second_run_sends_no_request_and_adds_nothing(tmp_path: Path) -> None:
    store = open_store(tmp_path)
    first = batch(store, ORDERS, OrderClient(answers=DISAGREEING))
    assert all(o.recorded.stored for o in first.outcomes)
    before = counts(tmp_path / "workflow.sqlite3")
    silent = OrderClient(forbid=True)
    second = batch(store, ORDERS, silent)
    assert silent.log == []
    assert len(second.outcomes) == len(ORDERS) and second.not_started == 0
    assert [o.recorded.stored for o in second.outcomes] == [False] * len(ORDERS)
    assert [o.recorded.case_id for o in second.outcomes] == [
        o.recorded.case_id for o in first.outcomes
    ]
    assert second.cost_microcents == 0 and second.stopped is None
    assert counts(tmp_path / "workflow.sqlite3") == before


# --- AC-113: failed and rejected runs are asked again ---------------------------------------------


def test_ac113_a_failed_run_is_asked_again_and_the_new_run_is_attempt_two(tmp_path: Path) -> None:
    store = open_store(tmp_path)
    order = "ORD-0043"
    batch(store, [order], OrderClient(fail_orders=[order]))
    path = tmp_path / "workflow.sqlite3"
    assert attempts_of(path, key(order)) == [(1, "FAILED")]
    client = OrderClient()
    batch(store, [order], client)
    assert client.orders_asked == [order]
    assert attempts_of(path, key(order)) == [(1, "FAILED"), (2, "COMPLETED")]
    view = store.latest_case(merchant_id(), order, RUN_ID)
    assert view is not None and view.shown.value == "LIVE"
    assert view.shown_run is not None and view.shown_run.investigation.attempt == 2


def test_ac113_a_rejected_run_is_asked_again_and_the_new_run_is_attempt_two(tmp_path: Path) -> None:
    store = open_store(tmp_path)
    order = "ORD-0046"
    rejected = with_explanation(order, f"Zebra phrase {{{{{order}.nope}}}}.")
    batch(store, [order], OrderClient(answers={order: rejected}))
    path = tmp_path / "workflow.sqlite3"
    assert attempts_of(path, key(order)) == [(1, "COMPLETED")]
    assert investigation_rows(path, "investigation_id = ?", (key(order),))[0]["result"] is None
    client = OrderClient()
    batch(store, [order], client)
    assert client.models_for(order) != []
    assert attempts_of(path, key(order)) == [(1, "COMPLETED"), (2, "COMPLETED")]
    latest = investigation_rows(path, "investigation_id = ?", (key(order),))[-1]
    assert latest["result"] is not None


def test_ac113_the_accepted_neighbour_is_not_asked_again(tmp_path: Path) -> None:
    store = open_store(tmp_path)
    batch(store, ["ORD-0043", "ORD-0046"], OrderClient(fail_orders=["ORD-0046"]))
    client = OrderClient()
    batch(store, ["ORD-0043", "ORD-0046"], client)
    assert client.orders_asked == ["ORD-0046"]


def test_ac113_a_later_run_asks_the_failed_routine_tier_again_and_reuses_the_upper_run(
    tmp_path: Path,
) -> None:
    store = open_store(tmp_path)
    order = GOOD_ORDERS[0]
    first = batch(store, [order], OrderClient(hook=bad_on_routine))
    again = OrderClient(hook=bad_on_routine)
    second = batch(store, [order], again)
    # a failed run is never reused: the routine tier is asked again, the upper tier is not
    assert again.models_for(order) == [ROUTINE_MODEL] * 2
    (case,) = (o.case for o in second.outcomes)
    assert [r.reused for r in case.live_runs] == [False, True]
    assert tuple(e.value for e in case.escalation) == ("BAD_SCHEMA",)
    assert case.shown.value == "LIVE"
    kept = first.outcomes[0].case.live_runs[1]
    reused = case.live_runs[1]
    assert reused.investigation.investigation_id == kept.investigation.investigation_id
    assert reused.investigation.tier is kept.investigation.tier is Tier.UPPER
    assert reused.investigation.model_asked == kept.investigation.model_asked
    assert reused.investigation.status is kept.investigation.status
    assert reused.investigation.result == kept.investigation.result
    assert reused.check.disposition is kept.check.disposition
    assert reused.agreement is kept.agreement


# --- AC-114: force -------------------------------------------------------------------------------


def test_ac114_force_asks_every_tier_and_every_live_run_is_a_new_attempt(tmp_path: Path) -> None:
    store = open_store(tmp_path)
    orders = ["ORD-0043", "ORD-0048"]  # one shown live, one that goes to the upper tier
    first_client = OrderClient(answers=DISAGREEING)
    batch(store, orders, first_client)
    # real message ids differ between two live runs; identical content is never a new attempt
    second_client = OrderClient(answers=DISAGREEING, id_prefix="again")
    batch(store, orders, second_client, force=True)
    assert len(second_client.log) == len(first_client.log) == 6
    again = second_client.models_for("ORD-0048")
    assert sorted(again) == sorted(first_client.models_for("ORD-0048"))
    path = tmp_path / "workflow.sqlite3"
    live = investigation_rows(path, "source = 'LIVE'")
    assert sorted(r["attempt"] for r in live) == [1, 1, 1, 2, 2, 2]
    stand_in = investigation_rows(path, "source = 'DETERMINISTIC'")
    assert [r["attempt"] for r in stand_in] == [1]


# --- AC-115: another run id ---------------------------------------------------------


def test_ac115_another_run_id_checks_what_is_stored_and_stores_a_case_per_order(
    tmp_path: Path,
) -> None:
    store = open_store(tmp_path)
    batch(store, ORDERS, OrderClient(answers=DISAGREEING))
    path = tmp_path / "workflow.sqlite3"
    silent = OrderClient(forbid=True)
    report = batch(store, ORDERS, silent, run_id=OTHER_RUN_ID)
    assert silent.log == []
    assert [o.recorded.stored for o in report.outcomes] == [True] * len(ORDERS)
    assert counts(path)["investigation_cases"] == 2 * len(ORDERS)
    for order in ORDERS:
        first = store.latest_case(merchant_id(), order, RUN_ID)
        second = store.latest_case(merchant_id(), order, OTHER_RUN_ID)
        assert first is not None and second is not None and first.case_id != second.case_id
        live = [r for r in runs_of_case(path, second.case_id) if r["source"] == "LIVE"]
        assert live and all(r["reused"] == 1 for r in live), order
        assert [r["attempt"] for r in live] == [
            r["attempt"] for r in runs_of_case(path, first.case_id) if r["source"] == "LIVE"
        ]
    assert all(r["attempt"] == 1 for r in investigation_rows(path))


# --- AC-137: a request that was sent is always recorded ------------------------------------------


def completed_events(store: WorkflowStore, investigation_id: str) -> int:
    found = store.audit_events(merchant_id(), SubjectType.INVESTIGATION, investigation_id)
    return len([e for e in found if e.event_type is AuditEventType.INVESTIGATION_COMPLETED])


def test_ac137_a_second_run_that_fails_the_same_way_is_a_new_attempt_with_its_event(
    tmp_path: Path,
) -> None:
    store = open_store(tmp_path)
    path = tmp_path / "workflow.sqlite3"
    orders = ORDERS[:2]
    first = batch(store, orders, OrderClient(fail_all=True))
    assert [o.recorded.stored for o in first.outcomes] == [True, True]
    second_client = OrderClient(fail_all=True)
    second = batch(store, orders, second_client)
    assert sorted(second_client.orders_asked) == sorted(orders)
    assert [o.recorded.stored for o in second.outcomes] == [True, True]
    assert [o.recorded.case_id for o in second.outcomes] != [
        o.recorded.case_id for o in first.outcomes
    ]
    for order in orders:
        assert attempts_of(path, key(order)) == [(1, "FAILED"), (2, "FAILED")]
        assert completed_events(store, key(order)) == 2
        view = store.latest_case(merchant_id(), order, RUN_ID)
        assert view is not None
        assert view.case_id == second.outcomes[orders.index(order)].recorded.case_id


def test_ac137_a_third_failing_run_is_attempt_three(tmp_path: Path) -> None:
    store = open_store(tmp_path)
    order = ORDERS[0]
    for _ in range(3):
        batch(store, [order], OrderClient(fail_all=True))
    assert attempts_of(tmp_path / "workflow.sqlite3", key(order)) == [
        (1, "FAILED"),
        (2, "FAILED"),
        (3, "FAILED"),
    ]
    assert completed_events(store, key(order)) == 3


def test_ac137_the_rules_only_run_is_not_a_new_attempt_when_its_content_is_unchanged(
    tmp_path: Path,
) -> None:
    store = open_store(tmp_path)
    path = tmp_path / "workflow.sqlite3"
    order = ORDERS[0]
    batch(store, [order], OrderClient(fail_all=True))
    batch(store, [order], OrderClient(fail_all=True))
    stand_in = investigation_rows(path, "source = 'DETERMINISTIC' AND order_id = ?", (order,))
    assert [r["attempt"] for r in stand_in] == [1]
    stand_in_id = stand_in[0]["investigation_id"]
    assert completed_events(store, stand_in_id) == 1
    live = investigation_rows(path, "source = 'LIVE' AND order_id = ?", (order,))
    assert [r["attempt"] for r in live] == [1, 2]
    cases = [r for r in runs_of_case(path, store_case_id(store, order)) if r["position"] == 1]
    assert cases and cases[0]["attempt"] == 2


def store_case_id(store: WorkflowStore, order: str) -> str:
    view = store.latest_case(merchant_id(), order, RUN_ID)
    assert view is not None
    return view.case_id
