"""The calls of the control test (design 4.10): one investigation of an order on the routine tier,
with no second run, so the figures describe the model's own first answer. A finished call is one
line of the results file; a call already in the file is not made again. Which orders are asked and
what the calls show is `mra.agent_controls`."""

import json
from collections.abc import Callable, Sequence
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Lock

from mra.agent.client import ModelClient
from mra.agent.investigator import investigate
from mra.agent.types import Tier
from mra.agent_controls import Ask
from mra.batch.case import check_live_run
from mra.batch.smoke import cost_microcents, priced_model
from mra.core.params import DEFAULT_AGENT_PARAMS, DEFAULT_PARAMS, MICROCENTS_PER_CENT
from mra.core.pipeline import AssuranceRun, MerchantRun
from mra.core.policy import CHASING, decide
from mra.core.records import MerchantId
from mra.core.scope import MerchantScope, scope_record_ids

# One finished call: codes, ids and counts, no text of an answer.
type Row = dict[str, str | int | bool | None]


def ask_one(ask: Ask, run: MerchantRun, scope: MerchantScope, client: ModelClient) -> Row:
    """One investigation on the routine tier, checked; codes and counts only, no text."""
    found = investigate(scope, ask.order_id, Tier.ROUTINE, client=client)
    decision = decide(run, ask.order_id, DEFAULT_PARAMS)
    record = check_live_run(found, decision, run, scope_record_ids(scope))
    result = found.result
    components = [] if result is None else [c.value for c in result.proposed_action.components]
    return {
        "key": ask.key,
        "group": ask.group,
        "kind": ask.kind,
        "order_id": ask.order_id,
        "turn": ask.turn,
        "core": run.assessments[ask.order_id].primary,
        "cause": None if result is None else str(result.primary_cause.value),
        "confidence": None if result is None else result.confidence,
        "chases": any(c in {x.value for x in CHASING} for c in components),
        "accepted": record.check.accepted,
        "failure": None if found.failure_class is None else found.failure_class.value,
        "model": found.model_served,
        "prompt_version": found.prompt_version,
        "cost_microcents": cost_microcents(
            found.usage, priced_model(found, DEFAULT_AGENT_PARAMS), DEFAULT_AGENT_PARAMS
        ),
    }


def read_results(path: Path) -> dict[str, Row]:
    if not path.is_file():
        return {}
    rows = (json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line)
    return {row["key"]: row for row in rows}


def ask_all(
    asks: Sequence[Ask],
    assurance: AssuranceRun,
    scope_of: Callable[[MerchantId], MerchantScope],
    client: ModelClient,
    results: Path,
    *,
    pool: int,
    budget_cents: int,
) -> None:
    """Make every call that is not in the file yet. No call starts once the budget is spent."""
    done = read_results(results)
    spent = sum(int(row["cost_microcents"] or 0) for row in done.values())
    lock = Lock()

    def one(ask: Ask) -> None:
        nonlocal spent
        with lock:
            if spent >= budget_cents * MICROCENTS_PER_CENT:
                return
        row = ask_one(
            ask, assurance.merchant_runs[ask.merchant_id], scope_of(ask.merchant_id), client
        )
        with lock:
            spent += int(row["cost_microcents"] or 0)
            with results.open("a", encoding="utf-8") as file:
                file.write(json.dumps(row, ensure_ascii=False) + "\n")

    with ThreadPoolExecutor(max_workers=pool) as workers:
        list(workers.map(one, [a for a in asks if a.key not in done]))


__all__ = ["Row", "ask_all", "read_results"]
