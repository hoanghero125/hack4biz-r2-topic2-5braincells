"""The contract after stored investigations, and what the investigation answers never carry
(AC-203, AC-204). The criteria are in `ACCEPTANCE_INVESTIGATIONS.md` in this folder."""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest
from fastapi import FastAPI

from tests.api.contract_baseline import CHANGED_FIELD_TYPES, ENUMS
from tests.api.investigation_support import live_case, run_id_of, store_cases
from tests.api.route_support import MINI_A, MINI_B, MINI_C, MINI_ROOT, client_of
from tests.api.test_ac_openapi import SPEC, rendered
from tests.api.test_ac_personal_data import personal_keys_of
from tests.api.test_ac_personal_data_package import sensitive_values
from tests.api.test_ac_routes_contract import (
    baseline_fields,
    contract,
    enums_now,
    fields_now,
    schemas,
)

ROOT = SPEC.parents[2]
FRONTEND = ROOT / "frontend"
ROUTE = "/api/merchants/{merchantId}/investigations/{investigationId}"

NEW_SCHEMAS = {
    "RuleOutcome",
    "HypothesisStatus",
    "InvestigationHypothesis",
    "InvestigationReference",
}
NEW_FIELDS = {
    "CheckResult.outcome": "RuleOutcome|null",
    "InvestigationResult.explanation": "BilingualText|null",
    "InvestigationResult.hypotheses": "list[InvestigationHypothesis]",
    "InvestigationResult.conclusionUnderAllHypotheses": "BilingualText|null",
    "Investigation.references": "list[InvestigationReference]",
    # the case file: what the AI asks, every run of the case and why the rules stand in
    "InvestigationResult.actionSummary": "BilingualText|null",
    "InvestigationResult.question": "BilingualText|null",
    "Investigation.attempts": "list[InvestigationAttempt]",
    "Investigation.standIn": "StandIn|null",
    "Investigation.refund": "CaseRefund|null",
    "InvestigationStep.recordIds": "list[string]",
    "InvestigationStep.isError": "boolean",
    "InvestigationHypothesis.cause": "string",
    "InvestigationHypothesis.status": "HypothesisStatus",
    "InvestigationHypothesis.statement": "BilingualText",
    "InvestigationHypothesis.evidenceFor": "list[string]",
    "InvestigationHypothesis.evidenceAgainst": "list[string]",
    "InvestigationReference.reference": "string",
    "InvestigationReference.recordId": "null|string",
    "InvestigationReference.table": "null|string",
    "InvestigationReference.field": "null|string",
    "InvestigationReference.valueType": "null|string",
    "InvestigationReference.labels": "list[string]",
    "InvestigationReference.isDerived": "boolean",
    "InvestigationReference.subjectIds": "list[string]",
    "InvestigationReference.isNamedByField": "boolean",
}


# --- AC-203 ----------------------------------------------------------------------------------


def test_ac203_the_committed_openapi_file_equals_the_generated_document() -> None:
    assert SPEC.read_text(encoding="utf-8") == rendered()


def test_ac203_the_committed_schema_types_equal_what_the_generator_writes(tmp_path: Path) -> None:
    tool = FRONTEND / "node_modules" / ".bin" / "openapi-typescript"
    if not tool.is_file() or shutil.which("node") is None:
        pytest.skip("the front end's dependencies are not installed")
    out = tmp_path / "schema.ts"
    done = subprocess.run(  # noqa: S603 - the repository's own generator, no network
        [str(tool), str(SPEC), "-o", str(out)],
        cwd=FRONTEND,
        capture_output=True,
        text=True,
        check=False,
        timeout=120,
    )
    assert done.returncode == 0, done.stderr[-500:]
    committed = (FRONTEND / "src" / "api" / "schema.ts").read_text(encoding="utf-8")
    assert out.read_text(encoding="utf-8") == committed


def test_ac203_the_agreement_gains_two_values_and_the_rest_of_the_enums_are_kept() -> None:
    now = enums_now()
    assert now["Agreement"] == {"AGREE", "DISAGREE", "NOT_COMPARED", "PARTIAL", "NO_OPINION"}
    assert now["RuleOutcome"] == {"PASSED", "FIRED", "NOT_APPLICABLE", "NOT_RUN"}
    assert now["HypothesisStatus"] == {"SUPPORTED", "REJECTED", "UNRESOLVED"}
    for name, text in ENUMS.items():
        if name not in ("ErrorCode", "RecipientKind"):  # the values other changes removed
            assert set(text.split(",")) <= now[name], name


def test_ac203_the_four_named_schemas_are_new() -> None:
    old = {line.split(".", 1)[0] for line in baseline_fields()} | set(ENUMS)
    assert NEW_SCHEMAS & old == set()
    assert set(schemas()) >= NEW_SCHEMAS


def test_ac203_the_only_new_fields_are_the_named_ones_and_none_is_required() -> None:
    now, before = fields_now(), baseline_fields()
    mine = {
        "CheckResult",
        "InvestigationResult",
        "Investigation",
        "InvestigationStep",
        "InvestigationRef",
        "InvestigationHypothesis",
        "InvestigationReference",
    }
    added = {k: v for k, v in now.items() if k not in before and k.split(".", 1)[0] in mine}
    value = added.get("InvestigationReference.value", "")
    assert added == NEW_FIELDS | {"InvestigationReference.value": value}
    assert set(value.split("|")) == {
        "integer",
        "string",
        "boolean",
        "null",
    }
    for name in ("CheckResult", "InvestigationResult", "Investigation", "InvestigationStep"):
        for field in schemas()[name].get("required", []):
            assert f"{name}.{field}" in before, f"{name}.{field} is a new required field"


def test_ac203_no_field_that_stays_changes_its_type() -> None:
    now = fields_now()
    changed = {k: (v, now[k]) for k, v in baseline_fields().items() if k in now and now[k] != v}
    assert changed == CHANGED_FIELD_TYPES, "a field changed its type, other than the one listed"


def test_ac203_the_investigation_route_documents_401_403_404_422_and_no_501() -> None:
    responses = contract()["paths"][ROUTE]["get"]["responses"]
    assert set(responses) == {"200", "401", "403", "404", "422"}
    for status in ("401", "403", "404"):
        schema = responses[status]["content"]["application/json"]["schema"]
        assert str(schema["$ref"]).endswith("/ErrorResponse")


def test_ac203_the_document_has_the_same_paths_as_before() -> None:
    document = json.loads(SPEC.read_text(encoding="utf-8"))
    # the period revenue, the holders, the three paths of F06 and the five steps of a case after
    # approval (F20) are the ones added since
    assert len(document["paths"]) == 32
    assert ROUTE in document["paths"]


# --- AC-204 ----------------------------------------------------------------------------------


def stored_for_two_merchants(app: FastAPI, db: Path) -> None:
    run_id = run_id_of(app)
    store_cases(db, MINI_C, live_case(run_id, "ORD-0043", "inv-merchantc0001"))
    store_cases(db, MINI_A, live_case(run_id, "ORD-0008", "inv-merchanta0001"))


def test_ac204_one_merchants_answers_name_nothing_of_the_other(
    mini_app: FastAPI, mini_db: Path
) -> None:
    stored_for_two_merchants(mini_app, mini_db)
    texts = {}
    for merchant, order, investigation in (
        (MINI_C, "ORD-0043", "inv-merchantc0001"),
        (MINI_A, "ORD-0008", "inv-merchanta0001"),
    ):
        owner = client_of(mini_app, "MERCHANT_OWNER", merchant)
        by_id = owner.get(f"/api/merchants/{merchant}/investigations/{investigation}")
        detail = owner.get(f"/api/merchants/{merchant}/orders/{order}")
        assert by_id.status_code == 200 and detail.status_code == 200
        assert detail.json()["latestInvestigation"]["investigationId"] == investigation
        texts[merchant] = by_id.text + detail.text
    for own, other, other_order, other_investigation in (
        (MINI_C, MINI_A, "ORD-0008", "inv-merchanta0001"),
        (MINI_A, MINI_C, "ORD-0043", "inv-merchantc0001"),
    ):
        assert other not in texts[own]
        assert other_order not in texts[own]
        assert other_investigation not in texts[own]
    assert MINI_B not in texts[MINI_C] + texts[MINI_A]


def test_ac204_the_answers_carry_no_personal_field_and_no_personal_value(
    mini_app: FastAPI, mini_db: Path
) -> None:
    stored_for_two_merchants(mini_app, mini_db)
    forbidden = sensitive_values(MINI_ROOT)
    assert len(forbidden) >= 6
    blob = ""
    for merchant, order, investigation in (
        (MINI_C, "ORD-0043", "inv-merchantc0001"),
        (MINI_A, "ORD-0008", "inv-merchanta0001"),
    ):
        owner = client_of(mini_app, "MERCHANT_OWNER", merchant)
        for url in (
            f"/api/merchants/{merchant}/investigations/{investigation}",
            f"/api/merchants/{merchant}/orders/{order}",
        ):
            response = owner.get(url)
            assert response.status_code == 200
            assert personal_keys_of(response.json()) == set()
            blob += response.text
    assert sorted(v for v in forbidden if v in blob) == []


def test_ac204_another_merchants_run_is_not_reachable_by_its_id(
    mini_app: FastAPI, mini_db: Path
) -> None:
    stored_for_two_merchants(mini_app, mini_db)
    owner = client_of(mini_app, "MERCHANT_OWNER", MINI_C)
    response = owner.get(f"/api/merchants/{MINI_C}/investigations/inv-merchanta0001")
    assert response.status_code == 404
    other = client_of(mini_app, "MERCHANT_OWNER", MINI_A)
    response = other.get(f"/api/merchants/{MINI_C}/investigations/inv-merchantc0001")
    assert response.status_code == 403
