"""What an order is entitled to, and how much of it is still due (design 3.6 table).

Used by the signatures and by the sizing, so that both measure money still due the same way.
"""

from enum import StrEnum

from mra.core.evidence import (
    HELD_STATUS,
    PARTIAL_STATUS,
    OrderEvidence,
    PaymentState,
    ProjectionKind,
)
from mra.core.params import OMS_LINKED_ORDER, RuleParams


class BasisLabel(StrEnum):
    """What entitlement rests on (design 3.6 table)."""

    CONTRACTUAL_NET = "CONTRACTUAL_NET"
    ZERO_CANCELLED = "ZERO_CANCELLED"
    NET_AFTER_REFUND = "NET_AFTER_REFUND"
    PROJECTED_NET = "PROJECTED_NET"
    CUSTOMER_PAYABLE = "CUSTOMER_PAYABLE"
    DRAWER_COUNT = "DRAWER_COUNT"


class MoneyLabel(StrEnum):
    """A caveat that travels with a figure wherever it is shown."""

    ASSUMED_CARD_RAIL = "ASSUMED_CARD_RAIL"
    PROJECTION = "PROJECTION"
    CONFLICTING_EVIDENCE = "CONFLICTING_EVIDENCE"
    CAUSE_PENDING = "CAUSE_PENDING"
    NOT_YET_ASSESSED = "NOT_YET_ASSESSED"
    REPORTING_CONVENTION = "REPORTING_CONVENTION"


PENALTY_LINE = "penalty"
REFUND_LINE = "refund"


def order_entitlement(
    ev: OrderEvidence, p: RuleParams
) -> tuple[int, BasisLabel, tuple[MoneyLabel, ...]] | None:
    """Entitlement, its basis and the labels it carries (design 3.6 table); `None` when no row of
    the table covers the order. A penalty on a delivery that really was late is a deduction the
    merchant owes, so it lowers the entitlement. A returned order is owed its net less the confirmed
    refund; while no refund is confirmed it is owed nothing, since everything it receives is owed
    back. A cancelled order is owed nothing, unless its
    customer was refunded in full: it is then owed its net less the refund, as a returned one, so a
    fee the provider keeps is the merchant's cost. A refund on an order that still stands does not
    lower the entitlement. A cash order is sized here at its own net, the order that carries a
    short day included; the sizing adds the day to that order."""
    if ev.is_cancelled and not refunded_in_full(ev):
        return 0, BasisLabel.ZERO_CANCELLED, ()
    if ev.is_cash and ev.cash_day is None:
        return None
    if returned_not_refunded(ev):
        return 0, BasisLabel.NET_AFTER_REFUND, ()
    oms_linked = any(fact.this_order_is_oms_linked for fact in ev.link_conflicts)
    if oms_linked and not ev.captures and ev.oms_says_paid:
        if p.mislinked_exposure_placement.value != OMS_LINKED_ORDER:
            raise ValueError("unsupported placement of a mis-linked payment")
        return ev.order.customer_payable_vnd, BasisLabel.CUSTOMER_PAYABLE, ()
    net = ev.forecast.contractual_net_vnd
    if net is None and ev.is_cash:
        net = ev.order.customer_payable_vnd
    if net is not None and ev.delivered_after_promise is True:
        net += ev.payout_line_totals.get(PENALTY_LINE, 0)
    assumed = (MoneyLabel.ASSUMED_CARD_RAIL,) if ev.forecast.labels else ()
    # Only a sale that no longer stands is owed less by a refund; a cancelled one gets here only
    # when refunded in full.
    refund = ev.confirmed_refund_vnd if ev.is_returned or ev.is_cancelled else 0
    if net is not None:
        if refund:
            return net - refund, BasisLabel.NET_AFTER_REFUND, assumed
        return net, BasisLabel.CONTRACTUAL_NET, assumed
    if ev.projection is not None:
        assumed = (MoneyLabel.ASSUMED_CARD_RAIL,) if ev.projection.assumed_card_rail else ()
        if ev.projection.kind in (ProjectionKind.PARTIAL, ProjectionKind.TRANSFER):
            figure = ev.projection.net_vnd, BasisLabel.CONTRACTUAL_NET, assumed
        else:
            figure = (
                ev.projection.net_vnd,
                BasisLabel.PROJECTED_NET,
                (MoneyLabel.PROJECTION, *assumed),
            )
        if refund:
            return figure[0] - refund, BasisLabel.NET_AFTER_REFUND, figure[2]
        return figure
    if ev.payment_state in (PaymentState.NO_PAYMENT, PaymentState.FAILED_ONLY) and ev.oms_says_paid:
        return ev.order.customer_payable_vnd, BasisLabel.CUSTOMER_PAYABLE, ()
    return None


def held_or_partial(ev: OrderEvidence) -> bool:
    """A payment of the order is held by the provider or paid in part."""
    return any(pay.status in (HELD_STATUS, PARTIAL_STATUS) for pay in ev.payments)


def customer_money_taken_vnd(ev: OrderEvidence) -> int:
    """What was taken from the customer: the captures (cash included), the payments held by the
    provider or paid in part, and a bank transfer matched to the order."""
    taken = sum(pay.amount_vnd for pay in ev.captures)
    taken += sum(
        pay.amount_vnd for pay in ev.payments if pay.status in (HELD_STATUS, PARTIAL_STATUS)
    )
    if ev.matched_transfer is not None:
        taken += ev.matched_transfer.amount_vnd
    return taken


def customer_money_taken(ev: OrderEvidence) -> bool:
    """The customer's money was taken: a successful capture, captured cash, a payment held or paid
    in part, payout lines, or a bank transfer matched to the order."""
    return customer_money_taken_vnd(ev) > 0 or ev.captured_cash_vnd > 0 or bool(ev.payout_lines)


def refunded_in_full(ev: OrderEvidence) -> bool:
    """The customer's money was taken and the completed refunds equal it."""
    taken = customer_money_taken_vnd(ev)
    return taken > 0 and ev.confirmed_refund_vnd == taken


def returned_not_refunded(ev: OrderEvidence) -> bool:
    """A returned order with no refund confirmed whose customer's money was taken or whose payment
    is still to come (a pending transfer, cash on delivery not collected): it is owed nothing."""
    return (
        ev.is_returned
        and not ev.confirmed_refund_vnd
        and (customer_money_taken(ev) or ev.projection is not None)
    )


def customer_money_owed_back_vnd(ev: OrderEvidence) -> int | None:
    """On a cancelled or returned order whose customer's money was taken, the amount taken (held
    and partial payments included) less the completed refunds; `None` on any other order."""
    if not (ev.is_cancelled or ev.is_returned) or not customer_money_taken(ev):
        return None
    return customer_money_taken_vnd(ev) - ev.confirmed_refund_vnd


def money_still_due_vnd(ev: OrderEvidence, p: RuleParams) -> int | None:
    """Entitlement minus money received, before any window rule; `None` for a cash order (sized
    by its drawer count) or one that no row of the table covers. On a sale that still stands, a
    refund deducted from a payout went back to the customer: it is not money still due."""
    position = order_entitlement(ev, p)
    if ev.is_cash or position is None:
        return None
    due = position[0] - ev.money_received_vnd
    if not (ev.is_returned or ev.is_cancelled):
        due += ev.payout_line_totals.get(REFUND_LINE, 0)
    return due
