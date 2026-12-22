"""How the case file shows an order's figures being worked out: the parts its amount due is made
of, each fee with the contract's rate and the amount it is taken on, and, where the money is right
and the books are not, what was taken beside what the books carry.

Nothing is decided or priced again here. The parts are `period_revenue.entitlement_parts`, and a
part, a rate or a book figure is given only when it adds up to the figure the run already holds.
"""

from collections.abc import Iterable
from dataclasses import dataclass, replace
from datetime import date
from enum import StrEnum

from mra.core.classify import (
    COMMISSION_NOT_ACCRUED,
    FEE_NOT_ACCRUED,
    PLATFORM_SUBSIDY_MISSING,
    STALE_FEE_SCHEDULE,
    WITHHOLDING_NOT_ACCRUED,
)
from mra.core.evidence import OrderEvidence
from mra.core.money import pct
from mra.core.params import RuleParams
from mra.core.period_revenue import entitlement_parts
from mra.core.records import ContractId, ContractRow
from mra.core.sizing import OrderAssessment


class DuePart(StrEnum):
    """The parts of an amount due, in the order they are read."""

    SELLING_PRICE = "SELLING_PRICE"
    PLATFORM_SUBSIDY = "PLATFORM_SUBSIDY"
    BUYER_SHIPPING = "BUYER_SHIPPING"
    PAYMENT_FEE = "PAYMENT_FEE"
    COMMISSION = "COMMISSION"
    CONTRACT_DEDUCTION = "CONTRACT_DEDUCTION"
    SELLER_SHIPPING = "SELLER_SHIPPING"
    LATE_DELIVERY_PENALTY = "LATE_DELIVERY_PENALTY"
    REFUND = "REFUND"


@dataclass(frozen=True, slots=True)
class FeeTerms:
    """The contract's terms behind a fee: each rate on `base_vnd`, plus the fixed part."""

    base_vnd: int
    rates_bps: tuple[int, ...]
    fixed_vnd: int


@dataclass(frozen=True, slots=True)
class DueLine:
    """One part with the signed amount it adds; `terms` only on a fee of a known contract row."""

    part: DuePart
    amount_vnd: int
    terms: FeeTerms | None = None


def _fee_terms(fee_vnd: int, ev: OrderEvidence, contract: ContractRow) -> FeeTerms | None:
    """The payment fee is taken on what the customer pays."""
    rates = (contract.percent_bps, contract.payment_fee_bps)
    return _terms(fee_vnd, ev.order.customer_payable_vnd, rates, contract.fixed_fee_vnd)


def _terms(fee_vnd: int, base_vnd: int, rates_bps: tuple[int, ...], fixed: int) -> FeeTerms | None:
    rates = tuple(rate for rate in rates_bps if rate)
    if sum(pct(base_vnd, rate) for rate in rates) + fixed != fee_vnd:
        return None
    return FeeTerms(base_vnd, rates, fixed)


def due_lines(
    a: OrderAssessment, ev: OrderEvidence, contract: ContractRow | None, p: RuleParams
) -> tuple[DueLine, ...]:
    """The parts of the order's amount due that are not zero. Empty when nothing is due, or when
    the amount due is not made of the order's own parts (a cash day shown on one order)."""
    parts = entitlement_parts(ev, p)
    if parts is None or parts.total_vnd != a.entitlement_vnd:
        return ()
    fee = commission = deduction = None
    if contract is not None:
        basis = ev.order.seller_basis_vnd
        fee = _fee_terms(parts.payment_fee_vnd, ev, contract)
        commission = _terms(parts.commission_vnd, basis, (contract.commission_bps,), 0)
        deduction = _terms(parts.contract_deduction_vnd, basis, (contract.withholding_bps,), 0)
    lines = (
        DueLine(DuePart.SELLING_PRICE, parts.seller_basis_vnd),
        DueLine(DuePart.PLATFORM_SUBSIDY, parts.platform_subsidy_vnd),
        DueLine(DuePart.BUYER_SHIPPING, parts.buyer_shipping_vnd),
        DueLine(DuePart.PAYMENT_FEE, -parts.payment_fee_vnd, fee),
        DueLine(DuePart.COMMISSION, -parts.commission_vnd, commission),
        DueLine(DuePart.CONTRACT_DEDUCTION, -parts.contract_deduction_vnd, deduction),
        DueLine(DuePart.SELLER_SHIPPING, -parts.seller_shipping_vnd),
        DueLine(DuePart.LATE_DELIVERY_PENALTY, parts.penalty_vnd),
        DueLine(DuePart.REFUND, -parts.refund_vnd),
    )
    return tuple(line for line in lines if line.amount_vnd)


class BookItem(StrEnum):
    """What the books carry too little of."""

    PAYMENT_FEE = "PAYMENT_FEE"
    COMMISSION = "COMMISSION"
    WITHHOLDING = "WITHHOLDING"
    PLATFORM_SUBSIDY = "PLATFORM_SUBSIDY"


@dataclass(frozen=True, slots=True)
class PricedOn:
    """The contract row a fee was priced on, the day it came into force and its terms."""

    contract_id: ContractId
    effective_from: date
    terms: FeeTerms | None


@dataclass(frozen=True, slots=True)
class BooksGap:
    """What the payout shows, what the books carry, and the difference the correction books. For a
    fee booked on an old schedule, the row each of the two figures was priced on."""

    item: BookItem
    on_payout_vnd: int
    booked_vnd: int
    gap_vnd: int
    payout_priced_on: PricedOn | None = None
    booked_priced_on: PricedOn | None = None


def unpaid_either_way(ev: OrderEvidence) -> int | None:
    """What one of the two orders of a mis-linked payment leaves unpaid whichever link is right:
    both were delivered for the same price and one payment came. `None` where that does not hold
    or no link conflicts."""
    amounts = {
        fact.oms_order_payable_vnd if fact.both_delivered and fact.same_payable else None
        for fact in ev.link_conflicts
    }
    return amounts.pop() if len(amounts) == 1 else None


def books_gap(
    a: OrderAssessment, ev: OrderEvidence, contracts: Iterable[ContractRow]
) -> BooksGap | None:
    """The comparison behind the primary finding when it is an amount missing from the books."""
    primary = next((f for f in a.findings if f.code == a.primary), None)
    if primary is None or primary.book_gap_vnd is None:
        return None
    items: dict[str, tuple[BookItem, int | None]] = {
        STALE_FEE_SCHEDULE: (BookItem.PAYMENT_FEE, ev.booked_fee_vnd),
        FEE_NOT_ACCRUED: (BookItem.PAYMENT_FEE, ev.booked_fee_vnd),
        COMMISSION_NOT_ACCRUED: (BookItem.COMMISSION, ev.booked_commission_vnd),
        WITHHOLDING_NOT_ACCRUED: (BookItem.WITHHOLDING, ev.booked_withholding_vnd),
        PLATFORM_SUBSIDY_MISSING: (BookItem.PLATFORM_SUBSIDY, 0),
    }
    item, booked = items.get(primary.code, (None, None))
    if item is None or booked is None:
        return None
    paid = booked + primary.book_gap_vnd
    gap = BooksGap(item, paid, booked, primary.book_gap_vnd)
    if primary.code != STALE_FEE_SCHEDULE:
        return gap
    in_force = {c.contract_id for c in ev.fee_comparisons if c.in_force}
    old = {c.contract_id for c in ev.fee_comparisons if c.superseded and c.equals_booked_fee}
    rows = tuple(contracts)
    return replace(
        gap,
        payout_priced_on=_priced_on(paid, ev, rows, in_force),
        booked_priced_on=_priced_on(booked, ev, rows, old),
    )


def _priced_on(
    fee_vnd: int, ev: OrderEvidence, contracts: Iterable[ContractRow], ids: set[ContractId]
) -> PricedOn | None:
    rows = [row for row in contracts if row.contract_id in ids]
    if len(rows) != 1:
        return None
    (row,) = rows
    return PricedOn(row.contract_id, row.effective_from, _fee_terms(fee_vnd, ev, row))
