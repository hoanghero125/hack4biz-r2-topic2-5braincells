"""Every root cause code the API can send has a name in both languages of the web app."""

import re
from pathlib import Path

import pytest

from mra.agent.schema import CauseCode
from mra.core.pipeline import MerchantFindingKind

I18N = Path(__file__).resolve().parents[3] / "frontend" / "src" / "i18n"
# the catalogue's codes and UNDETERMINED, the merchant-level records, and the engine's two marks
CODES = sorted(
    {c.value for c in CauseCode}
    | {k.value for k in MerchantFindingKind}
    | {"CAUSE_PENDING", "NOT_ASSESSED"}
)


@pytest.mark.parametrize("language", ["vi", "en"])
def test_every_code_has_a_name(language: str) -> None:
    text = (I18N / language / "common.ts").read_text(encoding="utf-8")
    block = re.search(r"rootCauses: \{(.*?)\n  \}", text, re.S)
    assert block is not None
    named = set(re.findall(r"^\s+([A-Z_]+):", block.group(1), re.M))
    assert [code for code in CODES if code not in named] == []
