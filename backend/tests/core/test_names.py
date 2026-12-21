"""The names a sentence gives a channel or a provider are the web app's names (demo wording)."""

import re
from pathlib import Path

import pytest

from mra.core.names import _NAMES, display_name

REPO = Path(__file__).resolve().parents[3]


def dictionary_names(lang: str) -> dict[str, str]:
    """`providerNames` and `channelNames` of the web app's dictionary in `lang`."""
    text = (REPO / "frontend" / "src" / "i18n" / lang / "common.ts").read_text(encoding="utf-8")
    names: dict[str, str] = {}
    for block in ("providerNames", "channelNames"):
        body = re.search(rf"{block}: \{{(.*?)\}}", text, re.S)
        assert body is not None, block
        names.update(re.findall(r"(\w+): '([^']*)'", body.group(1)))
    return names


@pytest.mark.parametrize(("lang", "index"), [("vi", 0), ("en", 1)])
def test_every_name_is_the_web_apps_name(lang: str, index: int) -> None:
    assert {code: pair[index] for code, pair in _NAMES.items()} == dictionary_names(lang)


def test_a_code_with_no_name_is_written_as_it_is() -> None:
    assert display_name("PV_UNKNOWN", "vi") == "PV_UNKNOWN"
    assert display_name("JNT", "vi") == "J&T Express"
    assert display_name("BANK_TRANSFER", "en") == "Bank transfer"
    assert display_name("BANK_TRANSFER", "vi") == "Chuyển khoản"


def test_whole_word_codes_in_a_text_are_written_as_names() -> None:
    from mra.core.names import name_codes

    assert name_codes("hãng JNT đã thu hộ; kênh SHOPEE, GHN.", "vi") == (
        "hãng J&T Express đã thu hộ; kênh Shopee, Giao Hàng Nhanh."
    )
    assert (
        name_codes("paid by BANK_TRANSFER and VIETQR", "en") == "paid by Bank transfer and VietQR"
    )


def test_nothing_else_in_a_text_changes() -> None:
    from mra.core.names import name_codes

    text = "Đơn {{SHP-000003.carrier}} PAY-000045 JNTX XJNT JNT_2 ORD.JNT {{JNT}} unknown PV_X"
    assert name_codes(text, "vi") == text
