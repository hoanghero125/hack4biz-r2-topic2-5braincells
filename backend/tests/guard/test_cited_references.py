"""The references an answer cites (AC-105): `cited_references(result)` is the list C2 reads, with
where each one stands, resolved or not. The criteria are in `ACCEPTANCE_STORE.md` in this folder."""

import inspect

import pytest
from tests.guard.check_support import OUT, Case, case, make, registry_of

import mra.guard.checker as checker_module
from mra.agent.schema import InvestigationResult


def cited(result: InvestigationResult) -> tuple[tuple[str, str], ...]:
    # looked up at call time, so that each test fails by itself while the function does not exist
    return checker_module.cited_references(result)


def unresolved(c: Case, result: InvestigationResult) -> tuple[tuple[str, str], ...]:
    return checker_module.unresolved_references(result, registry_of(c), c.decision)


def test_ac105_the_function_takes_the_result_alone() -> None:
    assert list(inspect.signature(checker_module.cited_references).parameters) == ["result"]


def test_ac105_the_resolved_references_of_a_good_answer_are_listed_with_where() -> None:
    c = case(OUT)
    found = cited(make(c))
    assert ("hypotheses[0].evidence_for", "ORD-0043.record_id") in found
    assert ("hypotheses[0].evidence_for", "ORD-0043.customer_payable_vnd") in found
    assert ("hypotheses[1].evidence_against", "ORD-0043.record_id") in found
    assert all(isinstance(pair, tuple) and len(pair) == 2 for pair in found)


TEXTS = {
    "explanation": "explanation",
    "summary": "proposed_action.plain_summary",
    "draft": "proposed_action.draft",
    "question": "human_determination.question",
    "conclusion": "conclusion_under_all_hypotheses",
    "statement": "hypotheses[0].statement",
    "rejected_statement": "hypotheses[1].statement",
}


@pytest.mark.parametrize("name", list(TEXTS))
def test_ac105_a_reference_planted_in_any_text_appears_in_both_languages(name: str) -> None:
    c = case(OUT)
    result = make(c, **{name: ("Có {{plant.vi_field}}.", "Has {{plant.en_field}}.")})
    found = cited(result)
    assert (f"{TEXTS[name]}.vi", "plant.vi_field") in found
    assert (f"{TEXTS[name]}.en", "plant.en_field") in found


def test_ac105_a_reference_planted_in_an_evidence_list_appears() -> None:
    c = case(OUT)
    result = make(
        c, evidence_for=["plant.for_a", "plant.for_b"], evidence_against=["plant.against"]
    )
    found = cited(result)
    assert ("hypotheses[0].evidence_for", "plant.for_a") in found
    assert ("hypotheses[0].evidence_for", "plant.for_b") in found
    assert ("hypotheses[0].evidence_against", "plant.against") in found


def test_ac105_what_c2_reports_unresolved_is_a_subset_of_the_list() -> None:
    c = case(OUT)
    result = make(
        c,
        explanation=("Đơn {{x.nine}}.", "Order {{ORD-0043.record_id}}."),
        draft=("Thư {{x.six}}.", "Letter {{x.seven}}."),
        evidence_for=["ORD-0043.record_id", "x.three"],
    )
    missing = unresolved(c, result)
    assert missing
    assert set(missing) <= set(cited(result))
    assert len(cited(result)) > len(missing)


def test_ac105_a_reference_written_twice_is_listed_twice() -> None:
    c = case(OUT)
    result = make(c, draft=("Thư.", "See {{p.q}} and {{p.q}}."))
    assert [pair for pair in cited(result) if pair[1] == "p.q"] == [
        ("proposed_action.draft.en", "p.q"),
        ("proposed_action.draft.en", "p.q"),
    ]
