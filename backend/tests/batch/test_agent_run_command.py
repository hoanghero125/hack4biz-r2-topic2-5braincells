"""The command `mra agent run` (AC-123 to AC-128): it needs a model, checks its options, runs one
order or a merchant's exceptions, stores each case, resumes, stops early with its own exit code and
prints labels and figures only. The criteria are in `ACCEPTANCE_STORE.md` in this folder.

The SDK is a stand-in `anthropic` module whose `Anthropic` gives a fake, and the key is a sentinel,
as in the tests of `agent smoke`: no test reads a real key or opens a socket (the fixture of this
folder refuses both)."""

import json
import re
import sqlite3
import sys
import types
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

import mra.core.params as params_module
from mra import cli
from mra.core.params import DEFAULT_AGENT_PARAMS, DEFAULT_PARAMS, Kind, Param
from mra.core.pipeline import run_identity
from mra.workflow import WorkflowStore
from tests.agent.loop_support import ROUTINE_MODEL, UPPER_MODEL
from tests.agent.test_client import FakeMessage, FakeSdk, FakeUsage
from tests.batch.run_support import (
    EXCEPTIONS,
    PENDING_ORDERS,
    SOME_ORDER,
    good_answer,
    merchant_id,
    price_of,
    with_explanation,
)
from tests.batch.test_smoke import stand_in_sdk_module
from tests.core.causes_support import MINI, mini_dataset
from tests.workflow.support import (
    AGENT,
    MERCHANT_A,
    new_proposal,
    without_triggers,
)

KEY = "not-a-key-run-sentinel"
PHRASE = "quokka zebra sentinel phrase"
USAGE = (100, 20)
SUMMARY_LABELS = [
    "run",
    "merchant",
    "selected",
    "refused",
    "stored",
    "shown",
    "runs",
    "failures",
    "tokens",
    "cost USD",
    "budget USD",
    "stopped",
    "note",
]


def argv(db: Path | None, *more: str, order: str | None = SOME_ORDER) -> list[str]:
    found = ["agent", "run", "--data", str(MINI), "--merchant", merchant_id()]
    if order is not None:
        found += ["--order", order]
    if db is not None:
        found += ["--db", str(db)]
    return found + list(more)


def code_of(arguments: list[str]) -> int:
    try:
        return cli.main(arguments)
    except SystemExit as stop:
        return int(stop.code or 0)


def message(blocks: list[dict[str, Any]], model: str, *, stop: str = "end_turn") -> FakeMessage:
    return FakeMessage(blocks, stop_reason=stop, model=model, usage=FakeUsage(*USAGE, 0, 0))


def chain(
    order: str,
    found: dict[str, Any] | None = None,
    model: str = ROUTINE_MODEL,
    *extra: dict[str, Any],
) -> list[FakeMessage]:
    """The two messages of one investigation: the dossier call, then the answer."""
    use = {
        "type": "tool_use",
        "id": "toolu_1",
        "name": "get_order_dossier",
        "input": {"order_id": order},
    }
    text = {"type": "text", "text": json.dumps(found or good_answer(order), ensure_ascii=False)}
    return [message([use, *extra], model, stop="tool_use"), message([text], model)]


def queue(orders: list[str]) -> list[FakeMessage]:
    """What the model says for each order, in order: the routine run and, for an order that goes
    up, the upper run."""
    said: list[FakeMessage] = []
    for order in orders:
        said += chain(order)
        if order in PENDING_ORDERS:
            said += chain(order, model=UPPER_MODEL)
    return said


@pytest.fixture
def sdk(monkeypatch: pytest.MonkeyPatch) -> FakeSdk:
    fake = FakeSdk()
    stand_in_sdk_module(monkeypatch, fake)
    monkeypatch.setenv("ANTHROPIC_API_KEY", KEY)
    return fake


def refusing_sdk(monkeypatch: pytest.MonkeyPatch, status: int = 429) -> SimpleNamespace:
    """A stand-in SDK whose every request is refused with an error status."""

    class Status(Exception):
        status_code = status

    class Connection(Exception):
        pass

    class Timeout(Connection):
        pass

    state = SimpleNamespace(calls=0)

    class Endpoint:
        def create(self, **request: Any) -> Any:
            state.calls += 1
            raise Status("refused")

    class Options:
        messages = Endpoint()
        beta = SimpleNamespace(messages=Endpoint())

    class Sdk:
        def with_options(self, **options: Any) -> Options:
            return Options()

    module = types.ModuleType("anthropic")
    module.APIConnectionError = Connection  # type: ignore[attr-defined]
    module.APITimeoutError = Timeout  # type: ignore[attr-defined]
    module.APIStatusError = Status  # type: ignore[attr-defined]
    module.Anthropic = lambda: Sdk()  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "anthropic", module)
    monkeypatch.setenv("ANTHROPIC_API_KEY", KEY)
    return state


def read(capsys: pytest.CaptureFixture[str]) -> tuple[str, str]:
    captured = capsys.readouterr()
    return captured.out, captured.err


def lines_of(text: str) -> list[str]:
    return [ln for ln in text.splitlines() if ln.strip()]


def db_counts(db: Path) -> dict[str, int]:
    conn = sqlite3.connect(db)
    try:
        return {
            t: int(conn.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0])
            for t in ("investigation_cases", "investigations", "investigation_case_runs")
        }
    finally:
        conn.close()


# --- AC-123: a model is needed ------------------------------------------------------


@pytest.mark.parametrize("key", [None, "", "   "], ids=["missing", "empty", "blank"])
def test_ac123_without_a_key_one_line_names_the_variable_and_nothing_is_built(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    tmp_path: Path,
    key: str | None,
) -> None:
    built: list[object] = []
    stand_in_sdk_module(monkeypatch, FakeSdk())
    sys.modules["anthropic"].Anthropic = lambda: built.append(1)  # type: ignore[attr-defined]
    if key is not None:
        monkeypatch.setenv("ANTHROPIC_API_KEY", key)
    db = tmp_path / "run.sqlite3"
    assert code_of(argv(db)) == 4
    out, err = read(capsys)
    assert len(lines_of(out + err)) == 1 and "ANTHROPIC_API_KEY" in out + err
    assert built == [] and not db.exists()


def test_ac123_without_the_extra_the_clients_message_is_printed(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    monkeypatch.setitem(sys.modules, "anthropic", None)
    monkeypatch.setenv("ANTHROPIC_API_KEY", KEY)
    db = tmp_path / "run.sqlite3"
    assert code_of(argv(db)) == 4
    out, err = read(capsys)
    assert "optional extra 'ai' is not installed" in out + err
    assert KEY not in out + err and not db.exists()


@pytest.mark.parametrize("variable", list(cli.REDIRECTING_VARIABLES))
def test_ac123_a_redirecting_variable_stops_the_command_and_its_value_is_not_printed(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    tmp_path: Path,
    variable: str,
) -> None:
    value = "http://sentinel-value.example:3128"
    built: list[object] = []
    stand_in_sdk_module(monkeypatch, FakeSdk())
    sys.modules["anthropic"].Anthropic = lambda: built.append(1)  # type: ignore[attr-defined]
    monkeypatch.setenv("ANTHROPIC_API_KEY", KEY)
    monkeypatch.setenv(variable, value)
    db = tmp_path / "run.sqlite3"
    assert code_of(argv(db)) == 4
    out, err = read(capsys)
    assert variable in out + err and value not in out + err and KEY not in out + err
    assert len(lines_of(out + err)) == 1
    assert built == [] and not db.exists()


@pytest.mark.parametrize("variable", ["ANTHROPIC_LOG", "ANTHROPIC_BASE_URL", "HTTPS_PROXY"])
def test_ac123_a_redirecting_variable_that_is_only_in_the_env_file_stops_the_command(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    tmp_path: Path,
    variable: str,
) -> None:
    value = "https://sentinel-host.example/v1"
    env_file = tmp_path / ".env"
    env_file.write_text(f"{variable}={value}\n", encoding="utf-8")
    monkeypatch.setattr("mra.env.env_file_path", lambda: env_file)
    monkeypatch.setenv(variable, "placeholder")  # so that teardown restores the environment
    monkeypatch.delenv(variable)
    built: list[object] = []
    stand_in_sdk_module(monkeypatch, FakeSdk())
    sys.modules["anthropic"].Anthropic = lambda: built.append(1)  # type: ignore[attr-defined]
    monkeypatch.setenv("ANTHROPIC_API_KEY", KEY)
    db = tmp_path / "run.sqlite3"
    assert code_of(argv(db)) == 4
    out, err = read(capsys)
    assert variable in out + err and value not in out + err and KEY not in out + err
    assert len(lines_of(out + err)) == 1
    assert built == [] and not db.exists()


# --- AC-124: the options ------------------------------------------------------------


def test_ac124_the_data_folder_is_required_even_when_the_environment_names_one(
    sdk: FakeSdk,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    tmp_path: Path,
) -> None:
    monkeypatch.setenv("MRA_DATA_DIR", str(MINI))
    db = tmp_path / "run.sqlite3"
    arguments = [
        "agent",
        "run",
        "--merchant",
        merchant_id(),
        "--order",
        SOME_ORDER,
        "--db",
        str(db),
    ]
    assert code_of(arguments) == 2
    out, err = read(capsys)
    assert "--data" in err and "invalid choice" not in err
    assert sdk.calls == [] and not db.exists()


@pytest.mark.parametrize(
    ("merchant", "order"),
    [("NO-SUCH-MERCHANT", SOME_ORDER), (None, "ORD-9999"), (None, "ORD-0001")],
    ids=["unknown merchant", "unknown order", "order of another merchant"],
)
def test_ac124_an_unknown_merchant_or_an_order_not_in_the_run_exits_two_with_one_line(
    sdk: FakeSdk,
    capsys: pytest.CaptureFixture[str],
    tmp_path: Path,
    merchant: str | None,
    order: str,
) -> None:
    db = tmp_path / "run.sqlite3"
    arguments = [
        "agent", "run", "--data", str(MINI), "--merchant", merchant or merchant_id(),
        "--order", order, "--db", str(db),
    ]  # fmt: skip
    assert code_of(arguments) == 2
    out, err = read(capsys)
    assert len(lines_of(out + err)) == 1
    assert sdk.calls == [] and not db.exists()


@pytest.mark.parametrize(
    "option",
    [
        ["--limit", "0"],
        ["--limit", "-1"],
        ["--pool", "0"],
        ["--pool", "run_pool_max_plus_one"],
    ],
    ids=["limit 0", "limit -1", "pool 0", "pool above the largest"],
)
def test_ac124_an_option_out_of_range_exits_two(
    sdk: FakeSdk, capsys: pytest.CaptureFixture[str], tmp_path: Path, option: list[str]
) -> None:
    if option[1] == "run_pool_max_plus_one":
        largest = DEFAULT_AGENT_PARAMS.run_pool_max.value
        option = [option[0], str(largest + 1)]
    db = tmp_path / "run.sqlite3"
    assert code_of(argv(db, *option)) == 2
    out, err = read(capsys)
    assert option[0] in err and "invalid choice" not in err
    assert sdk.calls == [] and not db.exists()


def test_ac124_a_pool_of_the_largest_allowed_size_is_accepted(sdk: FakeSdk, tmp_path: Path) -> None:
    largest = DEFAULT_AGENT_PARAMS.run_pool_max.value
    sdk.outcomes.extend(chain(SOME_ORDER))
    assert code_of(argv(tmp_path / "run.sqlite3", "--pool", str(largest))) == 0


# --- AC-125: one order --------------------------------------------------------------


def test_ac125_one_case_line_then_the_summary_in_the_order_of_the_design(
    sdk: FakeSdk, capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    sdk.outcomes.extend(chain(SOME_ORDER))
    db = tmp_path / "run.sqlite3"
    assert code_of(argv(db)) == 0
    out, err = read(capsys)
    assert err == ""
    lines = lines_of(out)
    cost = 2 * (USAGE[0] * price_of()[0] + USAGE[1] * price_of()[1]) / 10**8
    assert lines[0] == (
        f"case {SOME_ORDER}: shown LIVE, agreement AGREE, runs routine:COMPLETED/PASS,"
        f" cost USD {cost:.8f}"
    )
    assert [ln.split(":")[0] for ln in lines[1:]] == SUMMARY_LABELS
    summary = dict(ln.split(": ", 1) for ln in lines[1:])
    assert summary["run"] == run_identity(mini_dataset().manifest_digest, DEFAULT_PARAMS)
    assert summary["merchant"] == merchant_id()
    assert summary["selected"] == "1"
    assert summary["stored"] == "1, unchanged: 0, not started: 0"
    assert summary["shown"] == "LIVE 1, RULES_ONLY 0, NO_ACTION 0, NOTHING 0"
    assert summary["runs"] == "new routine 1, new upper 0, reused 0, escalated 0"
    assert summary["failures"] == "none"
    assert summary["tokens"] == "input 200, output 40, cache read 0, cache write 0"
    assert summary["cost USD"] == f"{cost:.8f}"
    assert summary["budget USD"] == "15.00000000, reserve per case USD: 1.50000000, over reserve: 0"
    assert summary["stopped"] == "none"
    assert summary["note"] == "cache writes are priced at the input price"
    assert sdk.outcomes == []
    assert db_counts(db)["investigation_cases"] == 1


def test_ac125_the_case_is_in_the_file_under_the_current_run(sdk: FakeSdk, tmp_path: Path) -> None:
    sdk.outcomes.extend(chain(SOME_ORDER))
    db = tmp_path / "run.sqlite3"
    assert code_of(argv(db)) == 0
    with WorkflowStore(db) as store:
        run_id = run_identity(mini_dataset().manifest_digest, DEFAULT_PARAMS)
        view = store.latest_case(merchant_id(), SOME_ORDER, run_id)
        assert view is not None and view.shown.value == "LIVE"
        assert view.shown_run is not None and view.shown_run.investigation.attempt == 1


def test_ac125_with_no_db_option_the_file_named_by_the_environment_is_used(
    sdk: FakeSdk, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    sdk.outcomes.extend(chain(SOME_ORDER))
    named = tmp_path / "named" / "env.sqlite3"
    monkeypatch.setenv("MRA_DB_PATH", str(named))
    monkeypatch.chdir(tmp_path)
    assert code_of(argv(None)) == 0
    assert db_counts(named)["investigation_cases"] == 1
    assert not (tmp_path / "var").exists()


# --- AC-126: the exceptions ---------------------------------------------------------


def test_ac126_one_case_per_exception_and_the_counts_equal_the_rows_and_a_second_run_is_silent(
    sdk: FakeSdk, capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    sdk.outcomes.extend(queue(EXCEPTIONS))
    db = tmp_path / "run.sqlite3"
    assert code_of(argv(db, "--pool", "1", order=None)) == 0
    out, err = read(capsys)
    assert err == "" and sdk.outcomes == []
    lines = lines_of(out)
    case_lines = [ln for ln in lines if ln.startswith("case ")]
    assert [ln.split(":")[0] for ln in case_lines] == [f"case {o}" for o in EXCEPTIONS]
    pending = rf"case {PENDING_ORDERS[0]}: shown RULES_ONLY, agreement NO_OPINION, runs "
    assert re.match(
        pending + r"routine:COMPLETED/PASS, upper:COMPLETED/PASS, rules:COMPLETED/[A-Z_]+, "
        r"cost USD \d\.\d{8}$",
        case_lines[EXCEPTIONS.index(PENDING_ORDERS[0])],
    )
    summary = dict(ln.split(": ", 1) for ln in lines if not ln.startswith("case "))
    assert summary["selected"] == str(len(EXCEPTIONS))
    assert summary["stored"] == f"{len(EXCEPTIONS)}, unchanged: 0, not started: 0"
    assert summary["shown"] == "LIVE 6, RULES_ONLY 2, NO_ACTION 0, NOTHING 0"
    assert summary["runs"] == "new routine 8, new upper 2, reused 0, escalated 2"
    assert summary["stopped"] == "none"
    stored = db_counts(db)
    assert stored["investigation_cases"] == len(EXCEPTIONS)
    assert stored["investigations"] == 8 + 2 + 2  # routine, upper and the two rules-only drafts

    asked = len(sdk.calls)
    code = code_of(argv(db, "--pool", "1", order=None))
    again, err = read(capsys)
    assert code == 0 and err == "" and len(sdk.calls) == asked  # the queue is empty anyway
    case_lines = [ln for ln in lines_of(again) if ln.startswith("case ")]
    assert len(case_lines) == len(EXCEPTIONS)
    assert all(ln.endswith(", unchanged") for ln in case_lines)
    summary = dict(ln.split(": ", 1) for ln in lines_of(again) if not ln.startswith("case "))
    assert summary["stored"] == f"0, unchanged: {len(EXCEPTIONS)}, not started: 0"
    assert summary["runs"].startswith("new routine 0, new upper 0, reused ")
    assert summary["tokens"] == "input 0, output 0, cache read 0, cache write 0"
    assert summary["cost USD"] == "0.00000000"
    assert db_counts(db) == stored


# --- AC-127: the exit codes ---------------------------------------------------------


def test_ac127_exit_five_when_every_request_fails_with_a_rate_limit(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    state = refusing_sdk(monkeypatch)
    db = tmp_path / "run.sqlite3"
    assert code_of(argv(db)) == 5
    out, _ = read(capsys)
    assert state.calls == 1
    assert "failures: API_ERROR 1" in out
    assert db_counts(db)["investigation_cases"] == 1


def test_ac127_exit_five_when_the_budget_is_below_one_reserve_and_no_case_starts(
    sdk: FakeSdk,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    tmp_path: Path,
) -> None:
    reserve = DEFAULT_AGENT_PARAMS.case_cost_reserve_cents.value
    below = Param(reserve - 1, Kind.OURS, "a budget below one reserve")
    small = replace(DEFAULT_AGENT_PARAMS, run_budget_cents=below)
    monkeypatch.setattr(params_module, "DEFAULT_AGENT_PARAMS", small)
    if hasattr(cli, "DEFAULT_AGENT_PARAMS"):
        monkeypatch.setattr(cli, "DEFAULT_AGENT_PARAMS", small)
    db = tmp_path / "run.sqlite3"
    assert code_of(argv(db)) == 5
    out, _ = read(capsys)
    assert "stopped: BUDGET" in out and sdk.calls == []


def test_ac127_exit_one_on_a_database_whose_audit_chain_is_broken(
    sdk: FakeSdk, tmp_path: Path
) -> None:
    db = tmp_path / "run.sqlite3"
    with WorkflowStore(db) as store:
        store.create_proposal(MERCHANT_A, new_proposal(), AGENT)
    with without_triggers(db) as conn:
        conn.execute("UPDATE audit_events SET actor_id = 'U-FORGED' WHERE sequence = 1")
    assert code_of(argv(db)) == 1
    assert sdk.calls == []


def test_ac127_exit_two_on_a_file_that_is_not_a_workflow_database(
    sdk: FakeSdk, capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    db = tmp_path / "plain.txt"
    db.write_text("this is not a database, only text", encoding="utf-8")
    assert code_of(argv(db)) == 2
    out, err = read(capsys)
    assert len(lines_of(err)) == 1 and "invalid choice" not in err and out == ""
    assert sdk.calls == []
    assert db.read_text(encoding="utf-8") == "this is not a database, only text"


# --- AC-128: what is printed --------------------------------------------------------


def test_ac128_no_text_of_an_answer_or_a_tool_input_and_no_key_reaches_the_output(
    sdk: FakeSdk, capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    accepted, rejected, tool = "ORD-0043", "ORD-0046", "ORD-0048"
    nope = f"{{{{{rejected}.nope}}}}"
    sdk.outcomes.extend(chain(accepted, with_explanation(accepted, f"{PHRASE} accepted.")))
    sdk.outcomes.extend(chain(rejected, with_explanation(rejected, f"{PHRASE} rejected {nope}.")))
    refused = with_explanation(rejected, f"{PHRASE} rejected {nope}.")
    sdk.outcomes.extend(chain(rejected, refused, UPPER_MODEL))
    unknown = {
        "type": "tool_use",
        "id": "toolu_2",
        "name": "no_such_tool",
        "input": {"note": PHRASE},
    }
    sdk.outcomes.extend(chain(tool, None, ROUTINE_MODEL, unknown))
    db = tmp_path / "run.sqlite3"
    seen = ""
    for order in (accepted, rejected, tool):
        code_of(argv(db, "--pool", "1", order=order))
        out, err = read(capsys)
        assert out.startswith(f"case {order}:")
        seen += out + err
    assert "quokka" not in seen and PHRASE not in seen
    assert KEY not in seen
    assert sdk.outcomes == []
