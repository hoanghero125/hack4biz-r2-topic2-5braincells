import importlib

import pytest

MODULES = [
    "mra.api",
    "mra.api.app",
    "mra.api.deps",
    "mra.api.errors",
    "mra.api.sample_data",
    "mra.api.schemas",
    "mra.api.routes_session",
    "mra.api.routes_merchants",
    "mra.api.routes_orders",
    "mra.api.routes_findings",
    "mra.api.routes_proposals",
    "mra.api.routes_measures",
    "mra.api.routes_governance",
    "mra.api.routes_bank",
    "mra.api.routes_reference",
    "mra.api.routes_period_revenue",
]


@pytest.mark.parametrize("name", MODULES)
def test_module_imports(name: str) -> None:
    importlib.import_module(name)


def test_app_factory_registers_the_routes() -> None:
    from mra.api.app import create_app

    # the investigation start is not a route; the period revenue, the holders, three of F06 and
    # the five steps of a case after approval (F20) are: 32 paths
    assert len(create_app(None).openapi()["paths"]) == 32
