"""The stand-in as design 4.9 and agent-contracts 7 describe it: `StandInFacts` is the plain
six-field value of the architecture, with no default; `stand_in` checks every value it is given,
writes `CAUSE_PENDING` as `UNDETERMINED`, returns a rules-only investigation whose registry holds
the records it cites and whose id and input hash follow its inputs; and no text it writes holds a
listed phrase or a contact pattern, whatever the order's window or contact rule."""

import ast
import dataclasses
import hashlib
import json
import re
import unicodedata
from collections.abc import Mapping
from datetime import date, datetime
from pathlib import Path
from typing import Any, get_type_hints

import pytest

import mra.agent.deterministic as deterministic
import mra.agent.types as agent_types
from mra.agent.deterministic import StandInFacts, stand_in
from mra.agent.schema import NO_RECIPIENT
from mra.agent.types import (
    ZERO_USAGE,
    InvestigationSource,
    InvestigationStatus,
    investigation_id,
)
from mra.core.params import DEFAULT_AGENT_PARAMS
from mra.core.policy import DraftFacts, ProposalPlan, Wait
from mra.core.records import OrderId
from mra.guard.checker import _allowed_character
from tests.agent.phrase_support import fold, phrases_in
from tests.agent.schema_support import references_in, texts
from tests.agent.test_ac_stand_in import (
    CODES,
    FACTS_VARIANTS,
    ORDER,
    REFERENCES,
    SCOPE,
    default_facts,
    dumped,
    facts_with,
)
from tests.core.causes_support import BY_ORDER, scope_of
from tests.core.policy_support import decide_mini

AGENT_SOURCE = Path(deterministic.__file__).resolve().parent
AMOUNT_NAMES = ("exposure_vnd", "action_amount_vnd", "book_gap_vnd")
DATE_NAMES = ("recheck_date", "reference_deadline")
HEX = re.compile(r"[0-9a-f]+")


def facts_from(draft: DraftFacts) -> StandInFacts:
    """The core's facts handed straight over, field by field: the type checker proves they fit."""
    return StandInFacts(
        draft.cause_code,
        draft.amounts,
        draft.dates,
        draft.references,
        draft.components,
        draft.recipient,
    )


# --- AC-51: the six fields, typed, no default ----------------------------------------


def test_ac51_the_six_fields_in_order_each_typed_as_the_design_has_it() -> None:
    assert [f.name for f in dataclasses.fields(StandInFacts)] == [
        "cause_code",
        "amounts",
        "dates",
        "references",
        "components",
        "recipient",
    ]
    assert get_type_hints(StandInFacts) == {
        "cause_code": str,
        "amounts": Mapping[str, int],
        "dates": Mapping[str, date],
        "references": tuple[str, ...],
        "components": tuple[str, ...],
        "recipient": str,
    }


def test_ac51_no_field_has_a_default_and_a_forgotten_one_is_an_error() -> None:
    for f in dataclasses.fields(StandInFacts):
        assert f.default is dataclasses.MISSING, f.name
        assert f.default_factory is dataclasses.MISSING, f.name
    maker: Any = StandInFacts
    with pytest.raises(TypeError):
        maker(cause_code="COD_NOT_REMITTED")
    with pytest.raises(TypeError):
        maker("COD_NOT_REMITTED", {}, {}, REFERENCES, ("CLAIM",))  # no recipient


def test_ac51_the_facts_are_a_frozen_value_with_slots() -> None:
    facts = default_facts("COD_NOT_REMITTED")
    assert hasattr(StandInFacts, "__slots__")
    with pytest.raises(dataclasses.FrozenInstanceError):
        facts.recipient = "NONE"  # type: ignore[misc]


def test_ac51_the_facts_live_in_the_stand_in_module_and_no_longer_in_the_types_module() -> None:
    assert deterministic.StandInFacts is StandInFacts
    assert not hasattr(agent_types, "StandInFacts")


def test_ac51_the_investigation_is_the_one_of_the_types_module() -> None:
    assert deterministic.Investigation is agent_types.Investigation


# --- AC-52: the core's facts are accepted as they are ---------------------------------------------


def test_ac52_the_core_facts_go_straight_in_and_cause_pending_is_written_undetermined() -> None:
    plan = decide_mini("ORD-0012")
    assert isinstance(plan, ProposalPlan)
    assert plan.facts.cause_code == "CAUSE_PENDING"
    got = stand_in(scope_of("ORD-0012"), OrderId("ORD-0012"), facts_from(plan.facts))
    assert got.result is not None
    assert got.result.primary_cause == "UNDETERMINED"
    assert dumped(got)["primary_cause"] == "UNDETERMINED"


@pytest.mark.parametrize("order_id", sorted(o for o, e in BY_ORDER.items() if e.primary != "NONE"))
def test_ac52_every_mini_decision_goes_in_without_a_conversion(order_id: str) -> None:
    decision = decide_mini(order_id)
    assert isinstance(decision, ProposalPlan | Wait)
    got = stand_in(scope_of(order_id), OrderId(order_id), facts_from(decision.facts))
    assert got.result is not None
    written = (
        "UNDETERMINED" if decision.facts.cause_code == "CAUSE_PENDING" else decision.cause_code
    )
    assert got.result.primary_cause == written


# --- AC-53: what it refuses ----------------------------------------------------------


@pytest.mark.parametrize(
    "amounts",
    [
        {"exposure_vnd": 1.5},
        {"exposure_vnd": True},
        {"action_amount_vnd": False},
        {"unknown_vnd": 5},
        {"exposure_vnd": "5"},
        {"exposure_vnd": None},
        {"exposure_vnd": 5, "total_vnd": 5},
        {"Exposure_vnd": 5},
    ],
)
def test_ac53_an_amount_that_is_not_an_int_or_has_an_unknown_name_is_refused(
    amounts: dict[str, Any],
) -> None:
    with pytest.raises(ValueError):
        stand_in(SCOPE, ORDER, facts_with(amounts=amounts))


@pytest.mark.parametrize(
    "dates",
    [
        {"recheck_date": datetime(2026, 12, 4, 9, 30)},
        {"recheck_date": "2026-12-04"},
        {"unknown_date": date(2026, 12, 4)},
        {"recheck_date": None},
        {"reference_deadline": 20261204},
        {"recheck_date": date(2026, 12, 4), "paid_on": date(2026, 12, 4)},
    ],
)
def test_ac53_a_date_that_is_not_a_date_or_has_an_unknown_name_is_refused(
    dates: dict[str, Any],
) -> None:
    with pytest.raises(ValueError):
        stand_in(SCOPE, ORDER, facts_with(dates=dates))


def test_ac53_an_order_that_is_not_in_the_scope_is_refused() -> None:
    other = "ORD-0001"  # an order of another merchant
    assert OrderId(other) not in SCOPE.orders
    with pytest.raises(ValueError):
        stand_in(SCOPE, OrderId(other), default_facts("COD_NOT_REMITTED"))
    with pytest.raises(ValueError):
        stand_in(SCOPE, OrderId("ORD-9999"), default_facts("COD_NOT_REMITTED"))


@pytest.mark.parametrize("name", AMOUNT_NAMES)
def test_ac53_each_of_the_three_amount_names_is_accepted_alone(name: str) -> None:
    got = stand_in(SCOPE, ORDER, facts_with(amounts={name: 1_000_000}))
    assert got.result is not None


@pytest.mark.parametrize("name", DATE_NAMES)
def test_ac53_each_of_the_two_date_names_is_accepted_alone(name: str) -> None:
    got = stand_in(SCOPE, ORDER, facts_with(dates={name: date(2026, 12, 4)}))
    assert got.result is not None


def test_ac53_a_refusal_is_the_same_whatever_else_is_right() -> None:
    for facts in (
        facts_with(amounts={"exposure_vnd": 5, "action_amount_vnd": 1.5}),
        facts_with(dates={"recheck_date": date(2026, 12, 4), "reference_deadline": datetime.now()}),
    ):
        with pytest.raises(ValueError):
            stand_in(SCOPE, ORDER, facts)


# --- the value it returns ------------------------------------------------------------


def test_the_investigation_is_rules_only_complete_and_carries_no_model_trace() -> None:
    got = stand_in(SCOPE, ORDER, default_facts("COD_NOT_REMITTED"))
    assert got.source is InvestigationSource.DETERMINISTIC
    assert got.status is InvestigationStatus.COMPLETED
    assert got.failure_class is None
    assert got.order_id == ORDER
    assert got.merchant_id == SCOPE.merchant.merchant_id
    assert (got.tier, got.model_asked, got.model_served, got.effort, got.prompt_version) == (
        None,
        None,
        None,
        None,
        None,
    )
    assert got.trace == ()
    assert got.usage == ZERO_USAGE


def test_the_registry_holds_each_reference_of_the_facts_as_a_record_of_its_own() -> None:
    got = stand_in(SCOPE, ORDER, default_facts("COD_NOT_REMITTED"))
    for reference in REFERENCES:
        resolved = got.registry.resolve(reference)
        assert resolved is not None and resolved.field is None, reference
        assert resolved.record.record_id == reference
        assert resolved.record.table == "finding_evidence"
        assert resolved.record.sources == (reference,)
    assert {r.record_id for r in got.registry.records()} >= set(REFERENCES)


def test_a_reference_given_twice_is_one_record_and_not_a_conflict() -> None:
    facts = facts_with(references=("PAY-0043", "ORD-0043", "PAY-0043"))
    got = stand_in(SCOPE, ORDER, facts)
    ids = [r.record_id for r in got.registry.records()]
    assert ids.count("PAY-0043") == 1


def test_the_registry_resolves_what_the_hypotheses_cite_and_nothing_else_of_the_texts() -> None:
    got = stand_in(SCOPE, ORDER, default_facts("COD_NOT_REMITTED"))
    result = dumped(got)
    cited = {
        item
        for hypothesis in result["hypotheses"]
        for item in (*hypothesis["evidence_for"], *hypothesis["evidence_against"])
    }
    assert cited
    for item in cited:
        assert item.startswith("finding.") or got.registry.resolve(item) is not None, item
    for text in texts(result):
        for reference in references_in(text):
            if not reference.startswith("finding."):
                assert got.registry.resolve(reference) is not None, reference


# --- the id and the input hash -------------------------------------------------------


def test_the_input_hash_is_a_sha256_and_the_id_is_built_from_it_by_the_types_module() -> None:
    got = stand_in(SCOPE, ORDER, default_facts("COD_NOT_REMITTED"))
    assert len(got.input_hash) == 64 and HEX.fullmatch(got.input_hash)
    assert got.investigation_id == investigation_id(
        source=InvestigationSource.DETERMINISTIC,
        tier=None,
        model_asked=None,
        effort=None,
        prompt_version=None,
        input_hash=got.input_hash,
        order_id=str(ORDER),
    )
    length = DEFAULT_AGENT_PARAMS.investigation_id_hex_length.value
    assert re.fullmatch(rf"inv-[0-9a-f]{{{length}}}", got.investigation_id)


def canonical_hash(order_id: str, facts: StandInFacts) -> str:
    """The hash of the inputs as canonical JSON: sorted keys, no spaces, characters as they are
    (agent-contracts 7)."""
    payload = {
        "order_id": order_id,
        "cause_code": facts.cause_code,
        "amounts": dict(facts.amounts),
        "dates": {name: day.isoformat() for name, day in facts.dates.items()},
        "references": list(facts.references),
        "components": list(facts.components),
        "recipient": facts.recipient,
    }
    text = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


@pytest.mark.parametrize("code", CODES)
def test_ac101_the_input_hash_is_the_sha256_of_the_canonical_json_of_the_inputs(code: str) -> None:
    facts = default_facts(code)
    assert stand_in(SCOPE, ORDER, facts).input_hash == canonical_hash(str(ORDER), facts)


def test_ac101_the_agent_package_writes_canonical_json_in_one_place() -> None:
    """One helper writes the sorted, compact form for the loop and for the stand-in."""
    canonical_calls = []
    for path in sorted(AGENT_SOURCE.glob("*.py")):
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(node, ast.Call) and any(k.arg == "sort_keys" for k in node.keywords):
                canonical_calls.append(path.name)
    assert len(canonical_calls) == 1, canonical_calls


def test_ac101_canonical_json_keeps_non_ascii_characters_as_they_are() -> None:
    value = {"b": "Quá hạn đ Đ ơ", "a": ["ấ", 1]}
    text = agent_types.canonical_json(value)
    assert text == '{"a":["ấ",1],"b":"Quá hạn đ Đ ơ"}'
    assert "\\u" not in text


def test_equal_facts_give_the_same_hash_and_id_whatever_the_order_of_the_keys() -> None:
    one = facts_with(amounts={"exposure_vnd": 5, "action_amount_vnd": 7, "book_gap_vnd": 3})
    two = facts_with(amounts={"book_gap_vnd": 3, "action_amount_vnd": 7, "exposure_vnd": 5})
    a, b = stand_in(SCOPE, ORDER, one), stand_in(SCOPE, ORDER, two)
    assert a.input_hash == b.input_hash
    assert a.investigation_id == b.investigation_id


@pytest.mark.parametrize(
    "change",
    [
        {
            "cause_code": "PROVIDER_HOLD",
            "components": ("PROVIDE_DOCUMENTS",),
            "recipient": "PROVIDER",
        },
        {"amounts": {"exposure_vnd": 6}},
        {"amounts": {"exposure_vnd": 5, "action_amount_vnd": 7}},
        {"dates": {"recheck_date": date(2026, 12, 5)}},
        {"dates": {"reference_deadline": date(2026, 12, 4)}},
        {"references": ("PAY-0043", "ORD-0043")},
        {"references": ("ORD-0043", "PAY-0043", "SHP-0001")},
        {"components": ("WAIT",), "recipient": "NONE"},
    ],
)
def test_each_fact_changes_the_hash_and_the_id(change: dict[str, Any]) -> None:
    base = stand_in(SCOPE, ORDER, default_facts("COD_NOT_REMITTED"))
    other = stand_in(SCOPE, ORDER, facts_with(**change))
    assert other.input_hash != base.input_hash
    assert other.investigation_id != base.investigation_id


def test_another_order_changes_the_hash_and_the_id() -> None:
    scope = scope_of("ORD-0044")
    plan = default_facts("COD_NOT_REMITTED")
    a = stand_in(SCOPE, ORDER, plan)
    b = stand_in(scope, OrderId("ORD-0044"), plan)
    assert (a.input_hash, a.investigation_id) != (b.input_hash, b.investigation_id)


# --- no template holds a listed phrase or a contact pattern (agent-contracts 7, AC-54, AC-79) ---

LISTS = {
    "loss_words": DEFAULT_AGENT_PARAMS.loss_words.value,
    "collect_words": DEFAULT_AGENT_PARAMS.collect_words.value,
    "provision_words": DEFAULT_AGENT_PARAMS.provision_words.value,
}
CONTACT = [re.compile(p) for p in DEFAULT_AGENT_PARAMS.contact_patterns.value]


def assert_text_is_clear(text: str) -> None:
    """No phrase of any of the three lists, folded, as a whole phrase; no contact pattern on the
    folded text with its references removed."""
    for name, phrases in LISTS.items():
        assert phrases_in(text, phrases) == [], (name, text)
    bare = fold(re.sub(r"\{\{[^{}]*\}\}", "", text))
    for pattern in CONTACT:
        assert pattern.search(bare) is None, (pattern.pattern, text)


@pytest.mark.parametrize("code", CODES)
@pytest.mark.parametrize(("label", "amounts", "dates"), FACTS_VARIANTS)
def test_no_text_of_any_cause_holds_a_listed_phrase_or_a_contact_pattern(
    code: str, label: str, amounts: dict[str, int] | None, dates: dict[str, date] | None
) -> None:
    got = stand_in(SCOPE, ORDER, default_facts(code, amounts=amounts, dates=dates))
    found = list(texts(dumped(got)))
    assert found
    for text in found:
        assert_text_is_clear(text)


@pytest.mark.parametrize("code", CODES)
def test_no_text_of_a_wait_holds_a_listed_phrase_or_a_contact_pattern(code: str) -> None:
    facts = facts_with(
        cause_code=code, components=("WAIT",), recipient=NO_RECIPIENT, amounts={}, dates={}
    )
    for text in texts(dumped(stand_in(SCOPE, ORDER, facts))):
        assert_text_is_clear(text)


@pytest.mark.parametrize(
    "components", [("LINK_CORRECTION", "BOOK_CORRECTION"), ("LINK_CORRECTION",)]
)
def test_no_text_after_a_determination_holds_a_listed_phrase(components: tuple[str, ...]) -> None:
    facts = StandInFacts("ORDER_MAPPING_ERROR", {}, {}, REFERENCES, components, "INTERNAL")
    for text in texts(dumped(stand_in(SCOPE, ORDER, facts))):
        assert_text_is_clear(text)


def test_a_chargeback_names_the_dispute_and_the_book_entry_and_no_provision() -> None:
    facts = default_facts("CHARGEBACK")
    assert facts.components == ("DISPUTE_CHARGEBACK", "BOOK_CORRECTION")
    got = stand_in(SCOPE, ORDER, facts)
    for text in texts(dumped(got)):
        assert phrases_in(text, LISTS["provision_words"]) == [], text


@pytest.mark.parametrize("order_id", sorted(o for o, e in BY_ORDER.items() if e.primary != "NONE"))
def test_no_text_for_a_mini_decision_holds_a_listed_phrase_or_a_contact_pattern(
    order_id: str,
) -> None:
    decision = decide_mini(order_id)
    assert isinstance(decision, ProposalPlan | Wait)
    got = stand_in(scope_of(order_id), OrderId(order_id), facts_from(decision.facts))
    for text in texts(dumped(got)):
        assert_text_is_clear(text)


# --- every text is written in the characters a message needs (AC-100) ---------------------------


def allowed_character(ch: str) -> bool:
    """The checker's own rule for one character, so that the stand-in is held to exactly what the
    checker lets through."""
    return _allowed_character(ch)


def test_the_character_set_of_this_file_does_refuse_what_it_should() -> None:
    # compatibility letters: a digraph capital and a ligature
    assert not any(allowed_character(chr(code)) for code in (0x1C5, 0x133, 0x17F))
    # signs and look-alikes; the last character of the string is the no-break space, the one space
    # besides the plain space that the checker allows
    signs = "".join(chr(code) for code in (0xD7, 0xF7, 0x34F, 0x43E, 0x200B, 0x2192, 0x9, 0xA0))
    assert not any(allowed_character(ch) for ch in signs[:-1])
    assert allowed_character(signs[-1]) and ord(signs[-1]) == 0xA0
    allowed = "aZ9 .,\nđĐơưếỹ" + chr(0x2019) + chr(0x2026) + " "
    assert all(allowed_character(ch) for ch in allowed)


def assert_characters_are_allowed(text: str) -> None:
    found = unicodedata.normalize("NFC", text)
    stray = sorted({f"U+{ord(ch):04X}" for ch in found if not allowed_character(ch)})
    assert stray == [], (stray, text)


@pytest.mark.parametrize("code", CODES)
@pytest.mark.parametrize(("label", "amounts", "dates"), FACTS_VARIANTS)
def test_ac100_every_text_of_every_cause_is_written_in_allowed_characters_only(
    code: str, label: str, amounts: dict[str, int] | None, dates: dict[str, date] | None
) -> None:
    got = stand_in(SCOPE, ORDER, default_facts(code, amounts=amounts, dates=dates))
    found = list(texts(dumped(got)))
    assert found
    for text in found:
        assert_characters_are_allowed(text)


@pytest.mark.parametrize("order_id", sorted(o for o, e in BY_ORDER.items() if e.primary != "NONE"))
def test_ac100_every_text_for_a_mini_decision_is_written_in_allowed_characters_only(
    order_id: str,
) -> None:
    decision = decide_mini(order_id)
    assert isinstance(decision, ProposalPlan | Wait)
    got = stand_in(scope_of(order_id), OrderId(order_id), facts_from(decision.facts))
    for text in texts(dumped(got)):
        assert_characters_are_allowed(text)


def test_the_phrase_check_of_this_file_does_catch_a_listed_phrase() -> None:
    """The check above is not vacuous: each list and the contact patterns catch a sentence."""
    for sentence in ("The sale is overdue.", "Ask the buyer to pay again.", "A provision is set."):
        with pytest.raises(AssertionError):
            assert_text_is_clear(sentence)
    with pytest.raises(AssertionError):
        assert_text_is_clear("Write to a@b.vn")


def test_an_unreferenced_transfer_reads_as_such_and_states_no_zero_difference() -> None:
    facts = default_facts(
        "TRANSFER_UNMATCHED", amounts={"exposure_vnd": 0, "book_gap_vnd": 320_000}
    )
    explanation = dumped(stand_in(SCOPE, ORDER, facts))["explanation"]
    assert explanation["vi"].startswith(
        "Khách đã chuyển khoản nhưng nội dung chuyển không ghi mã đơn. Bộ quy tắc đã gắn khoản "
        "này vào đơn theo số tiền và ngày; sổ sách chưa ghi nhận."
    )
    for text in explanation.values():
        assert "finding.exposure_vnd" not in text
        assert "finding.book_gap_vnd" in text
