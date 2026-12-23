"""Doubles and builders for the tests of the batch run (design 4.5): a model client that answers per
order and records every request with its thread and overlap, a store that records the thread of each
call, and the calls of `run_batch` over the mini data set.

`mra.batch.run` is imported by name when a helper runs, so each test fails by itself while the
module does not exist."""

from __future__ import annotations

import functools
import importlib
import json
import re
import sqlite3
import threading
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import TYPE_CHECKING, Any

from mra.agent.client import ModelCallError, ModelResponse
from mra.agent.schema import JsonValue
from mra.agent.types import Usage
from mra.core.params import DEFAULT_AGENT_PARAMS, DEFAULT_PARAMS
from mra.core.pipeline import MerchantRun
from mra.core.policy import decide
from mra.core.records import OrderId
from mra.core.scope import MerchantScope
from mra.workflow import WorkflowStore
from tests.agent.loop_support import (
    ROUTINE_MODEL,
    UPPER_MODEL,
    api_error,
    call_block,
    dossier_call,
    reply,
    text_block,
)
from tests.batch.test_case import body
from tests.core.causes_support import scope_of
from tests.core.policy_support import mini_merchant_run
from tests.workflow.support import FixedClock

if TYPE_CHECKING:
    from mra.batch.run import BatchReport

SOME_ORDER = "ORD-0043"
# five exceptions of one merchant that a model answers well: shown live, in agreement
GOOD_ORDERS = ["ORD-0043", "ORD-0046", "ORD-0048", "ORD-0049", "ORD-0050"]
LIVE_ORDERS = [*GOOD_ORDERS, "ORD-0051"]
# two exceptions whose cause is pending: the answer is "undetermined", the core has no opinion,
# both tiers are asked and the rules-only draft is shown
PENDING_ORDERS = ["ORD-0052", "ORD-0053"]
EXCEPTIONS = [*LIVE_ORDERS, *PENDING_ORDERS]
RUN_ID = "run-one"
OTHER_RUN_ID = "run-two"
FIRST_ASK = re.compile(r'Investigate the order "([^"]+)"')
NOW = datetime(2026, 3, 1, 9, 0, 0, tzinfo=UTC)

Answer = dict[str, Any]


def merchant_scope() -> MerchantScope:
    return scope_of(SOME_ORDER)


def merchant_run() -> MerchantRun:
    return mini_merchant_run(SOME_ORDER)


def merchant_id() -> str:
    return str(merchant_scope().merchant.merchant_id)


def answer_with(order: str, **changes: Any) -> Answer:
    """An answer for a plan order, built from the core's decision; `changes` go to `body`."""
    decision = decide(merchant_run(), OrderId(order), DEFAULT_PARAMS)
    base: dict[str, Any] = {
        "cause": decision.cause_code,
        "components": [c.kind.value for c in decision.components],  # type: ignore[union-attr]
        "recipient": decision.recipient_kind.value,  # type: ignore[union-attr]
        "owner": decision.owner_team,  # type: ignore[union-attr]
    }
    base.update(changes)
    return body(order, **base)


def pending_answer(order: str) -> Answer:
    """The honest answer for an order whose cause the core has not settled: undetermined, with a
    question for a person. It passes every rule; the core has no opinion to compare it with."""
    found = answer_with(order, cause="UNDETERMINED", confidence="LOW")
    found["hypotheses"][0]["status"] = "UNRESOLVED"
    found["hypotheses"][1]["cause"] = "NONE"
    found["conclusion_under_all_hypotheses"] = {
        "vi": "Chưa đủ dữ liệu để kết luận.",
        "en": "There is not enough data to conclude.",
    }
    found["human_determination"] = {
        "required": True,
        "question": {"vi": "Khoản nào là đúng?", "en": "Which link is right?"},
    }
    return found


@functools.cache
def good_answer(order: str) -> Answer:
    """The answer that passes every rule: in agreement with the core, or for an order whose cause
    is pending, the undetermined answer."""
    return pending_answer(order) if order in PENDING_ORDERS else answer_with(order)


def other_cause_answer(order: str) -> Answer:
    """An answer that names another cause: the core disagrees."""
    return answer_with(order, cause="PAYOUT_NETTING")


def partial_answer(order: str) -> Answer:
    """An answer that names another cause and sees the core's as an additional one."""
    decision = decide(merchant_run(), OrderId(order), DEFAULT_PARAMS)
    return answer_with(order, cause="PAYOUT_NETTING", additional=(decision.cause_code,))


def with_explanation(order: str, text: str) -> Answer:
    return answer_with(order, explanation_en=text)


@dataclass(frozen=True)
class Call:
    order: str
    model: str
    stage: int  # 1: the first request of an investigation, 2: the one after the tool results
    thread: int
    start: int
    end: int


@dataclass
class OrderClient:
    """A `ModelClient` that answers per order. It reads the order from the first message, calls
    the dossier tool on the first request and answers on the second. Every message id is new, so
    two runs of the same case never have the same content.

    `answers` replaces the answer of an order (the same for both tiers); `fail_orders` makes every
    request for those orders raise `failure`; `forbid` fails the test on any request; `gate` is
    called at the start of every request; `hook` may give a whole response."""

    answers: Mapping[str, Answer] = field(default_factory=dict)
    fail_orders: Sequence[str] = ()
    fail_all: bool = False
    failure: ModelCallError = field(default_factory=lambda: api_error(429))
    forbid: bool = False
    tokens: tuple[int, int] = (100, 10)
    gate: Callable[[str, int], None] | None = None
    hook: Callable[[str, int, str], ModelResponse | None] | None = None
    log: list[Call] = field(default_factory=list)
    max_cases_at_once: int = 0
    id_prefix: str = "msg"
    _lock: threading.Lock = field(default_factory=threading.Lock)
    _clock: int = 0
    _active: dict[str, int] = field(default_factory=dict)

    def create(self, request: Mapping[str, JsonValue], *, timeout: float) -> ModelResponse:
        assert not self.forbid, "the model was asked in a run that must not ask it"
        messages = request["messages"]
        assert isinstance(messages, list)
        first = messages[0]
        assert isinstance(first, dict)
        found = FIRST_ASK.search(str(first["content"]))
        assert found is not None
        order = found.group(1)
        stage = 1 if len(messages) == 1 else 2
        model = str(request["model"])
        with self._lock:
            self._clock += 1
            start = self._clock
            self._active[order] = self._active.get(order, 0) + 1
            self.max_cases_at_once = max(self.max_cases_at_once, len(self._active))
            serial = start
        try:
            if self.gate is not None:
                self.gate(order, stage)
            if self.fail_all or order in self.fail_orders:
                raise self.failure
            given = self.hook(order, stage, model) if self.hook is not None else None
            return given or self._answer(order, stage, model, serial)
        finally:
            with self._lock:
                self._clock += 1
                self._active[order] -= 1
                if not self._active[order]:
                    del self._active[order]
                self.log.append(
                    Call(order, model, stage, threading.get_ident(), start, self._clock)
                )

    def _answer(self, order: str, stage: int, model: str, serial: int) -> ModelResponse:
        used = Usage(self.tokens[0], self.tokens[1], 0, 0)
        if stage == 1:
            return reply(
                "tool_use",
                [dossier_call(order)],
                model=model,
                message_id=f"{self.id_prefix}_{serial}",
                token_usage=used,
            )
        found = self.answers.get(order) or good_answer(order)
        return reply(
            "end_turn",
            [text_block(json.dumps(found, ensure_ascii=False))],
            model=model,
            message_id=f"{self.id_prefix}_{serial}",
            token_usage=used,
        )

    @property
    def orders_asked(self) -> list[str]:
        """The orders in the order of their first request."""
        seen: list[str] = []
        for call in sorted(self.log, key=lambda c: c.start):
            if call.order not in seen:
                seen.append(call.order)
        return seen

    def models_for(self, order: str) -> list[str]:
        return [c.model for c in sorted(self.log, key=lambda c: c.start) if c.order == order]


def bad_on_routine(order: str, stage: int, model: str) -> ModelResponse | None:
    """A `hook`: the routine tier's answer is text that is not a result; the upper tier answers
    as usual."""
    if stage == 2 and model == ROUTINE_MODEL:
        return reply("end_turn", [text_block("not json")], model=model, message_id=f"bad_{order}")
    return None


def bad_then_down(order: str, stage: int, model: str) -> ModelResponse | None:
    """A `hook`: the routine tier's answer is not a result and the upper tier's service is down."""
    if model == UPPER_MODEL:
        raise api_error(503)
    return bad_on_routine(order, stage, model)


def tool_turn_with(
    order: str, *blocks: dict[str, JsonValue], model: str = ROUTINE_MODEL
) -> ModelResponse:
    """A first response that calls the dossier tool and also the given blocks."""
    return reply("tool_use", [*blocks, dossier_call(order)], model=model, message_id="msg_hook")


def unknown_tool_block(note: str) -> dict[str, JsonValue]:
    return call_block("no_such_tool", {"note": note}, "toolu_unknown")


# --- the store ---------------------------------------------------------------------------------


class WatchedStore(WorkflowStore):
    """A store that remembers the thread of every call the batch makes."""

    def __init__(self, path: Path) -> None:
        super().__init__(path, clock=FixedClock())
        self.threads: list[int] = []

    def record_case(self, *args: Any, **kwargs: Any) -> Any:
        self.threads.append(threading.get_ident())
        return super().record_case(*args, **kwargs)

    def reusable_investigations(self, *args: Any, **kwargs: Any) -> Any:
        self.threads.append(threading.get_ident())
        return super().reusable_investigations(*args, **kwargs)


def open_store(tmp_path: Path, name: str = "workflow.sqlite3") -> WatchedStore:
    return WatchedStore(tmp_path / name)


def runs_of_case(path: Path, case_id: str) -> list[dict[str, Any]]:
    """The runs of one stored case in position order, each with its investigation row's tier,
    source, status and attempt and its case run's flags."""
    conn = sqlite3.connect(path, isolation_level=None)
    conn.row_factory = sqlite3.Row
    try:
        found = conn.execute(
            "SELECT r.position, r.reused, r.servable, r.text_replaced, r.disposition, r.agreement,"
            " i.investigation_id, i.attempt, i.tier, i.source, i.status, i.result, i.facts, i.steps"
            " FROM investigation_case_runs r JOIN investigations i"
            " ON i.merchant_id = r.merchant_id AND i.investigation_id = r.investigation_id"
            " AND i.attempt = r.attempt WHERE r.case_id = ? ORDER BY r.position",
            (case_id,),
        )
        return [dict(row) for row in found]
    finally:
        conn.close()


def investigation_rows(
    path: Path, where: str = "1 = 1", args: tuple[object, ...] = ()
) -> list[Any]:
    conn = sqlite3.connect(path, isolation_level=None)
    conn.row_factory = sqlite3.Row
    try:
        sql = f"SELECT * FROM investigations WHERE {where} ORDER BY rowid"
        return list(conn.execute(sql, args))
    finally:
        conn.close()


def audit_payloads(store: WorkflowStore) -> str:
    """Every audit payload of the merchant, as one text."""
    return json.dumps(
        [e.payload for e in store.audit_events(merchant_id())], ensure_ascii=False, sort_keys=True
    )


def database_bytes(tmp_path: Path) -> bytes:
    """Every byte of the database file and of any journal or write-ahead file beside it."""
    return b"".join(p.read_bytes() for p in sorted(tmp_path.glob("workflow.sqlite3*")))


# --- the run ---------------------------------------------------------------------------------


def settings(
    *,
    pool: int = 1,
    limit: int | None = None,
    force: bool = False,
    budget: int = 10**12,
    reserve: int = 10**9,
    stop_after: int = 3,
) -> Any:
    module = importlib.import_module("mra.batch.run")
    return module.BatchSettings(
        pool=pool,
        limit=limit,
        force=force,
        budget_microcents=budget,
        reserve_microcents=reserve,
        stop_after_failed_cases=stop_after,
    )


def fixed_now() -> datetime:
    return NOW


def batch(
    store: WorkflowStore,
    orders: Sequence[str],
    client: OrderClient,
    *,
    run_id: str = RUN_ID,
    **options: Any,
) -> BatchReport:
    module = importlib.import_module("mra.batch.run")
    report: BatchReport = module.run_batch(
        store,
        merchant_run(),
        merchant_scope(),
        [OrderId(o) for o in orders],
        client=client,
        run_id=run_id,
        settings=settings(**options),
        now=fixed_now,
    )
    return report


def price_of(model: str = ROUTINE_MODEL) -> tuple[int, int]:
    """Cents per million tokens, input and output, from the parameter block."""
    for name, cents_in, cents_out, _ in DEFAULT_AGENT_PARAMS.model_prices.value:
        if name == model:
            return cents_in, cents_out
    raise AssertionError(model)


def request_cost(tokens: tuple[int, int] = (100, 10), model: str = ROUTINE_MODEL) -> int:
    """Micro-cents of one request: a token at c cents per million tokens costs c micro-cents."""
    cents_in, cents_out = price_of(model)
    return tokens[0] * cents_in + tokens[1] * cents_out


def case_cost(tokens: tuple[int, int] = (100, 10)) -> int:
    """One routine run: a request that calls the dossier tool and one that answers."""
    return 2 * request_cost(tokens)
