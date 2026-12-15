"""Bank lines, classified by structured fields only (design 3.4).

Free text corroborates and never classifies: the only text-derived input is the set of this
merchant's own order references found in a line's description (`BankLine.description_order_refs`).
"""

from collections import defaultdict
from dataclasses import dataclass, replace
from datetime import date, timedelta
from enum import StrEnum

from mra.core.calendar import local_time
from mra.core.forecast import CAPTURE_STATUS
from mra.core.match import MatchSet
from mra.core.params import RuleParams
from mra.core.records import (
    BankLine,
    BankLineId,
    CounterpartyKind,
    MerchantId,
    OrderId,
    SettlementId,
)
from mra.core.scope import MerchantScope
from mra.core.tie import Tie

SALE_LINE = "sale"
TRANSFER_METHOD = "TRANSFER"
PENDING_STATUS = "pending"
CARD_METHOD = "CARD"


class BankLineKind(StrEnum):
    """The seven classes of design 3.4; every bank line is in exactly one."""

    PAYOUT = "PAYOUT"
    BANK_INTEREST = "BANK_INTEREST"
    BANK_FEE = "BANK_FEE"
    OWNER_TOPUP = "OWNER_TOPUP"
    CUSTOMER_TRANSFER = "CUSTOMER_TRANSFER"
    ACQUIRER_DEBIT = "ACQUIRER_DEBIT"
    OTHER = "OTHER"


@dataclass(frozen=True, slots=True)
class BankLineClass:
    """One classified bank line.

    `order_id` is the order a customer transfer is matched to or an acquirer debit is tied to,
    else `None`. `candidates` lists the orders when a pairing is ambiguous (then `order_id` is
    `None` and the line goes to a person). `tie` is `None` for a line with no order.
    `text_names_same_order` is the corroboration fact: `None` when the description names no
    order at all, else whether it names the order the line is tied to.
    """

    statement_line_id: BankLineId
    merchant_id: MerchantId
    kind: BankLineKind
    amount_vnd: int
    booking_date: date
    settlement_id: SettlementId | None = None  # the payout a PAYOUT line links to
    order_id: OrderId | None = None
    candidates: tuple[OrderId, ...] = ()
    tie: Tie | None = None
    text_names_same_order: bool | None = None


def _kind(line: BankLine, payout: bool, card_providers: frozenset[str]) -> BankLineKind:
    """The class of design 3.4, in order: payout link, own bank, own account, debit by the
    provider of a captured card payment, any other credit, else unexplained."""
    if payout:
        return BankLineKind.PAYOUT
    amount = line.amount_vnd
    if line.counterparty_kind is CounterpartyKind.OWN_BANK and amount != 0:
        return BankLineKind.BANK_INTEREST if amount > 0 else BankLineKind.BANK_FEE
    if line.counterparty_kind is CounterpartyKind.OWN_ACCOUNT and amount > 0:
        return BankLineKind.OWNER_TOPUP
    if (
        line.counterparty_kind is CounterpartyKind.PROVIDER
        and amount < 0
        and line.counterparty_provider in card_providers
    ):
        return BankLineKind.ACQUIRER_DEBIT
    if amount > 0:
        return BankLineKind.CUSTOMER_TRANSFER
    return BankLineKind.OTHER


def _corroboration(line: BankLine, scope: MerchantScope, order_id: OrderId) -> bool | None:
    """`None` when the description names no order of this merchant, else whether it names this
    one. A fact for a person to read; it never decides a class."""
    if not line.description_order_refs:
        return None
    return scope.orders[order_id].channel_order_ref in line.description_order_refs


def _match_transfers(
    scope: MerchantScope,
    links: MatchSet,
    credits: list[BankLine],
    p: RuleParams,
) -> dict[BankLineId, tuple[OrderId | None, tuple[OrderId, ...]]]:
    """One-to-one matching of pending bank-transfer payments to customer credits: same amount and a
    credit date 0 to the window after initiation. An order is matched to a credit only when each
    is the other's only candidate; otherwise the credits keep the candidate orders."""
    window = p.transfer_match_window_days.value
    credits_of: dict[OrderId, set[BankLineId]] = defaultdict(set)
    orders_of: dict[BankLineId, set[OrderId]] = defaultdict(set)
    for pay in scope.payments:
        order_id = links.order_of_payment.get(pay.payment_id)
        if order_id is None or pay.method_code != TRANSFER_METHOD or pay.status != PENDING_STATUS:
            continue
        start = local_time(pay.initiated_at).date()
        for credit in credits:
            if credit.amount_vnd == pay.amount_vnd and (
                timedelta(0) <= credit.booking_date - start <= timedelta(days=window)
            ):
                credits_of[order_id].add(credit.statement_line_id)
                orders_of[credit.statement_line_id].add(order_id)
    result: dict[BankLineId, tuple[OrderId | None, tuple[OrderId, ...]]] = {}
    for credit_id, orders in orders_of.items():
        (only,) = orders if len(orders) == 1 else (None,)
        if only is not None and len(credits_of[only]) == 1:
            result[credit_id] = (only, ())
        else:
            result[credit_id] = (None, tuple(sorted(orders)))
    return result


def _shortlist(
    scope: MerchantScope, links: MatchSet, debit: BankLine, p: RuleParams
) -> dict[OrderId, int]:
    """Orders that could be the sale behind an acquirer debit, by structure only: a captured
    payment of the debit's provider, paid out before the debit and within the look-back, where the
    debit exceeds the payable. Each order maps to debit minus payable."""
    found: dict[OrderId, int] = {}
    look_back = timedelta(days=p.dispute_look_back_days.value)
    for pay in scope.payments:
        order_id = links.order_of_payment.get(pay.payment_id)
        if (
            order_id is None
            or pay.status != CAPTURE_STATUS
            or pay.method_code != CARD_METHOD
            or pay.provider_code != debit.counterparty_provider
        ):
            continue
        paid = [
            scope.settlements[line.settlement_id].settlement_date
            for line in links.lines_by_payment.get(pay.payment_id, ())
            if line.line_type == SALE_LINE and line.settlement_id in scope.settlements
        ]
        payable = scope.orders[order_id].customer_payable_vnd
        gap = -debit.amount_vnd - payable
        if paid and min(paid) < debit.booking_date <= min(paid) + look_back and gap > 0:
            found[order_id] = gap
    return found


def _tie_debit(
    scope: MerchantScope, links: MatchSet, debit: BankLine, p: RuleParams
) -> tuple[OrderId | None, tuple[OrderId, ...], Tie | None]:
    """The order a debit is tied to: the one shortlisted order whose gap equals the dispute
    handling charge (`STRUCTURAL`); else the text may select among the shortlist only
    (`STRUCTURAL_AND_TEXT`); else none, with the shortlist as candidates."""
    shortlist = _shortlist(scope, links, debit, p)
    charge = p.dispute_handling_charge_vnd.value
    tied = sorted(o for o, gap in shortlist.items() if gap == charge)
    if len(tied) == 1:
        return tied[0], (), Tie.STRUCTURAL
    pool = tied if tied else sorted(shortlist)
    named = [o for o in pool if _corroboration(debit, scope, o) is True]
    if len(named) == 1:
        return named[0], (), Tie.STRUCTURAL_AND_TEXT
    return None, tuple(pool), None


def payouts_named_by_bank_lines(scope: MerchantScope) -> dict[BankLineId, list[SettlementId]]:
    """For every bank line, the payouts whose bank reference equals its end-to-end id."""
    settlements_of_reference: dict[str, list[SettlementId]] = defaultdict(list)
    for settlement_id, settlement in scope.settlements.items():
        settlements_of_reference[settlement.bank_reference].append(settlement_id)
    return {
        line.statement_line_id: settlements_of_reference.get(line.end_to_end_id, [])
        if line.end_to_end_id is not None
        else []
        for line in scope.bank_lines
    }


def payout_credit_differences(scope: MerchantScope) -> dict[SettlementId, int]:
    """For every payout whose bank credits do not add up to its net, the credits less the net:
    negative when the bank received less (or nothing), positive when it received more (a payout
    credited twice). The credits of a payout are the bank lines that name it and no other payout."""
    amounts = {line.statement_line_id: line.amount_vnd for line in scope.bank_lines}
    credited: dict[SettlementId, int] = {}
    for line_id, paid in payouts_named_by_bank_lines(scope).items():
        if len(paid) == 1:
            credited[paid[0]] = credited.get(paid[0], 0) + amounts[line_id]
    return {
        settlement_id: credited.get(settlement_id, 0) - settlement.net_vnd
        for settlement_id, settlement in scope.settlements.items()
        if credited.get(settlement_id, 0) != settlement.net_vnd
    }


def classify_bank_lines(
    scope: MerchantScope, links: MatchSet, p: RuleParams
) -> tuple[BankLineClass, ...]:
    """One `BankLineClass` for every bank line of the scope, sorted by statement line id. A line
    whose reference is the bank reference of a payout is a `PAYOUT`; when several payouts share
    that reference no payout is chosen, and the line links to none."""
    paid_by = payouts_named_by_bank_lines(scope)
    payout_lines = {line_id for line_id, paid in paid_by.items() if paid}
    payout_of = {line_id: paid[0] for line_id, paid in paid_by.items() if len(paid) == 1}
    card_providers = frozenset(
        pay.provider_code
        for pay in scope.payments
        if pay.status == CAPTURE_STATUS and pay.method_code == CARD_METHOD
    )
    kinds = {
        line.statement_line_id: _kind(line, line.statement_line_id in payout_lines, card_providers)
        for line in scope.bank_lines
    }
    credits = [
        line
        for line in scope.bank_lines
        if kinds[line.statement_line_id] is BankLineKind.CUSTOMER_TRANSFER
    ]
    transfers = _match_transfers(scope, links, credits, p)
    result: list[BankLineClass] = []
    for line in scope.bank_lines:
        kind = kinds[line.statement_line_id]
        record = BankLineClass(
            statement_line_id=line.statement_line_id,
            merchant_id=line.merchant_id,
            kind=kind,
            amount_vnd=line.amount_vnd,
            booking_date=line.booking_date,
            settlement_id=payout_of.get(line.statement_line_id),
        )
        if kind is BankLineKind.CUSTOMER_TRANSFER:
            order_id, candidates = transfers.get(line.statement_line_id, (None, ()))
            record = replace(
                record,
                order_id=order_id,
                candidates=candidates,
                tie=None if order_id is None else Tie.STRUCTURAL,
                text_names_same_order=None
                if order_id is None
                else _corroboration(line, scope, order_id),
            )
        elif kind is BankLineKind.ACQUIRER_DEBIT:
            order_id, candidates, tie = _tie_debit(scope, links, line, p)
            record = replace(
                record,
                order_id=order_id,
                candidates=candidates,
                tie=tie,
                text_names_same_order=None
                if order_id is None
                else _corroboration(line, scope, order_id),
            )
        result.append(record)
    return tuple(sorted(result, key=lambda c: c.statement_line_id))
