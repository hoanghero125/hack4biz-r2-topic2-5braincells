"""The investigation output schema (agent-contracts section 4): the product's copy equals the block
in the document, the cause list is built from the catalogue with `UNDETERMINED` added, and a result
that does not fit is refused naming the field. The validator used here is the tests' own."""

import copy
from typing import Any, cast

import pytest

from mra.agent.schema import INVESTIGATION_SCHEMA, investigation_schema, validate_result
from tests.agent.schema_support import document_schema, validate
from tests.core.causes_support import scope_of

DOC = document_schema()
CATALOGUE = [row.root_cause_code for row in scope_of("ORD-0043").reference.root_causes]

TEXT = {"vi": "mô tả", "en": "text"}
VALID: dict[str, Any] = {
    "order_id": "ORD-0043",
    "primary_cause": "COD_NOT_REMITTED",
    "additional_causes": [],
    "confidence": "HIGH",
    "hypotheses": [
        {
            "cause": "COD_NOT_REMITTED",
            "status": "SUPPORTED",
            "statement": TEXT,
            "evidence_for": ["SHP-0001"],
            "evidence_against": [],
        },
        {
            "cause": "IN_TRANSIT",
            "status": "REJECTED",
            "statement": TEXT,
            "evidence_for": [],
            "evidence_against": [],
        },
    ],
    "conclusion_under_all_hypotheses": None,
    "human_determination": {"required": False, "question": None},
    "explanation": dict(TEXT),  # a copy: `broken` must be able to change this text alone
    "proposed_action": {
        "components": ["CLAIM"],
        "recipient": "CARRIER",
        "owner_team": "carrier_ops",
        "plain_summary": TEXT,
        "draft": TEXT,
    },
}


def broken(path: list[str | int], value: object) -> dict[str, Any]:
    out = copy.deepcopy(VALID)
    node: Any = out
    for key in path[:-1]:
        node = node[key]
    if value is _MISSING:
        del node[path[-1]]
    else:
        node[path[-1]] = value
    return out


_MISSING = object()


# --- the schema the product holds ----------------------------------------------------------------


def test_ac8_the_products_schema_equals_the_block_of_the_agent_contracts() -> None:
    assert INVESTIGATION_SCHEMA == DOC


def test_ac8_the_document_block_lists_the_22_catalogue_rows_and_undetermined() -> None:
    causes = DOC["$defs"]["cause"]["enum"]
    assert len(causes) == 23
    assert set(causes) == set(CATALOGUE) | {"UNDETERMINED"}


def test_ac8_the_schema_built_from_the_catalogue_adds_undetermined() -> None:
    built: dict[str, Any] = cast(dict[str, Any], investigation_schema(CATALOGUE))
    assert set(built["$defs"]["cause"]["enum"]) == set(CATALOGUE) | {"UNDETERMINED"}
    same = copy.deepcopy(built)
    same["$defs"]["cause"]["enum"] = sorted(same["$defs"]["cause"]["enum"])
    expected = copy.deepcopy(DOC)
    expected["$defs"]["cause"]["enum"] = sorted(expected["$defs"]["cause"]["enum"])
    assert same == expected


def test_ac8_a_smaller_catalogue_gives_a_smaller_cause_list() -> None:
    built: dict[str, Any] = cast(dict[str, Any], investigation_schema(["ONE", "TWO"]))
    assert set(built["$defs"]["cause"]["enum"]) == {"ONE", "TWO", "UNDETERMINED"}


# --- the tests' own validator ---------------------------------------------------------------------


def test_the_validator_accepts_a_result_that_fits_and_rejects_each_kind_of_misfit() -> None:
    assert validate(VALID, DOC, DOC) == []
    assert validate(broken(["confidence"], _MISSING), DOC, DOC)
    assert validate(broken(["confidence"], "CERTAIN"), DOC, DOC)
    assert validate(broken(["extra"], 1), DOC, DOC)
    assert validate(broken(["explanation", "en"], _MISSING), DOC, DOC)
    assert validate(broken(["additional_causes"], "none"), DOC, DOC)
    assert validate(broken(["human_determination", "required"], "no"), DOC, DOC)
    assert validate(broken(["human_determination", "question"], 5), DOC, DOC)
    assert validate(broken(["primary_cause"], "NOT_A_CAUSE"), DOC, DOC)
    assert validate(broken(["proposed_action", "recipient"], "BANK"), DOC, DOC)  # no BANK in 4


# --- the validation the product does -------------------------------------------------------------


def test_ac8_a_result_that_fits_validates() -> None:
    validate_result(VALID, CATALOGUE)


@pytest.mark.parametrize(
    ("path", "value", "field"),
    [
        (["confidence"], _MISSING, "confidence"),
        (["confidence"], "CERTAIN", "confidence"),
        (["order_id"], 5, "order_id"),
        (["primary_cause"], "NOT_A_CAUSE", "primary_cause"),
        (["additional_causes"], "none", "additional_causes"),
        (["extra"], 1, "extra"),
        (["explanation", "en"], _MISSING, "explanation"),
        (["human_determination", "required"], "no", "human_determination"),
        (["proposed_action", "recipient"], "NOBODY", "recipient"),
        (["proposed_action", "components"], ["TELEPORT"], "components"),
        (["proposed_action", "owner_team"], "nobody", "owner_team"),
        (["hypotheses", 0, "status"], "MAYBE", "status"),
        (["hypotheses", 0, "evidence_for"], [1], "evidence_for"),
    ],
)
def test_ac8_a_result_that_does_not_fit_is_refused_naming_the_field(
    path: list[str | int], value: object, field: str
) -> None:
    with pytest.raises(ValueError, match=field):
        validate_result(broken(path, value), CATALOGUE)


def test_ac8_a_cause_outside_the_given_list_is_refused() -> None:
    with pytest.raises(ValueError, match="primary_cause"):
        validate_result(VALID, ["IN_TRANSIT", "FEE_NOT_ACCRUED"])


def test_ac8_a_result_with_undetermined_validates() -> None:
    value = copy.deepcopy(VALID)
    value["primary_cause"] = "UNDETERMINED"
    # agent-contracts 4: the primary cause is the cause of one of the hypotheses
    value["hypotheses"][0]["cause"] = "UNDETERMINED"
    validate_result(value, CATALOGUE)
