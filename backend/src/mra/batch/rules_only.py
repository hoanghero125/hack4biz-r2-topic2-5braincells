"""The rules' own reading of each exception, stored when no model has read it (BRD BR-37).

With no key there is no live answer. The case then holds the rules-only stand-in: the core's
decision written in the same schema, checked like any other answer and labelled as the rules'.
Nothing here asks a model. An order that already has a case under the current rule run is left as
it is, so an answer of the agent is never replaced; a later run of the agent stores its own case
over this one.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime

from mra.batch.case import Shown, run_case
from mra.batch.run import select_orders
from mra.batch.stored import new_case
from mra.core.params import DEFAULT_PARAMS
from mra.core.pipeline import MerchantRun
from mra.core.policy import decide
from mra.core.scope import MerchantScope
from mra.workflow import Actor, WorkflowStore


@dataclass(frozen=True, slots=True)
class RulesOnlyReport:
    stored: int  # cases stored now
    kept: int  # orders that already had a case under this rule run
    not_shown: int  # stored now, but the checker did not accept the text, so none is shown


def store_rules_only(
    store: WorkflowStore,
    run: MerchantRun,
    scope: MerchantScope,
    run_id: str,
    actor: Actor,
    *,
    now: Callable[[], datetime] = lambda: datetime.now(UTC),
) -> RulesOnlyReport:
    """Store a rules-only case for each exception of the merchant that has no case yet. An order
    the policy refuses raises `PolicyError`, as it does when the proposals are created."""
    merchant_id = scope.merchant.merchant_id
    stored = kept = not_shown = 0
    for order_id in select_orders(run, None):
        if store.latest_case(merchant_id, order_id, run_id) is not None:
            kept += 1
            continue
        case = run_case(run, scope, order_id, client=None, now=now)
        if case.rules_only is None:  # nothing is to be done, so there is no text to store
            continue
        decision = decide(run, order_id, DEFAULT_PARAMS)
        store.record_case(merchant_id, new_case(case, decision, run_id, {}), actor)
        stored += 1
        not_shown += case.shown is Shown.NOTHING
    return RulesOnlyReport(stored, kept, not_shown)


__all__ = ["RulesOnlyReport", "store_rules_only"]
