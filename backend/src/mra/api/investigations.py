"""A stored investigation as the contract's (design 8.2). Only values the checker accepted are
served as text: a run's result and the facts it cites are read only when the case run being
reported is servable; every other run is served by its outcome, its check and its steps alone."""

from collections.abc import Mapping
from typing import Any

from mra.api.schemas import (
    Agreement,
    BilingualText,
    CheckResult,
    Confidence,
    Investigation,
    InvestigationHypothesis,
    InvestigationRef,
    InvestigationReference,
    InvestigationResult,
    InvestigationSource,
    InvestigationStatus,
    InvestigationStep,
    RuleOutcome,
    StepKind,
    TokenUsage,
)
from mra.core.names import name_codes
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
    as in the rest of the product. The stored text is unchanged."""
    return BilingualText(vi=name_codes(vi, "vi"), en=name_codes(en, "en"))


def _text(stored: Mapping[str, Any] | None) -> BilingualText | None:
    return None if stored is None else _bilingual(stored["vi"], stored["en"])


def _result(stored: Mapping[str, Any]) -> InvestigationResult:
    explanation = _text(stored["explanation"])
    assert explanation is not None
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
    )


def _derivation(fact: Mapping[str, Any]) -> dict[str, Any]:
    return {
        "is_derived": _NAMED_TABLES.get(fact["table"], False),
        "is_named_by_field": fact["table"] in _NAMED_TABLES,
        "subject_ids": [source for source in fact["sources"] if source != fact["record_id"]],
    }


def _references(view: InvestigationView) -> list[InvestigationReference]:
    """The facts the texts cite, then the finding's figures as `finding.<name>`."""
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
    for name, value in sorted(view.finding_facts.items()):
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


def investigation_of(view: InvestigationView) -> Investigation:
    stored = view.investigation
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
        references=_references(view) if servable else [],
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
