"""assess AC-1, AC-3 and AC-12: the shape of the stages, the evidence, and the tenant rule."""

import dataclasses
import importlib
import inspect
import pkgutil
import typing
from collections.abc import Callable
from types import ModuleType

import pytest

import mra.core
from mra.core import classify, evidence, match, pipeline, sizing
from mra.core.classify import EvidenceRef, Finding, Tie
from mra.core.evidence import OrderEvidence
from mra.core.loader import Dataset
from mra.core.records import MerchantId
from mra.core.scope import MerchantScope
from mra.core.sizing import DifferenceType, OrderAssessment
from tests.core.assess_builders import CATALOGUE, everything, evidence_of, walk

# --- assess AC-1 -----------------------------------------------------------------------------


@pytest.mark.parametrize("name", ["match", "evidence", "classify", "sizing", "pipeline"])
def test_assess_ac1_the_modules_exist(name: str) -> None:
    module = importlib.import_module(f"mra.core.{name}")
    assert module.__name__ == f"mra.core.{name}"


@pytest.mark.parametrize(
    ("function", "parameters"),
    [
        (match.match_scope, ["scope"]),
        (evidence.build_evidence, ["scope", "order_id", "forecast", "links", "bank", "p"]),
        (classify.find_causes, ["ev", "p"]),
        (sizing.assess_order, ["ev", "findings", "p"]),
        (pipeline.run_merchant, ["scope", "p"]),
        (pipeline.run_all, ["dataset", "p"]),
    ],
)
def test_assess_ac1_the_functions_have_the_designs_parameters(
    function: Callable[..., object], parameters: list[str]
) -> None:
    assert list(inspect.signature(function).parameters) == parameters


def test_assess_ac1_the_result_types_carry_the_designs_fields() -> None:
    finding = {f.name for f in dataclasses.fields(Finding)}
    assessment = {f.name for f in dataclasses.fields(OrderAssessment)}
    run = {f.name for f in dataclasses.fields(pipeline.MerchantRun)}
    assert {
        "code",
        "finding_id",
        "orders",
        "evidence",
        "explanatory_amount_vnd",
        "book_gap_vnd",
        "tie",
        "always_review",
    } <= finding
    assert {
        "merchant_id",
        "order_id",
        "entitlement_vnd",
        "basis",
        "money_received_vnd",
        "exposure_vnd",
        "labels",
        "findings",
        "primary",
        "difference_type",
        "is_exception",
        "always_review",
        "book_gap_vnd",
    } <= assessment
    assert {"merchant_id", "assessments", "findings", "implemented_codes"} <= run


def test_assess_ac1_the_bank_parameter_takes_an_empty_collection() -> None:
    world, ids = everything()
    scope = world.scope()
    ev = evidence_of(scope, ids["matched"])
    assert ev.order_id == ids["matched"]
    assert ev.bank_debit_vnd == 0


def test_assess_ac1_the_difference_types_are_the_designs() -> None:
    assert {t.value for t in DifferenceType} == {
        "DELAY",
        "LOSS",
        "EXCESS",
        "BOOKKEEPING",
        "NONE",
        "NOT_ASSESSED",
    }
    assert {s for s in classify.IMPLEMENTED_CODES} == {
        "IN_TRANSIT",
        "COD_NOT_REMITTED",
        "DUPLICATE_CAPTURE",
        "STALE_FEE_SCHEDULE",
        "ORDER_MAPPING_ERROR",
    }


# --- assess AC-3 -----------------------------------------------------------------------------

VERDICT_WORDS = ("cause", "exposure", "verdict", "finding", "difference", "primary", "root_cause")
VERDICT_TYPES: tuple[type, ...] = (Finding, EvidenceRef, Tie, DifferenceType, OrderAssessment)


def annotation_types(annotation: object) -> list[object]:
    found: list[object] = [annotation]
    for arg in typing.get_args(annotation):
        found.extend(annotation_types(arg))
    return found


def dataclasses_reachable(root: type) -> list[type]:
    seen: list[type] = []
    todo = [root]
    while todo:
        current = todo.pop()
        if current in seen:
            continue
        seen.append(current)
        for hint in typing.get_type_hints(current).values():
            for part in annotation_types(hint):
                if isinstance(part, type) and dataclasses.is_dataclass(part):
                    todo.append(part)
    return seen


def test_assess_ac3_no_field_name_of_the_evidence_is_a_cause_an_exposure_or_a_verdict() -> None:
    names = [
        (cls.__name__, f.name)
        for cls in dataclasses_reachable(OrderEvidence)
        if cls.__module__.startswith("mra.core.evidence")
        for f in dataclasses.fields(cls)
    ]
    bad = [(c, n) for c, n in names if any(word in n.lower() for word in VERDICT_WORDS)]
    assert names
    assert bad == []


def test_assess_ac3_no_field_of_the_evidence_is_typed_as_a_finding_or_a_verdict() -> None:
    bad: list[tuple[str, str]] = []
    for cls in dataclasses_reachable(OrderEvidence):
        for name, hint in typing.get_type_hints(cls).items():
            for part in annotation_types(hint):
                if part in VERDICT_TYPES:
                    bad.append((cls.__name__, name))
    assert bad == []


def test_assess_ac3_the_values_of_a_built_evidence_hold_no_finding_verdict_or_code() -> None:
    world, ids = everything()
    scope = world.scope()
    codes = {c.root_cause_code for c in CATALOGUE} | set(classify.IMPLEMENTED_CODES)
    codes |= {sizing.PRIMARY_NONE, sizing.PRIMARY_CAUSE_PENDING, sizing.PRIMARY_NOT_ASSESSED}
    for key, order_id in ids.items():
        ev = evidence_of(scope, order_id)
        for item in walk(ev):
            wrong_type = isinstance(item, VERDICT_TYPES)
            is_code = isinstance(item, str) and str(item) in codes
            assert not wrong_type, key
            assert not is_code, key


# --- assess AC-12 ----------------------------------------------------------------------------


def core_modules() -> list[ModuleType]:
    return [
        importlib.import_module(info.name)
        for info in pkgutil.iter_modules(mra.core.__path__, "mra.core.")
    ]


def functions_of(module: ModuleType) -> list[tuple[str, Callable[..., object]]]:
    found: list[tuple[str, Callable[..., object]]] = []
    for name, obj in vars(module).items():
        if inspect.isfunction(obj) and obj.__module__ == module.__name__:
            found.append((f"{module.__name__}.{name}", obj))
        elif inspect.isclass(obj) and obj.__module__ == module.__name__:
            for member_name, member in vars(obj).items():
                if inspect.isfunction(member):
                    found.append((f"{module.__name__}.{name}.{member_name}", member))
    return found


def parameter_hints(function: Callable[..., object]) -> dict[str, object]:
    try:
        return typing.get_type_hints(function)
    except NameError:
        return dict(function.__annotations__)


def takes_merchant_id(function: Callable[..., object]) -> bool:
    hints = parameter_hints(function)
    return any(
        name in {"merchant_id", "merchant"} or hints.get(name) is MerchantId
        for name in inspect.signature(function).parameters
    )


def takes_dataset(function: Callable[..., object]) -> bool:
    hints = parameter_hints(function)
    return any(hints.get(name) is Dataset for name in inspect.signature(function).parameters)


def test_assess_ac12_the_modules_to_inspect_are_found() -> None:
    names = {m.__name__ for m in core_modules()}
    assert {"mra.core.loader", "mra.core.match", "mra.core.pipeline", "mra.core.sizing"} <= names
    assert len([f for m in core_modules() for f in functions_of(m)]) > 20


def test_assess_ac12_no_function_takes_a_merchant_id_together_with_the_data_set() -> None:
    offenders = [
        name
        for module in core_modules()
        for name, function in functions_of(module)
        if takes_merchant_id(function) and takes_dataset(function)
    ]
    assert offenders == []


@pytest.mark.parametrize(
    "function", [match.match_scope, evidence.build_evidence, pipeline.run_merchant]
)
def test_assess_ac12_every_stage_takes_a_merchant_scope(function: Callable[..., object]) -> None:
    hints = parameter_hints(function)
    first = next(iter(inspect.signature(function).parameters))
    assert hints[first] is MerchantScope
    assert not takes_merchant_id(function)
    assert not takes_dataset(function)


def test_assess_ac12_run_all_is_the_only_stage_that_takes_the_data_set() -> None:
    holders = [
        name
        for module in (match, evidence, classify, sizing, pipeline)
        for name, function in functions_of(module)
        if takes_dataset(function)
    ]
    assert holders == ["mra.core.pipeline.run_all"]
