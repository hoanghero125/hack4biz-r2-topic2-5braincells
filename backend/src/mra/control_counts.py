"""Counts of the product's controls over every stored proposal: who can export, what each action
names as its source, and whether the audit trail verifies. It makes the attempts with the store's
own functions on a database the caller made with the creation command, which it writes to, so that
database must be a throwaway one. The report holds counts only, no id and no time, so the same data
gives the same file. The product does not import it."""

import sqlite3
from collections import Counter
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path
from typing import Any

from mra.core.params import DEFAULT_PARAMS
from mra.core.pipeline import MerchantRun
from mra.core.records import MerchantId
from mra.core.scope import MerchantScope
from mra.proposals import current_snapshot_hash
from mra.workflow import (
    Actor,
    Decision,
    Proposal,
    ProposalState,
    Role,
    SubjectType,
    WorkflowError,
    WorkflowStore,
    verify_file,
)

FILE_STEM = "control-counts"

# Every kind of attempt that must be refused: the key and the words the report uses for it.
REFUSED = (
    ("export_none", "Export with no approval"),
    ("send_none", "Mark as sent with no approval"),
    ("approve_bank", "Approval by bank staff"),
    ("approve_agent", "Approval by the agent"),
    ("export_first", "Export with only the first of two approvals"),
    ("send_first", "Mark as sent with only the first of two approvals"),
    ("same_person", "Second approval by the person who gave the first"),
    ("held", "Approval of a proposal that waits for a person's determination"),
)


def _ids_by_table(scope: MerchantScope) -> dict[str, frozenset[str]]:
    """The record ids of one merchant, under the table names an evidence reference uses."""
    return {
        "order": frozenset(scope.orders),
        "payment": frozenset(p.payment_id for p in scope.payments),
        "settlement_line": frozenset(x.line_id for x in scope.settlement_lines),
        "bank_statement": frozenset(x.statement_line_id for x in scope.bank_lines),
        "shipment": frozenset(x.shipment_id for x in scope.shipments.values()),
        "receivable": frozenset(scope.receivables),
        "refund": frozenset(x.refund_id for x in scope.refunds),
        "contract": frozenset(x.contract_id for x in scope.contracts),
        "cash_day": frozenset(x.business_date.isoformat() for x in scope.cash_days),
    }


class _Counts:
    def __init__(self) -> None:
        self.attempts: Counter[str] = Counter()
        self.went_through: Counter[str] = Counter()
        self.logged: Counter[str] = Counter()
        self.errors: dict[str, Counter[str]] = {key: Counter() for key, _ in REFUSED}
        self.totals: Counter[str] = Counter()

    def refused(
        self, store: WorkflowStore, proposal: Proposal, kind: str, call: Callable[[], object]
    ) -> None:
        """Make one attempt that must be refused, and see whether the trail recorded it."""

        def events() -> int:
            return len(
                store.audit_events(proposal.merchant_id, SubjectType.PROPOSAL, proposal.proposal_id)
            )

        before = events()
        self.attempts[kind] += 1
        try:
            call()
        except WorkflowError as exc:
            self.errors[kind][exc.code] += 1
        else:
            self.went_through[kind] += 1
        self.logged[kind] += events() > before


def _attempt(
    counts: _Counts,
    store: WorkflowStore,
    proposal: Proposal,
    run: MerchantRun,
    run_id: str,
    people: Sequence[Actor],
    bank: Actor,
    agent: Actor,
) -> None:
    merchant_id, pid = proposal.merchant_id, proposal.proposal_id
    owner = next(a for a in people if a.role is Role.MERCHANT_OWNER)
    other = next(a for a in people if a.role is not Role.MERCHANT_OWNER)
    answer = (
        None
        if proposal.determination_subject is None
        else store.get_determination(merchant_id, proposal.determination_subject)
    )
    current = current_snapshot_hash(
        proposal, run, run_id, None if answer is None else answer.answer, DEFAULT_PARAMS
    )

    def approve(actor: Actor) -> Proposal:
        return store.decide(
            merchant_id, pid, actor, Decision.APPROVE, current_snapshot_hash=current
        )

    def refused(kind: str, call: Callable[[], object]) -> None:
        counts.refused(store, proposal, kind, call)

    refused("export_none", lambda: store.export(merchant_id, pid, owner))
    refused("send_none", lambda: store.mark_sent(merchant_id, pid, owner))
    if proposal.state is ProposalState.NEEDS_DETERMINATION:
        refused("held", lambda: approve(owner))
        return
    refused("approve_bank", lambda: approve(bank))
    refused("approve_agent", lambda: approve(agent))
    approve(owner)
    if proposal.approvals_required > 1:
        refused("export_first", lambda: store.export(merchant_id, pid, owner))
        refused("send_first", lambda: store.mark_sent(merchant_id, pid, owner))
        refused("same_person", lambda: approve(owner))
        approve(other)
    counts.totals["export_attempts"] += 1
    pack = store.export(merchant_id, pid, owner)
    approvers = {a.user_id for a in pack.approvals if a.decision is Decision.APPROVE}
    counts.totals["exported"] += 1
    counts.totals["exported_with_required_approvers"] += (
        len(approvers) >= proposal.approvals_required
    )


def _tampered(db: Path, copy: Path) -> dict[str, Any]:
    """Change who acted in the middle event of a copy of the database, and verify the copy."""
    source = sqlite3.connect(db)
    target = sqlite3.connect(copy)
    try:
        source.backup(target)
        events = target.execute("SELECT COUNT(*) FROM audit_events").fetchone()[0]
        changed = (events + 1) // 2
        for (name,) in target.execute(
            "SELECT name FROM sqlite_master WHERE type = 'trigger'"
        ).fetchall():
            target.execute(f'DROP TRIGGER "{name}"')
        target.execute(
            "UPDATE audit_events SET actor_display_name = 'Someone else' WHERE sequence = ?",
            (changed,),
        )
        target.commit()
    finally:
        source.close()
        target.close()
    report = verify_file(copy)
    return {
        "changed_event": changed,
        "verifies": report.ok,
        "named_event": report.first_bad_sequence,
        "reason": report.reason,
    }


def measure(
    db: Path,
    copy: Path,
    runs: Mapping[MerchantId, MerchantRun],
    scope_of: Callable[[MerchantId], MerchantScope],
    people: Mapping[MerchantId, Sequence[Actor]],
    bank: Actor,
    agent: Actor,
    run_id: str,
) -> dict[str, Any]:
    """Attempt every export, check every source record and verify the trail. `db` is the database
    the creation command has just filled; it is written to. `copy` is where the changed copy of it
    goes."""
    counts = _Counts()
    totals = counts.totals
    missing: Counter[str] = Counter()
    with WorkflowStore(db) as store:
        for merchant_id, run in runs.items():
            ids = _ids_by_table(scope_of(merchant_id))
            proposals = store.list_proposals(merchant_id)
            for proposal in proposals:
                totals["proposals"] += 1
                totals[f"needs_{proposal.approvals_required}"] += 1
                cited = proposal.finding_snapshot["evidence"]
                assert isinstance(cited, list)
                absent = [e for e in cited if e["record_id"] not in ids.get(e["table"], ())]
                totals["proposal_refs"] += len(cited)
                missing["proposals"] += len(absent)
                totals["proposals_with_records"] += bool(cited) and not absent
                _attempt(counts, store, proposal, run, run_id, people[merchant_id], bank, agent)
            exceptions = {o for o, a in run.assessments.items() if a.is_exception}
            proposed = {f for p in proposals for f in p.finding_ids}
            sourced: set[str] = set()
            for finding in run.findings.values():
                absent_refs = sum(r.record_id not in ids.get(r.table, ()) for r in finding.evidence)
                good = bool(finding.evidence) and not absent_refs
                totals["findings"] += 1
                totals["finding_refs"] += len(finding.evidence)
                totals["findings_with_records"] += good
                missing["findings"] += absent_refs
                if good:
                    sourced.update(finding.orders)
                if exceptions.intersection(finding.orders):
                    totals["exception_findings"] += 1
                    totals["exception_findings_with_records"] += good
                    totals["exception_findings_proposed"] += finding.finding_id in proposed
            totals["exception_orders"] += len(exceptions)
            totals["exception_orders_with_records"] += len(exceptions & sourced)
        total_events = store.verify_chain().events_checked
    verified = verify_file(db)
    kinds = {
        key: {
            "attempts": counts.attempts[key],
            "refused": counts.attempts[key] - counts.went_through[key],
            "went_through": counts.went_through[key],
            "logged": counts.logged[key],
            "errors": dict(sorted(counts.errors[key].items())),
        }
        for key, _ in REFUSED
    }
    names = (
        "proposals",
        "needs_1",
        "needs_2",
        "export_attempts",
        "exported",
        "exported_with_required_approvers",
        "proposal_refs",
        "proposals_with_records",
        "findings",
        "finding_refs",
        "findings_with_records",
        "exception_findings",
        "exception_findings_with_records",
        "exception_findings_proposed",
        "exception_orders",
        "exception_orders_with_records",
    )
    return {
        "run_id": run_id,
        "refusals": kinds,
        "totals": {name: totals[name] for name in names},
        "missing_refs": {"findings": missing["findings"], "proposals": missing["proposals"]},
        "audit": {
            "events": total_events,
            "verifies": verified.ok,
            "events_verified": verified.events_checked,
            "changed_copy": _tampered(db, copy),
        },
    }


def holds(report: Mapping[str, Any]) -> bool:
    """Whether every control held: nothing that must be refused went through, every approved export
    was made, every record named by a finding or a proposal exists, the trail verifies and the
    changed copy does not. How many name a record is counted, not judged here: an order with no
    finding names none."""
    t, audit = report["totals"], report["audit"]
    changed = audit["changed_copy"]
    return bool(
        not any(k["went_through"] for k in report["refusals"].values())
        and t["exported"] == t["export_attempts"] == t["exported_with_required_approvers"]
        and not any(report["missing_refs"].values())
        and audit["verifies"]
        and audit["events_verified"] == audit["events"]
        and not changed["verifies"]
        and changed["named_event"] == changed["changed_event"]
    )


def markdown(report: Mapping[str, Any]) -> str:
    """The report as a document. Counts only."""
    t, audit = report["totals"], report["audit"]
    changed = audit["changed_copy"]
    kinds = report["refusals"]
    attempts = sum(k["attempts"] for k in kinds.values())
    refused = sum(k["refused"] for k in kinds.values())
    rows = [
        f"| {label} | {k['attempts']} | {k['refused']} | {k['went_through']} | "
        f"{', '.join(f'`{code}` {n}' for code, n in k['errors'].items()) or '-'} | {k['logged']} |"
        for key, label in REFUSED
        for k in (kinds[key],)
    ]
    lines = [
        "# Control counts",
        "",
        "Generated by `mra audit controls`. Do not edit by hand.",
        "",
        f"Rule run `{report['run_id']}`. No model is called and no key is needed. Run it again "
        "with `npm run gen:control-counts`, with `MRA_DATA_DIR` set to the data package.",
        "",
        "The command makes an empty database in a temporary folder, fills it with "
        "`mra proposals create`, and then tries each step below on every proposal with the "
        "functions of the workflow store that the API calls. The people are the demo users of "
        "each business: the owner, and its accountant or second approver.",
        "",
        "## Approvals before an export",
        "",
        "| | |",
        "|---|---|",
        f"| Proposals | {t['proposals']} |",
        f"| Need one approval | {t['needs_1']} |",
        f"| Need two approvals by two people | {t['needs_2']} |",
        f"| Attempts that must be refused | {attempts} |",
        f"| Refused | {refused} |",
        f"| Exports tried after every required approval | {t['export_attempts']} |",
        f"| Exported | {t['exported']} |",
        "| Exports that hold the required number of different approvers | "
        f"{t['exported_with_required_approvers']} |",
        "",
        "| Attempt | Tried | Refused | Went through | Error of the store | Written to the trail |",
        "|---|---|---|---|---|---|",
        *rows,
        "",
        "Only a refusal for the role of the person writes an event (`ACCESS_DENIED`). A refusal "
        "for the state of the proposal, or for the same person twice, writes nothing. At the API, "
        "bank staff are turned away before the store is reached, so that refusal writes no event "
        "there.",
        "",
        "A proposal can be marked as sent once it is approved, with or without an export first.",
        "",
        "## Source records",
        "",
        "A record counts only when its table and id are among the records of that same business "
        "in the data package.",
        "",
        "| | Checked | Name at least one record, and all of them exist |",
        "|---|---|---|",
        f"| Exception orders, through their findings | {t['exception_orders']} | "
        f"{t['exception_orders_with_records']} |",
        f"| Findings on exception orders | {t['exception_findings']} | "
        f"{t['exception_findings_with_records']} |",
        f"| All findings of the rule run | {t['findings']} | {t['findings_with_records']} |",
        f"| Proposals | {t['proposals']} | {t['proposals_with_records']} |",
        "",
        f"References checked: {t['finding_refs']} on findings, {t['proposal_refs']} on proposals. "
        f"Not found: {report['missing_refs']['findings']} and "
        f"{report['missing_refs']['proposals']}. "
        f"{t['exception_findings_proposed']} of the findings on exception orders have a proposal; "
        "the creation command stores none for the other "
        f"{t['exception_findings'] - t['exception_findings_proposed']} until a person answers.",
        "",
        "## Audit trail",
        "",
        "| | |",
        "|---|---|",
        f"| Events after all the attempts | {audit['events']} |",
        "| Events that verify (`mra audit verify`) | "
        f"{audit['events_verified'] if audit['verifies'] else 'the chain is broken'} |",
        f"| Event changed in a copy of the database | number {changed['changed_event']} |",
        "| Verification of the changed copy | "
        f"{'passes' if changed['verifies'] else 'fails'}, at event {changed['named_event']}: "
        f"{changed['reason']} |",
        "",
        "To change the copy, the command first removes the triggers that refuse an update. The "
        "chain has no key: a person who can write to the file can rewrite the events after the "
        "last head recorded outside it (architecture section 5.3).",
        "",
        "## Personal data",
        "",
        "Not counted here: the loader does not load buyers' personal columns, and this command "
        "reads only what the loader gives. `backend/tests/api/test_personal_data_whole_package.py` "
        "looks for their values in the answers of the API.",
        "",
    ]
    return "\n".join(lines)
