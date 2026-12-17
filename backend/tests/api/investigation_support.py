"""Helpers for the tests of the stored-investigation routes: stored cases written through the
workflow store into the database an app uses, and the readers that compare what a route serves.

Every case is recorded with an agent actor bound to the merchant, in a database under the test's
scratch folder; nothing calls a model."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import TYPE_CHECKING, Any

from fastapi import FastAPI

from mra.workflow import Actor, ActorKind, WorkflowStore
from tests.api.route_support import meta_of
from tests.api.support import Json
from tests.workflow.investigation_support import (
    RULES,
    case,
    case_run,
    fact_of,
    inv,
    step_of,
)

if TYPE_CHECKING:
    from mra.workflow import NewCase

SENTINEL = "SENTINEL-TEXT-NOT-FOR-THE-WIRE"
FINDING_FACTS: dict[str, object] = {"exposure_vnd": 500_000, "recheck_date": "2026-01-20"}


def agent_of(merchant_id: str) -> Actor:
    return Actor(ActorKind.AGENT, f"AGENT-{merchant_id}", "Run agent", None, merchant_id)


def run_id_of(app: FastAPI) -> str:
    """The rule run the app serves (the id `/api/meta` reports)."""
    return str(meta_of(app)["runId"])


def full_result(order: str, text: str = "Penalty netted from the payout.") -> dict[str, Any]:
    """The stored form of one answer: the model's output dumped as JSON, in the model's names."""
    return {
        "order_id": order,
        "primary_cause": "PAYOUT_NETTING",
        "additional_causes": [],
        "confidence": "MEDIUM",
        "hypotheses": [
            {
                "cause": "PAYOUT_NETTING",
                "status": "SUPPORTED",
                "statement": {
                    "vi": "Có khoản trừ.",
                    "en": f"{text} {{{{{order}.payment_method}}}}",
                },
                "evidence_for": [f"{order}.payment_method"],
                "evidence_against": [],
            }
        ],
        "conclusion_under_all_hypotheses": {"vi": "Kết luận.", "en": "Conclusion."},
        "human_determination": {"required": False, "question": None},
        "explanation": {"vi": "Giải thích.", "en": text},
        "proposed_action": {
            "components": ["WAIT"],
            "recipient": "BANK",
            "owner_team": "Finance",
            "plain_summary": {"vi": "Tóm tắt.", "en": "Summary."},
            "draft": {"vi": "Thư.", "en": "Draft."},
        },
    }


def live(investigation_id: str, order: str, text: str = "Penalty netted from the payout.") -> Any:
    """A live, completed, servable run with two tool calls (one of them an error) and a turn."""
    return inv(
        investigation_id=investigation_id,
        order_id=order,
        result=full_result(order, text),
        facts=(fact_of(order),),
        steps=(
            step_of(1, record_ids=[order]),
            step_of(2, kind="MODEL_TURN", tool_name=None, message_id="msg_1", record_ids=[]),
            step_of(3, tool_name="UNKNOWN", is_error=True, record_ids=[]),
        ),
    )


def store_cases(db: Path, merchant_id: str, *cases: NewCase) -> None:
    with WorkflowStore(db) as store:
        for new in cases:
            store.record_case(merchant_id, new, agent_of(merchant_id))


def live_case(
    run_id: str,
    order: str,
    investigation_id: str,
    *,
    agreement: str = "AGREE",
    outcomes: dict[str, str] | None = None,
    issues: tuple[tuple[str, str, str], ...] = (),
    **changes: Any,
) -> NewCase:
    """A case shown live from one new servable run."""
    run = case_run(
        new=live(investigation_id, order),
        agreement=agreement,
        outcomes=outcomes or dict.fromkeys(RULES, "PASSED"),
        issues=issues,
    )
    base: dict[str, Any] = {
        "order_id": order,
        "run_id": run_id,
        "agreement": agreement,
        "finding_facts": dict(FINDING_FACTS),
        "runs": (run,),
    }
    base.update(changes)
    return case(**base)


def as_time(text: str) -> datetime:
    return datetime.fromisoformat(text.replace("Z", "+00:00"))


def investigation_url(merchant_id: str, investigation_id: str) -> str:
    return f"/api/merchants/{merchant_id}/investigations/{investigation_id}"


def by_reference(body: Json) -> dict[str, Json]:
    return {r["reference"]: r for r in body["references"]}


__all__ = [
    "FINDING_FACTS",
    "RULES",
    "SENTINEL",
    "agent_of",
    "as_time",
    "by_reference",
    "full_result",
    "investigation_url",
    "live",
    "live_case",
    "run_id_of",
    "store_cases",
]
