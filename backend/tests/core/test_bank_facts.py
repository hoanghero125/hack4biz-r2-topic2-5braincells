"""The structured facts the loader derives from a bank line's counterparty and description."""

import shutil
from pathlib import Path

import pytest

from mra.core.loader import DatasetError, derive_bank_facts, load_dataset
from mra.core.records import CounterpartyKind
from tests.core.causes_support import MINI
from tests.core.package_copy import edit_rows

OWN = ("OWNBANK", "OWNER NAME", frozenset({"PROV1", "PROV2"}))


def facts(counterparty: str, description: str = "", refs: frozenset[str] = frozenset()):  # type: ignore[no-untyped-def]
    return derive_bank_facts(counterparty, description, *OWN, refs)


def test_the_merchants_own_bank_is_its_kind_with_no_provider() -> None:
    assert facts("OWNBANK")[:2] == (CounterpartyKind.OWN_BANK, None)


def test_the_merchants_own_account_name_is_its_kind() -> None:
    assert facts("OWNER NAME")[:2] == (CounterpartyKind.OWN_ACCOUNT, None)


def test_a_provider_of_the_contracts_is_its_kind_with_the_code() -> None:
    assert facts("PROV2")[:2] == (CounterpartyKind.PROVIDER, "PROV2")


def test_anything_else_is_other() -> None:
    assert facts("SOMEONE")[:2] == (CounterpartyKind.OTHER, None)


def test_references_are_whole_whitespace_separated_tokens_sorted() -> None:
    refs = frozenset({"A1", "B2", "C3"})
    assert facts("X", "pay B2 for  A1 and C33 x", refs)[2] == ("A1", "B2")


def test_a_reference_inside_a_longer_token_is_not_found() -> None:
    assert facts("X", "xA1 A1x", frozenset({"A1"}))[2] == ()


def test_an_empty_counterparty_is_other_even_against_empty_own_names() -> None:
    assert derive_bank_facts("", "", "", "", frozenset({"PROV1"}), frozenset())[:2] == (
        CounterpartyKind.OTHER,
        None,
    )


def test_an_empty_own_bank_or_account_name_matches_no_counterparty() -> None:
    assert derive_bank_facts("SOMEONE", "", "", "", frozenset(), frozenset())[0] is (
        CounterpartyKind.OTHER
    )
    assert derive_bank_facts("   ", "", "OWNBANK", "OWNER NAME", frozenset(), frozenset())[0] is (
        CounterpartyKind.OTHER
    )


@pytest.mark.parametrize(
    ("name", "column"),
    [("data/bank_statement.csv", "bank_name"), ("data/merchants.csv", "bank_account_name")],
)
def test_a_file_without_an_own_name_column_is_rejected_naming_file_and_column(
    tmp_path: Path, name: str, column: str
) -> None:
    package = tmp_path / "copy"
    shutil.copytree(MINI, package)

    def drop(table: list[list[str]]) -> list[list[str]]:
        at = table[0].index(column)
        return [[cell for k, cell in enumerate(row) if k != at] for row in table]

    edit_rows(package, name, drop)
    with pytest.raises(DatasetError) as caught:
        load_dataset(package)
    message = str(caught.value)
    assert name in message
    assert f"column {column} is missing" in message
