"""AC-69 to AC-75, AC-165, AC-174, AC-175, AC-183, AC-187 and AC-188: recording a determination
through the API in engine mode over the mini data set.

The mini orders the answers are about (README): ORD-0036 and ORD-0037 are one mis-linked payment of
MCH-B (150,000 on ORD-0036, none on ORD-0037); ORD-0012 (MCH-A), ORD-0052 and ORD-0053 (MCH-C) are
cause-pending orders a person must look at; ORD-0050 (MCH-C) has a fee overcharge and a second
finding the action does not cover; ORD-0017 (MCH-A) is a double capture of 200,000 that is also a
cancelled order. Held proposals are seeded from the policy's plan, so these tests do not depend on
the creation command.
"""

import contextlib
import io
from pathlib import Path
from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from mra.cli import main
from mra.workflow import InvalidInput, WorkflowStore
from tests.api.proposal_support import (
    ACCOUNTANT,
    MINI_A,
    MINI_B,
    MINI_C,
    MINI_ROOT,
    OWNER,
    SECOND,
    actor_for,
    approve,
    audit_events,
    client_of,
    finding_of,
    plan_of,
    proposals_in_store,
    seed_proposal,
    store_on,
    user_of,
)
from tests.api.route_support import db_rows, db_state
from tests.api.support import Json, all_pages, anonymous, assert_error, signed_in

NOT_APPLY = [{"field": "answer", "message": "This answer does not apply to this finding."}]


def determine(
    client: TestClient, merchant: str, finding_id: str, answer: str, note: str = "Checked"
) -> Any:
    return client.post(
        f"/api/merchants/{merchant}/findings/{finding_id}/determinations",
        json={"answer": answer, "note": note},
    )


def pair_id(client: TestClient) -> str:
    key: str = finding_of(client, MINI_B, "ORD-0036")["findingId"]
    return key


def detail(client: TestClient, merchant: str, pid: str) -> Json:
    response = client.get(f"/api/merchants/{merchant}/proposals/{pid}")
    assert response.status_code == 200, response.text
    body: Json = response.json()
    return body


def order_ref(client: TestClient, merchant: str, order: str) -> Json:
    ref: Json = client.get(f"/api/merchants/{merchant}/orders/{order}").json()["proposal"]
    return ref


def nothing_changed_by(db: Path, action: Any) -> Any:
    rows, state = db_rows(db), db_state(db)
    result = action()
    assert db_rows(db) == rows
    assert db_state(db) == state
    return result


def events_of_store(db: Path, merchant: str) -> list[Any]:
    with store_on(db) as store:
        return list(store.audit_events(merchant))


# --- AC-69: recording an answer ----------------------------------------------------


@pytest.mark.parametrize("role", [ACCOUNTANT, OWNER])
@pytest.mark.parametrize("answer", ["ACCEPT_GATEWAY_LINK", "ACCEPT_OMS_LINK"])
def test_ac69_the_owner_or_the_accountant_records_a_link_answer_on_a_finding_that_awaits_one(
    mini_app: FastAPI, mini_db: Path, role: str, answer: str
) -> None:
    client = client_of(mini_app, role, MINI_B)
    key = pair_id(client)
    assert finding_of(client, MINI_B, key)["state"] == "AWAITING_DETERMINATION"
    user = user_of(mini_app, role, MINI_B)

    response = determine(client, MINI_B, key, answer, "The bank statement shows the gateway link")

    assert response.status_code == 201, response.text
    body = response.json()
    assert set(body) == {
        "findingId",
        "answer",
        "recordedByUserId",
        "recordedAt",
        "findingState",
        "proposal",
    }
    assert body["findingId"] == key
    assert body["answer"] == answer
    assert body["recordedByUserId"] == user["userId"]
    assert body["findingState"] == "PROPOSED"
    assert body["proposal"]["state"] == "PROPOSED"
    assert finding_of(client, MINI_B, key)["state"] == "PROPOSED"
    (recorded,) = [
        e
        for e in events_of_store(mini_db, MINI_B)
        if e.event_type.value == "DETERMINATION_RECORDED"
    ]
    assert recorded.actor_id == user["userId"]
    assert recorded.actor_role is not None and recorded.actor_role.value == role
    assert recorded.subject_id == key


# --- AC-70: a second approver may not determine ------------------------------------


def test_ac70_a_designated_second_approver_is_refused_and_one_access_denied_event_is_kept(
    mini_app: FastAPI, mini_db: Path
) -> None:
    pid = seed_proposal(mini_db, MINI_ROOT, "ORD-0012")
    second = client_of(mini_app, SECOND, MINI_A)
    user = user_of(mini_app, SECOND, MINI_A)
    before = events_of_store(mini_db, MINI_A)

    response = determine(second, MINI_A, "ORD-0012", "ACCEPT_RULES")

    assert_error(response, 403, "ROLE_NOT_ALLOWED")
    after = events_of_store(mini_db, MINI_A)
    assert [e.event_type.value for e in after[len(before) :]] == ["ACCESS_DENIED"]
    assert after[-1].actor_id == user["userId"]
    with store_on(mini_db) as store:
        assert store.get_determination(MINI_A, "ORD-0012") is None
        assert [p.proposal_id for p in store.list_proposals(MINI_A)] == [pid]
        assert store.get_proposal(MINI_A, pid).state.value == "NEEDS_DETERMINATION"


def test_ac97_a_user_of_another_merchant_answering_the_pair_is_forbidden_and_nothing_is_stored(
    mini_app: FastAPI, mini_db: Path
) -> None:
    """A user of MCH-A answering on MCH-B's finding is refused at the access check."""
    key = pair_id(client_of(mini_app, OWNER, MINI_B))
    stranger = client_of(mini_app, SECOND, MINI_A)
    response = nothing_changed_by(
        mini_db, lambda: determine(stranger, MINI_B, key, "ACCEPT_GATEWAY_LINK")
    )
    assert_error(response, 403, "FORBIDDEN_MERCHANT")


# --- AC-71: one determination per finding ------------------------------------------


def test_ac71_a_second_determination_is_invalid_state_and_the_first_stands(
    mini_app: FastAPI, mini_db: Path
) -> None:
    seed_proposal(mini_db, MINI_ROOT, "ORD-0012")
    owner = client_of(mini_app, OWNER, MINI_A)
    assert determine(owner, MINI_A, "ORD-0012", "ACCEPT_RULES").status_code == 201
    for answer in ("ACCEPT_RULES", "DEFER"):
        response = nothing_changed_by(
            mini_db, lambda a=answer: determine(owner, MINI_A, "ORD-0012", a)
        )
        assert_error(response, 409, "INVALID_STATE")
    with store_on(mini_db) as store:
        recorded = store.get_determination(MINI_A, "ORD-0012")
    assert recorded is not None and recorded.answer.value == "ACCEPT_RULES"


# --- AC-72: what does not await an answer ------------------------------------------


def test_ac72_a_finding_that_does_not_await_an_answer_is_409_invalid_state(
    mini_app: FastAPI, mini_db: Path
) -> None:
    owner_c = client_of(mini_app, OWNER, MINI_C)
    waiting = finding_of(owner_c, MINI_C, "ORD-0054")["findingId"]
    plan = plan_of(MINI_ROOT, "ORD-0050")
    further = plan.uncovered[0].finding_id
    open_exception = finding_of(owner_c, MINI_C, "ORD-0043")["findingId"]
    records = [
        f for f in all_pages(owner_c, f"/api/merchants/{MINI_C}/findings") if f["orderId"] is None
    ]
    assert records, "the merchant has merchant-level records"

    cases = {
        "a waiting entry": waiting,
        "a merchant-level entry": records[0]["findingId"],
        "a further finding": further,
        "an exception the policy does not send to a person": open_exception,
    }
    for key in cases.values():
        response = nothing_changed_by(
            mini_db, lambda k=key: determine(owner_c, MINI_C, k, "ACCEPT_RULES")
        )
        assert_error(response, 409, "INVALID_STATE")


def test_ac72_a_finding_already_determined_is_409_invalid_state(
    mini_app: FastAPI, mini_db: Path
) -> None:
    owner = client_of(mini_app, OWNER, MINI_A)
    assert determine(owner, MINI_A, "ORD-0012", "ACCEPT_RULES").status_code == 201
    assert_error(determine(owner, MINI_A, "ORD-0012", "ACCEPT_RULES"), 409, "INVALID_STATE")


def test_a_deferral_puts_the_decision_off_and_any_other_answer_ends_it(
    mini_app: FastAPI, mini_db: Path
) -> None:
    owner = client_of(mini_app, OWNER, MINI_B)
    key = pair_id(owner)
    assert determine(owner, MINI_B, key, "DEFER", "Waiting for the bank").status_code == 201
    again = nothing_changed_by(mini_db, lambda: determine(owner, MINI_B, key, "DEFER"))
    assert_error(again, 409, "INVALID_STATE")

    later = determine(owner, MINI_B, key, "ACCEPT_GATEWAY_LINK", "The bank confirmed it")

    assert later.status_code == 201, later.text
    assert later.json()["findingState"] == "PROPOSED"
    assert later.json()["proposal"]["state"] == "PROPOSED"
    standing = owner.get(f"/api/merchants/{MINI_B}/orders/ORD-0036").json()["determination"]
    assert (standing["answer"], standing["note"]) == (
        "ACCEPT_GATEWAY_LINK",
        "The bank confirmed it",
    )
    for answer in ("DEFER", "ACCEPT_OMS_LINK"):
        refused = nothing_changed_by(mini_db, lambda a=answer: determine(owner, MINI_B, key, a))
        assert_error(refused, 409, "INVALID_STATE")
    recorded = [
        e for e in audit_events(owner, MINI_B) if e["eventType"] == "DETERMINATION_RECORDED"
    ]
    assert [e["payload"]["answer"] for e in recorded] == ["DEFER", "ACCEPT_GATEWAY_LINK"]


def test_a_proposal_held_through_a_deferral_is_released_by_the_later_answer(
    mini_app: FastAPI, mini_db: Path
) -> None:
    pid = seed_proposal(mini_db, MINI_ROOT, "ORD-0012")
    owner = client_of(mini_app, OWNER, MINI_A)
    assert determine(owner, MINI_A, "ORD-0012", "DEFER").status_code == 201
    assert detail(owner, MINI_A, pid)["state"] == "DEFERRED"
    assert determine(owner, MINI_A, "ORD-0012", "ACCEPT_RULES").status_code == 201
    assert detail(owner, MINI_A, pid)["state"] == "PROPOSED"
    assert [p.proposal_id for p in proposals_in_store(mini_db, MINI_A)] == [pid]


# --- what the case shows of an answer ----------------------------------------------------------


def test_both_orders_of_a_pair_give_the_answer_with_its_note_and_who_gave_it(
    mini_app: FastAPI, mini_db: Path
) -> None:
    accountant = client_of(mini_app, ACCOUNTANT, MINI_B)
    key = pair_id(accountant)
    orders = [f"/api/merchants/{MINI_B}/orders/{order}" for order in ("ORD-0036", "ORD-0037")]
    assert [accountant.get(url).json()["determination"] for url in orders] == [None, None]

    note = "The bank statement names the first order"
    response = determine(accountant, MINI_B, key, "ACCEPT_GATEWAY_LINK", note)

    first, second = (accountant.get(url).json()["determination"] for url in orders)
    assert first == second
    assert first == {
        "answer": "ACCEPT_GATEWAY_LINK",
        "note": note,
        "displayName": user_of(mini_app, ACCOUNTANT, MINI_B)["displayName"],
        "role": ACCOUNTANT,
        "recordedAt": response.json()["recordedAt"],
    }
    (event,) = [
        e for e in audit_events(accountant, MINI_B) if e["eventType"] == "DETERMINATION_RECORDED"
    ]
    assert event["payload"]["note"] == note


def test_a_mislinked_pair_names_the_order_each_source_links(
    mini_app: FastAPI, mini_db: Path
) -> None:
    owner = client_of(mini_app, OWNER, MINI_B)
    conflict = finding_of(owner, MINI_B, "ORD-0036")["linkConflict"]
    assert {conflict["gatewayOrderId"], conflict["omsOrderId"]} == {"ORD-0036", "ORD-0037"}
    # the loss is placed on the order the merchant's own system links
    placed = finding_of(owner, MINI_B, "ORD-0036")
    assert placed["linkConflict"]["omsOrderId"] == "ORD-0036"
    assert (
        finding_of(client_of(mini_app, OWNER, MINI_A), MINI_A, "ORD-0012")["linkConflict"] is None
    )


@pytest.mark.parametrize("unknown", ["NO-SUCH-FINDING", "ORD-0001", "ORD-0036-nope"])
def test_ac72_a_finding_id_the_merchant_does_not_have_is_404(
    mini_app: FastAPI, mini_db: Path, unknown: str
) -> None:
    owner = client_of(mini_app, OWNER, MINI_A)
    response = nothing_changed_by(
        mini_db, lambda: determine(owner, MINI_A, unknown, "ACCEPT_RULES")
    )
    assert_error(response, 404, "NOT_FOUND")  # ORD-0001 is matched: it has no entry


@pytest.mark.parametrize(
    "body",
    [
        {"answer": "MAYBE", "note": "n"},
        {"answer": "ACCEPT_RULES"},
        {"answer": "ACCEPT_RULES", "note": "n" * 2001},
        {"note": "n"},
        {"answer": "ACCEPT_RULES", "note": "n", "extra": 1},
    ],
    ids=["unknown answer", "no note", "note too long", "no answer", "unknown field"],
)
def test_ac72_a_body_the_request_model_refuses_is_422(
    mini_app: FastAPI, mini_db: Path, body: dict[str, Any]
) -> None:
    seed_proposal(mini_db, MINI_ROOT, "ORD-0012")
    owner = client_of(mini_app, OWNER, MINI_A)
    response = nothing_changed_by(
        mini_db,
        lambda: owner.post(f"/api/merchants/{MINI_A}/findings/ORD-0012/determinations", json=body),
    )
    assert_error(response, 422, "VALIDATION_ERROR")
    assert "MAYBE" not in response.text and "n" * 2001 not in response.text


# --- AC-73 and AC-165: an answer that does not apply -------------------------------


@pytest.mark.parametrize(
    ("merchant", "finding", "role", "answer"),
    [
        (MINI_B, "ORD-0036", ACCOUNTANT, "ACCEPT_AGENT"),
        (MINI_A, "ORD-0012", OWNER, "ACCEPT_AGENT"),
        (MINI_B, "ORD-0036", ACCOUNTANT, "ACCEPT_RULES"),
        (MINI_A, "ORD-0012", OWNER, "ACCEPT_GATEWAY_LINK"),
        (MINI_A, "ORD-0012", OWNER, "ACCEPT_OMS_LINK"),
    ],
)
def test_ac73_an_answer_that_does_not_apply_is_422_before_anything_is_stored(
    mini_app: FastAPI, mini_db: Path, merchant: str, finding: str, role: str, answer: str
) -> None:
    client = client_of(mini_app, role, merchant)
    key = finding_of(client, merchant, finding)["findingId"]
    if merchant == MINI_A:
        seed_proposal(mini_db, MINI_ROOT, "ORD-0012")

    response = nothing_changed_by(mini_db, lambda: determine(client, merchant, key, answer))

    assert_error(response, 422, "VALIDATION_ERROR")
    assert response.json()["error"]["details"] == NOT_APPLY
    # nothing was written, so a valid answer can still be recorded afterwards
    valid = "ACCEPT_GATEWAY_LINK" if merchant == MINI_B else "ACCEPT_RULES"
    assert determine(client, merchant, key, valid).status_code == 201


def test_ac165_accept_agent_is_refused_on_the_route_whoever_sends_it(
    mini_app: FastAPI, mini_db: Path
) -> None:
    for role in (OWNER, SECOND):
        client = client_of(mini_app, role, MINI_A)
        response = nothing_changed_by(
            mini_db, lambda c=client: determine(c, MINI_A, "ORD-0012", "ACCEPT_AGENT")
        )
        assert_error(response, 422, "VALIDATION_ERROR")


# --- AC-74: releasing, creating and deferring --------------------------------------


SAME = (
    "findingIds",
    "components",
    "actionAmountVnd",
    "approvalRule",
    "draft",
    "journalLines",
    "referenceDates",
    "approvalRuleText",
    "createdAt",
)


ASKS_EN = "A determination must be recorded before the proposal can be approved."
ASKS_VI = "Cần ghi nhận một quyết định xác nhận trước khi đề xuất được phê duyệt."


@pytest.mark.parametrize(
    ("merchant", "order", "role"),
    [(MINI_A, "ORD-0012", OWNER), (MINI_C, "ORD-0050", ACCOUNTANT), (MINI_C, "ORD-0053", OWNER)],
)
def test_ac74_accept_rules_releases_the_held_proposal_with_the_same_id_and_contents(
    mini_app: FastAPI, mini_db: Path, merchant: str, order: str, role: str
) -> None:
    pid = seed_proposal(mini_db, MINI_ROOT, order)
    client = client_of(mini_app, role, merchant)
    key = finding_of(client, merchant, order)["findingId"]
    before = detail(client, merchant, pid)
    assert before["state"] == "NEEDS_DETERMINATION"

    response = determine(client, merchant, key, "ACCEPT_RULES")

    assert response.status_code == 201, response.text
    body = response.json()
    assert body["findingState"] == "PROPOSED"
    assert body["proposal"] == {"proposalId": pid, "state": "PROPOSED"}
    after = detail(client, merchant, pid)
    assert after["state"] == "PROPOSED"
    # Changed (draft follows the answer): everything stays but the draft, which no longer asks for
    # the determination just recorded; the rest of its words are the same
    unchanged = [f for f in SAME if f != "draft"]
    assert {f: after[f] for f in unchanged} == {f: before[f] for f in unchanged}
    for lang, line in (("en", ASKS_EN), ("vi", ASKS_VI)):
        assert line in before["draft"][lang] and line not in after["draft"][lang]
        assert after["draft"][lang] == before["draft"][lang].replace("\n" + line, "")
    assert [p.proposal_id for p in proposals_in_store(mini_db, merchant)] == [pid]  # none created


def test_ac74_accept_rules_on_a_finding_with_no_stored_proposal_creates_it_proposed(
    mini_app: FastAPI, mini_db: Path
) -> None:
    owner = client_of(mini_app, OWNER, MINI_A)
    key = finding_of(owner, MINI_A, "ORD-0017")["findingId"]
    assert proposals_in_store(mini_db, MINI_A) == ()

    response = determine(owner, MINI_A, key, "ACCEPT_RULES")

    assert response.status_code == 201, response.text
    body = response.json()
    assert body["findingState"] == "PROPOSED"
    assert body["proposal"]["state"] == "PROPOSED"
    created = detail(owner, MINI_A, body["proposal"]["proposalId"])
    assert created["state"] == "PROPOSED"
    assert created["components"] == ["REFUND_CUSTOMER", "BOOK_CORRECTION"]
    assert created["actionAmountVnd"] == 200_000  # one capture of 198,240 + its fee 1,760
    assert (created["approvalsRequired"], created["approvalRule"]) == (2, "CHANGES_BOOKS")
    assert created["findingIds"] == [key]
    assert len(proposals_in_store(mini_db, MINI_A)) == 1


def test_ac74_a_deferral_moves_the_held_proposal_to_deferred_and_creates_none(
    mini_app: FastAPI, mini_db: Path
) -> None:
    pid = seed_proposal(mini_db, MINI_ROOT, "ORD-0052")
    owner = client_of(mini_app, OWNER, MINI_C)

    response = determine(owner, MINI_C, "ORD-0052", "DEFER", "Waiting for the bank")

    assert response.status_code == 201, response.text
    body = response.json()
    assert body["findingState"] == "AWAITING_DETERMINATION"
    assert body["proposal"] == {"proposalId": pid, "state": "DEFERRED"}
    assert detail(owner, MINI_C, pid)["state"] == "DEFERRED"
    assert [p.proposal_id for p in proposals_in_store(mini_db, MINI_C)] == [pid]
    # a later approval or export of it is refused
    assert_error(approve(owner, MINI_C, pid), 409, "INVALID_STATE")
    assert_error(
        owner.post(f"/api/merchants/{MINI_C}/proposals/{pid}/export"), 409, "INVALID_STATE"
    )


def test_ac74_a_deferral_with_nothing_stored_creates_nothing_and_the_finding_still_awaits_one(
    mini_app: FastAPI, mini_db: Path
) -> None:
    owner = client_of(mini_app, OWNER, MINI_C)
    response = determine(owner, MINI_C, "ORD-0052", "DEFER")
    assert response.status_code == 201
    assert response.json()["findingState"] == "AWAITING_DETERMINATION"
    assert response.json()["proposal"] is None
    assert proposals_in_store(mini_db, MINI_C) == ()


# --- AC-75: a link answer creates the proposal in the same request ------------------


@pytest.mark.parametrize(
    ("answer", "components", "paid", "unpaid", "lines"),
    [
        (
            "ACCEPT_GATEWAY_LINK",
            ["LINK_CORRECTION", "BOOK_CORRECTION"],
            "ORD-0037",
            "ORD-0036",
            # Dr 131 on the confirmed unpaid order, Cr 131 on the paying one: the receipt booked on
            # ORD-0036 is moved to ORD-0037
            [("ORD-0036", "131", 150_000, 0), ("ORD-0037", "131", 0, 150_000)],
        ),
        ("ACCEPT_OMS_LINK", ["LINK_CORRECTION"], "ORD-0036", "ORD-0037", []),
    ],
)
def test_ac75_a_link_answer_creates_the_link_correction_proposal(
    mini_app: FastAPI,
    mini_db: Path,
    answer: str,
    components: list[str],
    paid: str,
    unpaid: str,
    lines: list[tuple[str, str, int, int]],
) -> None:
    accountant = client_of(mini_app, ACCOUNTANT, MINI_B)
    key = pair_id(accountant)
    assert proposals_in_store(mini_db, MINI_B) == ()  # nothing stored before the answer

    response = determine(accountant, MINI_B, key, answer)

    assert response.status_code == 201, response.text
    body = response.json()
    assert body["findingState"] == "PROPOSED"
    pid = body["proposal"]["proposalId"]
    assert body["proposal"]["state"] == "PROPOSED"
    proposal = detail(accountant, MINI_B, pid)
    assert proposal["components"] == components
    assert proposal["recipientKind"] == "INTERNAL"
    assert proposal["actionAmountVnd"] == 150_000
    assert (proposal["approvalsRequired"], proposal["approvalRule"]) == (2, "CHANGES_BOOKS")
    assert "CUSTOMER" not in (proposal["recipientKind"],)
    assert [
        (j["orderId"], j["account"], j["debitVnd"], j["creditVnd"])
        for j in proposal["journalLines"]
    ] == lines
    assert (
        f"the payment belongs to order {paid}, and order {unpaid} is confirmed unpaid"
        in (proposal["draft"]["en"])
    )
    # the detail of both orders names it
    for order in ("ORD-0036", "ORD-0037"):
        assert order_ref(accountant, MINI_B, order) == {"proposalId": pid, "state": "PROPOSED"}
    assert finding_of(accountant, MINI_B, key)["proposalId"] == pid
    assert [p.proposal_id for p in proposals_in_store(mini_db, MINI_B)] == [pid]


# --- AC-174: the order of refusals ---------------------------------------------------


def test_ac174_each_refusal_comes_before_the_next(mini_app: FastAPI, mini_db: Path) -> None:
    seed_proposal(mini_db, MINI_ROOT, "ORD-0012")
    path = f"/api/merchants/{MINI_A}/findings"
    bad_body = {"answer": "MAYBE"}
    good = {"answer": "ACCEPT_RULES", "note": "n"}

    # 401 before everything
    assert_error(
        anonymous(mini_app).post(f"{path}/NO-SUCH/determinations", json=bad_body),
        401,
        "NOT_SIGNED_IN",
    )
    # 403 FORBIDDEN_MERCHANT before the body is read
    stranger = client_of(mini_app, OWNER, MINI_C)
    assert_error(
        stranger.post(f"{path}/NO-SUCH/determinations", json=bad_body), 403, "FORBIDDEN_MERCHANT"
    )
    # 422 (body) before the 404
    owner = client_of(mini_app, OWNER, MINI_A)
    assert_error(
        owner.post(f"{path}/NO-SUCH/determinations", json=bad_body), 422, "VALIDATION_ERROR"
    )
    # 404 before 409 and before the answer is looked at
    unknown = owner.post(
        f"{path}/NO-SUCH/determinations", json={"answer": "ACCEPT_AGENT", "note": "n"}
    )
    assert_error(unknown, 404, "NOT_FOUND")
    # 409 (does not await an answer) before 422 (the answer does not apply)
    owner_c = client_of(mini_app, OWNER, MINI_C)
    waiting_id = finding_of(owner_c, MINI_C, "ORD-0054")["findingId"]
    waiting = owner_c.post(
        f"/api/merchants/{MINI_C}/findings/{waiting_id}/determinations",
        json={"answer": "ACCEPT_AGENT", "note": "n"},
    )
    assert_error(waiting, 409, "INVALID_STATE")
    # 422 (does not apply) before 403: the second approver, a link answer, a cause-pending order
    second = client_of(mini_app, SECOND, MINI_A)
    before = events_of_store(mini_db, MINI_A)
    inapplicable = second.post(
        f"{path}/ORD-0012/determinations", json={"answer": "ACCEPT_GATEWAY_LINK", "note": "n"}
    )
    assert_error(inapplicable, 422, "VALIDATION_ERROR")
    assert len(events_of_store(mini_db, MINI_A)) == len(before)  # no ACCESS_DENIED
    # 403 ROLE_NOT_ALLOWED last, with its one event
    refused = second.post(f"{path}/ORD-0012/determinations", json=good)
    assert_error(refused, 403, "ROLE_NOT_ALLOWED")
    assert len(events_of_store(mini_db, MINI_A)) == len(before) + 1


# --- AC-175: one transaction, two events ---------------------------------------------


def verify_trail(db: Path) -> str:
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        code = main(["audit", "verify", "--db", str(db)])
    assert code == 0, out.getvalue()
    return out.getvalue()


@pytest.mark.parametrize(
    ("merchant", "role", "order", "answer"),
    [
        (MINI_B, ACCOUNTANT, "ORD-0036", "ACCEPT_GATEWAY_LINK"),
        (MINI_A, OWNER, "ORD-0017", "ACCEPT_RULES"),
    ],
)
def test_ac175_the_persons_event_and_the_systems_event_follow_each_other(
    mini_app: FastAPI, mini_db: Path, merchant: str, role: str, order: str, answer: str
) -> None:
    client = client_of(mini_app, role, merchant)
    key = finding_of(client, merchant, order)["findingId"]
    user = user_of(mini_app, role, merchant)

    response = determine(client, merchant, key, answer)
    pid = response.json()["proposal"]["proposalId"]

    events = audit_events(client, merchant)
    (at,) = [i for i, e in enumerate(events) if e["eventType"] == "DETERMINATION_RECORDED"]
    person, system = events[at], events[at + 1]
    assert system["sequence"] == person["sequence"] + 1
    assert (person["actorKind"], person["actorId"], person["actorRole"]) == (
        "USER",
        user["userId"],
        role,
    )
    assert (person["subjectType"], person["subjectId"]) == ("FINDING", key)
    assert system["eventType"] == "PROPOSAL_CREATED"
    assert (
        system["actorKind"],
        system["actorId"],
        system["actorDisplayName"],
        system["actorRole"],
    ) == (
        "SYSTEM",
        "system",
        "System",
        None,
    )
    assert (system["subjectType"], system["subjectId"]) == ("PROPOSAL", pid)
    assert verify_trail(mini_db).startswith(f"AUDIT CHAIN OK: {len(events)} events")


# Changed (draft follows the answer): the person's event, then the system's rewording of the
# released draft, which no longer asks for the answer.
def test_ac175_a_determination_that_moves_a_held_proposal_writes_its_event_and_the_rewording(
    mini_app: FastAPI, mini_db: Path
) -> None:
    pid = seed_proposal(mini_db, MINI_ROOT, "ORD-0012")
    owner = client_of(mini_app, OWNER, MINI_A)
    before = len(audit_events(owner, MINI_A))
    determine(owner, MINI_A, "ORD-0012", "ACCEPT_RULES")
    events = audit_events(owner, MINI_A)
    assert [e["eventType"] for e in events[before:]] == [
        "DETERMINATION_RECORDED",
        "PROPOSAL_DRAFT_REWORDED",
    ]
    assert str(events[-2]["payload"]).count("PROPOSED") >= 1  # names the proposal it moved
    assert events[-1]["subjectId"] == pid and events[-1]["actorKind"] == "SYSTEM"


# --- AC-183: the pair is decided on one order ----------------------------------------


def test_ac183_the_stored_draft_does_not_depend_on_which_order_of_the_pair_is_read(
    mini_app: FastAPI, mini_db: Path
) -> None:
    accountant = client_of(mini_app, ACCOUNTANT, MINI_B)
    key = pair_id(accountant)
    assert (
        finding_of(accountant, MINI_B, key)["orderId"] == "ORD-0036"
    )  # the order that carries 150,000

    response = determine(accountant, MINI_B, key, "ACCEPT_GATEWAY_LINK")
    pid = response.json()["proposal"]["proposalId"]

    stored = detail(accountant, MINI_B, pid)
    decided_on_0036 = plan_of(MINI_ROOT, "ORD-0036", "ACCEPT_GATEWAY_LINK")
    decided_on_0037 = plan_of(MINI_ROOT, "ORD-0037", "ACCEPT_GATEWAY_LINK")
    assert stored["draft"]["en"] == decided_on_0036.draft_en
    assert stored["draft"]["en"] != decided_on_0037.draft_en  # the two drafts name different orders
    assert stored["draft"]["en"].startswith("Proposal for order ORD-0036")
    # and the same proposal and the same unchanged finding whichever order the reader opens
    for order in ("ORD-0036", "ORD-0037"):
        assert order_ref(accountant, MINI_B, order)["proposalId"] == pid
    assert stored["findingChangedSinceSnapshot"] is False


# --- AC-187: a proposal does not read as changed because a person answered ----------


@pytest.mark.parametrize(
    ("merchant", "order", "role", "required"),
    [
        (MINI_A, "ORD-0012", OWNER, 1),
        (MINI_C, "ORD-0050", OWNER, 1),
        (MINI_C, "ORD-0053", ACCOUNTANT, 1),
    ],
)
def test_ac187_a_held_proposal_released_by_an_answer_is_unchanged_and_approvable(
    mini_app: FastAPI, mini_db: Path, merchant: str, order: str, role: str, required: int
) -> None:
    pid = seed_proposal(mini_db, MINI_ROOT, order)
    client = client_of(mini_app, role, merchant)
    assert (
        detail(client, merchant, pid)["findingChangedSinceSnapshot"] is False
    )  # before the answer
    key = finding_of(client, merchant, order)["findingId"]

    assert determine(client, merchant, key, "ACCEPT_RULES").status_code == 201

    after = detail(client, merchant, pid)
    assert after["findingChangedSinceSnapshot"] is False
    result = approve(client, merchant, pid)
    assert result.status_code == 201, result.text
    assert result.json()["state"] == "APPROVED"
    assert after["approvalsRequired"] == required


def test_ac187_the_proposal_created_for_orders_0017_is_unchanged_and_approvable(
    mini_app: FastAPI, mini_db: Path
) -> None:
    owner = client_of(mini_app, OWNER, MINI_A)
    key = finding_of(owner, MINI_A, "ORD-0017")["findingId"]
    pid = determine(owner, MINI_A, key, "ACCEPT_RULES").json()["proposal"]["proposalId"]
    assert detail(owner, MINI_A, pid)["findingChangedSinceSnapshot"] is False
    first = approve(owner, MINI_A, pid)
    assert first.status_code == 201 and first.json()["state"] == "AWAITING_SECOND"


def test_ac187_the_pairs_proposal_is_unchanged_and_approvable_whichever_order_is_read(
    mini_app: FastAPI, mini_db: Path
) -> None:
    accountant = client_of(mini_app, ACCOUNTANT, MINI_B)
    key = pair_id(accountant)
    pid = determine(accountant, MINI_B, key, "ACCEPT_GATEWAY_LINK").json()["proposal"]["proposalId"]
    for order in ("ORD-0036", "ORD-0037"):
        assert order_ref(accountant, MINI_B, order)["proposalId"] == pid
        assert detail(accountant, MINI_B, pid)["findingChangedSinceSnapshot"] is False
    first = approve(accountant, MINI_B, pid)
    assert first.status_code == 201 and first.json()["state"] == "AWAITING_SECOND"
    second = approve(client_of(mini_app, OWNER, MINI_B), MINI_B, pid)
    assert second.status_code == 201 and second.json()["state"] == "APPROVED"


def test_ac187_a_deferred_proposal_reads_unchanged_and_stays_deferred(
    mini_app: FastAPI, mini_db: Path
) -> None:
    pid = seed_proposal(mini_db, MINI_ROOT, "ORD-0052")
    owner = client_of(mini_app, OWNER, MINI_C)
    assert determine(owner, MINI_C, "ORD-0052", "DEFER").status_code == 201
    body = detail(owner, MINI_C, pid)
    assert body["findingChangedSinceSnapshot"] is False
    assert body["state"] == "DEFERRED"


# --- AC-188: a store refusal of what the server built is a 500 with no store text ----


def test_ac188_an_invalid_input_from_the_new_store_function_is_a_500_with_no_store_text(
    mini_app: FastAPI, mini_db: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def refuse(*args: object, **kwargs: object) -> None:
        raise InvalidInput("approvals_required must be 1 or 2 (a hidden internal)")

    monkeypatch.setattr(WorkflowStore, "record_determination_and_propose", refuse, raising=False)
    client = signed_in(
        mini_app, user_of(mini_app, ACCOUNTANT, MINI_B)["userId"], raise_server_exceptions=False
    )
    key = pair_id(client)

    response = determine(client, MINI_B, key, "ACCEPT_GATEWAY_LINK")

    assert_error(response, 500, "INTERNAL")
    error = response.json()["error"]
    assert (error["message"], error["details"]) == ("Something went wrong.", None)
    assert "hidden internal" not in response.text


def test_ac69_a_note_is_recorded_and_not_answered_back(mini_app: FastAPI, mini_db: Path) -> None:
    accountant = client_of(mini_app, ACCOUNTANT, MINI_B)
    key = pair_id(accountant)
    note = "A note that must not come back"
    response = determine(accountant, MINI_B, key, "ACCEPT_GATEWAY_LINK", note)
    assert note not in response.text
    with store_on(mini_db) as store:
        recorded = store.get_determination(MINI_B, key)
    assert recorded is not None and recorded.note == note
    assert actor_for(mini_app, ACCOUNTANT, MINI_B).actor_id == recorded.user_id
