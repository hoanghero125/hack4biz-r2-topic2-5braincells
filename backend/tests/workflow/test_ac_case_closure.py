"""F20 and the F11 return: a case is followed from approval until it is closed.

Approved (or exported) -> sent, which a person confirms (nothing is sent by the system) -> closed. A
claim closes on a matching bank credit seen after it was sent, or when an approver writes a reason.
A reversal closes only when its four legs are done or not applicable. A return sends the case back
to drafting with a reason, and the preparer resubmits it as a new proposal. Every step writes one
audit event with its actor and time.
"""

from dataclasses import replace
from datetime import timedelta

import pytest

from mra.workflow import (
    AuditEventType,
    CaseStage,
    CloseBasis,
    ClosureKind,
    CreditSeen,
    Decision,
    InvalidInput,
    InvalidState,
    LegStatus,
    ProposalState,
    ReplyOutcome,
    RoleNotAllowed,
    WorkflowStore,
    case_stage,
)
from tests.workflow.conftest import Env
from tests.workflow.support import (
    ACCOUNTANT_A,
    AGENT,
    BANK,
    MERCHANT_A,
    OWNER_A,
    SECOND_A,
    START,
    SYSTEM,
    component,
    customer_component,
    make_state,
    n_events,
    new_proposal,
)

S = ProposalState
LEGS = ("CUSTOMER_REFUND", "FEES", "BOOKS", "CHARGEBACK")
CLAIM_AMOUNT = 418_460


def claim(store: WorkflowStore, *, subject: str = "F-CLAIM") -> str:
    """A claim of VND 418,460 to the carrier JNT, approved by one person."""
    made = store.create_proposal(
        MERCHANT_A,
        new_proposal(
            finding_ids=(subject,),
            components=(component(recipient_ref="JNT", amount_vnd=CLAIM_AMOUNT),),
            action_amount_vnd=CLAIM_AMOUNT,
            finding_snapshot={"finding_id": subject, "cause_code": "COD_NOT_REMITTED"},
        ),
        AGENT,
    )
    store.decide(MERCHANT_A, made.proposal_id, OWNER_A, Decision.APPROVE)
    return made.proposal_id


def reversal(store: WorkflowStore, *, subject: str = "F-REV") -> str:
    """A refund of a duplicate capture with its book entry, approved by two people."""
    made = store.create_proposal(
        MERCHANT_A,
        new_proposal(
            finding_ids=(subject,),
            components=(
                customer_component(amount_vnd=931_000),
                component(kind="BOOK_CORRECTION", recipient_kind="INTERNAL", changes_books=True),
            ),
            action_amount_vnd=931_000,
            finding_snapshot={"finding_id": subject, "cause_code": "DUPLICATE_CAPTURE"},
        ),
        AGENT,
    )
    store.decide(MERCHANT_A, made.proposal_id, OWNER_A, Decision.APPROVE)
    store.decide(MERCHANT_A, made.proposal_id, ACCOUNTANT_A, Decision.APPROVE)
    return made.proposal_id


def sent(store: WorkflowStore, pid: str) -> str:
    store.mark_sent(MERCHANT_A, pid, ACCOUNTANT_A)
    return pid


def credit(**changes: object) -> CreditSeen:
    base = CreditSeen("BL-9", CLAIM_AMOUNT, START.date() + timedelta(days=2))
    return replace(base, **changes)  # type: ignore[arg-type]


def last_event(store: WorkflowStore) -> tuple[AuditEventType, str, dict[str, object]]:
    event = store.audit_events(MERCHANT_A)[-1]
    return event.event_type, event.actor_id, event.payload


# --- the lifecycle the screens show ---------------------------------------------------------------


@pytest.mark.parametrize(
    ("state", "stage"),
    [
        (S.NEEDS_DETERMINATION, CaseStage.DRAFT),
        (S.REJECTED, CaseStage.DRAFT),
        (S.PROPOSED, CaseStage.AWAITING_APPROVAL),
        (S.AWAITING_SECOND, CaseStage.AWAITING_APPROVAL),
        (S.APPROVED, CaseStage.APPROVED),
        (S.EXPORTED, CaseStage.APPROVED),
        (S.SENT, CaseStage.SENT),
        (S.CLOSED, CaseStage.CLOSED),
        (S.SUPERSEDED, None),
        (S.DEFERRED, None),
    ],
)
def test_every_state_has_its_place_in_the_case_lifecycle(state: S, stage: CaseStage | None) -> None:
    assert case_stage(state) is stage


def test_the_store_keeps_the_kind_of_closing_from_the_cause_and_the_components(env: Env) -> None:
    store = env.store()
    assert store.get_proposal(MERCHANT_A, claim(store)).closure_kind is ClosureKind.CLAIM
    assert store.get_proposal(MERCHANT_A, reversal(store)).closure_kind is ClosureKind.REVERSAL
    other = store.create_proposal(
        MERCHANT_A, new_proposal(components=(component(kind="INTERNAL_REVIEW"),)), AGENT
    )
    assert other.closure_kind is ClosureKind.ACTION


# --- sent -----------------------------------------------------------------------------------------


@pytest.mark.parametrize("state", [S.APPROVED, S.EXPORTED])
def test_a_person_confirms_an_approved_case_was_sent(env: Env, state: S) -> None:
    store = env.store()
    pid = make_state(store, state).proposal_id
    env.clock.advance()
    after = store.mark_sent(MERCHANT_A, pid, ACCOUNTANT_A, "Gửi qua cổng hỗ trợ của hãng")
    assert after.state is S.SENT
    assert after.sent_at == env.clock.now
    assert after.sent_by == "Accountant A"
    kind, actor, payload = last_event(store)
    assert (kind, actor) == (AuditEventType.PROPOSAL_SENT, ACCOUNTANT_A.actor_id)
    assert payload == {"from_state": state.value, "note": "Gửi qua cổng hỗ trợ của hãng"}


@pytest.mark.parametrize(
    "state", [S.PROPOSED, S.AWAITING_SECOND, S.REJECTED, S.NEEDS_DETERMINATION, S.SUPERSEDED]
)
def test_a_case_that_is_not_approved_cannot_be_sent(env: Env, state: S) -> None:
    store = env.store()
    pid = make_state(store, state).proposal_id
    events = n_events(store)
    with pytest.raises(InvalidState):
        store.mark_sent(MERCHANT_A, pid, ACCOUNTANT_A)
    assert n_events(store) == events


@pytest.mark.parametrize("actor", [BANK, SYSTEM, AGENT])
def test_only_a_person_of_the_merchant_confirms_the_sending(env: Env, actor: object) -> None:
    store = env.store()
    pid = make_state(store, S.APPROVED).proposal_id
    with pytest.raises(RoleNotAllowed):
        store.mark_sent(MERCHANT_A, pid, actor)  # type: ignore[arg-type]
    assert store.get_proposal(MERCHANT_A, pid).state is S.APPROVED
    assert last_event(store)[0] is AuditEventType.ACCESS_DENIED


# --- the partner's reply, recorded by a person ------------------------------------------------


def test_a_person_records_the_partners_reply_with_a_note(env: Env) -> None:
    store = env.store()
    pid = sent(store, claim(store))
    env.clock.advance()
    after = store.record_reply(
        MERCHANT_A, pid, ACCOUNTANT_A, ReplyOutcome.ACCEPTED, "JNT xác nhận chuyển trong 5 ngày"
    )
    assert after.state is S.SENT
    (reply,) = after.replies
    assert (reply.outcome, reply.note, reply.display_name) == (
        ReplyOutcome.ACCEPTED,
        "JNT xác nhận chuyển trong 5 ngày",
        "Accountant A",
    )
    assert reply.recorded_at == env.clock.now
    assert last_event(store)[0] is AuditEventType.PARTNER_REPLY_RECORDED


def test_a_reply_needs_a_note_and_a_sent_case(env: Env) -> None:
    store = env.store()
    pid = claim(store)
    with pytest.raises(InvalidState):
        store.record_reply(MERCHANT_A, pid, ACCOUNTANT_A, ReplyOutcome.ACCEPTED, "Đồng ý")
    sent(store, pid)
    with pytest.raises(InvalidInput):
        store.record_reply(MERCHANT_A, pid, ACCOUNTANT_A, ReplyOutcome.DISPUTED, "  ")


# --- closing a claim ------------------------------------------------------------------------------


def test_a_matching_credit_seen_after_sending_closes_a_claim_by_itself(env: Env) -> None:
    store = env.store()
    pid = sent(store, claim(store))
    env.clock.advance()
    after = store.close_by_credit(MERCHANT_A, pid, SYSTEM, credit())
    assert after.state is S.CLOSED
    assert (after.close_basis, after.closing_credit_id) == (CloseBasis.BANK_CREDIT, "BL-9")
    assert after.closed_at == env.clock.now
    kind, actor, payload = last_event(store)
    assert (kind, actor) == (AuditEventType.PROPOSAL_CLOSED, SYSTEM.actor_id)
    assert payload["basis"] == "BANK_CREDIT"
    assert payload["statement_line_id"] == "BL-9"
    assert payload["amount_vnd"] == CLAIM_AMOUNT


@pytest.mark.parametrize(
    "seen",
    [
        credit(amount_vnd=CLAIM_AMOUNT - 1),
        credit(booking_date=START.date() - timedelta(days=1)),
    ],
    ids=["another_amount", "booked_before_sending"],
)
def test_a_credit_that_does_not_match_never_closes_a_claim(env: Env, seen: CreditSeen) -> None:
    store = env.store()
    pid = sent(store, claim(store))
    events = n_events(store)
    with pytest.raises(InvalidInput):
        store.close_by_credit(MERCHANT_A, pid, SYSTEM, seen)
    assert store.get_proposal(MERCHANT_A, pid).state is S.SENT
    assert n_events(store) == events


def test_one_credit_closes_one_claim_only(env: Env) -> None:
    store = env.store()
    first = sent(store, claim(store, subject="F-1"))
    second = sent(store, claim(store, subject="F-2"))
    store.close_by_credit(MERCHANT_A, first, SYSTEM, credit())
    with pytest.raises(InvalidInput):
        store.close_by_credit(MERCHANT_A, second, SYSTEM, credit())


def test_a_credit_closes_neither_an_unsent_claim_nor_a_reversal(env: Env) -> None:
    store = env.store()
    with pytest.raises(InvalidState):
        store.close_by_credit(MERCHANT_A, claim(store, subject="F-1"), SYSTEM, credit())
    with pytest.raises(InvalidState):
        store.close_by_credit(MERCHANT_A, sent(store, reversal(store)), SYSTEM, credit())


def test_an_approver_closes_a_claim_with_a_reason(env: Env) -> None:
    store = env.store()
    pid = sent(store, claim(store))
    after = store.close_case(MERCHANT_A, pid, SECOND_A, "Hãng đã bù trừ vào kỳ đối soát sau")
    assert after.state is S.CLOSED
    assert after.close_basis is CloseBasis.APPROVER
    assert (after.close_reason, after.closed_by) == (
        "Hãng đã bù trừ vào kỳ đối soát sau",
        "Second Approver A",
    )
    kind, actor, payload = last_event(store)
    assert (kind, actor) == (AuditEventType.PROPOSAL_CLOSED, SECOND_A.actor_id)
    assert payload["basis"] == "APPROVER"
    assert payload["reason"] == "Hãng đã bù trừ vào kỳ đối soát sau"


@pytest.mark.parametrize("reason", [None, "", "   "])
def test_closing_a_claim_without_a_reason_is_refused(env: Env, reason: str | None) -> None:
    store = env.store()
    pid = sent(store, claim(store))
    with pytest.raises(InvalidInput):
        store.close_case(MERCHANT_A, pid, OWNER_A, reason)
    assert store.get_proposal(MERCHANT_A, pid).state is S.SENT


def test_a_case_that_was_not_sent_cannot_be_closed(env: Env) -> None:
    store = env.store()
    with pytest.raises(InvalidState):
        store.close_case(MERCHANT_A, claim(store), OWNER_A, "Đã xong")


def test_a_closed_case_stays_closed(env: Env) -> None:
    store = env.store()
    pid = sent(store, claim(store))
    store.close_case(MERCHANT_A, pid, OWNER_A, "Đã nhận tiền")
    with pytest.raises(InvalidState):
        store.close_case(MERCHANT_A, pid, OWNER_A, "Lần nữa")
    with pytest.raises(InvalidState):
        store.mark_sent(MERCHANT_A, pid, ACCOUNTANT_A)


# --- closing a reversal ---------------------------------------------------------------------------


def test_a_reversal_starts_with_four_open_legs(env: Env) -> None:
    store = env.store()
    after = store.get_proposal(MERCHANT_A, sent(store, reversal(store)))
    assert after.legs == ()


def test_each_leg_records_who_and_when(env: Env) -> None:
    store = env.store()
    pid = sent(store, reversal(store))
    env.clock.advance()
    after = store.record_leg(MERCHANT_A, pid, ACCOUNTANT_A, "CUSTOMER_REFUND", LegStatus.DONE)
    (leg,) = after.legs
    assert (leg.leg, leg.status, leg.display_name, leg.recorded_at) == (
        "CUSTOMER_REFUND",
        LegStatus.DONE,
        "Accountant A",
        env.clock.now,
    )
    kind, actor, payload = last_event(store)
    assert (kind, actor) == (AuditEventType.LEG_RECORDED, ACCOUNTANT_A.actor_id)
    assert payload == {"leg": "CUSTOMER_REFUND", "status": "DONE", "note": None}


def test_a_reversal_with_an_open_leg_cannot_be_closed(env: Env) -> None:
    store = env.store()
    pid = sent(store, reversal(store))
    for leg in LEGS[:3]:
        store.record_leg(MERCHANT_A, pid, ACCOUNTANT_A, leg, LegStatus.DONE)
    with pytest.raises(InvalidState):
        store.close_case(MERCHANT_A, pid, OWNER_A, "Đã đủ")
    assert store.get_proposal(MERCHANT_A, pid).state is S.SENT


def test_a_reversal_closes_when_every_leg_is_done_or_not_applicable(env: Env) -> None:
    store = env.store()
    pid = sent(store, reversal(store))
    for leg in LEGS[:3]:
        store.record_leg(MERCHANT_A, pid, ACCOUNTANT_A, leg, LegStatus.DONE)
    store.record_leg(
        MERCHANT_A, pid, ACCOUNTANT_A, "CHARGEBACK", LegStatus.NOT_APPLICABLE, "Không phát sinh"
    )
    after = store.close_case(MERCHANT_A, pid, OWNER_A)
    assert after.state is S.CLOSED
    assert after.close_basis is CloseBasis.LEGS
    kind, _, payload = last_event(store)
    assert kind is AuditEventType.PROPOSAL_CLOSED
    assert payload["basis"] == "LEGS"


def test_the_latest_mark_of_a_leg_counts(env: Env) -> None:
    store = env.store()
    pid = sent(store, reversal(store))
    for leg in LEGS:
        store.record_leg(MERCHANT_A, pid, ACCOUNTANT_A, leg, LegStatus.DONE)
    store.record_leg(MERCHANT_A, pid, ACCOUNTANT_A, "FEES", LegStatus.OPEN, "Phí chưa hoàn")
    with pytest.raises(InvalidState):
        store.close_case(MERCHANT_A, pid, OWNER_A)


def test_an_approver_cannot_close_a_reversal_on_a_reason_alone(env: Env) -> None:
    store = env.store()
    pid = sent(store, reversal(store))
    with pytest.raises(InvalidState):
        store.close_case(MERCHANT_A, pid, OWNER_A, "Tôi chịu trách nhiệm")


def test_a_leg_is_refused_on_a_claim_and_an_unknown_leg_is_refused(env: Env) -> None:
    store = env.store()
    with pytest.raises(InvalidState):
        store.record_leg(
            MERCHANT_A, sent(store, claim(store)), ACCOUNTANT_A, "FEES", LegStatus.DONE
        )
    pid = sent(store, reversal(store))
    with pytest.raises(InvalidInput):
        store.record_leg(MERCHANT_A, pid, ACCOUNTANT_A, "TAX", LegStatus.DONE)


def test_legs_are_marked_only_while_the_case_is_sent(env: Env) -> None:
    store = env.store()
    with pytest.raises(InvalidState):
        store.record_leg(MERCHANT_A, reversal(store), ACCOUNTANT_A, "FEES", LegStatus.DONE)


# --- return and resubmit (F11) --------------------------------------------------------------------


def test_a_return_needs_a_reason_and_puts_the_case_back_to_drafting(env: Env) -> None:
    store = env.store()
    pid = make_state(store, S.PROPOSED).proposal_id
    with pytest.raises(InvalidInput):
        store.decide(MERCHANT_A, pid, OWNER_A, Decision.REJECT, " ")
    after = store.decide(MERCHANT_A, pid, OWNER_A, Decision.REJECT, "Thiếu chứng từ giao hàng")
    assert case_stage(after.state) is CaseStage.DRAFT


def test_the_preparer_resubmits_a_returned_case_as_a_new_proposal(env: Env) -> None:
    store = env.store()
    returned = make_state(store, S.REJECTED)
    again = new_proposal(
        finding_ids=returned.finding_ids, finding_snapshot={"finding_id": "F-STATE", "v": 2}
    )
    env.clock.advance()
    fresh = store.resubmit(MERCHANT_A, returned.proposal_id, again, ACCOUNTANT_A, "Đã bổ sung")
    assert fresh.state is S.PROPOSED
    assert fresh.proposal_id != returned.proposal_id
    assert fresh.approvals == ()
    assert store.get_proposal(MERCHANT_A, returned.proposal_id).state is S.SUPERSEDED
    types = [e.event_type for e in store.audit_events(MERCHANT_A)[-2:]]
    assert types == [AuditEventType.PROPOSAL_RESUBMITTED, AuditEventType.PROPOSAL_CREATED]
    resubmitted = store.audit_events(MERCHANT_A)[-2]
    assert resubmitted.payload == {"note": "Đã bổ sung", "new_proposal_id": fresh.proposal_id}


def test_only_a_returned_case_can_be_resubmitted_and_only_for_its_own_findings(env: Env) -> None:
    store = env.store()
    proposed = make_state(store, S.PROPOSED, subject="F-OPEN")
    with pytest.raises(InvalidState):
        store.resubmit(MERCHANT_A, proposed.proposal_id, new_proposal(), ACCOUNTANT_A)
    returned = make_state(store, S.REJECTED, subject="F-BACK")
    with pytest.raises(InvalidInput):
        store.resubmit(
            MERCHANT_A, returned.proposal_id, new_proposal(finding_ids=("F-ELSE",)), ACCOUNTANT_A
        )


# --- the schema change reaches a store made before it ---------------------------------------------


def test_a_store_made_before_case_closing_gains_the_new_columns(env: Env) -> None:
    import sqlite3

    conn = sqlite3.connect(env.path, isolation_level=None)
    conn.execute(
        "CREATE TABLE proposals (proposal_id TEXT PRIMARY KEY, merchant_id TEXT NOT NULL,"
        " state TEXT NOT NULL, components TEXT NOT NULL, action_amount_vnd INTEGER NOT NULL,"
        " changes_books INTEGER NOT NULL, approvals_required INTEGER NOT NULL,"
        " approval_rule TEXT NOT NULL, approval_rule_text TEXT NOT NULL,"
        " finding_snapshot TEXT NOT NULL, finding_snapshot_hash TEXT NOT NULL,"
        " draft_vi TEXT NOT NULL, draft_en TEXT NOT NULL, source TEXT NOT NULL,"
        " investigation_id TEXT, determination_subject TEXT, created_at TEXT NOT NULL,"
        " created_by_id TEXT NOT NULL, exported_at TEXT)"
    )
    conn.execute(
        "INSERT INTO proposals VALUES ('P-OLD', ?, 'EXPORTED',"
        ' \'[{"amount_vnd":931000,"changes_books":false,"kind":"REFUND_CUSTOMER",'
        '"owner_team":"Support","recipient_kind":"CUSTOMER","recipient_ref":null}]\','
        " 931000, 0, 1, 'SINGLE_APPROVAL', 'One', '{\"cause_code\":\"DUPLICATE_CAPTURE\"}',"
        " 'h', 'vi', 'en', 'DETERMINISTIC', NULL, NULL, ?, 'SYSTEM', ?)",
        (MERCHANT_A, START.isoformat(), START.isoformat()),
    )
    conn.execute(
        "CREATE TABLE proposal_findings (proposal_id TEXT NOT NULL, finding_id TEXT NOT NULL,"
        " position INTEGER NOT NULL, PRIMARY KEY (proposal_id, finding_id))"
    )
    conn.execute("INSERT INTO proposal_findings VALUES ('P-OLD', 'F-OLD', 0)")
    conn.close()
    store = env.store()
    old = store.get_proposal(MERCHANT_A, "P-OLD")
    assert old.closure_kind is ClosureKind.REVERSAL
    assert (old.sent_at, old.closed_at, old.legs) == (None, None, ())
    env.store()  # opening it again changes nothing
