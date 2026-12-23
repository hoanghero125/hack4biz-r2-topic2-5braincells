"""The command `mra agent rules-only`: with no model and no key, every exception gets the rules' own
reading, labelled as theirs; a case that is already there is never replaced."""

import sqlite3
from pathlib import Path

import pytest

from mra import cli
from mra.api.investigations import investigation_ref
from mra.api.schemas import InvestigationSource
from mra.core.params import DEFAULT_PARAMS
from mra.core.pipeline import run_identity, run_merchant
from mra.workflow import CaseShown, ProposalSource, WorkflowStore, verify_file
from tests.agent.test_client import FakeSdk
from tests.batch.run_support import SOME_ORDER, merchant_id
from tests.batch.test_agent_run_command import KEY, argv, queue
from tests.batch.test_smoke import stand_in_sdk_module
from tests.core.causes_support import MINI, mini_dataset

RUN = run_identity(mini_dataset().manifest_digest, DEFAULT_PARAMS)
EXCEPTIONS = sorted(
    (str(owner), str(order))
    for owner in mini_dataset().merchant_ids()
    for order, found in run_merchant(
        mini_dataset().scope(owner), DEFAULT_PARAMS
    ).assessments.items()
    if found.is_exception
)


def command(db: Path) -> list[str]:
    return ["agent", "rules-only", "--data", str(MINI), "--db", str(db)]


@pytest.fixture(autouse=True)
def no_key(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)


def test_every_exception_of_every_merchant_gets_the_rules_reading_and_says_so(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    db = tmp_path / "w.sqlite3"
    assert cli.main(command(db)) == 0
    assert f"Stored {len(EXCEPTIONS)} rules-only cases; 0 exceptions already had a case" in (
        capsys.readouterr().out
    )
    with WorkflowStore(db) as store:
        for owner, order in EXCEPTIONS:
            case = store.latest_case(owner, order, RUN)
            assert case is not None and case.shown is CaseShown.RULES_ONLY, order
            assert case.shown_run is not None
            stored = case.shown_run.investigation
            assert stored.source is ProposalSource.DETERMINISTIC
            assert (stored.model_asked, stored.model_served, stored.cost_microcents) == (
                None,
                None,
                0,
            )
            shown = investigation_ref(case)
            assert shown is not None and shown.source is InvestigationSource.DETERMINISTIC
    assert verify_file(db).ok


def test_running_it_again_stores_nothing(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    db = tmp_path / "w.sqlite3"
    assert cli.main(command(db)) == 0
    before = verify_file(db)
    capsys.readouterr()
    assert cli.main(command(db)) == 0
    assert f"Stored 0 rules-only cases; {len(EXCEPTIONS)} exceptions already had a case" in (
        capsys.readouterr().out
    )
    assert verify_file(db) == before


def test_an_answer_of_the_agent_stays_and_the_agent_can_still_run_afterwards(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    fake = FakeSdk()
    stand_in_sdk_module(monkeypatch, fake)

    def ask_the_model(db: Path) -> None:
        monkeypatch.setenv("ANTHROPIC_API_KEY", KEY)
        fake.outcomes = [*queue([SOME_ORDER])]
        assert cli.main(argv(db)) == 0
        monkeypatch.delenv("ANTHROPIC_API_KEY")

    def shown(db: Path) -> CaseShown:
        with WorkflowStore(db) as store:
            case = store.latest_case(merchant_id(), SOME_ORDER, RUN)
        assert case is not None
        return case.shown

    first = tmp_path / "agent-first.sqlite3"
    ask_the_model(first)
    assert cli.main(command(first)) == 0
    assert shown(first) is CaseShown.LIVE

    second = tmp_path / "rules-first.sqlite3"
    assert cli.main(command(second)) == 0
    assert shown(second) is CaseShown.RULES_ONLY
    ask_the_model(second)
    assert shown(second) is CaseShown.LIVE


def test_a_file_that_is_not_a_workflow_database_is_refused(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    db = tmp_path / "other.sqlite3"
    with sqlite3.connect(db) as made:
        made.execute("CREATE TABLE notes (id INTEGER)")
    assert cli.main(command(db)) == cli.EXIT_NO_DATA
    assert "not a workflow database" in capsys.readouterr().err


def test_the_evaluation_reads_a_store_with_no_live_run(tmp_path: Path) -> None:
    db = tmp_path / "w.sqlite3"
    assert cli.main(command(db)) == 0
    out = tmp_path / "out"
    assert cli.main(["agent", "eval", "--data", str(MINI), "--db", str(db), "--out", str(out)]) == 0
