"""The key of an investigation (AC-102): the id `investigate` would give, computed before any
request. The criteria are in `ACCEPTANCE_STORE.md` in this folder."""

import importlib
import inspect
from collections.abc import Callable

from mra.agent.types import Tier
from mra.core.params import DEFAULT_AGENT_PARAMS, DEFAULT_PARAMS
from mra.core.records import OrderId
from tests.agent.loop_support import (
    ORDER,
    api_error,
    ok_conversation,
    run,
    scope,
)


def key_of(order: str, tier: Tier) -> str:
    module = importlib.import_module("mra.agent.investigator")
    function: Callable[..., str] = module.investigation_key
    return function(scope(), OrderId(order), tier)


def test_ac102_the_key_is_the_id_of_a_run_that_completes() -> None:
    found, _ = run(ok_conversation())
    assert found.investigation_id == key_of(ORDER, Tier.ROUTINE)


def test_ac102_the_key_is_the_id_of_a_run_the_service_refuses_with_a_rate_limit() -> None:
    found, client = run([api_error(429)])
    assert found.failure_class is not None
    assert found.investigation_id == key_of(ORDER, Tier.ROUTINE)
    assert len(client.seen) == 1


def test_ac102_the_key_is_the_id_for_an_order_outside_the_scope() -> None:
    found, client = run([], order_id="ORD-NOT-IN-THE-SCOPE")
    assert client.seen == []
    assert found.investigation_id == key_of("ORD-NOT-IN-THE-SCOPE", Tier.ROUTINE)


def test_ac102_the_key_of_the_upper_tier_is_the_id_of_its_run_and_not_the_routine_one() -> None:
    found, _ = run(ok_conversation(), tier=Tier.UPPER)
    upper = key_of(ORDER, Tier.UPPER)
    assert found.investigation_id == upper
    assert upper != key_of(ORDER, Tier.ROUTINE)


def test_ac102_the_key_differs_between_two_orders_of_the_merchant() -> None:
    assert key_of(ORDER, Tier.ROUTINE) != key_of("ORD-0002", Tier.ROUTINE)


def test_ac102_the_function_takes_no_client_and_the_parameters_by_keyword() -> None:
    module = importlib.import_module("mra.agent.investigator")
    parameters = inspect.signature(module.investigation_key).parameters
    assert list(parameters)[:3] == ["scope", "order_id", "tier"]
    assert "client" not in parameters
    for name in ("rule_params", "agent_params"):
        assert parameters[name].kind is inspect.Parameter.KEYWORD_ONLY
    assert parameters["rule_params"].default is DEFAULT_PARAMS
    assert parameters["agent_params"].default is DEFAULT_AGENT_PARAMS
