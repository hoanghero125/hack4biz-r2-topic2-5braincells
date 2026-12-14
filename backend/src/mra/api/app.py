"""The application factory."""

import os
from pathlib import Path

from fastapi import FastAPI

from mra.api import (
    routes_bank,
    routes_findings,
    routes_governance,
    routes_measures,
    routes_merchants,
    routes_orders,
    routes_proposals,
    routes_reference,
    routes_session,
)
from mra.api.deps import ApiState
from mra.api.engine import engine_users
from mra.api.errors import install_handlers
from mra.api.sample_data import SAMPLE_USERS
from mra.api.schemas import DataSource
from mra.core.loader import load_dataset
from mra.env import load_env_file

TITLE = "Merchant revenue assurance API"
VERSION = "1.0.0"
DEV_SESSION_SECRET = "development-only-secret"


def create_app(data_dir: Path | None) -> FastAPI:
    """SAMPLE data for None; ENGINE for a data package folder (an invalid one raises)."""
    secret = os.environ.get("MRA_SESSION_SECRET") or DEV_SESSION_SECRET
    dataset = None if data_dir is None else load_dataset(data_dir)
    state = ApiState(
        source=DataSource.SAMPLE if dataset is None else DataSource.ENGINE,
        dataset=dataset,
        session_secret=secret.encode("utf-8"),
        users=SAMPLE_USERS if dataset is None else engine_users(dataset),
    )
    application = FastAPI(title=TITLE, version=VERSION)
    application.state.api_state = state
    install_handlers(application)
    for module in (
        routes_session,
        routes_merchants,
        routes_orders,
        routes_findings,
        routes_proposals,
        routes_measures,
        routes_governance,
        routes_bank,
        routes_reference,
    ):
        application.include_router(module.router)
    return application


def app_from_env() -> FastAPI:
    """The application for `MRA_DATA_DIR` when it is set and not empty, else the sample."""
    load_env_file()
    data_dir = os.environ.get("MRA_DATA_DIR")
    return create_app(Path(data_dir) if data_dir else None)
