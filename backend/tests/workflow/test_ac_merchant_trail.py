"""AC-91: `mra.workflow.merchant_trail(events)`, one merchant's trail.

It takes the stored events of one merchant in the database's order and numbers them from 1, chains
them by hashes of its own (the previous entry's, none for the first) and hashes each from the
event's own fields plus its position and previous hash. Nothing about any other merchant, and no
number or hash of the database's chain, goes into it.
"""

import re
from dataclasses import replace
from pathlib import Path
from typing import Any, cast

from mra.workflow import (
    AuditEvent,
    ConsentDecision,
    ConsentPurpose,
    WorkflowStore,
)
from tests.workflow.conftest import Env
from tests.workflow.support import MERCHANT_A, MERCHANT_B, OWNER_A, OWNER_B


def merchant_trail(events: Any) -> list[Any]:
    """The function under test, looked up when called so each test fails on its own."""
    import mra.workflow as workflow

    return list(cast(Any, workflow).merchant_trail(events))


def consent(store: WorkflowStore, merchant: str, purpose: ConsentPurpose, grant: bool) -> None:
    owner = OWNER_A if merchant == MERCHANT_A else OWNER_B
    decision = ConsentDecision.GRANT if grant else ConsentDecision.WITHDRAW
    store.record_consent(merchant, purpose, decision, "v1", owner)


def a_events(store: WorkflowStore) -> tuple[AuditEvent, ...]:
    return store.audit_events(MERCHANT_A)


def steps_of_a(store: WorkflowStore, between: Any = lambda: None) -> None:
    consent(store, MERCHANT_A, ConsentPurpose.BANK_ADVISORY, True)
    between()
    consent(store, MERCHANT_A, ConsentPurpose.FINANCING_PRECHECK, True)
    between()
    consent(store, MERCHANT_A, ConsentPurpose.BANK_ADVISORY, False)


def test_ac91_an_empty_trail_is_empty() -> None:
    assert merchant_trail(()) == []


def test_ac91_positions_run_from_1_and_each_previous_hash_is_the_previous_entrys_hash(
    env: Env,
) -> None:
    store = env.store()
    steps_of_a(store)

    trail = merchant_trail(a_events(store))

    assert [t.position for t in trail] == [1, 2, 3]
    assert trail[0].previous_hash is None
    assert [t.previous_hash for t in trail[1:]] == [t.hash for t in trail[:-1]]
    assert all(re.fullmatch(r"[0-9a-f]{64}", t.hash) for t in trail)
    assert len({t.hash for t in trail}) == 3


def test_ac91_the_trail_does_not_depend_on_what_other_merchants_wrote_between(
    env: Env, tmp_path: Path
) -> None:
    alone = env.store()
    steps_of_a(alone)
    shared = WorkflowStore(tmp_path / "shared.sqlite3", clock=env.clock)
    try:
        steps_of_a(
            shared,
            between=lambda: consent(shared, MERCHANT_B, ConsentPurpose.BANK_ADVISORY, True),
        )
        a_alone, a_shared = a_events(alone), a_events(shared)
        assert [e.sequence for e in a_alone] != [e.sequence for e in a_shared]
        assert [e.previous_hash for e in a_alone] != [e.previous_hash for e in a_shared]

        assert [(t.position, t.previous_hash, t.hash) for t in merchant_trail(a_shared)] == [
            (t.position, t.previous_hash, t.hash) for t in merchant_trail(a_alone)
        ]
    finally:
        shared.close()


def test_ac91_a_changed_event_changes_its_hash_and_every_later_one_and_no_earlier_one(
    env: Env,
) -> None:
    store = env.store()
    steps_of_a(store)
    events = list(a_events(store))
    before = merchant_trail(events)

    events[1] = replace(events[1], payload={**events[1].payload, "text_version": "v2"})
    after = merchant_trail(events)

    assert after[0].hash == before[0].hash
    assert after[1].hash != before[1].hash
    assert after[2].hash != before[2].hash


def test_ac91_the_hash_is_not_the_stored_hash_of_the_event(env: Env) -> None:
    store = env.store()
    steps_of_a(store)
    events = a_events(store)

    trail = merchant_trail(events)

    assert {t.hash for t in trail}.isdisjoint({e.hash for e in events})
