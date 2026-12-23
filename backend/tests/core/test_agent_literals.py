"""No inline numbers and no phrase lists in the agent, the checker and the batch runner (AC-7, last
clause of the agent criteria in `ACCEPTANCE_AGENT.md`): every limit, code-point range and price unit
is read from the parameter block of `core/params.py`, and every list of words is a parameter too.

Two finders scan the source of `agent/`, `guard/` and `batch/`. The first is the one that scans the
policy modules (`suspects`: an integer other than 0, 1 and 2, and a string of digits only; booleans
and docstrings are not suspects). The second finds a list, tuple or set literal that holds two or
more string constants with a space in them; the scan leaves out two shapes of product text (see
`reported_phrase_lists`). Each finder is shown on a sample file first."""

import ast
from collections.abc import Iterator
from pathlib import Path

import pytest

from tests.core.test_ac_policy_params import suspects

SRC = Path(__file__).resolve().parents[2] / "src" / "mra"
PACKAGES = ["agent", "guard", "batch"]


def phrase_lists(path: Path) -> Iterator[tuple[int, list[str]]]:
    """The list, tuple and set literals of a module that hold two or more string constants with a
    space in them, with the line and those strings. Docstrings are statements, not elements."""
    tree = ast.parse(path.read_text(encoding="utf-8"))
    for node in ast.walk(tree):
        if not isinstance(node, ast.List | ast.Tuple | ast.Set):
            continue
        phrases = [
            element.value
            for element in node.elts
            if isinstance(element, ast.Constant)
            and isinstance(element.value, str)
            and " " in element.value
        ]
        if len(phrases) >= 2:
            yield node.lineno, phrases


MESSAGES_FILE = "agent/deterministic.py"
PROMPT_FILE = "agent/prompt.py"


def is_message_pair(node: ast.AST) -> bool:
    """A tuple of exactly two string constants: the first has a non-ASCII character (Vietnamese),
    the second is ASCII only (English). One message in two languages."""
    if not isinstance(node, ast.Tuple) or len(node.elts) != 2:
        return False
    first, second = node.elts
    return (
        isinstance(first, ast.Constant)
        and isinstance(first.value, str)
        and not first.value.isascii()
        and isinstance(second, ast.Constant)
        and isinstance(second.value, str)
        and second.value.isascii()
    )


def reported_phrase_lists(path: Path, root: Path = SRC) -> Iterator[tuple[int, list[str]]]:
    """The phrase lists of a module, less the two shapes that are product text and not lists a rule
    matches against. Both are keyed on the path under `root` (the package folder), never on a file
    name alone: in `agent/deterministic.py` a tuple of exactly two strings, the first with a
    non-ASCII character and the second ASCII only (a Vietnamese and an English text of one
    message); in `agent/prompt.py` the first list literal inside the function `render_policy` (the
    sentences of the system prompt). Limit: a pair of one Vietnamese and one English phrase used as
    a word list has the shape of a message and is not reported."""
    tree = ast.parse(path.read_text(encoding="utf-8"))
    relative = path.relative_to(root).as_posix()
    skipped_list: ast.AST | None = None
    if relative == PROMPT_FILE:
        lists = [
            node
            for function in ast.walk(tree)
            if isinstance(function, ast.FunctionDef) and function.name == "render_policy"
            for node in ast.walk(function)
            if isinstance(node, ast.List)
        ]
        if lists:
            skipped_list = min(lists, key=lambda node: (node.lineno, node.col_offset))

    for node in ast.walk(tree):
        if not isinstance(node, ast.List | ast.Tuple | ast.Set):
            continue
        phrases = [
            element.value
            for element in node.elts
            if isinstance(element, ast.Constant)
            and isinstance(element.value, str)
            and " " in element.value
        ]
        if len(phrases) < 2:
            continue
        if relative == MESSAGES_FILE and is_message_pair(node):
            continue
        if node is skipped_list:
            continue
        yield node.lineno, phrases


def sources_of(package: str) -> list[Path]:
    found = sorted((SRC / package).rglob("*.py"))
    assert found, f"no source files under {package}/"
    return found


# --- the finders find what they are meant to --------------------------------------------------


def test_ac7_the_number_finder_finds_what_it_is_meant_to(tmp_path: Path) -> None:
    sample = tmp_path / "sample.py"
    sample.write_text(
        '"""A sentence with 30 in it."""\n'
        "A = 0x7E\nB = (0x20, 0x7E)\nC = 1_000_000\nD = '642'\nE = 'ESCROW'\nF = 2\nG = True\n"
        "H = x[0]\nI = 100\n",
        encoding="utf-8",
    )
    assert sorted(suspects(sample), key=lambda found: found[0]) == [
        (2, 0x7E),
        (3, 0x20),
        (3, 0x7E),
        (4, 1_000_000),
        (5, "642"),
        (10, 100),
    ]


def test_ac7_the_phrase_finder_finds_lists_tuples_and_sets_of_phrases(tmp_path: Path) -> None:
    sample = tmp_path / "sample.py"
    sample.write_text(
        '"""A docstring, with several words, is not a list."""\n'
        'A = ["past due", "write off"]\n'
        'B = ("bad debt", "never paid", "x")\n'
        'C = {"make a claim", "file a claim"}\n'
        'D = ["one phrase", "single", "words"]\n'
        'E = ("alone",)\n'
        'F = "a plain sentence with spaces"\n'
        'G = {"key": "two words", "other": "more words"}\n'
        'H = [["past due"], ["write off"]]\n',
        encoding="utf-8",
    )
    found = {line: set(phrases) for line, phrases in phrase_lists(sample)}
    assert found == {
        2: {"past due", "write off"},
        3: {"bad debt", "never paid"},
        4: {"make a claim", "file a claim"},
    }


def test_ac7_the_phrase_finder_counts_the_elements_of_one_literal_only(tmp_path: Path) -> None:
    sample = tmp_path / "sample.py"
    sample.write_text(
        'A = [["past due", "x"], ["write off", "y"]]\nB = ("a b",)\n', encoding="utf-8"
    )
    assert list(phrase_lists(sample)) == []


def written(root: Path, relative: str, text: str) -> Path:
    path = root / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def reported_lines(root: Path, relative: str, text: str) -> list[int]:
    path = written(root, relative, text)
    return sorted(line for line, _ in reported_phrase_lists(path, root))


def test_ac7_a_message_pair_in_the_messages_file_is_not_reported(tmp_path: Path) -> None:
    text = 'A = ("khách hàng", "the customer")\n'
    assert reported_lines(tmp_path, "agent/deterministic.py", text) == []


@pytest.mark.parametrize(
    "text",
    [
        'A = ["khách hàng", "the customer"]\n',
        'A = {"khách hàng", "the customer"}\n',
        'A = ("khách hàng", "the customer", "x")\n',
        'A = ("bad debt", "write off")\n',
        'A = ("nợ xấu", "xóa sổ")\n',
        'A = ("the customer", "khách hàng")\n',
        'A = ("khách hàng", "the customer", "x y")\n',
        'A = ["đơn vị", "the carrier", "the team"]\n',
        'A = {"a b", "c d"}\n',
    ],
    ids=[
        "list",
        "set",
        "three-strings",
        "two-ascii-phrases",
        "two-vietnamese-phrases",
        "english-first",
        "three-with-a-phrase",
        "list-of-three",
        "set-of-ascii",
    ],
)
def test_ac7_any_other_shape_in_the_messages_file_is_reported(tmp_path: Path, text: str) -> None:
    assert reported_lines(tmp_path, "agent/deterministic.py", text) == [1]


@pytest.mark.parametrize("folder", ["guard", "batch", "agent/sub", "other"])
@pytest.mark.parametrize("name", ["deterministic.py", "prompt.py"])
def test_ac7_the_exceptions_belong_to_the_path_and_not_to_the_file_name(
    tmp_path: Path, folder: str, name: str
) -> None:
    pair = 'A = ("khách hàng", "the customer")\n'
    assert reported_lines(tmp_path, f"{folder}/{name}", pair) == [1]
    inside = 'def render_policy():\n    return ["one sentence here", "another sentence here"]\n'
    assert reported_lines(tmp_path, f"{folder}/{name}", inside) == [2]


def test_ac7_limit_a_vietnamese_and_an_english_phrase_as_a_word_list_has_the_shape_of_a_message(
    tmp_path: Path,
) -> None:
    text = 'LOSS = ("nợ xấu", "bad debt")\n'
    assert reported_lines(tmp_path, "agent/deterministic.py", text) == []


def test_ac7_a_file_of_another_name_in_agent_gets_no_exception(tmp_path: Path) -> None:
    assert reported_lines(tmp_path, "agent/other.py", 'A = ("khách hàng", "the customer")\n') == [1]
    inside = 'def render_policy():\n    return ["one sentence here", "another sentence here"]\n'
    assert reported_lines(tmp_path, "agent/other.py", inside) == [2]


def test_ac7_only_the_first_list_in_render_policy_of_the_prompt_file_is_skipped(
    tmp_path: Path,
) -> None:
    text = (
        "def render_policy():\n"
        '    lines = ["one sentence here", "another sentence here", "a third one"]\n'
        '    more = ["past due", "write off"]\n'
        "    return lines + more\n"
        "\n"
        "def render_other():\n"
        '    return ["one sentence here", "another sentence here"]\n'
        "\n"
        'TOP = ["one sentence here", "another sentence here"]\n'
        'PAIR = ("khách hàng", "the customer")\n'
    )
    assert reported_lines(tmp_path, "agent/prompt.py", text) == [3, 7, 9, 10]


def test_ac7_a_single_list_in_render_policy_of_the_prompt_file_is_not_reported(
    tmp_path: Path,
) -> None:
    text = (
        "def render_policy():\n"
        "    rules = [\n"
        '        "one sentence here",\n'
        '        "another sentence here",\n'
        "    ]\n"
        '    return "\\n".join(rules)\n'
    )
    assert reported_lines(tmp_path, "agent/prompt.py", text) == []


# --- the scans --------------------------------------------------------------------------------


@pytest.mark.parametrize("package", PACKAGES)
def test_ac7_no_number_other_than_0_1_and_2_is_written_in_the_source(package: str) -> None:
    hits = [
        f"{path.relative_to(SRC.parent.parent)}:{line}: {value!r}"
        for path in sources_of(package)
        for line, value in suspects(path)
    ]
    assert hits == [], "numbers written inline; they belong in `core/params.py`:\n" + "\n".join(
        hits
    )


@pytest.mark.parametrize("package", PACKAGES)
def test_ac7_no_list_of_phrases_is_written_in_the_source(package: str) -> None:
    hits = [
        f"{path.relative_to(SRC.parent.parent)}:{line}: {phrases!r}"
        for path in sources_of(package)
        for line, phrases in reported_phrase_lists(path)
    ]
    assert hits == [], "phrase lists written inline; they belong in `core/params.py`:\n" + (
        "\n".join(hits)
    )
