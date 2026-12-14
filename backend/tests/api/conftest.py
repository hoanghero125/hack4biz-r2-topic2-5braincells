from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from mra.api.app import create_app


@pytest.fixture
def sample_app() -> FastAPI:
    return create_app(None)


@pytest.fixture
def client(sample_app: FastAPI) -> Iterator[TestClient]:
    with TestClient(sample_app) as test_client:
        yield test_client


@pytest.fixture(scope="module")
def engine_app(data_root: Path) -> FastAPI:
    return create_app(data_root)
