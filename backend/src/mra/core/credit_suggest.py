"""F06, from money to order: orders that may be the sale behind a customer credit tied to no order,
and sales the books call paid that no bank credit supports.

Only a bank credit proves money arrived. A suggestion is a list for a person to confirm; nothing
here decides, and nothing here reads a description, a memo or the shape of an identifier. Every
test is on structured fields: the amount, the order's local date, the payment methods and
statuses, and the order's cancellation. The order of rows in a file decides nothing: candidates
are sorted by the key documented on `_rank_key`.
"""

from collections import defaultdict
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import UTC, date

from mra.core.bank_lines import BankLineClass, BankLineKind
from mra.core.calendar import local_time
from mra.core.evidence import CANCELLED_STATUS, PARTIAL_STATUS, RETURNED_STATUS
from mra.core.forecast import CAPTURE_STATUS
from mra.core.match import MatchSet
from mra.core.params import CreditParams
from mra.core.records import BankLineId, MerchantId, OrderId
from mra.core.scope import MerchantScope

CAPTURED_STATUSES = frozenset({CAPTURE_STATUS, PARTIAL_STATUS})


@dataclass(frozen=True, slots=True)
class OrderSuggestion:
    """One order that may be the sale behind a credit. `amount_difference_vnd` is the credit less
    what the order still owes, `days_before_credit` the days from the order's local date to the
    credit's booking date, `rank` the place in the list, from 1."""

    order_id: OrderId
    rank: int
    due_vnd: int
    amount_difference_vnd: int
    days_before_credit: int


@dataclass(frozen=True, slots=True)
class CreditSuggestions:
    """A credit tied to no order and every order that qualifies for it, best first. `candidates`
    holds all of them; `top` is the list shown, once the orders taken by other credits are left
    out."""

    statement_line_id: BankLineId
    merchant_id: MerchantId
    amount_vnd: int
    booking_date: date
    candidates: tuple[OrderSuggestion, ...]

    def top(self, taken: frozenset[OrderId], limit: int) -> tuple[OrderSuggestion, ...]:
        """The first `limit` candidates that are not in `taken`, ranked again from 1."""
        kept = [c for c in self.candidates if c.order_id not in taken][:limit]
        return tuple(
            OrderSuggestion(
                c.order_id, rank, c.due_vnd, c.amount_difference_vnd, c.days_before_credit
            )
            for rank, c in enumerate(kept, 1)
        )


@dataclass(frozen=True, slots=True)
class BookedWithoutCredit:
    """An order whose bank receipt the books record (a debit to the bank deposit account) while no
    bank credit supports it: no payout of the order reached the bank and no customer credit is
    tied to it. `booked_vnd` is the debits to that account, `last_posted_on` the latest posting."""

    order_id: OrderId
    booked_vnd: int
    last_posted_on: date


def untied_credits(bank: tuple[BankLineClass, ...]) -> tuple[BankLineClass, ...]:
    """The sale-type credits (customer transfers) that no order is tied to, in statement line id
    order. A credit the transfer matcher left with several candidate orders is untied."""
    return tuple(
        sorted(
            (c for c in bank if c.kind is BankLineKind.CUSTOMER_TRANSFER and c.order_id is None),
            key=lambda c: c.statement_line_id,
        )
    )


def _tied_orders(bank: tuple[BankLineClass, ...]) -> frozenset[OrderId]:
    return frozenset(
        c.order_id
        for c in bank
        if c.kind is BankLineKind.CUSTOMER_TRANSFER and c.order_id is not None
    )


@dataclass(frozen=True, slots=True)
class _Open:
    """An order that could still be waiting for a customer transfer."""

    order_id: OrderId
    due_vnd: int
    local_date: date
    order_time_key: str  # the order's UTC instant in ISO form, sortable as text


def _open_orders(
    scope: MerchantScope, links: MatchSet, bank: tuple[BankLineClass, ...], p: CreditParams
) -> tuple[_Open, ...]:
    """Orders that are not cancelled or returned, are not tied to a credit, have a payment of a
    method that can arrive as a transfer, and still owe money: the payable less the payments the
    gateway captured or part captured. The OMS paid flag is not read."""
    methods = p.credit_match_methods.value
    tied = _tied_orders(bank)
    found: list[_Open] = []
    for order_id, order in scope.orders.items():
        if order.fulfillment_status in (CANCELLED_STATUS, RETURNED_STATUS) or order.cancelled_at:
            continue
        if order_id in tied:
            continue
        payments = links.payments_by_order.get(order_id, ())
        if not any(pay.method_code in methods for pay in payments):
            continue
        received = sum(pay.amount_vnd for pay in payments if pay.status in CAPTURED_STATUSES)
        due = order.customer_payable_vnd - received
        if due <= 0:
            continue
        stamp = local_time(order.order_time)
        found.append(_Open(order_id, due, stamp.date(), stamp.astimezone(UTC).isoformat()))
    return tuple(found)


def _rank_key(difference: int, days: int, open_order: _Open) -> tuple[int, int, str, str]:
    """The closer amount first, then the shorter wait (the order nearer the credit), then the
    earlier order time, then the order id by plain string comparison. Nothing in it is a position
    in a file."""
    return (abs(difference), days, open_order.order_time_key, open_order.order_id)


def suggest_orders_for_credits(
    scope: MerchantScope,
    links: MatchSet,
    bank: tuple[BankLineClass, ...],
    p: CreditParams,
) -> tuple[CreditSuggestions, ...]:
    """For each untied credit (in statement line id order) the orders of this merchant that qualify:
    an amount equal to what the order owes or within `credit_match_amount_tolerance_vnd`, an order
    date 0 to `credit_match_window_days` before the credit's booking date, a payment method that can
    arrive as a transfer, and an order not already paid. Best first; see `_rank_key`."""
    tolerance = p.credit_match_amount_tolerance_vnd.value
    window = p.credit_match_window_days.value
    pool = _open_orders(scope, links, bank, p)
    result: list[CreditSuggestions] = []
    for credit in untied_credits(bank):
        scored: list[tuple[tuple[int, int, str, str], OrderSuggestion]] = []
        for candidate in pool:
            days = (credit.booking_date - candidate.local_date).days
            difference = credit.amount_vnd - candidate.due_vnd
            if not 0 <= days <= window or abs(difference) > tolerance:
                continue
            scored.append(
                (
                    _rank_key(difference, days, candidate),
                    OrderSuggestion(candidate.order_id, 0, candidate.due_vnd, difference, days),
                )
            )
        scored.sort(key=lambda pair: pair[0])
        result.append(
            CreditSuggestions(
                statement_line_id=credit.statement_line_id,
                merchant_id=credit.merchant_id,
                amount_vnd=credit.amount_vnd,
                booking_date=credit.booking_date,
                candidates=tuple(
                    OrderSuggestion(
                        s.order_id, rank, s.due_vnd, s.amount_difference_vnd, s.days_before_credit
                    )
                    for rank, (_, s) in enumerate(scored, 1)
                ),
            )
        )
    return tuple(result)


def books_paid_without_credit(
    scope: MerchantScope,
    links: MatchSet,
    bank: tuple[BankLineClass, ...],
    p: CreditParams,
) -> tuple[BookedWithoutCredit, ...]:
    """Orders whose bank receipt the books record but no bank credit supports. The books record a
    receipt as a debit to the bank deposit account (`bank_deposit_account_code`). A credit supports
    an order when a payout line of one of its payments belongs to a payout that reached a bank
    line, or when a customer credit is tied to the order. Sorted by order id."""
    account = p.bank_deposit_account_code.value
    booked: defaultdict[OrderId, int] = defaultdict(int)
    posted: dict[OrderId, date] = {}
    for line in scope.journal:
        if line.account_code != account or line.debit_vnd <= 0:
            continue
        booked[line.order_id] += line.debit_vnd
        day = local_time(line.posted_at).date()
        if line.order_id not in posted or day > posted[line.order_id]:
            posted[line.order_id] = day
    tied = _tied_orders(bank)
    found: list[BookedWithoutCredit] = []
    for order_id in sorted(booked):
        if order_id not in scope.orders or order_id in tied:
            continue
        reached = any(
            line.settlement_id in links.bank_line_of_settlement
            for pay in links.payments_by_order.get(order_id, ())
            for line in links.lines_by_payment.get(pay.payment_id, ())
        )
        if not reached:
            found.append(BookedWithoutCredit(order_id, booked[order_id], posted[order_id]))
    return tuple(found)


def taken_orders(confirmed: Mapping[BankLineId, OrderId]) -> frozenset[OrderId]:
    """The orders a person confirmed for some credit."""
    return frozenset(confirmed.values())
