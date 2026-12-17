"""`GET /api/meta` says which parts are real, and it agrees with the routes; no route of an engine
merchant answers the sample's content; the sample keeps its reads (AC-8, AC-11, AC-12, AC-120,
AC-190, AC-191)."""

import hashlib
import re
from pathlib import Path

import pytest
from fastapi import FastAPI

from tests.api.route_support import (
    MINI_A,
    MINI_B,
    MINI_C,
    MINI_ROOT,
    assess_run,
    client_of,
    meta_of,
    sample_markers,
)
from tests.api.support import all_pages, finding_cases

PARTS = (
    "orders",
    "findings",
    "proposals",
    "consents",
    "auditEvents",
    "overview",
    "measures",
    "recommendation",
    "investigations",
    "bankSummary",
    "rootCauses",
)
REAL_IN_ENGINE = {
    "orders",
    "findings",
    "proposals",
    "consents",
    "auditEvents",
    "rootCauses",
    "investigations",
    "overview",
    "measures",
    "recommendation",
    "bankSummary",
}
ENGINE_AVAILABILITY = {
    **{p: "REAL" if p in REAL_IN_ENGINE else "NOT_AVAILABLE" for p in PARTS},
    "writesStored": True,
}
SAMPLE_AVAILABILITY = {**{p: "SAMPLE" for p in PARTS}, "writesStored": False}


# --- availability ----------------------------------------------------------------------------


def test_ac11_sample_meta_says_every_part_is_sample_and_nothing_is_stored(
    sample_app: FastAPI,
) -> None:
    assert meta_of(sample_app)["availability"] == SAMPLE_AVAILABILITY


def test_ac11_engine_meta_on_mini_says_which_parts_are_real(mini_app: FastAPI) -> None:
    body = meta_of(mini_app)
    assert body["dataSource"] == "ENGINE"
    assert body["availability"] == ENGINE_AVAILABILITY


def test_ac11_engine_meta_on_the_organisers_package_says_the_same(engine_app: FastAPI) -> None:
    assert meta_of(engine_app)["availability"] == ENGINE_AVAILABILITY


def test_ac11_the_real_parts_of_the_engine_answer_no_501(mini_app: FastAPI) -> None:
    owner = client_of(mini_app, "MERCHANT_OWNER", MINI_A)
    base = f"/api/merchants/{MINI_A}"
    for tail in ("orders", "findings", "proposals", "consents", "audit-events"):
        assert owner.get(f"{base}/{tail}").status_code == 200, tail
    assert owner.get("/api/reference/root-causes").status_code == 200
    assert owner.get(f"{base}/investigations/NO-SUCH-INVESTIGATION").status_code == 404
    assert owner.get(f"{base}/overview").status_code == 200
    for group in ("CHANNEL", "PROVIDER"):
        assert owner.get(f"{base}/measures", params={"groupBy": group}).status_code == 200, group


# --- the run, the rules and the data ---------------------------------------------------------


def check_engine_meta(body: dict[str, object], root: Path) -> None:
    run_id, _ = assess_run(root)
    assert body["runId"] == run_id, "the run id is the one `mra assess` prints"
    assert re.fullmatch(r"[0-9a-f]{16}", str(body["runId"]))
    assert body["rulesVersion"] == "assess-15"
    manifest = (root / "data" / "_manifest.json").read_bytes()
    assert body["dataChecksum"] == hashlib.sha256(manifest).hexdigest()
    assert body["cutoffDate"] == "2026-12-02"
    assert body["aiAvailable"] is False
    assert body["model"] is None
    assert body["promptVersion"] == "none"
    assert body["commit"] is None
    assert body["dataSource"] == "ENGINE"


def test_ac12_engine_meta_on_mini_carries_the_run_the_rules_and_the_data(
    mini_app: FastAPI,
) -> None:
    check_engine_meta(meta_of(mini_app), MINI_ROOT)


def test_ac12_engine_meta_on_the_organisers_package(engine_app: FastAPI, data_root: Path) -> None:
    check_engine_meta(meta_of(engine_app), data_root)


def test_ac12_the_run_id_is_the_same_for_every_app_on_the_same_data(
    mini_app: FastAPI, mini_app_shared: FastAPI
) -> None:
    assert meta_of(mini_app)["runId"] == meta_of(mini_app_shared)["runId"]


def test_ac12_sample_meta_keeps_its_own_values(sample_app: FastAPI) -> None:
    body = meta_of(sample_app)
    assert body["dataSource"] == "SAMPLE"
    assert body["runId"] != "engine"


# --- no sample content under a real merchant -------------------------------------------------


@pytest.mark.parametrize("merchant", [MINI_A, MINI_B, MINI_C])
def test_ac8_no_engine_answer_of_mini_carries_the_samples_content(
    mini_app_shared: FastAPI, merchant: str
) -> None:
    markers = sample_markers()
    for role in ("MERCHANT_OWNER",):
        client = client_of(mini_app_shared, role, merchant)
        base = f"/api/merchants/{merchant}"
        texts = [client.get("/api/merchants").text, client.get("/api/reference/root-causes").text]
        for tail in ("findings", "proposals", "consents", "audit-events", "overview"):
            texts.append(client.get(f"{base}/{tail}").text)
        for group in ("CHANNEL", "PROVIDER"):
            texts.append(client.get(f"{base}/measures", params={"groupBy": group}).text)
        for order in all_pages(client, f"{base}/orders"):
            texts.append(client.get(f"{base}/orders/{order['orderId']}").text)
        for text in texts:
            assert not [m for m in markers if m in text], "sample content under a real id"


def test_ac8_the_engine_demo_users_and_meta_carry_no_sample_content(
    mini_app_shared: FastAPI,
) -> None:
    from tests.api.route_support import anonymous

    markers = sample_markers()
    for url in ("/api/demo-users", "/api/meta"):
        text = anonymous(mini_app_shared).get(url).text
        assert not [m for m in markers if m in text], url


def test_ac8_the_organisers_package_answers_no_sample_content(engine_app: FastAPI) -> None:
    markers = sample_markers()
    users = client_of(engine_app, "MERCHANT_OWNER", "MCH-018")
    base = "/api/merchants/MCH-018"
    for tail in ("orders", "findings", "proposals", "consents", "audit-events"):
        text = users.get(f"{base}/{tail}", params={"pageSize": 100}).text
        assert not [m for m in markers if m in text], tail


# --- AC-191: needsPerson and waiting in sample mode --------------------------------------------


def test_ac191_in_sample_mode_needs_person_is_true_exactly_where_a_determination_awaits(
    sample_app: FastAPI,
) -> None:
    cases = finding_cases(sample_app)
    assert cases
    flagged = {c.item["findingId"] for c in cases if c.item["needsPerson"]}
    awaiting = {c.item["findingId"] for c in cases if c.item["state"] == "AWAITING_DETERMINATION"}
    assert flagged == awaiting == {"DEMO-FINDING-A-02"}
    assert all(c.item["waiting"] is None for c in cases)
    assert all(c.item["uncovered"] == [] for c in cases)
