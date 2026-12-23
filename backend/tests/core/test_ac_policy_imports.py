"""Where the action policy may reach (architecture 2.1, criterion on modules and boundaries): the
policy imports nothing outside the core, its table only the standard library, nothing in the core
imports the agent package, and the value sets equal the workflow's and the API's."""

import ast
import sys
from dataclasses import fields
from enum import Enum
from pathlib import Path

from mra.api import schemas as api
from mra.core import policy, policy_table
from mra.core.params import DEFAULT_PARAMS
from mra.core.policy import DraftFacts
from mra.core.records import OrderId
from mra.workflow import types as workflow
from tests.core.causes_support import scope_of
from tests.core.policy_support import mini_merchant_run

SRC = Path(__file__).resolve().parents[2] / "src" / "mra"
CORE = SRC / "core"

SIX_FIELDS = ["cause_code", "amounts", "dates", "references", "components", "recipient"]


def imported_modules(path: Path) -> list[str]:
    """Every module a file imports, as an absolute dotted name; a relative import counts as the
    file's own package."""
    tree = ast.parse(path.read_text(encoding="utf-8"))
    found: list[str] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            found.extend(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            if node.level:
                found.append("mra.core." + (node.module or ""))
            else:
                found.append(node.module or "")
    return found


def values(enum_type: type[Enum]) -> set[str]:
    return {str(member.value) for member in enum_type}


# --- the boundaries ------------------------------------------------------------------------------


def test_ac1_the_policy_module_imports_nothing_outside_the_core() -> None:
    for name in imported_modules(CORE / "policy.py"):
        top = name.split(".")[0]
        if top == "mra":
            assert name == "mra.core" or name.startswith("mra.core."), name
        else:
            assert top in sys.stdlib_module_names or top == "__future__", name


def test_ac1_the_policy_table_imports_the_standard_library_only() -> None:
    for name in imported_modules(CORE / "policy_table.py"):
        top = name.split(".")[0]
        assert top in sys.stdlib_module_names or top == "__future__", name


def test_ac1_nothing_in_the_core_imports_the_agent_package() -> None:
    for path in sorted(CORE.rglob("*.py")):
        for name in imported_modules(path):
            assert name != "mra.agent" and not name.startswith("mra.agent."), (path.name, name)


def test_ac1_the_policy_reexports_the_names_of_its_table() -> None:
    for name in (
        "Action",
        "Recipient",
        "ApprovalRule",
        "ReferenceDateKind",
        "Determination",
        "PolicyError",
        "POLICY_TABLE",
        "policy_row",
    ):
        assert getattr(policy, name) is getattr(policy_table, name), name


# --- the value sets ------------------------------------------------------------------------------

ACTIONS = {
    "WAIT",
    "BOOK_CORRECTION",
    "LINK_CORRECTION",
    "APPLY_BANK_CREDIT",
    "CLAIM",
    "PROVIDE_DOCUMENTS",
    "DISPUTE_CHARGEBACK",
    "REFUND_CUSTOMER",
    "COLLECT_FROM_CUSTOMER",
    "INTERNAL_REVIEW",
}
RECIPIENTS = {"PROVIDER", "CARRIER", "MARKETPLACE", "CUSTOMER", "BANK", "INTERNAL"}
RULES = {"AMOUNT_ABOVE_THRESHOLD", "CHANGES_BOOKS", "SINGLE_APPROVAL"}
DATE_KINDS = {
    "LEGAL_COMPLAINT_UNTIL",
    "LEGAL_RESOLUTION_DUE",
    "LEGAL_COMPENSATION_DUE",
    "DOCUMENTS_DUE",
    "OUR_TARGET",
}


def test_ac1_action_equals_the_workflows_component_kind_and_the_apis_action_component() -> None:
    assert values(policy_table.Action) == ACTIONS
    assert values(policy_table.Action) == values(workflow.ComponentKind)
    assert values(policy_table.Action) == values(api.ActionComponent)


def test_ac1_recipient_equals_the_workflows_and_the_apis() -> None:
    assert values(policy_table.Recipient) == RECIPIENTS
    assert values(policy_table.Recipient) == values(workflow.RecipientKind)
    assert values(policy_table.Recipient) == values(api.RecipientKind)


def test_ac1_approval_rule_equals_the_workflows_and_the_apis() -> None:
    assert values(policy_table.ApprovalRule) == RULES
    assert values(policy_table.ApprovalRule) == values(workflow.ApprovalRule)
    assert values(policy_table.ApprovalRule) == values(api.ApprovalRule)


def test_ac1_reference_date_kind_equals_the_apis() -> None:
    assert values(policy_table.ReferenceDateKind) == DATE_KINDS
    assert values(policy_table.ReferenceDateKind) == values(api.ReferenceDateKind)


def test_ac1_determination_is_the_workflows_answers_without_accept_agent() -> None:
    assert values(policy_table.Determination) == {
        "ACCEPT_RULES",
        "ACCEPT_GATEWAY_LINK",
        "ACCEPT_OMS_LINK",
        "DEFER",
    }
    assert values(policy_table.Determination) <= values(workflow.DeterminationAnswer)
    assert "ACCEPT_AGENT" in values(workflow.DeterminationAnswer)  # left out on purpose (4.6)


def test_ac1_the_enums_are_string_enums() -> None:
    for enum_type in (
        policy_table.Action,
        policy_table.Recipient,
        policy_table.ApprovalRule,
        policy_table.ReferenceDateKind,
        policy_table.Determination,
    ):
        assert all(isinstance(member, str) for member in enum_type)


# --- the facts of the core ---------------------------------------------------------------------


def test_ac1_draft_facts_have_the_six_fields_in_order() -> None:
    assert [f.name for f in fields(DraftFacts)] == SIX_FIELDS


# --- the field the policy needs on a run ---------------------------------------------------------


def test_ac1_a_merchant_run_carries_the_evidence_of_every_order() -> None:
    from mra.core.pipeline import run_merchant

    scope = scope_of("ORD-0043")
    run = run_merchant(scope, DEFAULT_PARAMS)
    assert set(run.evidence) == set(run.assessments)
    assert all(ev.order_id == order_id for order_id, ev in run.evidence.items())


def test_ac1_the_evidence_of_a_run_is_the_fact_sheet_the_assessment_used() -> None:
    # ORD-0024 carries its day's drawer shortage; that is known only after the carrier of the
    # day is chosen, so the sheet is the one the run used and not the first-pass one
    run = mini_merchant_run("ORD-0024")
    day = run.evidence[OrderId("ORD-0024")].cash_day
    assert day is not None
    assert day.carries_day_shortage is True
