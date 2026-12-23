"""AC-42 to AC-47, AC-51 to AC-55, AC-92, AC-93, AC-95, AC-100, AC-131, AC-157 to AC-160 and
AC-184 to AC-186 and AC-194: the creation command `mra proposals create`.

The command runs in this process over the mini data set (and over the organisers' package, where the
tests skip without it), always with its own `--data` and `--db`. The figures are worked out from the
mini README and the action policy: of the 55 mini orders, 19 are matched and 7 wait (ORD-0015,
ORD-0028 to ORD-0031, ORD-0045, ORD-0054); of the 29 that carry a plan, ORD-0036 and ORD-0037 are
one mis-linked payment whose plan changes with the answer (nothing is stored before it, and the
pair counts once as awaiting an answer), and ORD-0017 holds a refund and a second finding (the
store refuses to hold it before an answer); that leaves 26 proposals, of which ORD-0012, ORD-0050,
ORD-0052 and ORD-0053 are held in NEEDS_DETERMINATION.
"""

import hashlib
import json
import re
from collections import Counter
from collections.abc import Callable
from pathlib import Path
from typing import Any, cast

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from mra.core.params import DEFAULT_PARAMS
from mra.core.pipeline import run_merchant
from mra.core.policy import ProposalPlan, decide
from mra.core.records import MerchantId
from mra.workflow import DeterminationAnswer, WorkflowStore, verify_file
from mra.workflow.db import canonical_json, sha256_hex
from tests.api.proposal_support import (
    ACCOUNTANT,
    MINI_A,
    MINI_B,
    MINI_C,
    MINI_ROOT,
    OWNER,
    SECOND,
    CommandRun,
    Report,
    actor_for,
    approve,
    build_app,
    changed_copy,
    client_of,
    finding_of,
    findings_of,
    orphan_copy,
    record_answer,
    report_of,
    run_create,
    run_id_of,
    store_on,
    subprocess_create,
    user_of,
)
from tests.api.route_support import db_rows, db_state, meta_of
from tests.api.support import all_pages, assert_error, signed_in
from tests.core.causes_support import mini_dataset
from tests.workflow.support import drop_all_triggers, without_triggers

SHA256_OF_THE_BASELINE_ASSESSMENT = (
    "c4df0f955700b8bb788d4708ce24b7620667c084235e4b13bf6070624913e67e"
)

# The mini orders that get a proposal from the command, by merchant (README and the policy).
CREATED = {
    MINI_A: [
        "ORD-0008",
        "ORD-0009",
        "ORD-0010",
        "ORD-0011",
        "ORD-0012",
        "ORD-0013",
        "ORD-0014",
        "ORD-0016",
        "ORD-0018",
        "ORD-0019",
        "ORD-0024",
    ],
    MINI_B: ["ORD-0032", "ORD-0033", "ORD-0038", "ORD-0039", "ORD-0040", "ORD-0041", "ORD-0042"],
    MINI_C: [
        "ORD-0043",
        "ORD-0046",
        "ORD-0048",
        "ORD-0049",
        "ORD-0050",
        "ORD-0051",
        "ORD-0052",
        "ORD-0053",
    ],
}
HELD = {"ORD-0012", "ORD-0050", "ORD-0052", "ORD-0053"}  # a person must look at them first
WAITING = ["ORD-0015", "ORD-0028", "ORD-0029", "ORD-0030", "ORD-0031", "ORD-0045", "ORD-0054"]
NO_PROPOSAL_YET = ["ORD-0017", "ORD-0036", "ORD-0037", "ORD-0001", *WAITING]


def created_run(db: Path, root: Path = MINI_ROOT) -> Report:
    run = run_create(root, db)
    assert run.code == 0, run.out + run.err
    return report_of(run.out)


def proposals_by_order(app: FastAPI, merchant: str) -> dict[str, str]:
    """The proposal each primary finding entry of a merchant names, by its deciding order."""
    owner = client_of(app, OWNER, merchant)
    return {
        f["orderId"]: f["proposalId"]
        for f in findings_of(owner, merchant)
        if f["isPrimary"] and f["orderId"] and f["proposalId"]
    }


def stored(db: Path, merchant: str) -> list[Any]:
    with store_on(db) as store:
        return list(store.list_proposals(merchant))


def event_types(db: Path, merchant: str) -> list[str]:
    with store_on(db) as store:
        return [e.event_type.value for e in store.audit_events(merchant)]


def determine(client: TestClient, merchant: str, finding: str, answer: str) -> Any:
    return client.post(
        f"/api/merchants/{merchant}/findings/{finding}/determinations",
        json={"answer": answer, "note": "n"},
    )


# --- AC-157, AC-42, AC-47: what the first run prints and stores -------------------


def test_ac157_the_first_run_prints_exactly_the_eight_lines_with_the_counts_of_mini(
    mini_db: Path,
) -> None:
    run = run_create(MINI_ROOT, mini_db)
    assert run.code == 0, run.out + run.err
    assert run.err == ""
    lines = run.out.rstrip("\n").split("\n")
    assert len(lines) == 8, lines
    report = report_of(run.out)
    assert re.fullmatch(r"Run [0-9a-f]{16}: 3 merchants", lines[0])
    assert lines[1] == "Created 26 proposals, 4 of them held for a determination"
    assert lines[2] == (
        "Superseded 0 proposals whose finding changed or is no longer found (0 of them replaced)"
    )
    assert lines[3] == "Already stored and unchanged: 0"
    assert lines[4] == "Not stored: 7 waits, 2 awaiting a person's answer, 0 deferred"
    assert lines[5] == "Closed 0 sent claims on a matching bank credit"
    assert lines[6] == "Reworded the draft of 0 proposals awaiting a decision"
    assert lines[7] == "Refused: 0"
    assert report.merchants == 3


def test_ac42_every_plan_the_policy_decides_is_stored_once_and_nothing_else(
    mini_app: FastAPI, mini_db: Path
) -> None:
    created_run(mini_db)
    for merchant, orders in CREATED.items():
        held = {
            p.proposal_id
            for p in stored(mini_db, merchant)
            if p.state.value == "NEEDS_DETERMINATION"
        }
        by_order = proposals_by_order(mini_app, merchant)
        assert sorted(by_order) == orders, merchant
        assert len(stored(mini_db, merchant)) == len(orders)
        assert {o for o, p in by_order.items() if p in held} == HELD & set(orders)
    assert sum(len(stored(mini_db, m)) for m in CREATED) == 26


@pytest.mark.parametrize("order", NO_PROPOSAL_YET)
def test_ac45_no_proposal_for_a_wait_a_matched_order_or_what_awaits_an_answer(
    mini_app: FastAPI, mini_db: Path, order: str
) -> None:
    created_run(mini_db)
    number = int(order[4:])  # MCH-A has ORD-0001 to ORD-0026, MCH-B to ORD-0042, MCH-C the rest
    merchant = MINI_A if number <= 26 else MINI_B if number <= 42 else MINI_C
    covered = {pid for p in stored(mini_db, merchant) for pid in p.finding_ids}
    owner = client_of(mini_app, OWNER, merchant)
    detail = owner.get(f"/api/merchants/{merchant}/orders/{order}").json()
    assert detail["proposal"] is None
    assert not covered & {f["findingId"] for f in detail["findings"]}


def test_ac46_nothing_is_stored_for_the_pair_before_an_answer_from_either_order(
    mini_app: FastAPI, mini_db: Path
) -> None:
    created_run(mini_db)
    assert stored(mini_db, MINI_B) != []  # other findings of the merchant are stored
    key = finding_of(client_of(mini_app, OWNER, MINI_B), MINI_B, "ORD-0036")["findingId"]
    assert not [p for p in stored(mini_db, MINI_B) if key in p.finding_ids]
    owner = client_of(mini_app, OWNER, MINI_B)
    for order in ("ORD-0036", "ORD-0037"):
        assert owner.get(f"/api/merchants/{MINI_B}/orders/{order}").json()["proposal"] is None


def test_ac47_a_plan_without_a_customer_component_is_held_and_one_with_is_awaiting_an_answer(
    mini_app: FastAPI, mini_db: Path
) -> None:
    report = created_run(mini_db)
    assert (report.held, report.awaiting, report.refused) == (4, 2, 0)
    states: dict[str, str] = {}
    for merchant in CREATED:
        by_order = proposals_by_order(mini_app, merchant)
        by_state = {p.proposal_id: p.state.value for p in stored(mini_db, merchant)}
        states |= {order: by_state[pid] for order, pid in by_order.items()}
    assert {o for o, s in states.items() if s == "NEEDS_DETERMINATION"} == HELD
    assert {s for o, s in states.items() if o not in HELD} == {"PROPOSED"}


# --- AC-43: running it again writes nothing ---------------------------------------


def test_ac43_a_second_run_stores_nothing_and_writes_no_event(mini_db: Path) -> None:
    created_run(mini_db)
    state, rows = db_state(mini_db), db_rows(mini_db)

    again = run_create(MINI_ROOT, mini_db)

    assert again.code == 0, again.out + again.err
    lines = again.out.rstrip("\n").split("\n")
    assert lines[1] == "Created 0 proposals, 0 of them held for a determination"
    assert lines[2].startswith("Superseded 0 proposals")
    assert lines[3] == "Already stored and unchanged: 26"
    assert lines[4] == "Not stored: 7 waits, 2 awaiting a person's answer, 0 deferred"
    assert lines[5] == "Closed 0 sent claims on a matching bank credit"
    assert lines[6] == "Reworded the draft of 0 proposals awaiting a decision"
    assert lines[7] == "Refused: 0"
    assert db_state(mini_db) == state
    assert db_rows(mini_db) == rows


# --- AC-44: what a created proposal rests on --------------------------------------


SNAPSHOT_KEYS = {
    "rules_version",
    "run_id",
    "cause_code",
    "subject",
    "finding_ids",
    "order_ids",
    "orders",
    "evidence",
    "components",
    "action_amount_vnd",
    "approval",
    "journal_lines",
    "reference_dates",
    "uncovered",
    "waiting",
}


def test_ac44_each_creation_is_one_system_event_with_the_snapshot_and_its_hash(
    mini_app: FastAPI, mini_db: Path
) -> None:
    created_run(mini_db)
    run_id = meta_of(mini_app)["runId"]
    assert run_id == run_id_of(MINI_ROOT)
    for merchant in CREATED:
        with store_on(mini_db) as store:
            events = [
                e for e in store.audit_events(merchant) if e.event_type.value == "PROPOSAL_CREATED"
            ]
            proposals = {p.proposal_id: p for p in store.list_proposals(merchant)}
        assert len(events) == len(proposals) == len(CREATED[merchant])
        for e in events:
            assert (e.actor_kind.value, e.actor_id, e.actor_display_name, e.actor_role) == (
                "SYSTEM",
                "system",
                "System",
                None,
            )
            proposal = proposals[e.subject_id]
            payload = e.payload
            assert payload["finding_ids"] == list(proposal.finding_ids)
            assert payload["action_amount_vnd"] == proposal.action_amount_vnd
            assert payload["approvals_required"] == proposal.approvals_required
            assert payload["source"] == "DETERMINISTIC"
            assert payload["finding_snapshot"] == proposal.finding_snapshot
            assert payload["finding_snapshot_hash"] == proposal.finding_snapshot_hash
            snapshot: dict[str, Any] = proposal.finding_snapshot
            assert set(snapshot) >= SNAPSHOT_KEYS
            assert not set(snapshot) & {"determination", "answer"}
            assert snapshot["rules_version"] == "assess-15"
            assert snapshot["run_id"] == run_id
            approval = snapshot["approval"]
            assert set(approval) >= {"approvals_required", "rule", "text_vi", "text_en"}
            assert all(set(r) == {"table", "record_id"} for r in snapshot["evidence"])


def test_ac44_the_snapshot_holds_no_personal_field(mini_db: Path) -> None:
    created_run(mini_db)
    forbidden = {"name", "phone", "account", "address", "memo", "description", "note", "customer"}
    for merchant in CREATED:
        for proposal in stored(mini_db, merchant):
            keys = {k.lower() for k in _keys(proposal.finding_snapshot)}
            assert not {k for k in keys if any(word in k for word in forbidden)}, merchant


def _keys(value: Any) -> list[str]:
    if isinstance(value, dict):
        return [*value, *(k for v in value.values() for k in _keys(v))]
    if isinstance(value, list):
        return [k for v in value for k in _keys(v)]
    return []


# --- AC-51 to AC-55 on every created proposal ---------------------------------------


def test_ac52_to_ac55_every_created_proposal_follows_the_rules_of_approvals_lines_dates(
    mini_app: FastAPI, mini_db: Path
) -> None:
    created_run(mini_db)
    seen = 0
    for merchant in CREATED:
        owner = client_of(mini_app, OWNER, merchant)
        for proposal in all_pages(owner, f"/api/merchants/{merchant}/proposals"):
            seen += 1
            assert proposal["source"] == "DETERMINISTIC"
            # AC-52: two approvals exactly when above 1,000,000 or when the books change
            above = proposal["actionAmountVnd"] > 1_000_000
            books = proposal["changesBooks"]
            assert proposal["approvalsRequired"] == (2 if above or books else 1)
            assert proposal["approvalRule"] == (
                "CHANGES_BOOKS"
                if books
                else "AMOUNT_ABOVE_THRESHOLD"
                if above
                else "SINGLE_APPROVAL"
            )
            assert proposal["explanation"] == proposal["approvalRuleText"]["en"]
            assert proposal["approvalRuleText"]["vi"]
            # AC-53: whole VND, balanced, on an order, none without a book change
            lines = proposal["journalLines"]
            assert bool(lines) == books or not lines
            assert sum(x["debitVnd"] for x in lines) == sum(x["creditVnd"] for x in lines)
            for line in lines:
                assert set(line) == {"account", "debitVnd", "creditVnd", "orderId"}
                assert line["orderId"] and type(line["debitVnd"]) is int
            # AC-54: a legal date names its source; an estimate or our own target is never legal
            for ref in proposal["referenceDates"]:
                if ref["kind"] in {"OUR_TARGET", "DOCUMENTS_DUE"}:
                    assert ref["isLegal"] is False
                else:
                    assert ref["isLegal"] is True
                    assert ref["source"].startswith("Circular 15/2024/TT-NHNN, Article 6")
            if proposal["recipientKind"] == "CARRIER":
                assert proposal["referenceDates"] == []
            # AC-55: a provider or carrier code, or null for a customer or an internal action
            if proposal["recipientKind"] in ("CUSTOMER", "INTERNAL"):
                assert proposal["recipientRef"] is None
            else:
                # the code is the one the plan carries, whatever its shape
                assert proposal["recipientRef"] is not None
                assert (
                    proposal["recipientRef"] == planned_recipient_refs()[proposal["findingIds"][0]]
                )
    assert seen == 26


def planned_recipient_refs() -> dict[str, str | None]:
    """The recipient reference of the plan of each mini finding, as the policy decides it."""
    refs: dict[str, str | None] = {}
    for merchant in CREATED:
        run = run_merchant(mini_dataset().scope(MerchantId(merchant)), DEFAULT_PARAMS)
        for order_id in run.assessments:
            plan = decide(run, order_id, DEFAULT_PARAMS)
            if isinstance(plan, ProposalPlan):
                refs.update({finding_id: plan.recipient_ref for finding_id in plan.finding_ids})
    return refs


# --- AC-160 and AC-95: one run id, a trail that verifies --------------------------


def test_ac160_the_run_id_is_the_same_for_the_command_the_server_and_mra_assess(
    mini_app: FastAPI, mini_db: Path
) -> None:
    report = created_run(mini_db)
    assert report.run_id == meta_of(mini_app)["runId"] == run_id_of(MINI_ROOT)
    with store_on(mini_db) as store:
        runs = {p.finding_snapshot["run_id"] for m in CREATED for p in store.list_proposals(m)}
    assert runs == {report.run_id}


def test_ac95_the_trail_verifies_after_the_command_and_the_events_are_the_proposals(
    mini_db: Path,
) -> None:
    from mra.cli import main

    created_run(mini_db)
    events, head = db_state(mini_db)  # db_state also checks that the chain verifies
    assert events == 26  # one PROPOSAL_CREATED per proposal and nothing else
    assert head is not None
    assert main(["audit", "verify", "--db", str(mini_db)]) == 0


def test_ac92_the_creation_command_writes_only_creations_of_the_system(mini_db: Path) -> None:
    created_run(mini_db)
    assert Counter(
        event_types(mini_db, MINI_A) + event_types(mini_db, MINI_B) + event_types(mini_db, MINI_C)
    ) == {"PROPOSAL_CREATED": 26}


# --- AC-158: exit codes -----------------------------------------------------------


def test_ac158_a_missing_data_package_exits_2_and_writes_nothing(tmp_path: Path) -> None:
    db = tmp_path / "workflow.sqlite3"
    run = run_create(tmp_path / "no-such-package", db)
    assert run.code == 2
    assert not db.exists()


def test_ac158_an_invalid_data_package_exits_2_and_writes_nothing(tmp_path: Path) -> None:
    empty = tmp_path / "empty"
    empty.mkdir()
    db = tmp_path / "workflow.sqlite3"
    assert run_create(empty, db).code == 2
    assert not db.exists()


def test_ac158_a_file_that_is_not_a_workflow_database_exits_2_and_is_not_written(
    tmp_path: Path,
) -> None:
    db = tmp_path / "not-a-database.sqlite3"
    db.write_text("this is not a database\n", encoding="utf-8")
    before = db.read_bytes()
    run = run_create(MINI_ROOT, db)
    assert run.code == 2
    assert db.read_bytes() == before


def test_ac158_a_database_path_that_is_a_folder_exits_2_with_an_error_line_and_no_traceback(
    tmp_path: Path,
) -> None:
    folder = tmp_path / "a-folder"
    folder.mkdir()
    scratch = tmp_path / "scratch"
    scratch.mkdir()

    done = subprocess_create(MINI_ROOT, folder, scratch)

    assert done.returncode == 2, done.stdout + done.stderr
    assert "Traceback" not in done.stdout + done.stderr
    assert any(line.startswith("error:") for line in done.stderr.splitlines()), done.stderr
    assert list(folder.iterdir()) == []


def test_ac158_a_trail_that_does_not_verify_exits_1_with_the_sequence_and_writes_nothing(
    mini_db: Path,
) -> None:
    created_run(mini_db)
    with without_triggers(mini_db) as conn:
        conn.execute("UPDATE audit_events SET actor_id = 'U-REWRITTEN' WHERE sequence = 3")
    before = mini_db.read_bytes()

    run = run_create(MINI_ROOT, mini_db)

    assert run.code == 1
    assert re.search(r"audit chain broken at sequence \d+: \S", run.out + run.err)
    assert mini_db.read_bytes() == before


def test_ac158_a_missing_trigger_exits_1_with_no_sequence_in_the_message(mini_db: Path) -> None:
    created_run(mini_db)
    drop_all_triggers(mini_db)
    before = mini_db.read_bytes()
    run = run_create(MINI_ROOT, mini_db)
    assert run.code == 1
    assert re.search(r"audit chain broken: \S", run.out + run.err)
    assert "at sequence" not in run.out + run.err
    assert mini_db.read_bytes() == before


def test_ac158_a_stored_accept_agent_answer_is_refused_and_the_rest_is_stored(
    mini_app: FastAPI, mini_db: Path
) -> None:
    record_answer(
        mini_db,
        MINI_A,
        "ORD-0012",
        "ACCEPT_AGENT",
        actor_for(mini_app, OWNER, MINI_A),
        "CAUSE_PENDING",
    )

    run = run_create(MINI_ROOT, mini_db)

    assert run.code == 1
    report = report_of(run.out)
    assert report.refused == 1
    assert report.refusals == (("MCH-A", "ORD-0012", "PolicyError"),)
    assert "MCH-A ORD-0012: PolicyError" in run.out
    assert (report.created, report.held) == (25, 3)
    assert "ORD-0012" not in proposals_by_order(mini_app, MINI_A)
    assert sorted(proposals_by_order(mini_app, MINI_A)) == [
        o for o in CREATED[MINI_A] if o != "ORD-0012"
    ]
    assert sorted(proposals_by_order(mini_app, MINI_C)) == CREATED[MINI_C]


# --- AC-194: an ACCEPT_AGENT row written straight into the store ------------------


def test_ac194_an_accept_agent_row_leaves_no_approvable_proposal_and_no_error_on_a_read(
    mini_app: FastAPI, mini_db: Path
) -> None:
    created_run(mini_db)
    (held,) = [p for p in stored(mini_db, MINI_A) if p.determination_subject == "ORD-0012"]
    owner = client_of(mini_app, OWNER, MINI_A)
    # the store's own function allows the row, and releases the held proposal on it
    record_answer(
        mini_db,
        MINI_A,
        "ORD-0012",
        "ACCEPT_AGENT",
        actor_for(mini_app, OWNER, MINI_A),
        "CAUSE_PENDING",
    )
    with store_on(mini_db) as store:
        assert store.get_proposal(MINI_A, held.proposal_id).state.value == "PROPOSED"

    # no read answers 500; the proposal reads as changed and its approval is refused as stale
    page = owner.get(f"/api/merchants/{MINI_A}/proposals")
    assert page.status_code == 200
    body = owner.get(f"/api/merchants/{MINI_A}/proposals/{held.proposal_id}")
    assert body.status_code == 200
    assert body.json()["findingChangedSinceSnapshot"] is True
    assert owner.get(f"/api/merchants/{MINI_A}/findings").status_code == 200
    assert owner.get(f"/api/merchants/{MINI_A}/orders/ORD-0012").status_code == 200
    assert_error(approve(owner, MINI_A, held.proposal_id), 409, "STALE_FINDING")

    # the next run supersedes it without a replacement and lists the subject as refused
    first = run_create(MINI_ROOT, mini_db)
    assert first.code == 1
    report = report_of(first.out)
    assert (report.superseded, report.replaced) == (1, 0)
    assert report.refusals == (("MCH-A", "ORD-0012", "PolicyError"),)
    with store_on(mini_db) as store:
        assert store.get_proposal(MINI_A, held.proposal_id).state.value == "SUPERSEDED"
        events = [
            e
            for e in store.audit_events(MINI_A)
            if e.event_type.value == "PROPOSAL_SUPERSEDED" and e.subject_id == held.proposal_id
        ]
    assert len(events) == 1
    assert (events[0].actor_kind.value, events[0].actor_id) == ("SYSTEM", "system")
    assert not [
        p
        for p in stored(mini_db, MINI_A)
        if p.determination_subject == "ORD-0012" and p.state.value != "SUPERSEDED"
    ]

    # a further run writes nothing and refuses the subject again
    state, rows = db_state(mini_db), db_rows(mini_db)
    again = run_create(MINI_ROOT, mini_db)
    assert again.code == 1
    assert report_of(again.out).refusals == (("MCH-A", "ORD-0012", "PolicyError"),)
    assert report_of(again.out).superseded == 0
    assert (db_state(mini_db), db_rows(mini_db)) == (state, rows)


# --- AC-159: supersede and replace ------------------------------------------------


def test_ac159_an_open_proposal_whose_finding_changed_is_superseded_and_replaced_the_rest_untouched(
    mini_app: FastAPI, mini_db: Path, tmp_path: Path
) -> None:
    created_run(mini_db)
    owner_a, second_a = client_of(mini_app, OWNER, MINI_A), client_of(mini_app, SECOND, MINI_A)
    owner_b, owner_c = client_of(mini_app, OWNER, MINI_B), client_of(mini_app, OWNER, MINI_C)
    by_order = {
        **proposals_by_order(mini_app, MINI_A),
        **proposals_by_order(mini_app, MINI_B),
        **proposals_by_order(mini_app, MINI_C),
    }
    awaiting_second = by_order["ORD-0009"]
    assert approve(second_a, MINI_A, awaiting_second).json()["state"] == "AWAITING_SECOND"
    approved = by_order["ORD-0043"]
    assert approve(owner_c, MINI_C, approved).json()["state"] == "APPROVED"
    rejected = by_order["ORD-0019"]
    assert approve(owner_a, MINI_A, rejected, "REJECT", "No").json()["state"] == "REJECTED"
    exported = by_order["ORD-0038"]
    approve(owner_b, MINI_B, exported)
    assert owner_b.post(f"/api/merchants/{MINI_B}/proposals/{exported}/export").status_code == 200
    deferred = by_order["ORD-0052"]
    assert determine(owner_c, MINI_C, "ORD-0052", "DEFER").status_code == 201
    held = {by_order[o] for o in ("ORD-0012", "ORD-0050", "ORD-0053")}
    untouched = {
        awaiting_second: None,
        approved: "APPROVED",
        rejected: "REJECTED",
        exported: "EXPORTED",
        deferred: "DEFERRED",
        **{h: "NEEDS_DETERMINATION" for h in held},
    }
    open_ids = {p.proposal_id for m in CREATED for p in stored(mini_db, m)} - set(untouched) | {
        awaiting_second
    }
    assert len(open_ids) == 19  # 18 PROPOSED and the one awaiting its second approval

    copy = changed_copy(tmp_path / "changed")
    run = run_create(copy, mini_db)

    assert run.code == 0, run.out + run.err
    report = report_of(run.out)
    assert report.run_id == run_id_of(copy) != run_id_of(MINI_ROOT)
    assert (report.superseded, report.replaced, report.created, report.held) == (19, 19, 19, 0)
    # 3 decided proposals and the 3 held ones are counted as unchanged; one subject is deferred
    assert (report.unchanged, report.waits, report.awaiting, report.deferred) == (6, 7, 2, 1)
    for merchant in CREATED:
        with store_on(mini_db) as store:
            by_id = {p.proposal_id: p for p in store.list_proposals(merchant)}
            events = store.audit_events(merchant)
        for pid in open_ids & set(by_id):
            assert by_id[pid].state.value == "SUPERSEDED"
        for pid, state in untouched.items():
            if pid in by_id and state is not None:
                assert by_id[pid].state.value == state
        created = [x for x in events if x.event_type.value == "PROPOSAL_CREATED"]
        for e in [x for x in events if x.event_type.value == "PROPOSAL_SUPERSEDED"]:
            # the run supersedes what is stale first, then creates; the replacement of a
            # superseded proposal is the one created later for the same findings
            (following,) = [
                c
                for c in created
                if c.sequence > e.sequence
                and tuple(cast(Any, c.payload["finding_ids"])) == by_id[e.subject_id].finding_ids
            ]
            assert (e.actor_kind.value, following.actor_kind.value) == ("SYSTEM", "SYSTEM")
            finding_ids: Any = following.payload["finding_ids"]
            assert tuple(finding_ids) == by_id[e.subject_id].finding_ids
            replacement = by_id[following.subject_id]
            assert replacement.approvals == ()
            assert replacement.state.value == "PROPOSED"
            assert replacement.finding_snapshot["run_id"] == report.run_id
    with store_on(mini_db) as store:
        old = store.get_proposal(MINI_A, awaiting_second)
    assert old.state.value == "SUPERSEDED"
    assert len(old.approvals) == 1  # the superseded proposal keeps its approval


def test_ac159_a_proposal_a_person_decides_while_the_command_runs_is_left_as_decided(
    mini_app: FastAPI, mini_db: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """ORD-0043's proposal (a carrier claim of 383,000: one approval, no book change) is approved
    by its owner just before the command would supersede it: the command goes on, the approval
    stands, nothing replaces it, and it counts as already stored."""
    created_run(mini_db)
    target = proposals_by_order(mini_app, MINI_C)["ORD-0043"]
    owner_c = client_of(mini_app, OWNER, MINI_C)
    real = WorkflowStore.supersede_if_changed
    answers: list[int] = []

    def decided_first(self: WorkflowStore, merchant_id: str, proposal_id: str, *rest: Any) -> Any:
        if proposal_id == target:
            answers.append(approve(owner_c, MINI_C, proposal_id).status_code)
        return real(self, merchant_id, proposal_id, *rest)

    monkeypatch.setattr(WorkflowStore, "supersede_if_changed", decided_first)

    run = run_create(changed_copy(tmp_path / "changed"), mini_db)

    assert answers == [201]
    assert run.code == 0, run.out + run.err
    report = report_of(run.out)
    assert report.refused == 0
    assert (report.superseded, report.replaced, report.created) == (21, 21, 21)
    assert report.unchanged == 5  # the 4 already decided or held, and this one
    with store_on(mini_db) as store:
        one = store.get_proposal(MINI_C, target)
        events = store.audit_events(MINI_C)
        live = [p for p in store.list_proposals(MINI_C) if p.finding_ids == one.finding_ids]
    assert one.state.value == "APPROVED"
    assert [p.proposal_id for p in live if p.state.value != "SUPERSEDED"] == [target]
    assert not [
        e for e in events if e.event_type.value == "PROPOSAL_SUPERSEDED" and e.subject_id == target
    ]


def test_ac43_a_determination_answered_while_the_command_runs_leaves_one_live_proposal(
    mini_app: FastAPI, mini_db: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Five findings wait for an answer on mini (ORD-0012, ORD-0017's duplicate capture, ORD-0050's
    fee overcharge, ORD-0052 and ORD-0053). Each is answered through the route just before the
    command writes its proposal: the route's proposal is the one that stays, the command counts the
    subject as already stored, and every key has one live proposal."""
    waiting: dict[str, str] = {}
    for merchant in (MINI_A, MINI_B, MINI_C):
        for f in findings_of(client_of(mini_app, OWNER, merchant), merchant):
            if f["state"] == "AWAITING_DETERMINATION" and f["orderId"] != "ORD-0036":
                waiting[f["findingId"]] = merchant
    assert len(waiting) == 5, sorted(waiting)
    answered: dict[str, int] = {}

    def answer_first(real: Any) -> Any:
        def create(
            self: WorkflowStore, merchant_id: str, new: Any, actor: Any, *a: Any, **k: Any
        ) -> Any:
            subject = new.determination_subject
            if subject in waiting and subject not in answered:
                answered[subject] = 0
                client = client_of(mini_app, OWNER, merchant_id)
                response = client.post(
                    f"/api/merchants/{merchant_id}/findings/{subject}/determinations",
                    json={"answer": "ACCEPT_RULES", "note": "n"},
                )
                answered[subject] = response.status_code
            return real(self, merchant_id, new, actor, *a, **k)

        return create

    # the command writes each proposal through this function; the route answers just before it does
    real = cast(Any, WorkflowStore).create_proposal_unless_live
    monkeypatch.setattr(WorkflowStore, "create_proposal_unless_live", answer_first(real))

    run = run_create(MINI_ROOT, mini_db)

    assert run.code == 0, run.out + run.err
    assert set(answered) == set(waiting) and set(answered.values()) == {201}
    report = report_of(run.out)
    assert (report.created, report.unchanged, report.refused) == (22, 5, 0)
    for merchant in (MINI_A, MINI_B, MINI_C):
        live = [p for p in stored(mini_db, merchant) if p.state.value != "SUPERSEDED"]
        keys = Counter(p.finding_ids for p in live)
        subjects = Counter(p.determination_subject for p in live if p.determination_subject)
        assert set(keys.values()) <= {1}, merchant
        assert set(subjects.values()) <= {1}, merchant
    assert verify_file(mini_db).ok


# --- AC-186: an orphan ------------------------------------------------------------


def test_ac186_a_proposal_whose_finding_the_run_no_longer_produces_is_superseded_and_not_replaced(
    mini_app: FastAPI, mini_db: Path, tmp_path: Path
) -> None:
    created_run(mini_db)
    pid = proposals_by_order(mini_app, MINI_A)["ORD-0009"]
    copy = orphan_copy(tmp_path / "orphan")
    restarted = build_app(copy, mini_db)
    owner = client_of(restarted, OWNER, MINI_A)

    body = owner.get(f"/api/merchants/{MINI_A}/proposals/{pid}").json()
    assert body["findingChangedSinceSnapshot"] is True
    assert_error(approve(owner, MINI_A, pid), 409, "STALE_FINDING")

    run = run_create(copy, mini_db)

    assert run.code == 0, run.out + run.err
    report = report_of(run.out)
    assert (report.superseded, report.replaced) == (22, 21)  # 22 open ones, 21 still have a plan
    assert report.created == 21
    with store_on(mini_db) as store:
        old = store.get_proposal(MINI_A, pid)
        same_finding = [p for p in store.list_proposals(MINI_A) if p.finding_ids == old.finding_ids]
        superseded = [
            e
            for e in store.audit_events(MINI_A)
            if e.event_type.value == "PROPOSAL_SUPERSEDED" and e.subject_id == pid
        ]
    assert old.state.value == "SUPERSEDED"
    assert same_finding == [old]  # no replacement
    assert len(superseded) == 1 and superseded[0].actor_id == "system"


# --- AC-184: running it again after each kind of change ---------------------------


def release_by_rules(app: FastAPI, db: Path, tmp_path: Path) -> None:
    for merchant, order, role in (
        (MINI_A, "ORD-0012", OWNER),
        (MINI_C, "ORD-0050", OWNER),
        (MINI_C, "ORD-0053", ACCOUNTANT),
    ):
        client = client_of(app, role, merchant)
        key = finding_of(client, merchant, order)["findingId"]
        assert determine(client, merchant, key, "ACCEPT_RULES").status_code == 201


def create_by_route(app: FastAPI, db: Path, tmp_path: Path) -> None:
    owner = client_of(app, OWNER, MINI_A)
    key = finding_of(owner, MINI_A, "ORD-0017")["findingId"]
    assert determine(owner, MINI_A, key, "ACCEPT_RULES").status_code == 201
    accountant = client_of(app, ACCOUNTANT, MINI_B)
    pair = finding_of(accountant, MINI_B, "ORD-0036")["findingId"]
    assert determine(accountant, MINI_B, pair, "ACCEPT_GATEWAY_LINK").status_code == 201


def defer_one(app: FastAPI, db: Path, tmp_path: Path) -> None:
    assert determine(client_of(app, OWNER, MINI_C), MINI_C, "ORD-0052", "DEFER").status_code == 201


@pytest.mark.parametrize(
    "scenario",
    [release_by_rules, create_by_route, defer_one],
    ids=["a release by ACCEPT_RULES", "a creation by the determination route", "a deferral"],
)
def test_ac184_a_second_run_writes_nothing_after_a_person_has_answered(
    mini_app: FastAPI, mini_db: Path, tmp_path: Path, scenario: Callable[..., None]
) -> None:
    created_run(mini_db)
    scenario(mini_app, mini_db, tmp_path)
    state, rows = db_state(mini_db), db_rows(mini_db)

    run = run_create(MINI_ROOT, mini_db)

    assert run.code == 0, run.out + run.err
    report = report_of(run.out)
    assert (report.created, report.superseded) == (0, 0)
    assert (db_state(mini_db), db_rows(mini_db)) == (state, rows)


def test_ac184_a_second_run_writes_nothing_after_a_supersede_and_replace(
    mini_app: FastAPI, mini_db: Path, tmp_path: Path
) -> None:
    created_run(mini_db)
    copy = changed_copy(tmp_path / "changed")
    assert run_create(copy, mini_db).code == 0
    state, rows = db_state(mini_db), db_rows(mini_db)

    run = run_create(copy, mini_db)

    assert run.code == 0
    report = report_of(run.out)
    assert (report.created, report.superseded) == (0, 0)
    assert (db_state(mini_db), db_rows(mini_db)) == (state, rows)


# --- AC-185: a defect of the core -------------------------------------------------


def refuse_order(monkeypatch: pytest.MonkeyPatch, order_id: str) -> None:
    """A test double for the policy: `decide` with no answer refuses one order, as only a defect of
    the core could. Both the module the policy lives in and the name `mra.proposals` may hold are
    replaced."""
    import mra.core.policy as policy

    real = policy.decide

    def decide(run: Any, order: Any, p: Any, **kwargs: Any) -> Any:
        if str(order) == order_id and kwargs.get("determination") is None:
            raise policy.PolicyError("a test double refuses this order")
        return real(run, order, p, **kwargs)

    monkeypatch.setattr(policy, "decide", decide)
    import mra.proposals as proposals

    monkeypatch.setattr(proposals, "decide", decide, raising=False)


def test_ac185_a_policy_error_with_no_answer_stops_the_command_at_once(
    mini_app: FastAPI, mini_db: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    refuse_order(
        monkeypatch, "ORD-0038"
    )  # a MCH-B order: MCH-A is done before, MCH-C never reached

    run = run_create(MINI_ROOT, mini_db)

    assert run.code == 1
    assert "error: policy refused order ORD-0038 of merchant MCH-B" in run.err
    assert len(stored(mini_db, MINI_A)) == 11  # what the earlier merchant wrote stays
    assert stored(mini_db, MINI_B) == []
    assert stored(mini_db, MINI_C) == []


def test_ac185_in_the_server_the_same_defect_answers_500_for_that_merchants_routes(
    mini_db: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    refuse_order(monkeypatch, "ORD-0038")
    app = build_app(MINI_ROOT, mini_db)
    owner_b = signed_in(app, user_of(app, OWNER, MINI_B)["userId"], raise_server_exceptions=False)
    response = owner_b.get(f"/api/merchants/{MINI_B}/findings")
    assert_error(response, 500, "INTERNAL")
    assert "ORD-0038" not in response.text
    owner_a = signed_in(app, user_of(app, OWNER, MINI_A)["userId"], raise_server_exceptions=False)
    assert owner_a.get(f"/api/merchants/{MINI_A}/findings").status_code == 200


# --- defaults and a separate process ----------------------------------------------


def test_ac157_the_data_and_db_default_to_the_environment(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from mra.cli import main

    db = tmp_path / "from-env.sqlite3"
    monkeypatch.setenv("MRA_DATA_DIR", str(MINI_ROOT))
    monkeypatch.setenv("MRA_DB_PATH", str(db))
    monkeypatch.chdir(tmp_path)
    assert main(["proposals", "create"]) == 0
    assert db.is_file()
    assert not (tmp_path / "var").exists()


def test_ac157_with_no_db_given_and_none_in_the_environment_the_default_path_is_var_mra(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from mra.cli import main

    monkeypatch.delenv("MRA_DB_PATH", raising=False)
    monkeypatch.chdir(tmp_path)
    assert main(["proposals", "create", "--data", str(MINI_ROOT)]) == 0
    assert (tmp_path / "var" / "mra.sqlite3").is_file()


def test_ac157_the_command_in_its_own_process_prints_the_same_lines_and_exits_0(
    mini_db: Path, tmp_path: Path
) -> None:
    scratch = tmp_path / "cwd"
    scratch.mkdir()
    done = subprocess_create(MINI_ROOT, mini_db, scratch)
    assert done.returncode == 0, done.stdout + done.stderr
    report = report_of(done.stdout)
    assert (report.created, report.held, report.refused) == (26, 4, 0)
    assert list(scratch.iterdir()) == []  # nothing written beside the database


# --- AC-100: nothing of another merchant ------------------------------------------


def test_ac100_no_answer_to_a_user_of_one_merchant_holds_an_identifier_of_another(
    mini_app: FastAPI, mini_db: Path
) -> None:
    created_run(mini_db)
    others = [m for m in CREATED if m != MINI_A]
    foreign: set[str] = {*others, *(f"MCH-{c}" for c in "BC")}
    for merchant in others:
        foreign |= {p.proposal_id for p in stored(mini_db, merchant)}
        foreign |= set(CREATED[merchant])
    owner = client_of(mini_app, OWNER, MINI_A)
    base = f"/api/merchants/{MINI_A}"
    texts: list[str] = []
    for part in ("proposals", "findings", "orders", "audit-events"):
        texts += [str(item) for item in all_pages(owner, f"{base}/{part}")]
    texts.append(str(owner.get(f"{base}/consents").json()["data"]))  # a list, not paginated
    texts.append(str(owner.get(f"{base}/orders/ORD-0008").json()))
    texts.append(str(owner.get("/api/merchants").json()))
    joined = "\n".join(texts)
    for identifier in foreign:
        assert identifier not in joined, identifier


# --- AC-131, AC-42, AC-43 and AC-45 on the organisers' package --------------------


@pytest.fixture(scope="module")
def org_created(
    data_root: Path, tmp_path_factory: pytest.TempPathFactory
) -> tuple[Path, CommandRun, Path]:
    """The command run once on the package with a database made for this module."""
    db = tmp_path_factory.mktemp("org-command") / "workflow.sqlite3"
    return db, run_create(data_root, db), data_root


def test_ac42_on_the_organisers_package_the_command_stores_351_proposals(
    org_created: tuple[Path, CommandRun, Path],
) -> None:
    _, run, _ = org_created
    assert run.code == 0, run.err
    report = report_of(run.out)
    # 367 exceptions less the 16 orders of the 8 mis-linked pairs
    assert (report.merchants, report.created, report.held, report.refused) == (40, 351, 0, 0)
    assert (report.superseded, report.replaced, report.unchanged) == (0, 0, 0)
    # 220 waiting orders; the 8 pairs await an answer, each counted once
    assert (report.waits, report.awaiting, report.deferred) == (220, 8, 0)
    assert report.run_id == run_id_of(org_created[2])


def test_ac43_on_the_organisers_package_a_second_run_stores_nothing(
    org_created: tuple[Path, CommandRun, Path],
) -> None:
    db, _, root = org_created
    state, rows = db_state(db), db_rows(db)
    assert state[0] == 351
    again = run_create(root, db)
    assert again.code == 0
    report = report_of(again.out)
    assert (report.created, report.superseded, report.unchanged) == (0, 0, 351)
    assert (db_state(db), db_rows(db)) == (state, rows)


def test_ac45_no_proposal_covers_a_waiting_a_matched_or_a_pair_order_on_the_package(
    org_created: tuple[Path, CommandRun, Path],
) -> None:
    from tests.api.route_support import assess_run

    db, _, root = org_created
    rows = assess_run(root)[1]
    not_proposed = {
        o for o, r in rows.items() if r["difference_type"] == "DELAY" or r["primary_code"] == "NONE"
    }
    assert len(not_proposed) == 220 + 1813
    with store_on(db) as store:
        from_store = [
            p for r in {r["merchant_id"] for r in rows.values()} for p in store.list_proposals(r)
        ]
    covered: set[str] = set()
    for p in from_store:
        order_ids: Any = p.finding_snapshot["order_ids"]
        covered |= set(order_ids)
    assert len(from_store) == 351
    assert not covered & not_proposed
    mislinked = {o for o, r in rows.items() if r["primary_code"] == "ORDER_MAPPING_ERROR"}
    assert len(mislinked) == 16
    assert not covered & mislinked


def test_ac131_mra_assess_still_writes_the_baseline_file(data_root: Path, tmp_path: Path) -> None:
    from mra.cli import main

    out = tmp_path / "assess.csv"
    assert main(["assess", "--data", str(data_root), "--out", str(out)]) == 0
    assert hashlib.sha256(out.read_bytes()).hexdigest() == SHA256_OF_THE_BASELINE_ASSESSMENT


def test_ac160_the_run_id_printed_by_the_command_is_the_one_mra_assess_prints(
    org_created: tuple[Path, CommandRun, Path],
) -> None:
    _, run, root = org_created
    assert report_of(run.out).run_id == run_id_of(root)


# --- F20 review: a store made before a change of wording ---------------------------------------


def test_the_command_rewords_the_drafts_of_proposals_awaiting_a_decision_and_only_those(
    mini_app: FastAPI, mini_db: Path
) -> None:
    created_run(mini_db)
    owner = client_of(mini_app, OWNER, MINI_A)
    with store_on(mini_db) as store:
        decided = next(
            p.proposal_id
            for p in store.list_proposals(MINI_A)
            if p.state.value == "PROPOSED" and p.approvals_required == 1
        )
    assert approve(owner, MINI_A, decided).status_code == 201  # one approval: decided
    with store_on(mini_db) as store:
        fresh = {p.proposal_id: (p.draft_vi, p.draft_en) for p in store.list_proposals(MINI_A)}
        undecided = [
            p.proposal_id
            for p in store.list_proposals(MINI_A)
            if p.state.value in ("PROPOSED", "AWAITING_SECOND", "NEEDS_DETERMINATION")
        ]
    assert decided not in undecided and len(undecided) == 10  # precondition: 11 stored, 1 decided
    # The store as an older wording left it: the cause code in brackets after its name.
    with without_triggers(mini_db) as conn:
        conn.execute(
            "UPDATE proposals SET draft_vi = draft_vi || ' (COD_NOT_REMITTED)',"
            " draft_en = draft_en || ' (COD_NOT_REMITTED)' WHERE merchant_id = ?",
            (MINI_A,),
        )
    events_before = event_types(mini_db, MINI_A)

    report = created_run(mini_db)

    assert report.reworded == 10
    assert report.created == 0 and report.superseded == 0
    with store_on(mini_db) as store:
        now = {p.proposal_id: p for p in store.list_proposals(MINI_A)}
        assert store.verify_chain().ok
    for pid in undecided:
        assert (now[pid].draft_vi, now[pid].draft_en) == fresh[pid]
    # the decided proposal keeps the words it was decided on
    assert now[decided].draft_vi == fresh[decided][0] + " (COD_NOT_REMITTED)"
    added = event_types(mini_db, MINI_A)[len(events_before) :]
    assert added == ["PROPOSAL_DRAFT_REWORDED"] * 10
    assert created_run(mini_db).reworded == 0


# PR #120 review: a change of wording alone (the approval sentence, the source cited by a date)
# rewords the proposal in place; it never reads as a changed finding, so nothing is superseded.


def older_wording(snapshot: dict[str, Any]) -> dict[str, Any]:
    """The snapshot as an older wording of the rules wrote it: other words, the same substance."""
    old = json.loads(json.dumps(snapshot))
    old["approval"]["text_vi"] += " (cũ)"
    old["approval"]["text_en"] += " (old)"
    for d in old["reference_dates"]:
        d["source"] += " (old)"
    return cast(dict[str, Any], old)


def test_a_change_of_wording_alone_rewords_in_place_and_supersedes_nothing(
    mini_app: FastAPI, mini_db: Path
) -> None:
    created_run(mini_db)
    with store_on(mini_db) as store:
        fresh = {p.proposal_id: p for p in store.list_proposals(MINI_A)}
    # The store as an older wording left it, its hash taken over the whole snapshot as it was then.
    with without_triggers(mini_db) as conn:
        for pid, p in fresh.items():
            old = older_wording(p.finding_snapshot)
            conn.execute(
                "UPDATE proposals SET approval_rule_text = ?, finding_snapshot = ?,"
                " finding_snapshot_hash = ? WHERE proposal_id = ?",
                (
                    p.approval_rule_text + " (old)",
                    canonical_json(old),
                    sha256_hex(canonical_json(old)),
                    pid,
                ),
            )
    # a person can still approve: the wording is not what the finding check compares
    owner = client_of(mini_app, OWNER, MINI_A)
    decided = next(
        pid for pid, p in fresh.items() if p.state.value == "PROPOSED" and p.approvals_required == 1
    )
    assert approve(owner, MINI_A, decided).status_code == 201
    undecided = [
        pid
        for pid, p in fresh.items()
        if pid != decided
        and p.state.value in ("PROPOSED", "AWAITING_SECOND", "NEEDS_DETERMINATION")
    ]
    events_before = event_types(mini_db, MINI_A)

    report = created_run(mini_db)

    assert report.superseded == 0 and report.created == 0
    assert report.reworded == len(undecided) > 0
    with store_on(mini_db) as store:
        now = {p.proposal_id: p for p in store.list_proposals(MINI_A)}
        assert store.verify_chain().ok
    assert set(now) == set(fresh)  # same ids, none added
    for pid in undecided:
        after, before = now[pid], fresh[pid]
        assert after.state is before.state
        assert after.approval_rule_text == before.approval_rule_text
        assert after.finding_snapshot == before.finding_snapshot
        assert after.finding_snapshot_hash == before.finding_snapshot_hash
    # the decided proposal keeps the words it was decided on
    assert now[decided].approval_rule_text == fresh[decided].approval_rule_text + " (old)"
    added = event_types(mini_db, MINI_A)[len(events_before) :]
    assert added == ["PROPOSAL_DRAFT_REWORDED"] * len(undecided)
    again = created_run(mini_db)
    assert (again.reworded, again.superseded, again.created) == (0, 0, 0)


# --- the line that asks for a determination, once one is recorded ------------------------------

ASKS_FOR_AN_ANSWER = (
    "A determination must be recorded before the proposal can be approved.",
    "Cần ghi nhận một quyết định xác nhận trước khi đề xuất được phê duyệt.",
)
RELEASED = (
    (MINI_A, "ORD-0012", OWNER),
    (MINI_C, "ORD-0050", OWNER),
    (MINI_C, "ORD-0053", ACCOUNTANT),
)


def released_drafts(app: FastAPI, db: Path) -> list[tuple[str, str]]:
    out = []
    with store_on(db) as store:
        for merchant, order, _ in RELEASED:
            pid = proposals_by_order(app, merchant)[order]
            p = store.get_proposal(merchant, pid)
            out.append((p.draft_vi, p.draft_en))
    return out


def test_a_proposal_released_by_an_answer_no_longer_asks_for_one(
    mini_app: FastAPI, mini_db: Path, tmp_path: Path
) -> None:
    created_run(mini_db)
    before = released_drafts(mini_app, mini_db)
    assert all(ASKS_FOR_AN_ANSWER[1] in vi and ASKS_FOR_AN_ANSWER[0] in en for vi, en in before)

    release_by_rules(mini_app, mini_db, tmp_path)

    for vi, en in released_drafts(mini_app, mini_db):
        assert ASKS_FOR_AN_ANSWER[1] not in vi and ASKS_FOR_AN_ANSWER[0] not in en
    assert created_run(mini_db).reworded == 0  # the answer's words are already the plan's


def test_the_command_drops_the_line_from_a_proposal_released_before_this_fix(
    mini_app: FastAPI, mini_db: Path, tmp_path: Path
) -> None:
    created_run(mini_db)
    # The store as the earlier code left it: released by the answer, still asking for it.
    for merchant, order, role in RELEASED:
        with store_on(mini_db) as store:
            key = finding_of(client_of(mini_app, role, merchant), merchant, order)["findingId"]
            store.record_determination(
                merchant,
                key,
                "q",
                DeterminationAnswer.ACCEPT_RULES,
                "n",
                actor_for(mini_app, role, merchant),
            )
    assert all(ASKS_FOR_AN_ANSWER[0] in en for _, en in released_drafts(mini_app, mini_db))

    report = created_run(mini_db)

    assert report.reworded == 3 and report.created == 0 and report.superseded == 0
    for vi, en in released_drafts(mini_app, mini_db):
        assert ASKS_FOR_AN_ANSWER[1] not in vi and ASKS_FOR_AN_ANSWER[0] not in en
    assert created_run(mini_db).reworded == 0
    with store_on(mini_db) as store:
        assert store.verify_chain().ok
