"""AC-32, AC-40, AC-50 to AC-56: what a stored proposal shows, and how a finding's state follows
its proposal, in engine mode over the mini data set.

Proposals are seeded from the action policy's plan (`seed_proposal`). The figures are literals
worked out from the mini README and the criteria: ORD-0008 is a double
capture of 300,000 (refund 300,000; entry Dr 112 297,360, Dr 642 2,640, Cr 3387 300,000; the
complaint clock is the capture day 8 September plus 60 days, 7 November); ORD-0043 a carrier
claim of 383,000 to JNT whose contract date is 17 September (the capture day 8 September plus 7
business days); ORD-0009 a book correction of 1,600 (Dr 642, Cr 131).
"""

from pathlib import Path
from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from mra.workflow import DeterminationAnswer
from tests.api.proposal_support import (
    ACCOUNTANT,
    MINI_A,
    MINI_B,
    MINI_C,
    MINI_ROOT,
    ONE_APPROVER,
    OWNER,
    actor_for,
    approve,
    build_app,
    changed_copy,
    client_of,
    edit_cells,
    finding_of,
    findings_of,
    plan_of,
    run_create,
    seed_proposal,
    store_on,
)
from tests.api.route_support import bank_client
from tests.api.support import Json, all_pages

TZ_OFFSET = r"(Z|[+-]\d{2}:\d{2})$"


def detail(client: TestClient, merchant: str, pid: str) -> Json:
    response = client.get(f"/api/merchants/{merchant}/proposals/{pid}")
    assert response.status_code == 200, response.text
    body: Json = response.json()
    return body


def state_of_finding(client: TestClient, merchant: str, key: str) -> tuple[str, str | None]:
    entry = finding_of(client, merchant, key)
    return entry["state"], entry["proposalId"]


# --- AC-50: nothing before the command ----------------------------------------------------------


def test_ac50_before_anything_is_stored_the_proposals_list_is_empty_and_findings_have_none(
    mini_app: FastAPI,
) -> None:
    owner = client_of(mini_app, OWNER, MINI_A)
    page = owner.get(f"/api/merchants/{MINI_A}/proposals")
    assert page.status_code == 200
    assert page.json()["data"] == []
    findings = all_pages(owner, f"/api/merchants/{MINI_A}/findings")
    assert findings
    assert all(f["proposalId"] is None for f in findings)
    assert owner.get(f"/api/merchants/{MINI_A}/consents").status_code == 200
    assert owner.get(f"/api/merchants/{MINI_A}/orders").status_code == 200


# --- AC-51: what a proposal says -----------------------------------------------------------------


def test_ac51_a_double_capture_proposal_shows_the_plan_the_policy_gave(
    mini_app: FastAPI, mini_db: Path
) -> None:
    pid = seed_proposal(mini_db, MINI_ROOT, "ORD-0008")
    plan = plan_of(MINI_ROOT, "ORD-0008")
    body = detail(client_of(mini_app, OWNER, MINI_A), MINI_A, pid)

    assert body["proposalId"] == pid
    assert body["state"] == "PROPOSED"
    assert body["findingIds"] == list(plan.finding_ids)
    assert len(body["findingIds"]) == 1
    assert body["components"] == ["REFUND_CUSTOMER", "BOOK_CORRECTION"]
    assert body["recipientKind"] == "CUSTOMER"
    assert body["recipientRef"] is None
    assert body["ownerTeam"] == "payment_ops"
    assert body["actionAmountVnd"] == 300_000
    assert body["changesBooks"] is True
    assert body["approvalsRequired"] == 2
    assert body["approvalRule"] == "CHANGES_BOOKS"
    assert body["approvalsGiven"] == []
    assert body["findingChangedSinceSnapshot"] is False
    assert body["source"] == "DETERMINISTIC"
    assert (
        body["explanation"] == "The action changes the books, so two named approvers are required."
    )
    rule_text = body["approvalRuleText"]
    assert rule_text["en"] == body["explanation"]
    assert rule_text["vi"] == (
        "Thao tác này làm thay đổi sổ sách, nên cần hai người phê duyệt có tên."
    )
    assert body["draft"]["en"] == plan.draft_en
    assert body["draft"]["vi"] == plan.draft_vi
    assert "ORD-0008" in body["draft"]["en"]
    assert body["createdAt"].endswith("Z") or "+" in body["createdAt"][10:]


def test_ac51_a_carrier_claim_has_one_component_one_approval_no_entry_and_no_date(
    mini_app: FastAPI, mini_db: Path
) -> None:
    pid = seed_proposal(mini_db, MINI_ROOT, "ORD-0043")
    body = detail(client_of(mini_app, OWNER, MINI_C), MINI_C, pid)
    assert body["components"] == ["CLAIM"]
    assert (body["recipientKind"], body["recipientRef"], body["ownerTeam"]) == (
        "CARRIER",
        "JNT",
        "carrier_ops",
    )
    assert body["actionAmountVnd"] == 383_000
    assert body["changesBooks"] is False
    assert (body["approvalsRequired"], body["approvalRule"]) == (1, "SINGLE_APPROVAL")
    assert body["explanation"] == ONE_APPROVER
    assert body["journalLines"] == []
    assert body["referenceDates"] == []
    assert "17/09/2026" in body["draft"]["en"]  # the contract's expected date, stated in the draft


# --- AC-52: the number of approvals -----------------------------------------------


@pytest.mark.parametrize(
    ("order", "merchant", "amount", "required", "rule"),
    [
        ("ORD-0043", MINI_C, 383_000, 1, "SINGLE_APPROVAL"),
        ("ORD-0016", MINI_A, 150_000, 1, "SINGLE_APPROVAL"),
        ("ORD-0009", MINI_A, 1_600, 2, "CHANGES_BOOKS"),  # a book change is two whatever the amount
        ("ORD-0046", MINI_C, 350_000, 2, "CHANGES_BOOKS"),
        ("ORD-0051", MINI_C, 200_000, 2, "CHANGES_BOOKS"),
    ],
)
def test_ac52_two_approvals_exactly_when_the_books_change_or_the_amount_is_above_a_million(
    mini_app: FastAPI,
    mini_db: Path,
    order: str,
    merchant: str,
    amount: int,
    required: int,
    rule: str,
) -> None:
    pid = seed_proposal(mini_db, MINI_ROOT, order)
    body = detail(client_of(mini_app, OWNER, merchant), merchant, pid)
    assert body["actionAmountVnd"] == amount
    assert (body["approvalsRequired"], body["approvalRule"]) == (required, rule)
    assert body["changesBooks"] is (required == 2)  # none of these is above 1,000,000


# --- AC-53: the journal lines ------------------------------------------------------


def test_ac53_the_lines_of_a_double_capture_are_balanced_whole_vnd_on_the_order(
    mini_app: FastAPI, mini_db: Path
) -> None:
    pid = seed_proposal(mini_db, MINI_ROOT, "ORD-0008")
    lines = detail(client_of(mini_app, OWNER, MINI_A), MINI_A, pid)["journalLines"]
    assert lines == [
        {"account": "112", "debitVnd": 297_360, "creditVnd": 0, "orderId": "ORD-0008"},
        {"account": "642", "debitVnd": 2_640, "creditVnd": 0, "orderId": "ORD-0008"},
        {"account": "3387", "debitVnd": 0, "creditVnd": 300_000, "orderId": "ORD-0008"},
    ]  # 297,360 + 2,640 = 300,000


def test_ac53_the_lines_of_a_stale_fee_schedule_are_the_gap_between_642_and_131(
    mini_app: FastAPI, mini_db: Path
) -> None:
    pid = seed_proposal(mini_db, MINI_ROOT, "ORD-0009")
    lines = detail(client_of(mini_app, OWNER, MINI_A), MINI_A, pid)["journalLines"]
    assert lines == [
        {"account": "642", "debitVnd": 1_600, "creditVnd": 0, "orderId": "ORD-0009"},
        {"account": "131", "debitVnd": 0, "creditVnd": 1_600, "orderId": "ORD-0009"},
    ]


@pytest.mark.parametrize(
    ("order", "merchant"), [("ORD-0046", MINI_C), ("ORD-0051", MINI_C), ("ORD-0008", MINI_A)]
)
def test_ac53_every_line_is_whole_vnd_names_its_order_has_no_memo_and_balances(
    mini_app: FastAPI, mini_db: Path, order: str, merchant: str
) -> None:
    pid = seed_proposal(mini_db, MINI_ROOT, order)
    lines = detail(client_of(mini_app, OWNER, merchant), merchant, pid)["journalLines"]
    assert lines
    for line in lines:
        assert set(line) == {"account", "debitVnd", "creditVnd", "orderId"}
        assert type(line["debitVnd"]) is int and type(line["creditVnd"]) is int
        assert line["orderId"] == order
    assert sum(line["debitVnd"] for line in lines) == sum(line["creditVnd"] for line in lines)


@pytest.mark.parametrize(
    ("order", "merchant"),
    [("ORD-0043", MINI_C), ("ORD-0016", MINI_A), ("ORD-0013", MINI_A), ("ORD-0038", MINI_B)],
)
def test_ac53_a_proposal_that_changes_no_books_has_no_journal_line(
    mini_app: FastAPI, mini_db: Path, order: str, merchant: str
) -> None:
    pid = seed_proposal(mini_db, MINI_ROOT, order)
    body = detail(client_of(mini_app, OWNER, merchant), merchant, pid)
    assert body["changesBooks"] is False
    assert body["journalLines"] == []


# --- AC-54: reference dates --------------------------------------------------------


def test_ac54_the_complaint_clock_of_a_double_capture_is_legal_and_names_its_source(
    mini_app: FastAPI, mini_db: Path
) -> None:
    pid = seed_proposal(mini_db, MINI_ROOT, "ORD-0008")
    (reference,) = detail(client_of(mini_app, OWNER, MINI_A), MINI_A, pid)["referenceDates"]
    assert set(reference) == {"kind", "date", "isLegal", "source"}
    assert reference["kind"] == "LEGAL_COMPLAINT_UNTIL"
    assert reference["date"] == "2026-11-07"  # capture day 8 September + 60 calendar days
    assert reference["isLegal"] is True
    assert reference["source"].startswith("Circular 15/2024/TT-NHNN, Article 6")


def test_ac54_a_claim_to_a_payment_provider_has_the_two_legal_dates_a_carrier_claim_has_none(
    mini_app: FastAPI, mini_db: Path
) -> None:
    claim = seed_proposal(mini_db, MINI_ROOT, "ORD-0038")  # a claim to VNPAY
    carrier = seed_proposal(mini_db, MINI_ROOT, "ORD-0043")  # a claim to the carrier JNT
    owner_b = client_of(mini_app, OWNER, MINI_B)
    dates = detail(owner_b, MINI_B, claim)["referenceDates"]
    assert [d["kind"] for d in dates] == ["LEGAL_RESOLUTION_DUE", "LEGAL_COMPENSATION_DUE"]
    assert all(
        d["isLegal"] and d["source"].startswith("Circular 15/2024/TT-NHNN, Article 6")
        for d in dates
    )
    assert detail(client_of(mini_app, OWNER, MINI_C), MINI_C, carrier)["referenceDates"] == []


def test_ac54_our_own_refund_target_is_never_marked_legal(mini_app: FastAPI, mini_db: Path) -> None:
    pid = seed_proposal(mini_db, MINI_ROOT, "ORD-0016")
    (reference,) = detail(client_of(mini_app, OWNER, MINI_A), MINI_A, pid)["referenceDates"]
    assert reference["kind"] == "OUR_TARGET"
    assert reference["isLegal"] is False
    assert reference["date"] == "2026-09-17"  # the cancellation day + 7 calendar days


# --- AC-55: a recipient reference is never a person ------------------------------


@pytest.mark.parametrize(
    ("order", "merchant", "kind", "ref"),
    [
        ("ORD-0043", MINI_C, "CARRIER", "JNT"),
        ("ORD-0038", MINI_B, "PROVIDER", "VNPAY"),
        ("ORD-0019", MINI_A, "MARKETPLACE", "SHOPEE"),
        ("ORD-0013", MINI_A, "CUSTOMER", None),
        ("ORD-0009", MINI_A, "INTERNAL", None),
        ("ORD-0008", MINI_A, "CUSTOMER", None),
    ],
)
def test_ac55_a_recipient_reference_is_a_provider_or_carrier_code_or_null(
    mini_app: FastAPI, mini_db: Path, order: str, merchant: str, kind: str, ref: str | None
) -> None:
    pid = seed_proposal(mini_db, MINI_ROOT, order)
    body = detail(client_of(mini_app, OWNER, merchant), merchant, pid)
    assert (body["recipientKind"], body["recipientRef"]) == (kind, ref)


# --- AC-56: read from the stored snapshot, never recomputed ----------------------


def test_ac56_what_a_proposal_shows_is_the_same_before_and_after_an_approval(
    mini_app: FastAPI, mini_db: Path
) -> None:
    pid = seed_proposal(mini_db, MINI_ROOT, "ORD-0008")
    owner = client_of(mini_app, OWNER, MINI_A)
    before = detail(owner, MINI_A, pid)
    approve(owner, MINI_A, pid)
    after = detail(owner, MINI_A, pid)
    for field in (
        "components",
        "actionAmountVnd",
        "approvalRuleText",
        "explanation",
        "journalLines",
        "referenceDates",
        "draft",
        "findingIds",
    ):
        assert after[field] == before[field], field


def test_ac56_after_a_restart_on_changed_data_the_proposal_still_shows_what_was_stored(
    mini_app: FastAPI, mini_db: Path, tmp_path: Path
) -> None:
    pid = seed_proposal(mini_db, MINI_ROOT, "ORD-0009")
    before = detail(client_of(mini_app, OWNER, MINI_A), MINI_A, pid)

    restarted = build_app(changed_copy(tmp_path / "changed"), mini_db)
    after = detail(client_of(restarted, OWNER, MINI_A), MINI_A, pid)

    assert before["findingChangedSinceSnapshot"] is False
    assert after["findingChangedSinceSnapshot"] is True
    for field in (
        "journalLines",
        "referenceDates",
        "approvalRuleText",
        "draft",
        "components",
        "actionAmountVnd",
        "explanation",
    ):
        assert after[field] == before[field], field


# --- AC-32: the order names its proposal -----------------------------------------


def order_proposal(client: TestClient, merchant: str, order: str) -> Json:
    response = client.get(f"/api/merchants/{merchant}/orders/{order}")
    assert response.status_code == 200
    ref: Json = response.json()["proposal"]
    return ref


def test_ac32_an_order_names_the_proposal_that_covers_its_primary_finding(
    mini_app: FastAPI, mini_db: Path
) -> None:
    owner = client_of(mini_app, OWNER, MINI_C)
    assert order_proposal(owner, MINI_C, "ORD-0043") is None  # nothing stored yet
    pid = seed_proposal(mini_db, MINI_ROOT, "ORD-0043")
    assert order_proposal(owner, MINI_C, "ORD-0043") == {"proposalId": pid, "state": "PROPOSED"}
    approve(owner, MINI_C, pid)
    assert order_proposal(owner, MINI_C, "ORD-0043") == {"proposalId": pid, "state": "APPROVED"}
    # another order of the merchant, one with a finding of its own (waiting) and no proposal: none
    assert order_proposal(owner, MINI_C, "ORD-0054") is None


def test_ac32_a_cause_pending_order_names_the_proposal_keyed_by_its_order_id(
    mini_app: FastAPI, mini_db: Path
) -> None:
    pid = seed_proposal(mini_db, MINI_ROOT, "ORD-0052")
    owner = client_of(mini_app, OWNER, MINI_C)
    assert order_proposal(owner, MINI_C, "ORD-0052") == {
        "proposalId": pid,
        "state": "NEEDS_DETERMINATION",
    }


def test_ac32_a_superseded_proposal_is_not_the_orders_proposal(
    mini_app: FastAPI, mini_db: Path
) -> None:
    from mra.proposals import SYSTEM_ACTOR

    pid = seed_proposal(mini_db, MINI_ROOT, "ORD-0043")
    with store_on(mini_db) as store:
        store.supersede_if_changed(MINI_C, pid, "f" * 64, SYSTEM_ACTOR)
    assert order_proposal(client_of(mini_app, OWNER, MINI_C), MINI_C, "ORD-0043") is None


# --- AC-40: a finding follows its proposal ---------------------------------------


def test_ac40_a_held_proposal_reads_awaiting_determination_with_its_id(
    mini_app: FastAPI, mini_db: Path
) -> None:
    pid = seed_proposal(mini_db, MINI_ROOT, "ORD-0012")
    owner = client_of(mini_app, OWNER, MINI_A)
    assert state_of_finding(owner, MINI_A, "ORD-0012") == ("AWAITING_DETERMINATION", pid)


def test_ac40_proposed_awaiting_second_approved_and_exported_read_proposed(  # F20: until closed
    mini_app: FastAPI, mini_db: Path
) -> None:
    single = seed_proposal(mini_db, MINI_ROOT, "ORD-0043")
    owner_c, accountant_c = (
        client_of(mini_app, OWNER, MINI_C),
        client_of(mini_app, ACCOUNTANT, MINI_C),
    )
    assert state_of_finding(owner_c, MINI_C, "ORD-0043") == ("PROPOSED", single)
    approve(owner_c, MINI_C, single)  # APPROVED
    assert state_of_finding(owner_c, MINI_C, "ORD-0043") == ("PROPOSED", single)
    assert (
        accountant_c.post(f"/api/merchants/{MINI_C}/proposals/{single}/export").status_code == 200
    )
    assert state_of_finding(owner_c, MINI_C, "ORD-0043") == ("PROPOSED", single)

    two = seed_proposal(mini_db, MINI_ROOT, "ORD-0009")
    owner_a = client_of(mini_app, OWNER, MINI_A)
    approve(client_of(mini_app, "SECOND_APPROVER", MINI_A), MINI_A, two)  # AWAITING_SECOND
    assert detail(owner_a, MINI_A, two)["state"] == "AWAITING_SECOND"
    assert state_of_finding(owner_a, MINI_A, "ORD-0009") == ("PROPOSED", two)


def test_ac40_a_returned_proposal_puts_its_finding_back_in_hand(
    mini_app: FastAPI, mini_db: Path
) -> None:
    pid = seed_proposal(mini_db, MINI_ROOT, "ORD-0019")
    owner = client_of(mini_app, OWNER, MINI_A)
    approve(owner, MINI_A, pid, "REJECT", "The marketplace already refunded it")
    assert state_of_finding(owner, MINI_A, "ORD-0019") == ("PROPOSED", pid)


def test_ac40_a_deferred_finding_still_awaits_a_decision_with_or_without_a_proposal(
    mini_app: FastAPI, mini_db: Path
) -> None:
    pid = seed_proposal(mini_db, MINI_ROOT, "ORD-0052")
    owner = client_of(mini_app, OWNER, MINI_C)
    with store_on(mini_db) as store:
        store.record_determination(
            MINI_C,
            "ORD-0052",
            "CAUSE_PENDING",
            DeterminationAnswer.DEFER,
            "later",
            actor_for(mini_app, OWNER, MINI_C),
        )
    assert state_of_finding(owner, MINI_C, "ORD-0052") == ("AWAITING_DETERMINATION", pid)

    with store_on(mini_db) as store:  # ORD-0053: deferred with nothing stored for it
        store.record_determination(
            MINI_C,
            "ORD-0053",
            "CAUSE_PENDING",
            DeterminationAnswer.DEFER,
            "later",
            actor_for(mini_app, OWNER, MINI_C),
        )
    assert state_of_finding(owner, MINI_C, "ORD-0053") == ("AWAITING_DETERMINATION", None)


def test_ac40_with_no_proposal_each_finding_reads_by_what_the_policy_decided(
    mini_app: FastAPI,
) -> None:
    plan = plan_of(MINI_ROOT, "ORD-0050")
    (uncovered,) = plan.uncovered
    owner_b, owner_c, owner_a = (client_of(mini_app, OWNER, m) for m in (MINI_B, MINI_C, MINI_A))
    assert state_of_finding(owner_b, MINI_B, "ORD-0028") == ("WATCHING", None)  # a wait
    assert state_of_finding(owner_b, MINI_B, "ORD-0033") == (
        "OPEN",
        None,
    )  # an exception, not yet stored
    assert state_of_finding(owner_b, MINI_B, "ORD-0036") == (
        "AWAITING_DETERMINATION",
        None,
    )  # a pair
    assert state_of_finding(owner_a, MINI_A, "ORD-0017") == (
        "AWAITING_DETERMINATION",
        None,
    )  # a refund and a second finding
    assert state_of_finding(owner_c, MINI_C, uncovered.finding_id) == (
        "OPEN",
        None,
    )  # a further finding


def test_ac40_a_superseded_proposal_alone_does_not_decide_the_state(
    mini_app: FastAPI, mini_db: Path
) -> None:
    from mra.proposals import SYSTEM_ACTOR

    pid = seed_proposal(mini_db, MINI_ROOT, "ORD-0043")
    owner = client_of(mini_app, OWNER, MINI_C)
    with store_on(mini_db) as store:
        store.supersede_if_changed(MINI_C, pid, "f" * 64, SYSTEM_ACTOR)
    assert state_of_finding(owner, MINI_C, "ORD-0043") == ("OPEN", None)


def test_ac40_a_merchant_level_entry_is_open_with_no_proposal(mini_app: FastAPI) -> None:
    owner = client_of(mini_app, OWNER, MINI_A)
    records: list[Any] = [
        f for f in all_pages(owner, f"/api/merchants/{MINI_A}/findings") if f["orderId"] is None
    ]
    assert records
    assert all(f["state"] == "OPEN" and f["proposalId"] is None for f in records)


def test_ac104_the_bank_user_reads_no_proposal(mini_app: FastAPI, mini_db: Path) -> None:
    seed_proposal(mini_db, MINI_ROOT, "ORD-0043")
    response = bank_client(mini_app).get(f"/api/merchants/{MINI_C}/proposals")
    assert response.status_code == 403


# --- the reference dates of a finding with a proposal are the proposal's own --------------------


def test_ac51_a_finding_with_a_proposal_shows_the_dates_of_that_proposal(
    mini_app: FastAPI, mini_db: Path
) -> None:
    assert run_create(MINI_ROOT, mini_db).code == 0
    seen = 0
    for merchant in (MINI_A, MINI_B, MINI_C):
        owner = client_of(mini_app, OWNER, merchant)
        for finding in findings_of(owner, merchant):
            if finding["proposalId"] is not None:
                seen += 1
                stored = detail(owner, merchant, finding["proposalId"])
                assert finding["referenceDates"] == stored["referenceDates"], finding["findingId"]
    assert seen > 10


def test_ac51_the_dates_of_a_finding_stay_those_of_its_proposal_when_the_plan_moves_on(
    mini_app: FastAPI, mini_db: Path, tmp_path: Path
) -> None:
    """ORD-0016 was cancelled on 10 September: the refund target of its approved proposal is 17
    September (7 days). On a copy where the cancellation is dated 12 September the plan of today
    says 19 September, and the finding still shows the date the proposal carries."""
    assert run_create(MINI_ROOT, mini_db).code == 0
    owner = client_of(mini_app, OWNER, MINI_A)
    pid = finding_of(owner, MINI_A, "ORD-0016")["proposalId"]
    assert approve(owner, MINI_A, pid).json()["state"] == "APPROVED"
    moved = edit_cells(
        tmp_path / "moved",
        "data/sales_orders.csv",
        "order_id",
        "ORD-0016",
        {"cancelled_at": "2026-09-12T12:00:00+07:00"},
    )

    later = client_of(build_app(moved, mini_db), OWNER, MINI_A)

    finding = finding_of(later, MINI_A, "ORD-0016")
    assert finding["proposalId"] == pid
    assert [r["date"] for r in detail(later, MINI_A, pid)["referenceDates"]] == ["2026-09-17"]
    assert [r["date"] for r in finding["referenceDates"]] == ["2026-09-17"]
