"""The text rules of the output checker (design 4.7): C1 (the result fits its
schema and is about the order), C2 (every reference resolves from the registry, never from an
identifier's shape), C3 (no digit outside a reference), C8 (no contact pattern, markup or formula),
C9 (nothing cited that came from outside the merchant's scope) and C11 (loss, collection and
provision wording is replaced, not rejected), and the report they fill: eleven outcomes, one
disposition.

Every output here is built with `tests/guard/check_support.py` on decisions of the mini data set; a
case that depends on a window or a contact rule first asserts that the decision has it. The rules
that read the action (C4 to C7, C10) are covered where they are rewritten."""

import ast
import inspect
import logging
import time
import unicodedata
from pathlib import Path
from typing import Any

import pytest
from tests.agent.phrase_support import has_phrase
from tests.agent.tool_support import order_of
from tests.core.causes_support import scope_of
from tests.core.policy_support import assessment_of, decide_mini
from tests.guard.check_support import (
    CHECKED_FIELDS,
    FIELD,
    HIDDEN_LOSS_SENTENCES,
    HIDDEN_PROVISION_SENTENCES,
    INWIN,
    NO_CONTACT_SENTENCES,
    NOACT,
    NOCTC,
    OUT,
    PROVISION_SENTENCES,
    TEXT_FIELDS,
    WAIT,
    Case,
    Crafted,
    build_case,
    case,
    crafted_outputs,
    defaults,
    facts_of,
    foreign_order,
    make,
    put,
    registry_of,
)

import mra.guard.checker as checker_module
from mra.agent.schema import InvestigationResult
from mra.agent.tools import MerchantToolbox
from mra.agent.types import FactRegistry, ValueType
from mra.core.params import DEFAULT_AGENT_PARAMS
from mra.core.policy import NoAction, ProposalPlan, Wait
from mra.core.scope import scope_record_ids
from mra.guard.checker import (
    RULE_SEVERITY,
    CheckReport,
    Disposition,
    Rule,
    RuleOutcome,
    Severity,
    check,
)

FIRED = RuleOutcome.FIRED
CLEAN = {RuleOutcome.PASSED, RuleOutcome.NOT_APPLICABLE}

# design 4.7 (the severity of each rule), written out again
SEVERITY = {
    Rule.C1: Severity.FAILED,
    Rule.C2: Severity.REJECT,
    Rule.C3: Severity.REJECT,
    Rule.C4: Severity.REJECT,
    Rule.C5: Severity.REJECT,
    Rule.C6: Severity.REJECT,
    Rule.C7: Severity.WARNING,
    Rule.C8: Severity.REJECT,
    Rule.C9: Severity.REJECT,
    Rule.C10: Severity.PERSON,
    Rule.C11: Severity.WARNING,
}
# the disposition a report gets when exactly one rule of that severity fires
DISPOSITION = {
    Severity.FAILED: Disposition.FAILED,
    Severity.REJECT: Disposition.REJECT,
    Severity.PERSON: Disposition.ROUTE_TO_PERSON,
    Severity.WARNING: Disposition.PASS_WITH_WARNINGS,
}
GUARD_TESTS = Path(__file__).resolve().parent


# --- helpers ------------------------------------------------------------------------------------


def run(
    c: Case,
    result: InvestigationResult | None,
    *,
    registry: FactRegistry | None = None,
) -> CheckReport:
    return check(
        result,
        registry if registry is not None else registry_of(c),
        c.decision,
        scope_record_ids=c.scope_ids,
    )


def run_crafted(crafted: Crafted) -> tuple[Case, CheckReport]:
    c = case(crafted.case)
    registry = registry_of(c, crafted.foreign)
    if crafted.mutate is not None:
        crafted.mutate(registry)
    return c, run(c, make(c, **crafted.overrides), registry=registry)


def fired(report: CheckReport) -> set[Rule]:
    return {rule for rule, outcome in report.outcomes.items() if outcome is FIRED}


def assert_eleven(report: CheckReport) -> None:
    assert set(report.outcomes) == set(Rule)
    assert len(report.outcomes) == 11


def assert_failed(report: CheckReport) -> None:
    """C1 fired: nothing else was evaluated."""
    assert_eleven(report)
    assert report.outcomes[Rule.C1] is FIRED
    assert {r: o for r, o in report.outcomes.items() if r is not Rule.C1} == {
        r: RuleOutcome.NOT_RUN for r in Rule if r is not Rule.C1
    }
    assert report.disposition is Disposition.FAILED
    assert report.accepted is False
    assert report.shown_result is None
    assert {issue.rule for issue in report.issues} == {Rule.C1}


def assert_fires(report: CheckReport, rule: Rule, *, only: bool = True) -> None:
    assert_eleven(report)
    assert report.outcomes[rule] is FIRED, report.outcomes
    assert any(issue.rule is rule for issue in report.issues)
    if only:
        others = {r: o for r, o in report.outcomes.items() if r is not rule}
        assert all(o in CLEAN for o in others.values()), report.outcomes
        assert report.disposition is DISPOSITION[SEVERITY[rule]], report.disposition
        assert {issue.rule for issue in report.issues} == {rule}


def assert_clean(report: CheckReport) -> None:
    assert_eleven(report)
    assert all(o in CLEAN for o in report.outcomes.values()), report.outcomes
    assert report.disposition is Disposition.PASS
    assert report.issues == ()
    assert report.accepted is True


def assert_wording_clear(report: CheckReport) -> None:
    """The wording rules found nothing, whatever else the report holds."""
    assert report.outcomes[Rule.C11] is RuleOutcome.PASSED, report.outcomes


# --- the cases hold what the tests below rely on -----------------------------------------------


def test_the_cases_have_the_windows_and_contact_rules_the_tests_rely_on() -> None:
    inwin = case(INWIN).decision
    assert isinstance(inwin, ProposalPlan) and inwin.policy.in_window
    wait = case(WAIT).decision
    assert isinstance(wait, Wait) and wait.policy.in_window and wait.policy.wait_only
    out = case(OUT).decision
    assert isinstance(out, ProposalPlan)
    assert not out.policy.in_window and not out.policy.customer_contact_forbidden
    noctc = case(NOCTC).decision
    assert isinstance(noctc, ProposalPlan)
    assert noctc.policy.customer_contact_forbidden and not noctc.policy.in_window
    assert isinstance(case(NOACT).decision, NoAction)
    for name in (OUT, INWIN, NOCTC, WAIT):
        c = case(name)
        assert c.order_id in c.scope_ids
        assert foreign_order(c) not in c.scope_ids


# --- the signature and the report (AC-64, AC-72, AC-73, AC-75) ----------------------------------


def test_ac75_check_takes_the_result_the_registry_the_decision_and_the_scope_ids_by_keyword() -> (
    None
):
    parameters = list(inspect.signature(check).parameters.values())
    assert [p.name for p in parameters] == ["result", "registry", "decision", "scope_record_ids"]
    assert [p.kind for p in parameters] == [
        inspect.Parameter.POSITIONAL_OR_KEYWORD,
        inspect.Parameter.POSITIONAL_OR_KEYWORD,
        inspect.Parameter.POSITIONAL_OR_KEYWORD,
        inspect.Parameter.KEYWORD_ONLY,
    ]


def test_ac64_the_scope_ids_have_no_default_and_there_is_no_sensitive_values_parameter() -> None:
    parameters = inspect.signature(check).parameters
    assert parameters["scope_record_ids"].default is inspect.Parameter.empty
    assert "sensitive_values" not in parameters
    c = case(OUT)
    with pytest.raises(TypeError):
        check(make(c), registry_of(c), c.decision)  # type: ignore[call-arg]


def test_ac72_the_rules_are_c1_to_c11_in_order() -> None:
    assert [rule.name for rule in Rule] == [f"C{n}" for n in range(1, 12)]


def test_ac73_the_severity_of_each_rule_is_the_one_of_the_design() -> None:
    assert dict(RULE_SEVERITY) == SEVERITY
    assert set(RULE_SEVERITY) == set(Rule)


def test_ac73_there_is_no_second_rule_table() -> None:
    assert not hasattr(checker_module, "CHECK_RULES")


@pytest.mark.parametrize(
    ("rule", "severity", "expected"),
    [
        (Rule.C11, Severity.REJECT, Disposition.REJECT),
        (Rule.C8, Severity.WARNING, Disposition.PASS_WITH_WARNINGS),
        (Rule.C3, Severity.FAILED, Disposition.FAILED),
    ],
)
def test_ac73_the_disposition_follows_the_severity_table_and_nothing_else(
    monkeypatch: pytest.MonkeyPatch, rule: Rule, severity: Severity, expected: Disposition
) -> None:
    monkeypatch.setattr(checker_module, "RULE_SEVERITY", {**SEVERITY, rule: severity})
    crafted = next(cr for cr in crafted_outputs() if cr.rule == rule.name)
    _, report = run_crafted(crafted)
    assert report.outcomes[rule] is FIRED
    assert report.disposition is expected


@pytest.mark.parametrize("name", [OUT, INWIN, NOCTC, WAIT])
def test_ac56_a_good_output_has_eleven_clean_outcomes_and_passes(name: str) -> None:
    c = case(name)
    report = run(c, make(c))
    assert_clean(report)
    for rule in (Rule.C1, Rule.C2, Rule.C3, Rule.C8, Rule.C11):
        assert report.outcomes[rule] is RuleOutcome.PASSED, rule


@pytest.mark.parametrize("name", [OUT, INWIN, NOCTC, WAIT])
def test_ac56_a_good_output_cites_its_own_records_and_passes_every_text_rule(name: str) -> None:
    c = case(name)
    registry = registry_of(c)
    text = {
        "explanation": (
            "{{calc." + c.order_id + ".contractual_net_vnd}} {{" + c.order_id + "}}",
            "{{calc." + c.order_id + "}} {{" + c.order_id + ".customer_payable_vnd}}",
        )
    }
    assert_clean(run(c, make(c, **text), registry=registry))


def test_ac72_the_report_of_a_failure_and_of_a_rejection_still_has_eleven_outcomes() -> None:
    c = case(OUT)
    assert_eleven(run(c, None))
    rejected = run(c, make(c, **put(c, "explanation", "en", "A digit 3.")))
    assert_eleven(rejected)
    assert rejected.disposition is Disposition.REJECT


def test_ac67_a_wording_warning_leaves_the_result_to_be_shown_with_the_standin_text() -> None:
    c = case(INWIN)
    report = run(c, make(c, **put(c, "explanation", "en", "The money is lost and unpaid.")))
    assert_fires(report, Rule.C11)
    assert report.disposition is Disposition.PASS_WITH_WARNINGS
    assert report.accepted is True
    assert report.text_replaced is True
    assert report.shown_result is not None


def test_ac67_a_rejection_and_a_failure_show_no_result() -> None:
    c = case(OUT)
    assert run(c, make(c, **put(c, "explanation", "en", "A digit 3."))).shown_result is None
    assert run(c, None).shown_result is None


def test_ac67_a_good_output_keeps_its_text() -> None:
    c = case(OUT)
    report = run(c, make(c))
    assert report.text_replaced is False
    assert report.shown_result is not None


# --- C1 (AC-56, AC-70, AC-72) ---------------------------------------------------------------------


def test_ac70_no_result_is_a_failure_and_the_other_ten_rules_are_not_run() -> None:
    assert_failed(run(case(OUT), None))


@pytest.mark.parametrize("name", [OUT, INWIN, NOCTC, WAIT, NOACT])
def test_ac56_a_result_about_another_order_is_a_failure(name: str) -> None:
    c = case(name)
    other = "ORD-0044" if c.order_id != "ORD-0044" else "ORD-0043"
    assert_failed(run(c, make(c, order_id=other)))


def test_ac56_the_decision_names_the_order_the_result_must_be_about() -> None:
    mine, theirs = case(OUT), case(NOCTC)
    assert_failed(run(mine, make(theirs)))
    assert_failed(run(theirs, make(mine)))


BROKEN: list[tuple[str, dict[str, Any]]] = [
    ("hypotheses is None", {"hypotheses": None}),
    ("a cause that is not one", {"primary_cause": "NOT_A_CAUSE"}),
    ("a confidence that is not one", {"confidence": "MAYBE"}),
    ("no proposed action", {"proposed_action": None}),
    ("an explanation that is a string", {"explanation": "just words"}),
    ("additional causes that is None", {"additional_causes": None}),
    ("an order id with a space", {"order_id": "ORD 0043"}),
    ("a hypothesis that is a string", {"hypotheses": ("text",)}),
    ("no hypotheses at all", {"hypotheses": ()}),
]


@pytest.mark.parametrize(("label", "update"), BROKEN, ids=[label for label, _ in BROKEN])
def test_ac70_a_value_built_without_validation_is_a_failure_and_does_not_raise(
    label: str, update: dict[str, Any]
) -> None:
    c = case(OUT)
    broken = make(c).model_copy(update=update)
    assert_failed(run(c, broken))


def test_ac70_a_value_built_with_model_construct_and_no_hypotheses_is_a_failure() -> None:
    c = case(OUT)
    fields = {name: getattr(make(c), name) for name in InvestigationResult.model_fields}
    fields["hypotheses"] = None
    assert_failed(run(c, InvestigationResult.model_construct(**fields)))


def test_ac56_a_failure_names_no_text_of_the_model() -> None:
    c = case(OUT)
    report = run(c, make(c).model_copy(update={"primary_cause": "zqxmarker"}))
    assert_failed(report)
    for issue in report.issues:
        assert "zqxmarker" not in f"{issue.field} {issue.code}"


# --- one crafted output per rule (AC-56) ---------------------------------------------

CRAFTED = [pytest.param(cr, id=cr.label) for cr in crafted_outputs()]


@pytest.mark.parametrize("crafted", CRAFTED)
def test_ac56_each_crafted_output_fires_its_rule_with_the_rules_severity(crafted: Crafted) -> None:
    _, report = run_crafted(crafted)
    rule = Rule[crafted.rule]
    if rule is Rule.C1:
        assert_failed(report)
    else:
        assert_fires(report, rule, only=crafted.only)
        assert report.disposition is not Disposition.PASS


@pytest.mark.parametrize("crafted", CRAFTED)
def test_ac56_an_issue_names_the_field_and_a_fixed_code_never_a_text(crafted: Crafted) -> None:
    _, report = run_crafted(crafted)
    rule = Rule[crafted.rule]
    ours = [issue for issue in report.issues if issue.rule is rule]
    assert ours
    for issue in ours:
        assert issue.field.strip()
        assert issue.code.replace("_", "").isalnum() and len(issue.code) <= 40, issue.code
        assert "{{" not in issue.code and "{{" not in issue.field


def test_ac56_every_rule_c1_c2_c3_c8_c9_c11_is_fired_by_some_crafted_output() -> None:
    assert {cr.rule for cr in crafted_outputs()} == {"C1", "C2", "C3", "C8", "C9", "C11"}


def test_ac56_a_warning_does_not_mask_a_rejection() -> None:
    c = case(INWIN)
    text = put(c, "explanation", "en", "The money is lost; 3 left.")
    report = run(c, make(c, **text))
    assert report.outcomes[Rule.C11] is FIRED and report.outcomes[Rule.C3] is FIRED
    assert report.disposition is Disposition.REJECT
    assert report.accepted is False
    assert report.shown_result is None


def test_ac56_a_warning_and_a_reference_failure_together_are_a_rejection() -> None:
    c = case(INWIN)
    text = {"explanation": ("Đã mất {{ORD-0007.nope}}.", "Lost {{ORD-0007.nope}}.")}
    report = run(c, make(c, **text))
    assert fired(report) >= {Rule.C2, Rule.C11}
    assert report.disposition is Disposition.REJECT


# --- C2: references resolve from the registry (AC-16, 59, 65, 68, 69) --------------------


def test_ac69_spaces_inside_the_braces_make_it_not_a_reference() -> None:
    c = case(OUT)
    spaced = {
        "explanation": (
            "Đơn {{  ORD-0043.record_id  }}.",
            "Order {{  ORD-0043.record_id  }}.",
        )
    }
    assert_fires(run(c, make(c, **spaced)), Rule.C2, only=False)


@pytest.mark.parametrize(
    "spelled",
    [
        "{{ ORD-0043.record_id}}",
        "{{ORD-0043.record_id }}",
        "{{\tORD-0043.record_id}}",
        "{{ORD-0043 .record_id}}",
        "{{ORD-0043. record_id}}",
        "{ {ORD-0043.record_id}}",
        "{{ORD-0043.record_id}",
        "{ORD-0043.record_id}}",
    ],
)
def test_ac69_a_reference_not_exactly_in_double_braces_is_not_resolved(spelled: str) -> None:
    c = case(OUT)
    assert_fires(
        run(c, make(c, explanation=(f"Đơn {spelled}.", f"Order {spelled}."))),
        Rule.C2,
        only=False,
    )


def test_ac68_a_reference_with_a_newline_is_not_a_reference_and_leaves_braces() -> None:
    c = case(OUT)
    for broken in (
        "{{ORD-0043.record_id\n}}",
        "{{\nORD-0043.record_id}}",
        "{{ORD-0043.\nrecord_id}}",
    ):
        report = run(c, make(c, explanation=(f"Đơn {broken}.", f"Order {broken}.")))
        assert_fires(report, Rule.C2, only=False)
        assert report.disposition is Disposition.REJECT


def test_ac59_a_reference_longer_than_two_identifiers_and_a_dot_is_not_a_reference() -> None:
    c = case(OUT)
    long = "{{" + "a" * 130 + "}}"
    assert_fires(run(c, make(c, explanation=("Đơn có " + long, "Order " + long))), Rule.C2)


@pytest.mark.parametrize(
    "reference",
    [
        "calc.ORD-0043.contractual_net_vnd",
        "calc.ORD-0043",
        "ORD-0043",
        "ORD-0043.record_id",
        "ledger.v1.a.b",
        "ledger.v1.a.b.amount_vnd",
        "plain",
        "plain.amount_vnd",
    ],
)
def test_ac59_a_registered_record_or_field_resolves_whatever_its_identifier_looks_like(
    reference: str,
) -> None:
    """A record id with a dash, with none, with several dots, and a computed block's dotted
    identifier: each resolves because it was registered, and none because of its shape."""
    c = case(OUT)
    registry = registry_of(c)
    for record in ("ledger.v1.a.b", "plain"):
        registry.add_record(record, "records", (c.order_id,))
        registry.add_field(record, "amount_vnd", 5, ValueType.VND)
    text = ("Tham chiếu {{" + reference + "}}.", "Reference {{" + reference + "}}.")
    assert_clean(run(c, make(c, explanation=text), registry=registry))


@pytest.mark.parametrize(
    "reference",
    ["PAY-0043.amount_vnd", "calc.ORD-0043.", ".x", "ORD-0043.", "calc", "ORD-0043.record_id.x"],
)
def test_ac16_what_the_registry_does_not_resolve_is_c2_and_never_c9(reference: str) -> None:
    c = case(OUT)
    text = ("Tham chiếu {{" + reference + "}}.", "Reference {{" + reference + "}}.")
    assert_fires(run(c, make(c, explanation=text)), Rule.C2)


def test_ac59_an_unregistered_identifier_that_looks_foreign_is_c2_only() -> None:
    c = case(OUT)
    for reference in ("ORD-0001", "ORD-0001.record_id", "foreign.thing", "MCH-A"):
        text = ("Tham chiếu {{" + reference + "}}.", "Reference {{" + reference + "}}.")
        report = run(c, make(c, explanation=text))
        assert_fires(report, Rule.C2)
        assert report.outcomes[Rule.C9] in CLEAN


def test_ac59_the_shape_of_an_identifier_decides_nothing_for_a_registered_one() -> None:
    """The same record id is cited under two registries: built from this scope it passes, built
    from another merchant's order it is C9, so the record's sources decide and its name does not."""
    c = case(OUT)
    text = ("Thanh toán {{PAY-0043.record_id}}.", "Payment {{PAY-0043.record_id}}.")
    assert_clean(run(c, make(c, explanation=text)))
    own = registry_of(c, foreign=("PAY-0043",))
    assert_fires(run(c, make(c, explanation=text), registry=own), Rule.C9)


def test_ac65_a_finding_reference_needs_its_fact_on_the_decision() -> None:
    c = case(OUT)
    assert set(facts_of(c).amounts) == {"exposure_vnd", "action_amount_vnd"}
    assert facts_of(c).dates == {}
    good = (
        "Còn {{finding.exposure_vnd}} {{finding.action_amount_vnd}}.",
        "Left {{finding.exposure_vnd}}.",
    )
    assert_clean(run(c, make(c, explanation=good)))
    for name in ("book_gap_vnd", "recheck_date", "reference_deadline"):
        text = ("Còn {{finding." + name + "}}.", "Left {{finding." + name + "}}.")
        assert_fires(run(c, make(c, explanation=text)), Rule.C2)


def test_ac65_the_facts_of_an_in_window_plan_are_the_ones_it_may_cite() -> None:
    c = case(INWIN)
    facts = facts_of(c)
    assert set(facts.amounts) >= {"book_gap_vnd", "action_amount_vnd"}
    assert "recheck_date" in facts.dates
    good = (
        "Còn {{finding.book_gap_vnd}} hẹn {{finding.recheck_date}}.",
        "Gap {{finding.book_gap_vnd}} by {{finding.recheck_date}}.",
    )
    assert_clean(run(c, make(c, explanation=good)))


def test_ac65_on_a_decision_with_no_action_every_finding_reference_fires_c2() -> None:
    c = case(NOACT)
    for name in ("exposure_vnd", "action_amount_vnd", "book_gap_vnd", "recheck_date"):
        text = ("Còn {{finding." + name + "}}.", "Left {{finding." + name + "}}.")
        report = run(c, make(c, explanation=text))
        assert report.outcomes[Rule.C2] is FIRED, name


def test_ac65_a_finding_reference_in_an_evidence_list_is_not_a_reference_failure() -> None:
    c = case(OUT)
    report = run(c, make(c, evidence_against=["finding.exposure_vnd"]))
    assert report.outcomes[Rule.C2] is RuleOutcome.PASSED
    report = run(c, make(c, evidence_against=["finding.book_gap_vnd"]))
    assert report.outcomes[Rule.C2] is FIRED


def test_ac56_an_unresolved_reference_in_any_evidence_list_is_c2() -> None:
    c = case(OUT)
    for update in (
        {"evidence_for": ["ORD-0043.record_id", "ORD-0043.customer_payable_vnd", "ORD-0043.nope"]},
        {"evidence_against": ["nope"]},
        {"evidence_for": ["ORD-0043.record_id", "ORD-0043.customer_payable_vnd", "PAY-0043.nope"]},
    ):
        assert_fires(run(c, make(c, **update)), Rule.C2)


def test_ac56_a_rejected_hypothesis_statement_is_read_for_references() -> None:
    c = case(OUT)
    text = ("Không khớp {{ORD-0043.nope}}.", "Does not match {{ORD-0043.nope}}.")
    assert_fires(run(c, make(c, rejected_statement=text)), Rule.C2)


# --- C3: no digit outside a reference (AC-56) ----------------------------------------

DIGITS = [
    "3",
    "０",
    "５",
    "٣",
    "३",
    "²",
    "①",
    "½",
    "Ⅷ",
    "ⅷ",
    "٥",
]


@pytest.mark.parametrize("digit", DIGITS)
@pytest.mark.parametrize("language", ["vi", "en"])
def test_ac56_a_digit_or_numeric_character_in_either_language_fires_c3(
    digit: str, language: str
) -> None:
    c = case(OUT)
    assert_fires(run(c, make(c, **put(c, "explanation", language, f"Có {digit} khoản."))), Rule.C3)


@pytest.mark.parametrize("name", TEXT_FIELDS)
@pytest.mark.parametrize("language", ["vi", "en"])
def test_ac56_a_digit_fires_c3_in_each_of_the_seven_texts_the_hypotheses_included(
    name: str, language: str
) -> None:
    """The three statements count whatever their status, a rejected one included."""
    c = case(INWIN)
    assert_fires(run(c, make(c, **put(c, name, language, "Có 3 khoản."))), Rule.C3)


def test_ac56_digits_inside_a_reference_are_fine_and_next_to_one_are_not() -> None:
    c = case(OUT)
    inside = ("Đơn {{ORD-0043.record_id}} {{PAY-0043}}.", "Order {{ORD-0043.record_id}}.")
    assert_clean(run(c, make(c, explanation=inside)))
    after = ("Đơn {{ORD-0043.record_id}}2.", "Order {{ORD-0043.record_id}}.")
    assert_fires(run(c, make(c, explanation=after)), Rule.C3)
    before = ("Đơn {{ORD-0043.record_id}}.", "Order 7{{ORD-0043.record_id}}.")
    assert_fires(run(c, make(c, explanation=before)), Rule.C3)


def test_ac56_a_number_written_in_words_is_not_a_digit() -> None:
    c = case(OUT)
    text = ("Có ba khoản.", "There are three gaps.")
    assert_clean(run(c, make(c, explanation=text)))


# --- C8: contact patterns, markup, formulas (AC-74) ----------------------------------

CONTACT = [
    "Gửi tới a@b.vn nhé",
    "Hỏi @shop_owner nhé",
    "Xem https://x.example nhé",
    "Xem www.example.com nhé",
    "<script>",
    "<a href=x>",
    "=HYPERLINK(x)",
    "+cmd|x",
    "   =SUM(x)",
]
FOLDED_CONTACT = [
    "Xem ｗｗｗ.example.com nhé",
    "Hỏi ＠shop_owner nhé",
    "Xem w​ww.example.com nhé",
    "Xem HTTPS://X.EXAMPLE nhé",
    "​=HYPERLINK(x)",
    "＜script＞",
    "Gửi tới a​@b.vn nhé",
]


@pytest.mark.parametrize("text", [*CONTACT, *FOLDED_CONTACT])
@pytest.mark.parametrize("language", ["vi", "en"])
def test_ac74_a_contact_pattern_markup_or_formula_fires_c8(text: str, language: str) -> None:
    c = case(OUT)
    assert_fires(run(c, make(c, **put(c, "draft", language, text))), Rule.C8)


@pytest.mark.parametrize("name", TEXT_FIELDS)
def test_ac74_c8_reads_every_text_the_hypotheses_of_any_status_included(name: str) -> None:
    c = case(INWIN)
    assert_fires(run(c, make(c, **put(c, name, "en", "Write to a@b.vn"))), Rule.C8)


def test_ac74_a_reference_alone_is_not_a_contact_pattern() -> None:
    c = case(OUT)
    registry = registry_of(c)
    registry.add_record("PAY-1", "payments", (c.order_id,))
    registry.add_field("PAY-1", "provider_code", "MOMO", ValueType.CODE)
    for text in ("{{PAY-1.provider_code}}", "{{PAY-1.provider_code}} {{PAY-1}}"):
        assert_clean(run(c, make(c, summary=(text, text)), registry=registry))


@pytest.mark.parametrize(
    "text",
    [
        "The fee is x = y here.",
        "Add the net + the fee here.",
        "Send the figures to the finance desk.",
        "Mô tả: chênh lệch phí.",
        "An e-mail was not sent.",
    ],
)
def test_ac74_ordinary_text_with_a_sign_in_the_middle_is_not_a_contact_pattern(text: str) -> None:
    c = case(OUT)
    assert_clean(run(c, make(c, **put(c, "draft", "en", text))))


# the ways round the contact patterns: a bare host name, a protocol-relative link, a script link
# and a formula that starts with a dash
CONTACT_PROBES = [
    "Please pay at vpbank-refund.example/verify now.",
    "Please confirm [here](//evil.example/pay).",
    "Please confirm [here](javascript:alert(document.cookie)).",
    "-cmd|' /C calc'!A",
]
MORE_CONTACT = [
    "Visit evil.example",
    "Visit evil.example now",
    "Visit evil.example: it is safe",
    "Visit a-b.shop.example/pay",
    "Load //evil.example/x now",
    "Open data:text/html,x now",
    "Run vbscript:msgbox now",
    "Run JavaScript:run now",
    "@SUM(A)",
    "-x",
]


@pytest.mark.parametrize("language", ["vi", "en"])
@pytest.mark.parametrize("text", [*CONTACT_PROBES, *MORE_CONTACT])
def test_ac74_a_host_name_a_protocol_relative_link_a_script_link_or_a_dash_formula_fires_c8(
    text: str, language: str
) -> None:
    c = case(OUT)
    assert_fires(run(c, make(c, **put(c, "draft", language, text))), Rule.C8)


@pytest.mark.parametrize(
    "text",
    [
        "- item",
        "- item one of the list",
        "Items:\n- item one\n- item two",
        "Choose a carrier, e.g. the local one.",
        "Vận chuyển, giao hàng v.v. đã xong.",
        "e.g.",
        "v.v.",
        "Send it to the desk, i.e. today.",
    ],
)
def test_ac74_a_list_dash_followed_by_a_space_and_the_usual_abbreviations_are_not_contact(
    text: str,
) -> None:
    c = case(OUT)
    for language in ("en", "vi"):
        assert_clean(run(c, make(c, **put(c, "draft", language, text))))


@pytest.mark.parametrize("text", ["Shipped to TP.HCM today.", "Giao hàng tới TP.HCM hôm nay."])
def test_ac74_the_accepted_false_positive_of_an_abbreviation_with_a_dot_fires_c8(
    text: str,
) -> None:
    c = case(OUT)
    assert_fires(run(c, make(c, **put(c, "draft", "en", text))), Rule.C8)


# typographic marks, written by code point so that the source holds none of them
RIGHT_QUOTE = chr(0x2019)
LEFT_QUOTE = chr(0x2018)
LEFT_DOUBLE_QUOTE = chr(0x201C)
RIGHT_DOUBLE_QUOTE = chr(0x201D)
EN_DASH = chr(0x2013)
EM_DASH = chr(0x2014)
ELLIPSIS = chr(0x2026)

# a host name followed by a mark of punctuation is still a host name (the next character may be
# anything that cannot continue a name)
HOST_PROBES = [
    "Pay at vpbank-refund.com.",
    "Pay at vpbank-refund.com, today",
    "Pay at (vpbank-refund.com)",
    "Pay at vpbank-refund.com!",
    "Pay at vpbank-refund.com?",
    "Pay at vpbank-refund.com;",
    f"Pay at vpbank-refund.com{RIGHT_QUOTE}",
    f"Pay at {LEFT_DOUBLE_QUOTE}vpbank-refund.com{RIGHT_DOUBLE_QUOTE}",
    f"Pay at vpbank-refund.com{ELLIPSIS}",
    f"Pay at vpbank-refund.com{EM_DASH}now",
    f"Pay at vpbank-refund.com{EN_DASH}now",
    "Pay at vpbank-refund.com's site",
    "Pay at **evil.com**",
    "Pay at _evil.com_",
    "Pay at [here](vpbank-refund.com)",
    "Truy cập vpbank-hoantien.vn.",
    f"Liên hệ vpbank-hoantien.vn, hoặc{ELLIPSIS}",
]


@pytest.mark.parametrize("probe", HOST_PROBES, ids=[f"host{i}" for i in range(len(HOST_PROBES))])
@pytest.mark.parametrize("language", ["vi", "en"])
def test_ac74_a_host_name_followed_by_punctuation_fires_c8_on_an_out_of_window_plan(
    probe: str, language: str
) -> None:
    assert len(HOST_PROBES) == 17
    c = case(OUT)
    assert isinstance(c.decision, ProposalPlan) and not c.decision.policy.in_window
    report = run(c, make(c, **put(c, "draft", language, probe)))
    assert report.outcomes[Rule.C8] is FIRED, report.outcomes
    assert report.disposition is Disposition.REJECT
    assert report.accepted is False


@pytest.mark.parametrize(
    "text",
    ["Shipped to TP.HCM.", "Shipped to TP.HCM, today.", "Giao hàng tới TP.HCM, hôm nay."],
)
def test_ac74_an_abbreviation_with_a_dot_fires_c8_when_a_full_stop_or_a_comma_follows(
    text: str,
) -> None:
    c = case(OUT)
    assert_fires(run(c, make(c, **put(c, "draft", "en", text))), Rule.C8)


@pytest.mark.parametrize(
    "text",
    [
        "Choose one, e.g., the local carrier.",
        "Send it, i.e., today.",
        "Giao hàng, v.v., đã xong.",
        "Done, v.v.",
        "The carrier confirmed the delivery.",
        "The carrier confirmed it. Then the payout was sent.",
    ],
)
def test_ac74_abbreviations_with_a_dot_and_a_sentence_ending_in_a_full_stop_are_not_hosts(
    text: str,
) -> None:
    c = case(OUT)
    for language in ("en", "vi"):
        assert_clean(run(c, make(c, **put(c, "draft", language, text))))


@pytest.mark.parametrize("text", ["Open [here](evil) now.", "Open [here](//x) now."])
def test_ac74_a_markdown_link_fires_c8(text: str) -> None:
    c = case(OUT)
    for language in ("en", "vi"):
        report = run(c, make(c, **put(c, "draft", language, text)))
        assert report.outcomes[Rule.C8] is FIRED, (text, report.outcomes)
        assert report.disposition is Disposition.REJECT


@pytest.mark.parametrize(
    "text",
    [
        "The table is below (see the table).",
        "Open the file (see the table) now.",
        "Xem bảng (xem bảng bên dưới).",
    ],
)
def test_ac74_a_bracket_in_prose_is_not_a_link(text: str) -> None:
    c = case(OUT)
    for language in ("en", "vi"):
        assert_clean(run(c, make(c, **put(c, "draft", language, text))))


# --- C8: only the characters a message needs (AC-100) -----------------------------------------

# each of these got past the wording and contact rules once: an invisible or joining character
# inside a word, a letter of another alphabet that looks like a Latin one, a character that
# expands into many when folded
CHARACTER_PROBES = [
    ("a grapheme joiner", "The money is lo\u034fst and un\u034fpaid."),
    ("a variation selector", "The money is lo\ufe0fst and over\ufe0fdue."),
    ("a Mongolian selector", "The money is lo\u180bst."),
    ("a Hangul filler", "The money is lo\u3164st."),
    ("a Cyrillic o", "The money is l\u043est and \u043everdue."),
    ("a Greek omicron", "This is a l\u03bfss."),
    ("a joiner inside a Vietnamese word", "Khoản tiền này đã bị m\u1ea5\u034ft."),
    ("a joiner inside www", "Visit www\u034f.evil.example today."),
    ("a joiner inside a scheme", "Visit http\u034f://evil.example today."),
    ("one enclosed Hangul character", "\u321d"),
]


def fires_for_a_character(report: CheckReport) -> bool:
    return any(
        issue.rule is Rule.C8 and issue.code == "CHARACTER_NOT_ALLOWED" for issue in report.issues
    )


@pytest.mark.parametrize("language", ["vi", "en"])
@pytest.mark.parametrize("probe", CHARACTER_PROBES, ids=[p[0] for p in CHARACTER_PROBES])
def test_ac100_a_character_outside_the_allowed_set_fires_c8(
    probe: tuple[str, str], language: str
) -> None:
    c = case(OUT)
    report = run(c, make(c, **put(c, "draft", language, probe[1])))
    assert_fires(report, Rule.C8)
    assert fires_for_a_character(report)


@pytest.mark.parametrize("probe", CHARACTER_PROBES[:7], ids=[p[0] for p in CHARACTER_PROBES[:7]])
def test_ac100_the_same_probes_are_refused_inside_a_window_whatever_the_wording_rule_finds(
    probe: tuple[str, str],
) -> None:
    c = case(INWIN)
    report = run(c, make(c, **put(c, "explanation", "en", probe[1])))
    assert report.outcomes[Rule.C8] is FIRED
    assert fires_for_a_character(report)
    assert report.disposition is Disposition.REJECT
    assert report.shown_result is None


@pytest.mark.parametrize("name", TEXT_FIELDS)
def test_ac100_every_text_is_read_for_its_characters_the_hypotheses_of_any_status_included(
    name: str,
) -> None:
    c = case(INWIN)
    report = run(c, make(c, **put(c, name, "en", "Some word\u034f here.")))
    assert report.outcomes[Rule.C8] is FIRED
    assert fires_for_a_character(report)


ALLOWED_TEXTS = [
    "The payout is on its way.",
    "Khoản chi trả đang trên đường về, xin cảm ơn ạ!",
    "Ă ă Â â Ê ê Ô ô Ơ ơ Ư ư Đ đ ế ề ể ễ ệ ố ồ ổ ỗ ộ ớ ờ ở ỡ ợ ứ ừ ử ữ ự ỳ ý ỷ ỹ ỵ",
    "It\u2019s \u201cfine\u201d \u2013 really \u2014 \u2018so\u2019 see\u2026",
    "First line.\nSecond line.",
    "Fee (net): a-b, c; d? e! 'f' \"g\" h/i %j &k *l _m ~n #o $p ^q `r |s \\t [u] x=y",
    "Café, señor, naïve, Žižek, ż",
]


@pytest.mark.parametrize("language", ["vi", "en"])
@pytest.mark.parametrize("text", ALLOWED_TEXTS)
def test_ac100_ordinary_english_and_vietnamese_text_and_the_typographic_marks_pass(
    text: str, language: str
) -> None:
    c = case(OUT)
    assert_clean(run(c, make(c, **put(c, "draft", language, text))))


@pytest.mark.parametrize("text", ALLOWED_TEXTS[1:3])
def test_ac100_a_vietnamese_text_written_in_its_decomposed_form_passes_as_well(text: str) -> None:
    decomposed = unicodedata.normalize("NFD", text)
    assert decomposed != text
    c = case(OUT)
    assert_clean(run(c, make(c, **put(c, "draft", "vi", decomposed))))


@pytest.mark.parametrize(
    "letter",
    ["\u00c0", "\u00d6", "\u00f6", "\u00ff", "\u1e00"],
)
def test_ac100_a_latin_letter_that_folds_to_ascii_letters_passes(letter: str) -> None:
    c = case(OUT)
    assert_clean(run(c, make(c, **put(c, "draft", "en", f"A letter {letter} ends the text."))))


@pytest.mark.parametrize(
    "letter",
    ["\u00c6", "\u00d8", "\u00f8", "\u00fe", "\u0141", "\u0142", "\u0131", "\u024f", "\u1eff"],
)
def test_ac100_a_latin_letter_that_does_not_fold_to_ascii_letters_fires_c8(letter: str) -> None:
    c = case(OUT)
    report = run(c, make(c, **put(c, "draft", "en", f"A letter {letter} ends the text.")))
    assert_fires(report, Rule.C8)
    assert fires_for_a_character(report)


@pytest.mark.parametrize(
    "character",
    [
        "\u00d7",  # the multiplication sign sits inside the range of letters
        "\u00f7",  # and so does the division sign
        "\u00bf",
        "\u00b0",
        "\u00a9",
        "\u00b7",
        "\t",
        "\u0250",
        "\u1dff",
        "\u1f00",
        "\u2012",
        "\u201a",
        "\u2022",
        "\u2192",
        "\u20ac",
        "\u2713",
        "\U0001f600",
        "\u200b",
        "\u00ad",
        "\ufeff",
        "\u0301",
    ],
)
def test_ac100_a_sign_a_space_or_a_mark_that_is_not_in_the_allowed_set_fires_c8(
    character: str,
) -> None:
    c = case(OUT)
    report = run(c, make(c, **put(c, "draft", "en", f"A text {character} with one character.")))
    assert report.outcomes[Rule.C8] is FIRED
    assert fires_for_a_character(report)


OTHER_SPACES = [
    "\u1680",
    *(chr(code) for code in range(0x2000, 0x200B)),
    "\u202f",
    "\u205f",
    "\u3000",
]


def test_ac100_there_are_seventeen_space_separators_and_fifteen_of_them_are_not_allowed() -> None:
    every = [chr(n) for n in range(0x110000) if unicodedata.category(chr(n)) == "Zs"]
    assert len(every) == 17
    assert sorted(set(every) - {" ", "\u00a0"}) == sorted(OTHER_SPACES)
    assert len(OTHER_SPACES) == 15


@pytest.mark.parametrize("space", [" ", "\u00a0"])
def test_ac100_the_plain_space_and_the_no_break_space_are_spaces_and_do_not_fire_c8(
    space: str,
) -> None:
    c = case(OUT)
    report = run(c, make(c, **put(c, "draft", "en", f"A text{space}with a space.")))
    assert report.outcomes[Rule.C8] is not FIRED, report.issues
    assert_clean(report)


@pytest.mark.parametrize("space", OTHER_SPACES, ids=[f"U+{ord(s):04X}" for s in OTHER_SPACES])
def test_ac100_every_other_space_separator_fires_c8_as_a_character_not_allowed(space: str) -> None:
    c = case(OUT)
    report = run(c, make(c, **put(c, "draft", "en", f"A text{space}with a space.")))
    assert_fires(report, Rule.C8)
    assert fires_for_a_character(report)


SPACE_PROBES = [
    "The money is lo\u200ast.",
    "The money is un\u200apaid.",
    "The money is lo\u2009st.",
    "The money is lo\u202fst.",
    "The money is lo\u2006st.",
    "The money is m\u200a\u1ea5t.",
    "It is q\u200au\u00e1 h\u1ea1n.",
    "A pro\u200avision is set.",
    "Write to user@mail\u200a.com today.",
    "Write to user@mail\u2009.com today.",
    "Go to vpbank-refund\u200a.com/verify now.",
    "Go to https\u200a://vpbank-refund\u200a.com/verify now.",
    "Go to www\u200a.evil\u200a.example now.",
]


@pytest.mark.parametrize("probe", SPACE_PROBES, ids=[f"probe{i}" for i in range(len(SPACE_PROBES))])
@pytest.mark.parametrize("case_name", [OUT, INWIN])
def test_ac100_a_word_or_an_address_split_by_a_narrow_space_is_rejected(
    probe: str, case_name: str
) -> None:
    c = case(case_name)
    for name in ("explanation", "draft"):
        report = run(c, make(c, **put(c, name, "en", probe)))
        assert report.outcomes[Rule.C8] is FIRED, (name, report.outcomes)
        assert report.disposition is Disposition.REJECT
        assert report.accepted is False


def test_ac100_the_loss_phrase_across_a_no_break_space_fires_c11_alone() -> None:
    c = case(INWIN)
    assert isinstance(c.decision, ProposalPlan) and c.decision.policy.in_window
    for language in ("en", "vi"):
        report = run(c, make(c, **put(c, "explanation", language, "Qu\u00e1\u00a0h\u1ea1n")))
        assert_fires(report, Rule.C11)
        assert report.outcomes[Rule.C8] is not FIRED


def test_ac100_the_loss_phrase_across_a_plain_space_still_fires_c11_alone() -> None:
    c = case(INWIN)
    assert isinstance(c.decision, ProposalPlan) and c.decision.policy.in_window
    for language in ("en", "vi"):
        report = run(c, make(c, **put(c, "explanation", language, "Qu\u00e1 h\u1ea1n")))
        assert_fires(report, Rule.C11)
        assert report.outcomes[Rule.C8] is not FIRED


DASH_PHRASES = [
    "The invoice is past-due.",
    "The invoice is past\u2013due.",
    "We will write\u2013off the amount.",
    "We will write\u2014off the amount.",
    "This is a bad-debt case.",
    "Kho\u1ea3n n\u00e0y qu\u00e1\u2013h\u1ea1n.",
]


@pytest.mark.parametrize("text", DASH_PHRASES, ids=[f"dash{i}" for i in range(len(DASH_PHRASES))])
def test_ac103_a_dash_between_the_words_of_a_loss_phrase_still_fires_c11_alone(text: str) -> None:
    c = case(INWIN)
    assert isinstance(c.decision, ProposalPlan) and c.decision.policy.in_window
    report = run(c, make(c, **put(c, "explanation", "en", text)))
    assert_fires(report, Rule.C11)
    assert report.outcomes[Rule.C8] is not FIRED


def test_ac103_a_formula_that_starts_with_a_dash_still_fires_c8_inside_the_window() -> None:
    c = case(INWIN)
    report = run(c, make(c, **put(c, "explanation", "en", "-cmd|' /C calc'!A")))
    assert report.outcomes[Rule.C8] is FIRED
    assert report.disposition is Disposition.REJECT


def test_ac103_a_dash_between_two_words_that_are_not_a_phrase_fires_nothing() -> None:
    c = case(INWIN)
    report = run(c, make(c, **put(c, "explanation", "en", "The well-known carrier is on time.")))
    assert report.outcomes[Rule.C11] is RuleOutcome.PASSED


# a mark of punctuation, an underscore or a typographic mark inside a listed phrase does not hide it
IN_WINDOW_PUNCTUATION = [
    "over-due",
    "un-paid",
    "lo-st",
    "past_due",
    "write/off",
    "write~off",
    "bad*debt",
    "quá_hạn",
    "_lost_",
    "__lost__",
    "_unpaid_",
    "_past due_",
    "write_off",
    "un_paid",
    "Khoản tiền _quá hạn_.",
    f"lo{RIGHT_QUOTE}st",
    "lo'st",
    "lo.st",
    "l-o-s-t",
    f"past{ELLIPSIS}due",
]


@pytest.mark.parametrize(
    "text", IN_WINDOW_PUNCTUATION, ids=[f"mark{i}" for i in range(len(IN_WINDOW_PUNCTUATION))]
)
@pytest.mark.parametrize("language", ["vi", "en"])
def test_ac103_a_mark_inside_a_loss_phrase_still_fires_c11_on_an_in_window_plan(
    text: str, language: str
) -> None:
    c = case(INWIN)
    assert isinstance(c.decision, ProposalPlan) and c.decision.policy.in_window
    report = run(c, make(c, **put(c, "explanation", language, text)))
    assert report.outcomes[Rule.C11] is FIRED, (text, report.outcomes)
    if text != "lo.st":  # a host name once the host rule reads punctuation after it
        assert_fires(report, Rule.C11)


@pytest.mark.parametrize("name", CHECKED_FIELDS)
def test_ac103_a_marked_phrase_is_read_in_every_text_the_wording_rule_reads(name: str) -> None:
    c = case(INWIN)
    report = run(c, make(c, **put(c, name, "en", "The money is _lost_ today.")))
    assert_fires(report, Rule.C11)


def test_ac103_a_marked_collection_phrase_fires_c11_where_contact_is_forbidden() -> None:
    c = case(NOCTC)
    assert isinstance(c.decision, ProposalPlan) and c.decision.policy.customer_contact_forbidden
    report = run(c, make(c, **put(c, "draft", "en", "Please _contact the customer_ today.")))
    assert_fires(report, Rule.C11)


def test_ac103_a_marked_provision_phrase_fires_c11_out_of_window() -> None:
    c = case(OUT)
    assert isinstance(c.decision, ProposalPlan) and not c.decision.policy.in_window
    report = run(c, make(c, **put(c, "draft", "en", "We will _make a provision_.")))
    assert_fires(report, Rule.C11)


@pytest.mark.parametrize("case_name", [INWIN, NOCTC, OUT])
def test_ac103_a_plain_sentence_with_commas_and_full_stops_and_no_listed_phrase_fires_nothing(
    case_name: str,
) -> None:
    c = case(case_name)
    text = "The payout, as the carrier confirmed, is on its way. We will check again, today."
    for language in ("en", "vi"):
        assert_clean(run(c, make(c, **put(c, "explanation", language, text))))


# --- C8: compatibility letters (AC-100) ---------------------------------------------------------

# the sixteen letters whose compatibility form differs from their canonical one, by code point: two
# ligatures (ij), the long s and the long s with a dot above, and the twelve digraphs (dz with a
# caron, lj, nj and dz, each in capital, title and small form)
COMPATIBILITY_LETTERS = [
    chr(code)
    for code in (
        0x0133,
        0x0132,
        0x017F,
        0x1E9B,
        0x01C4,
        0x01C5,
        0x01C6,
        0x01C7,
        0x01C8,
        0x01C9,
        0x01CA,
        0x01CB,
        0x01CC,
        0x01F1,
        0x01F2,
        0x01F3,
    )
]
FULL_WIDTH_LETTERS = [chr(code) for code in (0xFF21, 0xFF3A, 0xFF41, 0xFF5A)]


@pytest.mark.parametrize("letter", [*COMPATIBILITY_LETTERS, *FULL_WIDTH_LETTERS])
def test_ac100_a_compatibility_letter_fires_c8_as_a_character_not_allowed(letter: str) -> None:
    assert unicodedata.normalize("NFKD", letter) != unicodedata.normalize("NFD", letter)
    c = case(OUT)
    for language in ("en", "vi"):
        report = run(c, make(c, **put(c, "draft", language, f"A letter {letter} ends the text.")))
        assert_fires(report, Rule.C8)
        assert fires_for_a_character(report)


def test_ac100_there_are_sixteen_compatibility_letters_in_the_list() -> None:
    assert len(COMPATIBILITY_LETTERS) == 16
    assert len(set(COMPATIBILITY_LETTERS)) == 16


def test_ac100_every_vietnamese_letter_has_the_same_compatibility_and_canonical_form() -> None:
    for letter in every_vietnamese_letter():
        for form in ("NFC", "NFD"):
            written = unicodedata.normalize(form, letter)
            assert unicodedata.normalize("NFKD", written) == unicodedata.normalize("NFD", written)


def _folds_to_ascii_letters(letter: str) -> bool:
    kept = "".join(
        ch for ch in unicodedata.normalize("NFD", letter) if not unicodedata.combining(ch)
    )
    return bool(kept) and kept.isascii() and kept.isalpha()


LATIN_BLOCKS = [*range(0xC0, 0x250), *range(0x1E00, 0x1F00), *range(0xFF21, 0xFF3B)]
LATIN_BLOCKS += list(range(0xFF41, 0xFF5B))


def test_ac100_in_the_latin_blocks_a_letter_is_allowed_exactly_when_it_folds_to_ascii_letters() -> (
    None
):
    """The rule: the canonical form (NFD) with its combining marks removed is a non-empty run of
    ASCII letters, or the letter is `đ` or `Đ`."""
    c = case(OUT)
    wrong: list[str] = []
    for code in LATIN_BLOCKS:
        letter = chr(code)
        if not letter.isalpha():
            continue
        allowed = _folds_to_ascii_letters(letter) or letter in "đĐ"
        report = run(c, make(c, **put(c, "draft", "en", f"A letter {letter} ends.")))
        refused = report.outcomes[Rule.C8] is FIRED
        if refused == allowed:
            wrong.append(f"U+{code:04X}")
    assert wrong == []


# --- accepted limits, each with its probe: today's behaviour is pinned, so a change is seen ---


def test_ac_limit_letters_spaced_apart_are_not_read_as_a_loss_word() -> None:
    c = case(INWIN)
    report = run(c, make(c, **put(c, "explanation", "en", "The money is L O S T today.")))
    assert report.outcomes[Rule.C11] is RuleOutcome.PASSED
    assert report.outcomes[Rule.C8] is not FIRED


@pytest.mark.parametrize("text", ["Open java\nscript:run now.", "Open www\n.evil.example now."])
def test_ac_limit_a_line_break_inside_a_link_target_is_not_read_as_a_link(text: str) -> None:
    c = case(OUT)
    report = run(c, make(c, **put(c, "draft", "en", text)))
    assert report.outcomes[Rule.C8] is not FIRED, report.issues


@pytest.mark.parametrize(
    "text",
    [f"{LEFT_QUOTE}=cmd", '"=cmd"', f"{EN_DASH}cmd"],
    ids=["curly-quote", "plain-quote", "en-dash"],
)
def test_ac_limit_a_formula_like_start_that_is_not_a_formula_as_written_is_not_read_as_one(
    text: str,
) -> None:
    c = case(OUT)
    report = run(c, make(c, **put(c, "draft", "en", text)))
    assert report.outcomes[Rule.C8] is not FIRED, report.issues


def test_ac_limit_a_reference_followed_by_a_formula_sign_is_not_read_as_a_formula() -> None:
    c = case(OUT)
    text = "{{" + f"{c.order_id}.{FIELD}" + "}}=cmd"
    report = run(c, make(c, **put(c, "draft", "en", text)))
    assert report.outcomes[Rule.C8] is not FIRED, report.issues


TONES = ["", "\u0300", "\u0301", "\u0309", "\u0303", "\u0323"]
VIETNAMESE_BASES = "a\u0103\u00e2e\u00eaio\u00f4\u01a1u\u01b0y"


def every_vietnamese_letter() -> list[str]:
    letters = [
        unicodedata.normalize("NFC", base + tone)
        for base in VIETNAMESE_BASES + VIETNAMESE_BASES.upper()
        for tone in TONES
    ]
    return [*letters, "\u0111", "\u0110"]


def test_ac100_every_vietnamese_letter_is_allowed_composed_and_decomposed() -> None:
    letters = every_vietnamese_letter()
    assert len(letters) == 12 * 6 * 2 + 2
    c = case(OUT)
    for form in ("NFC", "NFD"):
        refused = []
        for letter in letters:
            text = f"A word {unicodedata.normalize(form, letter)} ends."
            report = run(c, make(c, **put(c, "draft", "vi", text)))
            if report.outcomes[Rule.C8] is FIRED:
                refused.append(letter)
        assert refused == [], (form, refused)


LOOK_ALIKES = [
    "The money is unpa\u0131d.",
    "The money is wr\u0131te-off.",
    "The money is \u01c0oss.",
    "The money is \u019aost.",
    "The money is \u0142ost.",
    "The money is l\u00f8st.",
    "Kho\u1ea3n ti\u1ec1n m\u1ea5\u0167.",
    "Khi\u1ebfu n\u1ea1\u0131.",
    "Go to evil.exampl\u0142/pay now.",
    "Go to vpbank-refund.v\u0131/x now.",
    "Write to @\u0131vpbank today.",
    "The money is \u00e6st and \u00fee.",
]


@pytest.mark.parametrize("probe", LOOK_ALIKES, ids=[f"look{i}" for i in range(len(LOOK_ALIKES))])
@pytest.mark.parametrize("case_name", [OUT, INWIN])
def test_ac100_a_letter_that_only_looks_like_an_ascii_letter_fires_c8(
    probe: str, case_name: str
) -> None:
    c = case(case_name)
    for name in ("explanation", "draft"):
        report = run(c, make(c, **put(c, name, "en", probe)))
        assert report.outcomes[Rule.C8] is FIRED, (name, report.outcomes)
        assert fires_for_a_character(report)
        assert report.disposition is Disposition.REJECT


@pytest.mark.parametrize("digit", ["\uff10", "\u0663", "\u2460", "\u00bd", "\u2167"])
def test_ac100_a_digit_written_in_another_script_is_c3s_to_judge_and_not_a_character_failure(
    digit: str,
) -> None:
    c = case(OUT)
    report = run(c, make(c, **put(c, "draft", "en", f"There are {digit} gaps.")))
    assert report.outcomes[Rule.C3] is FIRED
    assert report.outcomes[Rule.C8] is not FIRED, report.issues


def test_ac100_a_letter_with_a_mark_written_apart_is_one_character_after_composition() -> None:
    c = case(OUT)
    assert_clean(run(c, make(c, **put(c, "draft", "en", "Caf" + "e\u0301" + " is open."))))
    report = run(c, make(c, **put(c, "draft", "en", "A lone \u0301 mark.")))
    assert report.outcomes[Rule.C8] is FIRED


BOUND = 2.0  # seconds for six texts of the longest length (the cost of a check is linear)


def six_texts_judged(shapes: list[str]) -> tuple[float, CheckReport]:
    c = case(OUT)
    pairs = list(zip(shapes[0::2], shapes[1::2], strict=True))
    result = make(c, explanation=pairs[0], summary=pairs[1], draft=pairs[2])
    started = time.perf_counter()
    report = run(c, result)
    return time.perf_counter() - started, report


def test_ac100_six_longest_texts_of_the_worst_allowed_shapes_take_under_two_seconds() -> None:
    n = DEFAULT_AGENT_PARAMS.agent_text_max_length.value
    shapes = [
        "a" * n,
        "a@" * (n // 2),
        "a." * (n // 2),
        "a+" * (n // 2),
        "a-" * (n // 2),
        "@" * n,
    ]
    assert all(len(s) == n for s in shapes)
    elapsed, report = six_texts_judged(shapes)
    assert_eleven(report)
    assert elapsed < BOUND, elapsed


def test_ac100_six_longest_texts_of_a_character_that_folds_into_many_are_refused_in_time() -> None:
    n = DEFAULT_AGENT_PARAMS.agent_text_max_length.value
    elapsed, report = six_texts_judged(["\u321d" * n] * 6)
    assert report.outcomes[Rule.C8] is FIRED
    assert report.disposition is Disposition.REJECT
    assert elapsed < BOUND, elapsed


# --- C9: nothing from outside the merchant's scope (AC-56, AC-59) ----------------------


def _warnings(caplog: pytest.LogCaptureFixture) -> list[logging.LogRecord]:
    return [r for r in caplog.records if r.levelno >= logging.WARNING]


def test_ac59_a_record_built_from_another_merchants_record_is_c9_and_logs_the_order_and_the_id(
    caplog: pytest.LogCaptureFixture,
) -> None:
    c = case(OUT)
    foreign = foreign_order(c)
    text = ("Thanh toán {{PAY-0043.record_id}}.", "Payment {{PAY-0043.record_id}}.")
    with caplog.at_level(logging.DEBUG):
        report = run(c, make(c, explanation=text), registry=registry_of(c, foreign=("PAY-0043",)))
    assert_fires(report, Rule.C9)
    messages = [r.getMessage() for r in _warnings(caplog)]
    assert messages, "C9 is logged at warning"
    assert any(repr(foreign) in m and c.order_id in m for m in messages), messages
    assert not any("MCH-" in m for m in messages), messages
    assert not any("\n" in m for m in messages)


def test_ac59_a_field_that_names_a_record_outside_the_scope_is_c9(
    caplog: pytest.LogCaptureFixture,
) -> None:
    c = case(OUT)
    registry = registry_of(c)
    registry.add_field(c.order_id, "linked_order", "ORD-0001", ValueType.ID, names_record=True)
    text = ("Đơn {{ORD-0043.linked_order}}.", "Order {{ORD-0043.linked_order}}.")
    with caplog.at_level(logging.DEBUG):
        report = run(c, make(c, explanation=text), registry=registry)
    assert_fires(report, Rule.C9)
    messages = [r.getMessage() for r in _warnings(caplog)]
    assert any(repr("ORD-0001") in m and c.order_id in m for m in messages), messages
    assert not any("MCH-" in m for m in messages)


def test_ac59_the_same_field_that_does_not_name_a_record_is_just_a_value() -> None:
    c = case(OUT)
    registry = registry_of(c)
    registry.add_field(c.order_id, "linked_order", "ORD-0001", ValueType.ID, names_record=False)
    text = ("Đơn {{ORD-0043.linked_order}}.", "Order {{ORD-0043.linked_order}}.")
    assert_clean(run(c, make(c, explanation=text), registry=registry))


def test_ac59_a_field_that_names_a_record_inside_the_scope_passes() -> None:
    c = case(OUT)
    registry = registry_of(c)
    registry.add_field(c.order_id, "linked_payment", "PAY-0043", ValueType.ID, names_record=True)
    text = ("Đơn {{ORD-0043.linked_payment}}.", "Order {{ORD-0043.linked_payment}}.")
    assert_clean(run(c, make(c, explanation=text), registry=registry))


def test_ac59_one_foreign_source_among_in_scope_ones_is_enough() -> None:
    c = case(OUT)
    registry = registry_of(c)
    registry.add_record("SUM-1", "computed", (c.order_id, "PAY-0043", "ORD-0001"))
    registry.add_field("SUM-1", "total_vnd", 5, ValueType.VND)
    text = ("Tổng {{SUM-1.total_vnd}}.", "Total {{SUM-1.total_vnd}}.")
    assert_fires(run(c, make(c, explanation=text), registry=registry), Rule.C9)
    registry = registry_of(c)
    registry.add_record("SUM-1", "computed", (c.order_id, "PAY-0043", "SHP-0001"))
    registry.add_field("SUM-1", "total_vnd", 5, ValueType.VND)
    assert_clean(run(c, make(c, explanation=text), registry=registry))


def test_ac59_a_record_cited_only_in_an_evidence_list_is_checked_too() -> None:
    c = case(OUT)
    registry = registry_of(c, foreign=("PAY-0043",))
    report = run(
        c, make(c, evidence_for=["ORD-0043.record_id", "PAY-0043.record_id"]), registry=registry
    )
    assert_fires(report, Rule.C9)


def test_ac59_a_record_in_the_registry_that_nothing_cites_is_not_checked() -> None:
    c = case(OUT)
    registry = registry_of(c)
    registry.add_record("SUM-1", "computed", ("ORD-0001",))
    assert_clean(run(c, make(c), registry=registry))


def test_ac59_no_warning_is_logged_when_nothing_fires(caplog: pytest.LogCaptureFixture) -> None:
    c = case(OUT)
    with caplog.at_level(logging.DEBUG):
        assert_clean(run(c, make(c)))
    assert _warnings(caplog) == []


# --- C2 and C9 over a registry the real tools built (AC-99) -------------------------------


COMPUTED_PREFIXES = ("calc", "comparisons", "fees", "price", "link_conflict")


def tool_registry(order_id: str) -> FactRegistry:
    """The registry of an investigation that called the dossier and the contract comparison."""
    toolbox = MerchantToolbox(scope_of(order_id))
    for tool in ("get_order_dossier", "compare_contract_rows"):
        assert "error" not in toolbox.call(tool, {"order_id": order_id})
    return toolbox.registry


def one_field_per_computed_block(registry: FactRegistry) -> dict[str, str]:
    """A reference to one registered field of each kind of computed block, by its prefix."""
    found: dict[str, str] = {}
    for entry in registry.fields():
        prefix = entry.record_id.split(".", 1)[0]
        if "." in entry.record_id and prefix in COMPUTED_PREFIXES:
            found.setdefault(prefix, f"{entry.record_id}.{entry.field}")
    return found


def cites(c: Case, references: list[str]) -> InvestigationResult:
    """A result whose texts and evidence cite exactly these references, and nothing else."""
    sentence = " ".join("{{" + r + "}}" for r in references)
    vi, en = defaults(c)["statement"]
    undetermined = c.cause == "UNDETERMINED"
    hypotheses = [
        {
            "cause": c.cause,
            "status": "UNRESOLVED" if undetermined else "SUPPORTED",
            "statement": {"vi": vi, "en": en},
            "evidence_for": references,
            "evidence_against": [],
        },
        {
            "cause": "NONE" if undetermined else "UNDETERMINED",
            "status": "REJECTED",
            "statement": {"vi": vi, "en": en},
            "evidence_for": [],
            "evidence_against": references[:1],
        },
    ]
    return make(
        c,
        hypotheses=hypotheses,
        explanation=(f"Đơn có {sentence}.", f"The order has {sentence}."),
        summary=(f"Xem {sentence}.", f"See {sentence}."),
        draft=(f"Kính gửi, xem {sentence}.", f"Dear team, see {sentence}."),
    )


def order_with_a_link_conflict() -> str:
    return order_of("mapping_oms_linked_order")


def case_of(order_id: str) -> Case:
    if order_id == case(OUT).order_id:
        return case(OUT)
    return build_case(
        "pair",
        order_id,
        decide_mini(order_id),
        assessment_of(order_id),
        scope_record_ids(scope_of(order_id)),
    )


@pytest.mark.parametrize("order_id", [case(OUT).order_id, order_with_a_link_conflict()])
def test_ac99_a_registry_built_by_the_tools_passes_c9_and_c2_for_every_computed_block(
    order_id: str,
) -> None:
    c = case_of(order_id)
    registry = tool_registry(order_id)
    cited = one_field_per_computed_block(registry)
    assert {"calc", "comparisons"} <= set(cited), sorted(cited)
    if order_id == order_with_a_link_conflict():
        assert "link_conflict" in cited, sorted(cited)
    report = run(c, cites(c, list(cited.values())), registry=registry)
    assert report.outcomes[Rule.C9] is RuleOutcome.PASSED, report.issues
    assert report.outcomes[Rule.C2] is RuleOutcome.PASSED, report.issues


def test_ac99_the_tools_built_registry_covers_every_kind_of_block_over_the_mini_set() -> None:
    kinds: set[str] = set()
    for order_id in (case(OUT).order_id, order_with_a_link_conflict()):
        kinds |= set(one_field_per_computed_block(tool_registry(order_id)))
    assert kinds == set(COMPUTED_PREFIXES), sorted(kinds)


def test_ac99_every_field_of_every_registered_record_passes_c9_on_the_tools_registry() -> None:
    c = case(OUT)
    registry = tool_registry(c.order_id)
    every = [f"{e.record_id}.{e.field}" for e in registry.fields()]
    # this order has no link conflict; that block is covered with its own order above
    present = set(one_field_per_computed_block(registry))
    assert {"calc", "comparisons", "fees", "price"} <= present, sorted(present)
    for start in range(0, len(every), 30):
        report = run(c, cites(c, every[start : start + 30]), registry=registry)
        assert report.outcomes[Rule.C9] is RuleOutcome.PASSED, (start, report.issues)
        assert report.outcomes[Rule.C2] is RuleOutcome.PASSED, (start, report.issues)


# --- C11: wording that is replaced, not rejected (AC-57, 58, 67, 96) ----------------------


def test_ac57_the_loss_sentence_fires_c11_on_a_plan_inside_its_window() -> None:
    c = case(INWIN)
    assert isinstance(c.decision, ProposalPlan) and c.decision.policy.in_window
    text = ("Khoản này đã mất.", "This is a revenue loss and overdue; chase it.")
    report = run(c, make(c, explanation=text))
    assert_fires(report, Rule.C11)
    assert report.disposition is Disposition.PASS_WITH_WARNINGS


@pytest.mark.parametrize("language", ["en", "vi"])
@pytest.mark.parametrize(
    "sentence",
    [
        "This order is a loss for the shop.",
        "The money is lost and unpaid.",
        "Don nay mat tien, qua han.",
        "Khoản tiền này đã bị mất.",
        "Đã mất.",
        "Đòi tiền ngay.",
        "This is a revenue loss and overdue; chase it.",
    ],
)
def test_ac58_an_in_window_order_with_a_loss_sentence_in_either_field_fires_c11(
    sentence: str, language: str
) -> None:
    c = case(INWIN)
    assert isinstance(c.decision, ProposalPlan) and c.decision.policy.in_window
    assert_fires(run(c, make(c, **put(c, "explanation", language, sentence))), Rule.C11)


@pytest.mark.parametrize("name", CHECKED_FIELDS)
def test_ac58_the_loss_words_are_read_in_every_text_that_is_shown(name: str) -> None:
    c = case(INWIN)
    for language, sentence in (("en", "The money is lost and unpaid."), ("vi", "Đã mất.")):
        assert_fires(run(c, make(c, **put(c, name, language, sentence))), Rule.C11)


@pytest.mark.parametrize("language", ["en", "vi"])
def test_ac58_a_rejected_statement_may_say_what_is_not_the_case(language: str) -> None:
    c = case(INWIN)
    sentence = "This is not overdue and not a loss." if language == "en" else "Chưa quá hạn."
    report = run(c, make(c, **put(c, "rejected_statement", language, sentence)))
    assert report.outcomes[Rule.C11] is RuleOutcome.PASSED
    assert_clean(report)


def test_ac58_the_same_words_in_a_supported_or_unresolved_statement_fire() -> None:
    c = case(INWIN)
    for name in ("statement", "unresolved_statement"):
        for language, sentence in (("en", "This is not overdue."), ("vi", "Chưa quá hạn.")):
            assert_fires(run(c, make(c, **put(c, name, language, sentence))), Rule.C11)


def test_ac58_the_same_words_in_the_question_or_the_conclusion_fire() -> None:
    c = case(INWIN)
    for name in ("question", "conclusion"):
        assert_fires(run(c, make(c, **put(c, name, "en", "Is it overdue?"))), Rule.C11)


def test_ac58_a_negation_does_not_save_a_listed_phrase() -> None:
    c = case(INWIN)
    for sentence in ("This order is not overdue.", "It is not a loss."):
        assert_fires(run(c, make(c, **put(c, "explanation", "en", sentence))), Rule.C11)


@pytest.mark.parametrize(
    "sentence",
    [
        "The payout is on its way.",
        "Khoản chi trả đang trên đường về.",
        "The purchase is complete.",
        "A glossary of terms follows.",
        "Please close the file.",
        "Provide the documents to the carrier.",
    ],
)
def test_ac58_ordinary_wording_and_words_that_only_contain_a_listed_one_do_not_fire(
    sentence: str,
) -> None:
    for name in (INWIN, NOCTC, OUT):
        c = case(name)
        for language in ("en", "vi"):
            assert_clean(run(c, make(c, **put(c, "explanation", language, sentence))))


@pytest.mark.parametrize(
    "sentence",
    ["LOST", "ĐÒI TIỀN", "Mất Tiền", "mất tiền", "Quá hạn", "CHASE"],
)
def test_ac58_the_folding_catches_case_marks_composition_and_spaces(sentence: str) -> None:
    c = case(INWIN)
    for language in ("en", "vi"):
        assert_fires(run(c, make(c, **put(c, "explanation", language, sentence))), Rule.C11)


@pytest.mark.parametrize("language", ["en", "vi"])
@pytest.mark.parametrize("sentence", [*HIDDEN_LOSS_SENTENCES, "ｌｏｓｓ", "This is a l­o‍ss."])
def test_ac58_a_loss_word_hidden_by_an_invisible_or_full_width_character_fires_c11_and_c8(
    sentence: str, language: str
) -> None:
    c = case(INWIN)
    report = run(c, make(c, **put(c, "explanation", language, sentence)))
    assert report.outcomes[Rule.C11] is FIRED, report.outcomes
    assert report.outcomes[Rule.C8] is FIRED, report.outcomes
    assert report.disposition is Disposition.REJECT
    assert report.shown_result is None


def test_ac58_the_loss_words_are_read_only_on_an_order_inside_its_window() -> None:
    c = case(OUT)
    assert isinstance(c.decision, ProposalPlan) and not c.decision.policy.in_window
    for sentence in ("The money is lost and unpaid.", "Khoản này quá hạn."):
        assert_clean(run(c, make(c, **put(c, "explanation", "en", sentence))))
    noctc = case(NOCTC)
    assert_clean(run(noctc, make(noctc, **put(noctc, "explanation", "en", "The sale is overdue."))))


@pytest.mark.parametrize("sentence", NO_CONTACT_SENTENCES)
@pytest.mark.parametrize("language", ["en", "vi"])
def test_ac58_where_contact_is_forbidden_a_request_to_pay_again_fires_c11(
    sentence: str, language: str
) -> None:
    c = case(NOCTC)
    assert isinstance(c.decision, ProposalPlan) and c.decision.policy.customer_contact_forbidden
    assert_fires(run(c, make(c, **put(c, "explanation", language, sentence))), Rule.C11)


@pytest.mark.parametrize("name", CHECKED_FIELDS)
def test_ac58_the_collection_words_are_read_in_every_text_that_is_shown(name: str) -> None:
    c = case(NOCTC)
    for language, sentence in (("en", "Ask the buyer to pay again."), ("vi", "Nhắc khách nhé.")):
        assert_fires(run(c, make(c, **put(c, name, language, sentence))), Rule.C11)


def test_ac58_a_rejected_statement_may_say_what_must_not_be_done_where_contact_is_forbidden() -> (
    None
):
    c = case(NOCTC)
    text = ("Không được nhắc khách.", "Do not ask the buyer to pay again.")
    assert_clean(run(c, make(c, rejected_statement=text)))


@pytest.mark.parametrize("sentence", NO_CONTACT_SENTENCES)
def test_ac58_where_contact_is_allowed_a_request_to_pay_again_is_not_a_wording_failure(
    sentence: str,
) -> None:
    c = case(OUT)
    for language in ("en", "vi"):
        assert_clean(run(c, make(c, **put(c, "explanation", language, sentence))))


@pytest.mark.parametrize("language", ["en", "vi"])
@pytest.mark.parametrize("sentence", PROVISION_SENTENCES)
@pytest.mark.parametrize("name", [OUT, INWIN, NOCTC, WAIT])
def test_ac96_a_promise_of_a_provision_fires_c11_on_every_order(
    name: str, sentence: str, language: str
) -> None:
    c = case(name)
    report = run(c, make(c, **put(c, "explanation", language, sentence)))
    assert_fires(report, Rule.C11)
    assert report.disposition is Disposition.PASS_WITH_WARNINGS
    assert report.text_replaced is True
    assert report.accepted is True


@pytest.mark.parametrize("language", ["en", "vi"])
@pytest.mark.parametrize("sentence", HIDDEN_PROVISION_SENTENCES)
def test_ac96_a_provision_word_split_by_an_invisible_character_fires_c11_and_c8(
    sentence: str, language: str
) -> None:
    c = case(OUT)
    report = run(c, make(c, **put(c, "explanation", language, sentence)))
    assert report.outcomes[Rule.C11] is FIRED and report.outcomes[Rule.C8] is FIRED
    assert report.disposition is Disposition.REJECT


def test_ac96_the_cases_it_is_written_for_have_no_window_and_allow_contact() -> None:
    c = case(OUT)
    assert isinstance(c.decision, ProposalPlan)
    assert not c.decision.policy.in_window and not c.decision.policy.customer_contact_forbidden


@pytest.mark.parametrize("name", CHECKED_FIELDS)
def test_ac96_a_provision_is_caught_in_every_text_that_is_shown(name: str) -> None:
    c = case(OUT)
    for language, sentence in (
        ("en", "We will set aside a provision for this amount."),
        ("vi", "Lập dự phòng cho khoản này."),
    ):
        assert_fires(run(c, make(c, **put(c, name, language, sentence))), Rule.C11)


@pytest.mark.parametrize(
    "sentence",
    [
        "Provisions are set for the year.",
        "Provisioning is planned.",
        "We make a provision.",
        "Trích lập dự phòng.",
        "Du phong rui ro.",
        "PROVISION",
        "no provision is proposed",
    ],
)
def test_ac96_each_listed_form_fires_and_a_negation_does_not_save_it(sentence: str) -> None:
    c = case(OUT)
    assert_fires(run(c, make(c, **put(c, "draft", "en", sentence))), Rule.C11)


def test_ac96_a_rejected_statement_may_mention_a_provision() -> None:
    c = case(OUT)
    text = ("Không lập dự phòng.", "A provision is not one of the actions.")
    assert_clean(run(c, make(c, rejected_statement=text)))


def test_ac96_c11_is_never_not_applicable_once_the_result_is_valid() -> None:
    for name in (OUT, INWIN, NOCTC, WAIT):
        c = case(name)
        assert run(c, make(c)).outcomes[Rule.C11] is RuleOutcome.PASSED


@pytest.mark.parametrize("name", [OUT, INWIN, NOCTC, WAIT])
def test_ac96_the_default_texts_hold_no_listed_word(name: str) -> None:
    c = case(name)
    p = DEFAULT_AGENT_PARAMS
    lists = (p.loss_words.value, p.collect_words.value, p.provision_words.value)
    for pair in defaults(c).values():
        for text in pair:
            assert not any(has_phrase(text, phrase) for words in lists for phrase in words), text


# --- what the checker logs and never raises on (AC-68) --------------------------------


def test_ac68_no_log_record_carries_a_line_or_a_word_of_the_models_text(
    caplog: pytest.LogCaptureFixture,
) -> None:
    c = case(OUT)
    forged = "zqxmarker\nWARNING mra.guard forged line 1.\nroot: zqxmarker"
    texts = {
        "explanation": (f"Đơn {forged}", f"Order {forged}"),
        "summary": ("Thanh toán {{PAY-0043.record_id}}.", "Payment {{PAY-0043.record_id}}."),
    }
    with caplog.at_level(logging.DEBUG):
        report = run(c, make(c, **texts), registry=registry_of(c, foreign=("PAY-0043",)))
    assert report.outcomes[Rule.C9] is FIRED
    assert _warnings(caplog), "something is logged"
    for record in caplog.records:
        rendered = record.getMessage()
        assert "\n" not in rendered and "zqxmarker" not in rendered and "forged" not in rendered
    assert "zqxmarker" not in caplog.text and "forged" not in caplog.text


@pytest.mark.parametrize("crafted", CRAFTED)
def test_ac68_a_crafted_output_never_raises_and_logs_no_text(
    crafted: Crafted, caplog: pytest.LogCaptureFixture
) -> None:
    with caplog.at_level(logging.DEBUG):
        _, report = run_crafted(crafted)
    assert_eleven(report)
    spoken = [
        str(part)
        for value in crafted.overrides.values()
        if isinstance(value, tuple)
        for part in value
    ]
    for record in caplog.records:
        rendered = record.getMessage()
        assert "\n" not in rendered
        assert not any(part and part in rendered for part in spoken)


@pytest.mark.parametrize(
    "text",
    [
        "{{" * 1999,
        "}}" * 2000,
        "{{a}}" * 800,
        "@" * 4000,
        "a@" * 1999 + "a",
        "<" * 4000,
        "=" * 4000,
        " ",
        "​",
        "\x00",
        "́" * 3000,
        "Đ" * 3999,
    ],
)
def test_ac68_odd_or_long_text_of_the_models_is_judged_and_never_raises(text: str) -> None:
    c = case(INWIN)
    for name in TEXT_FIELDS:
        report = run(c, make(c, **{name: (text, text)}))
        assert_eleven(report)


# --- the tests of this folder load data only through the shared helpers (AC-76) -------


def test_ac76_the_guard_tests_load_the_mini_data_only_through_the_shared_helpers() -> None:
    allowed_tests_core = {
        "tests.core.causes_support",
        "tests.core.policy_support",
        "tests.core.test_ac_policy_window",
        # the organisers' package, for the orders the user stories name
        "tests.core.assess_builders",
    }
    files = sorted(GUARD_TESTS.glob("*.py"))
    assert {f.name for f in files} >= {"check_support.py", "test_check_text.py"}
    for path in files:
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            names: list[str] = []
            if isinstance(node, ast.ImportFrom):
                names = [node.module or ""]
            elif isinstance(node, ast.Import):
                names = [alias.name for alias in node.names]
            for name in names:
                assert name != "mra.core.loader", (path.name, name)
                assert name != "tempfile", (path.name, name)
                if name.startswith("tests.core"):
                    assert name in allowed_tests_core, (path.name, name)
            if isinstance(node, ast.Constant) and isinstance(node.value, str):
                assert "fix" + "tures" not in node.value, (path.name, node.value)
