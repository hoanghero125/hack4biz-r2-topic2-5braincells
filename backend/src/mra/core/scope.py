"""The only object any later stage receives: one merchant's records."""

from collections.abc import Mapping
from dataclasses import dataclass

from mra.core.records import (
    BankLine,
    CashDay,
    ContractRow,
    JournalLine,
    Merchant,
    Order,
    OrderId,
    Payment,
    ReceivableRow,
    Reference,
    Refund,
    Settlement,
    SettlementId,
    SettlementLine,
    Shipment,
)


@dataclass(frozen=True, slots=True)
class MerchantScope:
    """One merchant's records and the reference tables, and nothing else of the data set: the
    agent's tools read only through it, and the checker is given its record ids. Mappings are
    read-only views (`types.MappingProxyType`)."""

    merchant: Merchant
    orders: Mapping[OrderId, Order]
    payments: tuple[Payment, ...]
    settlements: Mapping[SettlementId, Settlement]
    settlement_lines: tuple[SettlementLine, ...]
    bank_lines: tuple[BankLine, ...]
    journal: tuple[JournalLine, ...]
    receivables: Mapping[OrderId, ReceivableRow]
    shipments: Mapping[OrderId, Shipment]
    refunds: tuple[Refund, ...]
    cash_days: tuple[CashDay, ...]
    contracts: tuple[ContractRow, ...]
    reference: Reference


def scope_record_ids(scope: MerchantScope) -> frozenset[str]:
    """Every identifier of a loaded record of this merchant, under the core's own evidence-reference
    convention (design 2.4): merchant, orders, payments, settlements, settlement lines, bank lines,
    journal ids, shipments, refunds, contract rows, and each cash day's business date in ISO form.
    Nothing is composed from an identifier."""
    return frozenset(
        (
            scope.merchant.merchant_id,
            *scope.orders,
            *(pay.payment_id for pay in scope.payments),
            *scope.settlements,
            *(line.line_id for line in scope.settlement_lines),
            *(line.statement_line_id for line in scope.bank_lines),
            *(line.journal_id for line in scope.journal),
            *(ship.shipment_id for ship in scope.shipments.values()),
            *(refund.refund_id for refund in scope.refunds),
            *(row.contract_id for row in scope.contracts),
            *(day.business_date.isoformat() for day in scope.cash_days),
        )
    )
