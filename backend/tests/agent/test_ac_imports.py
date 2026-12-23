"""Where the agent package, the guard and the core may reach (architecture 2.1, 9):
each file of the agent imports from `mra` only the modules its own list allows, none of the
modules that hold the verdict, and no model or network client except the one lazy
`import anthropic` in the
constructor of the client; the guard reads only two modules of the agent; no module imports the
batch package; the core imports no other package of `mra`. Checked on the imports of every file and,
in a fresh interpreter, on what a plain `import` of each agent module loads."""

import ast
import json
import subprocess
import sys
from collections.abc import Iterator
from pathlib import Path

import pytest

BACKEND = Path(__file__).resolve().parents[2]
SOURCE = BACKEND / "src" / "mra"
AGENT = SOURCE / "agent"
GUARD = SOURCE / "guard"
CORE = SOURCE / "core"

CORE_BASE = {
    "mra.core.scope",
    "mra.core.records",
    "mra.core.policy_table",
    "mra.core.params",
}
TOOL_CORE = CORE_BASE | {
    "mra.core.calendar",
    "mra.core.money",
    "mra.core.match",
    "mra.core.bank_lines",
    "mra.core.forecast",
    "mra.core.evidence",
    "mra.core.comparisons",
    "mra.core.tie",
}
AGENT_LIST = ["schema", "types", "prompt", "deterministic"]  # architecture 2.1, in its order


def agent_modules(*names: str) -> set[str]:
    return {f"mra.agent.{name}" for name in names}


# the allow-list of each file of the agent (architecture 2.1); a file with no entry is refused
AGENT_ALLOWED: dict[str, set[str]] = {
    "__init__.py": set(),
    "schema.py": CORE_BASE,
    "types.py": CORE_BASE | agent_modules("schema"),
    "prompt.py": CORE_BASE | agent_modules("schema", "types"),
    "deterministic.py": CORE_BASE | agent_modules("schema", "types", "prompt"),
    "client.py": agent_modules("schema", "types"),
    "tools.py": TOOL_CORE | agent_modules(*AGENT_LIST),
    "investigator.py": CORE_BASE
    | agent_modules("schema", "types", "prompt", "deterministic", "client", "tools"),
}
GUARD_ALLOWED: dict[str, set[str]] = {
    "__init__.py": set(),
    "checker.py": agent_modules("schema", "types")
    | {
        "mra.core.policy",
        "mra.core.policy_types",
        "mra.core.policy_table",
        "mra.core.sizing",
        "mra.core.records",
        "mra.core.params",
    },
}
FORBIDDEN_MODULES = [
    "mra.workflow",
    "mra.api",
    "mra.guard",
    "mra.batch",
    "mra.eval",
    "mra.core.classify",
    "mra.core.sizing",
    "mra.core.entitlement",
    "mra.core.clean",
    "mra.core.pipeline",
    "mra.core.policy",
    "mra.core.policy_draft",
    "mra.core.policy_journal",
    "mra.core.policy_types",
    "mra.core.loader",
]
NETWORK = [
    "anthropic",
    "httpx",
    "httpx2",
    "socket",
    "urllib.request",
    "http.client",
    "requests",
    "urllib3",
]


def files_of(directory: Path) -> list[Path]:
    files = sorted(directory.rglob("*.py"))
    assert files, f"{directory} has no module yet"
    return files


def agent_files() -> list[Path]:
    return files_of(AGENT)


def imports_of(path: Path) -> list[str]:
    """The modules a file imports, absolute; `from mra.core import x` counts as `mra.core.x`, and a
    relative import counts as a module of the agent package."""
    found: list[str] = []
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            found.extend(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            if node.level:
                found.append("mra.agent." + (node.module or ""))
            elif node.module in ("mra", "mra.core", "mra.agent", "mra.guard"):
                found.extend(f"{node.module}.{alias.name}" for alias in node.names)
            else:
                found.append(node.module or "")
    return found


def mra_imports_of(path: Path) -> list[str]:
    return [name for name in imports_of(path) if name == "mra" or name.startswith("mra.")]


def imports_with_scope(
    tree: ast.AST,
) -> Iterator[tuple[ast.Import | ast.ImportFrom, tuple[str, ...]]]:
    """Every import node with the names of the classes and functions that enclose it."""

    def walk(node: ast.AST, scope: tuple[str, ...]) -> Iterator[tuple[ast.AST, tuple[str, ...]]]:
        for child in ast.iter_child_nodes(node):
            yield child, scope
            inner = scope
            if isinstance(child, ast.ClassDef | ast.FunctionDef | ast.AsyncFunctionDef):
                inner = (*scope, child.name)
            yield from walk(child, inner)

    for node, scope in walk(tree, ()):
        if isinstance(node, ast.Import | ast.ImportFrom):
            yield node, scope


def client_imports(source: str, filename: str) -> list[str]:
    """The model or network clients the source imports, in any scope, except the one exemption:
    `import anthropic` inside `AnthropicClient.__init__` of `client.py`."""
    found: list[str] = []
    for node, scope in imports_with_scope(ast.parse(source)):
        if isinstance(node, ast.Import):
            names = [alias.name for alias in node.names]
        else:
            module = node.module or ""
            names = [module, *(f"{module}.{alias.name}" for alias in node.names)]
        exempt = (
            filename == "client.py"
            and isinstance(node, ast.Import)
            and names == ["anthropic"]
            and scope == ("AnthropicClient", "__init__")
        )
        for name in names:
            if any(name == c or name.startswith(c + ".") for c in NETWORK) and not exempt:
                found.append(name)
    return found


def test_ac55_the_agent_package_has_the_three_modules() -> None:
    names = {p.name for p in agent_files()}
    assert {"__init__.py", "schema.py", "deterministic.py"} <= names


def test_ac55_every_file_of_the_agent_has_a_list_and_no_list_is_for_a_missing_file() -> None:
    assert {p.name for p in agent_files()} == set(AGENT_ALLOWED)


@pytest.mark.parametrize("name", sorted(AGENT_ALLOWED))
def test_ac55_each_file_of_the_agent_imports_from_mra_only_what_its_list_allows(name: str) -> None:
    for imported in mra_imports_of(AGENT / name):
        assert imported in AGENT_ALLOWED[name] or imported == "mra.agent", (name, imported)


@pytest.mark.parametrize("forbidden", FORBIDDEN_MODULES)
def test_ac55_no_file_of_the_agent_imports_the_modules_that_hold_the_verdict(
    forbidden: str,
) -> None:
    for path in agent_files():
        for name in imports_of(path):
            assert name != forbidden and not name.startswith(forbidden + "."), (path.name, name)


def test_ac55_no_file_of_the_agent_imports_a_client_but_the_lazy_one_of_the_model_client() -> None:
    for path in agent_files():
        found = client_imports(path.read_text(encoding="utf-8"), path.name)
        assert found == [], (path.name, found)


EXEMPT = "class AnthropicClient:\n    def __init__(self):\n        import anthropic\n"


@pytest.mark.parametrize(
    ("source", "filename", "expected"),
    [
        (EXEMPT, "client.py", []),
        (EXEMPT, "tools.py", ["anthropic"]),
        ("import anthropic\n" + EXEMPT, "client.py", ["anthropic"]),
        (
            "class AnthropicClient:\n    def create(self):\n        import anthropic\n",
            "client.py",
            ["anthropic"],
        ),
        (
            "class Other:\n    def __init__(self):\n        import anthropic\n",
            "client.py",
            ["anthropic"],
        ),
        (
            "class AnthropicClient:\n    def __init__(self):\n        from anthropic import A\n",
            "client.py",
            ["anthropic", "anthropic.A"],
        ),
        (
            "class AnthropicClient:\n    def __init__(self):\n        import httpx\n",
            "client.py",
            ["httpx"],
        ),
        (
            "def make():\n    import anthropic\n",
            "client.py",
            ["anthropic"],
        ),
        ("from urllib import request\n", "tools.py", ["urllib.request"]),
    ],
)
def test_ac55_the_one_exemption_is_exactly_import_anthropic_in_the_clients_constructor(
    source: str, filename: str, expected: list[str]
) -> None:
    assert client_imports(source, filename) == expected


@pytest.mark.parametrize(
    "target",
    ["mra.agent"]
    + [f"mra.agent.{p.stem}" for p in sorted(AGENT.glob("*.py")) if p.stem != "__init__"],
)
def test_ac55_importing_an_agent_module_loads_none_of_the_forbidden_modules(target: str) -> None:
    code = f"import json, sys\nimport {target}\nprint(json.dumps(sorted(sys.modules)))\n"
    done = subprocess.run(
        [sys.executable, "-c", code],
        cwd=BACKEND,
        capture_output=True,
        text=True,
        check=True,
        timeout=60,
    )
    loaded = set(json.loads(done.stdout))
    for forbidden in FORBIDDEN_MODULES:
        assert forbidden not in loaded, f"importing {target} loaded {forbidden}"
        assert not any(name.startswith(forbidden + ".") for name in loaded), forbidden
    assert "anthropic" not in loaded
    assert not {"httpx", "httpx2"} & loaded
    assert target in loaded


def test_ac55_the_stand_in_computes_nothing() -> None:
    """No subtraction, product or division, no rounding and no date arithmetic in the stand-in
    (it never works the action out again). Adding strings is not arithmetic."""
    tree = ast.parse((AGENT / "deterministic.py").read_text(encoding="utf-8"))
    banned_ops = (ast.Sub, ast.Mult, ast.Div, ast.FloorDiv)
    for node in ast.walk(tree):
        if isinstance(node, ast.BinOp):
            assert not isinstance(node.op, banned_ops), f"line {node.lineno}"
        if isinstance(node, ast.Name):
            assert node.id not in ("round", "timedelta"), f"line {node.lineno}"
        if isinstance(node, ast.Attribute):
            assert node.attr not in ("timedelta", "add_business_days"), f"line {node.lineno}"


# --- the guard, the batch package and the core ---------------------------------------


def test_ac55_every_file_of_the_guard_has_a_list_and_no_list_is_for_a_missing_file() -> None:
    assert {p.name for p in files_of(GUARD)} == set(GUARD_ALLOWED)


@pytest.mark.parametrize("name", sorted(GUARD_ALLOWED))
def test_ac55_each_file_of_the_guard_imports_from_mra_only_what_its_list_allows(name: str) -> None:
    for imported in mra_imports_of(GUARD / name):
        assert imported in GUARD_ALLOWED[name], (name, imported)


def test_ac55_the_guard_reads_only_the_schema_and_the_types_of_the_agent() -> None:
    seen = {
        imported
        for path in files_of(GUARD)
        for imported in mra_imports_of(path)
        if imported.startswith("mra.agent")
    }
    assert seen <= {"mra.agent.schema", "mra.agent.types"}


def test_ac55_no_module_of_mra_imports_the_batch_package() -> None:
    for path in files_of(SOURCE):
        relative = path.relative_to(SOURCE)
        module = ".".join(("mra", *relative.with_suffix("").parts))
        if "batch" in relative.parts or module == "mra.cli":
            continue
        for imported in mra_imports_of(path):
            assert imported != "mra.batch" and not imported.startswith("mra.batch."), (
                path.relative_to(SOURCE),
                imported,
            )


def test_ac55_the_core_imports_no_other_package_of_mra() -> None:
    for path in files_of(CORE):
        for imported in mra_imports_of(path):
            assert imported == "mra.core" or imported.startswith("mra.core."), (
                path.name,
                imported,
            )
