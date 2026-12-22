"""The fixed words the back end writes: accounting Vietnamese, and texts that stay true for every
reader, since the channel advice is shown to the business and, with consent, to the bank."""

import re

from mra.core import policy_draft, recommend_text


def test_no_vietnamese_draft_text_uses_the_english_word_for_a_payout() -> None:
    for table in (
        policy_draft._CAUSE,
        policy_draft._ACCOUNT,
        policy_draft._ENTRY,
        policy_draft._TEXT,
    ):
        for text in table["vi"].values():
            assert "payout" not in text, text


def test_a_transfer_is_named_for_the_order_code_it_does_not_carry() -> None:
    assert policy_draft._CAUSE["vi"]["TRANSFER_UNMATCHED"] == "chuyển khoản không ghi mã đơn"
    assert policy_draft._CAUSE["en"]["TRANSFER_UNMATCHED"] == "transfer without an order code"


def test_no_channel_advice_phrase_speaks_to_one_reader() -> None:
    for text in recommend_text.PHRASES.values():
        assert "bạn" not in re.findall(r"\w+", text.vi.lower()), text.vi
        assert not {"you", "your"} & set(re.findall(r"\w+", text.en.lower())), text.en
