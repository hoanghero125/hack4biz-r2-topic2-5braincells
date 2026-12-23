"""Shared helpers for the action policy tests: the mini data set decided once per merchant, the two
money formats and the day format written out again, a calendar of our own, and a small ledger that
applies journal lines to a sub-ledger row. Nothing here calls the policy to work out an
expectation."""

import functools
from collections.abc import Iterable, Mapping
from dataclasses import replace
from datetime import date
from typing import Any

from mra.core.params import DEFAULT_PARAMS, RuleParams
from mra.core.pipeline import MerchantRun, run_merchant
from mra.core.policy import Determination, JournalLine, NoAction, ProposalPlan, Wait, decide
from mra.core.records import MerchantId, OrderId
from mra.core.scope import MerchantScope
from mra.core.sizing import OrderAssessment
from tests.core.assess_builders import World, add_mislinked
from tests.core.causes_support import mini_dataset, scope_of
from tests.core.mini_world import add_bd as add_business_days

Decision = NoAction | Wait | ProposalPlan

__all__ = [
    "Decision",
    "add_business_days",
    "apply_lines",
    "assessment_in",
    "assessment_of",
    "decide_in",
    "decide_mini",
    "dmy",
    "evidence_ids",
    "line_tuples",
    "plan_in",
    "plan_of",
    "rename_provider",
    "synthetic_pair",
    "vnd_en",
    "vnd_vi",
    "wait_in",
    "wait_of",
]

# --- the formats of the product, written out again ----------------------------------------------


def vnd_vi(amount: int) -> str:
    """Whole VND in Vietnamese: dots between thousands, the dong sign after."""
    return f"{amount:,}".replace(",", ".") + " ₫"


def vnd_en(amount: int) -> str:
    """Whole VND in English, as the web app prints it in both languages: dots between thousands,
    the dong sign after."""
    return f"{amount:,}".replace(",", ".") + " ₫"


def dmy(day: date) -> str:
    return f"{day.day:02d}/{day.month:02d}/{day.year:04d}"


# --- the mini data set ---------------------------------------------------------------------------


@functools.cache
def _mini_run(merchant_id: str) -> MerchantRun:
    return run_merchant(mini_dataset().scope(MerchantId(merchant_id)), DEFAULT_PARAMS)


@functools.cache
def synthetic_pair() -> tuple[MerchantScope, str, str]:
    """A synthetic merchant with a mis-linked pair that has a fee booked: the scope, the order the
    order system links (`O-K92`) and the order the gateway reference names (`O-3QX`). Payable
    100,000; fee 1,500; bank booked 98,500 on the first, open receivable 98,500 on the second."""
    world = World()
    oms, gateway = add_mislinked(world, "L1", "O-K92", "O-3QX")
    return world.scope(), str(oms), str(gateway)


def mini_merchant_run(order_id: str) -> MerchantRun:
    return _mini_run(str(scope_of(order_id).merchant.merchant_id))


def decide_mini(
    order_id: str,
    *,
    determination: Determination | None = None,
    as_of: date | None = None,
    p: RuleParams = DEFAULT_PARAMS,
) -> Decision:
    """The decision for one mini order, from the run of its merchant."""
    if p is DEFAULT_PARAMS:
        run = mini_merchant_run(order_id)
    else:
        run = run_merchant(scope_of(order_id), p)
    return decide(run, OrderId(order_id), p, determination=determination, as_of=as_of)


def assessment_of(order_id: str, p: RuleParams = DEFAULT_PARAMS) -> OrderAssessment:
    run = (
        mini_merchant_run(order_id) if p is DEFAULT_PARAMS else run_merchant(scope_of(order_id), p)
    )
    return run.assessments[OrderId(order_id)]


def decide_in(
    scope: MerchantScope,
    order_id: str,
    *,
    determination: Determination | None = None,
    as_of: date | None = None,
    p: RuleParams = DEFAULT_PARAMS,
) -> Decision:
    """The decision for one order of a scope built or altered in memory."""
    return decide(
        run_merchant(scope, p), OrderId(order_id), p, determination=determination, as_of=as_of
    )


def assessment_in(
    scope: MerchantScope, order_id: str, p: RuleParams = DEFAULT_PARAMS
) -> OrderAssessment:
    return run_merchant(scope, p).assessments[OrderId(order_id)]


def plan_of(
    order_id: str,
    *,
    determination: Determination | None = None,
    as_of: date | None = None,
    p: RuleParams = DEFAULT_PARAMS,
) -> ProposalPlan:
    decision = decide_mini(order_id, determination=determination, as_of=as_of, p=p)
    assert isinstance(decision, ProposalPlan), f"{order_id}: {type(decision).__name__}"
    return decision


def wait_of(
    order_id: str,
    *,
    as_of: date | None = None,
    p: RuleParams = DEFAULT_PARAMS,
) -> Wait:
    decision = decide_mini(order_id, as_of=as_of, p=p)
    assert isinstance(decision, Wait), f"{order_id}: {type(decision).__name__}"
    return decision


def plan_in(
    scope: MerchantScope,
    order_id: str,
    *,
    determination: Determination | None = None,
    as_of: date | None = None,
    p: RuleParams = DEFAULT_PARAMS,
) -> ProposalPlan:
    decision = decide_in(scope, order_id, determination=determination, as_of=as_of, p=p)
    assert isinstance(decision, ProposalPlan), f"{order_id}: {type(decision).__name__}"
    return decision


def wait_in(
    scope: MerchantScope,
    order_id: str,
    *,
    as_of: date | None = None,
    p: RuleParams = DEFAULT_PARAMS,
) -> Wait:
    decision = decide_in(scope, order_id, as_of=as_of, p=p)
    assert isinstance(decision, Wait), f"{order_id}: {type(decision).__name__}"
    return decision


def rename_provider(scope: MerchantScope, old: str, new: str) -> MerchantScope:
    """The scope with provider code `old` written as `new` in every table that carries it, so the
    assessment is unchanged and only the code the policy reads differs."""

    def renamed(row: Any) -> Any:
        return replace(row, provider_code=new) if row.provider_code == old else row

    return replace(
        scope,
        payments=tuple(renamed(x) for x in scope.payments),
        settlements={k: renamed(v) for k, v in scope.settlements.items()},
        settlement_lines=tuple(renamed(x) for x in scope.settlement_lines),
        contracts=tuple(renamed(x) for x in scope.contracts),
        bank_lines=tuple(
            replace(b, counterparty_provider=new) if b.counterparty_provider == old else b
            for b in scope.bank_lines
        ),
        reference=replace(
            scope.reference,
            sla_policies=tuple(renamed(x) for x in scope.reference.sla_policies),
        ),
    )


def evidence_ids(assessment: OrderAssessment) -> tuple[str, ...]:
    """The identifiers of the primary finding's evidence records in the finding's order; the order
    id alone when the order has no finding (the references of the facts the stand-in is given)."""
    if not assessment.findings:
        return (str(assessment.order_id),)
    return tuple(ref.record_id for ref in assessment.findings[0].evidence)


# --- journal lines and a small ledger ------------------------------------------------------------


def line_tuples(lines: Iterable[JournalLine]) -> list[tuple[str, str, int, int]]:
    """(order, account, debit, credit) of each line, sorted, so a test does not depend on the
    order the lines are written in."""
    return sorted((str(ln.order_id), ln.account_code, ln.debit_vnd, ln.credit_vnd) for ln in lines)


# Where an account sits in the sub-ledger row of the data dictionary, and which side raises it.
DEBIT_RAISES = {
    "111": "cash_booked_vnd",
    "112": "bank_booked_vnd",
    "131": "open_ar_vnd",
    "642": "fee_booked_vnd",
    "6422": "commission_booked_vnd",
    "811": "withholding_booked_vnd",
}
CREDIT_RAISES = {
    "3387": "liability_3387_vnd",
    "511": "revenue_511_vnd",
    "3331": "vat_amount_vnd",
}


def apply_lines(
    row: Mapping[str, int], order_id: str, lines: Iterable[JournalLine]
) -> dict[str, int]:
    """The order's sub-ledger row after the lines of that order are posted. An account that the
    row has no column for (138, other receivable) leaves it unchanged."""
    after = dict(row)
    for ln in lines:
        if str(ln.order_id) != order_id:
            continue
        if ln.account_code in DEBIT_RAISES:
            after[DEBIT_RAISES[ln.account_code]] += ln.debit_vnd - ln.credit_vnd
        elif ln.account_code in CREDIT_RAISES:
            after[CREDIT_RAISES[ln.account_code]] += ln.credit_vnd - ln.debit_vnd
    return after
