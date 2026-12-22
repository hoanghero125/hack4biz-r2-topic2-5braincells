"""AC-1, AC-10, AC-11, AC-13, AC-14, AC-15: repository layout and text checks. No data needed."""

import io
import json
import re
import subprocess
import zipfile
from pathlib import Path

import pytest

BACKEND = Path(__file__).resolve().parents[2]
ROOT = BACKEND.parent
SRC = BACKEND / "src"
MINI = BACKEND / "tests" / "fixtures" / "mini"


def read(path: Path) -> str:
    assert path.is_file(), f"missing file: {path.relative_to(ROOT)}"
    return path.read_text(encoding="utf-8")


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


WORKSPACE = "${{ github.workspace }}"
MINI_IN_WORKSPACE = f"{WORKSPACE}/backend/tests/fixtures/mini"


def settings_of(text: str, name: str) -> list[str]:
    """The value given to `name` at each place the workflow sets it (`NAME: value` in an `env:`
    block, or `NAME=value` in a command), quotes removed. An expression `${{ ... }}` is one piece
    although it holds spaces."""
    found = re.findall(r"""["']?""" + name + r"""["']?\s*[:=]\s*((?:\$\{\{[^}]*\}\}|\S)+)""", text)
    return [value.strip("\"'") for value in found]


def data_dir_values(text: str) -> list[str]:
    return settings_of(text, "MRA_DATA_DIR")


def data_dir_problems(text: str) -> list[str]:
    """What is wrong with the way a workflow text names the data folder: a mention of the name
    that is not a setting this reader parses, or a value that is not the mini folder."""
    problems = []
    mentions, values = text.count("MRA_DATA_DIR"), data_dir_values(text)
    if mentions != len(values):
        problems.append(f"{mentions} mentions but {len(values)} settings read")
    problems += [f"the folder is {value}" for value in values if value != MINI_IN_WORKSPACE]
    return problems


FORBIDDEN_WORDS = (r"assignment", r"dataset", r"\bsecrets\b", r"API_KEY", r"ANTHROPIC")


def forbidden_words_in(text: str) -> list[str]:
    return [word for word in FORBIDDEN_WORDS if re.search(word, text, re.IGNORECASE)]


def test_ac13_ci_uses_no_data_path_and_no_key() -> None:
    """The data folder may be named only as the committed mini folder (next test)."""
    assert forbidden_words_in(ci_text()) == []


def test_ac13_the_word_secrets_is_refused_in_any_form() -> None:
    for planted in ('token: ${{ secrets["X"] }}', "key: ${{ secrets.X }}", "run: echo secrets"):
        assert forbidden_words_in(planted) == [r"\bsecrets\b"], planted
    assert forbidden_words_in("a secretsmith") == []  # only the whole word


@pytest.mark.parametrize(
    "planted",
    [
        "key: ${{ SECRETS.X }}",
        "key: ${{ Secrets.X }}",
        "key: ${{ sEcReTs['X'] }}",
        "env: api_key",
        "env: Anthropic",
        "path: Assignment/x",
        "path: DataSet/x",
    ],
)
def test_ac13_the_forbidden_words_are_refused_in_any_letter_case(planted: str) -> None:
    assert forbidden_words_in(planted) != [], planted


def test_ac13_ci_names_a_data_folder_only_as_the_committed_mini_folder_in_the_workspace() -> None:
    assert data_dir_problems(ci_text()) == []
    assert (MINI / "data" / "_manifest.json").is_file()  # the folder the value names is committed


@pytest.mark.parametrize(
    "planted",
    [
        'env:\n  "MRA_DATA_DIR": /outside/folder\n',
        "env:\n  'MRA_DATA_DIR': /outside/folder\n",
        "env:\n  MRA_DATA_DIR: /outside/folder\n",
        'run: MRA_DATA_DIR="/outside/folder" mra check\n',
        "env:\n  MRA_DATA_DIR:\n",
        "# MRA_DATA_DIR is set below\n",
    ],
    ids=[
        "double-quoted key",
        "single-quoted key",
        "plain key",
        "quoted value",
        "no value",
        "comment",
    ],
)
def test_ac13_a_data_folder_outside_the_mini_folder_or_a_mention_that_is_not_read_is_refused(
    planted: str,
) -> None:
    assert data_dir_problems(planted) != []


@pytest.mark.parametrize(
    "key", ["MRA_DATA_DIR", '"MRA_DATA_DIR"', "'MRA_DATA_DIR'"], ids=["plain", "double", "single"]
)
def test_ac13_the_mini_folder_is_accepted_under_a_quoted_or_plain_key(key: str) -> None:
    assert data_dir_problems(f"env:\n  {key}: {MINI_IN_WORKSPACE}\n") == []


def smoke_steps(text: str) -> list[str]:
    """The steps of the job that run the end-to-end smoke, in file order."""
    steps = re.split(r"\n      - (?=\w)", text.split("\n    steps:\n", 1)[1])
    return [s for s in steps if "test:smoke" in s]


def test_ac13_ci_runs_the_smoke_in_sample_mode_and_then_in_engine_mode_over_the_mini_set() -> None:
    steps = smoke_steps(ci_text())
    assert len(steps) == 2, "one smoke step in sample mode, then one in engine mode"
    sample, engine = steps
    assert "MRA_DATA_DIR" not in sample and "MRA_DB_PATH" not in sample
    assert data_dir_values(engine) == [MINI_IN_WORKSPACE]
    paths = settings_of(engine, "MRA_DB_PATH")
    assert len(paths) == 1 and re.fullmatch(r"\$\{\{ runner\.temp \}\}/[^\s$]+", paths[0]), paths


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


SECRET_PATTERN = re.compile(
    r"sk-[A-Za-z0-9_-]{20,}|AKIA[0-9A-Z]{16}|BEGIN [A-Z ]*PRIVATE KEY"
    r"|ghp_[A-Za-z0-9]{36}|github_pat_[A-Za-z0-9_]{22,}|AIza[0-9A-Za-z_-]{35}"
)


# The scan reads every file git tracks. A file of these kinds is not UTF-8 text, so it is read as
# bytes (every byte kept, so that a key written in it in plain letters is found); an .xlsx file is
# a zip archive (so is a .docx or .pptx file), so each of its parts is read as bytes. Each kind has
# its reason.
READ_AS_BYTES = {
    ".png": "an image, not UTF-8 text",
    ".jpg": "an image, not UTF-8 text",
    ".jpeg": "an image, not UTF-8 text",
    ".gif": "an image, not UTF-8 text",
    ".ico": "an image, not UTF-8 text",
    ".webp": "an image, not UTF-8 text",
    ".woff": "a font, not UTF-8 text",
    ".woff2": "a font, not UTF-8 text",
    ".ttf": "a font, not UTF-8 text",
    ".otf": "a font, not UTF-8 text",
    ".fntdata": "a font as PowerPoint embeds it, not UTF-8 text",
    ".pdf": "a document in a binary format, not UTF-8 text",
    ".xlsx": "a zip archive of XML parts: read part by part",
    ".docx": "a zip archive of XML parts: read part by part",
    ".pptx": "a zip archive of XML parts: read part by part",
}
READ_PART_BY_PART = (".xlsx", ".docx", ".pptx")


def tracked_files(root: Path) -> list[str]:
    """The files git tracks under `root`, as paths relative to it. A failure of git is an error of
    the test, never an empty list."""
    done = subprocess.run(
        ["git", "-C", str(root), "ls-files", "-z"], capture_output=True, check=True, timeout=60
    )
    return [name for name in done.stdout.decode("utf-8").split("\0") if name]


def scanned_files(root: Path, files: list[str]) -> list[str]:
    """The files to read: every one listed that is a regular file (none is left out)."""
    return [name for name in files if (root / name).is_file() and not (root / name).is_symlink()]


def texts_of(root: Path, name: str) -> list[str] | None:
    """What to search in a file: its text, or for a kind read as bytes, its bytes (one string per
    zip part for an .xlsx, .docx or .pptx file). None for a file that is not UTF-8 and not of such
    a kind."""
    raw = (root / name).read_bytes()
    suffix = Path(name).suffix.lower()
    if suffix in READ_PART_BY_PART:
        try:
            with zipfile.ZipFile(io.BytesIO(raw)) as archive:
                return [archive.read(part).decode("latin-1") for part in archive.namelist()]
        except zipfile.BadZipFile:
            return [raw.decode("latin-1")]
    if suffix in READ_AS_BYTES:
        return [raw.decode("latin-1")]
    try:
        return [raw.decode("utf-8")]
    except UnicodeDecodeError:
        return None


def secret_hits(root: Path, files: list[str]) -> list[str]:
    """The files among `files` that hold something that looks like a key, by path only (never the
    text). A file that is not UTF-8 and is not of a kind read as bytes is reported too: it cannot
    be left unread without saying so."""
    hits = []
    for name in scanned_files(root, files):
        texts = texts_of(root, name)
        if texts is None:
            hits.append(f"{name} (not UTF-8 and not a kind read as bytes)")
        elif any(SECRET_PATTERN.search(text) for text in texts):
            hits.append(name)
    return hits


def fake_key() -> str:
    """Built when the test runs, so that no key-shaped text is written in this file."""
    return "sk-" + "x" * 24


PLANTED = [
    "notes.md",
    "data/sample.csv",
    "settings.json",
    "docs/design/page.txt",
    "frontend/src/app.ts",
    ".env.example",
    "config/ci.yml",
    "pyproject.toml",
]


def plant(root: Path, name: str, text: str) -> None:
    target = root / name
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(text, encoding="utf-8")


@pytest.mark.parametrize("name", PLANTED)
def test_ac15_the_scan_catches_a_key_in_any_kind_of_tracked_file(tmp_path: Path, name: str) -> None:
    plant(tmp_path, name, f"line one\nvalue = {fake_key()}\nline three\n")
    assert secret_hits(tmp_path, [name]) == [name]


def test_ac15_the_scan_gives_no_hit_on_a_clean_copy(tmp_path: Path) -> None:
    for name in PLANTED:
        plant(tmp_path, name, "nothing secret here\nsk-short\n")
    assert secret_hits(tmp_path, PLANTED) == []


def test_ac15_the_scan_names_only_the_files_that_hold_a_key(tmp_path: Path) -> None:
    for name in PLANTED:
        plant(tmp_path, name, "nothing secret here\n")
    plant(tmp_path, "docs/design/page.txt", fake_key())
    plant(tmp_path, "data/sample.csv", f"a,b\n1,{fake_key()}\n")
    assert sorted(secret_hits(tmp_path, PLANTED)) == ["data/sample.csv", "docs/design/page.txt"]


@pytest.mark.parametrize(
    "key_text",
    [
        "AKIA" + "A" * 16,
        "-----BEGIN " + "RSA PRIVATE KEY-----",
        "ghp_" + "a1" * 18,
        "github_pat_" + "B_" * 11,
        "github_pat_" + "b" * 30,
        "AIza" + "c-" * 17 + "c",
    ],
    ids=[
        "cloud access key",
        "private key block",
        "code host token",
        "code host fine-grained token (22)",
        "code host fine-grained token (30)",
        "map service key",
    ],
)
def test_ac15_the_scan_catches_the_other_key_shapes(tmp_path: Path, key_text: str) -> None:
    plant(tmp_path, "docs/a.md", key_text)
    assert secret_hits(tmp_path, ["docs/a.md"]) == ["docs/a.md"]


def test_ac15_the_scan_reads_only_the_files_it_is_given(tmp_path: Path) -> None:
    plant(tmp_path, "docs/untracked.md", fake_key())
    plant(tmp_path, "docs/tracked.md", "clean")
    assert secret_hits(tmp_path, ["docs/tracked.md"]) == []


@pytest.mark.parametrize(
    "short",
    ["ghp_" + "a" * 35, "github_pat_" + "b" * 21, "AIza" + "c" * 34, "sk-" + "x" * 19],
    ids=["code host token", "fine-grained token", "map service key", "api key"],
)
def test_ac15_a_value_one_character_short_of_a_key_shape_is_not_a_hit(
    tmp_path: Path, short: str
) -> None:
    plant(tmp_path, "docs/a.md", short)
    assert secret_hits(tmp_path, ["docs/a.md"]) == []


@pytest.mark.parametrize(
    "name", ["logo.png", "photo.jpg", "scan.pdf", "font.woff2", "font.ttf"], ids=lambda n: n
)
def test_ac15_a_key_in_the_raw_bytes_of_a_file_of_a_binary_kind_is_found(
    tmp_path: Path, name: str
) -> None:
    (tmp_path / name).write_bytes(
        b"\x89PNG\r\n\x1a\n\xff\xfe\x00" + fake_key().encode() + b"\x80\x00"
    )
    assert secret_hits(tmp_path, [name]) == [name]


def test_ac15_a_binary_file_without_a_key_is_not_a_hit(tmp_path: Path) -> None:
    (tmp_path / "logo.png").write_bytes(b"\x89PNG\r\n\x1a\n\xff\xfe\x00\x80 sk-short")
    assert secret_hits(tmp_path, ["logo.png"]) == []


def workbook(path: Path, parts: dict[str, str]) -> None:
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as archive:
        for part, text in parts.items():
            archive.writestr(part, text)


def test_ac15_a_key_in_one_part_of_a_workbook_is_found_although_the_file_is_compressed(
    tmp_path: Path,
) -> None:
    workbook(
        tmp_path / "model.xlsx",
        {
            "[Content_Types].xml": "<Types/>",
            "xl/sharedStrings.xml": f"<si><t>{fake_key()}</t></si>",
        },
    )
    assert fake_key().encode() not in (tmp_path / "model.xlsx").read_bytes()  # packed away
    assert secret_hits(tmp_path, ["model.xlsx"]) == ["model.xlsx"]


def test_ac15_a_workbook_without_a_key_is_not_a_hit_and_one_that_is_not_a_zip_is_read_as_bytes(
    tmp_path: Path,
) -> None:
    workbook(tmp_path / "clean.xlsx", {"xl/sharedStrings.xml": "<si><t>nothing</t></si>"})
    (tmp_path / "broken.xlsx").write_bytes(b"not a zip " + fake_key().encode())
    assert secret_hits(tmp_path, ["clean.xlsx", "broken.xlsx"]) == ["broken.xlsx"]


ARCHIVE_PARTS = {
    ".docx": "word/document.xml",
    ".pptx": "ppt/slides/slide1.xml",
}


@pytest.mark.parametrize("suffix", sorted(ARCHIVE_PARTS))
def test_ac15_a_key_in_one_part_of_a_document_or_a_deck_is_found_although_it_is_compressed(
    tmp_path: Path, suffix: str
) -> None:
    name = f"file{suffix}"
    workbook(
        tmp_path / name,
        {"[Content_Types].xml": "<Types/>", ARCHIVE_PARTS[suffix]: f"<t>{fake_key()}</t>"},
    )
    assert fake_key().encode() not in (tmp_path / name).read_bytes()  # packed away
    assert secret_hits(tmp_path, [name]) == [name]


@pytest.mark.parametrize("suffix", sorted(ARCHIVE_PARTS))
def test_ac15_a_clean_document_or_deck_is_not_a_hit_and_one_that_is_not_a_zip_is_read_as_bytes(
    tmp_path: Path, suffix: str
) -> None:
    workbook(tmp_path / f"clean{suffix}", {ARCHIVE_PARTS[suffix]: "<t>nothing</t>"})
    (tmp_path / f"broken{suffix}").write_bytes(b"not a zip " + fake_key().encode())
    assert secret_hits(tmp_path, [f"clean{suffix}", f"broken{suffix}"]) == [f"broken{suffix}"]


def test_ac15_a_file_that_is_not_text_and_not_a_kind_read_as_bytes_is_reported(
    tmp_path: Path,
) -> None:
    (tmp_path / "blob.dat").write_bytes(b"\xff\xfe\x00\x80")
    assert secret_hits(tmp_path, ["blob.dat"]) == [
        "blob.dat (not UTF-8 and not a kind read as bytes)"
    ]


def test_ac15_the_list_comes_from_git_in_a_repository_made_for_the_test(tmp_path: Path) -> None:
    plant(tmp_path, "docs/notes.md", fake_key())
    plant(tmp_path, "frontend/src/main.tsx", "clean")
    plant(tmp_path, "left-out.md", fake_key())  # not added to git
    subprocess.run(["git", "-C", str(tmp_path), "init", "-q"], check=True, timeout=60)
    subprocess.run(
        ["git", "-C", str(tmp_path), "add", "docs/notes.md", "frontend/src/main.tsx"],
        check=True,
        timeout=60,
    )
    files = tracked_files(tmp_path)
    assert sorted(files) == ["docs/notes.md", "frontend/src/main.tsx"]
    assert secret_hits(tmp_path, files) == ["docs/notes.md"]


def test_ac15_the_scan_fails_when_git_is_not_available(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("PATH", str(tmp_path))  # a folder with no git in it
    with pytest.raises(OSError):
        tracked_files(ROOT)


def test_ac15_the_scan_fails_outside_a_repository(tmp_path: Path) -> None:
    with pytest.raises(subprocess.CalledProcessError):
        tracked_files(tmp_path)


def test_ac15_the_scanned_files_include_the_documents_the_data_and_the_front_end() -> None:
    scanned = scanned_files(ROOT, tracked_files(ROOT))
    assert any(n.startswith("docs/") and n.endswith(".md") for n in scanned)
    assert any(n.endswith(".csv") for n in scanned)
    assert any(n.startswith("frontend/src/") and n.endswith((".ts", ".tsx")) for n in scanned)
    assert sum(1 for n in scanned if n.endswith(".py")) >= 10
    for name in (
        "README.md",
        "CLAUDE.md",
        "package.json",
        ".env.example",
        ".github/workflows/ci.yml",
    ):
        assert name in scanned, name
    assert any(n.endswith("pyproject.toml") for n in scanned)


def test_ac15_no_tracked_file_is_left_unread_and_the_binary_ones_are_read_as_bytes() -> None:
    files = tracked_files(ROOT)
    scanned = scanned_files(ROOT, files)
    assert sorted(scanned) == sorted(files)
    binary = [n for n in scanned if Path(n).suffix.lower() in READ_AS_BYTES]
    assert any(n.endswith(".png") for n in binary) and any(n.endswith(".xlsx") for n in binary)
    assert [n for n in scanned if texts_of(ROOT, n) is None] == []
    workbooks = [n for n in binary if n.endswith(".xlsx")]
    assert all(len(texts_of(ROOT, n) or []) > 1 for n in workbooks), "a workbook has several parts"
    for suffix in (".docx", ".pptx"):
        archives = [n for n in binary if n.endswith(suffix)]
        assert archives, suffix
        assert all(len(texts_of(ROOT, n) or []) > 1 for n in archives), "an archive has parts"


def test_ac15_no_secret_in_the_tracked_files() -> None:
    assert secret_hits(ROOT, tracked_files(ROOT)) == []


# The product's own reference tables, the only csv files kept under `backend/` besides the invented
# mini data set. They are not data of the organisers or of any merchant: `vpbank_terms.csv` is the
# fees VPBank publishes, each row with its source, written by the team (the same table as
# `docs/business/vpbank-terms.csv`; `test_ac_vpbank.py`:
# `test_ac19_the_packaged_terms_file_is_byte_identical_to_the_documents_copy` requires the two
# copies to be byte-identical), and `vpbank_service_map.csv` maps transaction types to services.
ALLOWED_REFERENCE_FILES = frozenset(
    {
        "src/mra/reference/vpbank_terms.csv",
        "src/mra/reference/vpbank_service_map.csv",
    }
)
MINI_RELATIVE = ("tests", "fixtures", "mini")


def data_files_under(backend: Path) -> list[str]:
    """The csv files under `backend` that are neither the invented mini data set nor one of the two
    reference tables, as paths relative to it. Only the parts relative to `backend` are judged, so
    a folder such as `.venv` inside it is skipped and the place of the checkout does not matter."""
    found = []
    for path in sorted(backend.rglob("*.csv")):
        relative = path.relative_to(backend)
        if any(part.startswith(".") for part in relative.parts):
            continue
        if relative.parts[:3] == MINI_RELATIVE:
            continue
        if relative.as_posix() in ALLOWED_REFERENCE_FILES:
            continue
        found.append(relative.as_posix())
    return found


def test_ac15_no_data_file_is_kept_under_backend_except_the_invented_mini_data_set() -> None:
    assert data_files_under(BACKEND) == []


def test_ac15_the_two_reference_tables_are_where_the_allow_list_says() -> None:
    for name in ALLOWED_REFERENCE_FILES:
        assert (BACKEND / name).is_file(), name


def test_ac15_a_checkout_under_a_dot_folder_does_not_hide_a_data_file(tmp_path: Path) -> None:
    backend = tmp_path / ".claude" / "worktrees" / "x" / "backend"
    plant(backend, "src/mra/reference/other.csv", "a,b\n1,2\n")
    plant(backend, "src/mra/reference/vpbank_terms.csv", "a,b\n")
    plant(backend, "tests/fixtures/mini/data/orders.csv", "a,b\n")
    plant(backend, ".venv/lib/site/data.csv", "a,b\n")
    plant(backend, "data/orders.csv", "a,b\n")
    assert data_files_under(backend) == ["data/orders.csv", "src/mra/reference/other.csv"]


def test_ac15_a_third_csv_beside_the_reference_tables_is_caught(tmp_path: Path) -> None:
    for name in ALLOWED_REFERENCE_FILES:
        plant(tmp_path, name, "a,b\n")
    assert data_files_under(tmp_path) == []
    plant(tmp_path, "src/mra/reference/merchants.csv", "a,b\n")
    assert data_files_under(tmp_path) == ["src/mra/reference/merchants.csv"]
