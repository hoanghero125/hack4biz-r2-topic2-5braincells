"""The evidence trail of an order shows the source values: when each record happened, its amount,
the partner's own reference and its state, equal to the package's row for every record of every
order; and the credit that is missing, when the missing credit is the finding.

The expected values are read from the CSV files here, not from the loader. Nothing personal is read.
"""

import csv
from datetime import datetime
from pathlib import Path

import pytest
from fastapi import FastAPI

from tests.api.route_support import MINI_ROOT, assess_run
from tests.api.support import Json, signed_in

SERVED = {"kind", "recordId", "occurredAt", "amountVnd", "partnerRef", "status"}
AWAITED_CAUSES = {"COD_NOT_REMITTED", "SETTLEMENT_LATE", "PROVIDER_HOLD"}
NO_FINDING = {None, "NONE", "CAUSE_PENDING"}  # nothing to prove, or a cause a person still names


def rows(root: Path, name: str) -> list[dict[str, str]]:
    with (root / "data" / name).open(encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def contracts(root: Path) -> list[dict[str, str]]:
    path = root / "reference" / "merchant_provider_contracts.csv"
    with path.open(encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


Source = tuple[str | None, int | None, str | None]  # when, amount, the partner's reference


def source_of(root: Path) -> dict[tuple[str, str, str], Source]:
    """(merchant, kind, record id) -> what the package's own row says."""
    found: dict[tuple[str, str, str], Source] = {}
    for r in rows(root, "sales_orders.csv"):
        found[r["merchant_id"], "ORDER", r["order_id"]] = (
            r["order_time"],
            int(r["customer_payable_vnd"]),
            r["channel_order_ref"].strip(),
        )
    for r in rows(root, "payments.csv"):
        found[r["merchant_id"], "PAYMENT", r["payment_id"]] = (
            r["completed_at"] or r["initiated_at"],
            int(r["amount_vnd"]),
            r["provider_txn_id"] or None,
        )
    settled = {r["settlement_id"]: r for r in rows(root, "settlements.csv")}
    for r in rows(root, "settlement_lines.csv"):
        payout = settled[r["settlement_id"]]
        found[r["merchant_id"], "PAYOUT_LINE", r["line_id"]] = (
            payout["settlement_date"],
            int(r["amount_vnd"]),
            r["provider_txn_id"] or payout["bank_reference"],
        )
    for r in rows(root, "bank_statement.csv"):
        found[r["merchant_id"], "BANK_LINE", r["statement_line_id"]] = (
            r["booking_date"],
            int(r["amount_vnd"]),
            r["bank_ref"],
        )
    for r in rows(root, "cod_shipments.csv"):
        found[r["merchant_id"], "SHIPMENT", r["shipment_id"]] = (
            r["delivered_at"] or None,
            int(r["cod_amount_vnd"]),
            r["tracking_no"],
        )
    for r in rows(root, "refunds.csv"):
        found[r["merchant_id"], "REFUND", r["refund_id"]] = (
            r["completed_at"] or r["requested_at"],
            int(r["amount_vnd"]),
            r["provider_refund_id"],
        )
    for r in rows(root, "ar_subledger.csv"):
        book = next(
            (
                int(r[column])
                for column in ("open_ar_vnd", "liability_3387_vnd", "revenue_511_vnd")
                if int(r[column])
            ),
            0,
        )
        found[r["merchant_id"], "BOOK_ROW", r["order_id"]] = (r["updated_at"], book, None)
    for r in rows(root, "cash_drawer_daily.csv"):
        found[r["merchant_id"], "CASH_DAY", r["business_date"]] = (
            r["business_date"],
            int(r["variance_vnd"]),
            None,
        )
    for r in contracts(root):
        found[r["merchant_id"], "CONTRACT_ROW", r["contract_id"]] = (
            r["effective_from"],
            None,
            None,
        )
    return found


def same_moment(served: str | None, source: str | None) -> bool:
    """A source time is the same instant; a source date is that day at 00:00 in package time."""
    if served is None or source is None:
        return served is source
    if len(source) == 10:
        source = f"{source}T00:00:00+07:00"
    return datetime.fromisoformat(served) == datetime.fromisoformat(source)


def details_of(app: FastAPI, root: Path) -> dict[str, tuple[str, Json]]:
    """Every order's detail: order -> (merchant, body)."""
    merchant_of = {r["order_id"]: r["merchant_id"] for r in rows(root, "sales_orders.csv")}
    clients = {m: signed_in(app, f"DEMO-OWNER-{m}") for m in sorted(set(merchant_of.values()))}
    found: dict[str, tuple[str, Json]] = {}
    for order, merchant in merchant_of.items():
        response = clients[merchant].get(f"/api/merchants/{merchant}/orders/{order}")
        assert response.status_code == 200, order
        found[order] = (merchant, response.json())
    return found


def assert_every_record_equals_its_source(details: dict[str, tuple[str, Json]], root: Path) -> int:
    source = source_of(root)
    checked = 0
    for order, (merchant, body) in details.items():
        for record in body["evidence"]:
            place = f"{order} {record['kind']} {record['recordId']}"
            assert set(record) == SERVED, place
            when, amount, ref = source[merchant, record["kind"], record["recordId"]]
            assert same_moment(record["occurredAt"], when), place
            assert record["amountVnd"] == amount, place
            assert record["partnerRef"] == ref, place
            assert record["status"] is not None, f"{place}: a state the product has no word for"
            checked += 1
    return checked


def assert_the_shipment_of_every_cod_order_is_listed(
    details: dict[str, tuple[str, Json]], root: Path
) -> int:
    shipments = [r for r in rows(root, "cod_shipments.csv") if int(r["cod_amount_vnd"]) > 0]
    for r in shipments:
        _, body = details[r["order_id"]]
        listed = [e["recordId"] for e in body["evidence"] if e["kind"] == "SHIPMENT"]
        assert listed == [r["shipment_id"]], r["order_id"]
    return len(shipments)


def assert_the_books_and_the_contract_of_every_finding_are_listed(
    details: dict[str, tuple[str, Json]], root: Path
) -> int:
    """An order with a finding lists its own book row and the contract row its amount due was
    priced on, each once and in force."""
    booked = {r["order_id"] for r in rows(root, "ar_subledger.csv")}
    checked = 0
    for order, (_, body) in details.items():
        listed = [(e["kind"], e["recordId"]) for e in body["evidence"]]
        assert len(listed) == len(set(listed)), order
        if body["rootCause"] in NO_FINDING:
            continue
        assert (("BOOK_ROW", order) in listed) == (order in booked), order
        if body["contractId"] is not None:
            states = {e["recordId"]: e["status"] for e in body["evidence"]}
            assert states[body["contractId"]] == "IN_FORCE", order
        checked += 1
    return checked


def assert_an_order_without_a_finding_lists_its_own_records(
    details: dict[str, tuple[str, Json]], root: Path
) -> int:
    """A matched order shows what proves it: the order, its book row, the contract row it is priced
    on, and for every payout line the bank credit of that payout."""
    booked = {r["order_id"] for r in rows(root, "ar_subledger.csv")}
    payout_of = {r["line_id"]: r["settlement_id"] for r in rows(root, "settlement_lines.csv")}
    reference = {r["settlement_id"]: r["bank_reference"] for r in rows(root, "settlements.csv")}
    credit = {
        r["end_to_end_id"]: r["statement_line_id"]
        for r in rows(root, "bank_statement.csv")
        if r["end_to_end_id"]
    }
    checked = 0
    for order, (_, body) in details.items():
        if body["rootCause"] not in NO_FINDING:
            continue
        listed = [(e["kind"], e["recordId"]) for e in body["evidence"]]
        assert ("ORDER", order) in listed, order
        assert (("BOOK_ROW", order) in listed) == (order in booked), order
        if body["contractId"] is not None:
            assert ("CONTRACT_ROW", body["contractId"]) in listed, order
        for kind, record_id in listed:
            if kind == "PAYOUT_LINE" and reference[payout_of[record_id]] in credit:
                assert ("BANK_LINE", credit[reference[payout_of[record_id]]]) in listed, order
        checked += 1
    return checked


# --- mini ---------------------------------------------------------------------------------------


@pytest.fixture(scope="module")
def mini_details(mini_app_shared: FastAPI) -> dict[str, tuple[str, Json]]:
    return details_of(mini_app_shared, MINI_ROOT)


def test_mini_every_record_equals_its_source_row(
    mini_details: dict[str, tuple[str, Json]],
) -> None:
    assert assert_every_record_equals_its_source(mini_details, MINI_ROOT) > 90


def test_mini_the_shipment_of_every_cod_order_is_listed(
    mini_details: dict[str, tuple[str, Json]],
) -> None:
    assert assert_the_shipment_of_every_cod_order_is_listed(mini_details, MINI_ROOT) > 0


def test_mini_the_books_and_the_contract_of_every_finding_are_listed(
    mini_details: dict[str, tuple[str, Json]],
) -> None:
    assert assert_the_books_and_the_contract_of_every_finding_are_listed(mini_details, MINI_ROOT)


def test_mini_an_order_without_a_finding_lists_its_own_records(
    mini_details: dict[str, tuple[str, Json]],
) -> None:
    assert assert_an_order_without_a_finding_lists_its_own_records(mini_details, MINI_ROOT)


def test_mini_the_missing_credit_is_named_only_where_it_is_the_finding(
    mini_details: dict[str, tuple[str, Json]],
) -> None:
    missing = {
        order: body["missingCredit"]
        for order, (_, body) in mini_details.items()
        if body["missingCredit"] is not None
    }
    # the exposures of the mini README's table
    assert {order: m["expectedVnd"] for order, m in missing.items()} == {
        "ORD-0014": 178_020,
        "ORD-0032": 99_120,
        "ORD-0033": 356_832,
        "ORD-0043": 383_000,
    }
    # a hold has no forecast: its figure is a projection and says so
    assert "PROJECTION" in missing["ORD-0014"]["labels"]


def test_mini_the_missing_credit_was_due_on_the_contract_date_not_at_the_end_of_the_grace_days(
    mini_details: dict[str, tuple[str, Json]],
) -> None:
    # a cash order a carrier never remitted, and two late payouts
    for order in ("ORD-0043", "ORD-0032", "ORD-0033"):
        body = mini_details[order][1]
        assert body["expectedPayoutDate"] < body["graceEnds"], order
        assert body["missingCredit"]["dueDate"] == body["expectedPayoutDate"], order


def bank_lines_of(body: Json) -> list[str]:
    return [e["recordId"] for e in body["evidence"] if e["kind"] == "BANK_LINE"]


def test_mini_a_duplicate_capture_lists_the_bank_credit_of_its_payout(
    mini_details: dict[str, tuple[str, Json]],
) -> None:
    reference = {
        r["settlement_id"]: r["bank_reference"] for r in rows(MINI_ROOT, "settlements.csv")
    }
    payout_of = {r["line_id"]: r["settlement_id"] for r in rows(MINI_ROOT, "settlement_lines.csv")}
    credit = {
        r["end_to_end_id"]: r["statement_line_id"]
        for r in rows(MINI_ROOT, "bank_statement.csv")
        if r["end_to_end_id"]
    }
    body = mini_details["ORD-0008"][1]
    assert body["rootCause"] == "DUPLICATE_CAPTURE"
    listed = [e["recordId"] for e in body["evidence"] if e["kind"] == "PAYOUT_LINE"]
    assert listed
    assert bank_lines_of(body) == sorted({credit[reference[payout_of[x]]] for x in listed})
    kinds = [e["kind"] for e in body["evidence"]]
    assert kinds.index("PAYOUT_LINE") < kinds.index("BANK_LINE")


def test_mini_an_order_awaiting_its_credit_lists_no_bank_line(
    mini_details: dict[str, tuple[str, Json]],
) -> None:
    for order in ("ORD-0032", "ORD-0033", "ORD-0043"):
        assert mini_details[order][1]["missingCredit"] is not None, order
        assert bank_lines_of(mini_details[order][1]) == [], order


# --- the package --------------------------------------------------------------------------------


@pytest.fixture(scope="module")
def org_details(engine_app: FastAPI, data_root: Path) -> dict[str, tuple[str, Json]]:
    return details_of(engine_app, data_root)


@pytest.mark.data
def test_org_every_record_of_every_order_equals_its_source_row(
    org_details: dict[str, tuple[str, Json]], data_root: Path
) -> None:
    assert len(org_details) == 2_400
    assert assert_every_record_equals_its_source(org_details, data_root) > 800
    assert assert_the_shipment_of_every_cod_order_is_listed(org_details, data_root) > 100


@pytest.mark.data
def test_org_a_missing_credit_is_the_exposure_of_the_overdue_order(
    org_details: dict[str, tuple[str, Json]], data_root: Path
) -> None:
    assessed = assess_run(data_root)[1]
    for order, (_, body) in org_details.items():
        missing = body["missingCredit"]
        if body["rootCause"] not in AWAITED_CAUSES:
            continue
        assert missing["expectedVnd"] == int(assessed[order]["exposure_vnd"]), order
        assert missing["dueDate"] < "2026-12-02", order
        if body["rootCause"] != "PROVIDER_HOLD":  # a hold has no forecast date
            assert missing["dueDate"] == body["expectedPayoutDate"], order
    cod = org_details["ORD-00047"][1]
    assert (cod["expectedPayoutDate"], cod["graceEnds"]) == ("2026-09-14", "2026-09-15")
    assert cod["missingCredit"] == {
        "expectedVnd": 418_460,
        "dueDate": "2026-09-14",
        "labels": cod["labels"],
    }


@pytest.mark.data
def test_org_the_books_and_the_contract_of_every_finding_are_listed(
    org_details: dict[str, tuple[str, Json]], data_root: Path
) -> None:
    count = assert_the_books_and_the_contract_of_every_finding_are_listed(org_details, data_root)
    assert count == 367 + 220  # the exceptions and the orders still inside their window


@pytest.mark.data
def test_us10_the_evidence_of_a_claim_is_the_payment_the_waybill_the_books_and_the_contract(
    org_details: dict[str, tuple[str, Json]],
) -> None:
    body = org_details["ORD-00047"][1]
    seen = {(e["kind"], e["recordId"]): (e["status"], e["amountVnd"]) for e in body["evidence"]}
    assert seen["PAYMENT", "PAY-000045"] == ("COLLECTED_BY_CARRIER", 436_000)
    assert seen["SHIPMENT", "SHP-000003"] == ("COD_NOT_REMITTED", 436_000)
    assert seen["BOOK_ROW", "ORD-00047"] == ("OPEN_RECEIVABLE", 418_460)
    assert seen["CONTRACT_ROW", "CTR-0211"] == ("IN_FORCE", None)
    assert not {kind for kind, _ in seen} & {"PAYOUT_LINE", "BANK_LINE"}
    # read as the money goes: the sale, the payment, the waybill, the books, the contract
    kinds = [kind for kind, _ in seen]
    assert kinds == ["ORDER", "PAYMENT", "SHIPMENT", "BOOK_ROW", "CONTRACT_ROW"]
    # books on an old fee: the row the provider charged by stands beside the row the books used
    last = [(e["recordId"], e["status"]) for e in org_details["ORD-02095"][1]["evidence"]][-2:]
    assert last == [("CTR-0342", "ENDED"), ("CTR-0343", "IN_FORCE")]
