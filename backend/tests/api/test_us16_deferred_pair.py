"""US-16 AC-3 on the mini set's mis-linked pair (ORD-0036 and ORD-0037 of MCH-B): recording `DEFER`
stores the answer, creates no proposal and leaves the finding waiting for a decision, marked as put
off; running the creation command afterwards creates nothing for the pair either.
"""

from pathlib import Path
from typing import Any

from fastapi import FastAPI
from fastapi.testclient import TestClient

from tests.api.proposal_support import (
    MINI_B,
    MINI_ROOT,
    OWNER,
    client_of,
    finding_of,
    findings_of,
    plan_of,
    proposals_in_store,
    run_create,
    store_on,
)

PAIR = ("ORD-0036", "ORD-0037")


def determine(client: TestClient, finding_id: str, answer: str) -> Any:
    return client.post(
        f"/api/merchants/{MINI_B}/findings/{finding_id}/determinations",
        json={"answer": answer, "note": "Waiting for the bank"},
    )


def pair_key(client: TestClient) -> str:
    key: str = finding_of(client, MINI_B, "ORD-0036")["findingId"]
    return key


def proposals_of_the_pair(db: Path, client: TestClient, key: str) -> list[str]:
    """The ids of every stored proposal of MCH-B that rests on the pair's finding or that an order
    of the pair names."""
    found = [p.proposal_id for p in proposals_in_store(db, MINI_B) if key in p.finding_ids]
    for order in PAIR:
        reference = client.get(f"/api/merchants/{MINI_B}/orders/{order}").json()["proposal"]
        if reference is not None:
            found.append(reference["proposalId"])
    return found


def test_us16_ac3_deferring_the_pair_answers_201_keeps_it_waiting_and_creates_no_proposal(
    mini_app: FastAPI, mini_db: Path
) -> None:
    owner = client_of(mini_app, OWNER, MINI_B)
    key = pair_key(owner)
    assert finding_of(owner, MINI_B, key)["state"] == "AWAITING_DETERMINATION"
    assert finding_of(owner, MINI_B, key)["deferred"] is False

    response = determine(owner, key, "DEFER")

    assert response.status_code == 201, response.text
    assert response.json()["findingState"] == "AWAITING_DETERMINATION"
    assert response.json()["proposal"] is None
    assert finding_of(owner, MINI_B, key)["state"] == "AWAITING_DETERMINATION"
    assert finding_of(owner, MINI_B, key)["deferred"] is True
    assert proposals_in_store(mini_db, MINI_B) == ()
    assert proposals_of_the_pair(mini_db, owner, key) == []


def test_us16_ac3_the_deferral_is_stored_as_the_answer_for_the_pair(
    mini_app: FastAPI, mini_db: Path
) -> None:
    owner = client_of(mini_app, OWNER, MINI_B)
    key = pair_key(owner)
    assert determine(owner, key, "DEFER").status_code == 201

    subject = plan_of(MINI_ROOT, "ORD-0036").determination_subject
    with store_on(mini_db) as store:
        recorded = store.get_determination(MINI_B, subject)
    assert recorded is not None and recorded.answer.value == "DEFER"


def test_us16_ac3_creating_proposals_again_afterwards_creates_nothing_for_the_pair(
    mini_app: FastAPI, mini_db: Path
) -> None:
    owner = client_of(mini_app, OWNER, MINI_B)
    key = pair_key(owner)
    assert determine(owner, key, "DEFER").status_code == 201

    run = run_create(MINI_ROOT, mini_db)

    assert run.code == 0, run.out + run.err
    assert proposals_of_the_pair(mini_db, owner, key) == []
    assert finding_of(owner, MINI_B, key)["state"] == "AWAITING_DETERMINATION"
    # the merchant's other findings did get their proposals, so the command did run
    assert proposals_in_store(mini_db, MINI_B) != ()
    for entry in findings_of(owner, MINI_B):
        if entry["orderId"] in PAIR:
            assert entry["proposalId"] is None


def test_us16_ac3_a_second_creation_run_still_creates_nothing_for_the_pair(
    mini_app: FastAPI, mini_db: Path
) -> None:
    owner = client_of(mini_app, OWNER, MINI_B)
    key = pair_key(owner)
    assert determine(owner, key, "DEFER").status_code == 201
    assert run_create(MINI_ROOT, mini_db).code == 0
    stored_after_first = [p.proposal_id for p in proposals_in_store(mini_db, MINI_B)]

    assert run_create(MINI_ROOT, mini_db).code == 0

    assert [p.proposal_id for p in proposals_in_store(mini_db, MINI_B)] == stored_after_first
    assert proposals_of_the_pair(mini_db, owner, key) == []
