"""The contractual net of one order under one contract row is one function (design 3.1): the
forecast calls it for its own figure and the agent's tools call it for every other row, so the two
can never disagree. The oracle is Appendix A written out again: seller basis, plus the platform
discount, plus the customer's shipping, less the processing fee, the commission, the payout
deduction and the merchant's shipping.

The criteria are in `ACCEPTANCE_AGENT.md` in this folder."""

import ast
from dataclasses import replace
from pathlib import Path

from mra.core.forecast import net_under_contract, price_under_contract
from mra.core.money import pct
from mra.core.records import ContractRow, Order
from tests.core.causes_support import mini_dataset, mini_run

CORE = Path(__file__).resolve().parents[2] / "src" / "mra" / "core"
STEP = 1_000


def priced_orders() -> list[tuple[Order, ContractRow, int]]:
    """Every mini order whose forecast has a figure: the order, the contract row the forecast
    used, and the forecast's own contractual net."""
    found: list[tuple[Order, ContractRow, int]] = []
    dataset = mini_dataset()
    for merchant_id, merchant_run in mini_run().merchant_runs.items():
        rows = {row.contract_id: row for row in dataset.scope(merchant_id).contracts}
        for ev in merchant_run.evidence.values():
            forecast = ev.forecast
            if forecast.contractual_net_vnd is None:
                continue
            assert forecast.contract_id is not None
            found.append((ev.order, rows[forecast.contract_id], forecast.contractual_net_vnd))
    return found


def appendix_a_net(order: Order, row: ContractRow) -> int:
    fees = price_under_contract(order, row)
    return (
        order.seller_basis_vnd
        + order.discount_platform_vnd
        + order.shipping_customer_vnd
        - fees.processing_fee_vnd
        - fees.commission_vnd
        - fees.payout_deduction_vnd
        - order.shipping_merchant_vnd
    )


def test_ac1_the_net_equals_the_forecast_net_on_every_mini_order_with_a_figure() -> None:
    priced = priced_orders()
    assert len(priced) > 0
    wrong = [
        (order.order_id, net_under_contract(order, row), forecast_net)
        for order, row, forecast_net in priced
        if net_under_contract(order, row) != forecast_net
    ]
    assert wrong == []


def test_ac1_the_net_is_a_whole_number_of_dong() -> None:
    for order, row, _ in priced_orders():
        assert type(net_under_contract(order, row)) is int


def test_ac1_the_net_follows_appendix_a_on_every_mini_order_with_a_figure() -> None:
    for order, row, _ in priced_orders():
        assert net_under_contract(order, row) == appendix_a_net(order, row)


def test_ac1_every_term_of_the_net_is_non_zero_on_some_mini_order() -> None:
    """The comparison with the forecast is not vacuous: an implementation that leaves a term out
    differs from the forecast on at least one order."""
    seen: set[str] = set()
    for order, row, _ in priced_orders():
        fees = price_under_contract(order, row)
        terms = {
            "discount_platform": order.discount_platform_vnd,
            "shipping_customer": order.shipping_customer_vnd,
            "shipping_merchant": order.shipping_merchant_vnd,
            "processing_fee": fees.processing_fee_vnd,
            "commission": fees.commission_vnd,
            "payout_deduction": fees.payout_deduction_vnd,
        }
        seen |= {name for name, value in terms.items() if value != 0}
    assert seen == {
        "discount_platform",
        "shipping_customer",
        "shipping_merchant",
        "processing_fee",
        "commission",
        "payout_deduction",
    }


# --- each term moves the net by exactly its own amount -------------------------------------------


def base_case() -> tuple[Order, ContractRow]:
    order, row, _ = priced_orders()[0]
    return order, row


def test_ac1_the_platform_discount_is_added() -> None:
    order, row = base_case()
    more = replace(order, discount_platform_vnd=order.discount_platform_vnd + STEP)
    assert net_under_contract(more, row) - net_under_contract(order, row) == STEP


def test_ac1_the_customers_shipping_is_added() -> None:
    order, row = base_case()
    more = replace(order, shipping_customer_vnd=order.shipping_customer_vnd + STEP)
    assert net_under_contract(more, row) - net_under_contract(order, row) == STEP


def test_ac1_the_merchants_shipping_is_subtracted() -> None:
    order, row = base_case()
    more = replace(order, shipping_merchant_vnd=order.shipping_merchant_vnd + STEP)
    assert net_under_contract(order, row) - net_under_contract(more, row) == STEP


def test_ac1_the_fixed_processing_fee_is_subtracted() -> None:
    order, row = base_case()
    more = replace(row, fixed_fee_vnd=row.fixed_fee_vnd + STEP)
    assert net_under_contract(order, row) - net_under_contract(order, more) == STEP


def test_ac1_the_commission_is_subtracted() -> None:
    order, row = base_case()
    more = replace(row, commission_bps=row.commission_bps + 100)
    extra = pct(order.seller_basis_vnd, more.commission_bps) - pct(
        order.seller_basis_vnd, row.commission_bps
    )
    assert extra != 0
    assert net_under_contract(order, row) - net_under_contract(order, more) == extra


def test_ac1_the_payout_deduction_is_subtracted() -> None:
    order, row = base_case()
    more = replace(row, withholding_bps=row.withholding_bps + 100)
    extra = pct(order.seller_basis_vnd, more.withholding_bps) - pct(
        order.seller_basis_vnd, row.withholding_bps
    )
    assert extra != 0
    assert net_under_contract(order, row) - net_under_contract(order, more) == extra


def test_ac1_the_seller_basis_is_the_start_of_the_net() -> None:
    """With every rate and every amount but the seller basis at zero, the net is that basis."""
    order, row = base_case()
    plain_order = replace(
        order,
        seller_basis_vnd=250_000,
        discount_platform_vnd=0,
        shipping_customer_vnd=0,
        shipping_merchant_vnd=0,
        customer_payable_vnd=250_000,
    )
    free_row = replace(
        row, percent_bps=0, fixed_fee_vnd=0, commission_bps=0, payment_fee_bps=0, withholding_bps=0
    )
    assert net_under_contract(plain_order, free_row) == 250_000


# --- one formula in the core ---------------------------------------------------------------------


def functions_named(tree: ast.Module, name: str) -> list[ast.FunctionDef]:
    return [n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef) and n.name == name]


def test_ac1_the_price_capture_step_calls_the_function() -> None:
    tree = ast.parse((CORE / "forecast.py").read_text(encoding="utf-8"))
    (price_capture,) = functions_named(tree, "_price_capture")
    called = [
        n.func.id
        for n in ast.walk(price_capture)
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Name)
    ]
    assert "net_under_contract" in called


SHIPPING = "shipping_merchant_vnd"
# The order's amounts a net is built from; a statement that reads the shipping next to one of them
# could be a second net expression.
NET_FIELDS = frozenset(
    {
        "gmv_vnd",
        "seller_basis_vnd",
        "discount_platform_vnd",
        "discount_merchant_vnd",
        "shipping_customer_vnd",
        "customer_payable_vnd",
        "oms_paid_amount_vnd",
        "contractual_net_vnd",
    }
)


def _reads(tree: ast.AST) -> list[ast.Attribute]:
    return [n for n in ast.walk(tree) if isinstance(n, ast.Attribute) and n.attr == SHIPPING]


def _holds_read(node: ast.AST) -> bool:
    return bool(_reads(node))


def shipping_reads(source: str) -> list[int]:
    """The line of every read of the merchant's shipping in the source."""
    return [n.lineno for n in _reads(ast.parse(source))]


def shipping_misuse(source: str) -> list[str]:
    """What a file that only shows the merchant's shipping as a component must not do: use it as
    an operand of a subtraction or a negation, or read it in a statement that also reads the
    order's gross or net amounts."""
    tree = ast.parse(source)
    found: list[str] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Sub):
            if _holds_read(node.left) or _holds_read(node.right):
                found.append(f"line {node.lineno}: subtracted")
        elif isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub):
            if _holds_read(node.operand):
                found.append(f"line {node.lineno}: negated")
        elif isinstance(node, ast.AugAssign) and isinstance(node.op, ast.Sub):
            if _holds_read(node.value) or _holds_read(node.target):
                found.append(f"line {node.lineno}: subtracted")
        elif isinstance(node, ast.stmt) and _holds_read(node):
            mixed = {n.attr for n in ast.walk(node) if isinstance(n, ast.Attribute)} & NET_FIELDS
            # a compound statement holds its body; only a simple statement is one expression
            if mixed and not hasattr(node, "body"):
                found.append(f"line {node.lineno}: read with {sorted(mixed)}")
    return found


def core_shipping_problems(sources: dict[str, str]) -> list[str]:
    """The rule over a set of core files (name to source): `forecast.py` reads it once, inside
    `net_under_contract`; `measures.py` and `period_revenue.py` may show it as a component; no
    other file reads it."""
    problems: list[str] = []
    for name, source in sorted(sources.items()):
        lines = shipping_reads(source)
        if name == "forecast.py":
            (function,) = functions_named(ast.parse(source), "net_under_contract")
            inside = {n.lineno for n in ast.walk(function) if isinstance(n, ast.Attribute)}
            if len(lines) != 1 or lines[0] not in inside:
                problems.append(f"{name}: reads at {lines}, not once inside net_under_contract")
        elif name in ("measures.py", "period_revenue.py"):
            problems += [f"{name}: {why}" for why in shipping_misuse(source)]
        elif lines:
            problems.append(f"{name}: reads the merchant's shipping at {lines}")
    return problems


def core_sources() -> dict[str, str]:
    return {p.name: p.read_text(encoding="utf-8") for p in sorted(CORE.glob("*.py"))}


def test_ac1_the_merchants_shipping_is_netted_once_in_the_core_inside_the_function() -> None:
    """The net expression exists once: `forecast.py` reads the merchant's shipping once, inside
    `net_under_contract`. `measures.py` shows it as one component of the deductions, and
    `period_revenue.py` as one line of the revenue bridge; neither subtracts it, and no other core
    file reads it."""
    sources = core_sources()
    assert "measures.py" in sources and "forecast.py" in sources
    assert core_shipping_problems(sources) == []
    assert shipping_reads(sources["measures.py"])  # the component is still shown there


FORECAST_SRC = """
def net_under_contract(order, row):
    return order.seller_basis_vnd - order.shipping_merchant_vnd
"""
MEASURES_SRC = """
def parts(order, fees):
    total = fees.commission_vnd + order.shipping_merchant_vnd
    return Deductions(fees.commission_vnd, order.shipping_merchant_vnd, total)
"""


def test_ac1_the_checker_accepts_the_shape_of_the_core() -> None:
    assert core_shipping_problems({"forecast.py": FORECAST_SRC, "measures.py": MEASURES_SRC}) == []


def test_ac1_the_checker_refuses_a_measures_file_that_subtracts_the_shipping() -> None:
    for expression in (
        "order.seller_basis_vnd - order.shipping_merchant_vnd",
        "fees.total - (order.shipping_merchant_vnd + 1)",
        "-order.shipping_merchant_vnd",
        "order.shipping_merchant_vnd - fees.commission_vnd",
    ):
        measures = f"def f(order, fees):\n    return {expression}\n"
        problems = core_shipping_problems({"forecast.py": FORECAST_SRC, "measures.py": measures})
        assert problems, expression
    augmented = "def f(order):\n    total = 0\n    total -= order.shipping_merchant_vnd\n"
    assert core_shipping_problems({"forecast.py": FORECAST_SRC, "measures.py": augmented})


def test_ac1_the_checker_refuses_a_measures_file_that_reads_it_with_the_gross_amount() -> None:
    measures = "def f(order):\n    return order.seller_basis_vnd + order.shipping_merchant_vnd\n"
    problems = core_shipping_problems({"forecast.py": FORECAST_SRC, "measures.py": measures})
    assert problems and "seller_basis_vnd" in problems[0]


def test_ac1_the_checker_refuses_a_third_core_file_that_reads_it() -> None:
    third = "def f(order):\n    return order.shipping_merchant_vnd\n"
    sources = {"forecast.py": FORECAST_SRC, "measures.py": MEASURES_SRC, "other.py": third}
    assert core_shipping_problems(sources) == ["other.py: reads the merchant's shipping at [2]"]


def test_ac1_the_checker_refuses_a_forecast_that_reads_it_outside_the_function_or_twice() -> None:
    outside = FORECAST_SRC + "\ndef other(order):\n    return order.shipping_merchant_vnd\n"
    twice = FORECAST_SRC.replace(
        "return order.seller_basis_vnd - order.shipping_merchant_vnd",
        "return order.seller_basis_vnd - order.shipping_merchant_vnd - order.shipping_merchant_vnd",
    )
    for forecast in (outside, twice):
        assert core_shipping_problems({"forecast.py": forecast, "measures.py": MEASURES_SRC})
