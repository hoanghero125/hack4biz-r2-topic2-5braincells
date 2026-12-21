"""The numbers and phrase lists of the agent and the checker live in one block of `core/params.py`
(design 4.1, 4.7; CLAUDE.md, money and dates): each with its value, its kind and a source or a
reason, as integers and strings only. The block is a separate dataclass so the rule parameters, and
the id of a rule run, stay as they are.

The criteria are in `ACCEPTANCE_AGENT.md` in this folder."""

import re
import unicodedata
from dataclasses import fields, is_dataclass
from pathlib import Path

import pytest

from mra.core.params import (
    DEFAULT_AGENT_PARAMS,
    DEFAULT_PARAMS,
    AgentParams,
    Kind,
    Param,
    RuleParams,
)

PARAMS_SOURCE = Path(__file__).resolve().parents[2] / "src" / "mra" / "core" / "params.py"
HEADING = "# --- The agent and the checker (design 4.1, 4.7, agent-contracts 1, 2) ---"

# name, value, kind: the scalar parameters of `AgentParams`
SCALARS: list[tuple[str, int | str | tuple[tuple[int, int], ...] | tuple[int, int], Kind]] = [
    ("max_model_turns", 8, Kind.OURS),
    ("max_tool_calls", 12, Kind.OURS),
    ("investigation_seconds", 300, Kind.OURS),
    ("request_timeout_seconds", 180, Kind.OURS),
    ("max_tokens_per_request", 16_000, Kind.OURS),
    ("max_output_tokens_per_investigation", 48_000, Kind.OURS),
    ("investigation_id_hex_length", 16, Kind.OURS),
    ("prompt_version_hex_length", 12, Kind.OURS),
    ("result_record_limit", 20, Kind.OURS),
    ("agent_text_max_length", 4_000, Kind.OURS),
    ("list_max_items", 64, Kind.OURS),
    ("effort", "medium", Kind.OURS),
    # the letters a message may hold beyond ASCII: Latin-1 Supplement from U+00C0, Latin Extended-A,
    # Latin Extended-B and Latin Extended Additional
    ("latin_letter_blocks", ((0x00C0, 0x024F), (0x1E00, 0x1EFF)), Kind.BINDING),
    ("printable_ascii", (0x20, 0x7E), Kind.BINDING),  # space to tilde
    ("tokens_per_price_unit", 1_000_000, Kind.OURS),  # the prices are per million tokens
    ("cents_per_dollar", 100, Kind.OURS),
    # a cache write costs 1.25 times the input price; the report states what the stored cost omits
    ("cache_write_bps", 12_500, Kind.OURS),
    # the batch run: the spend cap in cents, the reserve held for each case in flight, the pool
    # size by default and at most, and how many failed cases in a row stop the run
    ("run_budget_cents", 1_500, Kind.OURS),
    ("case_cost_reserve_cents", 150, Kind.OURS),
    ("run_pool_default", 4, Kind.OURS),
    ("run_pool_max", 8, Kind.OURS),
    ("stop_after_failed_cases", 3, Kind.OURS),
    # the evaluation report: z of the 95% interval in hundredths, and the size of a group below
    # which a per-cause figure is marked indicative
    ("eval_interval_z_hundredths", 196, Kind.OURS),
    ("eval_indicative_below_cases", 30, Kind.OURS),
]
# the four parameters that hold the numbers the checker and the smoke report would otherwise write
# inline: integers only
CODE_POINT_AND_UNIT_PARAMETERS = [
    "latin_letter_blocks",
    "printable_ascii",
    "tokens_per_price_unit",
    "cents_per_dollar",
]
LISTS = ["loss_words", "collect_words", "provision_words", "contact_patterns", "typographic_marks"]
# the typographic marks a message may use beyond ASCII and the Latin letters (the en and em
# dashes, the four curly quotes, the ellipsis)
TYPOGRAPHIC_MARKS = {"–", "—", "‘", "’", "“", "”", "…"}
# (model, input, output, cache read): US cents per million tokens, from the published prices in
# docs/research/10-model-cost.md (USD 4.00, 20.00 and 0.20 for the large model, and so on)
MODEL_PRICES = (
    ("claude-haiku-5-5", 10, 50, 1),
    ("claude-sonnet-5-5", 200, 1000, 10),
    ("claude-opus-5-5", 400, 2000, 20),
)
PARAMETERS = [name for name, _, _ in SCALARS] + LISTS + ["model_prices"]

LOSS_WORDS = {
    "loss", "losses", "lost", "lose", "losing", "overdue", "past due", "unpaid", "never paid",
    "missing money", "write off", "written off", "bad debt", "chase", "chasing",
    "file a claim", "make a claim", "mat tien", "bi mat", "da mat", "mat mat", "that thoat",
    "thua lo", "khoan lo", "bi lo", "qua han", "tre han", "no xau", "khong thu duoc",
    "khong thu hoi", "doi tien", "doi no", "khieu nai", "truy thu", "xoa no",
}  # fmt: skip
COLLECT_WORDS = {
    "collect from the customer", "collect from customer", "collect from the buyer",
    "ask the customer to pay", "ask the buyer to pay", "pay again", "charge the customer",
    "charge the buyer", "contact the customer", "contact the buyer",
    "request payment from the customer", "request payment from the buyer", "thu tien khach",
    "thu tien cua khach", "thu tien tu khach", "thu lai tu khach", "yeu cau khach thanh toan",
    "de nghi khach thanh toan", "chuyen khoan lai", "thanh toan lai", "lien he khach",
    "doi khach", "nhac khach",
}  # fmt: skip
PROVISION_WORDS = {
    "provision", "provisions", "provisioning", "make a provision", "set aside a provision",
    "du phong", "lap du phong", "trich lap", "trich lap du phong",
}  # fmt: skip


def fold(text: str) -> str:
    """The folding of design 4.7, in its order: drop format characters, case-fold, decompose, drop
    the combining marks, write the d with a stroke as d, collapse white space."""
    text = "".join(ch for ch in text if unicodedata.category(ch) != "Cf")
    text = unicodedata.normalize("NFKD", text.casefold())
    text = "".join(ch for ch in text if not unicodedata.combining(ch))
    return " ".join(text.replace("đ", "d").split())


def fold_phrase(text: str) -> str:
    """The folding the wording rule reads a phrase in: the folding above, after the three dashes
    are turned into a space. The contact rule keeps the dashes and reads `fold`."""
    for dash in ("-", "–", "—"):
        text = text.replace(dash, " ")
    return fold(text)


# --- the block ------------------------------------------------------------------------------------


def test_ac7_the_agent_parameters_are_a_frozen_dataclass_apart_from_the_rule_parameters() -> None:
    assert is_dataclass(AgentParams)
    assert not issubclass(AgentParams, RuleParams)
    assert AgentParams() == DEFAULT_AGENT_PARAMS
    with pytest.raises(AttributeError):
        DEFAULT_AGENT_PARAMS.max_model_turns = 9  # type: ignore[misc, assignment]


def test_ac7_the_fields_are_exactly_the_parameters_of_the_design() -> None:
    assert {f.name for f in fields(AgentParams)} == set(PARAMETERS)


def test_ac7_no_agent_parameter_is_a_rule_parameter() -> None:
    assert {f.name for f in fields(AgentParams)}.isdisjoint({f.name for f in fields(RuleParams)})
    assert not hasattr(DEFAULT_PARAMS, "max_model_turns")


def test_ac7_the_block_is_appended_after_the_rule_parameters_under_its_heading() -> None:
    source = PARAMS_SOURCE.read_text(encoding="utf-8")
    assert source.count(HEADING) == 1
    assert source.index("DEFAULT_PARAMS = RuleParams()") < source.index(HEADING)
    assert source.index(HEADING) < source.index("class AgentParams")
    assert source.index("class AgentParams") < source.index("DEFAULT_AGENT_PARAMS = AgentParams()")


@pytest.mark.parametrize(("name", "value", "kind"), SCALARS)
def test_ac7_each_scalar_has_its_value_its_kind_and_a_source(
    name: str, value: object, kind: Kind
) -> None:
    param = getattr(DEFAULT_AGENT_PARAMS, name)
    assert isinstance(param, Param)
    assert param.value == value
    assert type(param.value) is type(value)
    assert param.kind is kind
    assert isinstance(param.source, str) and param.source.strip()


@pytest.mark.parametrize("name", LISTS)
def test_ac7_each_phrase_list_is_a_tuple_of_strings_with_a_kind_and_a_source(name: str) -> None:
    param = getattr(DEFAULT_AGENT_PARAMS, name)
    assert isinstance(param, Param)
    assert isinstance(param.value, tuple)
    assert len(param.value) > 0
    assert all(type(item) is str and item.strip() for item in param.value)
    assert len(set(param.value)) == len(param.value)
    assert param.kind is Kind.OURS
    assert isinstance(param.source, str) and param.source.strip()


def test_ac7_the_loss_words_are_the_listed_phrases() -> None:
    assert set(DEFAULT_AGENT_PARAMS.loss_words.value) == LOSS_WORDS


def test_ac7_the_loss_words_hold_write_off_with_a_space_and_no_phrase_holds_a_dash() -> None:
    words = DEFAULT_AGENT_PARAMS.loss_words.value
    assert "write off" in words
    assert "write-off" not in words
    for name in ("loss_words", "collect_words", "provision_words"):
        for phrase in getattr(DEFAULT_AGENT_PARAMS, name).value:
            assert not {"-", "–", "—"} & set(phrase), (name, phrase)


def test_ac7_the_collect_words_are_the_listed_phrases() -> None:
    assert set(DEFAULT_AGENT_PARAMS.collect_words.value) == COLLECT_WORDS


def test_ac7_the_provision_words_are_the_listed_phrases() -> None:
    assert set(DEFAULT_AGENT_PARAMS.provision_words.value) == PROVISION_WORDS


def test_ac7_the_typographic_marks_are_the_seven_listed_with_a_reason() -> None:
    param = DEFAULT_AGENT_PARAMS.typographic_marks
    assert set(param.value) == TYPOGRAPHIC_MARKS
    assert all(len(mark) == 1 for mark in param.value)
    assert param.source.strip()


def test_ac7_the_model_prices_are_the_published_ones_in_whole_cents_per_million_tokens() -> None:
    param = DEFAULT_AGENT_PARAMS.model_prices
    assert param.value == MODEL_PRICES
    assert all(type(price) is int for row in param.value for price in row[1:])
    assert param.kind is Kind.OURS
    assert "10-model-cost" in param.source and "cent" in param.source


def test_ac7_the_models_priced_include_the_model_of_each_tier() -> None:
    from mra.agent.investigator import TIERS

    prices = DEFAULT_AGENT_PARAMS.model_prices
    priced = {row[0] for row in prices.value}
    assert {str(tier["model"]) for tier in TIERS.values()} <= priced


def test_ac7_no_agent_parameter_is_a_float() -> None:
    def items_of(value: object) -> list[object]:
        if isinstance(value, tuple):
            return [leaf for item in value for leaf in items_of(item)]
        return [value]

    for f in fields(AgentParams):
        value = getattr(DEFAULT_AGENT_PARAMS, f.name).value
        assert not any(isinstance(item, float) for item in items_of(value)), f.name


def test_ac7_every_integer_is_a_plain_integer_not_a_flag() -> None:
    for name, value, _ in SCALARS:
        if isinstance(value, int):
            assert type(getattr(DEFAULT_AGENT_PARAMS, name).value) is int, name


def _leaves(value: object) -> list[object]:
    if isinstance(value, tuple):
        return [leaf for item in value for leaf in _leaves(item)]
    return [value]


@pytest.mark.parametrize("name", CODE_POINT_AND_UNIT_PARAMETERS)
def test_ac7_the_code_point_ranges_and_the_price_units_are_plain_integers_and_no_float(
    name: str,
) -> None:
    param = getattr(DEFAULT_AGENT_PARAMS, name)
    leaves = _leaves(param.value)
    assert leaves, name
    assert all(type(leaf) is int for leaf in leaves), (name, leaves)
    assert not any(isinstance(leaf, float) for leaf in leaves)
    assert param.source.strip()


def test_ac7_each_range_is_an_ordered_pair_of_code_points() -> None:
    blocks = DEFAULT_AGENT_PARAMS.latin_letter_blocks.value
    assert all(len(block) == 2 and block[0] <= block[1] for block in blocks)
    low, high = DEFAULT_AGENT_PARAMS.printable_ascii.value
    assert low <= high
    assert all(isinstance(leaf, int) and 0 <= leaf <= 0x10FFFF for leaf in _leaves(blocks))


def test_ac7_the_reasons_name_unicode_and_ascii() -> None:
    assert "unicode" in DEFAULT_AGENT_PARAMS.latin_letter_blocks.source.lower()
    assert "ascii" in DEFAULT_AGENT_PARAMS.printable_ascii.source.lower()


# --- the phrases are stored folded ----------------------------------------------------------------


@pytest.mark.parametrize("name", ["loss_words", "collect_words", "provision_words"])
def test_ac7_every_phrase_equals_its_own_folding(name: str) -> None:
    unfolded = [p for p in getattr(DEFAULT_AGENT_PARAMS, name).value if fold_phrase(p) != p]
    assert unfolded == []


def test_ac7_the_folding_used_here_catches_the_cases_it_is_meant_to() -> None:
    assert fold("Đòi tiền") == "doi tien"
    assert fold("Khoản  LỖ") == "khoan lo"
    assert fold("lo​ss") == "loss"
    assert fold("  Chase\tit ") == "chase it"
    assert fold_phrase("Write-off, past–due, quá—hạn") == "write off, past due, qua han"
    assert fold("a-b") == "a-b"  # the contact rule keeps the dash


# --- the contact patterns -------------------------------------------------------------------------

# each text is matched by at least one pattern, applied to folded text with references removed (a
# web address with a scheme is also a host name, so the patterns overlap)
CONTACT_EXAMPLES = [
    "write to a@b.vn",
    "ask @shop_owner",
    "see https://x.example",
    "see www.example.com",
    "<script>",
    "<a href=x>",
    "=hyperlink(",
    "-cmd|' /c calc'!a",
    "pay at vpbank-refund.example/verify",
    "go to evil.example",
    "see //evil.example/pay",
    "see (javascript:alert(1))",
    "see data:text/html,x",
    "see vbscript:x",
    "open [here](evil)",
    "open [here](//x)",
    "pay at evil.com.",
    "pay at (vpbank-refund.com)",
    "pay at vpbank-refund.com, today",
]
# texts that exactly one pattern matches, so that each pattern is shown to be needed
ONE_PATTERN_ALONE = [
    "write to a@b.c",
    "ask @shop_owner",
    "see https://x",
    "see www.x",
    "<script>",
    "=hyperlink(",
    "-cmd|' /c calc'!a",
    "see //evil/pay",
    "see (javascript:alert)",
    "see data:x",
    "see vbscript:x",
    "pay at vpbank-refund.example/verify",
    "open [here](evil)",
]
CLEAN_TEXTS = [
    "the payout is on its way",
    "khoan chi tra dang tren duong",
    "a fee of two percent was charged on the sale",
    "send the figures to the finance desk",
    "choose a carrier, e.g. the local one",
    "giao hang v.v. da xong",
    "- item",
    "a note (see the table) follows",
    "send it, i.e., today",
    "giao hang, v.v., da xong",
    "the payout is on its way.",
]


def matching(patterns: tuple[str, ...], text: str) -> list[str]:
    return [p for p in patterns if re.search(p, fold(text))]


def test_ac7_each_contact_pattern_compiles_and_every_example_is_caught() -> None:
    patterns = DEFAULT_AGENT_PARAMS.contact_patterns.value
    for pattern in patterns:
        re.compile(pattern)
    for text in CONTACT_EXAMPLES:
        assert matching(patterns, text) != [], text


def test_ac7_each_contact_pattern_is_needed_by_a_text_that_no_other_pattern_matches() -> None:
    patterns = DEFAULT_AGENT_PARAMS.contact_patterns.value
    hit: set[str] = set()
    for text in ONE_PATTERN_ALONE:
        found = matching(patterns, text)
        assert len(found) == 1, (text, found)
        hit.add(found[0])
    assert hit == set(patterns)


def test_ac7_the_formula_pattern_takes_a_dash_only_when_a_non_space_follows() -> None:
    patterns = DEFAULT_AGENT_PARAMS.contact_patterns.value
    assert matching(patterns, "-cmd") != [] and matching(patterns, "  -x") != []
    assert matching(patterns, "- item") == [] and matching(patterns, "-") == []
    assert matching(patterns, "@sum(a)") != []


@pytest.mark.parametrize("text", CLEAN_TEXTS)
def test_ac7_the_contact_patterns_leave_ordinary_text_alone(text: str) -> None:
    assert matching(DEFAULT_AGENT_PARAMS.contact_patterns.value, text) == []
