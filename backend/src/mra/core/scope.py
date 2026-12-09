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
    """Mappings are read-only views (`types.MappingProxyType`)."""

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
