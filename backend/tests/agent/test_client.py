"""The model client and the optional extra (design 4.8, agent-contracts 1).

The client takes an injected SDK object, so a fake stands in for the service and no test reaches
the network or reads a key. The tests that need the SDK's own error or block classes skip where
the extra `ai` is not installed."""

from __future__ import annotations

import ast
import copy
import subprocess
import sys
import textwrap
import tomllib
import types
from collections.abc import Iterator, Mapping
from pathlib import Path
from typing import Any

import pytest

from mra.agent.client import (
    AnthropicClient,
    ModelCallError,
    ModelErrorKind,
    ModelResponse,
)
from mra.agent.types import Usage

BACKEND = Path(__file__).resolve().parents[2]
SOURCE = BACKEND / "src" / "mra"


# --- a fake SDK ---------------------------------------------------------------------------------


class FakeBlock:
    """A content block of the SDK: it serialises itself through `to_dict(mode="json")` only."""

    def __init__(self, payload: dict[str, Any]) -> None:
        self._payload = payload

    def to_dict(self, **options: Any) -> dict[str, Any]:
        assert options == {"mode": "json"}, f"blocks are read with mode='json', not {options}"
        return copy.deepcopy(self._payload)


class FakeUsage:
    def __init__(
        self,
        input_tokens: int | None,
        output_tokens: int | None,
        cache_creation_input_tokens: int | None,
        cache_read_input_tokens: int | None,
    ) -> None:
        self.input_tokens = input_tokens
        self.output_tokens = output_tokens
        self.cache_creation_input_tokens = cache_creation_input_tokens
        self.cache_read_input_tokens = cache_read_input_tokens


class FakeMessage:
    def __init__(
        self,
        blocks: list[dict[str, Any]],
        *,
        usage: FakeUsage | None = None,
        stop_reason: str = "end_turn",
        message_id: str = "msg_fake_1",
        model: str = "claude-haiku-5-5",
    ) -> None:
        self.id = message_id
        self.model = model
        self.stop_reason = stop_reason
        self.content = [FakeBlock(b) for b in blocks]
        self.usage = usage or FakeUsage(100, 20, 0, 0)


class FakeEndpoint:
    def __init__(self, owner: FakeOptionsClient, name: str) -> None:
        self._owner = owner
        self._name = name

    def create(self, **request: Any) -> Any:
        self._owner.sdk.calls.append((self._name, dict(request)))
        outcome = self._owner.sdk.outcomes.pop(0)
        if isinstance(outcome, BaseException):
            raise outcome
        return outcome


class FakeNamespace:
    def __init__(self, owner: FakeOptionsClient, name: str) -> None:
        self.messages = FakeEndpoint(owner, name)


class FakeOptionsClient:
    """What `with_options(...)` returns: both endpoints, each remembering its calls."""

    def __init__(self, sdk: FakeSdk) -> None:
        self.sdk = sdk
        self.messages = FakeEndpoint(self, "messages")
        self.beta = FakeNamespace(self, "beta.messages")


class FakeSdk:
    """The SDK object. Asking it for an endpoint directly is a failure: every call must go through
    `with_options`, which is where the retries are switched off and the timeout is set."""

    def __init__(self, *outcomes: Any) -> None:
        self.outcomes: list[Any] = list(outcomes)
        self.options: list[dict[str, Any]] = []
        self.calls: list[tuple[str, dict[str, Any]]] = []

    def with_options(self, **options: Any) -> FakeOptionsClient:
        self.options.append(options)
        return FakeOptionsClient(self)

    def __getattr__(self, name: str) -> Any:
        raise AssertionError(f"the SDK was used directly ({name}), not through with_options")


def client_with(sdk: FakeSdk) -> AnthropicClient:
    return AnthropicClient(sdk=sdk)


ROUTINE_REQUEST: dict[str, Any] = {
    "model": "claude-haiku-5-5",
    "max_tokens": 16_000,
    "messages": [{"role": "user", "content": "hello"}],
}
UPPER_REQUEST: dict[str, Any] = {
    "model": "claude-opus-5-5",
    "max_tokens": 16_000,
    "betas": ["server-side-fallback-2026-07-01"],
    "fallbacks": "default",
    "messages": [{"role": "user", "content": "hello"}],
}

THINKING = {"type": "thinking", "thinking": "weighing the two payments", "signature": "sig-abc=="}
REDACTED = {"type": "redacted_thinking", "data": "opaque-bytes=="}
TEXT = {"type": "text", "text": "{}"}
TOOL_USE = {
    "type": "tool_use",
    "id": "toolu_1",
    "name": "get_order_dossier",
    "input": {"order_id": "ORD-SYN-001"},
}


# --- AC-44, the client half: every call is made without retries and with the loop's timeout ------


def test_ac44_each_call_goes_through_with_options_without_retries_and_with_the_given_timeout() -> (
    None
):
    sdk = FakeSdk(FakeMessage([TEXT]), FakeMessage([TEXT]))
    client = client_with(sdk)
    client.create(ROUTINE_REQUEST, timeout=180.0)
    client.create(ROUTINE_REQUEST, timeout=42.5)
    assert sdk.options == [
        {"max_retries": 0, "timeout": 180.0},
        {"max_retries": 0, "timeout": 42.5},
    ]


def test_ac44_building_the_client_does_not_fix_the_timeout_or_the_retries_for_later_calls() -> None:
    sdk = FakeSdk(FakeMessage([TEXT]))
    client = client_with(sdk)
    assert sdk.options == []  # nothing is configured until a call is made
    client.create(ROUTINE_REQUEST, timeout=7.0)
    assert sdk.options == [{"max_retries": 0, "timeout": 7.0}]


def test_ac44_the_request_reaches_the_endpoint_as_keyword_arguments_unchanged() -> None:
    sdk = FakeSdk(FakeMessage([TEXT]))
    original = copy.deepcopy(ROUTINE_REQUEST)
    client_with(sdk).create(ROUTINE_REQUEST, timeout=30.0)
    assert sdk.calls == [("messages", original)]
    assert original == ROUTINE_REQUEST  # the caller's request is not edited


def test_ac44_a_request_with_betas_goes_to_the_beta_endpoint_and_one_without_does_not() -> None:
    sdk = FakeSdk(FakeMessage([TEXT]), FakeMessage([TEXT]))
    client = client_with(sdk)
    client.create(UPPER_REQUEST, timeout=30.0)
    client.create(ROUTINE_REQUEST, timeout=30.0)
    assert [name for name, _ in sdk.calls] == ["beta.messages", "messages"]
    assert sdk.calls[0][1]["betas"] == ["server-side-fallback-2026-07-01"]
    assert sdk.calls[0][1]["fallbacks"] == "default"
    assert "betas" not in sdk.calls[1][1]


# --- the response -----------------------------------------------------------------------


def test_the_response_carries_the_message_id_the_serving_model_the_stop_reason_and_the_usage() -> (
    None
):
    message = FakeMessage(
        [TEXT],
        usage=FakeUsage(1200, 340, 50, 800),
        stop_reason="tool_use",
        message_id="msg_xyz",
        model="claude-opus-5-5",
    )
    response = client_with(FakeSdk(message)).create(ROUTINE_REQUEST, timeout=30.0)
    assert isinstance(response, ModelResponse)
    assert response.message_id == "msg_xyz"
    assert response.model == "claude-opus-5-5"
    assert response.stop_reason == "tool_use"
    assert response.usage == Usage(1200, 340, 50, 800)


def test_a_count_the_service_leaves_out_is_zero() -> None:
    message = FakeMessage([TEXT], usage=FakeUsage(10, 5, None, None))
    response = client_with(FakeSdk(message)).create(ROUTINE_REQUEST, timeout=30.0)
    assert response.usage == Usage(10, 5, 0, 0)


# --- AC-92, the client half: the blocks come back as the SDK's own dictionaries -------------------


def test_ac92_every_block_comes_back_as_the_sdks_json_dictionary_in_order_and_unchanged() -> None:
    blocks: list[dict[str, Any]] = [THINKING, REDACTED, TEXT, TOOL_USE]
    response = client_with(FakeSdk(FakeMessage(blocks, stop_reason="tool_use"))).create(
        ROUTINE_REQUEST, timeout=30.0
    )
    assert isinstance(response.content, tuple)
    assert list(response.content) == blocks
    assert response.content[0]["signature"] == "sig-abc=="
    assert response.content[1] == REDACTED


def test_ac92_a_message_with_no_blocks_gives_an_empty_content_and_not_an_error() -> None:
    response = client_with(FakeSdk(FakeMessage([]))).create(ROUTINE_REQUEST, timeout=30.0)
    assert response.content == ()


# --- the optional extra and the lazy import (AC-34, AC-35) ----------------------------------------


def fresh_interpreter(code: str) -> subprocess.CompletedProcess[str]:
    """Run `code` in a new interpreter in which the SDK cannot be imported."""
    blocked = "import sys\nsys.modules['anthropic'] = None\n"
    return subprocess.run(
        [sys.executable, "-c", blocked + textwrap.dedent(code)],
        capture_output=True,
        text=True,
        check=False,
        timeout=120,
        cwd=BACKEND,
    )


def test_ac34_every_module_of_the_product_imports_without_the_sdk() -> None:
    proc = fresh_interpreter(
        """
        import importlib, pkgutil
        import mra
        names = [m.name for m in pkgutil.walk_packages(mra.__path__, 'mra.')]
        assert 'mra.agent.client' in names, names
        for name in names:
            importlib.import_module(name)
        print(len(names))
        """
    )
    assert proc.returncode == 0, proc.stderr


def test_ac34_building_the_client_without_the_sdk_raises_model_unavailable() -> None:
    proc = fresh_interpreter(
        """
        from mra.agent.client import AnthropicClient, ModelUnavailable
        assert issubclass(ModelUnavailable, RuntimeError)
        try:
            AnthropicClient()
        except ModelUnavailable:
            print('unavailable')
        else:
            raise SystemExit('the client was built without the SDK')
        """
    )
    assert proc.returncode == 0, proc.stderr
    assert "unavailable" in proc.stdout


def test_ac34_a_case_runs_without_the_sdk_when_there_is_no_client() -> None:
    pytest.importorskip("mra.batch.case")
    proc = fresh_interpreter(
        """
        from mra.batch.case import run_case
        from tests.core.causes_support import mini_dataset, mini_run
        from mra.core.records import OrderId
        run = next(iter(mini_run().merchant_runs.values()))
        scope = mini_dataset().scope(run.merchant_id)
        order_id = next(iter(run.assessments))
        record = run_case(run, scope, order_id, client=None)
        assert record.live_runs == ()
        assert 'anthropic' not in [m for m, v in __import__('sys').modules.items() if v is not None]
        print(record.shown.value)
        """
    )
    assert proc.returncode == 0, proc.stderr


def test_ac34_the_package_declares_the_sdk_as_the_optional_extra_ai_and_not_as_a_requirement() -> (
    None
):
    project = tomllib.loads((BACKEND / "pyproject.toml").read_text(encoding="utf-8"))
    extra = project["project"]["optional-dependencies"]["ai"]
    assert len(extra) == 1
    spec = extra[0].replace(" ", "")
    assert spec.startswith("anthropic>=") and ",<" in spec, spec
    assert not [d for d in project["project"]["dependencies"] if d.lower().startswith("anthropic")]
    groups = project.get("dependency-groups", {})
    assert not [d for g in groups.values() for d in g if str(d).lower().startswith("anthropic")]


def test_ac34_the_type_checker_is_told_to_accept_the_sdk_being_absent() -> None:
    project = tomllib.loads((BACKEND / "pyproject.toml").read_text(encoding="utf-8"))
    overrides = project["tool"]["mypy"]["overrides"]
    covering = [o for o in overrides if "anthropic" in o["module"] and "anthropic.*" in o["module"]]
    assert len(covering) == 1
    assert covering[0]["ignore_missing_imports"] is True


def version_tuple(text: str) -> tuple[int, ...]:
    return tuple(int(part) for part in text.split("."))


def test_ac34_the_lock_holds_an_sdk_version_inside_the_declared_range_and_the_date_limit() -> None:
    project = tomllib.loads((BACKEND / "pyproject.toml").read_text(encoding="utf-8"))
    lock = tomllib.loads((BACKEND / "uv.lock").read_text(encoding="utf-8"))
    spec = project["project"]["optional-dependencies"]["ai"][0].replace(" ", "")
    lower, upper = spec.removeprefix("anthropic>=").split(",<")
    packages = {p["name"]: p for p in lock["package"]}
    sdk = packages["anthropic"]
    assert version_tuple(lower) <= version_tuple(sdk["version"]) < version_tuple(upper)
    limit = project["tool"]["uv"]["exclude-newer"]
    uploads = [w["upload-time"] for w in sdk.get("wheels", ()) if "upload-time" in w]
    if "sdist" in sdk and "upload-time" in sdk["sdist"]:
        uploads.append(sdk["sdist"]["upload-time"])
    assert uploads and all(stamp < limit for stamp in uploads)
    mra = packages["mra"]
    assert [d["name"] for d in mra["optional-dependencies"]["ai"]] == ["anthropic"]


def python_files(*packages: str) -> Iterator[Path]:
    for package in packages:
        yield from sorted((SOURCE / package).rglob("*.py"))


def import_nodes(tree: ast.AST) -> Iterator[tuple[ast.stmt, tuple[str, ...]]]:
    """Every import of the SDK in a tree, with the names of the functions and classes around it."""

    def walk(node: ast.AST, context: tuple[str, ...]) -> Iterator[tuple[ast.stmt, tuple[str, ...]]]:
        for child in ast.iter_child_nodes(node):
            inner = context
            if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                inner = (*context, child.name)
            if (
                isinstance(child, ast.Import)
                and any(a.name.split(".")[0] == "anthropic" for a in child.names)
                or (
                    isinstance(child, ast.ImportFrom)
                    and child.module is not None
                    and child.module.split(".")[0] == "anthropic"
                )
            ):
                yield child, context
            yield from walk(child, inner)

    yield from walk(tree, ())


def test_ac35_only_the_client_imports_the_sdk_and_only_inside_the_constructor() -> None:
    found: list[tuple[str, tuple[str, ...]]] = []
    for path in sorted(SOURCE.rglob("*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for _node, context in import_nodes(tree):
            found.append((path.relative_to(SOURCE).as_posix(), context))
    assert found == [("agent/client.py", ("AnthropicClient", "__init__"))]


def test_ac35_no_file_of_the_agent_the_checker_or_the_batch_reads_the_environment() -> None:
    reads: list[str] = []
    for path in python_files("agent", "guard", "batch"):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.Attribute) and node.attr in {"environ", "getenv", "environb"}:
                reads.append(f"{path.name}:{node.lineno}")
            if (
                isinstance(node, ast.ImportFrom)
                and node.module == "os"
                and {a.name for a in node.names} & {"environ", "getenv", "environb"}
            ):
                reads.append(f"{path.name}:{node.lineno}")
    assert reads == []


# --- AC-45, the client half: the SDK's errors become typed errors ---------------------------


def sdk_errors() -> Any:
    anthropic = pytest.importorskip("anthropic")
    httpx = pytest.importorskip("httpx2")
    return anthropic, httpx


def status_error(status: int) -> Exception:
    anthropic, httpx = sdk_errors()
    request = httpx.Request("POST", "https://api.invalid/v1/messages")
    response = httpx.Response(status, request=request)
    error: Exception = anthropic.APIStatusError("refused", response=response, body=None)
    return error


def call_raising(error: BaseException) -> ModelCallError:
    client = client_with(FakeSdk(error))
    with pytest.raises(ModelCallError) as caught:
        client.create(ROUTINE_REQUEST, timeout=30.0)
    return caught.value


def test_ac45_a_timeout_is_a_connection_error_of_the_sdk_and_is_still_a_timeout() -> None:
    anthropic, httpx = sdk_errors()
    assert issubclass(anthropic.APITimeoutError, anthropic.APIConnectionError)
    error = anthropic.APITimeoutError(request=httpx.Request("POST", "https://api.invalid/"))
    failure = call_raising(error)
    assert failure.kind is ModelErrorKind.TIMEOUT
    assert failure.status_code is None


def test_ac45_a_connection_error_that_is_not_a_timeout_is_a_connection_error() -> None:
    anthropic, httpx = sdk_errors()
    error = anthropic.APIConnectionError(request=httpx.Request("POST", "https://api.invalid/"))
    failure = call_raising(error)
    assert failure.kind is ModelErrorKind.CONNECTION
    assert failure.status_code is None


@pytest.mark.parametrize("status", [400, 401, 429, 500, 529])
def test_ac45_an_answer_with_an_error_status_is_a_status_error_with_its_code(status: int) -> None:
    failure = call_raising(status_error(status))
    assert failure.kind is ModelErrorKind.STATUS
    assert failure.status_code == status


def test_ac45_each_specific_status_class_of_the_sdk_is_a_status_error() -> None:
    anthropic, httpx = sdk_errors()
    request = httpx.Request("POST", "https://api.invalid/v1/messages")
    for name, status in (("RateLimitError", 429), ("InternalServerError", 500)):
        cls = getattr(anthropic, name)
        error = cls("refused", response=httpx.Response(status, request=request), body=None)
        failure = call_raising(error)
        assert (failure.kind, failure.status_code) == (ModelErrorKind.STATUS, status), name


def test_ac45_an_error_that_is_not_the_sdks_is_not_turned_into_a_failed_call() -> None:
    sdk_errors()  # the typed matching needs the SDK's classes
    client = client_with(FakeSdk(KeyError("a programming error")))
    with pytest.raises(KeyError):
        client.create(ROUTINE_REQUEST, timeout=30.0)


def test_ac45_the_typed_error_names_its_kind_and_does_not_repeat_the_request() -> None:
    failure = call_raising(status_error(500))
    assert isinstance(failure, Exception)
    assert "hello" not in str(failure)
    assert {k.value for k in ModelErrorKind} == {"TIMEOUT", "CONNECTION", "STATUS"}


# The same mapping with a stand-in for the SDK module: three error classes with the attributes the
# mapping reads, so it runs in every run, with or without the extra.


class StandInConnectionError(Exception):
    pass


class StandInTimeoutError(StandInConnectionError):
    """As in the SDK: a timeout is also a connection error."""


class StandInStatusError(Exception):
    def __init__(self, status_code: object) -> None:
        super().__init__("refused")
        self.status_code = status_code


@pytest.fixture
def stand_in_module(monkeypatch: pytest.MonkeyPatch) -> types.ModuleType:
    module = types.ModuleType("anthropic")
    module.APIConnectionError = StandInConnectionError  # type: ignore[attr-defined]
    module.APITimeoutError = StandInTimeoutError  # type: ignore[attr-defined]
    module.APIStatusError = StandInStatusError  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "anthropic", module)
    return module


def test_ac45_stand_in_a_timeout_is_a_connection_error_and_is_still_a_timeout(
    stand_in_module: types.ModuleType,
) -> None:
    assert issubclass(StandInTimeoutError, StandInConnectionError)
    failure = call_raising(StandInTimeoutError("slow"))
    assert failure.kind is ModelErrorKind.TIMEOUT
    assert failure.status_code is None


def test_ac45_stand_in_a_connection_error_that_is_not_a_timeout_is_a_connection_error(
    stand_in_module: types.ModuleType,
) -> None:
    failure = call_raising(StandInConnectionError("down"))
    assert failure.kind is ModelErrorKind.CONNECTION
    assert failure.status_code is None


@pytest.mark.parametrize("status", [400, 401, 429, 500, 529])
def test_ac45_stand_in_an_error_status_is_a_status_error_with_its_code(
    stand_in_module: types.ModuleType, status: int
) -> None:
    failure = call_raising(StandInStatusError(status))
    assert failure.kind is ModelErrorKind.STATUS
    assert failure.status_code == status


def test_ac45_stand_in_a_status_error_without_an_integer_status_has_no_code(
    stand_in_module: types.ModuleType,
) -> None:
    failure = call_raising(StandInStatusError("429"))
    assert failure.kind is ModelErrorKind.STATUS
    assert failure.status_code is None


def test_ac45_stand_in_an_error_that_is_not_the_sdks_is_not_turned_into_a_failed_call(
    stand_in_module: types.ModuleType,
) -> None:
    client = client_with(FakeSdk(KeyError("a programming error")))
    with pytest.raises(KeyError):
        client.create(ROUTINE_REQUEST, timeout=30.0)


def test_ac45_stand_in_the_typed_error_does_not_repeat_the_request(
    stand_in_module: types.ModuleType,
) -> None:
    failure = call_raising(StandInStatusError(500))
    assert "hello" not in str(failure)
    assert str(failure) == "STATUS 500"


def test_a_mapping_is_accepted_as_the_request() -> None:
    sdk = FakeSdk(FakeMessage([TEXT]))
    request: Mapping[str, Any] = dict(ROUTINE_REQUEST)
    client_with(sdk).create(request, timeout=30.0)
    assert sdk.calls[0][1]["model"] == "claude-haiku-5-5"
