"""The smoke report says which rule of the result schema a broken answer broke, as one
`schema: <KIND> <path>` line per failure, or `schema: none`. The client is always a fake.

The kind is a fixed word from `SchemaKind`; the path holds only the schema's own field names and
list positions. A key the schema does not have prints as the fixed word `unknown`. Nothing the
model wrote is printed: no value, no free text, no key of its own."""

import copy
import importlib
import json
import sys
from collections.abc import Callable
from typing import Any

import pytest

from mra.agent.schema import SchemaKind, validate_result
from mra.agent.types import FailureClass, Tier
from mra.core.params import DEFAULT_AGENT_PARAMS
from tests.agent.loop_support import ROUTINE_MODEL, dossier_call, reply, text_block, tools_turn
from tests.batch.test_case import GOOD
from tests.batch.test_smoke import ORDER, run_it
from tests.batch.test_smoke_reasons import blocks_of, lines_of

MARK = "zq-marker-5518"
TEXT_MAX = DEFAULT_AGENT_PARAMS.agent_text_max_length.value
LIST_MAX = DEFAULT_AGENT_PARAMS.list_max_items.value


@pytest.fixture
def smoke() -> Any:
    return importlib.import_module("mra.batch.smoke")


def broken(change: Callable[[dict[str, Any]], None]) -> dict[str, Any]:
    found: dict[str, Any] = copy.deepcopy(GOOD)
    change(found)
    return found


def smoke_of_text(smoke: Any, raw: str) -> tuple[Any, list[str]]:
    script = [
        tools_turn(dossier_call(ORDER)),
        reply("end_turn", [text_block(raw)], model=ROUTINE_MODEL),
    ]
    report, _ = run_it(smoke, script, tiers=(Tier.ROUTINE,))
    return report, blocks_of(smoke.render_report(report))[0]


def schema_lines(smoke: Any, found: dict[str, Any]) -> list[str]:
    _, block = smoke_of_text(smoke, json.dumps(found))
    return lines_of(block, "schema")


def drop(*path: str | int) -> Callable[[dict[str, Any]], None]:
    def change(found: dict[str, Any]) -> None:
        node: Any = found
        for step in path[:-1]:
            node = node[step]
        del node[path[-1]]

    return change


def put(*path: str | int, value: Any) -> Callable[[dict[str, Any]], None]:
    def change(found: dict[str, Any]) -> None:
        node: Any = found
        for step in path[:-1]:
            node = node[step]
        node[path[-1]] = value

    return change


CASES: list[tuple[str, Callable[[dict[str, Any]], None], list[str]]] = [
    ("missing-top", drop("explanation"), ["schema: MISSING explanation"]),
    ("missing-nested", drop("hypotheses", 1, "status"), ["schema: MISSING hypotheses[1].status"]),
    ("empty-list", put("hypotheses", value=[]), ["schema: RULE_NO_HYPOTHESES hypotheses"]),
    (
        "text-too-long",
        put("explanation", "en", value=MARK + "x" * TEXT_MAX),
        ["schema: TEXT_TOO_LONG explanation.en"],
    ),
    (
        "empty-text",
        put("proposed_action", "draft", "vi", value=""),
        ["schema: EMPTY_TEXT proposed_action.draft.vi"],
    ),
    (
        "list-too-long",
        put("hypotheses", 0, "evidence_for", value=["ORD-0043.order_id"] * (LIST_MAX + 1)),
        ["schema: LIST_TOO_LONG hypotheses[0].evidence_for"],
    ),
    ("enum-literal", put("confidence", value=MARK), ["schema: NOT_LISTED confidence"]),
    (
        "enum-cause",
        put("hypotheses", 1, "cause", value=MARK),
        ["schema: NOT_LISTED hypotheses[1].cause"],
    ),
    (
        "enum-recipient",
        put("proposed_action", "recipient", value=MARK),
        ["schema: NOT_LISTED proposed_action.recipient"],
    ),
    (
        "enum-component",
        put("proposed_action", "components", value=[MARK]),
        ["schema: NOT_LISTED proposed_action.components[0]"],
    ),
    (
        "pattern",
        put("hypotheses", 0, "evidence_for", value=[MARK + " !"]),
        ["schema: BAD_PATTERN hypotheses[0].evidence_for[0]"],
    ),
    ("extra-top", put(MARK, value=MARK), ["schema: EXTRA_KEY unknown"]),
    (
        "extra-nested",
        put("hypotheses", 0, MARK, value=MARK),
        ["schema: EXTRA_KEY hypotheses[0].unknown"],
    ),
    ("enum-given-a-number", put("confidence", value=7), ["schema: NOT_LISTED confidence"]),
    (
        "wrong-type-bool",
        put("human_determination", "required", value=MARK),
        ["schema: WRONG_TYPE human_determination.required"],
    ),
    (
        "rule-primary-repeated",
        put("additional_causes", value=["COD_NOT_REMITTED"]),
        ["schema: RULE_PRIMARY_REPEATED additional_causes"],
    ),
    (
        "rule-primary-not-hypothesized",
        put("primary_cause", value="CHARGEBACK"),
        ["schema: RULE_PRIMARY_NOT_HYPOTHESIZED primary_cause"],
    ),
    (
        "rule-cause-repeated",
        put("additional_causes", value=["UNDETERMINED", "UNDETERMINED"]),
        ["schema: RULE_CAUSE_REPEATED additional_causes"],
    ),
    (
        "rule-conclusion-missing",
        put(
            "human_determination",
            value={"required": True, "question": {"vi": "Câu hỏi", "en": "A question"}},
        ),
        ["schema: RULE_CONCLUSION_MISSING conclusion_under_all_hypotheses"],
    ),
    (
        "rule-components-vs-none-cause",
        put("proposed_action", "components", value=[]),
        ["schema: RULE_COMPONENTS_VS_NONE proposed_action.components"],
    ),
    (
        "rule-question-mismatch",
        put("human_determination", "required", value=True),
        ["schema: RULE_QUESTION_MISMATCH human_determination"],
    ),
    (
        "rule-wait-not-alone",
        put("proposed_action", "components", value=["WAIT", "CLAIM"]),
        ["schema: RULE_WAIT_NOT_ALONE proposed_action.components"],
    ),
    (
        "rule-component-repeated",
        put("proposed_action", "components", value=["CLAIM", "CLAIM"]),
        ["schema: RULE_COMPONENT_REPEATED proposed_action.components"],
    ),
    (
        "rule-recipient",
        put("proposed_action", "recipient", value="NONE"),
        ["schema: RULE_RECIPIENT_VS_SENDING proposed_action.recipient"],
    ),
]


@pytest.mark.parametrize(("change", "lines"), [c[1:] for c in CASES], ids=[c[0] for c in CASES])
def test_ac98_a_broken_answer_prints_its_kind_and_path_and_none_of_its_text(
    smoke: Any, change: Callable[[dict[str, Any]], None], lines: list[str]
) -> None:
    found = broken(change)
    report, block = smoke_of_text(smoke, json.dumps(found))
    assert lines_of(block, "schema") == lines
    assert "validated: no" in block and "failure: BAD_SCHEMA" in block
    assert MARK not in smoke.render_report(report)


def test_ac98_every_failure_of_one_answer_is_a_line_in_the_order_pydantic_found_them(
    smoke: Any,
) -> None:
    def change(found: dict[str, Any]) -> None:
        del found["explanation"]
        found[MARK] = MARK
        found["confidence"] = MARK

    expected = [
        "schema: NOT_LISTED confidence",
        "schema: MISSING explanation",
        "schema: EXTRA_KEY unknown",
    ]
    for _ in range(20):
        assert schema_lines(smoke, broken(change)) == expected


def test_ac98_the_lines_of_one_answer_are_at_most_the_list_limit(smoke: Any) -> None:
    def change(found: dict[str, Any]) -> None:
        found["hypotheses"] = [
            {MARK + str(i): MARK} for i in range(LIST_MAX + 5)
        ]  # a missing field and an extra key in each

    assert len(schema_lines(smoke, broken(change))) == LIST_MAX


def test_ac98_a_clean_answer_prints_schema_none(smoke: Any) -> None:
    _, block = smoke_of_text(smoke, json.dumps(GOOD))
    assert lines_of(block, "schema") == ["schema: none"]
    assert "validated: yes" in block


def test_ac98_an_answer_that_is_not_json_or_not_an_object_has_a_kind_too(smoke: Any) -> None:
    _, block = smoke_of_text(smoke, "{" + MARK)
    assert lines_of(block, "schema") == ["schema: NOT_JSON result"]
    report, block = smoke_of_text(smoke, json.dumps([MARK]))
    assert lines_of(block, "schema") == ["schema: NOT_OBJECT result"]
    assert MARK not in smoke.render_report(report)


def test_ac98_an_answer_nested_too_deeply_is_too_deep(smoke: Any) -> None:
    depth = sys.getrecursionlimit() * 20  # far past any limit the reader can have
    _, block = smoke_of_text(smoke, "[" * depth + "]" * depth)
    assert lines_of(block, "schema") == ["schema: TOO_DEEP result"]


def test_ac98_a_cause_outside_the_catalogue_is_unknown_cause() -> None:
    with pytest.raises(ValueError) as caught:
        validate_result(GOOD, ["IN_TRANSIT"])
    failures = caught.value.failures  # type: ignore[attr-defined]
    assert [(f.kind, f.path) for f in failures] == [(SchemaKind.UNKNOWN_CAUSE, "primary_cause")]


def test_ac98_the_line_comes_after_unresolved_and_before_agreement(smoke: Any) -> None:
    _, block = smoke_of_text(smoke, json.dumps(broken(drop("explanation"))))
    labels = [line.partition(": ")[0] for line in block]
    assert labels.index("unresolved") < labels.index("schema") < labels.index("agreement")


def test_ac98_a_failure_that_is_not_the_schema_has_no_schema_failure(smoke: Any) -> None:
    script = [tools_turn(dossier_call(ORDER)), reply("refusal", [], model=ROUTINE_MODEL)]
    report, _ = run_it(smoke, script, tiers=(Tier.ROUTINE,))
    assert report.tiers[0].failure_class == FailureClass.REFUSAL.value
    assert report.tiers[0].schema == ()
