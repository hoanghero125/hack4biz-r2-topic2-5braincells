"""The deterministic stand-in (agent-contracts section 7):
`stand_in(scope, order_id, facts)` returns the section 4 result from the core's facts, with texts
that carry references and no digit, and refuses what has no meaning. The expectations are written
out here from the design: the near-misses, the confidence, the owners and the refusals."""

import socket
from dataclasses import fields
from datetime import date
from typing import Any

import pytest

from mra.agent.deterministic import (
    SOURCE_DETERMINISTIC,
    Investigation,
    StandInFacts,
    stand_in,
)
from mra.agent.schema import validate_result
from mra.api.schemas import InvestigationSource
from mra.core.policy import Action, ProposalPlan, Wait
from mra.core.records import OrderId
from tests.agent.schema_support import (
    FINDING_REFERENCES,
    document_schema,
    references_in,
    texts,
    validate,
    without_references,
)
from tests.core.causes_support import BY_ORDER, scope_of
from tests.core.policy_support import decide_mini
from tests.core.test_ac_policy_table import EXPECTED

DOC = document_schema()
SCOPE = scope_of("ORD-0043")
ORDER = OrderId("ORD-0043")
CATALOGUE = [row.root_cause_code for row in SCOPE.reference.root_causes]
REFERENCES = ("SHP-0001", "PAY-0043", "ORD-0043")

# the near-misses of each cause (dataset study A.5), in the order the design lists them
NEAR_MISSES: dict[str, list[str]] = {
    "IN_TRANSIT": ["SETTLEMENT_LATE", "COD_NOT_REMITTED"],
    "SETTLEMENT_LATE": ["IN_TRANSIT", "PROVIDER_HOLD"],
    "COD_NOT_REMITTED": ["IN_TRANSIT"],
    "FEE_OVERCHARGE": ["STALE_FEE_SCHEDULE", "NONE"],
    "STALE_FEE_SCHEDULE": ["FEE_OVERCHARGE", "FEE_NOT_ACCRUED"],
    "FEE_NOT_ACCRUED": ["STALE_FEE_SCHEDULE", "COMMISSION_NOT_ACCRUED", "WITHHOLDING_NOT_ACCRUED"],
    "COMMISSION_NOT_ACCRUED": ["FEE_NOT_ACCRUED", "WITHHOLDING_NOT_ACCRUED"],
    "WITHHOLDING_NOT_ACCRUED": ["FEE_NOT_ACCRUED", "COMMISSION_NOT_ACCRUED"],
    "PLATFORM_SUBSIDY_MISSING": ["NONE"],
    "DUPLICATE_CAPTURE": ["ORDER_MAPPING_ERROR"],
    "CANCEL_NOT_REFUNDED": ["REFUND_NOT_SYNCED"],
    "REFUND_NOT_SYNCED": ["CANCEL_NOT_REFUNDED"],
    "CHARGEBACK": ["NONE"],
    "ORDER_MAPPING_ERROR": ["FALSE_PAYMENT_SUCCESS", "DUPLICATE_CAPTURE"],
    "FALSE_PAYMENT_SUCCESS": ["ORDER_MAPPING_ERROR"],
    "TRANSFER_UNMATCHED": ["NONE"],
    "PARTIAL_PAYMENT": ["PROVIDER_HOLD"],
    "PROVIDER_HOLD": ["PARTIAL_PAYMENT", "SETTLEMENT_LATE"],
    "SHIPPING_OMITTED": ["DUPLICATE_CAPTURE", "NONE"],
    "PAYOUT_NETTING": ["NONE"],
    "CASH_DRAWER_SHORT": ["NONE"],
    "UNDETERMINED": ["NONE"],
}

# the catalogue's default owner of each cause (the mini data set's reference/root_causes.csv)
CATALOGUE_OWNER = {
    "FEE_NOT_ACCRUED": "merchant_finance",
    "FEE_OVERCHARGE": "payment_ops",
    "STALE_FEE_SCHEDULE": "merchant_finance",
    "SETTLEMENT_LATE": "payment_ops",
    "REFUND_NOT_SYNCED": "merchant_finance",
    "COD_NOT_REMITTED": "carrier_ops",
    "TRANSFER_UNMATCHED": "bank_recon",
    "DUPLICATE_CAPTURE": "payment_ops",
    "PARTIAL_PAYMENT": "merchant_finance",
    "PLATFORM_SUBSIDY_MISSING": "merchant_finance",
    "COMMISSION_NOT_ACCRUED": "merchant_finance",
    "PROVIDER_HOLD": "payment_ops",
    "SHIPPING_OMITTED": "payment_ops",
    "CHARGEBACK": "payment_ops",
    "CANCEL_NOT_REFUNDED": "merchant_finance",
    "ORDER_MAPPING_ERROR": "payment_ops",
    "FALSE_PAYMENT_SUCCESS": "payment_ops",
    "CASH_DRAWER_SHORT": "store_ops",
    "WITHHOLDING_NOT_ACCRUED": "merchant_finance",
    "PAYOUT_NETTING": "marketplace_ops",
    # the wait row's and the cause-pending row's own owner
    "IN_TRANSIT": "merchant_finance",
    "CAUSE_PENDING": "merchant_finance",
}
CODES = sorted(set(EXPECTED) - {"NOT_ASSESSED"})  # the 21 catalogue codes and CAUSE_PENDING


def default_facts(
    code: str,
    *,
    amounts: dict[str, int] | None = None,
    dates: dict[str, date] | None = None,
    references: tuple[str, ...] = REFERENCES,
) -> StandInFacts:
    """The facts of the decision the policy table gives for `code`: its default components, the
    lead component's recipient (a provider where the table says the holder decides)."""
    row = EXPECTED[code]
    components = tuple(a.value for a in row.default)
    recipient = "NONE"
    if row.default[0] is not Action.WAIT:
        who = row.recipients[row.default[0]]
        recipient = "PROVIDER" if who == "HOLDER" else str(getattr(who, "value", who))
    return StandInFacts(
        cause_code=code,
        amounts={"exposure_vnd": 5, "action_amount_vnd": 7, "book_gap_vnd": 3}
        if amounts is None
        else amounts,
        dates={"recheck_date": date(2026, 12, 4), "reference_deadline": date(2027, 1, 13)}
        if dates is None
        else dates,
        references=references,
        components=components,
        recipient=recipient,
    )


def stand(
    code: str,
    *,
    amounts: dict[str, int] | None = None,
    dates: dict[str, date] | None = None,
) -> Investigation:
    return stand_in(SCOPE, ORDER, default_facts(code, amounts=amounts, dates=dates))


def dumped(investigation: Investigation) -> dict[str, Any]:
    """The result of a stand-in as the plain JSON value the schema describes."""
    assert investigation.result is not None
    return investigation.result.model_dump(mode="json")


def result_of(
    code: str,
    *,
    amounts: dict[str, int] | None = None,
    dates: dict[str, date] | None = None,
) -> dict[str, Any]:
    return dumped(stand(code, amounts=amounts, dates=dates))


def action(result: dict[str, object]) -> dict[str, object]:
    value = result["proposed_action"]
    assert isinstance(value, dict)
    return value


def cause_written(code: str) -> str:
    return "UNDETERMINED" if code == "CAUSE_PENDING" else code


# --- the value ----------------------------------------------------------------------------------


def test_ac36_the_investigation_value_and_its_source() -> None:
    assert SOURCE_DETERMINISTIC == "DETERMINISTIC"
    assert InvestigationSource.DETERMINISTIC.value == SOURCE_DETERMINISTIC
    names = [f.name for f in fields(Investigation)]
    assert names[:6] == [
        "investigation_id",
        "order_id",
        "merchant_id",
        "source",
        "status",
        "result",
    ]
    for gone in ("label_vi", "label_en", "label"):
        assert gone not in names


@pytest.mark.parametrize("code", CODES)
def test_ac36_the_result_is_deterministic_rules_only_and_labelled_so(code: str) -> None:
    got = stand(code)
    assert got.order_id == ORDER
    assert got.source == "DETERMINISTIC"
    assert got.label is not None
    assert got.label.en == "Rules only"
    assert got.label.vi == "Chỉ theo quy tắc"
    assert got.result is not None
    assert got.result.order_id == ORDER


@pytest.mark.parametrize("code", CODES)
def test_ac8_the_result_validates_against_the_section_4_schema(code: str) -> None:
    result = result_of(code)
    assert validate(result, DOC, DOC) == []
    validate_result(result, CATALOGUE)


@pytest.mark.parametrize("code", CODES)
def test_two_calls_give_equal_results(code: str) -> None:
    assert stand(code) == stand(code)


# --- the cause, the action and the owner ----------------------------------------------------------


@pytest.mark.parametrize("code", CODES)
def test_the_primary_cause_is_the_cores_and_cause_pending_is_undetermined(code: str) -> None:
    result = result_of(code)
    assert result["primary_cause"] == cause_written(code)
    assert result["additional_causes"] == []


@pytest.mark.parametrize("code", CODES)
def test_the_components_and_the_recipient_are_the_ones_given(code: str) -> None:
    facts = default_facts(code)
    got = action(result_of(code))
    assert got["components"] == list(facts.components)
    assert got["recipient"] == facts.recipient


@pytest.mark.parametrize("code", CODES)
def test_the_owner_is_the_rows_or_the_catalogues(code: str) -> None:
    assert action(result_of(code))["owner_team"] == CATALOGUE_OWNER[code]


@pytest.mark.parametrize("code", CODES)
def test_confidence_is_low_for_a_conflict_and_for_undetermined(code: str) -> None:
    low = code in ("ORDER_MAPPING_ERROR", "CAUSE_PENDING")
    assert result_of(code)["confidence"] == ("LOW" if low else "HIGH")


@pytest.mark.parametrize("code", CODES)
def test_the_human_determination_is_asked_for_a_conflict_and_for_undetermined(
    code: str,
) -> None:
    result = result_of(code)
    needed = code in ("ORDER_MAPPING_ERROR", "CAUSE_PENDING")
    determination = result["human_determination"]
    assert isinstance(determination, dict)
    assert determination["required"] is needed
    if needed:
        for field in (determination["question"], result["conclusion_under_all_hypotheses"]):
            assert isinstance(field, dict) and field["vi"].strip() and field["en"].strip()
    else:
        assert determination["question"] is None
        assert result["conclusion_under_all_hypotheses"] is None


# --- the hypotheses -----------------------------------------------------------------------------


def test_the_near_miss_list_covers_every_cause() -> None:
    assert set(NEAR_MISSES) == set(CATALOGUE) - {"NONE"} | {"UNDETERMINED"}


@pytest.mark.parametrize("code", CODES)
def test_the_hypotheses_are_the_cause_and_its_documented_near_misses(code: str) -> None:
    written = cause_written(code)
    hypotheses = result_of(code)["hypotheses"]
    assert isinstance(hypotheses, list)
    causes = [h["cause"] for h in hypotheses]
    statuses = [h["status"] for h in hypotheses]
    near = NEAR_MISSES[written]
    if written == "ORDER_MAPPING_ERROR":
        # the gateway reference holds, the order system's link holds: two unresolved
        assert causes == [written, written, *near]
        assert statuses == ["UNRESOLVED", "UNRESOLVED"] + ["REJECTED"] * len(near)
        assert hypotheses[0]["evidence_for"] == list(REFERENCES)
        assert hypotheses[1]["evidence_for"] == list(REFERENCES)
        assert hypotheses[0]["statement"] != hypotheses[1]["statement"]
    elif written == "UNDETERMINED":
        assert causes == [written, *near]
        assert statuses == ["UNRESOLVED"] + ["REJECTED"] * len(near)
        assert hypotheses[0]["evidence_for"] == list(REFERENCES)
    else:
        assert causes == [written, *near]
        assert statuses == ["SUPPORTED"] + ["REJECTED"] * len(near)
        assert hypotheses[0]["evidence_for"] == list(REFERENCES)


# --- the texts ----------------------------------------------------------------------------------

FACTS_VARIANTS: list[tuple[str, dict[str, int] | None, dict[str, date] | None]] = [
    ("all", None, None),
    ("none", {}, {}),
    ("amounts only", None, {}),
    ("dates only", {}, None),
]


@pytest.mark.parametrize("code", CODES)
@pytest.mark.parametrize(("label", "amounts", "dates"), FACTS_VARIANTS)
def test_no_digit_is_typed_in_any_text(
    code: str, label: str, amounts: dict[str, int] | None, dates: dict[str, date] | None
) -> None:
    result = result_of(code, amounts=amounts, dates=dates)
    found = list(texts(result))
    assert found, "a result has texts"
    for text in found:
        assert text.strip()
        assert not any(ch.isdigit() for ch in without_references(text)), text
        assert "{{" not in without_references(text) and "}}" not in without_references(text)


@pytest.mark.parametrize("code", CODES)
@pytest.mark.parametrize(("label", "amounts", "dates"), FACTS_VARIANTS)
def test_every_reference_is_a_finding_reference_with_its_fact_or_an_identifier_given(
    code: str, label: str, amounts: dict[str, int] | None, dates: dict[str, date] | None
) -> None:
    facts = default_facts(code, amounts=amounts, dates=dates)
    present = {f"finding.{name}" for name in facts.amounts} | {
        f"finding.{name}" for name in facts.dates
    }
    result = result_of(code, amounts=amounts, dates=dates)
    for text in texts(result):
        for reference in references_in(text):
            if reference in FINDING_REFERENCES:
                assert reference in present, f"{reference} used without its fact ({label})"
            else:
                assert reference in facts.references, f"{reference!r} is not one of the facts' own"
                assert "." not in reference and " " not in reference


@pytest.mark.parametrize("code", CODES)
def test_the_texts_carry_references_to_the_records_and_say_the_same_in_both_languages(
    code: str,
) -> None:
    result = result_of(code)
    pairs = [(text["vi"], text["en"]) for text in _text_objects(result)]
    assert pairs
    for vi, en in pairs:
        assert vi != en
    assert any(references_in(text) for text in texts(result))
    for vi, en in pairs:
        # whatever record a Vietnamese text cites, the English cites too
        assert sorted(references_in(vi)) == sorted(references_in(en))


def _text_objects(value: object) -> list[dict[str, str]]:
    found: list[dict[str, str]] = []
    if isinstance(value, dict):
        if set(value) == {"vi", "en"}:
            found.append(value)
        else:
            for item in value.values():
                found += _text_objects(item)
    elif isinstance(value, list):
        for item in value:
            found += _text_objects(item)
    return found


@pytest.mark.parametrize("code", CODES)
def test_the_text_of_one_cause_differs_from_the_text_of_another(code: str) -> None:
    other = "FEE_NOT_ACCRUED" if code != "FEE_NOT_ACCRUED" else "COD_NOT_REMITTED"
    mine = action(result_of(code))["draft"]
    theirs = action(result_of(other))["draft"]
    assert mine != theirs


# --- a wait under any cause ---------------------------------------------------------------------


@pytest.mark.parametrize("code", CODES)
def test_a_wait_is_accepted_under_any_cause(code: str) -> None:
    facts = StandInFacts(
        cause_code=code,
        amounts={"exposure_vnd": 5},
        dates={"recheck_date": date(2026, 12, 4)},
        references=REFERENCES,
        components=("WAIT",),
        recipient="NONE",
    )
    result = dumped(stand_in(SCOPE, ORDER, facts))
    assert validate(result, DOC, DOC) == []
    assert result["primary_cause"] == cause_written(code)
    assert action(result)["components"] == ["WAIT"]
    assert action(result)["recipient"] == "NONE"
    assert action(result)["owner_team"] == "merchant_finance"  # the wait row's, whatever the cause
    for text in texts(result):
        assert not any(ch.isdigit() for ch in without_references(text))


# --- after a determination ----------------------------------------------------------------------


def test_the_components_after_a_determination_are_allowed_for_a_mis_linked_pair() -> None:
    for components in (("LINK_CORRECTION", "BOOK_CORRECTION"), ("LINK_CORRECTION",)):
        facts = StandInFacts("ORDER_MAPPING_ERROR", {}, {}, REFERENCES, components, "INTERNAL")
        result = dumped(stand_in(SCOPE, ORDER, facts))
        assert action(result)["components"] == list(components)
        assert validate(result, DOC, DOC) == []


# --- what the stand-in refuses ------------------------------------------------------------------


def facts_with(**changes: object) -> StandInFacts:
    base = default_facts("COD_NOT_REMITTED")
    values = {f.name: getattr(base, f.name) for f in fields(StandInFacts)}
    values.update(changes)
    return StandInFacts(**values)


@pytest.mark.parametrize("cause", ["NO_SUCH_CAUSE", "", "NONE", "NOT_ASSESSED", "in_transit"])
def test_a_cause_with_no_row_and_the_two_without_anything_to_stand_in_for_are_refused(
    cause: str,
) -> None:
    with pytest.raises(ValueError):
        stand_in(SCOPE, ORDER, facts_with(cause_code=cause))


def test_empty_components_are_refused() -> None:
    with pytest.raises(ValueError):
        stand_in(SCOPE, ORDER, facts_with(components=()))


@pytest.mark.parametrize(
    ("cause", "components", "recipient"),
    [
        ("FEE_NOT_ACCRUED", ("CLAIM",), "PROVIDER"),  # never for a book gap
        ("IN_TRANSIT", ("CLAIM",), "PROVIDER"),  # nothing is pursued inside the window
        ("IN_TRANSIT", ("BOOK_CORRECTION",), "INTERNAL"),
        ("CAUSE_PENDING", ("CLAIM",), "PROVIDER"),
        ("CAUSE_PENDING", ("REFUND_CUSTOMER",), "CUSTOMER"),
        ("TRANSFER_UNMATCHED", ("COLLECT_FROM_CUSTOMER",), "CUSTOMER"),
        ("COD_NOT_REMITTED", ("PROVIDE_DOCUMENTS",), "PROVIDER"),
        ("COD_NOT_REMITTED", ("CLAIM", "REFUND_CUSTOMER"), "CARRIER"),
        ("ORDER_MAPPING_ERROR", ("CLAIM",), "PROVIDER"),
        ("PROVIDER_HOLD", ("TELEPORT",), "PROVIDER"),
    ],
)
def test_a_component_the_row_of_the_cause_does_not_allow_is_refused(
    cause: str, components: tuple[str, ...], recipient: str
) -> None:
    facts = facts_with(cause_code=cause, components=components, recipient=recipient)
    with pytest.raises(ValueError):
        stand_in(SCOPE, ORDER, facts)


@pytest.mark.parametrize(
    "components", [("WAIT", "CLAIM"), ("CLAIM", "WAIT"), ("WAIT", "WAIT", "BOOK_CORRECTION")]
)
def test_a_wait_together_with_another_component_is_refused(
    components: tuple[str, ...],
) -> None:
    facts = facts_with(cause_code="FEE_OVERCHARGE", components=components, recipient="PROVIDER")
    with pytest.raises(ValueError):
        stand_in(SCOPE, ORDER, facts)


@pytest.mark.parametrize("recipient", ["BANK", "NOBODY", "provider", "", "CARRIER "])
def test_a_recipient_outside_the_contracts_list_is_refused(recipient: str) -> None:
    with pytest.raises(ValueError):
        stand_in(SCOPE, ORDER, facts_with(recipient=recipient))


@pytest.mark.parametrize("bad", ["SHP 0001", "SHP{0001}", "{{SHP-0001}}", "SHP/0001", "SHP-0001\n"])
def test_an_identifier_that_is_not_a_plain_token_is_refused(bad: str) -> None:
    with pytest.raises(ValueError):
        stand_in(SCOPE, ORDER, facts_with(references=("PAY-0043", bad)))


def test_an_identifier_of_letters_digits_and_the_four_marks_is_accepted() -> None:
    facts = facts_with(references=("A-b_c.1:2", "PAY-0043"))
    result = dumped(stand_in(SCOPE, ORDER, facts))
    assert validate(result, DOC, DOC) == []
    for text in texts(result):
        for reference in references_in(text):
            assert reference in ("A-b_c.1:2", "PAY-0043") or reference in FINDING_REFERENCES


def test_a_refusal_never_falls_back_to_a_default() -> None:
    for facts in (
        facts_with(cause_code="NO_SUCH_CAUSE"),
        facts_with(components=("CLAIM", "NOT_A_COMPONENT")),
        facts_with(recipient="NOBODY"),
    ):
        with pytest.raises(ValueError):
            stand_in(SCOPE, ORDER, facts)


# --- it calls no model and opens no connection --------------------------------------------------


def test_the_stand_in_opens_no_connection(monkeypatch: pytest.MonkeyPatch) -> None:
    def refuse(*args: object, **kwargs: object) -> None:
        raise AssertionError("the stand-in opened a connection")

    monkeypatch.setattr(socket, "socket", refuse)
    monkeypatch.setattr(socket, "create_connection", refuse)
    monkeypatch.setattr(socket, "getaddrinfo", refuse)
    assert stand("COD_NOT_REMITTED").source == "DETERMINISTIC"


# --- from the core's own facts, on the mini data set --------------------------------------------


@pytest.mark.parametrize("order_id", sorted(o for o, e in BY_ORDER.items() if e.primary != "NONE"))
def test_ac52_the_stand_in_takes_the_cores_facts_field_by_field_for_every_mini_order(
    order_id: str,
) -> None:
    decision = decide_mini(order_id)
    assert isinstance(decision, ProposalPlan | Wait)
    f = decision.facts
    facts = StandInFacts(f.cause_code, f.amounts, f.dates, f.references, f.components, f.recipient)
    scope = scope_of(order_id)
    result = dumped(stand_in(scope, OrderId(order_id), facts))
    assert validate(result, DOC, DOC) == []
    validate_result(result, [r.root_cause_code for r in scope.reference.root_causes])
    assert action(result)["components"] == list(f.components)
    assert action(result)["recipient"] == f.recipient
    assert result["primary_cause"] == cause_written(f.cause_code)
    for text in texts(result):
        assert not any(ch.isdigit() for ch in without_references(text)), text
        for reference in references_in(text):
            assert reference in FINDING_REFERENCES or reference in f.references


def test_the_core_facts_and_the_stand_in_facts_are_filled_the_same_way() -> None:
    plan = decide_mini("ORD-0043")
    assert isinstance(plan, ProposalPlan)
    assert plan.facts.cause_code == "COD_NOT_REMITTED"
    assert plan.facts.components == ("CLAIM",)
    assert plan.facts.recipient == "CARRIER"
    assert plan.facts.amounts["exposure_vnd"] == 383_000
    assert plan.facts.amounts["action_amount_vnd"] == 383_000
    assert "book_gap_vnd" not in plan.facts.amounts
