"""Per-merchant channel/rail comparison and honest VPBank recommendation (AI-07).

Matches docs/proposal/architecture.md section 7.1–7.4.
Honesty rule:
- Never reuses sandbox contract fees for VPBank.
- Assumptions (T18, T19, T20) NEVER move VPBank up the ranking.
- Where VPBank's published fee exceeds the merchant's current fee, VPBank is NOT ranked first.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from statistics import median
from typing import Literal

from mra.core.calendar import local_time
from mra.core.match import match_scope
from mra.core.pipeline import MerchantRun
from mra.core.records import OrderId, SettlementId
from mra.core.scope import MerchantScope
from mra.recommend.vpbank import RepricedQuote, VPBankTermsTable, load_vpbank_terms, reprice_rail

RecommendationVerdict = Literal["KEEP", "CHANGE_PROVIDER", "ADD", "DROP", "NOT_ENOUGH_DATA"]

MIN_ORDERS_FOR_VERDICT = 5
PROVIDER_ATTRIBUTABLE_CAUSES: frozenset[str] = frozenset(
    {
        "COD_NOT_REMITTED",
        "SETTLEMENT_LATE",
        "FEE_OVERCHARGE",
        "PROVIDER_HOLD",
        "DUPLICATE_CAPTURE",
        "PLATFORM_SUBSIDY_MISSING",
        "CHARGEBACK",
    }
)


@dataclass(frozen=True, slots=True)
class RailMetrics:
    """Observed merchant performance on one (channel_code, method_code, provider_code) rail."""

    channel_code: str
    method_code: str
    provider_code: str
    order_count: int
    turnover_vnd: int
    total_payment_fee_vnd: int
    total_deduction_vnd: int
    effective_fee_bps: float
    total_deduction_bps: float
    settled_order_count: int
    on_time_rate: float | None
    median_settlement_days: float | None
    provider_exception_count: int
    provider_exposure_vnd: int
    counterparty_risk_flag: bool
    reconciliation_burden: float | None  # orders per distinct payout


@dataclass(frozen=True, slots=True)
class ChannelRecommendation:
    """Honest recommendation for one merchant rail, with optional VPBank comparison."""

    rail: RailMetrics
    verdict: RecommendationVerdict
    vpbank_quote: RepricedQuote | None
    vpbank_ranked_first: bool
    break_even_bps: float | None
    break_even_settlement_days: float | None
    rationale_en: str
    rationale_vi: str


@dataclass(frozen=True, slots=True)
class MerchantChannelReport:
    """Full channel comparison report for one merchant."""

    merchant_id: str
    merchant_name: str
    months_observed: float
    recommendations: tuple[ChannelRecommendation, ...]


def _months_observed(scope: MerchantScope) -> float:
    if not scope.orders:
        return 1.0
    dates = [local_time(o.order_time).date() for o in scope.orders.values()]
    span_days = (max(dates) - min(dates)).days + 1
    return max(span_days / 30.0, 1.0)


def _evaluate_verdict(
    rail: RailMetrics,
    quote: RepricedQuote | None,
) -> tuple[RecommendationVerdict, bool, float | None, float | None, str, str]:
    """Apply honest ranking rules (architecture.md 7.2 & 7.4)."""
    if rail.order_count < MIN_ORDERS_FOR_VERDICT:
        return (
            "NOT_ENOUGH_DATA",
            False,
            None,
            None,
            f"Only {rail.order_count} orders observed on {rail.channel_code}/{rail.method_code}; "
            "insufficient sample for a provider switch.",
            f"Chỉ có {rail.order_count} đơn trên kênh {rail.channel_code}/{rail.method_code}; "
            "chưa đủ dữ liệu để khuyến nghị đổi nhà cung cấp.",
        )

    break_even_bps = round(rail.effective_fee_bps, 2) if quote is not None else None
    break_even_days = rail.median_settlement_days if quote is not None else None

    # No comparable VPBank acceptance service
    if quote is None:
        if rail.provider_exception_count > 0 and rail.provider_exposure_vnd > 0:
            return (
                "KEEP",
                False,
                None,
                None,
                "No direct VPBank acceptance substitute for this rail; keep channel and enforce "
                "provider SLA/reconciliation controls.",
                "Chưa có dịch vụ chấp nhận thanh toán VPBank thay thế trực tiếp cho kênh này; giữ "
                "kênh và siết chặt đối soát nhà cung cấp.",
            )
        return (
            "KEEP",
            False,
            None,
            None,
            "Stable rail with no direct VPBank acceptance substitute; keep current setup.",
            "Kênh hoạt động ổn định và không có dịch vụ VPBank thay thế trực tiếp; tiếp tục duy "
            "trì.",
        )

    # Published fee comparison ONLY (assumptions never move VPBank up!)
    vpbank_strictly_cheaper = quote.effective_bps_max < rail.effective_fee_bps
    vpbank_potentially_cheaper = quote.effective_bps_min < rail.effective_fee_bps

    # Counterparty risk on COD carriers: suggest ADDing MerchantQR at delivery as risk mitigation
    # while explicitly stating T18/T20 are unverified assumptions.
    if rail.counterparty_risk_flag and rail.method_code == "COD":
        return (
            "ADD",
            False,
            break_even_bps,
            break_even_days,
            (
                f"Carrier COD has {rail.provider_exception_count} overdue remittance exception(s) "
                f"({rail.provider_exposure_vnd:,} VND exposure). Consider ADDing VPBank MerchantQR "
                f"({quote.effective_bps_min:.0f} bps published) alongside COD to cut carrier "
                "counterparty risk; "
                f"break-even fee < {break_even_bps:.1f} bps; VPBank settlement time (T18) and "
                "QR-at-delivery reference return (T20) are unverified assumptions."
            ),
            (
                f"Kênh COD có {rail.provider_exception_count} đơn quá hạn đối soát "
                f"(rủi ro {rail.provider_exposure_vnd:,} VND). Có thể BỔ SUNG VPBank MerchantQR "
                f"(phí công bố {quote.effective_bps_min:.0f} bps) song song với COD để giảm rủi ro "
                "đối tác vận chuyển; "
                f"ngưỡng hòa vốn phí < {break_even_bps:.1f} bps; thời gian tiền về (T18) và trả mã "
                "đơn qua QR (T20) đang là giả định chưa được VPBank công bố."
            ),
        )

    # Published fee is strictly cheaper AND current rail has material cost or provider issues
    if vpbank_strictly_cheaper:
        return (
            "CHANGE_PROVIDER",
            True,
            break_even_bps,
            break_even_days,
            (
                f"VPBank {quote.service} published cost "
                f"({quote.effective_bps_min:.1f}–{quote.effective_bps_max:.1f} bps) "
                f"is strictly below current effective cost ({rail.effective_fee_bps:.1f} bps). "
                "Verify VPBank settlement SLA <= "
                f"{break_even_days if break_even_days is not None else 'current'} days (T18, "
                "assumption) before switching."
            ),
            (
                f"Chi phí công bố của VPBank {quote.service} "
                f"({quote.effective_bps_min:.1f}–{quote.effective_bps_max:.1f} bps) "
                f"thấp hơn rõ rệt mức hiện tại ({rail.effective_fee_bps:.1f} bps). "
                "Cần xác nhận thời gian tiền về của VPBank <= "
                f"{break_even_days if break_even_days is not None else 'hiện tại'} ngày (T18, giả "
                "định) trước khi chuyển đổi."
            ),
        )

    # Published fee range overlaps current cost
    if vpbank_potentially_cheaper:
        return (
            "KEEP",
            False,
            break_even_bps,
            break_even_days,
            (
                f"VPBank {quote.service} published range "
                f"({quote.effective_bps_min:.1f}–{quote.effective_bps_max:.1f} bps) "
                f"overlaps current cost ({rail.effective_fee_bps:.1f} bps). Keep current provider "
                f"unless negotiated VPBank rate is < {break_even_bps:.1f} bps."
            ),
            (
                f"Khung phí công bố của VPBank {quote.service} "
                f"({quote.effective_bps_min:.1f}–{quote.effective_bps_max:.1f} bps) "
                f"giao với mức hiện tại ({rail.effective_fee_bps:.1f} bps). Giữ nhà cung cấp hiện "
                f"tại trừ khi đàm phán được mức phí VPBank < {break_even_bps:.1f} bps."
            ),
        )

    # VPBank published fee is HIGHER than current cost -> NEVER rank VPBank first!
    return (
        "KEEP",
        False,
        break_even_bps,
        break_even_days,
        (
            f"Current provider ({rail.effective_fee_bps:.1f} bps) is cheaper than VPBank "
            f"{quote.service} "
            f"published fee ({quote.effective_bps_min:.1f}–{quote.effective_bps_max:.1f} bps). "
            "Keep current provider; VPBank is competitive only if negotiated below "
            f"{break_even_bps:.1f} bps (or during fee-waiver promotions)."
        ),
        (
            f"Nhà cung cấp hiện tại ({rail.effective_fee_bps:.1f} bps) rẻ hơn biểu phí công bố của "
            f"VPBank {quote.service} "
            f"({quote.effective_bps_min:.1f}–{quote.effective_bps_max:.1f} bps). "
            "Giữ nhà cung cấp hiện tại; VPBank chỉ cạnh tranh nếu đàm phán dưới "
            f"{break_even_bps:.1f} bps (hoặc có chương trình miễn phí)."
        ),
    )


def analyze_merchant_channels(
    scope: MerchantScope,
    merchant_run: MerchantRun,
    terms_table: VPBankTermsTable | None = None,
) -> MerchantChannelReport:
    """Compute per-rail metrics and honest VPBank recommendations for one merchant."""
    table = terms_table if terms_table is not None else load_vpbank_terms()
    links = match_scope(scope)
    months = _months_observed(scope)

    groups: dict[tuple[str, str, str], list[OrderId]] = defaultdict(list)
    for oid, order in sorted(scope.orders.items()):
        pays = links.payments_by_order.get(oid, ())
        if pays:
            primary_pay = pays[0]
            method = primary_pay.method_code
            provider = primary_pay.provider_code
        else:
            method = "UNKNOWN"
            provider = "NONE"
        groups[(order.channel_code, method, provider)].append(oid)

    recs: list[ChannelRecommendation] = []
    for (ch, meth, prov), oids in sorted(groups.items()):
        turnover = 0
        pay_fees = 0
        total_ded = 0
        settled_cnt = 0
        on_time_cnt = 0
        settle_days: list[float] = []
        exc_cnt = 0
        exc_exp = 0
        cod_risk = False
        payout_ids: set[SettlementId] = set()

        for oid in oids:
            order = scope.orders[oid]
            turnover += order.customer_payable_vnd
            pays = links.payments_by_order.get(oid, ())
            order_lines = [sl for p in pays for sl in links.lines_by_payment.get(p.payment_id, ())]
            for sl in order_lines:
                payout_ids.add(sl.settlement_id)
                if sl.line_type == "payment_fee":
                    pay_fees += -sl.amount_vnd
                if sl.amount_vnd < 0:
                    total_ded += -sl.amount_vnd

            assessment = merchant_run.assessments.get(oid)
            if assessment is not None and assessment.primary is not None:
                code = str(assessment.primary)
                if code in PROVIDER_ATTRIBUTABLE_CAUSES:
                    exc_cnt += 1
                    exc_exp += abs(assessment.exposure_vnd or 0)
                if code == "COD_NOT_REMITTED":
                    cod_risk = True

            # Settlement timing from first payout line
            if order_lines:
                settled_cnt += 1
                s_dates = [
                    scope.settlements[sl.settlement_id].settlement_date
                    for sl in order_lines
                    if sl.settlement_id in scope.settlements
                ]
                if s_dates:
                    first_settle = min(s_dates)
                    order_day = local_time(order.order_time).date()
                    settle_days.append(float(max((first_settle - order_day).days, 0)))
                    if assessment is None or (
                        assessment.primary is None
                        or str(assessment.primary) not in ("SETTLEMENT_LATE", "COD_NOT_REMITTED")
                    ):
                        on_time_cnt += 1

        eff_fee_bps = round(pay_fees * 10_000 / turnover, 2) if turnover > 0 else 0.0
        tot_ded_bps = round(total_ded * 10_000 / turnover, 2) if turnover > 0 else 0.0
        on_time_rate = round(on_time_cnt / settled_cnt, 4) if settled_cnt > 0 else None
        med_days = round(median(settle_days), 1) if settle_days else None
        burden = round(len(oids) / len(payout_ids), 2) if payout_ids else None

        rail = RailMetrics(
            channel_code=ch,
            method_code=meth,
            provider_code=prov,
            order_count=len(oids),
            turnover_vnd=turnover,
            total_payment_fee_vnd=pay_fees,
            total_deduction_vnd=total_ded,
            effective_fee_bps=eff_fee_bps,
            total_deduction_bps=tot_ded_bps,
            settled_order_count=settled_cnt,
            on_time_rate=on_time_rate,
            median_settlement_days=med_days,
            provider_exception_count=exc_cnt,
            provider_exposure_vnd=exc_exp,
            counterparty_risk_flag=cod_risk,
            reconciliation_burden=burden,
        )
        quote = reprice_rail(
            table,
            channel_code=ch,
            method_code=meth,
            order_count=len(oids),
            turnover_vnd=turnover,
            months_observed=months,
            card_rail="unknown",
        )
        verdict, vp_first, be_bps, be_days, rat_en, rat_vi = _evaluate_verdict(rail, quote)
        recs.append(
            ChannelRecommendation(
                rail=rail,
                verdict=verdict,
                vpbank_quote=quote,
                vpbank_ranked_first=vp_first,
                break_even_bps=be_bps,
                break_even_settlement_days=be_days,
                rationale_en=rat_en,
                rationale_vi=rat_vi,
            )
        )

    return MerchantChannelReport(
        merchant_id=scope.merchant.merchant_id,
        merchant_name=scope.merchant.trade_name,
        months_observed=round(months, 2),
        recommendations=tuple(recs),
    )


def render_channel_comparison_markdown(reports: tuple[MerchantChannelReport, ...]) -> str:
    """Render deterministic Markdown comparison report for docs/generated/channel-comparison.md."""
    lines: list[str] = [
        "# Channel Comparison & Honest VPBank Alternative Analysis",
        "",
        "> Generated deterministically from observed merchant records and VPBank published fee "
        "schedule (`vpbank_terms.csv`).",
        "> **Honesty rule:** Sandbox fees are never reused for VPBank; unverified assumptions "
        "(`T18` settlement time, `T19` reconciliation files, `T20` QR-at-delivery reference "
        "return) never move VPBank up the ranking.",
        "",
    ]
    for rep in reports:
        lines.extend(
            [
                f"## {rep.merchant_id} — {rep.merchant_name}",
                f"- Observed period: **{rep.months_observed:.2f} months**",
                "",
                "| Channel / Method / Provider | Orders | Turnover (VND) | Current Fee (bps) | "
                "Median Days | Provider Exceptions | Exposure (VND) | VPBank Service & Published "
                "Fee (bps) | Verdict | VPBank Ranked #1? |",
                "|---|---:|---:|---:|---:|---:|---:|---|---|---|",
            ]
        )
        for rec in rep.recommendations:
            r = rec.rail
            med = "-" if r.median_settlement_days is None else f"{r.median_settlement_days:.1f}"
            if rec.vpbank_quote is None:
                vp_cell = "No direct substitute"
            else:
                q = rec.vpbank_quote
                if q.effective_bps_min == q.effective_bps_max:
                    vp_cell = f"{q.service} ({q.effective_bps_min:.1f} bps)"
                else:
                    vp_cell = (
                        f"{q.service} ({q.effective_bps_min:.1f}–{q.effective_bps_max:.1f} bps)"
                    )
            lines.append(
                f"| `{r.channel_code}` / `{r.method_code}` / `{r.provider_code}` "
                f"| {r.order_count} | {r.turnover_vnd:,} | {r.effective_fee_bps:.1f} | {med} "
                f"| {r.provider_exception_count} | {r.provider_exposure_vnd:,} "
                f"| {vp_cell} | **{rec.verdict}** | {'Yes' if rec.vpbank_ranked_first else 'No'} |"
            )
        lines.append("")
        for rec in rep.recommendations:
            r = rec.rail
            lines.append(
                f"- **`{r.channel_code}/{r.method_code}/{r.provider_code}` ({rec.verdict}):** "
                f"{rec.rationale_en}"
            )
        lines.append("")

    return "\n".join(lines)
