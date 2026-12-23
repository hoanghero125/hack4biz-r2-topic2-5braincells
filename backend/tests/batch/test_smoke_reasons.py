"""The smoke report says why a check fired and why a reference did not resolve, and one tier can
be run alone (AC-98). The client is always a fake; the tools are the real ones over the mini data
set.

Per tier, after `fired:`, the block has one `issue:` line per issue of the check report (rule,
where, code) and one `unresolved:` line per unresolved reference (where, cause, kind, field), each
`none` when there is nothing. Every word on those lines is a fixed word, an index, a table name the
tools wrote or a field name the tools wrote: never the reference, never a record id, never model
text."""

import copy
import importlib
import re
from functools import cache
from typing import Any

import pytest

from mra import cli
from mra.agent.investigator import investigate
from mra.agent.types import FactRegistry, Tier
from mra.core.records import OrderId
from mra.core.scope import scope_record_ids
from tests.agent.loop_support import ROUTINE_MODEL, UPPER_MODEL, ScriptedClient
from tests.agent.test_client import FakeSdk
from tests.batch.test_case import GOOD
from tests.batch.test_smoke import (
    ORDER,
    SENTINEL_KEY,
    answer,
    argv,
    routine_chain,
    run_it,
    stand_in_sdk_module,
    upper_chain,
)
from tests.core.causes_support import scope_of
from tests.core.policy_support import decide_mini, mini_merchant_run


@pytest.fixture
def smoke() -> Any:
    return importlib.import_module("mra.batch.smoke")


@cache
def registry() -> FactRegistry:
    """What the tools register for the order, as a run of the order registers it."""
    client = ScriptedClient(routine_chain())
    return investigate(
        scope_of(ORDER), OrderId(ORDER), Tier.ROUTINE, client=client, clock=client.clock
    ).registry


def a_field_of_another_record() -> str:
    """A field name registered on the order and not on its payment."""
    on_payment = {f.field for f in registry().fields() if f.record_id == "PAY-0043"}
    return next(
        f.field for f in registry().fields() if f.record_id == ORDER and f.field not in on_payment
    )


def blocks_of(text: str) -> list[list[str]]:
    """The lines of each tier's block, from `tier:` to the line before the next blank line."""
    blocks: list[list[str]] = []
    for line in text.splitlines():
        if line.startswith("tier: "):
            blocks.append([])
        if blocks and line.strip():
            blocks[-1].append(line)
    return blocks


def lines_of(block: list[str], label: str) -> list[str]:
    return [line for line in block if line.startswith(label + ": ")]


def said_with(**texts: str) -> dict[str, Any]:
    """The good answer with some texts replaced: `explanation_en`, `explanation_vi`, `draft_en`,
    `statement_en` (of the second hypothesis); a reference added to the evidence of the first
    hypothesis for (`evidence_for_0`) or of the second against (`evidence_against_1`)."""
    found: dict[str, Any] = copy.deepcopy(GOOD)
    for name, value in texts.items():
        if name == "explanation_en":
            found["explanation"]["en"] = value
        elif name == "explanation_vi":
            found["explanation"]["vi"] = value
        elif name == "draft_en":
            found["proposed_action"]["draft"]["en"] = value
        elif name == "statement_en":
            found["hypotheses"][1]["statement"]["en"] = value
        elif name == "evidence_for_0":
            found["hypotheses"][0]["evidence_for"].append(value)
        elif name == "evidence_against_1":
            found["hypotheses"][1]["evidence_against"].append(value)
        else:
            raise AssertionError(name)
    return found


def first_block(smoke: Any, found: dict[str, Any]) -> list[str]:
    report, _ = run_it(smoke, [*routine_chain(found), *upper_chain()])
    return blocks_of(smoke.render_report(report))[0]


# --- the lines for a clean answer ---------------------------------------------------------------


def test_ac98_a_clean_answer_has_one_issue_line_and_one_unresolved_line_both_none(
    smoke: Any,
) -> None:
    report, _ = run_it(smoke, [*routine_chain(), *upper_chain()])
    for block in blocks_of(smoke.render_report(report)):
        assert lines_of(block, "issue") == ["issue: none"]
        assert lines_of(block, "unresolved") == ["unresolved: none"]


def test_ac98_the_new_lines_follow_the_fired_line_issues_first(smoke: Any) -> None:
    block = first_block(smoke, said_with(explanation_en="Order {{ORD-0043.nope}} is open."))
    labels = [line.partition(": ")[0] for line in block]
    fired, issues, unresolved = (
        labels.index("fired"),
        [i for i, label in enumerate(labels) if label == "issue"],
        [i for i, label in enumerate(labels) if label == "unresolved"],
    )
    assert issues and unresolved
    assert fired < min(issues) <= max(issues) < min(unresolved) <= max(unresolved)
    assert labels.index("agreement") > max(unresolved)


def test_ac98_render_tier_prints_the_two_lines_for_a_tier_report(smoke: Any) -> None:
    report, _ = run_it(smoke, [*routine_chain(), *upper_chain()])
    text = smoke.render_tier(report.tiers[0])
    assert "\nissue: none\n" in text and "\nunresolved: none\n" in text


# --- one issue line per issue of the check report ---------------------------------------------


def test_ac98_each_issue_of_the_check_is_one_line_of_rule_where_and_code(smoke: Any) -> None:
    found = said_with(
        explanation_en="Order {{ORD-0043.nope}} is open.",
        draft_en="Please {{finding.invented}} remit.",
    )
    report, _ = run_it(smoke, [*routine_chain(found), *upper_chain()])
    block = blocks_of(smoke.render_report(report))[0]
    assert lines_of(block, "issue") == [
        "issue: C2 explanation.en UNRESOLVED_REFERENCE",
        "issue: C2 proposed_action.draft.en UNRESOLVED_REFERENCE",
    ]
    assert "check: REJECT" in block


def test_ac98_issue_lines_are_a_rule_a_place_and_a_machine_word(smoke: Any) -> None:
    found = said_with(
        explanation_en="Order {{ORD-0043.nope}} is open.",
        evidence_for_0="PAY-0043.nope",
        statement_en="Not {{ORD-0043.nope}}.",
    )
    block = first_block(smoke, found)
    issues = lines_of(block, "issue")
    assert len(issues) >= 3
    for line in issues:
        assert re.fullmatch(r"issue: C\d{1,2} [A-Za-z_.\[\]0-9]+ [A-Z_]+", line), line


def test_ac98_the_issue_lines_follow_the_order_of_the_check_report(smoke: Any) -> None:
    found = said_with(
        explanation_en="Order {{ORD-0043.nope}} is open.", evidence_for_0="PAY-0043.x"
    )
    block = first_block(smoke, found)
    places = [line.split(" ")[2] for line in lines_of(block, "issue")]
    assert places == ["explanation.en", "hypotheses[0].evidence_for"]


# --- one unresolved line per unresolved reference: cause, kind, field -------------------------


def cases() -> list[tuple[str, str, str, str]]:
    other = a_field_of_another_record()
    return [
        ("finding.book_gap_vnd", "FINDING_NOT_IN_DECISION", "finding", "none"),
        ("finding.invented", "FINDING_UNKNOWN", "finding", "none"),
        ("ORD-0043.nope", "FIELD_NOT_REGISTERED", "orders", "none"),
        (f"PAY-0043.{other}", "FIELD_NOT_REGISTERED", "payments", other),
        ("calc.ORD-0043.nope", "FIELD_NOT_REGISTERED", "computed_entitlement", "none"),
        ("BNK-0034", "RECORD_IN_SCOPE_NOT_REGISTERED", "none", "none"),
        ("BNK-0034.nope", "RECORD_IN_SCOPE_NOT_REGISTERED", "none", "none"),
        (f"BNK-0034.{other}", "RECORD_IN_SCOPE_NOT_REGISTERED", "none", other),
        ("ORD-9999", "RECORD_UNKNOWN", "none", "none"),
        (f"ORD-9999.{other}", "RECORD_UNKNOWN", "none", other),
        ("price.ORD-0043.K-0010", "RECORD_UNKNOWN", "price", "none"),
        ("calc.ORD-9999", "RECORD_UNKNOWN", "calc", "none"),
        ("links.ORD-9999.nope", "RECORD_UNKNOWN", "links", "none"),
    ]


def test_ac98_the_cases_below_are_what_they_say_they_are() -> None:
    """The order's decision has no book gap, the scope holds the bank line, the tools did not
    register it, and the field chosen is registered on the order and not on the payment."""
    decision = decide_mini(ORDER)
    assert "book_gap_vnd" not in decision.facts.amounts  # type: ignore[union-attr]
    assert "BNK-0034" in scope_record_ids(scope_of(ORDER))
    assert registry().resolve("BNK-0034") is None
    assert registry().resolve("ORD-9999") is None
    assert registry().resolve("PAY-0043." + a_field_of_another_record()) is None
    assert registry().resolve("ORD-0043." + a_field_of_another_record()) is not None


@pytest.mark.parametrize(("reference", "cause", "kind", "field"), cases())
def test_ac98_an_unresolved_reference_is_explained_by_cause_kind_and_field(
    smoke: Any, reference: str, cause: str, kind: str, field: str
) -> None:
    found = said_with(explanation_en="Order {{" + reference + "}} is open.")
    report, _ = run_it(smoke, [*routine_chain(found), *upper_chain()])
    text = smoke.render_report(report)
    block = blocks_of(text)[0]
    assert lines_of(block, "unresolved") == [f"unresolved: explanation.en {cause} {kind} {field}"]
    assert lines_of(block, "issue") == ["issue: C2 explanation.en UNRESOLVED_REFERENCE"]
    # the reference is never printed, and no record id in it either (the order's own id is in the
    # header)
    assert reference not in text
    for record_id in set(re.findall(r"[A-Z]+-\d+", reference)) - {ORDER}:
        assert record_id not in text, record_id


def test_ac98_a_reference_that_resolves_or_a_finding_the_decision_has_is_not_listed(
    smoke: Any,
) -> None:
    found = said_with(explanation_en="Open {{ORD-0043.order_id}} and {{finding.exposure_vnd}}.")
    block = first_block(smoke, found)
    assert lines_of(block, "unresolved") == ["unresolved: none"]
    assert lines_of(block, "issue") == ["issue: none"]


def test_ac98_each_unresolved_reference_is_a_line_in_the_order_of_the_check(smoke: Any) -> None:
    found = said_with(
        explanation_en="A {{finding.invented}} B {{ORD-9999}}.",
        statement_en="Not {{BNK-0034}}.",
        evidence_for_0="ORD-0043.nope",
        evidence_against_1="calc.ORD-9999",
    )
    block = first_block(smoke, found)
    assert lines_of(block, "unresolved") == [
        "unresolved: explanation.en FINDING_UNKNOWN finding none",
        "unresolved: explanation.en RECORD_UNKNOWN none none",
        "unresolved: hypotheses[1].statement.en RECORD_IN_SCOPE_NOT_REGISTERED none none",
        "unresolved: hypotheses[0].evidence_for FIELD_NOT_REGISTERED orders none",
        "unresolved: hypotheses[1].evidence_against RECORD_UNKNOWN calc none",
    ]
    c2 = [line for line in lines_of(block, "issue") if line.startswith("issue: C2 ")]
    assert [line.split(" ")[2] for line in c2] == [
        "explanation.en",
        "explanation.en",
        "hypotheses[1].statement.en",
        "hypotheses[0].evidence_for",
        "hypotheses[1].evidence_against",
    ]


def test_ac98_neither_the_reference_nor_the_model_text_nor_a_record_id_is_printed(
    smoke: Any,
) -> None:
    found = said_with(
        explanation_en="Remit the carrier balance {{ZQX-4242.secretfieldname}} now, Mr Nguyen.",
        evidence_for_0="PAY-0099.hiddenfield",
    )
    report, _ = run_it(smoke, [*routine_chain(found), *upper_chain()])
    text = smoke.render_report(report)
    leaks = ("ZQX", "4242", "secretfieldname", "PAY-0099", "hiddenfield", "Nguyen", "carrier")
    for leaked in leaks:
        assert leaked not in text, leaked
    block = blocks_of(text)[0]
    assert lines_of(block, "unresolved") == [
        "unresolved: explanation.en RECORD_UNKNOWN none none",
        "unresolved: hypotheses[0].evidence_for RECORD_UNKNOWN none none",
    ]


def test_ac98_the_new_lines_are_fixed_words_indexes_and_names_only(smoke: Any) -> None:
    found = said_with(
        explanation_en="A {{finding.invented}} B {{PAY-0043.x}} {{BNK-0034.x}} {{foo.bar}}.",
    )
    block = first_block(smoke, found)
    for line in lines_of(block, "unresolved"):
        shape = r"unresolved: [A-Za-z_.\[\]0-9]+ [A-Z_]+ [a-z_]+ [a-z_0-9]+"
        assert re.fullmatch(shape, line), line


def test_ac98_the_unresolved_lines_follow_the_tier_that_ran_not_the_other_one(smoke: Any) -> None:
    bad = said_with(explanation_en="Order {{ORD-0043.nope}} is open.")
    report, _ = run_it(smoke, [*routine_chain(), *upper_chain(bad)])
    first, second = blocks_of(smoke.render_report(report))
    assert lines_of(first, "unresolved") == ["unresolved: none"]
    assert lines_of(second, "unresolved") == [
        "unresolved: explanation.en FIELD_NOT_REGISTERED orders none"
    ]


# --- one tier at a time -----------------------------------------------------------------------


def test_ac98_run_smoke_runs_both_tiers_when_no_tier_is_named(smoke: Any) -> None:
    report, client = run_it(smoke, [*routine_chain(), *upper_chain()])
    assert [t.tier for t in report.tiers] == [Tier.ROUTINE, Tier.UPPER]
    assert len(client.requests) == 4


def test_ac98_run_smoke_with_the_routine_tier_alone_runs_exactly_one_chain(smoke: Any) -> None:
    report, client = run_it(smoke, routine_chain(), tiers=(Tier.ROUTINE,))
    assert [t.tier for t in report.tiers] == [Tier.ROUTINE]
    assert [r["model"] for r in client.requests] == [ROUTINE_MODEL] * 2
    assert client.script == []
    assert report.total_cost_usd == report.tiers[0].cost_usd


def test_ac98_run_smoke_with_the_upper_tier_alone_runs_exactly_one_chain(smoke: Any) -> None:
    report, client = run_it(smoke, upper_chain(), tiers=(Tier.UPPER,))
    assert [t.tier for t in report.tiers] == [Tier.UPPER]
    assert [r["model"] for r in client.requests] == [UPPER_MODEL] * 2
    assert client.script == []
    assert report.total_cost_usd == report.tiers[0].cost_usd
    assert report.total_cost_usd > 0


def test_ac98_the_total_sums_only_the_tiers_that_ran(smoke: Any) -> None:
    both, _ = run_it(smoke, [*routine_chain(), *upper_chain()])
    routine, _ = run_it(smoke, routine_chain(), tiers=(Tier.ROUTINE,))
    upper, _ = run_it(smoke, upper_chain(), tiers=(Tier.UPPER,))
    assert both.tiers[0].cost_usd != both.tiers[1].cost_usd
    assert routine.total_cost_usd == both.tiers[0].cost_usd
    assert upper.total_cost_usd == both.tiers[1].cost_usd
    assert both.total_cost_usd == routine.total_cost_usd + upper.total_cost_usd


def test_ac98_each_tier_alone_gives_one_block_and_a_total_of_that_block(smoke: Any) -> None:
    report, _ = run_it(smoke, upper_chain(), tiers=(Tier.UPPER,))
    text = smoke.render_report(report)
    assert [b[0] for b in blocks_of(text)] == ["tier: upper"]
    total = re.search(r"^total cost USD: (\S+)$", text, re.MULTILINE)
    assert total is not None
    cost = lines_of(blocks_of(text)[0], "cost USD")[0].partition(": ")[2]
    assert total.group(1) == cost


def test_ac98_the_tier_reports_are_handed_over_only_for_the_tiers_run(smoke: Any) -> None:
    client = ScriptedClient(upper_chain())
    shown: list[Any] = []
    smoke.run_smoke(
        mini_merchant_run(ORDER),
        scope_of(ORDER),
        OrderId(ORDER),
        client=client,
        clock=client.clock,
        tiers=(Tier.UPPER,),
        on_tier=shown.append,
    )
    assert [t.tier for t in shown] == [Tier.UPPER]


# --- the command --------------------------------------------------------------------------------


def with_tier(*value: str) -> list[str]:
    return [*argv(), *value]


def test_ac98_the_command_defaults_to_both_tiers() -> None:
    assert cli.build_parser().parse_args(argv()).tier == "both"


@pytest.mark.parametrize("value", ["routine", "upper", "both"])
def test_ac98_the_command_accepts_each_tier_word(value: str) -> None:
    assert cli.build_parser().parse_args(with_tier("--tier", value)).tier == value


@pytest.mark.parametrize("value", ["", "all", "Routine", "middle"])
def test_ac98_the_command_refuses_any_other_tier_word(
    value: str, capsys: pytest.CaptureFixture[str]
) -> None:
    with pytest.raises(SystemExit) as stopped:
        cli.build_parser().parse_args(with_tier("--tier", value))
    assert stopped.value.code == 2
    assert "--tier" in capsys.readouterr().err


def test_ac98_the_command_with_tier_routine_makes_one_chain_and_prints_one_block(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    sdk = FakeSdk(*answer(ROUTINE_MODEL))
    stand_in_sdk_module(monkeypatch, sdk)
    monkeypatch.setenv("ANTHROPIC_API_KEY", SENTINEL_KEY)
    assert cli.main(with_tier("--tier", "routine")) == 0
    out = capsys.readouterr().out
    assert [b[0] for b in blocks_of(out)] == ["tier: routine"]
    assert sdk.outcomes == []
    assert len(sdk.calls) == 2
    cost = lines_of(blocks_of(out)[0], "cost USD")[0].partition(": ")[2]
    assert f"total cost USD: {cost}" in out
    assert SENTINEL_KEY not in out


def test_ac98_the_command_with_tier_upper_makes_one_chain_on_the_upper_model(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    sdk = FakeSdk(*answer(UPPER_MODEL))
    stand_in_sdk_module(monkeypatch, sdk)
    monkeypatch.setenv("ANTHROPIC_API_KEY", SENTINEL_KEY)
    assert cli.main(with_tier("--tier", "upper")) == 0
    out = capsys.readouterr().out
    assert [b[0] for b in blocks_of(out)] == ["tier: upper"]
    assert sdk.outcomes == []
    assert len(sdk.calls) == 2
    assert {call[1]["model"] for call in sdk.calls} == {UPPER_MODEL}


def test_ac98_the_command_with_tier_both_is_the_command_without_it(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    sdk = FakeSdk(*answer(ROUTINE_MODEL), *answer(UPPER_MODEL))
    stand_in_sdk_module(monkeypatch, sdk)
    monkeypatch.setenv("ANTHROPIC_API_KEY", SENTINEL_KEY)
    assert cli.main(with_tier("--tier", "both")) == 0
    assert [b[0] for b in blocks_of(capsys.readouterr().out)] == ["tier: routine", "tier: upper"]
    assert sdk.outcomes == []


def test_ac98_the_command_prints_the_new_lines_for_each_tier(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    sdk = FakeSdk(*answer(ROUTINE_MODEL))
    stand_in_sdk_module(monkeypatch, sdk)
    monkeypatch.setenv("ANTHROPIC_API_KEY", SENTINEL_KEY)
    assert cli.main(with_tier("--tier", "routine")) == 0
    block = blocks_of(capsys.readouterr().out)[0]
    assert lines_of(block, "issue") == ["issue: none"]
    assert lines_of(block, "unresolved") == ["unresolved: none"]
