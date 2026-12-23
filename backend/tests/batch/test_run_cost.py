"""The cost of a run in whole micro-cents (AC-106): the same price row as `cost_usd`, without a
division. The criteria are in `ACCEPTANCE_STORE.md` in this folder."""

import importlib
from decimal import Decimal

import pytest

from mra.agent.types import Usage
from mra.batch.smoke import cost_usd
from mra.core.params import DEFAULT_AGENT_PARAMS
from tests.agent.loop_support import ROUTINE_MODEL, UPPER_MODEL

USAGES = [
    Usage(10_000, 1_000, 2_000, 0),  # the first turn of a smoke run, cache written
    Usage(1_000, 2_000, 0, 8_000),  # the second turn, cache read
    Usage(11_000, 3_000, 2_000, 8_000),  # both together
    Usage(8, 0, 0, 0),  # 8 tokens at 10 cents per million: 0.8 of a micro-dollar
    Usage(0, 0, 0, 0),
    Usage(1_000_000, 1_000_000, 1_000_000, 1_000_000),
]
MODELS = [row[0] for row in DEFAULT_AGENT_PARAMS.model_prices.value]


def micro_cents(usage: Usage, model: str) -> int:
    module = importlib.import_module("mra.batch.smoke")
    value: int = module.cost_microcents(usage, model)
    return value


@pytest.mark.parametrize("model", MODELS)
@pytest.mark.parametrize("usage", USAGES)
def test_ac106_the_cost_is_an_int_and_equals_the_cost_in_dollars_times_ten_to_the_eighth(
    usage: Usage, model: str
) -> None:
    found = micro_cents(usage, model)
    assert type(found) is int
    assert Decimal(found) / Decimal(10**8) == cost_usd(usage, model)


def test_ac106_a_zero_usage_costs_nothing() -> None:
    assert micro_cents(Usage(0, 0, 0, 0), ROUTINE_MODEL) == 0


def test_ac106_the_prices_are_the_parameter_blocks_in_cents_per_million_tokens() -> None:
    # one token at c cents per million tokens costs exactly c micro-cents
    assert micro_cents(Usage(1, 0, 0, 0), UPPER_MODEL) == 400
    assert micro_cents(Usage(0, 1, 0, 0), UPPER_MODEL) == 2_000
    assert micro_cents(Usage(0, 0, 0, 1), UPPER_MODEL) == 20
    assert micro_cents(Usage(0, 0, 1, 0), UPPER_MODEL) == 400  # a cache write is priced as input


def test_ac106_a_model_without_a_price_raises_value_error() -> None:
    with pytest.raises(ValueError):
        micro_cents(Usage(1, 1, 1, 1), "no-such-model")
