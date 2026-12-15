"""Edges of the rules, built by altering one merchant's records in memory: the chargeback tie (text
only selects among a structural shortlist, the look-back), every check that keeps an order out of
`NONE`, cash by the day, parameters that must be read, bank lines of a wallet or a duplicated
payout reference, and a counterparty that is empty. Mini data set; no package needed."""

import re
import shutil
from dataclasses import replace
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest

from mra.core.bank_lines import BankLineClass, BankLineKind, classify_bank_lines
from mra.core.evidence import build_evidence
from mra.core.forecast import forecast_order
from mra.core.loader import DatasetError, load_dataset
from mra.core.match import match_scope
from mra.core.params import DEFAULT_PARAMS, RuleParams
from mra.core.pipeline import run_merchant
from mra.core.records import (
    BankLineId,
    CounterpartyKind,
    OrderId,
    PaymentId,
    Refund,
    RefundId,
    SettlementId,
    SettlementLineId,
)
from mra.core.scope import MerchantScope
from mra.core.sizing import BasisLabel, MoneyLabel, OrderAssessment
from mra.core.tie import Tie
from tests.core.causes_support import MINI, classes_of, mid, scope_of
from tests.core.package_copy import edit_rows

# --- helpers ---


def order_of(oid: str) -> OrderId:
    return OrderId(oid)


def assess(scope: MerchantScope, oid: str, p: RuleParams = DEFAULT_PARAMS) -> OrderAssessment:
    return run_merchant(scope, p).assessments[order_of(oid)]


def with_order(scope: MerchantScope, oid: str, **fields: Any) -> MerchantScope:
    order = scope.orders[order_of(oid)]
    return replace(scope, orders={**scope.orders, order.order_id: replace(order, **fields)})


def with_books(scope: MerchantScope, oid: str, **fields: Any) -> MerchantScope:
    row = scope.receivables[order_of(oid)]
    return replace(scope, receivables={**scope.receivables, row.order_id: replace(row, **fields)})


def with_cutoff(day: date) -> RuleParams:
    return replace(DEFAULT_PARAMS, cutoff_date=replace(DEFAULT_PARAMS.cutoff_date, value=day))


def clone_card_order(scope: MerchantScope, source: str, new_id: str) -> MerchantScope:
    """A second captured, paid-out card order identical to `source` in every amount, with its own
    reference, payment, payout lines and books."""
    src = order_of(source)
    order = scope.orders[src]
    ref = f"CLONE-{new_id}"
    pay = next(p for p in scope.payments if p.order_id == src)
    lines = [ln for ln in scope.settlement_lines if ln.provider_txn_id == pay.provider_txn_id]
    new_pay = replace(
        pay,
        payment_id=PaymentId(f"PAY-{new_id}"),
        order_id=order_of(new_id),
        provider_txn_id=f"TXN-{new_id}",
        provider_order_ref_raw=ref,
        provider_order_ref=ref,
    )
    new_lines = tuple(
        replace(
            ln,
            line_id=SettlementLineId(f"{ln.line_id}-{new_id}"),
            provider_txn_id=f"TXN-{new_id}",
            channel_order_ref_raw=ref,
            channel_order_ref=ref,
        )
        for ln in lines
    )
    return replace(
        scope,
        orders={
            **scope.orders,
            order_of(new_id): replace(order, order_id=order_of(new_id), channel_order_ref=ref),
        },
        payments=(*scope.payments, new_pay),
        settlement_lines=(*scope.settlement_lines, *new_lines),
        receivables={
            **scope.receivables,
            order_of(new_id): replace(scope.receivables[src], order_id=order_of(new_id)),
        },
    )


def edit_bank_line(scope: MerchantScope, line_id: str, **fields: Any) -> MerchantScope:
    return replace(
        scope,
        bank_lines=tuple(
            replace(b, **fields) if b.statement_line_id == line_id else b for b in scope.bank_lines
        ),
    )


def kinds(scope: MerchantScope, p: RuleParams = DEFAULT_PARAMS) -> dict[str, BankLineClass]:
    return {str(c.statement_line_id): c for c in classes_of(scope, p)}


# --- chargeback tie: the structure ties, the text only selects or corroborates ---

CHARGEBACK = "ORD-0046"
CHARGEBACK_DEBIT = "BNK-0048"  # -350,000, ONEPAY, 6 October; the order was paid out on 10 September
OTHER_CARD_REF = "C-POS-0002"  # the reference of ORD-0047


def test_a_unique_structural_tie_is_structural_and_not_flagged_for_review() -> None:
    scope = scope_of(CHARGEBACK)
    tie = kinds(scope)[CHARGEBACK_DEBIT]
    assert tie.order_id == order_of(CHARGEBACK)
    assert tie.tie is Tie.STRUCTURAL
    assert tie.text_names_same_order is True
    assert assess(scope, CHARGEBACK).always_review is False


def test_a_structural_tie_with_a_description_that_names_nothing_is_still_structural() -> None:
    scope = edit_bank_line(scope_of(CHARGEBACK), CHARGEBACK_DEBIT, description_order_refs=())
    tie = kinds(scope)[CHARGEBACK_DEBIT]
    assert (tie.order_id, tie.tie) == (order_of(CHARGEBACK), Tie.STRUCTURAL)
    assert tie.text_names_same_order is None
    assert assess(scope, CHARGEBACK).always_review is False


def test_when_the_structure_leaves_two_orders_the_text_picks_one_and_a_person_reviews() -> None:
    scope = clone_card_order(scope_of(CHARGEBACK), CHARGEBACK, "ORD-9101")
    clone = scope.orders[order_of("ORD-9101")].channel_order_ref
    both = kinds(edit_bank_line(scope, CHARGEBACK_DEBIT, description_order_refs=()))
    assert both[CHARGEBACK_DEBIT].order_id is None  # nothing selects: no tie
    assert set(both[CHARGEBACK_DEBIT].candidates) == {order_of(CHARGEBACK), order_of("ORD-9101")}
    picked = edit_bank_line(scope, CHARGEBACK_DEBIT, description_order_refs=(clone,))
    tie = kinds(picked)[CHARGEBACK_DEBIT]
    assert tie.order_id == order_of("ORD-9101")
    assert tie.tie is Tie.STRUCTURAL_AND_TEXT
    chosen = assess(picked, "ORD-9101")
    assert chosen.primary == "CHARGEBACK"
    assert chosen.always_review is True
    assert assess(picked, CHARGEBACK).primary != "CHARGEBACK"


def test_text_cannot_pick_an_order_the_structure_did_not_shortlist() -> None:
    scope = edit_bank_line(
        scope_of(CHARGEBACK),
        CHARGEBACK_DEBIT,
        amount_vnd=-340_000,  # no gap equals the charge, so the text may select
        description_order_refs=(
            scope_of("ORD-0054").orders[order_of("ORD-0054")].channel_order_ref,
        ),
    )
    tie = kinds(scope)[CHARGEBACK_DEBIT]
    assert tie.order_id is None
    assert tie.tie is None


def test_text_selects_among_the_shortlist_when_no_gap_equals_the_charge() -> None:
    scope = edit_bank_line(
        scope_of(CHARGEBACK),
        CHARGEBACK_DEBIT,
        amount_vnd=-340_000,
        description_order_refs=(OTHER_CARD_REF,),
    )
    tie = kinds(scope)[CHARGEBACK_DEBIT]
    assert (tie.order_id, tie.tie) == (order_of("ORD-0047"), Tie.STRUCTURAL_AND_TEXT)


def test_a_description_that_names_nothing_cannot_select_even_a_shortlist_of_one() -> None:
    scope = scope_of(CHARGEBACK)
    unpaid = next(p for p in scope.payments if p.order_id == order_of("ORD-0048")).provider_txn_id
    scope = replace(
        scope,
        settlement_lines=tuple(ln for ln in scope.settlement_lines if ln.provider_txn_id != unpaid),
    )
    scope = edit_bank_line(scope, CHARGEBACK_DEBIT, amount_vnd=-205_000, description_order_refs=())
    tie = kinds(scope)[CHARGEBACK_DEBIT]
    assert tie.order_id is None
    assert tie.candidates == (order_of("ORD-0047"),)


def test_a_text_that_names_another_order_than_the_structural_tie_flags_a_review() -> None:
    scope = edit_bank_line(
        scope_of(CHARGEBACK), CHARGEBACK_DEBIT, description_order_refs=(OTHER_CARD_REF,)
    )
    tie = kinds(scope)[CHARGEBACK_DEBIT]
    assert (tie.order_id, tie.tie) == (order_of(CHARGEBACK), Tie.STRUCTURAL)
    assert tie.text_names_same_order is False
    found = assess(scope, CHARGEBACK)
    assert found.primary == "CHARGEBACK"
    assert found.always_review is True


@pytest.mark.parametrize(
    ("days_after_payout", "tied"),
    [(-1, False), (0, False), (1, True), (120, True), (121, False)],
)
def test_a_debit_is_tied_only_inside_the_look_back_after_the_payout(
    days_after_payout: int, tied: bool
) -> None:
    payout_day = date(2026, 9, 10)
    scope = edit_bank_line(
        scope_of(CHARGEBACK),
        CHARGEBACK_DEBIT,
        booking_date=payout_day + timedelta(days=days_after_payout),
    )
    assert (kinds(scope)[CHARGEBACK_DEBIT].order_id == order_of(CHARGEBACK)) is tied


def test_the_look_back_is_a_parameter_that_is_read() -> None:
    wide = replace(
        DEFAULT_PARAMS,
        dispute_look_back_days=replace(DEFAULT_PARAMS.dispute_look_back_days, value=200),
    )
    scope = edit_bank_line(scope_of(CHARGEBACK), CHARGEBACK_DEBIT, booking_date=date(2027, 1, 20))
    assert kinds(scope)[CHARGEBACK_DEBIT].order_id is None
    assert kinds(scope, wide)[CHARGEBACK_DEBIT].order_id == order_of(CHARGEBACK)


# --- an order is NONE only when every book check passes ---

CLEAN = "ORD-0001"  # paid out, outside its window, books agree
INSIDE = "ORD-0007"  # paid in full inside its window, books agree
MARKETPLACE = "ORD-0003"
BOOK_CHECKS = {
    "invoice receivable": {"invoice_ar_vnd": 200_001, "revenue_511_vnd": 200_001},
    "revenue plus VAT": {"revenue_511_vnd": 199_999},
    "VAT booked": {"vat_amount_vnd": 1, "revenue_511_vnd": 199_999},
    "3387 balance": {"liability_3387_vnd": 5_000},
    "open receivable": {"open_ar_vnd": 5_000},
    "booked fee": {"fee_booked_vnd": 7},
    "booked commission": {"commission_booked_vnd": 7},
    "booked withholding": {"withholding_booked_vnd": 7},
}


def test_the_clean_order_of_these_cases_is_none() -> None:
    a = assess(scope_of(CLEAN), CLEAN)
    assert (a.primary, a.difference_type.value, a.is_exception) == ("NONE", "NONE", False)


@pytest.mark.parametrize("check", sorted(BOOK_CHECKS))
def test_a_failing_book_check_keeps_a_paid_order_out_of_none(check: str) -> None:
    scope = with_books(scope_of(CLEAN), CLEAN, **BOOK_CHECKS[check])
    a = assess(scope, CLEAN)
    assert a.primary == "CAUSE_PENDING", check
    assert a.difference_type.value == "BOOKKEEPING", check
    assert a.is_exception is True, check
    assert a.exposure_vnd == 0


INSIDE_CHECKS = {
    "invoice receivable": {"invoice_ar_vnd": 120_001, "revenue_511_vnd": 120_001},
    "revenue plus VAT": {"revenue_511_vnd": 119_999},
    "VAT booked": {"vat_amount_vnd": 1, "revenue_511_vnd": 119_999},
    "3387 balance": {"liability_3387_vnd": 5_000},
    "booked fee": {"fee_booked_vnd": 1_057},
    "booked commission": {"commission_booked_vnd": 7},
    "booked withholding": {"withholding_booked_vnd": 7},
}


@pytest.mark.parametrize("check", sorted(INSIDE_CHECKS))
def test_the_book_checks_but_the_open_receivable_also_run_inside_the_window(check: str) -> None:
    a = assess(with_books(scope_of(INSIDE), INSIDE, **INSIDE_CHECKS[check]), INSIDE)
    assert a.primary == "CAUSE_PENDING", check
    assert a.difference_type.value == "BOOKKEEPING", check
    assert a.is_exception is True, check


def test_the_open_receivable_is_not_checked_inside_the_window() -> None:
    a = assess(with_books(scope_of(INSIDE), INSIDE, open_ar_vnd=5_000), INSIDE)
    assert (a.primary, a.difference_type.value, a.is_exception) == ("NONE", "NONE", False)
    assert a.exposure_vnd == 0


# --- the cash day: an over day, and a day that does not add up ---

EXACT_DAY = date(2026, 9, 9)  # ORD-0025 and ORD-0026, expected 120,000, counted 120,000


def with_cash_day(scope: MerchantScope, day: date, **fields: Any) -> MerchantScope:
    return replace(
        scope,
        cash_days=tuple(
            replace(c, **fields) if c.business_date == day else c for c in scope.cash_days
        ),
    )


def test_the_exact_cash_day_is_none_for_both_orders() -> None:
    scope = scope_of("ORD-0025")
    assert [assess(scope, o).primary for o in ("ORD-0025", "ORD-0026")] == ["NONE", "NONE"]


@pytest.mark.parametrize("oid", ["ORD-0025", "ORD-0026"])
def test_an_over_cash_day_is_not_none(oid: str) -> None:
    scope = with_cash_day(scope_of(oid), EXACT_DAY, counted_cash_vnd=125_000, variance_vnd=5_000)
    a = assess(scope, oid)
    assert a.primary == "CAUSE_PENDING"
    assert a.is_exception is True


@pytest.mark.parametrize("oid", ["ORD-0025", "ORD-0026"])
def test_a_cash_day_whose_expected_cash_is_not_its_cash_payments_is_not_none(oid: str) -> None:
    scope = with_cash_day(
        scope_of(oid),
        EXACT_DAY,
        expected_cash_vnd=130_000,
        counted_cash_vnd=130_000,
        variance_vnd=0,
    )
    a = assess(scope, oid)
    assert a.primary == "CAUSE_PENDING"
    assert a.is_exception is True


# --- shipping omitted is a direct-sales rule ---


def test_a_marketplace_order_with_a_sale_line_of_payable_less_shipping_is_not_omitted() -> None:
    web = scope_of("ORD-0039")
    assert assess(web, "ORD-0039").primary == "SHIPPING_OMITTED"
    marketplace = with_order(web, "ORD-0039", channel_code="SHOPEE")
    a = assess(marketplace, "ORD-0039")
    assert "SHIPPING_OMITTED" not in {f.code for f in a.findings}


# --- cash cancelled, cash received, cash near the cut-off ---


def test_a_cancelled_cash_order_is_entitled_to_nothing_and_the_cash_held_is_owed_back() -> None:
    scope = with_order(scope_of("ORD-0025"), "ORD-0025", fulfillment_status="cancelled")
    a = assess(scope, "ORD-0025")
    assert a.entitlement_vnd == 0
    assert a.basis is BasisLabel.ZERO_CANCELLED
    assert a.money_received_vnd == 50_000
    assert a.exposure_vnd == -50_000
    assert a.primary == "CANCEL_NOT_REFUNDED"
    assert a.difference_type.value == "EXCESS"


def test_money_received_for_a_cash_order_is_the_cash_it_captured() -> None:
    scope = scope_of("ORD-0025")
    short = tuple(
        replace(p, amount_vnd=40_000) if p.order_id == order_of("ORD-0025") else p
        for p in scope.payments
    )
    a = assess(replace(scope, payments=short), "ORD-0025")
    assert a.money_received_vnd == 40_000


def test_a_short_cash_day_inside_the_cash_window_is_a_loss_not_a_delay() -> None:
    inside = with_cutoff(date(2026, 9, 9))
    a = assess(scope_of("ORD-0024"), "ORD-0024", inside)
    assert a.primary == "CASH_DRAWER_SHORT"
    assert a.difference_type.value == "LOSS"
    assert a.exposure_vnd == 30_000
    assert a.money_received_vnd == 290_000


def cancel_orders(scope: MerchantScope, *order_ids: str) -> MerchantScope:
    for oid in order_ids:
        scope = with_order(scope, oid, fulfillment_status="cancelled")
    return scope


def assert_cancelled_cash_position(a: OrderAssessment, captured: int) -> None:
    assert a.entitlement_vnd == 0
    assert a.basis is BasisLabel.ZERO_CANCELLED
    assert a.money_received_vnd == captured
    assert a.exposure_vnd == -captured
    assert a.primary == "CANCEL_NOT_REFUNDED"
    assert a.difference_type.value == "EXCESS"


def test_a_short_day_is_carried_by_the_convention_order_among_the_cash_orders_that_stand() -> None:
    scope = cancel_orders(scope_of("ORD-0024"), "ORD-0024")  # the order the convention picks
    run = run_merchant(scope, DEFAULT_PARAMS)
    carrier = run.assessments[order_of("ORD-0023")]  # next largest payable of the day
    assert carrier.primary == "CASH_DRAWER_SHORT"
    assert carrier.basis is BasisLabel.DRAWER_COUNT
    assert carrier.exposure_vnd == 30_000
    assert MoneyLabel.REPORTING_CONVENTION in carrier.labels
    assert_cancelled_cash_position(run.assessments[order_of("ORD-0024")], 120_000)
    assert run.assessments[order_of("ORD-0022")].primary == "NONE"
    assert MoneyLabel.REPORTING_CONVENTION not in run.assessments[order_of("ORD-0024")].labels


def test_a_short_day_with_no_cash_order_that_stands_is_a_merchant_level_finding() -> None:
    scope = cancel_orders(scope_of("ORD-0024"), "ORD-0022", "ORD-0023", "ORD-0024")
    run = run_merchant(scope, DEFAULT_PARAMS)
    day = [order_of(o) for o in ("ORD-0022", "ORD-0023", "ORD-0024")]
    assert all(run.assessments[o].primary != "CASH_DRAWER_SHORT" for o in day)
    assert all(MoneyLabel.REPORTING_CONVENTION not in run.assessments[o].labels for o in day)
    for oid, captured in zip(day, (80_000, 120_000, 120_000), strict=True):
        assert_cancelled_cash_position(run.assessments[oid], captured)
    assert any(
        abs(f.amount_vnd) == 30_000 and "cash_drawer" in f.source_table
        for f in run.merchant_findings
    )


# --- parameters that are read ---


def test_the_cash_convention_parameter_is_read_and_an_unknown_one_is_rejected() -> None:
    other = replace(
        DEFAULT_PARAMS,
        cash_reporting_convention=replace(
            DEFAULT_PARAMS.cash_reporting_convention, value="the day's first order"
        ),
    )
    scope = scope_of("ORD-0024")
    before = run_merchant(scope, DEFAULT_PARAMS)
    try:
        after = run_merchant(scope, other)
    except ValueError:
        return
    assert {o: (a.primary, a.exposure_vnd) for o, a in after.assessments.items()} != {
        o: (a.primary, a.exposure_vnd) for o, a in before.assessments.items()
    }


def test_there_is_no_parameter_that_nothing_reads() -> None:
    assert not hasattr(DEFAULT_PARAMS, "cancel_refund_target_days")


# --- a wallet's debit is not an acquirer debit ---


def test_a_debit_from_a_wallet_provider_is_not_an_acquirer_debit_and_ties_to_nothing() -> None:
    scope = scope_of("ORD-0001")  # MCH-A: wallet and QR providers, no card payment
    wallet = next(p for p in scope.payments if p.provider_code == "MOMO" and p.status == "success")
    payable = scope.orders[wallet.order_id].customer_payable_vnd
    template = scope.bank_lines[0]
    debit = replace(
        template,
        statement_line_id=BankLineId("BNK-W1"),
        amount_vnd=-(payable + 100_000),
        end_to_end_id=None,
        counterparty_kind=next(
            b for b in scope.bank_lines if b.counterparty_provider
        ).counterparty_kind,
        counterparty_provider="MOMO",
        booking_date=date(2026, 12, 1),
        description_order_refs=(),
    )
    c = kinds(replace(scope, bank_lines=(*scope.bank_lines, debit)))["BNK-W1"]
    assert c.kind is not BankLineKind.ACQUIRER_DEBIT
    assert c.order_id is None


# --- a payout reference carried by two lines ---


def test_two_lines_with_one_payout_reference_are_both_payouts_and_settle_no_transfer() -> None:
    scope = scope_of("ORD-0052")  # a pending transfer of 150,000 with no credit that fits
    payout = next(b for b in scope.bank_lines if b.end_to_end_id and b.amount_vnd > 0)
    pending = next(p for p in scope.payments if p.order_id == order_of("ORD-0052"))
    twin = replace(
        payout,
        statement_line_id=BankLineId("BNK-D1"),
        amount_vnd=pending.amount_vnd,
        booking_date=pending.initiated_at.date(),
    )
    found = kinds(replace(scope, bank_lines=(*scope.bank_lines, twin)))
    assert found[str(payout.statement_line_id)].kind is BankLineKind.PAYOUT
    assert found["BNK-D1"].kind is BankLineKind.PAYOUT
    assert found["BNK-D1"].order_id is None


# --- the cash day of an order is read from its capture by time ---


@pytest.mark.parametrize("late_first", [False, True])
def test_the_cash_day_of_an_order_does_not_depend_on_the_order_of_its_payments(
    late_first: bool,
) -> None:
    scope = scope_of("ORD-0025")
    early = next(p for p in scope.payments if p.order_id == order_of("ORD-0025"))
    late_at = datetime(2026, 9, 12, 10, 0, tzinfo=early.initiated_at.tzinfo)
    late = replace(
        early,
        payment_id=PaymentId("PAY-LATE"),
        initiated_at=late_at,
        completed_at=late_at,
    )
    rest = tuple(p for p in scope.payments if p.payment_id != early.payment_id)
    pair = (late, early) if late_first else (early, late)
    altered = replace(scope, payments=(*pair, *rest))
    links = match_scope(altered)
    oid = order_of("ORD-0025")
    ev = build_evidence(
        altered,
        oid,
        forecast_order(altered, oid, links, DEFAULT_PARAMS),
        links,
        classify_bank_lines(altered, links, DEFAULT_PARAMS),
        DEFAULT_PARAMS,
    )
    assert ev.cash_day is not None
    assert ev.cash_day.business_date == date(2026, 9, 9)


# --- the OMS-linked order of a mis-linked cash payment ---


def test_the_oms_linked_order_of_a_mislinked_cash_payment_is_the_customer_payable() -> None:
    scope = scope_of("ORD-0025")
    named = next(p for p in scope.payments if p.order_id == order_of("ORD-0025"))
    own = next(p for p in scope.payments if p.order_id == order_of("ORD-0026"))
    moved = tuple(
        replace(p, order_id=order_of("ORD-0026")) if p.payment_id == named.payment_id else p
        for p in scope.payments
        if p.payment_id != own.payment_id
    )
    a = assess(replace(scope, payments=moved), "ORD-0026")
    assert a.difference_type.value != "NOT_ASSESSED"
    assert a.basis is BasisLabel.CUSTOMER_PAYABLE
    assert MoneyLabel.CONFLICTING_EVIDENCE in a.labels


# --- an empty counterparty matches nothing; an empty own name is rejected ---

SECRET = "ZZ-CELL-VALUE-9931"


def credit_to_blank() -> str:
    classes = {str(c.statement_line_id): c for c in classes_of(scope_of("ORD-0051"))}
    return next(
        i
        for i, c in sorted(classes.items())
        if c.kind is BankLineKind.CUSTOMER_TRANSFER and c.amount_vnd > 0
    )


def edit_statement_row(package: Path, target: str, **cells: str) -> None:
    def edit(table: list[list[str]]) -> list[list[str]]:
        head = table[0]
        for row in table[1:]:
            if row[head.index("statement_line_id")] == target:
                for column, value in cells.items():
                    row[head.index(column)] = value
        return table

    edit_rows(package, "data/bank_statement.csv", edit)


def test_a_credit_with_an_empty_counterparty_alone_is_not_the_owner_the_bank_or_a_fee(
    tmp_path: Path,
) -> None:
    target = credit_to_blank()
    package = tmp_path / "copy"
    shutil.copytree(MINI, package)
    edit_statement_row(package, target, counterparty="")
    scope = load_dataset(package).scope(mid("MCH-C"))
    line = next(b for b in scope.bank_lines if b.statement_line_id == target)
    assert line.counterparty_kind is CounterpartyKind.OTHER
    own = {BankLineKind.OWNER_TOPUP, BankLineKind.BANK_INTEREST, BankLineKind.BANK_FEE}
    assert {str(c.statement_line_id): c for c in classes_of(scope)}[target].kind not in own


def says_where(message: str, file: str, column: str, row_id: str) -> bool:
    return (
        file in message
        and column in message
        and (re.search(r"(row|line)\W*\d+", message, re.I) is not None or row_id in message)
    )


def test_a_blank_bank_name_on_a_statement_row_is_rejected_naming_file_row_and_column(
    tmp_path: Path,
) -> None:
    target = credit_to_blank()
    package = tmp_path / "copy"
    shutil.copytree(MINI, package)
    edit_statement_row(package, target, bank_name="", counterparty=SECRET)
    with pytest.raises(DatasetError) as caught:
        load_dataset(package)
    message = str(caught.value)
    assert says_where(message, "bank_statement", "bank_name", target)
    assert SECRET not in message


def test_a_blank_account_name_of_a_merchant_is_rejected_naming_file_row_and_column(
    tmp_path: Path,
) -> None:
    package = tmp_path / "copy"
    shutil.copytree(MINI, package)

    def merchants(table: list[list[str]]) -> list[list[str]]:
        head = table[0]
        for row in table[1:]:
            if row[head.index("merchant_id")] == "MCH-C":
                row[head.index("bank_account_name")] = ""
                row[head.index("trade_name")] = SECRET
        return table

    edit_rows(package, "data/merchants.csv", merchants)
    with pytest.raises(DatasetError) as caught:
        load_dataset(package)
    message = str(caught.value)
    assert says_where(message, "merchants", "bank_account_name", "MCH-C")
    assert SECRET not in message


def package_without_statement_column(package: Path, column: str) -> None:
    shutil.copytree(MINI, package)

    def drop(table: list[list[str]]) -> list[list[str]]:
        at = table[0].index(column)
        return [[cell for k, cell in enumerate(row) if k != at] for row in table]

    edit_rows(package, "data/bank_statement.csv", drop)


def test_a_statement_file_without_the_bank_name_column_is_rejected_by_name(tmp_path: Path) -> None:
    package = tmp_path / "copy"
    package_without_statement_column(package, "bank_name")
    with pytest.raises(DatasetError) as caught:
        load_dataset(package)
    message = str(caught.value)
    assert "bank_statement" in message
    assert "column bank_name is missing" in message


# --- a returned cash order with a completed refund ---


def add_refund(scope: MerchantScope, oid: str, amount: int, number: int = 1) -> MerchantScope:
    pay = next(p for p in scope.payments if p.order_id == order_of(oid))
    refund = Refund(
        refund_id=RefundId(f"RFD-CASH-{number}"),
        payment_id=pay.payment_id,
        order_id=pay.order_id,
        merchant_id=pay.merchant_id,
        provider_refund_id=f"PRF-CASH-{number}",
        requested_at=pay.initiated_at,
        completed_at=pay.initiated_at,
        status="completed",
        amount_vnd=amount,
        reason_code="RETURN",
    )
    return replace(scope, refunds=(*scope.refunds, refund))


def returned_cash_order(amount: int) -> MerchantScope:
    scope = with_order(scope_of("ORD-0025"), "ORD-0025", fulfillment_status="returned")
    return add_refund(scope, "ORD-0025", amount)


@pytest.mark.parametrize(("amount", "entitled"), [(50_000, 0), (20_000, 30_000)])
def test_a_returned_cash_order_with_a_completed_refund_is_matched_net_of_the_refund(
    amount: int, entitled: int
) -> None:
    a = assess(returned_cash_order(amount), "ORD-0025")
    assert a.basis is BasisLabel.NET_AFTER_REFUND
    assert a.entitlement_vnd == entitled
    assert a.money_received_vnd == entitled  # the captured cash less the refund paid back
    assert a.exposure_vnd == 0
    assert a.primary != "CAUSE_PENDING"
    assert a.difference_type.value not in ("LOSS", "EXCESS")


@pytest.mark.parametrize(("amount", "entitled"), [(50_000, 0), (20_000, 30_000)])
def test_a_returned_cash_order_whose_books_still_carry_the_revenue_is_refund_not_synced(
    amount: int, entitled: int
) -> None:
    a = assess(returned_cash_order(amount), "ORD-0025")
    assert a.basis is BasisLabel.NET_AFTER_REFUND
    assert a.entitlement_vnd == entitled
    assert a.money_received_vnd == entitled
    assert a.exposure_vnd == 0
    assert (a.primary, a.difference_type.value, a.is_exception) == (
        "REFUND_NOT_SYNCED",
        "BOOKKEEPING",
        True,
    )


# --- a refund on the short cash day: the day's total does not depend on the carrier ---

SHORT_DAY = ("ORD-0022", "ORD-0023", "ORD-0024")  # ORD-0024 carries the 30,000 shortage


@pytest.mark.parametrize(
    ("refunded", "carrier", "expected"),
    [
        ("ORD-0024", "ORD-0023", {"ORD-0022": 0, "ORD-0023": 30_000, "ORD-0024": 10_000}),
        ("ORD-0022", "ORD-0024", {"ORD-0022": 10_000, "ORD-0023": 0, "ORD-0024": 30_000}),
    ],
)
def test_a_completed_refund_on_the_short_day_adds_to_its_order_and_the_day_total_is_the_same(
    refunded: str, carrier: str, expected: dict[str, int]
) -> None:
    scope = add_refund(scope_of("ORD-0024"), refunded, 10_000)
    run = run_merchant(scope, DEFAULT_PARAMS)
    found = {o: run.assessments[order_of(o)].exposure_vnd for o in SHORT_DAY}
    assert found == expected
    assert sum(v or 0 for v in found.values()) == 40_000
    shown = run.assessments[order_of(carrier)]
    assert shown.primary == "CASH_DRAWER_SHORT"
    assert shown.basis is BasisLabel.DRAWER_COUNT
    assert shown.entitlement_vnd == 320_000


def test_the_carrier_is_chosen_among_the_standing_orders_with_no_difference_of_their_own() -> None:
    scope = add_refund(scope_of("ORD-0024"), "ORD-0024", 10_000)
    run = run_merchant(scope, DEFAULT_PARAMS)
    carrier = run.assessments[order_of("ORD-0023")]
    assert (carrier.primary, carrier.exposure_vnd) == ("CASH_DRAWER_SHORT", 30_000)
    assert MoneyLabel.REPORTING_CONVENTION in carrier.labels
    own = run.assessments[order_of("ORD-0024")]
    assert (own.primary, own.exposure_vnd) == ("CAUSE_PENDING", 10_000)
    assert MoneyLabel.REPORTING_CONVENTION not in own.labels


def test_when_every_standing_order_has_its_own_difference_the_convention_pick_carries_both() -> (
    None
):
    scope = scope_of("ORD-0024")
    for number, oid in enumerate(SHORT_DAY, start=1):
        scope = add_refund(scope, oid, 10_000, number)
    run = run_merchant(scope, DEFAULT_PARAMS)
    carrier = run.assessments[order_of("ORD-0024")]  # largest payable, ties to the largest id
    assert carrier.exposure_vnd == 40_000
    assert MoneyLabel.REPORTING_CONVENTION in carrier.labels
    assert MoneyLabel.CAUSE_PENDING in carrier.labels
    assert carrier.always_review is True
    assert [run.assessments[order_of(o)].exposure_vnd for o in ("ORD-0022", "ORD-0023")] == [
        10_000,
        10_000,
    ]


# --- REFUND_NOT_SYNCED near-misses ---

SYNCED_ORDER = "ORD-0011"  # returned, refunded in full by a refund line, books still carry revenue


def codes(a: OrderAssessment) -> set[str]:
    return {f.code for f in a.findings}


def test_the_refund_not_synced_order_of_these_cases_fires() -> None:
    assert "REFUND_NOT_SYNCED" in codes(assess(scope_of(SYNCED_ORDER), SYNCED_ORDER))


def test_a_delivered_order_with_a_completed_refund_does_not_fire() -> None:
    scope = with_order(scope_of(SYNCED_ORDER), SYNCED_ORDER, fulfillment_status="delivered")
    assert "REFUND_NOT_SYNCED" not in codes(assess(scope, SYNCED_ORDER))


def test_a_returned_refunded_order_whose_books_no_longer_carry_the_revenue_does_not_fire() -> None:
    scope = with_books(scope_of(SYNCED_ORDER), SYNCED_ORDER, revenue_511_vnd=0)
    assert "REFUND_NOT_SYNCED" not in codes(assess(scope, SYNCED_ORDER))


def test_a_refund_only_partly_deducted_by_its_refund_line_does_not_fire() -> None:
    scope = scope_of(SYNCED_ORDER)
    lines = tuple(
        replace(ln, amount_vnd=-100_000) if ln.line_type == "refund" else ln
        for ln in scope.settlement_lines
    )
    assert any(ln.amount_vnd == -100_000 for ln in lines)
    assert "REFUND_NOT_SYNCED" not in codes(
        assess(replace(scope, settlement_lines=lines), SYNCED_ORDER)
    )


# --- a pending transfer with several candidate credits, still inside its window ---


def test_a_pending_transfer_with_two_candidate_credits_is_reviewed_inside_its_window() -> None:
    scope = scope_of("ORD-0053")
    pay = next(p for p in scope.payments if p.order_id == order_of("ORD-0053"))
    credit_days = sorted(b.booking_date for b in scope.bank_lines if b.amount_vnd == pay.amount_vnd)
    inside = with_cutoff(credit_days[-1])
    a = assess(scope, "ORD-0053", inside)
    assert a.exposure_vnd == 0  # still inside the window
    assert a.always_review is True


# --- the chargeback shortlist holds card payments only ---


def test_a_non_card_capture_of_the_same_provider_is_not_on_the_chargeback_shortlist() -> None:
    scope = clone_card_order(scope_of(CHARGEBACK), CHARGEBACK, "ORD-9102")
    scope = replace(
        scope,
        payments=tuple(
            replace(p, method_code="EWALLET") if p.order_id == order_of("ORD-9102") else p
            for p in scope.payments
        ),
    )
    tie = kinds(scope)[CHARGEBACK_DEBIT]
    assert (tie.order_id, tie.tie) == (order_of(CHARGEBACK), Tie.STRUCTURAL)
    assert tie.candidates == ()


# --- pending transfers and customer credits ---

TRANSFER = "ORD-0051"  # a pending transfer of 200,000 initiated on 9 September
TRANSFER_CREDIT = "BNK-0038"  # its credit, booked on 10 September


@pytest.mark.parametrize(("days_from_initiation", "matched"), [(-1, False), (0, True), (1, True)])
def test_a_credit_dated_before_the_transfer_was_initiated_is_not_a_candidate(
    days_from_initiation: int, matched: bool
) -> None:
    scope = edit_bank_line(
        scope_of(TRANSFER),
        TRANSFER_CREDIT,
        booking_date=date(2026, 9, 9) + timedelta(days=days_from_initiation),
    )
    credit = kinds(scope)[TRANSFER_CREDIT]
    assert (credit.order_id == order_of(TRANSFER)) is matched
    assert credit.candidates == ()


def test_one_credit_with_two_pending_transfers_of_its_amount_matches_neither() -> None:
    scope = scope_of(TRANSFER)
    first = next(p for p in scope.payments if p.order_id == order_of(TRANSFER))
    ref = "CLONE-TRANSFER-2"
    second_id = order_of("ORD-9201")
    scope = replace(
        scope,
        orders={
            **scope.orders,
            second_id: replace(
                scope.orders[order_of(TRANSFER)], order_id=second_id, channel_order_ref=ref
            ),
        },
        payments=(
            *scope.payments,
            replace(
                first,
                payment_id=PaymentId("PAY-9201"),
                order_id=second_id,
                provider_order_ref_raw=ref,
                provider_order_ref=ref,
            ),
        ),
        receivables={
            **scope.receivables,
            second_id: replace(scope.receivables[order_of(TRANSFER)], order_id=second_id),
        },
    )
    credit = kinds(scope)[TRANSFER_CREDIT]
    assert credit.order_id is None
    assert credit.candidates == (order_of(TRANSFER), second_id)
    assert assess(scope, TRANSFER).always_review is True
    assert assess(scope, "ORD-9201").always_review is True


# --- a returned cash order never carries the day's shortage ---


def test_a_returned_cash_order_does_not_carry_the_short_days_shortage() -> None:
    scope = with_order(scope_of("ORD-0024"), "ORD-0024", fulfillment_status="returned")
    run = run_merchant(scope, DEFAULT_PARAMS)
    carrier = run.assessments[order_of("ORD-0023")]
    assert (carrier.primary, carrier.exposure_vnd) == ("CASH_DRAWER_SHORT", 30_000)
    returned = run.assessments[order_of("ORD-0024")]
    assert returned.primary != "CASH_DRAWER_SHORT"
    assert MoneyLabel.REPORTING_CONVENTION not in returned.labels


# --- a penalty is netting only on an order delivered on time ---

NETTING = "ORD-0019"


def test_the_netting_order_of_these_cases_fires() -> None:
    assert "PAYOUT_NETTING" in codes(assess(scope_of(NETTING), NETTING))


@pytest.mark.parametrize("field", ["delivered_at", "promise_deliver_by"])
def test_a_penalty_on_an_undelivered_order_or_one_with_no_promise_is_not_netting(
    field: str,
) -> None:
    scope = with_order(scope_of(NETTING), NETTING, **{field: None})
    assert "PAYOUT_NETTING" not in codes(assess(scope, NETTING))


# --- the class of a bank line does not depend on what else its counterparty is ---


def test_a_line_of_the_own_bank_is_interest_or_a_fee_even_when_that_bank_is_a_provider_code(
    tmp_path: Path,
) -> None:
    classes = {str(c.statement_line_id): c for c in classes_of(scope_of(TRANSFER))}
    interest = next(i for i, c in sorted(classes.items()) if c.kind is BankLineKind.BANK_INTEREST)
    fee = next(i for i, c in sorted(classes.items()) if c.kind is BankLineKind.BANK_FEE)
    package = tmp_path / "copy"
    shutil.copytree(MINI, package)
    provider = next(
        c.provider_code for c in scope_of(TRANSFER).contracts if c.provider_code == "ONEPAY"
    )

    def rename(table: list[list[str]]) -> list[list[str]]:
        head = table[0]
        for row in table[1:]:
            if row[head.index("statement_line_id")] in (interest, fee):
                row[head.index("counterparty")] = provider
                row[head.index("bank_name")] = provider
        return table

    edit_rows(package, "data/bank_statement.csv", rename)
    found = {
        str(c.statement_line_id): c.kind
        for c in classes_of(load_dataset(package).scope(mid("MCH-C")))
    }
    assert found[interest] is BankLineKind.BANK_INTEREST
    assert found[fee] is BankLineKind.BANK_FEE


def test_a_line_carrying_a_payout_reference_is_a_payout_whatever_its_counterparty() -> None:
    scope = scope_of(TRANSFER)
    payout = next(
        b
        for b in scope.bank_lines
        if kinds(scope)[str(b.statement_line_id)].kind is BankLineKind.PAYOUT
    )
    own = edit_bank_line(
        scope, str(payout.statement_line_id), counterparty_kind=CounterpartyKind.OWN_BANK
    )
    assert kinds(own)[str(payout.statement_line_id)].kind is BankLineKind.PAYOUT


# --- two payouts sharing one bank reference ---


def test_two_settlements_with_one_bank_reference_leave_the_line_unlinked_and_unexplained() -> None:
    scope = scope_of(TRANSFER)
    first = next(iter(scope.settlements.values()))
    twin = replace(first, settlement_id=SettlementId("STL-TWIN"))
    scope = replace(scope, settlements={**scope.settlements, twin.settlement_id: twin})
    line = next(b for b in scope.bank_lines if b.end_to_end_id == first.bank_reference)
    found = kinds(scope)[str(line.statement_line_id)]
    assert found.kind is BankLineKind.PAYOUT
    assert found.settlement_id is None
    run = run_merchant(scope, DEFAULT_PARAMS)
    assert any(
        f.kind.value == "UNEXPLAINED" and f.source_id == str(line.statement_line_id)
        for f in run.merchant_findings
    )
