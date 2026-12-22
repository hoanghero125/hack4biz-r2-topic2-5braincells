"""`mra audit controls`: the counts of the controls over every proposal (`mra.control_counts`).
It runs over the mini data set, whose 26 proposals include 4 held for a determination; the last
test needs the organisers' package and compares the committed document with a new one."""

import json
from pathlib import Path
from typing import Any

import pytest

from mra.cli import main
from mra.control_counts import holds
from tests.api.proposal_support import MINI_ROOT

GENERATED = Path(__file__).resolve().parents[3] / "docs" / "generated"
NAMES = ("control-counts.md", "control-counts.json")


def write(data: Path, out: Path) -> dict[str, Any]:
    assert main(["audit", "controls", "--data", str(data), "--out", str(out)]) == 0
    report: dict[str, Any] = json.loads((out / NAMES[1]).read_text(encoding="utf-8"))
    return report


def test_every_forbidden_step_is_refused_and_every_approved_export_is_made(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    workflow = tmp_path / "untouched.sqlite3"
    monkeypatch.setenv("MRA_DB_PATH", str(workflow))
    report = write(MINI_ROOT, tmp_path / "out")
    totals, kinds = report["totals"], report["refusals"]

    assert not workflow.exists()
    assert (totals["proposals"], kinds["held"]["refused"]) == (26, 4)
    assert totals["export_attempts"] == totals["exported"] == 22
    assert totals["exported_with_required_approvers"] == 22
    assert all(k["went_through"] == 0 for k in kinds.values())
    assert kinds["export_none"]["errors"] == {"INVALID_STATE": 26}
    assert kinds["approve_bank"]["logged"] == kinds["approve_agent"]["logged"] == 22
    assert 0 < kinds["export_first"]["attempts"] <= totals["needs_2"]
    assert kinds["same_person"]["errors"] == {
        "SECOND_APPROVER_MUST_DIFFER": kinds["same_person"]["attempts"]
    }
    assert kinds["same_person"]["logged"] == 0
    # three mini orders are cause pending with no finding: their proposals cite no record
    assert totals["proposals_with_records"] == 23
    assert totals["exception_orders"] - totals["exception_orders_with_records"] == 3
    assert totals["findings_with_records"] == totals["findings"] > 0
    assert report["missing_refs"] == {"findings": 0, "proposals": 0}
    audit = report["audit"]
    assert audit["verifies"] and audit["events_verified"] == audit["events"] > 26
    assert audit["changed_copy"]["verifies"] is False
    assert audit["changed_copy"]["named_event"] == audit["changed_copy"]["changed_event"]


def test_two_runs_write_the_same_files(tmp_path: Path) -> None:
    write(MINI_ROOT, tmp_path / "first")
    write(MINI_ROOT, tmp_path / "second")
    for name in NAMES:
        assert (tmp_path / "first" / name).read_bytes() == (tmp_path / "second" / name).read_bytes()


def test_a_step_that_goes_through_is_not_passed(tmp_path: Path) -> None:
    report = write(MINI_ROOT, tmp_path)
    assert holds(report)
    report["refusals"]["export_none"]["went_through"] = 1
    assert not holds(report)


def test_the_committed_document_is_what_the_command_writes(data_root: Path, tmp_path: Path) -> None:
    write(data_root, tmp_path)
    for name in NAMES:
        assert (tmp_path / name).read_bytes() == (GENERATED / name).read_bytes()
