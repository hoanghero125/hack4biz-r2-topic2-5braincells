"""AC-52, AC-135, AC-161, AC-173, AC-182 (the two route modules) and AC-192, AC-119: conventions of
the source that approvals, determinations and the creation command rest on. Each reads the source
files and fails if the rule is broken.
"""

import ast
import inspect
import re
from pathlib import Path

import pytest

SRC = Path(__file__).resolve().parents[2] / "src" / "mra"

STATE_WORDS = {
    # finding states, proposal states, difference types, tie strengths
    "WATCHING", "AWAITING_DETERMINATION", "OPEN", "PROPOSED", "CLOSED", "NEEDS_DETERMINATION",
    "AWAITING_SECOND", "APPROVED", "REJECTED", "SUPERSEDED", "DEFERRED", "EXPORTED",
    "DELAY", "LOSS", "EXCESS", "BOOKKEEPING", "NONE", "NOT_ASSESSED", "STRUCTURAL", "CONFLICTING",
}  # fmt: skip
CAUSE_WORDS = {
    "DUPLICATE_CAPTURE", "CANCEL_NOT_REFUNDED", "CHARGEBACK", "COD_NOT_REMITTED", "IN_TRANSIT",
    "ORDER_MAPPING_ERROR", "CAUSE_PENDING", "STALE_FEE_SCHEDULE", "FEE_OVERCHARGE",
}  # fmt: skip


def tree_of(path: Path) -> ast.Module:
    assert path.is_file(), f"{path} does not exist"
    return ast.parse(path.read_text(encoding="utf-8"))


def imported_modules(tree: ast.Module) -> set[str]:
    found: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            found |= {a.name for a in node.names}
        elif isinstance(node, ast.ImportFrom) and node.module is not None and node.level == 0:
            found.add(node.module)
    return found


def imported_names(tree: ast.Module) -> set[str]:
    return {
        a.name for node in ast.walk(tree) if isinstance(node, ast.ImportFrom) for a in node.names
    }


# --- AC-161: where mra.proposals sits ---------------------------------------------


def test_ac161_proposals_imports_of_mra_only_the_core_and_the_workflow() -> None:
    tree = tree_of(SRC / "proposals.py")
    mine = {m for m in imported_modules(tree) if m == "mra" or m.startswith("mra.")}
    assert mine, "mra.proposals imports nothing of mra"
    for module in mine:
        assert module.split(".")[:2] in (["mra", "core"], ["mra", "workflow"]), module


def test_ac161_proposals_never_names_the_data_set_or_its_loader() -> None:
    tree = tree_of(SRC / "proposals.py")
    names = {n.id for n in ast.walk(tree) if isinstance(n, ast.Name)}
    names |= {n.attr for n in ast.walk(tree) if isinstance(n, ast.Attribute)}
    names |= imported_names(tree)
    assert not names & {"Dataset", "load_dataset"}
    assert not any(m.endswith("loader") for m in imported_modules(tree))


def test_ac161_the_core_and_the_workflow_do_not_import_proposals() -> None:
    for folder in ("core", "workflow"):
        for path in sorted((SRC / folder).glob("*.py")):
            modules = imported_modules(tree_of(path))
            assert "mra.proposals" not in modules, path.name
            assert not any(m.startswith("mra.proposals.") for m in modules), path.name


def test_ac161_no_function_of_proposals_takes_a_merchant_id_or_the_data_set() -> None:
    tree = tree_of(SRC / "proposals.py")
    functions = [n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef | ast.AsyncFunctionDef)]
    assert {f.name for f in functions} >= {"plan_for", "new_proposal", "create_proposals"}
    for function in functions:
        arguments = function.args
        every = [*arguments.posonlyargs, *arguments.args, *arguments.kwonlyargs]
        assert not any(a.arg in ("merchant_id", "merchant", "dataset", "data") for a in every), (
            function.name
        )


def test_ac161_the_merchant_id_given_to_the_store_is_the_runs_own() -> None:
    source = (SRC / "proposals.py").read_text(encoding="utf-8")
    assert "run.merchant_id" in source


def test_ac161_the_loop_over_merchant_ids_is_in_the_command_line_module() -> None:
    source = (SRC / "cli.py").read_text(encoding="utf-8")
    assert "create_proposals" in source and ".scope(" in source


def test_ac161_the_functions_other_modules_use_have_the_documented_parameters() -> None:
    import mra.proposals as proposals

    assert list(inspect.signature(proposals.create_proposals).parameters) == [
        "store",
        "run",
        "decisions",
        "run_id",
        "p",
        "system",
    ]
    assert list(inspect.signature(proposals.plan_for).parameters) == ["run", "key", "answer", "p"]
    assert list(inspect.signature(proposals.new_proposal).parameters) == ["plan", "run", "run_id"]
    assert list(inspect.signature(proposals.current_snapshot_hash).parameters) == [
        "proposal",
        "run",
        "run_id",
        "answer",
        "p",
    ]
    assert list(inspect.signature(proposals.finding_snapshot).parameters) == [
        "plan",
        "run",
        "run_id",
    ]
    assert list(inspect.signature(proposals.decisions_of).parameters) == ["run", "p"]


def test_ac161_the_system_actor_is_the_one_of_the_design() -> None:
    from mra.proposals import NO_CURRENT_PLAN, SYSTEM_ACTOR

    from mra.workflow import ActorKind

    assert SYSTEM_ACTOR.kind is ActorKind.SYSTEM
    assert (SYSTEM_ACTOR.actor_id, SYSTEM_ACTOR.display_name) == ("system", "System")
    assert SYSTEM_ACTOR.role is None and SYSTEM_ACTOR.merchant_id is None
    assert NO_CURRENT_PLAN == "no-current-plan"


# --- AC-173: only the workflow calls the old function -----------------------------


def test_ac173_nothing_outside_the_workflow_calls_record_determination() -> None:
    offenders: list[str] = []
    for path in sorted(SRC.rglob("*.py")):
        if "workflow" in path.relative_to(SRC).parts[:1]:
            continue
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(node, ast.Call):
                name = (
                    node.func.attr
                    if isinstance(node.func, ast.Attribute)
                    else getattr(node.func, "id", "")
                )
                if name == "record_determination":
                    offenders.append(f"{path.relative_to(SRC)}:{node.lineno}")
    assert not offenders, offenders


# --- AC-192 and AC-182: the two route modules hold no rule ------------------------


@pytest.mark.parametrize("name", ["routes_findings.py", "routes_proposals.py"])
def test_ac182_a_route_module_compares_no_state_cause_or_level(name: str) -> None:
    tree = tree_of(SRC / "api" / name)
    offenders: list[str] = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.Compare):
            continue
        for side in (node.left, *node.comparators):
            if (
                isinstance(side, ast.Constant)
                and isinstance(side.value, str)
                and side.value in STATE_WORDS | CAUSE_WORDS
            ):
                offenders.append(f"{name}:{node.lineno} compares {side.value}")
            if (
                isinstance(side, ast.Attribute)
                and isinstance(side.value, ast.Name)
                and side.value.id
                in {"FindingState", "ProposalState", "DifferenceType", "TieStrength", "Priority"}
            ):
                offenders.append(f"{name}:{node.lineno} compares {side.value.id}.{side.attr}")
    assert not offenders, offenders


@pytest.mark.parametrize("name", ["routes_findings.py", "routes_proposals.py"])
def test_ac182_a_route_module_names_no_state_tie_or_difference_member(name: str) -> None:
    tree = tree_of(SRC / "api" / name)
    members = [
        f"{n.value.id}.{n.attr}"
        for n in ast.walk(tree)
        if isinstance(n, ast.Attribute)
        and isinstance(n.value, ast.Name)
        and n.value.id in {"FindingState", "TieStrength", "DifferenceType"}
    ]
    assert not members, members


def test_ac192_the_determination_route_asks_the_core_which_entry_takes_an_answer() -> None:
    source = (SRC / "api" / "routes_findings.py").read_text(encoding="utf-8")
    assert "accepts_determination" in source


def test_ac52_no_api_or_workflow_module_compares_an_amount_with_the_approval_threshold() -> None:
    offenders: list[str] = []
    for folder in ("api", "workflow"):
        for path in sorted((SRC / folder).glob("*.py")):
            if path.name == "sample_data.py":  # the invented content of the sample mode
                continue
            if re.search(r"\b1_?000_?000\b", path.read_text(encoding="utf-8")):
                offenders.append(f"{folder}/{path.name}")
    assert not offenders, offenders


# --- AC-119 and AC-135: what the product does not hold ----------------------------


def test_ac119_no_order_or_merchant_id_of_the_data_is_written_in_product_code() -> None:
    pattern = re.compile(r"\bORD-\d{4,5}\b|\bMCH-\d{3}\b|\bMCH-[ABC]\b")
    offenders = [
        str(p.relative_to(SRC))
        for p in sorted(SRC.rglob("*.py"))
        if pattern.search(p.read_text(encoding="utf-8"))
    ]
    assert not offenders, offenders


def test_ac135_this_item_adds_no_agent_guard_or_recommendation_package() -> None:
    for name in ("agent", "guard", "recommend"):
        assert not (SRC / name).exists(), name
