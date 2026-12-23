"""The one error shape: `{"error": {"code", "message", "details"}}`."""

import logging
from enum import StrEnum
from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import JsonValue
from starlette.exceptions import HTTPException as StarletteHTTPException

from mra.api.schemas import ApiModel
from mra.workflow import (
    AlreadyDecided,
    BooksNeedSecondPerson,
    DeterminationRequired,
    InvalidState,
    NotFound,
    RoleNotAllowed,
    SecondApproverMustDiffer,
    StaleFinding,
    WorkflowError,
)

log = logging.getLogger(__name__)


class ErrorCode(StrEnum):
    NOT_SIGNED_IN = "NOT_SIGNED_IN"
    FORBIDDEN_MERCHANT = "FORBIDDEN_MERCHANT"
    CONSENT_REQUIRED = "CONSENT_REQUIRED"
    ROLE_NOT_ALLOWED = "ROLE_NOT_ALLOWED"
    NOT_FOUND = "NOT_FOUND"
    METHOD_NOT_ALLOWED = "METHOD_NOT_ALLOWED"
    INVALID_STATE = "INVALID_STATE"
    SECOND_APPROVER_MUST_DIFFER = "SECOND_APPROVER_MUST_DIFFER"
    ALREADY_DECIDED = "ALREADY_DECIDED"
    BOOKS_NEED_SECOND_PERSON = "BOOKS_NEED_SECOND_PERSON"
    STALE_FINDING = "STALE_FINDING"
    DETERMINATION_REQUIRED = "DETERMINATION_REQUIRED"
    VALIDATION_ERROR = "VALIDATION_ERROR"
    INTERNAL = "INTERNAL"
    NOT_AVAILABLE_YET = "NOT_AVAILABLE_YET"


class ErrorBody(ApiModel):
    code: ErrorCode
    message: str
    details: JsonValue | None


class ErrorResponse(ApiModel):
    error: ErrorBody


class ValidationDetail(ApiModel):
    """One entry of `details` for a VALIDATION_ERROR; the submitted value is not echoed."""

    field: str
    message: str


class ValidationErrorBody(ApiModel):
    code: ErrorCode
    message: str
    details: list[ValidationDetail]


class ValidationErrorResponse(ApiModel):
    """The error answer of a request that is not valid."""

    error: ValidationErrorBody


class ApiError(Exception):
    """Raised by dependencies and routes; a handler turns it into an `ErrorResponse`."""

    def __init__(
        self, status_code: int, code: ErrorCode, message: str, details: JsonValue | None = None
    ) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.code = code
        self.message = message
        self.details = details


def not_found() -> ApiError:
    return ApiError(404, ErrorCode.NOT_FOUND, "Not found.")


def invalid_field(field: str, message: str) -> ApiError:
    """A value that is well formed but does not apply; the value itself is never echoed."""
    return ApiError(
        422,
        ErrorCode.VALIDATION_ERROR,
        "The request is not valid.",
        [{"field": field, "message": message}],
    )


def not_available() -> ApiError:
    """The version does not compute this from the merchant's data (or store this write) yet."""
    return ApiError(
        501,
        ErrorCode.NOT_AVAILABLE_YET,
        "This version does not compute this from the merchant's data yet.",
    )


def error_responses(*statuses: int) -> dict[int | str, dict[str, Any]]:
    """The `responses=` entry of a route: each listed status answers with `ErrorResponse`."""
    return {
        status: {"model": ValidationErrorResponse if status == 422 else ErrorResponse}
        for status in statuses
    }


def _invalid(details: list[ValidationDetail]) -> JSONResponse:
    body = ValidationErrorResponse(
        error=ValidationErrorBody(
            code=ErrorCode.VALIDATION_ERROR, message="The request is not valid.", details=details
        )
    )
    return JSONResponse(status_code=422, content=body.model_dump(mode="json", by_alias=True))


def _body(code: ErrorCode, message: str, details: JsonValue | None = None) -> dict[str, Any]:
    return ErrorResponse(error=ErrorBody(code=code, message=message, details=details)).model_dump(
        mode="json", by_alias=True
    )


# What the store refuses, as the API answers it: one fixed sentence per error, never the store's
# own text, which can name fields and internal states.
_STORE_ERRORS: dict[type[WorkflowError], tuple[int, ErrorCode, str]] = {
    NotFound: (404, ErrorCode.NOT_FOUND, "Not found."),
    RoleNotAllowed: (403, ErrorCode.ROLE_NOT_ALLOWED, "Your role does not allow this action."),
    InvalidState: (409, ErrorCode.INVALID_STATE, "The request does not fit the current state."),
    SecondApproverMustDiffer: (
        409,
        ErrorCode.SECOND_APPROVER_MUST_DIFFER,
        "The second approval must come from someone else.",
    ),
    BooksNeedSecondPerson: (
        409,
        ErrorCode.BOOKS_NEED_SECOND_PERSON,
        "A correction of the books needs a second person.",
    ),
    AlreadyDecided: (409, ErrorCode.ALREADY_DECIDED, "This has already been decided."),
    DeterminationRequired: (
        409,
        ErrorCode.DETERMINATION_REQUIRED,
        "A determination must be recorded first.",
    ),
    StaleFinding: (
        409,
        ErrorCode.STALE_FINDING,
        "The finding changed after the proposal was made.",
    ),
}


def _field(error: Any) -> str:
    """The input's name without its place (body, query) and never the submitted value."""
    loc = [str(part) for part in error["loc"][1:]]
    if error["type"] == "extra_forbidden":
        loc = loc[:-1]
    if error["type"] == "json_invalid" or not loc:
        return str(error["loc"][0]) if error["loc"] else "request"
    return ".".join(loc)


def install_handlers(application: FastAPI) -> None:
    """Every failure answers with the one error shape."""

    async def api_error(request: Request, exc: Exception) -> JSONResponse:
        assert isinstance(exc, ApiError)
        return JSONResponse(
            status_code=exc.status_code, content=_body(exc.code, exc.message, exc.details)
        )

    async def validation(request: Request, exc: Exception) -> JSONResponse:
        assert isinstance(exc, RequestValidationError)
        return _invalid(
            [ValidationDetail(field=_field(e), message=str(e["msg"])) for e in exc.errors()]
        )

    async def http_error(request: Request, exc: Exception) -> JSONResponse:
        assert isinstance(exc, StarletteHTTPException)
        if exc.status_code == 404:
            return JSONResponse(status_code=404, content=_body(ErrorCode.NOT_FOUND, "Not found."))
        if exc.status_code == 405:
            return JSONResponse(
                status_code=405,
                content=_body(ErrorCode.METHOD_NOT_ALLOWED, "Method not allowed."),
                headers=dict(exc.headers or {}),
            )
        if exc.status_code < 500:
            return _invalid(
                [ValidationDetail(field="body", message="The request could not be read.")]
            )
        return await internal(request, exc)

    async def internal(request: Request, exc: Exception) -> JSONResponse:
        log.error("unhandled error on %s %s", request.method, request.url.path, exc_info=exc)
        return JSONResponse(
            status_code=500, content=_body(ErrorCode.INTERNAL, "Something went wrong.")
        )

    async def workflow_error(request: Request, exc: Exception) -> JSONResponse:
        assert isinstance(exc, WorkflowError)
        mapped = _STORE_ERRORS.get(type(exc))
        if mapped is None:
            return await internal(request, exc)
        status, code, message = mapped
        return JSONResponse(status_code=status, content=_body(code, message))

    application.add_exception_handler(ApiError, api_error)
    application.add_exception_handler(WorkflowError, workflow_error)
    application.add_exception_handler(RequestValidationError, validation)
    application.add_exception_handler(StarletteHTTPException, http_error)
    application.add_exception_handler(Exception, internal)
