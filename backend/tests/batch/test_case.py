"""One case from end to end (design 4.5, 4.6): investigate, check, agreement, at most one re-run on
the upper tier by allow-list, then the rules-only stand-in; both runs kept; the record returned and
nothing stored. The model is a scripted fake and the tools are the real ones over the mini data set,
so no key is read and no socket is opened (the package's fixture refuses both)."""

import ast
import importlib.util
import inspect
import json
import logging
from collections.abc import Callable, Sequence
from dataclasses import fields, replace
from pathlib import Path
from types import MappingProxyType
from typing import Any

import pytest

from mra.agent.client import ModelCallError, ModelErrorKind, ModelResponse
from mra.agent.deterministic import StandInFacts, stand_in
from mra.agent.investigator import investigate
from mra.agent.schema import validate_result
from mra.agent.tools import MerchantToolbox
from mra.agent.types import (
    FactRegistry,
    FailureClass,
    InvestigationSource,
    InvestigationStatus,
    Tier,
)
from mra.batch.case import (
    CaseRecord,
    EscalationReason,
    RunRecord,
    Shown,
    escalation_reasons,
    run_case,
)
from mra.core.params import DEFAULT_PARAMS
from mra.core.pipeline import run_merchant
from mra.core.policy import NoAction, PolicyError, ProposalPlan, Wait
from mra.core.records import OrderId, ShipmentId
from mra.core.scope import scope_record_ids
from mra.guard.checker import Agreement, Disposition, Rule, RuleOutcome, check
from tests.agent.loop_support import (
    ROUTINE_MODEL,
    UPPER_MODEL,
    Scripted,
    ScriptedClient,
    api_error,
    call_block,
    dossier_call,
    raising_tool,
    reply,
    result_json,
    text_block,
    tools_turn,
)
from tests.agent.tool_support import dossier_of, fields_of
from tests.core.causes_support import mini_dataset, mini_run, scope_of
from tests.core.policy_support import decide_mini, mini_merchant_run
from tests.guard.check_support import CODES

ORDER = "ORD-0043"  # a claim on the carrier; its policy allows that claim and nothing else
MATCHED = "ORD-0001"
SRC = Path(__file__).resolve().parents[2] / "src" / "mra"


# --- the answers a model can give, and a case run on them -----------------------------------


def body(
    order: str = ORDER,
    *,
    cause: str = "COD_NOT_REMITTED",
    components: Sequence[str] = ("CLAIM",),
    recipient: str = "CARRIER",
    confidence: str = "HIGH",
    additional: Sequence[str] = (),
    owner: str | None = None,
    one_reference: bool = False,
    explanation_en: str | None = None,
) -> dict[str, Any]:
    found = result_json(order, cause=cause)
    found["additional_causes"] = list(additional)
    found["confidence"] = confidence
    action = found["proposed_action"]
    action["components"] = list(components)
    action["recipient"] = recipient
    if owner is not None:
        action["owner_team"] = owner
    # A second explanation, ruled out: one hypothesis alone would send the answer to a person.
    ruled_out = {
        "cause": "UNDETERMINED",
        "status": "REJECTED",
        "statement": {"vi": "Không khớp với các bản ghi.", "en": "The records do not match."},
        "evidence_for": [],
        "evidence_against": [f"{order}.order_id"],
    }
    found["hypotheses"].append(ruled_out)
    if one_reference:
        found["hypotheses"][0]["evidence_for"] = [f"{order}.order_id"]
    if explanation_en is not None:
        found["explanation"]["en"] = explanation_en
    return found


def said(found: dict[str, Any], *, out: int = 10, model: str = ROUTINE_MODEL) -> ModelResponse:
    return reply(
        "end_turn", [text_block(json.dumps(found, ensure_ascii=False))], out=out, model=model
    )


def routine(found: dict[str, Any], order: str = ORDER, **kw: Any) -> list[ModelResponse]:
    """A routine run that looks the order up and then answers."""
    return [tools_turn(dossier_call(order)), said(found, **kw)]


def upper(found: dict[str, Any], order: str = ORDER, **kw: Any) -> list[ModelResponse]:
    return [
        tools_turn(dossier_call(order), model=UPPER_MODEL),
        said(found, model=UPPER_MODEL, **kw),
    ]


GOOD = body()
# The five ways an answer can be sent up, each with the reasons it carries.
REJECTED_SAME_CAUSE = body(components=("CLAIM", "REFUND_CUSTOMER"))
REJECTED_OTHER_CAUSE = body(
    cause="PAYOUT_NETTING", components=("REFUND_CUSTOMER",), recipient="CUSTOMER"
)
OTHER_CAUSE = body(cause="PAYOUT_NETTING")
OTHER_CAUSE_SEEN = body(cause="PAYOUT_NETTING", additional=("COD_NOT_REMITTED",))
UNSURE = body(confidence="LOW")


def go(
    script: Sequence[object],
    order: str = ORDER,
    *,
    tier: Tier = Tier.ROUTINE,
) -> tuple[CaseRecord, ScriptedClient]:
    client = ScriptedClient(list(script))
    record = run_case(
        mini_merchant_run(order),
        scope_of(order),
        OrderId(order),
        client=client,
        tier=tier,
        clock=client.clock,
    )
    assert client.script == [], "a scripted reply was never asked for"
    return record, client


def reasons(record: CaseRecord) -> set[EscalationReason]:
    return set(record.escalation)


def failure(record: CaseRecord, index: int = 0) -> FailureClass | None:
    return record.live_runs[index].investigation.failure_class


# --- the shape of what comes back --------------------------------------------------------------


def test_the_record_and_its_parts_have_the_fields_of_the_design() -> None:
    assert [f.name for f in fields(CaseRecord)] == [
        "order_id",
        "merchant_id",
        "live_runs",
        "escalation",
        "rules_only",
        "shown",
        "agreement",
    ]
    assert [f.name for f in fields(RunRecord)] == [
        "investigation",
        "check",
        "agreement",
        "reused",
        "started_at",
        "completed_at",
    ]
    assert CaseRecord.__dataclass_params__.frozen  # type: ignore[attr-defined]
    assert RunRecord.__dataclass_params__.frozen  # type: ignore[attr-defined]


def test_the_reasons_and_the_choices_of_what_to_show_are_the_ones_of_the_design() -> None:
    assert {r.name for r in EscalationReason} == {
        "REFUSAL",
        "BAD_SCHEMA",
        "CHECK_REJECTED",
        "PARTIAL",
        "DISAGREE",
        "NO_OPINION",
    }
    assert {s.name for s in Shown} == {"LIVE", "RULES_ONLY", "NO_ACTION", "NOTHING"}


def test_run_case_takes_the_run_the_scope_and_the_order_and_the_rest_by_keyword() -> None:
    parameters = inspect.signature(run_case).parameters
    assert list(parameters)[:3] == ["run", "scope", "order_id"]
    for name in ("client", "tier", "rule_params", "agent_params", "clock"):
        assert parameters[name].kind is inspect.Parameter.KEYWORD_ONLY, name
    assert parameters["client"].default is inspect.Parameter.empty
    assert parameters["tier"].default is Tier.ROUTINE
    assert parameters["rule_params"].default is DEFAULT_PARAMS


def test_a_case_returns_its_record_and_stores_nothing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("MRA_DB_PATH", str(tmp_path / "must-stay-unused.db"))
    record, _ = go(routine(GOOD))
    assert isinstance(record, CaseRecord)
    assert list(tmp_path.iterdir()) == []


# --- AC-80: the escalation allow-list ----------------------------------------------------------

Script = list[Any]


def _refusal() -> Script:
    return [reply("refusal", [text_block("no")])]


FAILURES: list[tuple[str, Callable[[], Script], FailureClass]] = [
    ("timeout", lambda: [ModelCallError(ModelErrorKind.TIMEOUT, None)], FailureClass.TIMEOUT),
    ("api error", lambda: [api_error(503)], FailureClass.API_ERROR),
    (
        "connection",
        lambda: [ModelCallError(ModelErrorKind.CONNECTION, None)],
        FailureClass.API_ERROR,
    ),
    ("budget", lambda: [tools_turn(dossier_call(ORDER), out=49_000)], FailureClass.BUDGET),
    (
        "truncated",
        lambda: [reply("max_tokens", []), reply("max_tokens", [])],
        FailureClass.TRUNCATED,
    ),
    (
        "wrong order",
        lambda: routine(body("ORD-0044", cause="COD_NOT_REMITTED")),
        FailureClass.WRONG_ORDER,
    ),
    (
        "no tool call",
        lambda: [said(GOOD), said(GOOD)],
        FailureClass.NO_TOOL_CALL,
    ),
]


@pytest.mark.parametrize(("name", "script", "expected"), FAILURES, ids=[f[0] for f in FAILURES])
def test_ac80_a_failure_that_is_not_a_refusal_is_never_run_again(
    name: str, script: Callable[[], Script], expected: FailureClass
) -> None:
    record, client = go(script())
    run = record.live_runs[0]
    assert run.investigation.status is InvestigationStatus.FAILED
    assert failure(record) is expected
    assert len(record.live_runs) == 1
    assert record.escalation == ()
    assert escalation_reasons(run) == ()


def not_in_the_schema(model: str = ROUTINE_MODEL) -> Script:
    """A run that looks the order up and then answers with text that is not a result."""
    return [
        tools_turn(dossier_call(ORDER), model=model),
        reply("end_turn", [text_block("not json")], model=model),
    ]


def a_failed_run(failure_class: FailureClass, tier: Tier = Tier.ROUTINE) -> RunRecord:
    """A live run of `tier` that failed for `failure_class`, as run_case keeps it."""
    record, _ = go([ModelCallError(ModelErrorKind.TIMEOUT, None)], tier=tier)
    run = record.live_runs[0]
    assert run.investigation.tier is tier
    return replace(run, investigation=replace(run.investigation, failure_class=failure_class))


def test_ac80_a_routine_run_that_failed_on_the_schema_is_sent_up_for_that_reason() -> None:
    run = a_failed_run(FailureClass.BAD_SCHEMA)
    assert run.investigation.status is InvestigationStatus.FAILED
    assert escalation_reasons(run) == (EscalationReason.BAD_SCHEMA,)


@pytest.mark.parametrize(
    "failure_class",
    [f for f in FailureClass if f not in (FailureClass.REFUSAL, FailureClass.BAD_SCHEMA)],
    ids=lambda f: f.name,
)
def test_ac80_every_other_failure_of_a_routine_run_gives_no_reason(
    failure_class: FailureClass,
) -> None:
    assert escalation_reasons(a_failed_run(failure_class)) == ()


def test_ac80_a_run_on_the_upper_tier_that_failed_on_the_schema_gives_no_reason() -> None:
    assert escalation_reasons(a_failed_run(FailureClass.BAD_SCHEMA, Tier.UPPER)) == ()


def test_ac80_the_reasons_are_declared_in_this_order() -> None:
    assert [r.name for r in EscalationReason] == [
        "REFUSAL",
        "BAD_SCHEMA",
        "CHECK_REJECTED",
        "PARTIAL",
        "DISAGREE",
        "NO_OPINION",
    ]


def test_ac80_a_schema_failure_on_the_routine_tier_gets_one_good_upper_run_shown_live() -> None:
    record, client = go([*not_in_the_schema(), *upper(GOOD)])
    first, second = record.live_runs
    assert (first.investigation.tier, second.investigation.tier) == (Tier.ROUTINE, Tier.UPPER)
    assert first.investigation.status is InvestigationStatus.FAILED
    assert first.investigation.failure_class is FailureClass.BAD_SCHEMA
    assert second.investigation.status is InvestigationStatus.COMPLETED
    assert record.escalation == (EscalationReason.BAD_SCHEMA,)
    assert record.shown is Shown.LIVE and record.rules_only is None
    assert record.agreement is second.agreement is Agreement.AGREE
    assert first.agreement is Agreement.FAILED
    assert [r["model"] for r in client.requests] == [ROUTINE_MODEL] * 2 + [UPPER_MODEL] * 2


def test_ac80_a_schema_failure_on_both_tiers_shows_the_stand_in_and_asks_no_third_time() -> None:
    record, client = go([*not_in_the_schema(), *not_in_the_schema(UPPER_MODEL)])
    assert [failure(record, i) for i in (0, 1)] == [FailureClass.BAD_SCHEMA] * 2
    assert [r.investigation.tier for r in record.live_runs] == [Tier.ROUTINE, Tier.UPPER]
    assert all(r.investigation.status is InvestigationStatus.FAILED for r in record.live_runs)
    assert record.escalation == (EscalationReason.BAD_SCHEMA,)
    assert record.shown is Shown.RULES_ONLY and record.rules_only is not None
    assert record.agreement is Agreement.FAILED
    assert len(client.requests) == 4


def test_ac80_a_timeout_on_the_routine_tier_is_still_not_run_again() -> None:
    record, client = go([ModelCallError(ModelErrorKind.TIMEOUT, None)])
    assert failure(record) is FailureClass.TIMEOUT
    assert len(record.live_runs) == 1 and record.escalation == ()
    assert record.shown is Shown.RULES_ONLY and record.agreement is Agreement.FAILED
    assert len(client.requests) == 1


def test_ac80_a_tool_that_raises_is_never_run_again(monkeypatch: pytest.MonkeyPatch) -> None:
    raising_tool(monkeypatch, "get_journal", lambda: ZeroDivisionError("boom"))
    script = [
        tools_turn(dossier_call(ORDER)),
        tools_turn(call_block("get_journal", {"order_id": ORDER}, "t2")),
    ]
    record, _ = go(script)
    assert failure(record) is FailureClass.TOOL_ERROR
    assert len(record.live_runs) == 1 and record.escalation == ()


def test_ac80_a_refusal_gets_exactly_one_upper_run() -> None:
    record, client = go([*_refusal(), *upper(GOOD)])
    assert failure(record) is FailureClass.REFUSAL
    assert record.escalation == (EscalationReason.REFUSAL,)
    assert [r.investigation.tier for r in record.live_runs] == [Tier.ROUTINE, Tier.UPPER]
    assert [r["model"] for r in client.requests] == [ROUTINE_MODEL, UPPER_MODEL, UPPER_MODEL]


ESCALATING: list[tuple[str, dict[str, Any], set[EscalationReason], Agreement, Disposition]] = [
    (
        "rejected, same cause",
        REJECTED_SAME_CAUSE,
        {EscalationReason.CHECK_REJECTED},
        Agreement.AGREE,
        Disposition.REJECT,
    ),
    (
        "rejected, other cause",
        REJECTED_OTHER_CAUSE,
        {EscalationReason.CHECK_REJECTED, EscalationReason.DISAGREE},
        Agreement.DISAGREE,
        Disposition.REJECT,
    ),
    (
        "other cause",
        OTHER_CAUSE,
        {EscalationReason.DISAGREE},
        Agreement.DISAGREE,
        Disposition.PASS,
    ),
    (
        "core's cause among the other causes",
        OTHER_CAUSE_SEEN,
        {EscalationReason.PARTIAL},
        Agreement.PARTIAL,
        Disposition.PASS,
    ),
    (
        "low confidence",
        UNSURE,
        {EscalationReason.NO_OPINION},
        Agreement.NO_OPINION,
        Disposition.PASS,
    ),
]


@pytest.mark.parametrize(
    ("name", "found", "expected", "agrees", "disposition"),
    ESCALATING,
    ids=[e[0] for e in ESCALATING],
)
def test_ac80_a_rejection_a_partial_a_disagreement_or_no_opinion_gets_one_upper_run(
    name: str,
    found: dict[str, Any],
    expected: set[EscalationReason],
    agrees: Agreement,
    disposition: Disposition,
) -> None:
    record, client = go([*routine(found), *upper(GOOD)])
    first = record.live_runs[0]
    assert first.investigation.status is InvestigationStatus.COMPLETED
    assert first.check.disposition is disposition
    assert first.agreement is agrees
    assert reasons(record) == expected
    assert len(record.escalation) == len(expected)
    assert set(escalation_reasons(first)) == expected
    assert len(record.live_runs) == 2
    assert record.live_runs[1].investigation.tier is Tier.UPPER


NOT_ESCALATING: list[tuple[str, dict[str, Any], Disposition]] = [
    ("clean", GOOD, Disposition.PASS),
    ("an owner replaced", body(owner="store_ops"), Disposition.PASS_WITH_WARNINGS),
    (
        "a text replaced",
        body(explanation_en="We will set aside a provision."),
        Disposition.PASS_WITH_WARNINGS,
    ),
    ("one reference for a supported cause", body(one_reference=True), Disposition.ROUTE_TO_PERSON),
]


@pytest.mark.parametrize(
    ("name", "found", "disposition"), NOT_ESCALATING, ids=[e[0] for e in NOT_ESCALATING]
)
def test_ac80_a_warning_or_a_person_to_decide_is_not_a_reason_to_run_again(
    name: str, found: dict[str, Any], disposition: Disposition
) -> None:
    record, _ = go(routine(found))
    assert record.live_runs[0].check.disposition is disposition
    assert record.live_runs[0].agreement is Agreement.AGREE
    assert len(record.live_runs) == 1 and record.escalation == ()


@pytest.mark.parametrize(
    ("name", "found"),
    [
        ("rejected", REJECTED_SAME_CAUSE),
        ("disagreeing", OTHER_CAUSE),
        ("partial", OTHER_CAUSE_SEEN),
        ("unsure", UNSURE),
        ("rejected and disagreeing", REJECTED_OTHER_CAUSE),
    ],
)
def test_ac80_a_run_that_starts_on_the_upper_tier_never_gets_a_second(
    name: str, found: dict[str, Any]
) -> None:
    record, client = go(upper(found), tier=Tier.UPPER)
    assert len(record.live_runs) == 1
    assert record.escalation == ()
    assert record.live_runs[0].investigation.tier is Tier.UPPER
    assert escalation_reasons(record.live_runs[0]) == ()
    assert {r["model"] for r in client.requests} == {UPPER_MODEL}


def test_ac80_a_refusal_on_the_upper_tier_is_not_run_again() -> None:
    record, _ = go(_refusal(), tier=Tier.UPPER)
    assert failure(record) is FailureClass.REFUSAL
    assert len(record.live_runs) == 1 and record.escalation == ()


def test_ac80_a_run_that_could_not_be_checked_is_not_run_again() -> None:
    record, _ = go(routine(GOOD))
    completed = record.live_runs[0]
    unchecked = replace(
        completed,
        check=check(
            None,
            FactRegistry(),
            decide_mini(ORDER),
            scope_record_ids=scope_record_ids(scope_of(ORDER)),
        ),
        agreement=Agreement.AGREE,
    )
    assert unchecked.check.disposition is Disposition.FAILED
    assert escalation_reasons(unchecked) == ()


def test_ac80_a_scope_the_order_is_not_in_is_not_run_again() -> None:
    client = ScriptedClient([])
    scope = scope_of(ORDER)
    lost = investigate(scope, OrderId("ORD-9999"), Tier.ROUTINE, client=client, clock=client.clock)
    assert lost.failure_class is FailureClass.OUT_OF_SCOPE
    unchecked = check(
        None, lost.registry, decide_mini(ORDER), scope_record_ids=scope_record_ids(scope)
    )
    assert escalation_reasons(RunRecord(lost, unchecked, Agreement.FAILED)) == ()


def test_ac80_the_upper_run_has_its_own_full_limits() -> None:
    # The routine run spends 47,000 of the 48,000 output tokens and 299 of the 300 seconds; the
    # upper run, which could not finish on what is left, still gets all of both.
    slow = Scripted(said(OTHER_CAUSE, out=46_000), takes=299.0)
    first = [tools_turn(dossier_call(ORDER), out=1_000), slow]
    second = [
        Scripted(tools_turn(dossier_call(ORDER), out=1_000, model=UPPER_MODEL), takes=5.0),
        said(GOOD, out=40_000, model=UPPER_MODEL),
    ]
    record, client = go([*first, *second])
    first_run, second_run = (r.investigation for r in record.live_runs)
    assert first_run.status is InvestigationStatus.COMPLETED
    assert first_run.usage.output_tokens == 47_000
    assert second_run.status is InvestigationStatus.COMPLETED, second_run.failure_class
    assert second_run.usage.output_tokens == 41_000  # its own, not added to the routine run's
    assert client.timeouts[2] == 180.0  # the request limit, not what the routine run left


# --- AC-81: both runs are kept -------------------------------------------------------------------


def test_ac81_after_an_escalation_both_runs_are_kept_routine_first() -> None:
    record, client = go([*routine(OTHER_CAUSE), *upper(GOOD)])
    first, second = record.live_runs
    assert (first.investigation.tier, second.investigation.tier) == (Tier.ROUTINE, Tier.UPPER)
    assert first.investigation.investigation_id != second.investigation.investigation_id
    assert first.investigation.result is not None and second.investigation.result is not None
    assert first.investigation.result.primary_cause == "PAYOUT_NETTING"
    assert second.investigation.result.primary_cause == "COD_NOT_REMITTED"
    assert (first.agreement, second.agreement) == (Agreement.DISAGREE, Agreement.AGREE)
    assert (
        first.check.disposition is Disposition.PASS and second.check.disposition is Disposition.PASS
    )
    assert [r["model"] for r in client.requests] == [ROUTINE_MODEL] * 2 + [UPPER_MODEL] * 2
    assert record.escalation == (EscalationReason.DISAGREE,)


def test_ac81_the_cases_agreement_is_the_last_live_runs() -> None:
    record, _ = go([*routine(OTHER_CAUSE), *upper(GOOD)])
    assert record.agreement is Agreement.AGREE
    assert record.live_runs[0].agreement is Agreement.DISAGREE
    record, _ = go(routine(GOOD))
    assert record.agreement is Agreement.AGREE


def test_ac81_when_the_stand_in_is_shown_the_live_runs_keep_their_failure_and_it_has_its_run() -> (
    None
):
    record, _ = go([*_refusal(), ModelCallError(ModelErrorKind.TIMEOUT, None)])
    assert [failure(record, i) for i in (0, 1)] == [FailureClass.REFUSAL, FailureClass.TIMEOUT]
    assert [r.investigation.tier for r in record.live_runs] == [Tier.ROUTINE, Tier.UPPER]
    assert record.shown is Shown.RULES_ONLY
    standing = record.rules_only
    assert standing is not None
    assert standing.investigation.source is InvestigationSource.DETERMINISTIC
    assert standing.investigation.status is InvestigationStatus.COMPLETED
    assert standing.agreement is Agreement.NOT_RUN
    assert standing.check.accepted
    assert record.agreement is Agreement.FAILED  # the last live run's
    for run in record.live_runs:
        assert run.agreement is Agreement.FAILED
        assert run.check.disposition is Disposition.FAILED
        assert run.check.outcomes[Rule.C1] is RuleOutcome.FIRED
        assert len(run.check.outcomes) == len(Rule)
        assert all(
            o is RuleOutcome.NOT_RUN for r, o in run.check.outcomes.items() if r is not Rule.C1
        )


def test_ac81_the_stand_in_is_the_core_s_own_answer_checked_like_any_other() -> None:
    record, _ = go(_refusal() + [ModelCallError(ModelErrorKind.CONNECTION, None)])
    decision = decide_mini(ORDER)
    assert isinstance(decision, ProposalPlan)
    f = decision.facts
    expected = stand_in(
        scope_of(ORDER),
        OrderId(ORDER),
        StandInFacts(f.cause_code, f.amounts, f.dates, f.references, f.components, f.recipient),
    )
    assert record.rules_only is not None
    assert record.rules_only.investigation == expected
    assert record.rules_only.check == check(
        expected.result,
        expected.registry,
        decision,
        scope_record_ids=scope_record_ids(scope_of(ORDER)),
    )


def test_ac81_a_live_answer_that_is_shown_has_no_stand_in_run() -> None:
    record, _ = go(routine(GOOD))
    assert record.shown is Shown.LIVE
    assert record.rules_only is None


# --- AC-82: agreement is read from the causes alone -----------------------------------------------


def test_ac82_a_rejected_answer_agrees_or_disagrees_by_its_cause_alone() -> None:
    record, _ = go([*routine(REJECTED_OTHER_CAUSE), *upper(REJECTED_SAME_CAUSE)])
    first, second = record.live_runs
    assert first.check.disposition is Disposition.REJECT
    assert first.agreement is Agreement.DISAGREE
    assert second.check.disposition is Disposition.REJECT
    assert second.agreement is Agreement.AGREE
    assert record.agreement is Agreement.AGREE
    assert record.shown is not Shown.LIVE
    assert first.check.shown_result is None and second.check.shown_result is None


def test_ac82_a_rejected_answer_is_given_an_agreement_on_the_stand_alone_upper_tier_too() -> None:
    record, _ = go(upper(REJECTED_OTHER_CAUSE), tier=Tier.UPPER)
    assert record.live_runs[0].agreement is Agreement.DISAGREE
    record, _ = go(upper(REJECTED_SAME_CAUSE), tier=Tier.UPPER)
    assert record.live_runs[0].agreement is Agreement.AGREE


def test_ac82_a_failed_live_run_has_no_agreement_to_give() -> None:
    record, _ = go(_refusal() + upper(GOOD))
    assert record.live_runs[0].agreement is Agreement.FAILED
    assert record.live_runs[1].agreement is Agreement.AGREE


# --- AC-83: what is shown -------------------------------------------------------------------------


def test_ac83_a_completed_accepted_agreeing_answer_without_a_replaced_text_is_shown_live() -> None:
    record, _ = go(routine(GOOD))
    run = record.live_runs[0]
    assert run.investigation.status is InvestigationStatus.COMPLETED
    assert run.check.accepted and run.check.text_replaced is False
    assert run.agreement is Agreement.AGREE
    assert record.shown is Shown.LIVE
    assert record.rules_only is None


@pytest.mark.parametrize(
    "found",
    [body(owner="store_ops"), body(one_reference=True)],
    ids=["owner replaced", "person to decide"],
)
def test_ac83_a_warning_about_the_owner_or_a_person_to_decide_still_shows_the_answer(
    found: dict[str, Any],
) -> None:
    record, _ = go(routine(found))
    assert record.shown is Shown.LIVE
    assert record.live_runs[0].check.disposition is not Disposition.PASS


def test_ac83_the_owner_of_the_decision_replaces_the_models() -> None:
    record, _ = go(routine(body(owner="store_ops")))
    check_report = record.live_runs[0].check
    assert check_report.owner_replaced_with == decide_mini(ORDER).owner_team  # type: ignore[union-attr]
    assert check_report.shown_result is not None
    assert check_report.shown_result.proposed_action.owner_team == check_report.owner_replaced_with


def test_ac83_a_replaced_text_shows_the_stand_in_and_does_not_run_again() -> None:
    record, _ = go(routine(body(explanation_en="We will set aside a provision for this.")))
    run = record.live_runs[0]
    assert run.check.text_replaced is True and run.check.accepted
    assert run.agreement is Agreement.AGREE
    assert len(record.live_runs) == 1 and record.escalation == ()
    assert record.shown is Shown.RULES_ONLY
    assert record.rules_only is not None and record.rules_only.check.accepted


@pytest.mark.parametrize(
    "found",
    [REJECTED_SAME_CAUSE, REJECTED_OTHER_CAUSE],
    ids=["same cause", "other cause"],
)
def test_ac83_a_rejected_answer_is_never_shown_live(found: dict[str, Any]) -> None:
    record, _ = go([*routine(found), *upper(found)])
    assert [r.check.disposition for r in record.live_runs] == [Disposition.REJECT] * 2
    assert record.shown is Shown.RULES_ONLY
    rejected_on_upper, _ = go(upper(found), tier=Tier.UPPER)
    assert rejected_on_upper.shown is Shown.RULES_ONLY


@pytest.mark.parametrize(
    "found",
    [OTHER_CAUSE, OTHER_CAUSE_SEEN, UNSURE],
    ids=["disagree", "partial", "no opinion"],
)
def test_ac83_an_accepted_answer_the_core_does_not_agree_with_is_not_shown_live(
    found: dict[str, Any],
) -> None:
    record, _ = go(routine(found) + upper(found))
    assert all(r.check.accepted for r in record.live_runs)
    assert record.shown is Shown.RULES_ONLY
    alone, _ = go(upper(found), tier=Tier.UPPER)
    assert alone.shown is Shown.RULES_ONLY


def test_ac83_the_last_live_run_decides_what_is_shown() -> None:
    record, _ = go([*routine(REJECTED_SAME_CAUSE), *upper(GOOD)])
    assert record.live_runs[0].check.disposition is Disposition.REJECT
    assert record.shown is Shown.LIVE
    assert record.rules_only is None
    record, _ = go([*routine(GOOD)])
    assert record.shown is Shown.LIVE


def test_ac83_a_matched_order_is_shown_as_no_action_when_the_answer_is_not_used() -> None:
    wrong = body(MATCHED)  # a claim on a carrier for an order that is matched
    record, _ = go([*routine(wrong, MATCHED), *upper(wrong, MATCHED)], MATCHED)
    assert isinstance(decide_mini(MATCHED), NoAction)
    assert [r.check.disposition for r in record.live_runs] == [Disposition.REJECT] * 2
    assert record.shown is Shown.NO_ACTION
    assert record.rules_only is None


def test_ac83_a_matched_order_whose_run_fails_is_shown_as_no_action() -> None:
    record, _ = go([ModelCallError(ModelErrorKind.TIMEOUT, None)], MATCHED)
    assert failure(record) is FailureClass.TIMEOUT
    assert record.shown is Shown.NO_ACTION
    assert record.rules_only is None


def _worse_stand_in(monkeypatch: pytest.MonkeyPatch) -> None:
    """Make the stand-in answer with an action the policy refuses, however the batch imports it."""
    import mra.agent.deterministic as source

    original = source.stand_in
    wrong = validate_result(body(components=("CLAIM", "REFUND_CUSTOMER")), CODES)

    def worse(*args: Any, **kwargs: Any) -> Any:
        made = original(*args, **kwargs)
        return replace(made, result=wrong)

    monkeypatch.setattr(source, "stand_in", worse)
    monkeypatch.setattr("mra.batch.case.stand_in", worse, raising=False)


def test_ac83_a_stand_in_the_checker_rejects_is_shown_as_nothing(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _worse_stand_in(monkeypatch)
    record = run_case(mini_merchant_run(ORDER), scope_of(ORDER), OrderId(ORDER), client=None)
    assert record.rules_only is not None
    assert record.rules_only.check.disposition is Disposition.REJECT
    assert record.shown is Shown.NOTHING


# --- AC-99: an answer that cites a computed block is not a record of another merchant -----------


def a_comparisons_field(order: str) -> str:
    dossier = dossier_of(order, MerchantToolbox(scope_of(order)))
    fields = fields_of(dossier, f"comparisons.{order}")
    name = next(n for n, v in sorted(fields.items()) if v is not None)
    return f"comparisons.{order}.{name}"


def cites_comparisons(order: str = ORDER) -> dict[str, Any]:
    found = body(order)
    reference = a_comparisons_field(order)
    found["hypotheses"][0]["evidence_for"] = [f"{order}.order_id", reference]
    found["explanation"]["en"] = "Order {{" + order + ".order_id}} shows {{" + reference + "}}."
    found["explanation"]["vi"] = "Đơn {{" + order + ".order_id}} cho thấy {{" + reference + "}}."
    return found


def test_ac99_an_answer_that_cites_a_comparisons_field_is_not_rejected_for_c9() -> None:
    record, client = go(routine(cites_comparisons()))
    run = record.live_runs[0]
    assert run.check.outcomes[Rule.C9] is RuleOutcome.PASSED, run.check.issues
    assert run.check.outcomes[Rule.C2] is RuleOutcome.PASSED, run.check.issues
    assert run.check.disposition is not Disposition.REJECT
    assert record.escalation == ()
    assert len(record.live_runs) == 1 and len(client.requests) == 2
    assert record.shown is Shown.LIVE


def test_ac99_no_warning_about_a_foreign_record_is_logged_for_it(
    caplog: pytest.LogCaptureFixture,
) -> None:
    with caplog.at_level(logging.WARNING):
        go(routine(cites_comparisons()))
    assert [r for r in caplog.records if "outside the merchant's" in r.getMessage()] == []


# --- AC-101: a record id that is not one plain token --------------------------------------------


def with_a_shipment_id(order: str, shipment_id: str) -> Any:
    scope = scope_of(order)
    shipment = replace(scope.shipments[OrderId(order)], shipment_id=ShipmentId(shipment_id))
    return replace(scope, shipments=MappingProxyType({**scope.shipments, OrderId(order): shipment}))


def test_ac101_a_bad_record_id_makes_the_case_raise_the_cores_error_and_no_request() -> None:
    scope = with_a_shipment_id(ORDER, "SHP 0043 note")
    run = run_merchant(scope, DEFAULT_PARAMS)
    client = ScriptedClient([])
    with pytest.raises(PolicyError):
        run_case(run, scope, OrderId(ORDER), client=client, clock=client.clock)
    assert client.requests == []


def test_ac101_without_a_client_the_same_case_raises_the_same_error() -> None:
    scope = with_a_shipment_id(ORDER, "SHP 0043 note")
    run = run_merchant(scope, DEFAULT_PARAMS)
    with pytest.raises(PolicyError):
        run_case(run, scope, OrderId(ORDER), client=None)


# --- AC-84: no client ----------------------------------------------------------------------------

ALL_ORDERS = sorted(str(o) for m in mini_run().merchant_runs.values() for o in m.assessments)


@pytest.mark.parametrize("order_id", ALL_ORDERS)
def test_ac84_without_a_client_there_is_no_live_run_and_the_stand_in_is_shown(
    order_id: str,
) -> None:
    scope = scope_of(order_id)
    decision = decide_mini(order_id)
    record = run_case(mini_merchant_run(order_id), scope, OrderId(order_id), client=None)
    assert record.order_id == order_id
    assert record.merchant_id == scope.merchant.merchant_id
    assert record.live_runs == ()
    assert record.escalation == ()
    assert record.agreement is Agreement.NOT_RUN
    if isinstance(decision, NoAction):
        assert record.shown is Shown.NO_ACTION
        assert record.rules_only is None
        return
    assert isinstance(decision, ProposalPlan | Wait)
    assert record.shown is Shown.RULES_ONLY
    standing = record.rules_only
    assert standing is not None
    assert standing.investigation.source is InvestigationSource.DETERMINISTIC
    assert standing.agreement is Agreement.NOT_RUN
    assert standing.check.accepted
    f = decision.facts
    expected = stand_in(
        scope,
        OrderId(order_id),
        StandInFacts(f.cause_code, f.amounts, f.dates, f.references, f.components, f.recipient),
    )
    assert standing.investigation == expected
    assert standing.check == check(
        expected.result, expected.registry, decision, scope_record_ids=scope_record_ids(scope)
    )


def test_ac84_the_tier_asked_for_makes_no_difference_without_a_client() -> None:
    for tier in Tier:
        record = run_case(
            mini_merchant_run(ORDER), scope_of(ORDER), OrderId(ORDER), client=None, tier=tier
        )
        assert record.live_runs == () and record.shown is Shown.RULES_ONLY


# --- AC-85: what the batch may import ------------------------------------------------------------


def imported_modules(path: Path) -> set[str]:
    names: set[str] = set()
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
            names.add(node.module)
            names.update(f"{node.module}.{alias.name}" for alias in node.names)
        elif isinstance(node, ast.Import):
            names.update(alias.name for alias in node.names)
    return names


def test_ac102_the_package_exports_exactly_what_the_case_module_exports() -> None:
    import mra.batch
    import mra.batch.case

    assert list(mra.batch.__all__) == list(mra.batch.case.__all__)
    assert all(hasattr(mra.batch, name) for name in mra.batch.__all__)


def test_ac85_the_guard_has_no_gate_module() -> None:
    assert importlib.util.find_spec("mra.guard.gate") is None
    assert not (SRC / "guard" / "gate.py").exists()


def test_ac85_the_guard_imports_neither_the_loop_nor_the_tools_nor_the_stand_in() -> None:
    for path in sorted((SRC / "guard").glob("*.py")):
        found = imported_modules(path)
        for module in ("investigator", "tools", "deterministic", "gate"):
            assert f"mra.agent.{module}" not in found, (path.name, module)
            assert f"mra.guard.{module}" not in found, (path.name, module)


def test_ac85_the_batch_imports_neither_the_api_nor_the_evaluation() -> None:
    files = sorted((SRC / "batch").glob("*.py"))
    assert {f.name for f in files} >= {"__init__.py", "case.py"}
    for path in files:
        for module in imported_modules(path):
            for forbidden in ("mra.api", "mra.eval"):
                assert module != forbidden and not module.startswith(forbidden + "."), (
                    path.name,
                    module,
                )


# --- AC-86: a run and a scope that do not belong together -------------------------------------


def test_ac86_a_run_of_one_merchant_with_the_scope_of_another_is_refused() -> None:
    ids = list(mini_dataset().merchant_ids())
    assert len(ids) >= 2
    run = mini_run().merchant_runs[ids[0]]
    other = mini_dataset().scope(ids[1])
    order = next(iter(run.assessments))
    client = ScriptedClient([])
    with pytest.raises(ValueError):
        run_case(run, other, order, client=client)
    assert client.seen == []


def test_ac86_an_order_that_is_not_in_the_run_is_refused() -> None:
    client = ScriptedClient([])
    with pytest.raises(ValueError):
        run_case(mini_merchant_run(ORDER), scope_of(ORDER), OrderId("ORD-9999"), client=client)
    assert client.seen == []


def test_ac86_an_order_of_another_merchant_is_refused() -> None:
    ours = mini_merchant_run(ORDER)
    assert OrderId(MATCHED) not in ours.assessments
    client = ScriptedClient([])
    with pytest.raises(ValueError):
        run_case(ours, scope_of(ORDER), OrderId(MATCHED), client=client)
    assert client.seen == []


# --- a record of a case whose check found a record outside the merchant's ------------------------


def test_a_run_whose_check_fired_c9_is_logged_with_the_merchant_and_the_order(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    def nothing_is_ours(scope: object) -> frozenset[str]:
        return frozenset()

    monkeypatch.setattr("mra.core.scope.scope_record_ids", nothing_is_ours)
    monkeypatch.setattr("mra.batch.case.scope_record_ids", nothing_is_ours, raising=False)
    scope = scope_of(ORDER)
    with caplog.at_level(logging.WARNING):
        record, _ = go([*routine(GOOD), *upper(GOOD)])  # a rejected answer is run again
    assert record.live_runs[0].check.outcomes[Rule.C9] is RuleOutcome.FIRED
    batch = [r for r in caplog.records if r.name.startswith("mra.batch")]
    assert batch, "the batch logged nothing"
    text = " ".join(r.getMessage() for r in batch)
    assert str(scope.merchant.merchant_id) in text
    assert ORDER in text
    assert "Please remit" not in text  # nothing the model wrote
