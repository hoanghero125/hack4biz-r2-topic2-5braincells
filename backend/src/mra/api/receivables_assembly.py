"""The core's holder summary as the contract's answer: a mapping, no rule, no arithmetic."""

from mra.api.schemas import (
    AgeBand,
    HolderKind,
    HolderRow,
    ReceivableHolders,
    ReceivableItem,
    ReceivableStatus,
)
from mra.core.holders import HolderSummary
from mra.core.params import RuleParams


def holders_of(merchant_id: str, summary: HolderSummary, p: RuleParams) -> ReceivableHolders:
    return ReceivableHolders(
        merchant_id=merchant_id,
        cutoff_date=p.cutoff_date.value,
        bands=[AgeBand(from_days=b.from_days, to_days=b.to_days) for b in summary.buckets],
        holders=[
            HolderRow(
                kind=HolderKind(g.kind.value),
                provider=g.provider,
                not_due_vnd=g.not_due_vnd,
                not_due_count=g.not_due_count,
                overdue_vnd=g.overdue_vnd,
                overdue_count=g.overdue_count,
                overdue_by_age_vnd=list(g.overdue_by_age),
            )
            for g in summary.holders
        ],
        items=[
            ReceivableItem(
                order_id=r.order_id,
                status=ReceivableStatus.OVERDUE if r.overdue else ReceivableStatus.IN_TERM,
                holder_kind=HolderKind(r.kind.value),
                provider=r.provider,
                amount_vnd=r.amount_vnd,
                age_days=r.age_days,
            )
            for r in summary.receivables
        ],
        not_due_vnd=summary.not_due_vnd,
        not_due_count=summary.not_due_count,
        overdue_vnd=summary.overdue_vnd,
        overdue_count=summary.overdue_count,
        overdue_by_age_vnd=list(summary.overdue_by_age),
    )
