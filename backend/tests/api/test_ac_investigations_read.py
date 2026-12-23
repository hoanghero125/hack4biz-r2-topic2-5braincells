"""The by-id investigation read and the order's latest investigation, served from stored runs
(AC-195 to AC-202). The criteria are in `ACCEPTANCE_INVESTIGATIONS.md` in this folder.

Every case is recorded through the workflow store into the database the app uses, under the test's
scratch folder; nothing calls a model."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
from fastapi import FastAPI

from tests.api.investigation_support import (
    FINDING_FACTS,
    SENTINEL,
    as_time,
    by_reference,
    full_result,
    investigation_url,
    live,
    live_case,
    run_id_of,
    store_cases,
)
from tests.api.route_support import (
    MINI_A,
    MINI_B,
    MINI_C,
    assert_error,
    bank_client,
    client_of,
    meta_of,
)
from tests.api.support import anonymous, order_cases, owner_case
from tests.workflow.investigation_support import (
    RULES,
    T_END,
    T_START,
    attr,
    case,
    case_run,
    fact_of,
    failed_inv,
    rejected_inv,
    reused_run,
    rules_only_inv,
    unserved_run,
)

OWNER = "MERCHANT_OWNER"
ORDER = "ORD-0043"
INV = "inv-apitest00001"
SERVED_KEYS = {
    "investigationId",
    "orderId",
    "status",
    "source",
    "startedAt",
    "completedAt",
    "steps",
    "result",
    "checkReport",
    "agreement",
    "modelServed",
    "promptVersion",
    "usage",
    "references",
    "attempts",
    "standIn",
    "refund",
}


def owner_of(app: FastAPI, merchant: str = MINI_C) -> Any:
    return client_of(app, OWNER, merchant)


def read(app: FastAPI, investigation_id: str, merchant: str = MINI_C) -> Any:
    return owner_of(app, merchant).get(investigation_url(merchant, investigation_id))


# --- AC-195 ----------------------------------------------------------------------------------


def test_ac195_a_stored_servable_run_is_served_with_its_stored_fields(
    mini_app: FastAPI, mini_db: Path
) -> None:
    outcomes = dict.fromkeys(RULES, "PASSED")
    outcomes["C3"] = "NOT_APPLICABLE"
    outcomes["C5"] = "FIRED"
    store_cases(
        mini_db,
        MINI_C,
        live_case(
            run_id_of(mini_app),
            ORDER,
            INV,
            outcomes=outcomes,
            issues=(("C5", "explanation.en", "SOME_ISSUE"),),
        ),
    )
    response = read(mini_app, INV)
    assert response.status_code == 200
    body = response.json()
    assert set(body) == SERVED_KEYS
    assert body["investigationId"] == INV and body["orderId"] == ORDER
    assert body["status"] == "COMPLETED" and body["source"] == "LIVE"
    assert as_time(body["startedAt"]) == T_START and as_time(body["completedAt"]) == T_END
    assert body["modelServed"] == "claude-haiku-5-5" and body["promptVersion"] == "abcdef012345"
    assert body["usage"] == {
        "inputTokens": 1200,
        "outputTokens": 300,
        "cacheReadTokens": 700,
        "cacheWriteTokens": 50,
    }
    assert body["agreement"] == "AGREE"


def test_ac195_the_steps_are_the_tool_calls_only(mini_app: FastAPI, mini_db: Path) -> None:
    store_cases(mini_db, MINI_C, live_case(run_id_of(mini_app), ORDER, INV))
    steps = read(mini_app, INV).json()["steps"]
    assert steps == [
        {
            "sequence": 1,
            "kind": "TOOL_CALL",
            "toolName": "get_order_dossier",
            "summary": None,
            "recordIds": [ORDER],
            "isError": False,
        },
        {
            "sequence": 3,
            "kind": "TOOL_CALL",
            "toolName": "UNKNOWN",
            "summary": None,
            "recordIds": [],
            "isError": True,
        },
    ]


def test_ac195_the_check_report_has_the_eleven_rules_in_order(
    mini_app: FastAPI, mini_db: Path
) -> None:
    outcomes = dict.fromkeys(RULES, "PASSED")
    outcomes["C3"] = "NOT_APPLICABLE"
    outcomes["C5"] = "FIRED"
    store_cases(
        mini_db,
        MINI_C,
        live_case(
            run_id_of(mini_app),
            ORDER,
            INV,
            outcomes=outcomes,
            issues=(("C5", "explanation.en", "SOME_ISSUE"),),
        ),
    )
    report = read(mini_app, INV).json()["checkReport"]
    assert [entry["rule"] for entry in report] == list(RULES)
    for entry in report:
        assert set(entry) == {"rule", "outcome", "passed", "message"}
    by_rule = {entry["rule"]: entry for entry in report}
    assert (by_rule["C1"]["outcome"], by_rule["C1"]["passed"]) == ("PASSED", True)
    assert (by_rule["C3"]["outcome"], by_rule["C3"]["passed"]) == ("NOT_APPLICABLE", True)
    assert (by_rule["C5"]["outcome"], by_rule["C5"]["passed"]) == ("FIRED", False)
    assert by_rule["C5"]["message"] == "SOME_ISSUE at explanation.en"
    assert by_rule["C1"]["message"] is None and by_rule["C3"]["message"] is None


def test_ac195_a_rule_with_several_issues_joins_them_in_one_message(
    mini_app: FastAPI, mini_db: Path
) -> None:
    outcomes = dict.fromkeys(RULES, "PASSED")
    outcomes["C2"] = "FIRED"
    store_cases(
        mini_db,
        MINI_C,
        live_case(
            run_id_of(mini_app),
            ORDER,
            INV,
            outcomes=outcomes,
            issues=(("C2", "explanation.en", "FIRST"), ("C2", "explanation.vi", "SECOND")),
        ),
    )
    by_rule = {e["rule"]: e for e in read(mini_app, INV).json()["checkReport"]}
    assert by_rule["C2"]["message"] == "FIRST at explanation.en; SECOND at explanation.vi"


def test_ac195_the_result_carries_the_answer_as_stored(mini_app: FastAPI, mini_db: Path) -> None:
    store_cases(mini_db, MINI_C, live_case(run_id_of(mini_app), ORDER, INV))
    result = read(mini_app, INV).json()["result"]
    stored = full_result(ORDER)
    assert result["rootCause"] == "PAYOUT_NETTING" and result["confidence"] == "MEDIUM"
    assert result["explanation"] == stored["explanation"]
    assert result["summary"] == stored["explanation"]["en"]
    assert result["conclusionUnderAllHypotheses"] == stored["conclusion_under_all_hypotheses"]
    assert result["hypotheses"] == [
        {
            "cause": "PAYOUT_NETTING",
            "status": "SUPPORTED",
            "statement": stored["hypotheses"][0]["statement"],
            "evidenceFor": [f"{ORDER}.payment_method"],
            "evidenceAgainst": [],
        }
    ]
    # the texts keep their references unrendered
    assert f"{{{{{ORDER}.payment_method}}}}" in result["hypotheses"][0]["statement"]["en"]


def test_ac195_the_references_are_the_stored_facts_and_the_finding_facts(
    mini_app: FastAPI, mini_db: Path
) -> None:
    store_cases(mini_db, MINI_C, live_case(run_id_of(mini_app), ORDER, INV))
    body = read(mini_app, INV).json()
    found = by_reference(body)
    assert len(body["references"]) == 3 and set(found) == {
        f"{ORDER}.payment_method",
        "finding.exposure_vnd",
        "finding.recheck_date",
    }
    fact = fact_of(ORDER)
    assert found[f"{ORDER}.payment_method"] == {
        "reference": fact["reference"],
        "recordId": ORDER,
        "table": "orders",
        "field": "payment_method",
        "value": "COD",
        "valueType": "code",
        "labels": [],
        "isDerived": False,
        "subjectIds": [],
        "isNamedByField": False,
    }
    amount, day = found["finding.exposure_vnd"], found["finding.recheck_date"]
    assert (amount["field"], amount["value"], amount["valueType"]) == (
        "exposure_vnd",
        FINDING_FACTS["exposure_vnd"],
        "vnd",
    )
    assert (day["field"], day["value"], day["valueType"]) == (
        "recheck_date",
        FINDING_FACTS["recheck_date"],
        "date",
    )


def test_ac195_a_rules_only_run_has_no_model_and_no_usage(mini_app: FastAPI, mini_db: Path) -> None:
    order = "ORD-0048"
    run = case_run(
        new=rules_only_inv(
            investigation_id="inv-rulesonly001",
            order_id=order,
            result=full_result(order),
            facts=(fact_of(order),),
        ),
        agreement="NOT_RUN",
    )
    new = case(
        order_id=order,
        run_id=run_id_of(mini_app),
        shown=attr("CaseShown").RULES_ONLY,
        agreement="NOT_RUN",
        runs=(run,),
    )
    store_cases(mini_db, MINI_C, new)
    body = read(mini_app, "inv-rulesonly001").json()
    assert body["source"] == "DETERMINISTIC" and body["status"] == "COMPLETED"
    assert body["modelServed"] is None and body["usage"] is None
    assert body["promptVersion"] == "none"
    assert body["steps"] == []
    assert body["agreement"] == "NOT_COMPARED"
    assert body["result"]["rootCause"] == "PAYOUT_NETTING"


# --- AC-196 ----------------------------------------------------------------------------------


def unserved_case(run_id: str, order: str, new: Any, **run_changes: Any) -> Any:
    return case(
        order_id=order,
        run_id=run_id,
        shown=attr("CaseShown").NOTHING,
        shown_position=None,
        agreement="NOT_RUN",
        runs=(unserved_run(new, **run_changes),),
    )


def test_ac196_a_rejected_run_is_served_without_text(mini_app: FastAPI, mini_db: Path) -> None:
    run_id = run_id_of(mini_app)
    new = rejected_inv(investigation_id="inv-rejected0001", order_id=ORDER)
    store_cases(mini_db, MINI_C, unserved_case(run_id, ORDER, new))
    response = read(mini_app, "inv-rejected0001")
    assert response.status_code == 200
    body = response.json()
    assert body["result"] is None and body["references"] == []
    assert body["status"] == "COMPLETED" and body["agreement"] == "NOT_COMPARED"
    by_rule = {e["rule"]: e for e in body["checkReport"]}
    assert len(body["checkReport"]) == 11
    assert (by_rule["C2"]["outcome"], by_rule["C2"]["passed"]) == ("FIRED", False)
    assert by_rule["C2"]["message"] == "UNRESOLVED_REFERENCE at explanation.en"
    assert by_rule["C1"]["outcome"] == "PASSED"


def test_ac196_a_failed_run_is_served_without_text(mini_app: FastAPI, mini_db: Path) -> None:
    run_id = run_id_of(mini_app)
    new = failed_inv(investigation_id="inv-failedrun001", order_id=ORDER)
    store_cases(
        mini_db,
        MINI_C,
        unserved_case(
            run_id,
            ORDER,
            new,
            disposition="FAILED",
            agreement="FAILED",
            outcomes=dict.fromkeys(RULES, "NOT_RUN"),
            issues=(),
        ),
    )
    body = read(mini_app, "inv-failedrun001").json()
    assert body["status"] == "FAILED"
    assert body["result"] is None and body["references"] == []
    assert body["agreement"] == "NOT_COMPARED"
    assert [e["outcome"] for e in body["checkReport"]] == ["NOT_RUN"] * 11
    assert [e["passed"] for e in body["checkReport"]] == [False] * 11


def test_ac196_a_run_whose_latest_case_run_is_not_servable_is_served_without_text(
    mini_app: FastAPI, mini_db: Path
) -> None:
    run_id = run_id_of(mini_app)
    first = case(
        order_id=ORDER,
        run_id=run_id,
        runs=(case_run(new=live(INV, ORDER, SENTINEL)),),
    )
    second = case(
        order_id=ORDER,
        run_id="another-run",
        shown=attr("CaseShown").NOTHING,
        shown_position=None,
        agreement="NOT_RUN",
        runs=(
            reused_run(
                INV,
                1,
                servable=False,
                disposition="REJECT",
                outcomes={**dict.fromkeys(RULES, "PASSED"), "C2": "FIRED"},
                issues=(("C2", "explanation.en", "UNRESOLVED_REFERENCE"),),
                agreement="NOT_RUN",
            ),
        ),
    )
    store_cases(mini_db, MINI_C, first, second)
    response = read(mini_app, INV)
    assert response.status_code == 200
    body = response.json()
    assert body["result"] is None and body["references"] == []
    by_rule = {e["rule"]: e for e in body["checkReport"]}
    assert (by_rule["C2"]["outcome"], by_rule["C2"]["passed"]) == ("FIRED", False)
    assert SENTINEL not in response.text


def test_ac196_the_text_of_a_servable_run_is_served_only_while_its_case_run_is(
    mini_app: FastAPI, mini_db: Path
) -> None:
    run_id = run_id_of(mini_app)
    store_cases(
        mini_db,
        MINI_C,
        case(order_id=ORDER, run_id=run_id, runs=(case_run(new=live(INV, ORDER, SENTINEL)),)),
    )
    assert SENTINEL in read(mini_app, INV).text


# --- AC-197 ----------------------------------------------------------------------------------


@pytest.mark.parametrize("investigation_id", ["inv-doesnotexist1", "0", "inv-apitest0000"])
def test_ac197_an_unknown_id_is_404(
    mini_app: FastAPI, mini_db: Path, investigation_id: str
) -> None:
    store_cases(mini_db, MINI_C, live_case(run_id_of(mini_app), ORDER, INV))
    assert_error(read(mini_app, investigation_id), 404, "NOT_FOUND")


def test_ac197_an_id_with_a_space_is_404(mini_app: FastAPI, mini_db: Path) -> None:
    store_cases(mini_db, MINI_C, live_case(run_id_of(mini_app), ORDER, INV))
    assert_error(read(mini_app, "inv-apitest 0001"), 404, "NOT_FOUND")


def test_ac197_an_id_stored_only_under_another_merchant_is_404(
    mini_app: FastAPI, mini_db: Path
) -> None:
    run_id = run_id_of(mini_app)
    store_cases(mini_db, MINI_A, live_case(run_id, "ORD-0008", "inv-merchanta0001"))
    assert read(mini_app, "inv-merchanta0001", MINI_A).status_code == 200
    assert_error(read(mini_app, "inv-merchanta0001", MINI_C), 404, "NOT_FOUND")


def test_ac197_without_a_database_file_it_is_404_and_no_file_appears(
    mini_app: FastAPI, mini_db: Path
) -> None:
    assert not mini_db.exists()
    assert_error(read(mini_app, INV), 404, "NOT_FOUND")
    assert not mini_db.exists()


# --- AC-198 ----------------------------------------------------------------------------------


def test_ac198_not_signed_in_is_401_and_creates_no_file(mini_app: FastAPI, mini_db: Path) -> None:
    response = anonymous(mini_app).get(investigation_url(MINI_C, INV))
    assert_error(response, 401, "NOT_SIGNED_IN")
    assert not mini_db.exists()


def test_ac198_a_user_of_another_merchant_is_403_and_creates_no_file(
    mini_app: FastAPI, mini_db: Path
) -> None:
    response = owner_of(mini_app, MINI_B).get(investigation_url(MINI_C, INV))
    assert_error(response, 403, "FORBIDDEN_MERCHANT")
    assert not mini_db.exists()


def test_ac198_bank_staff_is_403_and_creates_no_file(mini_app: FastAPI, mini_db: Path) -> None:
    response = bank_client(mini_app).get(investigation_url(MINI_C, INV))
    assert_error(response, 403, "FORBIDDEN_MERCHANT")
    assert not mini_db.exists()


def test_ac198_the_refusals_hold_when_the_run_is_stored(mini_app: FastAPI, mini_db: Path) -> None:
    store_cases(mini_db, MINI_C, live_case(run_id_of(mini_app), ORDER, INV))
    url = investigation_url(MINI_C, INV)
    assert_error(anonymous(mini_app).get(url), 401, "NOT_SIGNED_IN")
    assert_error(owner_of(mini_app, MINI_B).get(url), 403, "FORBIDDEN_MERCHANT")
    assert_error(bank_client(mini_app).get(url), 403, "FORBIDDEN_MERCHANT")
    assert read(mini_app, INV).status_code == 200


# --- AC-199 ----------------------------------------------------------------------------------


def latest_of(app: FastAPI, order: str, merchant: str = MINI_C) -> Any:
    response = owner_of(app, merchant).get(f"/api/merchants/{merchant}/orders/{order}")
    assert response.status_code == 200
    return response.json()["latestInvestigation"]


def test_ac199_a_live_case_gives_the_reference_of_its_last_live_run(
    mini_app: FastAPI, mini_db: Path
) -> None:
    store_cases(mini_db, MINI_C, live_case(run_id_of(mini_app), ORDER, INV))
    assert latest_of(mini_app, ORDER) == {
        "investigationId": INV,
        "orderId": ORDER,
        "status": "COMPLETED",
        "source": "LIVE",
        "reused": False,
    }


def test_ac199_the_reused_flag_is_the_stored_one(mini_app: FastAPI, mini_db: Path) -> None:
    run_id = run_id_of(mini_app)
    first = live_case(run_id, ORDER, INV)
    second = case(
        order_id=ORDER,
        run_id=run_id,
        finding_facts={"exposure_vnd": 600_000, "recheck_date": "2026-01-21"},
        runs=(reused_run(INV, 1),),
    )
    store_cases(mini_db, MINI_C, first, second)
    ref = latest_of(mini_app, ORDER)
    assert ref["investigationId"] == INV and ref["reused"] is True


def test_ac199_a_rules_only_case_gives_the_reference_of_the_rules_only_run(
    mini_app: FastAPI, mini_db: Path
) -> None:
    order = "ORD-0048"
    run = case_run(
        new=rules_only_inv(
            investigation_id="inv-rulesonly001",
            order_id=order,
            result=full_result(order),
            facts=(fact_of(order),),
        ),
        agreement="NOT_RUN",
    )
    new = case(
        order_id=order,
        run_id=run_id_of(mini_app),
        shown=attr("CaseShown").RULES_ONLY,
        agreement="NOT_RUN",
        runs=(run,),
    )
    store_cases(mini_db, MINI_C, new)
    ref = latest_of(mini_app, order)
    assert ref["investigationId"] == "inv-rulesonly001" and ref["source"] == "DETERMINISTIC"
    assert ref["status"] == "COMPLETED" and ref["reused"] is False and ref["orderId"] == order


def test_ac199_the_last_live_run_is_the_one_shown_when_a_case_asked_twice(
    mini_app: FastAPI, mini_db: Path
) -> None:
    order = "ORD-0046"
    first = case_run(new=live("inv-escalated0001", order), agreement="DISAGREE")
    second = case_run(new=live("inv-escalated0002", order), agreement="AGREE")
    new = case(
        order_id=order,
        run_id=run_id_of(mini_app),
        escalation=("PARTIAL",),
        runs=(first, second),
        shown_position=2,
    )
    store_cases(mini_db, MINI_C, new)
    assert latest_of(mini_app, order)["investigationId"] == "inv-escalated0002"


@pytest.mark.parametrize(("shown", "kind"), [("NO_ACTION", "NO_ACTION"), ("NOTHING", "WAIT")])
def test_ac199_a_case_shown_as_no_action_or_nothing_gives_null(
    mini_app: FastAPI, mini_db: Path, shown: str, kind: str
) -> None:
    new = case(
        order_id=ORDER,
        run_id=run_id_of(mini_app),
        decision_kind=getattr(attr("DecisionKind"), kind),
        shown=getattr(attr("CaseShown"), shown),
        shown_position=None,
        runs=(case_run(new=live(INV, ORDER)),),
    )
    store_cases(mini_db, MINI_C, new)
    assert latest_of(mini_app, ORDER) is None


def test_ac199_an_order_without_a_case_gives_null(mini_app: FastAPI, mini_db: Path) -> None:
    store_cases(mini_db, MINI_C, live_case(run_id_of(mini_app), ORDER, INV))
    assert latest_of(mini_app, "ORD-0046") is None


def test_ac199_a_case_of_another_run_id_gives_null(mini_app: FastAPI, mini_db: Path) -> None:
    store_cases(mini_db, MINI_C, live_case("a-different-run", ORDER, INV))
    assert latest_of(mini_app, ORDER) is None


def test_ac199_without_a_database_file_the_order_still_answers_with_null(
    mini_app: FastAPI, mini_db: Path
) -> None:
    assert latest_of(mini_app, ORDER) is None


def test_ac199_the_id_of_a_reference_answers_200_on_the_by_id_route(
    mini_app: FastAPI, mini_db: Path
) -> None:
    store_cases(mini_db, MINI_C, live_case(run_id_of(mini_app), ORDER, INV))
    ref = latest_of(mini_app, ORDER)
    response = read(mini_app, ref["investigationId"])
    assert response.status_code == 200
    body = response.json()
    assert (body["status"], body["source"]) == (ref["status"], ref["source"])


# --- AC-200 ----------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("stored", "served"),
    [
        ("AGREE", "AGREE"),
        ("PARTIAL", "PARTIAL"),
        ("DISAGREE", "DISAGREE"),
        ("NO_OPINION", "NO_OPINION"),
    ],
)
def test_ac200_a_compared_run_serves_its_agreement_as_stored(
    mini_app: FastAPI, mini_db: Path, stored: str, served: str
) -> None:
    store_cases(mini_db, MINI_C, live_case(run_id_of(mini_app), ORDER, INV, agreement=stored))
    assert read(mini_app, INV).json()["agreement"] == served


def test_ac200_a_run_that_was_not_run_is_not_compared(mini_app: FastAPI, mini_db: Path) -> None:
    new = rejected_inv(investigation_id="inv-notrun000001", order_id=ORDER)
    store_cases(mini_db, MINI_C, unserved_case(run_id_of(mini_app), ORDER, new))
    assert read(mini_app, "inv-notrun000001").json()["agreement"] == "NOT_COMPARED"


def test_ac200_a_failed_run_is_not_compared(mini_app: FastAPI, mini_db: Path) -> None:
    new = failed_inv(investigation_id="inv-failedcmp001", order_id=ORDER)
    store_cases(
        mini_db,
        MINI_C,
        unserved_case(
            run_id_of(mini_app),
            ORDER,
            new,
            disposition="FAILED",
            agreement="FAILED",
            outcomes=dict.fromkeys(RULES, "NOT_RUN"),
            issues=(),
        ),
    )
    assert read(mini_app, "inv-failedcmp001").json()["agreement"] == "NOT_COMPARED"


# --- AC-201 ----------------------------------------------------------------------------------

PARTS = (
    "orders",
    "findings",
    "proposals",
    "consents",
    "auditEvents",
    "overview",
    "measures",
    "recommendation",
    "investigations",
    "bankSummary",
    "rootCauses",
)
REAL_WITH_DATA = {
    "orders",
    "findings",
    "proposals",
    "consents",
    "auditEvents",
    "rootCauses",
    "investigations",
    "overview",
    "measures",
    "recommendation",
    "bankSummary",
}


def test_ac201_engine_meta_reports_investigations_as_real_and_the_rest_as_before(
    mini_app: FastAPI,
) -> None:
    expected = {p: "REAL" if p in REAL_WITH_DATA else "NOT_AVAILABLE" for p in PARTS}
    assert meta_of(mini_app)["availability"] == {**expected, "writesStored": True}


def test_ac201_sample_meta_reports_every_part_as_sample(sample_app: FastAPI) -> None:
    expected = {p: "SAMPLE" for p in PARTS}
    assert meta_of(sample_app)["availability"] == {**expected, "writesStored": False}


# --- AC-202 ----------------------------------------------------------------------------------


def test_ac202_the_samples_investigations_answer_with_the_new_fields_at_their_defaults(
    sample_app: FastAPI,
) -> None:
    cases = order_cases(sample_app, lambda c: c.item["latestInvestigation"] is not None)
    assert cases, "the sample holds no order with an investigation"
    steps_seen = checks_seen = results_seen = 0
    for sample in cases:
        reference = sample.item["latestInvestigation"]
        client = owner_case(sample, sample_app)
        response = client.get(f"{sample.base}/investigations/{reference['investigationId']}")
        assert response.status_code == 200
        body = response.json()
        assert body["references"] == []
        for step in body["steps"]:
            steps_seen += 1
            assert step["recordIds"] == [] and step["isError"] is False
        for check in body["checkReport"]:
            checks_seen += 1
            assert check["outcome"] is None
        if body["result"] is not None:
            results_seen += 1
            result = body["result"]
            assert result["explanation"] is None and result["hypotheses"] == []
            assert result["conclusionUnderAllHypotheses"] is None
            assert {"rootCause", "confidence", "summary"} <= set(result)
    assert steps_seen and checks_seen and results_seen


def test_ac202_the_samples_other_investigation_fields_keep_their_values(
    sample_app: FastAPI,
) -> None:
    first = order_cases(sample_app, lambda c: c.item["latestInvestigation"] is not None)[0]
    reference = first.item["latestInvestigation"]
    client = owner_case(first, sample_app)
    body = client.get(f"{first.base}/investigations/{reference['investigationId']}").json()
    assert body["investigationId"] == reference["investigationId"]
    assert body["status"] == reference["status"] and body["source"] == reference["source"]
    assert body["orderId"] == first.item["orderId"]
