"""The folding of design 4.7 written out again, and a whole-phrase match on folded text, so a test
can say which listed phrase a text carries without calling the code under test."""

import re
import unicodedata


def fold(text: str) -> str:
    """Drop format characters, case-fold, decompose, drop the combining marks, write the d with a
    stroke as d, collapse white space (design 4.7, in that order), after the three dashes are
    turned into a space: the wording rule reads a phrase so."""
    for dash in ("-", "–", "—"):
        text = text.replace(dash, " ")
    text = "".join(ch for ch in text if unicodedata.category(ch) != "Cf")
    text = unicodedata.normalize("NFKD", text.casefold())
    text = "".join(ch for ch in text if not unicodedata.combining(ch))
    return " ".join(text.replace("đ", "d").split())


def has_phrase(text: str, phrase: str) -> bool:
    """Whether the folded `text` holds the folded `phrase` as a whole phrase."""
    return re.search(rf"(?<![a-z0-9]){re.escape(fold(phrase))}(?![a-z0-9])", fold(text)) is not None


def phrases_in(text: str, phrases: tuple[str, ...]) -> list[str]:
    return [phrase for phrase in phrases if has_phrase(text, phrase)]
