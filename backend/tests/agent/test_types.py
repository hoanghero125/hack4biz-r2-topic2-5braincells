"""Unit tests for mra.agent.types (no external dataset required)."""

from __future__ import annotations

import json
import subprocess
import sys
from datetime import date

import pytest
from pydantic import ValidationError

from mra.agent.types import (
    ALLOWED_FINDING_REFS,
    CATALOGUE_CAUSE_CODES,
    INVESTIGATION_CAUSE_CODES,
    MAX_ID_LENGTH,
    MAX_LIST_ITEMS,
    MAX_TEXT_LENGTH,
    RULES_ONLY_LABEL,
    BilingualText,
    FactRegistry,
    HumanDetermination,
    Hypothesis,
    Investigation,
    InvestigationResult,
    InvestigationSource,
    InvestigationStatus,
    ProposedAction,
    StandInFacts,
    investigation_json_schema,
)


def _sample_result() -> InvestigationResult:
    return InvestigationResult(
        order_id="ORD-SYN-001",
        primary_cause="COD_NOT_REMITTED",
        additional_causes=(),
        confidence="HIGH",
        hypotheses=(
            Hypothesis(
                cause="COD_NOT_REMITTED",
                status="SUPPORTED",
                statement=BilingualText(
                    vi="Đơn hàng đã giao nhưng chưa đối soát.",
                    en="Order delivered with overdue COD remittance.",
                ),
                evidence_for=("ORD-SYN-001.order_id", "SHP-SYN-001.remittance_status"),
                evidence_against=(),
            ),
        ),
        conclusion_under_all_hypotheses=None,
        human_determination=HumanDetermination(required=False, question=None),
        explanation=BilingualText(
            vi="Đơn {{ORD-SYN-001.order_id}} quá hạn đối soát.",
            en="Order {{ORD-SYN-001.order_id}} is overdue for remittance.",
        ),
        proposed_action=ProposedAction(
            components=("CLAIM",),
            recipient="CARRIER",
            owner_team="carrier_ops",
            plain_summary=BilingualText(vi="Gửi khiếu nại.", en="Send carrier claim."),
            draft=BilingualText(
                vi="Đề nghị đối soát đơn {{ORD-SYN-001.order_id}}.",
                en="Please remit COD for order {{ORD-SYN-001.order_id}}.",
            ),
        ),
    )


def test_cause_catalogue_and_finding_refs() -> None:
    assert len(CATALOGUE_CAUSE_CODES) == 22
    assert len(INVESTIGATION_CAUSE_CODES) == 23
    assert "UNDETERMINED" in INVESTIGATION_CAUSE_CODES
    assert "finding.exposure_vnd" in ALLOWED_FINDING_REFS
    assert "finding.recheck_date" in ALLOWED_FINDING_REFS


def test_stand_in_facts_has_exact_six_fields() -> None:
    facts = StandInFacts(
        cause_code="COD_NOT_REMITTED",
        amounts={"exposure_vnd": 418_460},
        dates={"recheck_date": date(2026, 9, 15)},
        references=("ORD-SYN-001",),
        components=("CLAIM",),
        recipient="CARRIER",
    )
    assert facts.__slots__ == (
        "cause_code",
        "amounts",
        "dates",
        "references",
        "components",
        "recipient",
    )
    assert facts.components == ("CLAIM",)
    assert facts.recipient == "CARRIER"


def test_investigation_rules_only_label() -> None:
    inv = Investigation(
        order_id="ORD-SYN-001",
        merchant_id="MCH-SYN-01",
        source=InvestigationSource.DETERMINISTIC,
        status=InvestigationStatus.COMPLETED,
        result=_sample_result(),
        rules_only_label=RULES_ONLY_LABEL,
    )
    assert inv.rules_only_label is not None
    assert inv.rules_only_label.en == "Rules only"
    assert inv.rules_only_label.vi == "Chỉ dùng quy tắc"


def test_fact_registry_tracks_labels() -> None:
    reg = FactRegistry()
    reg.register_field(
        "ORD-SYN-001",
        "contractual_net_vnd",
        100_000,
        "vnd",
        table="computed_order_facts",
        labels=("ASSUMED_CARD_RAIL",),
    )
    assert reg.has_ref("ORD-SYN-001")
    assert reg.has_ref("ORD-SYN-001.contractual_net_vnd")
    assert reg.labels_for("ORD-SYN-001", "contractual_net_vnd") == ("ASSUMED_CARD_RAIL",)
    assert reg.labels_for("ORD-SYN-001", "missing") == ()


def test_size_limits_and_structured_output_schema() -> None:
    with pytest.raises(ValidationError):
        BilingualText(vi="x" * (MAX_TEXT_LENGTH + 1), en="ok")

    with pytest.raises(ValidationError):
        InvestigationResult.model_validate(
            {**_sample_result().model_dump(), "order_id": "O" * (MAX_ID_LENGTH + 1)}
        )

    with pytest.raises(ValidationError):
        InvestigationResult.model_validate(
            {
                **_sample_result().model_dump(),
                "hypotheses": [_sample_result().hypotheses[0].model_dump()] * (MAX_LIST_ITEMS + 1),
            }
        )

    schema = investigation_json_schema()
    dumped = json.dumps(schema)
    for unsupported in ("minLength", "maxLength", "minItems", "maxItems"):
        assert unsupported not in dumped


def test_types_module_imports_no_forbidden_packages() -> None:
    code = (
        "import sys, mra.agent.types; "
        "bad = [m for m in sys.modules if m.startswith(("
        "'mra.guard', 'mra.workflow', 'mra.core.classify', 'mra.core.sizing', 'mra.core.pipeline'"
        "))]; "
        "assert not bad, bad"
    )
    proc = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=False)
    assert proc.returncode == 0, proc.stderr
