"""Deterministic two-tier model routing and 467-case evaluation set selection.

Matches docs/proposal/architecture.md section 4.1 & 6.2.
Imports nothing from mra.core.classify, mra.core.sizing, or mra.core.pipeline.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Literal

TierName = Literal["routine", "upper"]

HIGH_EXPOSURE_THRESHOLD_VND = 1_000_000
DEFAULT_IN_TRANSIT_SAMPLE = 50
DEFAULT_CLEAN_NEAR_MISS_SAMPLE = 50


@dataclass(frozen=True, slots=True)
class RoutingSignals:
    """Plain observable facts used to route an order to 'routine' or 'upper' tier.

    Matches architecture.md section 4.1:
    1. Mis-linked payment (link conflict)
    2. Card rail assumed (ASSUMED_CARD_RAIL)
    3. Held payment / projected date (PROJECTION)
    4. High exposure (> 1,000,000 VND)
    """

    has_link_conflict: bool
    assumed_card_rail: bool
    is_projection: bool
    exposure_vnd: int


def routing_reasons(signals: RoutingSignals) -> tuple[str, ...]:
    """Return every hard-case trigger that fires for this order."""
    reasons: list[str] = []
    if signals.has_link_conflict:
        reasons.append("LINK_CONFLICT")
    if signals.assumed_card_rail:
        reasons.append("ASSUMED_CARD_RAIL")
    if signals.is_projection:
        reasons.append("PROJECTION")
    if abs(signals.exposure_vnd) > HIGH_EXPOSURE_THRESHOLD_VND:
        reasons.append("HIGH_EXPOSURE")
    return tuple(reasons)


def is_hard_case(signals: RoutingSignals) -> bool:
    """True when any of the 4 hard-case conditions holds."""
    return bool(routing_reasons(signals))


def select_tier(signals: RoutingSignals) -> TierName:
    """Route to 'upper' (Opus) for hard cases, otherwise 'routine' (Haiku)."""
    return "upper" if is_hard_case(signals) else "routine"


@dataclass(frozen=True, slots=True)
class EvalCandidate:
    """Minimal plain descriptor for selecting the 467-case evaluation set."""

    merchant_id: str
    order_id: str
    category: Literal["EXCEPTION", "IN_TRANSIT", "CLEAN"]
    customer_payable_vnd: int
    near_miss_score: int = 0


@dataclass(frozen=True, slots=True)
class EvalSelection:
    """Selected evaluation cohorts (367 exceptions + 50 in-transit + 50 clean near-miss)."""

    exceptions: tuple[EvalCandidate, ...]
    in_transit_controls: tuple[EvalCandidate, ...]
    clean_controls: tuple[EvalCandidate, ...]

    @property
    def all_cases(self) -> tuple[EvalCandidate, ...]:
        return (*self.exceptions, *self.in_transit_controls, *self.clean_controls)


def _stride_sample(
    items: Sequence[EvalCandidate],
    count: int,
) -> tuple[EvalCandidate, ...]:
    """Deterministic evenly-spaced sample across sorted candidates."""
    if count <= 0 or not items:
        return ()
    ordered = sorted(
        items,
        key=lambda c: (-c.near_miss_score, -c.customer_payable_vnd, c.merchant_id, c.order_id),
    )
    if len(ordered) <= count:
        return tuple(ordered)
    step = len(ordered) / count
    picked = [ordered[int(i * step)] for i in range(count)]
    return tuple(picked)


def select_eval_cases(
    candidates: Sequence[EvalCandidate],
    *,
    in_transit_count: int = DEFAULT_IN_TRANSIT_SAMPLE,
    clean_count: int = DEFAULT_CLEAN_NEAR_MISS_SAMPLE,
) -> EvalSelection:
    """Select all exceptions + deterministic controls (467 cases on the full dataset)."""
    exceptions = tuple(
        sorted(
            (c for c in candidates if c.category == "EXCEPTION"),
            key=lambda c: (c.merchant_id, c.order_id),
        )
    )
    in_transit = _stride_sample(
        [c for c in candidates if c.category == "IN_TRANSIT"],
        in_transit_count,
    )
    # Clean near-miss controls prefer highest near_miss_score (e.g. fee/refund/bank activity)
    # then deterministic stride across the top pool.
    clean_pool = sorted(
        (c for c in candidates if c.category == "CLEAN"),
        key=lambda c: (-c.near_miss_score, -c.customer_payable_vnd, c.merchant_id, c.order_id),
    )
    clean = tuple(clean_pool[:clean_count])
    return EvalSelection(
        exceptions=exceptions,
        in_transit_controls=in_transit,
        clean_controls=clean,
    )
