"""Meta, demo users and the session."""

from fastapi import APIRouter, Response

from mra.api import session
from mra.api.deps import SESSION_COOKIE, StateDep, UserDep
from mra.api.errors import ApiError, ErrorCode, error_responses
from mra.api.schemas import (
    Availability,
    DataSource,
    DemoUserList,
    Meta,
    PartStatus,
    SessionRequest,
    SessionUser,
)
from mra.core import pipeline
from mra.core.params import DEFAULT_PARAMS
from mra.workflow.db import holds_model_investigation

router = APIRouter(prefix="/api", tags=["session"])

RULES_VERSION = "1"

# What the engine's parts answer from. A part moves to REAL when its reads answer from the run
# or the store; until then every route of the part answers 501 NOT_AVAILABLE_YET.
_ENGINE_REAL = frozenset(
    {
        "orders",
        "findings",
        "proposals",
        "consents",
        "audit_events",
        "root_causes",
        "investigations",
        "overview",
        "measures",
        "recommendation",
        "bank_summary",
    }
)


def availability(source: DataSource) -> Availability:
    """Which parts are real, sample or not computed, and whether a write is stored."""
    if source == DataSource.SAMPLE:
        return Availability.model_validate(
            {**{part: PartStatus.SAMPLE for part in _PARTS}, "writes_stored": False}
        )
    parts = {
        part: PartStatus.REAL if part in _ENGINE_REAL else PartStatus.NOT_AVAILABLE
        for part in _PARTS
    }
    return Availability.model_validate({**parts, "writes_stored": True})


_PARTS = (
    "orders",
    "findings",
    "proposals",
    "consents",
    "audit_events",
    "overview",
    "measures",
    "recommendation",
    "investigations",
    "bank_summary",
    "root_causes",
)


@router.get("/meta", response_model=Meta)
def get_meta(state: StateDep) -> Meta:
    run_id = (
        "sample"
        if state.dataset is None
        else pipeline.run_identity(state.dataset.manifest_digest, DEFAULT_PARAMS)
    )
    return Meta(
        availability=availability(state.source),
        data_source=state.source,
        ai_available=state.dataset is not None and holds_model_investigation(state.db_path, run_id),
        model=None,
        prompt_version="none",
        rules_version=RULES_VERSION if state.dataset is None else pipeline.RULES_VERSION,
        run_id=run_id,
        cutoff_date=DEFAULT_PARAMS.cutoff_date.value,
        data_checksum=None if state.dataset is None else state.dataset.manifest_digest,
        commit=None,
    )


@router.get("/demo-users", response_model=DemoUserList)
def list_demo_users(state: StateDep) -> DemoUserList:
    return DemoUserList(data=list(state.users))


@router.get("/session", response_model=SessionUser, responses=error_responses(401))
def get_session(user: UserDep) -> SessionUser:
    return SessionUser.model_validate(user, from_attributes=True)


@router.post(
    "/session",
    response_model=SessionUser,
    status_code=200,
    responses=error_responses(404, 422),
)
def sign_in(body: SessionRequest, response: Response, state: StateDep) -> SessionUser:
    """Signs in with a signed cookie; an unknown user id is 404 NOT_FOUND."""
    user = state.user(body.user_id)
    if user is None:
        raise ApiError(404, ErrorCode.NOT_FOUND, "Not found.")
    response.set_cookie(
        SESSION_COOKIE,
        session.sign(user.user_id, state.session_secret),
        httponly=True,
        samesite="lax",
        path="/",
    )
    return SessionUser.model_validate(user, from_attributes=True)


@router.delete("/session", status_code=204, response_class=Response)
def sign_out() -> Response:
    """Clears the cookie, signed in or not."""
    response = Response(status_code=204)
    response.delete_cookie(SESSION_COOKIE, httponly=True, samesite="lax", path="/")
    return response
