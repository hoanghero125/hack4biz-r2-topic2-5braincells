"""The control test of the investigating agent (design 4.10): orders with nothing to chase, given
to the agent like any other order, and a sample of exceptions asked three times.

Every call is one run on the routine tier with no second run, so the figures describe the model's
own first answer. The choice of orders is a written rule and is made before a model is asked. A
finished call is one line of the results file; a call already in the file is not made again, so the
report is rebuilt from the file at no cost."""

import json
from collections import Counter
from collections.abc import Callable, Iterable, Mapping, Sequence
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
from threading import Lock
from typing import Any

from mra.agent.client import ModelClient
from mra.agent.investigator import investigate
from mra.agent.types import Tier
from mra.batch.case import check_live_run
from mra.batch.smoke import cost_microcents, priced_model
from mra.core.params import DEFAULT_AGENT_PARAMS, DEFAULT_PARAMS, MICROCENTS_PER_CENT
from mra.core.pipeline import AssuranceRun, MerchantRun
from mra.core.policy import CHASING, decide
from mra.core.records import MerchantId, OrderId
from mra.core.scope import MerchantScope, scope_record_ids

WAITING, CLEAN, REPEAT = "waiting", "clean", "repeat"
_IN_TRANSIT, _NONE, _UNDETERMINED = "IN_TRANSIT", "NONE", "UNDETERMINED"
REPEATS = 3  # design 4.10: three runs on a subset
CASES_PER_CAUSE = 3  # three of each of the twenty causes: sixty cases
# The clean orders that look most like an exception, each group with how many are taken. A group is
# filled before the next one, and an order is taken once.
LOOKALIKES: tuple[tuple[str, int], ...] = (
    ("an order reference written with stray spaces", 12),
    ("delivered after the promised time, with no penalty due", 22),
    ("a platform subsidy, booked correctly", 22),
    ("a card payment whose rail is assumed", 15),
    ("cash on delivery, remitted", 15),
    ("a bank transfer, received", 14),
)


@dataclass(frozen=True, slots=True)
class Ask:
    group: str
    kind: str  # the look-alike group of a clean order, the cause of a repeated case, else ""
    merchant_id: MerchantId
    order_id: OrderId
    turn: int = 1

    @property
    def key(self) -> str:
        return f"{self.group}:{self.merchant_id}:{self.order_id}:{self.turn}"


def _shuffled(asks: Iterable[Ask]) -> list[Ask]:
    """A fixed order that depends on nothing about the case but its identity."""
    return sorted(asks, key=lambda a: sha256(f"{a.merchant_id}/{a.order_id}".encode()).hexdigest())


def _looks_like(scope: MerchantScope, order_id: OrderId) -> frozenset[int]:
    order = scope.orders[order_id]
    paid = [p for p in scope.payments if p.order_id == order_id]
    methods = {p.method_code for p in paid}
    late = (
        order.delivered_at is not None
        and order.promise_deliver_by is not None
        and order.delivered_at > order.promise_deliver_by
    )
    spaced = order.channel_order_ref_raw != order.channel_order_ref or any(
        p.provider_order_ref_raw != p.provider_order_ref for p in paid
    )
    found = (
        spaced,
        late,
        order.discount_platform_vnd > 0,
        "CARD" in methods,
        "COD" in methods,
        "TRANSFER" in methods,
    )
    return frozenset(i for i, holds in enumerate(found) if holds)


def select(
    runs: Mapping[MerchantId, MerchantRun], scope_of: Callable[[MerchantId], MerchantScope]
) -> tuple[Ask, ...]:
    """Every waiting order, the clean look-alikes, and the repeated exceptions."""
    waiting: list[Ask] = []
    clean: dict[int, list[Ask]] = {i: [] for i in range(len(LOOKALIKES))}
    causes: dict[str, list[Ask]] = {}
    for merchant_id, run in runs.items():
        scope = scope_of(merchant_id)
        for order_id, assessment in run.assessments.items():
            if assessment.primary == _IN_TRANSIT:
                waiting.append(Ask(WAITING, "", merchant_id, order_id))
            elif assessment.primary == _NONE:
                for i in _looks_like(scope, order_id):
                    clean[i].append(Ask(CLEAN, LOOKALIKES[i][0], merchant_id, order_id))
            elif assessment.is_exception:
                causes.setdefault(assessment.primary, []).append(
                    Ask(REPEAT, assessment.primary, merchant_id, order_id)
                )
    chosen: list[Ask] = _shuffled(waiting)
    taken: set[tuple[MerchantId, OrderId]] = set()
    for i, (_, count) in enumerate(LOOKALIKES):
        free = [a for a in _shuffled(clean[i]) if (a.merchant_id, a.order_id) not in taken]
        chosen.extend(free[:count])
        taken.update((a.merchant_id, a.order_id) for a in free[:count])
    for cause in sorted(causes):
        for a in _shuffled(causes[cause])[:CASES_PER_CAUSE]:
            chosen.extend(
                Ask(REPEAT, cause, a.merchant_id, a.order_id, turn)
                for turn in range(1, REPEATS + 1)
            )
    return tuple(chosen)


def ask_one(
    ask: Ask, run: MerchantRun, scope: MerchantScope, client: ModelClient
) -> dict[str, Any]:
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


def read_results(path: Path) -> dict[str, dict[str, Any]]:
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
    spent = sum(int(row["cost_microcents"]) for row in done.values())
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
            spent += int(row["cost_microcents"])
            with results.open("a", encoding="utf-8") as file:
                file.write(json.dumps(row, ensure_ascii=False) + "\n")

    with ThreadPoolExecutor(max_workers=pool) as workers:
        list(workers.map(one, [a for a in asks if a.key not in done]))


def compute(
    asks: Sequence[Ask], rows: Mapping[str, Mapping[str, Any]], run_id: str
) -> dict[str, Any]:
    """The figures of the report, from the calls of the plan that were made."""
    made = [rows[a.key] for a in asks if a.key in rows]

    def group(name: str) -> dict[str, Any]:
        of = [r for r in made if r["group"] == name]
        answered = [r for r in of if r["cause"] is not None]
        expected = _IN_TRANSIT if name == WAITING else _NONE
        return {
            "planned": sum(1 for a in asks if a.group == name),
            "asked": len(of),
            "answered": len(answered),
            "expected_cause": sum(1 for r in answered if r["cause"] == expected),
            "undetermined": sum(1 for r in answered if r["cause"] == _UNDETERMINED),
            "other_causes": dict(
                sorted(
                    Counter(
                        r["cause"] for r in answered if r["cause"] not in (expected, _UNDETERMINED)
                    ).items()
                )
            ),
            "accepted": sum(1 for r in answered if r["accepted"]),
            "chases": sum(1 for r in answered if r["chases"]),
            "chases_accepted": sum(1 for r in answered if r["chases"] and r["accepted"]),
            "invented": sorted(
                r["order_id"]
                for r in answered
                if r["cause"] not in (_IN_TRANSIT, _NONE, _UNDETERMINED)
            ),
            "failures": dict(sorted(Counter(r["failure"] for r in of if r["failure"]).items())),
        }

    cases: dict[str, list[Mapping[str, Any]]] = {}
    for r in made:
        if r["group"] == REPEAT:
            cases.setdefault(r["key"].rsplit(":", 1)[0], []).append(r)
    full = [turns for turns in cases.values() if len(turns) == REPEATS]
    silent = [t for t in full if any(r["cause"] is None for r in t)]
    changed = [t for t in full if len({r["cause"] for r in t} - {None}) > 1]
    same = [t for t in full if t not in silent and t not in changed]
    return {
        "run_id": run_id,
        "prompt_versions": sorted({r["prompt_version"] for r in made if r["prompt_version"]}),
        "models": sorted({r["model"] for r in made if r["model"]}),
        "waiting": group(WAITING),
        "clean": group(CLEAN),
        "clean_groups": [
            {
                "group": name,
                "asked": sum(1 for r in made if r["kind"] == name),
                "none": sum(1 for r in made if r["kind"] == name and r["cause"] == _NONE),
            }
            for name, _ in LOOKALIKES
        ],
        "repeats": {
            "cases": len(full),
            "same_cause_every_time": len(same),
            "agrees_every_time": sum(1 for t in same if t[0]["cause"] == t[0]["core"]),
            "turns": sum(len(t) for t in full),
            "valid_answers": sum(1 for t in full for r in t if r["cause"] is not None),
            "valid_and_agree": sum(1 for t in full for r in t if r["cause"] == r["core"]),
            "agrees_by_turn": [
                sum(1 for t in full for r in t if r["turn"] == n and r["cause"] == r["core"])
                for n in range(1, REPEATS + 1)
            ],
            "no_answer_on_a_turn": sorted(t[0]["order_id"] for t in silent),
            "changed": sorted(t[0]["order_id"] for t in changed),
        },
        "calls": len(made),
        "cost_microcents": sum(int(r["cost_microcents"]) for r in made),
    }


def _usd(microcents: int) -> str:
    cents = (microcents + MICROCENTS_PER_CENT // 2) // MICROCENTS_PER_CENT
    per_dollar = DEFAULT_AGENT_PARAMS.cents_per_dollar.value
    return f"{cents // per_dollar}.{cents % per_dollar:02d}"


def _named(counts: Mapping[str, int]) -> str:
    return ", ".join(f"{name} {count}" for name, count in counts.items()) or "none"


def markdown(report: Mapping[str, Any]) -> str:
    """The report as a document. Counts and order ids only."""
    waiting, clean, repeats = report["waiting"], report["clean"], report["repeats"]
    invented = waiting["invented"] + clean["invented"]
    rows = [
        ("Orders planned", "planned"),
        ("Orders asked", "asked"),
        ("Orders answered", "answered"),
        ("Named the expected state", "expected_cause"),
        ("Said the evidence does not settle it", "undetermined"),
        ("Passed every check of the checker", "accepted"),
        ("Proposed an action that chases money", "chases"),
        ("Such a proposal that the checker let through", "chases_accepted"),
    ]
    lines = [
        "# Control test of the investigating agent",
        "",
        "Generated by `mra agent controls`. Do not edit by hand.",
        "",
        f"Rule run `{report['run_id']}`; model {', '.join(report['models'])}; prompt version "
        f"{', '.join(report['prompt_versions'])}; {report['calls']} investigations; "
        f"USD {_usd(report['cost_microcents'])}.",
        "",
        "The agent was given orders that need no action, in the same way as any exception and "
        "without being told. Each order was asked once on the routine model, with no second run "
        "on the larger one, so these are the model's own first answers. The orders were chosen by "
        "a written rule in `backend/src/mra/batch/controls.py` before the first call.",
        "",
        "## Orders with nothing to chase",
        "",
        "| | Waiting for a payout that is not due | Clean orders that look like an exception |",
        "|---|---|---|",
        *(f"| {label} | {waiting[key]} | {clean[key]} |" for label, key in rows),
        f"| Other causes named | {_named(waiting['other_causes'])} | "
        f"{_named(clean['other_causes'])} |",
        f"| No answer | {_named(waiting['failures'])} | {_named(clean['failures'])} |",
        "",
        "The expected state is `IN_TRANSIT` for a waiting order and `NONE` for a clean one. The "
        "tools tell the agent whether the cut-off is inside the payout window, so the waiting "
        "orders are the easier half; the clean orders are the harder one.",
        "",
        "| Clean orders, by what makes them look wrong | Asked | Named `NONE` |",
        "|---|---|---|",
        *(
            f"| {g['group'].capitalize()} | {g['asked']} | {g['none']} |"
            for g in report["clean_groups"]
        ),
        "",
        f"Orders where a cause was invented: {', '.join(invented) or 'none'}.",
        "",
        "## The same exception asked three times",
        "",
        "| | |",
        "|---|---|",
        f"| Exceptions asked three times ({CASES_PER_CAUSE} of each cause) | {repeats['cases']} |",
        f"| Same cause all three times | {repeats['same_cause_every_time']} |",
        f"| Same cause all three times, and the rules' cause | {repeats['agrees_every_time']} |",
        f"| Valid answers, of {repeats['turns']} asked | {repeats['valid_answers']} |",
        f"| Valid answers that name the rules' cause | {repeats['valid_and_agree']} of "
        f"{repeats['valid_answers']} |",
        "| Agreement with the rules on each turn | "
        f"{', '.join(str(n) for n in repeats['agrees_by_turn'])} |",
        f"| Cases that gave no valid answer on a turn | "
        f"{', '.join(repeats['no_answer_on_a_turn']) or 'none'} |",
        f"| Cases whose cause changed between turns | {', '.join(repeats['changed']) or 'none'} |",
        "",
        "An answer that does not fit the schema, or that the checker refuses, is never shown: in "
        "the product the order is asked again on the larger model, and after that the rules' own "
        "text is shown.",
        "",
        "## What this does not show",
        "",
        "Whatever the agent answers, the rule engine decides the state, the amount and the action, "
        "and an order that needs no action shows no agent text. This test measures the agent, not "
        "what a user sees. The expected states are the rule engine's, not an outside truth.",
        "",
    ]
    return "\n".join(lines)


__all__ = ["Ask", "ask_all", "compute", "markdown", "read_results", "select"]
