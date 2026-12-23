"""What the API assembles from the run and the store holds no rule, and `decisions_of` gives the
policy's decision for every order of a run."""

import ast
from pathlib import Path

import pytest

from mra.core.params import DEFAULT_PARAMS as P
from mra.core.pipeline import run_merchant
from mra.core.policy import decide
from mra.core.records import MerchantId
from mra.proposals import decisions_of
from tests.core.causes_support import mini_dataset

API = Path(__file__).resolve().parents[2] / "src" / "mra" / "api"

# Words of the rules the core owns: a state, a difference type, a tie, a proposal state, a cause.
RULE_WORDS = {
    "WATCHING", "AWAITING_DETERMINATION", "OPEN", "PROPOSED", "CLOSED", "NEEDS_DETERMINATION",
    "AWAITING_SECOND", "APPROVED", "REJECTED", "SUPERSEDED", "DEFERRED", "EXPORTED", "DELAY",
    "LOSS", "EXCESS", "BOOKKEEPING", "NONE", "NOT_ASSESSED", "STRUCTURAL", "CONFLICTING",
    "DUPLICATE_CAPTURE", "CANCEL_NOT_REFUNDED", "CHARGEBACK", "COD_NOT_REMITTED", "IN_TRANSIT",
    "ORDER_MAPPING_ERROR", "CAUSE_PENDING",
}  # fmt: skip
RULE_ENUMS = {"FindingState", "ProposalState", "DifferenceType", "TieStrength"}


def comparisons(path: Path) -> list[str]:
    found: list[str] = []
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if not isinstance(node, ast.Compare):
            continue
        for side in (node.left, *node.comparators):
            if isinstance(side, ast.Constant) and side.value in RULE_WORDS:
                found.append(f"{path.name}:{node.lineno} compares {side.value}")
            if (
                isinstance(side, ast.Attribute)
                and isinstance(side.value, ast.Name)
                and side.value.id in RULE_ENUMS
            ):
                found.append(f"{path.name}:{node.lineno} compares {side.value.id}.{side.attr}")
    return found


def test_the_assembly_compares_no_state_cause_difference_or_tie() -> None:
    assert comparisons(API / "assembly.py") == []


def test_the_assembly_names_no_state_difference_or_tie_member() -> None:
    tree = ast.parse((API / "assembly.py").read_text(encoding="utf-8"))
    named = [
        f"{n.value.id}.{n.attr}"
        for n in ast.walk(tree)
        if isinstance(n, ast.Attribute)
        and isinstance(n.value, ast.Name)
        and n.value.id in {"FindingState", "TieStrength", "DifferenceType", "ProposalState"}
    ]
    assert named == []


@pytest.mark.parametrize("merchant_id", ["MCH-A", "MCH-B", "MCH-C"])
def test_decisions_of_decides_every_order_of_the_run_with_no_answer(merchant_id: str) -> None:
    run = run_merchant(mini_dataset().scope(MerchantId(merchant_id)), P)
    decisions = decisions_of(run, P)
    assert set(decisions) == set(run.assessments)
    assert all(decisions[o] == decide(run, o, P) for o in run.assessments)
