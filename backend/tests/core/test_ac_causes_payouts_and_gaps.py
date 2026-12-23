"""A payout the bank did not credit as booked, and a catalogue that does not call a book-only code
an exception. Mini data set, one merchant altered in memory at a time; no data package needed."""

from dataclasses import replace
from typing import Any

from mra.core.params import DEFAULT_PARAMS
from mra.core.pipeline import MerchantRun, run_merchant
from mra.core.records import BankLineId, OrderId, SettlementId
from mra.core.scope import MerchantScope
from mra.core.sizing import OrderAssessment
from tests.core.causes_support import EXPECTS, scope_of

PLAIN = EXPECTS["matched_plain"].order


def payout_of(scope: MerchantScope, oid: str) -> SettlementId:
    txns = {p.provider_txn_id for p in scope.payments if p.order_id == OrderId(oid)}
    first = next(ln for ln in scope.settlement_lines if ln.provider_txn_id in txns)
    return first.settlement_id


def orders_of_payout(scope: MerchantScope, settlement_id: SettlementId) -> list[str]:
    txns = {
        ln.provider_txn_id for ln in scope.settlement_lines if ln.settlement_id == settlement_id
    }
    return sorted(
        {str(p.order_id) for p in scope.payments if p.provider_txn_id in txns and p.provider_txn_id}
    )


def credits_of(scope: MerchantScope, settlement_id: SettlementId) -> list[Any]:
    ref = scope.settlements[settlement_id].bank_reference
    return [b for b in scope.bank_lines if b.end_to_end_id == ref]


def run_of(scope: MerchantScope) -> MerchantRun:
    return run_merchant(scope, DEFAULT_PARAMS)


def named(finding: Any, settlement_id: str, line_ids: list[str]) -> bool:
    return str(finding.source_id) in (settlement_id, *line_ids)


def no_clean_shape(a: OrderAssessment) -> None:
    assert a.primary == "CAUSE_PENDING"
    assert a.always_review is True


def test_a_payout_credited_short_leaves_its_orders_with_no_clean_shape_and_a_merchant_line() -> (
    None
):
    scope = scope_of(PLAIN)
    sid = payout_of(scope, PLAIN)
    credit = credits_of(scope, sid)[0]
    short = replace(
        scope,
        bank_lines=tuple(
            replace(b, amount_vnd=b.amount_vnd - 50_000)
            if b.statement_line_id == credit.statement_line_id
            else b
            for b in scope.bank_lines
        ),
    )
    run = run_of(short)
    for oid in orders_of_payout(short, sid):
        no_clean_shape(run.assessments[OrderId(oid)])
    found = [
        f
        for f in run.merchant_findings
        if abs(f.amount_vnd) == 50_000 and named(f, str(sid), [str(credit.statement_line_id)])
    ]
    assert found, [(f.kind.value, f.source_id, f.amount_vnd) for f in run.merchant_findings]
    assert all(str(f.source_id) not in {str(o) for o in run.assessments} for f in found)


def test_a_payout_credited_twice_leaves_its_orders_unmatched_and_an_unexplained_line() -> None:
    scope = scope_of(PLAIN)
    sid = payout_of(scope, PLAIN)
    credit = credits_of(scope, sid)[0]
    twice = replace(
        scope,
        bank_lines=(*scope.bank_lines, replace(credit, statement_line_id=BankLineId("BNK-TWICE"))),
    )
    run = run_of(twice)
    for oid in orders_of_payout(twice, sid):
        no_clean_shape(run.assessments[OrderId(oid)])
    extra = [
        f
        for f in run.merchant_findings
        if f.kind.value == "UNEXPLAINED"
        and f.amount_vnd == credit.amount_vnd
        and named(f, str(sid), ["BNK-TWICE"])
    ]
    assert extra, [(f.kind.value, f.source_id, f.amount_vnd) for f in run.merchant_findings]


def test_the_type_is_none_only_when_the_primary_is_none_whatever_the_catalogue_says() -> None:
    oid = EXPECTS["fee_not_accrued"].order
    scope = scope_of(oid)
    assert run_of(scope).assessments[OrderId(oid)].primary == "FEE_NOT_ACCRUED"
    flipped = replace(
        scope,
        reference=replace(
            scope.reference,
            root_causes=tuple(
                replace(c, is_exception=False) if c.root_cause_code == "FEE_NOT_ACCRUED" else c
                for c in scope.reference.root_causes
            ),
        ),
    )
    a = run_of(flipped).assessments[OrderId(oid)]
    assert a.primary == "FEE_NOT_ACCRUED"
    assert a.difference_type.value == "BOOKKEEPING"  # exposure 0 and a finding: never NONE
    assert a.exposure_vnd == 0
