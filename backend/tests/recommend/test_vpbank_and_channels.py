"""Tests for VPBank terms loader, re-pricing, and honest channel recommendation (AI-07)."""

from __future__ import annotations

import tempfile
from pathlib import Path

from mra.core.loader import load_dataset
from mra.core.params import DEFAULT_PARAMS
from mra.core.pipeline import run_all
from mra.core.records import MerchantId
from mra.recommend.channels import analyze_merchant_channels, render_channel_comparison_markdown
from mra.recommend.vpbank import VPBankTermsError, load_vpbank_terms, reprice_rail


def test_load_vpbank_terms_validates_all_20_rows() -> None:
    table = load_vpbank_terms()
    assert len(table.terms) == 20
    assert len(table.published_terms) == 17
    assert len(table.assumption_terms) == 3
    for t in table.published_terms:
        assert t.source_title
        assert t.source_url.startswith("https://")
        assert t.effective_date is not None
        assert t.retrieved_on is not None


def test_published_row_missing_source_is_rejected() -> None:
    bad_csv = (
        "term_id,service,term_type,applies_to,value_min,value_max,unit,"
        "waived_at_monthly_turnover_vnd,status,source_title,source_url,effective_date,retrieved_on,note\n"
        "T99,MerchantQR,percentage fee,QR,30,30,basis "
        "points,,published,,,2026-08-01,2026-12-10,missing source\n"
    )
    with tempfile.TemporaryDirectory() as tmp:
        p = Path(tmp) / "bad.csv"
        p.write_text(bad_csv, encoding="utf-8")
        try:
            load_vpbank_terms(p)
        except VPBankTermsError as exc:
            assert "source_title" in str(exc)
        else:
            raise AssertionError("Expected VPBankTermsError for published row without source")


def test_hand_computed_repricing_and_range_preservation() -> None:
    table = load_vpbank_terms()

    # 1) MerchantQR (T01): 30 bps on 10,000,000 VND = 30,000 VND
    qr = reprice_rail(
        table,
        channel_code="WEB",
        method_code="VIETQR",
        order_count=20,
        turnover_vnd=10_000_000,
        months_observed=2.0,
    )
    assert qr is not None
    assert qr.total_fee_min_vnd == 30_000
    assert qr.total_fee_max_vnd == 30_000

    # 2) EcomPay domestic (T11=70 bps, T12=1,500 VND/txn, T13=0/mo):
    #    10,000,000 * 70 / 10000 + 20 * 1500 = 70,000 + 30,000 = 100,000 VND
    ecom = reprice_rail(
        table,
        channel_code="WEB",
        method_code="CARD",
        order_count=20,
        turnover_vnd=10_000_000,
        months_observed=2.0,
        card_rail="domestic",
    )
    assert ecom is not None
    assert ecom.total_fee_min_vnd == 100_000
    assert ecom.total_fee_max_vnd == 100_000

    # 3) EcomPay international VN (T14=140..220 bps, T16=2,000..3,000/txn, T17=700,000/mo):
    #    Range MUST be preserved as (min, max), never averaged
    ecom_intl = reprice_rail(
        table,
        channel_code="WEB",
        method_code="CARD",
        order_count=10,
        turnover_vnd=10_000_000,
        months_observed=1.0,
        card_rail="international_vn",
    )
    assert ecom_intl is not None
    assert ecom_intl.total_fee_min_vnd == 140_000 + 20_000 + 700_000
    assert ecom_intl.total_fee_max_vnd == 220_000 + 30_000 + 700_000
    assert ecom_intl.total_fee_min_vnd < ecom_intl.total_fee_max_vnd

    # 4) POS monthly fee waiver: 120M/month waives both softPOS (100M) and 3G POS (60M)
    pos_waived = reprice_rail(
        table,
        channel_code="POS",
        method_code="CARD",
        order_count=100,
        turnover_vnd=120_000_000,
        months_observed=1.0,
        card_rail="domestic",
    )
    assert pos_waived is not None
    assert pos_waived.monthly_fee_waived is True
    assert pos_waived.total_fee_min_vnd == 840_000
    assert pos_waived.total_fee_max_vnd == 840_000

    # 5) Marketplace & CASH return None (no comparable VPBank service)
    assert (
        reprice_rail(
            table,
            channel_code="SHOPEE",
            method_code="ESCROW",
            order_count=10,
            turnover_vnd=5_000_000,
            months_observed=1.0,
        )
        is None
    )
    assert (
        reprice_rail(
            table,
            channel_code="POS",
            method_code="CASH",
            order_count=10,
            turnover_vnd=5_000_000,
            months_observed=1.0,
        )
        is None
    )


def test_honest_ranking_on_mch018_and_mch011(data_root: Path) -> None:
    ds = load_dataset(data_root)
    run = run_all(ds, DEFAULT_PARAMS)

    rep18 = analyze_merchant_channels(
        ds.scope(MerchantId("MCH-018")), run.merchant_runs[MerchantId("MCH-018")]
    )
    rep11 = analyze_merchant_channels(
        ds.scope(MerchantId("MCH-011")), run.merchant_runs[MerchantId("MCH-011")]
    )

    # VietQR at 0 bps must NEVER rank VPBank MerchantQR (30 bps) first
    vietqr_18 = next(
        r
        for r in rep18.recommendations
        if r.rail.channel_code == "POS" and r.rail.method_code == "VIETQR"
    )
    assert vietqr_18.verdict == "KEEP"
    assert vietqr_18.vpbank_ranked_first is False

    # WEB/CARD/ONEPAY: card type is unknown, so VPBank is a range (domestic debit .. abroad)
    # whose high end exceeds the current cost: it must NOT rank first on the low end alone.
    card_18 = next(
        r
        for r in rep18.recommendations
        if r.rail.channel_code == "WEB" and r.rail.method_code == "CARD"
    )
    assert card_18.verdict == "KEEP"
    assert card_18.vpbank_ranked_first is False
    assert card_18.vpbank_quote is not None
    assert card_18.vpbank_quote.effective_bps_min < card_18.vpbank_quote.effective_bps_max

    # COD/JNT with overdue remittance suggests ADD (not ranked #1 on assumption)
    cod_jnt = next(
        r
        for r in rep18.recommendations
        if r.rail.method_code == "COD" and r.rail.provider_code == "JNT"
    )
    assert cod_jnt.verdict == "ADD"
    assert cod_jnt.vpbank_ranked_first is False

    md = render_channel_comparison_markdown((rep18, rep11))
    assert "MCH-018" in md and "MCH-011" in md


def test_unknown_card_type_quotes_full_range_and_never_ranks_vpbank_first() -> None:
    table = load_vpbank_terms()
    q = reprice_rail(
        table,
        channel_code="WEB",
        method_code="CARD",
        order_count=10,
        turnover_vnd=10_000_000,
        months_observed=1.0,
        card_rail="unknown",
    )
    assert q is not None
    # low end: domestic debit 70 bps + 10 x 1,500 ; high end: abroad 380 bps + 10 x 3,000 + 700,000
    assert q.total_fee_min_vnd == 70_000 + 15_000
    assert q.total_fee_max_vnd == 380_000 + 30_000 + 700_000
    assert "CARD_TYPE_UNKNOWN" in q.assumption_term_ids
    # A current rail cheaper than the HIGH end must never let VPBank rank first.
    from mra.recommend.channels import RailMetrics, _evaluate_verdict

    rail = RailMetrics(
        "WEB",
        "CARD",
        "ONEPAY",
        10,
        10_000_000,
        200_000,
        200_000,
        200.0,
        200.0,
        10,
        1.0,
        2.0,
        0,
        0,
        False,
        1.0,
    )
    verdict, vp_first, *_ = _evaluate_verdict(rail, q)
    assert verdict != "CHANGE_PROVIDER"
    assert vp_first is False
