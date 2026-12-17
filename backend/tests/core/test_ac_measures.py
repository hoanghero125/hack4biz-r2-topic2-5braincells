"""The Analyze measures on the mini data set (`tests/fixtures/mini/`, its README lists every order).

Every expectation is a literal worked out by hand from the README's order table and the data
files, with the arithmetic beside it. Nothing is computed with the module under test.

Calendar used for the ages: the cut-off is 2 December 2026; from 8 September to 2 December is 85
days (22 left in September, 31 in October, 30 in November, 2 in December).

The module under test is imported inside each test or fixture, so that each test stands alone.
"""

import dataclasses
import itertools
from datetime import date
from typing import Any

import pytest

from mra.core.bank_lines import SALE_LINE, BankLineKind
from mra.core.classify import CATALOGUE_CODES
from mra.core.entitlement import MoneyLabel
from mra.core.forecast import BlankReason, Forecast
from mra.core.params import DEFAULT_PARAMS, Param
from mra.core.pipeline import MerchantFinding, MerchantFindingKind
from mra.core.records import (
    BankLineId,
    OrderId,
    PaymentId,
    SettlementId,
    SettlementLineId,
)
from mra.core.sizing import DifferenceType
from tests.core.measures_support import (
    P,
    field_differences,
    mini_run,
    mini_scope,
    structural_sum,
    with_assessment,
    with_evidence,
)
from tests.core.test_ac_money import core_sources

# --- AC-1: the pure helpers -----------------------------------------------------------------------


def test_ac1_ratio_bps_examples() -> None:
    from mra.core.measures import ratio_bps

    assert ratio_bps(45, 53) == 8491  # (20000 * 45 + 53) // 106 = 900,053 // 106 = 8,491
    assert ratio_bps(1, 16000) == 1  # (20000 + 16000) // 32000 = 1: 0.625 bps rounds up
    assert ratio_bps(1, 3) == 3333  # (20000 + 3) // 6
    assert ratio_bps(2, 3) == 6667  # (40000 + 3) // 6
    assert ratio_bps(5, 0) is None


def test_ac1_ratio_bps_rounds_half_up_and_keeps_zero() -> None:
    from mra.core.measures import ratio_bps

    assert ratio_bps(1, 20000) == 1  # exactly 0.5 bps: (20000 + 20000) // 40000 = 1
    assert ratio_bps(1, 40000) == 0  # 0.25 bps: (20000 + 40000) // 80000 = 0
    assert ratio_bps(0, 7) == 0
    assert ratio_bps(7, 7) == 10000


def test_ac1_median_half_days_examples() -> None:
    from mra.core.measures import median_half_days

    assert median_half_days(((1, 1), (2, 1), (3, 1))) == 4  # values 1, 2, 3: 2 + 2
    assert median_half_days(((1, 1), (2, 1))) == 3  # values 1, 2: 1 + 2
    assert median_half_days(((-2, 1), (1, 1))) == -1  # values -2, 1: -2 + 1
    assert median_half_days(()) is None


def test_ac1_median_half_days_reads_the_counts() -> None:
    from mra.core.measures import median_half_days

    assert median_half_days(((1, 2), (4, 1))) == 2  # values 1, 1, 4: the middle one is 1
    assert median_half_days(((1, 12), (2, 4), (4, 2))) == 2  # 18 values, 9th and 10th are 1 and 1
    assert median_half_days(((0, 1), (3, 1))) == 3  # values 0, 3: 0 + 3


def test_ac1_half_days_text_examples() -> None:
    from mra.core.measures import half_days_text

    assert half_days_text(3) == "1.5"
    assert half_days_text(4) == "2.0"
    assert half_days_text(0) == "0.0"
    assert half_days_text(-1) == "-0.5"
    assert half_days_text(-4) == "-2.0"
    assert half_days_text(23) == "11.5"


def test_ac1_ageing_bucket_boundaries() -> None:
    from mra.core.measures import ageing_bucket

    assert [ageing_bucket(age, P) for age in (-3, 0, 30)] == [0, 0, 0]
    assert [ageing_bucket(age, P) for age in (31, 60)] == [1, 1]
    assert [ageing_bucket(age, P) for age in (61, 90)] == [2, 2]
    assert [ageing_bucket(age, P) for age in (91, 400)] == [3, 3]


def test_ac1_exposure_part_takes_the_first_label_in_the_order_of_the_parts() -> None:
    from mra.core.measures import ExposurePart, exposure_part

    # conflicting evidence, then projected, then assumed card rail, then reporting convention
    ranked = [
        (MoneyLabel.CONFLICTING_EVIDENCE, ExposurePart.CONFLICTING_EVIDENCE),
        (MoneyLabel.PROJECTION, ExposurePart.PROJECTED),
        (MoneyLabel.ASSUMED_CARD_RAIL, ExposurePart.ASSUMED_CARD_RAIL),
        (MoneyLabel.REPORTING_CONVENTION, ExposurePart.REPORTING_CONVENTION),
    ]
    for (first, part), (second, _) in itertools.combinations(ranked, 2):
        assert exposure_part([first, second]) is part
        assert exposure_part([second, first]) is part
    for label, part in ranked:
        assert exposure_part([label]) is part


def test_ac1_exposure_part_is_contractual_for_no_label_of_the_four() -> None:
    from mra.core.measures import ExposurePart, exposure_part

    assert exposure_part([]) is ExposurePart.CONTRACTUAL
    assert exposure_part([MoneyLabel.CAUSE_PENDING]) is ExposurePart.CONTRACTUAL
    assert exposure_part([MoneyLabel.NOT_YET_ASSESSED]) is ExposurePart.CONTRACTUAL


def test_ac1_a_rate_gives_bps_and_marks_its_own_low_volume() -> None:
    from mra.core.measures import Rate

    assert Rate(45, 53, 53).bps == 8491
    assert Rate(0, 0, 0).bps is None
    assert Rate(3, 4, 4).low_volume(P)  # a sample of 4 is below the minimum of 5
    assert not Rate(3, 5, 5).low_volume(P)
    assert Rate(3, 4, 9).low_volume(P) is False  # the flag follows the sample, not the denominator


def test_ac1_parts_and_deductions_totals() -> None:
    from mra.core.measures import Deductions, Parts

    assert Parts(1, 20, 300, 4000, 50000).total_vnd == 54321
    # the five types, not the assumed-rail part
    assert Deductions(1, 20, 300, 4000, 50000, 99).total_vnd == 54321


def test_ac1_the_provider_keys_for_no_payment_and_for_several() -> None:
    from mra.core.measures import DEDUCTION_LINE_TYPES, NO_PAYMENT, SEVERAL_PROVIDERS

    assert NO_PAYMENT == "NO_PAYMENT"
    assert SEVERAL_PROVIDERS == "SEVERAL_PROVIDERS"
    assert DEDUCTION_LINE_TYPES == (
        "payment_fee",
        "commission",
        "withholding",
        "shipping_fee",
        "penalty",
    )


def test_ac1_order_provider_reads_the_capture_used_else_the_payments() -> None:
    from mra.core.measures import order_provider

    a, b, c = (mini_scope(m) for m in ("MCH-A", "MCH-B", "MCH-C"))
    run_a, run_b, run_c = (mini_run(m) for m in ("MCH-A", "MCH-B", "MCH-C"))
    assert order_provider(a, run_a.evidence[OrderId("ORD-0001")]) == "VIETQR"  # its capture
    # two captures, both VNPAY
    assert order_provider(a, run_a.evidence[OrderId("ORD-0008")]) == "VNPAY"
    # ORD-0041: OMS says paid, no payment by its reference
    assert order_provider(b, run_b.evidence[OrderId("ORD-0041")]) == "NO_PAYMENT"
    # ORD-0036: the payment is linked to it by the OMS, but its reference names ORD-0037
    assert order_provider(b, run_b.evidence[OrderId("ORD-0036")]) == "NO_PAYMENT"
    # ORD-0037: the gateway reference names it, the payment is VIETQR
    assert order_provider(b, run_b.evidence[OrderId("ORD-0037")]) == "VIETQR"
    # ORD-0042: only a failed payment, still a payment of VIETQR
    assert order_provider(b, run_b.evidence[OrderId("ORD-0042")]) == "VIETQR"
    # ORD-0051: a pending bank transfer, no capture
    assert order_provider(c, run_c.evidence[OrderId("ORD-0051")]) == "BANK_TRANSFER"


def test_ac1_empty_totals_and_combine_of_nothing() -> None:
    from mra.core.measures import combine, empty_totals

    empty = empty_totals(P)
    assert combine([], P) == empty
    assert empty.orders == 0 and empty.due_orders == 0 and empty.paid_orders == 0
    assert empty.paid_days == ()
    assert [kind for kind, _ in empty.unresolved] == [
        DifferenceType.LOSS,
        DifferenceType.EXCESS,
        DifferenceType.BOOKKEEPING,
        DifferenceType.DELAY,
    ]
    assert all(count == 0 for _, count in empty.unresolved)
    assert empty.ageing_owed_vnd == (0, 0, 0, 0)  # len(ageing_bucket_upper_days) + 1 places
    assert empty.ageing_held_vnd == (0, 0, 0, 0)
    assert empty.oldest_owed_days is None and empty.oldest_held_days is None
    assert empty.owed.total_vnd == 0 and empty.held.total_vnd == 0


def test_ac1_a_group_without_orders_has_no_rate_and_no_median() -> None:
    from mra.core.measures import empty_totals, group_measures

    group = group_measures("NONE", empty_totals(P), P)
    assert group.fully_matched.bps is None and group.money_matched.bps is None
    assert group.effective_fee.bps is None and group.total_deduction_rate.bps is None
    assert group.on_time.bps is None
    assert group.median_half_days is None and group.max_days is None
    assert group.low_volume is True  # settled orders 0 is below 5
    assert group.contract_fee_assumed_card_rail is False
    assert [bucket.from_days for bucket in group.ageing] == [0, 31, 61, 91]
    assert [bucket.to_days for bucket in group.ageing] == [30, 60, 90, None]


def test_ac1_sum_credits_adds_every_figure() -> None:
    from mra.core.measures import Credits, sum_credits

    one = Credits(1, 2, 3, 4, 5, 6)
    two = Credits(10, 20, 30, 40, 50, 60)
    assert sum_credits([one, two]) == Credits(11, 22, 33, 44, 55, 66)
    assert sum_credits([]) == Credits(0, 0, 0, 0, 0, 0)


# --- AC-2: MCH-A, field by field ----------------------------------------------------------------
#
# MCH-A holds ORD-0001 to ORD-0026: channels POS, SHOPEE and WEB; providers CASH, MOMO, SHOPEE,
# VIETQR and VNPAY. Difference types by the README: NONE on 0001-0007, 0020-0023, 0025, 0026 (13);
# BOOKKEEPING on 0009-0012, 0018 (5); LOSS on 0013, 0014, 0019, 0024 (4); EXCESS on 0008, 0016,
# 0017 (3); DELAY on 0015 (1).


@pytest.fixture(scope="module")
def a_measures() -> Any:
    from mra.core.measures import merchant_measures

    return merchant_measures(mini_scope("MCH-A"), mini_run("MCH-A"), P)


@pytest.fixture(scope="module")
def a_group(a_measures: Any) -> Any:
    from mra.core.measures import group_measures

    return group_measures("ALL", a_measures.total, P)


def test_ac2_a_orders_in_transit_not_assessed_and_due(a_measures: Any) -> None:
    total = a_measures.total
    assert a_measures.merchant_id == "MCH-A"
    assert total.orders == 26
    assert total.in_transit_orders == 1  # ORD-0015 only (ORD-0014 is a hold past its date: LOSS)
    assert total.not_assessed_orders == 0
    assert total.due_orders == 25  # 26 - 1 - 0


def test_ac2_a_fully_and_money_matched(a_measures: Any, a_group: Any) -> None:
    from mra.core.measures import Rate

    assert a_measures.total.fully_matched_orders == 13  # the 13 NONE orders, all due
    # 13 + 5 bookkeeping orders (0009, 0010, 0011, 0012, 0018), none with conflicting evidence
    assert a_measures.total.money_matched_orders == 18
    assert a_group.fully_matched == Rate(13, 25, 25)
    assert a_group.money_matched == Rate(18, 25, 25)
    assert a_group.fully_matched.bps == 5200  # 13/25
    assert a_group.money_matched.bps == 7200  # 18/25


def test_ac2_a_deductions_as_taken(a_measures: Any) -> None:
    from mra.core.measures import Deductions

    # 18 paid orders: fee 0 + 0 + 3,750 + 3,000 + 3,300 + 4,500 + 1,056 + 2,640 + 6,000 + 2,200
    #   + 0 + 0 + 1,320 + 1,760 + 3,000 + 3,750 + 3,750 + 1,500 = 41,526
    # commission 22,400 + 16,000 + 16,000 + 20,000 + 20,000 + 8,000 = 102,400
    # withholding 4,200 + 3,000 + 3,000 + 3,750 + 3,750 + 1,500 = 19,200; shipping 15,000 (0003)
    # penalties 15,000 on 0019 and 15,000 on 0020 = 30,000
    assert a_measures.total.taken == Deductions(41_526, 102_400, 19_200, 15_000, 30_000, 0)
    # 41,526 + 102,400 + 19,200 + 15,000 + 30,000
    assert a_measures.total.taken.total_vnd == 208_126


def test_ac2_a_deductions_as_the_contract_says(a_measures: Any) -> None:
    from mra.core.measures import Deductions

    # fee, commission, withholding and shipping equal what was taken; the penalty on 0019 (delivered
    # 10:40 against a promise of 11:00) is not contractual, the one on 0020 (delivered 13:00 against
    # 11:00) is: 15,000. No order is priced on the assumed card rail.
    assert a_measures.total.by_contract == Deductions(41_526, 102_400, 19_200, 15_000, 15_000, 0)
    assert a_measures.total.by_contract.total_vnd == 193_126  # 41,526 + 102,400 + 19,200 + 30,000


def test_ac2_a_second_capture_other_and_period_costs(a_measures: Any) -> None:
    total = a_measures.total
    assert total.second_capture_fees_vnd == 4_400  # ORD-0008 2,640 + ORD-0017 1,760
    assert total.other_deductions_vnd == 0
    assert total.period_costs_vnd == 50_000  # the one adjustment line of the SHOPEE batch, -50,000


def test_ac2_a_settled_orders_and_the_fee_rates(a_measures: Any, a_group: Any) -> None:
    from mra.core.measures import Rate

    total = a_measures.total
    # 18 paid less ORD-0011 (a refund line) and ORD-0012 (a completed refund): 16 settled
    assert total.settled_orders == 16
    # 200 + 95 + 310 + 200 + 300 + 300 + 120 + 300 + 400 + 250 + 150 + 200 + 200 + 250 + 250 + 100
    # (thousand); ORD-0003 is 280,000 basis + 30,000 platform subsidy
    assert total.gross_receivable_vnd == 3_625_000
    assert total.fee_taken_vnd == 143_926  # 41,526 + 102,400
    assert total.fee_by_contract_vnd == 143_926
    assert total.deductions_taken_on_settled_vnd == 208_126  # ORD-0011 and 0012 took nothing
    assert total.settled_on_assumed_card_rail == 0
    assert a_group.effective_fee == Rate(143_926, 3_625_000, 16)
    assert a_group.contract_fee == Rate(143_926, 3_625_000, 16)
    assert a_group.total_deduction_rate == Rate(208_126, 3_625_000, 16)
    assert a_group.effective_fee.bps == 397  # (20000 * 143,926 + 3,625,000) // 7,250,000
    assert a_group.total_deduction_rate.bps == 574  # (20000 * 208,126 + 3,625,000) // 7,250,000
    assert a_group.contract_fee_assumed_card_rail is False
    assert a_group.low_volume is False  # 16 settled orders


def test_ac2_a_settlement_speed_and_on_time(a_measures: Any, a_group: Any) -> None:
    from mra.core.measures import Rate

    total = a_measures.total
    # days from the capture's local date to the payout: 12 orders 1 day (0001, 0002, 0005-0012,
    # 0016, 0017), 4 orders 2 days (0003, 0004, 0018, 0021), 2 orders 4 days (0019, 0020: the
    # payout follows a weekend)
    assert total.paid_days == ((1, 12), (2, 4), (4, 2))
    assert total.paid_orders == 18
    assert a_group.median_half_days == 2  # 18 values: the 9th and 10th are 1 and 1
    assert a_group.max_days == 4
    # every paid order was paid by its expected date; ORD-0014 (a hold past its projected date) is
    # the one unpaid past grace
    assert total.paid_on_time == 18
    assert total.unpaid_past_grace == 1
    assert a_group.on_time == Rate(18, 19, 19)


def test_ac2_a_unresolved_by_type(a_measures: Any) -> None:
    assert a_measures.total.unresolved == (
        (DifferenceType.LOSS, 4),  # 0013, 0014, 0019, 0024
        (DifferenceType.EXCESS, 3),  # 0008, 0016, 0017
        (DifferenceType.BOOKKEEPING, 5),  # 0009, 0010, 0011, 0012, 0018
        (DifferenceType.DELAY, 0),  # 0015 is inside its window and not an exception
    )


def test_ac2_a_owed_and_held_with_their_parts(a_measures: Any) -> None:
    from mra.core.measures import Parts

    # owed 60,000 (0013) + 178,020 (0014, a projection) + 15,000 (0019) + 30,000 (0024, the
    # drawer's shortage by convention) = 283,020
    assert a_measures.total.owed == Parts(75_000, 178_020, 0, 0, 30_000)
    # held 297,360 (0008) + 148,680 (0016) + 396,480 (0017) = 842,520, all contractual
    assert a_measures.total.held == Parts(842_520, 0, 0, 0, 0)
    assert a_measures.total.owed.total_vnd == 283_020
    assert a_measures.total.held.total_vnd == 842_520


def test_ac2_a_ageing(a_measures: Any, a_group: Any) -> None:
    from mra.core.measures import AgeingBucket

    total = a_measures.total
    # owed: 0013 from its partial payment's date, 8 Sep: 85; 0014 from the projected date 9 Sep: 84;
    # 0019 from its payout, 14 Sep: 79; 0024 from the counted day 8 Sep: 85
    assert total.ageing_owed_vnd == (0, 0, 283_020, 0)
    assert total.oldest_owed_days == 85
    # held: 0008 from its payout 9 Sep: 84; 0016 from its cancellation 10 Sep: 83; 0017 from its
    # latest payout 11 Sep: 82
    assert total.ageing_held_vnd == (0, 0, 842_520, 0)
    assert total.oldest_held_days == 84
    assert a_group.ageing == (
        AgeingBucket(0, 30, 0, 0),
        AgeingBucket(31, 60, 0, 0),
        AgeingBucket(61, 90, 283_020, 842_520),
        AgeingBucket(91, None, 0, 0),
    )


def test_ac2_a_earned_and_received(a_measures: Any) -> None:
    from mra.core.measures import Parts

    # earned: 0001 200,000; 0002 95,000; 0003 264,650; 0004 178,000; 0005 296,700; 0006 295,500;
    # 0007 118,944; 0008 297,360; 0009 394,000; 0010 247,800; 0011 0; 0012 60,000; 0013 200,000;
    # 0014 178,020; 0015 218,064; 0016 0; 0017 0; 0018 178,000; 0019 222,500; 0020 207,500;
    # 0021 89,000; 0022 80,000; 0023 120,000; 0024 320,000 (the day's expected cash); 0025 50,000;
    # 0026 70,000 = 4,381,038
    # projected: 0014 and 0015 = 178,020 + 218,064 = 396,084; reporting convention: 0024 = 320,000
    assert a_measures.total.earned == Parts(3_664_954, 396_084, 0, 0, 320_000)
    assert a_measures.total.earned.total_vnd == 4_381_038
    # received: 200,000 + 95,000 + 264,650 + 178,000 + 296,700 + 295,500 + 118,944 + 594,720
    #   + 394,000 + 247,800 + 0 + 60,000 + 140,000 + 0 + 0 + 148,680 + 396,480 + 178,000 + 207,500
    #   + 207,500 + 89,000 + 80,000 + 120,000 + 290,000 (the day's counted cash) + 50,000 + 70,000
    assert a_measures.total.received_vnd == 4_722_474


def test_ac2_a_the_four_piles(a_measures: Any) -> None:
    from mra.core.measures import Parts, Pile

    total = a_measures.total
    # matched: the 13 NONE orders, the money received on them: 200,000 + 95,000 + 264,650 + 178,000
    #   + 296,700 + 295,500 + 118,944 + 207,500 + 89,000 + 80,000 + 120,000 + 50,000 + 70,000
    assert total.matched == Pile(13, Parts(2_065_294, 0, 0, 0, 0))
    # on the way: ORD-0015, entitlement 218,064 - received 0 - exposure 0, a projection
    assert total.on_the_way == Pile(1, Parts(0, 218_064, 0, 0, 0))
    # needs action: 12 orders, owed 283,020 + held 842,520 = 1,125,540, never netted
    assert total.needs_action == Pile(12, Parts(917_520, 178_020, 0, 0, 30_000))
    assert total.not_assessed == Pile(0, Parts(0, 0, 0, 0, 0))
    assert total.orders == 13 + 1 + 12 + 0
    # earned - received = owed - held + on the way: 4,381,038 - 4,722,474 = -341,436
    #   = 283,020 - 842,520 + 218,064
    assert total.earned.total_vnd - total.received_vnd == -341_436


def test_ac2_a_credits(a_measures: Any) -> None:
    from mra.core.measures import Credits

    # sales: the 18 positive payout credits of MCH-A; STL-0011, the refund batch, is -120,000
    #   200,000 + 95,000 + 392,650 + 296,700 + 295,500 + 118,944 + 594,720 + 394,000 + 247,800
    #   + 120,000 + 60,000 + 140,000 + 148,680 + 396,480 + 178,000 + 207,500 + 207,500 + 89,000
    # interest 40,000 + 55,000; no top-up, no chargeback, no unexplained credit
    assert a_measures.credits == Credits(4_182_474, 120_000, 0, 95_000, 0, 0)


def test_ac2_a_channels_and_providers_are_keyed_in_ascending_order(a_measures: Any) -> None:
    assert list(a_measures.by_channel) == ["POS", "SHOPEE", "WEB"]
    assert list(a_measures.by_provider) == ["CASH", "MOMO", "SHOPEE", "VIETQR", "VNPAY"]


def _assert_shopee_row(row: Any, period_costs: int) -> None:
    from mra.core.measures import Deductions, Parts, Pile, Rate, group_measures

    group = group_measures("SHOPEE", row, P)
    # SHOPEE orders: 0003, 0004, 0018, 0019, 0020, 0021, none in transit
    counts = (row.orders, row.in_transit_orders, row.not_assessed_orders, row.due_orders)
    assert counts == (6, 0, 0, 6)
    assert group.fully_matched == Rate(4, 6, 6)  # 0003, 0004, 0020, 0021
    assert group.money_matched == Rate(5, 6, 6)  # and 0018, a bookkeeping order
    assert row.taken == Deductions(18_750, 102_400, 19_200, 15_000, 30_000, 0)
    assert row.taken.total_vnd == 185_350  # fee 3,750 + 3,000 + 3,000 + 3,750 + 3,750 + 1,500
    assert row.by_contract == Deductions(18_750, 102_400, 19_200, 15_000, 15_000, 0)
    assert row.by_contract.total_vnd == 170_350
    assert (row.second_capture_fees_vnd, row.other_deductions_vnd) == (0, 0)
    assert row.period_costs_vnd == period_costs
    # 6 settled; gross 310,000 + 200,000 + 200,000 + 250,000 + 250,000 + 100,000 = 1,310,000
    assert (row.settled_orders, row.gross_receivable_vnd) == (6, 1_310_000)
    assert group.effective_fee == Rate(121_150, 1_310_000, 6)  # 18,750 + 102,400
    assert group.effective_fee.bps == 925  # (20000 * 121,150 + 1,310,000) // 2,620,000
    assert group.contract_fee == Rate(121_150, 1_310_000, 6)
    assert group.total_deduction_rate == Rate(185_350, 1_310_000, 6)
    assert group.total_deduction_rate.bps == 1415  # (20000 * 185,350 + 1,310,000) // 2,620,000
    # days 2 (0003), 2 (0004), 2 (0018), 4 (0019), 4 (0020), 2 (0021)
    assert row.paid_days == ((2, 4), (4, 2))
    assert (group.median_half_days, group.max_days) == (4, 4)  # 2nd and 3rd of 6 are 2 and 2
    assert group.on_time == Rate(6, 6, 6) and row.unpaid_past_grace == 0
    assert row.unresolved == (
        (DifferenceType.LOSS, 1),  # 0019
        (DifferenceType.EXCESS, 0),
        (DifferenceType.BOOKKEEPING, 1),  # 0018
        (DifferenceType.DELAY, 0),
    )
    assert row.owed == Parts(15_000, 0, 0, 0, 0) and row.held == Parts(0, 0, 0, 0, 0)
    assert row.ageing_owed_vnd == (0, 0, 15_000, 0) and row.ageing_held_vnd == (0, 0, 0, 0)
    assert (row.oldest_owed_days, row.oldest_held_days) == (79, None)  # 0019 from 14 September
    # earned 264,650 + 178,000 + 178,000 + 222,500 + 207,500 + 89,000; received 264,650 + 178,000
    #   + 178,000 + 207,500 + 207,500 + 89,000
    assert row.earned == Parts(1_139_650, 0, 0, 0, 0)
    assert row.received_vnd == 1_124_650
    # matched: 264,650 + 178,000 + 207,500 + 89,000
    assert row.matched == Pile(4, Parts(739_150, 0, 0, 0, 0))
    assert row.on_the_way == Pile(0, Parts(0, 0, 0, 0, 0))
    assert row.needs_action == Pile(2, Parts(15_000, 0, 0, 0, 0))
    assert row.not_assessed == Pile(0, Parts(0, 0, 0, 0, 0))
    assert group.low_volume is False


def test_ac2_a_the_shopee_channel_row(a_measures: Any) -> None:
    _assert_shopee_row(a_measures.by_channel["SHOPEE"], period_costs=0)


def test_ac2_a_the_shopee_provider_row_holds_the_period_cost(a_measures: Any) -> None:
    # the same six orders, and the 50,000 adjustment line of the SHOPEE batch
    _assert_shopee_row(a_measures.by_provider["SHOPEE"], period_costs=50_000)


def test_ac2_a_no_channel_row_holds_a_period_cost(a_measures: Any) -> None:
    assert [row.period_costs_vnd for row in a_measures.by_channel.values()] == [0, 0, 0]


# --- AC-2: MCH-B and MCH-C ----------------------------------------------------------------------


@pytest.fixture(scope="module")
def b_measures() -> Any:
    from mra.core.measures import merchant_measures

    return merchant_measures(mini_scope("MCH-B"), mini_run("MCH-B"), P)


@pytest.fixture(scope="module")
def c_measures() -> Any:
    from mra.core.measures import merchant_measures

    return merchant_measures(mini_scope("MCH-C"), mini_run("MCH-C"), P)


def test_ac2_b_counts_rates_and_money(b_measures: Any) -> None:
    from mra.core.measures import Credits, Deductions, Parts, Rate, group_measures

    total = b_measures.total
    group = group_measures("ALL", total, P)
    # ORD-0027 to ORD-0042; in transit 0028-0031; NONE: 0027, 0034, 0035
    assert (total.orders, total.in_transit_orders, total.due_orders) == (16, 4, 12)
    assert group.fully_matched == Rate(3, 12, 12)
    # and 0040 (bookkeeping); 0037 is bookkeeping with conflicting evidence and is left out
    assert group.money_matched == Rate(4, 12, 12)
    # paid: 0027, 0034, 0035, 0037, 0038, 0039, 0040; fee 4,840 + 880 + 880 + 0 + 9,400 + 2,904
    # + 10,000 = 28,904; commission 47,500 (0040)
    assert total.taken == Deductions(28_904, 47_500, 0, 0, 0, 0)
    # the contract fee on 0038 is 4,400 (500,000 x 88 bps), not the 9,400 taken: 23,904
    assert total.by_contract == Deductions(23_904, 47_500, 0, 0, 0, 0)
    assert total.settled_orders == 7
    # 550,000 + 100,000 + 100,000 + 150,000 + 500,000 + 330,000 + 500,000
    assert total.gross_receivable_vnd == 2_230_000
    assert group.effective_fee == Rate(76_404, 2_230_000, 7)  # 28,904 + 47,500
    assert group.contract_fee == Rate(71_404, 2_230_000, 7)  # 23,904 + 47,500
    assert group.total_deduction_rate == Rate(76_404, 2_230_000, 7)
    assert total.unresolved == (
        (DifferenceType.LOSS, 7),  # 0032, 0033, 0036, 0038, 0039, 0041, 0042
        (DifferenceType.EXCESS, 0),
        (DifferenceType.BOOKKEEPING, 2),  # 0037, 0040
        (DifferenceType.DELAY, 0),
    )
    # owed 99,120 + 356,832 + 150,000 + 5,000 + 30,000 + 130,000 + 90,000 = 860,952; 0036's
    # 150,000 is the mis-linked pair's provisional exposure
    assert total.owed == Parts(710_952, 0, 0, 150_000, 0)
    assert total.held == Parts(0, 0, 0, 0, 0)
    # 0032 from 30 November (2 days); 0033 84; 0036 85; 0038 83; 0039 82; 0041 84; 0042 84
    assert total.ageing_owed_vnd == (99_120, 0, 761_832, 0)
    assert total.oldest_owed_days == 85
    # sales 545,160 + 99,120 + 99,120 + 150,000 + 490,600 + 297,096 + 442,500; interest 95,000
    assert b_measures.credits == Credits(2_123_596, 0, 0, 95_000, 5_000_000, 0)


def test_ac2_b_providers_hold_the_orders_without_a_payment_apart(b_measures: Any) -> None:
    # ORD-0036 and ORD-0041 have no payment by their reference; the others are VNPAY (0027-0035,
    # 0038, 0039: 11), VIETQR (0037 by its reference, 0042 failed: 2) and TIKTOK (0040)
    assert {key: row.orders for key, row in b_measures.by_provider.items()} == {
        "NO_PAYMENT": 2,
        "TIKTOK": 1,
        "VIETQR": 2,
        "VNPAY": 11,
    }
    assert list(b_measures.by_provider) == ["NO_PAYMENT", "TIKTOK", "VIETQR", "VNPAY"]
    assert list(b_measures.by_channel) == ["POS", "TIKTOK", "WEB"]


def test_ac2_c_counts_rates_money_and_the_assumed_card_rail(c_measures: Any) -> None:
    from mra.core.measures import Credits, Deductions, Parts, Rate, group_measures

    total = c_measures.total
    group = group_measures("ALL", total, P)
    # ORD-0043 to ORD-0055; in transit 0045 and 0054; NONE: 0044, 0047, 0055
    assert (total.orders, total.in_transit_orders, total.due_orders) == (13, 2, 11)
    assert group.fully_matched == Rate(3, 11, 11)
    assert group.money_matched == Rate(5, 11, 11)  # and 0049, 0051 (bookkeeping)
    # paid: 0044, 0046, 0047, 0048, 0049, 0050, 0055; fee 15,500 + 4,400 + 5,500 + 4,500 + 5,400
    # + 7,200 + 704 = 43,204; commission 32,000 + 24,000 = 56,000
    assert total.taken == Deductions(43_204, 56_000, 0, 0, 0, 0)
    # 0048 on the domestic card rail is 3,520 (200,000 x 176 bps), not the 4,500 charged; 0050's
    # fee is 4,200, not 7,200: 15,500 + 4,400 + 5,500 + 3,520 + 5,400 + 4,200 + 704 = 39,224
    assert total.by_contract == Deductions(39_224, 56_000, 0, 0, 0, 3_520)
    assert total.by_contract.total_vnd == 95_224
    assert total.settled_orders == 7
    # 300,000 + 250,000 + 200,000 + 200,000 + 440,000 + 320,000 + 80,000
    assert total.gross_receivable_vnd == 1_790_000
    assert total.settled_on_assumed_card_rail == 1  # ORD-0048
    assert group.contract_fee == Rate(95_224, 1_790_000, 7)
    assert group.contract_fee_assumed_card_rail is True
    assert group.effective_fee == Rate(99_204, 1_790_000, 7)  # 43,204 + 56,000
    assert total.unresolved == (
        (DifferenceType.LOSS, 6),  # 0043, 0046, 0048, 0050, 0052, 0053
        (DifferenceType.EXCESS, 0),
        (DifferenceType.BOOKKEEPING, 2),  # 0049, 0051
        (DifferenceType.DELAY, 0),
    )
    # owed 383,000 + 350,000 + 980 + 3,000 + 150,000 + 175,000 = 1,061,980; 0048's 980 rests on the
    # assumed card rail
    assert total.owed == Parts(1_061_000, 0, 980, 0, 0)
    assert total.held == Parts(0, 0, 0, 0, 0)
    # 0046 from the debit of 6 October (57 days); 0043 76, 0048 and 0050 82, 0052 and 0053 79
    assert total.ageing_owed_vnd == (0, 350_000, 711_980, 0)
    assert total.oldest_owed_days == 82
    # sales: payouts 284,500 + 245,600 + 194,500 + 195,500 + 402,600 + 288,800 + 79,296 and the
    # matched transfer of ORD-0051, 200,000; chargeback 350,000; interest 40,000 + 55,000 +
    # 150,000; other credits: the two unmatched customer credits of 175,000
    assert c_measures.credits == Credits(1_890_796, 0, 350_000, 245_000, 0, 350_000)


# --- AC-3: edges the fixture lacks, built on mini's run -----------------------------------------


def _measures_of(merchant: str, run: Any, params: Any = P) -> Any:
    from mra.core.measures import merchant_measures

    return merchant_measures(mini_scope(merchant), run, params)


_NOT_ASSESSED = {
    "difference_type": DifferenceType.NOT_ASSESSED,
    "primary": "NOT_ASSESSED",
    "entitlement_vnd": None,
    "basis": None,
    "money_received_vnd": None,
    "exposure_vnd": None,
    "labels": (MoneyLabel.NOT_YET_ASSESSED,),
    "is_exception": True,
}


def test_ac3a_a_not_assessed_order_is_counted_beside_the_rates_only() -> None:
    from mra.core.measures import Deductions, Parts, Pile, Rate, group_measures

    run = mini_run("MCH-A")
    order = OrderId("ORD-0019")  # SHOPEE, LOSS 15,000, one capture, a sale line, a 15,000 penalty
    before = run.assessments[order]
    assert before.difference_type is DifferenceType.LOSS and before.exposure_vnd == 15_000
    assert len(run.evidence[order].captures) == 1
    assert any(line.line_type == "sale" for line in run.evidence[order].payout_lines)

    total = _measures_of("MCH-A", with_assessment(run, "ORD-0019", **_NOT_ASSESSED)).total
    group = group_measures("ALL", total, P)

    assert (total.orders, total.in_transit_orders, total.not_assessed_orders) == (26, 1, 1)
    assert total.due_orders == 24  # 26 - 1 - 1
    assert group.fully_matched == Rate(13, 24, 24)
    assert group.money_matched == Rate(18, 24, 24)
    assert total.unresolved == (
        (DifferenceType.LOSS, 3),  # 0013, 0014, 0024: not 0019, though is_exception is true
        (DifferenceType.EXCESS, 3),
        (DifferenceType.BOOKKEEPING, 5),
        (DifferenceType.DELAY, 0),
    )
    # owed 283,020 - 15,000; its age leaves the buckets
    assert total.owed == Parts(60_000, 178_020, 0, 0, 30_000)
    assert total.ageing_owed_vnd == (0, 0, 268_020, 0)
    assert total.oldest_owed_days == 85
    assert total.held == Parts(842_520, 0, 0, 0, 0)
    # earned 4,381,038 - 222,500; received 4,722,474 - 207,500
    assert total.earned == Parts(3_442_454, 396_084, 0, 0, 320_000)
    assert total.received_vnd == 4_514_974
    # needs action: 1,125,540 - 15,000
    assert total.needs_action == Pile(11, Parts(902_520, 178_020, 0, 0, 30_000))
    assert total.matched == Pile(13, Parts(2_065_294, 0, 0, 0, 0))
    assert total.on_the_way == Pile(1, Parts(0, 218_064, 0, 0, 0))
    assert total.not_assessed == Pile(1, Parts(0, 0, 0, 0, 0))
    # no longer a paid or a settled order: 17 paid (the 4-day order leaves), 15 settled
    assert total.paid_days == ((1, 12), (2, 4), (4, 1))
    assert total.settled_orders == 15
    assert total.gross_receivable_vnd == 3_375_000  # 3,625,000 - 250,000
    assert group.on_time == Rate(17, 18, 18)  # 17 paid in time; ORD-0014 alone unpaid past grace
    # its deduction lines are other deductions: fee 3,750 + commission 20,000 + withholding 3,750
    # + penalty 15,000 = 42,500
    assert total.other_deductions_vnd == 42_500
    assert total.taken == Deductions(37_776, 82_400, 15_450, 15_000, 15_000, 0)
    assert total.taken.total_vnd == 165_626  # 208,126 - 42,500
    assert total.by_contract == Deductions(37_776, 82_400, 15_450, 15_000, 15_000, 0)
    assert total.second_capture_fees_vnd == 4_400
    assert total.fee_taken_vnd == 120_176  # 37,776 + 82,400
    assert total.deductions_taken_on_settled_vnd == 165_626
    assert total.earned.total_vnd - total.received_vnd == -356_436  # 268,020 - 842,520 + 218,064


def test_ac3a_the_shopee_row_of_a_not_assessed_order_holds_it_too() -> None:
    run = with_assessment(mini_run("MCH-A"), "ORD-0019", **_NOT_ASSESSED)
    row = _measures_of("MCH-A", run).by_channel["SHOPEE"]
    assert (row.orders, row.not_assessed_orders, row.due_orders) == (6, 1, 5)
    assert row.other_deductions_vnd == 42_500
    assert row.settled_orders == 5


def test_ac3b_an_assessment_marked_delay_is_counted_once_under_delay() -> None:
    from mra.core.measures import Rate, group_measures

    run = mini_run("MCH-A")
    # a partial payment: LOSS as the run has it
    assert run.assessments[OrderId("ORD-0013")].difference_type is DifferenceType.LOSS
    delayed = with_assessment(
        run, "ORD-0013", difference_type=DifferenceType.DELAY, is_exception=True
    )
    total = _measures_of("MCH-A", delayed).total
    group = group_measures("ALL", total, P)
    assert total.in_transit_orders == 2  # ORD-0015 and ORD-0013
    assert total.due_orders == 24
    assert total.unresolved == (
        (DifferenceType.LOSS, 3),
        (DifferenceType.EXCESS, 3),
        (DifferenceType.BOOKKEEPING, 5),
        (DifferenceType.DELAY, 1),  # once
    )
    assert group.fully_matched == Rate(13, 24, 24)
    assert group.money_matched == Rate(18, 24, 24)
    assert total.on_the_way.orders == 2
    assert total.needs_action.orders == 11


def test_ac3c_two_labels_put_the_exposure_in_the_conflicting_evidence_part_only() -> None:
    from mra.core.measures import Parts

    run = mini_run("MCH-A")
    both = (MoneyLabel.CONFLICTING_EVIDENCE, MoneyLabel.PROJECTION)
    assert run.assessments[OrderId("ORD-0013")].exposure_vnd == 60_000
    total = _measures_of("MCH-A", with_assessment(run, "ORD-0013", labels=both)).total
    # the 60,000 of ORD-0013 leaves the contractual part (75,000) for the conflicting one
    assert total.owed == Parts(15_000, 178_020, 0, 60_000, 30_000)
    assert total.owed.total_vnd == 283_020
    # its entitlement, 200,000, moves the same way
    assert total.earned == Parts(3_464_954, 396_084, 0, 200_000, 320_000)
    assert total.needs_action.amount == Parts(857_520, 178_020, 0, 60_000, 30_000)


def test_ac3c_a_bookkeeping_order_with_conflicting_evidence_is_not_money_matched() -> None:
    from mra.core.measures import Parts, Rate, group_measures

    run = mini_run("MCH-A")
    assert run.assessments[OrderId("ORD-0009")].difference_type is DifferenceType.BOOKKEEPING
    total = _measures_of(
        "MCH-A", with_assessment(run, "ORD-0009", labels=(MoneyLabel.CONFLICTING_EVIDENCE,))
    ).total
    group = group_measures("ALL", total, P)
    assert group.fully_matched == Rate(13, 25, 25)
    assert group.money_matched == Rate(17, 25, 25)  # 18 less ORD-0009
    assert total.earned == Parts(3_270_954, 396_084, 0, 394_000, 320_000)  # 394,000 moves


def test_ac3d_a_cause_with_no_anchor_is_aged_from_the_order_date() -> None:
    from mra.core.measures import order_totals

    run = mini_run("MCH-A")
    scope = mini_scope("MCH-A")
    # ORD-0019 (order time 10 September, payout 14 September): aged from the order date, 83 days
    pending = with_assessment(run, "ORD-0019", primary="CAUSE_PENDING")
    one = order_totals(scope, pending, OrderId("ORD-0019"), P)
    assert one.ageing_owed_vnd == (0, 0, 15_000, 0)
    assert one.oldest_owed_days == 83
    # and from its own anchor it is 79
    assert order_totals(scope, run, OrderId("ORD-0019"), P).oldest_owed_days == 79


def test_ac3d_a_missing_anchor_date_falls_back_to_the_order_date() -> None:
    from mra.core.measures import order_totals

    run = mini_run("MCH-A")
    scope = mini_scope("MCH-A")
    order = OrderId("ORD-0014")  # a hold ordered 8 September; it was never cancelled
    assert scope.orders[order].cancelled_at is None
    cancelled = with_assessment(run, "ORD-0014", primary="CANCEL_NOT_REFUNDED")
    one = order_totals(scope, cancelled, order, P)
    assert one.oldest_owed_days == 85  # from 8 September
    # from its anchor, the projected date of 9 September, it is 84
    assert order_totals(scope, run, order, P).oldest_owed_days == 84


def test_ac3e_a_later_cutoff_given_to_the_measures_only_ages_the_same_money() -> None:
    from mra.core.measures import Parts

    later = dataclasses.replace(
        DEFAULT_PARAMS,
        cutoff_date=dataclasses.replace(DEFAULT_PARAMS.cutoff_date, value=date(2027, 1, 7)),
    )
    assert later.cutoff_date.value == date(2027, 1, 7)  # 36 days after 2 December
    total = _measures_of("MCH-A", mini_run("MCH-A"), later).total
    # every age grows by 36: held 84, 83, 82 -> 120, 119, 118; owed 85, 84, 79, 85 -> 121 ... 115
    assert total.ageing_held_vnd == (0, 0, 0, 842_520)
    assert total.oldest_held_days == 120
    assert total.ageing_owed_vnd == (0, 0, 0, 283_020)
    assert total.oldest_owed_days == 121
    assert total.owed == Parts(75_000, 178_020, 0, 0, 30_000)
    assert total.held == Parts(842_520, 0, 0, 0, 0)


def _b_orders_without_payment() -> Any:
    from mra.core.measures import merchant_measures

    scope = mini_scope("MCH-B")
    run = mini_run("MCH-B")
    ev = run.evidence[OrderId("ORD-0041")]
    assert ev.payments == () and ev.forecast.capture_payment_id is None  # no payment, no capture
    assert merchant_measures(scope, run, P).by_provider["NO_PAYMENT"].orders == 2
    return scope, run


def test_ac3f_two_payments_of_two_providers_move_the_order_to_several_providers() -> None:
    from mra.core.measures import merchant_measures

    scope, run = _b_orders_without_payment()
    first = next(p for p in scope.payments if p.provider_code == "VNPAY")
    second = next(p for p in scope.payments if p.provider_code == "TIKTOK")
    changed = with_evidence(run, "ORD-0041", payments=(first, second))
    rows = merchant_measures(scope, changed, P).by_provider
    assert rows["NO_PAYMENT"].orders == 1  # ORD-0036 stays
    assert rows["SEVERAL_PROVIDERS"].orders == 1
    assert rows["VNPAY"].orders == 11 and rows["TIKTOK"].orders == 1 and rows["VIETQR"].orders == 2
    assert sum(row.orders for row in rows.values()) == 16


def test_ac3f_one_payment_moves_the_order_to_the_provider_of_that_payment() -> None:
    from mra.core.measures import merchant_measures

    scope, run = _b_orders_without_payment()
    first = next(p for p in scope.payments if p.provider_code == "VNPAY")
    changed = with_evidence(run, "ORD-0041", payments=(first,))
    rows = merchant_measures(scope, changed, P).by_provider
    assert rows["NO_PAYMENT"].orders == 1
    assert rows["VNPAY"].orders == 12  # 11 and ORD-0041
    assert "SEVERAL_PROVIDERS" not in rows


def test_ac3g_an_order_without_its_sale_lines_is_not_paid_and_its_deductions_move() -> None:
    from mra.core.measures import Deductions, Rate, group_measures

    run = mini_run("MCH-A")
    ev = run.evidence[OrderId("ORD-0003")]  # SHOPEE: sale 280,000, subsidy 30,000, four deductions
    assert any(line.line_type == "sale" for line in ev.payout_lines)
    lines = tuple(line for line in ev.payout_lines if line.line_type != "sale")
    total = _measures_of("MCH-A", with_evidence(run, "ORD-0003", payout_lines=lines)).total
    group = group_measures("ALL", total, P)
    # fee 3,750 + commission 22,400 + withholding 4,200 + shipping 15,000 = 45,350; the subsidy is a
    # credit, not a deduction
    assert total.other_deductions_vnd == 45_350
    assert total.taken == Deductions(37_776, 80_000, 15_000, 0, 30_000, 0)
    assert total.taken.total_vnd == 162_776  # 208,126 - 45,350
    assert total.by_contract == Deductions(37_776, 80_000, 15_000, 0, 15_000, 0)
    assert total.by_contract.total_vnd == 147_776  # 193,126 - 45,350
    assert total.paid_days == ((1, 12), (2, 3), (4, 2))
    assert total.settled_orders == 15
    assert total.gross_receivable_vnd == 3_315_000  # 3,625,000 - 310,000
    # its window is closed and no sale line was paid: unpaid past grace, with ORD-0014
    assert total.unpaid_past_grace == 2
    assert group.on_time == Rate(17, 19, 19)


def test_ac3h_a_payout_credit_naming_no_payout_is_an_other_credit() -> None:
    from mra.core.measures import Credits

    run = mini_run("MCH-A")
    olds = [
        line
        for line in run.bank_lines
        if line.kind is BankLineKind.PAYOUT and line.amount_vnd == 394_000  # STL-0008, ORD-0009
    ]
    assert len(olds) == 1 and olds[0].settlement_id is not None
    old = olds[0]
    new = dataclasses.replace(old, settlement_id=None)
    unexplained = MerchantFinding(
        MerchantFindingKind.UNEXPLAINED,
        "bank_statement",
        str(old.statement_line_id),
        old.amount_vnd,
        old.booking_date,
    )
    changed = dataclasses.replace(
        run,
        bank_lines=tuple(new if line is old else line for line in run.bank_lines),
        merchant_findings=run.merchant_findings + (unexplained,),
    )
    # sales 4,182,474 - 394,000; other credits 0 + 394,000; nothing else moves
    credits = _measures_of("MCH-A", changed).credits
    assert credits == Credits(3_788_474, 120_000, 0, 95_000, 0, 394_000)


def _blank_forecast_run() -> tuple[Any, Any]:
    run = mini_run("MCH-A")
    order = OrderId("ORD-0008")
    ev = run.evidence[order]
    # two VNPAY captures, PAY-0008 the capture used, each paid out on 9 September with a sale line
    # of 300,000 and a payment fee line of -2,640
    assert len(ev.captures) == 2 and ev.forecast.capture_payment_id is not None
    blank = Forecast(
        order_id=order,
        capture_payment_id=None,
        contract_id=None,
        fees=None,
        contractual_net_vnd=None,
        expected_payout_date=None,
        grace_ends=None,
        inside_window=None,
        reason=BlankReason.NO_CAPTURE,
        labels=(),
    )
    return run, with_evidence(run, "ORD-0008", forecast=blank)


def test_ac3i_with_no_capture_used_both_captures_fee_lines_are_other_deductions() -> None:
    from mra.core.measures import Deductions, Rate, group_measures

    _, changed = _blank_forecast_run()
    total = _measures_of("MCH-A", changed).total
    group = group_measures("ALL", total, P)
    assert total.second_capture_fees_vnd == 1_760  # 4,400 - 2,640: ORD-0017's alone
    assert total.other_deductions_vnd == 5_280  # 2,640 + 2,640
    assert total.taken == Deductions(38_886, 102_400, 19_200, 15_000, 30_000, 0)  # 41,526 - 2,640
    assert total.taken.total_vnd == 205_486  # 208,126 - 2,640
    assert total.by_contract == Deductions(38_886, 102_400, 19_200, 15_000, 15_000, 0)
    assert total.by_contract.total_vnd == 190_486  # 193,126 - 2,640
    assert total.paid_days == ((1, 11), (2, 4), (4, 2))
    assert total.paid_orders == 17 and total.settled_orders == 15
    assert total.gross_receivable_vnd == 3_325_000  # 3,625,000 - 300,000
    assert group.effective_fee == Rate(141_286, 3_325_000, 15)  # 143,926 - 2,640
    assert group.effective_fee.bps == 425  # (20000 * 141,286 + 3,325,000) // 6,650,000
    assert group.contract_fee == Rate(141_286, 3_325_000, 15)
    assert group.total_deduction_rate == Rate(205_486, 3_325_000, 15)  # 208,126 - 2,640
    assert group.on_time == Rate(17, 18, 18)  # the unpaid past grace stays 1
    assert total.unpaid_past_grace == 1
    assert (group.median_half_days, group.max_days) == (2, 4)


def test_ac3i_nothing_else_moves_with_the_blank_forecast() -> None:
    run, changed = _blank_forecast_run()
    before = _measures_of("MCH-A", run).total
    after = _measures_of("MCH-A", changed).total
    moved = set(field_differences(before, after))
    assert moved == {
        "taken",
        "by_contract",
        "second_capture_fees_vnd",
        "other_deductions_vnd",
        "settled_orders",
        "gross_receivable_vnd",
        "fee_taken_vnd",
        "fee_by_contract_vnd",
        "deductions_taken_on_settled_vnd",
        "paid_days",
        "paid_on_time",
    }


def test_ac3i_the_pos_and_vnpay_rows_move_by_the_same_differences() -> None:
    from mra.core.measures import Rate, group_measures

    _, changed = _blank_forecast_run()
    measures = _measures_of("MCH-A", changed)
    pos = measures.by_channel["POS"]
    # POS before: 11 paid, 9 settled, gross 2,220,000, payment fee 22,776, on time 11 of 12
    assert pos.taken.payment_fee_vnd == 20_136  # 22,776 - 2,640
    assert (pos.paid_orders, pos.settled_orders, pos.gross_receivable_vnd) == (10, 8, 1_920_000)
    assert (pos.second_capture_fees_vnd, pos.other_deductions_vnd) == (1_760, 5_280)
    assert group_measures("POS", pos, P).on_time == Rate(10, 11, 11)
    vnpay = measures.by_provider["VNPAY"]
    # VNPAY before: 5 paid, 5 settled, gross 1,020,000, payment fee 8,976, on time 5 of 5; the order
    # stays under VNPAY: both its payments are VNPAY
    assert vnpay.orders == 6
    assert vnpay.taken.payment_fee_vnd == 6_336  # 8,976 - 2,640
    assert (vnpay.paid_orders, vnpay.settled_orders, vnpay.gross_receivable_vnd) == (4, 4, 720_000)
    assert (vnpay.second_capture_fees_vnd, vnpay.other_deductions_vnd) == (1_760, 5_280)
    assert group_measures("VNPAY", vnpay, P).on_time == Rate(4, 4, 4)


def test_ac3i_the_order_itself_shows_the_identity_of_every_deduction_line() -> None:
    from mra.core.measures import order_totals

    _, changed = _blank_forecast_run()
    one = order_totals(mini_scope("MCH-A"), changed, OrderId("ORD-0008"), P)
    # the negated deduction lines of the order, 5,280, are 0 taken + 0 second capture + 5,280 other
    figures = (one.taken.total_vnd, one.second_capture_fees_vnd, one.other_deductions_vnd)
    assert figures == (0, 0, 5_280)


def _age_of(order: str, run: Any, merchant: str, params: Any = P) -> Any:
    from mra.core.measures import order_totals

    return order_totals(mini_scope(merchant), run, OrderId(order), params)


def test_ac3j_a_duplicate_capture_is_aged_from_its_latest_payout() -> None:
    run = mini_run("MCH-A")
    scope = mini_scope("MCH-A")
    ev = run.evidence[OrderId("ORD-0008")]
    # two sale lines of 300,000, both in STL-0007 (9 September); the second capture's line
    # (TXN-0009) is moved to STL-0011 (11 September)
    sales = [line for line in ev.payout_lines if line.line_type == SALE_LINE]
    assert [(line.provider_txn_id, line.settlement_id) for line in sales] == [
        ("TXN-0008", "STL-0007"),
        ("TXN-0009", "STL-0007"),
    ]
    assert scope.settlements[SettlementId("STL-0007")].settlement_date == date(2026, 9, 9)
    assert scope.settlements[SettlementId("STL-0011")].settlement_date == date(2026, 9, 11)
    moved = tuple(
        dataclasses.replace(line, settlement_id=SettlementId("STL-0011"))
        if line is sales[1]
        else line
        for line in ev.payout_lines
    )
    one = _age_of("ORD-0008", with_evidence(run, "ORD-0008", payout_lines=moved), "MCH-A")
    # the latest payout is 11 September: 2 December less 11 September is 19 + 31 + 30 + 2 = 82 days
    # (the earliest, 9 September, would give 84)
    assert one.oldest_held_days == 82
    assert one.ageing_held_vnd == (0, 0, 297_360, 0)


def test_ac3j_a_chargeback_is_aged_from_its_earliest_debit() -> None:
    from mra.core.evidence import BankLineFact

    run = mini_run("MCH-C")
    ev = run.evidence[OrderId("ORD-0046")]
    assert [d.booking_date for d in ev.tied_bank_debits] == [date(2026, 10, 6)]
    later = dataclasses.replace(
        ev.tied_bank_debits[0],
        statement_line_id=BankLineId("BNK-X"),
        booking_date=date(2026, 11, 2),
    )
    assert isinstance(later, BankLineFact)
    changed = with_evidence(run, "ORD-0046", tied_bank_debits=(*ev.tied_bank_debits, later))
    one = _age_of("ORD-0046", changed, "MCH-C")
    # the earliest debit is 6 October: 25 + 30 + 2 = 57 days (the latest, 2 November, gives 30)
    assert one.oldest_owed_days == 57
    assert one.ageing_owed_vnd == (0, 350_000, 0, 0)


def test_ac3j_a_partial_payment_is_aged_from_its_earliest_partial_payment() -> None:
    import datetime

    from mra.core.evidence import PARTIAL_STATUS

    run = mini_run("MCH-A")
    ev = run.evidence[OrderId("ORD-0013")]
    first = ev.payments[0]
    assert first.status == PARTIAL_STATUS and first.completed_at is not None
    assert first.completed_at.date() == date(2026, 9, 8)
    second = dataclasses.replace(
        first,
        payment_id=PaymentId("PAY-X"),
        completed_at=first.completed_at + datetime.timedelta(days=30),
    )
    changed = with_evidence(run, "ORD-0013", payments=(second, first))
    one = _age_of("ORD-0013", changed, "MCH-A")
    # the earliest is 8 September: 22 + 31 + 30 + 2 = 85 days (the latest, 8 October, gives 55)
    assert one.oldest_owed_days == 85
    assert one.ageing_owed_vnd == (0, 0, 60_000, 0)


def test_ac3j_a_mis_linked_pair_is_aged_from_the_earliest_of_its_conflicting_payments() -> None:
    run = mini_run("MCH-B")
    scope = mini_scope("MCH-B")
    ev = run.evidence[OrderId("ORD-0036")]
    assert [f.conflict.payment_id for f in ev.link_conflicts] == ["PAY-0038"]
    pay = {p.payment_id: p for p in scope.payments}
    linked, earlier = pay[PaymentId("PAY-0038")], pay[PaymentId("PAY-0036")]
    assert linked.completed_at is not None and earlier.completed_at is not None
    assert linked.completed_at.date() == date(2026, 9, 8)
    assert earlier.completed_at.date() == date(2026, 9, 1)
    other = dataclasses.replace(
        ev.link_conflicts[0],
        conflict=dataclasses.replace(ev.link_conflicts[0].conflict, payment_id=earlier.payment_id),
    )
    changed = with_evidence(run, "ORD-0036", link_conflicts=(*ev.link_conflicts, other))
    one = _age_of("ORD-0036", changed, "MCH-B")
    # the earliest is 1 September: 29 + 31 + 30 + 2 = 92 days (the later, 8 September, gives 85)
    assert one.oldest_owed_days == 92
    assert one.ageing_owed_vnd == (0, 0, 0, 150_000)


def _with_a_late_second_sale_line() -> Any:
    """ORD-0001 (MCH-A) paid by one sale line in STL-0001 (9 September) of its captured payment;
    a second sale line of the same payment in STL-0008 (21 October) is added."""
    run = mini_run("MCH-A")
    scope = mini_scope("MCH-A")
    ev = run.evidence[OrderId("ORD-0001")]
    assert [(line.settlement_id, line.line_type) for line in ev.payout_lines] == [
        ("STL-0001", SALE_LINE)
    ]
    assert scope.settlements[SettlementId("STL-0001")].settlement_date == date(2026, 9, 9)
    assert scope.settlements[SettlementId("STL-0008")].settlement_date == date(2026, 10, 21)
    assert ev.forecast.expected_payout_date == date(2026, 9, 9)
    late = dataclasses.replace(
        ev.payout_lines[0],
        line_id=SettlementLineId("LINE-X"),
        settlement_id=SettlementId("STL-0008"),
    )
    return with_evidence(run, "ORD-0001", payout_lines=(*ev.payout_lines, late))


def test_ac3k_a_paid_orders_days_are_counted_to_the_earliest_sale_payout() -> None:
    one = _age_of("ORD-0001", _with_a_late_second_sale_line(), "MCH-A")
    # captured on 8 September, first paid on 9 September: 1 day (the later line, 21 October,
    # would give 43)
    assert one.paid_days == ((1, 1),)


def test_ac3k_a_paid_order_is_on_time_when_its_earliest_sale_payout_is() -> None:
    one = _age_of("ORD-0001", _with_a_late_second_sale_line(), "MCH-A")
    # expected 9 September; the earliest line is on that day, so on time (the later one is not)
    assert one.paid_on_time == 1


def test_ac3l_an_age_below_zero_counts_as_zero_days_on_both_sides() -> None:
    run = mini_run("MCH-A")
    early = dataclasses.replace(
        DEFAULT_PARAMS,
        cutoff_date=dataclasses.replace(DEFAULT_PARAMS.cutoff_date, value=date(2026, 9, 1)),
    )
    # owed ORD-0013 is aged from 8 September: -7 days against a 1 September cut-off
    owed = _age_of("ORD-0013", run, "MCH-A", early)
    assert owed.oldest_owed_days == 0
    assert owed.ageing_owed_vnd == (60_000, 0, 0, 0)
    # held ORD-0008 is aged from its latest payout, 9 September: -8 days
    held = _age_of("ORD-0008", run, "MCH-A", early)
    assert held.oldest_held_days == 0
    assert held.ageing_held_vnd == (297_360, 0, 0, 0)


def test_ac3m_other_credits_take_only_unexplained_findings_of_a_bank_line() -> None:
    from mra.core.measures import Credits

    run = mini_run("MCH-A")
    assert _measures_of("MCH-A", run).credits.other_credits_vnd == 0
    unexplained = MerchantFindingKind.UNEXPLAINED
    elsewhere = MerchantFinding(
        unexplained, "settlement_line", "STL-0007-001", 120_000, date(2026, 9, 9)
    )
    on_a_bank_line = MerchantFinding(
        unexplained, "bank_statement", "BNK-X", 70_000, date(2026, 9, 9)
    )
    both = dataclasses.replace(
        run, merchant_findings=run.merchant_findings + (elsewhere, on_a_bank_line)
    )
    before = _measures_of("MCH-A", run).credits
    after = _measures_of("MCH-A", both).credits
    # only the bank-statement finding of 70,000 is a credit; the payout-line one of 120,000 is not
    assert after == Credits(
        before.sales_credits_vnd,
        before.refund_batches_vnd,
        before.chargebacks_vnd,
        before.bank_interest_vnd,
        before.owner_topups_vnd,
        70_000,
    )


def test_ac3n_a_transaction_shared_with_the_capture_used_is_not_a_second_capture() -> None:
    run = mini_run("MCH-A")
    ev = run.evidence[OrderId("ORD-0008")]
    used, other = ev.captures
    assert (used.payment_id, used.provider_txn_id) == ("PAY-0008", "TXN-0008")
    assert (other.payment_id, other.provider_txn_id) == ("PAY-0009", "TXN-0009")
    # the second capture now carries the capture used's transaction id
    shared = dataclasses.replace(other, provider_txn_id="TXN-0008")
    changed = with_evidence(run, "ORD-0008", captures=(used, shared))
    one = _age_of("ORD-0008", changed, "MCH-A")
    # the lines of TXN-0008 (fee 2,640) belong to the capture used, so they are its deductions; no
    # line is left to a second capture; the TXN-0009 fee line (2,640) is an other deduction:
    # all 5,280 = taken 2,640 + second 0 + other 2,640
    assert one.taken.payment_fee_vnd == 2_640
    assert one.second_capture_fees_vnd == 0
    assert one.other_deductions_vnd == 2_640


# --- AC-4 on mini: the sums hold ----------------------------------------------------------------


@pytest.mark.parametrize("merchant", ["MCH-A", "MCH-B", "MCH-C"])
def test_ac4_mini_channels_and_providers_add_up_to_the_merchant(merchant: str) -> None:
    measures = _measures_of(merchant, mini_run(merchant))
    channels = list(measures.by_channel.values())
    providers = list(measures.by_provider.values())
    assert [row.period_costs_vnd for row in channels] == [0] * len(channels)
    over_channels = structural_sum(channels)
    over_providers = structural_sum(providers)
    # a period cost is a provider figure: every channel holds 0, so the channels add up to the
    # merchant's total without it; the providers add up to the total with it
    assert over_channels == dataclasses.replace(measures.total, period_costs_vnd=0)
    assert over_providers == measures.total


@pytest.mark.parametrize("merchant", ["MCH-A", "MCH-B", "MCH-C"])
def test_ac4_mini_every_deduction_line_is_counted_once_on_every_order(merchant: str) -> None:
    from mra.core.measures import DEDUCTION_LINE_TYPES, order_totals

    scope, run = mini_scope(merchant), mini_run(merchant)
    for order_id, ev in run.evidence.items():
        one = order_totals(scope, run, order_id, P)
        lines = -sum(
            line.amount_vnd for line in ev.payout_lines if line.line_type in DEDUCTION_LINE_TYPES
        )
        counted = one.taken.total_vnd + one.second_capture_fees_vnd + one.other_deductions_vnd
        assert lines == counted, order_id
        assert one.other_deductions_vnd == 0, order_id  # on mini none lies outside the two figures


def test_ac4_mini_the_data_set_adds_up_over_merchants_channels_and_providers() -> None:
    from mra.figures import dataset_measures
    from tests.core.causes_support import mini_dataset

    ds = dataset_measures(mini_dataset(), P)
    merchants = list(ds.merchants)
    assert [m.merchant_id for m in merchants] == ["MCH-A", "MCH-B", "MCH-C"]
    assert ds.total == structural_sum([m.total for m in merchants])
    assert ds.credits == structural_sum([m.credits for m in merchants])
    assert list(ds.by_channel) == ["POS", "SHOPEE", "TIKTOK", "WEB"]
    assert list(ds.by_provider) == [
        "BANK_TRANSFER",
        "CASH",
        "JNT",
        "MOMO",
        "NO_PAYMENT",
        "ONEPAY",
        "SHOPEE",
        "TIKTOK",
        "VIETQR",
        "VNPAY",
    ]
    for key, row in ds.by_channel.items():
        assert row == structural_sum([m.by_channel[key] for m in merchants if key in m.by_channel])
    for key, row in ds.by_provider.items():
        parts = [m.by_provider[key] for m in merchants if key in m.by_provider]
        assert row == structural_sum(parts)
    assert structural_sum(list(ds.by_provider.values())) == ds.total
    without_period_costs = dataclasses.replace(ds.total, period_costs_vnd=0)
    assert structural_sum(list(ds.by_channel.values())) == without_period_costs


def test_ac4_mini_the_data_set_totals() -> None:
    from mra.core.measures import Credits, group_measures
    from mra.figures import dataset_measures
    from tests.core.causes_support import mini_dataset

    ds = dataset_measures(mini_dataset(), P)
    total = ds.total
    # 26 + 16 + 13 orders; in transit 1 + 4 + 2; due 25 + 12 + 11
    assert (total.orders, total.in_transit_orders, total.due_orders) == (55, 7, 48)
    assert total.fully_matched_orders == 19  # 13 + 3 + 3
    assert total.money_matched_orders == 27  # 18 + 4 + 5
    assert total.period_costs_vnd == 50_000
    assert total.oldest_owed_days == 85  # the largest of 85, 85 and 82
    assert total.oldest_held_days == 84
    # sales 4,182,474 + 2,123,596 + 1,890,796; refund batch 120,000; chargeback 350,000; interest
    # 95,000 + 95,000 + 245,000; top-up 5,000,000; other 350,000
    assert ds.credits == Credits(8_196_866, 120_000, 350_000, 435_000, 5_000_000, 350_000)
    assert group_measures("ALL", total, P).fully_matched.numerator == 19


# --- AC-6 on mini: the overview identity and the piles ------------------------------------------


def _mini_rows() -> list[tuple[str, Any]]:
    from mra.figures import dataset_measures
    from tests.core.causes_support import mini_dataset

    ds = dataset_measures(mini_dataset(), P)
    rows: list[tuple[str, Any]] = [("data set", ds.total)]
    rows += [(f"data set {key}", row) for key, row in ds.by_channel.items()]
    rows += [(f"data set {key}", row) for key, row in ds.by_provider.items()]
    for merchant in ds.merchants:
        rows.append((str(merchant.merchant_id), merchant.total))
        rows += [(f"{merchant.merchant_id} {key}", row) for key, row in merchant.by_channel.items()]
        rows += [
            (f"{merchant.merchant_id} {key}", row) for key, row in merchant.by_provider.items()
        ]
    return rows


def test_ac6_mini_earned_less_received_is_owed_less_held_plus_on_the_way() -> None:
    rows = _mini_rows()
    assert len(rows) > 30
    for name, row in rows:
        assert row.earned.total_vnd - row.received_vnd == (
            row.owed.total_vnd - row.held.total_vnd + row.on_the_way.amount.total_vnd
        ), name


def test_ac6_mini_the_four_pile_counts_add_up_to_the_orders() -> None:
    for name, row in _mini_rows():
        counts = (
            row.matched.orders
            + row.on_the_way.orders
            + row.needs_action.orders
            + row.not_assessed.orders
        )
        assert counts == row.orders, name


def test_ac6_mini_each_parts_adds_up_to_its_total() -> None:
    for name, row in _mini_rows():
        for parts in (
            row.owed,
            row.held,
            row.earned,
            row.matched.amount,
            row.on_the_way.amount,
            row.needs_action.amount,
            row.not_assessed.amount,
        ):
            assert parts.total_vnd == (
                parts.contractual_vnd
                + parts.projected_vnd
                + parts.assumed_card_rail_vnd
                + parts.conflicting_evidence_vnd
                + parts.reporting_convention_vnd
            ), name
        # needs action is owed and held on those orders, never netted
        assert row.needs_action.amount.total_vnd == row.owed.total_vnd + row.held.total_vnd, name


@pytest.mark.parametrize("merchant", ["MCH-A", "MCH-B", "MCH-C"])
def test_ac6_mini_owed_and_held_are_the_positive_and_negative_exposures(merchant: str) -> None:
    run = mini_run(merchant)
    total = _measures_of(merchant, run).total
    exposures = [a.exposure_vnd for a in run.assessments.values() if a.exposure_vnd is not None]
    assert total.owed.total_vnd == sum(e for e in exposures if e > 0)
    assert total.held.total_vnd == sum(-e for e in exposures if e < 0)
    assert total.earned.total_vnd == sum(
        a.entitlement_vnd for a in run.assessments.values() if a.entitlement_vnd is not None
    )
    assert total.received_vnd == sum(
        a.money_received_vnd for a in run.assessments.values() if a.money_received_vnd is not None
    )


# --- AC-18: the parameters ----------------------------------------------------------------------

EXISTING_PARAMETERS = (
    "cutoff_date",
    "holidays",
    "grace_business_days",
    "rounding",
    "card_rail_fallback",
    "primary_precedence",
    "amount_tolerance_vnd",
    "mislinked_exposure_placement",
    "transfer_match_window_days",
    "dispute_handling_charge_vnd",
    "dispute_look_back_days",
    "hold_extra_days",
    "direct_sales_channels",
    "cash_reporting_convention",
    "second_approver_threshold_vnd",
    "refund_target_days",
    "recheck_days_after_grace",
    "complaint_window_days",
    "complaint_resolution_working_days",
    "complaint_compensation_working_days",
    "escrow_methods",
    "carrier_methods",
    "payment_provider_methods",
    "legal_clock_citation",
    "identifier_max_length",
    "ledger_accounts",
    "queue_levels",
    "queue_priority_by_level",
)

NEW_PARAMETERS = (
    "measure_min_sample_orders",
    "ageing_bucket_upper_days",
    "ageing_anchors",
    "ageing_fallback_anchor",
)

# BRD R-24: the cause a start date belongs to, and the start date
ANCHORS = (
    ("COD_NOT_REMITTED", "EXPECTED_PAYOUT_DATE"),
    ("SETTLEMENT_LATE", "EXPECTED_PAYOUT_DATE"),
    ("PROVIDER_HOLD", "EXPECTED_PAYOUT_DATE"),
    ("FEE_OVERCHARGE", "PAYOUT_DATE"),
    ("SHIPPING_OMITTED", "PAYOUT_DATE"),
    ("PAYOUT_NETTING", "PAYOUT_DATE"),
    ("DUPLICATE_CAPTURE", "PAYOUT_DATE"),
    ("CHARGEBACK", "DEBIT_DATE"),
    ("CANCEL_NOT_REFUNDED", "CANCELLATION"),
    ("PARTIAL_PAYMENT", "PAYMENT_DATE"),
    ("FALSE_PAYMENT_SUCCESS", "ORDER_DATE"),
    ("CASH_DRAWER_SHORT", "COUNTED_DAY"),
    ("ORDER_MAPPING_ERROR", "LINKED_PAYMENT_DATE"),
)


def test_ac18_the_four_new_parameters_are_appended_after_the_existing_fields() -> None:
    names = [f.name for f in dataclasses.fields(DEFAULT_PARAMS)]
    assert len(names) == len(set(names))
    assert names[: len(EXISTING_PARAMETERS)] == list(EXISTING_PARAMETERS)  # none reordered
    assert names[-4:] == list(NEW_PARAMETERS)  # the block comes last, in this order


def test_ac18_each_new_parameter_is_ours_with_a_source() -> None:
    from mra.core.params import Kind

    for name in NEW_PARAMETERS:
        param = getattr(DEFAULT_PARAMS, name)
        assert isinstance(param, Param), name
        assert param.kind is Kind.OURS, name
        assert param.source.strip() != "", name


def test_ac18_the_values() -> None:
    assert DEFAULT_PARAMS.measure_min_sample_orders.value == 5
    assert DEFAULT_PARAMS.ageing_bucket_upper_days.value == (30, 60, 90)
    assert DEFAULT_PARAMS.ageing_anchors.value == ANCHORS
    assert DEFAULT_PARAMS.ageing_fallback_anchor.value == "ORDER_DATE"


def test_ac18_every_anchor_value_converts_and_every_cause_is_in_the_catalogue() -> None:
    from mra.core.measures import AgeingAnchor

    for cause, anchor in DEFAULT_PARAMS.ageing_anchors.value:
        assert AgeingAnchor(anchor).value == anchor
        assert cause in CATALOGUE_CODES
    assert AgeingAnchor(DEFAULT_PARAMS.ageing_fallback_anchor.value) is AgeingAnchor.ORDER_DATE
    with pytest.raises(ValueError):
        AgeingAnchor("NOT_AN_ANCHOR")


def test_ac18_no_parameter_holds_the_length_of_the_overviews_list() -> None:
    names = [f.name.lower() for f in dataclasses.fields(DEFAULT_PARAMS)]
    assert [n for n in names if "overview" in n or "head" in n or "queue_size" in n] == []


def test_ac18_the_measures_module_is_covered_by_the_no_float_test() -> None:
    assert "measures.py" in {p.name for p in core_sources()}
