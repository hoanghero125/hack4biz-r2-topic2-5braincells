"""Loader failures on altered copies of the package: what is reported, and what is not."""

from pathlib import Path

import pytest

from mra.core.loader import DatasetError, load_dataset
from tests.core.package_copy import copy_package, edit_bytes, edit_rows

pytestmark = pytest.mark.data


def has(text: str, needle: str) -> bool:
    """Whether `needle` is in `text`. Bind the result to a name and assert the name: pytest
    prints the arguments of a call made inside a failing assert, and `text` may hold file
    content."""
    return needle in text


# file, column that is the key
KEYED = [
    ("data/merchants.csv", "merchant_id"),
    ("data/sales_orders.csv", "order_id"),
    ("data/settlements.csv", "settlement_id"),
    ("data/ar_subledger.csv", "order_id"),
    ("data/cod_shipments.csv", "order_id"),
]


@pytest.mark.parametrize(("name", "column"), KEYED)
def test_a_duplicate_key_is_reported_with_the_file_and_never_the_key(
    data_root: Path, tmp_path: Path, name: str, column: str
) -> None:
    pkg = copy_package(data_root, tmp_path / "pkg")
    keys: list[str] = []

    def duplicate_last(rows: list[list[str]]) -> list[list[str]]:
        col = rows[0].index(column)
        keys.append(rows[-1][col])
        return [*rows, rows[-1]]

    edit_rows(pkg, name, duplicate_last)
    with pytest.raises(DatasetError) as caught:
        load_dataset(pkg)
    message = str(caught.value)
    named = has(message, name)
    keyed = has(message, keys[0])
    assert named
    assert not keyed


def test_a_text_cell_where_a_number_belongs_names_the_file_row_and_column_only(
    data_root: Path, tmp_path: Path
) -> None:
    pkg = copy_package(data_root, tmp_path / "pkg")

    def break_amount(rows: list[list[str]]) -> list[list[str]]:
        rows[3][rows[0].index("gmv_vnd")] = "SECRETWORD"
        return rows

    edit_rows(pkg, "data/sales_orders.csv", break_amount)
    with pytest.raises(DatasetError) as caught:
        load_dataset(pkg)
    message = str(caught.value)
    echoed = has(message, "SECRETWORD")
    named = has(message, "data/sales_orders.csv")
    column = has(message, "gmv_vnd")
    row = has(message, "row 3")
    no_cause = caught.value.__cause__ is None
    suppressed = caught.value.__suppress_context__
    assert not echoed
    assert named
    assert column
    assert row
    assert no_cause
    assert suppressed


def test_a_file_that_is_not_utf8_is_reported_without_its_content(
    data_root: Path, tmp_path: Path
) -> None:
    pkg = copy_package(data_root, tmp_path / "pkg")
    edit_bytes(pkg, "data/sales_orders.csv", lambda raw: raw + b"\xff\n")
    with pytest.raises(DatasetError) as caught:
        load_dataset(pkg)
    message = str(caught.value)
    size = len(message)
    named = has(message, "data/sales_orders.csv")
    assert named
    assert size < 200


def test_a_row_with_too_few_columns_names_the_file_and_row(data_root: Path, tmp_path: Path) -> None:
    pkg = copy_package(data_root, tmp_path / "pkg")
    edit_rows(pkg, "data/payments.csv", lambda rows: [*rows[:5], rows[5][:-1], *rows[6:]])
    with pytest.raises(DatasetError) as caught:
        load_dataset(pkg)
    message = str(caught.value)
    named = has(message, "data/payments.csv")
    row = has(message, "row 5")
    assert named
    assert row


def test_a_table_without_the_merchant_column_names_the_file_and_the_column(
    data_root: Path, tmp_path: Path
) -> None:
    pkg = copy_package(data_root, tmp_path / "pkg")

    def drop_merchant(rows: list[list[str]]) -> list[list[str]]:
        col = rows[0].index("merchant_id")
        return [row[:col] + row[col + 1 :] for row in rows]

    edit_rows(pkg, "data/payments.csv", drop_merchant)
    with pytest.raises(DatasetError) as caught:
        load_dataset(pkg)
    message = str(caught.value)
    named = has(message, "data/payments.csv")
    column = has(message, "merchant_id")
    assert named
    assert column
