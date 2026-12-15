"""The matrix catches a clean-shape rule that has been weakened: the rule is replaced in memory by
a looser one and the matrix cells that pin it must then be typed `NONE` wrongly."""

from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from mra.core import clean, entitlement
from mra.core.loader import load_dataset
from mra.core.params import DEFAULT_PARAMS
from mra.core.pipeline import run_all
from tests.core import test_ac_causes_matrix as matrix


def results_for(cells: list[matrix.Cell], root: Path) -> list[Any]:
    builder, ids = matrix.build(cells)
    builder.write(root)
    run = run_all(load_dataset(root), DEFAULT_PARAMS)
    found = {str(o): a for mr in run.merchant_runs.values() for o, a in mr.assessments.items()}
    return [(cells[i], matrix.gmv_of(i), found[order]) for i, order in ids.items()]


def lenient_refund(ev: Any) -> bool:
    """The weakened rule: a refund at least as large as what was taken counts as in full."""
    taken = entitlement.customer_money_taken_vnd(ev)
    return bool(taken > 0 and ev.confirmed_refund_vnd >= taken)


@pytest.fixture(scope="module")
def over_cells() -> list[matrix.Cell]:
    cells = [c for c in matrix.CELLS if c.refund == "completed_over"]
    assert cells
    return cells


def test_a_refund_larger_than_what_was_taken_is_never_a_clean_shape(
    over_cells: list[matrix.Cell], tmp_path: Path
) -> None:
    found = matrix.failures(results_for(over_cells, tmp_path), matrix.none_check)
    assert found == [], matrix.show(found)


def test_weakening_the_refund_in_full_rule_to_at_least_is_caught_by_the_matrix(
    over_cells: list[matrix.Cell], tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    patch: Callable[[Any], bool] = lenient_refund
    monkeypatch.setattr(entitlement, "refunded_in_full", patch)
    monkeypatch.setattr(clean, "refunded_in_full", patch)
    found = matrix.failures(results_for(over_cells, tmp_path), matrix.none_check)
    assert found, "no cell caught the weakened rule"
