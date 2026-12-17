"""The prompt engineering document: `mra prompt-document --out <folder>` and the committed
`docs/generated/prompt-engineering.generated.md`.

The document is built from the code, so these tests hold it to the code: the committed file equals
a fresh generation, two generations are the same bytes, and every parameter, rule, tool, schema
kind and failure class the code has appears in it. The command is driven through `mra.cli.main`;
every file is written under pytest's own folder.
"""

import csv
import dataclasses
import inspect
import re
from enum import StrEnum
from pathlib import Path
from types import SimpleNamespace
from typing import cast

import pytest

from mra.agent.investigator import _first_message, _re_ask
from mra.agent.prompt import MARKER_CAUSES, MARKER_POLICY, PROMPT_PATH, render_policy
from mra.agent.schema import COMPONENTS, CauseCode, SchemaKind
from mra.agent.tools import TOOL_DEFINITIONS
from mra.agent.types import FailureClass
from mra.batch.case import EscalationReason, Shown
from mra.batch.run import StopReason
from mra.cli import main, prompt_document_text
from mra.core.params import DEFAULT_AGENT_PARAMS, DEFAULT_PARAMS, AgentParams
from mra.core.records import OrderId
from mra.core.scope import MerchantScope
from mra.guard import checker
from mra.guard.checker import RULE_SEVERITY, Rule
from mra.prompt_document import (
    FILE_NAME,
    _comments,
    rule_descriptions,
    rule_issue_codes,
    stop_reason_paths,
    tool_error_codes,
)
from tests.core.measures_support import GENERATED, MINI

DOCUMENT = prompt_document_text()


def run_command(argv: list[str], capsys: pytest.CaptureFixture[str]) -> tuple[int, str, str]:
    capsys.readouterr()
    code = main(argv)
    captured = capsys.readouterr()
    return code, captured.out, captured.err


def test_the_committed_file_equals_what_the_code_generates() -> None:
    committed = (GENERATED / FILE_NAME).read_bytes()
    assert DOCUMENT.encode("utf-8") == committed, (
        f"docs/generated/{FILE_NAME} differs from the code; run `npm run gen:prompt-document` "
        "and commit the result"
    )


def test_the_file_is_named_as_the_design_names_it() -> None:
    assert FILE_NAME == "prompt-engineering.generated.md"


def test_two_generations_are_byte_identical() -> None:
    assert prompt_document_text() == prompt_document_text() == DOCUMENT


def test_the_command_writes_the_file_and_prints_one_line(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    out = tmp_path / "generated"
    code, stdout, stderr = run_command(["prompt-document", "--out", str(out)], capsys)
    assert code == 0, stderr
    assert stdout == f"PROMPT DOCUMENT WRITTEN: {FILE_NAME}\n"
    assert (out / FILE_NAME).read_text(encoding="utf-8") == DOCUMENT
    assert [path.name for path in out.iterdir()] == [FILE_NAME]


def test_every_agent_parameter_appears() -> None:
    for item in dataclasses.fields(AgentParams):
        param = getattr(DEFAULT_AGENT_PARAMS, item.name)
        assert f"`{item.name}`" in DOCUMENT, item.name
        assert param.source in DOCUMENT, item.name


def test_every_checker_rule_appears_with_its_severity_and_its_own_description() -> None:
    for rule in Rule:
        assert f"| `{rule.value}` | {RULE_SEVERITY[rule].value} |" in DOCUMENT, rule


def test_every_rule_has_a_description_of_its_own() -> None:
    descriptions = rule_descriptions()
    assert set(descriptions) == {rule.value for rule in Rule}
    assert all(text.strip() for text in descriptions.values())
    assert len(set(descriptions.values())) == len(descriptions)
    for text in descriptions.values():
        assert text in DOCUMENT


def test_every_rule_has_an_issue_code_in_the_document() -> None:
    codes = rule_issue_codes(inspect.getsource(checker))
    for rule in Rule:
        assert codes[rule.name], rule
        for code in codes[rule.name]:
            assert f"`{code}`" in DOCUMENT, code


def test_the_document_holds_no_tuple_notation() -> None:
    assert "('" not in DOCUMENT
    assert "((" not in DOCUMENT


def test_every_failure_class_and_stop_reason_shows_its_comment() -> None:
    for members in (FailureClass, StopReason):
        for name, note in _comments(members).items():
            assert note in DOCUMENT, name
        assert len(_comments(members)) == len(members)


def test_every_tool_appears_with_its_description() -> None:
    for tool in TOOL_DEFINITIONS:
        assert f"### `{tool.name}`" in DOCUMENT, tool.name
        assert tool.description in DOCUMENT, tool.name


@pytest.mark.parametrize("members", [SchemaKind, FailureClass, EscalationReason, Shown, StopReason])
def test_every_member_of_the_enums_appears(members: type[StrEnum]) -> None:
    for member in members:
        assert f"`{member.name}`" in DOCUMENT, member


def test_every_component_appears() -> None:
    for component in COMPONENTS:
        assert component.value in DOCUMENT, component


def test_the_system_prompt_appears_verbatim() -> None:
    template = PROMPT_PATH.read_text(encoding="utf-8")
    assert MARKER_CAUSES in template
    sent = template.replace(MARKER_POLICY, render_policy())
    assert sent in DOCUMENT


def test_the_first_message_is_what_the_code_builds() -> None:
    stand_in = SimpleNamespace(
        merchant=SimpleNamespace(business_type="BUSINESS_TYPE", channels=("CHANNEL_A", "CHANNEL_B"))
    )
    order = OrderId("ORDER_ID")
    assert _first_message(cast(MerchantScope, stand_in), order, DEFAULT_PARAMS) in DOCUMENT
    assert _re_ask(order) in DOCUMENT


def test_each_example_is_listed_by_title_and_printed_once() -> None:
    template = PROMPT_PATH.read_text(encoding="utf-8")
    part = template.split("## 8.")[1]
    titles = re.findall(r"(?m)^### (.+)$", part)
    assert len(titles) == len(set(titles)) > 0
    examples = DOCUMENT.split("\n## Examples\n")[1].split("\n## Tools\n")[0]
    for title in titles:
        assert f"- {title}\n" in examples, title
    body = re.search(r"```json\n(.*?)\n```", part, re.DOTALL)
    assert body is not None
    assert DOCUMENT.count(body.group(1)) == 1


def test_part_four_is_shown_over_placeholders_only() -> None:
    assert "NAME_VI" in DOCUMENT and "DEFINITION_VI" in DOCUMENT
    assert MARKER_CAUSES in DOCUMENT
    for code in CauseCode:
        assert f"- {code.value} |" in DOCUMENT, code


STOP_SOURCE = """
def investigate_observed():
    for turn in range(1):
        if {reason} == "refusal":
            return FailureClass.REFUSAL
        if {reason} != "end_turn" or not content:
            return FailureClass.BAD_SCHEMA
        if tool_calls == 0:
            return FailureClass.NO_TOOL_CALL
"""


@pytest.mark.parametrize("reason", ["stop_reason", "response.stop_reason"])
def test_the_stop_reason_reader_finds_a_name_and_an_attribute(reason: str) -> None:
    paths = stop_reason_paths(STOP_SOURCE.format(reason=reason))
    assert paths == [
        ("refusal", ["REFUSAL"]),
        ("end_turn", ["BAD_SCHEMA", "NO_TOOL_CALL"]),
    ]


def test_the_stop_reason_reader_raises_when_it_finds_nothing() -> None:
    with pytest.raises(ValueError):
        stop_reason_paths("def investigate_observed():\n    return None\n")


@pytest.mark.parametrize(
    "call", ['CheckIssue(Rule.C2, where, "STRAY")', 'CheckIssue(Rule.C2, where, code="STRAY")']
)
def test_the_issue_code_reader_takes_a_positional_or_a_keyword_code(call: str) -> None:
    assert rule_issue_codes(f"x = {call}\n") == {"C2": ["STRAY"]}


def test_the_issue_code_reader_takes_the_rule_by_keyword_too() -> None:
    assert rule_issue_codes('x = CheckIssue(rule=Rule.C3, field=f, code="DIGIT")\n') == {
        "C3": ["DIGIT"]
    }


@pytest.mark.parametrize("call", ['_tool_error("NOT_FOUND", "m")', '_tool_error(code="NOT_FOUND")'])
def test_the_tool_error_reader_takes_a_positional_or_a_keyword_code(call: str) -> None:
    assert tool_error_codes(f"x = {call}\n") == ["NOT_FOUND"]


def test_the_tool_error_reader_raises_when_it_finds_nothing() -> None:
    with pytest.raises(ValueError):
        tool_error_codes("x = other_error('NOT_FOUND')\n")


def test_the_document_names_no_order_or_merchant_of_the_mini_fixture() -> None:
    identifiers: set[str] = set()
    for name, column in (("sales_orders.csv", "order_id"), ("merchants.csv", "merchant_id")):
        with (MINI / "data" / name).open(encoding="utf-8-sig", newline="") as handle:
            identifiers |= {row[column] for row in csv.DictReader(handle)}
    assert identifiers
    for identifier in identifiers:
        assert identifier not in DOCUMENT, identifier
    assert not re.search(r"\b(?:ORD|MCH)-[0-9]", DOCUMENT)


def test_the_document_holds_no_date_path_or_product_name() -> None:
    assert not re.search(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T", DOCUMENT)
    assert "/home/" not in DOCUMENT
    assert "REVIA" not in DOCUMENT


def test_the_command_refuses_a_link_as_the_folder(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    real = tmp_path / "real"
    real.mkdir()
    link = tmp_path / "link"
    link.symlink_to(real)
    code, stdout, stderr = run_command(["prompt-document", "--out", str(link)], capsys)
    assert code == 3
    assert stderr.startswith("error:")
    assert "WRITTEN" not in stdout
    assert list(real.iterdir()) == []


def test_the_command_refuses_a_file_as_the_folder(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    not_a_folder = tmp_path / "file"
    not_a_folder.write_bytes(b"keep\n")
    code, _, stderr = run_command(["prompt-document", "--out", str(not_a_folder)], capsys)
    assert code == 3
    assert stderr.startswith("error:")
    assert not_a_folder.read_bytes() == b"keep\n"


def test_the_command_refuses_a_linked_target_and_writes_nothing_through_it(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    out = tmp_path / "generated"
    out.mkdir()
    victim = tmp_path / "victim.txt"
    victim.write_bytes(b"not a document\n")
    (out / FILE_NAME).symlink_to(victim)
    code, _, stderr = run_command(["prompt-document", "--out", str(out)], capsys)
    assert code == 3
    assert stderr.startswith("error:")
    assert victim.read_bytes() == b"not a document\n"
    assert (out / FILE_NAME).is_symlink()


def test_the_command_refuses_a_folder_in_the_place_of_the_file(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    out = tmp_path / "generated"
    (out / FILE_NAME).mkdir(parents=True)
    code, _, stderr = run_command(["prompt-document", "--out", str(out)], capsys)
    assert code == 3
    assert stderr.startswith("error:")
    assert (out / FILE_NAME).is_dir()
