"""What the case file states beside an AI answer: whether its question is put to a person, and the
refund the rules computed.
"""

from dataclasses import dataclass
from enum import StrEnum

from mra.core.classify import DUPLICATE_CAPTURE
from mra.core.params import CaseFileParams


class DeductedOn(StrEnum):
    """The sale whose fees and deductions the refund also gives back."""

    EXTRA_PAYMENT = "EXTRA_PAYMENT"
    CANCELLED_ORDER = "CANCELLED_ORDER"


@dataclass(frozen=True, slots=True)
class RefundDue:
    """What the customer is owed, and the part of it that never reached the merchant because the
    provider or the marketplace deducted it (0 when nothing was deducted)."""

    amount_vnd: int
    deducted_vnd: int
    deducted_on: DeductedOn


def asks_a_person(cause: str, p: CaseFileParams) -> bool:
    """Whether the answer's question is put to a person: not when it asks about a date the case
    file already shows."""
    return cause not in p.date_question_causes.value


def refund_due(
    cause: str, action_amount_vnd: int | None, exposure_vnd: int | None, p: CaseFileParams
) -> RefundDue | None:
    """The refund of a case where money goes back to the customer. The exposure is the money the
    merchant holds, negative, so what is missing from it is what was deducted."""
    if cause not in p.refund_causes.value or action_amount_vnd is None:
        return None
    held = 0 if exposure_vnd is None else -exposure_vnd
    return RefundDue(
        amount_vnd=action_amount_vnd,
        deducted_vnd=action_amount_vnd - held if 0 < held < action_amount_vnd else 0,
        deducted_on=(
            DeductedOn.EXTRA_PAYMENT if cause == DUPLICATE_CAPTURE else DeductedOn.CANCELLED_ORDER
        ),
    )
