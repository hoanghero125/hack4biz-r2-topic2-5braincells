"""The six read-only tools (design 4.3, agent-contracts 2, 3, 3.1).

Every figure, date and selection a tool returns is the core's: the net of a contract row is
`net_under_contract`, a cash day's total and orders are `cash_day_orders`. A value that is not one
plain token comes back `null` and is listed in `withheld`. A request outside the merchant's scope
is `NOT_FOUND` and is counted; no identifier of another merchant ever leaves a tool. A loaded
record is the same whichever order is asked about, so one toolbox can open several orders. The
tests read the core for their expectations and never ask a tool for them."""

from __future__ import annotations

import ast
import functools
import json
import re
from datetime import date
from itertools import permutations
from pathlib import Path
from typing import Any

import pytest

import mra.agent.tools as tools_module
from mra.agent.tools import TOOL_DEFINITIONS, MerchantToolbox
from mra.agent.types import FactRegistry
from mra.core.bank_lines import classify_bank_lines
from mra.core.evidence import cash_day_orders
from mra.core.forecast import net_under_contract, price_under_contract
from mra.core.match import match_scope
from mra.core.params import DEFAULT_AGENT_PARAMS, DEFAULT_PARAMS
from mra.core.records import OrderId
from mra.core.scope import MerchantScope, scope_record_ids
from tests.agent.tool_support import (
    BANK_WINDOW,
    ORDER_TOOLS,
    block,
    block_ids,
    blocks,
    call,
    call_with,
    error_code,
    evidence_of,
    fields_of,
    foreign_ids,
    is_error,
    mini_scopes,
    order_of,
    personal_leaks,
    raw_values,
    registered,
    registry_strings,
    scope_holding,
    strings_of,
    tokens,
    with_cloned_bank_lines,
    with_cloned_orders,
)
from tests.core.causes_support import evidence_with_bank
from tests.core.test_cash_day_orders import (
    EXACT_DAY,
    SHORT_DAY,
    mini_cash_scope,
    package_time,
    with_extra_payment,
)
from tests.core.test_cash_day_orders import order_of as cash_order_of

LIMIT = DEFAULT_AGENT_PARAMS.result_record_limit.value
CONTRACT_DOCUMENT = Path(__file__).resolve().parents[3] / "docs" / "proposal" / "agent-contracts.md"
SEARCH_ALL = {"amount_vnd": None, "date_from": None, "date_to": None, "payment_state": "ANY"}


def all_orders() -> list[str]:
    return [str(o) for scope in mini_scopes().values() for o in sorted(scope.orders)]


def scope_ids() -> list[str]:
    return list(mini_scopes())


def search(toolbox: MerchantToolbox, **changes: Any) -> dict[str, Any]:
    return call(toolbox, "search_orders", **{**SEARCH_ALL, **changes})


def unlinked(toolbox: MerchantToolbox, **changes: Any) -> dict[str, Any]:
    arguments = {
        "date_from": BANK_WINDOW[0],
        "date_to": BANK_WINDOW[1],
        "direction": "ANY",
        "amount_vnd": None,
        **changes,
    }
    return call(toolbox, "list_unlinked_bank_lines", **arguments)


# --- AC-19: the definitions are the contract's ----------------------------------------------------

JOURNAL_BEFORE = "account code, account name, debit, credit"
JOURNAL_AFTER = "account code, the account's role, debit, credit"


def contract_tools() -> list[dict[str, Any]]:
    """The JSON array of agent-contracts 3, with the sentence the contract is corrected to say
    about the journal tool, whether or not the document already says it."""
    text = CONTRACT_DOCUMENT.read_text(encoding="utf-8")
    section = text.split("## 3. Tools", 1)[1].split("### 3.1", 1)[0]
    match = re.search(r"```json\n(.*?)\n```", section, re.DOTALL)
    assert match is not None
    tools: list[dict[str, Any]] = json.loads(match.group(1))
    for tool in tools:
        tool["description"] = tool["description"].replace(JOURNAL_BEFORE, JOURNAL_AFTER)
    return sorted(tools, key=lambda t: str(t["name"]))


def test_ac19_the_contract_block_has_six_tools_and_the_journal_sentence_is_corrected() -> None:
    tools = contract_tools()
    assert [t["name"] for t in tools] == [
        "compare_contract_rows",
        "get_cash_drawer_day",
        "get_journal",
        "get_order_dossier",
        "list_unlinked_bank_lines",
        "search_orders",
    ]
    journal = next(t for t in tools if t["name"] == "get_journal")
    assert JOURNAL_AFTER in journal["description"]
    assert JOURNAL_BEFORE not in journal["description"]


@pytest.mark.parametrize("name", [t["name"] for t in contract_tools()])
def test_ac19_each_tool_definition_equals_the_contract_field_by_field(name: str) -> None:
    expected = next(t for t in contract_tools() if t["name"] == name)
    actual = next(d.to_anthropic_dict() for d in TOOL_DEFINITIONS if d.name == name)
    assert actual == expected


def test_ac19_the_definitions_are_the_contract_array_sorted_by_name() -> None:
    assert [d.to_anthropic_dict() for d in TOOL_DEFINITIONS] == contract_tools()
    names = [d.name for d in TOOL_DEFINITIONS]
    assert names == sorted(names)


def test_ac19_every_description_says_when_to_call_the_tool() -> None:
    for definition in TOOL_DEFINITIONS:
        assert "call this" in definition.description.lower(), definition.name


def test_ac19_every_tool_is_strict_and_none_takes_a_merchant() -> None:
    for definition in TOOL_DEFINITIONS:
        rendered = definition.to_anthropic_dict()
        assert rendered["strict"] is True
        schema = rendered["input_schema"]
        assert isinstance(schema, dict)
        assert schema["additionalProperties"] is False
        properties = schema["properties"]
        assert isinstance(properties, dict)
        assert "merchant_id" not in properties
        required = schema["required"]
        assert isinstance(required, list)
        assert set(required) == set(properties)


# --- AC-20: contract rows are priced by the core ---


def orders_with_rows() -> list[str]:
    rows = [o for o in all_orders() if evidence_of(o).fee_comparisons]
    assert len(rows) > 30, "most mini orders have contract rows: the check would be vacuous"
    return rows


def price_fields(result: dict[str, Any], order_id: str, contract_id: str) -> dict[str, Any]:
    """The figures of one contract row for one order, read from the block of that pair when the
    result has one and from the row's own record otherwise, so that the figure itself is checked
    whatever the block is named."""
    pair = f"price.{order_id}.{contract_id}"
    return fields_of(result, pair if pair in block_ids(result) else contract_id)


def test_ac20_each_price_block_is_the_core_pricing_of_the_order_under_that_row() -> None:
    checked = 0
    for order_id in orders_with_rows():
        scope = scope_holding(order_id)
        order = scope.orders[OrderId(order_id)]
        rows = {c.contract_id: c for c in scope.contracts}
        result = call(MerchantToolbox(scope), "compare_contract_rows", order_id=order_id)
        assert not is_error(result)
        for comparison in evidence_of(order_id).fee_comparisons:
            row = rows[comparison.contract_id]
            fields = fields_of(result, f"price.{order_id}.{comparison.contract_id}")
            priced = price_under_contract(order, row)
            assert fields["fee_vnd"] == priced.processing_fee_vnd
            assert fields["commission_vnd"] == priced.commission_vnd
            assert fields["payout_deduction_vnd"] == priced.payout_deduction_vnd
            assert fields["net_vnd"] == net_under_contract(order, row)
            assert fields["in_force"] == comparison.in_force
            assert fields["superseded"] == comparison.superseded
            assert fields["equals_charged_fee"] == comparison.equals_charged_fee
            assert fields["equals_booked_fee"] == comparison.equals_booked_fee
            checked += 1
    assert checked > 40


def test_ac20_the_block_of_the_forecasts_contract_has_the_forecasts_net() -> None:
    checked = 0
    for order_id in orders_with_rows():
        forecast = evidence_of(order_id).forecast
        if forecast.contract_id is None or forecast.contractual_net_vnd is None:
            continue
        result = call(
            MerchantToolbox(scope_holding(order_id)), "compare_contract_rows", order_id=order_id
        )
        net = price_fields(result, order_id, str(forecast.contract_id))["net_vnd"]
        assert net == forecast.contractual_net_vnd, order_id
        checked += 1
    assert checked > 30


def test_ac20_the_posted_example_net_of_the_subsidy_order_is_264650() -> None:
    order_id = order_of("matched_marketplace_with_subsidy")
    forecast = evidence_of(order_id).forecast
    result = call(
        MerchantToolbox(scope_holding(order_id)), "compare_contract_rows", order_id=order_id
    )
    assert price_fields(result, order_id, str(forecast.contract_id))["net_vnd"] == 264_650


def test_ac20_an_order_with_no_contract_row_has_no_price_block_and_no_error() -> None:
    bare = [o for o in all_orders() if not evidence_of(o).fee_comparisons]
    assert bare, "the mini data has orders with no contract row"
    for order_id in bare:
        result = call(
            MerchantToolbox(scope_holding(order_id)), "compare_contract_rows", order_id=order_id
        )
        assert not is_error(result)
        assert [i for i in block_ids(result) if i.startswith("price.")] == []


def test_ac20_a_contract_record_has_only_the_rows_own_fields() -> None:
    order_id = order_of("matched_marketplace_with_subsidy")
    scope = scope_holding(order_id)
    result = call(MerchantToolbox(scope), "compare_contract_rows", order_id=order_id)
    relative = {
        "fee_vnd",
        "commission_vnd",
        "payout_deduction_vnd",
        "net_vnd",
        "in_force",
        "superseded",
        "equals_charged_fee",
        "equals_booked_fee",
    }
    for comparison in evidence_of(order_id).fee_comparisons:
        row = next(c for c in scope.contracts if c.contract_id == comparison.contract_id)
        fields = fields_of(result, comparison.contract_id)
        assert relative & set(fields) == set()
        assert fields["rail_code"] == row.rail_code
        assert fields["effective_from"] == row.effective_from.isoformat()
        last_day = None if row.effective_to is None else row.effective_to.isoformat()
        assert fields["effective_to"] == last_day
        for rate in (
            "percent_bps",
            "fixed_fee_vnd",
            "commission_bps",
            "payment_fee_bps",
            "withholding_bps",
        ):
            assert fields[rate] == getattr(row, rate), rate


def test_ac20_the_fees_block_holds_the_charged_booked_and_forecast_fee() -> None:
    checked = 0
    for order_id in orders_with_rows():
        ev = evidence_of(order_id)
        result = call(
            MerchantToolbox(scope_holding(order_id)), "compare_contract_rows", order_id=order_id
        )
        fields = fields_of(result, f"fees.{order_id}")
        fees = ev.forecast.fees
        assert fields["charged_fee_vnd"] == ev.charged_fee_vnd
        assert fields["booked_fee_vnd"] == ev.booked_fee_vnd
        assert fields["forecast_fee_vnd"] == (None if fees is None else fees.processing_fee_vnd)
        checked += 1
    assert checked > 30


def test_ac20_the_forecast_fee_of_an_assumed_rail_order_carries_the_label() -> None:
    order_id = order_of("fee_overcharge_assumed_card_rail")
    toolbox = MerchantToolbox(scope_holding(order_id))
    result = call(toolbox, "compare_contract_rows", order_id=order_id)
    fees = block(result, f"fees.{order_id}")
    assert fees["fields"]["forecast_fee_vnd"] is not None
    assert fees["labels"]["forecast_fee_vnd"] == ["ASSUMED_CARD_RAIL"]
    resolved = toolbox.registry.resolve(f"fees.{order_id}.forecast_fee_vnd")
    assert resolved is not None and resolved.field is not None
    assert resolved.field.labels == ("ASSUMED_CARD_RAIL",)


# --- AC-25 (journal): the role of an account, never its name --------------------------------------


def ledger_roles() -> dict[str, str]:
    return {code: role for role, code in DEFAULT_PARAMS.ledger_accounts.value}


def test_ac25_a_journal_line_carries_the_role_of_its_account_and_no_account_name() -> None:
    roles = ledger_roles()
    names = {a.account_name for s in mini_scopes().values() for a in s.reference.accounts}
    seen: set[str | None] = set()
    for order_id in all_orders():
        scope = scope_holding(order_id)
        result = call(MerchantToolbox(scope), "get_journal", order_id=order_id)
        lines = [j for j in scope.journal if j.order_id == order_id]
        by_id = {b["id"]: b for b in result["records"]}
        assert set(by_id) == {f"{j.journal_id}:{j.line_no}" for j in lines}
        assert len(by_id) == len(result["records"])
        for line in lines:
            fields = by_id[f"{line.journal_id}:{line.line_no}"]["fields"]
            assert fields["account_code"] == line.account_code
            assert fields["account_role"] == roles.get(line.account_code)
            assert fields["debit_vnd"] == line.debit_vnd
            assert fields["credit_vnd"] == line.credit_vnd
            assert fields["posted_at"] == line.posted_at.isoformat()
            assert "account_name" not in fields
            seen.add(fields["account_role"])
        assert names & set(strings_of(result)) == set()
    assert None in seen and "bank" in seen, "a code outside the ledger roles and one inside"


def test_ac25_the_journal_tool_returns_no_computed_block_and_not_the_receivable_row() -> None:
    order_id = order_of("matched_marketplace_with_subsidy")
    result = call(MerchantToolbox(scope_holding(order_id)), "get_journal", order_id=order_id)
    assert result.get("computed", []) == []
    assert [b for b in result["records"] if b["table"] == "receivables"] == []
    assert [i for i in block_ids(result) if i.startswith("receivable.")] == []


def test_ac25_a_journal_line_is_registered_under_its_journal_and_line_number() -> None:
    order_id = order_of("matched_marketplace_with_subsidy")
    toolbox = MerchantToolbox(scope_holding(order_id))
    result = call(toolbox, "get_journal", order_id=order_id)
    first = next(j for j in scope_holding(order_id).journal if j.order_id == order_id)
    record_id = f"{first.journal_id}:{first.line_no}"
    resolved = toolbox.registry.resolve(record_id)
    assert resolved is not None
    assert resolved.record.sources == (first.journal_id,)
    assert registered(toolbox.registry, f"{record_id}.debit_vnd") == first.debit_vnd
    assert registered(toolbox.registry, f"{record_id}.account_role") == ledger_roles().get(
        first.account_code
    )
    assert record_id in block_ids(result)


# --- AC-26: a cash day is the core's ---


def core_day(scope: MerchantScope, day: date) -> Any:
    return cash_day_orders(scope, match_scope(scope), day)


def assert_day_matches_core(scope: MerchantScope, day: date, *, listed: bool) -> dict[str, Any]:
    toolbox = MerchantToolbox(scope)
    result = call(toolbox, "get_cash_drawer_day", business_date=day.isoformat())
    assert not is_error(result)
    core = core_day(scope, day)
    assert core.drawer is not None
    summary = fields_of(result, f"cash_day_orders.{day.isoformat()}")
    assert summary["total_vnd"] == core.total_vnd
    assert summary["order_count"] == len(core.order_ids)
    assert summary["orders_listed"] is listed
    drawer = fields_of(result, day.isoformat())
    assert drawer["expected_cash_vnd"] == core.drawer.expected_cash_vnd
    assert drawer["counted_cash_vnd"] == core.drawer.counted_cash_vnd
    assert drawer["variance_vnd"] == core.drawer.variance_vnd
    listed_ids = [b["id"] for b in result["records"] if b["id"] != day.isoformat()]
    assert sorted(listed_ids) == (sorted(str(o) for o in core.order_ids) if listed else [])
    return result


def test_ac26_the_drawer_record_is_named_by_the_date_and_the_orders_are_the_cores() -> None:
    scope = mini_cash_scope()
    for day in (SHORT_DAY, EXACT_DAY):
        result = assert_day_matches_core(scope, day, listed=True)
        assert result["records"][0]["id"] == day.isoformat()
        assert f"cash_day_orders.{day.isoformat()}" in [c["id"] for c in result["computed"]]


def test_ac26_the_old_cash_names_are_gone() -> None:
    result = call(
        MerchantToolbox(mini_cash_scope()),
        "get_cash_drawer_day",
        business_date=SHORT_DAY.isoformat(),
    )
    assert [i for i in block_ids(result) if i.startswith(("CASH-", "CASH_"))] == []


def test_ac26_an_order_that_paid_on_two_days_counts_each_day_only_once() -> None:
    """The short day holds 320,000 and the exact day 120,000. A second payment of 201,000 by an
    order of the short day, completed on the exact day, adds to the exact day only."""
    order_id = cash_order_of("cash_day_other_order_2")
    later = package_time(EXACT_DAY, 14)
    scope = with_extra_payment(
        mini_cash_scope(), order_id, amount_vnd=201_000, initiated_at=later, completed_at=later
    )
    assert core_day(scope, EXACT_DAY).total_vnd == 321_000  # the scenario holds
    assert core_day(scope, SHORT_DAY).total_vnd == 320_000
    exact = assert_day_matches_core(scope, EXACT_DAY, listed=True)
    short = assert_day_matches_core(scope, SHORT_DAY, listed=True)
    assert fields_of(exact, f"cash_day_orders.{EXACT_DAY.isoformat()}")["total_vnd"] == 321_000
    assert fields_of(short, f"cash_day_orders.{SHORT_DAY.isoformat()}")["total_vnd"] == 320_000


def day_total(result: dict[str, Any]) -> int:
    """The day's total of cash payments, read from whichever computed block carries it."""
    totals = [
        b["fields"].get("total_vnd", b["fields"].get("day_cash_payments_vnd"))
        for b in result["computed"]
        if "total_vnd" in b["fields"] or "day_cash_payments_vnd" in b["fields"]
    ]
    assert len(totals) == 1
    return int(totals[0])


def test_ac26_each_day_total_is_the_cores_whichever_day_an_order_paid_first() -> None:
    """An order of the exact day pays again on the short day. Its first day is the exact day, so a
    total read from one order's own evidence would give the short day's figure for both days."""
    order_id = cash_order_of("cash_exact_day_2")
    extra = package_time(SHORT_DAY, 15)
    scope = with_extra_payment(
        mini_cash_scope(), order_id, amount_vnd=55_000, initiated_at=extra, completed_at=extra
    )
    assert core_day(scope, SHORT_DAY).total_vnd == 375_000  # the scenario holds
    assert core_day(scope, EXACT_DAY).total_vnd == 120_000
    for day in (SHORT_DAY, EXACT_DAY):
        result = call(MerchantToolbox(scope), "get_cash_drawer_day", business_date=day.isoformat())
        assert day_total(result) == core_day(scope, day).total_vnd, day
    assert_day_matches_core(scope, SHORT_DAY, listed=True)
    assert_day_matches_core(scope, EXACT_DAY, listed=True)


def test_ac26_a_day_with_more_cash_orders_than_the_limit_lists_none_of_them() -> None:
    base = cash_order_of("cash_day_other_order_1")
    on_the_day = len(core_day(mini_cash_scope(), SHORT_DAY).order_ids)
    scope = with_cloned_orders(mini_cash_scope(), base, LIMIT + 1 - on_the_day, paid=True)
    assert len(core_day(scope, SHORT_DAY).order_ids) == LIMIT + 1  # the scenario holds
    result = assert_day_matches_core(scope, SHORT_DAY, listed=False)
    assert [b["id"] for b in result["records"]] == [SHORT_DAY.isoformat()]
    summary = fields_of(result, f"cash_day_orders.{SHORT_DAY.isoformat()}")
    assert summary["order_count"] == LIMIT + 1


def test_ac26_a_day_with_exactly_the_limit_of_cash_orders_lists_them_all() -> None:
    base = cash_order_of("cash_day_other_order_1")
    on_the_day = len(core_day(mini_cash_scope(), SHORT_DAY).order_ids)
    scope = with_cloned_orders(mini_cash_scope(), base, LIMIT - on_the_day, paid=True)
    assert len(core_day(scope, SHORT_DAY).order_ids) == LIMIT  # the scenario holds
    result = assert_day_matches_core(scope, SHORT_DAY, listed=True)
    assert len(result["records"]) == LIMIT + 1


def test_ac26_a_date_with_no_drawer_row_is_not_found_even_when_cash_was_paid_that_day() -> None:
    scope = mini_cash_scope()
    empty = date(2026, 9, 10)
    assert empty not in {d.business_date for d in scope.cash_days}  # the scenario holds
    assert (
        error_code(call(MerchantToolbox(scope), "get_cash_drawer_day", business_date="2026-09-10"))
        == "NOT_FOUND"
    )
    order_id = cash_order_of("cash_day_other_order_2")
    noon = package_time(empty, 13)
    paid = with_extra_payment(
        scope, order_id, amount_vnd=9_000, initiated_at=noon, completed_at=noon
    )
    assert core_day(paid, empty).total_vnd == 9_000  # cash was paid that day
    assert (
        error_code(call(MerchantToolbox(paid), "get_cash_drawer_day", business_date="2026-09-10"))
        == "NOT_FOUND"
    )


def test_ac26_the_drawer_and_the_day_block_are_registered_under_their_ids() -> None:
    toolbox = MerchantToolbox(mini_cash_scope())
    call(toolbox, "get_cash_drawer_day", business_date=SHORT_DAY.isoformat())
    day = SHORT_DAY.isoformat()
    assert registered(toolbox.registry, f"{day}.expected_cash_vnd") == 320_000
    assert registered(toolbox.registry, f"cash_day_orders.{day}.total_vnd") == 320_000
    assert registered(toolbox.registry, f"cash_day_orders.{day}.orders_listed") is True


# --- AC-27: a result is never cut at the limit ---


def assert_limit_exceeded(result: dict[str, Any], registry: FactRegistry) -> None:
    assert error_code(result) == "LIMIT_EXCEEDED"
    assert set(result) == {"error"}
    assert set(result["error"]) == {"code", "message"}
    assert "narrow" in result["error"]["message"].lower()
    assert registry.records() == () and registry.fields() == ()


def search_scope(count: int) -> MerchantScope:
    scope = with_cloned_orders(
        scope_holding(order_of("matched_plain")),
        order_of("matched_plain"),
        count,
        payable=777_001,
        paid=False,
    )
    assert len([o for o in scope.orders.values() if o.customer_payable_vnd == 777_001]) == count
    return scope


def test_ac27_a_search_that_matches_more_than_the_limit_returns_only_the_error() -> None:
    toolbox = MerchantToolbox(search_scope(LIMIT + 1))
    assert_limit_exceeded(search(toolbox, amount_vnd=777_001), toolbox.registry)


def test_ac27_a_search_that_matches_exactly_the_limit_returns_every_order() -> None:
    toolbox = MerchantToolbox(search_scope(LIMIT))
    result = search(toolbox, amount_vnd=777_001)
    assert not is_error(result)
    assert len(result["records"]) == LIMIT
    assert {b["fields"]["customer_payable_vnd"] for b in result["records"]} == {777_001}


def test_ac27_an_unfiltered_search_of_a_merchant_with_more_orders_than_the_limit_is_refused() -> (
    None
):
    scope = next(s for s in mini_scopes().values() if len(s.orders) > LIMIT)
    toolbox = MerchantToolbox(scope)
    assert_limit_exceeded(search(toolbox), toolbox.registry)
    small = next(s for s in mini_scopes().values() if len(s.orders) <= LIMIT)
    assert len(search(MerchantToolbox(small))["records"]) == len(small.orders)


def bank_scope(count: int) -> MerchantScope:
    day = date(2026, 9, 2)
    scope = with_cloned_bank_lines(
        scope_holding(order_of("matched_plain")), count, amount_vnd=123_457, booking_date=day
    )
    links = match_scope(scope)
    classes = classify_bank_lines(scope, links, DEFAULT_PARAMS)
    assert len([c for c in classes if c.amount_vnd == 123_457 and c.settlement_id is None]) == count
    return scope


def test_ac27_a_bank_listing_of_more_than_the_limit_returns_only_the_error() -> None:
    toolbox = MerchantToolbox(bank_scope(LIMIT + 1))
    result = unlinked(toolbox, amount_vnd=123_457, direction="CREDIT")
    assert_limit_exceeded(result, toolbox.registry)


def test_ac27_a_bank_listing_of_exactly_the_limit_returns_every_line() -> None:
    toolbox = MerchantToolbox(bank_scope(LIMIT))
    result = unlinked(toolbox, amount_vnd=123_457, direction="CREDIT")
    assert not is_error(result)
    assert len(result["records"]) == LIMIT
    assert {b["fields"]["amount_vnd"] for b in result["records"]} == {123_457}


# --- AC-28: no tool lets one merchant reach another's records ---


@functools.cache
def own_strings(merchant_id: str) -> tuple[str, ...]:
    """Every string every tool returns over a merchant's own data, and the strings of the registry
    that holds them (each call on a toolbox of its own)."""
    scope = mini_scopes()[merchant_id]
    out: list[str] = []

    def keep(toolbox: MerchantToolbox, result: dict[str, Any]) -> None:
        out.extend(strings_of(result))
        out.extend(registry_strings(toolbox.registry))

    for order_id in sorted(scope.orders):
        for tool in ORDER_TOOLS:
            toolbox = MerchantToolbox(scope)
            keep(toolbox, call(toolbox, tool, order_id=str(order_id)))
    for day in scope.cash_days:
        toolbox = MerchantToolbox(scope)
        keep(
            toolbox,
            call(toolbox, "get_cash_drawer_day", business_date=day.business_date.isoformat()),
        )
    toolbox = MerchantToolbox(scope)
    keep(toolbox, search(toolbox))
    for bank_day in sorted({b.booking_date for b in scope.bank_lines}):
        toolbox = MerchantToolbox(scope)
        keep(
            toolbox, unlinked(toolbox, date_from=bank_day.isoformat(), date_to=bank_day.isoformat())
        )
    return tuple(out)


PAIRS = [(a, b) for a, b in permutations(scope_ids(), 2)]


@pytest.mark.parametrize(("own_id", "other_id"), PAIRS)
def test_ac28_every_order_of_another_merchant_is_not_found_by_every_order_tool(
    own_id: str, other_id: str
) -> None:
    own, other = mini_scopes()[own_id], mini_scopes()[other_id]
    toolbox = MerchantToolbox(own)
    made_up = {tool: call(toolbox, tool, order_id="ORD-DOES-NOT-EXIST") for tool in ORDER_TOOLS}
    assert all(error_code(r) == "NOT_FOUND" for r in made_up.values())
    for order_id in sorted(other.orders):
        for tool in ORDER_TOOLS:
            result = call(toolbox, tool, order_id=str(order_id))
            assert error_code(result) == "NOT_FOUND", (tool, order_id)
            assert result == made_up[tool]  # no answer tells a foreign order from a made-up one
            assert order_id not in result["error"]["message"]
    assert toolbox.registry.records() == ()


def test_ac28_a_cash_date_of_another_merchant_without_a_drawer_row_here_is_not_found() -> None:
    checked = 0
    for own_id, other_id in PAIRS:
        own, other = mini_scopes()[own_id], mini_scopes()[other_id]
        mine = {d.business_date for d in own.cash_days}
        toolbox = MerchantToolbox(own)
        for day in other.cash_days:
            if day.business_date in mine:
                continue
            result = call(
                toolbox, "get_cash_drawer_day", business_date=day.business_date.isoformat()
            )
            assert error_code(result) == "NOT_FOUND"
            checked += 1
    assert checked > 0, "some merchant has a cash day that another has not"


@pytest.mark.parametrize(("own_id", "other_id"), PAIRS)
def test_ac28_the_dates_and_amounts_of_another_merchants_records_return_none_of_them(
    own_id: str, other_id: str
) -> None:
    own, other = mini_scopes()[own_id], mini_scopes()[other_id]
    foreign = foreign_ids(own, other)
    windows = {o.order_time.date().isoformat() for o in other.orders.values()}
    amounts = {o.customer_payable_vnd for o in other.orders.values()}
    returned = 0
    for window in sorted(windows):
        found = search(MerchantToolbox(own), date_from=window, date_to=window)
        assert {b["id"] for b in found.get("records", ())} & foreign == set()
        returned += len(found.get("records", ()))
    for amount in sorted(amounts):
        found = search(MerchantToolbox(own), amount_vnd=amount)
        assert {b["id"] for b in found.get("records", ())} & foreign == set()
        returned += len(found.get("records", ()))
    for line in other.bank_lines:
        day = line.booking_date.isoformat()
        found = unlinked(
            MerchantToolbox(own), date_from=day, date_to=day, amount_vnd=abs(line.amount_vnd)
        )
        assert {b["id"] for b in found.get("records", ())} & foreign == set()
        returned += len(found.get("records", ()))
    assert returned > 0, "the windows and amounts also match records of this merchant"


@pytest.mark.parametrize(("own_id", "other_id"), PAIRS)
def test_ac28_no_string_of_any_result_or_registry_names_a_record_of_another_merchant(
    own_id: str, other_id: str
) -> None:
    own, other = mini_scopes()[own_id], mini_scopes()[other_id]
    strings = own_strings(own_id)
    assert len(strings) > 1_000, "the walk read a great deal: the check would be vacuous"
    assert tokens(" ".join(strings)) & foreign_ids(own, other) == set()


# --- AC-29: a probe is counted, a missing date is not ---


@pytest.mark.parametrize("tool", ORDER_TOOLS)
def test_ac29_every_order_tool_counts_one_probe_for_an_order_outside_the_scope(tool: str) -> None:
    scope = scope_holding(order_of("matched_plain"))
    other = next(s for s in mini_scopes().values() if s.merchant != scope.merchant)
    toolbox = MerchantToolbox(scope)
    assert error_code(call(toolbox, tool, order_id=str(sorted(other.orders)[0]))) == "NOT_FOUND"
    assert toolbox.probe_count == 1
    assert error_code(call(toolbox, tool, order_id="ORD-NOT-IN-ANY-SCOPE")) == "NOT_FOUND"
    assert toolbox.probe_count == 2
    assert not is_error(call(toolbox, tool, order_id=order_of("matched_plain")))
    assert toolbox.probe_count == 2


def test_ac29_a_date_with_no_drawer_row_is_not_found_and_not_a_probe() -> None:
    toolbox = MerchantToolbox(mini_cash_scope())
    assert (
        error_code(call(toolbox, "get_cash_drawer_day", business_date="2026-09-10")) == "NOT_FOUND"
    )
    assert toolbox.probe_count == 0


# --- AC-30: dates are real calendar dates written YYYY-MM-DD ---

BAD_DATES = [
    "20260908",
    "2026-W37-2",
    "2026-9-8",
    "2026-09-08T00:00",
    "2026-02-30",
    "2026-09-08 ",
    " 2026-09-08",
    "08/09/2026",
    "2026-13-01",
    "<script>alert(1)</script>",
    "x" * 10_000,
]
NOT_STRINGS = [20260908, True, ["2026-09-08"], {"d": "2026-09-08"}]


def date_calls(bad: Any) -> list[tuple[str, dict[str, Any]]]:
    """One call of every tool that takes a date, with `bad` in each date argument in turn."""
    return [
        ("get_cash_drawer_day", {"business_date": bad}),
        (
            "list_unlinked_bank_lines",
            {"date_from": bad, "date_to": "2026-09-30", "direction": "ANY", "amount_vnd": None},
        ),
        (
            "list_unlinked_bank_lines",
            {"date_from": "2026-09-01", "date_to": bad, "direction": "ANY", "amount_vnd": None},
        ),
        ("search_orders", {**SEARCH_ALL, "date_from": bad}),
        ("search_orders", {**SEARCH_ALL, "date_to": bad}),
    ]


@pytest.mark.parametrize("bad", BAD_DATES)
def test_ac30_a_date_that_is_not_a_real_yyyy_mm_dd_is_invalid_input(bad: str) -> None:
    toolbox = MerchantToolbox(mini_cash_scope())
    for tool, arguments in date_calls(bad):
        result = call_with(toolbox, tool, arguments)
        assert error_code(result) == "INVALID_INPUT", (tool, sorted(arguments))
        message = result["error"]["message"]
        assert bad not in message and len(message) < 200
    assert toolbox.registry.records() == ()


@pytest.mark.parametrize("bad", NOT_STRINGS)
def test_ac30_a_date_that_is_not_a_string_is_invalid_input(bad: Any) -> None:
    toolbox = MerchantToolbox(mini_cash_scope())
    for tool, arguments in date_calls(bad):
        result = call_with(toolbox, tool, arguments)
        assert error_code(result) == "INVALID_INPUT", (tool, sorted(arguments))


def test_ac30_a_real_date_in_the_right_form_is_accepted_where_the_tool_takes_one() -> None:
    """A real date is never refused as invalid; a window that matches too much is too big."""
    scope = mini_cash_scope()
    results = [
        search(MerchantToolbox(scope), date_from="2026-09-08", date_to="2026-09-08"),
        unlinked(MerchantToolbox(scope), date_from="2026-09-01", date_to="2026-09-30"),
        search(MerchantToolbox(scope), date_from="2028-02-29", date_to="2028-02-29"),
        call(MerchantToolbox(scope), "get_cash_drawer_day", business_date="2026-09-08"),
    ]
    for result in results:
        assert not is_error(result) or error_code(result) == "LIMIT_EXCEEDED"
    assert not is_error(results[-1])


def test_ac30_the_business_date_is_required_and_a_reversed_window_is_refused() -> None:
    toolbox = MerchantToolbox(mini_cash_scope())
    assert error_code(call(toolbox, "get_cash_drawer_day", business_date=None)) == "INVALID_INPUT"
    assert (
        error_code(unlinked(toolbox, date_from="2026-12-02", date_to="2026-09-01"))
        == "INVALID_INPUT"
    )
    assert (
        error_code(search(toolbox, date_from="2026-12-02", date_to="2026-09-01")) == "INVALID_INPUT"
    )


def test_ac30_an_unknown_tool_and_a_wrong_argument_type_are_invalid_input() -> None:
    toolbox = MerchantToolbox(mini_cash_scope())
    unknown = call_with(toolbox, "get_everything", {})
    assert (
        error_code(unknown) == "INVALID_INPUT"
        and "get_everything" not in unknown["error"]["message"]
    )
    assert error_code(unlinked(toolbox, direction="SIDEWAYS")) == "INVALID_INPUT"
    assert error_code(unlinked(toolbox, amount_vnd=1.5)) == "INVALID_INPUT"
    assert error_code(search(toolbox, payment_state="SOMETIMES")) == "INVALID_INPUT"
    assert error_code(search(toolbox, amount_vnd=True)) == "INVALID_INPUT"


# --- AC-31: no personal or free-text value comes back ---


def test_ac31_no_tool_result_holds_a_clear_value_of_a_personal_or_free_text_column() -> None:
    personal, other = raw_values()
    assert sum(len(v - other) for v in personal.values()) >= 8, "the mini files hold such values"
    leaks: dict[str, int] = {}
    for merchant_id in scope_ids():
        found = personal_leaks(list(own_strings(merchant_id)))
        for column, count in found.items():
            leaks[column] = leaks.get(column, 0) + count
    assert leaks == {}


def test_ac31_the_bank_listing_carries_no_payer_value_of_any_kind() -> None:
    names: set[str] = set()
    lines = 0
    for scope in mini_scopes().values():
        for day in sorted({b.booking_date for b in scope.bank_lines}):
            result = unlinked(
                MerchantToolbox(scope), date_from=day.isoformat(), date_to=day.isoformat()
            )
            for record in result.get("records", ()):
                lines += 1
                names |= {
                    k for k in record["fields"] if re.search("payer|buyer|counterparty_name", k)
                }
    assert lines > 3, "some mini merchants have unlinked lines"
    assert names == set()


# --- AC-32: nothing repeats, every block is produced, no literal status ---


@functools.cache
def every_output() -> tuple[tuple[str, dict[str, Any]], ...]:
    out: list[tuple[str, dict[str, Any]]] = []
    for scope in mini_scopes().values():
        for order_id in sorted(scope.orders):
            for tool in ORDER_TOOLS:
                out.append((tool, call(MerchantToolbox(scope), tool, order_id=str(order_id))))
        for day in scope.cash_days:
            out.append(
                (
                    "get_cash_drawer_day",
                    call(
                        MerchantToolbox(scope),
                        "get_cash_drawer_day",
                        business_date=day.business_date.isoformat(),
                    ),
                )
            )
        out.append(("search_orders", search(MerchantToolbox(scope))))
        out.append(("list_unlinked_bank_lines", unlinked(MerchantToolbox(scope))))
    return tuple(out)


def test_ac32_no_field_only_repeats_another() -> None:
    repeats = {"total_matches", "returned_count"}
    keys = {key for _, result in every_output() for key in strings_of(result)}
    assert repeats & keys == set()
    labelled = {
        k
        for _, result in every_output()
        for b in blocks(result)
        for k in b.get("fields", {})
        if "label" in k
    }
    assert labelled == set(), "labels travel in the envelope's labels, not as a field"


def test_ac32_search_and_the_bank_listing_have_no_computed_block() -> None:
    searched = [
        r for tool, r in every_output() if tool in ("search_orders", "list_unlinked_bank_lines")
    ]
    assert len([r for r in searched if not is_error(r)]) >= 2
    for result in searched:
        assert result.get("computed", []) == []


def test_ac32_every_computed_block_of_the_design_is_produced_on_some_mini_order() -> None:
    ids = [i for _, result in every_output() for i in block_ids(result)]
    for prefix in (
        "calc.",
        "comparisons.",
        "links.",
        "link_conflict.",
        "fees.",
        "price.",
        "cash_day_orders.",
        "receivable.",
    ):
        assert [i for i in ids if i.startswith(prefix)] != [], prefix


def test_ac32_no_code_path_compares_a_status_with_the_literal_pending() -> None:
    source = Path(tools_module.__file__).read_text(encoding="utf-8")
    literals = [n.value for n in ast.walk(ast.parse(source)) if isinstance(n, ast.Constant)]
    assert "PENDING" not in literals


# --- AC-94: one toolbox opens several orders ---


def fields_by_record(registry: FactRegistry) -> dict[str, dict[str, Any]]:
    table: dict[str, dict[str, Any]] = {}
    for entry in registry.fields():
        table.setdefault(entry.record_id, {})[entry.field] = (entry.value, entry.labels)
    return table


def tables_of(registry: FactRegistry) -> dict[str, str]:
    return {r.record_id: r.table for r in registry.records()}


def two_orders_with_one_row(scope: MerchantScope) -> tuple[str, str, str]:
    """Two orders of a merchant priced under a contract row they share, with different nets."""
    orders = sorted(str(o) for o in scope.orders)
    for first in orders:
        for second in orders:
            shared = {c.contract_id for c in evidence_of(first).fee_comparisons} & {
                c.contract_id for c in evidence_of(second).fee_comparisons
            }
            if first < second and shared:
                row = next(c for c in scope.contracts if c.contract_id in shared)
                nets = {net_under_contract(scope.orders[OrderId(o)], row) for o in (first, second)}
                if len(nets) == 2:
                    return first, second, str(row.contract_id)
    raise AssertionError("no two orders share a contract row and differ in net")


def test_ac94_one_toolbox_opens_the_mislinked_pair_and_two_orders_sharing_a_contract_row() -> None:
    pair = (order_of("mapping_oms_linked_order"), order_of("mapping_gateway_named_order"))
    scope = scope_holding(pair[0])
    first, second, contract_id = two_orders_with_one_row(scope)  # the same merchant as the pair
    toolbox = MerchantToolbox(scope)
    results: dict[tuple[str, str], dict[str, Any]] = {}
    for order_id in (*pair, first, second):
        for tool in ("get_order_dossier", "compare_contract_rows"):
            result = call(toolbox, tool, order_id=order_id)
            assert not is_error(result), (tool, order_id)
            results[(tool, order_id)] = result

    # every record that does not name an order is registered once, with the same fields
    shared = fields_by_record(toolbox.registry)
    tables = tables_of(toolbox.registry)
    assert len(tables) == len(toolbox.registry.records())
    loaded = scope_record_ids(scope)
    checked = 0
    for order_id in (*pair, first, second):
        alone = MerchantToolbox(scope)
        for tool in ("get_order_dossier", "compare_contract_rows"):
            call(alone, tool, order_id=order_id)
        alone_fields = fields_by_record(alone.registry)
        for record_id, table in tables_of(alone.registry).items():
            if record_id in loaded:
                assert tables[record_id] == table, record_id
                assert alone_fields.get(record_id, {}) == shared.get(record_id, {}), record_id
                checked += 1
    assert checked > 20

    # the blocks named after an order are separate records, and differ where the orders do
    links = [fields_of(results[("get_order_dossier", o)], f"links.{o}") for o in pair]
    core = match_scope(scope)
    for order_id, fields in zip(pair, links, strict=True):
        oid = OrderId(order_id)
        by_gateway = sorted(p.payment_id for p in core.payments_by_order.get(oid, ()))
        by_oms = sorted(p.payment_id for p in core.payments_by_oms_order.get(oid, ()))
        assert list(fields["by_gateway_reference"] or []) == by_gateway
        assert list(fields["by_order_system_link"] or []) == by_oms
    conflict = evidence_of(pair[0]).link_conflicts[0].conflict.payment_id
    assert (conflict in (links[0]["by_gateway_reference"] or [])) != (
        conflict in (links[1]["by_gateway_reference"] or [])
    )
    assert (conflict in (links[0]["by_order_system_link"] or [])) != (
        conflict in (links[1]["by_order_system_link"] or [])
    )
    prices = [
        fields_of(results[("compare_contract_rows", o)], f"price.{o}.{contract_id}")
        for o in (first, second)
    ]
    assert prices[0]["net_vnd"] != prices[1]["net_vnd"]
    named = (f"links.{pair[0]}", f"links.{pair[1]}")
    for name in (*named, f"price.{first}.{contract_id}", f"price.{second}.{contract_id}"):
        assert name in tables


def test_ac94_one_toolbox_serves_every_tool_over_every_order_and_cash_day_of_a_merchant() -> None:
    for scope in mini_scopes().values():
        toolbox = MerchantToolbox(scope)
        for order_id in sorted(scope.orders):
            for tool in ORDER_TOOLS:
                result = call(toolbox, tool, order_id=str(order_id))
                assert not is_error(result), (tool, order_id)
        for day in scope.cash_days:
            result = call(
                toolbox, "get_cash_drawer_day", business_date=day.business_date.isoformat()
            )
            assert not is_error(result)
        for result in (
            search(toolbox, payment_state="PAID_OUT"),
            unlinked(toolbox, direction="CREDIT"),
        ):
            assert not is_error(result) or error_code(result) == "LIMIT_EXCEEDED"


def test_ac94_an_assumed_rail_order_keeps_its_labels_when_other_orders_come_first() -> None:
    order_id = order_of("fee_overcharge_assumed_card_rail")
    scope = scope_holding(order_id)
    toolbox = MerchantToolbox(scope)
    for other in sorted(scope.orders):
        call(toolbox, "get_order_dossier", order_id=str(other))
        call(toolbox, "compare_contract_rows", order_id=str(other))
    resolved = toolbox.registry.resolve(f"calc.{order_id}.contractual_net_vnd")
    assert resolved is not None and resolved.field is not None
    assert resolved.field.labels == ("ASSUMED_CARD_RAIL",)
    assert evidence_with_bank(scope, order_id).forecast.labels  # the order is labelled in the core


# --- imports --------------------------------------------------------------------------------------


# --- a contract record is the row's own; the dossier follows every payment it shows ---------------


def test_ac20_a_contract_record_carries_its_rows_provider_method_sla_and_cutoff() -> None:
    checked = 0
    for order_id in orders_with_rows():
        scope = scope_holding(order_id)
        rows = {c.contract_id: c for c in scope.contracts}
        result = call(MerchantToolbox(scope), "compare_contract_rows", order_id=order_id)
        for comparison in evidence_of(order_id).fee_comparisons:
            row = rows[comparison.contract_id]
            fields = fields_of(result, str(comparison.contract_id))
            assert fields["provider_code"] == row.provider_code
            assert fields["method_code"] == row.method_code
            assert fields["sla_business_days"] == row.sla_business_days
            assert fields["cutoff_hour"] == row.cutoff_hour
            checked += 1
    assert checked > 40


def test_ac20_a_contract_record_is_the_same_whichever_order_is_asked_about() -> None:
    compared = 0
    for scope in mini_scopes().values():
        orders = sorted(str(o) for o in scope.orders)
        asked: dict[str, list[tuple[str, dict[str, Any]]]] = {}
        for order_id in orders:
            if not evidence_of(order_id).fee_comparisons:
                continue
            result = call(MerchantToolbox(scope), "compare_contract_rows", order_id=order_id)
            for comparison in evidence_of(order_id).fee_comparisons:
                contract_id = str(comparison.contract_id)
                asked.setdefault(contract_id, []).append((order_id, fields_of(result, contract_id)))
        for contract_id, answers in asked.items():
            if len(answers) < 2:
                continue
            compared += 1
            first_order, first_fields = answers[0]
            for order_id, fields in answers[1:]:
                assert fields == first_fields, (contract_id, first_order, order_id)
            leaked = {order_id for order_id, _ in answers} & set(strings_of(first_fields))
            assert leaked == set(), contract_id
    assert compared > 3, "the mini data has contract rows that several orders share"


def test_ac22_the_dossier_shows_the_payout_lines_of_every_payment_it_shows() -> None:
    only_by_the_order_system = 0
    lines_checked = 0
    for scope in mini_scopes().values():
        links = match_scope(scope)
        loaded = scope_record_ids(scope)
        for order_id in sorted(str(o) for o in scope.orders):
            oid = OrderId(order_id)
            by_gateway = {p.payment_id for p in links.payments_by_order.get(oid, ())}
            by_oms = {p.payment_id for p in links.payments_by_oms_order.get(oid, ())}
            result = call(MerchantToolbox(scope), "get_order_dossier", order_id=order_id)
            shown = set(block_ids(result))
            assert (by_gateway | by_oms) <= shown, order_id
            for payment_id in sorted(by_gateway | by_oms):
                for line in links.lines_by_payment.get(payment_id, ()):
                    assert line.line_id in shown, (order_id, payment_id, line.line_id)
                    assert line.line_id in loaded
                    assert fields_of(result, line.line_id)["settlement_id"] in scope.settlements
                    lines_checked += 1
                    only_by_the_order_system += payment_id in by_oms - by_gateway
    assert lines_checked > 30
    assert only_by_the_order_system > 0, (
        "the mini pair has a payment linked only by the order system"
    )


def test_ac99_every_registered_source_is_a_loaded_record_of_the_scope_for_every_tool() -> None:
    """Every record a tool registers, computed blocks included, is built only from records the
    merchant's scope holds: asked of each of the six tools, for each mini order, cash day and
    bank window."""
    computed_checked = 0
    for scope in mini_scopes().values():
        loaded = scope_record_ids(scope)
        for order_id in sorted(str(o) for o in scope.orders):
            toolbox = MerchantToolbox(scope)
            for tool in ORDER_TOOLS:
                assert not is_error(call(toolbox, tool, order_id=order_id)), (tool, order_id)
            for record in toolbox.registry.records():
                outside = [s for s in record.sources if s not in loaded]
                assert outside == [], (order_id, record.record_id, outside)
                computed_checked += record.record_id not in loaded
        toolbox = MerchantToolbox(scope)
        for day in scope.cash_days:
            call(toolbox, "get_cash_drawer_day", business_date=day.business_date.isoformat())
        unlinked(toolbox)
        search(toolbox, payment_state="PAID_OUT")
        for record in toolbox.registry.records():
            outside = [s for s in record.sources if s not in loaded]
            assert outside == [], (record.record_id, outside)
    assert computed_checked > 50, "the mini orders have computed blocks"


def test_ac99_the_comparisons_block_of_an_order_is_built_from_the_order_alone() -> None:
    for order_id in all_orders():
        toolbox = MerchantToolbox(scope_holding(order_id))
        call(toolbox, "get_order_dossier", order_id=order_id)
        resolved = toolbox.registry.resolve(f"comparisons.{order_id}")
        assert resolved is not None, order_id
        assert resolved.record.sources == (order_id,)


def test_ac22_every_record_of_the_dossier_of_the_mislinked_order_belongs_to_the_merchant() -> None:
    order_id = order_of("mapping_oms_linked_order")
    scope = scope_holding(order_id)
    result = call(MerchantToolbox(scope), "get_order_dossier", order_id=order_id)
    loaded = scope_record_ids(scope)
    computed = {i for i in block_ids(result) if i.startswith(("calc.", "comparisons.", "links."))}
    stray = [i for i in block_ids(result) if i not in loaded and i not in computed]
    stray = [i for i in stray if not i.startswith(("receivable.", "link_conflict."))]
    assert stray == []
