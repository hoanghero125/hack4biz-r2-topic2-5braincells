"""F06: customer credits that no order is tied to, the orders suggested for them, the accountant's
decision (confirm, reject, none fits, undo), and the books-paid-without-credit warning.

ENGINE mode runs over the mini data set, whose merchant MCH-C holds two credits of 175,000 VND and
one pending bank transfer of the same amount (README of the mini set: the matcher leaves both
credits untied, because each could belong to the one order). A decision changes no figure: the
orders and overview answers are compared before and after."""

from pathlib import Path
from typing import Any

import pytest
from fastapi import FastAPI

from tests.api.route_support import (
    ACCOUNTANT,
    BANK,
    MINI_A,
    MINI_B,
    MINI_C,
    OWNER,
    assert_not_available,
    client_of,
    db_rows,
)
from tests.api.support import assert_error, signed_in
from tests.core.causes_support import EXPECTS

PENDING = EXPECTS["transfer_with_two_candidate_credits"].order
NO_PAYMENT = EXPECTS["false_payment_success_no_payment"].order
FAILED_ONLY = EXPECTS["false_payment_success_failed_only"].order
BASE = f"/api/merchants/{MINI_C}"


def credits(client: Any) -> Any:
    response = client.get(f"{BASE}/unmatched-credits")
    assert response.status_code == 200, response.text
    return response.json()


def test_the_untied_credits_are_listed_with_the_order_that_fits(mini_app: FastAPI) -> None:
    body = credits(client_of(mini_app, ACCOUNTANT, MINI_C))
    assert [c["amountVnd"] for c in body["data"]] == [175_000, 175_000]
    for credit in body["data"]:
        assert credit["status"] == "OPEN"
        assert [s["orderId"] for s in credit["suggestions"]] == [PENDING]
        suggestion = credit["suggestions"][0]
        assert suggestion["rank"] == 1
        assert suggestion["dueVnd"] == 175_000
        assert suggestion["amountDifferenceVnd"] == 0
        assert credit["decision"] is None
        assert credit["candidateCount"] == 1
    assert body["summary"] == {
        "openCount": 2,
        "openAmountVnd": 350_000,
        "confirmedCount": 0,
        "noMatchCount": 0,
        "bookedWithoutCreditCount": 0,
    }
    assert body["pagination"]["totalItems"] == 2


def test_a_merchant_without_untied_credits_gets_an_empty_list(mini_app: FastAPI) -> None:
    body = (
        client_of(mini_app, OWNER, MINI_A).get(f"/api/merchants/{MINI_A}/unmatched-credits").json()
    )
    assert body["data"] == []
    assert body["summary"]["openCount"] == 0


def test_the_status_filter_narrows_the_list(mini_app: FastAPI) -> None:
    client = client_of(mini_app, ACCOUNTANT, MINI_C)
    first = credits(client)["data"][0]["statementLineId"]
    client.post(
        f"{BASE}/unmatched-credits/{first}/decision",
        json={"decision": "CONFIRM", "orderId": PENDING},
    )
    open_only = client.get(f"{BASE}/unmatched-credits", params={"status": "OPEN"}).json()
    done = client.get(f"{BASE}/unmatched-credits", params={"status": "CONFIRMED"}).json()
    assert [c["statementLineId"] for c in done["data"]] == [first]
    assert len(open_only["data"]) == 1 and open_only["data"][0]["statementLineId"] != first
    assert open_only["summary"]["confirmedCount"] == 1  # the summary counts every credit


def test_confirming_records_who_and_when_and_names_the_order(mini_app: FastAPI) -> None:
    client = client_of(mini_app, ACCOUNTANT, MINI_C)
    line = credits(client)["data"][0]["statementLineId"]
    response = client.post(
        f"{BASE}/unmatched-credits/{line}/decision",
        json={"decision": "CONFIRM", "orderId": PENDING},
    )
    assert response.status_code == 201, response.text
    credit = response.json()
    assert credit["status"] == "CONFIRMED"
    assert credit["confirmedOrderId"] == PENDING
    assert credit["decision"]["decidedById"].startswith("DEMO-ACCOUNTANT")
    assert credit["decision"]["decidedAt"]
    events = client.get(f"{BASE}/audit-events", params={"pageSize": 100}).json()["data"]
    recorded = [e for e in events if e["eventType"] == "CREDIT_MATCH_RECORDED"]
    assert [(e["subjectType"], e["subjectId"]) for e in recorded] == [("BANK_LINE", line)]
    assert recorded[0]["actorId"] == credit["decision"]["decidedById"]


def test_the_confirmed_order_is_taken_off_the_other_credit(mini_app: FastAPI) -> None:
    client = client_of(mini_app, ACCOUNTANT, MINI_C)
    first, second = (c["statementLineId"] for c in credits(client)["data"])
    client.post(
        f"{BASE}/unmatched-credits/{first}/decision",
        json={"decision": "CONFIRM", "orderId": PENDING},
    )
    other = next(c for c in credits(client)["data"] if c["statementLineId"] == second)
    assert other["suggestions"] == []
    assert other["status"] == "OPEN"


def test_the_order_shows_the_credit_it_was_confirmed_against(mini_app: FastAPI) -> None:
    client = client_of(mini_app, ACCOUNTANT, MINI_C)
    before = client.get(f"{BASE}/orders/{PENDING}").json()
    assert before["creditMatch"] is None
    line = credits(client)["data"][0]["statementLineId"]
    client.post(
        f"{BASE}/unmatched-credits/{line}/decision",
        json={"decision": "CONFIRM", "orderId": PENDING},
    )
    match = client.get(f"{BASE}/orders/{PENDING}").json()["creditMatch"]
    assert match["statementLineId"] == line
    assert match["amountVnd"] == 175_000
    assert match["decidedById"].startswith("DEMO-ACCOUNTANT")


def test_rejecting_a_suggestion_hides_it_and_keeps_the_credit_open(mini_app: FastAPI) -> None:
    client = client_of(mini_app, ACCOUNTANT, MINI_C)
    line = credits(client)["data"][0]["statementLineId"]
    response = client.post(
        f"{BASE}/unmatched-credits/{line}/decision",
        json={"decision": "REJECT", "orderId": PENDING},
    )
    assert response.status_code == 201
    credit = response.json()
    assert (credit["status"], credit["suggestions"]) == ("OPEN", [])
    assert credit["rejectedOrderIds"] == [PENDING]
    assert credit["candidateCount"] == 1


def test_none_fits_closes_the_credit(mini_app: FastAPI) -> None:
    client = client_of(mini_app, OWNER, MINI_C)
    line = credits(client)["data"][0]["statementLineId"]
    response = client.post(
        f"{BASE}/unmatched-credits/{line}/decision", json={"decision": "NONE_FITS"}
    )
    assert response.status_code == 201
    assert response.json()["status"] == "NO_MATCH"
    assert credits(client)["summary"]["noMatchCount"] == 1


def test_an_undo_gives_the_credit_back_and_both_events_stay_in_the_trail(mini_app: FastAPI) -> None:
    client = client_of(mini_app, ACCOUNTANT, MINI_C)
    line = credits(client)["data"][0]["statementLineId"]
    client.post(
        f"{BASE}/unmatched-credits/{line}/decision",
        json={"decision": "CONFIRM", "orderId": PENDING},
    )
    undone = client.delete(f"{BASE}/unmatched-credits/{line}/decision")
    assert undone.status_code == 200, undone.text
    assert undone.json()["status"] == "OPEN"
    assert undone.json()["decision"] is None
    assert [s["orderId"] for s in undone.json()["suggestions"]] == [PENDING]
    types = [
        e["eventType"]
        for e in client.get(f"{BASE}/audit-events", params={"pageSize": 100}).json()["data"]
    ]
    assert types.count("CREDIT_MATCH_RECORDED") == 1 and types.count("CREDIT_MATCH_UNDONE") == 1
    assert client.get(f"{BASE}/orders/{PENDING}").json()["creditMatch"] is None


def test_undo_with_nothing_to_undo_is_a_conflict(mini_app: FastAPI) -> None:
    client = client_of(mini_app, ACCOUNTANT, MINI_C)
    line = credits(client)["data"][0]["statementLineId"]
    assert_error(client.delete(f"{BASE}/unmatched-credits/{line}/decision"), 409, "INVALID_STATE")


def test_a_second_confirmation_of_the_same_credit_is_a_conflict(mini_app: FastAPI) -> None:
    client = client_of(mini_app, ACCOUNTANT, MINI_C)
    line = credits(client)["data"][0]["statementLineId"]
    body = {"decision": "CONFIRM", "orderId": PENDING}
    client.post(f"{BASE}/unmatched-credits/{line}/decision", json=body)
    assert_error(
        client.post(f"{BASE}/unmatched-credits/{line}/decision", json=body), 409, "INVALID_STATE"
    )


def test_an_unknown_credit_is_not_found(mini_app: FastAPI) -> None:
    client = client_of(mini_app, ACCOUNTANT, MINI_C)
    assert_error(
        client.post(
            f"{BASE}/unmatched-credits/NO-SUCH/decision",
            json={"decision": "CONFIRM", "orderId": PENDING},
        ),
        404,
        "NOT_FOUND",
    )
    assert_error(client.delete(f"{BASE}/unmatched-credits/NO-SUCH/decision"), 404, "NOT_FOUND")


def test_an_order_that_was_not_suggested_is_refused(mini_app: FastAPI) -> None:
    client = client_of(mini_app, ACCOUNTANT, MINI_C)
    line = credits(client)["data"][0]["statementLineId"]
    assert_error(
        client.post(
            f"{BASE}/unmatched-credits/{line}/decision",
            json={"decision": "CONFIRM", "orderId": NO_PAYMENT},
        ),
        422,
        "VALIDATION_ERROR",
    )


def test_a_decision_needs_the_order_unless_none_fits(mini_app: FastAPI) -> None:
    client = client_of(mini_app, ACCOUNTANT, MINI_C)
    line = credits(client)["data"][0]["statementLineId"]
    assert_error(
        client.post(f"{BASE}/unmatched-credits/{line}/decision", json={"decision": "CONFIRM"}),
        422,
        "VALIDATION_ERROR",
    )
    assert_error(
        client.post(f"{BASE}/unmatched-credits/{line}/decision", json={"decision": "MAYBE"}),
        422,
        "VALIDATION_ERROR",
    )


def test_nobody_but_the_merchants_own_people_reaches_the_routes(mini_app: FastAPI) -> None:
    other = client_of(mini_app, OWNER, MINI_A)
    assert_error(other.get(f"{BASE}/unmatched-credits"), 403, "FORBIDDEN_MERCHANT")
    assert_error(
        other.post(f"{BASE}/unmatched-credits/X/decision", json={"decision": "NONE_FITS"}),
        403,
        "FORBIDDEN_MERCHANT",
    )
    assert_error(other.get(f"{BASE}/books-without-credit"), 403, "FORBIDDEN_MERCHANT")
    bank = client_of(mini_app, BANK)
    assert_error(bank.get(f"{BASE}/unmatched-credits"), 403, "FORBIDDEN_MERCHANT")
    anonymous = signed_in  # noqa: F841 - a signed-out client is the next line
    from tests.api.support import anonymous as signed_out

    assert_error(signed_out(mini_app).get(f"{BASE}/unmatched-credits"), 401, "NOT_SIGNED_IN")


def test_a_decision_changes_no_figure_of_the_run(mini_app: FastAPI) -> None:
    client = client_of(mini_app, ACCOUNTANT, MINI_C)
    paths = [
        f"{BASE}/orders?pageSize=100",
        f"{BASE}/overview",
        f"{BASE}/findings?pageSize=100",
        f"{BASE}/measures",
        f"{BASE}/recommendation",
    ]
    before = [client.get(p).json() for p in paths]
    line = credits(client)["data"][0]["statementLineId"]
    client.post(
        f"{BASE}/unmatched-credits/{line}/decision",
        json={"decision": "CONFIRM", "orderId": PENDING},
    )
    after = [client.get(p).json() for p in paths]
    assert before == after


def test_reading_writes_nothing(mini_app: FastAPI, mini_db: Path) -> None:
    client = client_of(mini_app, ACCOUNTANT, MINI_C)
    credits(client)
    client.get(f"{BASE}/books-without-credit")
    assert db_rows(mini_db) == {}


def test_books_paid_without_a_bank_credit_are_listed_with_the_booked_amount(
    mini_app: FastAPI,
) -> None:
    client = client_of(mini_app, ACCOUNTANT, MINI_B)
    body = client.get(f"/api/merchants/{MINI_B}/books-without-credit").json()
    listed = {row["orderId"]: row for row in body["data"]}
    assert listed[NO_PAYMENT]["bookedVnd"] == 130_000
    assert listed[FAILED_ONLY]["bookedVnd"] == 90_000
    assert listed[NO_PAYMENT]["rootCause"] == "FALSE_PAYMENT_SUCCESS"
    assert listed[NO_PAYMENT]["lastPostedOn"] == "2026-09-09"
    detail = client.get(f"/api/merchants/{MINI_B}/orders/{NO_PAYMENT}").json()
    assert detail["bookedWithoutCredit"]["bookedVnd"] == 130_000


def test_an_order_with_a_bank_credit_carries_no_warning(mini_app: FastAPI) -> None:
    client = client_of(mini_app, ACCOUNTANT, MINI_B)
    base = f"/api/merchants/{MINI_B}"
    warned = {r["orderId"] for r in client.get(f"{base}/books-without-credit").json()["data"]}
    plain = next(
        o["orderId"]
        for o in client.get(f"{base}/orders", params={"pageSize": 100}).json()["data"]
        if o["orderId"] not in warned
    )
    assert client.get(f"{base}/orders/{plain}").json()["bookedWithoutCredit"] is None


def test_the_sample_answers_reads_and_refuses_writes(client) -> None:  # type: ignore[no-untyped-def]
    from tests.api.support import merchant_users

    user = next(u for u in merchant_users(client.app) if u["role"] == "MERCHANT_ACCOUNTANT")
    signed = signed_in(client.app, user["userId"])
    base = f"/api/merchants/{user['merchantId']}"
    body = signed.get(f"{base}/unmatched-credits").json()
    assert body["data"], "the sample holds credits to show"
    line = body["data"][0]["statementLineId"]
    assert_not_available(
        signed.post(f"{base}/unmatched-credits/{line}/decision", json={"decision": "NONE_FITS"})
    )
    assert_not_available(signed.delete(f"{base}/unmatched-credits/{line}/decision"))
    assert signed.get(f"{base}/books-without-credit").status_code == 200


@pytest.mark.parametrize("path", ["unmatched-credits", "books-without-credit"])
def test_data_the_package_has_no_untied_credit(engine_app: FastAPI, path: str) -> None:
    """Every one of the package's 25 customer credits is tied, so no merchant has a list; and the
    23 orders whose books call them paid with no credit are spread over the merchants."""
    from tests.api.route_support import demo_users

    total = 0
    for user in demo_users(engine_app):
        if user["role"] != "MERCHANT_OWNER":
            continue
        client = signed_in(engine_app, user["userId"])
        body = client.get(f"/api/merchants/{user['merchantId']}/{path}").json()
        total += len(body["data"])
    assert total == (0 if path == "unmatched-credits" else 23)
