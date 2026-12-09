"""Links between records of one merchant. Only the links the forecast needs."""

from collections import defaultdict
from collections.abc import Mapping
from dataclasses import dataclass
from types import MappingProxyType

from mra.core.records import OrderId, Payment, PaymentId, SettlementLine
from mra.core.scope import MerchantScope


@dataclass(frozen=True, slots=True)
class MatchSet:
    """Payments by gateway reference and payout lines by transaction id; more links can be added."""

    payments_by_order: Mapping[OrderId, tuple[Payment, ...]] = MappingProxyType({})
    order_of_payment: Mapping[PaymentId, OrderId] = MappingProxyType({})
    lines_by_txn: Mapping[str, tuple[SettlementLine, ...]] = MappingProxyType({})
    unattached: tuple[Payment, ...] = ()  # reference matches no order, or more than one
    shared_reference_orders: frozenset[OrderId] = frozenset()


def match_scope(scope: MerchantScope) -> MatchSet:
    """A payment belongs to the order whose trimmed `channel_order_ref` equals its trimmed
    `provider_order_ref`; `Payment.order_id` is not used. A payment whose reference matches no
    order or several orders is attached to none and listed as unattached. A blank reference
    matches nothing."""
    orders_by_ref: defaultdict[str, list[OrderId]] = defaultdict(list)
    for order in scope.orders.values():
        if order.channel_order_ref:
            orders_by_ref[order.channel_order_ref].append(order.order_id)
    shared = frozenset(i for ids in orders_by_ref.values() if len(ids) > 1 for i in ids)
    by_order: defaultdict[OrderId, list[Payment]] = defaultdict(list)
    order_of: dict[PaymentId, OrderId] = {}
    unattached: list[Payment] = []
    for payment in scope.payments:
        ids = orders_by_ref.get(payment.provider_order_ref, [])
        if len(ids) == 1:
            by_order[ids[0]].append(payment)
            order_of[payment.payment_id] = ids[0]
        else:
            unattached.append(payment)
    by_txn: defaultdict[str, list[SettlementLine]] = defaultdict(list)
    for line in scope.settlement_lines:
        if line.provider_txn_id is not None:
            by_txn[line.provider_txn_id].append(line)
    return MatchSet(
        payments_by_order=MappingProxyType({k: tuple(v) for k, v in by_order.items()}),
        order_of_payment=MappingProxyType(order_of),
        lines_by_txn=MappingProxyType({k: tuple(v) for k, v in by_txn.items()}),
        unattached=tuple(unattached),
        shared_reference_orders=shared,
    )
