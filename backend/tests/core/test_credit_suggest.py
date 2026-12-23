"""F06, from money to order: a customer credit tied to no order is ranked against the merchant's
orders by structured fields only. Worlds are invented with the package builder; the figures are
literals worked out here."""

import tomllib
from dataclasses import replace
from datetime import date
from pathlib import Path

from mra.core.bank_lines import BankLineKind
from mra.core.credit_suggest import (
    books_paid_without_credit,
    suggest_orders_for_credits,
    untied_credits,
)
from mra.core.loader import load_dataset
from mra.core.match import match_scope
from mra.core.params import DEFAULT_CREDIT_PARAMS, DEFAULT_PARAMS
from mra.core.pipeline import run_merchant
from mra.core.records import OrderId
from tests.core.causes_support import EXPECTS, mini_dataset, scope_of
from tests.core.credit_world import VIETQR, Amounts, CreditWorld, T, classified

P = DEFAULT_PARAMS
C = DEFAULT_CREDIT_PARAMS
EXPECTED = tomllib.loads(
    (Path(__file__).resolve().parents[1] / "data_expectations.toml").read_text(encoding="utf-8")
)


def suggestions(world: CreditWorld, p=C):  # type: ignore[no-untyped-def]
    scope = world.scope()
    links, bank = classified(scope)
    return scope, bank, suggest_orders_for_credits(scope, links, bank, p)


def test_a_credit_the_transfer_matcher_could_not_tie_is_listed_with_the_order_of_its_amount() -> (
    None
):
    w = CreditWorld()
    a = w.awaiting(300_000, T(9, 10, 9))
    w.awaiting(450_000, T(9, 10, 10))
    w.credit(date(2026, 9, 11), 300_000)
    w.credit(date(2026, 9, 12), 300_000)  # a second equal credit: neither is tied
    _, _, found = suggestions(w)
    assert [c.amount_vnd for c in found] == [300_000, 300_000]
    for credit in found:
        assert [s.order_id for s in credit.candidates] == [a.order_id]
        assert credit.candidates[0].rank == 1
        assert credit.candidates[0].amount_difference_vnd == 0


def test_a_credit_the_matcher_tied_is_not_untied() -> None:
    w = CreditWorld()
    w.awaiting(200_000, T(9, 9, 10))
    w.credit(date(2026, 9, 10), 200_000)
    scope = w.scope()
    _, bank = classified(scope)
    assert untied_credits(bank) == ()


def test_only_customer_credits_are_untied_credits() -> None:
    w = CreditWorld()
    w.awaiting(200_000, T(9, 9, 10))
    scope = w.scope()  # the world holds one interest line and no customer credit
    _, bank = classified(scope)
    assert [c.kind for c in bank] == [BankLineKind.BANK_INTEREST]
    assert untied_credits(bank) == ()


def test_the_amount_must_be_equal_or_within_the_tolerance() -> None:
    w = CreditWorld()
    near = w.awaiting(300_000, T(9, 10, 9))
    w.awaiting(302_000, T(9, 10, 10))  # 2,000 away: outside the 1,000 tolerance
    w.awaiting(250_000, T(9, 10, 11))
    w.credit(date(2026, 9, 11), 299_500)
    w.credit(date(2026, 9, 12), 299_500)
    _, _, found = suggestions(w)
    assert [s.order_id for s in found[0].candidates] == [near.order_id]
    assert found[0].candidates[0].amount_difference_vnd == -500


def test_the_tolerance_is_a_parameter() -> None:
    w = CreditWorld()
    w.awaiting(300_000, T(9, 10, 9))
    w.credit(date(2026, 9, 11), 305_000)
    w.credit(date(2026, 9, 11), 305_000)
    wide = replace(
        C,
        credit_match_amount_tolerance_vnd=replace(C.credit_match_amount_tolerance_vnd, value=5_000),
    )
    _, _, narrow = suggestions(w)
    _, _, wider = suggestions(w, wide)
    assert narrow[0].candidates == ()
    assert len(wider[0].candidates) == 1


def test_the_order_must_come_before_the_credit_and_inside_the_window() -> None:
    w = CreditWorld()
    inside = w.awaiting(300_000, T(9, 4, 9))  # 7 days before 11 September: the window's edge
    w.awaiting(300_000, T(9, 3, 9))  # 8 days before: outside
    w.awaiting(300_000, T(9, 12, 9))  # after the credit
    w.credit(date(2026, 9, 11), 300_000)
    w.credit(date(2026, 9, 11), 300_000)
    _, _, found = suggestions(w)
    assert [s.order_id for s in found[0].candidates] == [inside.order_id]
    assert found[0].candidates[0].days_before_credit == 7


def test_an_order_placed_the_same_day_is_a_candidate() -> None:
    w = CreditWorld()
    same = w.awaiting(300_000, T(9, 11, 23))
    w.credit(date(2026, 9, 11), 300_000)
    w.credit(date(2026, 9, 11), 300_000)
    _, _, found = suggestions(w)
    assert [s.order_id for s in found[0].candidates] == [same.order_id]
    assert found[0].candidates[0].days_before_credit == 0


def test_the_method_must_be_one_that_can_arrive_as_a_transfer() -> None:
    w = CreditWorld()
    qr = w.awaiting(300_000, T(9, 10, 9), rate="VIETQR")
    w.card_paid(300_000, T(9, 10, 10))  # a card order of the same amount
    w.credit(date(2026, 9, 11), 300_000)
    w.credit(date(2026, 9, 11), 300_000)
    _, _, found = suggestions(w)
    assert [s.order_id for s in found[0].candidates] == [qr.order_id]


def test_an_order_whose_payment_was_captured_is_already_paid() -> None:
    w = CreditWorld()
    w.awaiting(300_000, T(9, 10, 9), status="success")
    open_order = w.awaiting(300_000, T(9, 10, 10))
    w.credit(date(2026, 9, 11), 300_000)
    w.credit(date(2026, 9, 11), 300_000)
    _, _, found = suggestions(w)
    assert [s.order_id for s in found[0].candidates] == [open_order.order_id]


def test_an_order_part_paid_is_matched_on_what_it_still_owes() -> None:
    w = CreditWorld()
    part = w.awaiting(500_000, T(9, 10, 9), status="partial", pay_amount=200_000)
    w.credit(date(2026, 9, 11), 300_000)
    w.credit(date(2026, 9, 11), 300_000)
    _, _, found = suggestions(w)
    assert [s.order_id for s in found[0].candidates] == [part.order_id]
    assert found[0].candidates[0].due_vnd == 300_000


def test_a_cancelled_order_is_not_a_candidate() -> None:
    w = CreditWorld()
    w.awaiting(300_000, T(9, 10, 9), cancelled=T(9, 10, 12))
    w.credit(date(2026, 9, 11), 300_000)
    w.credit(date(2026, 9, 11), 300_000)
    _, _, found = suggestions(w)
    assert found[0].candidates == ()


def test_an_order_already_tied_to_a_credit_is_not_a_candidate() -> None:
    w = CreditWorld()
    tied = w.awaiting(200_000, T(9, 9, 10))
    w.credit(date(2026, 9, 10), 200_000)  # the matcher ties this one to the order
    w.credit(date(2026, 9, 11), 200_500)  # 500 away from the same order: untied
    scope = w.scope()
    links, bank = classified(scope)
    assert [c.order_id for c in bank if c.order_id] == [tied.order_id]
    found = suggest_orders_for_credits(scope, links, bank, C)
    assert [c.amount_vnd for c in found] == [200_500]
    assert found[0].candidates == ()


def test_closer_amount_then_the_shorter_wait_then_earlier_time_then_id() -> None:
    w = CreditWorld()
    far = w.awaiting(300_000, T(9, 5, 9))  # exact amount, 6 days before
    near = w.awaiting(300_000, T(9, 9, 9))  # exact amount, 2 days before
    off = w.awaiting(300_500, T(9, 10, 9))  # 500 away, 1 day before
    w.credit(date(2026, 9, 11), 300_000)
    w.credit(date(2026, 9, 11), 300_000)
    _, _, found = suggestions(w)
    assert [s.order_id for s in found[0].candidates] == [near.order_id, far.order_id, off.order_id]
    assert [s.rank for s in found[0].candidates] == [1, 2, 3]


def test_a_full_tie_is_broken_by_the_earlier_order_time_then_the_order_id() -> None:
    w = CreditWorld()
    later = w.awaiting(300_000, T(9, 10, 15))
    earlier = w.awaiting(300_000, T(9, 10, 9))
    twin_a = w.awaiting(300_000, T(9, 10, 15))
    w.credit(date(2026, 9, 11), 300_000)
    w.credit(date(2026, 9, 11), 300_000)
    _, _, found = suggestions(w)
    ids = [s.order_id for s in found[0].candidates]
    assert ids[0] == earlier.order_id
    assert ids[1:] == sorted([later.order_id, twin_a.order_id])


def test_the_order_of_the_rows_does_not_decide() -> None:
    forward, backward = CreditWorld(), CreditWorld()
    for world, specs in (
        (forward, [(300_000, 9), (300_000, 10), (300_000, 8)]),
        (backward, [(300_000, 8), (300_000, 10), (300_000, 9)]),
    ):
        for amount, day in specs:
            world.awaiting(amount, T(9, day, 9))
        world.credit(date(2026, 9, 11), 300_000)
        world.credit(date(2026, 9, 11), 300_000)
    _, _, a = suggestions(forward)
    _, _, b = suggestions(backward)
    assert [(s.rank, s.days_before_credit) for s in a[0].candidates] == [
        (s.rank, s.days_before_credit) for s in b[0].candidates
    ]


def test_the_list_is_cut_to_the_parameter_but_keeps_the_count_of_all() -> None:
    w = CreditWorld()
    for hour in range(8, 15):
        w.awaiting(300_000, T(9, 10, hour))
    w.credit(date(2026, 9, 11), 300_000)
    w.credit(date(2026, 9, 11), 300_000)
    _, _, found = suggestions(w)
    credit = found[0]
    assert len(credit.candidates) == 7
    top = credit.top(frozenset(), 5)
    assert [s.rank for s in top] == [1, 2, 3, 4, 5]


def test_an_order_confirmed_for_another_credit_leaves_the_list_and_ranks_are_renumbered() -> None:
    w = CreditWorld()
    first = w.awaiting(300_000, T(9, 10, 9))
    second = w.awaiting(300_000, T(9, 10, 10))
    w.credit(date(2026, 9, 11), 300_000)
    w.credit(date(2026, 9, 11), 300_000)
    _, _, found = suggestions(w)
    top = found[0].top(frozenset({first.order_id}), 5)
    assert [(s.order_id, s.rank) for s in top] == [(second.order_id, 1)]


def test_suggestions_come_in_credit_order() -> None:
    w = CreditWorld()
    w.awaiting(300_000, T(9, 10, 9))
    w.awaiting(300_000, T(9, 10, 9))
    w.credit(date(2026, 9, 12), 300_000)
    w.credit(date(2026, 9, 11), 300_000)
    _, _, found = suggestions(w)
    assert [c.booking_date for c in found] == [date(2026, 9, 11), date(2026, 9, 12)]
    assert all(isinstance(c.statement_line_id, str) for c in found)


# --- the books say paid, no bank credit supports it ----------------------------------------------


def test_a_settled_order_the_books_call_paid_is_supported_by_its_payout() -> None:
    w = CreditWorld()
    w.card_paid(300_000, T(9, 10, 9))
    scope = w.scope()
    links, bank = classified(scope)
    assert books_paid_without_credit(scope, links, bank, C) == ()


def test_an_order_the_books_call_paid_with_no_payment_is_listed_with_the_booked_amount() -> None:
    w = CreditWorld()
    o = w.b.order(w.ctx, "POS", T(9, 9, 10), Amounts(130_000), VIETQR)
    w.b.books(o, bank=130_000)
    scope = w.scope()
    links, bank = classified(scope)
    found = books_paid_without_credit(scope, links, bank, C)
    assert [(f.order_id, f.booked_vnd) for f in found] == [(o.order_id, 130_000)]
    assert found[0].last_posted_on == date(2026, 9, 9)


def test_a_customer_credit_tied_to_the_order_supports_the_books() -> None:
    w = CreditWorld()
    o = w.awaiting(200_000, T(9, 9, 10))
    w.credit(date(2026, 9, 10), 200_000)
    # re-book the order's receipt: a bank debit of the order's amount
    w.b.rows["data/gl_journal.csv"].append(
        [
            "JNL-X",
            "1",
            w.ctx.merchant_id,
            o.order_id,
            "2026-09-10T10:00:00+07:00",
            "112",
            "200000",
            "0",
            "",
        ]
    )
    scope = w.scope()
    links, bank = classified(scope)
    assert [c.order_id for c in bank if c.order_id] == [o.order_id]
    assert books_paid_without_credit(scope, links, bank, C) == ()


def test_an_order_booked_to_cash_is_not_a_bank_receipt() -> None:
    w = CreditWorld()
    o = w.b.order(w.ctx, "POS", T(9, 9, 10), Amounts(80_000), VIETQR)
    w.b.books(o, cash=80_000)
    scope = w.scope()
    links, bank = classified(scope)
    assert books_paid_without_credit(scope, links, bank, C) == ()


# --- the mini data set, which the package builder writes ---------------------------------------


def test_the_mini_package_has_two_equal_credits_for_one_pending_transfer() -> None:
    ds = mini_dataset()
    scope = scope_of(EXPECTS["transfer_with_two_candidate_credits"].order, ds)
    links, bank = classified(scope)
    found = suggest_orders_for_credits(scope, links, bank, C)
    pending = EXPECTS["transfer_with_two_candidate_credits"].order
    assert [(c.amount_vnd, [s.order_id for s in c.candidates]) for c in found] == [
        (175_000, [pending]),
        (175_000, [pending]),
    ]


def test_the_mini_package_books_paid_orders_without_a_credit() -> None:
    scope = scope_of(EXPECTS["false_payment_success_no_payment"].order)
    links, bank = classified(scope)
    listed = {f.order_id: f.booked_vnd for f in books_paid_without_credit(scope, links, bank, C)}
    assert listed[OrderId(EXPECTS["false_payment_success_no_payment"].order)] == 130_000
    assert listed[OrderId(EXPECTS["false_payment_success_failed_only"].order)] == 90_000


# --- the organisers' package ---------------------------------------------------------------------


def test_data_every_credit_of_the_package_is_tied_so_none_is_untied(data_root: Path) -> None:
    ds = load_dataset(data_root)
    for merchant_id in ds.merchant_ids():
        scope = ds.scope(merchant_id)
        links, bank = classified(scope)
        assert untied_credits(bank) == ()
        assert suggest_orders_for_credits(scope, links, bank, C) == ()


def test_data_a_tied_credit_offered_again_names_its_own_order_first(data_root: Path) -> None:
    """The 25 customer credits of the package are each tied to an order by the transfer matcher.
    Taking the tie away (as if the credit had been untied), the ranker lists that order first."""
    ds = load_dataset(data_root)
    checked = 0
    for merchant_id in ds.merchant_ids():
        scope = ds.scope(merchant_id)
        links, bank = classified(scope)
        for credit in (c for c in bank if c.kind is BankLineKind.CUSTOMER_TRANSFER):
            assert credit.order_id is not None
            freed = tuple(
                replace(c, order_id=None) if c.statement_line_id == credit.statement_line_id else c
                for c in bank
            )
            (found,) = suggest_orders_for_credits(scope, links, freed, C)
            assert found.candidates, credit.statement_line_id
            assert found.candidates[0].order_id == credit.order_id
            assert found.candidates[0].amount_difference_vnd == 0
            checked += 1
    assert checked == EXPECTED["bank"]["customer_credits"]


def test_data_the_books_paid_without_credit_check_finds_exactly_the_orders_the_rules_flag(
    data_root: Path,
) -> None:
    """The check reads the ledger (account 112) and the payout and bank links, not the causes. On
    the package it names 23 orders, and every one is a false payment success or a mis-linked
    payment: the same orders the rules flag, found from the other direction."""
    ds = load_dataset(data_root)
    listed: dict[str, str] = {}
    for merchant_id in ds.merchant_ids():
        scope = ds.scope(merchant_id)
        run = run_merchant(scope, P)
        links = match_scope(scope)
        for found in books_paid_without_credit(scope, links, run.bank_lines, C):
            listed[found.order_id] = run.assessments[found.order_id].primary
    assert len(listed) == EXPECTED["bank"]["books_paid_without_credit"]
    assert sorted(set(listed.values())) == ["FALSE_PAYMENT_SUCCESS", "ORDER_MAPPING_ERROR"]
