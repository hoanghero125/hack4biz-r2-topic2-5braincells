"""The live smoke run (AC-98): one order through the routine tier and then the upper tier, the check
and the agreement of each, a block of figures per tier and a total cost. The client is always a
fake, so no key is read and no socket is opened (the package's fixture refuses both). The criteria
are in `ACCEPTANCE.md` in this folder.

The module under test is imported by name inside a fixture, so that each test fails by itself while
the module does not exist."""

import ast
import contextlib
import importlib
import json
import re
import sys
import types
from decimal import Decimal
from pathlib import Path
from typing import Any, SupportsIndex

import pytest

from mra import cli
from mra.agent.client import ModelCallError, ModelErrorKind
from mra.agent.types import Tier, Usage
from mra.batch.case import run_case
from mra.core.params import DEFAULT_AGENT_PARAMS
from mra.core.records import OrderId
from mra.guard.checker import Rule, RuleOutcome
from tests.agent.loop_support import (
    ROUTINE_MODEL,
    UPPER_MODEL,
    ScriptedClient,
    dossier_call,
    reply,
    tools_turn,
)
from tests.agent.test_client import FakeMessage, FakeSdk, FakeUsage
from tests.agent.tool_support import personal_leaks
from tests.batch.test_case import GOOD, OTHER_CAUSE, REJECTED_SAME_CAUSE, body, said
from tests.core.causes_support import MINI, scope_of
from tests.core.policy_support import mini_merchant_run

ORDER = "ORD-0043"
SENTINEL_KEY = "not-a-key-smoke-sentinel"
SRC = Path(__file__).resolve().parents[2] / "src" / "mra"


@pytest.fixture
def smoke() -> Any:
    return importlib.import_module("mra.batch.smoke")


def merchant_id() -> str:
    return str(scope_of(ORDER).merchant.merchant_id)


def run_it(smoke: Any, script: list[Any], **kw: Any) -> tuple[Any, ScriptedClient]:
    client = ScriptedClient(script)
    report = smoke.run_smoke(
        mini_merchant_run(ORDER),
        scope_of(ORDER),
        OrderId(ORDER),
        client=client,
        clock=client.clock,
        **kw,
    )
    return report, client


def routine_chain(found: dict[str, Any] = GOOD, **kw: Any) -> list[Any]:
    return [tools_turn(dossier_call(ORDER)), said(found, **kw)]


def upper_chain(found: dict[str, Any] = GOOD, **kw: Any) -> list[Any]:
    return [
        tools_turn(dossier_call(ORDER), model=UPPER_MODEL),
        said(found, model=UPPER_MODEL, **kw),
    ]


# --- the run: per tier one investigation, no escalation, no stand-in --------------------------


def test_ac98_each_tier_is_run_once_routine_first_and_nothing_else(smoke: Any) -> None:
    report, client = run_it(smoke, [*routine_chain(), *upper_chain()])
    assert [t.tier for t in report.tiers] == [Tier.ROUTINE, Tier.UPPER]
    assert [r["model"] for r in client.requests] == [ROUTINE_MODEL] * 2 + [UPPER_MODEL] * 2
    assert client.script == []


@pytest.mark.parametrize("first", [REJECTED_SAME_CAUSE, OTHER_CAUSE], ids=["rejected", "disagrees"])
def test_ac98_a_routine_answer_that_would_be_sent_up_does_not_add_a_third_chain(
    smoke: Any, first: dict[str, Any]
) -> None:
    report, client = run_it(smoke, [*routine_chain(first), *upper_chain()])
    assert len(report.tiers) == 2
    assert len(client.requests) == 4  # not the six an escalating case could take


def test_ac98_a_routine_run_that_fails_still_runs_the_upper_tier_once(smoke: Any) -> None:
    refusal = ModelCallError(ModelErrorKind.CONNECTION)
    report, client = run_it(smoke, [refusal, *upper_chain()])
    assert [t.tier for t in report.tiers] == [Tier.ROUTINE, Tier.UPPER]
    assert report.tiers[0].failure_class != "none"
    assert len(client.requests) == 3


def test_ac98_the_stand_in_is_never_run_and_never_shown(smoke: Any) -> None:
    report, _ = run_it(smoke, [*routine_chain(REJECTED_SAME_CAUSE), *upper_chain(OTHER_CAUSE)])
    text = smoke.render_report(report)
    assert "stand-in" not in text.lower() and "rules only" not in text.lower()
    assert "shown" not in text.lower()


def test_ac98_a_tier_is_checked_and_compared_as_run_case_checks_its_first_live_run(
    smoke: Any,
) -> None:
    for found in (GOOD, REJECTED_SAME_CAUSE, OTHER_CAUSE):
        report, _ = run_it(smoke, [*routine_chain(found), *upper_chain(found)])
        client = ScriptedClient([*routine_chain(found), *upper_chain(found)])
        record = run_case(
            mini_merchant_run(ORDER),
            scope_of(ORDER),
            OrderId(ORDER),
            client=client,
            clock=client.clock,
        )
        first = record.live_runs[0]
        tier = report.tiers[0]
        assert tier.disposition == first.check.disposition.value or tier.disposition == (
            first.check.disposition.name
        )
        assert tier.agreement in (first.agreement.value, first.agreement.name)
        assert tier.validated is (
            first.investigation.result is not None
            and first.check.outcomes[Rule.C1] is not RuleOutcome.FIRED
        )


def test_ac98_the_module_checks_through_the_helper_of_run_case_and_not_by_itself() -> None:
    source = (SRC / "batch" / "smoke.py").read_text(encoding="utf-8")
    tree = ast.parse(source)
    called = {
        n.func.id if isinstance(n.func, ast.Name) else getattr(n.func, "attr", "")
        for n in ast.walk(tree)
        if isinstance(n, ast.Call)
    }
    assert "check" not in called and "agreement" not in called
    imported = {
        n.module for n in ast.walk(tree) if isinstance(n, ast.ImportFrom) and n.module is not None
    }
    assert "mra.batch.case" in imported
    assert "stand_in" not in source


# --- the report -------------------------------------------------------------------------------


def fields_of_block(text: str) -> list[dict[str, str]]:
    blocks: list[dict[str, str]] = []
    for line in text.splitlines():
        label, sep, value = line.partition(": ")
        if label == "tier":
            blocks.append({})
        if sep and blocks:
            blocks[-1][label] = value
    return blocks


BLOCK_LABELS = (
    "tier",
    "model asked",
    "model served",
    "stop reason",
    "tool calls",
    "usage",
    "cost USD",
    "validated",
    "check",
    "fired",
    "issue",
    "unresolved",
    "agreement",
    "failure",
)


def test_ac98_one_block_per_tier_with_every_figure_and_a_total(smoke: Any) -> None:
    report, _ = run_it(smoke, [*routine_chain(), *upper_chain()])
    text = smoke.render_report(report)
    blocks = fields_of_block(text)
    assert [b["tier"] for b in blocks] == ["routine", "upper"]
    for block in blocks:
        assert set(BLOCK_LABELS) <= set(block), set(BLOCK_LABELS) - set(block)
    assert blocks[0]["model asked"] == ROUTINE_MODEL == blocks[0]["model served"]
    assert blocks[1]["model asked"] == UPPER_MODEL == blocks[1]["model served"]
    assert blocks[0]["stop reason"] == "end_turn"
    assert blocks[0]["tool calls"] == "1"
    assert re.fullmatch(
        r"input \d+, output \d+, cache read \d+, cache write \d+", blocks[0]["usage"]
    )
    assert re.fullmatch(r"\d+\.\d{6,}", blocks[0]["cost USD"])
    assert blocks[0]["validated"] in ("yes", "no")
    assert blocks[0]["failure"] == "none"
    assert re.search(r"^total cost USD: \d+\.\d{6,}$", text, re.MULTILINE)


def test_ac98_a_failed_tier_names_its_failure_class_and_the_rules_that_fired(smoke: Any) -> None:
    report, _ = run_it(smoke, [*routine_chain(REJECTED_SAME_CAUSE), *upper_chain()])
    first = fields_of_block(smoke.render_report(report))[0]
    assert first["check"] == "REJECT"
    assert re.fullmatch(r"(C\d+)(, C\d+)*", first["fired"]), first["fired"]
    assert "C5" in first["fired"]
    refusal = ModelCallError(ModelErrorKind.CONNECTION)
    report, _ = run_it(smoke, [refusal, *upper_chain()])
    failed = fields_of_block(smoke.render_report(report))[0]
    assert re.fullmatch(r"[A-Z_]+", failed["failure"]) and failed["failure"] != "none"
    assert failed["fired"] == "none"
    assert failed["validated"] == "no"


def test_ac98_validated_means_the_answer_passed_the_schema_and_not_that_the_check_accepted_it(
    smoke: Any,
) -> None:
    report, _ = run_it(smoke, [*routine_chain(GOOD), *upper_chain(REJECTED_SAME_CAUSE)])
    good, rejected = fields_of_block(smoke.render_report(report))
    assert good["validated"] == "yes"
    assert rejected["validated"] == "yes"  # C5 fired on an answer that is valid by the schema
    assert rejected["check"] == "REJECT" and "C5" in rejected["fired"]


def test_ac98_an_answer_the_wording_check_rejects_is_still_validated(smoke: Any) -> None:
    found = body(explanation_en="We will set aside a provision.")
    report, _ = run_it(smoke, [*routine_chain(found), *upper_chain()])
    first = fields_of_block(smoke.render_report(report))[0]
    assert "C11" in first["fired"]
    assert first["validated"] == "yes"


def test_ac98_a_run_that_failed_prints_validated_no_whatever_its_failure(smoke: Any) -> None:
    script = [
        ModelCallError(ModelErrorKind.TIMEOUT, None),
        ModelCallError(ModelErrorKind.CONNECTION),
    ]
    report, _ = run_it(smoke, script)
    for block in fields_of_block(smoke.render_report(report)):
        assert block["validated"] == "no"
        assert block["failure"] != "none"


# --- the cost -----------------------------------------------------------------------------------

TURN_ONE = Usage(10_000, 1_000, 2_000, 0)  # input, output, cache write, cache read
TURN_TWO = Usage(1_000, 2_000, 0, 8_000)


def test_ac98_the_cost_of_a_usage_is_read_from_the_prices_of_the_parameter_block(
    smoke: Any,
) -> None:
    params = DEFAULT_AGENT_PARAMS
    assert smoke.cost_usd(Usage(1_000_000, 0, 0, 0), UPPER_MODEL, params) == Decimal("4")
    assert smoke.cost_usd(Usage(0, 1_000_000, 0, 0), UPPER_MODEL, params) == Decimal("20")
    assert smoke.cost_usd(Usage(0, 0, 0, 1_000_000), UPPER_MODEL, params) == Decimal("0.2")
    # a cache write is priced as input
    assert smoke.cost_usd(Usage(0, 0, 1_000_000, 0), UPPER_MODEL, params) == Decimal("4")
    assert smoke.cost_usd(Usage(0, 0, 0, 0), UPPER_MODEL, params) == Decimal("0")


def test_ac98_the_cost_of_a_tier_is_the_sum_over_its_turns_at_its_models_prices(
    smoke: Any,
) -> None:
    first = reply("tool_use", [dossier_call(ORDER)], token_usage=TURN_ONE)
    second = said(GOOD)
    second = type(second)(
        message_id=second.message_id,
        model=second.model,
        stop_reason=second.stop_reason,
        content=second.content,
        usage=TURN_TWO,
    )
    report, _ = run_it(smoke, [first, second, *upper_chain()])
    block = fields_of_block(smoke.render_report(report))[0]
    assert block["usage"] == "input 11000, output 3000, cache read 8000, cache write 2000"
    # (11,000 + 2,000) x 10 + 3,000 x 50 + 8,000 x 1 cents per million tokens, in dollars
    assert Decimal(block["cost USD"]) == Decimal("0.00288")
    assert report.tiers[0].cost_usd == Decimal("0.00288")


def test_ac98_the_total_is_the_sum_of_the_tiers_and_the_note_says_how_cache_writes_are_priced(
    smoke: Any,
) -> None:
    report, _ = run_it(smoke, [*routine_chain(), *upper_chain()])
    text = smoke.render_report(report)
    total = Decimal(re.search(r"^total cost USD: (\S+)$", text, re.MULTILINE).group(1))  # type: ignore[union-attr]
    assert total == sum((t.cost_usd for t in report.tiers), Decimal(0)) == report.total_cost_usd
    note = [line for line in text.splitlines() if "cache write" in line and "input price" in line]
    assert note, "the output does not say that cache writes are priced at the input price"


# --- only record ids are printed ----------------------------------------------------------------


def test_ac98_the_output_holds_no_text_the_model_wrote_and_no_personal_value(smoke: Any) -> None:
    said_text = "Please remit the carrier balance now, Mr Nguyen."
    found = json.loads(json.dumps(GOOD))
    found["explanation"]["en"] = said_text
    report, _ = run_it(smoke, [*routine_chain(found), *upper_chain()])
    text = smoke.render_report(report)
    assert "remit" not in text and "Nguyen" not in text
    assert personal_leaks(text.splitlines()) == {}


def test_ac98_every_line_is_a_label_and_a_short_plain_value(smoke: Any) -> None:
    report, _ = run_it(smoke, [*routine_chain(), *upper_chain()])
    text = smoke.render_report(report)
    for line in text.splitlines():
        if not line.strip():
            continue
        assert re.fullmatch(r"[A-Za-z][A-Za-z ]{0,30}: [A-Za-z0-9_ ,.\-]{0,200}", line), line
    assert ORDER in text and merchant_id() in text


# --- the command --------------------------------------------------------------------------------


def stand_in_sdk_module(monkeypatch: pytest.MonkeyPatch, sdk: FakeSdk) -> None:
    class Connection(Exception):
        pass

    class Timeout(Connection):
        pass

    class Status(Exception):
        status_code = 500

    module = types.ModuleType("anthropic")
    module.APIConnectionError = Connection  # type: ignore[attr-defined]
    module.APITimeoutError = Timeout  # type: ignore[attr-defined]
    module.APIStatusError = Status  # type: ignore[attr-defined]
    module.Anthropic = lambda: sdk  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "anthropic", module)


def argv() -> list[str]:
    return ["agent", "smoke", "--data", str(MINI), "--merchant", merchant_id(), "--order", ORDER]


def answer(model: str) -> list[FakeMessage]:
    use = {
        "type": "tool_use",
        "id": "toolu_1",
        "name": "get_order_dossier",
        "input": {"order_id": ORDER},
    }
    text = {"type": "text", "text": json.dumps(GOOD, ensure_ascii=False)}
    return [
        FakeMessage([use], stop_reason="tool_use", model=model, usage=FakeUsage(100, 20, 0, 0)),
        FakeMessage([text], model=model, usage=FakeUsage(100, 20, 0, 0)),
    ]


def test_ac98_the_command_runs_both_tiers_through_the_real_client_and_prints_the_blocks(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    sdk = FakeSdk(*answer(ROUTINE_MODEL), *answer(UPPER_MODEL))
    stand_in_sdk_module(monkeypatch, sdk)
    monkeypatch.setenv("ANTHROPIC_API_KEY", SENTINEL_KEY)
    assert cli.main(argv()) == 0
    out = capsys.readouterr().out
    assert [b["tier"] for b in fields_of_block(out)] == ["routine", "upper"]
    assert "total cost USD" in out
    assert SENTINEL_KEY not in out
    assert sdk.outcomes == []


@pytest.mark.parametrize("key", [None, "", "   "], ids=["missing", "empty", "blank"])
def test_ac98_without_a_key_the_command_stops_with_one_line_and_builds_no_client(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], key: str | None
) -> None:
    built: list[object] = []
    stand_in_sdk_module(monkeypatch, FakeSdk())
    sys.modules["anthropic"].Anthropic = lambda: built.append(1)  # type: ignore[attr-defined]
    if key is not None:
        monkeypatch.setenv("ANTHROPIC_API_KEY", key)
    code = cli.main(argv())
    captured = capsys.readouterr()
    assert code != 0
    lines = [ln for ln in (captured.out + captured.err).splitlines() if ln.strip()]
    assert len(lines) == 1 and "ANTHROPIC_API_KEY" in lines[0]
    assert built == []


def test_ac98_without_the_extra_the_command_stops_with_the_message_the_client_gives(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setitem(sys.modules, "anthropic", None)
    monkeypatch.setenv("ANTHROPIC_API_KEY", SENTINEL_KEY)
    assert cli.main(argv()) != 0
    captured = capsys.readouterr()
    assert "optional extra 'ai' is not installed" in captured.out + captured.err
    assert SENTINEL_KEY not in captured.out + captured.err


def test_ac98_the_command_requires_the_data_folder_and_has_no_fallback(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    built: list[object] = []
    stand_in_sdk_module(monkeypatch, FakeSdk())
    sys.modules["anthropic"].Anthropic = lambda: built.append(1)  # type: ignore[attr-defined]
    monkeypatch.setenv("ANTHROPIC_API_KEY", SENTINEL_KEY)
    monkeypatch.setenv("MRA_DATA_DIR", str(MINI))
    without = ["agent", "smoke", "--merchant", merchant_id(), "--order", ORDER]
    with pytest.raises(SystemExit) as stopped:
        cli.build_parser().parse_args(without)
    assert stopped.value.code == 2
    with pytest.raises(SystemExit) as stopped:
        cli.main(without)
    assert stopped.value.code == 2
    assert built == []
    assert "--data" in capsys.readouterr().err


@pytest.mark.parametrize(
    ("variable", "value"),
    [
        ("ANTHROPIC_LOG", "debug-level-sentinel"),
        ("ANTHROPIC_BASE_URL", "https://sentinel-host.example/v1"),
    ],
)
def test_ac98_a_variable_that_redirects_or_logs_the_client_stops_the_command_before_any_client(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    variable: str,
    value: str,
) -> None:
    built: list[object] = []
    stand_in_sdk_module(monkeypatch, FakeSdk())
    sys.modules["anthropic"].Anthropic = lambda: built.append(1)  # type: ignore[attr-defined]
    monkeypatch.setenv("ANTHROPIC_API_KEY", SENTINEL_KEY)
    monkeypatch.setenv(variable, value)
    assert cli.main(argv()) != 0
    captured = capsys.readouterr()
    text = captured.out + captured.err
    assert variable in text
    assert value not in text and SENTINEL_KEY not in text
    assert len([ln for ln in text.splitlines() if ln.strip()]) == 1
    assert built == []


PROXY_AND_CA_VARIABLES = [
    "HTTPS_PROXY",
    "https_proxy",
    "HTTP_PROXY",
    "http_proxy",
    "ALL_PROXY",
    "all_proxy",
    "SSL_CERT_FILE",
    "SSL_CERT_DIR",
]


@pytest.mark.parametrize("variable", PROXY_AND_CA_VARIABLES)
def test_ac98_a_proxy_or_ca_variable_stops_the_command_before_any_client_and_prints_no_value(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], variable: str
) -> None:
    value = "http://sentinel-proxy.example:3128"
    built: list[object] = []
    stand_in_sdk_module(monkeypatch, FakeSdk())
    sys.modules["anthropic"].Anthropic = lambda: built.append(1)  # type: ignore[attr-defined]
    monkeypatch.setenv("ANTHROPIC_API_KEY", SENTINEL_KEY)
    monkeypatch.setenv(variable, value)
    assert cli.main(argv()) != 0
    captured = capsys.readouterr()
    text = captured.out + captured.err
    assert variable in text
    assert value not in text and SENTINEL_KEY not in text
    assert len([ln for ln in text.splitlines() if ln.strip()]) == 1
    assert built == []


@pytest.mark.parametrize(
    ("variable", "value"),
    [
        ("ANTHROPIC_LOG", "debug-level-sentinel"),
        ("ANTHROPIC_BASE_URL", "https://sentinel-host.example/v1"),
        ("HTTPS_PROXY", "http://sentinel-proxy.example:3128"),
    ],
)
def test_ac98_a_variable_that_is_only_in_the_env_file_stops_the_command_before_any_client(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    tmp_path: Path,
    variable: str,
    value: str,
) -> None:
    env_file = tmp_path / ".env"
    env_file.write_text(f"{variable}={value}\n", encoding="utf-8")
    monkeypatch.setattr("mra.env.env_file_path", lambda: env_file)
    # the file loader sets what it reads in the process environment: set and delete the variable
    # first so that the test's teardown puts the environment back as it was
    monkeypatch.setenv(variable, "placeholder")
    monkeypatch.delenv(variable)
    built: list[object] = []
    stand_in_sdk_module(monkeypatch, FakeSdk())
    sys.modules["anthropic"].Anthropic = lambda: built.append(1)  # type: ignore[attr-defined]
    monkeypatch.setenv("ANTHROPIC_API_KEY", SENTINEL_KEY)
    assert cli.main(argv()) != 0
    captured = capsys.readouterr()
    text = captured.out + captured.err
    assert variable in text
    assert value not in text and SENTINEL_KEY not in text
    assert len([ln for ln in text.splitlines() if ln.strip()]) == 1
    assert built == []


class OutcomesWatched(list[Any]):
    """The fake SDK's outcomes; at the last one (the first call of the upper tier) it keeps what
    has been printed so far."""

    def __init__(self, outcomes: list[Any], capsys: pytest.CaptureFixture[str]) -> None:
        super().__init__(outcomes)
        self.capsys = capsys
        self.printed_before_the_last: list[str] = []

    def pop(self, index: SupportsIndex = -1, /) -> Any:
        if len(self) == 1:
            self.printed_before_the_last.append(self.capsys.readouterr().out)
        return super().pop(index)


def test_ac98_an_unexpected_error_on_the_upper_tier_leaves_the_routine_block_printed(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    sdk = FakeSdk(*answer(ROUTINE_MODEL), RuntimeError("upper tier broke"))
    watched = OutcomesWatched(sdk.outcomes, capsys)
    sdk.outcomes = watched
    stand_in_sdk_module(monkeypatch, sdk)
    monkeypatch.setenv("ANTHROPIC_API_KEY", SENTINEL_KEY)
    code: int | None = None
    with contextlib.suppress(RuntimeError):  # the error may come out of the command or be reported
        code = cli.main(argv())
    after = capsys.readouterr()
    # the routine block was on the screen before the upper tier was asked anything
    assert [b["tier"] for b in fields_of_block("".join(watched.printed_before_the_last))] == [
        "routine"
    ]
    assert code != 0
    assert SENTINEL_KEY not in after.out + after.err
    assert "total cost USD" not in after.out


def test_ac98_with_neither_variable_set_the_command_runs_as_before(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    sdk = FakeSdk(*answer(ROUTINE_MODEL), *answer(UPPER_MODEL))
    stand_in_sdk_module(monkeypatch, sdk)
    monkeypatch.setenv("ANTHROPIC_API_KEY", SENTINEL_KEY)
    monkeypatch.delenv("ANTHROPIC_LOG", raising=False)
    monkeypatch.delenv("ANTHROPIC_BASE_URL", raising=False)
    assert cli.main(argv()) == 0
    assert "total cost USD" in capsys.readouterr().out
