"""A stored investigation as the contract's (design 8.2). Only values the checker accepted are
served as text: a run's result and the facts it cites are read only when the case run being
reported is servable; every other run is served by its outcome, its check and its steps alone."""

from collections import Counter
from collections.abc import Mapping, Sequence
from datetime import date
from typing import Any

from mra.api.schemas import (
    Agreement,
    BilingualText,
    CaseRefund,
    CheckDisposition,
    CheckResult,
    Confidence,
    FailedCheck,
    Investigation,
    InvestigationAttempt,
    InvestigationHypothesis,
    InvestigationRef,
    InvestigationReference,
    InvestigationResult,
    InvestigationSource,
    InvestigationStatus,
    InvestigationStep,
    RefundDeductedOn,
    RuleOutcome,
    StandIn,
    StandInReason,
    StepKind,
    TokenUsage,
)
from mra.core.case_file import asks_a_person, refund_due
from mra.core.names import accounting_words, name_codes
from mra.core.params import DEFAULT_CASE_FILE_PARAMS
from mra.core.policy_types import ProposalPlan
from mra.core.queue import PolicyDecision
from mra.workflow import CaseShown, CaseView, InvestigationView

_RULES = tuple(f"C{n}" for n in range(1, 12))
_NOT_COMPARED = frozenset({"NOT_RUN", "FAILED"})
# The tables of the facts the page shows by the name of their field, each with whether the system
# worked it out from loaded records (true) or it is a ledger row (false). Any other table is a
# loaded record, shown by its id and field.
_NAMED_TABLES: dict[str, bool] = {
    "computed_price": True,
    "computed_fees": True,
    "computed_cash_day": True,
    "computed_entitlement": True,
    "computed_comparisons": True,
    "computed_links": True,
    "link_conflicts": True,
    "receivables": False,
}
REFERENCE_DEADLINE = "reference_deadline"  # the figure an AI text names as `finding.<name>`
_NO_PROMPT = "none"  # what `/api/meta` writes for a run with no prompt


def _agreement(stored: str) -> Agreement:
    return Agreement.NOT_COMPARED if stored in _NOT_COMPARED else Agreement(stored)


def _check_report(view: InvestigationView) -> list[CheckResult]:
    """The eleven rules in order, each with its outcome and the issues it raised."""
    check = view.check
    found: dict[str, list[str]] = {}
    for rule, field, code in check.issues:
        found.setdefault(rule, []).append(f"{code} at {field}")
    report: list[CheckResult] = []
    for rule in _RULES:
        outcome = RuleOutcome(check.outcomes[rule])
        report.append(
            CheckResult(
                rule=rule,
                passed=outcome in (RuleOutcome.PASSED, RuleOutcome.NOT_APPLICABLE),
                message="; ".join(found[rule]) if rule in found else None,
                outcome=outcome,
            )
        )
    return report


def _steps(view: InvestigationView) -> list[InvestigationStep]:
    return [
        InvestigationStep.model_validate(
            {
                "sequence": step["sequence"],
                "kind": StepKind.TOOL_CALL,
                "tool_name": step["tool_name"],
                "summary": None,
                "record_ids": step["record_ids"],
                "is_error": step["is_error"],
            }
        )
        for step in view.investigation.steps
        if step["kind"] == StepKind.TOOL_CALL.value
    ]


def _bilingual(vi: str, en: str) -> BilingualText:
    """The stored sentences as served: a channel or provider code the AI wrote is shown by its name,
    and a trade word in the Vietnamese by the accounting word, as in the rest of the product. The
    stored text is unchanged."""
    return BilingualText(vi=accounting_words(name_codes(vi, "vi")), en=name_codes(en, "en"))


def _text(stored: Mapping[str, Any] | None) -> BilingualText | None:
    return None if stored is None else _bilingual(stored["vi"], stored["en"])


def _result(stored: Mapping[str, Any]) -> InvestigationResult:
    explanation = _text(stored["explanation"])
    assert explanation is not None
    question = stored.get("human_determination", {}).get("question")
    asked = asks_a_person(stored["primary_cause"], DEFAULT_CASE_FILE_PARAMS)
    return InvestigationResult(
        root_cause=stored["primary_cause"],
        confidence=Confidence(stored["confidence"]),
        summary=explanation.en,
        explanation=explanation,
        hypotheses=[
            InvestigationHypothesis(
                cause=h["cause"],
                status=h["status"],
                statement=_bilingual(h["statement"]["vi"], h["statement"]["en"]),
                evidence_for=list(h["evidence_for"]),
                evidence_against=list(h["evidence_against"]),
            )
            for h in stored.get("hypotheses", [])
        ],
        conclusion_under_all_hypotheses=_text(stored.get("conclusion_under_all_hypotheses")),
        action_summary=_text(stored.get("proposed_action", {}).get("plain_summary")),
        question=_text(question) if asked else None,
    )


def _derivation(fact: Mapping[str, Any]) -> dict[str, Any]:
    return {
        "is_derived": _NAMED_TABLES.get(fact["table"], False),
        "is_named_by_field": fact["table"] in _NAMED_TABLES,
        "subject_ids": [source for source in fact["sources"] if source != fact["record_id"]],
    }


def references_of(
    view: InvestigationView, deadline: date | None = None
) -> list[InvestigationReference]:
    """The facts the texts cite, then the finding's figures as `finding.<name>`.

    `deadline` is the rules' reference date of the order today. A stored answer names that date
    and never writes it, so it is filled in as the rules give it now."""
    facts = view.investigation.facts or ()
    found = [
        InvestigationReference.model_validate(
            {
                key: fact[key]
                for key in (
                    "reference",
                    "record_id",
                    "table",
                    "field",
                    "value",
                    "value_type",
                    "labels",
                )
            }
            | _derivation(fact)
        )
        for fact in facts
    ]
    figures = dict(view.finding_facts)
    if deadline is not None and REFERENCE_DEADLINE in figures:
        figures[REFERENCE_DEADLINE] = deadline.isoformat()
    for name, value in sorted(figures.items()):
        found.append(
            InvestigationReference(
                reference=f"finding.{name}",
                record_id=None,
                table=None,
                field=name,
                value=value,
                value_type="vnd" if isinstance(value, int) else "date",
                labels=[],
                is_derived=True,
                is_named_by_field=True,
                subject_ids=[],
            )
        )
    return found


def deadline_of(decision: PolicyDecision | None) -> date | None:
    """The reference date the rules give the order, as an AI text may name it."""
    if not isinstance(decision, ProposalPlan):
        return None
    return decision.facts.dates.get(REFERENCE_DEADLINE)


def _is_live(view: InvestigationView) -> bool:
    return view.investigation.source.value == InvestigationSource.LIVE.value


def _attempt(view: InvestigationView, shown_position: int) -> InvestigationAttempt:
    """What became of one live run: its outcome and its counts, never its text."""
    check = view.check
    failed = Counter((rule, code) for rule, _, code in check.issues)
    return InvestigationAttempt(
        position=check.position,
        model_served=view.investigation.model_served,
        disposition=CheckDisposition(check.disposition),
        agreement=_agreement(check.agreement),
        failed_checks=[
            FailedCheck(rule=rule, code=code, count=count)
            for (rule, code), count in sorted(
                failed.items(), key=lambda item: (_RULES.index(item[0][0]), item[0][1])
            )
        ],
        shown=check.position == shown_position,
        investigation_id=view.investigation.investigation_id,
    )


def _stand_in(live_runs: Sequence[InvestigationView]) -> StandIn | None:
    """Why the last live run's answer gave way to the rules' own; null when there was no live
    run."""
    if not live_runs:
        return None
    last = live_runs[-1]
    failed = [rule for rule in _RULES if any(rule == issue[0] for issue in last.check.issues)]
    if last.check.disposition == CheckDisposition.FAILED.value:
        return StandIn(reason=StandInReason.NO_ANSWER, rules=[])
    if not last.check.servable:
        return StandIn(reason=StandInReason.CHECK_FAILED, rules=failed)
    if last.check.agreement == Agreement.NO_OPINION.value:
        return StandIn(reason=StandInReason.NO_OPINION, rules=[])
    return StandIn(reason=StandInReason.DISAGREEMENT, rules=[])


def _refund(view: InvestigationView, cause: str) -> CaseRefund | None:
    facts = view.finding_facts
    amount, exposure = facts.get("action_amount_vnd"), facts.get("exposure_vnd")
    due = refund_due(
        cause,
        amount if isinstance(amount, int) else None,
        exposure if isinstance(exposure, int) else None,
        DEFAULT_CASE_FILE_PARAMS,
    )
    if due is None:
        return None
    return CaseRefund(
        amount_vnd=due.amount_vnd,
        deducted_vnd=due.deducted_vnd,
        deducted_on=RefundDeductedOn(due.deducted_on.value),
    )


def investigation_of(
    view: InvestigationView,
    runs: Sequence[InvestigationView] = (),
    cause: str = "",
    deadline: date | None = None,
) -> Investigation:
    """`runs` are all the runs of the case the view belongs to; `cause` and `deadline` are the
    rules' cause and reference date of the order."""
    stored = view.investigation
    live_runs = [run for run in runs if _is_live(run)]
    servable = view.check.servable and stored.result is not None
    usage = (
        None
        if stored.source.value == InvestigationSource.DETERMINISTIC.value
        else TokenUsage(
            input_tokens=stored.input_tokens,
            output_tokens=stored.output_tokens,
            cache_read_tokens=stored.cache_read_tokens,
            cache_write_tokens=stored.cache_write_tokens,
        )
    )
    return Investigation(
        investigation_id=stored.investigation_id,
        order_id=stored.order_id,
        status=InvestigationStatus(stored.status.value),
        source=InvestigationSource(stored.source.value),
        started_at=stored.started_at,
        completed_at=stored.completed_at,
        steps=_steps(view),
        result=_result(stored.result) if servable and stored.result is not None else None,
        check_report=_check_report(view),
        agreement=_agreement(view.check.agreement),
        model_served=stored.model_served,
        prompt_version=stored.prompt_version or _NO_PROMPT,
        usage=usage,
        references=references_of(view, deadline) if servable else [],
        attempts=[_attempt(run, view.check.position) for run in live_runs],
        stand_in=None if _is_live(view) else _stand_in(live_runs),
        refund=_refund(view, cause),
    )


def investigation_ref(case: CaseView) -> InvestigationRef | None:
    """The run the case shows; null for a case that shows no action or nothing."""
    if case.shown not in (CaseShown.LIVE, CaseShown.RULES_ONLY) or case.shown_run is None:
        return None
    stored = case.shown_run.investigation
    return InvestigationRef(
        investigation_id=stored.investigation_id,
        order_id=stored.order_id,
        status=InvestigationStatus(stored.status.value),
        source=InvestigationSource(stored.source.value),
        reused=case.shown_run.check.reused,
    )
