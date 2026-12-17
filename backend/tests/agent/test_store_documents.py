# ruff: noqa: E501
"""The documents read as the step that stores investigations changed them: the proposal, the
agent contracts, the README, the requirements table and the use cases (AC-103). Each changed
sentence is found once in its file in its new form and, where it had an old form, that is gone.
The criteria are in `ACCEPTANCE_STORE.md` in this folder.

Texts are compared with their white space collapsed, so a line break or the padding of a table
does not matter. In a table cell the bar of the file is written `|` here."""

import re
from pathlib import Path

import pytest

BACKEND = Path(__file__).resolve().parents[2]


def find_root() -> Path:
    for parent in Path(__file__).resolve().parents:
        if (parent / "docs" / "proposal" / "architecture.md").is_file():
            return parent
    raise AssertionError("the proposal documents were not found above this file")


ROOT = find_root()
FILES = {
    "A": ROOT / "docs" / "proposal" / "architecture.md",
    "C": ROOT / "docs" / "proposal" / "agent-contracts.md",
    "R": ROOT / "README.md",
    "T": ROOT / "docs" / "requirements" / "rtm.md",
    "U": ROOT / "docs" / "requirements" / "use-cases.md",
}


def normal(text: str) -> str:
    return " ".join(text.split())


def text_of(key: str) -> str:
    return normal(FILES[key].read_text(encoding="utf-8"))


# (row, file, old text or None, new text)
CHANGES: list[tuple[str, str, str | None, str]] = [
    (
        "A1",
        "A",
        "Running one case: the agent, the checker, the agreement, at most one re-run on the upper tier and the rules-only stand-in; it returns the case's investigations, check reports and agreement to its caller and stores nothing yet (section 4.5)",
        "Running one case (the agent, the checker, the agreement, at most one re-run on the upper tier and the rules-only stand-in), and running a chosen set of cases, storing each through the workflow store as it finishes (section 4.5)",
    ),
    (
        "A2",
        "A",
        "and the workflow store once it stores cases;",
        "and the workflow store;",
    ),
    (
        "A3",
        "A",
        "The batch run calls the agent, then the checker, and returns the investigations, the check reports and the agreement to its caller; storing them, and the command `mra agent run` that will do it, are a later step (section 4.5).",
        "The batch run calls the agent, then the checker; the command `mra agent run` stores each finished case, with its investigations, check reports and agreement, through the workflow store (section 4.5).",
    ),
    (
        "A4",
        "A",
        "SQLite: proposals, approvals, determinations,<br/>consents, audit",
        "SQLite: proposals, approvals, determinations,<br/>consents, investigations, audit",
    ),
    (
        "A5",
        "A",
        None,
        "def record_case(merchant_id: str, new: NewCase, actor: Actor) -> RecordedCase # investigations only; an AGENT or SYSTEM actor (section 4.5)",
    ),
    (
        "A6a",
        "A",
        None,
        "| `investigations` | merchant, investigation id, attempt, order, source, status, failure class, tier, model asked and served, effort, prompt version, input hash, tokens, cost in micro-cents, the checked result and the facts it cites (only when the checker accepted it unchanged), the owner the model named when the checker replaced it, the steps without their messages, started and completed, recorded by and at | One row per attempt; a later run of the same id is a new attempt; a row cannot be changed or deleted |",
    ),
    (
        "A6b",
        "A",
        None,
        "| `investigation_cases` | id, merchant, order, run id, decision kind, shown, agreement, escalation reasons, the finding's figures, the shown run, recorded by and at | One row per stored case; a row cannot be changed or deleted |",
    ),
    (
        "A6c",
        "A",
        None,
        "| `investigation_case_runs` | case, position, investigation and attempt, reused, servable, check disposition, the eleven rule outcomes, issue codes, owner replaced, text replaced, agreement | The check and agreement each run got in that case; a row cannot be changed or deleted |",
    ),
    (
        "A7",
        "A",
        "5. Proposals and audit events are stored with their merchant and served only through scoped routes; investigations and their transcripts will be too, once they are stored (section 4.5).",
        "5. Proposals, investigations with their steps, and audit events are stored with their merchant and served only through scoped routes (section 4.5).",
    ),
    (
        "A8",
        "A",
        "`run_case` in `mra.batch` runs one case and returns its investigations, check reports and agreement to its caller; it stores nothing. The rest of this paragraph, the command and the storing it does, is a later step; section 2.3 lists no table for it yet.",
        "`run_case` in `mra.batch` runs one case and returns its investigations, check reports and agreement; `run_batch` runs a chosen set and stores each case.",
    ),
    (
        "A9",
        "A",
        "Each finished investigation is checked and stored at once, with its check report and agreement, through the workflow store, so the run can stop and resume. A case already stored under the same input hash, prompt version, model and effort is skipped; `--force` reruns it.",
        "Each finished case is stored at once, with its check reports and agreement, through the workflow store, so the run can stop and resume. An investigation already stored under the same input hash, prompt version, model and effort, completed and accepted by the checker, is not asked again but checked again against today's decision; a failed or rejected one is run again as a new attempt; `--force` reruns every one. Only text the checker accepted unchanged is stored; of other runs the store keeps the outcome, the check, the usage and the steps. A hard cap on spend (`run_budget_cents`) holds a worst-case reserve for each case in flight.",
    ),
    (
        "A10",
        "A",
        "Once it stores each case (above) it is resumable and runs again the cases a limit stopped, so a low limit lengthens the run and breaks nothing; until then such a case is shown rules-only.",
        "It stores each case as it finishes, so it is resumable: a case a limit stopped is shown rules-only and run again by the next run of the command, and a run stops starting cases after three such cases in a row. A low limit lengthens the run and breaks nothing.",
    ),
    (
        "A11",
        "A",
        "Both runs are kept in the case's record, and stored with it once cases are stored (section 4.5).",
        "Both runs are kept in the case's record and stored with it (section 4.5).",
    ),
    (
        "A12",
        "A",
        'Failed, "Rules only"; once cases are stored, a later pass runs it again with a backoff that honours `retry-after` (section 4.5) |',
        'Failed, "Rules only"; the next run of `mra agent run` runs it again, and a run stops starting cases after three such cases in a row; the service\'s `retry-after` is not read (section 4.5) |',
    ),
    (
        "A13",
        "A",
        "Once runs are stored (section 4.5), a recorded run can be moved between machines with `mra agent export` and `mra agent import`; it is not committed, because it is derived from the organisers' data.",
        "Runs are stored in the workflow database (section 4.5); moving a recorded run between machines (`mra agent export`, `mra agent import`) is not built, and a recorded run is not committed, because it is derived from the organisers' data.",
    ),
    (
        "A14",
        "A",
        "| Trace | Every message, tool call and result is stored per case, so a surprising score can be read without rerunning |",
        "| Trace | Each investigation's steps are stored with it: per model turn the serving model, message id, stop reason and tokens; per tool call the tool, whether it erred and the record ids it returned. The model's own messages and the raw tool results are not stored, so a surprising score is read from the checked result, the check report and the steps |",
    ),
    (
        "A15",
        "A",
        "| Status, steps so far, result, check report, agreement, source, model served, usage | 404, 501 in engine mode |",
        "| Status, tool steps, result with the facts its references cite (only text the checker accepted unchanged), check report, agreement, source, model served, usage | 404 |",
    ),
    (
        "A16",
        "A",
        "The live re-run from the screen is cut; the investigation tab is to read the stored investigation, which is not stored yet (section 4.5).",
        "The live re-run from the screen is cut; the investigation tab reads the stored investigation (section 4.5).",
    ),
    (
        "A17",
        "A",
        "the orders, findings, proposals, consents, audit events and cause catalogue answer from the engine, the action policy and the store, and the overview, measures, recommendation, investigation read and bank summary answer `501 NOT_AVAILABLE_YET`.",
        "the orders, findings, proposals, consents, audit events, cause catalogue, overview, measures, recommendation, bank summary and investigation read answer from the engine, the action policy and the store, and only the regeneration of the recommendation answers `501 NOT_AVAILABLE_YET` (in both modes).",
    ),
    (
        "A18",
        "A",
        "| `routes_agent.py`, case screen tab |",
        "| case screen tab (the read route is in `routes_orders.py`) |",
    ),
    (
        "C1",
        "C",
        "is carried by every investigation.",
        "is carried by every investigation and stored with every live one.",
    ),
    (
        "R1",
        "R",
        "the overview, measures, recommendation and investigation read answer `501 NOT_AVAILABLE_YET` rather than invented content",
        "the investigation read serves what `mra agent run` stored, only the regeneration of the recommendation answers `501 NOT_AVAILABLE_YET` rather than invented content",
    ),
    (
        "R2",
        "R",
        "The investigation agent, its checker and most screens are still to build.",
        "The investigation agent, its checker and the command that runs and stores it are built; most screens are still to build.",
    ),
    (
        "R3",
        "R",
        "The overview, measures, recommendation, investigation read and the bank summary answer `501 NOT_AVAILABLE_YET`, and every write route answers `501` in sample mode.",
        "The investigation read serves stored investigations. Only the regeneration of the recommendation answers `501 NOT_AVAILABLE_YET` in engine mode, and every write route answers `501` in sample mode.",
    ),
    (
        "R4",
        "R",
        "| Investigation agent and its checker | Still to build | |",
        "| Investigation agent, its checker and `mra agent run` (`backend/src/mra/agent/`, `guard/`, `batch/`) | Built and tested | Investigates an order on the routine tier and once more on the upper tier when needed, checks every answer, falls back to the rules-only draft, and stores each case; it was run over every exception order of the organisers' data on 17 December 2026 and the results are in `docs/generated/agent-eval.md` (the store itself is not committed) |",
    ),
    (
        "R5",
        "R",
        "One command uses it today, `mra agent smoke`: it investigates one order with a real model call on each tier (or on one, with `--tier`) and prints the cost.",
        "Two commands use it: `mra agent smoke` investigates one order with a real model call on each tier (or on one, with `--tier`) and prints the cost; `mra agent run` investigates one order or a merchant's exceptions and stores each case (see [Run the agent](#run-the-agent)).",
    ),
    (
        "R6",
        "R",
        "Proposals, approvals, determinations, consent and the audit trail live in one SQLite file",
        "Proposals, approvals, determinations, consent, the agent's investigations and the audit trail live in one SQLite file",
    ),
    (
        "R7",
        "R",
        "Every other merchant route (the overview, measures, the recommendation and the investigation read) answers `501 NOT_AVAILABLE_YET`, so no figure of the sample is ever shown under a real merchant id.",
        "The investigation read and an order's latest investigation serve what `mra agent run` stored for the current rule run, and a run's text only when the checker accepted it unchanged. The overview and the measures answer from the engine's figures for the signed-in merchant.",
    ),
    (
        "T1",
        "T",
        "the overview, measures, recommendation, investigation read and bank summary answer `501 NOT_AVAILABLE_YET`; without the package",
        "the investigation read serves what `mra agent run` stored; only the regeneration of the recommendation answers `501 NOT_AVAILABLE_YET`; without the package",
    ),
    (
        "T2",
        "T",
        "while the overview, measures, recommendation, investigation read and bank summary answer `501` there (section 3)",
        "while the regeneration of the recommendation answers `501` there (section 3)",
    ),
    (
        "T3",
        "T",
        "With the data package set, the overview, measures, recommendation and investigation read answer `501 NOT_AVAILABLE_YET`",
        "With the data package set, the recommendation answers from the rules for the signed-in merchant (only its regeneration answers `501 NOT_AVAILABLE_YET`), the investigation read serves stored investigations",
    ),
    (
        "T4",
        "T",
        "Built in part: no History tab (FS-07); investigation events wait for the agent (AI-05)",
        "Built in part: no History tab (FS-07); `mra agent run` writes each stored investigation's events",
    ),
    (
        "U1",
        "U",
        "| In part: the ORD-02095 finding is built and tested; investigation and tab planned (AI-05, FS-09) |",
        "| In part: the ORD-02095 finding is built and tested; investigations are stored and served by `GET …/investigations/{investigationId}`; the tab (FS-09) and a stored run on the data package are missing |",
    ),
]

ROWS = [pytest.param(row, file, old, new, id=row) for row, file, old, new in CHANGES]


@pytest.mark.parametrize(("row", "file", "old", "new"), ROWS)
def test_ac103_the_new_text_is_found_once(row: str, file: str, old: str | None, new: str) -> None:
    del row, old
    assert text_of(file).count(normal(new)) == 1


@pytest.mark.parametrize(("row", "file", "old", "new"), [r for r in ROWS if r.values[2]])
def test_ac103_the_old_text_is_gone(row: str, file: str, old: str | None, new: str) -> None:
    del row, new
    assert old is not None
    assert normal(old) not in text_of(file)


# Sentences that were true before the agent was built and are false for good.
GONE_FOR_GOOD = [
    ("R", "No AI runs today."),
    ("R", "the agent, which is still to build"),
    ("T", "Not built: the agent, the checker,"),
    ("R", "no run over the organisers' data has been made"),
    # the recommendation answers from the engine; only its regeneration answers 501
    ("A", "and the recommendation answers `501 NOT_AVAILABLE_YET`"),
    ("R", "and the recommendation answers `501 NOT_AVAILABLE_YET`"),
    ("R", "The recommendation answers `501 NOT_AVAILABLE_YET`"),
    ("T", "stored; the recommendation answers `501 NOT_AVAILABLE_YET`;"),
    ("T", "while the recommendation answers `501` there"),
]


@pytest.mark.parametrize(("file", "old"), GONE_FOR_GOOD)
def test_ac103_the_sentences_that_the_agent_made_false_are_gone(file: str, old: str) -> None:
    assert normal(old) not in text_of(file)


def lines_of(key: str) -> list[str]:
    return [normal(line) for line in FILES[key].read_text(encoding="utf-8").splitlines()]


def test_ac103_the_new_function_follows_the_determination_function() -> None:
    lines = lines_of("A")
    after = [
        i
        for i, ln in enumerate(lines)
        if ln.startswith("def record_determination_and_propose(merchant_id: str")
    ]
    assert len(after) == 1
    assert lines[after[0] + 1].startswith(
        "def record_case(merchant_id: str, new: NewCase, actor: Actor)"
    )


def test_ac103_the_three_tables_follow_the_consents_row_in_order() -> None:
    lines = lines_of("A")
    start = [i for i, ln in enumerate(lines) if ln.startswith("| `consents` |")]
    assert len(start) == 1
    names = [ln.split("|")[1].strip() for ln in lines[start[0] + 1 : start[0] + 4]]
    assert names == ["`investigations`", "`investigation_cases`", "`investigation_case_runs`"]


def test_ac103_the_old_test_name_is_gone_from_the_requirements_table() -> None:
    old_name = "test_" + "ac10_the_investigation_read_is_501_for_every_id"
    assert old_name not in text_of("T")


def test_ac103_the_readme_has_one_section_on_running_the_agent_before_testing() -> None:
    text = FILES["R"].read_text(encoding="utf-8")
    headings = re.findall(r"^## .+$", text, flags=re.MULTILINE)
    assert headings.count("## Run the agent") == 1
    assert headings.index("## Run the agent") < headings.index("## Testing")
    section = normal(text.split("## Run the agent", 1)[1].split("\n## ", 1)[0])
    for needed in (
        "mra agent run --data",
        "--merchant",
        "[--order ID]",
        "[--limit N]",
        "[--pool N]",
        "[--force]",
        "ANTHROPIC_API_KEY",
        "`run_budget_cents`",
        "USD 15",
    ):
        assert needed in section, needed
