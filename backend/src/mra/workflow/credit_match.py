"""An accountant's decision on a customer credit tied to no order (F06), read from the audit trail.

Nothing is stored beside the trail. A decision is one `CREDIT_MATCH_RECORDED` event about the bank
line, an undo is one `CREDIT_MATCH_UNDONE` event, and the current state of a line is replayed from
its events in sequence order: an undo takes back the latest decision that is still standing.
A decision is a person's record. It changes no figure computed from the data package.
"""

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum

from mra.workflow.types import AuditEvent, AuditEventType, SubjectType


class CreditMatchDecision(StrEnum):
    CONFIRM = "CONFIRM"  # this order is the sale behind the credit
    REJECT = "REJECT"  # this suggested order is not
    NONE_FITS = "NONE_FITS"  # no order of the list is


class CreditMatchStatus(StrEnum):
    OPEN = "OPEN"  # no decision closes the credit; suggestions may have been rejected
    CONFIRMED = "CONFIRMED"
    NO_MATCH = "NO_MATCH"


@dataclass(frozen=True)
class CreditMatchState:
    """What the trail says about one bank line. `order_id` is the confirmed order; the `decided_*`
    fields name the latest decision that still stands."""

    statement_line_id: str
    status: CreditMatchStatus
    order_id: str | None
    rejected_order_ids: tuple[str, ...]
    decided_by_id: str
    decided_by_name: str
    decided_at: datetime


@dataclass(frozen=True)
class _Standing:
    decision: CreditMatchDecision
    order_id: str | None
    event: AuditEvent


def standing_decisions(events: Iterable[AuditEvent]) -> dict[str, list[_Standing]]:
    """Per bank line, the decisions not taken back, oldest first, replayed in sequence order."""
    stacks: dict[str, list[_Standing]] = {}
    for event in sorted(events, key=lambda e: e.sequence):
        if event.subject_type is not SubjectType.BANK_LINE:
            continue
        stack = stacks.setdefault(event.subject_id, [])
        if event.event_type is AuditEventType.CREDIT_MATCH_RECORDED:
            order = event.payload.get("orderId")
            stack.append(
                _Standing(
                    CreditMatchDecision(str(event.payload["decision"])),
                    None if order is None else str(order),
                    event,
                )
            )
        elif event.event_type is AuditEventType.CREDIT_MATCH_UNDONE and stack:
            stack.pop()
    return {line: stack for line, stack in stacks.items() if stack}


def state_of(line: str, stack: list[_Standing]) -> CreditMatchState:
    closing = next(
        (s for s in stack if s.decision is not CreditMatchDecision.REJECT),
        None,
    )
    if closing is None:
        status, order = CreditMatchStatus.OPEN, None
    elif closing.decision is CreditMatchDecision.CONFIRM:
        status, order = CreditMatchStatus.CONFIRMED, closing.order_id
    else:
        status, order = CreditMatchStatus.NO_MATCH, None
    last = stack[-1].event
    return CreditMatchState(
        statement_line_id=line,
        status=status,
        order_id=order,
        rejected_order_ids=tuple(
            s.order_id
            for s in stack
            if s.decision is CreditMatchDecision.REJECT and s.order_id is not None
        ),
        decided_by_id=last.actor_id,
        decided_by_name=last.actor_display_name,
        decided_at=last.occurred_at,
    )


def states_of(events: Iterable[AuditEvent]) -> dict[str, CreditMatchState]:
    return {line: state_of(line, stack) for line, stack in standing_decisions(events).items()}
