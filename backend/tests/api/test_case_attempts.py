"""The AI tab serves what the AI asks and what was not shown: the suggested action, the question to
a person, every live run of the case with the checks it failed, why the rules stand in, and the
refund the rules computed. The text of a run that is not shown is never served."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
from fastapi import FastAPI

from tests.api.investigation_support import (
    SENTINEL,
    full_result,
    investigation_url,
    live,
    run_id_of,
    store_cases,
)
from tests.api.route_support import MINI_A, MINI_C, client_of
from tests.api.support import Json
from tests.workflow.investigation_support import (
    RULES,
    attr,
    case,
    case_run,
    failed_inv,
    inv,
    rejected_inv,
    rules_only_inv,
    unserved_run,
)

COD = "ORD-0043"  # COD_NOT_REMITTED, merchant C
LATE = "ORD-0032"  # SETTLEMENT_LATE, merchant B
HAIKU, OPUS = "claude-haiku-5", "claude-opus-5-5"


def body_of(app: FastAPI, merchant: str, investigation_id: str) -> Json:
    response = client_of(app, "MERCHANT_OWNER", merchant).get(
        investigation_url(merchant, investigation_id)
    )
    assert response.status_code == 200
    body: Json = response.json()
    return body


def answer(order: str) -> dict[str, Any]:
    """A stored answer with a question and a summary of the action."""
    result = full_result(order)
    result["human_determination"] = {
        "required": True,
        "question": {"vi": "Payout đã về chưa?", "en": "Has the payout arrived?"},
    }
    result["proposed_action"]["plain_summary"] = {
        "vi": "Đòi JNT khoản net.",
        "en": "Ask JNT for the net.",
    }
    return result


def shown_run(order: str, cause: str = "PAYOUT_NETTING") -> Any:
    result = answer(order) | {"primary_cause": cause}
    return case_run(
        new=inv(
            investigation_id="inv-shownrun0001", order_id=order, result=result, model_served=OPUS
        )
    )


# --- the action and the question ------------------------------------------------------------------


def test_the_suggested_action_and_the_question_are_served_in_the_products_words(
    mini_app: FastAPI, mini_db: Path
) -> None:
    store_cases(
        mini_db,
        MINI_C,
        case(order_id=COD, run_id=run_id_of(mini_app), runs=(shown_run(COD),)),
    )
    result = body_of(mini_app, MINI_C, "inv-shownrun0001")["result"]
    assert result["actionSummary"] == {
        "vi": "Đòi J&T Express khoản thực nhận.",
        "en": "Ask J&T Express for the net.",
    }
    assert result["question"] == {
        "vi": "Đợt chi trả đã về chưa?",
        "en": "Has the payout arrived?",
    }


def test_a_question_about_a_date_the_product_already_shows_is_not_served(
    mini_app: FastAPI, mini_db: Path
) -> None:
    merchant = "MCH-B"
    store_cases(
        mini_db,
        merchant,
        case(order_id=LATE, run_id=run_id_of(mini_app), runs=(shown_run(LATE, "SETTLEMENT_LATE"),)),
    )
    result = body_of(mini_app, merchant, "inv-shownrun0001")["result"]
    assert result["question"] is None
    assert result["actionSummary"] is not None


# --- every run ------------------------------------------------------------------------------------


def test_every_live_run_is_listed_in_order_with_the_checks_it_failed_and_no_text(
    mini_app: FastAPI, mini_db: Path
) -> None:
    refused = unserved_run(
        rejected_inv(investigation_id="inv-refused00001", order_id=COD, model_served=HAIKU),
        issues=(
            ("C2", "explanation.en", "UNRESOLVED_REFERENCE"),
            ("C2", "explanation.vi", "UNRESOLVED_REFERENCE"),
            ("C3", "explanation.vi", "DIGIT"),
        ),
        outcomes={**dict.fromkeys(RULES, "PASSED"), "C2": "FIRED", "C3": "FIRED"},
        agreement="DISAGREE",
    )
    store_cases(
        mini_db,
        MINI_C,
        case(
            order_id=COD,
            run_id=run_id_of(mini_app),
            escalation=("CHECK_REJECTED",),
            runs=(refused, shown_run(COD)),
            shown_position=2,
        ),
    )
    client = client_of(mini_app, "MERCHANT_OWNER", MINI_C)
    response = client.get(investigation_url(MINI_C, "inv-shownrun0001"))
    first, second = response.json()["attempts"]
    assert first == {
        "position": 1,
        "modelServed": HAIKU,
        "disposition": "REJECT",
        "agreement": "DISAGREE",
        "failedChecks": [
            {"rule": "C2", "code": "UNRESOLVED_REFERENCE", "count": 2},
            {"rule": "C3", "code": "DIGIT", "count": 1},
        ],
        "shown": False,
        "investigationId": "inv-refused00001",
    }
    assert (second["position"], second["modelServed"], second["shown"]) == (2, OPUS, True)
    assert second["disposition"] == "PASS" and second["failedChecks"] == []
    assert response.json()["standIn"] is None


# --- the rules standing in ------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("runs", "reason", "rules"),
    [
        (
            lambda: [
                case_run(
                    new=rejected_inv(investigation_id="inv-livefirst001", order_id=COD),
                    servable=False,
                    disposition="PASS_WITH_WARNINGS",
                    text_replaced=True,
                    outcomes={**dict.fromkeys(RULES, "PASSED"), "C11": "FIRED"},
                    issues=(("C11", "proposed_action.plain_summary.en", "COLLECTION_WORDING"),),
                )
            ],
            "CHECK_FAILED",
            ["C11"],
        ),
        (
            lambda: [case_run(new=live("inv-livefirst001", COD, SENTINEL), agreement="DISAGREE")],
            "DISAGREEMENT",
            [],
        ),
        (
            lambda: [case_run(new=live("inv-livefirst001", COD, SENTINEL), agreement="NO_OPINION")],
            "NO_OPINION",
            [],
        ),
        (
            lambda: [
                unserved_run(
                    failed_inv(investigation_id="inv-livefirst001", order_id=COD),
                    disposition="FAILED",
                    agreement="FAILED",
                    outcomes=dict.fromkeys(RULES, "NOT_RUN"),
                    issues=(),
                )
            ],
            "NO_ANSWER",
            [],
        ),
    ],
)
def test_the_reason_the_rules_stand_in_is_named(
    mini_app: FastAPI, mini_db: Path, runs: Any, reason: str, rules: list[str]
) -> None:
    live_runs = runs()
    stand_in = case_run(
        new=rules_only_inv(
            investigation_id="inv-standin00001", order_id=COD, result=full_result(COD)
        ),
        agreement="NOT_RUN",
    )
    store_cases(
        mini_db,
        MINI_C,
        case(
            order_id=COD,
            run_id=run_id_of(mini_app),
            shown=attr("CaseShown").RULES_ONLY,
            agreement=live_runs[-1].agreement,
            runs=(*live_runs, stand_in),
            shown_position=len(live_runs) + 1,
        ),
    )
    client = client_of(mini_app, "MERCHANT_OWNER", MINI_C)
    response = client.get(investigation_url(MINI_C, "inv-standin00001"))
    body = response.json()
    assert body["standIn"] == {"reason": reason, "rules": rules}
    assert [a["shown"] for a in body["attempts"]] == [False] * len(live_runs)
    assert SENTINEL not in response.text


def test_a_case_with_no_live_run_names_no_reason(mini_app: FastAPI, mini_db: Path) -> None:
    new = rules_only_inv(investigation_id="inv-standin00001", order_id=COD, result=full_result(COD))
    store_cases(
        mini_db,
        MINI_C,
        case(
            order_id=COD,
            run_id=run_id_of(mini_app),
            shown=attr("CaseShown").RULES_ONLY,
            agreement="NOT_RUN",
            runs=(case_run(new=new, agreement="NOT_RUN"),),
        ),
    )
    body = body_of(mini_app, MINI_C, "inv-standin00001")
    assert body["standIn"] is None and body["attempts"] == []


# --- the refund the rules computed ----------------------------------------------------------------


@pytest.mark.parametrize(
    ("order", "facts", "refund"),
    [
        # two captures of 300,000 with a 2,640 fee: the extra 297,360 that arrived, and its fee
        (
            "ORD-0008",
            {"action_amount_vnd": 300_000, "exposure_vnd": -297_360},
            {"amountVnd": 300_000, "deductedVnd": 2_640, "deductedOn": "EXTRA_PAYMENT"},
        ),
        (
            "ORD-0016",
            {"action_amount_vnd": 150_000, "exposure_vnd": -148_680},
            {"amountVnd": 150_000, "deductedVnd": 1_320, "deductedOn": "CANCELLED_ORDER"},
        ),
        (
            "ORD-0016",
            {"action_amount_vnd": 150_000, "exposure_vnd": -150_000},
            {"amountVnd": 150_000, "deductedVnd": 0, "deductedOn": "CANCELLED_ORDER"},
        ),
        ("ORD-0013", {"action_amount_vnd": 60_000, "exposure_vnd": 60_000}, None),
    ],
)
def test_the_refund_is_the_rules_amount_with_the_part_that_never_arrived(
    mini_app: FastAPI, mini_db: Path, order: str, facts: dict[str, int], refund: Json | None
) -> None:
    store_cases(
        mini_db,
        MINI_A,
        case(
            order_id=order,
            run_id=run_id_of(mini_app),
            finding_facts=facts,
            runs=(shown_run(order),),
        ),
    )
    assert body_of(mini_app, MINI_A, "inv-shownrun0001")["refund"] == refund
