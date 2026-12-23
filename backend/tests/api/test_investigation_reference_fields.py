"""A cited reference says by two fields what the page needs to know about it, so that no reader of
the API looks at the shape of an identifier: `isDerived` (the system worked it out, it is not a
loaded record) and `subjectIds` (the loaded records a derived fact was worked out from)."""

from types import SimpleNamespace
from typing import Any, cast

from mra.api.investigations import references_of as references_in
from mra.workflow import InvestigationView

ORDER = "ORD-TEST-1"
PAYMENT = "PAY-TEST-1"


def fact(reference: str, record_id: str, table: str, sources: list[str]) -> dict[str, object]:
    return {
        "reference": reference,
        "record_id": record_id,
        "table": table,
        "sources": sources,
        "field": "amount_vnd",
        "value": 5,
        "value_type": "vnd",
        "names_record": False,
        "labels": [],
    }


def references_of(*facts: dict[str, object]) -> dict[str, Any]:
    view = SimpleNamespace(
        investigation=SimpleNamespace(facts=facts),
        finding_facts={"exposure_vnd": 7},
    )
    found = references_in(cast(InvestigationView, view))
    return {each.reference: each for each in found}


def test_a_loaded_record_is_not_derived_and_names_no_subject() -> None:
    found = references_of(fact(f"{ORDER}.amount_vnd", ORDER, "orders", [ORDER]))
    assert found[f"{ORDER}.amount_vnd"].is_derived is False
    assert found[f"{ORDER}.amount_vnd"].subject_ids == []


def test_a_computed_block_is_derived_and_names_the_records_it_was_worked_out_from() -> None:
    block = f"link_conflict.{ORDER}.{PAYMENT}"
    found = references_of(
        fact(f"{block}.amount_vnd", block, "link_conflicts", [ORDER, PAYMENT]),
        fact(f"calc.{ORDER}.amount_vnd", f"calc.{ORDER}", "computed_entitlement", [ORDER]),
    )
    assert found[f"{block}.amount_vnd"].is_derived is True
    assert found[f"{block}.amount_vnd"].subject_ids == [ORDER, PAYMENT]
    assert found[f"calc.{ORDER}.amount_vnd"].subject_ids == [ORDER]


def test_a_receivable_is_a_loaded_record_not_derived_and_names_its_order() -> None:
    found = references_of(
        fact(f"receivable.{ORDER}.amount_vnd", f"receivable.{ORDER}", "receivables", [ORDER])
    )
    assert found[f"receivable.{ORDER}.amount_vnd"].is_derived is False
    assert found[f"receivable.{ORDER}.amount_vnd"].subject_ids == [ORDER]


def test_the_price_block_names_its_order_and_contract_and_the_cash_day_its_day_and_orders() -> None:
    found = references_of(
        fact("price.O.C.fee_vnd", "price.O.C", "computed_price", ["O", "C"]),
        fact(
            "cash_day_orders.D.total_vnd",
            "cash_day_orders.D",
            "computed_cash_day",
            ["D", "O1", "O2"],
        ),
    )
    assert found["price.O.C.fee_vnd"].subject_ids == ["O", "C"]
    assert found["cash_day_orders.D.total_vnd"].subject_ids == ["D", "O1", "O2"]


def test_a_reference_is_named_by_its_field_for_derived_facts_and_receivables_only() -> None:
    found = references_of(
        fact(f"{ORDER}.amount_vnd", ORDER, "orders", [ORDER]),
        fact(f"calc.{ORDER}.amount_vnd", f"calc.{ORDER}", "computed_entitlement", [ORDER]),
        fact(f"receivable.{ORDER}.amount_vnd", f"receivable.{ORDER}", "receivables", [ORDER]),
    )
    assert found[f"{ORDER}.amount_vnd"].is_named_by_field is False
    assert found[f"calc.{ORDER}.amount_vnd"].is_named_by_field is True
    assert found[f"receivable.{ORDER}.amount_vnd"].is_named_by_field is True
    assert found["finding.exposure_vnd"].is_named_by_field is True


def test_a_figure_of_the_finding_is_derived_and_names_no_subject() -> None:
    found = references_of()
    assert found["finding.exposure_vnd"].is_derived is True
    assert found["finding.exposure_vnd"].subject_ids == []
