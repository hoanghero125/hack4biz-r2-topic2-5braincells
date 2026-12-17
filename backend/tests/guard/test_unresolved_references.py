"""The references the grounding rule (C2) reports as unresolved, listed for a caller that wants to
say why (AC-104): `unresolved_references(result, registry, decision)` gives each
`(where, reference)` that `check` reports as `UNRESOLVED_REFERENCE`, in the order `check` reports
them, and C2 itself answers as before."""

import inspect

import pytest
from tests.guard.check_support import NOACT, OUT, Case, case, make, registry_of
from tests.guard.test_check_text import run

import mra.guard.checker as checker_module
from mra.agent.schema import InvestigationResult
from mra.core.policy import NoAction
from mra.guard.checker import CheckIssue, CheckReport, Rule, RuleOutcome, check


def listed(c: Case, result: InvestigationResult) -> tuple[tuple[str, str], ...]:
    # looked up at call time, so that each test fails by itself while the function does not exist
    return checker_module.unresolved_references(result, registry_of(c), c.decision)


def c2_unresolved(report: CheckReport) -> list[str]:
    return [
        i.field for i in report.issues if i.rule is Rule.C2 and i.code == "UNRESOLVED_REFERENCE"
    ]


def test_ac104_the_function_takes_the_result_the_registry_and_the_decision_and_nothing_else() -> (
    None
):
    assert list(inspect.signature(checker_module.unresolved_references).parameters) == [
        "result",
        "registry",
        "decision",
    ]
    assert "unresolved_references" in checker_module.__all__


def test_ac104_an_answer_whose_references_all_resolve_has_none_unresolved() -> None:
    c = case(OUT)
    assert listed(c, make(c)) == ()


def test_ac104_the_result_is_a_tuple_of_where_and_reference_pairs() -> None:
    c = case(OUT)
    found = listed(c, make(c, explanation=("Đơn {{ORD-0043.nope}}.", "Order {{ORD-0043.nope}}.")))
    assert isinstance(found, tuple)
    assert found == (("explanation.vi", "ORD-0043.nope"), ("explanation.en", "ORD-0043.nope"))
    assert all(isinstance(pair, tuple) and len(pair) == 2 for pair in found)


def test_ac104_the_texts_come_first_in_the_order_of_the_check_then_the_evidence_lists() -> None:
    c = case(OUT)
    good = ["ORD-0043.record_id", "ORD-0043.customer_payable_vnd"]
    hypotheses = [
        {
            "cause": c.cause,
            "status": "SUPPORTED",
            "statement": {"vi": "Có {{x.one}}.", "en": "Has {{x.two}}."},
            "evidence_for": [*good, "x.three"],
            "evidence_against": ["x.four"],
        },
        {
            "cause": "UNDETERMINED",
            "status": "REJECTED",
            "statement": {"vi": "Không.", "en": "No."},
            "evidence_for": [],
            "evidence_against": ["ORD-0043.record_id", "x.five"],
        },
    ]
    result = make(
        c,
        hypotheses=hypotheses,
        draft=("Thư {{x.six}}.", "Letter {{x.seven}} and {{x.eight}}."),
        explanation=("Đơn {{x.nine}}.", "Order {{ORD-0043.record_id}}."),
    )
    assert listed(c, result) == (
        ("explanation.vi", "x.nine"),
        ("proposed_action.draft.vi", "x.six"),
        ("proposed_action.draft.en", "x.seven"),
        ("proposed_action.draft.en", "x.eight"),
        ("hypotheses[0].statement.vi", "x.one"),
        ("hypotheses[0].statement.en", "x.two"),
        ("hypotheses[0].evidence_for", "x.three"),
        ("hypotheses[0].evidence_against", "x.four"),
        ("hypotheses[1].evidence_against", "x.five"),
    )


def test_ac104_the_list_is_the_c2_issues_of_check_in_the_same_order() -> None:
    c = case(OUT)
    result = make(
        c,
        summary=("Tóm {{a.b}}.", "Sum {{c.d}}."),
        evidence_for=["ORD-0043.record_id", "ORD-0043.customer_payable_vnd", "e.f"],
        evidence_against=["g.h"],
    )
    report = run(c, result)
    found = listed(c, result)
    assert len(found) == 4
    assert [where for where, _ in found] == c2_unresolved(report)


def test_ac104_a_reference_written_twice_is_listed_twice_as_check_reports_it_twice() -> None:
    c = case(OUT)
    result = make(c, draft=("Thư.", "See {{p.q}} and {{p.q}}."))
    assert len(listed(c, result)) == 2 == len(c2_unresolved(run(c, result)))


def test_ac104_only_what_c2_reports_is_listed() -> None:
    c = case(OUT)
    # a stray brace is C2 but not a reference; a cited record built from another merchant's record
    # resolves (C9's business); a finding the decision has a fact for resolves
    assert "exposure_vnd" in c.decision.facts.amounts  # type: ignore[union-attr]
    result = make(
        c,
        explanation=("Còn {{finding.exposure_vnd}}.", "Open }} here and {{finding.exposure_vnd}}."),
    )
    report = run(c, result)
    assert any(i.rule is Rule.C2 and i.code == "STRAY_BRACE" for i in report.issues)
    assert listed(c, result) == ()
    assert c2_unresolved(report) == []


def test_ac104_a_finding_is_listed_only_when_the_decision_has_no_fact_for_it() -> None:
    c = case(OUT)
    assert "book_gap_vnd" not in c.decision.facts.amounts  # type: ignore[union-attr]
    result = make(c, explanation=("Còn {{finding.book_gap_vnd}}.", "Gap {{finding.invented}}."))
    assert listed(c, result) == (
        ("explanation.vi", "finding.book_gap_vnd"),
        ("explanation.en", "finding.invented"),
    )


def test_ac104_a_decision_without_facts_lists_every_finding_reference() -> None:
    c = case(NOACT)
    assert isinstance(c.decision, NoAction)
    result = make(c, explanation=("Còn {{finding.exposure_vnd}}.", "Open."))
    assert listed(c, result) == (("explanation.vi", "finding.exposure_vnd"),)


def test_ac104_check_gives_the_same_c2_outcome_for_the_same_input() -> None:
    c = case(OUT)
    resolved = make(c)
    broken = make(c, explanation=("Đơn {{ORD-0043.nope}}.", "Order {{ORD-0043.nope}}."))
    assert run(c, resolved).outcomes[Rule.C2] is not RuleOutcome.FIRED
    broken_report = run(c, broken)
    assert broken_report.outcomes[Rule.C2] is RuleOutcome.FIRED
    assert [(i.rule, i.field, i.code) for i in broken_report.issues if i.rule is Rule.C2] == [
        (Rule.C2, "explanation.vi", "UNRESOLVED_REFERENCE"),
        (Rule.C2, "explanation.en", "UNRESOLVED_REFERENCE"),
    ]


def test_ac104_the_grounding_rule_takes_its_unresolved_references_from_this_function(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    c = case(OUT)
    result = make(c)
    monkeypatch.setattr(
        checker_module,
        "unresolved_references",
        lambda *_args, **_kw: (("explanation.en", "made.up"),),
    )
    report = check(result, registry_of(c), c.decision, scope_record_ids=c.scope_ids)
    assert CheckIssue(Rule.C2, "explanation.en", "UNRESOLVED_REFERENCE") in report.issues
    assert report.outcomes[Rule.C2] is RuleOutcome.FIRED
