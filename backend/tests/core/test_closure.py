"""F20: how a case closes. Which kind of closing a case needs, from its cause and its components,
and the one bank credit that closes a claim, chosen by structured fields only."""

from datetime import date

import pytest

from mra.core.closure import ClosureKind, claim_credit, closure_kind
from mra.core.params import DEFAULT_CASE_PARAMS
from mra.core.records import BankLine, BankLineId, CounterpartyKind, MerchantId

P = DEFAULT_CASE_PARAMS
SENT_ON = date(2026, 12, 21)


def line(
    line_id: str = "BL-1",
    amount_vnd: int = 418_460,
    booked: date = date(2026, 12, 23),
    kind: CounterpartyKind = CounterpartyKind.PROVIDER,
    provider: str | None = "JNT",
) -> BankLine:
    return BankLine(
        statement_line_id=BankLineId(line_id),
        merchant_id=MerchantId("M-1"),
        bank_name="Bank",
        booking_date=booked,
        value_date=booked,
        amount_vnd=amount_vnd,
        balance_after_vnd=0,
        bank_ref="REF",
        end_to_end_id=None,
        counterparty_kind=kind,
        counterparty_provider=provider,
    )


def find(lines: list[BankLine], taken: frozenset[str] = frozenset()) -> str | None:
    found = claim_credit(lines, amount_vnd=418_460, provider="JNT", sent_on=SENT_ON, taken=taken)
    return None if found is None else found.statement_line_id


# --- the kind of closing ------------------------------------------------------------------------


@pytest.mark.parametrize(
    "cause", ["DUPLICATE_CAPTURE", "CANCEL_NOT_REFUNDED", "CHARGEBACK", "REFUND_NOT_SYNCED"]
)
def test_a_reversal_cause_closes_on_four_legs(cause: str) -> None:
    assert closure_kind(cause, ["BOOK_CORRECTION"], P) is ClosureKind.REVERSAL


@pytest.mark.parametrize("kind", ["REFUND_CUSTOMER", "DISPUTE_CHARGEBACK"])
def test_a_refund_or_a_dispute_is_a_reversal_whatever_the_cause(kind: str) -> None:
    assert closure_kind(None, [kind], P) is ClosureKind.REVERSAL


def test_a_claim_for_money_owed_to_the_merchant_closes_on_a_credit() -> None:
    assert closure_kind("COD_NOT_REMITTED", ["CLAIM"], P) is ClosureKind.CLAIM
    assert closure_kind("FEE_OVERCHARGE", ["CLAIM", "BOOK_CORRECTION"], P) is ClosureKind.CLAIM


def test_any_other_action_is_closed_by_a_person() -> None:
    assert closure_kind("STALE_FEE_SCHEDULE", ["BOOK_CORRECTION"], P) is ClosureKind.ACTION
    assert closure_kind(None, ["INTERNAL_REVIEW"], P) is ClosureKind.ACTION


def test_the_reversal_causes_and_the_legs_are_parameters_with_a_source() -> None:
    assert P.reversal_causes.source and P.reversal_legs.source
    assert P.reversal_legs.value == ("CUSTOMER_REFUND", "FEES", "BOOKS", "CHARGEBACK")


# --- the credit that closes a claim ---------------------------------------------------------------


def test_one_credit_from_the_recipient_for_the_amount_after_sending_closes_the_claim() -> None:
    assert find([line()]) == "BL-1"


def test_a_credit_booked_on_the_day_it_was_sent_counts() -> None:
    assert find([line(booked=SENT_ON)]) == "BL-1"


def test_a_credit_booked_before_the_claim_was_sent_never_closes_it() -> None:
    assert find([line(booked=date(2026, 12, 20))]) is None


def test_another_amount_never_closes_the_claim() -> None:
    assert find([line(amount_vnd=418_459)]) is None
    assert find([line(amount_vnd=-418_460)]) is None


def test_a_credit_from_another_provider_or_an_unknown_payer_never_closes_the_claim() -> None:
    assert find([line(provider="GHN")]) is None
    assert find([line(kind=CounterpartyKind.OTHER, provider=None)]) is None


def test_a_credit_the_run_already_explains_never_closes_the_claim() -> None:
    assert find([line()], taken=frozenset({"BL-1"})) is None


def test_two_credits_that_fit_are_left_to_a_person() -> None:
    assert find([line("BL-1"), line("BL-2")]) is None


def test_a_claim_with_no_known_recipient_is_never_closed_by_a_credit() -> None:
    found = claim_credit([line()], amount_vnd=418_460, provider=None, sent_on=SENT_ON, taken=())
    assert found is None
