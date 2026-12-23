"""The core's period revenue as the contract's answer.

This module maps values: a core figure becomes a field of the same meaning. It holds no rule and
computes nothing; every figure comes from `mra.core.period_revenue`.
"""

from mra.api.schemas import (
    BankCreditBridge,
    BridgeAmount,
    CreditReconcilingAmount,
    CreditReconcilingLine,
    LabelCode,
    NonSalesCredit,
    NonSalesCreditKind,
    OrderRevenue,
    PeriodRevenue,
    RevenueBridge,
    RevenueBridgeLine,
)
from mra.core import period_revenue as core


def order_of(order: core.OrderBridge) -> OrderRevenue:
    return OrderRevenue(
        order_id=order.order_id,
        channel=order.channel,
        order_date=order.order_date,
        standing=order.standing,
        lines=[
            BridgeAmount(
                line=RevenueBridgeLine(line.value),
                amount_vnd=order.lines[line],
                labels=[LabelCode(label.value) for label in order.labels.get(line, ())],
            )
            for line in core.BridgeLine
            if order.lines[line] != 0
        ],
        gross_revenue_vnd=order.gross_vnd,
    )


def bridge_of(bridge: core.RevenueBridge) -> RevenueBridge:
    return RevenueBridge(
        key=bridge.key,
        orders=bridge.orders,
        standing_orders=bridge.standing_orders,
        lines=[
            BridgeAmount(
                line=RevenueBridgeLine(line.value),
                amount_vnd=bridge.lines[line],
                labels=[LabelCode(label.value) for label in bridge.labels[line]],
            )
            for line in core.BridgeLine
        ],
        gross_revenue_vnd=bridge.gross_vnd,
    )


def credits_of(credits: core.BankCredits) -> BankCreditBridge:
    return BankCreditBridge(
        total_credits_vnd=credits.total_credits_vnd,
        sales_credits_vnd=credits.sales_credits_vnd,
        sales_credit_lines=credits.sales_credit_lines,
        non_sales_credits_vnd=credits.non_sales_vnd,
        items=[
            NonSalesCredit(
                statement_line_id=c.statement_line_id,
                kind=NonSalesCreditKind(c.kind.value),
                amount_vnd=c.amount_vnd,
                booking_date=c.booking_date,
                needs_verification=c.needs_verification,
                candidate_order_ids=list(c.candidates),
            )
            for c in credits.non_sales
        ],
        reconciling=[
            CreditReconcilingAmount(
                line=CreditReconcilingLine(line.value), amount_vnd=credits.reconciling[line]
            )
            for line in core.CreditToReceived
        ],
        sales_received_vnd=credits.sales_credits_vnd + sum(credits.reconciling.values()),
    )


def period_revenue_of(merchant_id: str, period: core.PeriodRevenue) -> PeriodRevenue:
    return PeriodRevenue(
        merchant_id=merchant_id,
        period_from=period.period_from,
        period_to=period.period_to,
        channels=[bridge_of(bridge) for bridge in period.by_channel.values()],
        total=bridge_of(period.total),
        orders=[order_of(order) for order in period.orders],
        bank_credits=credits_of(period.credits),
    )
