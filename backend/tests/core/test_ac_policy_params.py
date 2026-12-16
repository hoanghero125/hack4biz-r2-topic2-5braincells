"""Exactness of the policy (CLAUDE.md, money and dates): thresholds, day counts and rule choices
live in `core/params.py` with a kind and a source, and nowhere else. The checks on floats, division
and `round()` in the core, and on order and merchant identifiers in product code, are in
`test_ac_money.py` and `test_ac_repo.py` and cover any new file; they are not repeated here."""

import ast
from collections.abc import Iterator
from pathlib import Path

import pytest

from mra.core.params import DEFAULT_PARAMS, Kind

CORE = Path(__file__).resolve().parents[2] / "src" / "mra" / "core"
P = DEFAULT_PARAMS
CIRCULAR = "15/2024/TT-NHNN"

# parameter, value, kind
SCALARS = [
    ("second_approver_threshold_vnd", 1_000_000, Kind.BINDING),
    ("refund_target_days", 7, Kind.OURS),
    ("recheck_days_after_grace", 1, Kind.OURS),
    ("complaint_window_days", 60, Kind.BINDING),
    ("complaint_resolution_working_days", 30, Kind.BINDING),
    ("complaint_compensation_working_days", 5, Kind.BINDING),
]
GROUPS = [
    ("escrow_methods", {"ESCROW"}),
    ("carrier_methods", {"COD"}),
    ("payment_provider_methods", {"CARD", "EWALLET", "QR_GATEWAY", "VIETQR", "TRANSFER"}),
]


@pytest.mark.parametrize(("name", "value", "kind"), SCALARS)
def test_ac12_each_new_number_is_a_parameter_with_its_kind_and_a_source(
    name: str, value: int, kind: Kind
) -> None:
    param = getattr(P, name)
    assert param.value == value
    assert type(param.value) is int
    assert param.kind is kind
    assert isinstance(param.source, str) and param.source.strip()


@pytest.mark.parametrize(
    "name",
    [
        "complaint_window_days",
        "complaint_resolution_working_days",
        "complaint_compensation_working_days",
    ],
)
def test_ac12_each_legal_day_count_has_the_circular_as_its_source(name: str) -> None:
    assert CIRCULAR in getattr(P, name).source


def test_ac12_the_approval_threshold_names_the_case_as_its_source() -> None:
    assert "6.4" in P.second_approver_threshold_vnd.source


@pytest.mark.parametrize(("name", "methods"), GROUPS)
def test_ac12_each_paying_method_group_is_a_parameter(name: str, methods: set[str]) -> None:
    param = getattr(P, name)
    assert set(param.value) == methods
    assert param.kind is Kind.OURS
    assert param.source.strip()


def test_ac12_the_paying_method_groups_do_not_overlap() -> None:
    groups = [set(getattr(P, name).value) for name, _ in GROUPS]
    assert not (groups[0] & groups[1] or groups[0] & groups[2] or groups[1] & groups[2])


def test_ac12_the_ledger_accounts_are_a_parameter_with_a_source() -> None:
    param = P.ledger_accounts
    assert param.kind is Kind.OURS
    assert param.source.strip()
    # a tuple of (name, account code) pairs, with the ten accounts of the chart and the sub-ledger
    assert isinstance(param.value, tuple)
    assert dict(param.value) == {
        "cash": "111",
        "bank": "112",
        "receivable": "131",
        "other_receivable": "138",
        "output_vat": "3331",
        "unclassified_excess": "3387",
        "revenue": "511",
        "payment_fee": "642",
        "commission": "6422",
        "withholding": "811",
    }
    assert len(param.value) == 10


# --- no inline numbers or codes in the policy modules --------------------------------------------


def suspects(path: Path) -> Iterator[tuple[int, object]]:
    """Constants of a module that look like a day count, a threshold or an account code: an
    integer other than 0, 1 and 2 (an index, a sign, a pair), and a string made only of digits.
    A string with letters in it (a code, a sentence, a format) is not one, and docstrings are
    sentences."""
    tree = ast.parse(path.read_text(encoding="utf-8"))
    for node in ast.walk(tree):
        if not isinstance(node, ast.Constant):
            continue
        value = node.value
        if isinstance(value, bool):
            continue
        is_number = isinstance(value, int) and value not in (0, 1, 2)
        is_digits = isinstance(value, str) and value.isdigit()
        if is_number or is_digits:
            yield node.lineno, value


@pytest.mark.parametrize("module", ["policy.py", "policy_table.py"])
def test_ac12_the_policy_modules_hold_no_day_count_threshold_or_account_code(module: str) -> None:
    path = CORE / module
    assert path.is_file(), f"{module} is missing"
    assert list(suspects(path)) == []


def test_ac12_the_suspect_finder_finds_what_it_is_meant_to(tmp_path: Path) -> None:
    sample = tmp_path / "sample.py"
    sample.write_text(
        '"""A sentence with 30 in it."""\n'
        "A = 30\nB = '642'\nC = 'ESCROW'\nD = 2\nE = 1_000_000\nF = True\nG = x[0]\n",
        encoding="utf-8",
    )
    assert [value for _, value in suspects(sample)] == [30, "642", 1_000_000]
