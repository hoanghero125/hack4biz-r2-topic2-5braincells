"""Dependencies: application state, the signed-in user, merchant access, paging."""

import threading
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from pathlib import Path as FilePath
from typing import Annotated

from fastapi import Depends, Path, Query, Request
from fastapi.security import APIKeyCookie

from mra.api import session
from mra.api.engine import EngineMerchant, build_engine_merchant, merchant_ref
from mra.api.errors import ApiError, ErrorCode, not_available
from mra.api.sample_data import SAMPLE_MERCHANTS, SampleMerchant
from mra.api.schemas import DataSource, DemoUser, MerchantRef, SortOrder, UserRole
from mra.core.loader import Dataset, DatasetError
from mra.core.params import DEFAULT_PARAMS
from mra.core.pipeline import run_identity
from mra.core.records import MerchantId
from mra.workflow import (
    Actor,
    ActorKind,
    Consent,
    ConsentPurpose,
    ConsentStatus,
    Role,
    WorkflowStore,
)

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
    db_path: FilePath | None = None
    merchants: dict[str, EngineMerchant] = field(default_factory=dict)
    lock: threading.Lock = field(default_factory=threading.Lock)

    def user(self, user_id: str) -> DemoUser | None:
        return next((u for u in self.users if u.user_id == user_id), None)


def actor_of(user: DemoUser) -> Actor:
    """The workflow store's actor for a signed-in user."""
    return Actor(
        kind=ActorKind.USER,
        actor_id=user.user_id,
        display_name=user.display_name,
        role=Role(user.role.value),
        merchant_id=user.merchant_id,
    )


@dataclass(frozen=True, slots=True)
class MerchantContext:
    """The checked answer of `get_merchant`: who acts, for which merchant, on what content.

    `sample` is set in SAMPLE mode and `engine` in ENGINE mode.
    """

    merchant_id: str
    user: DemoUser
    actor: Actor
    sample: SampleMerchant | None
    engine: EngineMerchant | None
    db_path: FilePath | None
    consent: Consent | None = None  # the bank route's granted record, ENGINE mode
    approvers: frozenset[str] = frozenset()  # the merchant's users, who may all decide a proposal

    def sample_or_not_available(self) -> SampleMerchant:
        """The sample content; in ENGINE mode the route has nothing real to answer: 501."""
        if self.sample is None:
            raise not_available()
        return self.sample

    def has_database(self) -> bool:
        """Whether the workflow database exists yet. Without it nothing is stored, so a read by id
        has nothing to find and need not create the file."""
        return self.db_path is not None and self.db_path.is_file()

    @contextmanager
    def store(self) -> Iterator[WorkflowStore]:
        """The merchant's workflow store, opened in the calling thread for one request.

        A store holds one SQLite connection bound to the thread that made it, so a route opens
        its own and closes it when the block ends.
        """
        assert self.db_path is not None, "SAMPLE mode has no workflow database"
        with WorkflowStore(self.db_path) as opened:
            yield opened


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


def _engine_merchant(merchant_id: str, state: ApiState) -> EngineMerchant | None:
    """The merchant's run, computed once per process; None when the package has no such merchant."""
    assert state.dataset is not None
    with state.lock:
        found = state.merchants.get(merchant_id)
        if found is None:
            try:
                scope = state.dataset.scope(MerchantId(merchant_id))
            except DatasetError:
                return None
            run_id = run_identity(state.dataset.manifest_digest, DEFAULT_PARAMS)
            found = state.merchants[merchant_id] = build_engine_merchant(scope, run_id)
        return found


def _context(merchant_id: str, user: DemoUser, state: ApiState) -> MerchantContext | None:
    """The only place a merchant id becomes data; None when the merchant is unknown."""
    actor = actor_of(user)
    if state.dataset is None:
        sample = SAMPLE_MERCHANTS.get(merchant_id)
        if sample is None:
            return None
        return MerchantContext(merchant_id, user, actor, sample, None, None)
    engine = _engine_merchant(merchant_id, state)
    if engine is None:
        return None
    approvers = frozenset(u.user_id for u in state.users if u.merchant_id == merchant_id)
    return MerchantContext(
        merchant_id, user, actor, None, engine, state.db_path, approvers=approvers
    )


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


def _require_grant(merchant_id: str, db_path: FilePath) -> Consent:
    """The latest bank-advisory consent record when it is a grant, else 403 CONSENT_REQUIRED.
    Without a database file there is no consent, and the read creates no file."""
    consent = None
    if db_path.is_file():
        with WorkflowStore(db_path) as store:
            consent = store.consent_status(merchant_id, ConsentPurpose.BANK_ADVISORY)
    if consent is None or consent.status is not ConsentStatus.GRANTED:
        raise ApiError(403, ErrorCode.CONSENT_REQUIRED, "The merchant has not shared its figures.")
    return consent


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
        assert state.db_path is not None
        _require_grant(merchant_id, state.db_path)  # before anything is built for a refusal
        engine = _engine_merchant(merchant_id, state)
        assert engine is not None  # the scope above exists
        # The grant is read again after the run is built; that read is the one the route answers
        # with, so the figures and the consent they show come from the same record.
        consent = _require_grant(merchant_id, state.db_path)
        return MerchantContext(
            merchant_id, user, actor_of(user), None, engine, state.db_path, consent
        )
    context = _context(merchant_id, user, state)
    if context is None or context.sample is None:
        raise ApiError(404, ErrorCode.NOT_FOUND, "Not found.")
    if not context.sample.has_bank_consent:
        raise ApiError(403, ErrorCode.CONSENT_REQUIRED, "The merchant has not shared its figures.")
    return context


BankMerchantDep = Annotated[MerchantContext, Depends(get_bank_merchant)]


def get_visible_merchants(user: UserDep, state: StateDep) -> list[MerchantRef]:
    """A merchant user's own merchant; for bank staff, the merchants that have shared."""
    if state.dataset is not None:
        return _engine_visible(user, state.dataset, state)
    if user.role == UserRole.BANK_STAFF:
        return [m.ref for m in SAMPLE_MERCHANTS.values() if m.has_bank_consent]
    context = _context(str(user.merchant_id), user, state)
    return [] if context is None or context.sample is None else [context.sample.ref]


def _engine_visible(user: DemoUser, dataset: Dataset, state: ApiState) -> list[MerchantRef]:
    """A merchant user's own merchant, or the merchants whose latest advisory consent is a grant
    for bank staff, each with `sharedWithBank` as the store says. The one loop over merchant ids
    with the data set lives here, in the checking point."""
    assert state.db_path is not None
    if user.role == UserRole.BANK_STAFF:
        ids = dataset.merchant_ids()
    else:
        ids = (MerchantId(str(user.merchant_id)),)
    refs: list[MerchantRef] = []
    with WorkflowStore(state.db_path) as store:
        for merchant_id in ids:
            try:
                ref = merchant_ref(dataset.scope(merchant_id))
            except DatasetError:
                continue
            shared = store.has_active_consent(merchant_id, ConsentPurpose.BANK_ADVISORY)
            if user.role == UserRole.BANK_STAFF and not shared:
                continue
            refs.append(ref.model_copy(update={"shared_with_bank": shared}))
    return refs


VisibleMerchantsDep = Annotated[list[MerchantRef], Depends(get_visible_merchants)]


def page_params(
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(alias="pageSize", ge=1, le=100)] = 25,
    sort_order: Annotated[SortOrder, Query(alias="sortOrder")] = SortOrder.ASC,
) -> PageParams:
    """Paging shared by every paginated list; `sortBy` is declared per route."""
    return PageParams(page=page, page_size=page_size, sort_order=sort_order)


PageDep = Annotated[PageParams, Depends(page_params)]
