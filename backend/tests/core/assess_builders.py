"""Builders for the assessment tests: synthetic merchants in the package's schema.

Every value is invented. Identifiers are opaque and carry no pattern a rule could use. The
contracts used: provider PAYX (one row, 150 bps, SLA 1 business day), provider PAYS (110 bps until
14 October 2026, 150 bps from 15 October), carrier CARR cash on delivery (150 bps plus 11,000,
SLA 3 business days). Calendar: 2 September 2026 is the one holiday, the cut-off date is
2 December 2026, the grace is one business day.
"""

import csv
import functools
import random
import time
from collections.abc import Callable, Iterable, Iterator, Mapping
from dataclasses import dataclass, field, is_dataclass, replace
from datetime import date, datetime
from enum import Enum
from pathlib import Path
from types import MappingProxyType
from typing import Any

from mra.core.classify import find_causes
from mra.core.evidence import OrderEvidence, build_evidence
from mra.core.forecast import Forecast, forecast_order, forecast_scope
from mra.core.loader import Dataset, load_dataset
from mra.core.match import MatchSet, match_scope
from mra.core.params import DEFAULT_PARAMS, RuleParams
from mra.core.pipeline import AssuranceRun, MerchantRun, run_all, run_merchant
from mra.core.records import (
    BankLine,
    BankLineId,
    MerchantId,
    Order,
    OrderId,
    Payment,
    ReceivableRow,
    Reference,
    Refund,
    RefundId,
    RootCause,
    Settlement,
    SettlementId,
    SettlementLine,
    SettlementLineId,
    Shipment,
    ShipmentId,
)
from mra.core.scope import MerchantScope
from tests.core.test_ac_forecast import MID, at, make_contract, make_order, make_payment, make_scope

PAYABLE = 100_000
NET_GATE = 98_500  # 100,000 less 150 bps
NET_COD = 87_500  # 100,000 less 150 bps and 11,000

# --- the catalogue: the same values as the package's, for the codes used here ---------------------

REAL_LIKE = {
    "NONE": (False, "none", None),
    "IN_TRANSIT": (False, "in_transit", None),
    "FEE_NOT_ACCRUED": (True, "accounting", "merchant_finance"),
    "FEE_OVERCHARGE": (True, "at_risk", "payment_ops"),
    "STALE_FEE_SCHEDULE": (True, "accounting", "merchant_finance"),
    "SETTLEMENT_LATE": (True, "at_risk", "payment_ops"),
    "REFUND_NOT_SYNCED": (True, "accounting", "merchant_finance"),
    "COD_NOT_REMITTED": (True, "at_risk", "carrier_ops"),
    "TRANSFER_UNMATCHED": (True, "unapplied", "bank_recon"),
    "DUPLICATE_CAPTURE": (True, "excess", "payment_ops"),
    "PARTIAL_PAYMENT": (True, "at_risk", "merchant_finance"),
    "PLATFORM_SUBSIDY_MISSING": (True, "accounting", "merchant_finance"),
    "COMMISSION_NOT_ACCRUED": (True, "accounting", "merchant_finance"),
    "PROVIDER_HOLD": (True, "at_risk", "payment_ops"),
    "SHIPPING_OMITTED": (True, "at_risk", "payment_ops"),
    "CHARGEBACK": (True, "realized", "payment_ops"),
    "CANCEL_NOT_REFUNDED": (True, "excess", "merchant_finance"),
    "ORDER_MAPPING_ERROR": (True, "allocation", "payment_ops"),
    "FALSE_PAYMENT_SUCCESS": (True, "at_risk", "payment_ops"),
    "CASH_DRAWER_SHORT": (True, "realized", "store_ops"),
    "WITHHOLDING_NOT_ACCRUED": (True, "accounting", "merchant_finance"),
    "PAYOUT_NETTING": (True, "at_risk", "marketplace_ops"),
}


def make_catalogue(table: Mapping[str, tuple[bool, str, str | None]]) -> tuple[RootCause, ...]:
    return tuple(
        RootCause(
            root_cause_code=code,
            is_exception=is_exception,
            difficulty="n/a",
            loss_stage=stage,
            default_owner=owner,
            name_vi=f"name of {code}",
            definition_vi=f"definition of {code}",
            default_action_vi=f"action for {code}",
        )
        for code, (is_exception, stage, owner) in table.items()
    )


CATALOGUE = make_catalogue(REAL_LIKE)
FLIPPED_CATALOGUE = make_catalogue(
    {code: (not row[0], "other_stage", "other_owner") for code, row in REAL_LIKE.items()}
)

# --- a merchant under construction ---------------------------------------------------------------


@dataclass
class World:
    """Records of one synthetic merchant, added by the scenario functions below."""

    orders: list[Order] = field(default_factory=list)
    payments: list[Payment] = field(default_factory=list)
    lines: list[SettlementLine] = field(default_factory=list)
    settlements: list[Settlement] = field(default_factory=list)
    bank: list[BankLine] = field(default_factory=list)
    receivables: list[ReceivableRow] = field(default_factory=list)
    shipments: list[Shipment] = field(default_factory=list)
    refunds: list[Refund] = field(default_factory=list)

    def __post_init__(self) -> None:
        self.contracts = [
            make_contract(
                "K-PAYX",
                provider_code="PAYX",
                method_code="GATE",
                percent_bps=150,
                sla_business_days=1,
            ),
            make_contract(
                "K-PAYS-OLD",
                provider_code="PAYS",
                method_code="GATE",
                percent_bps=110,
                effective_to=date(2026, 10, 14),
            ),
            make_contract(
                "K-PAYS-NEW",
                provider_code="PAYS",
                method_code="GATE",
                percent_bps=150,
                effective_from=date(2026, 10, 15),
            ),
            make_contract(
                "K-CARR",
                provider_code="CARR",
                method_code="COD",
                percent_bps=150,
                fixed_fee_vnd=11_000,
                sla_business_days=3,
            ),
        ]

    def scope(self, catalogue: tuple[RootCause, ...] = CATALOGUE) -> MerchantScope:
        base = make_scope(self.orders, self.payments, self.contracts)
        return replace(
            base,
            settlements=MappingProxyType({s.settlement_id: s for s in self.settlements}),
            settlement_lines=tuple(self.lines),
            bank_lines=tuple(self.bank),
            receivables=MappingProxyType({r.order_id: r for r in self.receivables}),
            shipments=MappingProxyType({s.order_id: s for s in self.shipments}),
            refunds=tuple(self.refunds),
            reference=Reference(sla_policies=(), root_causes=catalogue, accounts=()),
        )

    def payout(
        self,
        settlement_id: str,
        items: list[tuple[Payment, int, int]],
        day: date,
        refund_lines: list[tuple[Payment, int]] | None = None,
    ) -> None:
        """One settlement with a sale line and a fee line per `(payment, sale, fee)`."""
        refund_lines = refund_lines or []
        sid = SettlementId(settlement_id)
        n = 0
        net = 0
        for payment, sale, fee in items:
            for kind, amount in (("sale", sale), ("payment_fee", -fee)):
                n += 1
                net += amount
                self.lines.append(self._line(sid, n, payment, kind, amount))
        for payment, amount in refund_lines:
            n += 1
            net += amount
            self.lines.append(self._line(sid, n, payment, "refund", amount))
        reference = f"E2E-{settlement_id}"
        self.settlements.append(
            Settlement(
                settlement_id=sid,
                merchant_id=MID,
                provider_code=items[0][0].provider_code,
                settlement_date=day,
                status="paid",
                gross_credit_vnd=net,
                gross_debit_vnd=0,
                net_vnd=net,
                bank_reference=reference,
                paid_out_at=at(day.year, day.month, day.day, 17, 30),
            )
        )
        self.bank.append(
            BankLine(
                statement_line_id=BankLineId(f"BL-{settlement_id}"),
                merchant_id=MID,
                bank_name="BANK",
                booking_date=day,
                value_date=day,
                amount_vnd=net,
                balance_after_vnd=net,
                bank_ref=f"BR-{settlement_id}",
                end_to_end_id=reference,
            )
        )

    def _line(
        self, sid: SettlementId, n: int, payment: Payment, kind: str, amount: int
    ) -> SettlementLine:
        return SettlementLine(
            line_id=SettlementLineId(f"{sid}-{n}"),
            settlement_id=sid,
            merchant_id=MID,
            provider_code=payment.provider_code,
            channel_order_ref_raw=payment.provider_order_ref_raw,
            channel_order_ref=payment.provider_order_ref,
            provider_txn_id=payment.provider_txn_id,
            line_type=kind,
            amount_vnd=amount,
        )

    def books(
        self,
        order: Order,
        *,
        fee_booked: int,
        open_ar: int,
        bank_booked: int = 0,
        cash_booked: int = 0,
    ) -> None:
        self.receivables.append(
            ReceivableRow(
                merchant_id=MID,
                order_id=order.order_id,
                invoice_ar_vnd=order.customer_payable_vnd,
                vat_amount_vnd=0,
                revenue_511_vnd=order.customer_payable_vnd,
                fee_booked_vnd=fee_booked,
                commission_booked_vnd=0,
                withholding_booked_vnd=0,
                shipping_expense_booked_vnd=0,
                bank_booked_vnd=bank_booked,
                cash_booked_vnd=cash_booked,
                open_ar_vnd=open_ar,
                liability_3387_vnd=0,
                updated_at=at(2026, 12, 1),
            )
        )

    def add_order(self, order_id: str, ref: str, **overrides: Any) -> Order:
        values: dict[str, Any] = {"delivered_at": at(2026, 9, 7, 15)}
        values.update(overrides)
        order = make_order(order_id, ref, **values)
        self.orders.append(order)
        return order

    def add_payment(self, payment_id: str, order_id: str, ref: str, **overrides: Any) -> Payment:
        status = overrides.pop("status", "success")
        values: dict[str, Any] = {"provider_txn_id": f"X-{payment_id}"}
        values.update(overrides)
        payment = make_payment(payment_id, order_id, ref, status, **values)
        self.payments.append(payment)
        return payment


def gate_payment(w: World, tag: str, order: Order, **overrides: Any) -> Payment:
    """A captured card-gateway payment of the order's full payable under provider PAYX."""
    values: dict[str, Any] = {"fee_vnd": 1_500, "net_vnd": NET_GATE}
    values.update(overrides)
    return w.add_payment(f"P-{tag}", order.order_id, order.channel_order_ref, **values)


# --- scenarios: each adds one order (or pair) and returns its id(s) ------------------------------


def add_matched(w: World, tag: str) -> OrderId:
    """Paid out at exactly the contractual net; books clean."""
    order = w.add_order(f"O-{tag}", f"R-{tag}")
    pay = gate_payment(w, tag, order)
    w.payout(f"S-{tag}", [(pay, PAYABLE, 1_500)], date(2026, 9, 8))
    w.books(order, fee_booked=1_500, open_ar=0, bank_booked=NET_GATE)
    return order.order_id


def add_in_transit(w: World, tag: str) -> OrderId:
    """Captured on 30 November, expected 1 December, no payout yet: inside the window."""
    order = w.add_order(
        f"O-{tag}", f"R-{tag}", order_time=at(2026, 11, 30, 10), delivered_at=at(2026, 11, 30, 15)
    )
    gate_payment(
        w, tag, order, initiated_at=at(2026, 11, 30, 10), completed_at=at(2026, 11, 30, 10, 1)
    )
    w.books(order, fee_booked=1_500, open_ar=NET_GATE)
    return order.order_id


def add_paid_inside_window(w: World, tag: str) -> OrderId:
    """Captured on 30 November and already paid out in full: inside the window, nothing due."""
    order = w.add_order(
        f"O-{tag}", f"R-{tag}", order_time=at(2026, 11, 30, 10), delivered_at=at(2026, 11, 30, 15)
    )
    pay = gate_payment(
        w, tag, order, initiated_at=at(2026, 11, 30, 10), completed_at=at(2026, 11, 30, 10, 1)
    )
    w.payout(f"S-{tag}", [(pay, PAYABLE, 1_500)], date(2026, 12, 1))
    w.books(order, fee_booked=1_500, open_ar=0, bank_booked=NET_GATE)
    return order.order_id


def add_overdue_unpaid(w: World, tag: str) -> OrderId:
    """Captured on 7 September, expected 8 September, never paid out; no implemented signature."""
    order = w.add_order(f"O-{tag}", f"R-{tag}")
    gate_payment(w, tag, order)
    w.books(order, fee_booked=1_500, open_ar=NET_GATE)
    return order.order_id


def _cod(w: World, tag: str, order_time_day: tuple[int, int], expected: date) -> OrderId:
    month, day = order_time_day
    order = w.add_order(
        f"O-{tag}",
        f"R-{tag}",
        order_time=at(2026, month, day, 10),
        delivered_at=at(2026, month, day, 15),
        oms_payment_status="cod_collected",
        oms_settlement_status="unsettled",
    )
    w.add_payment(
        f"P-{tag}",
        order.order_id,
        order.channel_order_ref,
        status="collected_by_carrier",
        provider_code="CARR",
        method_code="COD",
        provider_txn_id=None,
        initiated_at=at(2026, month, day, 15),
        completed_at=at(2026, month, day, 15),
        fee_vnd=12_500,
        net_vnd=NET_COD,
    )
    w.shipments.append(
        Shipment(
            shipment_id=ShipmentId(f"H-{tag}"),
            order_id=order.order_id,
            merchant_id=MID,
            carrier="CARR",
            tracking_no=f"T-{tag}",
            picked_at=at(2026, month, day, 12),
            delivered_at=at(2026, month, day, 15),
            cod_amount_vnd=PAYABLE,
            carrier_fee_vnd=12_500,
            expected_remit_date=expected,
            remittance_status="pending",
            remitted_at=None,
        )
    )
    w.books(order, fee_booked=12_500, open_ar=NET_COD)
    return order.order_id


def add_cod_overdue(w: World, tag: str) -> OrderId:
    """Ordered 7 September, expected 10 September, carrier collected and has not remitted."""
    return _cod(w, tag, (9, 7), date(2026, 9, 10))


def add_cod_inside_window(w: World, tag: str) -> OrderId:
    """Ordered 30 November, expected 3 December: the same surface, but not yet due."""
    return _cod(w, tag, (11, 30), date(2026, 12, 3))


def add_duplicate(w: World, tag: str, *, stale_books: bool = False) -> OrderId:
    """Two captures of the same amount three minutes apart, both paid out, one receipt booked."""
    provider = "PAYS" if stale_books else "PAYX"
    day = (11, 17) if stale_books else (9, 7)
    order = w.add_order(
        f"O-{tag}",
        f"R-{tag}",
        order_time=at(2026, day[0], day[1], 10),
        delivered_at=at(2026, day[0], day[1], 15),
    )
    first = gate_payment(
        w,
        f"{tag}1",
        order,
        provider_code=provider,
        initiated_at=at(2026, day[0], day[1], 10, 0),
        completed_at=at(2026, day[0], day[1], 10, 1),
    )
    second = gate_payment(
        w,
        f"{tag}2",
        order,
        provider_code=provider,
        initiated_at=at(2026, day[0], day[1], 10, 3),
        completed_at=at(2026, day[0], day[1], 10, 4),
    )
    w.payout(
        f"S-{tag}",
        [(first, PAYABLE, 1_500), (second, PAYABLE, 1_500)],
        date(2026, day[0], day[1] + 1),
    )
    if stale_books:
        w.books(order, fee_booked=1_100, open_ar=400, bank_booked=NET_GATE)
    else:
        w.books(order, fee_booked=1_500, open_ar=0, bank_booked=NET_GATE)
    return order.order_id


def add_cod_remitted(w: World, tag: str) -> OrderId:
    """The overdue cash-on-delivery order, but the shipment is already marked remitted."""
    oid = add_cod_overdue(w, tag)
    shipment = w.shipments[-1]
    w.shipments[-1] = replace(
        shipment, remittance_status="remitted", remitted_at=at(2026, 9, 10, 16)
    )
    return oid


def add_cod_undelivered(w: World, tag: str) -> OrderId:
    """The overdue cash-on-delivery order, but nothing was delivered."""
    oid = add_cod_overdue(w, tag)
    index = next(i for i, o in enumerate(w.orders) if o.order_id == oid)
    w.orders[index] = replace(w.orders[index], fulfillment_status="in_transit", delivered_at=None)
    w.shipments[-1] = replace(w.shipments[-1], delivered_at=None)
    return oid


def add_duplicate_different_amounts(w: World, tag: str) -> OrderId:
    """Two captures of one order for different amounts."""
    order = w.add_order(f"O-{tag}", f"R-{tag}")
    gate_payment(w, f"{tag}1", order, completed_at=at(2026, 9, 7, 10, 1))
    gate_payment(
        w,
        f"{tag}2",
        order,
        amount_vnd=50_000,
        fee_vnd=750,
        net_vnd=49_250,
        initiated_at=at(2026, 9, 7, 10, 3),
        completed_at=at(2026, 9, 7, 10, 4),
    )
    return order.order_id


def add_duplicate_one_refunded(w: World, tag: str, refund_vnd: int = PAYABLE) -> OrderId:
    """Two captures of the same amount, the second one refunded for `refund_vnd` (default: in
    full)."""
    order = w.add_order(f"O-{tag}", f"R-{tag}")
    first = gate_payment(w, f"{tag}1", order, completed_at=at(2026, 9, 7, 10, 1))
    second = gate_payment(
        w,
        f"{tag}2",
        order,
        initiated_at=at(2026, 9, 7, 10, 3),
        completed_at=at(2026, 9, 7, 10, 4),
    )
    w.payout(
        f"S-{tag}",
        [(first, PAYABLE, 1_500), (second, PAYABLE, 1_500)],
        date(2026, 9, 8),
        refund_lines=[(second, -refund_vnd)],
    )
    w.refunds.append(
        Refund(
            refund_id=RefundId(f"F-{tag}"),
            payment_id=second.payment_id,
            order_id=order.order_id,
            merchant_id=MID,
            provider_refund_id=f"PF-{tag}",
            requested_at=at(2026, 9, 7, 12),
            completed_at=at(2026, 9, 7, 13),
            status="completed",
            amount_vnd=refund_vnd,
            reason_code="CUSTOMER_REQUEST",
        )
    )
    w.books(order, fee_booked=1_500, open_ar=0, bank_booked=NET_GATE)
    return order.order_id


def add_duplicate_same_transaction(w: World, tag: str) -> OrderId:
    """Two success rows of the same amount three minutes apart that carry one transaction id:
    one payment recorded twice, paid out once."""
    order = w.add_order(f"O-{tag}", f"R-{tag}")
    first = gate_payment(
        w, f"{tag}1", order, provider_txn_id=f"X-{tag}", completed_at=at(2026, 9, 7, 10, 1)
    )
    gate_payment(
        w,
        f"{tag}2",
        order,
        provider_txn_id=f"X-{tag}",
        initiated_at=at(2026, 9, 7, 10, 3),
        completed_at=at(2026, 9, 7, 10, 4),
    )
    w.payout(f"S-{tag}", [(first, PAYABLE, 1_500)], date(2026, 9, 8))
    w.books(order, fee_booked=1_500, open_ar=0, bank_booked=NET_GATE)
    return order.order_id


def add_fee_decrease_with_future_row(w: World, tag: str) -> OrderId:
    """Paid on 7 October under provider PAYD, whose fee falls from 150 to 110 bps on 15 October.
    The provider charged 1,500 (the fee in force); the books carry 1,100, the fee of a row that
    starts later. That row is not superseded."""
    w.contracts.extend(
        [
            make_contract(
                "K-PAYD-OLD",
                provider_code="PAYD",
                method_code="GATE",
                percent_bps=150,
                effective_to=date(2026, 10, 14),
            ),
            make_contract(
                "K-PAYD-NEXT",
                provider_code="PAYD",
                method_code="GATE",
                percent_bps=110,
                effective_from=date(2026, 10, 15),
            ),
        ]
    )
    order = w.add_order(
        f"O-{tag}", f"R-{tag}", order_time=at(2026, 10, 7, 10), delivered_at=at(2026, 10, 7, 15)
    )
    pay = gate_payment(
        w,
        tag,
        order,
        provider_code="PAYD",
        initiated_at=at(2026, 10, 7, 10),
        completed_at=at(2026, 10, 7, 10, 1),
    )
    w.payout(f"S-{tag}", [(pay, PAYABLE, 1_500)], date(2026, 10, 8))
    w.books(order, fee_booked=1_100, open_ar=400, bank_booked=NET_GATE)
    return order.order_id


def add_held_overdue(w: World, tag: str) -> OrderId:
    """A held payment on 7 September, never paid out: no capture, a projected figure."""
    order = w.add_order(f"O-{tag}", f"R-{tag}", oms_settlement_status="unsettled")
    w.add_payment(
        f"P-{tag}",
        order.order_id,
        order.channel_order_ref,
        status="held",
        fee_vnd=0,
        net_vnd=0,
        completed_at=None,
    )
    w.books(order, fee_booked=1_500, open_ar=NET_GATE)
    return order.order_id


def add_partial_payment(w: World, tag: str, part: int = 70_000) -> OrderId:
    """Only `part` of the payable was collected and paid out, with the fee on the part."""
    order = w.add_order(
        f"O-{tag}",
        f"R-{tag}",
        oms_payment_status="partial",
        oms_settlement_status="partial",
        oms_paid_amount_vnd=part,
    )
    fee = (part * 150 + 5_000) // 10_000
    pay = gate_payment(w, tag, order, status="partial", amount_vnd=part, fee_vnd=fee)
    w.payout(f"S-{tag}", [(pay, part, fee)], date(2026, 9, 8))
    w.books(order, fee_booked=fee, open_ar=PAYABLE - part, bank_booked=part - fee)
    return order.order_id


def add_cod_pending_undelivered(
    w: World,
    tag: str,
    placed: datetime | None = None,
    expected_remit: date = date(2026, 12, 8),
) -> OrderId:
    """Cash on delivery, not delivered: the payment is still pending and the shipment has not
    been delivered. By default ordered on 2 December in the evening."""
    placed = placed or at(2026, 12, 2, 21, 22)
    order = w.add_order(
        f"O-{tag}",
        f"R-{tag}",
        order_time=placed,
        fulfillment_status="in_transit",
        delivered_at=None,
        oms_payment_status="unpaid",
        oms_settlement_status="unsettled",
    )
    w.add_payment(
        f"P-{tag}",
        order.order_id,
        order.channel_order_ref,
        status="pending",
        provider_code="CARR",
        method_code="COD",
        provider_txn_id=None,
        initiated_at=placed,
        completed_at=None,
        fee_vnd=12_500,
        net_vnd=NET_COD,
    )
    w.shipments.append(
        Shipment(
            shipment_id=ShipmentId(f"H-{tag}"),
            order_id=order.order_id,
            merchant_id=MID,
            carrier="CARR",
            tracking_no=f"T-{tag}",
            picked_at=placed,
            delivered_at=None,
            cod_amount_vnd=PAYABLE,
            carrier_fee_vnd=12_500,
            expected_remit_date=expected_remit,
            remittance_status="pending",
            remitted_at=None,
        )
    )
    w.books(order, fee_booked=12_500, open_ar=NET_COD)
    return order.order_id


def add_held_pair_tied_on_time(
    w: World, tag: str, first_id: str, second_id: str, amounts: tuple[int, int]
) -> OrderId:
    """Two held payments of different amounts that started at the same moment."""
    order = w.add_order(f"O-{tag}", f"R-{tag}", oms_settlement_status="unsettled")
    for payment_id, amount in ((first_id, amounts[0]), (second_id, amounts[1])):
        w.add_payment(
            payment_id,
            order.order_id,
            order.channel_order_ref,
            status="held",
            amount_vnd=amount,
            fee_vnd=0,
            net_vnd=0,
            completed_at=None,
        )
    w.books(order, fee_booked=0, open_ar=PAYABLE)
    return order.order_id


def add_payment_linked_outside_the_scope(w: World, tag: str) -> OrderId:
    """A paid-out payment whose gateway reference names this order and whose OMS link names an
    order that is not in this merchant's records."""
    order = w.add_order(f"O-{tag}", f"R-{tag}")
    pay = w.add_payment(
        f"P-{tag}",
        "O-ELSEWHERE",
        order.channel_order_ref,
        fee_vnd=1_500,
        net_vnd=NET_GATE,
    )
    w.payout(f"S-{tag}", [(pay, PAYABLE, 1_500)], date(2026, 9, 8))
    w.books(order, fee_booked=1_500, open_ar=0, bank_booked=NET_GATE)
    return order.order_id


def add_stale(
    w: World,
    tag: str,
    *,
    booked_fee: int = 1_100,
    open_ar: int | None = None,
    charged_fee: int = 1_500,
) -> OrderId:
    """Paid under provider PAYS on 17 November: the provider's fee is 1,500 (150 bps, in force
    since 15 October); the books carry `booked_fee`. The default is the superseded 110 bps fee."""
    order = w.add_order(
        f"O-{tag}",
        f"R-{tag}",
        order_time=at(2026, 11, 17, 14, 55),
        delivered_at=at(2026, 11, 18, 9),
    )
    pay = gate_payment(
        w,
        tag,
        order,
        provider_code="PAYS",
        initiated_at=at(2026, 11, 17, 14, 55),
        completed_at=at(2026, 11, 17, 14, 56),
    )
    w.payout(f"S-{tag}", [(pay, PAYABLE, charged_fee)], date(2026, 11, 18))
    gap = charged_fee - booked_fee if open_ar is None else open_ar
    w.books(order, fee_booked=booked_fee, open_ar=gap, bank_booked=NET_GATE)
    return order.order_id


def add_cancelled_but_paid(w: World, tag: str) -> OrderId:
    """Cancelled on 7 September after one capture that was paid out."""
    order = w.add_order(
        f"O-{tag}",
        f"R-{tag}",
        fulfillment_status="cancelled",
        delivered_at=None,
        cancelled_at=at(2026, 9, 7, 12),
    )
    pay = gate_payment(w, tag, order)
    w.payout(f"S-{tag}", [(pay, PAYABLE, 1_500)], date(2026, 9, 8))
    w.books(order, fee_booked=1_500, open_ar=0, bank_booked=NET_GATE)
    return order.order_id


def add_mislinked(w: World, tag: str, oms_id: str, gateway_id: str) -> tuple[OrderId, OrderId]:
    """Two delivered orders with equal payable; one payment, linked by the OMS to `oms_id` and
    named by the gateway reference as `gateway_id`; the payout line carries the gateway
    reference. Returns (OMS-linked order, gateway-named order)."""
    oms_order = w.add_order(
        oms_id,
        f"R-{oms_id}",
        oms_payment_status="paid",
        oms_settlement_status="settled",
        oms_paid_amount_vnd=PAYABLE,
    )
    gw_order = w.add_order(
        gateway_id,
        f"R-{gateway_id}",
        oms_payment_status="unpaid",
        oms_settlement_status="unsettled",
        oms_paid_amount_vnd=0,
    )
    pay = w.add_payment(
        f"P-{tag}", oms_order.order_id, gw_order.channel_order_ref, fee_vnd=1_500, net_vnd=NET_GATE
    )
    w.payout(f"S-{tag}", [(pay, PAYABLE, 1_500)], date(2026, 9, 8))
    w.books(oms_order, fee_booked=1_500, open_ar=0, bank_booked=NET_GATE)
    w.books(gw_order, fee_booked=1_500, open_ar=NET_GATE, bank_booked=0)
    return oms_order.order_id, gw_order.order_id


def add_linked_pair_without_conflict(w: World, tag: str, first: str, second: str) -> None:
    """Two delivered orders with equal payable; each payment is linked the same way by the OMS
    and by the gateway reference."""
    for order_id, kind in ((first, "a"), (second, "b")):
        order = w.add_order(order_id, f"R-{order_id}")
        pay = gate_payment(w, f"{tag}{kind}", order)
        w.payout(f"S-{tag}{kind}", [(pay, PAYABLE, 1_500)], date(2026, 9, 8))
        w.books(order, fee_booked=1_500, open_ar=0, bank_booked=NET_GATE)


def everything() -> tuple[World, dict[str, OrderId]]:
    """One of each scenario in one merchant, for the tests that run the whole pipeline."""
    w = World()
    ids: dict[str, OrderId] = {
        "matched": add_matched(w, "m1"),
        "in_transit": add_in_transit(w, "t1"),
        "paid_inside": add_paid_inside_window(w, "w1"),
        "overdue_unpaid": add_overdue_unpaid(w, "u1"),
        "cod": add_cod_overdue(w, "c1"),
        "cod_inside": add_cod_inside_window(w, "c2"),
        "duplicate": add_duplicate(w, "d1"),
        "refunded": add_duplicate_one_refunded(w, "r1"),
        "stale": add_stale(w, "s1"),
        "stale_not_stale": add_stale(w, "s2", booked_fee=1_500, open_ar=0),
        "two_problems": add_duplicate(w, "x1", stale_books=True),
        "cancelled": add_cancelled_but_paid(w, "k1"),
    }
    ids["oms_linked"], ids["gateway_named"] = add_mislinked(w, "L1", "O-K92", "O-3QX")
    return w, ids


# --- running the stages --------------------------------------------------------------------------


def evidence_of(
    scope: MerchantScope, order_id: OrderId, p: RuleParams = DEFAULT_PARAMS
) -> OrderEvidence:
    links = match_scope(scope)
    forecast = forecast_order(scope, order_id, links, p)
    return build_evidence(scope, order_id, forecast, links, (), p)


def codes_of(scope: MerchantScope, order_id: OrderId, p: RuleParams = DEFAULT_PARAMS) -> list[str]:
    return [f.code for f in find_causes(evidence_of(scope, order_id, p), p)]


def run(scope: MerchantScope, p: RuleParams = DEFAULT_PARAMS) -> MerchantRun:
    return run_merchant(scope, p)


# --- shuffling and comparing ---------------------------------------------------------------------


def shuffled(scope: MerchantScope, seed: int) -> MerchantScope:
    """The same records with the rows of every tuple and the entries of every mapping reordered."""
    rng = random.Random(seed)

    def mix_tuple[T](rows: tuple[T, ...]) -> tuple[T, ...]:
        mixed = list(rows)
        rng.shuffle(mixed)
        return tuple(mixed)

    def mix_map[K, V](rows: Mapping[K, V]) -> Mapping[K, V]:
        keys = list(rows)
        rng.shuffle(keys)
        return MappingProxyType({k: rows[k] for k in keys})

    return replace(
        scope,
        orders=mix_map(scope.orders),
        payments=mix_tuple(scope.payments),
        settlements=mix_map(scope.settlements),
        settlement_lines=mix_tuple(scope.settlement_lines),
        bank_lines=mix_tuple(scope.bank_lines),
        journal=mix_tuple(scope.journal),
        receivables=mix_map(scope.receivables),
        shipments=mix_map(scope.shipments),
        refunds=mix_tuple(scope.refunds),
        cash_days=mix_tuple(scope.cash_days),
        contracts=mix_tuple(scope.contracts),
    )


def summarise(result: MerchantRun) -> dict[str, object]:
    """Everything that must not depend on row order, in a comparable form."""
    out: dict[str, object] = {}
    for order_id, a in sorted(result.assessments.items()):
        out[order_id] = (
            a.primary,
            a.difference_type,
            a.entitlement_vnd,
            a.basis,
            a.money_received_vnd,
            a.exposure_vnd,
            tuple(sorted(a.labels)),
            tuple(
                (f.code, f.finding_id, tuple(sorted(f.orders)), f.explanatory_amount_vnd)
                for f in a.findings
            ),
            a.is_exception,
            a.always_review,
            a.book_gap_vnd,
        )
    out["findings"] = {
        k: (
            f.code,
            tuple(sorted(f.orders)),
            tuple(sorted((e.table, e.record_id) for e in f.evidence)),
            f.explanatory_amount_vnd,
            f.book_gap_vnd,
            f.tie,
            f.always_review,
        )
        for k, f in sorted(result.findings.items())
    }
    return out


# --- walking a value ------------------------------------------------------------------------------


def walk(value: object) -> Iterator[object]:
    """Every object reachable from `value` through dataclass fields, mappings and collections."""
    yield value
    if is_dataclass(value) and not isinstance(value, type):
        for name in value.__dataclass_fields__:
            yield from walk(getattr(value, name))
    elif isinstance(value, Mapping):
        for k, v in value.items():
            yield from walk(k)
            yield from walk(v)
    elif isinstance(value, tuple | list | set | frozenset):
        for item in value:
            yield from walk(item)
    elif isinstance(value, Enum):
        yield value.value


# --- the data package ---------------------------------------------------------------------------


@dataclass(frozen=True)
class DataRun:
    dataset: Dataset
    run: AssuranceRun
    forecasts: Mapping[OrderId, Forecast]
    merchant_of: Mapping[OrderId, MerchantId]
    links: Mapping[MerchantId, MatchSet]


@functools.cache
def _load(root: str) -> DataRun:
    dataset = load_dataset(Path(root))
    forecasts: dict[OrderId, Forecast] = {}
    merchant_of: dict[OrderId, MerchantId] = {}
    links: dict[MerchantId, MatchSet] = {}
    for mid in dataset.merchant_ids():
        scope = dataset.scope(mid)
        links[mid] = match_scope(scope)
        for f in forecast_scope(scope, links[mid], DEFAULT_PARAMS):
            forecasts[f.order_id] = f
            merchant_of[f.order_id] = mid
    return DataRun(dataset, run_all(dataset, DEFAULT_PARAMS), forecasts, merchant_of, links)


def load_data_run(root: Path) -> DataRun:
    """Load the package and run every merchant once per test session."""
    return _load(str(root))


def timed_run_all(root: Path) -> float:
    dataset = _load(str(root)).dataset
    started = time.perf_counter()
    run_all(dataset, DEFAULT_PARAMS)
    return time.perf_counter() - started


def read_rows(root: Path, name: str) -> list[dict[str, str]]:
    with (root / name).open(encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def mislinked_pairs(root: Path) -> list[tuple[OrderId, OrderId]]:
    """(OMS-linked order, gateway-named order) of every payment whose two links differ, read from
    the raw files."""
    by_ref: dict[tuple[str, str], list[str]] = {}
    for o in read_rows(root, "data/sales_orders.csv"):
        ref = o["channel_order_ref"].strip()
        if ref:
            by_ref.setdefault((o["merchant_id"], ref), []).append(o["order_id"])
    pairs: list[tuple[OrderId, OrderId]] = []
    for p in read_rows(root, "data/payments.csv"):
        named = by_ref.get((p["merchant_id"], p["provider_order_ref"].strip()), [])
        if len(named) == 1 and named[0] != p["order_id"]:
            pairs.append((OrderId(p["order_id"]), OrderId(named[0])))
    return pairs


def count_where(items: Iterable[object], test: Callable[[Any], bool]) -> int:
    return sum(1 for item in items if test(item))
