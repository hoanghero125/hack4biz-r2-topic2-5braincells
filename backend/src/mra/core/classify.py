"""Cause signatures: every rule is tested on every order and every one that holds is kept.

Design 3.5 and 3.6. A signature is a general rule over the structured fields of
`OrderEvidence`. The catalogue (`Reference.root_causes`) supplies `is_exception`, loss stage,
owner, names and default action; this module holds only the signatures.
"""

import hashlib
from collections.abc import Iterable
from dataclasses import dataclass
from enum import StrEnum

from mra.core.evidence import LinkConflictFact, OrderEvidence, PaymentState
from mra.core.forecast import COD_METHOD, PAYMENT_FEE_LINE
from mra.core.params import RuleParams
from mra.core.records import OrderId, Payment, RootCause

IN_TRANSIT = "IN_TRANSIT"
COD_NOT_REMITTED = "COD_NOT_REMITTED"
DUPLICATE_CAPTURE = "DUPLICATE_CAPTURE"
STALE_FEE_SCHEDULE = "STALE_FEE_SCHEDULE"
ORDER_MAPPING_ERROR = "ORDER_MAPPING_ERROR"

IMPLEMENTED_CODES: tuple[str, ...] = (
    IN_TRANSIT,
    COD_NOT_REMITTED,
    DUPLICATE_CAPTURE,
    STALE_FEE_SCHEDULE,
    ORDER_MAPPING_ERROR,
)
"""The catalogue codes whose signatures exist. No total is complete beyond these."""


class Tie(StrEnum):
    """How strong the link behind a finding is (design 3.4)."""

    STRUCTURAL = "STRUCTURAL"
    STRUCTURAL_AND_TEXT = "STRUCTURAL_AND_TEXT"
    CONFLICTING = "CONFLICTING"


@dataclass(frozen=True, slots=True)
class EvidenceRef:
    """A pointer to one record that proves a finding: its table and its opaque identifier."""

    table: str
    record_id: str


@dataclass(frozen=True, slots=True)
class Finding:
    """One cause that holds (design 2.3). A finding on a pair of orders is one finding.

    `finding_id` is stable: derived from the code and the structured keys of the evidence, so
    the same data gives the same id. `orders` names every order the finding spans.
    `explanatory_amount_vnd` is what the cause explains (negative for money held in excess);
    `book_gap_vnd` is the difference between the books and the money, when the cause is one.
    """

    code: str
    finding_id: str
    orders: tuple[OrderId, ...]
    evidence: tuple[EvidenceRef, ...]
    explanatory_amount_vnd: int | None
    book_gap_vnd: int | None
    tie: Tie
    always_review: bool
    cause: RootCause | None = None
    """The catalogue row of `code`. `find_causes` leaves it empty; `run_merchant` attaches it
    from the scope's reference, and everything catalogue-driven is read from it."""


def make_finding_id(code: str, orders: tuple[OrderId, ...], keys: tuple[str, ...]) -> str:
    """A stable id from the code, the sorted orders and the sorted structured keys."""
    text = "|".join((code, ",".join(sorted(orders)), ",".join(sorted(keys))))
    return f"{code}-{hashlib.sha256(text.encode('utf-8')).hexdigest()[:16]}"


def _ref(table: str, record_id: str) -> EvidenceRef:
    return EvidenceRef(table, record_id)


def _refs(*refs: EvidenceRef) -> tuple[EvidenceRef, ...]:
    return tuple(sorted(set(refs), key=lambda r: (r.table, r.record_id)))


def _make(
    code: str,
    orders: tuple[OrderId, ...],
    keys: tuple[str, ...],
    evidence: tuple[EvidenceRef, ...],
    explanatory: int | None,
    book_gap: int | None = None,
    tie: Tie = Tie.STRUCTURAL,
    always_review: bool = False,
) -> Finding:
    ordered = tuple(sorted(orders))
    return Finding(
        code=code,
        finding_id=make_finding_id(code, ordered, keys),
        orders=ordered,
        evidence=evidence,
        explanatory_amount_vnd=explanatory,
        book_gap_vnd=book_gap,
        tie=tie,
        always_review=always_review,
    )


def _due_vnd(ev: OrderEvidence) -> int | None:
    """What the order is entitled to from the forecast or its projection, less what arrived."""
    net = ev.forecast.contractual_net_vnd
    if net is None and ev.projection is not None:
        net = ev.projection.net_vnd
    return None if net is None else net - ev.money_received_vnd


def _payment_refs(payments: tuple[Payment, ...]) -> tuple[EvidenceRef, ...]:
    return tuple(_ref("payment", pay.payment_id) for pay in payments)


def _in_transit(ev: OrderEvidence) -> Finding | None:
    """Money not yet due: a capture, a held payment or an undelivered cash-on-delivery order,
    no payout line, and the cut-off date still inside the window (expected date plus grace)."""
    on_the_way = ev.payment_state in (
        PaymentState.CAPTURED,
        PaymentState.HELD,
        PaymentState.AWAITING_DELIVERY,
    )
    if ev.is_cash or not on_the_way or ev.cutoff_inside_window is not True or ev.payout_lines:
        return None
    paying = ev.captures or ev.payments
    return _make(
        IN_TRANSIT,
        (ev.order_id,),
        tuple(pay.payment_id for pay in paying),
        _refs(_ref("order", ev.order_id), *_payment_refs(paying)),
        _due_vnd(ev),
    )


def _cod_not_remitted(ev: OrderEvidence) -> Finding | None:
    """Cash on delivery collected by the carrier, delivered, remittance still pending, no payout
    line, and the cut-off date past the window."""
    collected = tuple(pay for pay in ev.captures if pay.method_code == COD_METHOD)
    if (
        not collected
        or ev.shipment is None
        or ev.cutoff_inside_window is not False
        or ev.payout_lines
        or not ev.cod_delivered
        or not ev.cod_remittance_pending
    ):
        return None
    return _make(
        COD_NOT_REMITTED,
        (ev.order_id,),
        (*(pay.payment_id for pay in collected), ev.shipment.shipment_id),
        _refs(
            _ref("order", ev.order_id),
            _ref("shipment", ev.shipment.shipment_id),
            *_payment_refs(collected),
        ),
        _due_vnd(ev),
    )


def _duplicate_capture(ev: OrderEvidence) -> Finding | None:
    """Two or more captures of one order for one amount, with distinct transaction ids, none of
    them refunded in full."""
    captures = ev.unrefunded_captures
    txn_ids = {pay.provider_txn_id for pay in captures}
    if (
        len(captures) < 2
        or len({pay.amount_vnd for pay in captures}) != 1
        or None in txn_ids
        or len(txn_ids) != len(captures)
    ):
        return None
    ids = {pay.payment_id for pay in captures}
    lines = tuple(
        _ref("settlement_line", line.line_id)
        for line in ev.payout_lines
        if any(line.provider_txn_id == pay.provider_txn_id for pay in captures)
    )
    return _make(
        DUPLICATE_CAPTURE,
        (ev.order_id,),
        tuple(ids),
        _refs(_ref("order", ev.order_id), *_payment_refs(captures), *lines),
        _due_vnd(ev),
    )


def _stale_fee_schedule(ev: OrderEvidence, p: RuleParams) -> Finding | None:
    """The payout fee equals a contract row in force, the books carry a smaller non-zero fee that
    equals the fee of a row whose period had ended, and the open receivable equals the
    difference."""
    charged, booked = ev.charged_fee_vnd, ev.booked_fee_vnd
    if charged is None or booked is None or booked <= 0 or charged <= booked:
        return None
    gap = charged - booked
    open_ar = ev.book_open_receivable_vnd
    in_force_matches = any(c.in_force and c.equals_charged_fee for c in ev.fee_comparisons)
    superseded = tuple(c for c in ev.fee_comparisons if c.superseded and c.equals_booked_fee)
    if (
        open_ar is None
        or abs(open_ar - gap) > p.amount_tolerance_vnd.value
        or not in_force_matches
        or not superseded
    ):
        return None
    capture = ev.forecast.capture_payment_id
    fee_lines = tuple(
        _ref("settlement_line", line.line_id)
        for line in ev.payout_lines
        if line.line_type == PAYMENT_FEE_LINE
        and any(
            pay.payment_id == capture and pay.provider_txn_id == line.provider_txn_id
            for pay in ev.captures
        )
    )
    contracts = tuple(_ref("contract", c.contract_id) for c in superseded)
    return _make(
        STALE_FEE_SCHEDULE,
        (ev.order_id,),
        (str(capture), *(c.contract_id for c in superseded)),
        _refs(
            _ref("order", ev.order_id),
            _ref("payment", str(capture)),
            _ref("receivable", ev.order_id),
            *contracts,
            *fee_lines,
        ),
        0,
        book_gap=gap,
    )


def _order_mapping_error(fact: LinkConflictFact) -> Finding:
    """A payment whose OMS order differs from the order its gateway reference names: one finding
    for the pair, the same from either order, sized at one payable and always reviewed."""
    c = fact.conflict
    return _make(
        ORDER_MAPPING_ERROR,
        (c.gateway_order_id, c.oms_order_id),
        (c.payment_id,),
        _refs(
            _ref("payment", c.payment_id),
            _ref("order", c.gateway_order_id),
            _ref("order", c.oms_order_id),
        ),
        fact.oms_order_payable_vnd,
        tie=Tie.CONFLICTING,
        always_review=True,
    )


def by_precedence(findings: Iterable[Finding], p: RuleParams) -> tuple[Finding, ...]:
    """The findings in the order of `p.primary_precedence`; a code not listed comes last."""
    rank = {code: n for n, code in enumerate(p.primary_precedence.value)}
    return tuple(
        sorted(findings, key=lambda f: (rank.get(f.code, len(rank)), f.code, f.finding_id))
    )


def find_causes(ev: OrderEvidence, p: RuleParams) -> tuple[Finding, ...]:
    """Every signature in `IMPLEMENTED_CODES` that holds on this order (design 3.6).

    No early exit: each signature is tested on every order. The result follows
    `p.primary_precedence`. A finding that spans two orders is returned for both, equal.
    Catalogue rows are not attached here.
    """
    return by_precedence(
        (
            f
            for f in (
                _in_transit(ev),
                _cod_not_remitted(ev),
                _duplicate_capture(ev),
                _stale_fee_schedule(ev, p),
                *(_order_mapping_error(fact) for fact in ev.link_conflicts),
            )
            if f is not None
        ),
        p,
    )
