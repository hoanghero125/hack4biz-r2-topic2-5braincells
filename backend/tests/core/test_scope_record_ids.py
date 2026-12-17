"""The identifiers of one merchant's loaded records are listed by the core (design 2.4): the
checker uses the list to tell a record of this merchant from anything else a model writes, so it
must hold every loaded identifier, nothing of another merchant, and nothing composed from an
identifier (a composed name is a computed block, registered by the tool that made it).

The criteria are in `ACCEPTANCE_AGENT.md` in this folder."""

import ast
import inspect
import textwrap
from collections.abc import Callable, Iterable
from itertools import combinations

import pytest

from mra.core.scope import MerchantScope, scope_record_ids
from tests.core.causes_support import mini_dataset


def mini_scopes() -> list[MerchantScope]:
    dataset = mini_dataset()
    scopes = [dataset.scope(merchant_id) for merchant_id in dataset.merchant_ids()]
    assert len(scopes) == 3
    return scopes


def cash_dates(scope: MerchantScope) -> set[str]:
    return {day.business_date.isoformat() for day in scope.cash_days}


# the identifier of each kind of loaded record of a scope
IDENTIFIERS: dict[str, Callable[[MerchantScope], Iterable[str]]] = {
    "merchant": lambda s: [s.merchant.merchant_id],
    "orders": lambda s: list(s.orders),
    "payments": lambda s: [x.payment_id for x in s.payments],
    "settlements": lambda s: list(s.settlements),
    "settlement_lines": lambda s: [x.line_id for x in s.settlement_lines],
    "bank_lines": lambda s: [x.statement_line_id for x in s.bank_lines],
    "journal": lambda s: [x.journal_id for x in s.journal],
    "shipments": lambda s: [x.shipment_id for x in s.shipments.values()],
    "refunds": lambda s: [x.refund_id for x in s.refunds],
    "contracts": lambda s: [x.contract_id for x in s.contracts],
    "cash_days": lambda s: [day.business_date.isoformat() for day in s.cash_days],
}


@pytest.mark.parametrize("kind", sorted(IDENTIFIERS))
def test_ac6_every_loaded_identifier_of_each_kind_is_in_the_set(kind: str) -> None:
    scopes = mini_scopes()
    expected = [list(IDENTIFIERS[kind](scope)) for scope in scopes]
    # the kind is present in the mini data: a missing kind would pass with nothing to check
    assert sum(len(ids) for ids in expected) > 0, kind
    for scope, ids in zip(scopes, expected, strict=True):
        assert set(ids) <= scope_record_ids(scope), kind


def test_ac6_the_result_is_a_frozen_set_of_plain_strings() -> None:
    for scope in mini_scopes():
        ids = scope_record_ids(scope)
        assert isinstance(ids, frozenset)
        assert all(type(item) is str for item in ids)


def test_ac6_the_cash_day_is_named_by_its_date_in_iso_form() -> None:
    scopes = mini_scopes()
    assert any(scope.cash_days for scope in scopes)
    for scope in scopes:
        ids = scope_record_ids(scope)
        for day in scope.cash_days:
            assert day.business_date.isoformat() in ids
            assert not {f"CASH-{day.business_date.isoformat()}"} & ids


def test_ac6_the_sets_of_the_three_merchants_share_nothing_but_cash_dates() -> None:
    scopes = mini_scopes()
    for first, second in combinations(scopes, 2):
        shared = scope_record_ids(first) & scope_record_ids(second)
        assert shared <= cash_dates(first) & cash_dates(second)


def test_ac6_no_identifier_of_another_merchant_is_in_a_merchants_set() -> None:
    scopes = mini_scopes()
    for scope in scopes:
        ids = scope_record_ids(scope)
        for other in scopes:
            if other is scope:
                continue
            foreign = {
                item
                for kind in IDENTIFIERS
                if kind != "cash_days"
                for item in IDENTIFIERS[kind](other)
            }
            assert not foreign & ids


def test_ac6_nothing_is_composed_from_an_identifier() -> None:
    for scope in mini_scopes():
        ids = scope_record_ids(scope)
        composed: set[str] = set()
        for order_id in scope.orders:
            composed |= {
                f"calc.{order_id}",
                f"comparisons.{order_id}",
                f"fees.{order_id}",
                f"receivable.{order_id}",
                f"AR-{order_id}",
                f"{order_id}:facts",
            }
        for line in scope.journal:
            composed.add(f"{line.journal_id}:{line.line_no}")
        for day in scope.cash_days:
            composed.add(f"cash_day_orders.{day.business_date.isoformat()}")
        assert composed
        assert not composed & ids


def test_ac6_the_function_builds_no_string_from_a_value() -> None:
    """No f-string, no `+`, no `%` and no `.format` or `.join` in its source (design 2.4)."""
    source = textwrap.dedent(inspect.getsource(scope_record_ids))
    function = ast.parse(source).body[0]
    assert isinstance(function, ast.FunctionDef)
    offences: list[str] = []
    for node in ast.walk(function):
        if isinstance(node, ast.JoinedStr):
            offences.append("f-string")
        elif isinstance(node, ast.BinOp | ast.AugAssign) and isinstance(node.op, ast.Add | ast.Mod):
            offences.append("string arithmetic")
        elif (
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Attribute)
            and node.func.attr in ("format", "join")
        ):
            offences.append(node.func.attr)
    assert offences == []
