"""`GET /api/meta` says `aiAvailable` from the workflow store alone: true when it holds an
investigation written by the model (source LIVE, completed, with a result) for the run the API is
serving, false otherwise. No environment variable is read."""

import sqlite3
import time
from pathlib import Path
from typing import Any

import pytest
from fastapi import FastAPI

from tests.api.investigation_support import (
    full_result,
    live,
    live_case,
    run_id_of,
    store_cases,
)
from tests.api.route_support import MINI_C, meta_of
from tests.workflow.investigation_support import (
    attr,
    case,
    case_run,
    fact_of,
    failed_inv,
    rules_only_inv,
    unserved_run,
)

ORDER = "ORD-0043"
INV = "inv-metatest0001"


def test_sample_mode_is_false(sample_app: FastAPI) -> None:
    assert meta_of(sample_app)["aiAvailable"] is False


def test_an_engine_app_with_no_stored_investigation_is_false(mini_app: FastAPI) -> None:
    assert meta_of(mini_app)["aiAvailable"] is False


def test_only_rule_based_stand_ins_for_the_current_run_is_false(
    mini_app: FastAPI, mini_db: Path
) -> None:
    run = case_run(
        new=rules_only_inv(
            investigation_id="inv-metarules001",
            order_id=ORDER,
            result=full_result(ORDER),
            facts=(fact_of(ORDER),),
        ),
        agreement="NOT_RUN",
    )
    stand_in = case(
        order_id=ORDER,
        run_id=run_id_of(mini_app),
        shown=attr("CaseShown").RULES_ONLY,
        agreement="NOT_RUN",
        runs=(run,),
    )
    store_cases(mini_db, MINI_C, stand_in)
    assert meta_of(mini_app)["aiAvailable"] is False


def stand_in_case(run_id: str, *runs: Any, **changes: Any) -> Any:
    stand_in = case_run(
        new=rules_only_inv(
            investigation_id="inv-metarules002",
            order_id=ORDER,
            result=full_result(ORDER),
            facts=(fact_of(ORDER),),
        ),
        agreement="NOT_RUN",
    )
    return case(
        order_id=ORDER,
        run_id=run_id,
        shown=attr("CaseShown").RULES_ONLY,
        agreement="NOT_RUN",
        runs=(*runs, stand_in),
        shown_position=len(runs) + 1,
        **changes,
    )


def test_a_live_run_inside_a_case_shown_rules_only_is_false(
    mini_app: FastAPI, mini_db: Path
) -> None:
    live_run = case_run(new=live(INV, ORDER))
    store_cases(mini_db, MINI_C, stand_in_case(run_id_of(mini_app), live_run))
    assert meta_of(mini_app)["aiAvailable"] is False


def test_an_older_live_case_replaced_by_a_newer_rules_only_case_is_false(
    mini_app: FastAPI, mini_db: Path
) -> None:
    run_id = run_id_of(mini_app)
    store_cases(mini_db, MINI_C, live_case(run_id, ORDER, INV), stand_in_case(run_id))
    assert meta_of(mini_app)["aiAvailable"] is False


def test_an_older_rules_only_case_replaced_by_a_newer_live_case_is_true(
    mini_app: FastAPI, mini_db: Path
) -> None:
    run_id = run_id_of(mini_app)
    store_cases(mini_db, MINI_C, stand_in_case(run_id), live_case(run_id, ORDER, INV))
    assert meta_of(mini_app)["aiAvailable"] is True


def test_a_failed_model_run_for_the_current_run_is_false(mini_app: FastAPI, mini_db: Path) -> None:
    run = unserved_run(failed_inv(investigation_id="inv-metafail0001", order_id=ORDER))
    store_cases(
        mini_db,
        MINI_C,
        case(
            order_id=ORDER,
            run_id=run_id_of(mini_app),
            shown=attr("CaseShown").RULES_ONLY,
            agreement="NOT_RUN",
            runs=(run,),
        ),
    )
    assert meta_of(mini_app)["aiAvailable"] is False


def test_a_model_written_investigation_for_the_current_run_is_true(
    mini_app: FastAPI, mini_db: Path
) -> None:
    store_cases(mini_db, MINI_C, live_case(run_id_of(mini_app), ORDER, INV))
    assert meta_of(mini_app)["aiAvailable"] is True


def test_a_model_written_investigation_for_another_run_is_false(
    mini_app: FastAPI, mini_db: Path
) -> None:
    store_cases(mini_db, MINI_C, live_case("0123456789abcdef", ORDER, INV))
    assert meta_of(mini_app)["aiAvailable"] is False


def test_the_answer_does_not_read_the_environment(
    mini_app: FastAPI, mini_db: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("ANTHROPIC_API_KEY", "not-a-key-meta-sentinel")
    assert meta_of(mini_app)["aiAvailable"] is False


def test_during_a_store_write_the_answer_is_false_and_does_not_wait_long(
    mini_app: FastAPI, mini_db: Path
) -> None:
    store_cases(mini_db, MINI_C, live_case(run_id_of(mini_app), ORDER, INV))
    writer = sqlite3.connect(mini_db, isolation_level=None)
    writer.execute("BEGIN EXCLUSIVE")
    try:
        start = time.monotonic()
        answer = meta_of(mini_app)["aiAvailable"]
        waited = time.monotonic() - start
    finally:
        writer.execute("ROLLBACK")
        writer.close()
    assert answer is False
    assert waited < 0.5
