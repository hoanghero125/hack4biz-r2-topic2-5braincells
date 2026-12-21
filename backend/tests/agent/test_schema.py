"""The result shape (agent-contracts 4): one cause list built from the catalogue, the
component, recipient and owner lists built from the core, strict parsing through `validate_result`,
size limits read from `AgentParams`, and the cross-rules of agent-contracts 4."""

import ast
import json
import re
from collections import Counter
from enum import StrEnum
from pathlib import Path
from typing import Any, cast

import pytest
from pydantic import BaseModel, ValidationError

import mra.agent
from mra.agent.schema import (
    COMPONENTS,
    FINDING_REFERENCES,
    INVESTIGATION_SCHEMA,
    NO_RECIPIENT,
    OWNER_TEAMS,
    RECIPIENTS,
    REFERENCE_IN_TEXT,
    TOKEN,
    BilingualText,
    CauseCode,
    HumanDetermination,
    Hypothesis,
    InvestigationResult,
    ProposedAction,
    investigation_schema,
    validate_result,
)
from mra.core.params import DEFAULT_AGENT_PARAMS, DEFAULT_PARAMS
from mra.core.policy_table import POLICY_TABLE, Action, Recipient
from tests.agent.schema_support import document_schema
from tests.agent.tool_support import REFERENCE_MAX
from tests.core.causes_support import mini_dataset

DOC = document_schema()
TEXT_MAX = DEFAULT_AGENT_PARAMS.agent_text_max_length.value
LIST_MAX = DEFAULT_AGENT_PARAMS.list_max_items.value
ID_MAX = DEFAULT_PARAMS.identifier_max_length.value
# agent-contracts 3.1: a computed block's prefix, two identifiers and a field name, joined by dots
# (the longest the tools build, read from them in `tool_support`)


def _catalogue() -> list[str]:
    dataset = mini_dataset()
    scope = dataset.scope(sorted(dataset.merchant_ids())[0])
    return [row.root_cause_code for row in scope.reference.root_causes]


CATALOGUE = _catalogue()
_MISSING = object()


def valid() -> dict[str, Any]:
    """A fresh result that fits every rule; each test breaks one thing in its own copy."""
    text = {"vi": "mô tả", "en": "text"}
    return {
        "order_id": "ORD-TEST-1",
        "primary_cause": "COD_NOT_REMITTED",
        "additional_causes": [],
        "confidence": "HIGH",
        "hypotheses": [
            {
                "cause": "COD_NOT_REMITTED",
                "status": "SUPPORTED",
                "statement": dict(text),
                "evidence_for": ["SHP-1", "calc.ORD-TEST-1.contractual_net_vnd"],
                "evidence_against": [],
            },
            {
                "cause": "IN_TRANSIT",
                "status": "REJECTED",
                "statement": dict(text),
                "evidence_for": [],
                "evidence_against": ["SHP-1"],
            },
        ],
        "conclusion_under_all_hypotheses": None,
        "human_determination": {"required": False, "question": None},
        "explanation": dict(text),
        "proposed_action": {
            "components": ["CLAIM"],
            "recipient": "CARRIER",
            "owner_team": "carrier_ops",
            "plain_summary": dict(text),
            "draft": dict(text),
        },
    }


def put(path: list[str | int], value: object) -> dict[str, Any]:
    """`valid()` with the value at `path` replaced, or removed when `value` is `_MISSING`."""
    out = valid()
    node: Any = out
    for key in path[:-1]:
        node = node[key]
    if value is _MISSING:
        del node[path[-1]]
    else:
        node[path[-1]] = value
    return out


def refusal(value: dict[str, Any], codes: list[str] | None = None) -> str:
    """The message of the `ValueError` that `validate_result` raises for `value`."""
    with pytest.raises(ValueError) as caught:
        validate_result(value, CATALOGUE if codes is None else codes)
    return str(caught.value)


def string_constants(directory: Path) -> tuple[Counter[str], int]:
    """How many times each string constant appears in the `.py` files of `directory`, leaving out
    the value of `NO_RECIPIENT = ...`; and how many such assignments were left out."""
    counts: Counter[str] = Counter()
    left_out = 0
    for path in sorted(directory.glob("*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        skipped: set[int] = set()
        for node in ast.walk(tree):
            targets: list[ast.expr] = []
            if isinstance(node, ast.Assign):
                targets = list(node.targets)
            elif isinstance(node, ast.AnnAssign):
                targets = [node.target]
            if any(isinstance(t, ast.Name) and t.id == "NO_RECIPIENT" for t in targets):
                value = getattr(node, "value", None)
                if isinstance(value, ast.Constant):
                    skipped.add(id(value))
                    left_out += 1
        for node in ast.walk(tree):
            if (
                isinstance(node, ast.Constant)
                and isinstance(node.value, str)
                and id(node) not in skipped
            ):
                counts[node.value] += 1
    return counts, left_out


# --- the lists: one cause list, the components, recipients and owners (agent-contracts 4) ---


def test_ac9_the_cause_codes_are_the_catalogue_and_undetermined() -> None:
    assert {code.value for code in CauseCode} == set(CATALOGUE) | {"UNDETERMINED"}
    assert issubclass(CauseCode, StrEnum)


def test_ac9_the_cause_codes_are_in_the_order_of_the_document_block() -> None:
    assert [code.value for code in CauseCode] == DOC["$defs"]["cause"]["enum"]
    assert [code.value for code in CauseCode][:-1] == CATALOGUE


def test_ac9_the_schema_built_from_the_mini_catalogue_has_the_document_cause_order() -> None:
    built = cast(dict[str, Any], investigation_schema(CATALOGUE))
    assert built["$defs"]["cause"]["enum"] == DOC["$defs"]["cause"]["enum"]


def test_ac9_the_schema_cause_list_is_the_given_codes_then_undetermined_once() -> None:
    built = cast(dict[str, Any], investigation_schema(["ONE", "TWO"]))
    assert built["$defs"]["cause"]["enum"] == ["ONE", "TWO", "UNDETERMINED"]
    again = cast(dict[str, Any], investigation_schema(["ONE", "UNDETERMINED"]))
    assert again["$defs"]["cause"]["enum"] == ["ONE", "UNDETERMINED"]


def test_ac9_each_schema_is_a_fresh_value_that_no_caller_can_change_for_the_next() -> None:
    first = cast(dict[str, Any], investigation_schema(CATALOGUE))
    first["$defs"]["cause"]["enum"].append("EXTRA")
    first["required"].append("extra")
    assert investigation_schema(CATALOGUE) == DOC
    assert INVESTIGATION_SCHEMA == DOC


def test_ac9_each_cause_code_is_written_once_in_the_agent_source() -> None:
    counts, left_out = string_constants(Path(mra.agent.__file__).parent)
    assert left_out == 1, "NO_RECIPIENT must be one assignment of a string constant"
    written_more_than_once = {c.value: counts[c.value] for c in CauseCode if counts[c.value] != 1}
    assert written_more_than_once == {}


def test_ac9_the_recipient_none_goes_through_one_named_constant() -> None:
    assert NO_RECIPIENT == "NONE"
    assert RECIPIENTS[-1] == NO_RECIPIENT
    assert RECIPIENTS.count(NO_RECIPIENT) == 1


def test_ac10_the_components_are_the_actions_in_the_order_of_the_document_block() -> None:
    assert set(COMPONENTS) == set(Action)
    props = DOC["properties"]["proposed_action"]["properties"]
    assert [str(c) for c in COMPONENTS] == props["components"]["items"]["enum"]


def test_ac10_the_recipients_are_those_of_the_core_without_the_bank_and_with_none() -> None:
    assert set(RECIPIENTS) == {r.value for r in Recipient} - {"BANK"} | {"NONE"}
    props = DOC["properties"]["proposed_action"]["properties"]
    assert list(RECIPIENTS) == props["recipient"]["enum"]
    assert len(set(RECIPIENTS)) == len(RECIPIENTS)


def test_ac10_the_owner_teams_are_the_six_of_the_document_block() -> None:
    props = DOC["properties"]["proposed_action"]["properties"]
    assert list(OWNER_TEAMS) == props["owner_team"]["enum"]
    assert len(OWNER_TEAMS) == 6


def test_ac10_every_owner_the_core_can_name_is_a_listed_team() -> None:
    table_owners = {row.owner_team for row in POLICY_TABLE.values() if row.owner_team}
    dataset = mini_dataset()
    scope = dataset.scope(sorted(dataset.merchant_ids())[0])
    catalogue_owners = {r.default_owner for r in scope.reference.root_causes if r.default_owner}
    assert table_owners, "the policy table names at least one owner"
    assert catalogue_owners, "the mini catalogue names at least one owner"
    assert table_owners <= set(OWNER_TEAMS)
    assert catalogue_owners <= set(OWNER_TEAMS)


def test_the_finding_references_are_the_five_the_core_gives() -> None:
    assert isinstance(FINDING_REFERENCES, tuple)
    names = {name.removeprefix("finding.") for name in FINDING_REFERENCES}
    assert names == {
        "exposure_vnd",
        "action_amount_vnd",
        "book_gap_vnd",
        "recheck_date",
        "reference_deadline",
    }
    assert len(names) == len(FINDING_REFERENCES)


# --- the token and the reference grammar (agent-contracts 3.1, 4) --------------------------


@pytest.mark.parametrize("char", ["A", "z", "0", "_", ".", ":", "-"])
def test_the_token_character_accepts_letters_digits_and_the_four_marks(char: str) -> None:
    assert re.fullmatch(TOKEN, char)


@pytest.mark.parametrize("char", [" ", "/", "{", "}", "\n", "é", "<", "@"])
def test_the_token_character_refuses_everything_else(char: str) -> None:
    assert re.fullmatch(TOKEN, char) is None


def test_a_reference_in_text_is_a_token_run_in_double_braces_and_nothing_else() -> None:
    text = "see {{ORD-1.order_id}}, {{calc.ORD-00047}} and {{finding.book_gap_vnd}}."
    assert REFERENCE_IN_TEXT.findall(text) == [
        "ORD-1.order_id",
        "calc.ORD-00047",
        "finding.book_gap_vnd",
    ]
    assert REFERENCE_IN_TEXT.findall("{{" + "a" * REFERENCE_MAX + "}}") == ["a" * REFERENCE_MAX]


@pytest.mark.parametrize(
    "text",
    ["{{ x }}", "{{a b}}", "{{a\nb}}", "{{}}", "{a}", "{{" + "a" * (REFERENCE_MAX + 1) + "}}"],
)
def test_a_reference_with_a_space_a_newline_or_too_long_is_not_a_reference(text: str) -> None:
    assert REFERENCE_IN_TEXT.findall(text) == []


# --- strict parsing (agent-contracts 4: forbid, frozen, strict) -----------------------------------


def test_a_result_that_fits_comes_back_as_a_frozen_typed_value() -> None:
    result = validate_result(valid(), CATALOGUE)
    assert isinstance(result, InvestigationResult)
    assert result.primary_cause is CauseCode.COD_NOT_REMITTED
    assert result.proposed_action.components == (Action.CLAIM,)
    assert isinstance(result.hypotheses, tuple)
    assert result.model_dump(mode="json") == valid()
    with pytest.raises((ValidationError, TypeError, AttributeError)):
        result.order_id = "ORD-OTHER"


def _pieces() -> list[tuple[type[BaseModel], dict[str, Any]]]:
    base = valid()
    return [
        (BilingualText, base["explanation"]),
        (Hypothesis, base["hypotheses"][0]),
        (HumanDetermination, base["human_determination"]),
        (ProposedAction, base["proposed_action"]),
        (InvestigationResult, base),
    ]


@pytest.mark.parametrize("model", [m for m, _ in _pieces()], ids=lambda m: m.__name__)
def test_ac15_every_model_refuses_a_key_it_does_not_know(model: type[BaseModel]) -> None:
    piece = dict(dict(_pieces())[model])
    model.model_validate_json(json.dumps(piece))  # the piece itself fits
    with pytest.raises(ValidationError):
        model.model_validate_json(json.dumps({**piece, "bonus": 1}))


@pytest.mark.parametrize("model", [m for m, _ in _pieces()], ids=lambda m: m.__name__)
def test_every_model_is_frozen(model: type[BaseModel]) -> None:
    parsed = model.model_validate_json(json.dumps(dict(_pieces())[model]))
    name = next(iter(type(parsed).model_fields))
    with pytest.raises((ValidationError, TypeError, AttributeError)):
        setattr(parsed, name, getattr(parsed, name))


@pytest.mark.parametrize(
    ("path", "field"),
    [
        (["bonus"], "bonus"),
        (["explanation", "bonus"], "explanation.bonus"),
        (["hypotheses", 0, "bonus"], "hypotheses.0.bonus"),
        (["hypotheses", 0, "statement", "bonus"], "hypotheses.0.statement.bonus"),
        (["human_determination", "bonus"], "human_determination.bonus"),
        (["proposed_action", "bonus"], "proposed_action.bonus"),
        (["proposed_action", "draft", "bonus"], "proposed_action.draft.bonus"),
    ],
)
def test_ac15_a_key_the_result_does_not_know_is_refused_at_every_level(
    path: list[str | int], field: str
) -> None:
    assert refusal(put(path, 1)).startswith(field)


# --- values of the wrong type are refused, not converted ------------------------------------------


@pytest.mark.parametrize(
    ("path", "value", "field"),
    [
        (["human_determination", "required"], "no", "human_determination.required"),
        (["human_determination", "required"], "yes", "human_determination.required"),
        (["human_determination", "required"], "true", "human_determination.required"),
        (["human_determination", "required"], 1, "human_determination.required"),
        (["human_determination", "required"], 0, "human_determination.required"),
        (["order_id"], 5, "order_id"),
        (["order_id"], None, "order_id"),
        (["confidence"], "high", "confidence"),
        (["confidence"], "Medium", "confidence"),
        (["confidence"], None, "confidence"),
        (["primary_cause"], "cod_not_remitted", "primary_cause"),
        (["explanation", "en"], 5, "explanation.en"),
        (["explanation", "vi"], True, "explanation.vi"),
        (["proposed_action", "draft", "vi"], 7, "proposed_action.draft.vi"),
        (["hypotheses", 0, "statement", "en"], ["x"], "hypotheses.0.statement.en"),
        (["hypotheses", 0, "evidence_for"], "SHP-1", "hypotheses.0.evidence_for"),
        (["human_determination", "question"], "why", "human_determination.question"),
        (["additional_causes"], "IN_TRANSIT", "additional_causes"),
        (["proposed_action", "components"], "CLAIM", "proposed_action.components"),
    ],
)
def test_ac11_a_value_of_the_wrong_type_is_refused_naming_the_field(
    path: list[str | int], value: object, field: str
) -> None:
    assert field in refusal(put(path, value))


def test_ac11_a_text_with_an_integer_where_a_string_belongs_is_refused() -> None:
    value = put(["conclusion_under_all_hypotheses"], {"vi": 1, "en": "text"})
    assert "conclusion_under_all_hypotheses.vi" in refusal(value)


# --- size limits come from AgentParams and RuleParams (agent-contracts 2, 4) ----------------------


@pytest.mark.parametrize(
    "path",
    [
        ["explanation", "en"],
        ["explanation", "vi"],
        ["hypotheses", 0, "statement", "vi"],
        ["proposed_action", "plain_summary", "en"],
        ["proposed_action", "draft", "vi"],
    ],
)
def test_ac12_a_text_of_the_limit_is_accepted_and_one_longer_is_refused(
    path: list[str | int],
) -> None:
    validate_result(put(path, "x" * TEXT_MAX), CATALOGUE)
    assert refusal(put(path, "x" * (TEXT_MAX + 1))).startswith(".".join(map(str, path)))


def test_ac12_an_empty_text_is_refused() -> None:
    assert refusal(put(["explanation", "en"], "")).startswith("explanation.en")


def test_ac12_the_limits_are_the_ones_in_the_parameters() -> None:
    assert (TEXT_MAX, LIST_MAX, ID_MAX) == (4_000, 64, 64)


def test_ac12_a_list_of_hypotheses_of_the_limit_is_accepted_and_one_longer_is_refused() -> None:
    one = valid()["hypotheses"][0]
    validate_result(put(["hypotheses"], [one] * LIST_MAX), CATALOGUE)
    assert refusal(put(["hypotheses"], [one] * (LIST_MAX + 1))).startswith("hypotheses")


@pytest.mark.parametrize("name", ["evidence_for", "evidence_against"])
def test_ac12_a_list_of_evidence_of_the_limit_is_accepted_and_one_longer_is_refused(
    name: str,
) -> None:
    path: list[str | int] = ["hypotheses", 0, name]
    validate_result(put(path, [f"E{i}" for i in range(LIST_MAX)]), CATALOGUE)
    longer = put(path, [f"E{i}" for i in range(LIST_MAX + 1)])
    assert refusal(longer).startswith(f"hypotheses.0.{name}")


def test_ac12_a_list_of_additional_causes_longer_than_the_limit_is_refused() -> None:
    longer = put(["additional_causes"], ["IN_TRANSIT"] * (LIST_MAX + 1))
    assert refusal(longer).startswith("additional_causes")


def test_ac12_a_list_of_components_longer_than_the_limit_is_refused() -> None:
    longer = put(["proposed_action", "components"], ["CLAIM"] * (LIST_MAX + 1))
    assert refusal(longer).startswith("proposed_action.components")


@pytest.mark.parametrize("order_id", ["x" * ID_MAX, "ORD-1.2:3_4", "a"])
def test_ac12_an_order_id_of_one_token_up_to_the_limit_is_accepted(order_id: str) -> None:
    validate_result(put(["order_id"], order_id), CATALOGUE)


@pytest.mark.parametrize(
    "order_id",
    ["ORD 1", "ORD{1}", "ORD/1", "ORD\n1", "ORD-é", "", "x" * (ID_MAX + 1), "a<b", "{{ORD}}"],
)
def test_ac12_an_order_id_that_is_not_one_short_token_is_refused(order_id: str) -> None:
    assert refusal(put(["order_id"], order_id)).startswith("order_id")


@pytest.mark.parametrize("name", ["evidence_for", "evidence_against"])
def test_ac12_an_evidence_reference_up_to_two_identifiers_long_is_accepted(name: str) -> None:
    path: list[str | int] = ["hypotheses", 0, name]
    validate_result(put(path, ["e" * REFERENCE_MAX]), CATALOGUE)
    validate_result(put(path, ["x" * ID_MAX + "." + "y" * ID_MAX]), CATALOGUE)


@pytest.mark.parametrize("name", ["evidence_for", "evidence_against"])
@pytest.mark.parametrize(
    "item",
    ["e" * (REFERENCE_MAX + 1), "has space", "a{b", "", "x\ny", "a/b", "é", "{{ref}}", "<b>"],
)
def test_ac12_an_evidence_item_that_is_not_a_token_or_is_too_long_is_refused(
    name: str, item: str
) -> None:
    assert refusal(put(["hypotheses", 0, name], ["SHP-1", item])).startswith(
        f"hypotheses.0.{name}.1"
    )


def test_ac12_a_text_with_markup_is_accepted_at_this_layer() -> None:
    value = put(["explanation", "en"], "<script>alert</script>")
    value["hypotheses"][0]["statement"]["vi"] = "<a href=x>link</a>"
    validate_result(value, CATALOGUE)


# --- the cross-rules of agent-contracts 4 ---------------------------------------------------------


def broken_rules(value: dict[str, Any]) -> set[str]:
    """The cross-rules of agent-contracts 4 that `value` breaks, read straight from the document;
    each two-way rule is split into its two directions. Used to prove that every case below breaks
    its own rule and nothing else."""
    out: set[str] = set()
    cause = value["primary_cause"]
    determination = value["human_determination"]
    action = value["proposed_action"]
    components = action["components"]
    nothing_is_sent = components in ([], ["WAIT"])
    if not value["hypotheses"]:
        out.add("hypotheses_empty")
    if cause not in {h["cause"] for h in value["hypotheses"]}:
        out.add("primary_not_in_hypotheses")
    if cause in value["additional_causes"]:
        out.add("primary_in_additional")
    if len(set(value["additional_causes"])) != len(value["additional_causes"]):
        out.add("additional_repeated")
    if determination["required"] and determination["question"] is None:
        out.add("required_without_question")
    if not determination["required"] and determination["question"] is not None:
        out.add("question_without_required")
    if determination["required"] and value["conclusion_under_all_hypotheses"] is None:
        out.add("required_without_conclusion")
    if len(set(components)) != len(components):
        out.add("components_repeated")
    if "WAIT" in components and len(components) > 1:
        out.add("wait_with_others")
    if not components and cause != "NONE":
        out.add("no_components_with_a_cause")
    if components and cause == "NONE":
        out.add("components_with_cause_none")
    if action["recipient"] == "NONE" and not nothing_is_sent:
        out.add("recipient_none_with_components")
    if action["recipient"] != "NONE" and nothing_is_sent:
        out.add("recipient_with_nothing_sent")
    return out


def with_cause_none(value: dict[str, Any]) -> dict[str, Any]:
    value["primary_cause"] = "NONE"
    value["hypotheses"][0]["cause"] = "NONE"
    return value


def case_hypotheses_empty() -> dict[str, Any]:
    return put(["hypotheses"], [])


def case_primary_not_in_hypotheses() -> dict[str, Any]:
    return put(["hypotheses", 0, "cause"], "FEE_OVERCHARGE")


def case_primary_in_additional() -> dict[str, Any]:
    return put(["additional_causes"], ["COD_NOT_REMITTED"])


def case_additional_repeated() -> dict[str, Any]:
    return put(["additional_causes"], ["IN_TRANSIT", "IN_TRANSIT"])


def case_required_without_question() -> dict[str, Any]:
    value = put(["human_determination"], {"required": True, "question": None})
    value["conclusion_under_all_hypotheses"] = {"vi": "kết luận", "en": "conclusion"}
    return value


def case_question_without_required() -> dict[str, Any]:
    return put(["human_determination"], {"required": False, "question": {"vi": "hỏi", "en": "ask"}})


def case_required_without_conclusion() -> dict[str, Any]:
    return put(["human_determination"], {"required": True, "question": {"vi": "hỏi", "en": "ask"}})


def case_components_repeated() -> dict[str, Any]:
    return put(["proposed_action", "components"], ["CLAIM", "CLAIM"])


def case_wait_with_others() -> dict[str, Any]:
    return put(["proposed_action", "components"], ["WAIT", "CLAIM"])


def case_no_components_with_a_cause() -> dict[str, Any]:
    value = put(["proposed_action", "components"], [])
    value["proposed_action"]["recipient"] = "NONE"
    return value


def case_components_with_cause_none() -> dict[str, Any]:
    return with_cause_none(valid())


def case_recipient_none_with_components() -> dict[str, Any]:
    return put(["proposed_action", "recipient"], "NONE")


def case_recipient_with_no_components() -> dict[str, Any]:
    value = with_cause_none(valid())
    value["proposed_action"]["components"] = []
    return value


def case_recipient_with_wait_only() -> dict[str, Any]:
    return put(["proposed_action", "components"], ["WAIT"])


# Each case with the rules it breaks and the field the error must name. The "hypotheses not empty"
# rule cannot be broken without the primary cause losing its hypothesis, so that case breaks two
# and its error must name `hypotheses`.
CASES: list[tuple[Any, set[str], str]] = [
    (case_hypotheses_empty, {"hypotheses_empty", "primary_not_in_hypotheses"}, "hypotheses"),
    (case_primary_not_in_hypotheses, {"primary_not_in_hypotheses"}, "primary_cause"),
    (case_primary_in_additional, {"primary_in_additional"}, "additional_causes"),
    (case_additional_repeated, {"additional_repeated"}, "additional_causes"),
    (case_required_without_question, {"required_without_question"}, "human_determination"),
    (case_question_without_required, {"question_without_required"}, "human_determination"),
    (
        case_required_without_conclusion,
        {"required_without_conclusion"},
        "conclusion_under_all_hypotheses",
    ),
    (case_components_repeated, {"components_repeated"}, "components"),
    (case_wait_with_others, {"wait_with_others"}, "components"),
    (case_no_components_with_a_cause, {"no_components_with_a_cause"}, "components|primary_cause"),
    (case_components_with_cause_none, {"components_with_cause_none"}, "components|primary_cause"),
    (case_recipient_none_with_components, {"recipient_none_with_components"}, "recipient"),
    (case_recipient_with_no_components, {"recipient_with_nothing_sent"}, "recipient"),
    (case_recipient_with_wait_only, {"recipient_with_nothing_sent"}, "recipient"),
]
CASE_IDS = [case.__name__.removeprefix("case_") for case, _, _ in CASES]


def test_the_result_the_cases_start_from_breaks_no_rule() -> None:
    assert broken_rules(valid()) == set()


@pytest.mark.parametrize(("case", "rules", "field"), CASES, ids=CASE_IDS)
def test_ac13_each_case_breaks_its_own_rule_and_no_other(
    case: Any, rules: set[str], field: str
) -> None:
    assert broken_rules(case()) == rules


@pytest.mark.parametrize(("case", "rules", "field"), CASES, ids=CASE_IDS)
def test_ac13_each_cross_rule_is_refused_with_an_error_that_names_its_field(
    case: Any, rules: set[str], field: str
) -> None:
    assert re.search(field, refusal(case()))


def test_ac13_the_thirteen_rules_are_all_covered() -> None:
    covered = set().union(*(rules for _, rules, _ in CASES))
    assert len(covered) == 13


def accepted_variants() -> list[tuple[str, dict[str, Any]]]:
    nothing = with_cause_none(valid())
    nothing["proposed_action"].update({"components": [], "recipient": "NONE"})
    waiting = put(["proposed_action", "components"], ["WAIT"])
    waiting["proposed_action"]["recipient"] = "NONE"
    conclusion_without_question = put(
        ["conclusion_under_all_hypotheses"], {"vi": "kết luận", "en": "conclusion"}
    )
    asked = put(["human_determination"], {"required": True, "question": {"vi": "hỏi", "en": "ask"}})
    asked["conclusion_under_all_hypotheses"] = {"vi": "kết luận", "en": "conclusion"}
    two = put(["proposed_action", "components"], ["BOOK_CORRECTION", "CLAIM"])
    two["proposed_action"]["recipient"] = "INTERNAL"
    return [
        ("nothing to do: cause NONE, no component, recipient NONE", nothing),
        ("a wait alone with recipient NONE", waiting),
        ("a conclusion without a question", conclusion_without_question),
        ("a question with its conclusion", asked),
        ("two distinct components", two),
        ("other causes that differ from the primary", put(["additional_causes"], ["IN_TRANSIT"])),
    ]


VARIANTS = accepted_variants()


@pytest.mark.parametrize("value", [v for _, v in VARIANTS], ids=[n for n, _ in VARIANTS])
def test_ac13_a_result_that_keeps_every_rule_is_accepted(value: dict[str, Any]) -> None:
    assert broken_rules(value) == set()
    validate_result(value, CATALOGUE)


def test_ac13_a_catalogue_cause_for_a_result_with_undetermined_as_primary_is_accepted() -> None:
    value = put(["primary_cause"], "UNDETERMINED")
    value["hypotheses"][0]["cause"] = "UNDETERMINED"
    validate_result(value, CATALOGUE)


# --- the message of the ValueError (agent-contracts 4) --------------------------------------------


@pytest.mark.parametrize(
    ("path", "value", "start"),
    [
        (["proposed_action", "recipient"], "NOBODY", "proposed_action.recipient"),
        (["proposed_action", "owner_team"], "nobody", "proposed_action.owner_team"),
        (["proposed_action", "components"], ["TELEPORT"], "proposed_action.components.0"),
        (["hypotheses", 0, "status"], "MAYBE", "hypotheses.0.status"),
        (
            ["hypotheses", 1, "evidence_against"],
            ["ok", "bad token"],
            "hypotheses.1.evidence_against.1",
        ),
        (["explanation", "en"], _MISSING, "explanation.en"),
        (["proposed_action", "draft", "bonus"], 1, "proposed_action.draft.bonus"),
        (["bonus"], 1, "bonus"),
        (["human_determination", "required"], "no", "human_determination.required"),
        (["order_id"], 5, "order_id"),
        (["additional_causes"], ["NOT_A_CAUSE"], "additional_causes.0"),
        (["hypotheses", 1, "cause"], "NOT_A_CAUSE", "hypotheses.1.cause"),
    ],
)
def test_ac14_the_error_starts_with_the_dotted_path_of_the_field(
    path: list[str | int], value: object, start: str
) -> None:
    assert refusal(put(path, value)).startswith(start)


def test_ac14_a_cause_outside_the_given_list_is_named_by_its_path() -> None:
    without_in_transit = [c for c in CATALOGUE if c != "IN_TRANSIT"]
    assert refusal(valid(), without_in_transit).startswith("hypotheses.1.cause")
    with_other = put(["additional_causes"], ["FEE_OVERCHARGE"])
    without_fee = [c for c in CATALOGUE if c != "FEE_OVERCHARGE"]
    assert refusal(with_other, without_fee).startswith("additional_causes.0")


def test_ac14_the_primary_cause_outside_the_given_list_is_named_by_its_path() -> None:
    only = [c for c in CATALOGUE if c not in ("COD_NOT_REMITTED",)]
    assert refusal(valid(), only).startswith(("primary_cause", "hypotheses.0.cause"))


def test_ac14_undetermined_is_always_a_valid_cause_whatever_the_list() -> None:
    value = put(["primary_cause"], "UNDETERMINED")
    value["hypotheses"][0]["cause"] = "UNDETERMINED"
    validate_result(value, ["IN_TRANSIT"])


def test_a_result_with_every_field_missing_is_a_value_error_naming_a_field() -> None:
    assert refusal({}).startswith(
        (
            "order_id",
            "primary_cause",
            "additional_causes",
            "confidence",
            "hypotheses",
            "conclusion_under_all_hypotheses",
            "human_determination",
            "explanation",
            "proposed_action",
        )
    )
