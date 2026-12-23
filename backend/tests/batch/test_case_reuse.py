"""A case that reuses stored investigations and the times of its runs (AC-103 to AC-105): the case
runner asks the model for a tier only when `reuse` has nothing for that tier's key, and checks what
it reuses against today's decision. The criteria are in `ACCEPTANCE_STORE.md` in this folder.

The model is a scripted fake and the tools are the real ones over the mini data set."""

import importlib
import inspect
from collections.abc import Callable, Sequence
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest

import mra.batch.case as case_module
from mra.agent.types import Investigation, Tier
from mra.batch.case import (
    CaseRecord,
    EscalationReason,
    Shown,
    check_live_run,
    run_case,
)
from mra.core.params import DEFAULT_PARAMS
from mra.core.policy import decide
from mra.core.records import OrderId
from mra.core.scope import scope_record_ids
from mra.guard.checker import Agreement, Disposition, Rule
from tests.agent.loop_support import UPPER_MODEL, ScriptedClient
from tests.batch.test_case import (
    GOOD,
    ORDER,
    OTHER_CAUSE,
    REJECTED_SAME_CAUSE,
    routine,
    upper,
)
from tests.core.causes_support import scope_of
from tests.core.policy_support import mini_merchant_run


def call(
    script: Sequence[object], *, order: str = ORDER, **options: Any
) -> tuple[CaseRecord, ScriptedClient]:
    client = ScriptedClient(list(script))
    record = run_case(
        mini_merchant_run(order),
        scope_of(order),
        OrderId(order),
        client=client,
        clock=client.clock,
        **options,
    )
    return record, client


def stored_of(record: CaseRecord) -> dict[str, Investigation]:
    return {r.investigation.investigation_id: r.investigation for r in record.live_runs}


def finder(stored: dict[str, Investigation], asked: list[str] | None = None) -> Callable[..., Any]:
    def find(key: str) -> Investigation | None:
        if asked is not None:
            asked.append(key)
        return stored.get(key)

    return find


# --- AC-103: a reused run ----------------------------------------------------------------------


def test_ac103_a_hit_for_the_routine_key_sends_no_request_for_that_run() -> None:
    first, _ = call(routine(GOOD))
    asked: list[str] = []
    record, client = call([], reuse=finder(stored_of(first), asked))
    assert client.seen == []
    module = importlib.import_module("mra.agent.investigator")
    assert asked == [module.investigation_key(scope_of(ORDER), OrderId(ORDER), Tier.ROUTINE)]
    (run,) = record.live_runs
    assert run.reused is True
    assert run.started_at is None and run.completed_at is None
    assert run.investigation is stored_of(first)[run.investigation.investigation_id]


def test_ac103_the_check_and_the_agreement_are_those_of_a_check_against_todays_decision() -> None:
    first, _ = call(routine(GOOD))
    record, _ = call([], reuse=finder(stored_of(first)))
    order = OrderId(ORDER)
    expected = check_live_run(
        first.live_runs[0].investigation,
        decide(mini_merchant_run(ORDER), order, DEFAULT_PARAMS),
        mini_merchant_run(ORDER),
        scope_record_ids(scope_of(ORDER)),
    )
    assert record.live_runs[0].check == expected.check
    assert record.live_runs[0].agreement == expected.agreement
    assert record.shown is Shown.LIVE and record.agreement is Agreement.AGREE


def test_ac103_a_stored_result_that_fails_todays_decision_is_rejected_and_goes_up(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    first, _ = call(routine(GOOD))
    real = decide(mini_merchant_run(ORDER), OrderId(ORDER), DEFAULT_PARAMS)
    action_type = type(real.policy.allowed[0])
    other = action_type.INTERNAL_REVIEW
    recipient_type = type(next(iter(real.policy.recipients.values())))

    def changed(run: Any, order: Any, params: Any) -> Any:
        decision = decide(run, order, params)
        policy = replace(
            decision.policy,
            allowed=(other,),
            required=(other,),
            one_of=(),
            recipients={other: recipient_type.INTERNAL},
        )
        return replace(decision, policy=policy)

    monkeypatch.setattr(case_module, "decide", changed)
    record, client = call(upper(GOOD), reuse=finder(stored_of(first)))
    assert [r.reused for r in record.live_runs] == [True, False]
    assert record.live_runs[0].check.disposition is Disposition.REJECT
    assert record.live_runs[0].check.outcomes[Rule.C5].value == "FIRED"
    assert record.escalation == (EscalationReason.CHECK_REJECTED,)
    assert {seen["model"] for seen in client.requests} == {UPPER_MODEL}


# --- AC-104: every key a hit; no reuse ----------------------------------------------


def test_ac104_with_a_hit_for_both_keys_of_an_escalating_case_no_request_is_sent() -> None:
    first, _ = call([*routine(OTHER_CAUSE), *upper(OTHER_CAUSE)])
    assert len(first.live_runs) == 2 and first.escalation
    record, client = call([], reuse=finder(stored_of(first)))
    assert client.seen == []
    assert [r.reused for r in record.live_runs] == [True, True]
    assert record.escalation == first.escalation
    assert record.shown is first.shown and record.agreement is first.agreement
    assert [r.check for r in record.live_runs] == [r.check for r in first.live_runs]


def test_ac104_a_hit_for_the_routine_key_alone_asks_for_the_upper_tier_when_it_must() -> None:
    first, _ = call([*routine(REJECTED_SAME_CAUSE), *upper(GOOD)])
    kept = first.live_runs[0].investigation
    only_routine = {kept.investigation_id: kept}
    record, client = call(upper(GOOD), reuse=finder(only_routine))
    assert [r.reused for r in record.live_runs] == [True, False]
    assert len(client.seen) == 2 and {s["model"] for s in client.requests} == {UPPER_MODEL}


def test_ac104_without_reuse_every_run_is_new() -> None:
    record, client = call(routine(GOOD))
    assert [r.reused for r in record.live_runs] == [False]
    assert len(client.seen) == 2
    assert record.rules_only is None


def test_ac104_reuse_and_now_are_keyword_only_with_defaults_that_change_nothing() -> None:
    parameters = inspect.signature(run_case).parameters
    for name in ("reuse", "now"):
        assert parameters[name].kind is inspect.Parameter.KEYWORD_ONLY, name
    assert parameters["reuse"].default is None


# --- AC-105: times -------------------------------------------------------------------------------


class Ticking:
    """A clock that gives a later instant at every call and remembers them."""

    def __init__(self) -> None:
        self.given: list[datetime] = []

    def __call__(self) -> datetime:
        moment = datetime(2026, 1, 5, 9, 0, 0, tzinfo=UTC) + timedelta(seconds=len(self.given))
        self.given.append(moment)
        return moment


def test_ac105_every_new_run_has_two_times_of_the_injected_now() -> None:
    now = Ticking()
    record, _ = call([*routine(OTHER_CAUSE), *upper(OTHER_CAUSE)], now=now)
    assert len(record.live_runs) == 2 and record.rules_only is not None
    for run in (*record.live_runs, record.rules_only):
        assert run.started_at is not None and run.completed_at is not None
        assert run.started_at <= run.completed_at
        assert {run.started_at, run.completed_at} <= set(now.given)


def test_ac105_a_reused_run_has_no_times_and_a_new_one_next_to_it_has() -> None:
    now = Ticking()
    first, _ = call([*routine(REJECTED_SAME_CAUSE), *upper(GOOD)])
    kept = first.live_runs[0].investigation
    only_routine = {kept.investigation_id: kept}
    record, _ = call(upper(GOOD), reuse=finder(only_routine), now=now)
    reused, fresh = record.live_runs
    assert reused.started_at is None and reused.completed_at is None
    assert fresh.started_at is not None
    assert fresh.started_at <= (fresh.completed_at or fresh.started_at)


def test_ac105_without_now_the_times_are_aware_instants() -> None:
    record, _ = call(routine(GOOD))
    run = record.live_runs[0]
    assert run.started_at is not None and run.completed_at is not None
    assert run.started_at.tzinfo is not None and run.completed_at.tzinfo is not None
    assert run.started_at <= run.completed_at
