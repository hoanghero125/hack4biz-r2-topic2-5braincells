"""`investigate_observed`: the observer of a schema failure is told once and never changes the
outcome, even when it raises."""

from __future__ import annotations

import pytest

from mra.agent.investigator import investigate_observed
from mra.agent.schema import SchemaFailure, SchemaKind
from mra.agent.types import FailureClass, InvestigationStatus, Tier
from tests.agent.loop_support import (
    ORDER,
    ScriptedClient,
    reply,
    scope,
    text_block,
    tools_turn,
)


@pytest.mark.parametrize("answer", ["[1, 2]", "{ not json"])
def test_a_raising_observer_is_called_once_and_the_investigation_still_ends_bad_schema(
    answer: str,
) -> None:
    calls: list[tuple[SchemaFailure, ...]] = []

    def observer(failures: tuple[SchemaFailure, ...]) -> None:
        calls.append(failures)
        raise ValueError("the observer failed")

    client = ScriptedClient([tools_turn(), reply("end_turn", [text_block(answer)])])
    inv = investigate_observed(
        scope(), ORDER, Tier.ROUTINE, client=client, clock=client.clock, on_schema_failure=observer
    )
    assert inv.status is InvestigationStatus.FAILED
    assert inv.failure_class is FailureClass.BAD_SCHEMA
    assert len(calls) == 1
    expected = SchemaKind.NOT_OBJECT if answer.startswith("[") else SchemaKind.NOT_JSON
    assert calls[0][0].kind is expected
