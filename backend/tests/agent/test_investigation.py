"""The investigation value (design 4.5, agent-contracts 4): every field the design asks for, no
default, the states the design forbids refused when the value is built, and the rules-only label
derived from the source and never stored (agent-contracts 7)."""

from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Mapping
from dataclasses import MISSING, fields, replace
from typing import Any

import pytest

from mra.agent.client import ModelResponse
from mra.agent.schema import CauseCode, InvestigationResult, JsonValue, validate_result
from mra.agent.types import (
    RULES_ONLY_LABEL,
    ZERO_USAGE,
    FactRegistry,
    FailureClass,
    Investigation,
    InvestigationSource,
    InvestigationStatus,
    Step,
    StepKind,
    Tier,
    Usage,
)
from mra.core.records import MerchantId, OrderId
from tests.agent.tool_support import mini_scopes

ORDER = OrderId("ORD-SYN-001")
MERCHANT = MerchantId("MCH-SYN-01")
CODES = [code.value for code in CauseCode]

FIELD_ORDER = [
    "investigation_id",
    "order_id",
    "merchant_id",
    "source",
    "status",
    "result",
    "failure_class",
    "tier",
    "model_asked",
    "model_served",
    "effort",
    "prompt_version",
    "input_hash",
    "usage",
    "trace",
    "registry",
]


def result_for(order_id: str) -> InvestigationResult:
    return validate_result(
        {
            "order_id": order_id,
            "primary_cause": "COD_NOT_REMITTED",
            "additional_causes": [],
            "confidence": "HIGH",
            "hypotheses": [
                {
                    "cause": "COD_NOT_REMITTED",
                    "status": "SUPPORTED",
                    "statement": {
                        "vi": "Đơn đã giao nhưng chưa đối soát.",
                        "en": "The order was delivered and the carrier has not remitted.",
                    },
                    "evidence_for": [f"{order_id}.order_id", f"{order_id}.customer_payable_vnd"],
                    "evidence_against": [],
                }
            ],
            "conclusion_under_all_hypotheses": None,
            "human_determination": {"required": False, "question": None},
            "explanation": {
                "vi": f"Đơn {{{{{order_id}.order_id}}}} chưa được đối soát.",
                "en": f"Order {{{{{order_id}.order_id}}}} has not been remitted.",
            },
            "proposed_action": {
                "components": ["CLAIM"],
                "recipient": "CARRIER",
                "owner_team": "carrier_ops",
                "plain_summary": {"vi": "Gửi yêu cầu.", "en": "Send a claim."},
                "draft": {
                    "vi": f"Đề nghị đối soát {{{{{order_id}.order_id}}}}.",
                    "en": f"Please remit {{{{{order_id}.order_id}}}}.",
                },
            },
        },
        CODES,
    )


def a_step() -> Step:
    return Step(
        sequence=1,
        kind=StepKind.TOOL_CALL,
        model_served=None,
        message_id=None,
        stop_reason=None,
        usage=ZERO_USAGE,
        tool_name="get_order_dossier",
        tool_input="{}",
        tool_output="{}",
        is_error=False,
        error=None,
    )


def live(**changes: Any) -> Investigation:
    """A valid live investigation that completed, with the given fields changed."""
    values: dict[str, Any] = {
        "investigation_id": "inv-0123456789abcdef",
        "order_id": ORDER,
        "merchant_id": MERCHANT,
        "source": InvestigationSource.LIVE,
        "status": InvestigationStatus.COMPLETED,
        "result": result_for(ORDER),
        "failure_class": None,
        "tier": Tier.ROUTINE,
        "model_asked": "claude-haiku-5-5",
        "model_served": "claude-haiku-5-5",
        "effort": "medium",
        "prompt_version": "0123456789ab",
        "input_hash": "0" * 64,
        "usage": Usage(120, 40, 0, 0),
        "trace": (),
        "registry": FactRegistry(),
    }
    values.update(changes)
    return Investigation(**values)


def failed(**changes: Any) -> Investigation:
    """A valid live investigation that failed."""
    values: dict[str, Any] = {
        "status": InvestigationStatus.FAILED,
        "result": None,
        "failure_class": FailureClass.TIMEOUT,
    }
    values.update(changes)
    return live(**values)


def rules_only(**changes: Any) -> Investigation:
    """A valid investigation of the rules-only source."""
    values: dict[str, Any] = {
        "source": InvestigationSource.DETERMINISTIC,
        "tier": None,
        "model_asked": None,
        "model_served": None,
        "effort": None,
        "prompt_version": None,
        "usage": ZERO_USAGE,
        "trace": (),
    }
    values.update(changes)
    return live(**values)


# --- the values the investigation is made of (agent-contracts 4) ---------------------------------


def test_the_tiers_the_sources_the_statuses_and_the_step_kinds_have_the_values_of_the_design() -> (
    None
):
    assert [t.value for t in Tier] == ["routine", "upper"]
    assert [s.value for s in InvestigationSource] == ["LIVE", "DETERMINISTIC"]
    assert [s.value for s in InvestigationStatus] == ["COMPLETED", "FAILED"]
    assert [k.value for k in StepKind] == ["MODEL_TURN", "TOOL_CALL"]


def test_the_failure_classes_are_the_ten_of_the_design() -> None:
    assert {c.value for c in FailureClass} == {
        "OUT_OF_SCOPE",
        "TIMEOUT",
        "API_ERROR",
        "BUDGET",
        "REFUSAL",
        "TRUNCATED",
        "BAD_SCHEMA",
        "WRONG_ORDER",
        "NO_TOOL_CALL",
        "TOOL_ERROR",
    }
    assert all(c.value == c.name for c in FailureClass)


def test_usage_adds_each_of_its_four_counts_and_zero_usage_is_zero() -> None:
    total = Usage(1, 2, 3, 4).plus(Usage(10, 20, 30, 40))
    assert total == Usage(11, 22, 33, 44)
    assert Usage(0, 0, 0, 0) == ZERO_USAGE
    assert ZERO_USAGE.plus(Usage(5, 6, 7, 8)) == Usage(5, 6, 7, 8)
    assert [f.name for f in fields(Usage)] == [
        "input_tokens",
        "output_tokens",
        "cache_creation_input_tokens",
        "cache_read_input_tokens",
    ]


def test_a_step_has_the_eleven_fields_of_the_trace_row_and_none_has_a_default() -> None:
    assert [f.name for f in fields(Step)] == [
        "sequence",
        "kind",
        "model_served",
        "message_id",
        "stop_reason",
        "usage",
        "tool_name",
        "tool_input",
        "tool_output",
        "is_error",
        "error",
    ]
    assert all(f.default is MISSING and f.default_factory is MISSING for f in fields(Step))


# --- AC-37: the fields, and the id ----------------------------------------------------------


def test_ac37_the_investigation_has_the_fields_of_the_design_in_order() -> None:
    assert [f.name for f in fields(Investigation)] == FIELD_ORDER


def test_ac37_no_field_of_the_investigation_has_a_default() -> None:
    with_default = [
        f.name
        for f in fields(Investigation)
        if f.default is not MISSING or f.default_factory is not MISSING
    ]
    assert with_default == []


@pytest.mark.parametrize("name", ["tier", "effort", "input_hash", "usage", "trace"])
def test_ac37_a_value_built_without_one_of_the_new_fields_is_refused(name: str) -> None:
    values: dict[str, Any] = {f.name: getattr(live(), f.name) for f in fields(Investigation)}
    del values[name]
    with pytest.raises(TypeError):
        Investigation(**values)


def out_of_scope(order_id: str, tier: str) -> Investigation:
    """What the loop returns for an order that is not the merchant's, as a value."""

    from mra.agent.investigator import investigate

    class NoRequests:
        def create(self, request: Mapping[str, JsonValue], *, timeout: float) -> ModelResponse:
            raise AssertionError("an order outside the scope must not reach the model")

    scope = next(iter(mini_scopes().values()))
    assert OrderId(order_id) not in scope.orders
    return investigate(scope, OrderId(order_id), Tier(tier), client=NoRequests())


def test_ac37_an_order_outside_the_scope_gives_an_id_of_the_formula_and_every_new_field() -> None:
    inv = out_of_scope("ORD-NOT-HERS-1", "routine")
    assert re.fullmatch(r"inv-[0-9a-f]{16}", inv.investigation_id)
    assert inv.status is InvestigationStatus.FAILED
    assert inv.failure_class is FailureClass.OUT_OF_SCOPE
    assert inv.tier is Tier.ROUTINE
    assert inv.model_asked == "claude-haiku-5-5"
    assert inv.effort == "medium"
    assert inv.trace == ()
    assert inv.usage == ZERO_USAGE
    assert re.fullmatch(r"[0-9a-f]{12}", inv.prompt_version or "")
    assert re.fullmatch(r"[0-9a-f]{64}", inv.input_hash)


def test_ac37_equal_inputs_give_an_equal_investigation_id() -> None:
    first = out_of_scope("ORD-NOT-HERS-1", "routine")
    second = out_of_scope("ORD-NOT-HERS-1", "routine")
    assert first.investigation_id == second.investigation_id
    assert first.input_hash == second.input_hash


def test_ac37_the_routine_and_the_upper_run_of_one_case_have_different_ids() -> None:
    routine = out_of_scope("ORD-NOT-HERS-1", "routine")
    upper = out_of_scope("ORD-NOT-HERS-1", "upper")
    assert routine.input_hash == upper.input_hash
    assert routine.investigation_id != upper.investigation_id


def test_ac37_another_order_gives_another_id_and_another_hash() -> None:
    one = out_of_scope("ORD-NOT-HERS-1", "routine")
    two = out_of_scope("ORD-NOT-HERS-2", "routine")
    assert one.investigation_id != two.investigation_id
    assert one.input_hash != two.input_hash


def test_ac37_the_input_hash_covers_the_system_text_and_the_quoted_order_id() -> None:
    from mra.agent.prompt import system_prompt

    scope = next(iter(mini_scopes().values()))
    prompt = system_prompt(scope.reference.root_causes)
    inv = out_of_scope("ORD-NOT-HERS-1", "routine")
    expected = hashlib.sha256((prompt.text + json.dumps("ORD-NOT-HERS-1")).encode()).hexdigest()
    assert inv.input_hash == expected
    assert inv.prompt_version == prompt.version


# --- AC-36: the states the design forbids ---------------------------------------------------


def test_ac36_a_completed_live_investigation_with_its_fields_is_accepted() -> None:
    inv = live()
    assert inv.result is not None and inv.result.order_id == ORDER


def test_ac36_a_failed_live_investigation_with_a_failure_class_is_accepted() -> None:
    inv = failed()
    assert inv.result is None and inv.failure_class is FailureClass.TIMEOUT


def test_ac36_a_rules_only_investigation_without_model_fields_is_accepted() -> None:
    inv = rules_only()
    assert inv.source is InvestigationSource.DETERMINISTIC and inv.trace == ()


def test_ac36_completed_without_a_result_is_refused() -> None:
    with pytest.raises(ValueError):
        live(result=None)


def test_ac36_failed_with_a_result_is_refused() -> None:
    with pytest.raises(ValueError):
        failed(result=result_for(ORDER))


def test_ac36_failed_without_a_failure_class_is_refused() -> None:
    with pytest.raises(ValueError):
        failed(failure_class=None)


def test_ac36_completed_with_a_failure_class_is_refused() -> None:
    with pytest.raises(ValueError):
        live(failure_class=FailureClass.BUDGET)


def test_ac36_a_result_about_another_order_is_refused() -> None:
    with pytest.raises(ValueError):
        live(result=result_for("ORD-SYN-002"))


def test_ac36_a_rules_only_investigation_that_failed_is_refused() -> None:
    with pytest.raises(ValueError):
        rules_only(
            status=InvestigationStatus.FAILED, result=None, failure_class=FailureClass.BUDGET
        )


@pytest.mark.parametrize(
    ("name", "value"),
    [
        ("tier", Tier.ROUTINE),
        ("model_asked", "claude-haiku-5-5"),
        ("model_served", "claude-haiku-5-5"),
        ("effort", "medium"),
        ("prompt_version", "0123456789ab"),
        ("trace", None),
        ("usage", Usage(1, 0, 0, 0)),
    ],
)
def test_ac36_a_rules_only_investigation_with_a_model_field_is_refused(
    name: str, value: object
) -> None:
    if name == "trace":
        value = (a_step(),)
    with pytest.raises(ValueError):
        rules_only(**{name: value})


@pytest.mark.parametrize("name", ["tier", "model_asked", "effort", "prompt_version"])
def test_ac36_a_live_investigation_without_one_of_its_run_fields_is_refused(name: str) -> None:
    with pytest.raises(ValueError):
        live(**{name: None})
    with pytest.raises(ValueError):
        failed(**{name: None})


def test_ac36_a_failed_live_investigation_may_have_no_serving_model() -> None:
    assert failed(model_served=None).model_served is None


# --- AC-36: the label is derived ------------------------------------------------------------


def test_ac36_the_label_is_the_rules_only_label_exactly_when_the_source_is_deterministic() -> None:
    assert rules_only().label == RULES_ONLY_LABEL
    assert live().label is None
    assert failed().label is None


def test_ac36_the_rules_only_label_reads_in_both_languages() -> None:
    label = rules_only().label
    assert label is not None
    assert label.vi == "Chỉ theo quy tắc"
    assert label.en == "Rules only"
    assert RULES_ONLY_LABEL.vi == "Chỉ theo quy tắc"
    assert RULES_ONLY_LABEL.en == "Rules only"


def test_ac36_the_label_is_not_a_field_and_nothing_stores_it() -> None:
    names = {f.name for f in fields(Investigation)}
    assert {"label", "label_vi", "label_en", "rules_only_label"} & names == set()
    assert isinstance(Investigation.label, property)


def test_ac36_the_label_follows_the_source_of_a_copy_with_the_source_changed() -> None:
    inv = rules_only()
    flipped = replace(
        inv,
        source=InvestigationSource.LIVE,
        tier=Tier.UPPER,
        model_asked="claude-opus-5-5",
        effort="medium",
        prompt_version="0123456789ab",
    )
    assert inv.label == RULES_ONLY_LABEL
    assert flipped.label is None
