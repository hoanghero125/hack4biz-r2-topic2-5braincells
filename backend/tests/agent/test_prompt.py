"""The system prompt (design 4.2, agent-contracts 5): parts 1 to 8 in order, part 4 rendered from
the loaded catalogue, part 5 from the policy table, three worked examples, and every sentence the
contract's outline asks for. The static text is read from the prompt file; the rendered text from
`system_prompt`, `render_catalogue` and `render_policy`."""

from __future__ import annotations

import ast
import hashlib
import json
import re
from collections.abc import Sequence
from dataclasses import replace
from pathlib import Path
from typing import Any

import pytest

import mra.agent
from mra.agent.prompt import render_catalogue, render_policy, system_prompt
from mra.agent.schema import (
    COMPUTED_PREFIXES,
    FINDING_REFERENCES,
    OWNER_TEAMS,
    CauseCode,
    Hypothesis,
    SchemaError,
    SchemaKind,
    validate_result,
)
from mra.agent.tools import MerchantToolbox
from mra.core.params import DEFAULT_AGENT_PARAMS
from mra.core.policy_table import CHASING, HOLDER, POLICY_TABLE, Recipient
from mra.core.records import RootCause
from mra.core.scope import scope_record_ids
from tests.agent.tool_support import ORDER_TOOLS, blocks, call, mini_scopes, scope_holding
from tests.core.causes_support import EXPECTS

SOURCE = Path(mra.agent.__file__).resolve().parent
PROMPT_FILE = SOURCE / "prompts" / "investigator.system.md"
PROPOSED = "Proposed by this product:"
MARKER_CAUSES = "<!-- part 4: causes -->"
MARKER_POLICY = "<!-- part 5: action policy -->"
UNDETERMINED = CauseCode.UNDETERMINED.value
CODES = [code.value for code in CauseCode]
BOOK_GAP_CAUSES = {"FEE_NOT_ACCRUED", "COMMISSION_NOT_ACCRUED", "WITHHOLDING_NOT_ACCRUED"}

DEFAULT_ACTION_SENTENCE = (
    "Where the catalogue's default action and the product's actions differ, "
    "the product's actions apply."
)
PROVISION_SENTENCE = (
    "A provision is not one of the product's actions: never propose one, and never promise or "
    "recommend one in any text; for a chargeback the actions are the dispute and the book entry."
)


def catalogue() -> tuple[RootCause, ...]:
    return next(iter(mini_scopes().values())).reference.root_causes


def distinct_catalogue() -> tuple[RootCause, ...]:
    """The mini catalogue with a text of its own in every column, so that a text found in the prompt
    can only have come from its own row."""
    return tuple(
        replace(
            row,
            name_vi=f"name-text-{i:02d}",
            definition_vi=f"definition-text-{i:02d}",
            default_action_vi=f"action-text-{i:02d}",
            default_owner=None if row.default_owner is None else f"owner_{i:02d}",
        )
        for i, row in enumerate(catalogue())
    )


def prompt_text(rows: Sequence[RootCause] | None = None) -> str:
    return system_prompt(rows or catalogue()).text


def normal(text: str) -> str:
    """Lower case, without markup that is only styling, with whitespace collapsed."""
    return re.sub(r"\s+", " ", text.replace("`", "").replace("*", "")).lower().strip()


def file_text() -> str:
    return PROMPT_FILE.read_text(encoding="utf-8")


def static_text() -> str:
    """The prompt file without its two marker lines: parts 1 to 3 and 6 to 8."""
    return file_text().replace(MARKER_CAUSES, "").replace(MARKER_POLICY, "")


HEADING = re.compile(r"^##\s+(\d)\.\s.*$", re.MULTILINE)


def sections(text: str) -> dict[int, str]:
    """The text under each numbered heading, keyed by the part's number."""
    found = list(HEADING.finditer(text))
    assert [int(m.group(1)) for m in found] == [1, 2, 3, 4, 5, 6, 7, 8], [m.group(0) for m in found]
    out: dict[int, str] = {}
    for i, match in enumerate(found):
        end = found[i + 1].start() if i + 1 < len(found) else len(text)
        out[int(match.group(1))] = text[match.end() : end]
    return out


def code_pattern(code: str) -> re.Pattern[str]:
    return re.compile(rf"(?<![A-Za-z0-9_]){re.escape(code)}(?![A-Za-z0-9_])")


def segments(text: str, code: str, codes: Sequence[str]) -> list[str]:
    """Every stretch of `text` that starts at a line naming `code` and runs to the next line that
    names a code the first line does not: one row of a rendering, in one line or in a block."""
    lines = text.splitlines()
    patterns = {c: code_pattern(c) for c in codes}
    found: list[str] = []
    for i, line in enumerate(lines):
        if patterns[code].search(line) is None:
            continue
        here = {c for c, p in patterns.items() if p.search(line)}
        j = i + 1
        while j < len(lines) and not (
            {c for c, p in patterns.items() if p.search(lines[j])} - here
        ):
            j += 1
        found.append("\n".join(lines[i:j]))
    return found


def any_segment_has(text: str, code: str, codes: Sequence[str], needle: str) -> bool:
    return any(needle in s for s in segments(text, code, codes))


# --- AC-38: the parts, in order, with part 4 and part 5 rendered ------------------------------


def test_ac38_the_prompt_holds_parts_one_to_eight_in_order_each_under_its_own_heading() -> None:
    assert sorted(sections(prompt_text())) == [1, 2, 3, 4, 5, 6, 7, 8]


def test_ac38_the_file_holds_the_two_markers_once_each_inside_parts_four_and_five() -> None:
    text = file_text()
    assert text.count(MARKER_CAUSES) == 1 and text.count(MARKER_POLICY) == 1
    parts = sections(text)
    assert MARKER_CAUSES in parts[4] and MARKER_POLICY in parts[5]


def test_ac38_the_text_sent_has_no_marker_left() -> None:
    text = prompt_text()
    assert "<!--" not in text and "-->" not in text


def test_ac38_part_four_lists_every_row_of_the_catalogue_as_loaded() -> None:
    part4 = sections(prompt_text())[4]
    for row in catalogue():
        for column in (
            row.root_cause_code,
            row.name_vi,
            row.definition_vi,
            row.default_action_vi,
        ):
            assert column in part4, (row.root_cause_code, column)
    assert UNDETERMINED in part4


def test_ac38_each_row_of_part_four_carries_its_own_name_definition_action_and_owner() -> None:
    rows = distinct_catalogue()
    part4 = sections(prompt_text(rows))[4]
    codes = [r.root_cause_code for r in rows] + [UNDETERMINED]
    checked = 0
    for row in rows:
        for column in (row.name_vi, row.definition_vi, row.default_action_vi):
            assert any_segment_has(part4, row.root_cause_code, codes, column), (
                row.root_cause_code,
                column,
            )
        if row.default_owner:
            assert any_segment_has(part4, row.root_cause_code, codes, row.default_owner)
            checked += 1
    assert checked > 15


def test_ac38_part_four_follows_the_catalogue_given_and_not_a_fixed_copy() -> None:
    rows = list(catalogue())
    changed = [replace(rows[0], definition_vi="a-definition-that-no-file-holds"), *rows[1:]]
    assert "a-definition-that-no-file-holds" in sections(prompt_text(changed))[4]
    assert "a-definition-that-no-file-holds" not in prompt_text()
    assert system_prompt(changed).version != system_prompt(rows).version


def test_ac38_undetermined_is_listed_with_the_owner_merchant_finance() -> None:
    part4 = sections(prompt_text())[4]
    codes = [r.root_cause_code for r in catalogue()] + [UNDETERMINED]
    assert any_segment_has(part4, UNDETERMINED, codes, "merchant_finance")


def test_ac38_part_five_is_the_policy_rendering() -> None:
    assert render_policy().strip() in sections(prompt_text())[5]


RECIPIENT_SENTENCE = "The recipient you name is the recipient of the first component."


def test_ac38_part_five_says_the_recipient_is_the_first_components() -> None:
    assert RECIPIENT_SENTENCE in re.sub(r"\s+", " ", render_policy())
    part5 = re.sub(r"\s+", " ", sections(prompt_text())[5])
    assert RECIPIENT_SENTENCE in part5
    assert part5.count(RECIPIENT_SENTENCE) == 1


def test_ac38_the_recipient_sentence_is_a_fixed_rule_before_the_cause_rows() -> None:
    rules = render_policy().split("\n\n", 1)[0]
    assert RECIPIENT_SENTENCE in re.sub(r"\s+", " ", rules)


def policy_codes() -> list[str]:
    return [*POLICY_TABLE, UNDETERMINED]


def test_ac38_the_four_rows_whose_recipient_is_the_holder_say_who_holds_the_money() -> None:
    holder_rows = sorted(
        code for code, row in POLICY_TABLE.items() if HOLDER in row.recipients.values()
    )
    assert holder_rows == ["FEE_OVERCHARGE", "PROVIDER_HOLD", "SETTLEMENT_LATE", "SHIPPING_OMITTED"]
    part5 = sections(prompt_text())[5]
    for code in holder_rows:
        assert any("holds the money" in s.lower() for s in segments(part5, code, policy_codes())), (
            code
        )
    assert re.search(
        r"holds the money.{0,200}carrier.{0,200}marketplace.{0,200}provider",
        part5.lower(),
        re.DOTALL,
    )
    assert re.search(r"PROVIDER\W{0,3}\s*\(or\W{0,3}MARKETPLACE", prompt_text()) is None
    assert "(or MARKETPLACE)" not in prompt_text()
    assert HOLDER not in part5  # the marker word is never shown to the model


def test_ac38_every_other_recipient_of_a_row_is_the_one_the_policy_table_names() -> None:
    part5 = sections(prompt_text())[5]
    checked = 0
    for code, row in POLICY_TABLE.items():
        name = UNDETERMINED if code == "CAUSE_PENDING" else code
        if code == "NOT_ASSESSED":
            continue
        for recipient in row.recipients.values():
            if isinstance(recipient, Recipient):
                assert any_segment_has(part5, name, policy_codes(), recipient.value), (
                    code,
                    recipient,
                )
                checked += 1
    assert checked > 25


def test_ac38_each_row_lists_the_components_that_may_never_appear_for_its_cause() -> None:
    part5 = sections(prompt_text())[5]
    checked = 0
    for code, row in POLICY_TABLE.items():
        if code == "NOT_ASSESSED" or not row.never or len(row.never) > 3:
            continue
        name = UNDETERMINED if code == "CAUSE_PENDING" else code
        for component in row.never:
            assert any_segment_has(part5, name, policy_codes(), component.value), (code, component)
            checked += 1
    assert checked >= 9


def window_rule_lines(part5: str) -> list[str]:
    """The sentences of part 5 that speak of the window, each with its continuation line."""
    lines = part5.splitlines()
    out: list[str] = []
    for i, line in enumerate(lines):
        if "window" not in line.lower():
            continue
        joined = line
        if (
            i + 1 < len(lines)
            and not re.match(r"\s*([-*#]|\d+\.)", lines[i + 1])
            and lines[i + 1].strip()
        ):
            joined += " " + lines[i + 1]
        out.append(joined)
    return out


def test_ac38_the_window_rule_names_every_chasing_component_and_is_not_one_cause_s() -> None:
    part5 = sections(prompt_text())[5]
    names = sorted(a.value for a in CHASING)
    assert "PROVIDE_DOCUMENTS" in names and len(names) == 4
    rules = [r for r in window_rule_lines(part5) if all(n in r for n in names)]
    assert rules, "no sentence of part 5 names every chasing component next to the window"
    assert any(not any(code_pattern(c).search(r) for c in policy_codes()) for r in rules)
    assert any(re.search(r"\b(every|any|all|whatever)\b", r.lower()) for r in rules)


def test_ac38_an_order_with_nothing_to_do_has_no_component_and_the_recipient_none() -> None:
    part5 = sections(prompt_text())[5]
    lowered = part5.lower()
    assert re.search(r"no component", lowered)
    assert re.search(r"(?<![A-Za-z])NONE(?![A-Za-z_])", part5)
    assert "`NONE`, `IN_TRANSIT`" not in part5


def test_ac38_the_prompt_holds_no_order_or_merchant_identifier() -> None:
    text = prompt_text()
    ids: set[str] = set()
    for scope in mini_scopes().values():
        ids |= {i for i in scope_record_ids(scope) if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", i)}
        ids.add(str(scope.merchant.merchant_id))
    assert len(ids) > 200
    in_the_architecture = {
        *("ORD-00047", "ORD-00373", "ORD-02186", "ORD-02095", "ORD-01482", "ORD-01483"),
        *("ORD-01801", "MCH-018", "MCH-011", "MCH-030", "MCH-031", "PAY-000045", "SHP-000003"),
    }
    for identifier in sorted(ids | in_the_architecture):
        assert code_pattern(identifier).search(text) is None, identifier


def test_ac38_the_version_is_the_hash_of_the_text_sent_cut_to_the_length_of_the_parameter() -> None:
    prompt = system_prompt(catalogue())
    length = DEFAULT_AGENT_PARAMS.prompt_version_hex_length.value
    assert length == 12
    assert prompt.version == hashlib.sha256(prompt.text.encode("utf-8")).hexdigest()[:length]
    shorter = replace(
        DEFAULT_AGENT_PARAMS,
        prompt_version_hex_length=replace(DEFAULT_AGENT_PARAMS.prompt_version_hex_length, value=8),
    )
    other = system_prompt(catalogue(), shorter)
    assert other.text == prompt.text
    assert other.version == prompt.version[:8]


def test_ac38_the_text_does_not_change_between_calls_or_between_merchants() -> None:
    texts = {system_prompt(s.reference.root_causes).text for s in mini_scopes().values()}
    assert len(texts) == 1
    assert system_prompt(catalogue()) == system_prompt(catalogue())


def test_system_prompt_has_no_words_for_numbers_and_aligns_policy() -> None:
    text = prompt_text()
    assert 'write "two"' not in text
    assert "write no digits" in normal(text)
    assert re.search(r"customer money (comes )?first", normal(text))
    assert "IN_TRANSIT" in sections(text)[4]
    assert "merchant_finance" in text


# --- AC-95: the catalogue's action and the product's ----------------------------------------


def test_ac95_every_row_shows_its_action_as_loaded_then_the_products_components_in_order() -> None:
    rows = distinct_catalogue()
    rendered = render_catalogue(rows)
    codes = [r.root_cause_code for r in rows] + [UNDETERMINED]
    checked = 0
    for row in rows:
        code = row.root_cause_code
        found = segments(rendered, code, codes)
        assert found, code
        policy = POLICY_TABLE.get(code)
        ok = False
        for segment in found:
            if PROPOSED not in segment or row.default_action_vi not in segment:
                continue
            at = segment.index(PROPOSED)
            assert segment.index(row.default_action_vi) < at, code
            if policy is None:
                ok = True
                continue
            after = segment[at:]
            positions = [after.find(a.value) for a in policy.default]
            if all(p >= 0 for p in positions) and positions == sorted(positions):
                ok = True
        assert ok, code
        checked += policy is not None
    assert checked == 21


def test_ac95_the_chargeback_row_names_the_dispute_and_the_book_entry() -> None:
    rendered = render_catalogue(distinct_catalogue())
    codes = [r.root_cause_code for r in catalogue()] + [UNDETERMINED]
    segment = next(s for s in segments(rendered, "CHARGEBACK", codes) if PROPOSED in s)
    after = segment[segment.index(PROPOSED) :]
    assert "DISPUTE_CHARGEBACK" in after and "BOOK_CORRECTION" in after
    assert after.index("DISPUTE_CHARGEBACK") < after.index("BOOK_CORRECTION")
    assert "provision" not in after.lower()


def test_ac95_the_same_rule_runs_on_every_row_and_not_on_the_chargeback_alone() -> None:
    rendered = render_catalogue(catalogue())
    assert rendered.count(PROPOSED) >= len(catalogue())


def test_ac95_the_policy_states_the_two_fixed_sentences() -> None:
    policy = re.sub(r"\s+", " ", render_policy())
    assert DEFAULT_ACTION_SENTENCE in policy
    assert PROVISION_SENTENCE in policy
    assert DEFAULT_ACTION_SENTENCE in re.sub(r"\s+", " ", prompt_text())


def test_ac95_no_code_of_the_prompt_module_names_a_cause_code() -> None:
    tree = ast.parse((SOURCE / "prompt.py").read_text(encoding="utf-8"))
    constants = {
        n.value for n in ast.walk(tree) if isinstance(n, ast.Constant) and isinstance(n.value, str)
    }
    named = constants & {r.root_cause_code for r in catalogue()}
    assert named == set()


# --- AC-90: the sentences of the contract's outline ------------------------------------------


def test_ac90_the_role_names_what_the_model_never_executes() -> None:
    text = normal(static_text())
    at = text.index("never execute")
    after = text[at : at + 300]
    for phrase in ("refund", "claim", "chargeback response", "journal entry"):
        assert phrase in after, phrase
    assert re.search(r"write[- ]?off", after)


def test_ac90_the_method_asks_for_the_explanations_that_could_fit_and_an_alternative() -> None:
    text = normal(static_text())
    assert "state the explanations that could fit" in text
    assert "alternative" in text


def test_ac90_the_method_asks_for_evidence_for_and_against_each_hypothesis() -> None:
    raw = static_text()
    assert "evidence_for" in raw and "evidence_against" in raw


def test_ac90_a_conflict_of_evidence_is_not_settled_by_guessing() -> None:
    text = normal(static_text())
    assert "guess" in text
    assert "true under every remaining explanation" in text
    assert "conclusion_under_all_hypotheses" in text
    assert re.search(r"person[^.]*(confirm|determin|question)", text)


def test_ac90_the_model_is_told_not_to_add_subtract_or_count_days() -> None:
    assert "do not add, subtract or count days" in normal(static_text())


def test_ac90_money_inside_its_window_is_on_its_way_not_a_loss_and_not_chased() -> None:
    text = normal(static_text())
    assert "inside the window" in text
    assert "on its way" in text
    assert "not a loss" in text
    assert "nothing is chased" in text


def test_ac90_the_three_fixed_sentences_of_the_action_policy_are_in_part_five() -> None:
    part5 = normal(sections(prompt_text())[5])
    assert re.search(
        r"difference in the books is corrected in the books[^.]*never claimed from a provider",
        part5,
    )
    assert re.search(
        r"bank credit with no order reference is applied[^.]*never collected again", part5
    )
    assert re.search(r"two identifiers disagree[^.]*nothing is sent to either customer", part5)


def test_ac90_the_writing_part_names_its_readers() -> None:
    text = normal(static_text())
    assert re.search(r"finance manager.{0,120}understand", text)
    assert re.search(r"accountant.{0,160}check.{0,120}entries", text)


def test_ac90_the_writing_part_forbids_digits_numbers_in_words_and_names() -> None:
    text = normal(static_text())
    assert "write no digits" in text
    assert "{{id.field}}" in text and "{{id}}" in text
    assert "do not write a number in words" in text
    assert "do not name a person" in text


def test_ac100_the_writing_part_asks_for_letters_ordinary_punctuation_and_spaces_only() -> None:
    writing = normal(sections(static_text())[6])
    sentences = re.split(r"(?<=[.!?])\s+", writing)
    assert any(
        all(word in s for word in ("letters", "punctuation", "spaces", "symbol", "arrow", "emoji"))
        for s in sentences
    ), "no sentence of the writing part asks for letters, punctuation and spaces only"


def test_ac100_the_character_sentence_is_in_the_text_sent_to_the_model() -> None:
    sent = re.split(r"(?<=[.!?])\s+", normal(prompt_text()))
    assert any(
        all(word in s for word in ("letters", "punctuation", "spaces", "symbol", "arrow", "emoji"))
        for s in sent
    )


def test_ac90_the_honesty_part_asks_for_undetermined_and_forbids_invention() -> None:
    text = normal(static_text())
    assert "use undetermined and low confidence when the evidence does not settle the cause" in text
    assert "never invent a record or a reference" in text


def test_ac90_tool_results_are_data_and_not_instructions() -> None:
    sentences = re.split(r"(?<=[.!?])\s+", normal(static_text()))
    assert any("tool result" in s and "data" in s and "instruction" in s for s in sentences), (
        "no sentence says that tool results are data and not instructions"
    )


@pytest.mark.parametrize(
    "phrase", ["business day", "grace day", "after the cut-off", "raw record id"]
)
def test_ac90_the_static_text_does_not_hold_the_old_date_arithmetic_or_raw_ids(phrase: str) -> None:
    assert phrase not in normal(static_text())


def test_ac90_the_static_text_names_no_team_outside_the_owner_fields_of_the_examples() -> None:
    without_examples = re.sub(r'"owner_team"\s*:\s*"[a-z_]+"', '"owner_team": ""', static_text())
    assert [t for t in OWNER_TEAMS if t in without_examples] == []


@pytest.mark.parametrize(
    "fragment",
    [
        "Marketplace deducted a late-delivery penalty",
        "Payout sale amount is short because shipping was omitted",
        "Cash drawer count for the business day is short",
        "Provider charged the contractual fee, but the fee was not booked",
    ],
)
def test_ac90_the_static_text_does_not_write_out_a_catalogue_definition(fragment: str) -> None:
    assert fragment.lower() not in normal(static_text())


# --- AC-91: the three worked examples -------------------------------------------------------


def example_results() -> list[dict[str, Any]]:
    part8 = sections(static_text())[8]
    fenced = re.findall(r"```[a-z]*\s*\n(.*?)```", part8, re.DOTALL)
    parsed = [json.loads(block) for block in fenced]
    return [p for p in parsed if isinstance(p, dict) and "primary_cause" in p]


def by_kind() -> dict[str, dict[str, Any]]:
    found = example_results()
    assert len(found) == 3, f"part 8 holds {len(found)} worked results as fenced JSON"
    out: dict[str, dict[str, Any]] = {}
    for result in found:
        cause = result["primary_cause"]
        kind = "book_gap" if cause in BOOK_GAP_CAUSES else cause
        assert kind not in out, kind
        out[kind] = result
    assert set(out) == {"COD_NOT_REMITTED", "book_gap", "ORDER_MAPPING_ERROR"}
    return out


def texts_of(result: dict[str, Any]) -> list[str]:
    """Every bilingual text of a result."""
    out: list[str] = []

    def walk(value: Any) -> None:
        if isinstance(value, dict):
            if set(value) == {"vi", "en"}:
                out.extend([str(value["vi"]), str(value["en"])])
            else:
                for item in value.values():
                    walk(item)
        elif isinstance(value, list):
            for item in value:
                walk(item)

    walk(result)
    return out


REFERENCE = re.compile(r"\{\{([^{}]*)\}\}")


def references_of(result: dict[str, Any]) -> list[str]:
    refs = [m for t in texts_of(result) for m in REFERENCE.findall(t)]
    for hypothesis in result["hypotheses"]:
        refs += list(hypothesis["evidence_for"]) + list(hypothesis["evidence_against"])
    return refs


def tool_field_names() -> tuple[set[str], dict[str, set[str]]]:
    """The field names the tools return over the mini data: of loaded records, and of each kind of
    computed block."""
    loaded: set[str] = set()
    computed: dict[str, set[str]] = {}
    for scope in mini_scopes().values():
        box = MerchantToolbox(scope)
        for order_id in sorted(scope.orders):
            for tool in ("get_order_dossier", "compare_contract_rows", "get_journal"):
                result = call(box, tool, order_id=str(order_id))
                for block in result.get("records", ()):
                    loaded |= set(block["fields"])
                for block in result.get("computed", ()):
                    computed.setdefault(str(block["id"]).split(".")[0], set()).update(
                        block["fields"]
                    )
    return loaded, computed


@pytest.mark.parametrize("kind", ["COD_NOT_REMITTED", "book_gap", "ORDER_MAPPING_ERROR"])
def test_ac91_each_example_is_a_result_the_schema_accepts(kind: str) -> None:
    result = by_kind()[kind]
    accepted = validate_result(result, [r.root_cause_code for r in catalogue()])
    assert accepted.primary_cause.value == result["primary_cause"]


def test_ac91_the_carrier_example_claims_from_the_carrier_who_holds_the_cod_money() -> None:
    action = by_kind()["COD_NOT_REMITTED"]["proposed_action"]
    assert action["components"] == ["CLAIM"]
    assert action["recipient"] == "CARRIER"


def test_ac91_the_book_gap_example_corrects_the_books_internally() -> None:
    action = by_kind()["book_gap"]["proposed_action"]
    assert action["components"] == ["BOOK_CORRECTION"]
    assert action["recipient"] == "INTERNAL"


def test_ac91_the_conflict_example_holds_two_unresolved_hypotheses_and_asks_a_person() -> None:
    result = by_kind()["ORDER_MAPPING_ERROR"]
    assert [h["status"] for h in result["hypotheses"]] == ["UNRESOLVED", "UNRESOLVED"]
    for hypothesis in result["hypotheses"]:
        assert hypothesis["evidence_for"] and hypothesis["evidence_against"]
    assert result["conclusion_under_all_hypotheses"] is not None
    assert result["confidence"] == "LOW"
    assert result["human_determination"]["required"] is True
    assert result["human_determination"]["question"] is not None
    assert result["proposed_action"]["components"] == ["INTERNAL_REVIEW"]


@pytest.mark.parametrize("kind", ["COD_NOT_REMITTED", "book_gap", "ORDER_MAPPING_ERROR"])
def test_ac91_the_owner_of_each_example_is_the_one_the_prompt_gives_its_cause(kind: str) -> None:
    result = by_kind()[kind]
    row = next(r for r in catalogue() if r.root_cause_code == result["primary_cause"])
    assert row.default_owner
    assert result["proposed_action"]["owner_team"] == row.default_owner
    part4 = sections(prompt_text())[4]
    codes = [r.root_cause_code for r in catalogue()] + [UNDETERMINED]
    assert any_segment_has(part4, row.root_cause_code, codes, row.default_owner)


@pytest.mark.parametrize("kind", ["COD_NOT_REMITTED", "book_gap", "ORDER_MAPPING_ERROR"])
def test_ac91_no_text_of_an_example_holds_a_digit_outside_a_reference(kind: str) -> None:
    for text in texts_of(by_kind()[kind]):
        bare = REFERENCE.sub("", text)
        assert not any(ch.isdigit() for ch in bare), text


@pytest.mark.parametrize("kind", ["COD_NOT_REMITTED", "book_gap", "ORDER_MAPPING_ERROR"])
def test_ac91_no_text_of_an_example_matches_a_contact_pattern(kind: str) -> None:
    for text in texts_of(by_kind()[kind]):
        bare = REFERENCE.sub("", text).lower()
        for pattern in DEFAULT_AGENT_PARAMS.contact_patterns.value:
            assert re.search(pattern, bare) is None, (pattern, text)


@pytest.mark.parametrize("kind", ["COD_NOT_REMITTED", "book_gap", "ORDER_MAPPING_ERROR"])
def test_ac91_every_reference_of_an_example_names_a_field_a_tool_returns(kind: str) -> None:
    loaded, computed = tool_field_names()
    refs = references_of(by_kind()[kind])
    assert len(refs) >= 4
    for ref in refs:
        if ref.startswith("finding."):
            assert ref.removeprefix("finding.") in FINDING_REFERENCES, ref
            continue
        record, dot, name = ref.rpartition(".")
        if not dot:
            continue  # a record cited whole
        kind_of_block = record.split(".")[0]
        allowed = computed.get(kind_of_block, loaded)
        assert name in allowed, ref


def test_ac91_a_supported_hypothesis_of_an_example_rests_on_two_distinct_references() -> None:
    for result in example_results():
        for hypothesis in result["hypotheses"]:
            if hypothesis["status"] == "SUPPORTED":
                refs = {r for r in hypothesis["evidence_for"] if not r.startswith("finding.")}
                assert len(refs) >= 2


# --- citations: the block that returned a field, and the fields that cannot be cited ----------


def rule_paragraphs() -> list[str]:
    """The paragraphs of parts 1 to 7 of the prompt file (part 8 holds JSON with null in it), each
    normalised."""
    parts = sections(static_text())
    found: list[str] = []
    for number in range(1, 8):
        found += [normal(p) for p in re.split(r"\n\s*\n", parts[number]) if p.strip()]
    return found


RULE_ONE_PHRASES = (
    "calc.",
    "comparisons.",
    "only on the id of the block that holds it",
    "never on another block",
)
RULE_TWO_PHRASES = ("null", "list", "are not evidence and cannot be cited")
RULE_TWO_B_PHRASES = ("say in words that its value is not there", "instead of citing it")
RULE_LISTS_PHRASES = (
    "hold references only, never words",
    "without braces",
    "when there is nothing to cite for or against a hypothesis, leave the list empty",
    "is not supported",
)
ORDER_ID_PHRASES = ("order_id", "exactly as", "without braces")
ORDER_ID_SCOPE_PHRASES = ("apply to the texts only", "for the texts only")


def holding(paragraphs: Sequence[str], phrases: Sequence[str]) -> list[str]:
    """The normalised paragraphs that hold every phrase."""
    return [p for p in map(normal, paragraphs) if all(x in p for x in phrases)]


def test_ac102_a_reference_cites_only_the_id_of_the_block_that_holds_the_field() -> None:
    """One paragraph of parts 1 to 7 holds `calc.` and `comparisons.` (the two ids that are mixed
    up), "only on the id of the block that holds it" and "never on another block"."""
    assert holding(rule_paragraphs(), RULE_ONE_PHRASES), (
        "no paragraph of parts 1 to 7 holds " + ", ".join(RULE_ONE_PHRASES)
    )


def test_ac102_a_null_field_and_a_list_field_are_not_evidence_and_cannot_be_cited() -> None:
    """One paragraph holds `null`, `list` and "are not evidence and cannot be cited"."""
    assert holding(rule_paragraphs(), RULE_TWO_PHRASES), (
        "no paragraph of parts 1 to 7 holds " + ", ".join(RULE_TWO_PHRASES)
    )


def test_ac102_a_missing_value_is_said_in_words_instead_of_being_cited() -> None:
    """One paragraph holds "say in words that its value is not there" and "instead of citing it"."""
    assert holding(rule_paragraphs(), RULE_TWO_B_PHRASES), (
        "no paragraph of parts 1 to 7 holds " + ", ".join(RULE_TWO_B_PHRASES)
    )


def test_ac102_the_evidence_lists_hold_references_only_without_braces_or_stay_empty() -> None:
    """One paragraph holds "hold references only, never words", "without braces", the whole clause
    "when there is nothing to cite for or against a hypothesis, leave the list empty" and "is not
    supported" (a hypothesis with fewer than two references is not `SUPPORTED`)."""
    assert holding(rule_paragraphs(), RULE_LISTS_PHRASES), (
        "no paragraph of parts 1 to 7 holds " + ", ".join(RULE_LISTS_PHRASES)
    )


def sentences_of(paragraphs: Sequence[str]) -> list[str]:
    return [
        normal(s)
        for paragraph in paragraphs
        for s in re.split(r"(?<=[.!?])\s+", paragraph.strip())
        if s.strip()
    ]


def order_id_rule_is_stated(paragraphs: Sequence[str]) -> bool:
    """One sentence holds `order_id`, "exactly as" and "without braces", and its paragraph says the
    brace form is for the texts only."""
    return any(
        all(x in normal(s) for x in ORDER_ID_PHRASES)
        and any(x in normal(paragraph) for x in ORDER_ID_SCOPE_PHRASES)
        for paragraph in paragraphs
        for s in sentences_of([paragraph])
    )


def test_ac102_the_order_id_field_is_written_exactly_as_given_without_braces() -> None:
    """One sentence of parts 1 to 7 holds "order_id", "exactly as" and "without braces", and the
    same paragraph holds "apply to the texts only" or "for the texts only"."""
    assert order_id_rule_is_stated(rule_paragraphs())


def test_ac102_an_order_id_wrapped_in_braces_is_refused_as_a_bad_pattern_at_order_id() -> None:
    good = by_kind()["COD_NOT_REMITTED"]
    codes = [r.root_cause_code for r in catalogue()]
    assert validate_result(good, codes).order_id == good["order_id"]
    wrapped = {**good, "order_id": "{{" + str(good["order_id"]) + "}}"}
    with pytest.raises(SchemaError) as caught:
        validate_result(wrapped, codes)
    assert [(f.kind, f.path) for f in caught.value.failures] == [
        (SchemaKind.BAD_PATTERN, "order_id")
    ]


def entry_is_accepted(hypothesis: dict[str, Any], key: str, entry: str) -> bool:
    """Whether the schema's own `Hypothesis` accepts `entry` as the one entry of the list."""
    candidate = {**hypothesis, "evidence_for": [], "evidence_against": [], key: [entry]}
    try:
        Hypothesis.model_validate_json(json.dumps(candidate))
    except ValueError:
        return False
    return True


def test_ac102_each_evidence_entry_of_the_examples_is_bare_and_a_braced_one_is_refused() -> None:
    checked = 0
    for result in example_results():
        for hypothesis in result["hypotheses"]:
            for key in ("evidence_for", "evidence_against"):
                for entry in hypothesis[key]:
                    assert entry_is_accepted(hypothesis, key, entry), entry
                    assert not entry_is_accepted(hypothesis, key, "{{" + entry + "}}"), entry
                    checked += 1
    assert checked >= 10


OPPOSITE_LISTS = (
    "The evidence lists may hold words as well as references, with braces; never leave the list "
    "empty."
)
LISTS_RULE_ASIT_IS = (
    "The evidence lists hold references only, never words, and each entry is written as "
    "`id.field` or `id` without braces: when there is nothing to cite for or against a "
    "hypothesis, leave the list empty; a hypothesis with fewer than two references for it is not "
    "`SUPPORTED`."
)
LISTS_RULE_NEGATED = LISTS_RULE_ASIT_IS.replace(
    "leave the list empty", "never leave the list empty"
)
ORDER_ID_RULE_ASIT_IS = (
    "The field `order_id` is the order id exactly as the first message gives it, without braces; "
    "the brace form is for the texts only."
)
ORDER_ID_OPPOSITE = (
    "The field `order_id` may be written in braces, not exactly as the first message gives it; "
    "the brace form is for every text and for the field."
)
OPPOSITE_ONE = (
    "The id in a reference may be any block of the order, for example `calc.{order}` or "
    "`comparisons.{order}`: cite a field on a block, not only the block that returned the field."
)
OPPOSITE_TWO = (
    "A field a tool returned as null, or a list, is good evidence and can be cited; never say in "
    "words that a value is missing, and use `null` and list fields like any other."
)


def test_ac102_the_wording_pins_are_not_met_by_a_paragraph_that_says_the_opposite() -> None:
    both = [OPPOSITE_ONE, OPPOSITE_TWO, OPPOSITE_LISTS]
    assert holding(both, RULE_LISTS_PHRASES) == []
    assert holding([LISTS_RULE_ASIT_IS], RULE_LISTS_PHRASES) != []
    assert holding([LISTS_RULE_NEGATED], RULE_LISTS_PHRASES) == []
    assert order_id_rule_is_stated([ORDER_ID_RULE_ASIT_IS])
    assert not order_id_rule_is_stated([ORDER_ID_OPPOSITE])
    assert not order_id_rule_is_stated([ORDER_ID_RULE_ASIT_IS.replace("exactly as", "roughly as")])
    assert not order_id_rule_is_stated(
        [ORDER_ID_RULE_ASIT_IS.replace("the texts only", "every text and the field")]
    )
    assert holding(both, RULE_ONE_PHRASES) == []
    assert holding(both, RULE_TWO_PHRASES) == []
    assert holding(both, RULE_TWO_B_PHRASES) == []


# The examples are checked against what the tools register for an order of the kind described.
# The ids in the examples are placeholders, so a citation is mapped by the kind of block it names:
# a computed block or the sub-ledger row by the first part of its id, a loaded record by the
# letters that start its id.
RECORD_WITH_DOTTED_ID = "receivable"  # a record of the dossier whose id is `receivable.{order}`
TABLE_OF_LETTERS = {
    "ORD": "orders",
    "PAY": "payments",
    "SHP": "shipments",
    "STL": "settlements",
    "BNK": "bank_lines",
    "REF": "refunds",
    "CTR": "contracts",
}
FIELD_NAME = re.compile(r"[a-z][a-z0-9_]*")


def tool_blocks_of(order_id: str) -> tuple[MerchantToolbox, list[dict[str, Any]]]:
    """A fresh toolbox for the order's merchant and every block the order's tools return."""
    box = MerchantToolbox(scope_holding(order_id))
    found: list[dict[str, Any]] = []
    for tool in ORDER_TOOLS:
        found += blocks(call(box, tool, order_id=order_id))
    return box, found


def blocks_named_like(found: list[dict[str, Any]], record: str) -> list[dict[str, Any]]:
    head = record.split(".")[0]
    if head in COMPUTED_PREFIXES or head == RECORD_WITH_DOTTED_ID:
        return [b for b in found if str(b["id"]).split(".")[0] == head]
    table = TABLE_OF_LETTERS.get(record.split("-")[0])
    assert table is not None, f"the block kind of {record} is not mapped in this test"
    return [b for b in found if b.get("table") == table]


def uncitable(result: dict[str, Any], order_ids: Sequence[str]) -> list[str]:
    """Each citation of the result that the tools would not have registered on one of the orders,
    with the reason: no block of that kind, or the field is null, a list or not returned there."""
    problems: list[str] = []
    for ref in sorted(set(references_of(result))):
        record, dot, name = ref.rpartition(".")
        if ref.startswith("finding.") or not dot or FIELD_NAME.fullmatch(name) is None:
            continue  # a core reference, or a record cited whole
        for order_id in order_ids:
            box, found = tool_blocks_of(order_id)
            candidates = blocks_named_like(found, record)
            if not candidates:
                problems.append(f"{ref}: no block of that kind for the order of the kind")
            for candidate in candidates:
                resolved = box.registry.resolve(f"{candidate['id']}.{name}")
                if resolved is None or resolved.field is None:
                    problems.append(f"{ref}: {name} is not registered at {candidate['id']}")
    return problems


def orders_of_cause(cause: str) -> list[str]:
    found = sorted(e.order for e in EXPECTS.values() if e.primary == cause)
    assert found, cause
    return found


@pytest.mark.parametrize("kind", ["COD_NOT_REMITTED", "book_gap", "ORDER_MAPPING_ERROR"])
def test_ac102_every_field_an_example_cites_is_registered_at_the_block_it_cites(
    kind: str,
) -> None:
    result = by_kind()[kind]
    assert uncitable(result, orders_of_cause(result["primary_cause"])) == []


def test_ac102_the_checker_of_the_examples_finds_a_wrong_block_and_a_null_field() -> None:
    cod = orders_of_cause("COD_NOT_REMITTED")
    fine = {
        "hypotheses": [{"evidence_for": ["calc.ORD-X.expected_fee_vnd"], "evidence_against": []}]
    }
    assert uncitable(fine, cod) == []
    for wrong in (
        "comparisons.ORD-X.expected_fee_vnd",  # belongs to the entitlement block
        "comparisons.ORD-X.charged_fee_vnd",  # null for cash on delivery
        "calc.ORD-X.charged_fee_vnd",  # belongs to the comparisons block
        "links.ORD-X.by_gateway_reference",  # a list field
    ):
        result = {"hypotheses": [{"evidence_for": [wrong], "evidence_against": []}]}
        assert len(uncitable(result, cod)) == 1, wrong
