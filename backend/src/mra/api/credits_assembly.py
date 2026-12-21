"""Customer credits tied to no order, as API content: the credit, its suggested orders and the
standing decision of a person."""

from collections.abc import Mapping

from mra.api.schemas import (
    CreditDecisionRecord,
    CreditStatus,
    CreditSuggestion,
    OrderCreditMatch,
    UnmatchedCredit,
    UnmatchedCreditSummary,
)
from mra.core.calendar import local_time
from mra.core.credit_suggest import CreditSuggestions
from mra.core.params import CreditParams
from mra.core.records import OrderId
from mra.core.scope import MerchantScope
from mra.workflow import CreditMatchState, CreditMatchStatus


def taken_by_confirmation(states: Mapping[str, CreditMatchState]) -> dict[str, str]:
    """Order id to the credit it is confirmed for."""
    return {
        s.order_id: line
        for line, s in states.items()
        if s.status is CreditMatchStatus.CONFIRMED and s.order_id is not None
    }


def credit_of(
    scope: MerchantScope,
    credit: CreditSuggestions,
    states: Mapping[str, CreditMatchState],
    p: CreditParams,
) -> UnmatchedCredit:
    """One credit with the state the trail gives it. Orders confirmed for another credit are
    not offered again; orders this credit's person rejected are not offered either."""
    state = states.get(credit.statement_line_id)
    taken = frozenset(
        OrderId(order)
        for order, line in taken_by_confirmation(states).items()
        if line != credit.statement_line_id
    )
    rejected = () if state is None else state.rejected_order_ids
    status = CreditStatus.OPEN if state is None else CreditStatus(state.status.value)
    shown = (
        credit.top(
            taken | frozenset(OrderId(o) for o in rejected), p.credit_match_max_suggestions.value
        )
        if status is CreditStatus.OPEN
        else ()
    )
    return UnmatchedCredit(
        statement_line_id=credit.statement_line_id,
        booking_date=credit.booking_date,
        amount_vnd=credit.amount_vnd,
        status=status,
        confirmed_order_id=None if state is None else state.order_id,
        suggestions=[
            CreditSuggestion(
                order_id=s.order_id,
                rank=s.rank,
                order_time=local_time(scope.orders[s.order_id].order_time),
                channel=scope.orders[s.order_id].channel_code,
                due_vnd=s.due_vnd,
                amount_difference_vnd=s.amount_difference_vnd,
                days_before_credit=s.days_before_credit,
            )
            for s in shown
        ],
        candidate_count=sum(1 for c in credit.candidates if c.order_id not in taken),
        rejected_order_ids=list(rejected),
        decision=(
            None
            if state is None
            else CreditDecisionRecord(
                decided_by_id=state.decided_by_id,
                decided_by_name=state.decided_by_name,
                decided_at=state.decided_at,
            )
        ),
    )


def summary_of(
    credits: list[UnmatchedCredit], booked_without_credit: int
) -> UnmatchedCreditSummary:
    open_ = [c for c in credits if c.status is CreditStatus.OPEN]
    return UnmatchedCreditSummary(
        open_count=len(open_),
        open_amount_vnd=sum(c.amount_vnd for c in open_),
        confirmed_count=sum(1 for c in credits if c.status is CreditStatus.CONFIRMED),
        no_match_count=sum(1 for c in credits if c.status is CreditStatus.NO_MATCH),
        booked_without_credit_count=booked_without_credit,
    )


def order_credit_match(
    credits: tuple[CreditSuggestions, ...],
    states: Mapping[str, CreditMatchState],
    order_id: str,
) -> OrderCreditMatch | None:
    """The credit confirmed for an order, if a person confirmed one."""
    line = taken_by_confirmation(states).get(order_id)
    credit = next((c for c in credits if c.statement_line_id == line), None)
    if line is None or credit is None:
        return None
    state = states[line]
    return OrderCreditMatch(
        statement_line_id=line,
        booking_date=credit.booking_date,
        amount_vnd=credit.amount_vnd,
        decided_by_id=state.decided_by_id,
        decided_by_name=state.decided_by_name,
        decided_at=state.decided_at,
    )
