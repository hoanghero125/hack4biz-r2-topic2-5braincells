"""Order-level sizing: entitlement, money received, exposure, difference type, one primary.

Design 3.6. Money is a property of the order, not of a cause.
"""

from dataclasses import dataclass
from enum import StrEnum

from mra.core.classify import Finding, Tie, by_precedence
from mra.core.evidence import OrderEvidence, PaymentState, ProjectionKind
from mra.core.params import OMS_LINKED_ORDER, RuleParams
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
    BOOKKEEPING = "BOOKKEEPING"  # exposure 0, an exception finding: books or link wrong
    NONE = "NONE"  # matched
    NOT_ASSESSED = "NOT_ASSESSED"  # a state this item does not cover; no exposure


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


@dataclass(frozen=True, slots=True)
class OrderAssessment:
    """The money position and verdict of one order (design 2.3, 3.6).

    `entitlement_vnd`, `basis`, `money_received_vnd` and `exposure_vnd` are `None` only on a
    not-yet-assessed order (`difference_type` and `primary` both `NOT_ASSESSED`). Exposure is 0
    while the cut-off is inside the window, otherwise entitlement minus money received; it is
    negative when the merchant holds too much. `findings` holds every finding that holds on the
    order; `primary` is the first by the precedence parameter, else `PRIMARY_CAUSE_PENDING` when
    exposure is non-zero and no finding holds, else `PRIMARY_NONE`. `is_exception` comes from
    the catalogue row of the primary. `book_gap_vnd` is taken from the findings.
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


def _entitlement(
    ev: OrderEvidence, p: RuleParams
) -> tuple[int, BasisLabel, tuple[MoneyLabel, ...]] | None:
    """Entitlement, its basis and the labels it carries (design 3.6 table); `None` when no row of
    the table covers the order."""
    if ev.is_cash:
        return None
    if ev.is_cancelled:
        return 0, BasisLabel.ZERO_CANCELLED, ()
    oms_linked = any(fact.this_order_is_oms_linked for fact in ev.link_conflicts)
    if oms_linked and not ev.captures and ev.oms_says_paid:
        if p.mislinked_exposure_placement.value != OMS_LINKED_ORDER:
            raise ValueError("unsupported placement of a mis-linked payment")
        return ev.order.customer_payable_vnd, BasisLabel.CUSTOMER_PAYABLE, ()
    net = ev.forecast.contractual_net_vnd
    assumed = (MoneyLabel.ASSUMED_CARD_RAIL,) if ev.forecast.labels else ()
    if net is not None:
        if ev.is_returned and ev.confirmed_refund_vnd:
            return net - ev.confirmed_refund_vnd, BasisLabel.NET_AFTER_REFUND, assumed
        return net, BasisLabel.CONTRACTUAL_NET, assumed
    if ev.projection is not None:
        assumed = (MoneyLabel.ASSUMED_CARD_RAIL,) if ev.projection.assumed_card_rail else ()
        if ev.projection.kind is ProjectionKind.PARTIAL:
            return ev.projection.net_vnd, BasisLabel.CONTRACTUAL_NET, assumed
        return ev.projection.net_vnd, BasisLabel.PROJECTED_NET, (MoneyLabel.PROJECTION, *assumed)
    if ev.payment_state in (PaymentState.NO_PAYMENT, PaymentState.FAILED_ONLY) and ev.oms_says_paid:
        return ev.order.customer_payable_vnd, BasisLabel.CUSTOMER_PAYABLE, ()
    return None


def assess_order(
    ev: OrderEvidence, findings: tuple[Finding, ...], p: RuleParams
) -> OrderAssessment:
    """Size one order and place it in exactly one difference type and one primary bucket.

    Entitlement follows the table of design 3.6; money received is the evidence's; exposure is 0
    while the cut-off is inside the window, else entitlement minus money received. A finding
    carries its catalogue row in `cause`; `is_exception` and the bookkeeping type are read only
    from attached rows, so a finding without a row contributes neither. An order with no row of
    the table covering it is not assessed: no figure, no exposure, type and primary
    `NOT_ASSESSED`. Exposure with no finding is `CAUSE_PENDING`, whose type follows the money.
    """
    ordered = by_precedence(findings, p)
    position = _entitlement(ev, p)
    labels: list[MoneyLabel] = []
    if any(f.tie is Tie.CONFLICTING for f in ordered):
        labels.append(MoneyLabel.CONFLICTING_EVIDENCE)
    entitlement: int | None = None
    basis: BasisLabel | None = None
    received: int | None = None
    exposure: int | None = None
    if position is None:
        difference = DifferenceType.NOT_ASSESSED
        primary = PRIMARY_NOT_ASSESSED
        labels.append(MoneyLabel.NOT_YET_ASSESSED)
    else:
        entitlement, basis, carried = position
        labels.extend(carried)
        received = ev.money_received_vnd
        inside = ev.cutoff_inside_window is True
        exposure = 0 if inside else entitlement - received
        exception = any(f.cause is not None and f.cause.is_exception for f in ordered)
        if inside and received < entitlement:
            difference = DifferenceType.DELAY
        elif exposure > 0:
            difference = DifferenceType.LOSS
        elif exposure < 0:
            difference = DifferenceType.EXCESS
        else:
            difference = DifferenceType.BOOKKEEPING if exception else DifferenceType.NONE
        if ordered:
            primary = ordered[0].code
        elif exposure:
            primary = PRIMARY_CAUSE_PENDING
            labels.append(MoneyLabel.CAUSE_PENDING)
        else:
            primary = PRIMARY_NONE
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
        always_review=any(f.always_review for f in ordered),
        book_gap_vnd=sum(gaps) if gaps else None,
    )
