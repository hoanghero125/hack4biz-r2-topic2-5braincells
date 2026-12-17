"""Attempts, reuse, the latest case and the reads of stored investigations (AC-178 to AC-186).
The criteria are in `ACCEPTANCE_INVESTIGATIONS.md` in this folder."""

from __future__ import annotations

from dataclasses import replace
from datetime import timedelta
from typing import TYPE_CHECKING

import pytest

from mra.workflow import (
    AuditEventType,
    InvalidInput,
    SubjectType,
    WorkflowStore,
)
from mra.workflow.types import Actor

if TYPE_CHECKING:
    from mra.workflow import NewCase, NewInvestigation
from tests.workflow.conftest import Env
from tests.workflow.investigation_support import (
    INV_ID,
    ORDER,
    OTHER_INV_ID,
    OTHER_ORDER,
    OTHER_RUN_ID,
    RUN_ID,
    T_END,
    T_START,
    TABLES,
    attr,
    case,
    case_run,
    counts,
    fact_of,
    failed_inv,
    inv,
    rejected_inv,
    result_of,
    reused_run,
    rows,
    rules_only_inv,
    unserved_run,
)
from tests.workflow.support import (
    AGENT,
    AGENT_B,
    MERCHANT_A,
    MERCHANT_B,
)


def live(investigation_id: str, order: str, **changes: object) -> NewInvestigation:
    """A live, completed, servable run of `order`."""
    return inv(
        investigation_id=investigation_id,
        order_id=order,
        result=result_of(order),
        facts=(fact_of(order),),
        **changes,
    )


def record_live(
    store: WorkflowStore,
    investigation_id: str,
    order: str,
    *,
    merchant: str = MERCHANT_A,
    actor: Actor = AGENT,
    run_id: str = RUN_ID,
    **changes: object,
) -> None:
    run = live(investigation_id, order, **changes)
    store.record_case(
        merchant,
        case(order_id=order, run_id=run_id, runs=(case_run(new=run),)),
        actor,
    )


def attempts(env: Env, investigation_id: str = INV_ID) -> list[int]:
    found = rows(env.path, "investigations", "investigation_id = ?", (investigation_id,))
    return [r["attempt"] for r in found]


# --- AC-178: attempts ------------------------------------------------------------------------


def test_ac178_a_new_run_of_a_stored_id_is_attempt_two_and_attempt_one_is_unchanged(
    env: Env,
) -> None:
    store = env.store()
    store.record_case(MERCHANT_A, case(), AGENT)
    (first,) = rows(env.path, "investigations")
    first_row = dict(first)
    store.record_case(MERCHANT_A, case(runs=(case_run(new=inv(cost_microcents=999)),)), AGENT)
    stored = rows(env.path, "investigations")
    assert [r["attempt"] for r in stored] == [1, 2]
    assert dict(stored[0]) == first_row
    assert stored[1]["cost_microcents"] == 999
    view = store.get_investigation(MERCHANT_A, INV_ID)
    assert view is not None
    assert view.investigation.attempt == 2 and view.investigation.cost_microcents == 999


STAND_IN_ID = "inv-rulesonly001"


def test_ac178_a_rules_only_run_of_equal_content_adds_no_attempt_and_no_event(env: Env) -> None:
    store = env.store()
    changed = rules_only_inv(result=result_of(text="Another stand-in text."))
    later = replace(
        changed,
        started_at=T_START + timedelta(days=1),
        completed_at=T_END + timedelta(days=1),
    )

    def stand_in_case(run: NewInvestigation, run_id: str = RUN_ID) -> NewCase:
        return case(
            run_id=run_id,
            shown=attr("CaseShown").RULES_ONLY,
            agreement="NOT_RUN",
            runs=(case_run(new=run, agreement="NOT_RUN"),),
        )

    store.record_case(MERCHANT_A, stand_in_case(rules_only_inv()), AGENT)
    store.record_case(MERCHANT_A, stand_in_case(changed), AGENT)
    store.record_case(MERCHANT_A, stand_in_case(later, OTHER_RUN_ID), AGENT)
    assert attempts(env, STAND_IN_ID) == [1, 2]
    completed = [
        e
        for e in store.audit_events(MERCHANT_A, SubjectType.INVESTIGATION, STAND_IN_ID)
        if e.event_type is AuditEventType.INVESTIGATION_COMPLETED
    ]
    assert len(completed) == 2
    linked = rows(env.path, "investigation_case_runs")
    assert [(r["investigation_id"], r["attempt"]) for r in linked] == [
        (STAND_IN_ID, 1),
        (STAND_IN_ID, 2),
        (STAND_IN_ID, 2),
    ]


# --- AC-186: every live run is a new attempt ---------------------------------------------------


def test_ac186_a_live_run_of_equal_content_is_a_new_attempt_with_its_event(env: Env) -> None:
    store = env.store()
    first = inv()
    again = replace(
        first,
        started_at=T_START + timedelta(days=1),
        completed_at=T_END + timedelta(days=1),
    )
    store.record_case(MERCHANT_A, case(runs=(case_run(new=first),)), AGENT)
    store.record_case(
        MERCHANT_A,
        case(run_id=OTHER_RUN_ID, runs=(case_run(new=again),)),
        AGENT,
    )
    store.record_case(
        MERCHANT_A,
        case(run_id="run-cccc", runs=(case_run(new=again),)),
        AGENT,
    )
    assert attempts(env) == [1, 2, 3]
    completed = [
        e
        for e in store.audit_events(MERCHANT_A, SubjectType.INVESTIGATION, INV_ID)
        if e.event_type is AuditEventType.INVESTIGATION_COMPLETED
    ]
    assert len(completed) == 3
    linked = rows(env.path, "investigation_case_runs")
    assert [(r["investigation_id"], r["attempt"]) for r in linked] == [
        (INV_ID, 1),
        (INV_ID, 2),
        (INV_ID, 3),
    ]


def test_ac186_a_failed_live_run_equal_to_the_last_one_is_a_new_attempt(env: Env) -> None:
    store = env.store()
    failure = unserved_run(failed_inv(), disposition="FAILED", agreement="FAILED")
    nothing = {"shown": attr("CaseShown").NOTHING, "shown_position": None, "runs": (failure,)}
    store.record_case(MERCHANT_A, case(**nothing), AGENT)
    store.record_case(MERCHANT_A, case(run_id=OTHER_RUN_ID, **nothing), AGENT)
    assert attempts(env) == [1, 2]
    completed = [
        e
        for e in store.audit_events(MERCHANT_A, SubjectType.INVESTIGATION, INV_ID)
        if e.event_type is AuditEventType.INVESTIGATION_COMPLETED
    ]
    assert len(completed) == 2


# --- AC-179: what may be reused --------------------------------------------------------------


def test_ac179_only_the_latest_live_completed_attempt_with_a_result_is_reusable(env: Env) -> None:
    store = env.store()
    # a completed attempt, then a failed one: absent
    record_live(store, "inv-failedlast01", "O-1")
    store.record_case(
        MERCHANT_A,
        case(
            order_id="O-1",
            run_id=OTHER_RUN_ID,
            shown=attr("CaseShown").NOTHING,
            shown_position=None,
            runs=(
                unserved_run(
                    failed_inv(investigation_id="inv-failedlast01", order_id="O-1"),
                    disposition="FAILED",
                    agreement="FAILED",
                ),
            ),
        ),
        AGENT,
    )
    # completed but not accepted: absent
    store.record_case(
        MERCHANT_A,
        case(
            order_id="O-2",
            shown=attr("CaseShown").NOTHING,
            shown_position=None,
            runs=(unserved_run(rejected_inv(investigation_id="inv-rejected0001", order_id="O-2")),),
        ),
        AGENT,
    )
    # the rules-only run: absent
    store.record_case(
        MERCHANT_A,
        case(
            order_id="O-3",
            shown=attr("CaseShown").RULES_ONLY,
            runs=(
                case_run(
                    new=rules_only_inv(order_id="O-3", result=result_of("O-3"), facts=()),
                    agreement="NOT_RUN",
                ),
            ),
        ),
        AGENT,
    )
    # another merchant's: absent
    record_live(store, "inv-othermerchant", "O-4", merchant=MERCHANT_B, actor=AGENT_B)
    # a good one with two attempts: the later
    record_live(store, "inv-twoattempts01", "O-5")
    record_live(store, "inv-twoattempts01", "O-5", cost_microcents=777, run_id=OTHER_RUN_ID)
    record_live(store, "inv-single000001", "O-6")

    found = {s.investigation_id: s for s in store.reusable_investigations(MERCHANT_A)}
    assert set(found) == {"inv-twoattempts01", "inv-single000001"}
    assert found["inv-twoattempts01"].attempt == 2
    assert found["inv-twoattempts01"].cost_microcents == 777
    assert found["inv-single000001"].result == result_of("O-6")
    assert {s.investigation_id for s in store.reusable_investigations(MERCHANT_B)} == {
        "inv-othermerchant"
    }


def test_ac179_nothing_is_reusable_in_an_empty_store(env: Env) -> None:
    assert env.store().reusable_investigations(MERCHANT_A) == ()


# --- AC-180: a reused run --------------------------------------------------------------------


def test_ac180_a_reference_stores_no_run_and_a_case_run_marked_reused(env: Env) -> None:
    store = env.store()
    store.record_case(MERCHANT_A, case(), AGENT)
    store.record_case(MERCHANT_A, case(run_id=OTHER_RUN_ID, runs=(reused_run(),)), AGENT)
    assert attempts(env) == [1]
    linked = rows(env.path, "investigation_case_runs")
    assert [(r["reused"], r["investigation_id"], r["attempt"]) for r in linked] == [
        (0, INV_ID, 1),
        (1, INV_ID, 1),
    ]
    completed = [
        e
        for e in store.audit_events(MERCHANT_A)
        if e.event_type is AuditEventType.INVESTIGATION_COMPLETED
    ]
    assert len(completed) == 1


def prepare_reference_targets(store: WorkflowStore) -> None:
    store.record_case(MERCHANT_A, case(), AGENT)
    store.record_case(
        MERCHANT_A,
        case(
            order_id="O-F",
            shown=attr("CaseShown").NOTHING,
            shown_position=None,
            runs=(
                unserved_run(
                    failed_inv(investigation_id="inv-failed0000001", order_id="O-F"),
                    disposition="FAILED",
                    agreement="FAILED",
                ),
            ),
        ),
        AGENT,
    )
    store.record_case(
        MERCHANT_A,
        case(
            order_id="O-R",
            shown=attr("CaseShown").NOTHING,
            shown_position=None,
            runs=(unserved_run(rejected_inv(investigation_id="inv-rejected0001", order_id="O-R")),),
        ),
        AGENT,
    )
    record_live(store, "inv-ofmerchantb01", ORDER, merchant=MERCHANT_B, actor=AGENT_B)


@pytest.mark.parametrize(
    ("investigation_id", "attempt", "order"),
    [
        (INV_ID, 2, ORDER),
        (OTHER_INV_ID, 1, ORDER),
        ("inv-ofmerchantb01", 1, ORDER),
        (INV_ID, 1, OTHER_ORDER),
        ("inv-failed0000001", 1, "O-F"),
        ("inv-rejected0001", 1, "O-R"),
    ],
    ids=[
        "no-such-attempt",
        "no-such-id",
        "another-merchant",
        "another-order",
        "failed",
        "no-result",
    ],
)
def test_ac180_a_reference_that_cannot_be_reused_is_refused_and_nothing_is_stored(
    env: Env, investigation_id: str, attempt: int, order: str
) -> None:
    store = env.store()
    prepare_reference_targets(store)
    before = counts(env.path)
    with pytest.raises(InvalidInput):
        store.record_case(
            MERCHANT_A,
            case(
                order_id=order,
                run_id=OTHER_RUN_ID,
                runs=(reused_run(investigation_id, attempt),),
            ),
            AGENT,
        )
    assert counts(env.path) == before


# --- AC-181: a case already stored -----------------------------------------------------------


def test_ac181_an_equal_case_writes_nothing_and_another_run_id_is_stored(env: Env) -> None:
    store = env.store()
    new = case(
        shown=attr("CaseShown").RULES_ONLY,
        agreement="NOT_RUN",
        runs=(case_run(new=rules_only_inv(), agreement="NOT_RUN"),),
    )
    first = store.record_case(MERCHANT_A, new, AGENT)
    before = counts(env.path)
    again = store.record_case(MERCHANT_A, new, AGENT)
    assert again == attr("RecordedCase")(first.case_id, False)
    assert counts(env.path) == before
    other = store.record_case(MERCHANT_A, replace(new, run_id=OTHER_RUN_ID), AGENT)
    assert other.stored is True and other.case_id != first.case_id
    assert counts(env.path)["investigation_cases"] == 2


def test_ac181_a_case_that_differs_in_a_check_value_is_stored(env: Env) -> None:
    store = env.store()
    first = store.record_case(MERCHANT_A, case(), AGENT)
    changed = case(runs=(case_run(disposition="PASS_WITH_WARNINGS"),))
    second = store.record_case(MERCHANT_A, changed, AGENT)
    assert second.stored is True and second.case_id != first.case_id


# --- AC-182: the latest case -----------------------------------------------------------------


def test_ac182_the_most_recent_case_of_the_run_with_the_view_of_its_shown_run(env: Env) -> None:
    store = env.store()
    store.record_case(MERCHANT_A, case(), AGENT)
    env.clock.advance(60)
    routine = live("inv-routine000001", ORDER, tier="routine")
    upper = live("inv-upper00000001", ORDER, tier="upper", model_asked="claude-opus-5-5")
    second = store.record_case(
        MERCHANT_A,
        case(
            agreement="DISAGREE",
            escalation=("PARTIAL",),
            runs=(
                case_run(new=routine, agreement="PARTIAL"),
                case_run(new=upper, agreement="DISAGREE"),
            ),
            shown_position=2,
        ),
        AGENT,
    )
    view = store.latest_case(MERCHANT_A, ORDER, RUN_ID)
    assert view is not None
    assert view.case_id == second.case_id
    assert (view.order_id, view.run_id) == (ORDER, RUN_ID)
    assert view.decision_kind is attr("DecisionKind").PROPOSAL_PLAN
    assert view.shown is attr("CaseShown").LIVE
    assert view.agreement == "DISAGREE" and tuple(view.escalation) == ("PARTIAL",)
    assert view.recorded_at == env.clock.now
    assert view.shown_run is not None
    assert view.shown_run.investigation.investigation_id == "inv-upper00000001"
    assert view.shown_run.check.position == 2
    assert view.shown_run.check.agreement == "DISAGREE"
    assert view.shown_run.finding_facts == dict(case().finding_facts)


def test_ac182_none_for_another_run_another_merchant_or_an_order_without_a_case(env: Env) -> None:
    store = env.store()
    store.record_case(MERCHANT_A, case(), AGENT)
    assert store.latest_case(MERCHANT_A, ORDER, OTHER_RUN_ID) is None
    assert store.latest_case(MERCHANT_B, ORDER, RUN_ID) is None
    assert store.latest_case(MERCHANT_A, OTHER_ORDER, RUN_ID) is None


@pytest.mark.parametrize(("name", "kind"), [("NO_ACTION", "NO_ACTION"), ("NOTHING", "WAIT")])
def test_ac182_no_shown_run_for_a_case_shown_as_no_action_or_nothing(
    env: Env, name: str, kind: str
) -> None:
    store = env.store()
    new = case(
        order_id=OTHER_ORDER,
        decision_kind=getattr(attr("DecisionKind"), kind),
        shown=getattr(attr("CaseShown"), name),
        shown_position=None,
        runs=(case_run(new=live("inv-noshown000001", OTHER_ORDER)),),
    )
    store.record_case(MERCHANT_A, new, AGENT)
    view = store.latest_case(MERCHANT_A, OTHER_ORDER, RUN_ID)
    assert view is not None and view.shown_run is None
    assert view.shown is getattr(attr("CaseShown"), name)


# --- AC-183: one investigation ---------------------------------------------------------------


def test_ac183_the_latest_attempt_with_the_case_run_and_facts_of_the_latest_case(
    env: Env,
) -> None:
    store = env.store()
    store.record_case(
        MERCHANT_A, case(finding_facts={"exposure_vnd": 100}, agreement="AGREE"), AGENT
    )
    # the same instant: the later row wins
    store.record_case(
        MERCHANT_A,
        case(
            run_id=OTHER_RUN_ID,
            finding_facts={"exposure_vnd": 200},
            agreement="DISAGREE",
            runs=(reused_run(agreement="DISAGREE"),),
        ),
        AGENT,
    )
    view = store.get_investigation(MERCHANT_A, INV_ID)
    assert view is not None
    assert view.investigation.attempt == 1
    assert view.investigation.investigation_id == INV_ID
    assert view.check.agreement == "DISAGREE" and view.check.reused
    assert view.finding_facts == {"exposure_vnd": 200}


@pytest.mark.parametrize(
    "investigation_id", ["inv-unknown00001", "inv has space", "inv\x01control", ""]
)
def test_ac183_none_and_no_error_for_an_unknown_or_malformed_id(
    env: Env, investigation_id: str
) -> None:
    store = env.store()
    store.record_case(MERCHANT_A, case(), AGENT)
    assert store.get_investigation(MERCHANT_A, investigation_id) is None


def test_ac183_none_for_an_id_stored_only_for_another_merchant(env: Env) -> None:
    store = env.store()
    record_live(store, "inv-ofmerchantb01", ORDER, merchant=MERCHANT_B, actor=AGENT_B)
    assert store.get_investigation(MERCHANT_A, "inv-ofmerchantb01") is None
    assert store.get_investigation(MERCHANT_B, "inv-ofmerchantb01") is not None


# --- AC-184: merchants apart -----------------------------------------------------------------


def test_ac184_the_same_id_for_two_merchants_gives_independent_rows_and_attempts(
    env: Env,
) -> None:
    store = env.store()
    record_live(store, INV_ID, ORDER)
    record_live(store, INV_ID, ORDER, merchant=MERCHANT_B, actor=AGENT_B)
    record_live(store, INV_ID, ORDER, cost_microcents=5, run_id=OTHER_RUN_ID)
    stored = rows(env.path, "investigations")
    assert sorted((r["merchant_id"], r["attempt"]) for r in stored) == [
        (MERCHANT_A, 1),
        (MERCHANT_A, 2),
        (MERCHANT_B, 1),
    ]
    a = store.get_investigation(MERCHANT_A, INV_ID)
    b = store.get_investigation(MERCHANT_B, INV_ID)
    assert a is not None and b is not None
    assert (a.investigation.attempt, b.investigation.attempt) == (2, 1)
    record_live(store, INV_ID, ORDER, merchant=MERCHANT_B, actor=AGENT_B, cost_microcents=6)
    b_again = store.get_investigation(MERCHANT_B, INV_ID)
    a_again = store.get_investigation(MERCHANT_A, INV_ID)
    assert b_again is not None and a_again is not None
    assert (a_again.investigation.attempt, b_again.investigation.attempt) == (2, 2)
    assert [s.attempt for s in store.reusable_investigations(MERCHANT_A)] == [2]
    assert [s.attempt for s in store.reusable_investigations(MERCHANT_B)] == [2]
    assert store.latest_case(MERCHANT_B, ORDER, RUN_ID) is not None
    assert all(n >= 1 for t, n in counts(env.path).items() if t in TABLES)
