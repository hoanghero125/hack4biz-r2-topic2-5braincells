"""Reference dates (design 5.5): the legal complaint clock only where the law
applies, our own refund target kept apart, working days by the sandbox calendar, and who holds the
money. The calendar below is the tests' own."""

from dataclasses import replace
from datetime import date, timedelta

import pytest

from mra.core.params import DEFAULT_PARAMS, Param, RuleParams
from mra.core.policy import Recipient, holder_of
from tests.core.causes_support import scope_of
from tests.core.policy_support import dmy, plan_in, plan_of

P = DEFAULT_PARAMS
SOURCE = "15/2024/TT-NHNN"  # Circular 15/2024/TT-NHNN, Article 6
CUTOFF = date(2026, 12, 2)  # the sandbox's present: the default of as_of


def working_days_after(day: date, count: int, holidays: frozenset[date]) -> date:
    """The day `count` working days (Monday to Friday, not a holiday) after `day`."""
    while count:
        day += timedelta(days=1)
        if day.weekday() < 5 and day not in holidays:
            count -= 1
    return day


SANDBOX_HOLIDAYS = frozenset({date(2026, 9, 2)})


def replaced(
    *,
    complaint_window_days: int | None = None,
    complaint_resolution_working_days: int | None = None,
    complaint_compensation_working_days: int | None = None,
    refund_target_days: int | None = None,
) -> RuleParams:
    """The parameters with the value of each named parameter changed."""
    p = P
    if complaint_window_days is not None:
        p = replace(
            p, complaint_window_days=replace(P.complaint_window_days, value=complaint_window_days)
        )
    if complaint_resolution_working_days is not None:
        p = replace(
            p,
            complaint_resolution_working_days=replace(
                P.complaint_resolution_working_days, value=complaint_resolution_working_days
            ),
        )
    if complaint_compensation_working_days is not None:
        p = replace(
            p,
            complaint_compensation_working_days=replace(
                P.complaint_compensation_working_days, value=complaint_compensation_working_days
            ),
        )
    if refund_target_days is not None:
        p = replace(p, refund_target_days=replace(P.refund_target_days, value=refund_target_days))
    return p


def with_groups(*, escrow: set[str] | None = None, providers: set[str] | None = None) -> RuleParams:
    """The parameters with a paying-method group replaced by the given set (not merged)."""
    p = P
    if escrow is not None:
        p = replace(p, escrow_methods=replace(P.escrow_methods, value=frozenset(escrow)))
    if providers is not None:
        p = replace(
            p,
            payment_provider_methods=replace(
                P.payment_provider_methods, value=frozenset(providers)
            ),
        )
    return p


# --- a refund after a double charge: the complaint clock ----------------------------------------


@pytest.mark.parametrize(
    ("order_id", "until"),
    [
        # the latest capture completed 8 Sep 10:04; 22 days to 30 Sep, 31 to 31 Oct, 7 more
        ("ORD-0008", date(2026, 11, 7)),
        # the latest capture completed 10 Sep 10:04: 20 + 31 + 9
        ("ORD-0017", date(2026, 11, 9)),
    ],
)
def test_ac7_a_refund_for_a_double_charge_shows_the_complaint_clock(
    order_id: str, until: date
) -> None:
    plan = plan_of(order_id)
    assert len(plan.reference_dates) == 1
    ref = plan.reference_dates[0]
    assert ref.kind.value == "LEGAL_COMPLAINT_UNTIL"
    assert ref.on == until
    assert ref.is_legal is True
    assert SOURCE in ref.source
    assert dmy(until) in plan.draft_vi
    assert dmy(until) in plan.draft_en
    assert "legal" in plan.draft_en.lower()


def test_ac7_the_complaint_clock_counts_from_the_latest_capture_when_the_captures_differ() -> None:
    scope = scope_of("ORD-0008")
    first = next(p for p in scope.payments if str(p.payment_id) == "PAY-0008")
    assert first.completed_at is not None
    assert first.completed_at.date() == date(2026, 9, 8)
    # the first capture moves five days earlier, to 3 Sep; the second stays at 8 Sep 10:04
    altered = replace(
        scope,
        payments=tuple(
            replace(p, completed_at=p.completed_at - timedelta(days=5))
            if p.payment_id == first.payment_id and p.completed_at is not None
            else p
            for p in scope.payments
        ),
    )
    plan = plan_in(altered, "ORD-0008")
    assert plan.cause_code == "DUPLICATE_CAPTURE"
    assert len(plan.reference_dates) == 1
    # the latest capture, 8 Sep, plus 60 days: 22 to 30 Sep, 31 to 31 Oct, 7 more is 7 Nov
    assert plan.reference_dates[0].kind.value == "LEGAL_COMPLAINT_UNTIL"
    assert plan.reference_dates[0].on == date(2026, 11, 7), (
        "the earlier capture, 3 Sep, would give the shorter 2 Nov"
    )


def test_ac7_the_complaint_window_is_a_parameter() -> None:
    plan = plan_of("ORD-0008", p=replaced(complaint_window_days=90))
    assert plan.reference_dates[0].on == date(2026, 12, 7)  # 8 Sep + 90 days


def test_ac7_the_complaint_clock_does_not_move_with_the_day_a_claim_is_filed() -> None:
    plan = plan_of("ORD-0008", as_of=date(2026, 12, 20))
    assert plan.reference_dates[0].on == date(2026, 11, 7)


# --- a claim to a payment provider and a dispute: the resolution and the compensation ------------


@pytest.mark.parametrize(
    "order_id",
    ["ORD-0032", "ORD-0033", "ORD-0038", "ORD-0039", "ORD-0048"],
)
def test_ac7_a_claim_to_a_provider_shows_the_two_legal_dates(order_id: str) -> None:
    plan = plan_of(order_id)
    resolution = working_days_after(CUTOFF, 30, SANDBOX_HOLIDAYS)
    compensation = working_days_after(resolution, 5, SANDBOX_HOLIDAYS)
    assert [(r.kind.value, r.on, r.is_legal) for r in plan.reference_dates] == [
        ("LEGAL_RESOLUTION_DUE", resolution, True),
        ("LEGAL_COMPENSATION_DUE", compensation, True),
    ]
    assert all(SOURCE in r.source for r in plan.reference_dates)
    # counted by hand: 21 working days to 31 Dec, 1 Jan is the 22nd, 8 Jan the 27th, 13 Jan the 30th
    assert (resolution, compensation) == (date(2027, 1, 13), date(2027, 1, 20))
    assert plan.facts.dates["reference_deadline"] == resolution
    for text in (plan.draft_vi, plan.draft_en):
        assert dmy(resolution) in text and dmy(compensation) in text
    assert "legal" in plan.draft_en.lower()


def test_a_dispute_shows_the_estimated_day_the_documents_are_due_and_no_bank_deadline() -> None:
    plan = plan_of("ORD-0046")
    # debited Tuesday 6 October: five working days are 7, 8, 9, 12 and 13 October
    assert [(r.kind.value, r.on, r.is_legal) for r in plan.reference_dates] == [
        ("DOCUMENTS_DUE", date(2026, 10, 13), False)
    ]
    assert plan.facts.dates["reference_deadline"] == date(2026, 10, 13)
    for text in (plan.draft_vi, plan.draft_en):
        assert "13/10/2026" in text
        assert SOURCE not in text and "/2027" not in text
    assert "before the data date" in plan.draft_en
    assert "đã qua trước ngày chốt số liệu" in plan.draft_vi


def test_a_dispute_whose_documents_are_still_due_says_by_when_and_that_it_is_an_estimate() -> None:
    plan = plan_of("ORD-0046", as_of=date(2026, 10, 13))
    assert "Estimated date, not a legal deadline" in plan.draft_en
    assert "by 13/10/2026" in plan.draft_en
    assert "Ngày ước tính, không phải hạn pháp lý" in plan.draft_vi
    assert "before the data date" not in plan.draft_en


@pytest.mark.parametrize("as_of", [date(2026, 12, 4), date(2026, 12, 5), date(2026, 12, 10)])
def test_ac7_as_of_moves_the_if_filed_today_dates(as_of: date) -> None:
    plan = plan_of("ORD-0033", as_of=as_of)
    resolution = working_days_after(as_of, 30, SANDBOX_HOLIDAYS)
    compensation = working_days_after(resolution, 5, SANDBOX_HOLIDAYS)
    assert [r.on for r in plan.reference_dates] == [resolution, compensation]
    assert plan.facts.dates["reference_deadline"] == resolution


def test_ac7_working_days_skip_the_holidays_of_the_parameter() -> None:
    holidays = frozenset({date(2026, 9, 2), date(2026, 12, 15)})
    p = replace(P, holidays=Param(holidays, P.holidays.kind, "a test value"))
    plan = plan_of("ORD-0033", p=p)
    resolution = working_days_after(CUTOFF, 30, holidays)
    assert resolution == date(2027, 1, 14)  # one working day later than without 15 December
    assert [r.on for r in plan.reference_dates] == [
        resolution,
        working_days_after(resolution, 5, holidays),
    ]


def test_ac7_the_working_day_counts_are_parameters() -> None:
    plan = plan_of(
        "ORD-0033",
        p=replaced(complaint_resolution_working_days=10, complaint_compensation_working_days=2),
    )
    resolution = working_days_after(CUTOFF, 10, SANDBOX_HOLIDAYS)
    assert [r.on for r in plan.reference_dates] == [
        resolution,
        working_days_after(resolution, 2, SANDBOX_HOLIDAYS),
    ]


# --- no legal date where the law may not apply (design 5.5) ---------------------------------------


@pytest.mark.parametrize(
    "order_id",
    [
        "ORD-0043",  # a claim to a carrier
        "ORD-0050",  # a claim to a marketplace that pays out of its own escrow
        "ORD-0019",  # a penalty claimed from a marketplace
        "ORD-0014",  # documents to the provider that holds a payment: not a claim
        "ORD-0013",
        "ORD-0041",
        "ORD-0010",
    ],
)
def test_ac7_no_legal_date_on_a_claim_to_a_carrier_or_a_marketplace_or_on_other_actions(
    order_id: str,
) -> None:
    plan = plan_of(order_id)
    assert plan.reference_dates == ()
    assert "reference_deadline" not in plan.facts.dates


def test_ac7_no_legal_date_when_the_marketplace_pays_the_order_out() -> None:
    # ORD-0033 is paid by QR_GATEWAY; if that method is a marketplace's escrow only (taken out of
    # the payment provider group) the claim goes to the marketplace and the clock disappears
    providers = set(P.payment_provider_methods.value) - {"QR_GATEWAY"}
    plan = plan_of("ORD-0033", p=with_groups(escrow={"QR_GATEWAY"}, providers=providers))
    assert plan.components[0].recipient_kind is Recipient.MARKETPLACE
    assert plan.reference_dates == ()


def test_ac7_a_method_in_two_groups_counts_as_outside_them() -> None:
    # QR_GATEWAY is in the escrow group and still in the provider group: a provider, not known to
    # be a payment provider, so no legal date
    plan = plan_of("ORD-0033", p=with_groups(escrow={"QR_GATEWAY"}))
    assert plan.components[0].recipient_kind is Recipient.PROVIDER
    assert plan.reference_dates == ()


def test_ac7_no_legal_date_to_a_provider_whose_method_is_in_none_of_the_three_groups() -> None:
    plan = plan_of("ORD-0033", p=with_groups(providers={"CARD"}))
    assert plan.components[0].recipient_kind is Recipient.PROVIDER
    assert plan.reference_dates == ()


def test_ac7_a_carrier_claim_states_the_contracts_expected_date_in_its_draft() -> None:
    plan = plan_of("ORD-0043")  # the shipment's expected remittance: 17 September 2026
    assert dmy(date(2026, 9, 17)) in plan.draft_vi
    assert dmy(date(2026, 9, 17)) in plan.draft_en


# --- our own target ------------------------------------------------------------------------------


def test_ac7_a_refund_for_a_cancelled_order_shows_our_own_target_not_a_legal_date() -> None:
    plan = plan_of("ORD-0016")  # cancelled 10 September: seven calendar days
    assert len(plan.reference_dates) == 1
    ref = plan.reference_dates[0]
    assert ref.kind.value == "OUR_TARGET"
    assert ref.on == date(2026, 9, 17)
    assert ref.is_legal is False
    assert "our target" in ref.source.lower()
    assert dmy(ref.on) in plan.draft_vi and dmy(ref.on) in plan.draft_en
    assert "target" in plan.draft_en.lower()


def test_ac7_the_refund_target_is_a_parameter() -> None:
    plan = plan_of("ORD-0016", p=replaced(refund_target_days=10))
    assert plan.reference_dates[0].on == date(2026, 9, 20)


def test_ac7_the_two_parameters_have_a_kind_and_a_source() -> None:
    assert P.refund_target_days.value == 7
    assert P.refund_target_days.kind.value == "Ours"
    assert P.refund_target_days.source


# --- who holds the money -------------------------------------------------------------------------


@pytest.mark.parametrize("method", ["CARD", "EWALLET", "QR_GATEWAY", "VIETQR", "TRANSFER"])
def test_ac7_a_payment_provider_holds_the_money_and_the_legal_clock_applies(method: str) -> None:
    assert holder_of([method], P) == (Recipient.PROVIDER, True)


def test_ac7_a_marketplace_holds_the_money_in_escrow() -> None:
    assert holder_of(["ESCROW"], P) == (Recipient.MARKETPLACE, False)


def test_ac7_the_carrier_holds_cash_on_delivery() -> None:
    assert holder_of(["COD"], P) == (Recipient.CARRIER, False)


def test_ac7_several_payments_of_one_group_keep_the_group() -> None:
    assert holder_of(["CARD", "EWALLET", "CARD"], P) == (Recipient.PROVIDER, True)
    assert holder_of(("ESCROW", "ESCROW"), P) == (Recipient.MARKETPLACE, False)
    assert holder_of({"COD"}, P) == (Recipient.CARRIER, False)


def test_ac7_no_payment_means_a_provider_not_known_to_be_a_payment_provider() -> None:
    assert holder_of([], P) == (Recipient.PROVIDER, False)
    assert holder_of(set(), P) == (Recipient.PROVIDER, False)


def test_ac7_a_method_in_none_of_the_three_groups_is_not_known_to_be_a_payment_provider() -> None:
    assert holder_of(["CASH"], P) == (Recipient.PROVIDER, False)
    assert holder_of(["NO_SUCH_METHOD"], P) == (Recipient.PROVIDER, False)
    assert holder_of(["CARD", "NO_SUCH_METHOD"], P) == (Recipient.PROVIDER, False)


@pytest.mark.parametrize(
    "methods",
    [["ESCROW", "CARD"], ["COD", "CARD"], ["ESCROW", "COD"], ["ESCROW", "COD", "EWALLET"]],
)
def test_ac7_payments_from_more_than_one_group_show_no_single_holder(methods: list[str]) -> None:
    assert holder_of(methods, P) == (Recipient.PROVIDER, False)


def test_ac7_a_method_that_sits_in_two_groups_is_outside_them() -> None:
    both = with_groups(escrow={"QR_GATEWAY"})  # still in the payment provider group too
    assert holder_of(["QR_GATEWAY"], both) == (Recipient.PROVIDER, False)
    assert holder_of(["CARD"], both) == (Recipient.PROVIDER, True)  # the others are unaffected


def test_ac7_the_groups_are_parameters_with_a_kind_and_a_source() -> None:
    assert set(P.escrow_methods.value) == {"ESCROW"}
    assert set(P.carrier_methods.value) == {"COD"}
    assert set(P.payment_provider_methods.value) == {
        "CARD",
        "EWALLET",
        "QR_GATEWAY",
        "VIETQR",
        "TRANSFER",
    }
    moved = with_groups(escrow={"CARD"}, providers={"ESCROW"})
    assert holder_of(["CARD"], moved) == (Recipient.MARKETPLACE, False)
    assert holder_of(["ESCROW"], moved) == (Recipient.PROVIDER, True)
