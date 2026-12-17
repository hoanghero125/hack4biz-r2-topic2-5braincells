from collections.abc import Callable, Iterator
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from mra.api.app import create_app
from tests.api.route_support import MINI_ROOT, build_app


@pytest.fixture
def sample_app() -> FastAPI:
    return create_app(None)


@pytest.fixture
def client(sample_app: FastAPI) -> Iterator[TestClient]:
    with TestClient(sample_app) as test_client:
        yield test_client


@pytest.fixture(scope="module")
def engine_app(data_root: Path, tmp_path_factory: pytest.TempPathFactory) -> FastAPI:
    """The organisers' package, shared by the tests of one module; its database is made for the
    module under the scratch folder (a test never relies on the environment's path)."""
    return build_app(data_root, tmp_path_factory.mktemp("db") / "workflow.sqlite3")


@pytest.fixture
def mini_db(tmp_path: Path) -> Path:
    """The path of the workflow database a test's app uses; no file exists until the first request
    that opens the store."""
    return tmp_path / "workflow.sqlite3"


@pytest.fixture
def mini_app(mini_db: Path) -> FastAPI:
    """ENGINE mode over the mini data set with a database made for this test. Needs no data
    package, so it runs everywhere."""
    return build_app(MINI_ROOT, mini_db)


@pytest.fixture(scope="module")
def mini_app_shared(tmp_path_factory: pytest.TempPathFactory) -> FastAPI:
    """The same, shared by the tests of one module that only read (no write, no restart)."""
    return build_app(MINI_ROOT, tmp_path_factory.mktemp("db") / "workflow.sqlite3")


@pytest.fixture
def org_app_factory(data_root: Path, tmp_path: Path) -> Callable[[], FastAPI]:
    """A new ENGINE app over the organisers' package with a database of its own for this test
    (a test that writes uses this, not the shared `engine_app`); skipped without the package."""
    counter = iter(range(1000))

    def make() -> FastAPI:
        return build_app(data_root, tmp_path / f"workflow-{next(counter)}.sqlite3")

    return make
