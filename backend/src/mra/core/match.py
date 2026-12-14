"""Links between records of one merchant (design 3.3)."""

from collections import defaultdict
from collections.abc import Mapping
from dataclasses import dataclass
from types import MappingProxyType

from mra.core.records import (
    BankLine,
    OrderId,
    Payment,
    PaymentId,
    Refund,
    SettlementId,
    SettlementLine,
    SettlementLineId,
)
from mra.core.scope import MerchantScope


@dataclass(frozen=True, slots=True)
class LinkConflict:
    """One payment whose gateway reference and OMS link name different orders (design 3.3, 3.5)."""

    payment_id: PaymentId
    gateway_order_id: OrderId  # the order the gateway reference names (the link followed)
    oms_order_id: OrderId  # the order `Payment.order_id` names (kept as evidence)


@dataclass(frozen=True, slots=True)
class MatchSet:
    """Payments by gateway reference and the other links of design 3.3.

    The first five fields are the links the forecast uses. The rest keep the OMS link beside the
    gateway link, the link-conflict facts, payout line to payment, payout to bank line, and
    refund to payment. A link that fails is listed, never guessed.
    """

    payments_by_order: Mapping[OrderId, tuple[Payment, ...]] = MappingProxyType({})
    order_of_payment: Mapping[PaymentId, OrderId] = MappingProxyType({})
    lines_by_txn: Mapping[str, tuple[SettlementLine, ...]] = MappingProxyType({})
    unattached: tuple[Payment, ...] = ()  # reference matches no order, or more than one
    shared_reference_orders: frozenset[OrderId] = frozenset()
    # OMS link, kept as evidence beside the gateway link: every payment of the merchant.
    oms_order_of_payment: Mapping[PaymentId, OrderId] = MappingProxyType({})
    payments_by_oms_order: Mapping[OrderId, tuple[Payment, ...]] = MappingProxyType({})
    # Link-conflict facts: a conflict per payment, and the orders on either side of it.
    link_conflicts: Mapping[PaymentId, LinkConflict] = MappingProxyType({})
    conflicts_by_order: Mapping[OrderId, tuple[LinkConflict, ...]] = MappingProxyType({})
    # Payout line to payment, by transaction id.
    payment_of_line: Mapping[SettlementLineId, PaymentId] = MappingProxyType({})
    lines_by_payment: Mapping[PaymentId, tuple[SettlementLine, ...]] = MappingProxyType({})
    lines_without_payment: tuple[SettlementLine, ...] = ()  # keyed lines that reach no payment
    # Payout (settlement) to bank line, by bank reference to end-to-end id.
    bank_line_of_settlement: Mapping[SettlementId, BankLine] = MappingProxyType({})
    settlements_without_bank_line: tuple[SettlementId, ...] = ()
    # Refund to payment, by payment id.
    refunds_by_payment: Mapping[PaymentId, tuple[Refund, ...]] = MappingProxyType({})
    refunds_without_payment: tuple[Refund, ...] = ()
    # Payments whose OMS link names an order outside this merchant's scope: no conflict is
    # recorded, so no finding can name an order of another merchant.
    oms_links_outside_scope: tuple[Payment, ...] = ()


def match_scope(scope: MerchantScope) -> MatchSet:
    """A payment belongs to the order whose trimmed `channel_order_ref` equals its trimmed
    `provider_order_ref`; `Payment.order_id` is not used for that. A payment whose reference
    matches no order or several orders is attached to none and listed as unattached. A blank
    reference matches nothing. The other links of design 3.3 are built beside it: the OMS link
    and its conflicts, payout line to payment by transaction id (a transaction id that no payment
    carries, or that several carry, reaches no payment), payout to bank line by bank reference
    (likewise), and refund to payment by payment id. A payment of another merchant is ignored. A
    payment whose OMS link names an order outside the scope is listed apart and is no conflict."""
    orders_by_ref: defaultdict[str, list[OrderId]] = defaultdict(list)
    for order in scope.orders.values():
        if order.channel_order_ref:
            orders_by_ref[order.channel_order_ref].append(order.order_id)
    shared = frozenset(i for ids in orders_by_ref.values() if len(ids) > 1 for i in ids)
    payments = tuple(p for p in scope.payments if p.merchant_id == scope.merchant.merchant_id)
    by_order: defaultdict[OrderId, list[Payment]] = defaultdict(list)
    order_of: dict[PaymentId, OrderId] = {}
    unattached: list[Payment] = []
    by_oms: defaultdict[OrderId, list[Payment]] = defaultdict(list)
    conflicts: dict[PaymentId, LinkConflict] = {}
    outside: list[Payment] = []
    for payment in payments:
        by_oms[payment.order_id].append(payment)
        ids = orders_by_ref.get(payment.provider_order_ref, [])
        if len(ids) == 1:
            by_order[ids[0]].append(payment)
            order_of[payment.payment_id] = ids[0]
            if payment.order_id not in scope.orders:
                outside.append(payment)
            elif payment.order_id != ids[0]:
                conflicts[payment.payment_id] = LinkConflict(
                    payment.payment_id, ids[0], payment.order_id
                )
        else:
            unattached.append(payment)
    conflicts_by_order: defaultdict[OrderId, list[LinkConflict]] = defaultdict(list)
    for conflict in conflicts.values():
        conflicts_by_order[conflict.gateway_order_id].append(conflict)
        conflicts_by_order[conflict.oms_order_id].append(conflict)
    by_txn: defaultdict[str, list[SettlementLine]] = defaultdict(list)
    for line in scope.settlement_lines:
        if line.provider_txn_id is not None:
            by_txn[line.provider_txn_id].append(line)
    payments_by_txn: defaultdict[str, list[Payment]] = defaultdict(list)
    for payment in payments:
        if payment.provider_txn_id is not None:
            payments_by_txn[payment.provider_txn_id].append(payment)
    payment_of_line: dict[SettlementLineId, PaymentId] = {}
    by_payment: defaultdict[PaymentId, list[SettlementLine]] = defaultdict(list)
    orphans: list[SettlementLine] = []
    for line in scope.settlement_lines:
        owners = payments_by_txn.get(line.provider_txn_id or "", [])
        if line.provider_txn_id is None:
            continue
        if len(owners) == 1:
            payment_of_line[line.line_id] = owners[0].payment_id
            by_payment[owners[0].payment_id].append(line)
        else:
            orphans.append(line)
    banks_by_reference: defaultdict[str, list[BankLine]] = defaultdict(list)
    for bank in scope.bank_lines:
        if bank.end_to_end_id is not None:
            banks_by_reference[bank.end_to_end_id].append(bank)
    bank_of: dict[SettlementId, BankLine] = {}
    no_bank: list[SettlementId] = []
    for settlement_id, settlement in scope.settlements.items():
        banks = banks_by_reference.get(settlement.bank_reference, [])
        if len(banks) == 1:
            bank_of[settlement_id] = banks[0]
        else:
            no_bank.append(settlement_id)
    payment_ids = {payment.payment_id for payment in payments}
    refunds_by_payment: defaultdict[PaymentId, list[Refund]] = defaultdict(list)
    lost_refunds: list[Refund] = []
    for refund in scope.refunds:
        if refund.payment_id in payment_ids:
            refunds_by_payment[refund.payment_id].append(refund)
        else:
            lost_refunds.append(refund)
    return MatchSet(
        payments_by_order=MappingProxyType({k: tuple(v) for k, v in by_order.items()}),
        order_of_payment=MappingProxyType(order_of),
        lines_by_txn=MappingProxyType({k: tuple(v) for k, v in by_txn.items()}),
        unattached=tuple(unattached),
        shared_reference_orders=shared,
        oms_order_of_payment=MappingProxyType({p.payment_id: p.order_id for p in payments}),
        payments_by_oms_order=MappingProxyType({k: tuple(v) for k, v in by_oms.items()}),
        link_conflicts=MappingProxyType(conflicts),
        conflicts_by_order=MappingProxyType({k: tuple(v) for k, v in conflicts_by_order.items()}),
        payment_of_line=MappingProxyType(payment_of_line),
        lines_by_payment=MappingProxyType({k: tuple(v) for k, v in by_payment.items()}),
        lines_without_payment=tuple(orphans),
        bank_line_of_settlement=MappingProxyType(bank_of),
        settlements_without_bank_line=tuple(no_bank),
        refunds_by_payment=MappingProxyType({k: tuple(v) for k, v in refunds_by_payment.items()}),
        refunds_without_payment=tuple(lost_refunds),
        oms_links_outside_scope=tuple(outside),
    )
