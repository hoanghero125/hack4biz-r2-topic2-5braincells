"""How strong the link behind a finding or a bank line is (design 3.4)."""

from enum import StrEnum


class Tie(StrEnum):
    STRUCTURAL = "STRUCTURAL"
    STRUCTURAL_AND_TEXT = "STRUCTURAL_AND_TEXT"
    CONFLICTING = "CONFLICTING"
