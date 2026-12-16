"""The journal lines of a proposed book correction (design 4.2, 4.7).

Every line carries its order, whole VND on one side, an account from the `ledger_accounts`
parameter; a line of 0 is not written and there is no memo. Debits equal credits in every entry.
"""

from dataclasses import dataclass

from mra.core.classify import (
    CHARGEBACK,
    COMMISSION_NOT_ACCRUED,
    DUPLICATE_CAPTURE,
    FEE_NOT_ACCRUED,
    PLATFORM_SUBSIDY_MISSING,
    REFUND_NOT_SYNCED,
    STALE_FEE_SCHEDULE,
    TRANSFER_UNMATCHED,
    WITHHOLDING_NOT_ACCRUED,
)
from mra.core.entitlement import REFUND_LINE
from mra.core.evidence import OrderEvidence
from mra.core.forecast import PAYMENT_FEE_LINE
from mra.core.params import RuleParams
from mra.core.policy_table import PolicyError
from mra.core.policy_types import JournalLine
from mra.core.records import OrderId

# cause: (account debited, account credited) for an entry that moves the finding's book gap
_GAP_ACCOUNTS = {
    FEE_NOT_ACCRUED: ("payment_fee", "receivable"),
    STALE_FEE_SCHEDULE: ("payment_fee", "receivable"),
    COMMISSION_NOT_ACCRUED: ("commission", "receivable"),
    WITHHOLDING_NOT_ACCRUED: ("withholding", "receivable"),
    PLATFORM_SUBSIDY_MISSING: ("unclassified_excess", "revenue"),
}


@dataclass(frozen=True, slots=True)
class BookEntry:
    """The lines of one correction, and the part of a refund that the books cannot absorb."""

    lines: tuple[JournalLine, ...]
    unabsorbed_vnd: int = 0


def _line(order_id: OrderId, account: str, debit_less_credit: int) -> tuple[JournalLine, ...]:
    """A debit for a positive amount, a credit for a negative one, nothing for 0."""
    if debit_less_credit > 0:
        return (JournalLine(order_id, account, debit_less_credit, 0),)
    if debit_less_credit < 0:
        return (JournalLine(order_id, account, 0, -debit_less_credit),)
    return ()


def _booked_bank(ev: OrderEvidence) -> int:
    return 0 if ev.receivable is None else ev.receivable.bank_booked_vnd


def _booked_fee(ev: OrderEvidence) -> int:
    return 0 if ev.receivable is None else ev.receivable.fee_booked_vnd


def _gap_entry(code: str, ev: OrderEvidence, gap: int, accounts: dict[str, str]) -> BookEntry:
    debit, credit = _GAP_ACCOUNTS[code]
    return BookEntry(
        (
            *_line(ev.order_id, accounts[debit], gap),
            *_line(ev.order_id, accounts[credit], -gap),
        )
    )


def _refund_entry(ev: OrderEvidence, accounts: dict[str, str]) -> BookEntry:
    """Reverse the revenue and VAT that the completed refunds took back, never more than the books
    carry. A part of the books' VAT follows the refund's share of what the books carry, half up."""
    refund = ev.confirmed_refund_vnd
    revenue = ev.booked_revenue_vnd or 0
    vat = ev.booked_vat_vnd or 0
    carried = revenue + vat
    if carried <= 0:
        return BookEntry((), max(refund, 0))
    total = min(refund, carried)
    vat_part = vat if total == carried else (total * vat * 2 + carried) // (2 * carried)
    deducted = -ev.payout_line_totals.get(REFUND_LINE, 0)
    bank_part = min(max(deducted, 0), total)
    order_id = ev.order_id
    return BookEntry(
        (
            *_line(order_id, accounts["revenue"], total - vat_part),
            *_line(order_id, accounts["output_vat"], vat_part),
            *_line(order_id, accounts["bank"], -bank_part),
            *_line(order_id, accounts["cash"], -(total - bank_part)),
        ),
        refund - total,
    )


def _duplicate_entry(ev: OrderEvidence, accounts: dict[str, str]) -> BookEntry:
    """The books carry one receipt and one fee; the money received and the fees charged are more.
    What is above the books is owed back to the customer for the extra capture."""
    received = ev.money_received_vnd - _booked_bank(ev)
    fees = -ev.payout_line_totals.get(PAYMENT_FEE_LINE, 0) - _booked_fee(ev)
    order_id = ev.order_id
    return BookEntry(
        (
            *_line(order_id, accounts["bank"], received),
            *_line(order_id, accounts["payment_fee"], fees),
            *_line(order_id, accounts["unclassified_excess"], -(received + fees)),
        )
    )


def _chargeback_entry(ev: OrderEvidence, p: RuleParams, accounts: dict[str, str]) -> BookEntry:
    """The tied debit leaves the bank; the handling charge is an expense, the rest is held as a
    receivable while the dispute is open."""
    debit = -ev.bank_debit_vnd
    if debit <= 0:
        return BookEntry(())
    handling = min(p.dispute_handling_charge_vnd.value, debit)
    order_id = ev.order_id
    return BookEntry(
        (
            *_line(order_id, accounts["other_receivable"], debit - handling),
            *_line(order_id, accounts["payment_fee"], handling),
            *_line(order_id, accounts["bank"], -debit),
        )
    )


def _transfer_entry(ev: OrderEvidence, accounts: dict[str, str]) -> BookEntry:
    credit = ev.matched_transfer_vnd
    return BookEntry(
        (
            *_line(ev.order_id, accounts["bank"], credit),
            *_line(ev.order_id, accounts["receivable"], -credit),
        )
    )


def entry_for(code: str, ev: OrderEvidence, gap: int | None, p: RuleParams) -> BookEntry:
    """The correction of a cause that has one, for the order the evidence belongs to; `gap` is the
    primary finding's own book gap, which a book-gap cause must have and must be above 0."""
    accounts = dict(p.ledger_accounts.value)
    if code in _GAP_ACCOUNTS:
        if gap is None or gap <= 0:
            raise PolicyError(f"the {code} finding has no book gap above 0 to correct")
        return _gap_entry(code, ev, gap, accounts)
    if code == REFUND_NOT_SYNCED:
        return _refund_entry(ev, accounts)
    if code == DUPLICATE_CAPTURE:
        return _duplicate_entry(ev, accounts)
    if code == CHARGEBACK:
        return _chargeback_entry(ev, p, accounts)
    if code == TRANSFER_UNMATCHED:
        return _transfer_entry(ev, accounts)
    return BookEntry(())


def pair_entry(
    oms_linked: OrderEvidence, gateway_named: OrderEvidence, gateway_link_holds: bool, p: RuleParams
) -> BookEntry:
    """The correction of a mis-linked pair once a person has said which link holds.

    The books carry the fee and the bank receipt on the order the order system linked and the same
    fee and no receipt on the order the gateway named. When the gateway link holds, the linked
    order is the unpaid one: it takes back the fee and the receipt as a receivable and the other
    order's receivable falls by the receipt. When the order system's link holds, the named order is
    the unpaid one and its booked fee goes back into its receivable.
    """
    accounts = dict(p.ledger_accounts.value)
    receivable, fee = accounts["receivable"], accounts["payment_fee"]
    if gateway_link_holds:
        booked_fee, receipt = _booked_fee(oms_linked), _booked_bank(oms_linked)
        return BookEntry(
            (
                *_line(oms_linked.order_id, receivable, booked_fee + receipt),
                *_line(oms_linked.order_id, fee, -booked_fee),
                *_line(gateway_named.order_id, receivable, -receipt),
            )
        )
    booked_fee = _booked_fee(gateway_named)
    return BookEntry(
        (
            *_line(gateway_named.order_id, receivable, booked_fee),
            *_line(gateway_named.order_id, fee, -booked_fee),
        )
    )
