"""Shared helpers for the channel-recommendation tests: small invented worlds written with the
mini data set's package builder, a small VPBank reference in bytes, and builders that change a
fact sheet or a reference by one value.

Every amount an expectation uses is written in the tests from the amounts given here and the
package's rounding rule `(amount * bps + 5000) // 10000`; nothing is read back from the code under
test. The modules under test (`mra.core.vpbank`, `mra.core.recommend`, `mra.core.recommend_text`)
are imported inside the functions that need them, so this file imports where they do not exist.

Calendar: the cut-off is 2 December 2026; orders are placed in September and October 2026, so
every payout that is made is made long before the cut-off.
"""

import csv
import dataclasses
import functools
import io
import tempfile
from collections.abc import Mapping, Sequence
from datetime import date, datetime
from pathlib import Path
from types import MappingProxyType
from typing import Any

from mra.core.loader import Dataset, load_dataset
from mra.core.measures import MerchantMeasures, merchant_measures
from mra.core.params import DEFAULT_PARAMS
from mra.core.pipeline import MerchantRun, run_identity, run_merchant
from mra.core.records import MerchantId
from mra.core.scope import MerchantScope
from tests.core.mini_scenarios import paid, unpaid
from tests.core.mini_world import STD, Amounts, Merchant, PackageBuilder, Rate, T, pct

P = DEFAULT_PARAMS
CUTOFF = date(2026, 12, 2)

# The closed list of figure codes (architecture section 7.3); the API enum has the same values.
FIGURE_CODES = frozenset(
    [
        "SETTLED_ORDERS",
        "SHARE_OF_GROSS_SALES",
        "TOTAL_DEDUCTION_RATE",
        "CONTRACT_FEE_RATE",
        "ON_TIME_RATE",
        "MEDIAN_DAYS_TO_CASH",
        "MONEY_NOT_RIGHT_RATE",
        "ATTRIBUTABLE_EXCEPTIONS",
        "OPEN_OWED",
        "OPEN_HELD",
        "COD_SHARE",
        "COD_SAMPLE",
        "COD_PAID_LATE",
        "COD_UNREMITTED",
        "COD_OWED",
        "COD_PRICED",
        "COD_NOT_PRICED",
        "CURRENT_CONTRACT_COST",
        "ALTERNATIVE_CONTRACT_COST",
        "FEE_CHANGE",
        "ALTERNATIVE_SETTLED_ORDERS",
        "SLA_CURRENT",
        "SLA_ALTERNATIVE",
        "ALTERNATIVE_EXCEPTIONS",
        "UNAPPLIED_ORDERS",
        "SHORT_ORDERS",
        "REFERENCE_AMOUNT",
        "BUYER_ACCEPTANCE",
        "OWNER_TOPUPS",
        "OTHER_UNEXPLAINED_CREDITS",
        "UNTIED_CREDITS",
        "UNTIED_CREDITS_AMOUNT",
        "TOP_CHOICE_COST",
        "VPBANK_RATE",
        "VPBANK_PER_TRANSACTION_FEE",
        "VPBANK_MONTHLY_FEE_TERM",
        "VPBANK_FEES",
        "VPBANK_MONTHLY_FEES",
        "VPBANK_DIFFERENCE",
        "VPBANK_NOT_PRICED",
        "CONTRACT_SETTLEMENT_DAYS",
        "VPBANK_SETTLEMENT_TIME",
        "VPBANK_RECONCILIATION_DATA",
        "VPBANK_ELIGIBILITY",
    ]
)

# --- contract rows used by the invented worlds --------------------------------------------------

RATES: dict[str, Rate] = {
    "VIETQR": STD["VIETQR"],
    "ALTPAY": Rate("VIETQR", "ALTPAY", "VIETQR", sla=2),  # a second 0 bps VietQR provider
    "VNPAY": STD["VNPAY"],  # QR gateway, 88 bps
    "MOMO": Rate("MOMO", "MOMO", "EWALLET", percent=150),
    "ZALOPAY": Rate("ZALOPAY", "ZALOPAY", "EWALLET", percent=120),
    "CARD_DOM": STD["CARD_DOM"],  # ONEPAY, 176 bps, SLA 2
    "CARD_INT": STD["CARD_INT"],  # ONEPAY, 275 bps, SLA 2
    "GHN": Rate("COD", "GHN", "COD", percent=150, fixed=11_000, sla=7),
    "JNT": STD["COD"],  # 150 bps + 11,000, SLA 7
    "FREECOD": Rate("COD", "FREECOD", "COD", sla=7),  # a carrier that charges nothing
    "GHTK": Rate("COD", "GHTK", "COD", percent=150, fixed=11_000, sla=7),
    "CASH": STD["CASH"],
    "SHOPEE": STD["SHOPEE_CO"],
}
# A second GHN row, in force from 1 November 2026: two rows in force at the cut-off date only.
GHN_SECOND_ROW = Rate("COD", "GHN", "COD", percent=200, fixed=5_000, sla=7, frm=date(2026, 11, 1))
# A VIETQR row that ended before the cut-off date: no row in force at the cut-off.
VIETQR_ENDED = dataclasses.replace(STD["VIETQR"], to=date(2026, 10, 31))
# A second non-card VIETQR row, in force from 1 November 2026: two rows in force at the cut-off.
VIETQR_SECOND_ROW = Rate("VIETQR", "VIETQR", "VIETQR", percent=10, frm=date(2026, 11, 1))


def day_start(i: int, month: int = 9, first_day: int = 8) -> datetime:
    """The order time of the i-th order of a series: 10:00 on a day of the month (8 to 27)."""
    return T(month, first_day + i % 20, 10)


class World:
    """A package builder with one method per kind of order. Each order is paid out on its contract
    date, so it is a settled order; `late` orders are captured and never paid out; COD orders are
    remitted (`cod_paid`) or delivered and never remitted (`cod_unremitted`)."""

    def __init__(self) -> None:
        self.b = PackageBuilder()
        self.merchants: dict[str, Merchant] = {}

    def merchant(
        self,
        code: str,
        channels: str,
        rates: Sequence[str],
        *,
        extra: Mapping[str, Rate] | None = None,
        business_type: str = "household",
    ) -> Merchant:
        table = {key: RATES[key] for key in rates}
        table.update(extra or {})
        ctx = self.b.merchant(code, business_type, 0, channels, table)
        self.merchants[code] = ctx
        return ctx

    def paid(
        self,
        ctx: Merchant,
        rate: str | Rate,
        channel: str,
        amounts: Sequence[int | Amounts],
        *,
        month: int = 9,
        first_day: int = 8,
        rate_row: Rate | None = None,
        pay_fee: int | None = None,
    ) -> list[Any]:
        """Settled orders; `rate` is a key of `RATES` or a rate (or give `rate_row`)."""
        row = rate_row or (rate if isinstance(rate, Rate) else RATES[rate])
        out = []
        for i, amount in enumerate(amounts):
            o, _, _ = paid(
                self.b,
                ctx,
                row,
                amount if isinstance(amount, Amounts) else Amounts(amount),
                pay_fee=pay_fee,
                fee_line=pay_fee,
                channel=channel,
                start=day_start(i, month, first_day),
            )
            out.append(o)
        return out

    def late(
        self, ctx: Merchant, rate: str | Rate, channel: str, amounts: Sequence[int]
    ) -> list[Any]:
        """Captured long ago, never paid out: past grace, a settlement-late exception."""
        return [
            unpaid(
                self.b,
                ctx,
                rate if isinstance(rate, Rate) else RATES[rate],
                Amounts(amount),
                channel=channel,
                start=day_start(i, 9, 8),
            )
            for i, amount in enumerate(amounts)
        ]

    def cod_paid(
        self, ctx: Merchant, carrier: str, channel: str, amounts: Sequence[int]
    ) -> list[Any]:
        out = []
        for i, amount in enumerate(amounts):
            rate = RATES[carrier]
            start = day_start(i, 9, 8)
            o = self.b.order(ctx, channel, start, Amounts(amount), rate)
            pay = self.b.payment(
                o, rate, status="collected_by_carrier", start=T(9, 9, 15), done=T(9, 9, 15)
            )
            lines = self.b.std_lines(o, rate)
            self.b.payout(ctx, rate.provider, rate.expected(start), [(pay, lines)])
            self.b.shipment(o, rate, delivered=T(9, 9, 15), remitted=T(9, 17, 16))
            self.b.books(o, bank=sum(x for _, x in lines))
            out.append(o)
        return out

    def cod_unremitted(
        self, ctx: Merchant, carrier: str, channel: str, amounts: Sequence[int]
    ) -> list[Any]:
        out = []
        for i, amount in enumerate(amounts):
            rate = RATES[carrier]
            o = self.b.order(
                ctx,
                channel,
                day_start(i, 9, 8),
                Amounts(amount),
                rate,
                oms=("cod_collected", "unsettled", amount),
            )
            self.b.payment(
                o,
                rate,
                status="collected_by_carrier",
                start=T(9, 9, 15),
                done=T(9, 9, 15),
                txn=False,
            )
            self.b.shipment(o, rate, delivered=T(9, 9, 15))
            self.b.books(o)
            out.append(o)
        return out

    def partial(
        self, ctx: Merchant, rate: str, channel: str, payable: int, received: int, count: int
    ) -> list[Any]:
        """Orders the customer paid in part: a partial payment, paid out as received."""
        row = RATES[rate]
        out = []
        for i in range(count):
            start = day_start(i, 9, 8)
            o = self.b.order(
                ctx, channel, start, Amounts(payable), row, oms=("partial", "partial", received)
            )
            pay = self.b.payment(o, row, status="partial", amount=received, fee=0)
            self.b.payout(ctx, row.provider, row.expected(start), [(pay, [("sale", received)])])
            self.b.books(o, bank=received)
            out.append(o)
        return out

    def dataset(self) -> Dataset:
        root = Path(tempfile.mkdtemp(prefix="reco-world-"))
        for ctx in self.merchants.values():
            self.b.bank_line(ctx, date(2026, 9, 1), 1_000, ctx.bank, "INTEREST")
        self.b.write(root)
        return load_dataset(root)


class Case:
    """One merchant of a world: scope, run, measures and the run id of the world's package."""

    def __init__(self, dataset: Dataset, code: str) -> None:
        self.merchant_id = MerchantId(f"MCH-{code}")
        self.scope: MerchantScope = dataset.scope(self.merchant_id)
        self.run: MerchantRun = run_merchant(self.scope, P)
        self.m: MerchantMeasures = merchant_measures(self.scope, self.run, P)
        self.run_id: str = run_identity(dataset.manifest_digest, P)

    def sheet(self, channel: str) -> tuple[Any, Any]:
        """(fact sheet, the channel's sheet) built by the module under test."""
        fs = fact_sheet_of(self)
        return fs, next(c for c in fs.channels if c.channel == channel)

    def recommend(self, ref: Any = None, r: Any = None, p: Any = None) -> Any:
        from mra.core.params import DEFAULT_RECOMMEND_PARAMS
        from mra.core.recommend import recommend
        from mra.core.vpbank import packaged_reference

        return recommend(
            self.scope,
            self.run,
            self.m,
            self.run_id,
            ref or packaged_reference(),
            p or P,
            r or DEFAULT_RECOMMEND_PARAMS,
        )

    def verdict(self, channel: str, **kw: Any) -> Any:
        rec = self.recommend(**kw)
        return next(v for v in rec.verdicts if v.channel == channel)


def fact_sheet_of(case: Case, r: Any = None) -> Any:
    from mra.core.params import DEFAULT_RECOMMEND_PARAMS
    from mra.core.recommend import fact_sheet

    return fact_sheet(case.scope, case.run, case.m, P, r or DEFAULT_RECOMMEND_PARAMS)


def candidates_of(case: Case, channel: str, sheet: Any = None, r: Any = None, p: Any = None) -> Any:
    """The candidates the module under test finds for a channel (optionally on a changed sheet)."""
    from mra.core.params import DEFAULT_RECOMMEND_PARAMS
    from mra.core.recommend import candidates

    fs, own = case.sheet(channel)
    return candidates(case.scope, case.run, fs, sheet or own, p or P, r or DEFAULT_RECOMMEND_PARAMS)


def rules_of(cands: Sequence[Any]) -> set[str]:
    return {str(c.rule) for c in cands}


def with_totals(case: Case, channel: str, **changes: Any) -> Any:
    """The channel's sheet with fields of its totals changed, its derived measures rebuilt from
    the changed totals (the sheet's other fields stay)."""
    from mra.core.measures import group_measures

    _, sheet = case.sheet(channel)
    totals = dataclasses.replace(sheet.totals, **changes)
    return dataclasses.replace(sheet, totals=totals, measures=group_measures(channel, totals, P))


def replaced(param: Any, value: Any) -> Any:
    """A parameter with another value (kind and source stay)."""
    return dataclasses.replace(param, value=value)


def recommend_params(**values: Any) -> Any:
    """The default recommendation parameters with the named parameters' values changed."""
    from mra.core.params import DEFAULT_RECOMMEND_PARAMS

    changes = {
        name: replaced(getattr(DEFAULT_RECOMMEND_PARAMS, name), v) for name, v in values.items()
    }
    return dataclasses.replace(DEFAULT_RECOMMEND_PARAMS, **changes)


def reversed_scope(scope: MerchantScope) -> MerchantScope:
    """The same records with contracts, payments, settlements and orders in the opposite order."""
    return dataclasses.replace(
        scope,
        contracts=tuple(reversed(scope.contracts)),
        payments=tuple(reversed(scope.payments)),
        settlements=MappingProxyType(dict(reversed(list(scope.settlements.items())))),
        orders=MappingProxyType(dict(reversed(list(scope.orders.items())))),
    )


# --- the small VPBank reference -----------------------------------------------------------

TERM_HEADER = (
    "term_id,service,term_type,applies_to,value_min,value_max,unit,"
    "waived_at_monthly_turnover_vnd,status,source_title,source_url,effective_date,retrieved_on,note"
)
MAP_HEADER = (
    "map_id,channel,covered,rail_code,service,fit,mapping_status,buyer_change,fee_terms,"
    "per_transaction_terms,monthly_terms,device_terms,eligibility_terms,info_terms,note"
)
SOURCE = ("Fee schedule of the test", "https://example.test/fees.pdf", "2026-08-01")


def _term(
    term_id: str,
    service: str,
    term_type: str,
    lo: int | None,
    hi: int | None,
    unit: str,
    *,
    waived: int | None = None,
    status: str = "PUBLISHED",
    product: str | None = None,
    retrieved: str = "2026-12-10",
) -> dict[str, str]:
    published = status == "PUBLISHED"
    return {
        "term_id": term_id,
        "service": service,
        "term_type": term_type,
        "applies_to": product or f"Product text of {term_id}",
        "value_min": "" if lo is None else str(lo),
        "value_max": "" if hi is None else str(hi),
        "unit": unit,
        "waived_at_monthly_turnover_vnd": "" if waived is None else str(waived),
        "status": status,
        "source_title": SOURCE[0] if published else "",
        "source_url": SOURCE[1] if published else "",
        "effective_date": SOURCE[2] if published else "",
        "retrieved_on": retrieved,
        "note": "Excludes VAT.",
    }


def base_terms() -> list[dict[str, str]]:
    """T01 to T20 as the packaged service map names them, with values chosen for the tests: QR
    30 bps; domestic card 70 bps as an assumption; international card ranges; POS rentals with
    waivers; gateway fees; settlement time, reconciliation data and the per-order QR as
    assumptions."""
    return [
        _term(
            "T01",
            "MerchantQR",
            "PERCENTAGE_FEE",
            30,
            30,
            "BASIS_POINTS",
            product="QR payment; VietQR Pay",
        ),
        _term("T02", "MerchantQR", "PERCENTAGE_FEE", 60, 60, "BASIS_POINTS"),
        _term("T03", "MerchantQR", "PERCENTAGE_FEE", 60, 220, "BASIS_POINTS"),
        _term("T04", "MerchantQR", "PERCENTAGE_FEE", 150, 380, "BASIS_POINTS"),
        _term(
            "T05", "POS and softPOS", "PERCENTAGE_FEE", 70, 70, "BASIS_POINTS", status="ASSUMPTION"
        ),
        _term("T06", "POS and softPOS", "PERCENTAGE_FEE", 120, 220, "BASIS_POINTS"),
        _term("T07", "POS and softPOS", "PERCENTAGE_FEE", 350, 380, "BASIS_POINTS"),
        _term("T08", "POS", "MONTHLY_FEE", 160_000, 160_000, "VND", waived=60_000_000),
        _term("T09", "POS", "MONTHLY_FEE", 200_000, 200_000, "VND", waived=60_000_000),
        _term("T10", "softPOS", "MONTHLY_FEE", 50_000, 50_000, "VND", waived=100_000_000),
        _term("T11", "EcomPay", "PERCENTAGE_FEE", 70, 70, "BASIS_POINTS"),
        _term("T12", "EcomPay", "FEE_PER_TRANSACTION", 1_500, 1_500, "VND"),
        _term("T13", "EcomPay", "MONTHLY_FEE", 0, 0, "VND"),
        _term("T14", "EcomPay", "PERCENTAGE_FEE", 140, 220, "BASIS_POINTS"),
        _term("T15", "EcomPay", "PERCENTAGE_FEE", 350, 380, "BASIS_POINTS"),
        _term("T16", "EcomPay", "FEE_PER_TRANSACTION", 2_500, 3_000, "VND"),
        _term("T17", "EcomPay", "MONTHLY_FEE", 700_000, 700_000, "VND"),
        _term(
            "T18",
            "Any service",
            "SETTLEMENT_TIME",
            None,
            None,
            "BUSINESS_DAYS",
            status="ASSUMPTION",
        ),
        _term("T19", "Any service", "RECONCILIATION_DATA", None, None, "TEXT", status="ASSUMPTION"),
        _term("T20", "MerchantQR", "ELIGIBILITY", None, None, "TEXT", status="ASSUMPTION"),
    ]


# The packaged service map (`backend/src/mra/reference/vpbank_service_map.csv`), row by row:
# (map_id, channel, covered, rail, service, fit, mapping status, buyer change, fee terms,
# per-transaction terms, monthly terms, device terms, eligibility terms).
# Every row has info terms T18;T19.
MAP_TABLE: tuple[tuple[str, ...], ...] = (
    ("M01", "POS", "VIETQR", "*", "MerchantQR", "DIRECT", "PUBLISHED", "N", "T01", "", "", "", ""),
    (
        "M02",
        "POS",
        "TRANSFER",
        "*",
        "MerchantQR",
        "DIRECT",
        "PUBLISHED",
        "N",
        "T01",
        "",
        "",
        "",
        "",
    ),
    ("M03", "WEB", "VIETQR", "*", "MerchantQR", "DIRECT", "PUBLISHED", "N", "T01", "", "", "", ""),
    (
        "M04",
        "WEB",
        "TRANSFER",
        "*",
        "MerchantQR",
        "DIRECT",
        "PUBLISHED",
        "N",
        "T01",
        "",
        "",
        "",
        "",
    ),
    (
        "M05",
        "POS",
        "CARD",
        "CARD_DOM",
        "POS and softPOS",
        "DIRECT",
        "ASSUMPTION",
        "N",
        "T05",
        "",
        "",
        "T08;T09;T10",
        "",
    ),
    (
        "M06",
        "POS",
        "CARD",
        "CARD_INT",
        "POS and softPOS",
        "DIRECT",
        "PUBLISHED",
        "N",
        "T06;T07",
        "",
        "",
        "T08;T09;T10",
        "",
    ),
    (
        "M07",
        "POS",
        "EWALLET",
        "*",
        "MerchantQR",
        "SUBSTITUTE",
        "ASSUMPTION",
        "Y",
        "T01",
        "",
        "",
        "",
        "",
    ),
    (
        "M08",
        "POS",
        "QR_GATEWAY",
        "*",
        "MerchantQR",
        "DIRECT",
        "PUBLISHED",
        "Y",
        "T01",
        "",
        "",
        "",
        "",
    ),
    (
        "M09",
        "WEB",
        "CARD",
        "CARD_DOM",
        "EcomPay",
        "DIRECT",
        "ASSUMPTION",
        "N",
        "T11",
        "T12",
        "T13",
        "",
        "",
    ),
    (
        "M10",
        "WEB",
        "CARD",
        "CARD_INT",
        "EcomPay",
        "DIRECT",
        "PUBLISHED",
        "N",
        "T14;T15",
        "T16",
        "T13;T17",
        "",
        "",
    ),
    ("M11", "WEB", "EWALLET", "*", "EcomPay", "DIRECT", "PUBLISHED", "N", "", "", "", "", ""),
    (
        "M12",
        "WEB",
        "QR_GATEWAY",
        "*",
        "MerchantQR",
        "DIRECT",
        "PUBLISHED",
        "Y",
        "T01",
        "",
        "",
        "",
        "",
    ),
    (
        "M13",
        "WEB",
        "COD",
        "*",
        "MerchantQR",
        "SUBSTITUTE",
        "ASSUMPTION",
        "Y",
        "T01",
        "",
        "",
        "",
        "T20",
    ),
    ("M14", "*", "ESCROW", "*", "EcomPay", "ADJACENT", "ASSUMPTION", "N", "", "", "", "", ""),
    (
        "M15",
        "*",
        "PREPAID_AT_CHECKOUT",
        "*",
        "EcomPay",
        "DIRECT",
        "ASSUMPTION",
        "Y",
        "T11",
        "T12",
        "T13",
        "",
        "",
    ),
    (
        "M16",
        "*",
        "DYNAMIC_QR_PER_ORDER",
        "*",
        "MerchantQR",
        "DIRECT",
        "PUBLISHED",
        "Y",
        "T01",
        "",
        "",
        "",
        "T20",
    ),
)
MAP_COLUMNS = (
    "map_id", "channel", "covered", "rail_code", "service", "fit", "mapping_status",
    "buyer_change", "fee_terms", "per_transaction_terms", "monthly_terms", "device_terms",
    "eligibility_terms",
)  # fmt: skip


def base_map() -> list[dict[str, str]]:
    rows = []
    for values in MAP_TABLE:
        row = dict(zip(MAP_COLUMNS, values, strict=True))
        row["info_terms"] = "T18;T19"
        row["note"] = "Test row"
        rows.append(row)
    return rows


def _csv_bytes(header: str, rows: Sequence[Mapping[str, str]]) -> bytes:
    out = io.StringIO(newline="")
    columns = header.split(",")
    writer = csv.DictWriter(out, fieldnames=columns, lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return out.getvalue().encode("utf-8")


def terms_bytes(rows: Sequence[Mapping[str, str]] | None = None) -> bytes:
    return _csv_bytes(TERM_HEADER, base_terms() if rows is None else rows)


def map_bytes(rows: Sequence[Mapping[str, str]] | None = None) -> bytes:
    return _csv_bytes(MAP_HEADER, base_map() if rows is None else rows)


def reference_bytes(
    terms: Mapping[str, Mapping[str, str]] | None = None,
    maps: Mapping[str, Mapping[str, str]] | None = None,
) -> tuple[bytes, bytes]:
    """The two files with cells of named terms (by term id) and map rows (by map id) changed."""
    term_rows = [{**row, **(terms or {}).get(row["term_id"], {})} for row in base_terms()]
    map_rows = [{**row, **(maps or {}).get(row["map_id"], {})} for row in base_map()]
    return terms_bytes(term_rows), map_bytes(map_rows)


def load_reference(
    terms: Mapping[str, Mapping[str, str]] | None = None,
    maps: Mapping[str, Mapping[str, str]] | None = None,
) -> Any:
    from mra.core.vpbank import load_vpbank_reference

    return load_vpbank_reference(*reference_bytes(terms, maps))


@functools.cache
def default_reference() -> Any:
    return load_reference()


def figure(block: Any, code: str) -> Any:
    """The one figure of a block (or verdict evidence) with this code; None if there is none."""
    found = [f for f in block.figures if str(f.code) == code]
    assert len(found) <= 1, f"{code} appears {len(found)} times"
    return found[0] if found else None


def figures(block: Any, code: str) -> list[Any]:
    return [f for f in block.figures if str(f.code) == code]


def evidence(verdict: Any, code: str) -> Any:
    found = [f for f in verdict.chosen.evidence if str(f.code) == code]
    assert len(found) <= 1, f"{code} appears {len(found)} times"
    return found[0] if found else None


def block_of(verdict: Any, service: str, covers: str, fit: str | None = None) -> Any:
    found = [
        b
        for b in verdict.blocks
        if b.service == service and str(b.covers) == covers and (fit is None or str(b.fit) == fit)
    ]
    assert len(found) == 1, (service, covers, [(b.service, str(b.covers)) for b in verdict.blocks])
    return found[0]


def sum_pct(amounts: Sequence[int], bps: int) -> int:
    """The fee of each order rounded on its own, then added (the package's rule)."""
    return sum(pct(a, bps) for a in amounts)


def published(**cells: str) -> dict[str, str]:
    """Cells that turn an assumption term into a published one of the same source."""
    return {
        "status": "PUBLISHED",
        "source_title": SOURCE[0],
        "source_url": SOURCE[1],
        "effective_date": SOURCE[2],
        **cells,
    }


# --- the invented world: one merchant per situation -----------------------------------------

A6 = [100_000, 123_457, 250_000, 80_000, 999_999, 54_321]  # six amounts that do not round evenly
H5 = [100_000] * 5
PAYX50 = Rate("QR_GATEWAY", "PAYX", "QR_GATEWAY", percent=50)
PAYX51 = Rate("QR_GATEWAY", "PAYX", "QR_GATEWAY", percent=51)
PRICEY = Rate("VIETQR", "PRICEY", "VIETQR", percent=120)
PENNY = Rate("VIETQR", "PENNY", "VIETQR", percent=2)
ALPHA = Rate("VIETQR", "ALPHA", "VIETQR")
OMEGA = Rate("VIETQR", "OMEGA", "VIETQR")
JNT_SECOND_ROW = Rate("COD", "JNT", "COD", percent=200, fixed=5_000, sla=7, frm=date(2026, 11, 1))
COD_AMOUNTS = [100_000, 150_000, 123_457, 80_000]


def _cod_pool(
    w: World,
    ctx: Merchant,
    ghn_paid: int,
    ghn_unremitted: int,
    jnt_paid: int,
    channel: str = "WEB",
) -> None:
    """COD orders on a channel: the amounts are taken in turn from `COD_AMOUNTS` (cycled)."""
    n = 0

    def take(count: int) -> list[int]:
        nonlocal n
        out = [COD_AMOUNTS[(n + i) % len(COD_AMOUNTS)] for i in range(count)]
        n += count
        return out

    w.cod_paid(ctx, "GHN", channel, take(ghn_paid))
    w.cod_unremitted(ctx, "GHN", channel, take(ghn_unremitted))
    w.cod_paid(ctx, "JNT", channel, take(jnt_paid))


def cod_amounts(
    ghn_paid: int, ghn_unremitted: int, jnt_paid: int
) -> tuple[list[int], list[int], list[int]]:
    """The amounts `_cod_pool` gives each carrier's orders: (GHN paid, GHN unremitted, JNT paid)."""
    seq = [COD_AMOUNTS[i % len(COD_AMOUNTS)] for i in range(ghn_paid + ghn_unremitted + jnt_paid)]
    return (
        seq[:ghn_paid],
        seq[ghn_paid : ghn_paid + ghn_unremitted],
        seq[ghn_paid + ghn_unremitted :],
    )


def net_of_cod(amount: int) -> int:
    """What an unremitted COD order is owed: the payable less the fee (150 bps + 11,000)."""
    return amount - (pct(amount, 150) + 11_000)


def cod_fee(amount: int) -> int:
    return pct(amount, 150) + 11_000


@functools.cache
def reco_world() -> Dataset:
    """Every invented merchant of the recommendation tests in one package (`MCH-<code>`)."""
    w = World()
    qr = ["VIETQR", "VNPAY"]

    # Cheaper rail: VNPAY (88 bps) against VIETQR (0 bps), by the number of settled orders of each.
    for p_n, q_n in ((6, 6), (4, 6), (6, 4), (5, 5)):
        m = w.merchant(f"CV{p_n}{q_n}", "POS", qr)
        w.paid(m, "VNPAY", "POS", (A6 * 2)[:p_n])
        w.paid(m, "VIETQR", "POS", [100_000] * q_n)
    # The saving threshold: exactly 50 bps and 51 bps of the amount moved.
    for code, row in (("CS50", PAYX50), ("CS51", PAYX51)):
        m = w.merchant(code, "POS", ["VIETQR"], extra={"PAYX": row})
        w.paid(m, "PAYX", "POS", H5, rate_row=row)
        w.paid(m, "VIETQR", "POS", H5)
    # Fewer exceptions: two late VNPAY orders (an exception each); one late; the alternative with an
    # exception of its own on another channel; the alternative with too few settled orders.
    for code, late_p, q_n, q_late in (
        ("FW2", 2, 6, 0),
        ("FW1", 1, 6, 0),
        ("FWQ", 2, 6, 1),
        ("FWQ4", 2, 4, 0),
    ):
        m = w.merchant(code, "POS|WEB", qr)
        w.paid(m, "VNPAY", "POS", A6)
        w.late(m, "VNPAY", "POS", [90_000, 70_000][:late_p])
        w.paid(m, "VIETQR", "POS", [100_000] * q_n)
        if q_late:
            w.late(m, "VIETQR", "WEB", [60_000])
    # The fee change by one VND, up and down, and none: the provider with the exceptions has one
    # settled order of 5,000 on the channel (and five on another), the other has five.
    for code, p_rate, q_rate in (
        ("PENHI", RATES["VIETQR"], PENNY),
        ("PENLO", PENNY, RATES["VIETQR"]),
        ("PENEQ", RATES["VIETQR"], RATES["ALTPAY"]),
    ):
        m = w.merchant(code, "POS|WEB", [], extra={"P": p_rate, "Q": q_rate})
        w.paid(m, p_rate, "POS", [5_000])
        w.late(m, p_rate, "POS", [5_000, 5_000])
        w.paid(m, q_rate, "POS", H5)
        w.paid(m, p_rate, "WEB", H5)
    # FEWER where the alternative costs more (fee change positive, amounts not rounded evenly).
    m = w.merchant("FWH", "POS", qr, extra={"PRICEY": PRICEY})
    w.paid(m, "VNPAY", "POS", A6)
    w.late(m, "VNPAY", "POS", [90_000, 70_000])
    w.paid(m, "-", "POS", [100_000] * 6, rate_row=PRICEY)

    # Keep: sound; with an exception and a late payout; and the figures of the counts.
    m = w.merchant("SND", "POS", ["VIETQR"])
    w.paid(m, "VIETQR", "POS", [100_000] * 6)
    m = w.merchant("KEX", "POS", ["VIETQR"])
    w.paid(m, "VIETQR", "POS", [100_000] * 6)
    w.late(m, "VIETQR", "POS", [75_000])

    # Not enough data: 4 and 5 settled orders; 4 settled with exceptions; a channel with no orders.
    m = w.merchant("NE4", "POS", ["VIETQR"])
    w.paid(m, "VIETQR", "POS", [100_000] * 4)
    m = w.merchant("NE5", "POS", ["VIETQR"])
    w.paid(m, "VIETQR", "POS", [100_000] * 5)
    m = w.merchant("NE4L", "POS", ["VIETQR"])
    w.paid(m, "VIETQR", "POS", [100_000] * 4)
    w.late(m, "VIETQR", "POS", [50_000, 60_000])
    m = w.merchant("NE0", "POS|WEB", ["VIETQR"])
    w.paid(m, "VIETQR", "POS", [100_000] * 5)

    # Drop: a small channel with a fifth or more of its due orders not right.
    m = w.merchant("DRP", "POS|SHOPEE", ["VIETQR", "SHOPEE"])
    w.paid(m, "VIETQR", "POS", [1_000_000] * 10)
    w.paid(m, "SHOPEE", "SHOPEE", H5)
    w.late(m, "SHOPEE", "SHOPEE", [100_000] * 3)

    # Cash on delivery: pools of 4 and 5 orders due for payout, one carrier, no lateness.
    prepaid5 = [100_000] * 5
    for code, args in (("CD4", (2, 1, 1)), ("CD5", (2, 1, 2))):
        m = w.merchant(code, "WEB", ["VIETQR", "GHN", "JNT"])
        w.paid(m, "VIETQR", "WEB", prepaid5)
        _cod_pool(w, m, *args)
    m = w.merchant("CD1", "WEB", ["VIETQR", "GHN"])
    w.paid(m, "VIETQR", "WEB", prepaid5)
    _cod_pool(w, m, 4, 1, 0)
    m = w.merchant("CDL0", "WEB", ["VIETQR", "GHN"])
    w.paid(m, "VIETQR", "WEB", prepaid5)
    _cod_pool(w, m, 5, 0, 0)
    # The choice of the prepaid provider: record, term, code; and cost before record.
    m = w.merchant("CAR", "WEB", ["VIETQR", "ALTPAY", "GHN"])
    w.paid(m, "VIETQR", "WEB", prepaid5)
    w.late(m, "VIETQR", "WEB", [60_000])
    w.paid(m, "ALTPAY", "WEB", prepaid5)
    _cod_pool(w, m, 4, 1, 0)
    m = w.merchant("CAS", "WEB", ["VIETQR", "ALTPAY", "GHN"])
    w.paid(m, "VIETQR", "WEB", prepaid5)
    w.paid(m, "ALTPAY", "WEB", prepaid5)
    _cod_pool(w, m, 4, 1, 0)
    m = w.merchant("CAC", "WEB", ["VIETQR", "MOMO", "GHN"])
    w.paid(m, "VIETQR", "WEB", prepaid5)
    w.late(m, "VIETQR", "WEB", [60_000])
    w.paid(m, "MOMO", "WEB", prepaid5)
    _cod_pool(w, m, 4, 1, 0)
    m = w.merchant("CAK", "WEB", ["GHN"], extra={"ALPHA": ALPHA, "OMEGA": OMEGA})
    w.paid(m, "-", "WEB", prepaid5, rate_row=OMEGA)
    w.paid(m, "-", "WEB", prepaid5, rate_row=ALPHA)
    _cod_pool(w, m, 4, 1, 0)
    # COD move beside a cheaper rail that holds (VNPAY to VIETQR), and beside one that does not.
    m = w.merchant("CDQ", "WEB", ["VIETQR", "VNPAY", "GHN", "JNT"])
    w.paid(m, "VNPAY", "WEB", A6)
    w.paid(m, "VIETQR", "WEB", [100_000] * 6)  # small, so cash on delivery is 2,004 bps
    _cod_pool(w, m, 2, 1, 2)
    # A COD move whose carrier charges nothing: the fee change is 0.
    m = w.merchant("CDF", "WEB", ["VIETQR", "FREECOD"])
    w.paid(m, "VIETQR", "WEB", prepaid5)
    w.cod_paid(m, "FREECOD", "WEB", [100_000] * 4)
    w.cod_unremitted(m, "FREECOD", "WEB", [100_000])
    m = w.merchant("CDN", "WEB", ["VIETQR", "VNPAY", "MOMO", "GHN", "JNT"])
    w.paid(m, "VNPAY", "WEB", A6[:4])
    w.paid(m, "MOMO", "WEB", prepaid5)
    _cod_pool(w, m, 2, 1, 2)
    # A COD move to a card provider with a domestic and an international row.
    m = w.merchant("CDC", "WEB", ["CARD_DOM", "CARD_INT", "GHN", "JNT"])
    w.paid(m, "CARD_DOM", "WEB", prepaid5)
    _cod_pool(w, m, 2, 1, 2)
    # A carrier with two rows in force at the cut-off; both carriers with two rows.
    m = w.merchant("CDT", "WEB", ["VIETQR", "GHN", "JNT"], extra={"GHN2": GHN_SECOND_ROW})
    w.paid(m, "VIETQR", "WEB", prepaid5)
    _cod_pool(w, m, 2, 1, 2)
    m = w.merchant(
        "CDZ",
        "WEB",
        ["VIETQR", "ALTPAY", "GHN", "JNT"],
        extra={"GHN2": GHN_SECOND_ROW, "JNT2": JNT_SECOND_ROW},
    )
    w.paid(m, "VIETQR", "WEB", prepaid5)
    w.late(m, "VIETQR", "WEB", [60_000])
    w.paid(m, "ALTPAY", "WEB", prepaid5)
    _cod_pool(w, m, 2, 1, 2)
    # Add payment at checkout: no prepaid method; MoMo with no settled order on the channel; MoMo
    # with too few settled orders merchant-wide.
    # (five settled orders on the channel: GHN 4 paid, JNT 1 paid, and GHN 1 never remitted)
    m = w.merchant("AP1", "WEB", ["GHN", "JNT"])
    _cod_pool(w, m, 4, 1, 1)
    m = w.merchant("AP2", "POS|WEB", ["MOMO", "GHN", "JNT"])
    w.paid(m, "MOMO", "POS", [100_000] * 8)
    w.late(m, "MOMO", "WEB", [60_000])
    _cod_pool(w, m, 4, 1, 1)
    m = w.merchant("AP3", "WEB", ["MOMO", "GHN"])
    w.paid(m, "MOMO", "WEB", [100_000] * 3)
    _cod_pool(w, m, 4, 1, 0)
    # An alternative whose rows do not give a single row in force at the cut-off.
    m = w.merchant("AR0", "POS", ["VNPAY"], extra={"VQ_END": VIETQR_ENDED})
    w.paid(m, "VNPAY", "POS", A6)
    w.late(m, "VNPAY", "POS", [90_000, 70_000])
    w.paid(m, VIETQR_ENDED, "POS", H5 + [100_000])
    m = w.merchant("AR2", "POS", ["VIETQR"], extra={"PAYX": PAYX51, "VQ2": VIETQR_SECOND_ROW})
    w.paid(m, PAYX51, "POS", A6)
    w.late(m, PAYX51, "POS", [90_000, 70_000])
    w.paid(m, "VIETQR", "POS", [100_000] * 6)
    # A carrier with only undelivered-money orders (no payout); two part-paid orders; one.
    m = w.merchant("NP", "WEB", ["VIETQR", "JNT"])
    w.paid(m, "VIETQR", "WEB", prepaid5)
    w.cod_unremitted(m, "JNT", "WEB", [100_000, 100_000])
    m = w.merchant("RQ", "POS", ["VIETQR"])
    w.paid(m, "VIETQR", "POS", [100_000] * 6)
    w.partial(m, "VIETQR", "POS", 200_000, 140_000, 2)
    m = w.merchant("RQ1", "POS", ["VIETQR"])
    w.paid(m, "VIETQR", "POS", [100_000] * 6)
    w.partial(m, "VIETQR", "POS", 200_000, 140_000, 1)
    # A discount, a platform subsidy and shipping paid by the customer in the gross sales.
    m = w.merchant("GRS", "POS|WEB", ["VIETQR"])
    w.paid(
        m,
        "VIETQR",
        "POS",
        [Amounts(100_000, disc_m=10_000, disc_p=5_000, ship_c=7_000), Amounts(50_000)] * 3,
    )
    w.paid(m, "VIETQR", "WEB", [Amounts(200_000, ship_c=3_000)] * 5)

    # The VPBank blocks.
    m = w.merchant("BQ", "POS", ["VIETQR"])
    w.paid(m, "VIETQR", "POS", A6)
    m = w.merchant("BG", "POS", qr)
    w.paid(m, "VNPAY", "POS", A6)
    m = w.merchant(
        "BGX", "POS", ["VIETQR"], extra={"VNPAY": dataclasses.replace(RATES["VNPAY"], percent=176)}
    )
    w.paid(m, "-", "POS", A6, rate_row=dataclasses.replace(RATES["VNPAY"], percent=176))
    m = w.merchant("BLV", "POS", qr)
    w.paid(m, "VNPAY", "POS", A6[:4])
    m = w.merchant("BW", "WEB", ["MOMO"])
    w.paid(m, "MOMO", "WEB", A6)
    # Exactly one unpriced order: five international card orders and one domestic card order
    # (the tests clear the domestic row's fee terms).
    m = w.merchant("BU1", "POS", ["CARD_DOM", "CARD_INT"])
    w.paid(m, "CARD_INT", "POS", A6[:5])
    w.paid(m, "CARD_DOM", "POS", A6[5:], first_day=20)
    # A QR gateway that pays out the same business day, alone and beside a 0 bps VietQR that does.
    same_day = dataclasses.replace(RATES["VNPAY"], sla=0)
    m = w.merchant("BZ0", "POS", ["VIETQR"], extra={"VNPAY": same_day})
    w.paid(m, "VNPAY", "POS", A6)
    m = w.merchant(
        "BZO",
        "POS",
        ["VNPAY"],
        extra={"VIETQR": dataclasses.replace(RATES["VIETQR"], sla=0)},
    )
    w.paid(m, "VNPAY", "POS", A6)
    w.paid(m, "VIETQR", "POS", A6)
    # A cost above 0 that rounds to 0 bps: 880 on 20,100,000 (one 88 bps order of 100,000 beside
    # five orders of 4,000,000 on a gateway that charges nothing).
    free_gateway = dataclasses.replace(RATES["VNPAY"], provider="FREEQR", rail="FREEQR", percent=0)
    m = w.merchant("BTINY", "POS", ["VNPAY"], extra={"FREEQR": free_gateway})
    w.paid(m, "VNPAY", "POS", [100_000])
    w.paid(m, "-", "POS", [4_000_000] * 5, rate_row=free_gateway)
    m = w.merchant("BE", "POS", ["MOMO"])
    w.paid(m, "MOMO", "POS", A6)
    m = w.merchant("BI", "POS", ["CARD_DOM", "CARD_INT"])
    w.paid(m, "CARD_INT", "POS", A6)
    for code, amount, month, first in (
        ("BC60", 10_000_000, 9, 8),
        ("BC59", 9_999_999, 9, 8),
        ("BC02", 100_000, 9, 2),
        ("BCOC", 10_000_000, 10, 1),
    ):
        m = w.merchant(code, "POS", ["CARD_DOM", "CARD_INT"])
        w.paid(m, "CARD_DOM", "POS", [amount] * 6, month=month, first_day=first)
    m = w.merchant("BAS", "POS", ["CARD_DOM", "CARD_INT"])
    w.paid(m, "CARD_DOM", "POS", A6, pay_fee=12_345)
    m = w.merchant("BO", "WEB", ["CARD_DOM", "CARD_INT", "GHN"])
    w.paid(m, "CARD_DOM", "WEB", prepaid5)
    _cod_pool(w, m, 4, 1, 0)
    for code, ghn, jnt in (("BL5", 3, 2), ("BL4", 3, 1)):
        m = w.merchant(code, "WEB", ["GHN", "JNT"])
        _cod_pool(w, m, ghn, 0, jnt)
    m = w.merchant("BX", "POS|SHOPEE", ["VIETQR", "SHOPEE"])
    w.paid(m, "VIETQR", "POS", H5)
    w.paid(m, "SHOPEE", "SHOPEE", A6)
    # A second merchant of the same package for the isolation test.
    m = w.merchant("OTH", "POS", ["VIETQR"])
    w.paid(m, "VIETQR", "POS", H5)
    return w.dataset()


@functools.cache
def case(code: str) -> Case:
    return Case(reco_world(), code)
