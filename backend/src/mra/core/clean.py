"""The three clean shapes of a matched order (design 3.6).

An order with no finding is matched if and only if it has one of these shapes; anything else goes
to a person. Each shape is one predicate, and each condition of a shape is written in it. A record
a condition reads that is absent denies the shape, except where a shape says what its absence
means: no refund record and no refund line is part of "sold and paid" and of "never taken"; a
cancelled order whose customer's money was never taken needs no contract row, since it is owed
nothing.
"""

from enum import StrEnum

from mra.core.entitlement import (
    REFUND_LINE,
    customer_money_taken,
    customer_money_taken_vnd,
    held_or_partial,
    refunded_in_full,
)
from mra.core.evidence import DELIVERED_STATUS, OrderEvidence
from mra.core.forecast import PAYMENT_FEE_LINE
from mra.core.records import ReceivableRow

COMMISSION_LINE = "commission"
WITHHOLDING_LINE = "withholding"


class CleanShape(StrEnum):
    SOLD_AND_PAID = "SOLD_AND_PAID"
    RETURNED_AND_REFUNDED = "RETURNED_AND_REFUNDED"
    CANCELLED_AND_SETTLED = "CANCELLED_AND_SETTLED"


def clean_shape(ev: OrderEvidence, entitlement: int, received: int) -> CleanShape | None:
    """The clean shape the order has, given its entitlement and the money it received as the
    sizing measures them; `None` when it has none."""
    if _sold_and_paid(ev, entitlement, received):
        return CleanShape.SOLD_AND_PAID
    if _returned_and_refunded(ev, entitlement, received):
        return CleanShape.RETURNED_AND_REFUNDED
    if _cancelled_and_settled(ev, entitlement, received):
        return CleanShape.CANCELLED_AND_SETTLED
    return None


def _sold_and_paid(ev: OrderEvidence, entitlement: int, received: int) -> bool:
    """Delivered (any other fulfilment status, in transit included, is not sold and paid); the
    customer paid the payable in full by payments neither held nor partial, and something was
    paid; no refund record of any state and no refund line; priced under a contract row; money
    received equals the entitlement; every payout credited at its net; a sub-ledger row, and
    every book check passes."""
    taken = customer_money_taken_vnd(ev)
    return (
        ev.order.fulfillment_status == DELIVERED_STATUS
        and not held_or_partial(ev)
        and taken > 0
        and taken == ev.order.customer_payable_vnd
        and not ev.refunds
        and not ev.payout_line_totals.get(REFUND_LINE, 0)
        and _priced_under_a_contract(ev)
        and received == entitlement
        and not ev.unbanked_payouts
        and (row := ev.receivable) is not None
        and not _sale_book_failures(ev, row)
        and not _common_book_failures(ev, row)
    )


def _returned_and_refunded(ev: OrderEvidence, entitlement: int, received: int) -> bool:
    """Returned; a completed refund equal to what was taken from the customer; priced under a
    contract row; money received equals the entitlement after the refund; every payout credited
    at its net; a sub-ledger row that carries no revenue for it, and every other book check
    passes."""
    return (
        ev.is_returned
        and refunded_in_full(ev)
        and _priced_under_a_contract(ev)
        and received == entitlement
        and not ev.unbanked_payouts
        and (row := ev.receivable) is not None
        and _books_carry_no_revenue(ev, row)
        and not _common_book_failures(ev, row)
    )


def _cancelled_and_settled(ev: OrderEvidence, entitlement: int, received: int) -> bool:
    """Cancelled; the customer's money never taken (no refund record and no refund line), or a
    completed refund equal to what was taken on a sale priced under a contract row; money received
    equals the entitlement; every payout credited at its net; a sub-ledger row that carries no
    revenue for it, and every other book check passes."""
    never_taken = (
        not customer_money_taken(ev)
        and not ev.refunds
        and not ev.payout_line_totals.get(REFUND_LINE, 0)
    )
    return (
        ev.is_cancelled
        and (never_taken or (refunded_in_full(ev) and _priced_under_a_contract(ev)))
        and received == entitlement
        and not ev.unbanked_payouts
        and (row := ev.receivable) is not None
        and _books_carry_no_revenue(ev, row)
        and not _common_book_failures(ev, row)
    )


def _priced_under_a_contract(ev: OrderEvidence) -> bool:
    """A contract row in force priced the order: its forecast names one, or its held, partial or
    pending payment was priced as if captured (`evidence.ProjectedFigure`, which needs a row)."""
    return ev.forecast.contract_id is not None or ev.projection is not None


def _sale_book_failures(ev: OrderEvidence, row: ReceivableRow) -> list[str]:
    """The checks of a sale that stands: the invoice, revenue and VAT agree with the order, the fee
    is booked as on the payout lines, and outside the window nothing is left open. Inside its
    window an order may still be unpaid in the books, so the open receivable is not checked then;
    a cash order has no window."""
    o = ev.order
    failing: list[str] = []
    inside = ev.cutoff_inside_window is True and not ev.is_cash
    if row.open_ar_vnd and not inside:
        failing.append("open receivable")
    if row.invoice_ar_vnd != o.seller_basis_vnd + o.discount_platform_vnd + o.shipping_customer_vnd:
        failing.append("invoice receivable")
    if row.revenue_511_vnd + row.vat_amount_vnd != row.invoice_ar_vnd:
        failing.append("revenue and VAT")
    if row.vat_amount_vnd != o.vat_amount_vnd:
        failing.append("VAT")
    if ev.payout_lines and row.fee_booked_vnd != -ev.payout_line_totals.get(PAYMENT_FEE_LINE, 0):
        failing.append("fee")
    return failing


def _books_carry_no_revenue(ev: OrderEvidence, row: ReceivableRow) -> bool:
    """The books carry no revenue for the order: revenue, its VAT, the invoice and the open
    receivable are 0, and the fee is booked as charged on the payout."""
    return (
        row.revenue_511_vnd == 0
        and row.vat_amount_vnd == 0
        and row.invoice_ar_vnd == 0
        and row.open_ar_vnd == 0
        and row.fee_booked_vnd == -ev.payout_line_totals.get(PAYMENT_FEE_LINE, 0)
    )


def _common_book_failures(ev: OrderEvidence, row: ReceivableRow) -> list[str]:
    """The checks every clean order passes: no 3387 balance, the commission and withholding booked
    as on the payout lines, and a cash day that is not over and whose expected cash is its cash
    payments. A cash order with no drawer count is not assessed at all (`entitlement`)."""
    failing: list[str] = []
    if row.liability_3387_vnd:
        failing.append("3387 balance")
    if ev.payout_lines:
        for name, booked, line_type in (
            ("commission", row.commission_booked_vnd, COMMISSION_LINE),
            ("withholding", row.withholding_booked_vnd, WITHHOLDING_LINE),
        ):
            if booked != -ev.payout_line_totals.get(line_type, 0):
                failing.append(name)
    day = ev.cash_day
    if day is not None and (
        day.variance_vnd > 0 or day.expected_cash_vnd != day.day_cash_payments_vnd
    ):
        failing.append("cash day")
    return failing
