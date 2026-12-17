"""The fact registry (agent-contracts 3.1): a reference resolves from what was
registered and never from the shape of an identifier (a record id may itself contain a dot, as
`calc.ORD-00047` does), values are typed, a second registration never overwrites the first, and
no value is a list."""

import functools
import re
from collections.abc import Iterator, Mapping
from datetime import date, datetime
from typing import Any

import pytest

from mra.agent.schema import COMPUTED_PREFIXES, REFERENCE_IN_TEXT, TOKEN, validate_result
from mra.agent.schema import RECORD_ID_MAX as SCHEMA_RECORD_ID_MAX
from mra.agent.tools import MerchantToolbox
from mra.agent.types import (
    FactEntry,
    FactRegistry,
    RecordEntry,
    RegistryConflict,
    Resolved,
    ValueType,
)
from mra.core.params import DEFAULT_PARAMS
from mra.core.scope import MerchantScope
from tests.agent.loop_support import ORDER, catalogue_codes, result_json
from tests.agent.loop_support import scope as loop_scope
from tests.agent.tool_support import (
    RECORD_ID_MAX,
    REFERENCE_MAX,
    longest_computed_prefix,
)
from tests.core.causes_support import mini_dataset

ID_MAX = DEFAULT_PARAMS.identifier_max_length.value
# agent-contracts 3.1: a computed record id joins a prefix and two identifiers; a reference adds a
# field name (the longest of both is read from the tools, in `tool_support`)


def calc_registry() -> FactRegistry:
    """The example of agent-contracts 3.1: a computed block named after an order, and a payment."""
    reg = FactRegistry()
    reg.add_record("calc.ORD-00047", "computed", ("ORD-00047",))
    reg.add_field("calc.ORD-00047", "contractual_net_vnd", 264_650, ValueType.VND)
    reg.add_record("PAY-1", "payments", ("PAY-1",))
    reg.add_field("PAY-1", "provider_code", "CARD", ValueType.CODE)
    return reg


# --- resolution (agent-contracts 3.1: the whole id first, then the last dot) ---------------------


def test_ac16_a_reference_to_a_field_of_a_dotted_record_id_resolves_to_that_field() -> None:
    resolved = calc_registry().resolve("calc.ORD-00047.contractual_net_vnd")
    assert resolved is not None
    assert resolved.record.record_id == "calc.ORD-00047"
    assert resolved.field is not None
    assert resolved.field.field == "contractual_net_vnd"
    assert resolved.field.value == 264_650
    assert resolved.field.value_type is ValueType.VND


def test_ac16_a_reference_to_a_dotted_record_id_resolves_to_the_record_alone() -> None:
    resolved = calc_registry().resolve("calc.ORD-00047")
    assert resolved is not None
    assert resolved.record.record_id == "calc.ORD-00047"
    assert resolved.record.table == "computed"
    assert resolved.record.sources == ("ORD-00047",)
    assert resolved.field is None


def test_ac16_a_plain_record_and_its_field_resolve() -> None:
    reg = calc_registry()
    record = reg.resolve("PAY-1")
    field = reg.resolve("PAY-1.provider_code")
    assert record is not None and record.field is None
    assert field is not None and field.field is not None
    assert field.field.value == "CARD"


@pytest.mark.parametrize(
    "reference",
    [
        "PAY-1.amount_vnd",  # the record exists, the field was never registered
        "ORD-9",  # nothing of that name
        "ORD-9.order_id",
        "calc.ORD-00047.",  # a field name of no characters
        ".x",  # a record id of no characters
        ".",
        "",
        "calc",  # a prefix of a registered id is not a record
        "calc.ORD-00047.contractual_net_vnd.extra",
        "calc.ORD-00047.missing",
        "CALC.ORD-00047",  # identifiers are not folded
        "calc.ORD-00047 ",
        " PAY-1",
        "PAY-1.provider_code.",
    ],
)
def test_ac16_a_reference_to_something_not_registered_resolves_to_none(reference: str) -> None:
    assert calc_registry().resolve(reference) is None


def test_ac16_resolving_changes_nothing() -> None:
    reg = calc_registry()
    before = (reg.records(), reg.fields())
    for reference in ("PAY-1", "PAY-1.provider_code", "ORD-9", "calc.ORD-00047.x"):
        reg.resolve(reference)
    assert (reg.records(), reg.fields()) == before


def test_ac16_a_record_id_without_a_hyphen_and_one_with_several_dots_resolve_the_same_way() -> None:
    reg = FactRegistry()
    reg.add_record("plain", "t", ("plain",))
    reg.add_field("plain", "f", 1, ValueType.INT)
    reg.add_record("a.b.c.d", "t", ("a",))
    reg.add_field("a.b.c.d", "x", 2, ValueType.INT)
    for record_id, field, value in (("plain", "f", 1), ("a.b.c.d", "x", 2)):
        whole = reg.resolve(record_id)
        part = reg.resolve(f"{record_id}.{field}")
        assert whole is not None and whole.record.record_id == record_id and whole.field is None
        assert part is not None and part.record.record_id == record_id
        assert part.field is not None and part.field.value == value
    assert reg.resolve("a.b.c") is None
    assert reg.resolve("a.b.c.d.y") is None
    assert reg.resolve("a.b.c.x") is None


def test_ac16_a_registered_record_id_wins_over_a_field_of_a_shorter_record() -> None:
    reg = FactRegistry()
    reg.add_record("X", "t", ("X",))
    reg.add_field("X", "amount_vnd", 5, ValueType.VND)
    reg.add_record("X.amount_vnd", "t", ("X",))
    reg.add_field("X.amount_vnd", "other", 6, ValueType.INT)
    whole = reg.resolve("X.amount_vnd")
    assert whole is not None
    assert whole.record.record_id == "X.amount_vnd"
    assert whole.field is None
    deeper = reg.resolve("X.amount_vnd.other")
    assert deeper is not None and deeper.field is not None and deeper.field.value == 6


def test_ac16_a_field_is_found_under_the_longest_registered_record_not_the_first_dot() -> None:
    reg = FactRegistry()
    reg.add_record("a", "t", ("a",))
    reg.add_field("a", "b", 1, ValueType.INT)
    reg.add_record("a.b", "t", ("a",))
    reg.add_field("a.b", "c", 2, ValueType.INT)
    deeper = reg.resolve("a.b.c")
    assert deeper is not None and deeper.record.record_id == "a.b"
    assert deeper.field is not None and deeper.field.value == 2
    shorter = reg.resolve("a.b")
    assert shorter is not None and shorter.record.record_id == "a.b" and shorter.field is None


def test_ac16_resolution_does_not_depend_on_the_look_of_the_id() -> None:
    odd = ["ORD-0001", "x", "A:B", "1.2.3", "calc.price.ORD-1.K-1", "_", "a" * RECORD_ID_MAX]
    reg = FactRegistry()
    for index, record_id in enumerate(odd):
        reg.add_record(record_id, "t", (f"s{index}",))
        reg.add_field(record_id, "v", index, ValueType.INT)
    for index, record_id in enumerate(odd):
        record = reg.resolve(record_id)
        field = reg.resolve(f"{record_id}.v")
        assert record is not None and record.record.record_id == record_id
        assert field is not None and field.field is not None and field.field.value == index
    assert reg.resolve("ORD-0002") is None
    assert reg.resolve("ORD-0001.w") is None


def test_ac16_the_resolved_value_holds_the_entries_as_registered() -> None:
    reg = FactRegistry()
    reg.add_record("R-1", "payments", ("P-1", "P-2"))
    reg.add_field("R-1", "payment_id", "P-1", ValueType.ID, names_record=True)
    reg.add_field("R-1", "net", 7, ValueType.VND, labels=("ASSUMED_CARD_RAIL", "PROJECTION"))
    resolved = reg.resolve("R-1.payment_id")
    assert isinstance(resolved, Resolved)
    assert resolved.record == RecordEntry(record_id="R-1", table="payments", sources=("P-1", "P-2"))
    assert resolved.field == FactEntry(
        record_id="R-1",
        field="payment_id",
        value="P-1",
        value_type=ValueType.ID,
        names_record=True,
        labels=(),
    )
    labelled = reg.resolve("R-1.net")
    assert labelled is not None and labelled.field is not None
    assert labelled.field.labels == ("ASSUMED_CARD_RAIL", "PROJECTION")
    assert labelled.field.names_record is False


# --- typed values, no overwrite (agent-contracts 3.1) ---------------------------------------------

ACCEPTED: list[tuple[ValueType, Any]] = [
    (ValueType.VND, 0),
    (ValueType.VND, 264_650),
    (ValueType.VND, -5_000),
    (ValueType.INT, 3),
    (ValueType.BPS, 150),
    (ValueType.BOOL, True),
    (ValueType.BOOL, False),
    (ValueType.DATE, "2026-09-08"),
    (ValueType.DATETIME, "2026-09-08T10:30:00+07:00"),
    (ValueType.DATETIME, "2026-09-08T10:30:00"),
    (ValueType.CODE, "COD_NOT_REMITTED"),
    (ValueType.CODE, "c" * ID_MAX),
    (ValueType.ID, "ORD-1.2:3_4"),
    (ValueType.ID, "i" * ID_MAX),
]

REFUSED: list[tuple[ValueType, Any]] = [
    (ValueType.VND, 1.5),
    (ValueType.VND, True),
    (ValueType.VND, "12"),
    (ValueType.VND, None),
    (ValueType.INT, 2.0),
    (ValueType.INT, False),
    (ValueType.BPS, 1.5),
    (ValueType.BPS, True),
    (ValueType.BOOL, 1),
    (ValueType.BOOL, 0),
    (ValueType.BOOL, "true"),
    (ValueType.DATE, "20260908"),
    (ValueType.DATE, "2026-W37-2"),
    (ValueType.DATE, "2026-9-8"),
    (ValueType.DATE, "2026-02-30"),
    (ValueType.DATE, "2026-09-08T00:00"),
    (ValueType.DATE, ""),
    (ValueType.DATE, 20_260_908),
    (ValueType.DATE, date(2026, 9, 8)),
    (ValueType.DATETIME, "not a time"),
    (ValueType.DATETIME, ""),
    (ValueType.DATETIME, 5),
    (ValueType.DATETIME, datetime(2026, 9, 8, 10, 30)),
    (ValueType.CODE, ""),
    (ValueType.CODE, "a b"),
    (ValueType.CODE, "c" * (ID_MAX + 1)),
    (ValueType.CODE, "x\ny"),
    (ValueType.CODE, "{{x}}"),
    (ValueType.CODE, "é"),
    (ValueType.CODE, 5),
    (ValueType.ID, ""),
    (ValueType.ID, "a b"),
    (ValueType.ID, "i" * (ID_MAX + 1)),
    (ValueType.ID, "x\ny"),
    (ValueType.ID, "a/b"),
    (ValueType.ID, 5),
]


def fresh() -> FactRegistry:
    reg = FactRegistry()
    reg.add_record("R", "t", ("R",))
    return reg


@pytest.mark.parametrize(("value_type", "value"), ACCEPTED, ids=lambda v: repr(v)[:30])
def test_ac17_a_value_that_fits_its_type_is_registered_as_given(
    value_type: ValueType, value: Any
) -> None:
    reg = fresh()
    reg.add_field("R", "f", value, value_type)
    resolved = reg.resolve("R.f")
    assert resolved is not None and resolved.field is not None
    assert resolved.field.value == value
    assert type(resolved.field.value) is type(value)
    assert resolved.field.value_type is value_type


@pytest.mark.parametrize(("value_type", "value"), REFUSED, ids=lambda v: repr(v)[:30])
def test_ac17_a_value_that_does_not_fit_its_type_is_refused_and_nothing_is_registered(
    value_type: ValueType, value: Any
) -> None:
    reg = fresh()
    with pytest.raises((ValueError, TypeError)):
        reg.add_field("R", "f", value, value_type)
    assert reg.fields() == ()
    assert reg.resolve("R.f") is None


def test_ac17_a_type_outside_the_eight_is_refused() -> None:
    assert len(ValueType) == 8
    assert {t.value for t in ValueType} == {
        "vnd",
        "date",
        "datetime",
        "int",
        "bps",
        "code",
        "bool",
        "id",
    }
    reg = fresh()
    for outside in ("money", "float", "list", "", None):
        with pytest.raises((ValueError, TypeError)):
            reg.add_field("R", "f", 1, outside)  # type: ignore[arg-type]
    assert reg.fields() == ()


@pytest.mark.parametrize("name", ["contractual_net_vnd", "a", "x" * ID_MAX, "f1_2", "0"])
def test_ac17_a_field_name_of_lower_case_letters_digits_and_underscores_is_accepted(
    name: str,
) -> None:
    reg = fresh()
    reg.add_field("R", name, 1, ValueType.INT)
    assert reg.resolve(f"R.{name}") is not None


@pytest.mark.parametrize(
    "name", ["a.b", ".", "", "Upper", "x" * (ID_MAX + 1), "has space", "dash-ed", "é", "a\nb"]
)
def test_ac17_a_field_name_with_a_dot_or_outside_the_set_is_refused(name: str) -> None:
    reg = fresh()
    with pytest.raises((ValueError, TypeError)):
        reg.add_field("R", name, 1, ValueType.INT)
    assert reg.fields() == ()


def test_ac17_a_field_of_a_record_that_was_never_added_is_refused() -> None:
    reg = FactRegistry()
    with pytest.raises((ValueError, KeyError)):
        reg.add_field("NOPE", "f", 1, ValueType.INT)
    assert reg.fields() == ()
    assert reg.records() == ()


@pytest.mark.parametrize(
    "record_id",
    ["ORD-1", "calc.ORD-00047", "a", "price.ORD-1.K-1", "a" * RECORD_ID_MAX, "A:1_2.3-4"],
)
def test_ac17_a_record_id_of_tokens_up_to_the_longest_computed_id_is_accepted(
    record_id: str,
) -> None:
    reg = FactRegistry()
    reg.add_record(record_id, "t", (record_id,))
    assert [r.record_id for r in reg.records()] == [record_id]


@pytest.mark.parametrize(
    "record_id",
    ["", "a b", "a" * (REFERENCE_MAX + 1), "x\ny", "{{a}}", "é", "a/b", "a<b"],
)
def test_ac17_a_record_id_that_is_not_a_token_run_or_is_longer_than_a_reference_is_refused(
    record_id: str,
) -> None:
    reg = FactRegistry()
    with pytest.raises((ValueError, TypeError)):
        reg.add_record(record_id, "t", ("s",))
    assert reg.records() == ()


def test_ac17_the_record_id_limit_is_two_identifiers_and_a_dot_not_one_identifier() -> None:
    assert re.fullmatch(f"{TOKEN}{{1,{REFERENCE_MAX}}}", "a" * (ID_MAX + 1))
    reg = FactRegistry()
    reg.add_record("a" * ID_MAX + "." + "b" * ID_MAX, "t", ("s",))
    assert len(reg.records()) == 1


def test_ac17_a_second_registration_of_a_field_with_another_value_is_a_conflict() -> None:
    reg = fresh()
    reg.add_field("R", "f", 1, ValueType.VND)
    with pytest.raises(RegistryConflict):
        reg.add_field("R", "f", 2, ValueType.VND)
    resolved = reg.resolve("R.f")
    assert resolved is not None and resolved.field is not None
    assert resolved.field.value == 1


@pytest.mark.parametrize(
    ("second", "kwargs"),
    [
        (1, {"labels": ("PROJECTION",)}),
        (1, {"names_record": True}),
        (1, {"labels": ("A",), "names_record": True}),
    ],
)
def test_ac17_a_second_registration_with_other_labels_or_flag_is_a_conflict(
    second: int, kwargs: dict[str, Any]
) -> None:
    reg = fresh()
    reg.add_field("R", "f", 1, ValueType.VND)
    with pytest.raises(RegistryConflict):
        reg.add_field("R", "f", second, ValueType.VND, **kwargs)
    first = reg.resolve("R.f")
    assert first is not None and first.field is not None
    assert first.field.labels == () and first.field.names_record is False


def test_ac17_a_second_registration_with_another_type_is_a_conflict() -> None:
    reg = fresh()
    reg.add_field("R", "f", 1, ValueType.INT)
    with pytest.raises(RegistryConflict):
        reg.add_field("R", "f", 1, ValueType.VND)


def test_ac17_the_same_field_with_other_labels_than_a_labelled_one_is_a_conflict() -> None:
    reg = fresh()
    reg.add_field("R", "f", 1, ValueType.VND, labels=("ASSUMED_CARD_RAIL",))
    with pytest.raises(RegistryConflict):
        reg.add_field("R", "f", 1, ValueType.VND)
    with pytest.raises(RegistryConflict):
        reg.add_field("R", "f", 1, ValueType.VND, labels=("PROJECTION",))


def test_ac17_a_registration_twice_with_the_same_content_changes_nothing() -> None:
    reg = fresh()
    reg.add_field("R", "f", 1, ValueType.VND, labels=("ASSUMED_CARD_RAIL",), names_record=False)
    before = (reg.records(), reg.fields())
    reg.add_record("R", "t", ("R",))
    reg.add_field("R", "f", 1, ValueType.VND, labels=("ASSUMED_CARD_RAIL",), names_record=False)
    assert (reg.records(), reg.fields()) == before
    assert len(reg.records()) == 1 and len(reg.fields()) == 1


def test_ac17_a_record_added_again_with_another_table_or_other_sources_is_a_conflict() -> None:
    reg = FactRegistry()
    reg.add_record("R", "orders", ("O-1",))
    with pytest.raises(RegistryConflict):
        reg.add_record("R", "payments", ("O-1",))
    with pytest.raises(RegistryConflict):
        reg.add_record("R", "orders", ("O-2",))
    with pytest.raises(RegistryConflict):
        reg.add_record("R", "orders", ("O-1", "O-2"))
    (only,) = reg.records()
    assert (only.table, only.sources) == ("orders", ("O-1",))


def test_ac17_a_registry_conflict_is_a_value_error() -> None:
    assert issubclass(RegistryConflict, ValueError)


def test_ac17_the_registry_hands_out_tuples_of_frozen_entries() -> None:
    reg = calc_registry()
    records, fields = reg.records(), reg.fields()
    assert isinstance(records, tuple) and isinstance(fields, tuple)
    before = (records, fields)
    with pytest.raises(TypeError):
        records[0] = records[1]  # type: ignore[index]
    with pytest.raises(TypeError):
        fields[0] = fields[1]  # type: ignore[index]
    with pytest.raises(AttributeError):
        records[0].table = "other"  # type: ignore[misc]
    with pytest.raises(AttributeError):
        fields[0].value = 0  # type: ignore[misc]
    assert isinstance(records[0].sources, tuple)
    assert isinstance(fields[0].labels, tuple)
    assert (reg.records(), reg.fields()) == before


def test_ac17_records_are_sorted_by_id_and_fields_by_record_then_field() -> None:
    reg = FactRegistry()
    for record_id in ("b", "a.b", "a", "c"):
        reg.add_record(record_id, "t", (record_id,))
    for record_id, name in (("c", "z"), ("a", "y"), ("a", "x"), ("b", "m"), ("a.b", "k")):
        reg.add_field(record_id, name, 1, ValueType.INT)
    assert [r.record_id for r in reg.records()] == ["a", "a.b", "b", "c"]
    assert [(f.record_id, f.field) for f in reg.fields()] == [
        ("a", "x"),
        ("a", "y"),
        ("a.b", "k"),
        ("b", "m"),
        ("c", "z"),
    ]


def test_ac17_a_new_registry_is_empty() -> None:
    reg = FactRegistry()
    assert reg.records() == () and reg.fields() == ()


def test_ac17_registries_are_equal_by_content_whatever_the_order_of_adding() -> None:
    one = FactRegistry()
    one.add_record("a", "t", ("a",))
    one.add_record("b", "t", ("b",))
    one.add_field("a", "f", 1, ValueType.INT)
    one.add_field("b", "g", "X", ValueType.CODE, labels=("L",))
    two = FactRegistry()
    two.add_record("b", "t", ("b",))
    two.add_field("b", "g", "X", ValueType.CODE, labels=("L",))
    two.add_record("a", "t", ("a",))
    two.add_field("a", "f", 1, ValueType.INT)
    assert one == two
    two.add_record("c", "t", ("c",))
    assert one != two


@pytest.mark.parametrize("change", ["value", "label", "type", "table", "source", "flag"])
def test_ac17_registries_that_differ_in_one_part_are_not_equal(change: str) -> None:
    def build(**override: Any) -> FactRegistry:
        parts: dict[str, Any] = {
            "value": 1,
            "labels": (),
            "type": ValueType.INT,
            "table": "t",
            "sources": ("s",),
            "flag": False,
        }
        parts.update(override)
        reg = FactRegistry()
        reg.add_record("R", parts["table"], parts["sources"])
        reg.add_field(
            "R",
            "f",
            parts["value"],
            parts["type"],
            labels=parts["labels"],
            names_record=parts["flag"],
        )
        return reg

    others: dict[str, dict[str, Any]] = {
        "value": {"value": 2},
        "label": {"labels": ("L",)},
        "type": {"type": ValueType.VND},
        "table": {"table": "u"},
        "source": {"sources": ("s", "s2")},
        "flag": {"flag": True},
    }
    assert build() == build()
    assert build() != build(**others[change])


def test_ac17_a_registry_is_not_equal_to_something_that_is_not_a_registry() -> None:
    assert FactRegistry() != 5
    assert FactRegistry() != ()


# --- no list is ever a value (agent-contracts 3.1) ------------------------------------------------


@pytest.mark.parametrize("value_type", list(ValueType))
@pytest.mark.parametrize("value", [["a", "b"], ("a", "b"), [], [1, 2], {"a": 1}, {"a"}])
def test_ac18_a_list_tuple_or_mapping_is_refused_for_every_type(
    value_type: ValueType, value: Any
) -> None:
    reg = fresh()
    with pytest.raises((ValueError, TypeError)):
        reg.add_field("R", "f", value, value_type)
    assert reg.fields() == ()


def mini_scopes() -> list[MerchantScope]:
    dataset = mini_dataset()
    return [dataset.scope(m) for m in sorted(dataset.merchant_ids())]


@functools.cache
def tool_runs() -> tuple[tuple[str, FactRegistry, dict[str, Any]], ...]:
    return tuple(generate_tool_runs())


def generate_tool_runs() -> Iterator[tuple[str, FactRegistry, dict[str, Any]]]:
    """Every tool on the mini data, each call on a toolbox of its own: what one toolbox holds
    after several orders is the tools' business (design 4.3), not the registry's."""
    for scope in mini_scopes():
        for order_id in sorted(scope.orders):
            for tool in ("get_order_dossier", "compare_contract_rows", "get_journal"):
                toolbox = MerchantToolbox(scope)
                output = toolbox.call(tool, {"order_id": order_id})
                yield tool, toolbox.registry, output
        for day in scope.cash_days:
            toolbox = MerchantToolbox(scope)
            arguments = {"business_date": day.business_date.isoformat()}
            yield (
                "get_cash_drawer_day",
                toolbox.registry,
                toolbox.call("get_cash_drawer_day", arguments),
            )
        toolbox = MerchantToolbox(scope)
        yield (
            "search_orders",
            toolbox.registry,
            toolbox.call(
                "search_orders",
                {"amount_vnd": None, "date_from": None, "date_to": None, "payment_state": "ANY"},
            ),
        )
        toolbox = MerchantToolbox(scope)
        yield (
            "list_unlinked_bank_lines",
            toolbox.registry,
            toolbox.call(
                "list_unlinked_bank_lines",
                {
                    "date_from": "2026-09-01",
                    "date_to": "2026-12-02",
                    "direction": "ANY",
                    "amount_vnd": None,
                },
            ),
        )


def fits_its_type(entry: FactEntry) -> bool:
    """The type rules of agent-contracts 3.1, written again here and not read from the registry."""
    value, kind = entry.value, entry.value_type
    if kind in (ValueType.VND, ValueType.INT, ValueType.BPS):
        return type(value) is int
    if kind is ValueType.BOOL:
        return type(value) is bool
    if not isinstance(value, str):
        return False
    if kind is ValueType.DATE:
        return date.fromisoformat(value).isoformat() == value
    if kind is ValueType.DATETIME:
        datetime.fromisoformat(value)
        return True
    return re.fullmatch(f"{TOKEN}{{1,{ID_MAX}}}", value) is not None


def test_ac18_no_value_a_tool_registers_is_a_list_and_every_value_fits_its_type() -> None:
    runs = tool_runs()
    entries = [entry for _, reg, _ in runs for entry in reg.fields()]
    assert len(entries) > 100, "the tools registered almost nothing: the check would be vacuous"
    assert any(e.value_type is ValueType.VND for e in entries)
    assert any(e.value_type is ValueType.DATE for e in entries)
    wrong = [
        (e.record_id, e.field, e.value_type, repr(e.value)[:40])
        for e in entries
        if not fits_its_type(e)
    ]
    assert wrong == []
    for entry in entries:
        assert type(entry.value) in (int, str, bool)
        assert isinstance(entry.labels, tuple)
        assert all(isinstance(label, str) for label in entry.labels)


def longest_references() -> list[str]:
    """The `price` and the `link_conflict` references of an order, a contract row and a payment
    whose identifiers are each as long as the limit allows, ending in a field name as long."""
    order, contract, payment, name = (c * ID_MAX for c in "ocpf")
    return [f"price.{order}.{contract}.{name}", f"link_conflict.{order}.{payment}.{name}"]


def test_ac12_the_longest_reference_a_tool_builds_is_as_long_as_the_bound() -> None:
    assert longest_computed_prefix() >= len("link_conflict")
    assert max(len(r) for r in longest_references()) == REFERENCE_MAX
    assert REFERENCE_MAX > 2 * ID_MAX + 1


@pytest.mark.parametrize("reference", longest_references())
def test_ac12_a_price_or_link_conflict_reference_of_the_longest_ids_registers_and_resolves(
    reference: str,
) -> None:
    record_id, field_name = reference.rsplit(".", 1)
    reg = FactRegistry()
    reg.add_record(record_id, "computed", (record_id.split(".")[1],))
    reg.add_field(record_id, field_name, 7, ValueType.INT)
    resolved = reg.resolve(reference)
    assert resolved is not None and resolved.field is not None
    assert resolved.record.record_id == record_id and resolved.field.field == field_name
    assert reg.resolve(record_id) is not None


@pytest.mark.parametrize("reference", longest_references())
def test_ac12_a_reference_of_the_longest_ids_validates_in_a_result_and_in_a_text(
    reference: str,
) -> None:
    body = result_json()
    body["hypotheses"][0]["evidence_for"] = [reference, f"{ORDER}.order_id"]
    body["explanation"]["en"] = "Order {{" + f"{ORDER}.order_id" + "}} and {{" + reference + "}}."
    validate_result(body, catalogue_codes(loop_scope()))
    assert REFERENCE_IN_TEXT.findall(body["explanation"]["en"])[-1] == reference


def test_ac12_a_reference_one_character_over_the_bound_is_still_refused() -> None:
    body = result_json()
    body["hypotheses"][0]["evidence_for"] = ["r" * (REFERENCE_MAX + 1), f"{ORDER}.order_id"]
    with pytest.raises(ValueError):
        validate_result(body, catalogue_codes(loop_scope()))
    assert REFERENCE_IN_TEXT.findall("{{" + "r" * (REFERENCE_MAX + 1) + "}}") == []


def test_ac16_every_record_a_tool_returns_resolves_in_the_registry_by_its_id() -> None:
    returned = 0
    for tool, reg, output in tool_runs():
        for block in (*output.get("records", ()), *output.get("computed", ())):
            resolved = reg.resolve(block["id"])
            assert resolved is not None, (tool, block["id"])
            assert resolved.record.record_id == block["id"]
            assert resolved.field is None
            returned += 1
    assert returned > 100


def test_ac12_the_computed_prefixes_are_the_prefixes_the_tools_register_over_the_mini_set() -> None:
    registered = {
        block["id"].split(".")[0]
        for _, _, output in tool_runs()
        for block in output.get("computed", ())
    }
    assert registered, "no computed block was built"
    assert isinstance(COMPUTED_PREFIXES, Mapping)
    assert set(COMPUTED_PREFIXES) == registered
    # the number of identifiers after the prefix, as the tools build it, for each prefix
    counts: dict[str, set[int]] = {}
    for _, _, output in tool_runs():
        for block in output.get("computed", ()):
            prefix, *identifiers = block["id"].split(".")
            counts.setdefault(prefix, set()).add(len(identifiers))
    assert {prefix: sorted(found) for prefix, found in counts.items() if len(found) > 1} == {}
    assert dict(COMPUTED_PREFIXES) == {prefix: found.pop() for prefix, found in counts.items()}
    assert COMPUTED_PREFIXES["price"] == 2
    assert COMPUTED_PREFIXES["link_conflict"] == 2
    assert COMPUTED_PREFIXES["cash_day_orders"] == 1


def test_ac12_the_longest_record_id_bound_is_the_longest_prefix_with_its_identifiers() -> None:
    longest = max(len(prefix) + count * (1 + ID_MAX) for prefix, count in COMPUTED_PREFIXES.items())
    assert longest == SCHEMA_RECORD_ID_MAX
    ids = [block["id"] for _, _, output in tool_runs() for block in output.get("computed", ())]
    assert ids
    for record_id in ids:
        prefix, *identifiers = record_id.split(".")
        assert len(prefix) + len(identifiers) * (1 + ID_MAX) <= SCHEMA_RECORD_ID_MAX, record_id


def test_ac16_every_field_a_tool_registered_resolves_through_its_own_reference() -> None:
    checked = 0
    for tool, reg, _ in tool_runs():
        for entry in reg.fields():
            resolved = reg.resolve(f"{entry.record_id}.{entry.field}")
            assert resolved is not None, (tool, entry.record_id, entry.field)
            assert resolved.field == entry
            assert resolved.record.record_id == entry.record_id
            checked += 1
    assert checked > 100
