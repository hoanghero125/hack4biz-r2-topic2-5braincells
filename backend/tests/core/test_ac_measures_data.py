"""The Analyze measures on the organisers' package. Every test carries the `data` marker and is
skipped without the package.

The published totals are read from `tests/data_expectations.toml` where they are there; the figures
of the dataset study (`docs/research/08-dataset-study.md`, section F) are copied into the tables
below and compared by the rule of `percent_agrees`: a percent printed with k decimals agrees with a
rate of numerator n and denominator d when the printed value, read as an integer, equals n/d x 100
rounded half up to k decimals, computed in integers from n and d and never from the rate's bps.

The module under test is imported inside each test or fixture.
"""

import tomllib
from collections import Counter
from pathlib import Path
from typing import Any

import pytest

from mra.core.entitlement import MoneyLabel
from mra.core.sizing import DifferenceType
from tests.core.assess_builders import DataRun, load_data_run
from tests.core.measures_support import (
    P,
    field_differences,
    median_agrees,
    percent_agrees,
    structural_sum,
)

pytestmark = pytest.mark.data

EXPECTATIONS = tomllib.loads(
    (Path(__file__).resolve().parents[1] / "data_expectations.toml").read_text(encoding="utf-8")
)


@pytest.fixture(scope="module")
def data(data_root: Path) -> DataRun:
    return load_data_run(data_root)


@pytest.fixture(scope="module")
def dm(data: DataRun) -> Any:
    from mra.figures import dataset_measures

    return dataset_measures(data.dataset, P)


@pytest.fixture(scope="module")
def merchants(dm: Any) -> dict[str, Any]:
    return {str(m.merchant_id): m for m in dm.merchants}


def all_rows(dm: Any) -> list[tuple[str, Any]]:
    rows: list[tuple[str, Any]] = [("data set", dm.total)]
    rows += [(f"data set {key}", row) for key, row in dm.by_channel.items()]
    rows += [(f"data set {key}", row) for key, row in dm.by_provider.items()]
    for merchant in dm.merchants:
        rows.append((str(merchant.merchant_id), merchant.total))
        rows += [(f"{merchant.merchant_id} {key}", row) for key, row in merchant.by_channel.items()]
        rows += [
            (f"{merchant.merchant_id} {key}", row) for key, row in merchant.by_provider.items()
        ]
    return rows


# --- AC-4 on the organisers' data ---------------------------------------------------------------


def test_ac4_org_the_package_holds_forty_merchants(dm: Any) -> None:
    assert len(dm.merchants) == 40
    ids = [str(m.merchant_id) for m in dm.merchants]
    assert ids == sorted(ids)


def test_ac4_org_channels_and_providers_add_up_to_every_merchant(dm: Any) -> None:
    import dataclasses

    for merchant in dm.merchants:
        channels = list(merchant.by_channel.values())
        providers = list(merchant.by_provider.values())
        assert list(merchant.by_channel) == sorted(merchant.by_channel), merchant.merchant_id
        assert list(merchant.by_provider) == sorted(merchant.by_provider), merchant.merchant_id
        assert all(row.period_costs_vnd == 0 for row in channels), merchant.merchant_id
        over_channels = structural_sum(channels)
        without_period_costs = dataclasses.replace(merchant.total, period_costs_vnd=0)
        assert over_channels == without_period_costs, (
            merchant.merchant_id,
            field_differences(over_channels, without_period_costs),
        )
        assert structural_sum(providers) == merchant.total, merchant.merchant_id


def test_ac4_org_the_data_set_adds_up_over_merchants_channels_and_providers(dm: Any) -> None:
    import dataclasses

    merchants = list(dm.merchants)
    assert dm.total == structural_sum([m.total for m in merchants])
    assert dm.credits == structural_sum([m.credits for m in merchants])
    for key, row in dm.by_channel.items():
        parts = [m.by_channel[key] for m in merchants if key in m.by_channel]
        assert row == structural_sum(parts), key
    for key, row in dm.by_provider.items():
        parts = [m.by_provider[key] for m in merchants if key in m.by_provider]
        assert row == structural_sum(parts), key
    without_period_costs = dataclasses.replace(dm.total, period_costs_vnd=0)
    assert structural_sum(list(dm.by_channel.values())) == without_period_costs
    assert structural_sum(list(dm.by_provider.values())) == dm.total
    assert list(dm.by_channel) == sorted(dm.by_channel)
    assert list(dm.by_provider) == sorted(dm.by_provider)


def test_ac4_org_every_deduction_line_is_counted_once_and_other_deductions_are_zero(
    data: DataRun, dm: Any
) -> None:
    from mra.core.measures import DEDUCTION_LINE_TYPES, order_totals

    checked = 0
    for merchant_id in data.dataset.merchant_ids():
        scope = data.dataset.scope(merchant_id)
        run = data.run.merchant_runs[merchant_id]
        for order_id, ev in run.evidence.items():
            one = order_totals(scope, run, order_id, P)
            lines = -sum(
                line.amount_vnd
                for line in ev.payout_lines
                if line.line_type in DEDUCTION_LINE_TYPES
            )
            counted = one.taken.total_vnd + one.second_capture_fees_vnd + one.other_deductions_vnd
            assert lines == counted, order_id
            checked += 1
    assert checked == 2400
    assert all(row.other_deductions_vnd == 0 for _, row in all_rows(dm))


# --- AC-5: the published totals -----------------------------------------------------------------


def test_ac5_orders_in_transit_not_assessed_and_due(dm: Any) -> None:
    total = dm.total
    assert total.orders == EXPECTATIONS["orders"]["total"] == 2400
    assert total.in_transit_orders == EXPECTATIONS["totals"]["IN_TRANSIT"]["orders"] == 220
    assert total.not_assessed_orders == EXPECTATIONS["position"]["not_assessed"] == 0
    assert total.due_orders == 2180  # 2,400 - 220 - 0


def test_ac5_fully_matched(dm: Any) -> None:
    from mra.core.measures import group_measures

    rate = group_measures("ALL", dm.total, P).fully_matched
    assert (rate.numerator, rate.denominator) == (EXPECTATIONS["difference_types"]["NONE"], 2180)
    assert (rate.numerator, rate.denominator) == (1813, 2180)


def test_ac5_unresolved_by_type(dm: Any) -> None:
    types = EXPECTATIONS["difference_types"]
    assert dm.total.unresolved == (
        (DifferenceType.LOSS, types["LOSS"]),
        (DifferenceType.EXCESS, types["EXCESS"]),
        (DifferenceType.BOOKKEEPING, types["BOOKKEEPING"]),
        (DifferenceType.DELAY, 0),
    )
    assert [count for _, count in dm.total.unresolved] == [181, 30, 156, 0]


def test_ac5_owed_and_its_labelled_parts(dm: Any) -> None:
    from mra.core.measures import Parts

    labels = EXPECTATIONS["labels"]
    position = EXPECTATIONS["position"]
    assert dm.total.owed.total_vnd == position["owed_to_merchants_vnd"] == 62_569_719
    assert dm.total.owed == Parts(
        43_483_557,  # contractual: 62,569,719 less the four labelled parts
        labels[MoneyLabel.PROJECTION]["exposure_vnd"],  # 10,560,034
        labels[MoneyLabel.ASSUMED_CARD_RAIL]["exposure_vnd"],  # 85,128
        labels[MoneyLabel.CONFLICTING_EVIDENCE]["exposure_vnd"],  # 7,419,000
        labels[MoneyLabel.REPORTING_CONVENTION]["exposure_vnd"],  # 1,022,000
    )
    assert dm.total.owed == Parts(43_483_557, 10_560_034, 85_128, 7_419_000, 1_022_000)


def test_ac5_held_is_all_contractual(dm: Any) -> None:
    from mra.core.measures import Parts

    position = EXPECTATIONS["position"]
    assert dm.total.held.total_vnd == position["held_for_customers_vnd"] == 17_436_254
    assert dm.total.held == Parts(17_436_254, 0, 0, 0, 0)


def test_ac5_penalties_and_the_payment_fee_gap(dm: Any) -> None:
    # the 15 PAYOUT_NETTING lines: every penalty fell on an order delivered by its promise
    netting = EXPECTATIONS["totals"]["PAYOUT_NETTING"]["exposure_vnd"]
    assert dm.total.taken.penalties_vnd == netting == 425_000
    assert dm.total.by_contract.penalties_vnd == 0
    # the payment fee taken above the contract's is the FEE_OVERCHARGE exposure
    gap = dm.total.taken.payment_fee_vnd - dm.total.by_contract.payment_fee_vnd
    assert gap == EXPECTATIONS["totals"]["FEE_OVERCHARGE"]["exposure_vnd"] == 257_128


def test_ac5_period_costs_and_the_credits(dm: Any) -> None:
    level = EXPECTATIONS["merchant_level"]
    assert dm.total.period_costs_vnd == -level["PERIOD_COST_ADJUSTMENT"]["amount_vnd"] == 13_600_000
    assert dm.credits.bank_interest_vnd == level["BANK_INTEREST"]["amount_vnd"] == 12_750_000
    assert dm.credits.owner_topups_vnd == level["OWNER_TOPUP"]["amount_vnd"] == 320_000_000
    chargeback = EXPECTATIONS["totals"]["CHARGEBACK"]["exposure_vnd"]
    assert dm.credits.chargebacks_vnd == chargeback == 4_715_000
    assert dm.credits.other_credits_vnd == level["UNEXPLAINED"]["amount_vnd"] == 0


def test_the_cash_counted_twice_in_earned_and_received_is_the_two_known_days(
    data: DataRun, dm: Any, merchants: dict[str, Any]
) -> None:
    # each day: the drawer count (cash_drawer_daily.csv) against what its cash orders show together:
    # MCH-016 on 3 October 335,000 against 440,000; MCH-040 on 4 September 304,000 against 414,000
    repeats = {mid: m.cash_repeat_vnd for mid, m in merchants.items() if m.cash_repeat_vnd}
    assert repeats == {"MCH-016": 440_000 - 335_000, "MCH-040": 414_000 - 304_000}
    from mra.figures import figures_markdown

    text = figures_markdown(dm, P)
    assert "count VND 215,000 of cash twice (MCH-016 105,000; MCH-040 110,000)" in text


def test_the_exceptions_a_vietqr_collection_bears_on(data: DataRun) -> None:
    # the figures the Project Overview gives for cash on delivery and transfers (slide 9)
    totals = EXPECTATIONS["totals"]
    cod, transfer = totals["COD_NOT_REMITTED"], totals["TRANSFER_UNMATCHED"]
    short = totals["PARTIAL_PAYMENT"]
    owed = EXPECTATIONS["position"]["owed_to_merchants_vnd"]
    assert (cod["orders"], transfer["orders"], short["orders"]) == (25, 25, 18)
    assert cod["exposure_vnd"] + transfer["exposure_vnd"] == 19_657_460
    assert (cod["exposure_vnd"] * 1000 + owed // 2) // owed == 314  # 31.4% of the money owed
    methods = Counter(
        payment.method_code
        for merchant_id, run in data.run.merchant_runs.items()
        for payment in data.dataset.scope(merchant_id).payments
        if payment.order_id is not None
        and run.assessments[payment.order_id].primary == "PARTIAL_PAYMENT"
    )
    assert (methods["VIETQR"], methods.total()) == (12, short["orders"])


# --- AC-6 on the organisers' data ---------------------------------------------------------------


def test_ac6_org_earned_less_received_is_owed_less_held_plus_on_the_way(dm: Any) -> None:
    rows = all_rows(dm)
    # 1 data set + 7 channels + 16 providers + 40 merchants + 99 merchant x channel pairs
    # + 389 merchant x provider pairs (only groups with at least one order are rows) = 552
    assert len(rows) == 552
    for name, row in rows:
        assert row.earned.total_vnd - row.received_vnd == (
            row.owed.total_vnd - row.held.total_vnd + row.on_the_way.amount.total_vnd
        ), name


def test_ac6_org_the_four_pile_counts_add_up_to_the_orders(dm: Any) -> None:
    for name, row in all_rows(dm):
        counts = (
            row.matched.orders
            + row.on_the_way.orders
            + row.needs_action.orders
            + row.not_assessed.orders
        )
        assert counts == row.orders, name
    assert (dm.total.matched.orders, dm.total.on_the_way.orders) == (1813, 220)
    assert dm.total.needs_action.orders == 367  # 181 + 30 + 156
    assert dm.total.not_assessed.orders == 0


def test_ac6_org_each_parts_adds_up_to_its_total(dm: Any) -> None:
    for name, row in all_rows(dm):
        for parts in (
            row.owed,
            row.held,
            row.earned,
            row.matched.amount,
            row.on_the_way.amount,
            row.needs_action.amount,
        ):
            assert parts.total_vnd == (
                parts.contractual_vnd
                + parts.projected_vnd
                + parts.assumed_card_rail_vnd
                + parts.conflicting_evidence_vnd
                + parts.reporting_convention_vnd
            ), name
        assert row.needs_action.amount.total_vnd == row.owed.total_vnd + row.held.total_vnd, name


# --- AC-7: the figures of the dataset study, section F ------------------------------------------

AGE_BUCKET = {"0-30": 0, "31-60": 1, "61-90": 2, "90+": 3}

# F.2: merchant, channel (ALL is the merchant's total), orders, in transit, match rate, money match,
# deductions VND, effective fee, median days, due & unpaid, unresolved, money/books, owed VND, held
# VND, owed by age, oldest owed days (0 where nothing is owed)
# fmt: off
F2_CHANNELS: tuple[tuple[Any, ...], ...] = (
    ("MCH-018", "POS", 27, 4, "100.0", "100.0", 24_385, "0.8", "1.5", 0, 0, (0, 0), 0, 0, {}, 0),
    (
        "MCH-018", "WEB", 32, 2, "73.3", "76.7", 153_975, "2.6", "3.0", 3, 8, (7, 1),
        1_853_890, 0, {"31-60": 1_137_430, "61-90": 716_460}, 89,
    ),
    (
        "MCH-018", "ALL", 59, 6, "84.9", "86.8", 178_360, "1.9", "2.0", 3, 8, (7, 1),
        1_853_890, 0, {"31-60": 1_137_430, "61-90": 716_460}, 89,
    ),
    (
        "MCH-011", "SHOPEE", 11, 2, "88.9", "88.9", 1_056_100, "10.9", "4.0", 0, 1, (1, 0),
        15_000, 0, {"61-90": 15_000}, 64,
    ),
    (
        "MCH-011", "TIKTOK", 20, 0, "90.0", "95.0", 2_686_120, "12.8", "5.0", 0, 2, (1, 1),
        0, 797_240, {}, 0,
    ),
    (
        "MCH-011", "WEB", 28, 3, "80.0", "88.0", 251_368, "1.2", "3.0", 1, 5, (3, 2),
        1_823_585, 922_807, {"31-60": 1_723_585, "61-90": 100_000}, 75,
    ),
    (
        "MCH-011", "ALL", 59, 5, "85.2", "90.7", 3_993_588, "7.8", "3.5", 1, 8, (5, 3),
        1_838_585, 1_720_047, {"31-60": 1_723_585, "61-90": 115_000}, 75,
    ),
)

# F.2, by provider: merchant, provider, settled orders, gross receivable, deductions, effective
# fee, median days to payout
F2_PROVIDERS: tuple[tuple[Any, ...], ...] = (
    ("MCH-018", "BANK_TRANSFER", 1, 660_000, 0, "0.00", "0.0"),
    ("MCH-018", "GHN", 2, 172_000, 24_580, "14.29", "11.0"),
    ("MCH-018", "JNT", 5, 866_000, 67_990, "7.85", "9.0"),
    ("MCH-018", "MOMO", 8, 1_377_000, 16_935, "1.23", "1.5"),
    ("MCH-018", "ONEPAY", 9, 2_523_000, 51_247, "2.03", "3.0"),
    ("MCH-018", "VIETQR", 8, 1_816_000, 0, "0.00", "1.0"),
    ("MCH-018", "VNPAY", 2, 1_086_000, 9_556, "0.88", "1.5"),
    ("MCH-018", "ZALOPAY", 4, 671_000, 8_052, "1.20", "1.5"),
    ("MCH-011", "BANK_TRANSFER", 1, 898_000, 0, "0.00", "2.0"),
    ("MCH-011", "GHN", 3, 3_503_000, 85_545, "2.44", "11.0"),
    ("MCH-011", "JNT", 1, 699_000, 21_485, "3.07", "11.0"),
    ("MCH-011", "MOMO", 7, 5_739_000, 86_085, "1.50", "2.0"),
    ("MCH-011", "ONEPAY", 3, 1_919_000, 42_200, "2.20", "3.0"),
    ("MCH-011", "SHOPEE", 9, 9_718_000, 1_056_100, "10.87", "4.0"),
    ("MCH-011", "TIKTOK", 20, 21_006_000, 2_686_120, "12.79", "5.0"),
    ("MCH-011", "VIETQR", 6, 6_056_000, 0, "0.00", "3.0"),
    ("MCH-011", "VNPAY", 1, 931_000, 8_193, "0.88", "1.0"),
    ("MCH-011", "ZALOPAY", 1, 655_000, 7_860, "1.20", "3.0"),
)

# F.3: merchant, orders, in transit, match rate, money match, effective fee, median days to payout,
# due & unpaid, unresolved, owed VND, held VND, oldest owed days (0 where nothing is owed), sales
# credits, non-sales credits
F3_MERCHANTS: tuple[tuple[Any, ...], ...] = (
    ("MCH-001", 61, 6, "81.8", "90.9", "15.2", "4.0", 0, 10, 440000, 563993, 65, 9250970, 135000),
    ("MCH-002", 61, 6, "83.6", "96.4", "13.6", "2.0", 0, 9, 155000, 0, 54, 7257957, 380000),
    ("MCH-003", 60, 5, "83.6", "89.1", "15.7", "3.0", 3, 9, 1370275, 0, 83, 7891522, 500000),
    ("MCH-004", 60, 5, "83.6", "92.7", "14.1", "3.0", 1, 9, 66500, 129847, 49, 8432832, 215000),
    ("MCH-005", 61, 6, "81.8", "94.5", "16.4", "1.0", 1, 10, 98838, 0, 77, 8667660, 360000),
    ("MCH-006", 60, 6, "83.3", "88.9", "15.7", "9.0", 2, 9, 689495, 371085, 71, 8843472, 270000),
    ("MCH-007", 61, 6, "81.8", "87.3", "1.0", "2.0", 2, 10, 711572, 131000, 83, 7527756, 320000),
    ("MCH-008", 61, 5, "82.1", "94.6", "22.0", "3.0", 2, 10, 795170, 0, 70, 7554100, 375000),
    (
        "MCH-009", 60, 5, "83.6", "90.9", "6.7", "3.0", 1, 9,
        1325545, 1120734, 56, 40916297, 80305000,
    ),
    ("MCH-010", 60, 6, "83.3", "94.4", "9.0", "3.0", 1, 9, 747950, 0, 80, 40439950, 325000),
    ("MCH-011", 59, 5, "85.2", "90.7", "7.8", "3.5", 1, 8, 1838585, 1720047, 75, 46656219, 380000),
    ("MCH-012", 60, 5, "81.8", "92.7", "5.4", "2.0", 2, 10, 1711585, 0, 65, 44600805, 255000),
    ("MCH-013", 60, 6, "83.3", "90.7", "5.5", "3.0", 2, 9, 4249640, 1735000, 79, 41020380, 440000),
    ("MCH-014", 60, 6, "83.3", "88.9", "5.9", "3.0", 2, 9, 4142340, 1472000, 73, 42716899, 395000),
    ("MCH-015", 61, 5, "80.4", "87.5", "0.8", "1.0", 1, 11, 1229940, 0, 84, 11708905, 180000),
    ("MCH-016", 59, 6, "84.9", "86.8", "2.6", "2.0", 3, 8, 572283, 0, 89, 7659888, 215000),
    ("MCH-017", 59, 5, "83.3", "90.7", "2.0", "2.0", 1, 9, 695765, 227470, 91, 13343703, 330000),
    ("MCH-018", 59, 6, "84.9", "86.8", "1.9", "2.0", 3, 8, 1853890, 0, 89, 8993640, 80235000),
    ("MCH-019", 59, 6, "84.9", "88.7", "1.0", "1.0", 1, 8, 690272, 558058, 84, 9032512, 275000),
    ("MCH-020", 60, 5, "83.6", "87.3", "7.8", "3.0", 3, 9, 3450915, 0, 86, 27661870, 350000),
    ("MCH-021", 60, 6, "83.3", "92.6", "5.5", "3.0", 1, 9, 951720, 462852, 81, 31484965, 230000),
    ("MCH-022", 60, 6, "83.3", "92.6", "7.5", "2.0", 1, 9, 963000, 509866, 86, 25787742, 325000),
    ("MCH-023", 59, 6, "84.9", "86.8", "6.5", "3.0", 4, 8, 3285335, 787630, 85, 25430643, 360000),
    ("MCH-024", 59, 4, "83.6", "87.3", "1.5", "2.0", 4, 9, 2287035, 0, 91, 25611392, 305000),
    ("MCH-025", 61, 6, "81.8", "83.6", "1.7", "2.0", 3, 10, 811776, 622496, 85, 9593287, 300000),
    ("MCH-026", 59, 5, "85.2", "87.0", "1.0", "1.0", 1, 8, 552427, 330615, 48, 8289636, 355000),
    ("MCH-027", 59, 6, "84.9", "86.8", "2.1", "2.0", 3, 8, 799001, 86451, 85, 8267065, 80350000),
    ("MCH-028", 59, 6, "84.9", "88.7", "1.4", "2.0", 1, 8, 989287, 127452, 92, 8474311, 255000),
    ("MCH-029", 61, 6, "81.8", "92.7", "5.3", "3.0", 1, 10, 5385540, 0, 56, 148438073, 320000),
    ("MCH-030", 60, 5, "83.6", "92.7", "4.4", "3.0", 2, 9, 6725870, 0, 75, 150332669, 370000),
    (
        "MCH-031", 61, 6, "81.8", "90.9", "3.2", "2.0", 0, 10,
        1938000, 5422520, 38, 108306245, 255000,
    ),
    ("MCH-032", 59, 5, "83.3", "88.9", "1.2", "2.0", 2, 9, 3626490, 0, 92, 131733264, 320000),
    ("MCH-033", 60, 5, "83.6", "89.1", "7.1", "3.0", 3, 9, 1776778, 0, 63, 23234657, 435000),
    ("MCH-034", 60, 5, "83.6", "90.9", "8.7", "3.0", 2, 9, 922791, 898048, 70, 19351816, 395000),
    ("MCH-035", 60, 5, "81.8", "87.3", "4.6", "2.0", 2, 10, 1383925, 0, 84, 20850547, 290000),
    ("MCH-036", 60, 5, "81.8", "94.5", "5.3", "2.0", 1, 10, 1241700, 0, 84, 24208423, 80200000),
    ("MCH-037", 61, 5, "80.4", "89.3", "1.2", "2.0", 0, 11, 302000, 55014, 58, 4586731, 370000),
    ("MCH-038", 61, 5, "82.1", "87.5", "1.5", "2.5", 0, 10, 533000, 0, 82, 4285802, 240000),
    ("MCH-039", 59, 6, "84.9", "88.7", "1.5", "2.0", 1, 8, 829844, 70375, 65, 4494109, 400000),
    ("MCH-040", 61, 6, "81.8", "89.1", "0.9", "1.0", 1, 10, 428640, 33701, 90, 3773325, 435000),
)
# fmt: on


def _row_of(merchant: Any, channel: str) -> Any:
    return merchant.total if channel == "ALL" else merchant.by_channel[channel]


@pytest.mark.parametrize("line", F2_CHANNELS, ids=lambda line: f"{line[0]}-{line[1]}")
def test_ac7_f2_channel_rows(line: tuple[Any, ...], merchants: dict[str, Any]) -> None:
    from mra.core.measures import group_measures

    (
        mid,
        channel,
        orders,
        transit,
        match,
        money,
        deductions,
        fee,
        median,
        unpaid,
        unresolved,
        split,
        owed,
        held,
        by_age,
        oldest,
    ) = line
    row = _row_of(merchants[mid], channel)
    group = group_measures(channel, row, P)
    assert row.orders == orders
    assert row.in_transit_orders == transit
    assert percent_agrees(match, group.fully_matched.numerator, group.fully_matched.denominator)
    assert percent_agrees(money, group.money_matched.numerator, group.money_matched.denominator)
    assert row.taken.total_vnd == deductions  # neither merchant has a refunded paid order
    rate = group.total_deduction_rate
    assert percent_agrees(fee, rate.numerator, rate.denominator)
    assert median_agrees(median, group.median_half_days)
    assert row.unpaid_past_grace == unpaid
    counts = dict(row.unresolved)
    assert sum(counts.values()) == unresolved
    money_type = (
        counts[DifferenceType.LOSS] + counts[DifferenceType.EXCESS] + counts[DifferenceType.DELAY]
    )
    assert (money_type, counts[DifferenceType.BOOKKEEPING]) == split
    assert row.owed.total_vnd == owed
    assert row.held.total_vnd == held
    expected_ages = [0, 0, 0, 0]
    for bucket, amount in by_age.items():
        expected_ages[AGE_BUCKET[bucket]] = amount
    assert list(row.ageing_owed_vnd) == expected_ages
    assert row.oldest_owed_days == (oldest or None)


@pytest.mark.parametrize("line", F2_PROVIDERS, ids=lambda line: f"{line[0]}-{line[1]}")
def test_ac7_f2_provider_rows(line: tuple[Any, ...], merchants: dict[str, Any]) -> None:
    from mra.core.measures import group_measures

    mid, provider, settled, gross, deductions, fee, median = line
    row = merchants[mid].by_provider[provider]
    group = group_measures(provider, row, P)
    assert row.settled_orders == settled
    assert row.gross_receivable_vnd == gross
    assert row.deductions_taken_on_settled_vnd == deductions  # all five, on settled orders
    rate = group.total_deduction_rate
    assert percent_agrees(fee, rate.numerator, rate.denominator)
    assert median_agrees(median, group.median_half_days)


@pytest.mark.parametrize("line", F3_MERCHANTS, ids=lambda line: line[0])
def test_ac7_f3_one_line_per_merchant(line: tuple[Any, ...], merchants: dict[str, Any]) -> None:
    from mra.core.measures import group_measures

    (
        mid,
        orders,
        transit,
        match,
        money,
        fee,
        median,
        unpaid,
        unresolved,
        owed,
        held,
        oldest,
        sales,
        non_sales,
    ) = line
    merchant = merchants[mid]
    total = merchant.total
    group = group_measures("ALL", total, P)
    assert total.orders == orders
    assert total.in_transit_orders == transit
    assert percent_agrees(match, group.fully_matched.numerator, group.fully_matched.denominator)
    assert percent_agrees(money, group.money_matched.numerator, group.money_matched.denominator)
    # the study's "effective fee": every deduction over gross receivable
    rate = group.total_deduction_rate
    assert percent_agrees(fee, rate.numerator, rate.denominator)
    assert median_agrees(median, group.median_half_days)
    assert total.unpaid_past_grace == unpaid
    assert sum(count for _, count in total.unresolved) == unresolved
    assert total.owed.total_vnd == owed
    assert total.held.total_vnd == held
    assert total.oldest_owed_days == (oldest or None)
    assert merchant.credits.sales_credits_vnd == sales
    assert merchant.credits.bank_interest_vnd + merchant.credits.owner_topups_vnd == non_sales


def test_ac7_f3_covers_every_merchant_of_the_package(merchants: dict[str, Any]) -> None:
    assert sorted(merchants) == [line[0] for line in F3_MERCHANTS]
    assert len(F3_MERCHANTS) == 40


def test_ac7_the_comparison_rule_reads_the_fraction_not_the_bps() -> None:
    # 52/55 = 94.545...: the printed 94.5 agrees; the bps 9,455 would read as 94.6 if rounded again
    assert percent_agrees("94.5", 52, 55)
    assert not percent_agrees("94.6", 52, 55)
    assert percent_agrees("14.29", 24_580, 172_000)
    assert median_agrees("3.5", 7) and median_agrees("2.0", 4) and median_agrees("0.0", 0)
    assert not median_agrees("3.5", 6)


# --- AC-8: the changed definitions on MCH-011, and the low-volume lists -------------------------


def test_ac8_effective_fee_of_mch_011(merchants: dict[str, Any]) -> None:
    from mra.core.measures import Rate, group_measures

    merchant = merchants["MCH-011"]
    shopee = group_measures("SHOPEE", merchant.by_channel["SHOPEE"], P).effective_fee
    tiktok = group_measures("TIKTOK", merchant.by_channel["TIKTOK"], P).effective_fee
    total = group_measures("ALL", merchant.total, P).effective_fee
    # fee 140,370 + commission 810,730 on 9 settled orders with gross receivable 9,718,000
    assert shopee == Rate(951_100, 9_718_000, 9)
    assert shopee.bps == 979  # (20000 * 951,100 + 9,718,000) // 19,436,000
    # fee 414,520 + commission 2,086,600 on 20 settled orders, gross receivable 21,006,000
    assert tiktok == Rate(2_501_120, 21_006_000, 20)
    assert tiktok.bps == 1191
    # fee 806,258 + commission 2,897,330 on 52 settled orders, gross receivable 51,124,000
    assert total == Rate(3_703_588, 51_124_000, 52)
    assert total.bps == 724


def test_ac8_the_contract_column_is_15000_below_the_taken_one_in_penalties(
    merchants: dict[str, Any],
) -> None:
    total = merchants["MCH-011"].total
    assert total.taken.penalties_vnd == 15_000
    # the penalty fell on an order delivered by its promise
    assert total.by_contract.penalties_vnd == 0
    assert total.taken.total_vnd == 3_993_588
    assert total.by_contract.total_vnd == 3_978_588  # 3,993,588 - 15,000
    shopee = merchants["MCH-011"].by_channel["SHOPEE"]
    assert (shopee.taken.total_vnd, shopee.by_contract.total_vnd) == (1_056_100, 1_041_100)


def test_ac8_the_second_capture_fees_of_mch_011(merchants: dict[str, Any]) -> None:
    merchant = merchants["MCH-011"]
    assert merchant.by_channel["WEB"].second_capture_fees_vnd == 8_193
    assert merchant.by_provider["VNPAY"].second_capture_fees_vnd == 8_193
    assert merchant.total.second_capture_fees_vnd == 8_193
    assert sum(row.second_capture_fees_vnd for row in merchant.by_channel.values()) == 8_193


def test_ac8_the_held_ageing_of_mch_011(merchants: dict[str, Any]) -> None:
    total = merchants["MCH-011"].total
    assert total.ageing_held_vnd == (0, 0, 1_720_047, 0)
    assert total.oldest_held_days == 78
    assert total.held.total_vnd == 1_720_047


def test_ac8_the_period_cost_sits_on_the_provider_row_and_the_total(
    merchants: dict[str, Any],
) -> None:
    merchant = merchants["MCH-011"]
    assert merchant.by_provider["SHOPEE"].period_costs_vnd == 1_800_000
    assert merchant.total.period_costs_vnd == 1_800_000
    assert [key for key, row in merchant.by_provider.items() if row.period_costs_vnd] == ["SHOPEE"]
    assert all(row.period_costs_vnd == 0 for row in merchant.by_channel.values())


def _low_volume(merchant: Any, rows: Any) -> list[str]:
    from mra.core.measures import group_measures

    return sorted(key for key, row in rows.items() if group_measures(key, row, P).low_volume)


def test_ac8_low_volume_lists_of_mch_018(merchants: dict[str, Any]) -> None:
    merchant = merchants["MCH-018"]
    assert _low_volume(merchant, merchant.by_channel) == []
    assert _low_volume(merchant, merchant.by_provider) == [
        "BANK_TRANSFER",
        "CASH",
        "GHN",
        "GHTK",
        "VNPAY",
        "ZALOPAY",
    ]


def test_ac8_low_volume_lists_of_mch_011(merchants: dict[str, Any]) -> None:
    merchant = merchants["MCH-011"]
    assert _low_volume(merchant, merchant.by_channel) == []
    assert _low_volume(merchant, merchant.by_provider) == [
        "BANK_TRANSFER",
        "GHN",
        "JNT",
        "ONEPAY",
        "VNPAY",
        "ZALOPAY",
    ]
