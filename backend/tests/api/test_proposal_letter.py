"""The letter on the proposal detail: null when nothing leaves the company and in a list; the AI's
draft when its amounts are the proposal's, else the rules' letter; once the proposal is approved,
the closing sentence is taken off and the approval's place in the trail is given."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from fastapi import FastAPI

from tests.api.investigation_support import full_result, run_id_of, store_cases
from tests.api.proposal_support import (
    MINI_A,
    MINI_B,
    MINI_C,
    MINI_ROOT,
    OWNER,
    SECOND,
    approve,
    audit_events,
    client_of,
    seed_proposal,
)
from tests.api.support import Json
from tests.workflow.investigation_support import case, case_run, inv, rules_only_inv

COD = "ORD-0043"  # J&T Express owes 383,000, merchant C
DOUBLE = "ORD-0008"  # charged twice, 300,000 to refund, merchant A
FEE_GAP = "ORD-0010"  # a fee the books do not carry: an entry, no letter
CLOSING = "Nội dung này chờ người có thẩm quyền duyệt."


def money(reference: str, value: int) -> dict[str, object]:
    record, field = reference.split(".")
    return {
        "reference": reference,
        "record_id": record,
        "table": "shipments",
        "sources": [record],
        "field": field,
        "value": value,
        "value_type": "vnd",
        "names_record": False,
        "labels": [],
    }


def drafted(
    app: FastAPI,
    order: str,
    recipient: str,
    value: int,
    vi: str = "JNT",
    en: str = "JNT",
    **run: Any,
) -> Any:
    """A case shown live whose draft to `recipient`, greeted as `vi` and `en`, names one amount,
    `value`."""
    result = full_result(order)
    result["proposed_action"]["recipient"] = recipient
    result["proposed_action"]["draft"] = {
        "vi": f"Kính gửi {vi}, đề nghị chuyển khoản net {{{{T-1.amount_vnd}}}}. {CLOSING}",
        "en": f"To {en}: please remit {{{{T-1.amount_vnd}}}}. This message waits for a person's "
        "approval.",
    }
    new = inv(
        investigation_id="inv-letterlive01",
        order_id=order,
        result=result,
        facts=(money("T-1.amount_vnd", value),),
    )
    return case(order_id=order, run_id=run_id_of(app), runs=(case_run(new=new, **run),))


def proposal(app: FastAPI, merchant: str, proposal_id: str) -> Json:
    response = client_of(app, OWNER, merchant).get(
        f"/api/merchants/{merchant}/proposals/{proposal_id}"
    )
    assert response.status_code == 200
    body: Json = response.json()
    return body


def test_a_proposal_that_stays_in_the_company_has_no_letter(
    mini_app: FastAPI, mini_db: Path
) -> None:
    proposal_id = seed_proposal(mini_db, MINI_ROOT, FEE_GAP)
    assert proposal(mini_app, MINI_A, proposal_id)["letter"] is None


def test_a_list_of_proposals_leaves_the_letters_out(mini_app: FastAPI, mini_db: Path) -> None:
    seed_proposal(mini_db, MINI_ROOT, COD)
    page = client_of(mini_app, OWNER, MINI_C).get(f"/api/merchants/{MINI_C}/proposals").json()
    assert [p["letter"] for p in page["data"]] == [None]


def test_the_ai_draft_is_the_letter_when_its_amount_is_the_proposals(
    mini_app: FastAPI, mini_db: Path
) -> None:
    store_cases(mini_db, MINI_C, drafted(mini_app, COD, "CARRIER", 383_000))
    letter = proposal(mini_app, MINI_C, seed_proposal(mini_db, MINI_ROOT, COD))["letter"]
    assert (letter["source"], letter["recipientKind"]) == ("LIVE", "CARRIER")
    assert letter["recipient"] == {"vi": "J&T Express", "en": "J&T Express"}
    # in the product's words, with the marker left for the page to fill, and still waiting
    assert letter["body"]["vi"] == (
        "Kính gửi J&T Express, đề nghị chuyển khoản thực nhận {{T-1.amount_vnd}}. " + CLOSING
    )
    assert "T-1.amount_vnd" in {r["reference"] for r in letter["references"]}
    assert letter["auditCode"] is None
    rows = {row["kind"]: row["value"]["vi"] for row in letter["details"]}
    assert (rows["WAYBILL"], rows["AMOUNT"]) == ("TRK-0001", "383.000 ₫")


def test_an_ai_draft_that_says_only_what_the_partner_is_greets_it_by_name(
    mini_app: FastAPI, mini_db: Path
) -> None:
    written = drafted(mini_app, COD, "CARRIER", 383_000, vi="đơn vị vận chuyển", en="the carrier")
    store_cases(mini_db, MINI_C, written)
    body = proposal(mini_app, MINI_C, seed_proposal(mini_db, MINI_ROOT, COD))["letter"]["body"]
    assert body["vi"].startswith("Kính gửi J&T Express, đề nghị")
    assert body["en"].startswith("To J&T Express: please remit")


def test_a_letter_to_the_customer_keeps_the_greeting_it_was_written_with(
    mini_app: FastAPI, mini_db: Path
) -> None:
    written = drafted(mini_app, DOUBLE, "CUSTOMER", 300_000, vi="Quý khách", en="our customer")
    store_cases(mini_db, MINI_A, written)
    body = proposal(mini_app, MINI_A, seed_proposal(mini_db, MINI_ROOT, DOUBLE))["letter"]["body"]
    assert body["vi"].startswith("Kính gửi Quý khách, ")
    assert body["en"].startswith("To our customer: ")


def test_the_rules_write_the_letter_when_the_draft_names_another_amount_or_recipient(
    mini_app: FastAPI, mini_db: Path
) -> None:
    proposal_id = seed_proposal(mini_db, MINI_ROOT, COD)
    # the cash collected, not the net that is owed
    store_cases(mini_db, MINI_C, drafted(mini_app, COD, "CARRIER", 400_000))
    letter = proposal(mini_app, MINI_C, proposal_id)["letter"]
    assert (letter["source"], letter["references"]) == ("DETERMINISTIC", [])
    assert letter["body"]["vi"].startswith("Kính gửi J&T Express,\n\nVận đơn TRK-0001")
    store_cases(mini_db, MINI_C, drafted(mini_app, COD, "PROVIDER", 383_000))
    assert proposal(mini_app, MINI_C, proposal_id)["letter"]["source"] == "DETERMINISTIC"


def test_the_rules_write_the_letter_with_no_answer_or_the_rules_own_answer(
    mini_app: FastAPI, mini_db: Path
) -> None:
    proposal_id = seed_proposal(mini_db, MINI_ROOT, COD)
    alone = proposal(mini_app, MINI_C, proposal_id)["letter"]
    assert alone["source"] == "DETERMINISTIC"
    stand_in = rules_only_inv(order_id=COD, result=full_result(COD))
    store_cases(
        mini_db,
        MINI_C,
        case(
            order_id=COD,
            run_id=run_id_of(mini_app),
            shown="RULES_ONLY",
            agreement="NOT_RUN",
            runs=(case_run(new=stand_in, agreement="NOT_RUN"),),
        ),
    )
    assert proposal(mini_app, MINI_C, proposal_id)["letter"] == alone


def test_an_approved_letter_drops_its_closing_and_names_the_approval_in_the_trail(
    mini_app: FastAPI, mini_db: Path
) -> None:
    store_cases(mini_db, MINI_C, drafted(mini_app, COD, "CARRIER", 383_000))
    proposal_id = seed_proposal(mini_db, MINI_ROOT, COD)
    owner = client_of(mini_app, OWNER, MINI_C)
    assert approve(owner, MINI_C, proposal_id).status_code == 201
    letter = proposal(mini_app, MINI_C, proposal_id)["letter"]
    assert letter["body"]["vi"].endswith("{{T-1.amount_vnd}}.")
    assert letter["body"]["en"].endswith("{{T-1.amount_vnd}}.")
    (granted,) = [e for e in audit_events(owner, MINI_C) if e["eventType"] == "APPROVAL_GRANTED"]
    assert letter["auditCode"] == f"{granted['sequence']}:{granted['hash']}"
    # a step after the approval answers with the same letter
    sent = owner.post(f"/api/merchants/{MINI_C}/proposals/{proposal_id}/sent", json={})
    assert sent.status_code == 200 and sent.json()["letter"] == letter


def test_a_later_answer_does_not_change_a_letter_someone_has_approved(
    mini_app: FastAPI, mini_db: Path
) -> None:
    """What was approved is what is printed: an AI run after the approval leaves the letter alone,
    and where two people approve, both approve the same one."""
    claim, refund = (seed_proposal(mini_db, MINI_ROOT, order) for order in (COD, DOUBLE))
    for merchant, proposal_id in ((MINI_C, claim), (MINI_A, refund)):
        assert approve(client_of(mini_app, OWNER, merchant), merchant, proposal_id).is_success
    before = [proposal(mini_app, m, p)["letter"] for m, p in ((MINI_C, claim), (MINI_A, refund))]
    store_cases(mini_db, MINI_C, drafted(mini_app, COD, "CARRIER", 383_000))
    store_cases(mini_db, MINI_A, drafted(mini_app, DOUBLE, "CUSTOMER", 300_000))
    assert [letter["source"] for letter in before] == ["DETERMINISTIC", "DETERMINISTIC"]
    assert proposal(mini_app, MINI_C, claim)["letter"] == before[0]
    assert proposal(mini_app, MINI_A, refund)["letter"] == before[1]
    second = client_of(mini_app, SECOND, MINI_A)
    assert approve(second, MINI_A, refund).is_success
    done = proposal(mini_app, MINI_A, refund)["letter"]
    assert done["body"] == before[1]["body"] and done["auditCode"] is not None


def test_an_open_proposal_takes_the_newest_answer(mini_app: FastAPI, mini_db: Path) -> None:
    refund = seed_proposal(mini_db, MINI_ROOT, DOUBLE)
    assert proposal(mini_app, MINI_A, refund)["letter"]["source"] == "DETERMINISTIC"
    store_cases(mini_db, MINI_A, drafted(mini_app, DOUBLE, "CUSTOMER", 300_000))
    assert proposal(mini_app, MINI_A, refund)["letter"]["source"] == "LIVE"


def test_a_letter_that_waits_for_a_second_approval_is_not_approved_yet(
    mini_app: FastAPI, mini_db: Path
) -> None:
    proposal_id = seed_proposal(mini_db, MINI_ROOT, DOUBLE)
    owner = client_of(mini_app, OWNER, MINI_A)
    assert approve(owner, MINI_A, proposal_id).status_code == 201
    first = proposal(mini_app, MINI_A, proposal_id)
    assert first["state"] == "AWAITING_SECOND" and first["letter"]["auditCode"] is None
    assert first["letter"]["recipient"]["vi"] == f"khách hàng của đơn {DOUBLE}"
    second = client_of(mini_app, SECOND, MINI_A)
    assert approve(second, MINI_A, proposal_id).status_code == 201
    done = proposal(mini_app, MINI_A, proposal_id)["letter"]
    last = [e for e in audit_events(owner, MINI_A) if e["eventType"] == "APPROVAL_GRANTED"][-1]
    assert done["auditCode"] == f"{last['sequence']}:{last['hash']}"


def test_an_assumed_card_rail_figure_keeps_its_label_on_the_letter(
    mini_app: FastAPI, mini_db: Path
) -> None:
    letter = proposal(mini_app, MINI_C, seed_proposal(mini_db, MINI_ROOT, "ORD-0048"))["letter"]
    assert letter["labels"] == ["ASSUMED_CARD_RAIL"]
    plain = proposal(mini_app, MINI_B, seed_proposal(mini_db, MINI_ROOT, "ORD-0038"))["letter"]
    assert plain["labels"] == []


DISPUTE = "ORD-0046"  # a card dispute debited 350,000 on 6 October, merchant C


def disputed(app: FastAPI, sentence: Json) -> Any:
    """A dispute's case shown live, stored when its reference date was the bank's deadline."""
    result = full_result(DISPUTE)
    result["proposed_action"]["recipient"] = "PROVIDER"
    result["proposed_action"]["draft"] = {
        "vi": f"Kính gửi bên thanh toán, chúng tôi phản đối khoản {{{{T-1.amount_vnd}}}}."
        f"{sentence['vi']}",
        "en": f"To the provider: we contest {{{{T-1.amount_vnd}}}}.{sentence['en']}",
    }
    new = inv(
        investigation_id="inv-letterlive02",
        order_id=DISPUTE,
        result=result,
        facts=(money("T-1.amount_vnd", 350_000),),
    )
    return case(
        order_id=DISPUTE,
        run_id=run_id_of(app),
        runs=(case_run(new=new),),
        finding_facts={"action_amount_vnd": 350_000, "reference_deadline": "2027-01-13"},
    )


def test_a_dispute_letter_gives_the_bank_no_date_the_rules_only_estimate(
    mini_app: FastAPI, mini_db: Path
) -> None:
    proposal_id = seed_proposal(mini_db, MINI_ROOT, DISPUTE)
    store_cases(mini_db, MINI_C, disputed(mini_app, {"vi": "", "en": ""}))
    assert proposal(mini_app, MINI_C, proposal_id)["letter"]["source"] == "LIVE"
    named = {
        "vi": " Chúng tôi sẽ gửi chứng từ trước {{finding.reference_deadline}}.",
        "en": " We will send the documents before {{finding.reference_deadline}}.",
    }
    store_cases(mini_db, MINI_C, disputed(mini_app, named))
    letter = proposal(mini_app, MINI_C, proposal_id)["letter"]
    assert letter["source"] == "DETERMINISTIC"
    assert "gửi kèm chứng từ bán hàng" in letter["body"]["vi"]
    assert "2027" not in letter["body"]["vi"]


def test_a_stored_answer_names_the_reference_date_the_rules_give_now(
    mini_app: FastAPI, mini_db: Path
) -> None:
    store_cases(mini_db, MINI_C, disputed(mini_app, {"vi": "", "en": ""}))
    body = (
        client_of(mini_app, OWNER, MINI_C)
        .get(f"/api/merchants/{MINI_C}/investigations/inv-letterlive02")
        .json()
    )
    values = {r["reference"]: r["value"] for r in body["references"]}
    assert values["finding.reference_deadline"] == "2026-10-13"
