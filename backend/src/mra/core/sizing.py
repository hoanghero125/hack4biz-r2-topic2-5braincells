"""Order-level sizing: entitlement, money received, exposure, difference type, one primary.

Design 3.6. Money is a property of the order, not of a cause.
"""

from dataclasses import dataclass
from enum import StrEnum

from mra.core.classify import CANCEL_NOT_REFUNDED, Finding, Tie, by_precedence
from mra.core.clean import clean_shape
from mra.core.entitlement import BasisLabel as BasisLabel  # re-exported with the sizing
from mra.core.entitlement import MoneyLabel as MoneyLabel
from mra.core.entitlement import customer_money_owed_back_vnd, order_entitlement
from mra.core.evidence import CashDayFact, OrderEvidence
from mra.core.params import RuleParams
from mra.core.records import MerchantId, OrderId

PRIMARY_NONE = "NONE"
PRIMARY_CAUSE_PENDING = "CAUSE_PENDING"
PRIMARY_NOT_ASSESSED = "NOT_ASSESSED"
"""`OrderAssessment.primary` is a catalogue code or one of these three bucket values."""


class DifferenceType(StrEnum):
    """What kind of difference the money shows (design 3.6 table)."""

    DELAY = "DELAY"  # inside the window: on the way, not a loss
    LOSS = "LOSS"  # exposure above 0: owed to the merchant
    EXCESS = "EXCESS"  # exposure below 0: held for a customer
    BOOKKEEPING = "BOOKKEEPING"  # exposure 0 and not matched: books or link wrong
    NONE = "NONE"  # matched: a clean shape
    NOT_ASSESSED = "NOT_ASSESSED"  # no row of the entitlement table covers the order; no figure


@dataclass(frozen=True, slots=True)
class OrderAssessment:
    """The money position and verdict of one order (design 2.3, 3.6).

    `entitlement_vnd`, `basis`, `money_received_vnd` and `exposure_vnd` are `None` only on a
    not-yet-assessed order (`difference_type` and `primary` both `NOT_ASSESSED`). Exposure is
    entitlement minus money received, except that the order's own money still due is held back as
    0 while the cut-off is inside the window; it is negative when the merchant holds too much.
    `findings` holds every finding that holds on the order; `primary` is the first by the
    precedence parameter, else `PRIMARY_NONE` when the order has one of the clean shapes
    (`clean.clean_shape`), else `PRIMARY_CAUSE_PENDING`, which always goes to a person.
    `is_exception` comes from the catalogue row of the primary. `book_gap_vnd` is taken from the
    findings. `customer_money_owed_back_vnd` is, on a cancelled or returned order whose
    customer's money was taken, that money less the completed refunds.
    """

    merchant_id: MerchantId
    order_id: OrderId
    entitlement_vnd: int | None
    basis: BasisLabel | None
    money_received_vnd: int | None
    exposure_vnd: int | None
    labels: tuple[MoneyLabel, ...]
    findings: tuple[Finding, ...]
    primary: str
    difference_type: DifferenceType
    is_exception: bool
    always_review: bool
    book_gap_vnd: int | None
    customer_money_owed_back_vnd: int | None = None


def _carry_day_shortage(
    day: CashDayFact, own_entitlement: int, own_received: int
) -> tuple[int, int, BasisLabel, tuple[MoneyLabel, ...]]:
    """Entitlement, money received, basis and labels of the order that carries a short cash day.

    The order is entitled to the day's expected cash; money received is the day's counted cash
    less the order's own difference (its own entitlement minus its captured cash net of completed
    refunds), the difference every other cash order of the day shows. Exposure is then the day's
    shortage plus that difference, so the convention decides only which order shows the day, never
    how large the day's total is. With no own difference, money received is the counted cash.
    The carrier has an own difference only when every standing cash order of the day has one
    (`evidence.choose_cash_carrier`); that difference has no cause, so it is labelled
    `CAUSE_PENDING` as well."""
    own_difference = own_entitlement - own_received
    pending = (MoneyLabel.CAUSE_PENDING,) if own_difference else ()
    return (
        day.expected_cash_vnd,
        day.counted_cash_vnd - own_difference,
        BasisLabel.DRAWER_COUNT,
        (MoneyLabel.REPORTING_CONVENTION, *pending),
    )


def cash_own_difference(ev: OrderEvidence, p: RuleParams) -> int | None:
    """A cash order's own difference: its entitlement at its own net minus the cash it took net of
    completed refunds; `None` for an order that is not cash or that no row of the table covers."""
    position = order_entitlement(ev, p)
    if not ev.is_cash or position is None:
        return None
    return position[0] - (ev.captured_cash_vnd - ev.confirmed_refund_vnd)


def _leaves_a_remainder(findings: tuple[Finding, ...], gap: int, ev: OrderEvidence) -> bool:
    """The findings do not account for the order's money. They account for the gap between
    entitlement and money received when it is 0, or equals what one finding explains, or what they
    explain together; and for the customer's money owed back on a cancelled or returned order only
    through `CANCEL_NOT_REFUNDED`."""
    amounts = [f.explanatory_amount_vnd or 0 for f in findings]
    gap_explained = gap == 0 or gap in amounts or gap == sum(amounts)
    owed_back = customer_money_owed_back_vnd(ev) or 0
    owed_explained = owed_back <= 0 or any(f.code == CANCEL_NOT_REFUNDED for f in findings)
    return not (gap_explained and owed_explained)


def assess_order(
    ev: OrderEvidence, findings: tuple[Finding, ...], p: RuleParams
) -> OrderAssessment:
    """Size one order and place it in exactly one difference type and one primary bucket.

    Entitlement follows the table of design 3.6; money received is the evidence's; exposure is
    entitlement minus money received, with money still due held at 0 while the cut-off is inside
    the window. A finding carries its catalogue row in `cause`; `is_exception` is read only from
    attached rows. At exposure 0 with nothing held back the type is `NONE` only when the primary
    is `NONE`, and `BOOKKEEPING` otherwise, whatever the catalogue marks as an exception. An
    order with no row of the table covering it is not assessed: no figure, no exposure, type and
    primary `NOT_ASSESSED`. An order with no finding is `NONE` only when it has a clean shape;
    otherwise it is `CAUSE_PENDING`, always reviewed, whose type follows the money. An order whose
    findings do not account for its money keeps its primary and carries a `CAUSE_PENDING` part,
    always reviewed.
    """
    ordered = by_precedence(findings, p)
    position = order_entitlement(ev, p)
    labels: list[MoneyLabel] = []
    if any(f.tie is Tie.CONFLICTING for f in ordered):
        labels.append(MoneyLabel.CONFLICTING_EVIDENCE)
    entitlement: int | None = None
    basis: BasisLabel | None = None
    received: int | None = None
    exposure: int | None = None
    carrier_pending = False  # the order carrying a short day has an own difference of no cause
    remainder = False  # the findings do not account for the order's money: a part for a person
    if position is None:
        difference = DifferenceType.NOT_ASSESSED
        primary = PRIMARY_NOT_ASSESSED
        labels.append(MoneyLabel.NOT_YET_ASSESSED)
    else:
        entitlement, basis, carried = position
        received = ev.money_received_vnd
        if ev.is_cash:
            # A cash order shows the cash it took net of completed refunds.
            received = ev.captured_cash_vnd - ev.confirmed_refund_vnd
        inside = ev.cutoff_inside_window is True
        # Inside the window only the order's own money still due is held back; an excess shows at
        # once.
        held_back = max(entitlement - received, 0) if inside else 0
        if ev.is_cash and ev.cash_day is not None and ev.cash_day.carries_day_shortage:
            # A drawer count is realised on the day it is counted, so the day's shortage that this
            # order carries is not held back by the window.
            entitlement, received, basis, carried = _carry_day_shortage(
                ev.cash_day, entitlement, received
            )
            carrier_pending = MoneyLabel.CAUSE_PENDING in carried
        labels.extend(carried)
        exposure = entitlement - received - held_back
        if ordered:
            primary = ordered[0].code
            remainder = _leaves_a_remainder(ordered, entitlement - received, ev)
            if remainder:
                labels.append(MoneyLabel.CAUSE_PENDING)
        elif clean_shape(ev, entitlement, received) is not None:
            primary = PRIMARY_NONE
        else:
            # No catalogue cause and no clean shape: never matched, a person decides.
            primary = PRIMARY_CAUSE_PENDING
            labels.append(MoneyLabel.CAUSE_PENDING)
        if exposure > 0:
            difference = DifferenceType.LOSS
        elif exposure < 0:
            difference = DifferenceType.EXCESS
        elif held_back:
            difference = DifferenceType.DELAY
        else:
            # Matched only with a clean shape, whatever the catalogue marks as an exception.
            difference = (
                DifferenceType.NONE if primary == PRIMARY_NONE else DifferenceType.BOOKKEEPING
            )
    lead = ordered[0].cause if ordered else None
    gaps = [f.book_gap_vnd for f in ordered if f.book_gap_vnd is not None]
    return OrderAssessment(
        merchant_id=ev.merchant_id,
        order_id=ev.order_id,
        entitlement_vnd=entitlement,
        basis=basis,
        money_received_vnd=received,
        exposure_vnd=exposure,
        labels=tuple(sorted(set(labels))),
        findings=ordered,
        primary=primary,
        difference_type=difference,
        is_exception=(lead.is_exception if lead is not None else primary == PRIMARY_CAUSE_PENDING),
        always_review=any(f.always_review for f in ordered)
        or bool(ev.transfer_candidate_lines)
        or carrier_pending
        or remainder
        or primary == PRIMARY_CAUSE_PENDING,
        book_gap_vnd=sum(gaps) if gaps else None,
        customer_money_owed_back_vnd=customer_money_owed_back_vnd(ev),
    )
