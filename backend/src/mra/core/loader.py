"""Read the organisers' data package into typed records, checked against its manifest."""

import csv
import errno
import hashlib
import io
import json
import os
import re
import stat
from collections import defaultdict
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from datetime import date, datetime
from functools import partial
from pathlib import Path, PurePath
from types import MappingProxyType
from typing import Any

from mra.core.identifier_rule import NAME_PART, PADDED_TOKEN, TOKEN
from mra.core.params import DEFAULT_CASE_PARAMS, DEFAULT_PARAMS
from mra.core.records import (
    PACKAGE_TZ,
    Account,
    BankLine,
    BankLineId,
    CashDay,
    ContractId,
    ContractRow,
    CounterpartyKind,
    JournalId,
    JournalLine,
    Merchant,
    MerchantId,
    Order,
    OrderId,
    Payment,
    PaymentId,
    PracticeRow,
    ReceivableRow,
    Reference,
    Refund,
    RefundId,
    RootCause,
    Settlement,
    SettlementId,
    SettlementLine,
    SettlementLineId,
    Shipment,
    ShipmentId,
    SlaPolicy,
)
from mra.core.scope import MerchantScope

Row = Mapping[str, str]

MANIFEST = "data/_manifest.json"
PRACTICE_SET = "practice_set/practice_t2_payouts.csv"


_OUTSIDE = "data package invalid: manifest _manifest.json names a file outside the package"

# Native Windows has no descriptor-relative open and no O_NOFOLLOW or O_DIRECTORY.
_DESCRIPTOR_OPEN: bool = (
    os.open in os.supports_dir_fd and hasattr(os, "O_NOFOLLOW") and hasattr(os, "O_DIRECTORY")
)


class DatasetError(Exception):
    """The data package is absent, incomplete, or does not match its manifest."""


@dataclass(frozen=True, slots=True)
class Dataset:
    reference: Reference
    _scopes: Mapping[MerchantId, MerchantScope] = field(repr=False)
    manifest_digest: str = ""  # SHA-256 of the manifest file; part of a run's identity

    def merchant_ids(self) -> tuple[MerchantId, ...]:
        return tuple(sorted(self._scopes))

    def scope(self, merchant_id: MerchantId) -> MerchantScope:
        try:
            return self._scopes[merchant_id]
        except KeyError:
            raise DatasetError(f"unknown merchant: {merchant_id}") from None


# --- cell readers: an empty cell is None -----------------------------------------------------


class _CellError(Exception):
    """A cell could not be read or is not allowed; carries the column name and one fixed reason,
    and never the cell's content."""

    def __init__(self, column: str, reason: str = "is not readable") -> None:
        super().__init__(column)
        self.column = column
        self.reason = reason


_HOURS_PER_DAY = 24


def _s(row: Row, key: str) -> str:
    """A text that is read only to derive facts from it: no rule."""
    return row[key]


def _token(key: str, value: str) -> str:
    """An identifier or code: one short token. The length is checked before the characters."""
    limit = DEFAULT_PARAMS.identifier_max_length.value
    if len(value) > limit:
        raise _CellError(key, f"is longer than {limit} characters")
    if TOKEN.fullmatch(value) is None:
        raise _CellError(key, "is not a plain identifier")
    return value


def _id(row: Row, key: str) -> str:
    return _token(key, row[key])


def _merchant_id(row: Row, key: str) -> str:
    """A merchant id: an identifier, and short enough for the demo user id built from it."""
    value = _id(row, key)
    limit = DEFAULT_CASE_PARAMS.merchant_id_max_length.value
    if len(value) > limit:
        raise _CellError(key, f"is longer than {limit} characters")
    return value


def _oid(row: Row, key: str) -> str | None:
    return _token(key, row[key]) if row[key] else None


def _ref(row: Row, key: str) -> str:
    """A raw reference: one token, padded with spaces at most. The raw cell is returned."""
    value = row[key]
    limit = DEFAULT_PARAMS.identifier_max_length.value
    if len(value) > limit:
        raise _CellError(key, f"is longer than {limit} characters")
    if PADDED_TOKEN.fullmatch(value) is None:
        raise _CellError(key, "is not a plain identifier")
    return value


def _oref(row: Row, key: str) -> str | None:
    return _ref(row, key) if row[key] else None


def _text(row: Row, key: str) -> str:
    """A text that is kept: printable, not padded, not long."""
    value = row[key]
    limit = DEFAULT_PARAMS.text_max_length.value
    if len(value) > limit:
        raise _CellError(key, f"is longer than {limit} characters")
    if not value.isprintable() or value != value.strip():
        raise _CellError(key, "has a character that is not allowed")
    return value


def _i(row: Row, key: str, *, signed: bool = False, largest: int | None = None) -> int:
    """Plain ASCII digits (a leading minus only where the column is signed), at most the
    configured number of digits, and no more than `largest` when a bound is given."""
    digits = DEFAULT_PARAMS.integer_max_digits.value
    if re.fullmatch(f"-?[0-9]{{1,{digits}}}", row[key]) is None:
        raise _CellError(key)
    value = int(row[key])
    if row[key].startswith("-") and not signed:
        raise _CellError(key, "must not be negative")
    if largest is not None and value > largest:
        raise _CellError(key, "is out of range")
    return value


def _oi(row: Row, key: str) -> int | None:
    return _i(row, key) if row[key] else None


def _bps(row: Row, key: str) -> int:
    return _i(row, key, largest=DEFAULT_PARAMS.basis_points_max.value)


def _days(row: Row, key: str) -> int:
    return _i(row, key, largest=DEFAULT_PARAMS.business_days_max.value)


def _hour(row: Row, key: str) -> int:
    return _i(row, key, largest=_HOURS_PER_DAY)


def _b(row: Row, key: str) -> bool:
    if row[key] not in ("0", "1"):
        raise _CellError(key)
    return row[key] == "1"


def _d(row: Row, key: str) -> date:
    try:
        return date.fromisoformat(row[key])
    except ValueError:
        raise _CellError(key) from None


def _od(row: Row, key: str) -> date | None:
    return _d(row, key) if row[key] else None


def _dt(row: Row, key: str) -> datetime:
    try:
        value = datetime.fromisoformat(row[key])
    except ValueError:
        raise _CellError(key) from None
    return value if value.tzinfo else value.replace(tzinfo=PACKAGE_TZ)


def _odt(row: Row, key: str) -> datetime | None:
    return _dt(row, key) if row[key] else None


# --- reading and checking files --------------------------------------------------------------
# Messages name a file, a row and a column. They never carry a cell or any file content.


def _decode_rows(name: str, raw: bytes) -> list[dict[str, str]]:
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise DatasetError(
            f"data package invalid: {name} is not valid UTF-8 at byte {exc.start}"
        ) from None
    try:
        rows = list(csv.DictReader(io.StringIO(text, newline="")))
    except csv.Error:
        raise DatasetError(f"data package invalid: {name} is not readable as CSV") from None
    for number, row in enumerate(rows, 1):
        if None in row or None in row.values():
            raise DatasetError(
                f"data package invalid: {name} row {number} has the wrong number of columns"
            )
    return rows


def _read_file(root: Path, name: str) -> bytes:
    """The bytes of a regular file inside the package folder. The name is `/`-separated parts that
    are each a plain name part. The file is opened part by part from the folder, never through a
    symbolic link, and read from the handle it was checked on. A name that is not plain, or that
    holds a link, is refused with one message whatever it leads to."""
    _check_name(name)
    parts = name.split("/")
    try:
        if _DESCRIPTOR_OPEN:
            return _read_by_descriptor(root, parts, name)
        return _read_by_link_check(root, parts, name)
    except OSError:
        raise _missing(name) from None


def _missing(name: str) -> DatasetError:
    return DatasetError(f"data package invalid: file missing or unreadable: {name}")


def _read_checked(handle: int, name: str) -> bytes:
    """Reads an open file if it is regular and within the size limit. The size is checked first and
    again on what is read, so a file that grows after the check is not read past the limit."""
    status = os.fstat(handle)
    if not stat.S_ISREG(status.st_mode):
        raise _missing(name)
    limit = DEFAULT_PARAMS.package_file_max_bytes.value
    if status.st_size > limit:
        raise DatasetError(f"data package invalid: {name} is larger than {limit} bytes")
    with open(handle, "rb", closefd=False) as stream:
        data = stream.read(limit + 1)
    if len(data) > limit:
        raise DatasetError(f"data package invalid: {name} is larger than {limit} bytes")
    return data


def _read_by_descriptor(root: Path, parts: list[str], name: str) -> bytes:
    flags = os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC
    opened: list[int] = []
    try:
        opened.append(os.open(root, os.O_RDONLY | os.O_DIRECTORY | os.O_CLOEXEC))
        for part in parts[:-1]:
            opened.append(_open_below(opened[-1], part, flags | os.O_DIRECTORY))
        opened.append(_open_below(opened[-1], parts[-1], flags | os.O_NONBLOCK))
        return _read_checked(opened[-1], name)
    finally:
        for descriptor in reversed(opened):
            os.close(descriptor)


def _read_by_link_check(root: Path, parts: list[str], name: str) -> bytes:
    """Where the platform has no descriptor-relative open: each part is looked at from the folder
    down and a link or junction is refused. A part can still be swapped for a link between this
    look and the open; that race stays on this path."""
    path = root
    for part in parts:
        joined = _joined_inside(path, part)
        if joined is None:
            raise DatasetError(_OUTSIDE)
        path = joined
        if stat.S_ISLNK(os.lstat(path).st_mode) or path.is_junction():
            raise DatasetError(_OUTSIDE)
    if not stat.S_ISREG(os.lstat(path).st_mode):
        raise _missing(name)
    handle = os.open(path, os.O_RDONLY | getattr(os, "O_BINARY", 0) | getattr(os, "O_NONBLOCK", 0))
    try:
        return _read_checked(handle, name)
    finally:
        os.close(handle)


def _joined_inside[P: PurePath](parent: P, part: str) -> P | None:
    """`parent` joined with one part, or None when the part has a drive or an anchor, is `.` or
    `..`, or does not land directly under `parent`. Read with the flavour of `parent`, so a Windows
    drive such as `C:` is seen where it would replace the folder."""
    alone = type(parent)(part)
    if alone.drive or alone.anchor or part in (".", ".."):
        return None
    joined = parent.joinpath(part)
    return joined if joined.parent == parent else None


def _check_name(name: str) -> None:
    limit = DEFAULT_PARAMS.identifier_max_length.value
    for part in name.split("/"):
        if len(part) > limit or NAME_PART.fullmatch(part) is None or part in (".", ".."):
            raise DatasetError(_OUTSIDE)


def _open_below(parent: int, part: str, flags: int) -> int:
    """Opens `part` inside the folder `parent` without following a link."""
    try:
        return os.open(part, flags, dir_fd=parent)
    except OSError as error:
        if error.errno == errno.ELOOP or (error.errno == errno.ENOTDIR and _is_link(parent, part)):
            raise DatasetError(_OUTSIDE) from None
        raise


def _is_link(parent: int, part: str) -> bool:
    try:
        return stat.S_ISLNK(os.stat(part, dir_fd=parent, follow_symlinks=False).st_mode)
    except OSError:
        return False


def _verified_tables(root: Path) -> tuple[dict[str, list[dict[str, str]]], str]:
    """Every file named in the manifest, after its row count and MD5 have been checked, and the
    SHA-256 of the manifest bytes that were read for that check."""
    if not root.is_dir():
        raise DatasetError(f"data package not found: folder does not exist: {root}")
    manifest_bytes = _read_file(root, MANIFEST)
    try:
        manifest = json.loads(manifest_bytes.decode("utf-8"))
        files: dict[str, Any] = manifest["files"]
        expected = {n: (str(i["md5"]), int(i["rows"])) for n, i in files.items()}
    except (ValueError, KeyError, TypeError, AttributeError):
        raise DatasetError(f"data package invalid: manifest {MANIFEST} is malformed") from None
    for name in expected:
        _check_name(name)
    tables: dict[str, list[dict[str, str]]] = {}
    for name, (md5, count) in expected.items():
        raw = _read_file(root, name)
        if hashlib.md5(raw).hexdigest() != md5:
            raise DatasetError(f"data package invalid: MD5 mismatch for {name}")
        rows = _decode_rows(name, raw)
        if len(rows) != count:
            raise DatasetError(
                f"data package invalid: {name} has {len(rows)} rows, manifest says {count}"
            )
        tables[name] = rows
    return tables, hashlib.sha256(manifest_bytes).hexdigest()


def _table(tables: Mapping[str, list[dict[str, str]]], name: str) -> list[dict[str, str]]:
    try:
        return tables[name]
    except KeyError:
        raise DatasetError(f"data package invalid: {name} is not listed in the manifest") from None


def _build[T](name: str, number: int, build: Callable[[Row], T], row: Row) -> T:
    try:
        return build(row)
    except _CellError as exc:
        raise DatasetError(
            f"data package invalid: {name} row {number}: column {exc.column} {exc.reason}"
        ) from None
    except KeyError as exc:
        raise DatasetError(
            f"data package invalid: {name} row {number}: column {exc.args[0]} is missing"
        ) from None


def _build_all[T](name: str, rows: list[dict[str, str]], build: Callable[[Row], T]) -> list[T]:
    return [_build(name, n, build, row) for n, row in enumerate(rows, 1)]


def _unique[K, V](name: str, items: list[V], key: Callable[[V], K]) -> Mapping[K, V]:
    """A read-only mapping; a repeated key is invalid data."""
    mapping: dict[K, V] = {}
    for item in items:
        k = key(item)
        if k in mapping:
            raise DatasetError(f"data package invalid: duplicate key in {name}")
        mapping[k] = item
    return MappingProxyType(mapping)


# --- row to record ---------------------------------------------------------------------------


def _merchant(r: Row) -> Merchant:
    return Merchant(
        merchant_id=MerchantId(_merchant_id(r, "merchant_id")),
        trade_name=_text(r, "trade_name"),
        business_type=_id(r, "business_type"),
        industry_code=_id(r, "industry_code"),
        industry_name=_text(r, "industry_name"),
        city=_text(r, "city"),
        district=_text(r, "district"),
        vat_registered=_b(r, "vat_registered"),
        size_band=_id(r, "size_band"),
        bank_name=_text(r, "bank_name"),
        onboarded_date=_d(r, "onboarded_date"),
        channels=tuple(_token("channels", c) for c in r["channels"].split("|") if c),
    )


def _order(r: Row) -> Order:
    return Order(
        order_id=OrderId(_id(r, "order_id")),
        merchant_id=MerchantId(_merchant_id(r, "merchant_id")),
        channel_code=_id(r, "channel_code"),
        channel_order_ref_raw=_ref(r, "channel_order_ref"),
        channel_order_ref=r["channel_order_ref"].strip(),
        order_time=_dt(r, "order_time"),
        fulfillment_status=_id(r, "fulfillment_status"),
        promise_deliver_by=_odt(r, "promise_deliver_by"),
        delivered_at=_odt(r, "delivered_at"),
        cancelled_at=_odt(r, "cancelled_at"),
        oms_payment_status=_id(r, "oms_payment_status"),
        oms_settlement_status=_id(r, "oms_settlement_status"),
        oms_paid_amount_vnd=_i(r, "oms_paid_amount_vnd"),
        currency=_id(r, "currency"),
        gmv_vnd=_i(r, "gmv_vnd"),
        discount_merchant_vnd=_i(r, "discount_merchant_vnd"),
        discount_platform_vnd=_i(r, "discount_platform_vnd"),
        shipping_customer_vnd=_i(r, "shipping_customer_vnd"),
        shipping_merchant_vnd=_i(r, "shipping_merchant_vnd"),
        seller_basis_vnd=_i(r, "seller_basis_vnd"),
        customer_payable_vnd=_i(r, "customer_payable_vnd"),
        vat_rate_bps=_bps(r, "vat_rate_bps"),
        vat_base_vnd=_i(r, "vat_base_vnd"),
        vat_amount_vnd=_i(r, "vat_amount_vnd"),
        einvoice_status=_id(r, "einvoice_status"),
        einvoice_form=_oi(r, "einvoice_form"),
        einvoice_series=_oid(r, "einvoice_series"),
        einvoice_number=_oi(r, "einvoice_number"),
        einvoice_issued_at=_odt(r, "einvoice_issued_at"),
    )


def _payment(r: Row) -> Payment:
    return Payment(
        payment_id=PaymentId(_id(r, "payment_id")),
        merchant_id=MerchantId(_merchant_id(r, "merchant_id")),
        order_id=OrderId(_id(r, "order_id")),
        channel_code=_id(r, "channel_code"),
        provider_code=_id(r, "provider_code"),
        method_code=_id(r, "method_code"),
        provider_txn_id=_oid(r, "provider_txn_id"),
        provider_order_ref_raw=_ref(r, "provider_order_ref"),
        provider_order_ref=r["provider_order_ref"].strip(),
        initiated_at=_dt(r, "initiated_at"),
        completed_at=_odt(r, "completed_at"),
        status=_id(r, "status"),
        amount_vnd=_i(r, "amount_vnd"),
        fee_vnd=_i(r, "fee_vnd"),
        net_vnd=_i(r, "net_vnd"),
        failure_reason=_oid(r, "failure_reason"),
    )


def _settlement(r: Row) -> Settlement:
    return Settlement(
        settlement_id=SettlementId(_id(r, "settlement_id")),
        merchant_id=MerchantId(_merchant_id(r, "merchant_id")),
        provider_code=_id(r, "provider_code"),
        settlement_date=_d(r, "settlement_date"),
        status=_id(r, "status"),
        gross_credit_vnd=_i(r, "gross_credit_vnd"),
        gross_debit_vnd=_i(r, "gross_debit_vnd"),
        net_vnd=_i(r, "net_vnd", signed=True),
        bank_reference=_id(r, "bank_reference"),
        paid_out_at=_dt(r, "paid_out_at"),
    )


def _settlement_line(r: Row) -> SettlementLine:
    ref = _oref(r, "channel_order_ref")
    return SettlementLine(
        line_id=SettlementLineId(_id(r, "line_id")),
        settlement_id=SettlementId(_id(r, "settlement_id")),
        merchant_id=MerchantId(_merchant_id(r, "merchant_id")),
        provider_code=_id(r, "provider_code"),
        channel_order_ref_raw=ref,
        channel_order_ref=(ref.strip() or None) if ref else None,
        provider_txn_id=_oid(r, "provider_txn_id"),
        line_type=_id(r, "line_type"),
        amount_vnd=_i(r, "amount_vnd", signed=True),
    )


def derive_bank_facts(
    counterparty: str,
    description: str,
    own_bank: str,
    own_account_name: str,
    provider_codes: frozenset[str],
    order_refs: frozenset[str],
) -> tuple[CounterpartyKind, str | None, tuple[str, ...]]:
    """The counterparty's kind (with the provider code when it is one) and the sorted order
    references found as whole tokens of the description. Nothing of either text is returned."""
    who = counterparty.strip()
    if not who:
        kind, provider = CounterpartyKind.OTHER, None
    elif who == own_bank.strip():
        kind, provider = CounterpartyKind.OWN_BANK, None
    elif who == own_account_name.strip():
        kind, provider = CounterpartyKind.OWN_ACCOUNT, None
    elif who in provider_codes:
        kind, provider = CounterpartyKind.PROVIDER, who
    else:
        kind, provider = CounterpartyKind.OTHER, None
    return kind, provider, tuple(sorted(order_refs.intersection(description.split())))


def _bank_line(
    r: Row,
    own_account_name: str,
    provider_codes: frozenset[str],
    order_refs: frozenset[str],
) -> BankLine:
    kind, provider, found = derive_bank_facts(
        _s(r, "counterparty"),
        _s(r, "description"),
        _text(r, "bank_name"),
        own_account_name,
        provider_codes,
        order_refs,
    )
    return BankLine(
        statement_line_id=BankLineId(_id(r, "statement_line_id")),
        merchant_id=MerchantId(_merchant_id(r, "merchant_id")),
        bank_name=_text(r, "bank_name"),
        booking_date=_d(r, "booking_date"),
        value_date=_d(r, "value_date"),
        amount_vnd=_i(r, "amount_vnd", signed=True),
        balance_after_vnd=_i(r, "balance_after_vnd", signed=True),
        bank_ref=_id(r, "bank_ref"),
        end_to_end_id=_oid(r, "end_to_end_id"),
        counterparty_kind=kind,
        counterparty_provider=provider,
        description_order_refs=found,
    )


def _journal_line(r: Row) -> JournalLine:
    return JournalLine(
        journal_id=JournalId(_id(r, "journal_id")),
        line_no=_i(r, "line_no"),
        merchant_id=MerchantId(_merchant_id(r, "merchant_id")),
        order_id=OrderId(_id(r, "order_id")),
        posted_at=_dt(r, "posted_at"),
        account_code=_id(r, "account_code"),
        debit_vnd=_i(r, "debit_vnd"),
        credit_vnd=_i(r, "credit_vnd"),
    )


def _receivable(r: Row) -> ReceivableRow:
    return ReceivableRow(
        merchant_id=MerchantId(_merchant_id(r, "merchant_id")),
        order_id=OrderId(_id(r, "order_id")),
        invoice_ar_vnd=_i(r, "invoice_ar_vnd"),
        vat_amount_vnd=_i(r, "vat_amount_vnd"),
        revenue_511_vnd=_i(r, "revenue_511_vnd"),
        fee_booked_vnd=_i(r, "fee_booked_vnd"),
        commission_booked_vnd=_i(r, "commission_booked_vnd"),
        withholding_booked_vnd=_i(r, "withholding_booked_vnd"),
        shipping_expense_booked_vnd=_i(r, "shipping_expense_booked_vnd"),
        bank_booked_vnd=_i(r, "bank_booked_vnd"),
        cash_booked_vnd=_i(r, "cash_booked_vnd"),
        open_ar_vnd=_i(r, "open_ar_vnd", signed=True),
        liability_3387_vnd=_i(r, "liability_3387_vnd"),
        updated_at=_dt(r, "updated_at"),
    )


def _shipment(r: Row) -> Shipment:
    return Shipment(
        shipment_id=ShipmentId(_id(r, "shipment_id")),
        order_id=OrderId(_id(r, "order_id")),
        merchant_id=MerchantId(_merchant_id(r, "merchant_id")),
        carrier=_id(r, "carrier"),
        tracking_no=_id(r, "tracking_no"),
        picked_at=_dt(r, "picked_at"),
        delivered_at=_odt(r, "delivered_at"),
        cod_amount_vnd=_i(r, "cod_amount_vnd"),
        carrier_fee_vnd=_i(r, "carrier_fee_vnd"),
        expected_remit_date=_d(r, "expected_remit_date"),
        remittance_status=_id(r, "remittance_status"),
        remitted_at=_odt(r, "remitted_at"),
    )


def _refund(r: Row) -> Refund:
    return Refund(
        refund_id=RefundId(_id(r, "refund_id")),
        payment_id=PaymentId(_id(r, "payment_id")),
        order_id=OrderId(_id(r, "order_id")),
        merchant_id=MerchantId(_merchant_id(r, "merchant_id")),
        provider_refund_id=_id(r, "provider_refund_id"),
        requested_at=_dt(r, "requested_at"),
        completed_at=_odt(r, "completed_at"),
        status=_id(r, "status"),
        amount_vnd=_i(r, "amount_vnd"),
        reason_code=_id(r, "reason_code"),
    )


def _cash_day(r: Row) -> CashDay:
    return CashDay(
        merchant_id=MerchantId(_merchant_id(r, "merchant_id")),
        business_date=_d(r, "business_date"),
        expected_cash_vnd=_i(r, "expected_cash_vnd"),
        counted_cash_vnd=_i(r, "counted_cash_vnd"),
        variance_vnd=_i(r, "variance_vnd", signed=True),
    )


def _contract(r: Row) -> ContractRow:
    return ContractRow(
        contract_id=ContractId(_id(r, "contract_id")),
        merchant_id=MerchantId(_merchant_id(r, "merchant_id")),
        rail_code=_id(r, "rail_code"),
        provider_code=_id(r, "provider_code"),
        method_code=_id(r, "method_code"),
        effective_from=_d(r, "effective_from"),
        effective_to=_od(r, "effective_to"),
        percent_bps=_bps(r, "percent_bps"),
        fixed_fee_vnd=_i(r, "fixed_fee_vnd"),
        commission_bps=_bps(r, "commission_bps"),
        payment_fee_bps=_bps(r, "payment_fee_bps"),
        withholding_bps=_bps(r, "withholding_bps"),
        sla_business_days=_days(r, "sla_business_days"),
        cutoff_hour=_hour(r, "cutoff_hour"),
    )


def _sla_policy(r: Row) -> SlaPolicy:
    return SlaPolicy(
        provider_code=_id(r, "provider_code"),
        method_code=_id(r, "method_code"),
        sla_business_days=_days(r, "sla_business_days"),
        cutoff_hour_local=_hour(r, "cutoff_hour_local"),
        grace_business_days=_days(r, "grace_business_days"),
    )


def _root_cause(r: Row) -> RootCause:
    return RootCause(
        root_cause_code=_id(r, "root_cause_code"),
        is_exception=_b(r, "is_exception"),
        difficulty=_text(r, "difficulty"),
        loss_stage=_id(r, "loss_stage"),
        default_owner=_oid(r, "default_owner"),
        name_vi=_text(r, "name_vi"),
        definition_vi=_text(r, "definition_vi"),
        default_action_vi=_text(r, "default_action_vi"),
    )


def _account(r: Row) -> Account:
    return Account(account_code=_id(r, "account_code"), account_name=_text(r, "account_name"))


def _reference(tables: Mapping[str, list[dict[str, str]]]) -> Reference:
    sla = "reference/sla_policies.csv"
    causes = "reference/root_causes.csv"
    accounts = "reference/chart_of_accounts.csv"
    return Reference(
        sla_policies=tuple(_build_all(sla, _table(tables, sla), _sla_policy)),
        root_causes=tuple(_build_all(causes, _table(tables, causes), _root_cause)),
        accounts=tuple(_build_all(accounts, _table(tables, accounts), _account)),
    )


def _merchant_of(name: str, number: int, row: Row) -> MerchantId:
    """The row's merchant id, held to the identifier rule before it is looked up."""
    return MerchantId(_build(name, number, lambda r: _merchant_id(r, "merchant_id"), row))


def _by_merchant[T](
    name: str,
    tables: Mapping[str, list[dict[str, str]]],
    build: Callable[[Row], T],
    merchants: set[MerchantId],
) -> dict[MerchantId, list[T]]:
    """Convert every row once and file it under its merchant."""
    grouped: dict[MerchantId, list[T]] = defaultdict(list)
    rows = _table(tables, name)
    if rows and "merchant_id" not in rows[0]:
        raise DatasetError(f"data package invalid: {name}: column merchant_id is missing")
    for number, row in enumerate(rows, 1):
        merchant_id = _merchant_of(name, number, row)
        if merchant_id not in merchants:
            raise DatasetError(f"data package invalid: {name} row {number}: unknown merchant")
        grouped[merchant_id].append(_build(name, number, build, row))
    return grouped


def _bank_lines(
    tables: Mapping[str, list[dict[str, str]]],
    merchants: set[MerchantId],
    orders: Mapping[MerchantId, list[Order]],
    contracts: Mapping[MerchantId, list[ContractRow]],
) -> dict[MerchantId, list[BankLine]]:
    """Bank lines per merchant, each read against its own merchant's bank, account name,
    contract providers and order references (the raw values are used for the comparison only)."""
    name = "data/bank_statement.csv"
    merchant_rows = _table(tables, "data/merchants.csv")
    if merchant_rows and "bank_account_name" not in merchant_rows[0]:
        raise DatasetError(
            "data package invalid: data/merchants.csv: column bank_account_name is missing"
        )
    for number, merchant_row in enumerate(merchant_rows, 1):
        if not merchant_row["bank_account_name"].strip():
            raise DatasetError(
                f"data package invalid: data/merchants.csv row {number}: "
                "column bank_account_name is blank"
            )
    account_names = {MerchantId(r["merchant_id"]): r["bank_account_name"] for r in merchant_rows}
    grouped: dict[MerchantId, list[BankLine]] = defaultdict(list)
    rows = _table(tables, name)
    if rows and "merchant_id" not in rows[0]:
        raise DatasetError(f"data package invalid: {name}: column merchant_id is missing")
    providers = {m: frozenset(c.provider_code for c in contracts.get(m, ())) for m in merchants}
    refs = {
        m: frozenset(o.channel_order_ref for o in orders.get(m, ()) if o.channel_order_ref)
        for m in merchants
    }
    for number, row in enumerate(rows, 1):
        merchant_id = _merchant_of(name, number, row)
        if merchant_id not in merchants:
            raise DatasetError(f"data package invalid: {name} row {number}: unknown merchant")
        build = partial(
            _bank_line,
            own_account_name=account_names[merchant_id],
            provider_codes=providers[merchant_id],
            order_refs=refs[merchant_id],
        )
        line = _build(name, number, build, row)
        if not line.bank_name.strip():
            raise DatasetError(
                f"data package invalid: {name} row {number}: column bank_name is blank"
            )
        grouped[merchant_id].append(line)
    return grouped


def _load(root: Path) -> Dataset:
    tables, manifest_digest = _verified_tables(root)
    merchants_file = "data/merchants.csv"
    merchants = _unique(
        merchants_file,
        _build_all(merchants_file, _table(tables, merchants_file), _merchant),
        lambda m: m.merchant_id,
    )
    ids = set(merchants)
    orders = _by_merchant("data/sales_orders.csv", tables, _order, ids)
    payments = _by_merchant("data/payments.csv", tables, _payment, ids)
    settlements = _by_merchant("data/settlements.csv", tables, _settlement, ids)
    lines = _by_merchant("data/settlement_lines.csv", tables, _settlement_line, ids)
    journal = _by_merchant("data/gl_journal.csv", tables, _journal_line, ids)
    receivables = _by_merchant("data/ar_subledger.csv", tables, _receivable, ids)
    shipments = _by_merchant("data/cod_shipments.csv", tables, _shipment, ids)
    refunds = _by_merchant("data/refunds.csv", tables, _refund, ids)
    cash = _by_merchant("data/cash_drawer_daily.csv", tables, _cash_day, ids)
    contracts = _by_merchant("reference/merchant_provider_contracts.csv", tables, _contract, ids)
    bank = _bank_lines(tables, ids, orders, contracts)
    reference = _reference(tables)
    scopes = {
        mid: MerchantScope(
            merchant=merchant,
            orders=_unique("data/sales_orders.csv", orders[mid], lambda o: o.order_id),
            payments=tuple(payments[mid]),
            settlements=_unique(
                "data/settlements.csv", settlements[mid], lambda x: x.settlement_id
            ),
            settlement_lines=tuple(lines[mid]),
            bank_lines=tuple(bank[mid]),
            journal=tuple(journal[mid]),
            receivables=_unique("data/ar_subledger.csv", receivables[mid], lambda x: x.order_id),
            shipments=_unique("data/cod_shipments.csv", shipments[mid], lambda x: x.order_id),
            refunds=tuple(refunds[mid]),
            cash_days=tuple(cash[mid]),
            contracts=tuple(contracts[mid]),
            reference=reference,
        )
        for mid, merchant in merchants.items()
    }
    return Dataset(
        reference=reference,
        _scopes=MappingProxyType(scopes),
        manifest_digest=manifest_digest,
    )


def load_dataset(root: Path) -> Dataset:
    """Check every file in `data/_manifest.json` (row count, MD5), then load and partition."""
    return _load(root)


def load_practice_set(root: Path) -> tuple[PracticeRow, ...]:
    """Read `practice_set/practice_t2_payouts.csv` (not in the manifest)."""
    rows = _decode_rows(PRACTICE_SET, _read_file(root, PRACTICE_SET))
    if not rows:
        raise DatasetError(f"data package invalid: practice set {PRACTICE_SET} has no rows")
    return tuple(_build_all(PRACTICE_SET, rows, _practice_row))


def _practice_row(r: Row) -> PracticeRow:
    return PracticeRow(
        order_id=OrderId(_id(r, "order_id")),
        contractual_net_vnd=_oi(r, "contractual_net_vnd"),
        expected_payout_date=_od(r, "expected_payout_date"),
    )
