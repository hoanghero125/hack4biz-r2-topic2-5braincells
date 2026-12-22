"""The orders routes answer the rule engine's assessment of every order (AC-22 to AC-33).

mini: the table of the mini data set's README, order by order, written out here (primary cause,
difference type, exposure in VND; the arithmetic is in that README). org: the figures of the
organisers' package named by the criteria, and the rows `mra assess --out` writes for it. Only ids,
codes and counts are asserted; nothing personal is read or printed.
"""

import shutil
from pathlib import Path
from typing import Any

import pytest
from fastapi import FastAPI

from tests.api.route_support import (
    MINI_A,
    MINI_B,
    MINI_C,
    MINI_ROOT,
    assert_error,
    assess_run,
    build_app,
    client_of,
    demo_users,
)
from tests.api.support import Json, all_pages, signed_in

# order -> (primary cause, difference type, exposure VND), from the mini README's table
N = ("NONE", "NONE", 0)
MINI_TABLE: dict[str, tuple[str, str, int]] = {
    **{
        f"ORD-{i:04d}": N
        for i in (1, 2, 3, 4, 5, 6, 7, 20, 21, 22, 23, 25, 26, 27, 34, 35, 44, 47, 55)
    },
    "ORD-0008": ("DUPLICATE_CAPTURE", "EXCESS", -297_360),  # 297,360 owed - 594,720 received
    "ORD-0009": ("STALE_FEE_SCHEDULE", "BOOKKEEPING", 0),
    "ORD-0010": ("FEE_NOT_ACCRUED", "BOOKKEEPING", 0),
    "ORD-0011": ("REFUND_NOT_SYNCED", "BOOKKEEPING", 0),
    "ORD-0012": ("CAUSE_PENDING", "BOOKKEEPING", 0),
    "ORD-0013": ("PARTIAL_PAYMENT", "LOSS", 60_000),  # 200,000 - 140,000
    "ORD-0014": ("PROVIDER_HOLD", "LOSS", 178_020),
    "ORD-0015": ("IN_TRANSIT", "DELAY", 0),
    "ORD-0016": ("CANCEL_NOT_REFUNDED", "EXCESS", -148_680),
    "ORD-0017": ("DUPLICATE_CAPTURE", "EXCESS", -396_480),  # 2 x 198,240, sized once
    "ORD-0018": ("WITHHOLDING_NOT_ACCRUED", "BOOKKEEPING", 0),
    "ORD-0019": ("PAYOUT_NETTING", "LOSS", 15_000),
    "ORD-0024": ("CASH_DRAWER_SHORT", "LOSS", 30_000),  # 320,000 expected - 290,000 counted
    **{f"ORD-{i:04d}": ("IN_TRANSIT", "DELAY", 0) for i in (28, 29, 30, 31, 45, 54)},
    "ORD-0032": ("SETTLEMENT_LATE", "LOSS", 99_120),
    "ORD-0033": ("SETTLEMENT_LATE", "LOSS", 356_832),
    "ORD-0036": ("ORDER_MAPPING_ERROR", "LOSS", 150_000),
    "ORD-0037": ("ORDER_MAPPING_ERROR", "BOOKKEEPING", 0),
    "ORD-0038": ("FEE_OVERCHARGE", "LOSS", 5_000),  # fee line 9,400 - contract fee 4,400
    "ORD-0039": ("SHIPPING_OMITTED", "LOSS", 30_000),
    "ORD-0040": ("COMMISSION_NOT_ACCRUED", "BOOKKEEPING", 0),
    "ORD-0041": ("FALSE_PAYMENT_SUCCESS", "LOSS", 130_000),
    "ORD-0042": ("FALSE_PAYMENT_SUCCESS", "LOSS", 90_000),
    "ORD-0043": ("COD_NOT_REMITTED", "LOSS", 383_000),
    "ORD-0046": ("CHARGEBACK", "LOSS", 350_000),  # 250,000 + 100,000 debit, net 245,600 received
    "ORD-0048": ("FEE_OVERCHARGE", "LOSS", 980),
    "ORD-0049": ("PLATFORM_SUBSIDY_MISSING", "BOOKKEEPING", 0),
    "ORD-0050": ("FEE_OVERCHARGE", "LOSS", 3_000),
    "ORD-0051": ("TRANSFER_UNMATCHED", "BOOKKEEPING", 0),
    "ORD-0052": ("CAUSE_PENDING", "LOSS", 150_000),
    "ORD-0053": ("CAUSE_PENDING", "LOSS", 175_000),
}
MINI_MERCHANT = {
    **{f"ORD-{i:04d}": MINI_A for i in range(1, 27)},
    **{f"ORD-{i:04d}": MINI_B for i in range(27, 43)},
    **{f"ORD-{i:04d}": MINI_C for i in range(43, 56)},
}
# matched, or money still inside its window: not an exception
NOT_EXCEPTIONS = {o for o, (p, _, _) in MINI_TABLE.items() if p in ("NONE", "IN_TRANSIT")}

ORG_ORDER_FIGURES = [
    # order, entitlement, basis, received, exposure, cause, difference, a label it carries
    ("ORD-00047", 418_460, "CONTRACTUAL_NET", 0, 418_460, "COD_NOT_REMITTED", "LOSS", None),
    (
        "ORD-00373",
        922_807,
        "CONTRACTUAL_NET",
        1_845_614,
        -922_807,
        "DUPLICATE_CAPTURE",
        "EXCESS",
        None,
    ),
    ("ORD-02186", 120_990, "CONTRACTUAL_NET", 0, 0, "IN_TRANSIT", "DELAY", None),
    (
        "ORD-02095",
        1_652_830,
        "CONTRACTUAL_NET",
        1_652_830,
        0,
        "STALE_FEE_SCHEDULE",
        "BOOKKEEPING",
        None,
    ),
    (
        "ORD-01482",
        1_918_000,
        "CUSTOMER_PAYABLE",
        0,
        1_918_000,
        "ORDER_MAPPING_ERROR",
        "LOSS",
        "CONFLICTING_EVIDENCE",
    ),
]
EVIDENCE_KINDS = {
    "ORDER",
    "PAYMENT",
    "PAYOUT_LINE",
    "BANK_LINE",
    "SHIPMENT",
    "CONTRACT_ROW",
    "BOOK_ROW",
    "REFUND",
    "CASH_DAY",
}


def owners_of(app: FastAPI) -> dict[str, str]:
    return {u["merchantId"]: u["userId"] for u in demo_users(app) if u["role"] == "MERCHANT_OWNER"}


def list_orders(app: FastAPI, merchant: str, **params: Any) -> list[Json]:
    client = signed_in(app, owners_of(app)[merchant])
    return all_pages(client, f"/api/merchants/{merchant}/orders", **params)


def detail(app: FastAPI, merchant: str, order: str) -> Json:
    client = signed_in(app, owners_of(app)[merchant])
    response = client.get(f"/api/merchants/{merchant}/orders/{order}")
    assert response.status_code == 200, f"{order} answered {response.status_code}"
    body: Json = response.json()
    return body


def all_mini(app: FastAPI) -> dict[str, Json]:
    return {o["orderId"]: o for m in (MINI_A, MINI_B, MINI_C) for o in list_orders(app, m)}


# --- AC-22: the assessment of every order -----------------------------------------------------


def test_ac22_the_mini_table_is_the_whole_data_set() -> None:
    assert set(MINI_TABLE) == set(MINI_MERCHANT)
    assert len(MINI_TABLE) == 55


def test_ac22_every_mini_order_answers_the_readmes_assessment(mini_app_shared: FastAPI) -> None:
    listed = all_mini(mini_app_shared)
    assert set(listed) == set(MINI_TABLE)
    wrong = {
        o: (row["rootCause"], row["differenceType"], row["exposureVnd"])
        for o, row in listed.items()
        if (row["rootCause"], row["differenceType"], row["exposureVnd"]) != MINI_TABLE[o]
    }
    assert wrong == {}


def test_ac22_is_exception_is_false_for_matched_and_waiting_orders_only(
    mini_app_shared: FastAPI,
) -> None:
    listed = all_mini(mini_app_shared)
    assert {o for o, r in listed.items() if r["isException"] is False} == NOT_EXCEPTIONS
    assert {o for o, r in listed.items() if r["isException"] is True} == set(
        MINI_TABLE
    ) - NOT_EXCEPTIONS


def test_ac22_mini_rows_equal_what_mra_assess_writes(mini_app_shared: FastAPI) -> None:
    _, rows = assess_run(MINI_ROOT)
    for order, row in all_mini(mini_app_shared).items():
        written = rows[order]
        assert row["rootCause"] == written["primary_code"], order
        assert row["differenceType"] == written["difference_type"], order
        assert row["exposureVnd"] == int(written["exposure_vnd"]), order
        assert set(row["labels"]) >= {x for x in written["labels"].split(";") if x}, order


def test_ac22_org_every_listed_order_equals_the_assess_rows_and_the_totals(
    engine_app: FastAPI, data_root: Path
) -> None:
    _, rows = assess_run(data_root)
    counts: dict[str, int] = {}
    exceptions = 0
    seen = 0
    for merchant in owners_of(engine_app):
        for row in list_orders(engine_app, merchant):
            written = rows[row["orderId"]]
            seen += 1
            assert row["rootCause"] == written["primary_code"]
            assert row["differenceType"] == written["difference_type"]
            assert row["exposureVnd"] == int(written["exposure_vnd"])
            counts[row["differenceType"]] = counts.get(row["differenceType"], 0) + 1
            exceptions += row["isException"] is True
    assert seen == 2400
    assert counts == {"DELAY": 220, "LOSS": 181, "EXCESS": 30, "BOOKKEEPING": 156, "NONE": 1813}
    assert exceptions == 367


# --- AC-24: filters -----------------------------------------------------------------------------


def test_ac24_org_the_filters_of_one_merchant(engine_app: FastAPI) -> None:
    assert len(list_orders(engine_app, "MCH-018")) == 59
    assert len(list_orders(engine_app, "MCH-018", isException="true")) == 8
    assert len(list_orders(engine_app, "MCH-018", differenceType="DELAY")) == 6
    assert len(list_orders(engine_app, "MCH-018", differenceType="NONE")) == 45


def test_ac24_mini_the_filters_select_on_the_served_values(mini_app_shared: FastAPI) -> None:
    app = mini_app_shared

    def ids(**q: str) -> list[str]:
        return sorted(o["orderId"] for o in list_orders(app, MINI_A, **q))

    assert ids(differenceType="EXCESS") == ["ORD-0008", "ORD-0016", "ORD-0017"]
    assert ids(differenceType="DELAY") == ["ORD-0015"]
    assert ids(rootCause="DUPLICATE_CAPTURE") == ["ORD-0008", "ORD-0017"]
    # 12 exceptions of merchant A: 0008 to 0014, 0016 to 0019 and 0024 (the README's table)
    assert len(ids(isException="true")) == 12
    assert len(ids(isException="false")) == 26 - 12
    pos = ids(channel="POS")
    assert pos and set(pos) <= {f"ORD-{i:04d}" for i in range(1, 27)}
    assert set(ids(channel="POS", isException="true")) <= set(pos)


def figures_that_differ_from_their_lists(app: FastAPI, merchant: str) -> list[str]:
    """Every count a screen links to the Orders list, against the length of the list it opens."""
    client = signed_in(app, owners_of(app)[merchant])

    def get(path: str) -> Json:
        answer: Json = client.get(f"/api/merchants/{merchant}/{path}").json()
        return answer

    def listed(**filters: str) -> int:
        return len(list_orders(app, merchant, **filters))

    piles = get("overview")["piles"]
    pairs = {
        "matched": (piles["matched"]["orderCount"], listed(differenceType="NONE")),
        "onTheWay": (piles["onTheWay"]["orderCount"], listed(differenceType="DELAY")),
        "needsAction": (piles["needsAction"]["orderCount"], listed(isException="true")),
    }
    for group, name in (("CHANNEL", "channel"), ("PROVIDER", "provider")):
        sheet = get(f"measures?groupBy={group}")
        pairs[f"{group} total"] = (sheet["total"]["dueOrders"], listed(isDue="true"))
        for row in sheet["rows"]:
            if row["key"] not in ("NO_PAYMENT", "SEVERAL_PROVIDERS"):
                key = {name: row["key"]}
                pairs[f"{group} {row['key']}"] = (row["dueOrders"], listed(isDue="true", **key))
                for u in row["unresolved"]:
                    kind = u["differenceType"]
                    found = listed(isException="true", differenceType=kind, **key)
                    pairs[f"{group} {row['key']} {kind}"] = (u["count"], found)
    return [f"{merchant} {k}: {a} shown, {b} listed" for k, (a, b) in pairs.items() if a != b]


def test_ac24_mini_every_linked_count_is_the_length_of_its_list(mini_app_shared: FastAPI) -> None:
    app = mini_app_shared
    assert [d for m in owners_of(app) for d in figures_that_differ_from_their_lists(app, m)] == []


def test_ac24_org_every_linked_count_is_the_length_of_its_list(engine_app: FastAPI) -> None:
    app = engine_app
    assert [d for m in owners_of(app) for d in figures_that_differ_from_their_lists(app, m)] == []


def test_us31_the_due_orders_behind_a_match_rate_leave_the_waiting_ones_out(
    engine_app: FastAPI,
) -> None:
    due = list_orders(engine_app, "MCH-018", isDue="true")
    assert len(due) == 53
    assert sum(row["differenceType"] == "NONE" for row in due) == 45
    waiting = {row["orderId"] for row in list_orders(engine_app, "MCH-018", isDue="false")}
    assert len(waiting) == 6 and "ORD-02186" in waiting
    assert not waiting & {row["orderId"] for row in due}


def test_ac24_a_value_outside_an_enum_is_422(mini_app_shared: FastAPI) -> None:
    client = signed_in(mini_app_shared, owners_of(mini_app_shared)[MINI_A])
    for query in ({"differenceType": "NOPE"}, {"isException": "maybe"}):
        response = client.get(f"/api/merchants/{MINI_A}/orders", params=query)
        assert_error(response, 422, "VALIDATION_ERROR")


# --- AC-25: not assessed ----------------------------------------------------------------------


def test_ac25_an_order_no_row_of_the_table_covers_is_not_assessed(
    tmp_path: Path,
) -> None:
    from tests.core.package_copy import edit_rows

    copy = tmp_path / "mini-copy"
    shutil.copytree(MINI_ROOT, copy)
    # the drawer count of 9 September is gone: the cash orders of that day have no row
    edit_rows(
        copy, "data/cash_drawer_daily.csv", lambda rows: [r for r in rows if r[1] != "2026-09-09"]
    )
    app = build_app(copy, tmp_path / "workflow.sqlite3")
    owner = signed_in(app, owners_of(app)[MINI_A])
    row = next(o for o in list_orders(app, MINI_A) if o["orderId"] == "ORD-0025")
    assert row["differenceType"] == "NOT_ASSESSED"
    assert "NOT_YET_ASSESSED" in row["labels"]
    assert row["exposureVnd"] is None
    assert row["rootCause"] is None
    assert row["isException"] is None
    body = owner.get(f"/api/merchants/{MINI_A}/orders/ORD-0025").json()
    assert body["differenceType"] == "NOT_ASSESSED"
    assert body["moneyPosition"] is None
    findings = all_pages(owner, f"/api/merchants/{MINI_A}/findings")
    assert all("ORD-0025" not in (f["orderId"], *f["relatedOrderIds"]) for f in findings)


# --- AC-26, AC-27: cause pending and money still inside its window ---------------------------


@pytest.mark.parametrize(
    ("order", "exposure"), [("ORD-0012", 0), ("ORD-0052", 150_000), ("ORD-0053", 175_000)]
)
def test_ac26_an_order_with_money_at_stake_and_no_cause_is_cause_pending(
    mini_app_shared: FastAPI, order: str, exposure: int
) -> None:
    for body in (
        next(
            o for o in list_orders(mini_app_shared, MINI_MERCHANT[order]) if o["orderId"] == order
        ),
        detail(mini_app_shared, MINI_MERCHANT[order], order),
    ):
        assert body["rootCause"] == "CAUSE_PENDING"
        assert "CAUSE_PENDING" in body["labels"]
        assert body["isException"] is True
        assert body["differenceType"] != "NONE"
        assert body["exposureVnd"] == exposure


def test_ac27_mini_money_inside_its_window_is_delay_with_exposure_zero(
    mini_app_shared: FastAPI,
) -> None:
    listed = all_mini(mini_app_shared)
    waiting = ["ORD-0015", "ORD-0028", "ORD-0029", "ORD-0030", "ORD-0031", "ORD-0045", "ORD-0054"]
    for order in waiting:
        assert listed[order]["differenceType"] == "DELAY", order
        assert listed[order]["exposureVnd"] == 0, order
    assert {o for o, r in listed.items() if r["differenceType"] == "DELAY"} == set(waiting)


def test_ac27_org_220_orders_are_delay_none_is_an_exception_and_02186_is_one(
    engine_app: FastAPI,
) -> None:
    delay = 0
    for merchant in owners_of(engine_app):
        for row in list_orders(engine_app, merchant, differenceType="DELAY"):
            delay += 1
            assert row["isException"] is False
            assert row["exposureVnd"] == 0
    assert delay == 220
    body = next(o for o in list_orders(engine_app, "MCH-018") if o["orderId"] == "ORD-02186")
    # net 120,990, expected 2026-12-02, grace 2026-12-03
    assert (body["contractualNetVnd"], body["expectedPayoutDate"], body["graceEnds"]) == (
        120_990,
        "2026-12-02",
        "2026-12-03",
    )
    assert body["differenceType"] == "DELAY"


# --- AC-28: the money position -----------------------------------------------------------------


def test_ac28_mini_the_money_position_of_a_duplicate_capture(mini_app_shared: FastAPI) -> None:
    body = detail(mini_app_shared, MINI_A, "ORD-0008")
    position = body["moneyPosition"]
    # net 300,000 - 2,640 = 297,360; received twice = 594,720; exposure 297,360 - 594,720
    assert position["entitlementVnd"] == 297_360
    assert position["moneyReceivedVnd"] == 594_720
    assert position["exposureVnd"] == -297_360
    assert position["basis"] == "CONTRACTUAL_NET"


@pytest.mark.parametrize(
    ("order", "entitlement", "basis", "received", "exposure", "cause", "difference", "label"),
    ORG_ORDER_FIGURES,
)
def test_ac28_org_the_money_position_of_the_demonstration_orders(
    engine_app: FastAPI,
    data_root: Path,
    order: str,
    entitlement: int,
    basis: str,
    received: int,
    exposure: int,
    cause: str,
    difference: str,
    label: str | None,
) -> None:
    merchant = assess_run(data_root)[1][order]["merchant_id"]
    body = detail(engine_app, merchant, order)
    position = body["moneyPosition"]
    assert (position["entitlementVnd"], position["basis"], position["moneyReceivedVnd"]) == (
        entitlement,
        basis,
        received,
    )
    assert position["exposureVnd"] == exposure
    assert body["rootCause"] == cause
    assert body["differenceType"] == difference
    if label:
        assert label in body["labels"] and label in position["labels"]


def test_ac28_org_the_second_order_of_a_mislinked_pair_has_exposure_zero(
    engine_app: FastAPI,
) -> None:
    body = detail(engine_app, "MCH-031", "ORD-01483")
    assert body["exposureVnd"] == 0
    assert body["rootCause"] == "ORDER_MAPPING_ERROR"
    assert body["differenceType"] == "BOOKKEEPING"
    assert "CONFLICTING_EVIDENCE" in body["labels"]


# --- AC-29, AC-31: findings of an order, a pair -------------------------------------------------


def test_ac29_mini_findings_of_an_order_the_primary_first(mini_app_shared: FastAPI) -> None:
    def codes(order: str) -> list[str]:
        return [
            f["rootCause"] for f in detail(mini_app_shared, MINI_MERCHANT[order], order)["findings"]
        ]

    assert codes("ORD-0017") == ["DUPLICATE_CAPTURE", "CANCEL_NOT_REFUNDED"]
    assert codes("ORD-0050") == ["FEE_OVERCHARGE", "PLATFORM_SUBSIDY_MISSING"]
    assert codes("ORD-0009") == ["STALE_FEE_SCHEDULE"]
    primary, further = detail(mini_app_shared, MINI_A, "ORD-0017")["findings"]
    assert primary["isPrimary"] is True and further["isPrimary"] is False
    assert primary["exposureVnd"] == -396_480  # sized once, on the primary


def test_ac29_mini_a_book_gap_is_the_findings(mini_app_shared: FastAPI) -> None:
    finding = detail(mini_app_shared, MINI_A, "ORD-0009")["findings"][0]
    assert finding["bookGapVnd"] == 1_600  # 6,000 charged - 4,400 booked


def test_ac29_mini_a_cause_pending_order_has_the_one_entry_keyed_by_its_id(
    mini_app_shared: FastAPI,
) -> None:
    entries = detail(mini_app_shared, MINI_A, "ORD-0012")["findings"]
    assert len(entries) == 1
    assert entries[0]["findingId"] == "ORD-0012"
    assert entries[0]["rootCause"] == "CAUSE_PENDING"


def test_ac29_org_the_book_gap_of_a_stale_fee_schedule(engine_app: FastAPI) -> None:
    finding = detail(engine_app, "MCH-030", "ORD-02095")["findings"][0]
    assert finding["bookGapVnd"] == 6_712


@pytest.mark.parametrize(
    ("merchant", "first", "second"),
    [(MINI_B, "ORD-0036", "ORD-0037")],
)
def test_ac31_mini_the_two_orders_of_a_mislinked_payment_name_each_other(
    mini_app_shared: FastAPI, merchant: str, first: str, second: str
) -> None:
    a, b = detail(mini_app_shared, merchant, first), detail(mini_app_shared, merchant, second)
    assert a["relatedOrderIds"] == [second] and b["relatedOrderIds"] == [first]
    assert a["findings"][0]["findingId"] == b["findings"][0]["findingId"]


def test_ac31_org_the_pair_of_the_edge_case(engine_app: FastAPI) -> None:
    a, b = detail(engine_app, "MCH-031", "ORD-01482"), detail(engine_app, "MCH-031", "ORD-01483")
    assert a["relatedOrderIds"] == ["ORD-01483"] and b["relatedOrderIds"] == ["ORD-01482"]
    assert a["findings"][0]["findingId"] == b["findings"][0]["findingId"]


# --- AC-30: evidence ---------------------------------------------------------------------------


def test_ac30_mini_every_order_detail_answers_with_mapped_evidence(
    mini_app_shared: FastAPI,
) -> None:
    for order, merchant in MINI_MERCHANT.items():
        body = detail(mini_app_shared, merchant, order)
        # a record is told apart by its table and its id: an order and a receivable may share one
        keys = [(e["kind"], e["recordId"]) for e in body["evidence"]]
        assert len(keys) == len(set(keys)), f"{order}: a record twice"
        for record in body["evidence"]:
            assert record["kind"] in EVIDENCE_KINDS


def test_ac30_mini_an_order_and_its_receivable_with_one_id_are_both_cited(
    mini_app_shared: FastAPI,
) -> None:
    body = detail(mini_app_shared, MINI_MERCHANT["ORD-0009"], "ORD-0009")
    keys = {(e["kind"], e["recordId"]) for e in body["evidence"]}
    assert ("ORDER", "ORD-0009") in keys
    assert ("BOOK_ROW", "ORD-0009") in keys


def test_ac30_org_the_evidence_of_a_claim_names_a_payment_and_a_shipment(
    engine_app: FastAPI, data_root: Path
) -> None:
    merchant = assess_run(data_root)[1]["ORD-00047"]["merchant_id"]
    kinds = {
        e["recordId"]: e["kind"] for e in detail(engine_app, merchant, "ORD-00047")["evidence"]
    }
    assert kinds["PAY-000045"] == "PAYMENT"
    assert kinds["SHP-000003"] == "SHIPMENT"


# --- AC-33: an assumed card rail ---------------------------------------------------------------


def test_ac33_mini_an_assumed_card_rail_is_labelled_on_the_order_and_its_position(
    mini_app_shared: FastAPI,
) -> None:
    body = detail(mini_app_shared, MINI_C, "ORD-0048")
    assert "ASSUMED_CARD_RAIL" in body["labels"]
    assert "ASSUMED_CARD_RAIL" in body["moneyPosition"]["labels"]
    row = next(o for o in list_orders(mini_app_shared, MINI_C) if o["orderId"] == "ORD-0048")
    assert "ASSUMED_CARD_RAIL" in row["labels"]


def test_ac33_org_four_orders_carry_the_label_and_one_is_ord_00223(
    engine_app: FastAPI, data_root: Path
) -> None:
    rows = assess_run(data_root)[1]
    carrying = {
        o: r["merchant_id"]
        for o, r in rows.items()
        if "ASSUMED_CARD_RAIL" in r["labels"].split(";")
    }
    assert len(carrying) == 4
    assert carrying["ORD-00223"] == "MCH-028"
    for order, merchant in carrying.items():
        body = detail(engine_app, merchant, order)
        assert "ASSUMED_CARD_RAIL" in body["labels"], order
    assert detail(engine_app, "MCH-028", "ORD-00223")["contractualNetVnd"] == 280_966


# --- isolation and bank staff on the orders routes ----------------------------------------------


def test_ac98_mini_another_merchants_order_through_the_own_path_is_404(
    mini_app_shared: FastAPI,
) -> None:
    client = signed_in(mini_app_shared, owners_of(mini_app_shared)[MINI_A])
    assert_error(client.get(f"/api/merchants/{MINI_A}/orders/ORD-0027"), 404, "NOT_FOUND")
    assert_error(client.get(f"/api/merchants/{MINI_A}/orders/NO-SUCH"), 404, "NOT_FOUND")
    assert_error(client.get(f"/api/merchants/{MINI_B}/orders/ORD-0027"), 403, "FORBIDDEN_MERCHANT")


def test_ac104_mini_bank_staff_cannot_read_a_merchants_orders(mini_app_shared: FastAPI) -> None:
    bank = client_of(mini_app_shared, "BANK_STAFF")
    for tail in ("orders", "orders/ORD-0001", "findings", "proposals", "consents", "audit-events"):
        assert_error(bank.get(f"/api/merchants/{MINI_A}/{tail}"), 403, "FORBIDDEN_MERCHANT")


def test_ac50_before_anything_is_stored_no_order_names_a_proposal(
    mini_app_shared: FastAPI,
) -> None:
    for row in all_mini(mini_app_shared).values():
        body = detail(mini_app_shared, MINI_MERCHANT[row["orderId"]], row["orderId"])
        assert body["proposal"] is None, row["orderId"]
        assert body["latestInvestigation"] is None
