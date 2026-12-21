"""The ties the period revenue bridge must keep, written once for the mini data set and the
organisers' package.

Every expectation is read from somewhere other than the module under test: the gross revenue from
the orders' own prices, the money figures from the Analyze measures, the bank credits from the
statement lines. Nothing here calls the bridge to work out what the bridge should say.
"""

from collections import defaultdict

from mra.core.measures import MeasureTotals, merchant_measures
from mra.core.params import RuleParams
from mra.core.period_revenue import BridgeLine, CreditToReceived, RevenueBridge, period_revenue
from mra.core.pipeline import MerchantRun
from mra.core.scope import MerchantScope

# A sale that no longer stands (data dictionary, `fulfillment_status`).
GONE = ("cancelled", "returned")


def standing_seller_basis(scope: MerchantScope) -> tuple[dict[str, int], int]:
    """The seller basis of every order whose sale stands, by channel and in all."""
    by_channel: dict[str, int] = defaultdict(int)
    for order in scope.orders.values():
        if order.fulfillment_status not in GONE:
            by_channel[order.channel_code] += order.seller_basis_vnd
    return dict(by_channel), sum(by_channel.values())


def tie_failures(scope: MerchantScope, run: MerchantRun, p: RuleParams) -> list[str]:
    """Every way the merchant's bridge fails to tie; empty when it ties."""
    found: list[str] = []
    result = period_revenue(scope, run, p)
    measures = merchant_measures(scope, run, p)
    gross_by_channel, gross = standing_seller_basis(scope)
    groups: list[tuple[str, RevenueBridge | None, MeasureTotals, int]] = [
        ("ALL", result.total, measures.total, gross)
    ]
    for key, totals in measures.by_channel.items():
        groups.append((key, result.by_channel.get(key), totals, gross_by_channel.get(key, 0)))
    if set(result.by_channel) != set(measures.by_channel):
        found.append(f"channels {sorted(result.by_channel)} != {sorted(measures.by_channel)}")
    for key, bridge, totals, expected_gross in groups:
        if bridge is None:
            found.append(f"{key}: no bridge")
            continue
        lines = bridge.lines
        checks = {
            "lines add up to the gross": sum(lines.values()) == bridge.gross_vnd,
            "gross is the standing orders' seller basis": bridge.gross_vnd == expected_gross,
            "sales received is the measures' money received": lines[BridgeLine.SALES_RECEIVED]
            == totals.received_vnd,
            "on the way is the measures' on-the-way amount": lines[BridgeLine.ON_THE_WAY]
            == totals.on_the_way.amount.total_vnd,
            "open owed is the measures' owed": lines[BridgeLine.OPEN_OWED] == totals.owed.total_vnd,
            "open held is the measures' held, negative": lines[BridgeLine.OPEN_HELD]
            == -totals.held.total_vnd,
            "received + on the way + owed + held is the measures' entitlement": lines[
                BridgeLine.SALES_RECEIVED
            ]
            + lines[BridgeLine.ON_THE_WAY]
            + lines[BridgeLine.OPEN_OWED]
            + lines[BridgeLine.OPEN_HELD]
            == totals.earned.total_vnd,
            "orders counted": bridge.orders == totals.orders,
        }
        found += [f"{key}: {name}" for name, ok in checks.items() if not ok]
    for line in BridgeLine:
        across = sum(b.lines[line] for b in result.by_channel.values())
        if across != result.total.lines[line]:
            found.append(f"{line}: channels add up to {across}, not {result.total.lines[line]}")

    credits = result.credits
    positive = [line for line in scope.bank_lines if line.amount_vnd > 0]
    listed = {c.statement_line_id for c in credits.non_sales}
    c = measures.credits
    bank_checks = {
        "total credits are the statement's positive lines": credits.total_credits_vnd
        == sum(line.amount_vnd for line in positive),
        "sales credits are the measures' sales credits": credits.sales_credits_vnd
        == c.sales_credits_vnd,
        "non-sales credits are interest, top-ups and other credits": credits.non_sales_vnd
        == c.bank_interest_vnd + c.owner_topups_vnd + c.other_credits_vnd,
        "sales + non-sales is the total": credits.sales_credits_vnd + credits.non_sales_vnd
        == credits.total_credits_vnd,
        "non-sales lines add up": credits.non_sales_vnd
        == sum(x.amount_vnd for x in credits.non_sales),
        "every non-sales line is a credit of the statement": listed
        <= {line.statement_line_id for line in positive},
        "sales lines + non-sales lines are every credit": credits.sales_credit_lines + len(listed)
        == len(positive),
        "sales credits and their reconciling lines come to the sales money received": (
            credits.sales_credits_vnd + sum(credits.reconciling.values())
            == result.total.lines[BridgeLine.SALES_RECEIVED]
            == measures.total.received_vnd
        ),
        "the reconciliation names every line": set(credits.reconciling) == set(CreditToReceived),
    }
    found += [f"bank: {name}" for name, ok in bank_checks.items() if not ok]
    return found
