"""The loader's rules on what a cell may hold: strings, integers, booleans, the manifest's file
names, the key-clash message and the ranges of the contract and policy columns.

Every case plants one cell in a copy of the mini data set (the copy's manifest is kept true, so
the MD5 and the row count never refuse it) and expects the whole package to be refused with one
fixed message that names the file, the row and the column, and never the cell's value.
"""

import dataclasses
import hashlib
import json
import os
import shutil
import threading
from pathlib import Path
from typing import Any

import pytest

from mra.core.loader import Dataset, DatasetError, load_dataset
from mra.core.params import DEFAULT_CASE_PARAMS, DEFAULT_PARAMS, Kind, RuleParams
from mra.core.records import MerchantId
from tests.core.package_copy import MANIFEST, edit_rows

MINI = Path(__file__).resolve().parents[1] / "fixtures" / "mini"
SRC = Path(__file__).resolve().parents[2] / "src" / "mra"

MERCHANTS = "data/merchants.csv"
ORDERS = "data/sales_orders.csv"
PAYMENTS = "data/payments.csv"
SETTLEMENTS = "data/settlements.csv"
LINES = "data/settlement_lines.csv"
BANK = "data/bank_statement.csv"
JOURNAL = "data/gl_journal.csv"
RECEIVABLES = "data/ar_subledger.csv"
SHIPMENTS = "data/cod_shipments.csv"
REFUNDS = "data/refunds.csv"
CASH = "data/cash_drawer_daily.csv"
CONTRACTS = "reference/merchant_provider_contracts.csv"
SLA = "reference/sla_policies.csv"
CAUSES = "reference/root_causes.csv"
ACCOUNTS = "reference/chart_of_accounts.csv"

Cell = tuple[str, str]  # (file, column)


def cells(file: str, *columns: str) -> list[Cell]:
    return [(file, c) for c in columns]


# --- the columns, by class ---------------------------------------------------------------------

REQUIRED_IDENTIFIERS = [
    *cells(MERCHANTS, "merchant_id"),
    *cells(ORDERS, "order_id"),
    *cells(PAYMENTS, "payment_id", "order_id"),
    *cells(SETTLEMENTS, "settlement_id", "bank_reference"),
    *cells(LINES, "line_id", "settlement_id"),
    *cells(BANK, "statement_line_id", "bank_ref"),
    *cells(JOURNAL, "journal_id", "order_id"),
    *cells(RECEIVABLES, "order_id"),
    *cells(SHIPMENTS, "shipment_id", "order_id", "tracking_no"),
    *cells(REFUNDS, "refund_id", "payment_id", "order_id", "provider_refund_id"),
    *cells(CONTRACTS, "contract_id"),
]
OPTIONAL_IDENTIFIERS = [
    *cells(PAYMENTS, "provider_txn_id"),
    *cells(LINES, "provider_txn_id"),
    *cells(BANK, "end_to_end_id"),
    *cells(ORDERS, "einvoice_series"),
]
REQUIRED_CODES = [
    *cells(MERCHANTS, "business_type", "industry_code", "size_band"),
    *cells(
        ORDERS,
        "channel_code",
        "fulfillment_status",
        "oms_payment_status",
        "oms_settlement_status",
        "currency",
        "einvoice_status",
    ),
    *cells(PAYMENTS, "channel_code", "provider_code", "method_code", "status"),
    *cells(SETTLEMENTS, "provider_code", "status"),
    *cells(LINES, "line_type"),
    *cells(JOURNAL, "account_code"),
    *cells(ACCOUNTS, "account_code"),
    *cells(SHIPMENTS, "carrier", "remittance_status"),
    *cells(REFUNDS, "status", "reason_code"),
    *cells(CONTRACTS, "rail_code", "provider_code", "method_code"),
    *cells(CAUSES, "root_cause_code", "loss_stage"),
]
OPTIONAL_CODES = [*cells(PAYMENTS, "failure_reason"), *cells(CAUSES, "default_owner")]
RAW_REFERENCES = [
    *cells(ORDERS, "channel_order_ref"),
    *cells(PAYMENTS, "provider_order_ref"),
    *cells(LINES, "channel_order_ref"),
]
KEPT_TEXT = [
    *cells(MERCHANTS, "trade_name", "industry_name", "city", "district", "bank_name"),
    *cells(BANK, "bank_name"),
    *cells(CAUSES, "difficulty", "name_vi", "definition_vi", "default_action_vi"),
    *cells(ACCOUNTS, "account_name"),
]
UNREAD_TEXT = [
    *cells(BANK, "counterparty", "description"),
    *cells(MERCHANTS, "bank_account_name"),
]

SIGNED_INTEGERS = [
    *cells(SETTLEMENTS, "net_vnd"),
    *cells(LINES, "amount_vnd"),
    *cells(BANK, "amount_vnd", "balance_after_vnd"),
    *cells(CASH, "variance_vnd"),
    *cells(RECEIVABLES, "open_ar_vnd"),
]
UNSIGNED_INTEGERS = [
    *cells(
        ORDERS,
        "oms_paid_amount_vnd",
        "gmv_vnd",
        "discount_merchant_vnd",
        "discount_platform_vnd",
        "shipping_customer_vnd",
        "shipping_merchant_vnd",
        "seller_basis_vnd",
        "customer_payable_vnd",
        "vat_rate_bps",
        "vat_base_vnd",
        "vat_amount_vnd",
        "einvoice_form",
        "einvoice_number",
    ),
    *cells(PAYMENTS, "amount_vnd", "fee_vnd", "net_vnd"),
    *cells(SETTLEMENTS, "gross_credit_vnd", "gross_debit_vnd"),
    *cells(JOURNAL, "line_no", "debit_vnd", "credit_vnd"),
    *cells(
        RECEIVABLES,
        "invoice_ar_vnd",
        "vat_amount_vnd",
        "revenue_511_vnd",
        "fee_booked_vnd",
        "commission_booked_vnd",
        "withholding_booked_vnd",
        "shipping_expense_booked_vnd",
        "bank_booked_vnd",
        "cash_booked_vnd",
        "liability_3387_vnd",
    ),
    *cells(SHIPMENTS, "cod_amount_vnd", "carrier_fee_vnd"),
    *cells(REFUNDS, "amount_vnd"),
    *cells(CASH, "expected_cash_vnd", "counted_cash_vnd"),
    *cells(
        CONTRACTS,
        "percent_bps",
        "fixed_fee_vnd",
        "commission_bps",
        "payment_fee_bps",
        "withholding_bps",
        "sla_business_days",
        "cutoff_hour",
    ),
    *cells(SLA, "sla_business_days", "cutoff_hour_local", "grace_business_days"),
]
BOOLEANS = [*cells(MERCHANTS, "vat_registered"), *cells(CAUSES, "is_exception")]

# (file, column, the largest value that is accepted)
LIMITS = [
    (CONTRACTS, "cutoff_hour", 24),
    (SLA, "cutoff_hour_local", 24),
    (CONTRACTS, "sla_business_days", 30),
    (SLA, "sla_business_days", 30),
    (SLA, "grace_business_days", 30),
    (CONTRACTS, "percent_bps", 10_000),
    (CONTRACTS, "commission_bps", 10_000),
    (CONTRACTS, "payment_fee_bps", 10_000),
    (CONTRACTS, "withholding_bps", 10_000),
    (ORDERS, "vat_rate_bps", 10_000),
]


# --- helpers -----------------------------------------------------------------------------------


def plant(tmp_path: Path, file: str, column: str, value: str, row: int = 1) -> Path:
    """A copy of mini under `tmp_path` in which one cell (data row `row`, 1-based) holds `value`."""
    root = tmp_path / "package"
    if not root.exists():
        shutil.copytree(MINI, root)

    def edit(rows: list[list[str]]) -> list[list[str]]:
        rows[row][rows[0].index(column)] = value
        return rows

    edit_rows(root, file, edit)
    return root


def refusal(root: Path) -> str:
    with pytest.raises(DatasetError) as caught:
        load_dataset(root)
    return str(caught.value)


def assert_refused(
    tmp_path: Path, file: str, column: str, value: str, reason: str, row: int = 1
) -> None:
    """The planted cell refuses the package with exactly one message and does not appear in it."""
    message = refusal(plant(tmp_path, file, column, value, row))
    assert message == f"data package invalid: {file} row {row}: column {column} {reason}"
    if len(value.strip()) >= 3:
        assert value not in message


def assert_loads(tmp_path: Path, file: str, column: str, value: str, row: int = 1) -> Dataset:
    return load_dataset(plant(tmp_path, file, column, value, row))


LONG = "is longer than 64 characters"
NOT_PLAIN = "is not a plain identifier"
NOT_ALLOWED = "has a character that is not allowed"
LONG_TEXT = "is longer than 256 characters"

# One bad value of each kind the identifier rule refuses, with the reason it is refused for.
BAD_TOKENS = {
    "too long": ("A" * 65, LONG),
    "too long and not plain": ("A" * 64 + "‮", LONG),
    "a control character": ("AB\x07CD", NOT_PLAIN),
    "the right-to-left override": ("AB‮CD", NOT_PLAIN),
    "a zero-width space": ("AB​CD", NOT_PLAIN),
    "a newline": ("AB\nCD", NOT_PLAIN),
    "a look-alike letter": ("ABаCD", NOT_PLAIN),
    "a space inside": ("AB CD", NOT_PLAIN),
    "a space around": (" ABCD ", NOT_PLAIN),
    "a tab around": ("\tABCD\t", NOT_PLAIN),
    "a character outside the set": ("AB/CD", NOT_PLAIN),
}
BAD_TOKEN_IDS = list(BAD_TOKENS)


def cell_id(cell: Cell) -> str:
    return f"{cell[0].split('/')[-1].removesuffix('.csv')}.{cell[1]}"


# --- identifiers and codes ---------------------------------------------------------------------


@pytest.mark.parametrize("form", BAD_TOKEN_IDS)
@pytest.mark.parametrize("cell", [(ORDERS, "order_id"), (PAYMENTS, "payment_id")], ids=cell_id)
def test_a_required_identifier_that_is_not_one_short_token_refuses_the_package(
    tmp_path: Path, cell: Cell, form: str
) -> None:
    value, reason = BAD_TOKENS[form]
    assert_refused(tmp_path, *cell, value, reason)


@pytest.mark.parametrize("cell", REQUIRED_IDENTIFIERS, ids=cell_id)
def test_every_required_identifier_column_is_checked(tmp_path: Path, cell: Cell) -> None:
    assert_refused(tmp_path, *cell, "AB‮CD", NOT_PLAIN)


@pytest.mark.parametrize("cell", REQUIRED_IDENTIFIERS, ids=cell_id)
def test_every_required_identifier_column_refuses_one_that_is_too_long(
    tmp_path: Path, cell: Cell
) -> None:
    assert_refused(tmp_path, *cell, "A" * 65, LONG)


@pytest.mark.parametrize("cell", REQUIRED_IDENTIFIERS, ids=cell_id)
def test_every_required_identifier_column_refuses_an_empty_cell(tmp_path: Path, cell: Cell) -> None:
    assert_refused(tmp_path, *cell, "", NOT_PLAIN)


@pytest.mark.parametrize(
    "cell",
    [(SHIPMENTS, "tracking_no"), (REFUNDS, "provider_refund_id"), (CONTRACTS, "contract_id")],
    ids=cell_id,
)
def test_an_identifier_of_exactly_the_largest_length_is_accepted(
    tmp_path: Path, cell: Cell
) -> None:
    assert_loads(tmp_path, *cell, "A.b_c:d-" + "9" * 56)  # 64 characters, every kind of character


def test_the_longest_identifier_length_is_the_parameter_the_policy_already_uses() -> None:
    assert DEFAULT_PARAMS.identifier_max_length.value == 64


@pytest.mark.parametrize("cell", OPTIONAL_IDENTIFIERS + OPTIONAL_CODES, ids=cell_id)
def test_an_optional_identifier_or_code_that_is_set_is_held_to_the_same_rule(
    tmp_path: Path, cell: Cell
) -> None:
    assert_refused(tmp_path, *cell, "AB‮CD", NOT_PLAIN)
    assert_refused(tmp_path, *cell, "A" * 65, LONG)
    assert_refused(tmp_path, *cell, "AB CD", NOT_PLAIN)


@pytest.mark.parametrize("cell", OPTIONAL_IDENTIFIERS + OPTIONAL_CODES, ids=cell_id)
def test_an_optional_identifier_or_code_may_be_empty(tmp_path: Path, cell: Cell) -> None:
    assert_loads(tmp_path, *cell, "")


def test_an_empty_optional_identifier_is_kept_as_none(tmp_path: Path) -> None:
    dataset = assert_loads(tmp_path, PAYMENTS, "provider_txn_id", "")
    assert dataset.scope(MerchantId("MCH-A")).payments[0].provider_txn_id is None


@pytest.mark.parametrize("form", BAD_TOKEN_IDS)
def test_a_code_that_is_not_one_short_token_refuses_the_package(tmp_path: Path, form: str) -> None:
    value, reason = BAD_TOKENS[form]
    assert_refused(tmp_path, PAYMENTS, "status", value, reason)


@pytest.mark.parametrize("cell", REQUIRED_CODES, ids=cell_id)
def test_every_required_code_column_is_checked(tmp_path: Path, cell: Cell) -> None:
    assert_refused(tmp_path, *cell, "AB‮CD", NOT_PLAIN)
    assert_refused(tmp_path, *cell, "A" * 65, LONG)
    assert_refused(tmp_path, *cell, "", NOT_PLAIN)


def test_a_code_may_hold_letters_digits_and_the_four_marks(tmp_path: Path) -> None:
    dataset = assert_loads(tmp_path, MERCHANTS, "size_band", "a.B_c:D-9")
    assert dataset.scope(MerchantId("MCH-A")).merchant.size_band == "a.B_c:D-9"


@pytest.mark.parametrize("form", ["too long", "a control character", "a look-alike letter"])
def test_a_channel_that_is_not_one_short_token_refuses_the_package(
    tmp_path: Path, form: str
) -> None:
    value, reason = BAD_TOKENS[form]
    assert_refused(tmp_path, MERCHANTS, "channels", f"POS|{value}|WEB", reason)


def test_every_channel_is_checked_not_only_the_first(tmp_path: Path) -> None:
    assert_refused(tmp_path, MERCHANTS, "channels", "POS|WEB|SH OPEE", NOT_PLAIN)
    assert_refused(tmp_path, MERCHANTS, "channels", "PO​S", NOT_PLAIN)


def test_empty_channel_items_are_still_dropped(tmp_path: Path) -> None:
    dataset = assert_loads(tmp_path, MERCHANTS, "channels", "POS||WEB|")
    assert dataset.scope(MerchantId("MCH-A")).merchant.channels == ("POS", "WEB")


def test_a_merchant_id_in_a_data_file_is_held_to_the_identifier_rule(tmp_path: Path) -> None:
    assert_refused(tmp_path, PAYMENTS, "merchant_id", "MC‮H-A", NOT_PLAIN)
    assert_refused(tmp_path, PAYMENTS, "merchant_id", "M" * 65, LONG)


def test_a_well_formed_merchant_id_that_no_merchant_has_is_still_an_unknown_merchant(
    tmp_path: Path,
) -> None:
    message = refusal(plant(tmp_path, PAYMENTS, "merchant_id", "MCH-NONE"))
    assert message == "data package invalid: data/payments.csv row 1: unknown merchant"


# --- an identifier or code holds a letter or a digit -------------------------------------------

MARKS_ONLY = [".", "..", "-", ":", "._-", "...", ":-.", "--"]


@pytest.mark.parametrize("value", MARKS_ONLY)
@pytest.mark.parametrize(
    "cell",
    [(PAYMENTS, "payment_id"), (ORDERS, "order_id"), (MERCHANTS, "merchant_id")],
    ids=cell_id,
)
def test_marks_alone_are_not_an_identifier(tmp_path: Path, cell: Cell, value: str) -> None:
    assert_refused(tmp_path, *cell, value, NOT_PLAIN)


@pytest.mark.parametrize("value", MARKS_ONLY)
@pytest.mark.parametrize("cell", [(PAYMENTS, "status"), (MERCHANTS, "size_band")], ids=cell_id)
def test_marks_alone_are_not_a_code(tmp_path: Path, cell: Cell, value: str) -> None:
    assert_refused(tmp_path, *cell, value, NOT_PLAIN)


@pytest.mark.parametrize("cell", OPTIONAL_IDENTIFIERS + OPTIONAL_CODES, ids=cell_id)
def test_marks_alone_are_not_an_optional_identifier_or_code_either(
    tmp_path: Path, cell: Cell
) -> None:
    assert_refused(tmp_path, *cell, "..", NOT_PLAIN)


@pytest.mark.parametrize("value", MARKS_ONLY)
def test_marks_alone_are_not_a_channel(tmp_path: Path, value: str) -> None:
    assert_refused(tmp_path, MERCHANTS, "channels", f"POS|{value}|WEB", NOT_PLAIN)


@pytest.mark.parametrize("value", ["A", "0", "a.b", "-a", "a-", "..a", "0.", "_x", "a:b"])
def test_one_letter_or_digit_with_or_without_marks_is_an_identifier_a_code_and_a_channel(
    tmp_path: Path, value: str
) -> None:
    root = plant(tmp_path, PAYMENTS, "payment_id", value)
    plant(tmp_path, PAYMENTS, "status", value)
    plant(tmp_path, MERCHANTS, "channels", f"POS|{value}")
    dataset = load_dataset(root)
    assert dataset.scope(MerchantId("MCH-A")).merchant.channels == ("POS", value)


# --- raw references (padding allowed) ----------------------------------------------------------


@pytest.mark.parametrize("cell", RAW_REFERENCES, ids=cell_id)
def test_a_reference_may_be_padded_with_spaces_and_both_forms_are_kept(
    tmp_path: Path, cell: Cell
) -> None:
    dataset = assert_loads(tmp_path, *cell, "  X-1.a:b_2   ")
    scope = dataset.scope(MerchantId("MCH-A"))
    if cell == (ORDERS, "channel_order_ref"):
        order = next(iter(scope.orders.values()))
        assert (order.channel_order_ref_raw, order.channel_order_ref) == (
            "  X-1.a:b_2   ",
            "X-1.a:b_2",
        )
    elif cell == (PAYMENTS, "provider_order_ref"):
        payment = scope.payments[0]
        assert (payment.provider_order_ref_raw, payment.provider_order_ref) == (
            "  X-1.a:b_2   ",
            "X-1.a:b_2",
        )
    else:
        line = scope.settlement_lines[0]
        assert (line.channel_order_ref_raw, line.channel_order_ref) == (
            "  X-1.a:b_2   ",
            "X-1.a:b_2",
        )


RAW_REFERENCE_FORMS = {
    "tab padding": ("\tX-1\t", NOT_PLAIN),
    "a no-break space as padding": (" X-1", NOT_PLAIN),
    "a space inside": ("X 1", NOT_PLAIN),
    "a newline": ("X-1\n", NOT_PLAIN),
    "a control character": ("X\x07-1", NOT_PLAIN),
    "the right-to-left override": ("X-1‮", NOT_PLAIN),
    "a zero-width space": ("X​-1", NOT_PLAIN),
    "a look-alike letter": ("X-а", NOT_PLAIN),
    "too long": ("X" * 65, LONG),
}


@pytest.mark.parametrize("form", list(RAW_REFERENCE_FORMS))
@pytest.mark.parametrize("cell", RAW_REFERENCES, ids=cell_id)
def test_a_reference_that_is_not_one_token_with_space_padding_refuses_the_package(
    tmp_path: Path, cell: Cell, form: str
) -> None:
    value, reason = RAW_REFERENCE_FORMS[form]
    assert_refused(tmp_path, *cell, value, reason)


@pytest.mark.parametrize("cell", RAW_REFERENCES, ids=cell_id)
def test_the_length_limit_of_a_padded_reference_counts_the_raw_cell(
    tmp_path: Path, cell: Cell
) -> None:
    assert_refused(tmp_path, *cell, " " + "X" * 63 + " ", LONG)  # 65 raw, 63 stripped
    assert_loads(tmp_path, *cell, " " + "X" * 62 + " ")  # 64 raw


@pytest.mark.parametrize("cell", [(ORDERS, "channel_order_ref"), (PAYMENTS, "provider_order_ref")])
@pytest.mark.parametrize("value", ["", "   "], ids=["empty", "only spaces"])
def test_a_reference_the_order_and_payment_files_require_cannot_be_empty(
    tmp_path: Path, cell: Cell, value: str
) -> None:
    assert_refused(tmp_path, *cell, value, NOT_PLAIN)


def test_a_settlement_line_may_have_no_reference_and_then_has_none(tmp_path: Path) -> None:
    dataset = assert_loads(tmp_path, LINES, "channel_order_ref", "")
    line = dataset.scope(MerchantId("MCH-A")).settlement_lines[0]
    assert line.channel_order_ref is None and line.channel_order_ref_raw is None


# --- kept text ---------------------------------------------------------------------------------

BAD_TEXT = {
    "a control character": ("Shop\x07One", NOT_ALLOWED),
    "the right-to-left override": ("Shop‮One", NOT_ALLOWED),
    "a zero-width space": ("Shop​One", NOT_ALLOWED),
    "a newline": ("Shop\nOne", NOT_ALLOWED),
    "a tab": ("Shop\tOne", NOT_ALLOWED),
    "a leading space": (" Shop One", NOT_ALLOWED),
    "a trailing space": ("Shop One ", NOT_ALLOWED),
    "a trailing tab": ("Shop One\t", NOT_ALLOWED),
    "too long": ("x" * 257, LONG_TEXT),
    "too long and not printable": ("x" * 256 + "‮", LONG_TEXT),
}


@pytest.mark.parametrize("form", list(BAD_TEXT))
def test_kept_text_that_is_not_plain_printable_text_refuses_the_package(
    tmp_path: Path, form: str
) -> None:
    value, reason = BAD_TEXT[form]
    assert_refused(tmp_path, MERCHANTS, "trade_name", value, reason)


@pytest.mark.parametrize("cell", KEPT_TEXT, ids=cell_id)
def test_every_kept_text_column_is_checked(tmp_path: Path, cell: Cell) -> None:
    assert_refused(tmp_path, *cell, "Shop‮One", NOT_ALLOWED)
    assert_refused(tmp_path, *cell, "x" * 257, LONG_TEXT)
    assert_refused(tmp_path, *cell, "Shop One\n", NOT_ALLOWED)


@pytest.mark.parametrize("cell", KEPT_TEXT, ids=cell_id)
def test_kept_text_of_exactly_the_largest_length_with_spaces_and_marks_is_accepted(
    tmp_path: Path, cell: Cell
) -> None:
    assert_loads(tmp_path, *cell, ("Cửa hàng / Quận 1 - ăn uống (a) " * 8)[:255] + "x")


def test_kept_text_keeps_a_printable_letter_that_is_not_ascii(tmp_path: Path) -> None:
    dataset = assert_loads(tmp_path, MERCHANTS, "trade_name", "Cửa hàng Ánh Dương а")
    assert dataset.scope(MerchantId("MCH-A")).merchant.trade_name == "Cửa hàng Ánh Dương а"


@pytest.mark.parametrize("cell", UNREAD_TEXT, ids=cell_id)
def test_text_that_is_only_read_to_derive_facts_gets_no_new_rule(
    tmp_path: Path, cell: Cell
) -> None:
    assert_loads(tmp_path, *cell, "OWNER‮\x07 \n" + "x" * 1000 + " ")


# --- integers ----------------------------------------------------------------------------------


@pytest.mark.parametrize("cell", UNSIGNED_INTEGERS, ids=cell_id)
def test_an_integer_column_that_is_not_one_of_the_six_signed_ones_refuses_a_negative(
    tmp_path: Path, cell: Cell
) -> None:
    assert_refused(tmp_path, *cell, "-1", "must not be negative")


@pytest.mark.parametrize("cell", SIGNED_INTEGERS, ids=cell_id)
def test_a_signed_integer_column_accepts_a_negative(tmp_path: Path, cell: Cell) -> None:
    assert_loads(tmp_path, *cell, "-1234")


def test_the_six_signed_columns_keep_the_negative_value_they_read(tmp_path: Path) -> None:
    assert len(SIGNED_INTEGERS) == 6
    root = plant(tmp_path, SETTLEMENTS, "net_vnd", "-11")
    plant(tmp_path, LINES, "amount_vnd", "-22")
    plant(tmp_path, BANK, "amount_vnd", "-33")
    plant(tmp_path, BANK, "balance_after_vnd", "-44")
    plant(tmp_path, CASH, "variance_vnd", "-55")
    plant(tmp_path, RECEIVABLES, "open_ar_vnd", "-66")
    scope = load_dataset(root).scope(MerchantId("MCH-A"))
    assert next(iter(scope.receivables.values())).open_ar_vnd == -66
    assert next(iter(scope.settlements.values())).net_vnd == -11
    assert scope.settlement_lines[0].amount_vnd == -22
    assert (scope.bank_lines[0].amount_vnd, scope.bank_lines[0].balance_after_vnd) == (-33, -44)
    assert scope.cash_days[0].variance_vnd == -55


MALFORMED = {
    "a plus sign": "+1",
    "a leading space": " 1",
    "a trailing space": "1 ",
    "an underscore": "1_000",
    "Arabic-Indic digits": "١٢٣",
    "full-width digits": "１２",
    "sixteen digits": "1" * 16,
    "a decimal point": "1.0",
    "an exponent": "1e3",
    "a hexadecimal number": "0x10",
    "an empty cell": "",
    "words": "many",
    "two minus signs": "--1",
    "a lone minus sign": "-",
    "a minus sign and a space": "- 1",
}


@pytest.mark.parametrize("form", list(MALFORMED))
@pytest.mark.parametrize("cell", [(PAYMENTS, "amount_vnd"), (SETTLEMENTS, "net_vnd")], ids=cell_id)
def test_an_integer_that_is_not_plain_digits_is_not_readable(
    tmp_path: Path, cell: Cell, form: str
) -> None:
    assert_refused(tmp_path, *cell, MALFORMED[form], "is not readable")


@pytest.mark.parametrize("cell", UNSIGNED_INTEGERS + SIGNED_INTEGERS, ids=cell_id)
def test_every_integer_column_reads_only_plain_digits(tmp_path: Path, cell: Cell) -> None:
    assert_refused(tmp_path, *cell, "1_000", "is not readable")
    assert_refused(tmp_path, *cell, "١", "is not readable")


@pytest.mark.parametrize("cell", SIGNED_INTEGERS, ids=cell_id)
def test_a_signed_column_refuses_a_sign_with_sixteen_digits(tmp_path: Path, cell: Cell) -> None:
    assert_refused(tmp_path, *cell, "-" + "1" * 16, "is not readable")
    assert_refused(tmp_path, *cell, "+1", "is not readable")


@pytest.mark.parametrize(
    "cell", [(ORDERS, "einvoice_form"), (ORDERS, "einvoice_number")], ids=cell_id
)
def test_an_optional_integer_is_empty_or_plain_digits(tmp_path: Path, cell: Cell) -> None:
    assert_loads(tmp_path, *cell, "")
    assert_loads(tmp_path, *cell, "0001365")
    assert_refused(tmp_path, *cell, "1_0", "is not readable")
    assert_refused(tmp_path, *cell, "-1", "must not be negative")


def test_an_empty_optional_integer_is_kept_as_none(tmp_path: Path) -> None:
    dataset = assert_loads(tmp_path, ORDERS, "einvoice_number", "")
    assert next(iter(dataset.scope(MerchantId("MCH-A")).orders.values())).einvoice_number is None


def test_leading_zeros_are_allowed_and_the_value_is_the_number(tmp_path: Path) -> None:
    root = plant(tmp_path, PAYMENTS, "amount_vnd", "000123")
    plant(tmp_path, SETTLEMENTS, "net_vnd", "-0045")
    scope = load_dataset(root).scope(MerchantId("MCH-A"))
    assert scope.payments[0].amount_vnd == 123
    assert next(iter(scope.settlements.values())).net_vnd == -45


def test_fifteen_digits_are_accepted_and_sixteen_are_not(tmp_path: Path) -> None:
    root = plant(tmp_path, PAYMENTS, "amount_vnd", "9" * 15)
    plant(tmp_path, SETTLEMENTS, "net_vnd", "-" + "9" * 15)
    scope = load_dataset(root).scope(MerchantId("MCH-A"))
    assert scope.payments[0].amount_vnd == 10**15 - 1
    assert next(iter(scope.settlements.values())).net_vnd == -(10**15 - 1)
    assert_refused(tmp_path / "again", PAYMENTS, "amount_vnd", "9" * 16, "is not readable")


# --- booleans ----------------------------------------------------------------------------------


@pytest.mark.parametrize("cell", BOOLEANS, ids=cell_id)
@pytest.mark.parametrize("value", ["true", " 1", "1 ", "yes", "", "2", "01", "-1", "True"])
def test_a_flag_is_only_zero_or_one(tmp_path: Path, cell: Cell, value: str) -> None:
    assert_refused(tmp_path, *cell, value, "is not readable")


@pytest.mark.parametrize("cell", BOOLEANS, ids=cell_id)
@pytest.mark.parametrize("value", ["0", "1"])
def test_a_flag_of_zero_or_one_is_read(tmp_path: Path, cell: Cell, value: str) -> None:
    assert_loads(tmp_path, *cell, value)


# --- ranges ------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("file", "column", "largest"), LIMITS, ids=[f"{f[1]}-{f[2]}" for f in LIMITS]
)
def test_a_value_at_the_largest_accepted_one_loads_and_one_more_is_out_of_range(
    tmp_path: Path, file: str, column: str, largest: int
) -> None:
    assert_loads(tmp_path / "at", file, column, str(largest))
    assert_loads(tmp_path / "zero", file, column, "0")
    assert_refused(tmp_path / "past", file, column, str(largest + 1), "is out of range")


@pytest.mark.parametrize(
    ("file", "column", "largest"), LIMITS, ids=[f"{f[1]}-{f[2]}" for f in LIMITS]
)
def test_a_huge_value_is_out_of_range_and_never_an_overflow(
    tmp_path: Path, file: str, column: str, largest: int
) -> None:
    assert_refused(tmp_path, file, column, "9" * 15, "is out of range")


@pytest.mark.parametrize(
    ("file", "column"), [(CONTRACTS, "sla_business_days"), (SLA, "grace_business_days")]
)
def test_a_negative_number_of_business_days_is_refused_as_negative(
    tmp_path: Path, file: str, column: str
) -> None:
    assert_refused(tmp_path, file, column, "-3", "must not be negative")


def test_the_new_limits_are_parameters_of_our_own_with_a_reason() -> None:
    names = {f.name for f in dataclasses.fields(RuleParams)}
    expected = {
        "text_max_length": 256,
        "integer_max_digits": 15,
        "business_days_max": 30,
        "basis_points_max": 10_000,
        "package_file_max_bytes": 67_108_864,
    }
    assert set(expected) <= names
    for name, value in expected.items():
        param = getattr(DEFAULT_PARAMS, name)
        assert param.value == value, name
        assert param.kind is Kind.OURS, name
        assert param.source.strip(), name


# --- the manifest names files inside the package only ------------------------------------------

OUTSIDE = "data package invalid: manifest _manifest.json names a file outside the package"


def package_with_manifest_entry(tmp_path: Path, name: str, content: bytes | None) -> Path:
    """A copy of mini whose manifest also lists `name`, with the MD5 and row count of `content`
    (a file that does not exist when `content` is None, so that the entry could not be met)."""
    root = tmp_path / "package"
    shutil.copytree(MINI, root)
    manifest = json.loads((root / MANIFEST).read_text(encoding="utf-8"))
    md5 = hashlib.md5(content).hexdigest() if content is not None else "0" * 32
    manifest["files"] = {name: {"rows": 1, "md5": md5}, **manifest["files"]}
    (root / MANIFEST).write_text(json.dumps(manifest), encoding="utf-8")
    return root


def readable_outside(tmp_path: Path) -> tuple[Path, bytes]:
    content = b"merchant_id\nMCH-A\n"
    outside = tmp_path / "outside.csv"
    outside.write_bytes(content)
    return outside, content


def test_an_absolute_file_name_is_refused_whether_or_not_the_file_exists(tmp_path: Path) -> None:
    outside, content = readable_outside(tmp_path)
    existing = package_with_manifest_entry(tmp_path / "a", str(outside), content)
    missing = package_with_manifest_entry(tmp_path / "b", str(tmp_path / "no-such.csv"), None)
    assert refusal(existing) == OUTSIDE
    assert refusal(missing) == OUTSIDE


def test_a_name_with_a_parent_part_is_refused_whether_or_not_the_file_exists(
    tmp_path: Path,
) -> None:
    _, content = readable_outside(tmp_path)  # tmp_path/outside.csv, two levels above data/
    existing = package_with_manifest_entry(tmp_path / "a", "../../outside.csv", content)
    missing = package_with_manifest_entry(tmp_path / "b", "../../no-such.csv", None)
    assert refusal(existing) == OUTSIDE
    assert refusal(missing) == OUTSIDE


def test_a_parent_part_is_refused_even_when_the_path_comes_back_inside(tmp_path: Path) -> None:
    content = (MINI / "data" / "merchants.csv").read_bytes()
    root = package_with_manifest_entry(tmp_path, "data/../data/merchants.csv", content)
    assert refusal(root) == OUTSIDE


def test_a_symbolic_link_that_leads_outside_is_refused_whether_or_not_the_target_exists(
    tmp_path: Path,
) -> None:
    outside, content = readable_outside(tmp_path)
    existing = package_with_manifest_entry(tmp_path / "a", "data/link.csv", content)
    (existing / "data" / "link.csv").symlink_to(outside)
    missing = package_with_manifest_entry(tmp_path / "b", "data/link.csv", None)
    (missing / "data" / "link.csv").symlink_to(tmp_path / "no-such.csv")
    assert refusal(existing) == OUTSIDE
    assert refusal(missing) == OUTSIDE


def test_no_file_outside_the_package_is_read_before_the_refusal(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    outside, content = readable_outside(tmp_path)
    links = package_with_manifest_entry(tmp_path / "a", "data/link.csv", content)
    (links / "data" / "link.csv").symlink_to(outside)
    absolute = package_with_manifest_entry(tmp_path / "b", str(outside), content)
    parent = package_with_manifest_entry(tmp_path / "c", "../../outside.csv", content)
    opened: list[Path] = []
    real_read_bytes = Path.read_bytes
    real_open = Path.open

    def spy_read_bytes(self: Path) -> bytes:
        opened.append(self)
        return real_read_bytes(self)

    def spy_open(self: Path, *args: Any, **kwargs: Any) -> Any:
        opened.append(self)
        return real_open(self, *args, **kwargs)

    monkeypatch.setattr(Path, "read_bytes", spy_read_bytes)
    monkeypatch.setattr(Path, "open", spy_open)
    for root in (links, absolute, parent):
        opened.clear()
        assert refusal(root) == OUTSIDE
        assert all(p.resolve().is_relative_to(root.resolve()) for p in opened), opened


def test_a_file_name_that_is_a_folder_inside_the_package_is_missing_or_unreadable(
    tmp_path: Path,
) -> None:
    root = package_with_manifest_entry(tmp_path, "data/folder.csv", None)
    (root / "data" / "folder.csv").mkdir()
    assert refusal(root) == ("data package invalid: file missing or unreadable: data/folder.csv")


def test_a_file_name_inside_the_package_that_does_not_exist_is_missing_or_unreadable(
    tmp_path: Path,
) -> None:
    root = package_with_manifest_entry(tmp_path, "data/gone.csv", None)
    assert refusal(root) == "data package invalid: file missing or unreadable: data/gone.csv"


@pytest.mark.parametrize(
    "name",
    [
        "data/\x1b[31mred.csv",
        "data/a\x07b.csv",
        "data/a\nb.csv",
        "data/my file.csv",
        "data//merchants.csv",
        "./data/merchants.csv",
        "data/./merchants.csv",
        "data/merchants.csv/",
        "/data/merchants.csv",
        "data/" + "a" * 65 + ".csv",
        "data/café.csv",
        "data/ab‮cd.csv",
        "",
    ],
    ids=[
        "escape sequence",
        "control character",
        "newline",
        "space",
        "empty part",
        "leading dot part",
        "inner dot part",
        "trailing slash",
        "leading slash",
        "part of 65 characters",
        "non-ASCII letter",
        "right-to-left override",
        "empty name",
    ],
)
def test_a_manifest_name_with_a_part_that_is_not_a_token_is_refused_without_being_shown(
    tmp_path: Path, name: str
) -> None:
    root = package_with_manifest_entry(tmp_path, name, None)
    message = refusal(root)
    assert message == OUTSIDE
    assert not name or name not in message


def test_a_manifest_name_of_tokens_with_dots_dashes_and_colons_is_accepted(
    tmp_path: Path,
) -> None:
    _, content = readable_outside(tmp_path)  # one row: the manifest entry says one row
    root = package_with_manifest_entry(tmp_path, "data/a.b-c_d/extra.csv", content)
    (root / "data" / "a.b-c_d").mkdir()
    (root / "data" / "a.b-c_d" / "extra.csv").write_bytes(content)
    assert load_dataset(root).merchant_ids() == ("MCH-A", "MCH-B", "MCH-C")


def test_a_manifest_name_part_of_exactly_64_characters_is_accepted(tmp_path: Path) -> None:
    _, content = readable_outside(tmp_path)
    name = "data/" + "a" * 60 + ".csv"
    root = package_with_manifest_entry(tmp_path, name, content)
    (root / name).write_bytes(content)
    assert load_dataset(root).merchant_ids() == ("MCH-A", "MCH-B", "MCH-C")


def test_a_manifest_name_refused_for_its_form_is_refused_before_anything_is_opened(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root = package_with_manifest_entry(tmp_path, "data/my file.csv", None)
    opened: list[str] = []
    real_open = os.open

    def spy(path: Any, *args: Any, **kwargs: Any) -> int:
        opened.append(str(path))
        return real_open(path, *args, **kwargs)

    monkeypatch.setattr(os, "open", spy)
    message = refusal(root)
    assert message == OUTSIDE
    assert [p for p in opened if "my file" in p or p.endswith("merchants.csv")] == []


# --- no symbolic link is followed, and no file but a regular one is read -----------------------


def move_data_aside(root: Path) -> None:
    """The package's `data` folder becomes a link to a folder next to it, inside the package."""
    (root / "data").rename(root / "data-real")
    (root / "data").symlink_to("data-real")


def test_a_symbolic_link_to_a_file_inside_the_package_is_refused(tmp_path: Path) -> None:
    _, content = readable_outside(tmp_path)
    root = package_with_manifest_entry(tmp_path, "data/link.csv", content)
    (root / "data" / "one.csv").write_bytes(content)
    (root / "data" / "link.csv").symlink_to("one.csv")
    assert refusal(root) == OUTSIDE


def test_a_symbolic_link_for_a_folder_inside_the_package_is_refused(tmp_path: Path) -> None:
    root = tmp_path / "package"
    shutil.copytree(MINI, root)
    move_data_aside(root)
    assert refusal(root) == OUTSIDE


def test_a_symbolic_link_for_an_inner_folder_is_refused(tmp_path: Path) -> None:
    _, content = readable_outside(tmp_path)
    root = package_with_manifest_entry(tmp_path, "data/inner/merchants.csv", content)
    (root / "data" / "real").mkdir()
    (root / "data" / "real" / "merchants.csv").write_bytes(content)
    (root / "data" / "inner").symlink_to("real")
    assert refusal(root) == OUTSIDE


def test_a_symbolic_link_into_a_loop_outside_the_package_is_refused_as_outside(
    tmp_path: Path,
) -> None:
    loop = tmp_path / "loop"
    loop.mkdir()
    (loop / "a").symlink_to(loop / "b")
    (loop / "b").symlink_to(loop / "a")
    root = package_with_manifest_entry(tmp_path / "pkg", "data/link.csv", None)
    (root / "data" / "link.csv").symlink_to(loop / "a")
    assert refusal(root) == OUTSIDE


def test_a_symbolic_link_to_itself_is_refused_as_outside(tmp_path: Path) -> None:
    root = package_with_manifest_entry(tmp_path, "data/link.csv", None)
    (root / "data" / "link.csv").symlink_to("link.csv")
    assert refusal(root) == OUTSIDE


def test_a_broken_symbolic_link_is_refused_as_outside(tmp_path: Path) -> None:
    root = package_with_manifest_entry(tmp_path, "data/link.csv", None)
    (root / "data" / "link.csv").symlink_to("no-such-file.csv")
    assert refusal(root) == OUTSIDE


def test_no_path_outside_the_package_is_looked_at_when_a_link_leads_there(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    outside, content = readable_outside(tmp_path)
    root = package_with_manifest_entry(tmp_path / "pkg", "data/link.csv", content)
    (root / "data" / "link.csv").symlink_to(outside)
    seen: list[str] = []

    def record(real: Any) -> Any:
        def spy(path: Any, *args: Any, **kwargs: Any) -> Any:
            seen.append(str(path))
            return real(path, *args, **kwargs)

        return spy

    def record_resolve(real: Any) -> Any:
        def spy(self: Path, *args: Any, **kwargs: Any) -> Any:
            seen.append(str(self))
            return real(self, *args, **kwargs)

        return spy

    monkeypatch.setattr(os, "stat", record(os.stat))
    monkeypatch.setattr(os, "lstat", record(os.lstat))
    monkeypatch.setattr(os, "open", record(os.open))
    monkeypatch.setattr(os.path, "realpath", record(os.path.realpath))
    monkeypatch.setattr(Path, "resolve", record_resolve(Path.resolve))
    assert refusal(root) == OUTSIDE
    outside_seen = [
        p
        for p in seen
        if os.path.isabs(p)
        and p.startswith(str(tmp_path))
        and not p.startswith(str(root))
        and p != str(tmp_path)
    ]
    assert outside_seen == []


def test_the_package_folder_reached_through_a_link_still_loads(tmp_path: Path) -> None:
    real = tmp_path / "real"
    shutil.copytree(MINI, real)
    link = tmp_path / "link-to-package"
    link.symlink_to(real)
    assert load_dataset(link).merchant_ids() == ("MCH-A", "MCH-B", "MCH-C")


def test_a_pipe_inside_the_package_is_missing_or_unreadable_at_once(tmp_path: Path) -> None:
    root = package_with_manifest_entry(tmp_path, "data/pipe.csv", None)
    pipe = root / "data" / "pipe.csv"
    os.mkfifo(pipe)
    outcome: list[str] = []

    def load() -> None:
        try:
            load_dataset(root)
        except DatasetError as error:
            outcome.append(str(error))

    worker = threading.Thread(target=load, daemon=True)
    worker.start()
    worker.join(10)
    hung = worker.is_alive()
    if hung:  # let a reader that is still waiting go, so that the test run can end
        release = os.open(pipe, os.O_RDWR | os.O_NONBLOCK)
        worker.join(5)
        os.close(release)
    assert not hung, "reading a pipe blocked the load"
    assert outcome == ["data package invalid: file missing or unreadable: data/pipe.csv"]


# --- the manifest is read once and a file has a size limit -------------------------------------


def test_the_digest_of_the_manifest_is_that_of_the_bytes_on_disk() -> None:
    expected = hashlib.sha256((MINI / MANIFEST).read_bytes()).hexdigest()
    assert load_dataset(MINI).manifest_digest == expected


def test_the_manifest_is_opened_once_and_the_digest_is_of_what_was_checked(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root = tmp_path / "package"
    shutil.copytree(MINI, root)
    opened: list[str] = []
    real_os_open, real_read_bytes, real_path_open = os.open, Path.read_bytes, Path.open

    def spy_os_open(path: Any, *args: Any, **kwargs: Any) -> int:
        if str(path).endswith("_manifest.json"):
            opened.append("os.open")
        return real_os_open(path, *args, **kwargs)

    def spy_read_bytes(self: Path) -> bytes:
        if self.name == "_manifest.json":
            opened.append("read_bytes")
        return real_read_bytes(self)

    def spy_path_open(self: Path, *args: Any, **kwargs: Any) -> Any:
        if self.name == "_manifest.json":
            opened.append("Path.open")
        return real_path_open(self, *args, **kwargs)

    monkeypatch.setattr(os, "open", spy_os_open)
    monkeypatch.setattr(Path, "read_bytes", spy_read_bytes)
    monkeypatch.setattr(Path, "open", spy_path_open)
    dataset = load_dataset(root)
    assert len(opened) == 1, opened
    assert dataset.manifest_digest == hashlib.sha256((root / MANIFEST).read_bytes()).hexdigest()


def test_a_file_larger_than_the_limit_is_refused_by_its_size_before_it_is_read(
    tmp_path: Path,
) -> None:
    root = package_with_manifest_entry(tmp_path, "data/big.csv", None)
    with (root / "data" / "big.csv").open("wb") as handle:
        handle.truncate(67_108_865)  # a sparse file: nothing is written to the disk
    assert refusal(root) == "data package invalid: data/big.csv is larger than 67108864 bytes"


# --- a repeated key names the file and never the key -------------------------------------------


def clash(tmp_path: Path, file: str, key: str, group: str | None) -> Path:
    """A copy of mini in which the second of two rows that belong together repeats the first
    row's key."""
    root = tmp_path / "package"
    shutil.copytree(MINI, root)

    def edit(rows: list[list[str]]) -> list[list[str]]:
        header = rows[0]
        key_at = header.index(key)
        group_at = header.index(group) if group else None
        seen: dict[str, list[str]] = {}
        for row in rows[1:]:
            owner = row[group_at] if group_at is not None else ""
            if owner in seen:
                row[key_at] = seen[owner][key_at]
                return rows
            seen[owner] = row
        raise AssertionError(f"{file} has no two rows of one {group}")

    edit_rows(root, file, edit)
    return root


@pytest.mark.parametrize(
    ("file", "key", "group"),
    [
        (MERCHANTS, "merchant_id", None),
        (ORDERS, "order_id", "merchant_id"),
        (SETTLEMENTS, "settlement_id", "merchant_id"),
        (RECEIVABLES, "order_id", "merchant_id"),
        (SHIPMENTS, "order_id", "merchant_id"),
    ],
    ids=["merchants", "orders", "settlements", "receivables", "shipments"],
)
def test_a_repeated_key_refuses_the_package_naming_the_file_and_not_the_key(
    tmp_path: Path, file: str, key: str, group: str | None
) -> None:
    message = refusal(clash(tmp_path, file, key, group))
    assert message == f"data package invalid: duplicate key in {file}"


def test_the_key_of_a_clash_is_not_in_the_message(tmp_path: Path) -> None:
    root = plant(tmp_path, ORDERS, "order_id", "ORD-0001", row=2)  # row 1 already is ORD-0001
    message = refusal(root)
    assert message == "data package invalid: duplicate key in data/sales_orders.csv"
    assert "ORD-0001" not in message


def test_asking_for_a_merchant_the_package_does_not_have_says_so(tmp_path: Path) -> None:
    dataset = load_dataset(MINI)
    with pytest.raises(DatasetError) as caught:
        dataset.scope(MerchantId("MCH-NONE"))
    assert str(caught.value) == "unknown merchant: MCH-NONE"


# --- what still loads --------------------------------------------------------------------------


def test_the_mini_data_set_loads_with_its_three_merchants() -> None:
    dataset = load_dataset(MINI)
    assert dataset.merchant_ids() == ("MCH-A", "MCH-B", "MCH-C")


def test_a_copy_of_mini_with_its_manifest_refreshed_but_no_cell_changed_loads(
    tmp_path: Path,
) -> None:
    root = tmp_path / "package"
    shutil.copytree(MINI, root)
    edit_rows(root, ORDERS, lambda rows: rows)
    assert load_dataset(root).merchant_ids() == ("MCH-A", "MCH-B", "MCH-C")


@pytest.mark.data
def test_the_organisers_package_loads_with_its_forty_merchants(data_root: Path) -> None:
    dataset = load_dataset(data_root)
    assert len(dataset.merchant_ids()) == 40


# --- the token rule is written once ------------------------------------------------------------


def test_the_character_set_of_an_identifier_is_written_in_one_place_only() -> None:
    class_text = "A-Za-z0-9._:-"
    places = [
        str(p.relative_to(SRC))
        for p in sorted(SRC.rglob("*.py"))
        if class_text in p.read_text(encoding="utf-8")
    ]
    assert len(places) == 1, places


@pytest.mark.parametrize(
    "cell", [(MERCHANTS, "merchant_id"), (PAYMENTS, "merchant_id")], ids=cell_id
)
def test_a_merchant_id_longer_than_the_merchant_limit_is_refused(
    tmp_path: Path, cell: Cell
) -> None:
    assert DEFAULT_CASE_PARAMS.merchant_id_max_length.value == 48
    assert_refused(tmp_path, *cell, "M" * 49, "is longer than 48 characters")


def test_the_identifier_limit_of_the_rule_parameters_is_unchanged() -> None:
    assert DEFAULT_PARAMS.identifier_max_length.value == 64


@pytest.mark.parametrize("prefix", ["DEMO-OWNER-", "DEMO-ACCOUNTANT-", "DEMO-SECOND-"])
def test_a_demo_user_id_built_from_the_longest_merchant_id_fits_the_sign_in_field(
    prefix: str,
) -> None:
    from mra.api.schemas import SessionRequest

    SessionRequest(user_id=prefix + "M" * DEFAULT_CASE_PARAMS.merchant_id_max_length.value)
