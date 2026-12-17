"""Shared helpers for the tool tests (design 4.3): the mini data set seen as scopes, what the core
says about each mini order (read from the core, never from a tool), small walks over a tool's
output and over a registry, and the scenarios edited in memory (more orders, more bank lines,
other values in one field). Nothing here asks a tool to work out an expectation."""

from __future__ import annotations

import csv
import functools
import re
from collections.abc import Collection, Iterator, Mapping
from dataclasses import replace
from datetime import date
from pathlib import Path
from types import MappingProxyType
from typing import Any, cast

from mra.agent.schema import TOKEN
from mra.agent.tools import MerchantToolbox
from mra.agent.types import FactRegistry
from mra.core.evidence import OrderEvidence
from mra.core.params import DEFAULT_PARAMS
from mra.core.records import BankLine, MerchantId, OrderId, Payment, Settlement, SettlementLine
from mra.core.scope import MerchantScope, scope_record_ids
from tests.core.causes_support import EXPECTS, mini_dataset, mini_run

IDENTIFIER_MAX = DEFAULT_PARAMS.identifier_max_length.value
MINI_ROOT = Path(__file__).resolve().parents[1] / "fixtures" / "mini"

# the tools that take one order id, and the one that takes a business date
ORDER_TOOLS = ("get_order_dossier", "compare_contract_rows", "get_journal")

BANK_WINDOW = ("2026-09-01", "2026-12-02")


def order_of(tag: str) -> OrderId:
    """The order of a named situation of the mini data set."""
    return OrderId(EXPECTS[tag].order)


def mini_scopes() -> dict[str, MerchantScope]:
    """The three mini merchants' scopes by merchant id, in id order."""
    dataset = mini_dataset()
    scopes = {str(m): dataset.scope(m) for m in sorted(dataset.merchant_ids())}
    assert len(scopes) == 3
    return scopes


def scope_holding(order_id: str) -> MerchantScope:
    for scope in mini_scopes().values():
        if OrderId(order_id) in scope.orders:
            return scope
    raise KeyError(order_id)


def evidence_of(order_id: str) -> OrderEvidence:
    """The core's own evidence of a mini order (the run of its merchant)."""
    scope = scope_holding(order_id)
    run = mini_run().merchant_runs[MerchantId(str(scope.merchant.merchant_id))]
    return run.evidence[OrderId(order_id)]


def call_with(toolbox: MerchantToolbox, name: str, arguments: dict[str, Any]) -> dict[str, Any]:
    result: Any = toolbox.call(name, arguments)  # a tool's output is read as plain JSON here
    return dict(result)


def call(toolbox: MerchantToolbox, name: str, **arguments: Any) -> dict[str, Any]:
    return call_with(toolbox, name, arguments)


def dossier_of(order_id: str, toolbox: MerchantToolbox | None = None) -> dict[str, Any]:
    box = toolbox or MerchantToolbox(scope_holding(order_id))
    return call(box, "get_order_dossier", order_id=order_id)


def is_error(result: Mapping[str, Any]) -> bool:
    return isinstance(result.get("error"), dict)


def error_code(result: Mapping[str, Any]) -> str:
    assert is_error(result), "expected a tool error"
    return str(result["error"]["code"])


# --- reading an output --------------------------------------------------------------------------


def blocks(result: Mapping[str, Any]) -> list[dict[str, Any]]:
    """Every record and every computed block of a result."""
    return [*result.get("records", ()), *result.get("computed", ())]


def block_ids(result: Mapping[str, Any]) -> list[str]:
    return [str(b["id"]) for b in blocks(result)]


def block(result: Mapping[str, Any], block_id: str) -> dict[str, Any]:
    found = [b for b in blocks(result) if b["id"] == block_id]
    assert len(found) == 1, (
        f"{len(found)} blocks named {block_id}; the result holds {block_ids(result)}"
    )
    return found[0]


def fields_of(result: Mapping[str, Any], block_id: str) -> dict[str, Any]:
    return cast(dict[str, Any], block(result, block_id)["fields"])


def foreign_ids(own: MerchantScope, other: MerchantScope) -> set[str]:
    """The identifiers of `other` that `own` does not hold. A date names no merchant (a cash day
    is named by its date), so dates are left out."""
    ids = set(scope_record_ids(other)) - set(scope_record_ids(own))
    return {i for i in ids if re.fullmatch(r"\d{4}-\d{2}-\d{2}", i) is None}


def tokens(text: str) -> set[str]:
    """The pieces of a string that could be an identifier or a reference."""
    return set(re.findall(r"[A-Za-z0-9_-]+", text))


def walk(value: object) -> Iterator[object]:
    """Every nested value, keys included."""
    yield value
    if isinstance(value, Mapping):
        for key, item in value.items():
            yield from walk(key)
            yield from walk(item)
    elif isinstance(value, (list, tuple, set, frozenset)):
        for item in value:
            yield from walk(item)


def strings_of(value: object) -> list[str]:
    return [item for item in walk(value) if isinstance(item, str)]


def registry_strings(registry: FactRegistry) -> list[str]:
    """Every string a registry holds: record ids, tables, sources, field names, values, labels."""
    out: list[str] = []
    for record in registry.records():
        out += [record.record_id, record.table, *record.sources]
    for entry in registry.fields():
        out += [entry.record_id, entry.field, *entry.labels]
        if isinstance(entry.value, str):
            out.append(entry.value)
    return out


def registered(registry: FactRegistry, reference: str) -> Any:
    """The registered value of `record.field`, or None when it is not registered."""
    resolved = registry.resolve(reference)
    if resolved is None or resolved.field is None:
        return None
    return resolved.field.value


def labels_registered(registry: FactRegistry, reference: str) -> tuple[str, ...] | None:
    resolved = registry.resolve(reference)
    if resolved is None or resolved.field is None:
        return None
    return tuple(resolved.field.labels)


def is_token(value: object) -> bool:
    return (
        isinstance(value, str) and re.fullmatch(f"{TOKEN}{{1,{IDENTIFIER_MAX}}}", value) is not None
    )


# --- scenarios edited in memory -----------------------------------------------------------------


def replace_payment(scope: MerchantScope, payment_id: str, **changes: object) -> MerchantScope:
    target = next(p for p in scope.payments if p.payment_id == payment_id)
    edited = replace(target, **changes)  # type: ignore[arg-type]
    return replace(
        scope, payments=tuple(edited if p.payment_id == payment_id else p for p in scope.payments)
    )


def replace_settlement(
    scope: MerchantScope, settlement_id: str, **changes: object
) -> MerchantScope:
    edited: dict[Any, Settlement] = dict(scope.settlements)
    key = next(k for k in edited if k == settlement_id)
    edited[key] = replace(edited[key], **changes)  # type: ignore[arg-type]
    return replace(scope, settlements=MappingProxyType(edited))


def replace_lines(
    scope: MerchantScope, line_ids: Collection[str], **changes: object
) -> MerchantScope:
    lines: tuple[SettlementLine, ...] = tuple(
        replace(line, **changes) if line.line_id in line_ids else line  # type: ignore[arg-type]
        for line in scope.settlement_lines
    )
    return replace(scope, settlement_lines=lines)


def payment_of(scope: MerchantScope, order_id: str) -> Payment:
    """The payment linked to an order by its gateway reference."""
    reference = scope.orders[OrderId(order_id)].channel_order_ref
    return next(p for p in scope.payments if p.provider_order_ref == reference)


def with_cloned_orders(
    scope: MerchantScope, order_id: str, count: int, *, payable: int | None = None, paid: bool
) -> MerchantScope:
    """The scope with `count` more orders, each a copy of `order_id`. With `paid`, each also has a
    copy of the order's payment linked to it by gateway reference (same method, status and time)."""
    base = scope.orders[OrderId(order_id)]
    template = payment_of(scope, order_id)
    orders = dict(scope.orders)
    payments = list(scope.payments)
    for i in range(count):
        new_id = OrderId(f"ORD-CLONE-{i:03d}")
        reference = f"CLONE-REF-{i:03d}"
        orders[new_id] = replace(
            base,
            order_id=new_id,
            channel_order_ref_raw=reference,
            channel_order_ref=reference,
            customer_payable_vnd=base.customer_payable_vnd if payable is None else payable,
        )
        if paid:
            payments.append(
                replace(
                    template,
                    payment_id=f"PAY-CLONE-{i:03d}",  # type: ignore[arg-type]
                    order_id=new_id,
                    provider_order_ref_raw=reference,
                    provider_order_ref=reference,
                    provider_txn_id=None,
                )
            )
    return replace(scope, orders=MappingProxyType(orders), payments=tuple(payments))


def with_cloned_bank_lines(
    scope: MerchantScope, count: int, *, amount_vnd: int, booking_date: date
) -> MerchantScope:
    """The scope with `count` more credits linked to no payout, all of one amount and one day."""
    template: BankLine = scope.bank_lines[0]
    extra = tuple(
        replace(
            template,
            statement_line_id=f"BNK-CLONE-{i:03d}",  # type: ignore[arg-type]
            booking_date=booking_date,
            value_date=booking_date,
            amount_vnd=amount_vnd,
            bank_ref=f"CLONE-BR-{i:03d}",
            end_to_end_id=None,
        )
        for i in range(count)
    )
    return replace(scope, bank_lines=(*scope.bank_lines, *extra))


# --- the personal and free-text columns of the mini files, read raw -----------------------------

PERSONAL_COLUMNS = frozenset(
    {
        "legal_name",
        "mst",
        "address",
        "bank_account_no",
        "bank_account_name",
        "contact_email",
        "account_no",
        "account_name",
        "counterparty",
        "description",
        "payer_name",
        "memo",
        "note",
        "latest_note",
        "reason_text",
        "customer_name",
        "customer_phone_masked",
        "ship_city",
        "product_name",
    }
)


def raw_values() -> tuple[dict[str, set[str]], set[str]]:
    """(personal values by column name, the values of every other column of the data files).

    The second set also holds the provider codes of the contracts, which a tool may return."""
    personal: dict[str, set[str]] = {}
    other: set[str] = set()
    for path in sorted((MINI_ROOT / "data").glob("*.csv")):
        with path.open(encoding="utf-8-sig", newline="") as handle:
            for row in csv.DictReader(handle):
                for column, value in row.items():
                    if not value:
                        continue
                    if column in PERSONAL_COLUMNS:
                        personal.setdefault(column, set()).add(value)
                    else:
                        other.add(value)
    with (MINI_ROOT / "reference" / "merchant_provider_contracts.csv").open(
        encoding="utf-8-sig", newline=""
    ) as handle:
        other |= {row["provider_code"] for row in csv.DictReader(handle) if row["provider_code"]}
    return personal, other


def personal_leaks(output_strings: list[str]) -> dict[str, int]:
    """For each personal column, how many of its clear values appear in the strings (a whole
    string, or inside a longer one when the value holds a space). Never returns a value."""
    personal, other = raw_values()
    whole = set(output_strings)
    leaks: dict[str, int] = {}
    for column, values in personal.items():
        for value in values - other:
            hit = value in whole or (" " in value and any(value in text for text in output_strings))
            if hit:
                leaks[column] = leaks.get(column, 0) + 1
    return leaks


# --- the longest id a tool builds ---------------------------------------------------------------


@functools.cache
def longest_computed_prefix() -> int:
    """The length of the longest first part of a computed block's id over the mini data set (the
    `link_conflict` of `link_conflict.{order}.{payment}`), read from what the tools return."""
    longest = 0
    for scope in mini_scopes().values():
        toolbox = MerchantToolbox(scope)
        for order_id in sorted(scope.orders):
            for tool in ORDER_TOOLS:
                result = call(toolbox, tool, order_id=str(order_id))
                for item in result.get("computed", ()):
                    longest = max(longest, len(str(item["id"]).split(".", 1)[0]))
    return longest


# A computed block's prefix and two identifiers, each at most the identifier limit, joined by dots;
# a reference adds a field name of at most the same limit.
RECORD_ID_MAX = longest_computed_prefix() + 1 + IDENTIFIER_MAX + 1 + IDENTIFIER_MAX
REFERENCE_MAX = RECORD_ID_MAX + 1 + IDENTIFIER_MAX
