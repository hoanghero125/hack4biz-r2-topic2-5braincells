"""AC-1, AC-8 (the script), AC-11: repository layout and text checks. No data needed."""

import json
import re
import subprocess
import sys
import tomllib
from pathlib import Path

import pytest

from mra.cli import main

BACKEND = Path(__file__).resolve().parents[2]
ROOT = BACKEND.parent

ORIGINAL_SCRIPTS = {
    "setup": "uv sync --project backend --locked",
    "test": "uv run --project backend pytest backend/tests",
    "lint": (
        "uv run --directory backend ruff check && uv run --directory backend ruff format --check"
        " && uv run --directory backend mypy"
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


def test_ac1_httpx_is_a_development_dependency_only() -> None:
    project = tomllib.loads(read(BACKEND / "pyproject.toml"))
    assert "httpx" in package_names(project["dependency-groups"]["dev"])
    assert "httpx" not in package_names(project["project"]["dependencies"])


def test_ac1_the_original_scripts_still_run_their_backend_command_first() -> None:
    current = scripts()
    assert list(current)[:4] == ["setup", "test", "lint", "check"]
    for name, command in ORIGINAL_SCRIPTS.items():
        assert current[name].startswith(command), f"{name} must begin with: {command}"
        extra = current[name][len(command) :]
        assert extra == "" or extra.startswith(" && "), f"{name}: anything added must follow ' && '"
    assert current["check"] == ORIGINAL_SCRIPTS["check"]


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
