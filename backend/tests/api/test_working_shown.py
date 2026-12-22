"""The case file shows how an amount due was worked out and, where the money is right and the books
are not, what was taken beside what the books carry. Both are read through the API and checked
against the package's own rows, read here from the CSV files and not from the loader.
"""

import csv
from collections import defaultdict
from pathlib import Path

import pytest
from fastapi import FastAPI

from tests.api.route_support import MINI_ROOT
from tests.api.support import Json
from tests.api.test_evidence_trail import details_of

BOOK_CAUSES = {
    "STALE_FEE_SCHEDULE": ("PAYMENT_FEE", "payment_fee"),
    "FEE_NOT_ACCRUED": ("PAYMENT_FEE", "payment_fee"),
    "COMMISSION_NOT_ACCRUED": ("COMMISSION", "commission"),
    "WITHHOLDING_NOT_ACCRUED": ("WITHHOLDING", "withholding"),
    "PLATFORM_SUBSIDY_MISSING": ("PLATFORM_SUBSIDY", "platform_subsidy"),
}
FEES = ("PAYMENT_FEE", "COMMISSION", "CONTRACT_DEDUCTION")


def read(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def contracts_of(root: Path) -> dict[str, dict[str, str]]:
    rows = read(root / "reference" / "merchant_provider_contracts.csv")
    return {row["contract_id"]: row for row in rows}


def rounded(amount: int, bps: int) -> int:
    whole, rest = divmod(amount * bps, 10_000)
    return whole + (1 if rest >= 5_000 else 0)


def priced(terms: Json) -> int:
    """The fee the shown terms give: each rate on the base, plus the fixed part."""
    shown = sum(rounded(terms["baseVnd"], bps) for bps in terms["ratesBps"])
    return shown + int(terms["fixedVnd"])


def assert_the_lines_add_up(details: dict[str, tuple[str, Json]], root: Path) -> int:
    """Every split equals the amount due; every fee equals its rates on its base, and the rates
    are those of the contract row the order names."""
    contracts = contracts_of(root)
    explained = 0
    for order, (_, body) in details.items():
        lines = body["dueLines"]
        if not lines:
            continue
        assert sum(line["amountVnd"] for line in lines) == body["moneyPosition"]["entitlementVnd"]
        assert all(line["amountVnd"] for line in lines), order
        for line in lines:
            terms = line["terms"]
            if terms is None:
                continue
            assert line["part"] in FEES, order
            assert priced(terms) == -line["amountVnd"], order
            row = contracts[body["contractId"]]
            assert set(map(str, terms["ratesBps"])) <= set(row.values()), order
            explained += 1
    return explained


def assert_the_books_gap_is_the_payouts(
    details: dict[str, tuple[str, Json]], root: Path
) -> dict[str, int]:
    """The payout side is the sum of the payout's own lines of that kind for the order's payments,
    and the difference is the finding's."""
    order_of = {
        row["provider_txn_id"]: row["order_id"]
        for row in read(root / "data" / "payments.csv")
        if row["provider_txn_id"]
    }
    paid: dict[tuple[str, str], int] = defaultdict(int)
    for row in read(root / "data" / "settlement_lines.csv"):
        order = order_of.get(row["provider_txn_id"])
        if order is not None:
            paid[order, row["line_type"]] += abs(int(row["amount_vnd"]))
    contracts = contracts_of(root)
    seen: dict[str, int] = defaultdict(int)
    for order, (_, body) in details.items():
        gap = body["booksGap"]
        if body["rootCause"] not in BOOK_CAUSES:
            assert gap is None, order
            continue
        item, line_type = BOOK_CAUSES[body["rootCause"]]
        primary = next(f for f in body["findings"] if f["isPrimary"])
        assert gap["item"] == item, order
        assert gap["onPayoutVnd"] == paid[order, line_type], order
        assert gap["onPayoutVnd"] - gap["bookedVnd"] == gap["gapVnd"] == primary["bookGapVnd"]
        for side, amount in (("payoutPricedOn", "onPayoutVnd"), ("bookedPricedOn", "bookedVnd")):
            source = gap[side]
            assert (source is not None) == (body["rootCause"] == "STALE_FEE_SCHEDULE"), order
            if source is not None:
                assert priced(source["terms"]) == gap[amount], order
                row = contracts[source["contractId"]]
                assert source["effectiveFrom"] == row["effective_from"], order
                assert set(map(str, source["terms"]["ratesBps"])) <= set(row.values()), order
        seen[body["rootCause"]] += 1
    return seen


@pytest.fixture(scope="module")
def mini_details(mini_app_shared: FastAPI) -> dict[str, tuple[str, Json]]:
    return details_of(mini_app_shared, MINI_ROOT)


def test_mini_the_amount_due_is_shown_as_parts_that_add_up_to_it(
    mini_details: dict[str, tuple[str, Json]],
) -> None:
    assert assert_the_lines_add_up(mini_details, MINI_ROOT) > 0


def test_mini_what_the_books_miss_is_shown_beside_what_the_payout_took(
    mini_details: dict[str, tuple[str, Json]],
) -> None:
    assert set(assert_the_books_gap_is_the_payouts(mini_details, MINI_ROOT)) == set(BOOK_CAUSES)


@pytest.fixture(scope="module")
def org_details(engine_app: FastAPI, data_root: Path) -> dict[str, tuple[str, Json]]:
    return details_of(engine_app, data_root)


@pytest.mark.data
def test_org_every_amount_due_is_shown_as_parts_that_add_up_to_it(
    org_details: dict[str, tuple[str, Json]], data_root: Path
) -> None:
    assert assert_the_lines_add_up(org_details, data_root) > 2_000
    without = {
        body["moneyPosition"]["basis"]
        for _, body in org_details.values()
        if not body["dueLines"] and body["moneyPosition"]["entitlementVnd"]
    }
    # a cash day shown on one order is the day's money, not the order's own
    assert without == {"DRAWER_COUNT"}


@pytest.mark.data
def test_org_the_carriers_fee_of_the_first_situation_is_shown_with_its_arithmetic(
    org_details: dict[str, tuple[str, Json]],
) -> None:
    assert org_details["ORD-00047"][1]["dueLines"] == [
        {"part": "SELLING_PRICE", "amountVnd": 411_000, "terms": None},
        {"part": "BUYER_SHIPPING", "amountVnd": 25_000, "terms": None},
        {
            "part": "PAYMENT_FEE",
            "amountVnd": -17_540,
            "terms": {"baseVnd": 436_000, "ratesBps": [150], "fixedVnd": 11_000},
        },
    ]


@pytest.mark.data
def test_org_what_the_books_miss_is_shown_beside_what_the_payout_took(
    org_details: dict[str, tuple[str, Json]], data_root: Path
) -> None:
    seen = assert_the_books_gap_is_the_payouts(org_details, data_root)
    assert dict(seen) == {
        "STALE_FEE_SCHEDULE": 15,
        "FEE_NOT_ACCRUED": 30,
        "COMMISSION_NOT_ACCRUED": 25,
        "WITHHOLDING_NOT_ACCRUED": 15,
        "PLATFORM_SUBSIDY_MISSING": 18,
    }
    assert org_details["ORD-02095"][1]["booksGap"] == {
        "item": "PAYMENT_FEE",
        "onPayoutVnd": 25_170,
        "bookedVnd": 18_458,
        "gapVnd": 6_712,
        "payoutPricedOn": {
            "contractId": "CTR-0343",
            "effectiveFrom": "2026-10-15",
            "terms": {"baseVnd": 1_678_000, "ratesBps": [150], "fixedVnd": 0},
        },
        "bookedPricedOn": {
            "contractId": "CTR-0342",
            "effectiveFrom": "2026-01-01",
            "terms": {"baseVnd": 1_678_000, "ratesBps": [110], "fixedVnd": 0},
        },
    }


def assert_what_holds_under_either_link(details: dict[str, tuple[str, Json]], root: Path) -> int:
    """Both orders of every pair name one amount: the price each was delivered for."""
    orders = {row["order_id"]: row for row in read(root / "data" / "sales_orders.csv")}
    checked = 0
    for order, (_, body) in details.items():
        amount = body["unpaidEitherWayVnd"]
        if amount is None:
            continue
        (other,) = body["relatedOrderIds"]
        assert details[other][1]["unpaidEitherWayVnd"] == amount, order
        for side in (orders[order], orders[other]):
            assert side["fulfillment_status"] == "delivered", order
            assert int(side["customer_payable_vnd"]) == amount, order
        checked += 1
    return checked


def test_mini_what_holds_for_a_mislinked_payment_whichever_link_is_right(
    mini_details: dict[str, tuple[str, Json]],
) -> None:
    assert assert_what_holds_under_either_link(mini_details, MINI_ROOT) == 2


@pytest.mark.data
def test_us13_one_delivered_sale_is_unpaid_whichever_link_is_right(
    org_details: dict[str, tuple[str, Json]], data_root: Path
) -> None:
    assert assert_what_holds_under_either_link(org_details, data_root) == 16
    for order in ("ORD-01482", "ORD-01483"):
        assert org_details[order][1]["unpaidEitherWayVnd"] == 1_918_000
