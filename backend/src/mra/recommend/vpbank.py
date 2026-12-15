"""VPBank published merchant-acceptance terms loader and honest re-pricing.

Matches docs/proposal/architecture.md section 7.2 & 7.3.
Strictly isolated from sandbox contracts: imports nothing from mra.core.loader or mra.core.forecast.
Refuses any 'published' row lacking source_title, source_url, effective_date, or retrieved_on.
Keeps published fee ranges as (min, max) — never averages them.
"""

from __future__ import annotations

import csv
from dataclasses import dataclass, replace
from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path
from typing import Literal

TermStatus = Literal["published", "assumption"]

DEFAULT_TERMS_PATH = Path(__file__).resolve().parent.parent / "reference" / "vpbank_terms.csv"


class VPBankTermsError(ValueError):
    """Raised when vpbank_terms.csv violates provenance or schema rules."""


@dataclass(frozen=True, slots=True)
class VPBankTerm:
    """One row from vpbank_terms.csv."""

    term_id: str
    service: str
    term_type: str
    applies_to: str
    value_min: int | None
    value_max: int | None
    unit: str
    waived_at_monthly_turnover_vnd: int | None
    status: TermStatus
    source_title: str
    source_url: str
    effective_date: date | None
    retrieved_on: date | None
    note: str


@dataclass(frozen=True, slots=True)
class VPBankTermsTable:
    """Validated collection of VPBank published terms and explicit assumptions."""

    terms: tuple[VPBankTerm, ...]
    by_id: dict[str, VPBankTerm]

    def get(self, term_id: str) -> VPBankTerm:
        return self.by_id[term_id]

    @property
    def published_terms(self) -> tuple[VPBankTerm, ...]:
        return tuple(t for t in self.terms if t.status == "published")

    @property
    def assumption_terms(self) -> tuple[VPBankTerm, ...]:
        return tuple(t for t in self.terms if t.status == "assumption")


@dataclass(frozen=True, slots=True)
class RepricedQuote:
    """Re-priced cost of one merchant rail under VPBank's closest published service."""

    service: str
    rail_label: str
    published_term_ids: tuple[str, ...]
    assumption_term_ids: tuple[str, ...]
    total_fee_min_vnd: int
    total_fee_max_vnd: int
    effective_bps_min: float
    effective_bps_max: float
    monthly_fee_min_vnd: int
    monthly_fee_max_vnd: int
    monthly_fee_waived: bool
    waiver_threshold_vnd: int | None
    settlement_time_status: Literal["published", "assumption_unknown"]
    notes: tuple[str, ...]


def _parse_optional_int(raw: str, field_name: str, term_id: str) -> int | None:
    text = raw.strip()
    if not text:
        return None
    try:
        return int(text)
    except ValueError as exc:
        raise VPBankTermsError(f"{term_id}: {field_name} must be an integer, got {raw!r}") from exc


def _parse_optional_date(raw: str, field_name: str, term_id: str) -> date | None:
    text = raw.strip()
    if not text:
        return None
    try:
        return date.fromisoformat(text)
    except ValueError as exc:
        raise VPBankTermsError(f"{term_id}: {field_name} must be ISO date, got {raw!r}") from exc


def _pct_half_up(amount_vnd: int, bps: int) -> int:
    return int(
        (Decimal(amount_vnd) * Decimal(bps) / Decimal(10_000)).quantize(
            Decimal("1"), rounding=ROUND_HALF_UP
        )
    )


def load_vpbank_terms(path: Path | None = None) -> VPBankTermsTable:
    """Load and strictly validate vpbank_terms.csv."""
    csv_path = path if path is not None else DEFAULT_TERMS_PATH
    if not csv_path.exists():
        raise VPBankTermsError(f"VPBank terms file not found: {csv_path}")

    terms: list[VPBankTerm] = []
    by_id: dict[str, VPBankTerm] = {}

    with csv_path.open("r", encoding="utf-8-sig", newline="") as fh:
        reader = csv.DictReader(fh)
        required_cols = {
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
        }
        if reader.fieldnames is None or not required_cols.issubset(set(reader.fieldnames)):
            raise VPBankTermsError(
                f"vpbank_terms.csv missing required columns: {sorted(required_cols)}"
            )

        for row in reader:
            tid = (row.get("term_id") or "").strip()
            if not tid:
                raise VPBankTermsError("Row missing term_id.")
            if tid in by_id:
                raise VPBankTermsError(f"Duplicate term_id: {tid}")

            status_raw = (row.get("status") or "").strip().lower()
            if status_raw not in ("published", "assumption"):
                raise VPBankTermsError(
                    f"{tid}: status must be 'published' or 'assumption', got {status_raw!r}"
                )
            status: TermStatus = "published" if status_raw == "published" else "assumption"

            val_min = _parse_optional_int(row.get("value_min") or "", "value_min", tid)
            val_max = _parse_optional_int(row.get("value_max") or "", "value_max", tid)
            waiver = _parse_optional_int(
                row.get("waived_at_monthly_turnover_vnd") or "",
                "waived_at_monthly_turnover_vnd",
                tid,
            )
            eff_date = _parse_optional_date(row.get("effective_date") or "", "effective_date", tid)
            ret_date = _parse_optional_date(row.get("retrieved_on") or "", "retrieved_on", tid)
            source_title = (row.get("source_title") or "").strip()
            source_url = (row.get("source_url") or "").strip()
            unit = (row.get("unit") or "").strip()

            if val_min is not None and val_max is not None and val_min > val_max:
                raise VPBankTermsError(f"{tid}: value_min ({val_min}) > value_max ({val_max})")

            # Strict provenance rule (architecture.md 7.3)
            if status == "published":
                if not source_title or not source_url:
                    raise VPBankTermsError(
                        f"{tid}: published row must carry non-empty source_title and source_url."
                    )
                if eff_date is None or ret_date is None:
                    raise VPBankTermsError(
                        f"{tid}: published row must carry effective_date and retrieved_on."
                    )
                if unit in ("basis points", "VND") and (val_min is None or val_max is None):
                    raise VPBankTermsError(
                        f"{tid}: published numeric row must have value_min and value_max."
                    )

            term = VPBankTerm(
                term_id=tid,
                service=(row.get("service") or "").strip(),
                term_type=(row.get("term_type") or "").strip(),
                applies_to=(row.get("applies_to") or "").strip(),
                value_min=val_min,
                value_max=val_max,
                unit=unit,
                waived_at_monthly_turnover_vnd=waiver,
                status=status,
                source_title=source_title,
                source_url=source_url,
                effective_date=eff_date,
                retrieved_on=ret_date,
                note=(row.get("note") or "").strip(),
            )
            terms.append(term)
            by_id[tid] = term

    if not terms:
        raise VPBankTermsError("vpbank_terms.csv contains no rows.")
    return VPBankTermsTable(terms=tuple(terms), by_id=by_id)


def reprice_rail(
    table: VPBankTermsTable,
    *,
    channel_code: str,
    method_code: str,
    order_count: int,
    turnover_vnd: int,
    months_observed: float,
    card_rail: Literal["domestic", "international_vn", "international_abroad", "unknown"] = (
        "domestic"
    ),
) -> RepricedQuote | None:
    """Re-price a merchant's observed volume on one rail using VPBank published terms.

    Returns None when no comparable VPBank acceptance service exists (e.g. CASH or MARKETPLACE).
    Published ranges are preserved as (min, max) — never averaged.
    """
    if order_count <= 0 or turnover_vnd <= 0:
        return None
    months = max(months_observed, 1.0)
    monthly_turnover = turnover_vnd / months
    ch = channel_code.upper()
    meth = method_code.upper()

    # Marketplace escrow and physical cash have no comparable VPBank acceptance service
    if meth == "CASH" or ch in ("SHOPEE", "LAZADA", "TIKTOK", "TIKI", "MARKETPLACE"):
        return None

    # Card type / place of issue is not in the data (architecture 7.3, "Status propagates"):
    # quote the whole published span, domestic debit (low) to issued abroad (high). Never a
    # midpoint, and the low end is an assumption about the card mix, so it cannot rank VPBank.
    if meth == "CARD" and card_rail == "unknown":
        common = {
            "channel_code": channel_code,
            "method_code": method_code,
            "order_count": order_count,
            "turnover_vnd": turnover_vnd,
            "months_observed": months_observed,
        }
        low = reprice_rail(table, card_rail="domestic", **common)  # type: ignore[arg-type]
        high = reprice_rail(table, card_rail="international_abroad", **common)  # type: ignore[arg-type]
        if low is None or high is None:
            return None
        return replace(
            low,
            rail_label=f"{ch}/{meth} (card type unknown) -> {low.service}",
            published_term_ids=tuple(
                dict.fromkeys(low.published_term_ids + high.published_term_ids)
            ),
            assumption_term_ids=tuple(
                dict.fromkeys((*low.assumption_term_ids, "CARD_TYPE_UNKNOWN"))
            ),
            total_fee_max_vnd=high.total_fee_max_vnd,
            effective_bps_max=high.effective_bps_max,
            monthly_fee_max_vnd=high.monthly_fee_max_vnd,
            monthly_fee_waived=low.monthly_fee_waived and high.monthly_fee_waived,
            notes=(
                *low.notes,
                "Card type and place of issue are not in the data: range runs from domestic "
                "debit (low) to issued abroad (high); not averaged.",
            ),
        )

    # QR / Bank Transfer / COD (QR-at-delivery alternative) -> MerchantQR (T01: 30 bps)
    if meth in ("QR", "VIETQR", "TRANSFER", "COD"):
        t01 = table.get("T01")
        assert t01.value_min is not None and t01.value_max is not None
        fee_min = _pct_half_up(turnover_vnd, t01.value_min)
        fee_max = _pct_half_up(turnover_vnd, t01.value_max)
        assumptions: list[str] = ["T18"]
        notes: list[str] = [
            "MerchantQR VietQR Pay published fee (30 bps, excludes VAT; outside temporary "
            "promotions)."
        ]
        if meth == "COD":
            assumptions.extend(["T19", "T20"])
            notes.append(
                "Applies only if dynamic QR-at-delivery carries an order reference back in "
                "statements (T20, assumption)."
            )
        elif meth == "TRANSFER":
            assumptions.extend(["T19", "T20"])
            notes.append(
                "Dynamic QR per order can reduce unmatched bank transfers only if order references "
                "return in statements (T19/T20, assumption)."
            )
        return RepricedQuote(
            service="MerchantQR",
            rail_label=f"{ch}/{meth} -> MerchantQR (VietQR Pay)",
            published_term_ids=("T01",),
            assumption_term_ids=tuple(assumptions),
            total_fee_min_vnd=fee_min,
            total_fee_max_vnd=fee_max,
            effective_bps_min=round(fee_min * 10_000 / turnover_vnd, 2),
            effective_bps_max=round(fee_max * 10_000 / turnover_vnd, 2),
            monthly_fee_min_vnd=0,
            monthly_fee_max_vnd=0,
            monthly_fee_waived=True,
            waiver_threshold_vnd=None,
            settlement_time_status="assumption_unknown",
            notes=tuple(notes),
        )

    # Card at the counter (POS) -> POS and softPOS (T05/T06/T07 + T10 softPOS or T08/T09 POS)
    if meth == "CARD" and ch in ("POS", "STORE", "COUNTER", "OFFLINE"):
        pct_tid = (
            "T05"
            if card_rail == "domestic"
            else ("T06" if card_rail == "international_vn" else "T07")
        )
        pct_term = table.get(pct_tid)
        soft_term = table.get("T10")
        pos_term = table.get("T08")
        assert pct_term.value_min is not None and pct_term.value_max is not None
        assert soft_term.value_min is not None and pos_term.value_max is not None

        waived_soft = (
            soft_term.waived_at_monthly_turnover_vnd is not None
            and monthly_turnover >= soft_term.waived_at_monthly_turnover_vnd
        )
        waived_pos = (
            pos_term.waived_at_monthly_turnover_vnd is not None
            and monthly_turnover >= pos_term.waived_at_monthly_turnover_vnd
        )
        monthly_min = 0 if waived_soft else soft_term.value_min
        monthly_max = 0 if waived_pos else pos_term.value_max
        period_monthly_min = int(round(monthly_min * months))
        period_monthly_max = int(round(monthly_max * months))

        fee_min = _pct_half_up(turnover_vnd, pct_term.value_min) + period_monthly_min
        fee_max = _pct_half_up(turnover_vnd, pct_term.value_max) + period_monthly_max
        return RepricedQuote(
            service="POS and softPOS",
            rail_label=f"{ch}/{meth} ({card_rail}) -> VPBank POS/softPOS",
            published_term_ids=(pct_tid, "T10", "T08"),
            assumption_term_ids=("T18", "T19"),
            total_fee_min_vnd=fee_min,
            total_fee_max_vnd=fee_max,
            effective_bps_min=round(fee_min * 10_000 / turnover_vnd, 2),
            effective_bps_max=round(fee_max * 10_000 / turnover_vnd, 2),
            monthly_fee_min_vnd=monthly_min,
            monthly_fee_max_vnd=monthly_max,
            monthly_fee_waived=waived_soft and waived_pos,
            waiver_threshold_vnd=pos_term.waived_at_monthly_turnover_vnd,
            settlement_time_status="assumption_unknown",
            notes=(
                "Excludes VAT. Lower bound uses softPOS (T10); upper bound uses 3G POS rental "
                "(T08).",
                "Monthly fee waiver checked against observed monthly turnover on this rail.",
            ),
        )

    # Card on website (WEB / ECOM) -> EcomPay (T11+T12+T13 domestic; T14/T15+T16+T17 international)
    if meth == "CARD":
        if card_rail == "domestic":
            t_pct = table.get("T11")
            t_txn = table.get("T12")
            t_mo = table.get("T13")
            tids = ("T11", "T12", "T13")
        else:
            t_pct = table.get("T14" if card_rail == "international_vn" else "T15")
            t_txn = table.get("T16")
            t_mo = table.get("T17")
            tids = (t_pct.term_id, "T16", "T17")

        assert t_pct.value_min is not None and t_pct.value_max is not None
        assert t_txn.value_min is not None and t_txn.value_max is not None
        assert t_mo.value_min is not None and t_mo.value_max is not None

        period_mo_min = int(round(t_mo.value_min * months))
        period_mo_max = int(round(t_mo.value_max * months))
        fee_min = (
            _pct_half_up(turnover_vnd, t_pct.value_min)
            + t_txn.value_min * order_count
            + period_mo_min
        )
        fee_max = (
            _pct_half_up(turnover_vnd, t_pct.value_max)
            + t_txn.value_max * order_count
            + period_mo_max
        )
        return RepricedQuote(
            service="EcomPay",
            rail_label=f"{ch}/{meth} ({card_rail}) -> VPBank EcomPay",
            published_term_ids=tids,
            assumption_term_ids=("T18", "T19"),
            total_fee_min_vnd=fee_min,
            total_fee_max_vnd=fee_max,
            effective_bps_min=round(fee_min * 10_000 / turnover_vnd, 2),
            effective_bps_max=round(fee_max * 10_000 / turnover_vnd, 2),
            monthly_fee_min_vnd=t_mo.value_min,
            monthly_fee_max_vnd=t_mo.value_max,
            monthly_fee_waived=(t_mo.value_max == 0),
            waiver_threshold_vnd=t_mo.waived_at_monthly_turnover_vnd,
            settlement_time_status="assumption_unknown",
            notes=(
                "Excludes VAT. Includes published percentage fee, per-transaction gateway fee, "
                "and monthly fee.",
                "Settlement time is not published by VPBank (T18, assumption).",
            ),
        )

    return None
