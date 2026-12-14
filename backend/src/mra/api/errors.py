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

log = logging.getLogger(__name__)


class ErrorCode(StrEnum):
    NOT_SIGNED_IN = "NOT_SIGNED_IN"
    FORBIDDEN_MERCHANT = "FORBIDDEN_MERCHANT"
    CONSENT_REQUIRED = "CONSENT_REQUIRED"
    NOT_AN_APPROVER = "NOT_AN_APPROVER"
    NOT_FOUND = "NOT_FOUND"
    METHOD_NOT_ALLOWED = "METHOD_NOT_ALLOWED"
    INVALID_STATE = "INVALID_STATE"
    SECOND_APPROVER_MUST_DIFFER = "SECOND_APPROVER_MUST_DIFFER"
    ALREADY_DECIDED = "ALREADY_DECIDED"
    STALE_FINDING = "STALE_FINDING"
    DETERMINATION_REQUIRED = "DETERMINATION_REQUIRED"
    INVESTIGATION_IN_PROGRESS = "INVESTIGATION_IN_PROGRESS"
    VALIDATION_ERROR = "VALIDATION_ERROR"
    INTERNAL = "INTERNAL"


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

    application.add_exception_handler(ApiError, api_error)
    application.add_exception_handler(RequestValidationError, validation)
    application.add_exception_handler(StarletteHTTPException, http_error)
    application.add_exception_handler(Exception, internal)
