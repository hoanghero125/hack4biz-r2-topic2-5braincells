"""`check_token`: the length is checked first, and a refusal never carries the value it refused."""

import pytest

from mra.core.policy_draft import check_token
from mra.core.policy_table import PolicyError

LIMIT = 64


def refusal(value: str, limit: int | None = LIMIT) -> str:
    with pytest.raises(PolicyError) as caught:
        check_token(value, "the identifier", limit)
    return str(caught.value)


def test_a_value_over_the_limit_that_also_has_bad_characters_is_refused_for_its_length() -> None:
    message = refusal("A" * 65 + "‮")
    assert f"longer than {LIMIT} characters" in message


def test_a_long_value_made_only_of_bad_characters_is_refused_for_its_length() -> None:
    message = refusal("\x1b" * 100)
    assert f"longer than {LIMIT} characters" in message


@pytest.mark.parametrize(
    "value",
    ["AB‮CD", "AB CD", "AB\nCD", "\x1b[31mred", "café menu", "'; DROP TABLE x; --"],
)
def test_the_message_of_a_value_with_bad_characters_does_not_carry_the_value(value: str) -> None:
    message = refusal(value)
    assert "is not a plain identifier" in message
    assert value not in message
    assert not any(not c.isprintable() for c in message)


def test_the_message_of_a_value_over_the_limit_does_not_carry_the_value() -> None:
    value = "Z" * 70
    message = refusal(value)
    assert value not in message
    assert "Z" * 10 not in message


def test_the_message_names_what_was_checked() -> None:
    assert "the identifier" in refusal("A B")
    assert "the identifier" in refusal("A" * 65)


@pytest.mark.parametrize("value", [".", "..", "-", ":", "._-"])
def test_marks_alone_are_refused_like_the_loader_refuses_them(value: str) -> None:
    assert "is not a plain identifier" in refusal(value)


@pytest.mark.parametrize("value", ["A", "0", "a.b", "A" * 64])
def test_a_plain_identifier_up_to_the_limit_is_accepted(value: str) -> None:
    check_token(value, "the identifier", LIMIT)


def test_without_a_limit_only_the_characters_are_checked() -> None:
    check_token("A" * 500, "the identifier")
    assert "is not a plain identifier" in refusal("A B", None)
