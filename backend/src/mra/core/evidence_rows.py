"""The source values of the records that prove an order's findings: when each happened, its amount,
the partner's own reference and its state.

Every value is the package's own, read from the merchant's scope; nothing is computed except which
of its figures a book row stands for. No payer, no counterparty and no description is read. A
missing credit is not a record: `missing_credit` states it as what was expected and by when.
"""

from dataclasses import dataclass
from datetime import date, datetime, time
from enum import StrEnum

from mra.core.bank_lines import BankLineClass, BankLineKind, payouts_named_by_bank_lines
from mra.core.calendar import local_time
from mra.core.classify import (
    COD_NOT_REMITTED,
    PROVIDER_HOLD,
    SETTLEMENT_LATE,
    EvidenceRef,
)
from mra.core.entitlement import MoneyLabel
from mra.core.evidence import (
    REFUND_COMPLETED_STATUS,
    REMITTANCE_PENDING_STATUS,
    OrderEvidence,
)
from mra.core.records import (
    PACKAGE_TZ,
    BankLine,
    CashDay,
    ContractRow,
    OrderId,
    Payment,
    ReceivableRow,
    Refund,
    SettlementLine,
    Shipment,
)
from mra.core.scope import MerchantScope
from mra.core.sizing import OrderAssessment

AWAITED_CREDIT_CODES = frozenset({SETTLEMENT_LATE, COD_NOT_REMITTED, PROVIDER_HOLD})
"""The causes whose finding is that a credit never came: their date has passed and no payout line
and no bank credit exists, so no record can be cited for it."""


TRAIL = (
    "order",
    "payment",
    "shipment",
    "settlement_line",
    "bank_statement",
    "refund",
    "cash_day",
    "receivable",
    "contract",
)
"""The order the records are read in: the sale, the money on its way, the books, the contract."""


class RecordStatus(StrEnum):
    """What state a record is in, or what kind of line it is, in one word."""

    # an order
    DELIVERED = "DELIVERED"
    IN_TRANSIT = "IN_TRANSIT"
    CANCELLED = "CANCELLED"
    RETURNED = "RETURNED"
    # a payment
    SUCCESS = "SUCCESS"
    PARTIAL = "PARTIAL"
    PENDING = "PENDING"
    COLLECTED_BY_CARRIER = "COLLECTED_BY_CARRIER"
    HELD = "HELD"
    FAILED = "FAILED"
    # a payout line
    SALE = "SALE"
    PAYMENT_FEE = "PAYMENT_FEE"
    COMMISSION = "COMMISSION"
    WITHHOLDING = "WITHHOLDING"
    SHIPPING_FEE = "SHIPPING_FEE"
    PLATFORM_SUBSIDY = "PLATFORM_SUBSIDY"
    REFUND = "REFUND"
    PENALTY = "PENALTY"
    ADJUSTMENT = "ADJUSTMENT"
    # a bank line
    PAYOUT = "PAYOUT"
    CUSTOMER_TRANSFER = "CUSTOMER_TRANSFER"
    ACQUIRER_DEBIT = "ACQUIRER_DEBIT"
    BANK_INTEREST = "BANK_INTEREST"
    BANK_FEE = "BANK_FEE"
    OWNER_TOPUP = "OWNER_TOPUP"
    OTHER = "OTHER"
    # the cash a carrier collected
    COD_REMITTED = "COD_REMITTED"
    COD_NOT_REMITTED = "COD_NOT_REMITTED"
    # a refund
    REFUND_COMPLETED = "REFUND_COMPLETED"
    REFUND_PENDING = "REFUND_PENDING"
    # a contract row, on the date the order's clock started
    IN_FORCE = "IN_FORCE"
    ENDED = "ENDED"
    # a book row, by the figure it shows
    OPEN_RECEIVABLE = "OPEN_RECEIVABLE"
    BOOKED_LIABILITY = "BOOKED_LIABILITY"
    BOOKED_REVENUE = "BOOKED_REVENUE"
    # a drawer count
    CASH_SHORT = "CASH_SHORT"
    CASH_OVER = "CASH_OVER"
    CASH_EVEN = "CASH_EVEN"


@dataclass(frozen=True, slots=True)
class EvidenceRow:
    """One record of the trail. A record with a date and no hour is at 00:00 package time.
    `partner_ref` is the reference the other party knows it by."""

    table: str
    record_id: str
    occurred_at: datetime | None
    amount_vnd: int | None
    partner_ref: str | None
    status: RecordStatus | None


@dataclass(frozen=True, slots=True)
class MissingCredit:
    """The credit the bank statement does not show: what was expected and the contract's date for it
    (the days of grace after it are not part of that date), with the labels of the figure."""

    expected_vnd: int
    due_date: date
    labels: tuple[MoneyLabel, ...]


def _day(day: date) -> datetime:
    return datetime.combine(day, time(), PACKAGE_TZ)


def _word(value: str) -> RecordStatus | None:
    """The package's own state word; `None` for one this module does not know."""
    try:
        return RecordStatus(value.upper())
    except ValueError:
        return None


Values = tuple[datetime | None, int | None, str | None, RecordStatus | None]


class EvidenceTrail:
    """The evidence rows of one merchant's orders, looked up in its scope."""

    def __init__(self, scope: MerchantScope, bank_lines: tuple[BankLineClass, ...]) -> None:
        self._orders = scope.orders
        self._payments: dict[str, Payment] = {p.payment_id: p for p in scope.payments}
        self._lines: dict[str, SettlementLine] = {x.line_id: x for x in scope.settlement_lines}
        self._payouts = scope.settlements
        self._named_payouts = payouts_named_by_bank_lines(scope)
        self._bank: dict[str, BankLine] = {x.statement_line_id: x for x in scope.bank_lines}
        self._bank_kinds: dict[str, BankLineKind] = {
            x.statement_line_id: x.kind for x in bank_lines
        }
        self._shipments: dict[str, Shipment] = {x.shipment_id: x for x in scope.shipments.values()}
        self._contracts: dict[str, ContractRow] = {x.contract_id: x for x in scope.contracts}
        self._books = scope.receivables
        self._refunds: dict[str, Refund] = {x.refund_id: x for x in scope.refunds}
        self._cash_days: dict[str, CashDay] = {
            x.business_date.isoformat(): x for x in scope.cash_days
        }

    def rows(self, a: OrderAssessment, ev: OrderEvidence) -> tuple[EvidenceRow, ...]:
        """Every record the order's findings cite and the payout and bank lines of its own money,
        or on an order with no finding the records of its own sale and money, each once, with the
        shipment of a cash-on-delivery order, its book row and the contract row its amount due is
        priced on. They come in the order of `TRAIL`. A record is named by its table and its id:
        two tables may give a row the same id."""
        refs = self._own_records(ev)
        if a.findings:
            money = ("settlement_line", "bank_statement")
            refs = [
                *(ref for ref in refs if ref.table in money),
                *(ref for finding in a.findings for ref in finding.evidence),
            ]
        if ev.shipment is not None and ev.shipment.cod_amount_vnd > 0:
            refs.append(EvidenceRef("shipment", ev.shipment.shipment_id))
        order_id, contract_id = ev.order.order_id, ev.forecast.contract_id
        if order_id in self._books:
            refs.append(EvidenceRef("receivable", order_id))
        if contract_id is not None:
            refs.append(EvidenceRef("contract", contract_id))
        return tuple(
            EvidenceRow(ref.table, ref.record_id, *self._values(ref, ev))
            for ref in sorted(dict.fromkeys(refs), key=lambda ref: TRAIL.index(ref.table))
        )

    def _own_records(self, ev: OrderEvidence) -> list[EvidenceRef]:
        """The order, its payments and refunds, its payout lines and the bank lines of its money:
        the credit of each of those payouts, a tied debit and a matched transfer."""
        paid = {line.settlement_id for line in ev.payout_lines}
        credits = [
            line_id
            for line_id, payouts in self._named_payouts.items()
            if len(payouts) == 1 and payouts[0] in paid
        ]
        tied = [*ev.tied_bank_debits]
        if ev.matched_transfer is not None:
            tied.append(ev.matched_transfer)
        return [
            EvidenceRef("order", ev.order.order_id),
            *(EvidenceRef("payment", pay.payment_id) for pay in ev.payments),
            *(EvidenceRef("settlement_line", line.line_id) for line in ev.payout_lines),
            *(EvidenceRef("bank_statement", line_id) for line_id in credits),
            *(EvidenceRef("bank_statement", fact.statement_line_id) for fact in tied),
            *(EvidenceRef("refund", refund.refund_id) for refund in ev.refunds),
        ]

    def _values(self, ref: EvidenceRef, ev: OrderEvidence) -> Values:
        """When, how much, the partner's reference and the state, of the row a reference names."""
        match ref.table:
            case "order":
                order = self._orders[OrderId(ref.record_id)]
                return (
                    local_time(order.order_time),
                    order.customer_payable_vnd,
                    order.channel_order_ref or None,
                    _word(order.fulfillment_status),
                )
            case "payment":
                pay = self._payments[ref.record_id]
                return (
                    local_time(pay.completed_at or pay.initiated_at),
                    pay.amount_vnd,
                    pay.provider_txn_id,
                    _word(pay.status),
                )
            case "settlement_line":
                line = self._lines[ref.record_id]
                payout = self._payouts[line.settlement_id]
                return (
                    _day(payout.settlement_date),
                    line.amount_vnd,
                    line.provider_txn_id or payout.bank_reference,
                    _word(line.line_type),
                )
            case "bank_statement":
                credit = self._bank[ref.record_id]
                kind = self._bank_kinds[ref.record_id]
                return (_day(credit.booking_date), credit.amount_vnd, credit.bank_ref, _word(kind))
            case "shipment":
                shipment = self._shipments[ref.record_id]
                return (
                    None if shipment.delivered_at is None else local_time(shipment.delivered_at),
                    shipment.cod_amount_vnd,
                    shipment.tracking_no,
                    RecordStatus.COD_NOT_REMITTED
                    if shipment.remittance_status == REMITTANCE_PENDING_STATUS
                    else RecordStatus.COD_REMITTED,
                )
            case "contract":
                row = self._contracts[ref.record_id]
                return (_day(row.effective_from), None, None, _contract_status(row, ev))
            case "receivable":
                book = self._books[OrderId(ref.record_id)]
                amount, status = _book_figure(book)
                return (local_time(book.updated_at), amount, None, status)
            case "refund":
                refund = self._refunds[ref.record_id]
                return (
                    local_time(refund.completed_at or refund.requested_at),
                    refund.amount_vnd,
                    refund.provider_refund_id,
                    RecordStatus.REFUND_COMPLETED
                    if refund.status == REFUND_COMPLETED_STATUS
                    else RecordStatus.REFUND_PENDING,
                )
            case "cash_day":
                day = self._cash_days[ref.record_id]
                return (_day(day.business_date), day.variance_vnd, None, _drawer_status(day))
        raise KeyError(ref.table)


def _contract_status(row: ContractRow, ev: OrderEvidence) -> RecordStatus | None:
    """Whether the row was in force on the date the order's clock started: the row the forecast
    priced the order on is, and the fee comparison says it of the others."""
    if row.contract_id == ev.forecast.contract_id:
        return RecordStatus.IN_FORCE
    for fee in ev.fee_comparisons:
        if fee.contract_id == row.contract_id:
            if fee.in_force:
                return RecordStatus.IN_FORCE
            return RecordStatus.ENDED if fee.superseded else None
    return None


def _book_figure(book: ReceivableRow) -> tuple[int, RecordStatus]:
    """The figure of a book row that is still open: the receivable, else the liability (3387), else
    the revenue the books carry."""
    if book.open_ar_vnd:
        return book.open_ar_vnd, RecordStatus.OPEN_RECEIVABLE
    if book.liability_3387_vnd:
        return book.liability_3387_vnd, RecordStatus.BOOKED_LIABILITY
    return book.revenue_511_vnd, RecordStatus.BOOKED_REVENUE


def _drawer_status(day: CashDay) -> RecordStatus:
    if day.variance_vnd < 0:
        return RecordStatus.CASH_SHORT
    return RecordStatus.CASH_OVER if day.variance_vnd > 0 else RecordStatus.CASH_EVEN


def missing_credit(a: OrderAssessment, ev: OrderEvidence) -> MissingCredit | None:
    """The credit whose absence is the finding; `None` when no finding of the order is one."""
    expected = next(
        (
            finding.explanatory_amount_vnd
            for finding in a.findings
            if finding.code in AWAITED_CREDIT_CODES
        ),
        None,
    )
    due = ev.forecast.expected_payout_date or (
        None if ev.projection is None else ev.projection.expected_payout_date
    )
    if expected is None or due is None:
        return None
    return MissingCredit(expected, due, a.labels)
