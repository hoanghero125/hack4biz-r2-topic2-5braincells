"""AC-8 and AC-2 (route table): the OpenAPI file is generated and checked for drift."""

import json
from pathlib import Path
from typing import Any

import pytest

from mra.api.app import TITLE, VERSION, create_app

ROOT = Path(__file__).resolve().parents[3]
SPEC = ROOT / "docs" / "api" / "openapi.json"

# method, path, success status, response model (design 8.2 with the two changes of AC-2)
ROUTES = [
    ("get", "/api/meta", "200", "Meta"),
    ("get", "/api/demo-users", "200", "DemoUserList"),
    ("get", "/api/session", "200", "SessionUser"),
    ("post", "/api/session", "200", "SessionUser"),
    ("delete", "/api/session", "204", None),
    ("get", "/api/merchants", "200", "MerchantList"),
    ("get", "/api/merchants/{merchantId}/overview", "200", "MerchantOverview"),
    ("get", "/api/merchants/{merchantId}/orders", "200", "OrderSummaryPage"),
    ("get", "/api/merchants/{merchantId}/orders/{orderId}", "200", "OrderDetail"),
    ("get", "/api/merchants/{merchantId}/findings", "200", "FindingPage"),
    # no investigation start: the command `mra agent run` starts them, so there is no route
    ("get", "/api/merchants/{merchantId}/investigations/{investigationId}", "200", "Investigation"),
    (
        "post",
        "/api/merchants/{merchantId}/findings/{findingId}/determinations",
        "201",
        "DeterminationResult",
    ),
    ("get", "/api/merchants/{merchantId}/proposals", "200", "ProposalPage"),
    ("get", "/api/merchants/{merchantId}/proposals/{proposalId}", "200", "Proposal"),
    (
        "post",
        "/api/merchants/{merchantId}/proposals/{proposalId}/approvals",
        "201",
        "ApprovalResult",
    ),
    ("post", "/api/merchants/{merchantId}/proposals/{proposalId}/export", "200", "ExportPack"),
    # following a case until it is closed (feature list F20)
    ("post", "/api/merchants/{merchantId}/proposals/{proposalId}/sent", "200", "Proposal"),
    ("post", "/api/merchants/{merchantId}/proposals/{proposalId}/replies", "200", "Proposal"),
    ("post", "/api/merchants/{merchantId}/proposals/{proposalId}/legs", "200", "Proposal"),
    ("post", "/api/merchants/{merchantId}/proposals/{proposalId}/close", "200", "Proposal"),
    ("post", "/api/merchants/{merchantId}/proposals/{proposalId}/resubmit", "201", "Proposal"),
    ("get", "/api/merchants/{merchantId}/measures", "200", "MeasureSheet"),
    ("get", "/api/merchants/{merchantId}/unmatched-credits", "200", "UnmatchedCreditPage"),
    (
        "post",
        "/api/merchants/{merchantId}/unmatched-credits/{statementLineId}/decision",
        "201",
        "UnmatchedCredit",
    ),
    (
        "delete",
        "/api/merchants/{merchantId}/unmatched-credits/{statementLineId}/decision",
        "200",
        "UnmatchedCredit",
    ),
    ("get", "/api/merchants/{merchantId}/books-without-credit", "200", "BookedWithoutCreditList"),
    ("get", "/api/merchants/{merchantId}/receivables/holders", "200", "ReceivableHolders"),
    ("get", "/api/merchants/{merchantId}/period-revenue", "200", "PeriodRevenue"),
    ("get", "/api/merchants/{merchantId}/recommendation", "200", "Recommendation"),
    ("post", "/api/merchants/{merchantId}/recommendation/regenerate", "200", "Recommendation"),
    ("get", "/api/merchants/{merchantId}/consents", "200", "ConsentList"),
    ("post", "/api/merchants/{merchantId}/consents", "201", "Consent"),
    ("get", "/api/merchants/{merchantId}/audit-events", "200", "AuditEventPage"),
    ("get", "/api/bank/merchants/{merchantId}/summary", "200", "BankMerchantSummary"),
    ("get", "/api/reference/root-causes", "200", "RootCauseList"),
    ("get", "/api/reference/rules", "200", "RuleParameterList"),
]


def rendered() -> str:
    return json.dumps(create_app(None).openapi(), indent=2, ensure_ascii=False) + "\n"


def spec() -> dict[str, Any]:
    document: dict[str, Any] = create_app(None).openapi()
    return document


# --- AC-8 -------------------------------------------------------------------------------------


def test_ac8_the_openapi_file_exists() -> None:
    assert SPEC.is_file(), "docs/api/openapi.json is missing: run npm run gen:api"


def test_ac8_the_committed_file_equals_what_the_code_generates() -> None:
    assert SPEC.is_file(), "docs/api/openapi.json is missing: run npm run gen:api"
    assert SPEC.read_text(encoding="utf-8") == rendered()


def test_ac8_the_document_is_the_same_each_time_and_carries_no_date_or_path() -> None:
    assert rendered() == rendered()
    info = spec()["info"]
    assert info["title"] == TITLE
    assert info["version"] == VERSION
    assert str(ROOT) not in rendered()


# --- AC-2: the route table -------------------------------------------------------------------


def test_ac2_the_document_has_exactly_the_documented_paths_and_methods() -> None:
    paths = spec()["paths"]
    found = {(method, path) for path, ops in paths.items() for method in ops}
    assert found == {(method, path) for method, path, _, _ in ROUTES}


@pytest.mark.parametrize(("method", "path", "status", "model"), ROUTES)
def test_ac2_each_route_documents_its_status_and_response_model(
    method: str, path: str, status: str, model: str | None
) -> None:
    operation = spec()["paths"][path][method]
    assert status in operation["responses"]
    if model is None:
        assert "content" not in operation["responses"][status]
        return
    schema = operation["responses"][status]["content"]["application/json"]["schema"]
    assert schema["$ref"].rsplit("/", 1)[-1] == model


@pytest.mark.parametrize(("method", "path", "status", "model"), ROUTES)
def test_ac4_each_route_documents_the_error_shape(
    method: str, path: str, status: str, model: str | None
) -> None:
    del status, model
    responses = spec()["paths"][path][method]["responses"]
    error_statuses = [s for s in responses if s.isdigit() and int(s) >= 400 and s != "422"]
    if path in ("/api/meta", "/api/demo-users") or (method, path) == ("delete", "/api/session"):
        return
    assert error_statuses, "no documented error status"
    for error_status in error_statuses:
        schema = responses[error_status]["content"]["application/json"]["schema"]
        assert schema["$ref"].endswith("/ErrorResponse")


def test_ac8_every_422_of_the_contract_has_the_shared_error_shape() -> None:
    schemas = {
        (method, path): operation["responses"]["422"]["content"]["application/json"]["schema"]
        for path, methods in spec()["paths"].items()
        for method, operation in methods.items()
        if "422" in operation["responses"]
    }
    assert schemas
    wrong = [at for at, schema in schemas.items() if "HTTPValidationError" in str(schema)]
    assert wrong == []
