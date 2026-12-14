"""Dependencies: application state, the signed-in user, merchant access, paging."""

from dataclasses import dataclass, field
from typing import Annotated

from fastapi import Depends, Path, Query, Request
from fastapi.security import APIKeyCookie

from mra.api import session
from mra.api.engine import EngineView, build_view
from mra.api.errors import ApiError, ErrorCode
from mra.api.sample_data import ENGINE_TEMPLATE, SAMPLE_MERCHANTS, SampleMerchant
from mra.api.schemas import DataSource, DemoUser, MerchantRef, SortOrder, UserRole
from mra.core.loader import Dataset, DatasetError
from mra.core.records import MerchantId

SESSION_COOKIE = "mra_session"

MerchantIdPath = Annotated[str, Path(alias="merchantId")]
cookie_scheme = APIKeyCookie(name=SESSION_COOKIE, auto_error=False)


@dataclass(frozen=True, slots=True)
class ApiState:
    """What the app factory hands to the routes."""

    source: DataSource
    dataset: Dataset | None
    session_secret: bytes
    users: tuple[DemoUser, ...]
    views: dict[str, EngineView] = field(default_factory=dict)

    def user(self, user_id: str) -> DemoUser | None:
        return next((u for u in self.users if u.user_id == user_id), None)


@dataclass(frozen=True, slots=True)
class MerchantContext:
    """The checked answer of `get_merchant`: who acts, for which merchant, on what content.

    `view` is the engine's forecast for the merchant in ENGINE mode and None in SAMPLE mode.
    """

    merchant_id: str
    user: DemoUser
    sample: SampleMerchant
    view: EngineView | None


@dataclass(frozen=True, slots=True)
class PageParams:
    page: int
    page_size: int
    sort_order: SortOrder


def get_state(request: Request) -> ApiState:
    """The state the app factory stored on the application."""
    state: ApiState = request.app.state.api_state
    return state


StateDep = Annotated[ApiState, Depends(get_state)]


def current_user(
    state: StateDep, cookie: Annotated[str | None, Depends(cookie_scheme)]
) -> DemoUser:
    """The user of a valid signed cookie, else 401 NOT_SIGNED_IN."""
    user_id = session.verify(cookie, state.session_secret)
    user = None if user_id is None else state.user(user_id)
    if user is None:
        raise ApiError(401, ErrorCode.NOT_SIGNED_IN, "Sign in first.")
    return user


UserDep = Annotated[DemoUser, Depends(current_user)]


def _context(merchant_id: str, user: DemoUser, state: ApiState) -> MerchantContext | None:
    """The only place a merchant id becomes data; None when the merchant is unknown."""
    if state.dataset is None:
        sample = SAMPLE_MERCHANTS.get(merchant_id)
        return None if sample is None else MerchantContext(merchant_id, user, sample, None)
    view = state.views.get(merchant_id)
    if view is None:
        try:
            scope = state.dataset.scope(MerchantId(merchant_id))
        except DatasetError:
            return None
        view = state.views.setdefault(merchant_id, build_view(scope))
    return MerchantContext(merchant_id, user, ENGINE_TEMPLATE.with_merchant(merchant_id), view)


def get_merchant(merchant_id: MerchantIdPath, user: UserDep, state: StateDep) -> MerchantContext:
    """A merchant user opens their own merchant only; anyone else gets 403 FORBIDDEN_MERCHANT."""
    context = (
        None
        if user.role == UserRole.BANK_STAFF or user.merchant_id != merchant_id
        else _context(merchant_id, user, state)
    )
    if context is None:
        raise ApiError(403, ErrorCode.FORBIDDEN_MERCHANT, "This merchant is not open to you.")
    return context


MerchantDep = Annotated[MerchantContext, Depends(get_merchant)]


def get_bank_merchant(
    merchant_id: MerchantIdPath, user: UserDep, state: StateDep
) -> MerchantContext:
    """Bank staff only; 404 for an unknown merchant, 403 CONSENT_REQUIRED without consent."""
    if user.role != UserRole.BANK_STAFF:
        raise ApiError(403, ErrorCode.FORBIDDEN_MERCHANT, "Only bank staff open this route.")
    if state.dataset is not None:
        try:
            state.dataset.scope(MerchantId(merchant_id))
        except DatasetError:
            raise ApiError(404, ErrorCode.NOT_FOUND, "Not found.") from None
        raise ApiError(403, ErrorCode.CONSENT_REQUIRED, "The merchant has not shared its figures.")
    context = _context(merchant_id, user, state)
    if context is None:
        raise ApiError(404, ErrorCode.NOT_FOUND, "Not found.")
    if not context.sample.has_bank_consent:
        raise ApiError(403, ErrorCode.CONSENT_REQUIRED, "The merchant has not shared its figures.")
    return context


BankMerchantDep = Annotated[MerchantContext, Depends(get_bank_merchant)]


def get_visible_merchants(user: UserDep, state: StateDep) -> list[MerchantRef]:
    """A merchant user's own merchant; for bank staff, the merchants that have shared."""
    if user.role == UserRole.BANK_STAFF:
        shared = [] if state.dataset is not None else SAMPLE_MERCHANTS.values()
        return [m.ref for m in shared if m.has_bank_consent]
    context = _context(str(user.merchant_id), user, state)
    if context is None:
        return []
    return [context.sample.ref if context.view is None else context.view.ref]


VisibleMerchantsDep = Annotated[list[MerchantRef], Depends(get_visible_merchants)]


def page_params(
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(alias="pageSize", ge=1, le=100)] = 25,
    sort_order: Annotated[SortOrder, Query(alias="sortOrder")] = SortOrder.ASC,
) -> PageParams:
    """Paging shared by every paginated list; `sortBy` is declared per route."""
    return PageParams(page=page, page_size=page_size, sort_order=sort_order)


PageDep = Annotated[PageParams, Depends(page_params)]
