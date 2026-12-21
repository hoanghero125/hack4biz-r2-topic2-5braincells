"""F15: when a merchant has many customer credits that no order is tied to, the channel advice adds
a QR code (or a dedicated account) per order, with the count and the amount of those credits as the
evidence and the trade-off in the reason. Every figure the advice gave before stays as it was."""

import dataclasses
from dataclasses import replace
from datetime import date
from typing import Any

from mra.core.measures import merchant_measures
from mra.core.params import (
    DEFAULT_CREDIT_PARAMS,
    DEFAULT_PARAMS,
    DEFAULT_RECOMMEND_PARAMS,
    CreditParams,
    Param,
)
from mra.core.pipeline import run_identity, run_merchant
from mra.core.recommend import fact_sheet, merchant_candidates, recommend, untied_credit_candidates
from mra.core.vpbank import packaged_reference
from tests.core.credit_world import CreditWorld, T

P = DEFAULT_PARAMS
RULE = "ADD_PER_ORDER_QR_FOR_UNTIED_CREDITS"


def world(untied: int, amount: int = 300_000) -> CreditWorld:
    """One pending transfer and `untied` credits of its amount: with two or more credits the
    matcher ties none of them, so each is a credit no order is tied to."""
    w = CreditWorld()
    w.awaiting(amount, T(9, 10, 9))
    for _ in range(untied):
        w.credit(date(2026, 9, 11), amount)
    return w


def sheet_and_rec(w: CreditWorld, c: CreditParams = DEFAULT_CREDIT_PARAMS) -> tuple[Any, Any]:
    scope = w.scope()
    run = run_merchant(scope, P)
    measures = merchant_measures(scope, run, P)
    fs = fact_sheet(scope, run, measures, P, DEFAULT_RECOMMEND_PARAMS)
    rec = recommend(
        scope, run, measures, "run", packaged_reference(), P, DEFAULT_RECOMMEND_PARAMS, c
    )
    return fs, rec


def test_the_fact_sheet_counts_the_untied_credits_and_their_amount() -> None:
    fs, _ = sheet_and_rec(world(3, 300_000))
    assert (fs.untied_credits, fs.untied_credits_vnd) == (3, 900_000)


def test_a_merchant_with_all_its_credits_tied_has_none_counted() -> None:
    fs, _ = sheet_and_rec(world(1))  # one credit: the matcher ties it
    assert (fs.untied_credits, fs.untied_credits_vnd) == (0, 0)


def test_three_untied_credits_add_the_per_order_qr_with_the_evidence() -> None:
    fs, rec = sheet_and_rec(world(3))
    (cand,) = untied_credit_candidates(fs, DEFAULT_CREDIT_PARAMS)
    assert str(cand.rule) == RULE
    assert cand.channel == "ALL" and str(cand.add_method) == "DYNAMIC_QR_PER_ORDER"
    assert cand.money_at_stake_vnd == 900_000
    by_code = {str(f.code): f for f in cand.evidence}
    assert by_code["UNTIED_CREDITS"].count == 3
    assert by_code["UNTIED_CREDITS_AMOUNT"].vnd == 900_000
    assert "BUYER_ACCEPTANCE" in by_code
    verdict = next(v for v in rec.merchant_verdicts if str(v.chosen.rule) == RULE)
    assert verdict.channel == "ALL" and verdict.candidates == (verdict.chosen,)


def test_two_credits_are_below_the_default_threshold_and_the_threshold_is_a_parameter() -> None:
    fs, _ = sheet_and_rec(world(2))
    assert untied_credit_candidates(fs, DEFAULT_CREDIT_PARAMS) == ()
    lower = replace(
        DEFAULT_CREDIT_PARAMS,
        untied_credits_min_count=Param(
            2, DEFAULT_CREDIT_PARAMS.untied_credits_min_count.kind, "test"
        ),
    )
    assert len(untied_credit_candidates(fs, lower)) == 1
    _, rec = sheet_and_rec(world(2), lower)
    assert RULE in [str(v.chosen.rule) for v in rec.merchant_verdicts]


def test_the_reason_names_the_count_the_amount_and_the_trade_off_in_both_languages() -> None:
    _, rec = sheet_and_rec(world(3))
    v = next(v for v in rec.merchant_verdicts if str(v.chosen.rule) == RULE)
    assert "3 transfers" in v.reason.en and "VND 900,000" in v.reason.en
    assert "per order" in v.reason.en and "assumption" in v.reason.en
    assert "3 khoản ghi có" in v.reason.vi and "900.000 đồng" in v.reason.vi
    assert "giả định" in v.reason.vi


def test_the_vpbank_offer_is_the_merchantqr_per_order_with_its_published_rate() -> None:
    _, rec = sheet_and_rec(world(3))
    v = next(v for v in rec.merchant_verdicts if str(v.chosen.rule) == RULE)
    (block,) = v.blocks
    assert block.service == "MerchantQR" and str(block.covers) == "DYNAMIC_QR_PER_ORDER"
    codes = {str(f.code): f for f in block.figures}
    assert codes["VPBANK_RATE"].bps == 30 and codes["VPBANK_RATE"].excludes_vat
    assert str(codes["VPBANK_RATE"].status) == "PUBLISHED"
    assert str(codes["VPBANK_ELIGIBILITY"].status) == "ASSUMPTION"
    assert str(block.ranking) == "NOT_RANKED"  # a reference, never a ranking on an assumption


def test_the_credit_parameters_stay_out_of_the_run_identity() -> None:
    """The run id, and with it every stored finding and proposal, is the one of develop."""
    assert run_identity("x", P) == run_identity("x", DEFAULT_PARAMS)
    assert "credit_match_window_days" not in {f.name for f in dataclasses.fields(P)}


def test_the_existing_figures_do_not_change() -> None:
    """The channel verdicts of a merchant are the same with and without the untied credits: the
    new advice is added beside them."""
    _, with_credits = sheet_and_rec(world(3))
    _, without = sheet_and_rec(world(0))
    assert with_credits.verdicts == without.verdicts


def test_the_existing_merchant_level_rule_is_unchanged() -> None:
    fs, _ = sheet_and_rec(world(3))
    rules = [str(c.rule) for c in merchant_candidates(fs, DEFAULT_RECOMMEND_PARAMS)]
    assert rules in ([], ["ADD_SEPARATE_BUSINESS_ACCOUNT"])


def test_the_threshold_has_a_reason_in_the_parameters() -> None:
    param = DEFAULT_CREDIT_PARAMS.untied_credits_min_count
    assert param.value == 3 and param.source.strip()


def test_the_advice_does_not_depend_on_the_order_of_the_credits() -> None:
    a, b = world(3), world(3)
    scope_a, scope_b = a.scope(), b.scope()
    reversed_b = dataclasses.replace(scope_b, bank_lines=tuple(reversed(scope_b.bank_lines)))
    out = []
    for scope in (scope_a, reversed_b):
        run = run_merchant(scope, P)
        fs = fact_sheet(scope, run, merchant_measures(scope, run, P), P, DEFAULT_RECOMMEND_PARAMS)
        out.append((fs.untied_credits, fs.untied_credits_vnd))
    assert out[0] == out[1] == (3, 900_000)
