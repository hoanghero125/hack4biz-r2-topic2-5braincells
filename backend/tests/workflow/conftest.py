from collections.abc import Iterator
from pathlib import Path

import pytest

from mra.workflow import WorkflowStore
from tests.workflow.support import FixedClock


class Env:
    """A temporary database file, a fixed clock and a way to open stores on the file."""

    def __init__(self, path: Path) -> None:
        self.path = path
        self.clock = FixedClock()
        self._open: list[WorkflowStore] = []

    def store(self) -> WorkflowStore:
        opened = WorkflowStore(self.path, clock=self.clock)
        self._open.append(opened)
        return opened

    def close_all(self) -> None:
        for opened in self._open:
            opened.close()
        self._open.clear()


@pytest.fixture
def env(tmp_path: Path) -> Iterator[Env]:
    """Stores are opened inside each test, so a store that cannot open fails the test itself."""
    environment = Env(tmp_path / "workflow.sqlite3")
    yield environment
    environment.close_all()
