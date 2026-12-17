"""AC-12: the rule parameters live in one place, each with a kind and a source."""

import dataclasses
from datetime import date

import pytest

from mra.core.params import DEFAULT_PARAMS, Kind, Param

NAMES = [
    "cutoff_date",
    "holidays",
    "grace_business_days",
    "rounding",
    "card_rail_fallback",
    "measure_min_sample_orders",
    "ageing_bucket_upper_days",
    "ageing_anchors",
    "ageing_fallback_anchor",
]


def test_ac12_cutoff_date() -> None:
    assert DEFAULT_PARAMS.cutoff_date.value == date(2026, 12, 2)


def test_ac12_holiday() -> None:
    assert DEFAULT_PARAMS.holidays.value == frozenset({date(2026, 9, 2)})


def test_ac12_grace_is_one_business_day() -> None:
    assert DEFAULT_PARAMS.grace_business_days.value == 1


def test_ac12_rounding_rule_is_half_up() -> None:
    assert "half" in str(DEFAULT_PARAMS.rounding.value).lower()


def test_ac12_card_rail_fallback_is_the_domestic_rail() -> None:
    assert "domestic" in str(DEFAULT_PARAMS.card_rail_fallback.value).lower()


@pytest.mark.parametrize("name", NAMES)
def test_ac12_each_parameter_has_a_kind_and_a_source(name: str) -> None:
    param = getattr(DEFAULT_PARAMS, name)
    assert isinstance(param, Param)
    assert isinstance(param.kind, Kind)
    assert param.source.strip() != ""


def test_ac12_no_sla_or_cutoff_hour_among_the_parameters() -> None:
    names = [f.name.lower() for f in dataclasses.fields(DEFAULT_PARAMS)]
    for name in names:
        assert "sla" not in name
        assert "hour" not in name
