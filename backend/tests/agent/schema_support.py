"""The investigation output schema as agent-contracts section 4 writes it, read out of the document,
and a small validator for the constructs that block uses: object, required, additionalProperties
false, array, string, boolean, enum, anyOf, null and `$ref`. Also the helpers that read the texts of
a result and the references inside them."""

import json
import re
from collections.abc import Iterator, Mapping
from pathlib import Path
from typing import Any

CONTRACTS = Path(__file__).resolve().parents[3] / "docs" / "proposal" / "agent-contracts.md"

KNOWN_KEYWORDS = {
    "type",
    "properties",
    "required",
    "additionalProperties",
    "items",
    "enum",
    "anyOf",
    "$ref",
    "$defs",
}
REFERENCE = re.compile(r"\{\{([^{}]*)\}\}")
FINDING_REFERENCES = {
    "finding.exposure_vnd",
    "finding.action_amount_vnd",
    "finding.book_gap_vnd",
    "finding.recheck_date",
    "finding.reference_deadline",
}


def document_schema() -> dict[str, Any]:
    """The first JSON block of section 4 of the agent contracts."""
    text = CONTRACTS.read_text(encoding="utf-8")
    start = text.index("## 4. Output of an investigation")
    end = text.index("\n## 5.", start)
    match = re.search(r"```json\n(.*?)\n```", text[start:end], re.S)
    assert match is not None, "no JSON block in section 4"
    schema: dict[str, Any] = json.loads(match.group(1))
    return schema


def validate(value: object, schema: Mapping[str, Any], root: Mapping[str, Any]) -> list[str]:
    """The reasons `value` does not fit `schema`; an empty list when it fits."""
    return _check(value, schema, root, "$")


def _check(
    value: object, schema: Mapping[str, Any], root: Mapping[str, Any], path: str
) -> list[str]:
    unknown = set(schema) - KNOWN_KEYWORDS
    assert not unknown, f"the validator does not know {sorted(unknown)}"
    if "$ref" in schema:
        node: Any = root
        for part in str(schema["$ref"]).removeprefix("#/").split("/"):
            node = node[part]
        return _check(value, node, root, path)
    if "anyOf" in schema:
        if any(not _check(value, option, root, path) for option in schema["anyOf"]):
            return []
        return [f"{path}: fits none of the alternatives"]
    errors: list[str] = []
    kind = schema.get("type")
    if kind == "object":
        if not isinstance(value, Mapping):
            return [f"{path}: not an object"]
        properties: Mapping[str, Any] = schema.get("properties", {})
        errors += [
            f"{path}.{name}: missing" for name in schema.get("required", []) if name not in value
        ]
        if schema.get("additionalProperties") is False:
            errors += [f"{path}.{name}: not allowed" for name in value if name not in properties]
        for name, item in value.items():
            if name in properties:
                errors += _check(item, properties[name], root, f"{path}.{name}")
    elif kind == "array":
        if not isinstance(value, list | tuple):
            return [f"{path}: not an array"]
        for index, item in enumerate(value):
            errors += _check(item, schema["items"], root, f"{path}[{index}]")
    elif kind == "string":
        if not isinstance(value, str):
            return [f"{path}: not a string"]
    elif kind == "boolean":
        if not isinstance(value, bool):
            return [f"{path}: not a boolean"]
    elif kind == "null":
        if value is not None:
            return [f"{path}: not null"]
    elif kind is not None:
        raise AssertionError(f"the validator does not know the type {kind}")
    if "enum" in schema and value not in schema["enum"]:
        errors.append(f"{path}: {value!r} is not one of the allowed values")
    return errors


def texts(value: object) -> Iterator[str]:
    """Every string under a `vi` or an `en` key of a result."""
    if isinstance(value, Mapping):
        if set(value) == {"vi", "en"}:
            for part in value.values():
                assert isinstance(part, str)
                yield part
        else:
            for item in value.values():
                yield from texts(item)
    elif isinstance(value, list | tuple):
        for item in value:
            yield from texts(item)


def references_in(text: str) -> list[str]:
    return REFERENCE.findall(text)


def without_references(text: str) -> str:
    return REFERENCE.sub("", text)
