"""Two pins on the character and contact rule of the output checker, through `check` itself.

The letter rule (AC-100): in the two Latin blocks, U+00C0 to U+024F and U+1E00 to U+1EFF, a
character is allowed exactly when its canonical decomposition (NFD) with the combining marks removed
is a non-empty run of ASCII letters, or it is the d with a stroke. No separate compatibility test is
needed: the sixteen letters that are styled copies of ASCII letters (the ligatures, the long s, the
digraphs) have an NFD form that is not made of ASCII letters, so the rule refuses them.

The contact patterns (AC-74): an e-mail address, a web address with a scheme and one with `www` each
fire C8 alone, so each pattern is needed by a text that no other pattern catches."""

import ast
import inspect
import unicodedata
from pathlib import Path

import pytest
from tests.guard.check_support import OUT, case, make, put
from tests.guard.test_check_text import (
    COMPATIBILITY_LETTERS,
    assert_fires,
    fires_for_a_character,
    run,
)

import mra.guard.checker as checker_module
from mra.guard.checker import Disposition, Rule, RuleOutcome

LATIN_BLOCKS = (range(0x00C0, 0x0250), range(0x1E00, 0x1F00))
CHECKER_SOURCE = Path(inspect.getsourcefile(checker_module) or "")


def plain_rule_allows(character: str) -> bool:
    """NFD with the combining marks removed is non-empty ASCII letters, or the d with a stroke."""
    if character in "đĐ":
        return True
    base = "".join(
        c for c in unicodedata.normalize("NFD", character) if not unicodedata.combining(c)
    )
    return bool(base) and base.isascii() and base.isalpha()


def refused_as_a_character(letter: str) -> bool:
    c = case(OUT)
    report = run(c, make(c, **put(c, "draft", "en", f"A letter {letter} ends.")))
    return fires_for_a_character(report)


# --- the letter rule --------------------------------------------------------------------------


def test_ac100_every_code_point_of_the_two_latin_blocks_is_allowed_by_the_plain_rule_only() -> None:
    wrong = [
        f"U+{code:04X} {unicodedata.name(chr(code), '?')}"
        for block in LATIN_BLOCKS
        for code in block
        if refused_as_a_character(chr(code)) == plain_rule_allows(chr(code))
    ]
    assert wrong == []


def test_ac100_the_plain_rule_is_neither_empty_nor_total_over_the_two_blocks() -> None:
    verdicts = [plain_rule_allows(chr(code)) for block in LATIN_BLOCKS for code in block]
    assert len(verdicts) == 0x190 + 0x100
    assert 300 < sum(verdicts) < len(verdicts) - 50


def test_ac100_marked_letters_and_the_stroked_d_pass_and_the_look_alikes_fire() -> None:
    for letter in ("À", "é", "Ö", "ÿ", "Ą", "ž", "đ", "Đ", "Ơ", "ư", "ẫ", "Ỳ", "ỹ"):
        assert not refused_as_a_character(letter), letter
    for letter in ("Æ", "Ø", "ø", "þ", "ł", "ı", "×", "÷", "ɐ"):
        assert refused_as_a_character(letter), letter


@pytest.mark.parametrize("letter", COMPATIBILITY_LETTERS)
def test_ac100_each_of_the_sixteen_compatibility_letters_fires_c8_through_check(
    letter: str,
) -> None:
    assert len(COMPATIBILITY_LETTERS) == 16
    assert not plain_rule_allows(letter), "the plain rule alone refuses it"
    c = case(OUT)
    for language in ("en", "vi"):
        report = run(c, make(c, **put(c, "draft", language, f"A letter {letter} ends.")))
        assert_fires(report, Rule.C8)
        assert fires_for_a_character(report)


def test_ac100_the_compatibility_form_is_not_a_separate_check_in_the_checker() -> None:
    """The one place the checker reads the compatibility form (NFKD) is the folding of the wording
    rule: a line that names it anywhere else is a second, redundant test of a letter."""
    source = CHECKER_SOURCE.read_text(encoding="utf-8")
    fold = next(
        node
        for node in ast.walk(ast.parse(source))
        if isinstance(node, ast.FunctionDef) and node.name == "_fold"
    )
    assert fold.end_lineno is not None
    outside = [
        f"{CHECKER_SOURCE.name}:{number}: {line.strip()}"
        for number, line in enumerate(source.splitlines(), start=1)
        if "NFKD" in line and not fold.lineno <= number <= fold.end_lineno
    ]
    assert outside == []


# --- the contact patterns, through `check` ----------------------------------------------------

CONTACT_ALONE = [
    pytest.param("a@b.c", id="email"),
    pytest.param("https://x", id="scheme"),
    pytest.param("www.x", id="www"),
]


@pytest.mark.parametrize("language", ["vi", "en"])
@pytest.mark.parametrize("address", CONTACT_ALONE)
def test_ac74_an_address_only_one_pattern_catches_is_rejected_with_c8(
    address: str, language: str
) -> None:
    c = case(OUT)
    report = run(c, make(c, **put(c, "draft", language, f"Write to {address} please.")))
    assert report.outcomes[Rule.C8] is RuleOutcome.FIRED
    assert report.disposition is Disposition.REJECT
    assert any(issue.rule is Rule.C8 and issue.code == "CONTACT_PATTERN" for issue in report.issues)
    assert_fires(report, Rule.C8)


def test_ac74_the_same_text_without_an_address_is_clean() -> None:
    c = case(OUT)
    report = run(c, make(c, **put(c, "draft", "en", "Write to the finance desk please.")))
    assert report.outcomes[Rule.C8] is not RuleOutcome.FIRED
    assert report.disposition is Disposition.PASS
