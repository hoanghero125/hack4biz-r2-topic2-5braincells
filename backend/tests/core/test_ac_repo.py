"""AC-1, AC-10, AC-11, AC-13, AC-14, AC-15: repository layout and text checks. No data needed."""

import json
import re
from collections.abc import Iterator
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[2]
ROOT = BACKEND.parent
SRC = BACKEND / "src"
TEXT_SUFFIXES = {".py", ".toml", ".md", ".txt", ".yml", ".yaml", ".json", ".cfg", ".ini"}


def read(path: Path) -> str:
    assert path.is_file(), f"missing file: {path.relative_to(ROOT)}"
    return path.read_text(encoding="utf-8")


def backend_text_files() -> Iterator[Path]:
    for path in sorted(BACKEND.rglob("*")):
        parts = path.relative_to(BACKEND).parts
        if any(p.startswith(".") or p == "__pycache__" for p in parts):
            continue
        if path.is_file() and path.suffix in TEXT_SUFFIXES:
            yield path


# --- AC-1 -------------------------------------------------------------------------------------


def test_ac1_package_json_has_the_four_scripts() -> None:
    scripts = json.loads(read(ROOT / "package.json"))["scripts"]
    for name in ("setup", "test", "lint", "check"):
        assert isinstance(scripts.get(name), str) and scripts[name].strip(), name


def test_ac1_backend_layout_and_python_version() -> None:
    pyproject = read(BACKEND / "pyproject.toml")
    assert re.search(r'requires-python\s*=\s*"[^"]*3\.12', pyproject)
    assert (SRC / "mra" / "__init__.py").is_file()
    assert (BACKEND / "tests").is_dir()


def test_ac1_env_example_names_the_data_variable_with_no_value() -> None:
    lines = [line.strip() for line in read(ROOT / ".env.example").splitlines()]
    assert "MRA_DATA_DIR=" in lines


# --- AC-11 ------------------------------------------------------------------------------------


def test_ac11_no_order_id_or_merchant_id_in_the_product_source() -> None:
    files = [p for p in sorted(SRC.rglob("*")) if p.is_file() and "__pycache__" not in p.parts]
    assert files
    pattern = re.compile(r"\b(?:ORD|MCH)-\d+")
    hits = [
        f"{p.relative_to(ROOT)}:{n}"
        for p in files
        for n, line in enumerate(p.read_text(encoding="utf-8").splitlines(), 1)
        if pattern.search(line)
    ]
    assert hits == []


# --- AC-13 ------------------------------------------------------------------------------------


def ci_text() -> str:
    return read(ROOT / ".github" / "workflows" / "ci.yml")


def test_ac13_ci_runs_install_lint_type_check_and_test() -> None:
    text = ci_text()
    assert re.search(r"npm run setup|uv sync", text), "install step"
    assert re.search(r"npm run lint|ruff check", text), "lint step"
    assert re.search(r"npm run lint|mypy", text), "type-check step"
    assert re.search(r"npm test|npm run test|pytest", text), "test step"


def test_ac13_ci_has_a_single_job() -> None:
    text = ci_text()
    after_jobs = text.split("\njobs:", 1)[1]
    jobs = re.findall(r"^  [A-Za-z0-9_-]+:\s*$", after_jobs, flags=re.MULTILINE)
    assert len(jobs) == 1


def test_ac13_ci_uses_no_data_path_and_no_key() -> None:
    text = ci_text()
    for word in ("MRA_DATA_DIR", "assignment", "dataset", "secrets.", "API_KEY", "ANTHROPIC"):
        assert word not in text, word


# --- AC-14 ------------------------------------------------------------------------------------


def test_ac14_readme_says_how_to_install_point_at_the_data_and_run_check_and_tests() -> None:
    text = read(ROOT / "README.md")
    assert "npm run setup" in text
    assert "MRA_DATA_DIR" in text
    assert "npm run check" in text
    assert "npm test" in text


# --- AC-15 ------------------------------------------------------------------------------------


def test_ac15_claude_md_exists_at_the_root() -> None:
    assert (ROOT / "CLAUDE.md").is_file()


SECRET_PATTERN = re.compile(r"sk-[A-Za-z0-9_-]{20,}|AKIA[0-9A-Z]{16}|BEGIN [A-Z ]*PRIVATE KEY")


def checked_documents() -> list[Path]:
    others = ["README.md", "CLAUDE.md", "package.json", ".env.example", ".github/workflows/ci.yml"]
    return [*backend_text_files(), *(ROOT / name for name in others)]


def test_ac15_documents_to_check_are_found() -> None:
    files = checked_documents()
    assert any(p.name == "pyproject.toml" for p in files)
    assert sum(1 for p in files if p.suffix == ".py") >= 10
    for name in ("README.md", "CLAUDE.md", "package.json", ".env.example", "ci.yml"):
        assert any(p.name == name for p in files)
        assert next(p for p in files if p.name == name).is_file(), name


def test_ac15_no_secret_in_the_checked_files() -> None:
    hits = [
        str(p.relative_to(ROOT))
        for p in checked_documents()
        if p.is_file() and SECRET_PATTERN.search(p.read_text("utf-8"))
    ]
    assert hits == []


def test_ac15_no_data_file_is_kept_under_backend_except_the_invented_mini_data_set() -> None:
    mini = BACKEND / "tests" / "fixtures" / "mini"
    # Bundled reference data (architecture.md section 7.3): VPBank's published terms, not the
    # organisers' data package.
    reference = BACKEND / "src" / "mra" / "reference"
    csvs = [
        p
        for p in BACKEND.rglob("*.csv")
        if not any(x.startswith(".") for x in p.parts)
        and mini not in p.parents
        and reference not in p.parents
    ]
    assert csvs == []
