"""One order per catalogue code, the near-misses that must not match, orders with two problems
and the calendar edges, on the mini data set (no data package needed)."""

from dataclasses import replace
from datetime import date

import pytest

from mra.core.classify import CATALOGUE_CODES, IMPLEMENTED_CODES, find_causes
from mra.core.forecast import forecast_order
from mra.core.match import match_scope
from mra.core.params import DEFAULT_PARAMS
from mra.core.pipeline import run_merchant
from mra.core.records import OrderId
from mra.core.sizing import (
    PRIMARY_CAUSE_PENDING,
    PRIMARY_NONE,
    PRIMARY_NOT_ASSESSED,
    BasisLabel,
    DifferenceType,
    MoneyLabel,
    OrderAssessment,
    assess_order,
)
from tests.core.assess_builders import evidence_of
from tests.core.causes_support import (
    EXPECTS,
    assessments,
    mini_assessment,
    mini_run,
    scope_of,
)

TAGS = sorted(EXPECTS)


@pytest.mark.parametrize("tag", TAGS)
def test_the_primary_the_findings_and_the_type_of_every_mini_order(tag: str) -> None:
    e, a = EXPECTS[tag], mini_assessment(tag)
    assert a.primary == e.primary
    assert {f.code for f in a.findings} == set(e.findings)
    assert a.difference_type.value == e.difference
    assert a.is_exception is e.is_exception
    assert a.always_review is e.always_review


@pytest.mark.parametrize("tag", TAGS)
def test_the_money_position_of_every_mini_order(tag: str) -> None:
    e, a = EXPECTS[tag], mini_assessment(tag)
    assert a.exposure_vnd == e.exposure
    if e.entitlement is not None:
        assert a.entitlement_vnd == e.entitlement
    if e.received is not None:
        assert a.money_received_vnd == e.received
    if e.basis is not None:
        assert a.basis is BasisLabel(e.basis)
    assert {MoneyLabel(x) for x in e.labels} <= set(a.labels)
    if e.primary == PRIMARY_NONE:
        assert a.labels == ()
    if e.book_gap is not None:
        assert a.book_gap_vnd == e.book_gap


def test_every_catalogue_code_is_implemented_and_found_on_its_order() -> None:
    assert set(IMPLEMENTED_CODES) == set(CATALOGUE_CODES)
    assert len(CATALOGUE_CODES) == 21
    found = {f.code for a in assessments(mini_run()).values() for f in a.findings}
    assert found == set(CATALOGUE_CODES)


@pytest.mark.parametrize("code", sorted(set(CATALOGUE_CODES)))
def test_each_code_holds_on_exactly_the_orders_built_for_it(code: str) -> None:
    built = {e.order for e in EXPECTS.values() if code in e.findings}
    found = {
        o for o, a in assessments(mini_run()).items() if any(f.code == code for f in a.findings)
    }
    assert found == built


# --- near-misses of the study (A.5): nothing is found -------------------------------------------

NEAR_MISSES = {
    "matched_marketplace_with_subsidy": "an ESCROW payment's fee_vnd is the sum of all deductions",
    "matched_international_rail": "an international-rail card fee equals a contract row",
    "matched_fee_line_equals_withholding_line": "fee line equal to the withholding line, booked",
    "late_delivery_without_penalty": "a late marketplace delivery with no penalty",
    "penalty_on_a_late_delivery": "a penalty on a really late delivery is an explained deduction",
    "cash_exact_day_1": "a cash day with variance 0",
    "inside_window_by_the_grace_day": "captured and unpaid, inside the window by the grace day",
    "in_transit_capture_at_cutoff_hour": "captured at exactly the cut-off hour",
    "in_transit_captured_on_a_weekend": "captured on a weekend",
    "matched_order_named_by_an_untied_debit": "named in the text of a debit that no payment fits",
    "matched_padded_reference": "stray whitespace in a reference",
    "matched_row_ends_on_capture_day": "a contract row that ends on the capture day",
}


@pytest.mark.parametrize("tag", sorted(NEAR_MISSES))
def test_a_near_miss_gets_no_exception_finding(tag: str) -> None:
    a = mini_assessment(tag)
    assert a.is_exception is False
    assert [f.code for f in a.findings if f.code != "IN_TRANSIT"] == []
    assert a.primary in (PRIMARY_NONE, "IN_TRANSIT")


def test_an_undelivered_cod_order_with_a_pending_payment_is_in_transit_with_no_exposure() -> None:
    a = mini_assessment("cod_undelivered_pending")
    assert a.primary == "IN_TRANSIT"
    assert a.difference_type is DifferenceType.DELAY
    assert a.exposure_vnd == 0


# --- the two key facts per signature that separate it from its neighbours ------------------------


def test_a_held_payment_inside_its_window_is_in_transit_and_past_it_a_hold() -> None:
    inside, past = mini_assessment("held_inside_window"), mini_assessment("provider_hold")
    assert (inside.primary, inside.exposure_vnd) == ("IN_TRANSIT", 0)
    assert (past.primary, past.exposure_vnd) == ("PROVIDER_HOLD", 178_020)
    assert MoneyLabel.PROJECTION in inside.labels and MoneyLabel.PROJECTION in past.labels


def test_the_cutoff_hour_decides_by_one_second() -> None:
    before = mini_assessment("settlement_late_one_second_before_cutoff_hour")
    at = mini_assessment("in_transit_capture_at_cutoff_hour")
    assert before.primary == "SETTLEMENT_LATE"
    assert at.primary == "IN_TRANSIT"


@pytest.mark.parametrize(
    ("tag", "expected"),
    [
        ("matched_across_the_holiday", date(2026, 9, 4)),
        ("matched_captured_on_a_saturday", date(2026, 9, 8)),
        ("in_transit_capture_at_cutoff_hour", date(2026, 12, 1)),
        ("in_transit_captured_on_a_weekend", date(2026, 12, 1)),
        ("matched_row_ends_on_capture_day", date(2026, 10, 15)),
        ("cod_not_remitted", date(2026, 9, 17)),
    ],
)
def test_the_expected_payout_date_on_a_calendar_edge(tag: str, expected: date) -> None:
    order = OrderId(EXPECTS[tag].order)
    scope = scope_of(order)
    assert (
        forecast_order(scope, order, match_scope(scope), DEFAULT_PARAMS).expected_payout_date
        == expected
    )


def test_a_contract_row_ending_on_the_capture_day_prices_the_capture() -> None:
    order = OrderId(EXPECTS["matched_row_ends_on_capture_day"].order)
    scope = scope_of(order)
    forecast = forecast_order(scope, order, match_scope(scope), DEFAULT_PARAMS)
    assert forecast.contractual_net_vnd == 296_700
    after = OrderId(EXPECTS["matched_row_starts_on_capture_day"].order)
    assert (
        forecast_order(scope, after, match_scope(scope), DEFAULT_PARAMS).contractual_net_vnd
        == 295_500
    )


def test_the_card_rail_assumption_is_labelled_and_only_where_no_row_fits() -> None:
    assumed = mini_assessment("fee_overcharge_assumed_card_rail")
    assert MoneyLabel.ASSUMED_CARD_RAIL in assumed.labels
    assert assumed.exposure_vnd == 980
    international = mini_assessment("matched_international_rail")
    assert MoneyLabel.ASSUMED_CARD_RAIL not in international.labels
    labelled = [
        o for o, a in assessments(mini_run()).items() if MoneyLabel.ASSUMED_CARD_RAIL in a.labels
    ]
    assert labelled == [EXPECTS["fee_overcharge_assumed_card_rail"].order]


def test_a_refund_is_deducted_only_on_a_returned_order() -> None:
    returned = mini_assessment("refund_not_synced")
    delivered = mini_assessment("refund_on_a_delivered_order")
    assert returned.basis is BasisLabel.NET_AFTER_REFUND
    assert returned.entitlement_vnd == 0
    assert delivered.basis is BasisLabel.CONTRACTUAL_NET
    assert delivered.entitlement_vnd == 60_000


# --- two problems on one order -------------------------------------------------------------------


def test_a_money_cause_and_a_book_only_gap_keep_both_findings_and_one_primary() -> None:
    a = mini_assessment("fee_overcharge_and_subsidy_missing")
    assert [f.code for f in a.findings] == ["FEE_OVERCHARGE", "PLATFORM_SUBSIDY_MISSING"]
    assert a.primary == "FEE_OVERCHARGE"
    assert a.exposure_vnd == 3_000
    assert a.book_gap_vnd == 20_000


def test_a_cancelled_order_captured_twice_keeps_both_findings_and_is_sized_once() -> None:
    a = mini_assessment("cancelled_and_captured_twice")
    assert [f.code for f in a.findings] == ["DUPLICATE_CAPTURE", "CANCEL_NOT_REFUNDED"]
    assert a.primary == "DUPLICATE_CAPTURE"
    assert a.entitlement_vnd == 0
    assert a.money_received_vnd == 396_480
    assert a.exposure_vnd == -396_480


def test_the_primary_follows_the_precedence_parameter() -> None:
    scope = scope_of(EXPECTS["cancelled_and_captured_twice"].order)
    default = DEFAULT_PARAMS.primary_precedence
    reverse = replace(
        DEFAULT_PARAMS, primary_precedence=replace(default, value=default.value[::-1])
    )
    a = run_merchant(scope, reverse).assessments[
        OrderId(EXPECTS["cancelled_and_captured_twice"].order)
    ]
    assert a.primary == "CANCEL_NOT_REFUNDED"
    assert {f.code for f in a.findings} == {"DUPLICATE_CAPTURE", "CANCEL_NOT_REFUNDED"}
    assert a.exposure_vnd == -396_480


def test_always_review_comes_from_a_finding_that_is_not_the_primary() -> None:
    order = EXPECTS["cancelled_and_captured_twice"].order
    scope = scope_of(order)
    ev = evidence_of(scope, OrderId(order))
    first, second = find_causes(ev, DEFAULT_PARAMS)
    assert not first.always_review and not second.always_review
    flagged = replace(second, always_review=True)
    a = assess_order(ev, (first, flagged), DEFAULT_PARAMS)
    assert a.primary == first.code
    assert a.always_review is True


def test_a_pair_of_mis_linked_orders_is_one_finding_on_the_oms_linked_order() -> None:
    oms = mini_assessment("mapping_oms_linked_order")
    gateway = mini_assessment("mapping_gateway_named_order")
    assert [f.finding_id for f in oms.findings] == [f.finding_id for f in gateway.findings]
    assert set(oms.findings[0].orders) == {oms.order_id, gateway.order_id}
    assert (oms.exposure_vnd, gateway.exposure_vnd) == (150_000, 0)
    assert MoneyLabel.CONFLICTING_EVIDENCE in oms.labels
    assert MoneyLabel.CONFLICTING_EVIDENCE in gateway.labels


def test_the_findings_of_an_order_follow_the_precedence_list() -> None:
    rank = {c: i for i, c in enumerate(DEFAULT_PARAMS.primary_precedence.value)}
    for a in assessments(mini_run()).values():
        ranks = [rank[f.code] for f in a.findings]
        assert ranks == sorted(ranks)
        if a.findings:
            assert a.primary == a.findings[0].code


# --- what "matched" means ------------------------------------------------------------------------


def _books_changed(order: str, **changes: int) -> OrderAssessment:
    scope = scope_of(order)
    row = scope.receivables[OrderId(order)]
    receivables = dict(scope.receivables)
    receivables[OrderId(order)] = replace(row, **changes)  # type: ignore[arg-type]
    return run_merchant(replace(scope, receivables=receivables), DEFAULT_PARAMS).assessments[
        OrderId(order)
    ]


@pytest.mark.parametrize(
    "change",
    [
        {"invoice_ar_vnd": 199_000},
        {"revenue_511_vnd": 100},
        {"fee_booked_vnd": 700},
        {"open_ar_vnd": 700},
        {"liability_3387_vnd": 700},
    ],
    ids=["invoice", "revenue", "booked-fee", "open-receivable", "3387"],
)
def test_money_right_but_a_book_check_failing_with_no_finding_is_not_none(
    change: dict[str, int],
) -> None:
    a = _books_changed(EXPECTS["matched_plain"].order, **change)
    assert a.primary != PRIMARY_NONE
    assert a.difference_type is not DifferenceType.NONE
    assert a.is_exception is True


def test_the_safety_net_is_the_cause_pending_bucket_and_it_counts_as_an_exception() -> None:
    a = _books_changed(EXPECTS["matched_plain"].order, open_ar_vnd=700)
    assert a.primary == PRIMARY_CAUSE_PENDING
    assert a.is_exception is True
    assert a.difference_type is DifferenceType.BOOKKEEPING
    unmatched = mini_assessment("interest_equal_to_an_open_transfer")
    assert unmatched.primary == PRIMARY_CAUSE_PENDING
    assert unmatched.is_exception is True


def test_no_order_of_the_mini_data_set_is_not_assessed() -> None:
    assert all(a.primary != PRIMARY_NOT_ASSESSED for a in assessments(mini_run()).values())
    assert all(a.exposure_vnd is not None for a in assessments(mini_run()).values())


def test_a_pending_transfer_with_two_candidate_credits_goes_to_a_person() -> None:
    a = mini_assessment("transfer_with_two_candidate_credits")
    assert a.always_review is True
    assert a.primary == "CAUSE_PENDING" and a.is_exception is True
    assert a.exposure_vnd == 175_000
