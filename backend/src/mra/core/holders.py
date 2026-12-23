"""Who holds the money not yet received (BRD R-46 to R-48): the holder of an order's money, the
receivables grouped by holder, and the overdue money split by the ageing buckets.

Money is an int in whole VND. The buckets are the parameter `ageing_bucket_upper_days`, the same
buckets the measures use for money owed. The holder follows the method codes of the order's
payments (`policy.holder_of`); a payment provider is a wallet when its method is an e-wallet and a
gateway otherwise.
"""

from collections.abc import Collection, Iterable, Mapping
from dataclasses import dataclass
from enum import StrEnum

from mra.core.classify import FALSE_PAYMENT_SUCCESS, PARTIAL_PAYMENT
from mra.core.measures import (
    NO_PAYMENT,
    SEVERAL_PROVIDERS,
    ageing_bucket,
    order_provider,
    order_totals,
)
from mra.core.params import TRANSFER_METHODS, WALLET_METHODS, RuleParams
from mra.core.pipeline import MerchantRun
from mra.core.policy import Recipient, holder_of
from mra.core.records import OrderId
from mra.core.scope import MerchantScope
from mra.core.sizing import DifferenceType


class HolderKind(StrEnum):
    CARRIER = "CARRIER"
    MARKETPLACE = "MARKETPLACE"
    WALLET = "WALLET"
    BANK = "BANK"  # a bank transfer: nobody holds the money, the transfer was not made in full
    GATEWAY = "GATEWAY"
    CUSTOMER = "CUSTOMER"  # an underpaid order: the customer still owes, no one holds the money
    UNKNOWN = "UNKNOWN"  # no payment, cash, or payments from more than one group


@dataclass(frozen=True, slots=True)
class Receivable:
    """One order's money not yet received: overdue (with its age in days) or not yet due."""

    order_id: str
    kind: HolderKind
    provider: str | None
    overdue: bool
    amount_vnd: int
    age_days: int | None  # overdue only


@dataclass(frozen=True, slots=True)
class AgeBand:
    from_days: int
    to_days: int | None  # None for the last band


@dataclass(frozen=True, slots=True)
class HolderGroup:
    kind: HolderKind
    provider: str | None
    not_due_vnd: int
    not_due_count: int
    overdue_vnd: int
    overdue_count: int
    overdue_by_age: tuple[int, ...]  # one amount per band


@dataclass(frozen=True, slots=True)
class HolderSummary:
    receivables: tuple[Receivable, ...]
    holders: tuple[HolderGroup, ...]
    buckets: tuple[AgeBand, ...]
    not_due_vnd: int
    not_due_count: int
    overdue_vnd: int
    overdue_count: int
    overdue_by_age: tuple[int, ...]


def holder_kind(method_codes: Collection[str], p: RuleParams) -> HolderKind:
    """The kind of holder of the money of payments with these method codes."""
    who, known_provider = holder_of(method_codes, p)
    if who is Recipient.CARRIER:
        return HolderKind.CARRIER
    if who is Recipient.MARKETPLACE:
        return HolderKind.MARKETPLACE
    if not known_provider or not method_codes:
        return HolderKind.UNKNOWN
    if all(m in TRANSFER_METHODS.value for m in method_codes):
        return HolderKind.BANK
    wallets = {m in WALLET_METHODS.value for m in method_codes}
    if wallets == {True}:
        return HolderKind.WALLET
    return HolderKind.GATEWAY if wallets == {False} else HolderKind.UNKNOWN


def _bands(p: RuleParams) -> tuple[AgeBand, ...]:
    uppers = p.ageing_bucket_upper_days.value
    return tuple(
        AgeBand(0 if i == 0 else uppers[i - 1] + 1, uppers[i] if i < len(uppers) else None)
        for i in range(len(uppers) + 1)
    )


def group_by_holder(rows: Iterable[Receivable], p: RuleParams) -> HolderSummary:
    """Each holder's money not yet due and overdue, the overdue split by age; holders with the
    most overdue first, then the most not yet due, then by kind and provider."""
    items = tuple(rows)
    width = len(p.ageing_bucket_upper_days.value) + 1
    cells: dict[tuple[HolderKind, str | None], list[int]] = {}
    for r in items:
        # [not_due_vnd, not_due_count, overdue_vnd, overdue_count, *by_age]
        cell = cells.setdefault((r.kind, r.provider), [0] * (4 + width))
        if r.overdue:
            cell[2] += r.amount_vnd
            cell[3] += 1
            assert r.age_days is not None
            cell[4 + ageing_bucket(r.age_days, p)] += r.amount_vnd
        else:
            cell[0] += r.amount_vnd
            cell[1] += 1
    groups = sorted(
        (
            HolderGroup(kind, provider, c[0], c[1], c[2], c[3], tuple(c[4:]))
            for (kind, provider), c in cells.items()
        ),
        key=lambda g: (-g.overdue_vnd, -g.not_due_vnd, g.kind.value, g.provider or ""),
    )
    return HolderSummary(
        receivables=items,
        holders=tuple(groups),
        buckets=_bands(p),
        not_due_vnd=sum(g.not_due_vnd for g in groups),
        not_due_count=sum(g.not_due_count for g in groups),
        overdue_vnd=sum(g.overdue_vnd for g in groups),
        overdue_count=sum(g.overdue_count for g in groups),
        overdue_by_age=tuple(sum(g.overdue_by_age[i] for g in groups) for i in range(width)),
    )


def receivables_of_run(
    scope: MerchantScope,
    run: MerchantRun,
    not_due: Mapping[OrderId, int],
    p: RuleParams,
) -> tuple[Receivable, ...]:
    """The merchant's receivables: every order with a shortfall (difference type LOSS) as overdue,
    with its age from the ageing anchor of its cause, and each order of `not_due` (order to the
    amount it still waits for) as not yet due."""
    rows: list[Receivable] = []

    def holder(order_id: OrderId) -> tuple[HolderKind, str | None]:
        ev = run.evidence[order_id]
        provider = order_provider(scope, ev)
        kind = holder_kind([pay.method_code for pay in ev.payments], p)
        return kind, None if provider in (NO_PAYMENT, SEVERAL_PROVIDERS) else provider

    for order_id, a in run.assessments.items():
        if a.difference_type is not DifferenceType.LOSS:
            continue
        totals = order_totals(scope, run, order_id, p)
        age = (
            totals.oldest_owed_days
            if totals.oldest_owed_days is not None
            else totals.oldest_held_days
        )
        kind, provider = holder(order_id)
        # For a shortfall the cause says more than the method: a payment that only reported
        # success left the money with no one, and an underpaid order waits on its customer.
        if a.primary == FALSE_PAYMENT_SUCCESS:
            kind, provider = HolderKind.UNKNOWN, None
        elif a.primary == PARTIAL_PAYMENT:
            kind, provider = HolderKind.CUSTOMER, None
        amount = abs(a.exposure_vnd) if a.exposure_vnd is not None else 0
        rows.append(
            Receivable(order_id, kind, provider, True, amount, age if age is not None else 0)
        )
    for order_id, amount in not_due.items():
        kind, provider = holder(order_id)
        rows.append(Receivable(order_id, kind, provider, False, abs(amount), None))
    return tuple(rows)
