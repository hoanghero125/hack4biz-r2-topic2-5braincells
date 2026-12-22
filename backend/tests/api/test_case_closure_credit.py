"""F20 on the mini data set: a sent claim closes by itself when a bank credit that matches it is
booked after it was sent, and never otherwise. The sandbox has no credit after its cut-off, so on
the data as delivered nothing closes; a copy with one more statement line proves the path.

The claim is ORD-0043's (MCH-C): cash on delivery the carrier JNT has not remitted, VND 383,000
(mini README). The added line is a credit from JNT for that amount, booked the day after sending.
"""

import shutil
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path

from mra.core.loader import load_dataset
from mra.core.params import DEFAULT_PARAMS
from mra.core.pipeline import run_merchant
from mra.core.records import MerchantId
from mra.proposals import close_claims_with_credit, new_proposal
from mra.workflow import (
    Actor,
    ActorKind,
    AuditEventType,
    CloseBasis,
    Decision,
    ProposalState,
    Role,
    WorkflowStore,
)
from tests.api.proposal_support import (
    MINI_C,
    MINI_ROOT,
    merchant_run,
    plan_of,
    run_create,
    run_id_of,
)
from tests.core.package_copy import edit_rows

ORDER = "ORD-0043"
CLAIMED = 383_000
SENT_AT = datetime(2026, 12, 21, 3, 0, tzinfo=UTC)  # 10:00 on 21 December in package time
OWNER_C = Actor(ActorKind.USER, "U-OWNER-C", "Owner C", Role.MERCHANT_OWNER, MINI_C)
ACCOUNTANT_C = Actor(ActorKind.USER, "U-ACC-C", "Accountant C", Role.MERCHANT_ACCOUNTANT, MINI_C)


def sent_claim(db: Path, finding_ids: tuple[str, ...] | None = None) -> str:
    """ORD-0043's claim stored from the policy's plan, approved, and confirmed sent on 21 Dec.
    `finding_ids` stores it as the claim of another case, for the same amount and carrier."""
    plan = plan_of(MINI_ROOT, ORDER)
    new = new_proposal(plan, merchant_run(MINI_ROOT, MINI_C), run_id_of(MINI_ROOT))
    if finding_ids is not None:
        new = replace(new, finding_ids=finding_ids)
    with WorkflowStore(db, clock=lambda: SENT_AT) as store:
        pid = store.create_proposal(MINI_C, new, OWNER_C).proposal_id
        store.decide(MINI_C, pid, OWNER_C, Decision.APPROVE)
        store.mark_sent(MINI_C, pid, ACCOUNTANT_C)
    return pid


def with_credit(dst: Path, amount: int, booked: str, payer: str = "JNT") -> Path:
    """A copy of mini with one more MCH-C statement line: a credit from `payer`."""
    shutil.copytree(MINI_ROOT, dst)

    def add(rows: list[list[str]]) -> list[list[str]]:
        header = rows[0]
        row = dict.fromkeys(header, "")
        row.update(
            {
                "statement_line_id": "BNK-9001",
                "merchant_id": MINI_C,
                "bank_name": "DEMO BANK C",
                "booking_date": booked,
                "value_date": booked,
                "amount_vnd": str(amount),
                "balance_after_vnd": "0",
                "counterparty": payer,
                "description": "CLAIM",
                "bank_ref": "BR-9001",
            }
        )
        return [*rows, [row[name] for name in header]]

    edit_rows(dst, "data/bank_statement.csv", add)
    return dst


def close_on(db: Path, root: Path) -> tuple[str, ...]:
    scope = load_dataset(root).scope(MerchantId(MINI_C))
    run = run_merchant(scope, DEFAULT_PARAMS)
    with WorkflowStore(db) as store:
        return close_claims_with_credit(store, scope.bank_lines, run)


def test_on_the_data_as_delivered_no_sent_claim_closes(tmp_path: Path) -> None:
    db = tmp_path / "w.sqlite3"
    pid = sent_claim(db)
    assert close_on(db, MINI_ROOT) == ()
    with WorkflowStore(db) as store:
        assert store.get_proposal(MINI_C, pid).state is ProposalState.SENT


def test_a_matching_credit_after_sending_closes_the_claim_with_the_system_as_actor(
    tmp_path: Path,
) -> None:
    db = tmp_path / "w.sqlite3"
    pid = sent_claim(db)
    root = with_credit(tmp_path / "pkg", CLAIMED, "2026-12-22")
    assert close_on(db, root) == (pid,)
    with WorkflowStore(db) as store:
        closed = store.get_proposal(MINI_C, pid)
        event = store.audit_events(MINI_C)[-1]
    assert closed.state is ProposalState.CLOSED
    assert (closed.close_basis, closed.closing_credit_id) == (CloseBasis.BANK_CREDIT, "BNK-9001")
    assert event.event_type is AuditEventType.PROPOSAL_CLOSED
    assert event.actor_kind is ActorKind.SYSTEM
    assert close_on(db, root) == ()  # a second pass changes nothing


def test_a_credit_for_another_amount_from_another_payer_or_before_sending_closes_nothing(
    tmp_path: Path,
) -> None:
    db = tmp_path / "w.sqlite3"
    sent_claim(db)
    assert close_on(db, with_credit(tmp_path / "a", CLAIMED - 1, "2026-12-22")) == ()
    assert close_on(db, with_credit(tmp_path / "b", CLAIMED, "2026-12-22", "GHN")) == ()
    assert close_on(db, with_credit(tmp_path / "c", CLAIMED, "2026-12-20")) == ()


def test_one_credit_that_two_sent_claims_fit_closes_neither(tmp_path: Path) -> None:
    db = tmp_path / "w.sqlite3"
    first = sent_claim(db)
    second = sent_claim(db, finding_ids=("F-ANOTHER-ORDER",))
    assert close_on(db, with_credit(tmp_path / "pkg", CLAIMED, "2026-12-22")) == ()
    with WorkflowStore(db) as store:
        states = [store.get_proposal(MINI_C, pid).state for pid in (first, second)]
    assert states == [ProposalState.SENT, ProposalState.SENT]


def test_the_creation_command_closes_a_matching_claim_and_says_so(tmp_path: Path) -> None:
    db = tmp_path / "w.sqlite3"
    sent_claim(db)
    run = run_create(with_credit(tmp_path / "pkg", CLAIMED, "2026-12-22"), db)
    assert "Closed 1 sent claims on a matching bank credit" in run.out.split("\n")
