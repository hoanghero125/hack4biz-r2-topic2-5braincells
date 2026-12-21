"""AC-1, AC-8 (the script), AC-11: repository layout and text checks. No data needed.

The tests named `test_front_end_ac*` check the criteria for running the front end on the real API
(cited there as "front end AC-n"), so they cannot be confused with AC-1 to AC-11 above.
"""

import json
import re
import subprocess
import sys
import tomllib
from datetime import UTC, datetime
from pathlib import Path

import pytest

from mra.cli import main

BACKEND = Path(__file__).resolve().parents[2]
ROOT = BACKEND.parent

ORIGINAL_SCRIPTS = {
    "setup": "uv sync --project backend --locked",
    "test": "uv run --project backend pytest backend/tests",
    # The lint runs without the tools' caches, so a stale cache cannot let a file pass.
    "lint": (
        "uv run --directory backend ruff check --no-cache"
        " && uv run --directory backend ruff format --check --no-cache"
        " && uv run --directory backend mypy --no-incremental"
    ),
    "check": "uv run --project backend mra check",
}


def read(path: Path) -> str:
    assert path.is_file(), f"missing file: {path.relative_to(ROOT)}"
    return path.read_text(encoding="utf-8")


def scripts() -> dict[str, str]:
    value: dict[str, str] = json.loads(read(ROOT / "package.json"))["scripts"]
    return value


def package_names(requirements: list[str]) -> set[str]:
    names = set()
    for requirement in requirements:
        match = re.match(r"[A-Za-z0-9_.-]+", requirement)
        assert match is not None
        names.add(match.group(0).lower().replace("_", "-"))
    return names


# --- AC-1 -------------------------------------------------------------------------------------


def test_ac1_the_only_runtime_dependencies_are_fastapi_uvicorn_pydantic() -> None:
    project = tomllib.loads(read(BACKEND / "pyproject.toml"))
    assert package_names(project["project"]["dependencies"]) == {"fastapi", "uvicorn", "pydantic"}


def test_ac1_runtime_dependencies_have_lower_and_upper_bounds() -> None:
    project = tomllib.loads(read(BACKEND / "pyproject.toml"))
    for requirement in project["project"]["dependencies"]:
        assert ">=" in requirement and "<" in requirement, requirement
        assert "[" not in requirement, f"no extras: {requirement}"


def test_ac1_the_http_client_is_a_development_dependency_only() -> None:
    project = tomllib.loads(read(BACKEND / "pyproject.toml"))
    assert "httpx2" in package_names(project["dependency-groups"]["dev"])
    assert not {"httpx", "httpx2"} & package_names(project["project"]["dependencies"])


def test_ac1_the_original_scripts_still_run_their_backend_command_first() -> None:
    current = scripts()
    assert list(current)[:4] == ["setup", "test", "lint", "check"]
    for name, command in ORIGINAL_SCRIPTS.items():
        assert current[name].startswith(command), f"{name} must begin with: {command}"
        extra = current[name][len(command) :]
        assert extra == "" or extra.startswith(" && "), f"{name}: anything added must follow ' && '"
    assert current["check"] == ORIGINAL_SCRIPTS["check"]


def test_ac1_lint_runs_ruff_and_mypy_without_their_caches() -> None:
    steps = [step.strip() for step in scripts()["lint"].split("&&")]
    by_tool = {
        tool: [s for s in steps if s.startswith(f"uv run --directory backend {tool}")]
        for tool in ("ruff check", "ruff format --check", "mypy")
    }
    assert {tool: len(found) for tool, found in by_tool.items()} == {
        "ruff check": 1,
        "ruff format --check": 1,
        "mypy": 1,
    }
    assert "--no-cache" in by_tool["ruff check"][0].split()
    assert "--no-cache" in by_tool["ruff format --check"][0].split()
    assert "--no-incremental" in by_tool["mypy"][0].split()
    assert steps[-1] == "npm --prefix frontend run lint"


def test_ac1_start_serves_without_reload() -> None:
    command = scripts().get("start", "")
    assert "mra serve" in command
    assert "--reload" not in command


def test_ac1_dev_api_serves_with_reload_on_port_8000() -> None:
    command = scripts().get("dev:api", "")
    assert "mra serve" in command
    assert "--reload" in command
    ports = re.findall(r"--port[ =](\d+)", command)
    assert ports in ([], ["8000"])


def test_ac1_gen_api_writes_the_openapi_file() -> None:
    command = scripts().get("gen:api", "")
    assert "mra openapi" in command
    assert re.search(r"--out\s+docs/api/openapi\.json", command)


def test_ac1_serve_help_names_reload_host_and_port(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as stopped:
        main(["serve", "--help"])
    assert stopped.value.code == 0
    help_text = capsys.readouterr().out
    for option in ("--reload", "--host", "--port"):
        assert option in help_text


def test_ac1_importing_the_command_line_does_not_import_fastapi() -> None:
    code = (
        "import sys\n"
        "import mra.cli\n"
        "mra.cli.build_parser()\n"
        "assert 'fastapi' not in sys.modules, 'fastapi was imported'\n"
    )
    done = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=False)
    assert done.returncode == 0, done.stderr[-300:]


def test_ac1_openapi_command_writes_the_file_it_is_given(tmp_path: Path) -> None:
    out = tmp_path / "spec.json"
    assert main(["openapi", "--out", str(out)]) in (0, None)
    document = json.loads(out.read_text(encoding="utf-8"))
    assert document["openapi"].startswith("3.")
    assert "/api/meta" in document["paths"]


# --- AC-11 ------------------------------------------------------------------------------------


def api_section() -> str:
    text = read(ROOT / "README.md")
    parts = re.split(r"^#{1,6} +", text, flags=re.MULTILINE)
    sections = [p for p in parts[1:] if re.search(r"\bAPI\b", p.splitlines()[0])]
    assert sections, "README has no section whose heading names the API"
    return "\n".join(sections)


def test_ac11_readme_says_how_to_run_the_api() -> None:
    section = api_section()
    assert "npm run dev:api" in section or "npm start" in section


def test_ac11_readme_names_the_session_secret() -> None:
    assert "MRA_SESSION_SECRET" in api_section()


def test_ac11_readme_says_how_to_regenerate_the_openapi_file() -> None:
    section = api_section()
    assert "npm run gen:api" in section
    assert "docs/api/openapi.json" in section


# --- front end on the real API ----------------------------------------------------------------


def hides_a_failure(command: str) -> bool:
    """`||` and `;` let a later step turn a failing backend command into a pass."""
    return "||" in command or ";" in command


def test_front_end_ac7_the_four_original_scripts_have_no_or_and_no_semicolon() -> None:
    current = scripts()
    for name in ORIGINAL_SCRIPTS:
        assert not hides_a_failure(current[name]), (
            f"{name} must not contain '||' or ';': {current[name]}"
        )


def test_front_end_ac7_the_rule_rejects_what_the_earlier_check_let_through() -> None:
    base = ORIGINAL_SCRIPTS["test"]
    assert hides_a_failure(f"{base} && npm --prefix frontend test || true")
    assert hides_a_failure(f"{base} && exit 0; exit 0")
    assert hides_a_failure(f"{base} ; true")
    assert not hides_a_failure(f"{base} && npm --prefix frontend test")


def test_front_end_ac10_uv_ignores_releases_newer_than_the_cooldown_date() -> None:
    project = tomllib.loads(read(BACKEND / "pyproject.toml"))
    assert project["tool"]["uv"]["exclude-newer"] == "2026-12-08T00:00:00Z"


def test_front_end_ac10_nothing_in_the_lock_file_is_newer_than_the_cooldown_date() -> None:
    limit = datetime(2026, 12, 8, tzinfo=UTC)
    lock = read(BACKEND / "uv.lock")
    stamps = re.findall(r'upload-time\s*=\s*"([^"]+)"', lock)
    assert len(stamps) > 10, "the lock file records upload times"
    too_new = [s for s in stamps if datetime.fromisoformat(s.replace("Z", "+00:00")) >= limit]
    assert too_new == []


def test_front_end_ac10_the_lock_file_records_the_option_when_it_records_options() -> None:
    lock = read(BACKEND / "uv.lock")
    match = re.search(r'exclude-newer\s*=\s*"([^"]+)"', lock)
    if match is not None:
        assert match.group(1) == "2026-12-08T00:00:00Z"


def readme_text() -> str:
    return read(ROOT / "README.md")


def readme_section(heading: str) -> str:
    parts = re.split(r"^#{1,6} +", readme_text(), flags=re.MULTILINE)
    found = [p for p in parts[1:] if p.splitlines()[0].strip().lower() == heading.lower()]
    assert found, f"README has no section named {heading!r}"
    return found[0]


def test_front_end_ac8_the_status_line_says_the_api_and_the_web_app_exist() -> None:
    status = next(line for line in readme_text().splitlines() if line.startswith("- **Status:**"))
    lowered = status.lower()
    assert "engine" in lowered
    assert "api" in lowered
    assert "web app" in lowered or "front end" in lowered


def test_front_end_ac8_nothing_is_called_not_built_yet_beyond_the_status_line() -> None:
    lines = [line for line in readme_text().splitlines() if not line.startswith("- **Status:**")]
    unbuilt_screens = "Screens 11 (rules and method) and 12 (Ask) are not built"
    assert [
        line
        for line in lines
        if re.search(r"not (been )?built( yet)?", line.replace(unbuilt_screens, ""), re.IGNORECASE)
    ] == []
    assert not re.search(r"does not read\s+`?\.env", readme_text(), re.IGNORECASE)


def test_front_end_ac8_what_is_here_lists_the_engine_the_api_and_the_web_app() -> None:
    section = readme_section("What is here")
    assert "backend/" in section
    assert "frontend/" in section
    lowered = section.lower()
    assert "engine" in lowered
    assert re.search(r"\bapi\b", lowered)
    assert "web app" in lowered or "front end" in lowered


def test_front_end_ac8_the_readme_names_the_type_generation_and_the_smoke_commands() -> None:
    text = readme_text()
    assert "npm run gen:api" in text
    assert "npm --prefix frontend run test:smoke" in text


def test_front_end_ac8_the_front_end_section_covers_the_real_api() -> None:
    section = readme_section("Front end")
    assert "npm run dev:api" in section
    assert "npm run dev:web" in section
    assert "test:smoke" in section


def says_the_environment_wins(text: str) -> bool:
    sentences = re.split(r"(?<=[.!?])\s+|\n", text.lower())
    return any(
        "environment" in sentence
        and re.search(r"\bwins?\b|precedence|overrid|already (set|in)", sentence)
        for sentence in sentences
    )


def says_the_env_file_is_read(text: str) -> bool:
    sentences = re.split(r"(?<=[.!?])\s+|\n", text.lower())
    return any(
        ".env" in sentence and re.search(r"\breads?\b|\bloads?\b", sentence)
        for sentence in sentences
    )


def test_front_end_ac9_the_readme_says_the_env_file_is_read_and_the_environment_wins() -> None:
    text = readme_text()
    assert says_the_env_file_is_read(text), "README says the .env file is read"
    assert says_the_environment_wins(text), "README says a variable already in the environment wins"


def test_front_end_ac9_the_env_example_says_the_file_is_read_and_the_environment_wins() -> None:
    text = read(ROOT / ".env.example")
    assert says_the_env_file_is_read(text), ".env.example says the .env file is read"
    assert says_the_environment_wins(text), ".env.example says the environment wins"
    for key in ("MRA_DATA_DIR", "ANTHROPIC_API_KEY", "MRA_SESSION_SECRET"):
        assert key in text


def test_front_end_ac9_the_env_file_is_not_committed() -> None:
    ignore = read(ROOT / ".gitignore")
    assert re.search(r"^\.env\s*$", ignore, re.MULTILINE)
