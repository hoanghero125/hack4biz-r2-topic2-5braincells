"""Meta, demo users and the session."""

from fastapi import APIRouter, Response

from mra.api import session
from mra.api.deps import SESSION_COOKIE, StateDep, UserDep
from mra.api.errors import ApiError, ErrorCode, error_responses
from mra.api.schemas import DataSource, DemoUserList, Meta, SessionRequest, SessionUser
from mra.core.params import DEFAULT_PARAMS

router = APIRouter(prefix="/api", tags=["session"])

RULES_VERSION = "1"


@router.get("/meta", response_model=Meta)
def get_meta(state: StateDep) -> Meta:
    return Meta(
        data_source=state.source,
        ai_available=False,
        model=None,
        prompt_version="none",
        rules_version=RULES_VERSION,
        run_id="engine" if state.source == DataSource.ENGINE else "sample",
        cutoff_date=DEFAULT_PARAMS.cutoff_date.value,
        data_checksum=None,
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
