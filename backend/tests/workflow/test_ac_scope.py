"""AC-10: the examples in these tests are synthetic: no phone-like or account-like numbers."""

import re
from pathlib import Path

HERE = Path(__file__).resolve().parent

# A Vietnamese mobile or landline number, written with or without separators.
PHONE = re.compile(r"(?<![\w.])(?:\+84|0)(?:[ .-]?\d){9,10}(?![\w])")
# Any unbroken run of nine or more digits, long enough to be an account or card number.
LONG_NUMBER = re.compile(r"\d{9,}")


def suspicious(text: str) -> list[str]:
    return [m.group(0) for m in PHONE.finditer(text)] + LONG_NUMBER.findall(text)


def test_ac10_the_detector_recognises_the_shapes_it_looks_for() -> None:
    phone = "0" + "912" + "345" + "678"
    spaced = "+84 " + "912 " + "345 " + "678"
    account = "1" * 12
    assert suspicious(f"call {phone}")
    assert suspicious(f"call {spaced}")
    assert suspicious(f"account {account}")
    assert not suspicious("amount 1_000_001 and id U-OWNER-A and sequence 12")


def test_ac10_no_test_example_looks_like_a_phone_or_account_number() -> None:
    findings = {
        f"{path.name}: {hit}"
        for path in HERE.glob("*.py")
        for hit in suspicious(path.read_text(encoding="utf-8"))
    }
    assert not findings
