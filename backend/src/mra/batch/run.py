"""A run of many cases (design 4.5): one order or a merchant's exceptions, a few cases at a time.

Workers run `run_case` and return its record. Every store call, every sum of cost and every call
of `on_case` happens on the thread that called `run_batch`, as each case finishes, so the store
has one writer and a stopped run keeps every case already stored. A stored investigation that was
completed and accepted is not asked again; it is checked again against today's decision. The spend
is capped: a case that may call the model starts only while the cost so far, a reserve for every
such case in flight and its own reserve fit the budget.
"""

from __future__ import annotations

import logging
import time
from collections import deque
from collections.abc import Callable, Sequence
from concurrent.futures import FIRST_COMPLETED, Future, ThreadPoolExecutor, wait
from dataclasses import dataclass
from datetime import UTC, datetime
from enum import StrEnum

from mra.agent.client import ModelClient
from mra.agent.investigator import investigation_key
from mra.agent.types import FailureClass, Investigation, Tier, Usage
from mra.batch.case import CaseRecord, check_live_run, escalation_reasons, run_case
from mra.batch.stored import new_case, rebuilt
from mra.core.params import DEFAULT_AGENT_PARAMS, DEFAULT_PARAMS, AgentParams, RuleParams
from mra.core.pipeline import MerchantRun
from mra.core.policy import PolicyError, decide
from mra.core.records import MerchantId, OrderId
from mra.core.scope import MerchantScope, scope_record_ids
from mra.workflow import Actor, ActorKind, RecordedCase, WorkflowStore

AGENT_ACTOR = Actor(
    kind=ActorKind.AGENT,
    actor_id="agent",
    display_name="Investigating agent",
    role=None,
    merchant_id=None,
)
# A case whose last request failed for one of these gives the next run the same chance as this one
# (design 4.8): they are what stops a run after a few in a row.
_SERVICE_FAILURES = frozenset({FailureClass.API_ERROR, FailureClass.TIMEOUT})
logger = logging.getLogger(__name__)


class StopReason(StrEnum):
    # the run started as many counted cases as `limit` allows; a case whose routine run is reused
    # from storage does not count
    LIMIT = "LIMIT"
    # the spend so far and the reserves of the cases that may call the model would pass the
    # budget, or a case cost more than its reserve
    BUDGET = "BUDGET"
    # `stop_after_failed_cases` cases in a row failed for a reason of the service
    FAILURES = "FAILURES"


@dataclass(frozen=True, slots=True)
class BatchSettings:
    pool: int
    limit: int | None
    force: bool
    budget_microcents: int
    reserve_microcents: int
    stop_after_failed_cases: int


@dataclass(frozen=True, slots=True)
class CaseOutcome:
    order_id: OrderId
    case: CaseRecord
    recorded: RecordedCase
    cost_microcents: int
    usage: Usage


@dataclass(frozen=True, slots=True)
class BatchReport:
    run_id: str
    merchant_id: MerchantId
    selected: int
    outcomes: tuple[CaseOutcome, ...]
    refused: tuple[OrderId, ...]  # orders the rules refused to decide, in completion order
    not_started: int
    stopped: StopReason | None
    over_reserve: int
    cost_microcents: int
    usage: Usage


def select_orders(run: MerchantRun, order_id: OrderId | None) -> tuple[OrderId, ...]:
    """The orders a run investigates: the named order, or every exception of the merchant sorted
    by id. A named order that is not in the run is refused with `ValueError`."""
    if order_id is not None:
        if order_id not in run.assessments:
            raise ValueError("the order is not in the run")
        return (order_id,)
    return tuple(sorted(order for order, found in run.assessments.items() if found.is_exception))


def _utc_now() -> datetime:
    return datetime.now(UTC)


def service_failed(case: CaseRecord) -> bool:
    """Whether the case counts as a failure of the service: its last live run was asked in this
    run (not reused) and failed for a reason of the service."""
    if not case.live_runs:
        return False
    last = case.live_runs[-1]
    return not last.reused and last.investigation.failure_class in _SERVICE_FAILURES


def _asked(case: CaseRecord) -> bool:
    """Whether the case sent at least one request."""
    return any(not run.reused for run in case.live_runs)


def run_batch(
    store: WorkflowStore,
    run: MerchantRun,
    scope: MerchantScope,
    orders: Sequence[OrderId],
    *,
    client: ModelClient,
    run_id: str,
    settings: BatchSettings,
    actor: Actor = AGENT_ACTOR,
    rule_params: RuleParams = DEFAULT_PARAMS,
    agent_params: AgentParams = DEFAULT_AGENT_PARAMS,
    clock: Callable[[], float] = time.monotonic,
    now: Callable[[], datetime] = _utc_now,
    on_case: Callable[[CaseOutcome], None] | None = None,
) -> BatchReport:
    """Run the cases in the order given and store each as it finishes. The first case runs alone;
    the rest run several at a time, as many as the pool size in the settings."""
    merchant_id = scope.merchant.merchant_id
    hits: dict[str, Investigation] = {}
    attempts: dict[str, int] = {}
    if not settings.force:
        for stored in store.reusable_investigations(merchant_id):
            again = rebuilt(stored, merchant_id)
            if again is not None:  # a row today's rules refuse is asked again, not reused
                hits[stored.investigation_id] = again
                attempts[stored.investigation_id] = stored.attempt
    ids = scope_record_ids(scope)

    def key(order: OrderId, tier: Tier) -> str:
        return investigation_key(
            scope, order, tier, rule_params=rule_params, agent_params=agent_params
        )

    def plan(order: OrderId) -> tuple[bool, bool]:
        """(counts toward the limit, may call the model): a case counts unless its routine run is
        stored; it may call unless that run is stored and stays enough, or the upper one is too.
        Raises `PolicyError` when the rules refuse the order."""
        if settings.force:
            return True, True
        stored = hits.get(key(order, Tier.ROUTINE))
        if stored is None:
            return True, True
        checked = check_live_run(stored, decide(run, order, rule_params), run, ids)
        return False, bool(escalation_reasons(checked)) and key(order, Tier.UPPER) not in hits

    pending = deque(orders)
    in_flight: dict[Future[CaseRecord], bool] = {}  # the future -> whether it may call
    ordered: dict[Future[CaseRecord], tuple[OrderId, bool]] = {}  # the future -> order, counted
    outcomes: list[CaseOutcome] = []
    refused: list[OrderId] = []
    spent = 0
    usage = Usage(0, 0, 0, 0)
    counted = 0
    failed_in_a_row = 0
    over_reserve = 0
    stopped: StopReason | None = None
    failures_stopped = False  # once the failures stop a run, no later case undoes it
    first_error: BaseException | None = None

    def stop_before(may_call: bool) -> StopReason | None:
        """Why the next case may not start now. A limit or a budget stop is worked out again each
        time a case returns, because a refused case gives back its slot and its reserve."""
        if failures_stopped or failed_in_a_row >= settings.stop_after_failed_cases:
            return StopReason.FAILURES
        if settings.limit is not None and counted >= settings.limit:
            return StopReason.LIMIT
        if over_reserve:
            return StopReason.BUDGET
        if may_call:
            reserved = settings.reserve_microcents * (sum(in_flight.values()) + 1)
            if spent + reserved > settings.budget_microcents:
                return StopReason.BUDGET
        return None

    def refuse(order: OrderId, error: PolicyError) -> None:
        """Leave the case out: nothing stored, nothing counted. The error's message is not kept."""
        refused.append(order)
        logger.warning(
            "the rules refused an order: %s, merchant %s, order %s",
            type(error).__name__,
            merchant_id,
            order,
        )

    def finish(case: CaseRecord) -> CaseOutcome:
        """Store the case and count it. A failed write is logged with the class name alone."""
        nonlocal spent, usage, failed_in_a_row, over_reserve
        decision = decide(run, case.order_id, rule_params)
        made = new_case(case, decision, run_id, attempts, agent_params)
        try:
            recorded = store.record_case(merchant_id, made, actor)
        except BaseException as error:  # an interrupt inside the write names the case too
            logger.warning(
                "a case was not stored: %s, merchant %s, order %s",
                type(error).__name__,
                merchant_id,
                case.order_id,
            )
            raise
        cost = sum(r.new.cost_microcents for r in made.runs if r.new is not None)
        used = Usage(0, 0, 0, 0)
        for each in case.live_runs:
            if not each.reused:
                used = used.plus(each.investigation.usage)
        spent += cost
        usage = usage.plus(used)
        if cost > settings.reserve_microcents:
            over_reserve += 1
        if service_failed(case):
            failed_in_a_row += 1
        elif _asked(case):
            failed_in_a_row = 0
        outcome = CaseOutcome(case.order_id, case, recorded, cost, used)
        outcomes.append(outcome)
        return outcome

    reuse = None if settings.force else hits.get
    with ThreadPoolExecutor(max_workers=settings.pool) as pool:
        try:
            while True:
                # the first case is alone until it is stored
                room = settings.pool if outcomes else 1
                stopped = None
                while first_error is None and pending and len(in_flight) < room:
                    try:
                        counts, may_call = plan(pending[0])
                    except PolicyError as error:
                        refuse(pending.popleft(), error)
                        continue
                    except BaseException as error:
                        first_error = error
                        break
                    stopped = stop_before(may_call)
                    if stopped is not None:
                        failures_stopped = failures_stopped or stopped is StopReason.FAILURES
                        break
                    order = pending.popleft()
                    counted += counts
                    future = pool.submit(
                        run_case,
                        run,
                        scope,
                        order,
                        client=client,
                        rule_params=rule_params,
                        agent_params=agent_params,
                        clock=clock,
                        reuse=reuse,
                        now=now,
                    )
                    in_flight[future] = may_call
                    ordered[future] = (order, counts)
                if not in_flight:
                    break
                try:
                    done, _ = wait(in_flight, return_when=FIRST_COMPLETED)
                except BaseException as error:  # an interrupt while waiting
                    first_error = first_error or error
                    continue
                for future in done:
                    del in_flight[future]
                    order, counts = ordered.pop(future)
                    try:
                        record = future.result()
                    except PolicyError as error:
                        counted -= counts  # a refused case does not count toward the limit
                        refuse(order, error)
                        continue
                    except BaseException as error:
                        first_error = first_error or error
                        continue
                    # after an error no further case starts; each case still running is stored
                    # as it ends and the first error is raised when none is left
                    try:
                        outcome = finish(record)
                        if on_case is not None and first_error is None:
                            on_case(outcome)
                    except BaseException as error:
                        first_error = first_error or error
        finally:
            for future in in_flight:
                future.cancel()
    if first_error is not None:
        raise first_error

    return BatchReport(
        run_id=run_id,
        merchant_id=merchant_id,
        selected=len(orders),
        outcomes=tuple(outcomes),
        refused=tuple(refused),
        not_started=len(pending),
        stopped=stopped,
        over_reserve=over_reserve,
        cost_microcents=spent,
        usage=usage,
    )


__all__ = [
    "AGENT_ACTOR",
    "BatchReport",
    "BatchSettings",
    "CaseOutcome",
    "StopReason",
    "run_batch",
    "select_orders",
    "service_failed",
]
