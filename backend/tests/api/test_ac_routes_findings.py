"""The findings list answers the action queue of the run, with states and the R-26 order, on an
empty store (AC-34 to AC-41, AC-150, AC-153, AC-181, AC-183).

mini: entries counted from the README (arithmetic in each comment). org: the figures the criteria
name. The proposals a finding is joined to are covered where proposals exist.
"""

from typing import Any

import pytest
from fastapi import FastAPI

from tests.api.route_support import (
    MINI_A,
    MINI_B,
    MINI_C,
    assert_error,
    client_of,
    demo_users,
)
from tests.api.support import Json, all_pages, signed_in

MERCHANT_KINDS = {
    "PERIOD_COST_ADJUSTMENT",
    "BANK_INTEREST",
    "BANK_FEE",
    "OWNER_TOPUP",
    "SHORT_CASH_DAY",
    "UNEXPLAINED",
}
PRIORITY_RANK = {"HIGH": 0, "MEDIUM": 1, "LOW": 2}

# entries per merchant: order findings + cause-pending orders + merchant-level records
#   A: 13 findings (ORD-0017 has two) + 1 cause pending (0012)
#      + 4 lines (1 fee, 2 interest, 1 cost) = 18
#   B: 12 findings (the pair is one) + 0 + 4 lines (1 fee, 2 interest, 1 top-up) = 16
#   C: 9 findings (ORD-0050 has two) + 2 cause pending (0052, 0053) + 7 lines = 18
MINI_ENTRY_COUNTS = {MINI_A: 18, MINI_B: 16, MINI_C: 18}
# merchant-level entries over the three merchants: kind -> (entries, sum of explainedAmountVnd)
MINI_MERCHANT_LEVEL = {
    "PERIOD_COST_ADJUSTMENT": (1, -50_000),
    "BANK_INTEREST": (7, 435_000),  # 3 x (40,000 + 55,000) + 150,000
    "BANK_FEE": (3, -33_000),  # 3 x -11,000
    "OWNER_TOPUP": (1, 5_000_000),
    "UNEXPLAINED": (3, -427_000),  # 175,000 + 175,000 - 777,000
}
MINI_WAITING = {
    MINI_A: {"ORD-0015"},
    MINI_B: {"ORD-0028", "ORD-0029", "ORD-0030", "ORD-0031"},
    MINI_C: {"ORD-0045", "ORD-0054"},
}
MATCHED = {"ORD-0001", "ORD-0002", "ORD-0020", "ORD-0034", "ORD-0044", "ORD-0047", "ORD-0055"}


def entries(app: FastAPI, merchant: str, role: str = "MERCHANT_OWNER", **params: Any) -> list[Json]:
    client = client_of(app, role, merchant)
    return all_pages(client, f"/api/merchants/{merchant}/findings", **params)


def entry_of(listed: list[Json], order: str, code: str | None = None) -> Json:
    found = [
        e for e in listed if e["orderId"] == order and (code is None or e["rootCause"] == code)
    ]
    assert len(found) == 1, f"{order} {code}: {len(found)} entries"
    return found[0]


# --- AC-34: which entries exist -----------------------------------------------------------------


@pytest.mark.parametrize("merchant", [MINI_A, MINI_B, MINI_C])
def test_ac34_mini_one_entry_per_finding_cause_pending_order_and_merchant_record(
    mini_app_shared: FastAPI, merchant: str
) -> None:
    assert len(entries(mini_app_shared, merchant)) == MINI_ENTRY_COUNTS[merchant]


def test_ac34_mini_matched_orders_have_no_entry(mini_app_shared: FastAPI) -> None:
    named = {
        o
        for m in (MINI_A, MINI_B, MINI_C)
        for e in entries(mini_app_shared, m)
        for o in (e["orderId"], *e["relatedOrderIds"])
        if o
    }
    assert named.isdisjoint(MATCHED)


def test_ac34_mini_a_pair_is_one_entry_on_its_deciding_order(mini_app_shared: FastAPI) -> None:
    pair = [e for e in entries(mini_app_shared, MINI_B) if e["rootCause"] == "ORDER_MAPPING_ERROR"]
    assert len(pair) == 1
    entry = pair[0]
    assert entry["orderId"] == "ORD-0036"  # the order that carries the pair's exposure
    assert entry["relatedOrderIds"] == ["ORD-0037"]
    assert entry["exposureVnd"] == 150_000  # 150,000 on ORD-0036 + 0 on ORD-0037
    assert entry["tie"] == "CONFLICTING"
    assert "CONFLICTING_EVIDENCE" in entry["labels"]


def test_ac34_mini_an_entry_of_an_order_finding_carries_the_deciding_orders_figures(
    mini_app_shared: FastAPI,
) -> None:
    listed = entries(mini_app_shared, MINI_A)
    duplicate = entry_of(listed, "ORD-0008", "DUPLICATE_CAPTURE")
    assert duplicate["differenceType"] == "EXCESS"
    assert duplicate["exposureVnd"] == -297_360
    assert duplicate["isPrimary"] is True
    stale = entry_of(listed, "ORD-0009", "STALE_FEE_SCHEDULE")
    assert stale["bookGapVnd"] == 1_600
    assert stale["exposureVnd"] == 0


def test_ac34_mini_a_cause_pending_entry_has_no_tie_and_no_explained_amount(
    mini_app_shared: FastAPI,
) -> None:
    entry = entry_of(entries(mini_app_shared, MINI_A), "ORD-0012")
    assert entry["findingId"] == "ORD-0012"
    assert entry["rootCause"] == "CAUSE_PENDING"
    assert entry["tie"] == "NONE"
    assert entry["explainedAmountVnd"] is None


def test_ac34_mini_a_further_finding_is_sized_once(mini_app_shared: FastAPI) -> None:
    listed = [e for e in entries(mini_app_shared, MINI_A) if e["orderId"] == "ORD-0017"]
    primary = next(e for e in listed if e["isPrimary"])
    further = next(e for e in listed if not e["isPrimary"])
    assert primary["rootCause"] == "DUPLICATE_CAPTURE" and primary["exposureVnd"] == -396_480
    assert further["rootCause"] == "CANCEL_NOT_REFUNDED" and further["exposureVnd"] == 0


# --- AC-37: merchant-level records --------------------------------------------------------------


def test_ac37_mini_merchant_level_records_by_kind(mini_app_shared: FastAPI) -> None:
    found: dict[str, list[Json]] = {}
    for merchant in (MINI_A, MINI_B, MINI_C):
        for e in entries(mini_app_shared, merchant):
            if e["orderId"] is None:
                found.setdefault(e["rootCause"], []).append(e)
    assert {k: (len(v), sum(e["explainedAmountVnd"] for e in v)) for k, v in found.items()} == (
        MINI_MERCHANT_LEVEL
    )
    for kind, rows in found.items():
        for e in rows:
            assert e["findingId"].startswith(f"{kind}:")
            assert e["findingId"].count(":") == 2
            assert (e["differenceType"], e["exposureVnd"], e["tie"], e["state"]) == (
                "BOOKKEEPING",
                0,
                "NONE",
                "OPEN",
            )
            assert e["bookGapVnd"] is None and e["proposalId"] is None
            assert e["relatedOrderIds"] == [] and e["labels"] == []


# --- AC-35, AC-36: waiting ------------------------------------------------------------------------


@pytest.mark.parametrize("merchant", [MINI_A, MINI_B, MINI_C])
def test_ac35_mini_the_watching_entries_are_the_waits_with_no_proposal(
    mini_app_shared: FastAPI, merchant: str
) -> None:
    watching = entries(mini_app_shared, merchant, state="WATCHING")
    assert {e["orderId"] for e in watching} == MINI_WAITING[merchant]
    for e in watching:
        assert e["exposureVnd"] == 0 and e["proposalId"] is None
        assert e["waiting"] is not None and e["state"] == "WATCHING"
    others = [e for e in entries(mini_app_shared, merchant) if e["state"] == "WATCHING"]
    assert len(others) == len(watching)


def test_ac35_org_six_entries_of_one_merchant_are_waiting(engine_app: FastAPI) -> None:
    watching = entries(engine_app, "MCH-018", state="WATCHING")
    assert len(watching) == 6
    assert "ORD-02186" in {e["orderId"] for e in watching}


def test_ac36_mini_the_date_to_look_again_and_the_reason_there_is_none(
    mini_app_shared: FastAPI,
) -> None:
    c = entries(mini_app_shared, MINI_C, state="WATCHING")
    pending_transfer = entry_of(c, "ORD-0054")["waiting"]
    assert pending_transfer["recheckDate"] == "2026-12-05"
    assert pending_transfer["noRecheckReason"] is None
    undelivered = entry_of(c, "ORD-0045")["waiting"]
    assert undelivered["recheckDate"] is None
    assert undelivered["noRecheckReason"] == "AWAITING_DELIVERY"


def test_ac36_org_the_wait_of_the_demonstration_order(engine_app: FastAPI) -> None:
    waiting = entry_of(entries(engine_app, "MCH-018", state="WATCHING"), "ORD-02186")["waiting"]
    assert waiting == {
        "stillDueVnd": 120_990,
        "recheckDate": "2026-12-04",
        "noRecheckReason": None,
    }


# --- AC-38: filters and paging ---------------------------------------------------------------


def test_ac38_the_filters_select_on_the_served_values(mini_app_shared: FastAPI) -> None:
    everything = entries(mini_app_shared, MINI_A)
    for state in ("WATCHING", "AWAITING_DETERMINATION", "OPEN"):
        got = entries(mini_app_shared, MINI_A, state=state)
        assert got and all(e["state"] == state for e in got)
        assert len(got) == sum(e["state"] == state for e in everything)
    delay = entries(mini_app_shared, MINI_A, differenceType="DELAY")
    assert {e["orderId"] for e in delay} == {"ORD-0015"}
    low = entries(mini_app_shared, MINI_A, priority="LOW")
    assert low and all(e["priority"] == "LOW" for e in low)
    assert len(low) == sum(e["priority"] == "LOW" for e in everything)


@pytest.mark.parametrize(
    "query",
    [
        {"state": "NOPE"},
        {"differenceType": "NOPE"},
        {"priority": "NOPE"},
        {"sortBy": "nope"},
        {"page": "0"},
        {"pageSize": "101"},
        {"sortOrder": "SIDEWAYS"},
    ],
)
def test_ac38_a_value_outside_its_range_is_422(
    mini_app_shared: FastAPI, query: dict[str, str]
) -> None:
    client = client_of(mini_app_shared, "MERCHANT_OWNER", MINI_A)
    assert_error(
        client.get(f"/api/merchants/{MINI_A}/findings", params=query), 422, "VALIDATION_ERROR"
    )


def test_ac38_paging_walks_the_same_list(mini_app_shared: FastAPI) -> None:
    client = client_of(mini_app_shared, "MERCHANT_OWNER", MINI_A)
    pages: list[str] = []
    for page in (1, 2, 3):
        body = client.get(
            f"/api/merchants/{MINI_A}/findings", params={"pageSize": 7, "page": page}
        ).json()
        assert body["pagination"]["totalItems"] == 18
        assert body["pagination"]["totalPages"] == 3
        pages.extend(e["findingId"] for e in body["data"])
    assert pages == [e["findingId"] for e in entries(mini_app_shared, MINI_A)]


# --- AC-39: the R-26 order -------------------------------------------------------------------


@pytest.mark.parametrize("merchant", [MINI_A, MINI_B, MINI_C])
def test_ac39_mini_the_default_order_is_by_priority_and_waits_come_last(
    mini_app_shared: FastAPI, merchant: str
) -> None:
    listed = entries(mini_app_shared, merchant)
    ranks = [PRIORITY_RANK[e["priority"]] for e in listed]
    assert ranks == sorted(ranks)
    states = [e["state"] == "WATCHING" for e in listed]
    assert states == sorted(states), "a wait is ranked below every action"
    descending = entries(mini_app_shared, merchant, sortOrder="DESC")
    assert [e["findingId"] for e in descending] == [e["findingId"] for e in reversed(listed)]


def test_ac39_mini_customer_money_comes_first_the_larger_amount_first(
    mini_app_shared: FastAPI,
) -> None:
    primaries = [
        e["orderId"]
        for e in entries(mini_app_shared, MINI_A)
        if e["isPrimary"] and e["orderId"] in ("ORD-0017", "ORD-0008", "ORD-0016")
    ]
    # 396,480 held, 297,360 held, 148,680 held
    assert primaries == ["ORD-0017", "ORD-0008", "ORD-0016"]
    first = entries(mini_app_shared, MINI_A)[:4]
    assert {e["rootCause"] for e in first} <= {"DUPLICATE_CAPTURE", "CANCEL_NOT_REFUNDED"}


def test_ac39_mini_the_exposure_sort_is_still_available(mini_app_shared: FastAPI) -> None:
    got = entries(mini_app_shared, MINI_A, sortBy="exposureVnd", sortOrder="DESC")
    values = [e["exposureVnd"] for e in got]
    assert values == sorted(values, reverse=True)


def test_ac39_org_the_held_customer_money_is_first_the_larger_first(engine_app: FastAPI) -> None:
    first = entries(engine_app, "MCH-011")[:2]
    assert [e["orderId"] for e in first] == ["ORD-00373", "ORD-00700"]  # 922,807 then 797,240 held


# --- AC-150: priorities -------------------------------------------------------------------------


def test_ac150_mini_priority_follows_the_level_of_the_cause(mini_app_shared: FastAPI) -> None:
    assert (
        entry_of(entries(mini_app_shared, MINI_C), "ORD-0046")["priority"] == "HIGH"
    )  # chargeback
    assert entry_of(entries(mini_app_shared, MINI_A), "ORD-0012")["priority"] == "MEDIUM"
    interest = [
        e
        for m in (MINI_A, MINI_B, MINI_C)
        for e in entries(mini_app_shared, m)
        if e["rootCause"] == "BANK_INTEREST"
    ]
    assert len(interest) == 7 and {e["priority"] for e in interest} == {"LOW"}


def test_ac150_org_priorities_of_the_demonstration_findings(engine_app: FastAPI) -> None:
    assert entry_of(entries(engine_app, "MCH-011"), "ORD-00373")["priority"] == "HIGH"
    assert entry_of(entries(engine_app, "MCH-018"), "ORD-00047")["priority"] == "MEDIUM"
    assert entry_of(entries(engine_app, "MCH-031"), "ORD-01482")["priority"] == "MEDIUM"
    assert entry_of(entries(engine_app, "MCH-030"), "ORD-02095")["priority"] == "LOW"
    assert entry_of(entries(engine_app, "MCH-018"), "ORD-02186")["priority"] == "LOW"


def test_ac181_every_waiting_entry_is_low_on_both_data_sets(
    mini_app_shared: FastAPI, engine_app: FastAPI
) -> None:
    for app, merchants in ((mini_app_shared, (MINI_A, MINI_B, MINI_C)), (engine_app, ("MCH-018",))):
        for merchant in merchants:
            for e in entries(app, merchant, state="WATCHING"):
                assert e["priority"] == "LOW"


# --- AC-41, AC-183: a pair awaits an answer; one order decides ---------------------------------


def test_ac41_mini_the_pair_awaits_a_determination_and_nothing_is_stored_for_it(
    mini_app_shared: FastAPI,
) -> None:
    entry = entry_of(entries(mini_app_shared, MINI_B), "ORD-0036")
    assert entry["state"] == "AWAITING_DETERMINATION"
    assert entry["proposalId"] is None
    assert entry["needsPerson"] is True


def test_ac41_org_the_mislinked_pairs_all_await_an_answer(engine_app: FastAPI) -> None:
    owners = {u["merchantId"] for u in demo_users(engine_app) if u["role"] == "MERCHANT_OWNER"}
    pairs = [
        e
        for m in sorted(owners)
        for e in entries(engine_app, m)
        if e["rootCause"] == "ORDER_MAPPING_ERROR" and e["relatedOrderIds"]
    ]
    assert len(pairs) == 8  # 8 findings on 16 orders
    assert all(e["state"] == "AWAITING_DETERMINATION" and e["proposalId"] is None for e in pairs)
    assert "ORD-01482" in {e["orderId"] for e in pairs}


def test_ac183_org_a_pair_is_decided_on_the_order_that_carries_its_exposure(
    engine_app: FastAPI,
) -> None:
    owners = sorted(
        u["merchantId"] for u in demo_users(engine_app) if u["role"] == "MERCHANT_OWNER"
    )
    checked = 0
    for merchant in owners:
        client = client_of(engine_app, "MERCHANT_OWNER", merchant)
        for e in entries(engine_app, merchant):
            if e["rootCause"] == "ORDER_MAPPING_ERROR" and e["relatedOrderIds"]:
                checked += 1
                own = client.get(f"/api/merchants/{merchant}/orders/{e['orderId']}").json()
                other = client.get(
                    f"/api/merchants/{merchant}/orders/{e['relatedOrderIds'][0]}"
                ).json()
                assert own["exposureVnd"] == e["exposureVnd"] > 0
                assert other["exposureVnd"] == 0
    assert checked == 8


# --- AC-153: findings the action does not cover -------------------------------------------------


def test_ac153_mini_a_second_finding_is_named_and_sends_the_order_to_a_person(
    mini_app_shared: FastAPI,
) -> None:
    c = entries(mini_app_shared, MINI_C)
    fee = entry_of(c, "ORD-0050", "FEE_OVERCHARGE")
    subsidy = entry_of(c, "ORD-0050", "PLATFORM_SUBSIDY_MISSING")
    assert fee["uncovered"] == [
        {"findingId": subsidy["findingId"], "code": "PLATFORM_SUBSIDY_MISSING"}
    ]
    assert fee["needsPerson"] is True
    assert subsidy["state"] == "OPEN" and subsidy["isPrimary"] is False
    a = entries(mini_app_shared, MINI_A)
    dup = entry_of(a, "ORD-0017", "DUPLICATE_CAPTURE")
    cancel = entry_of(a, "ORD-0017", "CANCEL_NOT_REFUNDED")
    assert dup["uncovered"] == [{"findingId": cancel["findingId"], "code": "CANCEL_NOT_REFUNDED"}]
    assert dup["needsPerson"] is True
    assert cancel["state"] == "OPEN"


def test_ac153_mini_an_entry_with_nothing_uncovered_and_no_person_needed(
    mini_app_shared: FastAPI,
) -> None:
    claim = entry_of(entries(mini_app_shared, MINI_C), "ORD-0043")
    assert claim["uncovered"] == []
    assert claim["needsPerson"] is False


# --- AC-40: states with no proposal stored -----------------------------------------------------


def test_ac40_mini_with_nothing_stored_no_entry_is_proposed_or_closed(
    mini_app_shared: FastAPI,
) -> None:
    for merchant in (MINI_A, MINI_B, MINI_C):
        for e in entries(mini_app_shared, merchant):
            assert e["state"] in ("WATCHING", "AWAITING_DETERMINATION", "OPEN")
            assert e["proposalId"] is None


def test_ac40_mini_a_plan_sent_to_a_person_awaits_the_answer_before_any_proposal(
    mini_app_shared: FastAPI,
) -> None:
    a, c = entries(mini_app_shared, MINI_A), entries(mini_app_shared, MINI_C)
    # a cause-pending order, a refund to a customer, a second finding the action does not cover
    awaiting = [
        (a, "ORD-0012", "CAUSE_PENDING"),
        (a, "ORD-0017", "DUPLICATE_CAPTURE"),
        (c, "ORD-0050", "FEE_OVERCHARGE"),
        (c, "ORD-0052", "CAUSE_PENDING"),
        (c, "ORD-0053", "CAUSE_PENDING"),
    ]
    for listed, order, code in awaiting:
        assert entry_of(listed, order, code)["state"] == "AWAITING_DETERMINATION", order
    assert entry_of(c, "ORD-0043")["state"] == "OPEN"
    assert entry_of(a, "ORD-0009")["state"] == "OPEN"


# --- reading is the same for the accountant and the second approver; isolation ------------------


def test_ac34_every_user_of_the_merchant_reads_the_same_queue(mini_app_shared: FastAPI) -> None:
    owner = entries(mini_app_shared, MINI_B)
    accountant = entries(mini_app_shared, MINI_B, role="MERCHANT_ACCOUNTANT")
    assert owner == accountant
    household = entries(mini_app_shared, MINI_A, role="SECOND_APPROVER")
    assert household == entries(mini_app_shared, MINI_A)


def test_ac101_the_findings_of_one_merchant_hold_no_order_of_another(
    mini_app_shared: FastAPI,
) -> None:
    b_orders = {f"ORD-{i:04d}" for i in range(27, 43)}
    for e in entries(mini_app_shared, MINI_A):
        assert e["orderId"] not in b_orders
        assert not set(e["relatedOrderIds"]) & b_orders
    other = signed_in(mini_app_shared, "DEMO-OWNER-MCH-B")
    assert_error(other.get(f"/api/merchants/{MINI_A}/findings"), 403, "FORBIDDEN_MERCHANT")
