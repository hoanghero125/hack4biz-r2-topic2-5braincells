"""AC-10: no personal data in any response or model; no sample id in product code."""

import re
from pathlib import Path

from fastapi import FastAPI

from mra.api import sample_data
from mra.api.app import create_app
from tests.api.support import Json, items, sample_responses, strings

SRC = Path(__file__).resolve().parents[2] / "src"
SAMPLE_FILE = SRC / "mra" / "api" / "sample_data.py"

FORBIDDEN_PARTS = (
    "buyer",
    "payer",
    "phone",
    "mobile",
    "email",
    "address",
    "accountnumber",
    "bankaccount",
    "iban",
    "memo",
    "description",
    "freetext",
    "comment",
    "remark",
    "legalname",
    "recipientname",
)
FORBIDDEN_KEYS = {"name", "fullname", "customername", "note", "notes", "text"}
EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")
PHONE = re.compile(r"(?<!\d)(?:\+?84|0)\d{9,10}(?!\d)")
DATA_ID = re.compile(r"\b(?:ORD|MCH)-\d+")
ID_KEYS = ("orderId", "merchantId", "findingId", "proposalId", "investigationId", "paymentId")


def is_personal_key(key: str) -> bool:
    lowered = key.lower()
    return lowered in FORBIDDEN_KEYS or any(part in lowered for part in FORBIDDEN_PARTS)


# The reason a signed-in person typed when deciding is shown with that decision (and only there).
APPROVAL_NOTE = "ApprovalRecord.note"
# Feature list F20: what a signed-in person typed when marking a reversal step or recording a
# partner's reply is shown with that step or that reply, as the approval note is with its decision.
# So is the note a person gave with the answer they recorded, on the case it answers.
CASE_NOTES = {"CaseLeg.note", "PartnerReply.note", "RecordedDetermination.note"}


def personal_keys_of(node: Json) -> set[str]:
    """The personal keys of a response, the note of an approval record excepted."""
    found: set[str] = set()
    if isinstance(node, dict):
        is_approval = {"userId", "decision", "decidedAt"} <= set(node)
        for key, value in node.items():
            if is_personal_key(key) and not (is_approval and key == "note"):
                found.add(key)
            if key != "payload":
                found |= personal_keys_of(value)
    elif isinstance(node, list):
        for element in node:
            found |= personal_keys_of(element)
    return found


def test_ac10_no_response_key_names_personal_data(sample_app: FastAPI) -> None:
    keys = {key for _, body in sample_responses(sample_app) for key, _ in items(body)}
    assert len(keys) > 100
    found = {k for _, body in sample_responses(sample_app) for k in personal_keys_of(body)}
    assert sorted(found) == []


def test_ac10_no_model_has_a_personal_field() -> None:
    schemas = create_app(None).openapi()["components"]["schemas"]
    properties = {
        f"{name}.{prop}"
        for name, schema in schemas.items()
        if not name.endswith("Request")
        for prop in schema.get("properties", {})
    }
    assert len(properties) > 100
    personal = {p for p in properties if is_personal_key(p.split(".", 1)[1])}
    assert sorted(personal - {APPROVAL_NOTE} - CASE_NOTES) == []


def test_ac10_response_models_do_not_echo_a_submitted_note() -> None:
    schemas = create_app(None).openapi()["components"]["schemas"]
    for name in ("DeterminationResult", "ApprovalResult"):
        assert "note" not in schemas[name].get("properties", {}), name
    # the one place a note is shown: the reason given with an approval decision
    assert "note" in schemas["ApprovalRecord"].get("properties", {})


def test_ac10_no_response_value_looks_like_an_email_or_a_phone_number(
    sample_app: FastAPI,
) -> None:
    hits = 0
    for _, body in sample_responses(sample_app):
        for value in strings(body):
            hits += bool(EMAIL.search(value) or PHONE.search(value))
    assert hits == 0


def sample_ids(app: FastAPI) -> set[str]:
    ids = {
        value
        for name, value in vars(sample_data).items()
        if name.isupper() and isinstance(value, str)
    }
    for _, body in sample_responses(app):
        for key, value in items(body):
            if key in ID_KEYS and isinstance(value, str):
                ids.add(value)
            if key == "userId" and isinstance(value, str):
                ids.add(value)
    return ids


def test_ac10_sample_ids_do_not_look_like_data_package_ids(sample_app: FastAPI) -> None:
    ids = sample_ids(sample_app)
    assert len(ids) >= 10
    assert sorted(i for i in ids if DATA_ID.search(i)) == []


def test_ac10_no_sample_id_is_written_outside_the_sample_file(sample_app: FastAPI) -> None:
    ids = {i for i in sample_ids(sample_app) if len(i) >= 4}
    leaks: list[str] = []
    for path in sorted(SRC.rglob("*.py")):
        if path == SAMPLE_FILE:
            continue
        text = path.read_text(encoding="utf-8")
        leaks.extend(f"{path.name}" for i in ids if i in text)
    assert leaks == []


def test_ac10_no_data_package_id_is_written_in_product_code() -> None:
    hits = [
        p.name for p in sorted(SRC.rglob("*.py")) if DATA_ID.search(p.read_text(encoding="utf-8"))
    ]
    assert hits == []


def test_ac10_the_walk_is_not_empty(sample_app: FastAPI) -> None:
    labels = {label for label, _ in sample_responses(sample_app)}
    expected = {"meta", "demo-users", "orders", "order", "findings", "proposal", "audit-events"}
    assert expected <= labels
    body: Json = dict(sample_responses(sample_app))["meta"]
    assert "dataSource" in body
