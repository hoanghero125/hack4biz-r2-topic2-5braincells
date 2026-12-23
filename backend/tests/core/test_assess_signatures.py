"""assess AC-4, AC-5, AC-8 and AC-10 on hand-built records: no data package needed.

Each positive case satisfies every condition of the signature in the dataset study, A.3.
"""

from dataclasses import replace
from datetime import date, datetime
from operator import attrgetter

import pytest

from mra.core.classify import IMPLEMENTED_CODES, Tie, find_causes
from mra.core.match import match_scope
from mra.core.params import DEFAULT_PARAMS
from mra.core.records import OrderId, RootCause
from mra.core.sizing import (
    PRIMARY_NONE,
    PRIMARY_NOT_ASSESSED,
    BasisLabel,
    DifferenceType,
    MoneyLabel,
    assess_order,
)
from tests.core.assess_builders import (
    FLIPPED_CATALOGUE,
    NET_COD,
    NET_GATE,
    PAYABLE,
    REAL_LIKE,
    World,
    add_cancelled_but_paid,
    add_cod_inside_window,
    add_cod_overdue,
    add_cod_pending_undelivered,
    add_cod_remitted,
    add_cod_undelivered,
    add_duplicate,
    add_duplicate_different_amounts,
    add_duplicate_one_refunded,
    add_duplicate_same_transaction,
    add_fee_decrease_with_future_row,
    add_held_overdue,
    add_held_pair_tied_on_time,
    add_in_transit,
    add_linked_pair_without_conflict,
    add_matched,
    add_mislinked,
    add_overdue_unpaid,
    add_paid_inside_window,
    add_partial_payment,
    add_payment_linked_outside_the_scope,
    add_stale,
    codes_of,
    everything,
    evidence_of,
    make_catalogue,
    run,
    shuffled,
    summarise,
)
from tests.core.test_ac_forecast import at

# --- assess AC-5: one positive case per signature ----------------------------------------------


def test_assess_ac5_in_transit_holds_inside_the_window_and_is_a_delay() -> None:
    w = World()
    oid = add_in_transit(w, "t1")
    a = run(w.scope()).assessments[oid]
    assert [f.code for f in a.findings] == ["IN_TRANSIT"]
    assert a.primary == "IN_TRANSIT"
    assert a.difference_type is DifferenceType.DELAY
    assert a.entitlement_vnd == NET_GATE
    assert a.basis is BasisLabel.CONTRACTUAL_NET
    assert a.money_received_vnd == 0
    assert a.exposure_vnd == 0
    assert a.is_exception is False


def test_assess_ac5_cod_not_remitted_holds_when_overdue_and_is_a_loss() -> None:
    w = World()
    oid = add_cod_overdue(w, "c1")
    a = run(w.scope()).assessments[oid]
    assert [f.code for f in a.findings] == ["COD_NOT_REMITTED"]
    assert a.primary == "COD_NOT_REMITTED"
    assert a.difference_type is DifferenceType.LOSS
    assert a.entitlement_vnd == NET_COD
    assert a.money_received_vnd == 0
    assert a.exposure_vnd == NET_COD
    assert a.is_exception is True
    assert a.findings[0].explanatory_amount_vnd == NET_COD
    assert a.findings[0].book_gap_vnd is None
    assert a.findings[0].always_review is False


def test_assess_ac5_duplicate_capture_holds_and_the_merchant_holds_one_net_too_many() -> None:
    w = World()
    oid = add_duplicate(w, "d1")
    a = run(w.scope()).assessments[oid]
    assert [f.code for f in a.findings] == ["DUPLICATE_CAPTURE"]
    assert a.primary == "DUPLICATE_CAPTURE"
    assert a.difference_type is DifferenceType.EXCESS
    assert a.entitlement_vnd == NET_GATE
    assert a.money_received_vnd == 2 * NET_GATE
    assert a.exposure_vnd == -NET_GATE
    assert a.findings[0].explanatory_amount_vnd == -NET_GATE
    assert a.findings[0].tie is Tie.STRUCTURAL


def test_assess_ac5_stale_fee_schedule_holds_and_is_bookkeeping_with_a_book_gap() -> None:
    w = World()
    oid = add_stale(w, "s1")
    a = run(w.scope()).assessments[oid]
    assert [f.code for f in a.findings] == ["STALE_FEE_SCHEDULE"]
    assert a.primary == "STALE_FEE_SCHEDULE"
    assert a.difference_type is DifferenceType.BOOKKEEPING
    assert a.entitlement_vnd == NET_GATE
    assert a.money_received_vnd == NET_GATE
    assert a.exposure_vnd == 0
    assert a.book_gap_vnd == 400
    assert a.findings[0].book_gap_vnd == 400
    assert a.is_exception is True


@pytest.mark.parametrize(("oms_id", "gateway_id"), [("O-K92", "O-3QX"), ("O-3QX", "O-K92")])
def test_assess_ac5_a_mislinked_payment_is_one_finding_spanning_both_orders(
    oms_id: str, gateway_id: str
) -> None:
    w = World()
    a_id, b_id = add_mislinked(w, "L1", oms_id, gateway_id)
    result = run(w.scope())
    a, b = result.assessments[a_id], result.assessments[b_id]
    mapping = [f for f in result.findings.values() if f.code == "ORDER_MAPPING_ERROR"]
    assert len(mapping) == 1
    finding = mapping[0]
    assert set(finding.orders) == {a_id, b_id}
    assert finding.always_review is True
    assert finding.tie is Tie.CONFLICTING
    for assessment in (a, b):
        assert [f.finding_id for f in assessment.findings] == [finding.finding_id]
        assert MoneyLabel.CONFLICTING_EVIDENCE in assessment.labels
        assert assessment.primary == "ORDER_MAPPING_ERROR"
        assert assessment.always_review is True
    assert a.basis is BasisLabel.CUSTOMER_PAYABLE
    assert a.entitlement_vnd == PAYABLE
    assert a.money_received_vnd == 0
    assert a.exposure_vnd == PAYABLE
    assert a.difference_type is DifferenceType.LOSS
    assert b.exposure_vnd == 0
    assert b.difference_type is DifferenceType.BOOKKEEPING


def test_assess_ac5_the_finding_of_a_pair_is_the_same_from_either_order() -> None:
    w = World()
    a_id, b_id = add_mislinked(w, "L1", "O-K92", "O-3QX")
    scope = w.scope()
    from_a = [f for f in find_causes(evidence_of(scope, a_id), DEFAULT_PARAMS)]
    from_b = [f for f in find_causes(evidence_of(scope, b_id), DEFAULT_PARAMS)]
    assert [f.code for f in from_a] == ["ORDER_MAPPING_ERROR"]
    assert from_a == from_b


def test_assess_ac5_a_conflict_needs_no_neighbouring_identifiers_and_no_conflict_means_none() -> (
    None
):
    w = World()
    add_linked_pair_without_conflict(w, "n1", "O-1001", "O-1002")
    scope = w.scope()
    assert codes_of(scope, OrderId("O-1001")) == []
    assert codes_of(scope, OrderId("O-1002")) == []
    far_apart = World()
    a_id, b_id = add_mislinked(far_apart, "L1", "O-ZZ7", "O-0AB")
    assert codes_of(far_apart.scope(), a_id) == ["ORDER_MAPPING_ERROR"]
    assert codes_of(far_apart.scope(), b_id) == ["ORDER_MAPPING_ERROR"]


def test_assess_ac5_a_finding_points_to_records_of_the_scope_and_its_id_is_stable() -> None:
    world, ids = everything()
    scope = world.scope()
    known: set[str] = set()
    known |= {str(i) for i in scope.orders}
    known |= {str(p.payment_id) for p in scope.payments}
    known |= {str(line.line_id) for line in scope.settlement_lines}
    known |= {str(s) for s in scope.settlements}
    known |= {str(b.statement_line_id) for b in scope.bank_lines}
    known |= {str(s.shipment_id) for s in scope.shipments.values()}
    known |= {str(r.refund_id) for r in scope.refunds}
    known |= {str(c.contract_id) for c in scope.contracts}
    for key in ("in_transit", "cod", "duplicate", "stale", "oms_linked"):
        first = find_causes(evidence_of(scope, ids[key]), DEFAULT_PARAMS)
        again = find_causes(evidence_of(scope, ids[key]), DEFAULT_PARAMS)
        assert first
        assert [f.finding_id for f in first] == [f.finding_id for f in again]
        for finding in first:
            assert finding.finding_id
            assert finding.evidence
            assert {e.record_id for e in finding.evidence} <= known


# --- assess AC-5: all findings are kept, the primary follows the parameter ---------------------


def test_assess_ac5_an_order_with_two_problems_keeps_both_findings() -> None:
    w = World()
    oid = add_duplicate(w, "x1", stale_books=True)
    a = run(w.scope()).assessments[oid]
    assert [f.code for f in a.findings] == ["DUPLICATE_CAPTURE", "STALE_FEE_SCHEDULE"]
    assert a.primary == "DUPLICATE_CAPTURE"
    assert a.exposure_vnd == -NET_GATE
    assert a.difference_type is DifferenceType.EXCESS
    assert a.book_gap_vnd == 400


def test_assess_ac5_the_primary_follows_the_precedence_parameter() -> None:
    w = World()
    oid = add_duplicate(w, "x1", stale_books=True)
    scope = w.scope()
    default = DEFAULT_PARAMS.primary_precedence.value
    reversed_params = replace(
        DEFAULT_PARAMS,
        primary_precedence=replace(DEFAULT_PARAMS.primary_precedence, value=default[::-1]),
    )
    before = run(scope).assessments[oid]
    after = run(scope, reversed_params).assessments[oid]
    assert before.primary == "DUPLICATE_CAPTURE"
    assert after.primary == "STALE_FEE_SCHEDULE"
    assert {f.code for f in after.findings} == {"DUPLICATE_CAPTURE", "STALE_FEE_SCHEDULE"}
    assert [f.code for f in after.findings][0] == "STALE_FEE_SCHEDULE"
    assert after.exposure_vnd == before.exposure_vnd


def test_assess_ac5_is_exception_comes_from_the_catalogue_not_from_the_code() -> None:
    w = World()
    cod = add_cod_overdue(w, "c1")
    transit = add_in_transit(w, "t1")
    real = run(w.scope()).assessments
    flipped = run(w.scope(FLIPPED_CATALOGUE)).assessments
    assert real[cod].is_exception is True
    assert real[transit].is_exception is False
    assert flipped[cod].is_exception is False
    assert flipped[transit].is_exception is True


def invented_catalogue() -> tuple[RootCause, ...]:
    return tuple(
        RootCause(
            root_cause_code=code,
            is_exception=index % 2 == 0,
            difficulty="invented",
            loss_stage=f"stage-{index}",
            default_owner=f"owner-{index}",
            name_vi=f"invented name {index}",
            definition_vi=f"invented definition {index}",
            default_action_vi=f"invented action {index}",
        )
        for index, code in enumerate([*IMPLEMENTED_CODES, "NONE"])
    )


def test_assess_ac5_each_finding_carries_the_catalogue_row_of_its_code() -> None:
    world, _ = everything()
    catalogue = invented_catalogue()
    row_of = {row.root_cause_code: row for row in catalogue}
    result = run(world.scope(catalogue))
    findings = list(result.findings.values())
    assert (
        {
            "IN_TRANSIT",
            "COD_NOT_REMITTED",
            "DUPLICATE_CAPTURE",
            "STALE_FEE_SCHEDULE",
            "ORDER_MAPPING_ERROR",
        }
        <= {f.code for f in findings}
        <= set(IMPLEMENTED_CODES)
    )
    for assessment in result.assessments.values():
        findings.extend(assessment.findings)
    for finding in findings:
        row = attrgetter("cause")(finding)
        assert row == row_of[finding.code]
        assert (row.loss_stage, row.default_owner) == (
            row_of[finding.code].loss_stage,
            row_of[finding.code].default_owner,
        )


def test_assess_ac5_find_causes_alone_attaches_no_catalogue_row() -> None:
    world, ids = everything()
    scope = world.scope(invented_catalogue())
    findings = find_causes(evidence_of(scope, ids["duplicate"]), DEFAULT_PARAMS)
    assert findings
    assert all(attrgetter("cause")(f) is None for f in findings)


def test_assess_ac5_every_signature_is_tested_on_every_order() -> None:
    world, ids = everything()
    result = run(world.scope())
    seen = {f.code for a in result.assessments.values() for f in a.findings}
    assert {
        "IN_TRANSIT",
        "COD_NOT_REMITTED",
        "DUPLICATE_CAPTURE",
        "STALE_FEE_SCHEDULE",
        "ORDER_MAPPING_ERROR",
    } <= seen
    assert seen <= set(IMPLEMENTED_CODES)
    assert set(result.implemented_codes) == set(IMPLEMENTED_CODES)
    assert set(result.assessments) == set(world.scope().orders)
    assert ids


# --- assess AC-4 and AC-8 on hand-built records ------------------------------------------------


def test_assess_ac4_money_is_integer_vnd_and_exposure_is_entitlement_minus_received_when_due() -> (
    None
):
    world, ids = everything()
    result = run(world.scope())
    for key in ("matched", "overdue_unpaid", "cod", "duplicate", "stale", "oms_linked"):
        a = result.assessments[ids[key]]
        assert type(a.entitlement_vnd) is int
        assert type(a.money_received_vnd) is int
        assert type(a.exposure_vnd) is int
        assert a.basis is not None
    assert result.assessments[ids["overdue_unpaid"]].exposure_vnd == NET_GATE
    assert result.assessments[ids["matched"]].exposure_vnd == 0


def test_assess_ac4_a_cancelled_order_that_was_paid_is_sized_at_minus_what_was_received() -> None:
    w = World()
    oid = add_cancelled_but_paid(w, "k1")
    a = run(w.scope()).assessments[oid]
    assert a.basis is BasisLabel.ZERO_CANCELLED
    assert a.entitlement_vnd == 0
    assert a.money_received_vnd == NET_GATE
    assert a.exposure_vnd == -NET_GATE
    assert a.difference_type is DifferenceType.EXCESS


def test_assess_ac8_an_overdue_captured_order_with_no_payout_is_a_late_settlement() -> None:
    w = World()
    oid = add_overdue_unpaid(w, "u1")
    a = run(w.scope()).assessments[oid]
    assert a.exposure_vnd == NET_GATE
    assert [f.code for f in a.findings] == ["SETTLEMENT_LATE"]
    assert a.primary == "SETTLEMENT_LATE"
    assert MoneyLabel.CAUSE_PENDING not in a.labels
    assert a.difference_type is DifferenceType.LOSS


def test_assess_ac8_a_matched_order_is_none_with_no_finding_and_no_cause_pending_label() -> None:
    w = World()
    oid = add_matched(w, "m1")
    a = run(w.scope()).assessments[oid]
    assert a.exposure_vnd == 0
    assert a.primary == PRIMARY_NONE
    assert a.difference_type is DifferenceType.NONE
    assert a.findings == ()
    assert MoneyLabel.CAUSE_PENDING not in a.labels
    assert a.is_exception is False


def test_assess_ac8_inside_the_window_with_money_still_due_is_a_delay() -> None:
    w = World()
    oid = add_in_transit(w, "t1")
    a = run(w.scope()).assessments[oid]
    assert a.money_received_vnd is not None
    assert a.entitlement_vnd is not None
    assert a.money_received_vnd < a.entitlement_vnd
    assert a.difference_type is DifferenceType.DELAY


def test_assess_ac8_an_order_paid_in_full_inside_its_window_is_none_not_a_delay() -> None:
    w = World()
    oid = add_paid_inside_window(w, "w1")
    a = run(w.scope()).assessments[oid]
    assert a.money_received_vnd == a.entitlement_vnd == NET_GATE
    assert a.exposure_vnd == 0
    assert a.difference_type is DifferenceType.NONE
    assert a.primary == PRIMARY_NONE
    assert a.findings == ()


def test_assess_ac8_every_order_has_exactly_one_assessment_and_one_primary() -> None:
    world, _ = everything()
    scope = world.scope()
    result = run(scope)
    assert len(result.assessments) == len(scope.orders)
    for order_id, a in result.assessments.items():
        assert a.order_id == order_id
        assert isinstance(a.difference_type, DifferenceType)
        assert isinstance(a.primary, str)
        if a.exposure_vnd:
            assert a.difference_type in (DifferenceType.LOSS, DifferenceType.EXCESS)
            assert a.primary != PRIMARY_NONE


def test_assess_ac8_assess_order_agrees_with_run_merchant_on_the_same_evidence() -> None:
    world, ids = everything()
    scope = world.scope()
    expected = run(scope).assessments
    for key in ("cod", "duplicate", "overdue_unpaid", "matched"):
        ev = evidence_of(scope, ids[key])
        a = assess_order(ev, find_causes(ev, DEFAULT_PARAMS), DEFAULT_PARAMS)
        assert a.primary == expected[ids[key]].primary
        assert a.exposure_vnd == expected[ids[key]].exposure_vnd
        assert a.difference_type is expected[ids[key]].difference_type


# --- assess AC-10: near-misses that must not match ----------------------------------------------


def test_assess_ac10_a_cod_order_inside_the_window_is_in_transit_not_not_remitted() -> None:
    w = World()
    oid = add_cod_inside_window(w, "c2")
    a = run(w.scope()).assessments[oid]
    assert [f.code for f in a.findings] == ["IN_TRANSIT"]
    assert a.primary == "IN_TRANSIT"
    assert a.difference_type is DifferenceType.DELAY
    assert a.exposure_vnd == 0
    assert a.entitlement_vnd == NET_COD


def test_assess_ac10_two_captures_of_which_one_was_refunded_are_not_a_duplicate() -> None:
    w = World()
    oid = add_duplicate_one_refunded(w, "r1")
    assert "DUPLICATE_CAPTURE" not in codes_of(w.scope(), oid)


def test_assess_ac10_a_booked_fee_equal_to_the_fee_in_force_is_not_a_stale_schedule() -> None:
    w = World()
    oid = add_stale(w, "s2", booked_fee=1_500, open_ar=0)
    a = run(w.scope()).assessments[oid]
    assert a.findings == ()
    assert a.primary == PRIMARY_NONE
    assert a.difference_type is DifferenceType.NONE


def test_assess_ac10_a_fee_that_was_never_booked_is_not_a_stale_schedule() -> None:
    w = World()
    oid = add_stale(w, "s3", booked_fee=0, open_ar=1_500)
    assert "STALE_FEE_SCHEDULE" not in codes_of(w.scope(), oid)


def test_assess_ac10_a_matched_order_fires_no_signature() -> None:
    world, ids = everything()
    scope = world.scope()
    for key in ("matched", "paid_inside", "stale_not_stale"):
        assert codes_of(scope, ids[key]) == []


@pytest.mark.parametrize("seed", [1, 2, 3, 4, 5, 11, 2026])
def test_assess_ac10_the_result_does_not_change_when_the_rows_are_shuffled(seed: int) -> None:
    world, _ = everything()
    scope = world.scope()
    assert summarise(run(shuffled(scope, seed))) == summarise(run(scope))


def test_assess_ac10_a_cod_order_already_remitted_is_not_not_remitted() -> None:
    w = World()
    oid = add_cod_remitted(w, "c3")
    assert "COD_NOT_REMITTED" not in codes_of(w.scope(), oid)


def test_assess_ac10_a_cod_order_that_was_never_delivered_is_not_not_remitted() -> None:
    w = World()
    oid = add_cod_undelivered(w, "c4")
    assert "COD_NOT_REMITTED" not in codes_of(w.scope(), oid)


def test_assess_ac10_two_captures_of_different_amounts_are_not_a_duplicate() -> None:
    w = World()
    oid = add_duplicate_different_amounts(w, "d2")
    assert "DUPLICATE_CAPTURE" not in codes_of(w.scope(), oid)


def test_assess_ac10_a_booked_fee_that_matches_no_superseded_row_is_not_a_stale_schedule() -> None:
    w = World()
    oid = add_stale(w, "s4", booked_fee=900, open_ar=600)
    assert "STALE_FEE_SCHEDULE" not in codes_of(w.scope(), oid)


def test_assess_ac10_a_payout_fee_that_is_not_the_fee_in_force_is_not_a_stale_schedule() -> None:
    w = World()
    oid = add_stale(w, "s5", booked_fee=1_100, open_ar=600, charged_fee=1_700)
    assert "STALE_FEE_SCHEDULE" not in codes_of(w.scope(), oid)


def test_assess_ac10_a_stale_booked_fee_with_no_open_receivable_is_not_a_stale_schedule() -> None:
    w = World()
    oid = add_stale(w, "s6", booked_fee=1_100, open_ar=0)
    assert "STALE_FEE_SCHEDULE" not in codes_of(w.scope(), oid)


def test_assess_ac8_with_money_right_a_finding_is_bookkeeping_whatever_the_catalogue_says() -> None:
    w = World()
    oid = add_stale(w, "s1")
    table = dict(REAL_LIKE)
    table["STALE_FEE_SCHEDULE"] = (False, "accounting", "merchant_finance")
    real = run(w.scope()).assessments[oid]
    relaxed = run(w.scope(make_catalogue(table))).assessments[oid]
    assert real.difference_type is DifferenceType.BOOKKEEPING
    assert real.is_exception is True
    assert relaxed.exposure_vnd == 0
    assert relaxed.primary == "STALE_FEE_SCHEDULE"
    assert relaxed.difference_type is DifferenceType.BOOKKEEPING  # NONE only when the primary is
    assert relaxed.is_exception is False  # the exception flag still comes from the catalogue


def test_assess_ac10_a_booked_fee_of_a_row_that_starts_later_is_not_a_stale_schedule() -> None:
    w = World()
    oid = add_fee_decrease_with_future_row(w, "f1")
    assert "STALE_FEE_SCHEDULE" not in codes_of(w.scope(), oid)


def test_assess_ac5_two_rows_with_one_transaction_id_are_not_a_duplicate_capture() -> None:
    w = World()
    oid = add_duplicate_same_transaction(w, "d3")
    assert "DUPLICATE_CAPTURE" not in codes_of(w.scope(), oid)


def test_assess_ac5_a_capture_with_a_partial_refund_still_counts_as_a_capture() -> None:
    w = World()
    oid = add_duplicate_one_refunded(w, "r2", refund_vnd=40_000)
    assert "DUPLICATE_CAPTURE" in codes_of(w.scope(), oid)


# --- assess AC-4 and AC-8: orders without a capture, sized on a projection ----------------------


def test_assess_ac4_an_overdue_held_payment_is_sized_at_the_projected_net() -> None:
    w = World()
    oid = add_held_overdue(w, "h1")
    a = run(w.scope()).assessments[oid]
    assert a.basis is BasisLabel.PROJECTED_NET
    assert MoneyLabel.PROJECTION in a.labels
    assert a.entitlement_vnd == NET_GATE
    assert a.money_received_vnd == 0
    assert a.exposure_vnd == NET_GATE
    assert [f.code for f in a.findings] == ["PROVIDER_HOLD"]
    assert a.primary == "PROVIDER_HOLD"
    assert MoneyLabel.CAUSE_PENDING not in a.labels
    assert a.difference_type is DifferenceType.LOSS


def test_assess_ac4_a_partial_payment_is_sized_on_the_full_payable_with_fees_on_the_part() -> None:
    w = World()
    oid = add_partial_payment(w, "q1", part=70_000)
    a = run(w.scope()).assessments[oid]
    assert a.basis is BasisLabel.CONTRACTUAL_NET
    assert a.entitlement_vnd == PAYABLE - 1_050
    assert a.money_received_vnd == 70_000 - 1_050
    assert a.exposure_vnd == 30_000
    assert a.difference_type is DifferenceType.LOSS
    assert a.primary == "PARTIAL_PAYMENT"


@pytest.mark.parametrize(
    ("placed", "expected_remit"),
    [
        (at(2026, 12, 2, 21, 22), date(2026, 12, 8)),
        (at(2026, 9, 7, 10, 0), date(2026, 9, 10)),
    ],
    ids=["placed-inside-the-window", "placed-in-september"],
)
def test_assess_ac8_an_undelivered_cod_order_with_a_pending_payment_is_in_transit_whatever_its_age(
    placed: datetime, expected_remit: date
) -> None:
    w = World()
    oid = add_cod_pending_undelivered(w, "u2", placed, expected_remit)
    a = run(w.scope()).assessments[oid]
    assert [f.code for f in a.findings] == ["IN_TRANSIT"]
    assert a.primary == "IN_TRANSIT"
    assert a.difference_type is DifferenceType.DELAY
    assert a.exposure_vnd == 0
    assert a.entitlement_vnd is not None


@pytest.mark.parametrize(
    ("first_id", "second_id", "amounts"),
    [
        ("P-aa", "P-zz", (70_000, 60_000)),
        ("P-zz", "P-aa", (70_000, 60_000)),
        ("P-aa", "P-zz", (60_000, 70_000)),
    ],
)
def test_assess_ac4_two_held_payments_tied_on_time_give_no_projection_whatever_their_ids(
    first_id: str, second_id: str, amounts: tuple[int, int]
) -> None:
    w = World()
    oid = add_held_pair_tied_on_time(w, "h2", first_id, second_id, amounts)
    a = run(w.scope()).assessments[oid]
    assert a.difference_type is DifferenceType.NOT_ASSESSED
    assert a.primary == PRIMARY_NOT_ASSESSED
    assert a.exposure_vnd is None
    assert a.entitlement_vnd is None
    assert MoneyLabel.NOT_YET_ASSESSED in a.labels


def test_assess_ac12_a_payment_linked_to_an_order_outside_the_scope_makes_no_conflict() -> None:
    w = World()
    oid = add_payment_linked_outside_the_scope(w, "x2")
    scope = w.scope()
    result = run(scope)
    named = {o for f in result.findings.values() for o in f.orders}
    assert "O-ELSEWHERE" not in named
    assert "O-ELSEWHERE" not in result.assessments
    assert not match_scope(scope).link_conflicts
    assert "ORDER_MAPPING_ERROR" not in codes_of(scope, oid)
    assert result.assessments[oid].difference_type is DifferenceType.NONE
