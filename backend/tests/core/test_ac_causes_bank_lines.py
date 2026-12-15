"""Bank lines: one class each, from structured fields; text only corroborates; a credit settles
at most one order. Mini data set, and the organisers' data where marked."""

import tomllib
from collections import Counter
from dataclasses import replace
from datetime import date
from pathlib import Path

import pytest

from mra.core.bank_lines import BankLineClass, BankLineKind, classify_bank_lines
from mra.core.match import match_scope
from mra.core.params import DEFAULT_PARAMS
from mra.core.records import BankLineId, CounterpartyKind, OrderId
from mra.core.tie import Tie
from tests.core.causes_support import (
    EXPECTS,
    classes_of,
    evidence_with_bank,
    mini_dataset,
    mini_run,
    scope_of,
    with_window,
)

EXPECTATIONS = tomllib.loads(
    (Path(__file__).resolve().parents[1] / "data_expectations.toml").read_text(encoding="utf-8")
)


def mini_classes() -> list[BankLineClass]:
    out: list[BankLineClass] = []
    for mid in mini_dataset().merchant_ids():
        out.extend(classes_of(mini_dataset().scope(mid)))
    return out


def line(kind: BankLineKind, amount: int, day: date) -> BankLineClass:
    (found,) = [
        c
        for c in mini_classes()
        if c.kind is kind and c.amount_vnd == amount and c.booking_date == day
    ]
    return found


# --- every line gets exactly one class ------------------------------------------------------------


def test_every_bank_line_of_the_mini_set_gets_exactly_one_class() -> None:
    for mid in mini_dataset().merchant_ids():
        scope = mini_dataset().scope(mid)
        classes = classes_of(scope)
        ids = [c.statement_line_id for c in classes]
        assert sorted(ids) == sorted(b.statement_line_id for b in scope.bank_lines)
        assert len(set(ids)) == len(ids)
        assert all(isinstance(c.kind, BankLineKind) for c in classes)


def test_the_classes_of_the_mini_set_are_counted() -> None:
    counted = Counter(c.kind.value for c in mini_classes())
    payouts = len(
        [s for mid in mini_dataset().merchant_ids() for s in mini_dataset().scope(mid).settlements]
    )
    assert counted == {
        "PAYOUT": payouts,
        "BANK_INTEREST": 7,
        "BANK_FEE": 3,
        "OWNER_TOPUP": 1,
        "CUSTOMER_TRANSFER": 3,
        "ACQUIRER_DEBIT": 2,
    }


def test_a_payout_credit_and_a_refund_batch_debit_are_payouts_with_their_settlement() -> None:
    payout_lines = [c for c in mini_classes() if c.kind is BankLineKind.PAYOUT]
    assert all(c.settlement_id is not None for c in payout_lines)
    assert any(c.amount_vnd < 0 for c in payout_lines)  # a refund-netted batch is not a chargeback
    assert all(c.order_id is None for c in payout_lines)


def test_interest_fees_and_the_owners_money_are_classified_by_counterparty() -> None:
    kinds = {c.statement_line_id: c.kind for c in mini_classes()}
    scope_b = mini_dataset().scope(next(m for m in mini_dataset().merchant_ids() if m == "MCH-B"))
    topup = [b for b in scope_b.bank_lines if b.counterparty_kind is CounterpartyKind.OWN_ACCOUNT]
    assert len(topup) == 1
    assert kinds[topup[0].statement_line_id] is BankLineKind.OWNER_TOPUP
    for mid in mini_dataset().merchant_ids():
        for b in mini_dataset().scope(mid).bank_lines:
            if b.counterparty_kind is CounterpartyKind.OWN_BANK:
                want = BankLineKind.BANK_INTEREST if b.amount_vnd > 0 else BankLineKind.BANK_FEE
                assert kinds[b.statement_line_id] is want


# --- an interest credit is never a customer transfer ----------------------------------------------


def test_an_interest_credit_equal_to_an_open_orders_amount_is_not_matched() -> None:
    credit = line(BankLineKind.BANK_INTEREST, 150_000, date(2026, 9, 15))
    assert credit.order_id is None
    order = EXPECTS["interest_equal_to_an_open_transfer"].order
    scope = scope_of(order)
    ev = evidence_with_bank(scope, order)
    assert ev.matched_transfer is None
    assert ev.matched_transfer_vnd == 0
    assert ev.money_received_vnd == 0


# --- customer transfers: one credit, one order ----------------------------------------------------


def test_a_customer_transfer_matches_its_pending_order_and_adds_to_money_received() -> None:
    order = EXPECTS["transfer_unmatched"].order
    credit = line(BankLineKind.CUSTOMER_TRANSFER, 200_000, date(2026, 9, 10))
    assert credit.order_id == OrderId(order)
    ev = evidence_with_bank(scope_of(order), order)
    assert ev.matched_transfer is not None
    assert ev.matched_transfer.amount_vnd == 200_000
    assert ev.matched_transfer_vnd == 200_000
    assert ev.money_received_vnd == 200_000


def test_two_credits_for_one_pending_order_match_none_and_list_the_candidates() -> None:
    order = OrderId(EXPECTS["transfer_with_two_candidate_credits"].order)
    first = line(BankLineKind.CUSTOMER_TRANSFER, 175_000, date(2026, 9, 14))
    second = line(BankLineKind.CUSTOMER_TRANSFER, 175_000, date(2026, 9, 15))
    for credit in (first, second):
        assert credit.order_id is None
        assert order in credit.candidates
    assert evidence_with_bank(scope_of(order), order).money_received_vnd == 0


def test_one_credit_settles_at_most_one_order() -> None:
    matched = [
        c.order_id
        for c in mini_classes()
        if c.kind is BankLineKind.CUSTOMER_TRANSFER and c.order_id
    ]
    assert len(matched) == len(set(matched)) == 1


def test_the_window_decides_which_credit_is_a_candidate() -> None:
    order = OrderId(EXPECTS["transfer_with_two_candidate_credits"].order)
    scope = scope_of(order)
    same_day = {
        c.statement_line_id: c
        for c in classify_bank_lines(scope, match_scope(scope), with_window(0))
        if c.kind is BankLineKind.CUSTOMER_TRANSFER
    }
    credit = line(BankLineKind.CUSTOMER_TRANSFER, 175_000, date(2026, 9, 14))
    assert same_day[credit.statement_line_id].order_id == order
    other = line(BankLineKind.CUSTOMER_TRANSFER, 175_000, date(2026, 9, 15))
    assert same_day[other.statement_line_id].order_id is None
    one_day = {
        c.statement_line_id: c
        for c in classify_bank_lines(scope, match_scope(scope), with_window(1))
    }
    assert one_day[credit.statement_line_id].order_id is None  # two candidates again


def test_the_default_window_is_three_days() -> None:
    assert DEFAULT_PARAMS.transfer_match_window_days.value == 3


# --- chargebacks: the structure ties, the text only corroborates ----------------------------------


def test_a_chargeback_is_tied_by_structure_and_the_text_corroborates() -> None:
    debit = line(BankLineKind.ACQUIRER_DEBIT, -350_000, date(2026, 10, 6))
    order = EXPECTS["chargeback"].order
    assert debit.order_id == OrderId(order)
    assert debit.tie is Tie.STRUCTURAL
    assert debit.text_names_same_order is True


def test_a_tied_debit_subtracts_from_the_money_received() -> None:
    order = EXPECTS["chargeback"].order
    ev = evidence_with_bank(scope_of(order), order)
    assert ev.bank_debit_vnd == -350_000
    assert [f.amount_vnd for f in ev.tied_bank_debits] == [-350_000]
    assert ev.tied_bank_debits[0].unique_structural_tie is True
    assert ev.tied_bank_debits[0].text_names_same_order is True
    assert ev.money_received_vnd == 245_600 - 350_000


def test_text_naming_an_order_outside_the_shortlist_classifies_nothing() -> None:
    debit = line(BankLineKind.ACQUIRER_DEBIT, -777_000, date(2026, 10, 8))
    assert debit.order_id is None
    assert debit.tie is None
    named = EXPECTS["matched_order_named_by_an_untied_debit"].order
    scope = scope_of(named)
    ev = evidence_with_bank(scope, named)
    assert ev.tied_bank_debits == ()
    assert ev.bank_debit_vnd == 0
    assert mini_run() is not None


def _with_changed_lines(order: str, change):  # type: ignore[no-untyped-def]
    scope = scope_of(order)
    return scope, replace(scope, bank_lines=tuple(change(b) for b in scope.bank_lines))


def test_text_alone_never_classifies_a_line() -> None:
    order = EXPECTS["matched_plain"].order
    scope = scope_of(order)
    ref = scope.orders[OrderId(order)].channel_order_ref
    # A credit from an unknown counterparty that names the order but fits no pending transfer.
    stray = replace(
        scope.bank_lines[0],
        statement_line_id=BankLineId("BNK-X1"),
        amount_vnd=123_000,
        end_to_end_id=None,
        counterparty_kind=CounterpartyKind.OTHER,
        counterparty_provider=None,
        description_order_refs=(ref,),
    )
    # A debit that is neither the bank's, nor a provider's, naming the order.
    debit = replace(stray, statement_line_id=BankLineId("BNK-X2"), amount_vnd=-123_000)
    classes = {
        c.statement_line_id: c
        for c in classify_bank_lines(
            replace(scope, bank_lines=(*scope.bank_lines, stray, debit)),
            match_scope(replace(scope, bank_lines=(*scope.bank_lines, stray, debit))),
            DEFAULT_PARAMS,
        )
    }
    assert classes[BankLineId("BNK-X1")].order_id is None
    assert classes[BankLineId("BNK-X1")].kind is BankLineKind.CUSTOMER_TRANSFER
    assert classes[BankLineId("BNK-X2")].order_id is None
    assert classes[BankLineId("BNK-X2")].kind is BankLineKind.OTHER


def test_a_line_with_no_structure_to_place_it_is_other_and_a_merchant_level_unexplained() -> None:
    order = EXPECTS["matched_plain"].order
    scope = scope_of(order)
    debit = replace(
        scope.bank_lines[0],
        statement_line_id=BankLineId("BNK-X9"),
        amount_vnd=-5_000,
        end_to_end_id=None,
        counterparty_kind=CounterpartyKind.OTHER,
        counterparty_provider=None,
    )
    classes = classify_bank_lines(
        replace(scope, bank_lines=(*scope.bank_lines, debit)),
        match_scope(scope),
        DEFAULT_PARAMS,
    )
    assert [c.kind for c in classes if c.statement_line_id == BankLineId("BNK-X9")] == [
        BankLineKind.OTHER
    ]


def test_the_chargeback_debit_of_a_run_is_not_a_merchant_level_finding_and_the_untied_one_is() -> (
    None
):
    unexplained = [
        f
        for mr in mini_run().merchant_runs.values()
        for f in mr.merchant_findings
        if f.kind.value == "UNEXPLAINED"
    ]
    assert sorted(f.amount_vnd for f in unexplained) == [-777_000, 175_000, 175_000]


# --- the organisers' data ------------------------------------------------------------------------


@pytest.fixture(scope="module")
def real_classes(data_root: Path) -> list[BankLineClass]:
    from mra.core.loader import load_dataset

    dataset = load_dataset(data_root)
    out: list[BankLineClass] = []
    for mid in dataset.merchant_ids():
        out.extend(classes_of(dataset.scope(mid)))
    return out


@pytest.mark.data
def test_every_bank_line_of_the_package_has_one_class_and_the_counts_are_the_studys(
    real_classes: list[BankLineClass],
) -> None:
    expected = EXPECTATIONS["bank_classes"]
    counted = Counter(c.kind.value for c in real_classes)
    assert len(real_classes) == len({c.statement_line_id for c in real_classes})
    for kind in BankLineKind:
        assert counted.get(kind.value, 0) == expected[kind.value], kind


@pytest.mark.data
def test_every_acquirer_debit_is_tied_and_every_customer_transfer_is_matched(
    real_classes: list[BankLineClass],
) -> None:
    expected = EXPECTATIONS["bank_classes"]
    debits = [c for c in real_classes if c.kind is BankLineKind.ACQUIRER_DEBIT]
    transfers = [c for c in real_classes if c.kind is BankLineKind.CUSTOMER_TRANSFER]
    assert sum(c.order_id is not None for c in debits) == expected["acquirer_debits_tied"]
    assert sum(c.order_id is not None for c in transfers) == expected["customer_transfers_matched"]
    assert [c.tie for c in debits] == [Tie.STRUCTURAL] * expected["acquirer_debits_tied"]
    assert sum(c.text_names_same_order is True for c in debits) == len(debits)


@pytest.mark.data
@pytest.mark.parametrize("days", [None, 2])
def test_the_matching_is_one_to_one_at_the_window_and_at_two_days(
    data_root: Path, days: int | None
) -> None:
    from mra.core.loader import load_dataset

    dataset = load_dataset(data_root)
    p = DEFAULT_PARAMS if days is None else with_window(days)
    matched: list[OrderId] = []
    for mid in dataset.merchant_ids():
        scope = dataset.scope(mid)
        for c in classify_bank_lines(scope, match_scope(scope), p):
            if c.kind is BankLineKind.CUSTOMER_TRANSFER:
                assert c.order_id is not None
                assert c.candidates in ((), (c.order_id,))
                matched.append(c.order_id)
    assert (
        len(matched)
        == len(set(matched))
        == EXPECTATIONS["bank_classes"]["customer_transfers_matched"]
    )
