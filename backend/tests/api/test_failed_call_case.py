"""US-48: a model call that fails leaves a usable case. The case of the first demonstration
situation is run with a client that times out, or refuses on both tiers; the case then shows the
rules' own reading and its proposal is the one the rules make without any model.

On the organisers' package (skipped without it) and on its twin in the mini data set."""

import importlib
from pathlib import Path
from typing import Any

import pytest

from mra.agent.client import ModelCallError, ModelErrorKind
from mra.core.loader import load_dataset
from mra.core.params import DEFAULT_PARAMS
from mra.core.pipeline import run_identity, run_merchant
from mra.core.records import MerchantId, OrderId
from mra.workflow import WorkflowStore
from tests.agent.loop_support import ScriptedClient, reply, text_block
from tests.api.proposal_support import ACCOUNTANT, build_app, client_of, run_create
from tests.api.support import Json
from tests.api.test_ac_proposals_situations import (
    SITUATION_1,
    World,
    mini_world,
    order_of,
    org_world,
    proposal_of,
)
from tests.batch.run_support import fixed_now, settings

__all__ = ["mini_world", "org_world"]  # the fixtures, asked for by name below

FAILURES: dict[str, list[Any]] = {
    "timeout": [ModelCallError(ModelErrorKind.TIMEOUT, None)],
    "refused_on_both_tiers": [reply("refusal", [text_block("no")])] * 2,
}
OF_THIS_RUN = ("proposalId", "createdAt")  # what differs between two databases by nature


def investigated(db: Path, root: Path, merchant: str, order: str, script: list[Any]) -> None:
    """Run the case with the scripted client and store it."""
    data = load_dataset(root)
    scope = data.scope(MerchantId(merchant))
    client = ScriptedClient(list(script))
    with WorkflowStore(db) as store:
        importlib.import_module("mra.batch.run").run_batch(
            store,
            run_merchant(scope, DEFAULT_PARAMS),
            scope,
            [OrderId(order)],
            client=client,
            run_id=run_identity(data.manifest_digest, DEFAULT_PARAMS),
            settings=settings(),
            now=fixed_now,
        )
    assert client.script == []


def without(proposal: Json, names: tuple[str, ...]) -> Json:
    return {k: v for k, v in proposal.items() if k not in names}


@pytest.mark.parametrize("failure", list(FAILURES))
@pytest.mark.parametrize("name", list(SITUATION_1))
def test_us48_a_failed_call_leaves_the_rules_reading_and_the_rules_proposal(
    name: str, failure: str, request: pytest.FixtureRequest, tmp_path: Path
) -> None:
    spec = SITUATION_1[name]
    merchant, order = str(spec["merchant"]), str(spec["order"])
    no_model: World = request.getfixturevalue(str(spec["world"]))
    script = FAILURES[failure]
    calls = len(script)

    db = tmp_path / "failed.sqlite3"
    investigated(db, no_model.root, merchant, order, script)
    assert run_create(no_model.root, db).code == 0
    client = client_of(build_app(no_model.root, db), ACCOUNTANT, merchant)

    detail = order_of(client, merchant, order)
    assert (detail["rootCause"], detail["exposureVnd"]) == ("COD_NOT_REMITTED", spec["amount"])
    ref = detail["latestInvestigation"]
    assert ref["source"] == "DETERMINISTIC"  # the chip "Rules only"
    shown = client.get(f"/api/merchants/{merchant}/investigations/{ref['investigationId']}").json()
    assert shown["source"] == "DETERMINISTIC"
    assert shown["result"]["rootCause"] == "COD_NOT_REMITTED"
    # each call is kept as a failure and never shown as the agent's opinion
    assert [(a["disposition"], a["agreement"], a["shown"]) for a in shown["attempts"]] == [
        ("FAILED", "NOT_COMPARED", False)
    ] * calls

    plain = client_of(no_model.app, ACCOUNTANT, merchant)
    ours = proposal_of(client, merchant, detail["proposal"]["proposalId"])
    theirs = proposal_of(
        plain, merchant, order_of(plain, merchant, order)["proposal"]["proposalId"]
    )
    assert ours["state"] == "PROPOSED" and ours["source"] == "DETERMINISTIC"
    assert ours["draft"]["vi"] and ours["draft"]["en"]
    assert without(ours, OF_THIS_RUN) == without(theirs, OF_THIS_RUN)
