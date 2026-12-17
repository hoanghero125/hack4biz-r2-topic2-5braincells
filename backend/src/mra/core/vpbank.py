"""The VPBank reference: the published terms and the map from a transaction type to a VPBank
service (architecture 7.2 and 7.3).

This module reads its two files and nothing else. It imports none of the modules that hold the
data package or a merchant's records, so a VPBank figure can never come from a merchant's contract
(BRD R-42 and architecture 7.3: a VPBank figure needs a dated source or an assumption label).
Every refusal happens at load time and names the row.
"""

import csv
import hashlib
import io
import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import date
from enum import StrEnum
from functools import cache
from importlib.resources import files


class TermType(StrEnum):
    PERCENTAGE_FEE = "PERCENTAGE_FEE"
    FEE_PER_TRANSACTION = "FEE_PER_TRANSACTION"
    MONTHLY_FEE = "MONTHLY_FEE"
    SETTLEMENT_TIME = "SETTLEMENT_TIME"
    ELIGIBILITY = "ELIGIBILITY"
    RECONCILIATION_DATA = "RECONCILIATION_DATA"


class TermUnit(StrEnum):
    BASIS_POINTS = "BASIS_POINTS"
    VND = "VND"
    BUSINESS_DAYS = "BUSINESS_DAYS"
    TEXT = "TEXT"


class Status(StrEnum):
    """What a figure rests on, declared from the strongest to the weakest."""

    CONTRACT = "CONTRACT"
    PUBLISHED = "PUBLISHED"
    ASSUMPTION = "ASSUMPTION"


class Fit(StrEnum):
    DIRECT = "DIRECT"
    SUBSTITUTE = "SUBSTITUTE"
    ADJACENT = "ADJACENT"


class CoveredType(StrEnum):
    VIETQR = "VIETQR"
    TRANSFER = "TRANSFER"
    QR_GATEWAY = "QR_GATEWAY"
    EWALLET = "EWALLET"
    CARD = "CARD"
    COD = "COD"
    ESCROW = "ESCROW"
    PREPAID_AT_CHECKOUT = "PREPAID_AT_CHECKOUT"
    DYNAMIC_QR_PER_ORDER = "DYNAMIC_QR_PER_ORDER"


_STATUS_ORDER = {status: index for index, status in enumerate(Status)}


def weakest(*statuses: Status) -> Status:
    """The weakest of the given statuses: a figure is no stronger than its weakest input."""
    return max(statuses, key=lambda status: _STATUS_ORDER[status])


@dataclass(frozen=True, slots=True)
class Term:
    """One row of the terms table. `applies_to` is product text for display; no rule reads it."""

    term_id: str
    service: str
    term_type: TermType
    applies_to: str
    value_min: int | None
    value_max: int | None
    unit: TermUnit
    waived_at_monthly_turnover_vnd: int | None
    status: Status  # PUBLISHED or ASSUMPTION
    source_title: str | None
    source_url: str | None
    effective_date: date | None
    retrieved_on: date | None
    note: str


@dataclass(frozen=True, slots=True)
class ServiceRow:
    """One row of the service map; a channel or a rail of "*" stands for any."""

    map_id: str
    channel: str
    covered: CoveredType
    rail_code: str
    service: str
    fit: Fit
    mapping_status: Status
    buyer_change: bool
    fee_terms: tuple[str, ...]
    per_transaction_terms: tuple[str, ...]
    monthly_terms: tuple[str, ...]
    device_terms: tuple[str, ...]
    eligibility_terms: tuple[str, ...]
    info_terms: tuple[str, ...]
    note: str


@dataclass(frozen=True, slots=True)
class VpbankReference:
    terms: Mapping[str, Term]
    services: tuple[ServiceRow, ...]
    digest: str  # sha256 of the terms bytes, a newline, and the service map bytes


class VpbankReferenceError(Exception):
    """A reference file the loader refuses; the message names the row."""


TERM_COLUMNS = (
    "term_id",
    "service",
    "term_type",
    "applies_to",
    "value_min",
    "value_max",
    "unit",
    "waived_at_monthly_turnover_vnd",
    "status",
    "source_title",
    "source_url",
    "effective_date",
    "retrieved_on",
    "note",
)
MAP_COLUMNS = (
    "map_id",
    "channel",
    "covered",
    "rail_code",
    "service",
    "fit",
    "mapping_status",
    "buyer_change",
    "fee_terms",
    "per_transaction_terms",
    "monthly_terms",
    "device_terms",
    "eligibility_terms",
    "info_terms",
    "note",
)
_INTEGER = re.compile(r"[0-9]+")
_MAX_DIGITS = 18  # a VND amount or basis-point figure is far below this
_DATE = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")
_BOM = b"\xef\xbb\xbf"
_ANY = "*"


def _rows(raw: bytes, columns: tuple[str, ...], what: str) -> list[dict[str, str]]:
    if raw.startswith(_BOM):
        raise VpbankReferenceError(f"{what}: a byte order mark; the file is UTF-8 without one")
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError as error:
        raise VpbankReferenceError(f"{what}: not UTF-8 ({error.reason})") from None
    if not text:
        raise VpbankReferenceError(f"{what}: the file is empty")
    reader = csv.reader(io.StringIO(text, newline=""))
    try:
        lines = list(reader)
    except csv.Error as error:
        raise VpbankReferenceError(f"{what}: line {reader.line_num}: {error}") from None
    if tuple(lines[0]) != columns:
        raise VpbankReferenceError(f"{what}: the header is not {','.join(columns)}")
    out: list[dict[str, str]] = []
    for number, cells in enumerate(lines[1:], start=2):
        if len(cells) != len(columns):
            raise VpbankReferenceError(
                f"{what}: line {number} has {len(cells)} cells, not {len(columns)}"
            )
        out.append(dict(zip(columns, cells, strict=True)))
    return out


def _enum[E: StrEnum](kind: type[E], cell: str, row: str, column: str) -> E:
    try:
        return kind(cell)
    except ValueError:
        raise VpbankReferenceError(f"{row}: {column} {cell!r} is not a {kind.__name__}") from None


def _integer(cell: str, row: str, column: str) -> int | None:
    if cell == "":
        return None
    if not _INTEGER.fullmatch(cell):
        raise VpbankReferenceError(f"{row}: {column} {cell[:40]!r} is not a plain integer")
    if len(cell) > _MAX_DIGITS:
        raise VpbankReferenceError(f"{row}: {column} has more than {_MAX_DIGITS} digits")
    return int(cell)


def _day(cell: str, row: str, column: str) -> date | None:
    if cell == "":
        return None
    if not _DATE.fullmatch(cell):
        raise VpbankReferenceError(f"{row}: {column} {cell!r} is not a YYYY-MM-DD date")
    try:
        return date.fromisoformat(cell)
    except ValueError:
        raise VpbankReferenceError(f"{row}: {column} {cell!r} is not a date") from None


def _term(cells: dict[str, str]) -> Term:
    row = f"term {cells['term_id']}"
    status = _enum(Status, cells["status"], row, "status")
    if status is Status.CONTRACT:
        raise VpbankReferenceError(f"{row}: a VPBank term is PUBLISHED or ASSUMPTION")
    term = Term(
        term_id=cells["term_id"],
        service=cells["service"],
        term_type=_enum(TermType, cells["term_type"], row, "term_type"),
        applies_to=cells["applies_to"],
        value_min=_integer(cells["value_min"], row, "value_min"),
        value_max=_integer(cells["value_max"], row, "value_max"),
        unit=_enum(TermUnit, cells["unit"], row, "unit"),
        waived_at_monthly_turnover_vnd=_integer(
            cells["waived_at_monthly_turnover_vnd"], row, "waived_at_monthly_turnover_vnd"
        ),
        status=status,
        source_title=cells["source_title"] or None,
        source_url=cells["source_url"] or None,
        effective_date=_day(cells["effective_date"], row, "effective_date"),
        retrieved_on=_day(cells["retrieved_on"], row, "retrieved_on"),
        note=cells["note"],
    )
    if term.source_url is not None and not term.source_url.startswith("https://"):
        raise VpbankReferenceError(f"{row}: source_url does not start with https://")
    if status is Status.PUBLISHED:
        needed = {
            "value_min": term.value_min,
            "value_max": term.value_max,
            "source_title": term.source_title,
            "source_url": term.source_url,
            "effective_date": term.effective_date,
            "retrieved_on": term.retrieved_on,
        }
        for column, value in needed.items():
            if value is None:
                raise VpbankReferenceError(f"{row}: a PUBLISHED term needs {column}")
    elif term.retrieved_on is None:
        raise VpbankReferenceError(f"{row}: an ASSUMPTION term needs retrieved_on")
    if (
        term.value_min is not None
        and term.value_max is not None
        and term.value_min > term.value_max
    ):
        raise VpbankReferenceError(f"{row}: value_min is above value_max")
    return term


def _ids(cell: str) -> tuple[str, ...]:
    return tuple(cell.split(";")) if cell else ()


_PERCENTAGE = (TermType.PERCENTAGE_FEE, TermUnit.BASIS_POINTS)
_MONTHLY = (TermType.MONTHLY_FEE, TermUnit.VND)
# The kind of term each priced column of the map may name; the rest of the columns name any term.
_KIND_OF_COLUMN: Mapping[str, tuple[TermType, TermUnit]] = {
    "fee_terms": _PERCENTAGE,
    "per_transaction_terms": (TermType.FEE_PER_TRANSACTION, TermUnit.VND),
    "monthly_terms": _MONTHLY,
    "device_terms": _MONTHLY,
}


def _service(cells: dict[str, str], terms: Mapping[str, Term]) -> ServiceRow:
    row = f"map {cells['map_id']}"
    buyer = cells["buyer_change"]
    if buyer not in ("Y", "N"):
        raise VpbankReferenceError(f"{row}: buyer_change {buyer!r} is not Y or N")
    mapping_status = _enum(Status, cells["mapping_status"], row, "mapping_status")
    if mapping_status is Status.CONTRACT:
        raise VpbankReferenceError(f"{row}: a mapping is PUBLISHED or ASSUMPTION")
    fit = _enum(Fit, cells["fit"], row, "fit")
    if fit is not Fit.DIRECT and mapping_status is not Status.ASSUMPTION:
        raise VpbankReferenceError(f"{row}: a {fit} mapping is an ASSUMPTION")
    lists = {
        column: _ids(cells[column])
        for column in (
            "fee_terms",
            "per_transaction_terms",
            "monthly_terms",
            "device_terms",
            "eligibility_terms",
            "info_terms",
        )
    }
    for column, ids in lists.items():
        for term_id in ids:
            if term_id not in terms:
                raise VpbankReferenceError(f"{row}: {column} names {term_id}, which is not a term")
            expected = _KIND_OF_COLUMN.get(column)
            if expected is not None and (terms[term_id].term_type, terms[term_id].unit) != expected:
                raise VpbankReferenceError(
                    f"{row}: {column} names {term_id}, which is not a {expected[0]} term in "
                    f"{expected[1]}"
                )
    return ServiceRow(
        map_id=cells["map_id"],
        channel=cells["channel"],
        covered=_enum(CoveredType, cells["covered"], row, "covered"),
        rail_code=cells["rail_code"],
        service=cells["service"],
        fit=fit,
        mapping_status=mapping_status,
        buyer_change=buyer == "Y",
        fee_terms=lists["fee_terms"],
        per_transaction_terms=lists["per_transaction_terms"],
        monthly_terms=lists["monthly_terms"],
        device_terms=lists["device_terms"],
        eligibility_terms=lists["eligibility_terms"],
        info_terms=lists["info_terms"],
        note=cells["note"],
    )


def _named_terms(row: ServiceRow) -> tuple[str, ...]:
    return (
        *row.fee_terms,
        *row.per_transaction_terms,
        *row.monthly_terms,
        *row.device_terms,
        *row.eligibility_terms,
        *row.info_terms,
    )


def load_vpbank_reference(terms_csv: bytes, service_map_csv: bytes) -> VpbankReference:
    """Read and check the two files; raise `VpbankReferenceError` naming the row at fault.

    Beyond the format, a figure carries one source, so every PUBLISHED term the service map names
    must have the same source title, address and effective date."""
    terms: dict[str, Term] = {}
    for cells in _rows(terms_csv, TERM_COLUMNS, "terms file"):
        term = _term(cells)
        if term.term_id in terms:
            raise VpbankReferenceError(f"term {term.term_id}: the id appears twice")
        terms[term.term_id] = term
    services: list[ServiceRow] = []
    seen_ids: set[str] = set()
    seen_keys: dict[tuple[str, CoveredType, str], str] = {}
    for cells in _rows(service_map_csv, MAP_COLUMNS, "service map"):
        if cells["map_id"] in seen_ids:
            raise VpbankReferenceError(f"map {cells['map_id']}: the id appears twice")
        seen_ids.add(cells["map_id"])
        service = _service(cells, terms)
        key = (service.channel, service.covered, service.rail_code)
        if key in seen_keys:
            raise VpbankReferenceError(
                f"map {seen_keys[key]} and {service.map_id}: the same channel, covered type "
                "and rail"
            )
        seen_keys[key] = service.map_id
        services.append(service)
    named = sorted(
        {
            term_id
            for service in services
            for term_id in _named_terms(service)
            if terms[term_id].status is Status.PUBLISHED
        }
    )
    for term_id in named[1:]:
        first, other = terms[named[0]], terms[term_id]
        if (first.source_title, first.source_url, first.effective_date) != (
            other.source_title,
            other.source_url,
            other.effective_date,
        ):
            raise VpbankReferenceError(
                f"terms {first.term_id} and {term_id} name different sources; a figure carries "
                "one source"
            )
    digest = hashlib.sha256(terms_csv + b"\n" + service_map_csv).hexdigest()
    return VpbankReference(terms=terms, services=tuple(services), digest=digest)


@cache
def packaged_reference() -> VpbankReference:
    """The two files shipped in `mra/reference`, loaded once."""
    folder = files("mra").joinpath("reference")
    return load_vpbank_reference(
        folder.joinpath("vpbank_terms.csv").read_bytes(),
        folder.joinpath("vpbank_service_map.csv").read_bytes(),
    )


def service_row(
    ref: VpbankReference, channel: str, covered: CoveredType, rail_code: str
) -> ServiceRow | None:
    """The map row for a channel, covered type and rail: the exact row, else the channel's row
    for any rail, else the row for any channel."""
    wanted: Sequence[tuple[str, str]] = (
        (channel, rail_code),
        (channel, _ANY),
        (_ANY, _ANY),
    )
    for want_channel, want_rail in wanted:
        for row in ref.services:
            if (row.channel, row.covered, row.rail_code) == (want_channel, covered, want_rail):
                return row
    return None
