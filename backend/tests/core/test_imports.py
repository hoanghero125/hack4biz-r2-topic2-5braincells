import importlib

import pytest

MODULES = [
    "mra",
    "mra.cli",
    "mra.core",
    "mra.core.records",
    "mra.core.loader",
    "mra.core.scope",
    "mra.core.calendar",
    "mra.core.money",
    "mra.core.params",
    "mra.core.forecast",
    "mra.core.match",
]


@pytest.mark.parametrize("name", MODULES)
def test_module_imports(name: str) -> None:
    importlib.import_module(name)
