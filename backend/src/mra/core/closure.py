"""How a case closes (feature list F20).

A claim for money owed to the merchant closes on a bank credit that matches it, or when an
approver closes it with a reason. A reversal (cancellation, return, refund, chargeback) closes only
when its four legs are done or not applicable. Any other action is closed by an approver with a
reason. The credit is chosen by structured fields only: never by a description.
"""

from collections.abc import Collection, Iterable
from datetime import date
from enum import StrEnum

from mra.core.params import CaseParams
from mra.core.records import BankLine, CounterpartyKind


class ClosureKind(StrEnum):
    CLAIM = "CLAIM"
    REVERSAL = "REVERSAL"
    ACTION = "ACTION"


_REVERSAL_COMPONENTS = frozenset({"REFUND_CUSTOMER", "DISPUTE_CHARGEBACK"})
_CLAIM_COMPONENT = "CLAIM"


def closure_kind(
    cause_code: str | None, component_kinds: Collection[str], p: CaseParams
) -> ClosureKind:
    """The kind of closing a case needs: a reversal by its cause or by a refund or chargeback
    dispute among its components; else a claim when it claims money; else any other action."""
    if cause_code in p.reversal_causes.value or _REVERSAL_COMPONENTS.intersection(component_kinds):
        return ClosureKind.REVERSAL
    if _CLAIM_COMPONENT in component_kinds:
        return ClosureKind.CLAIM
    return ClosureKind.ACTION


def claim_credit(
    lines: Iterable[BankLine],
    *,
    amount_vnd: int,
    provider: str | None,
    sent_on: date,
    taken: Collection[str],
) -> BankLine | None:
    """The one bank credit that closes a claim (`CaseParams.claim_credit_match`): from the claim's
    recipient as a known provider, for exactly the claimed amount, booked on or after the day the
    claim was sent, and not a line the run already explains. None when no line fits, when two or
    more fit (a person chooses), or when the recipient is not known."""
    if provider is None:
        return None
    fits = [
        line
        for line in lines
        if line.amount_vnd == amount_vnd
        and line.amount_vnd > 0
        and line.counterparty_kind is CounterpartyKind.PROVIDER
        and line.counterparty_provider == provider
        and line.booking_date >= sent_on
        and line.statement_line_id not in taken
    ]
    return fits[0] if len(fits) == 1 else None
