"""The names a merchant reads for the data package's channel and provider codes.

A sentence the product writes (a draft, a recommendation) names a channel or a provider by these
names, never by its code. They are the web app's names (`common.providerNames` and
`common.channelNames` in the dictionaries); a code with no name here is written as it is.
"""

import re
from collections.abc import Mapping

# code: (Vietnamese, English)
_NAMES: Mapping[str, tuple[str, str]] = {
    # sales channels (`channel_code`)
    "POS": ("POS", "POS"),
    "WEB": ("Website", "Website"),
    "SHOPEE": ("Shopee", "Shopee"),
    "TIKTOK": ("TikTok Shop", "TikTok Shop"),
    "LAZADA": ("Lazada", "Lazada"),
    "SFOOD": ("ShopeeFood", "ShopeeFood"),
    "GRAB": ("GrabFood", "GrabFood"),
    # providers and carriers (`provider_code`, `carrier`)
    "JNT": ("J&T Express", "J&T Express"),
    "GHN": ("Giao Hàng Nhanh", "Giao Hàng Nhanh"),
    "GHTK": ("Giao Hàng Tiết Kiệm", "Giao Hàng Tiết Kiệm"),
    "MOMO": ("MoMo", "MoMo"),
    "ZALOPAY": ("ZaloPay", "ZaloPay"),
    "VNPAY": ("VNPAY", "VNPAY"),
    "ONEPAY": ("OnePay", "OnePay"),
    "VIETQR": ("VietQR", "VietQR"),
    "BANK_TRANSFER": ("Chuyển khoản", "Bank transfer"),
    "GRABFOOD": ("GrabFood", "GrabFood"),
    "SHOPEEFOOD": ("ShopeeFood", "ShopeeFood"),
    "CASH": ("Tiền mặt", "Cash"),
}


def display_name(code: str, lang: str) -> str:
    """The name of a channel or provider code in `lang` ("vi" or "en"); the code itself when it
    has none."""
    names = _NAMES.get(code)
    if names is None:
        return code
    return names[0] if lang == "vi" else names[1]


_MARKER = re.compile(r"(\{\{[^{}]*\}\})")
# A code stands alone: no letter, digit, underscore, dot or hyphen touches it (so an id such as
# `PAY-000045` or a field path is left as it is), and a full stop after it ends a sentence.
_CODES = re.compile(
    r"(?<![\w.{-])("
    + "|".join(sorted(map(re.escape, _NAMES), key=len, reverse=True))
    + r")(?![\w}-])"
)


def name_codes(text: str, lang: str) -> str:
    """`text` with each whole-word channel or provider code written as its name in `lang`. Only
    these codes change; a `{{reference}}` marker is left as it is."""
    parts = _MARKER.split(text)
    for index in range(0, len(parts), 2):
        parts[index] = _CODES.sub(lambda m: display_name(m.group(1), lang), parts[index])
    return "".join(parts)


# A trade word the AI writes in a Vietnamese text, and the words the product uses for it. The noun
# in front of it decides the form, so the noun is never said twice; the longer form comes first.
_WORDS: tuple[tuple[str, str], ...] = (
    (r"(ngày|dòng|tiền|khoản|đợt|kỳ|mốc|quá hạn|trễ|chuyển khoản) payout", r"\1 chi trả"),
    (r"trừ lại payout", "trừ lại trên đợt chi trả"),
    (r"trừ payout", "trừ vào đợt chi trả"),
    (r"payout", "đợt chi trả"),
    (r"(dòng|kỳ|bản ghi|nội dung) settlement", r"\1 quyết toán"),
    (r"settlement", "kỳ quyết toán"),
    (r"net phải nhận", "phải nhận"),
    (r"(tiền|số|khoản|tổng) net", r"\1 thực nhận"),
    (r"^ net", " thực nhận"),  # right after an amount
    (r"net", "số thực nhận"),
    (r"merchant", "doanh nghiệp"),
    (r"oms", "hệ thống bán hàng"),
    (r"(lý do|thông tin|bản ghi|trường|trạng thái) hold", r"\1 tạm giữ"),
    (r"hold", "lệnh tạm giữ"),
    (r"ship", "vận chuyển"),
    (r"(TikTok(?: Shop)?|GrabFood|ShopeeFood) escrow", r"ký quỹ \1"),
    (r"escrow", "ký quỹ"),
    (r"rail", "tuyến thanh toán"),
    (r"log", "nhật ký"),
    (r"ghi bank", "ghi tiền về ngân hàng"),
    (r"bank", "ngân hàng"),
    (r"chargeback", "khoản đòi bồi hoàn"),
    (r"khấu trừ withholding", "khấu trừ"),
    (r"chase", "đòi"),
    (r"file", "tệp"),
    (r"vat", "thuế GTGT"),
)
_ACCOUNTING_WORDS = tuple(
    (re.compile(rf"(?<![\w.{{-])(?:{pattern})(?![\w}}-])", re.IGNORECASE), words)
    for pattern, words in _WORDS
)
_SENTENCE_START = re.compile(r"(?:^|[.!?]\s+|\n\s*)$")


def accounting_words(text: str) -> str:
    """A Vietnamese `text` with each whole trade word written as the product's accounting word. A
    `{{reference}}` marker is left as it is."""
    parts = _MARKER.split(text)
    for pattern, words in _ACCOUNTING_WORDS:
        for index in range(0, len(parts), 2):
            parts[index] = pattern.sub(lambda m, w=words: _written(m, w), parts[index])
    return "".join(parts)


def _written(found: re.Match[str], words: str) -> str:
    """The new words, with a capital only where the old ones had one at the start of a sentence."""
    new = found.expand(words)
    if found.group()[0].isupper() and _SENTENCE_START.search(found.string[: found.start()]):
        return new[0].upper() + new[1:]
    return new
