"""The VPBank reference and its blocks: the loader and its refusals, the packaged files, the status
rule, the ranking, the ranges, VAT, the monthly fees and the isolation of the module (AC-11 to
AC-16, AC-18 to AC-22 of `ACCEPTANCE_RECOMMEND.md`).

Every expectation is worked out by hand in the test from the amounts of the invented merchants in
`recommend_support` and the package's rounding rule. The modules under test are imported inside
each test, so a missing module fails that test and no other.
"""

import csv
import hashlib
import io
import subprocess
import sys
from datetime import date
from pathlib import Path
from typing import Any

import pytest

from mra.core.measures import ratio_bps
from tests.core.recommend_support import (
    A6,
    MAP_TABLE,
    P,
    base_map,
    base_terms,
    case,
    default_reference,
    figure,
    figures,
    load_reference,
    map_bytes,
    published,
    recommend_params,
    reference_bytes,
    sum_pct,
    terms_bytes,
)

REPO = Path(__file__).resolve().parents[3]
REFERENCE_DIR = REPO / "backend" / "src" / "mra" / "reference"
DOCS_TERMS = REPO / "docs" / "business" / "vpbank-terms.csv"
DEVELOP = "944e752"


# --- the status order and the enums ---------------------------------------------------------------


def test_ac14_status_is_declared_strongest_to_weakest() -> None:
    from mra.core.vpbank import Status

    assert [str(s) for s in Status] == ["CONTRACT", "PUBLISHED", "ASSUMPTION"]


def test_ac14_weakest_takes_the_weakest_of_any_number_of_statuses() -> None:
    from mra.core.vpbank import Status, weakest

    assert weakest(Status.CONTRACT) is Status.CONTRACT
    assert weakest(Status.CONTRACT, Status.PUBLISHED) is Status.PUBLISHED
    assert weakest(Status.PUBLISHED, Status.CONTRACT) is Status.PUBLISHED
    assert weakest(Status.CONTRACT, Status.PUBLISHED, Status.ASSUMPTION) is Status.ASSUMPTION
    assert weakest(Status.ASSUMPTION, Status.CONTRACT) is Status.ASSUMPTION
    assert weakest(Status.PUBLISHED, Status.PUBLISHED) is Status.PUBLISHED


def test_enums_have_the_members_of_the_design() -> None:
    from mra.core import vpbank

    assert {str(x) for x in vpbank.TermType} == {
        "PERCENTAGE_FEE",
        "FEE_PER_TRANSACTION",
        "MONTHLY_FEE",
        "SETTLEMENT_TIME",
        "ELIGIBILITY",
        "RECONCILIATION_DATA",
    }
    assert {str(x) for x in vpbank.TermUnit} == {"BASIS_POINTS", "VND", "BUSINESS_DAYS", "TEXT"}
    assert {str(x) for x in vpbank.Fit} == {"DIRECT", "SUBSTITUTE", "ADJACENT"}
    assert {str(x) for x in vpbank.CoveredType} == {
        "VIETQR",
        "TRANSFER",
        "QR_GATEWAY",
        "EWALLET",
        "CARD",
        "COD",
        "ESCROW",
        "PREPAID_AT_CHECKOUT",
        "DYNAMIC_QR_PER_ORDER",
    }


# --- the loader (AC-13) ---------------------------------------------------------------------------


def test_ac13_the_loader_reads_terms_and_service_rows() -> None:
    from mra.core.vpbank import CoveredType, Fit, Status, TermType, TermUnit

    ref = load_reference()
    assert len(ref.terms) == 20
    assert len(ref.services) == 16
    t01 = ref.terms["T01"]
    assert (t01.service, t01.term_type, t01.unit) == (
        "MerchantQR",
        TermType.PERCENTAGE_FEE,
        TermUnit.BASIS_POINTS,
    )
    assert (t01.value_min, t01.value_max, t01.status) == (30, 30, Status.PUBLISHED)
    assert t01.applies_to == "QR payment; VietQR Pay"
    assert t01.effective_date == date(2026, 8, 1)
    assert t01.retrieved_on == date(2026, 12, 10)
    assert t01.source_url == "https://example.test/fees.pdf"
    assert ref.terms["T08"].waived_at_monthly_turnover_vnd == 60_000_000
    assert ref.terms["T01"].waived_at_monthly_turnover_vnd is None
    t18 = ref.terms["T18"]
    assert (t18.value_min, t18.value_max, t18.status) == (None, None, Status.ASSUMPTION)
    assert (t18.source_title, t18.source_url, t18.effective_date) == (None, None, None)
    assert t18.retrieved_on == date(2026, 12, 10)
    row = next(s for s in ref.services if s.map_id == "M13")
    assert (row.channel, row.covered, row.rail_code) == ("WEB", CoveredType.COD, "*")
    assert (row.service, row.fit, row.mapping_status) == (
        "MerchantQR",
        Fit.SUBSTITUTE,
        Status.ASSUMPTION,
    )
    assert row.buyer_change is True
    assert row.fee_terms == ("T01",)
    assert row.eligibility_terms == ("T20",)
    assert row.info_terms == ("T18", "T19")
    assert row.per_transaction_terms == () and row.monthly_terms == () and row.device_terms == ()
    m10 = next(s for s in ref.services if s.map_id == "M10")
    assert m10.fee_terms == ("T14", "T15")
    assert m10.per_transaction_terms == ("T16",)
    assert m10.monthly_terms == ("T13", "T17")
    m05 = next(s for s in ref.services if s.map_id == "M05")
    assert m05.device_terms == ("T08", "T09", "T10")
    assert m05.buyer_change is False


def test_ac13_the_digest_is_the_sha256_of_the_two_files_joined_by_a_newline() -> None:
    terms, service_map = reference_bytes()
    ref = load_reference()
    assert ref.digest == hashlib.sha256(terms + b"\n" + service_map).hexdigest()
    other = load_reference(terms={"T01": {"value_min": "31", "value_max": "31"}})
    assert other.digest != ref.digest


def _terms_with(term_id: str, **cells: str) -> bytes:
    rows = [{**r, **(cells if r["term_id"] == term_id else {})} for r in base_terms()]
    return terms_bytes(rows)


def _map_with(map_id: str, **cells: str) -> bytes:
    rows = [{**r, **(cells if r["map_id"] == map_id else {})} for r in base_map()]
    return map_bytes(rows)


def _refusal_cases() -> list[tuple[str, bytes, bytes, str]]:
    """(name, terms bytes, map bytes, text the message must hold): one loader refusal rule each."""
    terms, service_map = terms_bytes(), map_bytes()
    out: list[tuple[str, bytes, bytes, str]] = [
        ("bom_in_terms", b"\xef\xbb\xbf" + terms, service_map, ""),
        ("bom_in_map", terms, b"\xef\xbb\xbf" + service_map, ""),
        ("not_utf8_terms", terms + b"\xff\xfe", service_map, ""),
        ("not_utf8_map", terms, service_map + b"\xff\xfe", ""),
        ("empty_terms", b"", service_map, ""),
        ("empty_map", terms, b"", ""),
        ("terms_header_renamed", terms.replace(b"term_type", b"type", 1), service_map, ""),
        (
            "terms_header_reordered",
            terms.replace(b"term_id,service", b"service,term_id", 1),
            service_map,
            "",
        ),
        ("terms_header_missing_column", terms.replace(b",note", b"", 1), service_map, ""),
        ("map_header_renamed", terms, service_map.replace(b"rail_code", b"rail", 1), ""),
        ("map_header_extra_column", terms, service_map.replace(b"note", b"note,extra", 1), ""),
        ("duplicate_term_id", terms_bytes([*base_terms(), base_terms()[0]]), service_map, "T01"),
        ("duplicate_map_id", terms, map_bytes([*base_map(), base_map()[0]]), "M01"),
    ]
    for column, value in (
        ("term_type", "percentage fee"),
        ("term_type", "FEE"),
        ("unit", "basis points"),
        ("unit", "PERCENT"),
        ("status", "published"),
        ("status", "UNKNOWN"),
    ):
        out.append(
            (f"term_{column}_{value}", _terms_with("T01", **{column: value}), service_map, "T01")
        )
    for column, value in (
        ("covered", "cod"),
        ("covered", "BITCOIN"),
        ("fit", "direct"),
        ("fit", "NEAR"),
        ("mapping_status", "assumption"),
        ("mapping_status", "GUESS"),
        ("buyer_change", "yes"),
        ("buyer_change", "y"),
        ("buyer_change", ""),
    ):
        out.append((f"map_{column}_{value}", terms, _map_with("M01", **{column: value}), "M01"))
    for column, value in (
        ("value_min", "30.5"),
        ("value_min", "1e3"),
        ("value_min", "1,000"),
        ("value_min", " 30"),
        ("value_min", "+30"),
        ("value_max", "30.0"),
        ("waived_at_monthly_turnover_vnd", "6e7"),
    ):
        out.append(
            (
                f"term_integer_{column}_{value}",
                _terms_with("T08", **{column: value}),
                service_map,
                "T08",
            )
        )
    for column, value in (
        ("effective_date", "01/08/2026"),
        ("effective_date", "2026-8-1"),
        ("effective_date", "2026-08-01T00:00:00"),
        ("retrieved_on", "2026-13-01"),
        ("retrieved_on", "20261210"),
    ):
        out.append(
            (
                f"term_date_{column}_{value}",
                _terms_with("T01", **{column: value}),
                service_map,
                "T01",
            )
        )
    for column in (
        "value_min",
        "value_max",
        "source_title",
        "source_url",
        "effective_date",
        "retrieved_on",
    ):
        out.append(
            (f"published_without_{column}", _terms_with("T01", **{column: ""}), service_map, "T01")
        )
    out.append(
        ("min_above_max", _terms_with("T03", value_min="221", value_max="220"), service_map, "T03")
    )
    out.append(
        ("assumption_without_retrieved_on", _terms_with("T18", retrieved_on=""), service_map, "T18")
    )
    for column in (
        "fee_terms",
        "per_transaction_terms",
        "monthly_terms",
        "device_terms",
        "eligibility_terms",
        "info_terms",
    ):
        out.append(
            (f"unknown_term_in_{column}", terms, _map_with("M09", **{column: "T11;T99"}), "M09")
        )
    # a term of the wrong type or unit in a priced column of a service row
    for column, term in (
        ("fee_terms", "T08"),  # a monthly fee
        ("fee_terms", "T12"),  # a fee per transaction
        ("per_transaction_terms", "T11"),  # a percentage
        ("per_transaction_terms", "T13"),  # a monthly fee
        ("monthly_terms", "T11"),
        ("monthly_terms", "T12"),
        ("device_terms", "T11"),
        ("device_terms", "T12"),
    ):
        out.append(
            (f"wrong_type_{term}_in_{column}", terms, _map_with("M01", **{column: term}), "M01")
        )
    out.append(("substitute_published", terms, _map_with("M07", mapping_status="PUBLISHED"), "M07"))
    out.append(("adjacent_published", terms, _map_with("M14", mapping_status="PUBLISHED"), "M14"))
    clash = dict(base_map()[0], map_id="M99")
    out.append(("same_channel_covered_rail", terms, map_bytes([*base_map(), clash]), "M01|M99"))
    for column, value in (
        ("source_title", "Another fee schedule"),
        ("source_url", "https://example.test/other.pdf"),
        ("effective_date", "2026-09-01"),
    ):
        out.append(
            (f"second_source_{column}", _terms_with("T06", **{column: value}), service_map, "T06")
        )
    # a published source that is not an https address, on every published row so that the rows
    # still agree with each other
    for bad_url in ("javascript:alert(1)//x", "http://example.test/fees.pdf", "ftp://x/y"):
        out.append(
            (
                f"source_url_not_https_{bad_url[:10]}",
                terms.replace(b"https://example.test/fees.pdf", bad_url.encode()),
                service_map,
                "T0|T1",
            )
        )
    # a field over the csv module's limit and an integer of thousands of digits
    out.append(
        (
            "oversized_field_in_terms",
            _terms_with("T01", source_title="x" * 200_000),
            service_map,
            "T01|line 2|row 2",
        )
    )
    out.append(
        ("oversized_field_in_map", terms, _map_with("M01", note="x" * 200_000), "M01|line 2|row 2")
    )
    out.append(
        ("huge_integer_in_terms", _terms_with("T01", value_min="1" * 6_000), service_map, "T01")
    )
    out.append(
        ("huge_integer_in_terms_max", _terms_with("T03", value_max="9" * 6_000), service_map, "T03")
    )
    return out


@pytest.mark.parametrize(
    ("name", "terms", "service_map", "needle"),
    _refusal_cases(),
    ids=[c[0] for c in _refusal_cases()],
)
def test_ac13_the_loader_refuses(name: str, terms: bytes, service_map: bytes, needle: str) -> None:
    from mra.core.vpbank import VpbankReferenceError, load_vpbank_reference

    with pytest.raises(VpbankReferenceError) as caught:
        load_vpbank_reference(terms, service_map)
    # The message names the row (one of the ids in `needle`, separated by a bar).
    assert any(part in str(caught.value) for part in needle.split("|"))


def test_ac13_a_published_term_of_another_source_is_accepted_when_the_map_names_no_such_term() -> (
    None
):
    """The source rule covers the published terms the map names; T02 to T04 are not named."""
    ref = load_reference(
        terms={"T02": {"source_title": "Another schedule", "effective_date": "2026-09-01"}}
    )
    assert ref.terms["T02"].source_title == "Another schedule"


# --- the lookup of a service row ----------------------------------------------------------


def test_service_row_takes_the_exact_row_then_the_any_rail_row_then_the_any_channel_row() -> None:
    from mra.core.vpbank import CoveredType, service_row

    ref = load_reference()
    ids = {
        ("POS", CoveredType.CARD, "CARD_DOM"): "M05",
        ("POS", CoveredType.CARD, "CARD_INT"): "M06",
        ("WEB", CoveredType.CARD, "CARD_DOM"): "M09",
        ("POS", CoveredType.VIETQR, "VIETQR"): "M01",
        ("POS", CoveredType.VIETQR, "ANY_RAIL_CODE"): "M01",
        ("WEB", CoveredType.COD, "COD"): "M13",
        ("SHOPEE", CoveredType.ESCROW, "ESCROW"): "M14",
        ("TIKTOK", CoveredType.ESCROW, "*"): "M14",
        ("POS", CoveredType.DYNAMIC_QR_PER_ORDER, "VIETQR"): "M16",
        ("WEB", CoveredType.PREPAID_AT_CHECKOUT, "*"): "M15",
    }
    for key, expected in ids.items():
        row = service_row(ref, *key)
        assert row is not None and row.map_id == expected, key
    assert service_row(ref, "POS", CoveredType.COD, "COD") is None
    assert service_row(ref, "SHOPEE", CoveredType.CARD, "CARD_DOM") is None
    assert service_row(ref, "WEB", CoveredType.CARD, "CARD_OTHER") is None


def test_service_row_prefers_the_more_specific_row() -> None:
    from mra.core.vpbank import CoveredType, load_vpbank_reference, service_row

    rows = base_map()
    generic = dict(rows[0], map_id="M20", channel="*", covered="VIETQR", rail_code="*")
    wildcard_rail = dict(rows[0], map_id="M21", channel="POS", covered="CARD", rail_code="*")
    ref = load_vpbank_reference(terms_bytes(), map_bytes([*rows, generic, wildcard_rail]))
    got = service_row(ref, "SHOPEE", CoveredType.VIETQR, "VIETQR")
    assert got is not None and got.map_id == "M20"  # any channel
    got = service_row(ref, "POS", CoveredType.VIETQR, "VIETQR")
    assert got is not None and got.map_id == "M01"  # the channel's own row beats any channel
    got = service_row(ref, "POS", CoveredType.CARD, "CARD_DOM")
    assert got is not None and got.map_id == "M05"  # the exact rail beats any rail
    got = service_row(ref, "POS", CoveredType.CARD, "CARD_OTHER")
    assert got is not None and got.map_id == "M21"


# --- the packaged files (AC-19, AC-20, AC-21) -------------------------------------


def test_packaged_reference_is_loaded_once() -> None:
    from mra.core.vpbank import packaged_reference

    assert packaged_reference() is packaged_reference()


def test_ac19_the_packaged_terms_file_is_byte_identical_to_the_documents_copy() -> None:
    packaged = REFERENCE_DIR / "vpbank_terms.csv"
    assert packaged.is_file()
    assert packaged.read_bytes() == DOCS_TERMS.read_bytes()


def test_the_packaged_digest_is_the_sha256_of_the_two_packaged_files() -> None:
    from mra.core.vpbank import packaged_reference

    terms = (REFERENCE_DIR / "vpbank_terms.csv").read_bytes()
    service_map = (REFERENCE_DIR / "vpbank_service_map.csv").read_bytes()
    assert packaged_reference().digest == hashlib.sha256(terms + b"\n" + service_map).hexdigest()


def test_the_packaged_files_are_utf_8_without_a_byte_order_mark() -> None:
    for name in ("vpbank_terms.csv", "vpbank_service_map.csv"):
        raw = (REFERENCE_DIR / name).read_bytes()
        assert not raw.startswith(b"\xef\xbb\xbf")
        raw.decode("utf-8")


@pytest.mark.parametrize("row", MAP_TABLE, ids=[r[0] for r in MAP_TABLE])
def test_the_packaged_service_map_has_the_rows_of_the_design(row: tuple[str, ...]) -> None:
    from mra.core.vpbank import packaged_reference

    (
        map_id,
        channel,
        covered,
        rail,
        service,
        fit,
        mapping,
        buyer,
        fee,
        per_txn,
        monthly,
        device,
        elig,
    ) = row
    found = [s for s in packaged_reference().services if s.map_id == map_id]
    assert len(found) == 1, map_id
    got = found[0]

    def ids(cell: str) -> tuple[str, ...]:
        return tuple(cell.split(";")) if cell else ()

    assert (got.channel, str(got.covered), got.rail_code, got.service) == (
        channel,
        covered,
        rail,
        service,
    )
    assert (str(got.fit), str(got.mapping_status), got.buyer_change) == (fit, mapping, buyer == "Y")
    assert got.fee_terms == ids(fee)
    assert got.per_transaction_terms == ids(per_txn)
    assert got.monthly_terms == ids(monthly)
    assert got.device_terms == ids(device)
    assert got.eligibility_terms == ids(elig)
    assert got.info_terms == ("T18", "T19")


def test_the_packaged_service_map_has_no_other_row_and_no_cash_row() -> None:
    from mra.core.vpbank import packaged_reference

    ref = packaged_reference()
    assert sorted(s.map_id for s in ref.services) == sorted(r[0] for r in MAP_TABLE)
    assert all(str(s.covered) != "CASH" for s in ref.services)


def test_the_packaged_terms_are_the_twenty_terms_with_one_source_for_every_published_one() -> None:
    from mra.core.vpbank import Status, packaged_reference

    terms = packaged_reference().terms
    assert sorted(terms) == [f"T{n:02d}" for n in range(1, 21)]
    published_terms = [t for t in terms.values() if t.status is Status.PUBLISHED]
    assert sorted(t.term_id for t in published_terms) == [f"T{n:02d}" for n in range(1, 18)]
    assert {t.term_id for t in terms.values() if t.status is Status.ASSUMPTION} == {
        "T18",
        "T19",
        "T20",
    }
    assert len({(t.source_title, t.source_url, t.effective_date) for t in published_terms}) == 1
    assert (terms["T01"].value_min, terms["T01"].value_max) == (30, 30)
    assert (terms["T05"].value_min, terms["T05"].value_max) == (70, 70)
    assert (terms["T16"].value_min, terms["T16"].value_max) == (2500, 3000)
    assert terms["T08"].waived_at_monthly_turnover_vnd == 60_000_000
    assert terms["T10"].waived_at_monthly_turnover_vnd == 100_000_000
    assert terms["T17"].value_min == 700_000
    assert terms["T01"].effective_date == date(2026, 8, 1)


def _git_show(path: str) -> str | None:
    try:
        done = subprocess.run(
            ["git", "show", f"{DEVELOP}:{path}"],
            cwd=REPO,
            capture_output=True,
            check=False,
            timeout=30,
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    return done.stdout.decode("utf-8") if done.returncode == 0 else None


def test_ac21_the_documents_csv_differs_from_develop_in_three_code_columns_only() -> None:
    old_text = _git_show("docs/business/vpbank-terms.csv")
    if old_text is None:
        pytest.skip(f"git cannot show docs/business/vpbank-terms.csv at {DEVELOP}")
    old = list(csv.reader(io.StringIO(old_text.lstrip("﻿"), newline="")))
    new = list(
        csv.reader(io.StringIO(DOCS_TERMS.read_text(encoding="utf-8").lstrip("﻿"), newline=""))
    )
    assert new[0] == old[0]
    assert len(new) == len(old) == 21
    code_columns = {old[0].index("term_type"), old[0].index("unit"), old[0].index("status")}
    changed = 0
    for old_row, new_row in zip(old[1:], new[1:], strict=True):
        assert len(new_row) == len(old_row)
        for index, (before, after) in enumerate(zip(old_row, new_row, strict=True)):
            if index in code_columns:
                assert after == before.upper().replace(" ", "_"), (old_row[0], old[0][index])
                changed += before != after
            else:
                assert after == before, (old_row[0], old[0][index])
    assert changed >= 20  # every row changed at least its status


# --- the isolation of the module (AC-12) -----------------------------------------------


def test_ac12_the_vpbank_module_imports_none_of_the_data_modules() -> None:
    code = (
        f"import sys; sys.path.insert(0, {str(REPO / 'backend' / 'src')!r})\n"
        "import mra.core.vpbank\n"
        "banned = ('loader', 'records', 'scope', 'forecast', 'pipeline')\n"
        "print([n for n in banned if f'mra.core.{n}' in sys.modules])\n"
    )
    done = subprocess.run(
        [sys.executable, "-c", code],
        capture_output=True,
        text=True,
        check=False,
        timeout=60,
        cwd=REPO / "backend",
    )
    assert done.returncode == 0, done.stderr
    assert done.stdout.strip() == "[]"


def test_ac12_the_vpbank_source_names_none_of_the_data_modules() -> None:
    import ast

    tree = ast.parse((REPO / "backend" / "src" / "mra" / "core" / "vpbank.py").read_text("utf-8"))
    imported: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.module:
            imported.add(node.module)
            imported.update(f"{node.module}.{a.name}" for a in node.names)
        elif isinstance(node, ast.Import):
            imported.update(a.name for a in node.names)
    for name in ("loader", "records", "scope", "forecast", "pipeline"):
        assert f"mra.core.{name}" not in imported


# --- blocks: helpers -------------------------------------------------------------------


def blocks_for(
    code: str,
    channel: str,
    ref: Any = None,
    rule: str = "KEEP_NO_SUPPORTED_ALTERNATIVE",
    r: Any = None,
    **candidate: Any,
) -> tuple[Any, ...]:
    """`vpbank_blocks` for a hand-made chosen candidate of a merchant of the invented world."""
    from mra.core.params import DEFAULT_RECOMMEND_PARAMS
    from mra.core.recommend import Candidate, Rule, vpbank_blocks

    c = case(code)
    fs, sheet = c.sheet(channel)
    chosen = Candidate(rule=Rule(rule), channel=channel, **candidate)
    return tuple(
        vpbank_blocks(
            c.scope,
            c.run,
            fs,
            sheet,
            chosen,
            ref or default_reference(),
            P,
            r or DEFAULT_RECOMMEND_PARAMS,
        )
    )


def one_block(code: str, channel: str, service: str, covers: str, **kw: Any) -> Any:
    found = [
        b
        for b in blocks_for(code, channel, **kw)
        if b.service == service and str(b.covers) == covers
    ]
    assert len(found) == 1, [(b.service, str(b.covers)) for b in blocks_for(code, channel, **kw)]
    return found[0]


def reasons(block: Any) -> set[str]:
    return {str(x) for x in block.not_ranked}


PUBLISHED_CARD = {"terms": {"T05": published()}, "maps": {"M05": {"mapping_status": "PUBLISHED"}}}


# --- the ranking (AC-15) and the figures of a block (AC-14, AC-16, AC-23) ---------------


def test_ac15_vpbank_is_cheaper_than_a_contracted_rail_on_published_figures() -> None:
    b = one_block("BG", "POS", "MerchantQR", "QR_GATEWAY")
    top, fees = sum_pct(A6, 88), sum_pct(A6, 30)
    assert str(b.fit) == "DIRECT"
    assert str(b.ranking) == "VPBANK_CHEAPER"
    assert reasons(b) == set()
    cost = figure(b, "TOP_CHOICE_COST")
    assert (cost.vnd, cost.count, str(cost.status)) == (top, 6, "CONTRACT")
    assert cost.priced_on == ("VNPAY",)
    vp = figure(b, "VPBANK_FEES")
    assert (vp.vnd, vp.vnd_high, str(vp.status)) == (fees, fees, "PUBLISHED")
    diff = figure(b, "VPBANK_DIFFERENCE")
    assert (diff.vnd, diff.vnd_high) == (fees - top, fees - top)
    assert diff.vnd is not None and diff.vnd < 0
    assert str(diff.status) == "PUBLISHED"  # weakest of CONTRACT and the published inputs


def test_ac15_vpbank_is_costlier_than_a_zero_cost_contracted_rail() -> None:
    b = one_block("BQ", "POS", "MerchantQR", "VIETQR")
    fees = sum_pct(A6, 30)
    assert str(b.ranking) == "VPBANK_COSTLIER"
    assert reasons(b) == set()
    assert figure(b, "TOP_CHOICE_COST").vnd == 0
    diff = figure(b, "VPBANK_DIFFERENCE")
    assert (diff.vnd, diff.vnd_high) == (fees, fees)


def test_ac15_a_range_that_straddles_the_contract_cost_is_not_decided() -> None:
    ref = load_reference(maps={"M06": {"device_terms": ""}})  # no rental: fees only
    b = one_block("BI", "POS", "POS and softPOS", "CARD", ref=ref)
    assert str(b.ranking) == "NOT_DECIDED"
    assert reasons(b) == set()
    top = sum_pct(A6, 275)
    fees = figure(b, "VPBANK_FEES")
    assert (fees.vnd, fees.vnd_high) == (sum_pct(A6, 120), sum_pct(A6, 380))
    assert fees.vnd < top < fees.vnd_high
    assert str(fees.status) == "PUBLISHED"  # international only: the rows are published


def test_ac16_a_range_gives_a_low_and_a_high_and_no_midpoint() -> None:
    ref = load_reference(maps={"M06": {"device_terms": ""}})
    b = one_block("BI", "POS", "POS and softPOS", "CARD", ref=ref)
    fees = figure(b, "VPBANK_FEES")
    assert fees.vnd != fees.vnd_high
    low, high = sum_pct(A6, 120), sum_pct(A6, 380)
    assert (fees.vnd, fees.vnd_high) == (low, high)
    diff = figure(b, "VPBANK_DIFFERENCE")
    top = sum_pct(A6, 275)
    assert (diff.vnd, diff.vnd_high) == (low - top, high - top)
    rates = {f.term_id: f for f in figures(b, "VPBANK_RATE")}
    assert set(rates) == {"T06", "T07"}  # one figure per fee term
    assert (rates["T06"].bps, rates["T06"].bps_high) == (120, 220)
    assert (rates["T07"].bps, rates["T07"].bps_high) == (350, 380)


def test_ac15_an_assumed_fee_is_not_ranked_and_the_same_fee_published_is() -> None:
    assumed = one_block("BC60", "POS", "POS and softPOS", "CARD")
    assert str(assumed.ranking) == "NOT_RANKED"
    assert reasons(assumed) == {"RESTS_ON_ASSUMPTION"}
    assert str(figure(assumed, "VPBANK_FEES").status) == "ASSUMPTION"
    assert str(figure(assumed, "VPBANK_DIFFERENCE").status) == "ASSUMPTION"
    ref = load_reference(**PUBLISHED_CARD)
    ranked = one_block("BC60", "POS", "POS and softPOS", "CARD", ref=ref)
    assert str(ranked.ranking) == "VPBANK_CHEAPER"
    assert reasons(ranked) == set()
    assert str(figure(ranked, "VPBANK_FEES").status) == "PUBLISHED"


def test_ac15_a_block_with_an_unpriced_order_is_not_ranked_for_that_alone() -> None:
    b = one_block("BW", "WEB", "EcomPay", "EWALLET")  # VPBank publishes no e-wallet fee
    assert str(b.ranking) == "NOT_RANKED"
    assert reasons(b) == {"NOT_ALL_PRICED"}
    assert figure(b, "VPBANK_NOT_PRICED").count == len(A6)


def test_ac15_a_single_unpriced_order_is_enough_to_say_not_all_priced() -> None:
    ref = load_reference(maps={"M05": {"fee_terms": ""}})  # no domestic card fee published
    b = one_block("BU1", "POS", "POS and softPOS", "CARD", ref=ref)
    assert str(b.ranking) == "NOT_RANKED"
    assert "NOT_ALL_PRICED" in reasons(b)
    assert figure(b, "VPBANK_NOT_PRICED").count == 1
    # the same orders with the domestic fee published are all priced
    priced = one_block("BU1", "POS", "POS and softPOS", "CARD")
    assert figure(priced, "VPBANK_NOT_PRICED") is None
    assert "NOT_ALL_PRICED" not in reasons(priced)


def test_ac15_a_top_choice_provider_with_four_settled_orders_makes_it_low_volume() -> None:
    b = one_block("BLV", "POS", "MerchantQR", "QR_GATEWAY")
    assert str(b.ranking) == "NOT_RANKED"
    assert reasons(b) == {"LOW_VOLUME"}


def test_ac15_a_substitute_rests_on_an_assumption_and_is_not_direct() -> None:
    b = one_block("BE", "POS", "MerchantQR", "EWALLET")
    assert str(b.fit) == "SUBSTITUTE"
    assert str(b.ranking) == "NOT_RANKED"
    assert reasons(b) == {"NOT_DIRECT", "RESTS_ON_ASSUMPTION"}
    assert str(figure(b, "VPBANK_FEES").status) == "ASSUMPTION"  # the mapping is an assumption


def test_ac15_cod_orders_on_their_carriers_rows_are_judged_on_the_pool() -> None:
    """Two carriers with 3 and 2 settled orders, a pool sample of 5: not low volume. The same with
    3 and 1 settled orders, a pool sample of 4: low volume."""
    pool5 = one_block("BL5", "WEB", "MerchantQR", "COD")
    assert str(pool5.fit) == "SUBSTITUTE"
    assert reasons(pool5) == {"NOT_DIRECT", "RESTS_ON_ASSUMPTION"}
    pool4 = one_block("BL4", "WEB", "MerchantQR", "COD")
    assert reasons(pool4) == {"NOT_DIRECT", "RESTS_ON_ASSUMPTION", "LOW_VOLUME"}
    assert figure(pool5, "VPBANK_ELIGIBILITY").term_id == "T20"  # the per-order QR on delivery


def test_ac15_an_escrow_block_is_adjacent_unpriced_and_not_ranked() -> None:
    b = one_block("BX", "SHOPEE", "EcomPay", "ESCROW")
    assert str(b.fit) == "ADJACENT"
    assert str(b.ranking) == "NOT_RANKED"
    assert reasons(b) == {"NOT_DIRECT", "NOT_ALL_PRICED", "RESTS_ON_ASSUMPTION"}
    assert figure(b, "VPBANK_NOT_PRICED").count == len(A6)
    text = b.better_if.en
    for phrase in (
        "Nothing at VPBank replaces a marketplace; "
        "EcomPay serves buyers the business moves to its own website.",
        "Figures for comparison only; this is not an offer.",
    ):
        assert phrase in text
    assert "Cheaper only if" not in text  # no priced order: no CHEAPER_IF
    assert text.index("Better for these orders only if") < text.index("Nothing at VPBank")
    assert text.index("Nothing at VPBank") < text.index("Figures for comparison only")


# --- statuses (AC-14) -----------------------------------------------------------------


def test_ac14_the_domestic_card_rate_is_an_assumption() -> None:
    b = one_block("BC60", "POS", "POS and softPOS", "CARD")
    assert str(figure(b, "VPBANK_FEES").status) == "ASSUMPTION"


def test_ac14_a_card_block_on_the_international_rows_only_is_published() -> None:
    b = one_block("BI", "POS", "POS and softPOS", "CARD")
    assert str(figure(b, "VPBANK_FEES").status) == "PUBLISHED"
    assert str(figure(b, "VPBANK_MONTHLY_FEES").status) == "PUBLISHED"
    assert str(figure(b, "VPBANK_DIFFERENCE").status) == "PUBLISHED"


def test_ac14_an_assumed_card_rail_makes_the_block_an_assumption_and_carries_the_label() -> None:
    ref = load_reference(**PUBLISHED_CARD)  # the rows are published: only the rail is assumed
    b = one_block("BAS", "POS", "POS and softPOS", "CARD", ref=ref)
    cost = figure(b, "TOP_CHOICE_COST")
    assert "ASSUMED_CARD_RAIL" in {str(x) for x in cost.labels}
    assert cost.vnd == sum_pct(
        A6, 176
    )  # priced at the domestic row, not at the fee that was charged
    assert str(figure(b, "VPBANK_FEES").status) == "ASSUMPTION"
    assert str(figure(b, "VPBANK_DIFFERENCE").status) == "ASSUMPTION"
    assert str(b.ranking) == "NOT_RANKED" and "RESTS_ON_ASSUMPTION" in reasons(b)
    plain = one_block("BC60", "POS", "POS and softPOS", "CARD", ref=ref)
    assert "ASSUMED_CARD_RAIL" not in {str(x) for x in figure(plain, "TOP_CHOICE_COST").labels}
    assert str(figure(plain, "VPBANK_FEES").status) == "PUBLISHED"


def test_ac14_the_buyer_acceptance_figure_is_an_assumption_and_does_not_change_the_status() -> None:
    b = one_block("BG", "POS", "MerchantQR", "QR_GATEWAY")  # the map row says the buyer changes
    acceptance = figure(b, "BUYER_ACCEPTANCE")
    assert str(acceptance.status) == "ASSUMPTION"
    assert (acceptance.vnd, acceptance.bps, acceptance.count) == (None, None, None)
    assert str(figure(b, "VPBANK_FEES").status) == "PUBLISHED"
    assert str(figure(b, "VPBANK_DIFFERENCE").status) == "PUBLISHED"
    assert str(b.ranking) == "VPBANK_CHEAPER"  # ranked although the buyer must change
    own = one_block("BQ", "POS", "MerchantQR", "VIETQR")
    assert figure(own, "BUYER_ACCEPTANCE") is None  # the buyer does not change


def test_ac14_the_settlement_time_and_the_reconciliation_data_are_assumptions() -> None:
    b = one_block("BG", "POS", "MerchantQR", "QR_GATEWAY")
    assert str(figure(b, "VPBANK_SETTLEMENT_TIME").status) == "ASSUMPTION"
    assert figure(b, "VPBANK_SETTLEMENT_TIME").term_id == "T18"
    assert str(figure(b, "VPBANK_RECONCILIATION_DATA").status) == "ASSUMPTION"
    assert figure(b, "VPBANK_RECONCILIATION_DATA").term_id == "T19"
    assert figure(b, "CONTRACT_SETTLEMENT_DAYS").business_days == 1  # VNPAY's contract: 1 day


# --- a rate figure, VAT (AC-23 in a fixture) -------------------------------------------


def test_ac23_a_rate_figure_carries_its_term_status_dates_source_and_the_vat_note() -> None:
    b = one_block("BQ", "POS", "MerchantQR", "VIETQR")
    rate = figure(b, "VPBANK_RATE")
    assert rate.term_id == "T01"
    assert rate.product_text == "QR payment; VietQR Pay"
    assert (rate.bps, rate.bps_high) == (30, 30)
    assert str(rate.status) == "PUBLISHED"
    assert rate.excludes_vat is True
    src = rate.source
    assert src is not None
    assert src.title == "Fee schedule of the test"
    assert src.url == "https://example.test/fees.pdf"
    assert src.effective_date == date(2026, 8, 1)
    assert src.retrieved_on == date(2026, 12, 10)


def test_ac17_every_published_figure_of_a_block_names_its_source_and_both_dates() -> None:
    seen: set[str] = set()
    for code, channel in (
        ("BQ", "POS"),
        ("BG", "POS"),
        ("BI", "POS"),
        ("BC60", "POS"),
        ("BE", "POS"),
        ("BO", "WEB"),
        ("BW", "WEB"),
        ("BL5", "WEB"),
        ("BX", "SHOPEE"),
    ):
        for block in blocks_for(code, channel):
            for f in block.figures:
                if str(f.status) != "PUBLISHED":
                    continue
                seen.add(str(f.code))
                where = (code, str(f.code))
                assert f.source is not None, where
                assert f.source.title and f.source.url.startswith("https://"), where
                assert f.source.effective_date is not None, where
                assert f.source.retrieved_on is not None, where
    assert {"VPBANK_RATE", "VPBANK_FEES"} <= seen  # not vacuous


def test_every_vpbank_fee_figure_says_it_excludes_vat() -> None:
    for code, channel, covers, service in (
        ("BQ", "POS", "VIETQR", "MerchantQR"),
        ("BI", "POS", "CARD", "POS and softPOS"),
        ("BO", "WEB", "CARD", "EcomPay"),
    ):
        b = one_block(code, channel, service, covers)
        for name in (
            "VPBANK_RATE",
            "VPBANK_PER_TRANSACTION_FEE",
            "VPBANK_MONTHLY_FEE_TERM",
            "VPBANK_FEES",
            "VPBANK_MONTHLY_FEES",
        ):
            for fig in figures(b, name):
                assert fig.excludes_vat is True, (code, name)
    assert figures(one_block("BO", "WEB", "EcomPay", "CARD"), "VPBANK_PER_TRANSACTION_FEE")


def test_a_per_transaction_fee_is_added_to_the_percentage_fee_of_each_order() -> None:
    b = one_block("BO", "WEB", "EcomPay", "CARD")
    amounts = [100_000] * 5
    expected = sum(pct_ + 1_500 for pct_ in (sum_pct([a], 70) for a in amounts))
    fees = figure(b, "VPBANK_FEES")
    assert (fees.vnd, fees.vnd_high) == (expected, expected)  # T11 70 bps + T12 1,500 per order
    per = figure(b, "VPBANK_PER_TRANSACTION_FEE")
    assert (per.term_id, per.vnd, per.vnd_high) == ("T12", 1_500, 1_500)


# --- monthly and device fees (AC-18) ---------------------------------------------------


def monthly(block: Any) -> tuple[int, int]:
    fig = figure(block, "VPBANK_MONTHLY_FEES")
    assert fig is not None
    return fig.vnd, fig.vnd_high


def test_ac18_a_month_at_the_waiver_is_not_charged_and_a_month_below_it_is() -> None:
    """Six orders of 10,000,000 in September make 60,000,000, the waiver of the two rentals; six of
    9,999,999 make 59,999,994, below it. The period is September to December: four months."""
    ref = load_reference(**PUBLISHED_CARD)
    at = one_block("BC60", "POS", "POS and softPOS", "CARD", ref=ref)
    below = one_block("BC59", "POS", "POS and softPOS", "CARD", ref=ref)
    # T08 160,000 and T09 200,000 a month, T10 50,000 (waived from 100,000,000): the cheapest
    # device is T10 in both; the dearest is T09, charged three months at the waiver, four below it.
    assert monthly(at) == (4 * 50_000, 3 * 200_000)
    assert monthly(below) == (4 * 50_000, 4 * 200_000)
    fees = figure(at, "VPBANK_FEES")
    assert (fees.vnd, fees.vnd_high) == (6 * 70_000, 6 * 70_000)
    top = figure(at, "TOP_CHOICE_COST").vnd
    assert top == 6 * 176_000
    diff = figure(at, "VPBANK_DIFFERENCE")
    assert (diff.vnd, diff.vnd_high) == (
        6 * 70_000 + 200_000 - top,
        6 * 70_000 + 600_000 - top,
    )
    assert str(at.ranking) == "VPBANK_CHEAPER"  # even the dearest device leaves VPBank below
    assert (
        str(below.ranking) == "NOT_DECIDED"
    )  # 420,000 + 200,000 - 1,056,000 < 0 < 420,000 + 800,000 - ...


def test_ac18_a_period_from_2_september_to_2_december_charges_four_whole_months() -> None:
    c = case("BC02")
    fs, _ = c.sheet("POS")
    assert fs.period == (date(2026, 9, 2), date(2026, 12, 2))
    b = one_block("BC02", "POS", "POS and softPOS", "CARD")
    # Orders of 100,000 never reach a waiver: September and December are charged in full.
    assert monthly(b) == (4 * 50_000, 4 * 200_000)
    terms = {f.term_id: f for f in figures(b, "VPBANK_MONTHLY_FEE_TERM")}
    assert (terms["T08"].vnd, terms["T09"].vnd, terms["T10"].vnd) == (640_000, 800_000, 200_000)


def test_ac18_a_period_that_starts_in_october_charges_three_months() -> None:
    ref = load_reference(**PUBLISHED_CARD)
    b = one_block("BCOC", "POS", "POS and softPOS", "CARD", ref=ref)
    fs, _ = case("BCOC").sheet("POS")
    assert fs.period == (date(2026, 10, 1), date(2026, 12, 2))
    # 60,000,000 in October waives the two rentals for October: two months each; T10 three months.
    assert monthly(b) == (3 * 50_000, 2 * 200_000)


def test_ac18_the_device_range_is_the_cheapest_and_the_dearest_device() -> None:
    b = one_block("BI", "POS", "POS and softPOS", "CARD")
    low, high = monthly(b)
    assert (low, high) == (4 * 50_000, 4 * 200_000)
    assert low < high


def test_ac18_a_term_listed_in_two_blocks_of_one_channel_is_charged_once() -> None:
    """A rental of 500,000 a month on the gateway (T13) is listed by the card row and by the
    prepaid-at-checkout row: it is charged in the first block only (the card block)."""
    from mra.core.recommend import AddMethod

    ref = load_reference(terms={"T13": {"value_min": "500000", "value_max": "500000"}})
    blocks = blocks_for(
        "BO",
        "WEB",
        ref=ref,
        rule="ADD_PREPAID_AT_CHECKOUT",
        add_method=AddMethod.PREPAID_AT_CHECKOUT,
    )
    covers = [str(b.covers) for b in blocks]
    assert covers == sorted(covers) and set(covers) == {"CARD", "PREPAID_AT_CHECKOUT"}
    card = next(b for b in blocks if str(b.covers) == "CARD")
    prepaid = next(b for b in blocks if str(b.covers) == "PREPAID_AT_CHECKOUT")
    assert monthly(card) == (4 * 500_000, 4 * 500_000)
    got = figure(prepaid, "VPBANK_MONTHLY_FEES")
    assert got is None or (got.vnd, got.vnd_high) == (0, 0)
    t13 = [f for b in blocks for f in figures(b, "VPBANK_MONTHLY_FEE_TERM") if f.term_id == "T13"]
    assert len(t13) == 1
    assert any(f.term_id == "T13" for f in figures(card, "VPBANK_MONTHLY_FEE_TERM"))


# --- every order in one block (AC-22) ----------------------------------------------------


def block_orders(block: Any) -> int:
    priced = figure(block, "TOP_CHOICE_COST")
    unpriced = figure(block, "VPBANK_NOT_PRICED")
    return (priced.count if priced and priced.count else 0) + (
        unpriced.count if unpriced and unpriced.count else 0
    )


def test_ac22_an_added_methods_orders_are_in_its_block_only() -> None:
    from mra.core.recommend import AddMethod

    blocks = blocks_for(
        "BQ",
        "POS",
        rule="ADD_ORDER_REFERENCE_QR",
        add_method=AddMethod.DYNAMIC_QR_PER_ORDER,
    )
    assert [(b.service, str(b.covers)) for b in blocks] == [("MerchantQR", "DYNAMIC_QR_PER_ORDER")]
    b = blocks[0]
    assert block_orders(b) == len(A6)
    assert str(b.fit) == "DIRECT"
    assert "RESTS_ON_ASSUMPTION" in reasons(b)  # the reference returning is assumption T20
    assert figure(b, "VPBANK_ELIGIBILITY").term_id == "T20"
    assert figure(b, "BUYER_ACCEPTANCE") is not None


def test_ac22_every_covered_order_is_in_exactly_one_block_without_a_move() -> None:
    blocks = blocks_for("BO", "WEB")
    settled = case("BO").m.by_channel["WEB"].settled_orders
    assert sum(block_orders(b) for b in blocks) == settled == 9
    keys = [(b.service, str(b.fit), str(b.covers)) for b in blocks]
    assert len(keys) == len(set(keys)) and keys == sorted(keys)  # one block per key, sorted


def test_ac22_blocks_are_keyed_by_service_fit_and_covered_type() -> None:
    blocks = blocks_for("BO", "WEB")
    assert {(b.service, str(b.fit), str(b.covers)) for b in blocks} == {
        ("EcomPay", "DIRECT", "CARD"),
        ("MerchantQR", "SUBSTITUTE", "COD"),
    }


# --- the plain text of a block ---------------------------------------------------------


def test_the_better_if_text_of_a_block_priced_on_its_own_rows_is_the_plain_form() -> None:
    from mra.core.recommend_text import bps_text

    b = one_block("BG", "POS", "MerchantQR", "QR_GATEWAY")
    en = b.better_if.en
    top = sum_pct(A6, 88)
    share = ratio_bps(top, sum(A6))
    assert share is not None

    assert (
        "Better for these orders only if it pays out within 1 business day, "
        "as the current contract does; VPBank does not publish a settlement time."
    ) in en
    assert (
        f"Cheaper only if the total it charges stays below {bps_text(share, 'en')} "
        "of these orders, today's cost (fees exclude VAT)."
    ) in en
    assert "Figures for comparison only; this is not an offer." in en
    assert (
        en.index("Better for these orders") < en.index("Cheaper only if") < en.index("Figures for")
    )
    assert "cheapest supported contracted option" not in en
    vi = b.better_if.vi
    assert "VPBank không công bố thời gian quyết toán." in vi
    assert "Số liệu chỉ để so sánh, không phải đề nghị cung cấp dịch vụ." in vi


def test_the_better_if_text_with_a_same_day_payout_does_not_say_zero_days() -> None:
    from mra.core.recommend_text import bps_text

    b = one_block("BZ0", "POS", "MerchantQR", "QR_GATEWAY")
    en, vi = b.better_if.en, b.better_if.vi
    share = ratio_bps(sum_pct(A6, 88), sum(A6))
    assert share is not None
    assert (
        "Better for these orders only if it pays out the same business day, "
        "as the current contract does; VPBank does not publish a settlement time."
    ) in en
    assert "nếu tiền về ngay trong ngày làm việc như hợp đồng hiện tại;" in vi
    assert "within 0 business days" not in en
    # the cheaper-if phrase of a non-zero cost keeps its form
    assert f"Cheaper only if the total it charges stays below {bps_text(share, 'en')} " in en


def test_the_better_if_text_of_a_zero_cost_today_says_it_cannot_be_cheaper() -> None:
    b = one_block("BQ", "POS", "MerchantQR", "VIETQR")  # VietQR at 0 bps: the orders cost nothing
    en, vi = b.better_if.en, b.better_if.vi
    assert (
        "It cannot be cheaper for these orders: they cost nothing today (fees exclude VAT)." in en
    )
    assert (
        "Không thể rẻ hơn cho các đơn này: hiện tại các đơn này không tốn phí (phí chưa gồm VAT)."
    ) in vi
    assert "Cheaper only if" not in en and "below 0.00%" not in en
    assert "thấp hơn 0,00%" not in vi and "dưới 0,00%" not in vi
    assert "Better for these orders only if it pays out within 1 business day," in en  # unchanged


def test_a_cost_above_zero_that_rounds_to_zero_bps_is_not_said_to_be_nothing() -> None:
    b = one_block("BTINY", "POS", "MerchantQR", "QR_GATEWAY")
    assert figure(b, "TOP_CHOICE_COST").vnd == sum_pct([100_000], 88) == 880  # not 0
    assert ratio_bps(880, 100_000 + 5 * 4_000_000) == 0  # but 0.00% of 20,100,000
    en, vi = b.better_if.en, b.better_if.vi
    for phrase in ("cannot be cheaper", "costs nothing", "they cost nothing today"):
        assert phrase not in en, phrase
    for phrase in ("Không thể rẻ hơn", "không tốn phí"):
        assert phrase not in vi, phrase
    assert "Cheaper only if the total it charges stays below" in en
    assert "of these orders, today's cost (fees exclude VAT)." in en
    assert "thấp hơn" in vi


def test_the_option_form_of_a_zero_cost_option_with_a_same_day_payout() -> None:
    b = one_block("BZO", "POS", "MerchantQR", "QR_GATEWAY")
    en, vi = b.better_if.en, b.better_if.vi
    assert figure(b, "CURRENT_CONTRACT_COST").vnd == sum_pct(A6, 88) == 14_148
    today = "14.148 ₫"
    assert (
        "Better for these orders only if it pays out the same business day, as the cheapest "
        "supported contracted option (VietQR) does, and saves more tracing work than its fee "
        "costs; VPBank does not publish a settlement time."
    ) in en
    assert (
        "It cannot be cheaper for these orders: the cheapest supported contracted option "
        f"(VietQR) costs nothing on them; at today's contract rates these orders cost {today} "
        "(fees exclude VAT)."
    ) in en
    assert (
        "nếu tiền về ngay trong ngày làm việc như phương án rẻ nhất đã ký hợp đồng được dữ liệu "
        "ủng hộ (VietQR), và tiết kiệm công truy vết lớn hơn phần phí phải trả;"
    ) in vi
    assert (
        "Không thể rẻ hơn cho các đơn này: phương án rẻ nhất đã ký hợp đồng được dữ liệu ủng hộ "
        "(VietQR) không tốn phí cho các đơn này; theo hợp đồng hiện tại, các đơn này tốn "
    ) in vi
    assert "within 0 business days" not in en and "below 0.00%" not in en
    assert "thấp hơn 0,00%" not in vi and "dưới 0,00%" not in vi
    assert "trong 0 ngày làm việc" not in vi
    # its own block (VietQR itself, plain form) also pays out the same day and costs nothing
    own = one_block("BZO", "POS", "MerchantQR", "VIETQR").better_if
    assert (
        "pays out the same business day, as the current contract does, "
        "and saves more tracing work than its fee costs;"
    ) in own.en
    assert "they cost nothing today" in own.en


# --- the doubled contract fees (AC-12) -------------------------------------------------


def test_ac12_doubling_the_contract_fees_changes_no_vpbank_figure() -> None:
    """The same orders under VNPAY at 88 bps and at 176 bps: every VPBANK_* figure is the same,
    only the top-choice cost and the difference move."""
    base = one_block("BG", "POS", "MerchantQR", "QR_GATEWAY")
    doubled = one_block("BGX", "POS", "MerchantQR", "QR_GATEWAY")

    def vpbank(block: Any) -> list[Any]:
        return [
            f
            for f in block.figures
            if str(f.code).startswith("VPBANK_") and str(f.code) != "VPBANK_DIFFERENCE"
        ]

    assert vpbank(base) == vpbank(doubled)
    assert vpbank(base)  # not vacuous
    assert figure(base, "TOP_CHOICE_COST").vnd == sum_pct(A6, 88)
    assert figure(doubled, "TOP_CHOICE_COST").vnd == sum_pct(A6, 176)
    assert figure(base, "VPBANK_DIFFERENCE").vnd != figure(doubled, "VPBANK_DIFFERENCE").vnd


def test_ac12_the_blocks_are_built_from_the_packaged_files_too() -> None:
    """The same call with the packaged reference answers (the service map covers these orders)."""
    from mra.core.vpbank import packaged_reference

    blocks = blocks_for("BQ", "POS", ref=packaged_reference())
    assert [str(b.covers) for b in blocks] == ["VIETQR"]


def test_the_parameters_that_name_the_block_verdicts_are_default_keep_change_and_add() -> None:
    from mra.core.params import DEFAULT_RECOMMEND_PARAMS

    assert {str(v) for v in DEFAULT_RECOMMEND_PARAMS.vpbank_block_verdicts.value} == {
        "KEEP",
        "CHANGE_PROVIDER",
        "ADD",
    }


def test_a_verdict_kind_outside_the_block_parameter_gets_no_block() -> None:
    """With only KEEP named, a CHANGE_PROVIDER verdict carries no VPBank block."""
    c = case("CDQ")
    plain = c.verdict("WEB")
    assert plain.blocks
    only_keep = c.verdict("WEB", r=recommend_params(vpbank_block_verdicts=("KEEP",)))
    assert only_keep.blocks == ()
