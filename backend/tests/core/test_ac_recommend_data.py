"""The channel recommendation on the organisers' package. Every test carries the `data` marker and
is skipped without the package.

The counts are read from `tests/data_expectations.toml`. The two worked merchants are checked figure
by figure against numbers counted on the package. The module under test is imported inside each
test or fixture.
"""

import tomllib
from collections import Counter
from pathlib import Path
from typing import Any

import pytest

from mra.core.measures import merchant_measures
from mra.core.params import DEFAULT_PARAMS
from mra.core.pipeline import run_identity, run_merchant
from mra.core.records import MerchantId
from tests.core.assess_builders import DataRun, load_data_run
from tests.core.recommend_support import block_of, evidence, figure, figures

pytestmark = pytest.mark.data

P = DEFAULT_PARAMS
EXPECTED = tomllib.loads(
    (Path(__file__).resolve().parents[1] / "data_expectations.toml").read_text(encoding="utf-8")
)["recommendation"]
KIND = {
    "KEEP_SOUND": "KEEP",
    "KEEP_NO_SUPPORTED_ALTERNATIVE": "KEEP",
    "CHANGE_PROVIDER_COD_TO_PREPAID": "CHANGE_PROVIDER",
    "CHANGE_PROVIDER_CHEAPER_RAIL": "CHANGE_PROVIDER",
    "CHANGE_PROVIDER_FEWER_EXCEPTIONS": "CHANGE_PROVIDER",
    "ADD_ORDER_REFERENCE_QR": "ADD",
    "ADD_PREPAID_AT_CHECKOUT": "ADD",
    "DROP_SMALL_AND_COSTLY": "DROP",
    "NOT_ENOUGH_DATA_LOW_VOLUME": "NOT_ENOUGH_DATA",
}


@pytest.fixture(scope="module")
def data(data_root: Path) -> DataRun:
    return load_data_run(data_root)


@pytest.fixture(scope="module")
def recs(data: DataRun) -> dict[str, Any]:
    from mra.core.params import DEFAULT_RECOMMEND_PARAMS
    from mra.core.recommend import recommend
    from mra.core.vpbank import packaged_reference

    run_id = run_identity(data.dataset.manifest_digest, P)
    out: dict[str, Any] = {}
    for mid in data.dataset.merchant_ids():
        scope = data.dataset.scope(mid)
        run = run_merchant(scope, P)
        out[str(mid)] = recommend(
            scope,
            run,
            merchant_measures(scope, run, P),
            run_id,
            packaged_reference(),
            P,
            DEFAULT_RECOMMEND_PARAMS,
        )
    return out


def verdicts(recs: dict[str, Any]) -> list[tuple[str, Any]]:
    return [(mid, v) for mid, rec in recs.items() for v in rec.verdicts]


def all_blocks(recs: dict[str, Any]) -> list[tuple[str, Any, Any]]:
    return [(mid, v, b) for mid, v in verdicts(recs) for b in v.blocks]


def verdict_of(recs: dict[str, Any], mid: str, channel: str) -> Any:
    return next(v for m, v in verdicts(recs) if m == mid and v.channel == channel)


# --- AC-1, AC-2, AC-3: the verdicts of the package ----------------------------------------


def test_ac1_one_verdict_per_listed_channel(recs: dict[str, Any], data: DataRun) -> None:
    assert len(recs) == 40
    assert len(verdicts(recs)) == EXPECTED["listed_channels"]
    for mid, rec in recs.items():
        scope = data.dataset.scope(MerchantId(mid))
        listed = sorted(
            set(scope.merchant.channels) | {o.channel_code for o in scope.orders.values()}
        )
        assert [v.channel for v in rec.verdicts] == listed, mid


def test_ac2_the_verdicts_by_kind_and_by_rule(recs: dict[str, Any]) -> None:
    by_rule = Counter(str(v.chosen.rule) for _, v in verdicts(recs))
    assert dict(by_rule) == {k: n for k, n in EXPECTED["by_rule"].items() if n}
    by_kind = Counter(KIND[r] for r in by_rule.elements())
    assert dict(by_kind) == EXPECTED["by_kind"]
    assert by_rule["NOT_ENOUGH_DATA_LOW_VOLUME"] == EXPECTED["not_enough_data"] == 0


def test_ac2_the_dropped_channels_are_named(recs: dict[str, Any]) -> None:
    dropped = sorted(
        [mid, v.channel]
        for mid, v in verdicts(recs)
        if str(v.chosen.rule) == "DROP_SMALL_AND_COSTLY"
    )
    assert dropped == sorted(EXPECTED["drop_channels"])


def test_ac3_the_merchants_with_a_separate_account_verdict(recs: dict[str, Any]) -> None:
    with_account = sorted(mid for mid, rec in recs.items() if rec.merchant_verdicts)
    assert with_account == EXPECTED["separate_account_merchants"]
    for mid in with_account:
        (v,) = recs[mid].merchant_verdicts
        assert str(v.chosen.rule) == "ADD_SEPARATE_BUSINESS_ACCOUNT" and v.channel == "ALL"
    assert evidence(recs["MCH-018"].merchant_verdicts[0], "OWNER_TOPUPS").vnd == 80_000_000


def test_ac17_no_verdict_of_the_package_is_decided_by_code(recs: dict[str, Any]) -> None:
    assert sum(v.decided_by_code for _, v in verdicts(recs)) == EXPECTED["decided_by_code"]


def test_ac36_every_verdict_has_a_reason_in_both_languages(recs: dict[str, Any]) -> None:
    for mid, v in verdicts(recs):
        assert v.reason.en and v.reason.vi, (mid, v.channel)
    for rec in recs.values():
        for v in rec.merchant_verdicts:
            assert v.reason.en and v.reason.vi


# --- the blocks (AC-14, AC-15, AC-22, AC-23, AC-40, AC-42) ---------------------------


def test_ac15_the_blocks_by_ranking(recs: dict[str, Any]) -> None:
    blocks = all_blocks(recs)
    assert len(blocks) == EXPECTED["blocks"]
    counts = Counter(str(b.ranking) for _, _, b in blocks)
    assert {k: counts.get(k, 0) for k in EXPECTED["by_ranking"]} == EXPECTED["by_ranking"]
    cheaper = sorted([mid, v.channel] for mid, v, b in blocks if str(b.ranking) == "VPBANK_CHEAPER")
    assert cheaper == sorted(EXPECTED["cheaper_blocks"])
    qr = [
        b
        for _, _, b in blocks
        if str(b.covers) == "QR_GATEWAY" and str(b.ranking) == "VPBANK_COSTLIER"
    ]
    assert len(qr) == EXPECTED["qr_gateway_costlier"]


def test_ac15_the_two_cheaper_blocks_are_those_of_one_merchant(recs: dict[str, Any]) -> None:
    for channel, top, fees in (("POS", 13_358, 4_554), ("WEB", 15_514, 5_289)):
        v = verdict_of(recs, "MCH-021", channel)
        b = block_of(v, "MerchantQR", "QR_GATEWAY")
        assert figure(b, "TOP_CHOICE_COST").vnd == top
        assert figure(b, "VPBANK_FEES").vnd == fees == figure(b, "VPBANK_FEES").vnd_high
        assert str(b.ranking) == "VPBANK_CHEAPER"


def test_ac42_the_option_form_blocks_of_the_package(recs: dict[str, Any]) -> None:
    option = [b for _, _, b in all_blocks(recs) if figure(b, "CURRENT_CONTRACT_COST") is not None]
    assert len(option) == EXPECTED["option_form_blocks_with_priced_orders"]
    assert all("as the current contract does" not in b.better_if.en for b in option)
    assert all("your cost today" not in b.better_if.en for b in option)
    assert all("cheapest supported contracted option" in b.better_if.en for b in option)


def test_ac42_the_pos_gateway_block_of_mch_007_is_priced_on_bank_transfer(
    recs: dict[str, Any],
) -> None:
    b = block_of(verdict_of(recs, "MCH-007", "POS"), "MerchantQR", "QR_GATEWAY")
    top = figure(b, "TOP_CHOICE_COST")
    assert (top.vnd, top.priced_on) == (0, ("BANK_TRANSFER",))
    current = figure(b, "CURRENT_CONTRACT_COST")
    assert (current.vnd, current.priced_on) == (7_005, ("VNPAY",))
    assert str(b.ranking) == "VPBANK_COSTLIER"
    settles = figure(b, "VPBANK_SETTLEMENT_TIME")
    assert (
        settles is not None
        and "(Bank transfer)" in b.better_if.en
        and "(Chuyển khoản)" in b.better_if.vi
    )


def test_ac39_no_cod_order_of_the_package_is_left_unpriced(recs: dict[str, Any]) -> None:
    unpriced = 0
    for _, v in verdicts(recs):
        fig = evidence(v, "COD_NOT_PRICED")
        unpriced += fig.count if fig is not None and fig.count else 0
    assert unpriced == EXPECTED["cod_not_priced"]


def test_ac38_a_card_move_of_the_package_carries_the_assumed_rail(recs: dict[str, Any]) -> None:
    v = verdict_of(recs, "MCH-013", "WEB")
    assert (
        str(v.chosen.rule) == "CHANGE_PROVIDER_COD_TO_PREPAID" and v.chosen.alternative == "ONEPAY"
    )
    card = block_of(v, "EcomPay", "CARD")
    assert "ASSUMED_CARD_RAIL" in {str(x) for x in figure(card, "TOP_CHOICE_COST").labels}
    assert str(figure(card, "VPBANK_FEES").status) == "ASSUMPTION"
    assert figure(card, "TOP_CHOICE_COST").priced_on == ("ONEPAY",)
    assert figure(card, "CURRENT_CONTRACT_COST").priced_on == ("GHN", "JNT", "ONEPAY")
    assert (figure(card, "TOP_CHOICE_COST").vnd, figure(card, "CURRENT_CONTRACT_COST").vnd) == (
        96_760,
        135_412,
    )


def test_ac43_mch_003_web_takes_the_too_few_head(recs: dict[str, Any]) -> None:
    v = verdict_of(recs, "MCH-003", "WEB")
    assert str(v.chosen.rule) == "ADD_PREPAID_AT_CHECKOUT"
    assert "too few settled orders to compare" in v.reason.en


def test_ac40_every_block_status_follows_its_weakest_figure(recs: dict[str, Any]) -> None:
    order = {"CONTRACT": 0, "PUBLISHED": 1, "ASSUMPTION": 2}
    for mid, v, b in all_blocks(recs):
        diff = figure(b, "VPBANK_DIFFERENCE")
        parts = [figure(b, "VPBANK_FEES"), figure(b, "TOP_CHOICE_COST")]
        if diff is not None:
            weakest = max(order[str(f.status)] for f in parts if f is not None)
            assert order[str(diff.status)] == weakest, (mid, v.channel, b.service, str(b.covers))


def test_ac23_every_vpbank_rate_figure_names_its_source(recs: dict[str, Any]) -> None:
    seen = 0
    for _, _, b in all_blocks(recs):
        for f in figures(b, "VPBANK_RATE"):
            seen += 1
            assert f.term_id and f.excludes_vat is True
            if str(f.status) == "PUBLISHED":
                assert f.source is not None and f.source.url.startswith("http")
    assert seen > 0


def test_ac17_every_published_figure_of_every_block_names_its_source_and_both_dates(
    recs: dict[str, Any],
) -> None:
    seen = 0
    for mid, v, b in all_blocks(recs):
        for f in b.figures:
            if str(f.status) != "PUBLISHED":
                continue
            seen += 1
            where = (mid, v.channel, b.service, str(f.code))
            assert f.source is not None, where
            assert f.source.title and f.source.url.startswith("https://"), where
            assert f.source.effective_date is not None, where
            assert f.source.retrieved_on is not None, where
    assert seen > 0


# --- MCH-018----------------------------------------------------------------------------


def test_mch_018_pos_is_kept_with_its_blocks(recs: dict[str, Any]) -> None:
    v = verdict_of(recs, "MCH-018", "POS")
    assert str(v.chosen.rule) == "KEEP_NO_SUPPORTED_ALTERNATIVE"
    assert evidence(v, "SETTLED_ORDERS").count == 14
    assert evidence(v, "SHARE_OF_GROSS_SALES").bps == 4126
    expected = {
        ("MerchantQR", "QR_GATEWAY"): (1, 5_262, 1_794, "NOT_RANKED", {"LOW_VOLUME"}),
        ("MerchantQR", "VIETQR"): (6, 0, 3_423, "VPBANK_COSTLIER", set()),
        ("MerchantQR", "EWALLET"): (
            6,
            15_033,
            3_177,
            "NOT_RANKED",
            {"NOT_DIRECT", "RESTS_ON_ASSUMPTION", "LOW_VOLUME"},
        ),
        ("POS and softPOS", "CARD"): (1, 6_530, 2_597, "NOT_RANKED", {"RESTS_ON_ASSUMPTION"}),
    }
    assert {(b.service, str(b.covers)) for b in v.blocks} == set(expected)
    for (service, covers), (orders, top, fees, ranking, why) in expected.items():
        b = block_of(v, service, covers)
        assert figure(b, "TOP_CHOICE_COST").count == orders, (service, covers)
        assert figure(b, "TOP_CHOICE_COST").vnd == top, (service, covers)
        assert figure(b, "VPBANK_FEES").vnd == fees, (service, covers)
        assert str(b.ranking) == ranking, (service, covers)
        assert {str(x) for x in b.not_ranked} == why, (service, covers)
    card = block_of(v, "POS and softPOS", "CARD")
    monthly = figure(card, "VPBANK_MONTHLY_FEES")
    assert (monthly.vnd, monthly.vnd_high) == (200_000, 800_000)


def test_mch_018_web_moves_cod_to_vietqr(recs: dict[str, Any]) -> None:
    v = verdict_of(recs, "MCH-018", "WEB")
    c = v.chosen
    assert str(c.rule) == "CHANGE_PROVIDER_COD_TO_PREPAID" and c.alternative == "VIETQR"
    assert c.moved_providers == ("GHN", "GHTK", "JNT")
    assert evidence(v, "SETTLED_ORDERS").count == 25
    assert evidence(v, "SHARE_OF_GROSS_SALES").bps == 5874
    assert evidence(v, "COD_SHARE").bps == 2875
    assert evidence(v, "COD_SAMPLE").count == 9
    assert evidence(v, "COD_UNREMITTED").count == 2
    assert evidence(v, "COD_OWED").vnd == 1_161_970
    assert evidence(v, "COD_PRICED").count == 7
    assert evidence(v, "COD_NOT_PRICED").count == 0
    assert evidence(v, "CURRENT_CONTRACT_COST").vnd == 92_570
    assert evidence(v, "ALTERNATIVE_CONTRACT_COST").vnd == 0
    card = block_of(v, "EcomPay", "CARD")
    assert (figure(card, "TOP_CHOICE_COST").count, figure(card, "TOP_CHOICE_COST").vnd) == (
        8,
        44_717,
    )
    assert (figure(card, "VPBANK_FEES").vnd, figure(card, "VPBANK_FEES").vnd_high) == (
        33_901,
        51_485,
    )
    assert figure(card, "VPBANK_MONTHLY_FEES").vnd == 2_800_000
    assert {str(x) for x in card.not_ranked} == {"RESTS_ON_ASSUMPTION"}
    wallet = block_of(v, "EcomPay", "EWALLET")
    assert figure(wallet, "VPBANK_NOT_PRICED").count == 6
    assert {str(x) for x in wallet.not_ranked} >= {"NOT_ALL_PRICED"}
    gateway = block_of(v, "MerchantQR", "QR_GATEWAY")
    assert (figure(gateway, "TOP_CHOICE_COST").vnd, figure(gateway, "VPBANK_FEES").vnd) == (
        4_294,
        1_464,
    )
    transfer = block_of(v, "MerchantQR", "TRANSFER")
    assert (figure(transfer, "TOP_CHOICE_COST").vnd, figure(transfer, "VPBANK_FEES").vnd) == (
        0,
        1_980,
    )
    vietqr = block_of(v, "MerchantQR", "VIETQR")
    assert (figure(vietqr, "TOP_CHOICE_COST").count, figure(vietqr, "TOP_CHOICE_COST").vnd) == (
        9,
        0,
    )
    assert figure(vietqr, "VPBANK_FEES").vnd == 5_139
    assert str(vietqr.ranking) == "VPBANK_COSTLIER"
    assert figure(vietqr, "CURRENT_CONTRACT_COST").vnd == 92_570
    assert figure(vietqr, "CURRENT_CONTRACT_COST").priced_on == ("GHN", "JNT", "VIETQR")


def test_mch_018_has_the_separate_account_verdict(recs: dict[str, Any]) -> None:
    (v,) = recs["MCH-018"].merchant_verdicts
    assert evidence(v, "OWNER_TOPUPS").vnd == 80_000_000


def test_ac24_mch_018_provider_facts(data: DataRun) -> None:
    from mra.core.params import DEFAULT_RECOMMEND_PARAMS
    from mra.core.recommend import fact_sheet

    scope = data.dataset.scope(MerchantId("MCH-018"))
    run = run_merchant(scope, P)
    fs = fact_sheet(scope, run, merchant_measures(scope, run, P), P, DEFAULT_RECOMMEND_PARAMS)
    expected: dict[str, tuple[tuple[int, int] | None, int]] = {
        "GHN": ((3, 2), 2),
        "GHTK": (None, 0),
        "JNT": ((6, 5), 5),
        "MOMO": ((10, 8), 8),
        "ONEPAY": ((10, 8), 9),
        "VIETQR": ((9, 8), 8),
        "VNPAY": ((4, 2), 2),
        "ZALOPAY": ((5, 4), 4),
        "BANK_TRANSFER": ((2, 2), 1),
        "CASH": (None, 0),
    }
    got = {
        p.provider: (p.orders_per_payout, p.provider_settled_orders)
        for sheet in fs.channels
        for p in sheet.providers
    }
    for provider, pair in expected.items():
        assert got.get(provider) == pair, provider


# --- MCH-011 ----------------------------------------------------------------------------


def test_mch_011_verdicts(recs: dict[str, Any]) -> None:
    shopee = verdict_of(recs, "MCH-011", "SHOPEE")
    assert str(shopee.chosen.rule) == "KEEP_NO_SUPPORTED_ALTERNATIVE"
    assert evidence(shopee, "SETTLED_ORDERS").count == 9
    assert evidence(shopee, "SHARE_OF_GROSS_SALES").bps == 1889
    escrow = block_of(shopee, "EcomPay", "ESCROW")
    assert figure(escrow, "VPBANK_NOT_PRICED").count == 9
    tiktok = verdict_of(recs, "MCH-011", "TIKTOK")
    assert str(tiktok.chosen.rule) == "KEEP_SOUND"
    assert evidence(tiktok, "SETTLED_ORDERS").count == 20
    assert evidence(tiktok, "SHARE_OF_GROSS_SALES").bps == 3676


def test_mch_011_web_moves_cod_to_vietqr(recs: dict[str, Any]) -> None:
    v = verdict_of(recs, "MCH-011", "WEB")
    c = v.chosen
    assert str(c.rule) == "CHANGE_PROVIDER_COD_TO_PREPAID" and c.alternative == "VIETQR"
    assert c.moved_providers == ("GHN", "JNT")
    assert evidence(v, "SETTLED_ORDERS").count == 23
    assert evidence(v, "SHARE_OF_GROSS_SALES").bps == 4435
    assert evidence(v, "COD_SHARE").bps == 2353
    assert evidence(v, "COD_SAMPLE").count == 5
    assert evidence(v, "COD_UNREMITTED").count == 1
    assert evidence(v, "COD_OWED").vnd == 1_723_585
    assert evidence(v, "COD_PRICED").count == 4
    assert evidence(v, "CURRENT_CONTRACT_COST").vnd == 107_030
    card = block_of(v, "EcomPay", "CARD")
    assert (figure(card, "TOP_CHOICE_COST").count, figure(card, "TOP_CHOICE_COST").vnd) == (
        3,
        42_200,
    )
    assert (figure(card, "VPBANK_FEES").vnd, figure(card, "VPBANK_FEES").vnd_high) == (
        24_890,
        45_814,
    )
    assert figure(card, "VPBANK_MONTHLY_FEES").vnd == 2_800_000
    assert {str(x) for x in card.not_ranked} == {"RESTS_ON_ASSUMPTION", "LOW_VOLUME"}
    gateway = block_of(v, "MerchantQR", "QR_GATEWAY")
    assert (figure(gateway, "TOP_CHOICE_COST").vnd, figure(gateway, "VPBANK_FEES").vnd) == (
        8_193,
        2_793,
    )
    transfer = block_of(v, "MerchantQR", "TRANSFER")
    assert (figure(transfer, "TOP_CHOICE_COST").vnd, figure(transfer, "VPBANK_FEES").vnd) == (
        0,
        2_694,
    )
    vietqr = block_of(v, "MerchantQR", "VIETQR")
    assert (figure(vietqr, "TOP_CHOICE_COST").count, figure(vietqr, "TOP_CHOICE_COST").vnd) == (
        10,
        0,
    )
    assert figure(vietqr, "VPBANK_FEES").vnd == 30_774
    assert str(vietqr.ranking) == "VPBANK_COSTLIER"
    assert block_of(v, "EcomPay", "EWALLET") is not None
    assert figure(block_of(v, "EcomPay", "EWALLET"), "VPBANK_NOT_PRICED").count == 8
