"""Which orders a run takes (AC-107): one order, or every exception of the merchant sorted by id.
The criteria are in `ACCEPTANCE_STORE.md` in this folder."""

import importlib
from collections.abc import Callable

import pytest

from mra.core.records import OrderId
from tests.batch.run_support import EXCEPTIONS, SOME_ORDER, merchant_run


def select(order: str | None) -> list[str]:
    module = importlib.import_module("mra.batch.run")
    chosen: Callable[..., tuple[OrderId, ...]] = module.select_orders
    return [str(o) for o in chosen(merchant_run(), None if order is None else OrderId(order))]


def test_ac107_one_order_is_that_order() -> None:
    assert select(SOME_ORDER) == [SOME_ORDER]


def test_ac107_an_order_that_is_not_an_exception_is_still_selected_when_named() -> None:
    assert not merchant_run().assessments[OrderId("ORD-0044")].is_exception
    assert select("ORD-0044") == ["ORD-0044"]


def test_ac107_an_order_that_is_not_in_the_run_raises_value_error() -> None:
    with pytest.raises(ValueError):
        select("ORD-9999")
    with pytest.raises(ValueError):
        select("ORD-0001")  # an order of another merchant


def test_ac107_with_no_order_the_exceptions_sorted_by_id() -> None:
    found = select(None)
    run = merchant_run()
    assert found == sorted(str(o) for o, a in run.assessments.items() if a.is_exception)
    assert found == sorted(EXCEPTIONS)
    assert len(found) < len(run.assessments)
