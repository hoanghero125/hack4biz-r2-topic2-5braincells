"""The channel recommendation on the routes: the answer in engine mode, the bank summary, the
availability, the contract the change adds, the isolation of one merchant's answer, the rule
parameters the rules route serves, and the package-wide check that every settled order is in a
block (AC-20, AC-23, AC-26 to AC-29, AC-31, AC-33, AC-34 and AC-42 of
`backend/tests/core/ACCEPTANCE_RECOMMEND.md`).

Mini tests run on the mini data set in engine mode and on the sample; "data" tests carry the `data`
marker and skip without the organisers' package. The figures of MCH-018 and MCH-007 were counted
on the package.
"""

import tomllib
from pathlib import Path
from typing import Any

import pytest
from fastapi import FastAPI

from mra.api import sample_data as sd
from mra.api.app import create_app
from mra.api.recommendation_assembly import figure_of
from mra.api.schemas import FigureCode
from mra.core import recommend
from mra.core.recommend import Fig
from mra.core.vpbank import Status
from tests.api.route_support import (
    MINI_A,
    MINI_B,
    MINI_C,
    MINI_ROOT,
    anonymous,
    assert_error,
    assert_not_available,
    bank_client,
    client_of,
    meta_of,
    signed_in,
)
from tests.api.test_ac_personal_data import personal_keys_of
from tests.api.test_ac_personal_data_package import sensitive_values
from tests.core.recommend_support import FIGURE_CODES

EXPECTED = tomllib.loads(
    (Path(__file__).resolve().parents[1] / "data_expectations.toml").read_text(encoding="utf-8")
)["recommendation"]
GRANT = {
    "purpose": "BANK_ADVISORY",
    "decision": "GRANT",
    "textVersion": "bank-advisory-2026-12-18-v2-vi",
}
MINI_MERCHANTS = (MINI_A, MINI_B, MINI_C)
OPTION_FORM = "cheapest supported contracted option"

Json = Any


def recommendation(app: FastAPI, merchant: str) -> Json:
    response = client_of(app, "MERCHANT_OWNER", merchant).get(
        f"/api/merchants/{merchant}/recommendation"
    )
    assert response.status_code == 200, response.text
    return response.json()


def figure(block: Json, code: str) -> Json:
    found = [f for f in block["comparison"] if f["code"] == code]
    assert len(found) <= 1, code
    return found[0] if found else None


def evidence(verdict: Json, code: str) -> Json:
    found = [f for f in verdict["evidence"] if f["code"] == code]
    assert len(found) <= 1, code
    return found[0] if found else None


def block_of(verdict: Json, service: str, covers: str) -> Json:
    found = [
        b for b in verdict["vpbankBlocks"] if b["service"] == service and b["covers"] == covers
    ]
    assert len(found) == 1, (service, covers, [(b["service"], b["covers"]) for b in found])
    return found[0]


def verdict_of(body: Json, channel: str) -> Json:
    found = [v for v in body["verdicts"] if v["channel"] == channel]
    assert len(found) == 1, channel
    return found[0]


def listed_channels(root: Path, merchant: str) -> list[str]:
    from mra.core.loader import load_dataset
    from mra.core.records import MerchantId

    scope = load_dataset(root).scope(MerchantId(merchant))
    return sorted(set(scope.merchant.channels) | {o.channel_code for o in scope.orders.values()})


# --- AC-26: engine mode and sample mode --------------------------------------------------------


@pytest.mark.parametrize("merchant", MINI_MERCHANTS)
def test_ac26_the_owner_gets_the_deterministic_recommendation(
    mini_app_shared: FastAPI, merchant: str
) -> None:
    body = recommendation(mini_app_shared, merchant)
    assert body["merchantId"] == merchant
    assert body["source"] == "DETERMINISTIC"
    assert body["generatedAt"] == "2026-12-02T23:59:59+07:00"
    assert len(body["inputHash"]) == 64
    assert [v["channel"] for v in body["verdicts"]] == listed_channels(MINI_ROOT, merchant)
    for v in body["verdicts"]:
        assert v["reason"]["en"] and v["reason"]["vi"]
        assert v["summary"] == v["reason"]["en"]
        assert v["vpbank"] == (v["vpbankBlocks"][0] if v["vpbankBlocks"] else None)
        assert [f["code"] for f in v["evidence"]][:1] == ["SETTLED_ORDERS"]
        assert {f["code"] for f in v["evidence"]} <= FIGURE_CODES


def test_ac26_the_answer_is_the_same_on_every_read_and_in_every_user_of_the_merchant(
    mini_app_shared: FastAPI,
) -> None:
    first = recommendation(mini_app_shared, MINI_A)
    assert recommendation(mini_app_shared, MINI_A) == first
    second = client_of(mini_app_shared, "SECOND_APPROVER", MINI_A)
    assert second.get(f"/api/merchants/{MINI_A}/recommendation").json() == first
    accountant = client_of(mini_app_shared, "MERCHANT_ACCOUNTANT", MINI_B)
    assert accountant.get(f"/api/merchants/{MINI_B}/recommendation").json() == recommendation(
        mini_app_shared, MINI_B
    )


def test_ac26_the_merchant_verdicts_hold_only_the_separate_account_rule(
    mini_app_shared: FastAPI,
) -> None:
    b = recommendation(mini_app_shared, MINI_B)  # MCH-B has an owner top-up of 5,000,000
    (v,) = b["merchantVerdicts"]
    assert (v["channel"], v["rule"], v["verdict"], v["addMethod"]) == (
        "ALL",
        "ADD_SEPARATE_BUSINESS_ACCOUNT",
        "ADD",
        "SEPARATE_BUSINESS_ACCOUNT",
    )
    assert evidence(v, "OWNER_TOPUPS")["valueVnd"] == 5_000_000
    assert v["vpbankBlocks"] == [] and v["vpbank"] is None
    assert recommendation(mini_app_shared, MINI_A)["merchantVerdicts"] == []
    # MCH-C has no owner top-up but 350,000 of other credits (the minimum is 1), so it holds the
    # same rule and no other
    c = recommendation(mini_app_shared, MINI_C)
    (vc,) = c["merchantVerdicts"]
    assert (vc["channel"], vc["rule"], vc["verdict"]) == (
        "ALL",
        "ADD_SEPARATE_BUSINESS_ACCOUNT",
        "ADD",
    )
    assert evidence(vc, "OTHER_UNEXPLAINED_CREDITS")["valueVnd"] == 350_000
    assert all(x["channel"] != "ALL" for x in b["verdicts"] + c["verdicts"])


def published_figures_without_a_source(bodies: list[Json]) -> tuple[int, list[tuple[str, str]]]:
    """How many PUBLISHED figures the blocks carry, and those missing a source or a date."""
    seen = 0
    missing: list[tuple[str, str]] = []
    for body in bodies:
        for v in body["verdicts"]:
            for b in v["vpbankBlocks"]:
                for f in b["comparison"]:
                    if f["status"] != "PUBLISHED":
                        continue
                    seen += 1
                    complete = (
                        f["source"]
                        and str(f["sourceUrl"]).startswith("https://")
                        and f["effectiveDate"]
                        and f["retrievedOn"]
                    )
                    if not complete:
                        missing.append((body["merchantId"], f["code"]))
    return seen, missing


def test_ac17_every_published_figure_of_every_block_names_its_source_and_both_dates(
    mini_app_shared: FastAPI,
) -> None:
    bodies = [recommendation(mini_app_shared, m) for m in MINI_MERCHANTS]
    seen, missing = published_figures_without_a_source(bodies)
    assert seen > 0
    assert missing == []


def test_ac26_another_merchants_user_and_bank_staff_get_403_and_no_cookie_401(
    mini_app_shared: FastAPI,
) -> None:
    url = f"/api/merchants/{MINI_A}/recommendation"
    assert_error(anonymous(mini_app_shared).get(url), 401, "NOT_SIGNED_IN")
    other = client_of(mini_app_shared, "MERCHANT_OWNER", MINI_B)
    assert_error(other.get(url), 403, "FORBIDDEN_MERCHANT")
    assert_error(bank_client(mini_app_shared).get(url), 403, "FORBIDDEN_MERCHANT")


def test_ac26_sample_mode_still_answers_the_samples_recommendation(sample_app: FastAPI) -> None:
    owner = signed_in(sample_app, sd.USER_COMPANY_OWNER)
    response = owner.get(f"/api/merchants/{sd.MERCHANT_COMPANY}/recommendation")
    assert response.status_code == 200
    body = response.json()
    assert body["merchantId"] == sd.MERCHANT_COMPANY
    assert body["verdicts"] and all(v["summary"] for v in body["verdicts"])
    # the sample carries none of what the engine adds
    assert body["merchantVerdicts"] == []
    for v in body["verdicts"]:
        assert v["reason"] is None and v["vpbankBlocks"] == [] and v["providers"] == []
        assert v["movedProviders"] == [] and v["alternativeProvider"] is None
        assert v["addMethod"] is None


# --- AC-27: the bank summary --------------------------------------------------------------------


@pytest.mark.parametrize("merchant", MINI_MERCHANTS)
def test_ac27_the_bank_summary_carries_the_recommendation_of_the_get(
    mini_app: FastAPI, merchant: str
) -> None:
    owner = client_of(mini_app, "MERCHANT_OWNER", merchant)
    assert owner.post(f"/api/merchants/{merchant}/consents", json=GRANT).status_code == 201
    summary = bank_client(mini_app).get(f"/api/bank/merchants/{merchant}/summary").json()
    # the bank gets the channel verdicts and blocks, and no merchant-level advice
    assert summary["recommendation"] == without_merchant_advice(recommendation(mini_app, merchant))
    assert summary["recommendation"]["source"] == "DETERMINISTIC"


def without_merchant_advice(body: Json) -> Json:
    return {**body, "merchantVerdicts": []}


def merchant_advice_traces(body: Json) -> list[str]:
    """What the merchant-level advice of this recommendation would leave in a response."""
    traces = ["ADD_SEPARATE_BUSINESS_ACCOUNT", "SEPARATE_BUSINESS_ACCOUNT", "OWNER_TOPUPS"]
    traces.append("OTHER_UNEXPLAINED_CREDITS")
    for v in body["merchantVerdicts"]:
        traces += [v["reason"]["en"], v["reason"]["vi"], v["summary"]]
        for f in v["evidence"]:
            if f["valueVnd"]:
                traces.append(f'"valueVnd":{f["valueVnd"]}')
    return traces


@pytest.mark.parametrize(("merchant", "amount"), [(MINI_B, 5_000_000), (MINI_C, 350_000)])
def test_ac27_the_bank_summary_leaves_out_the_merchant_level_advice_and_its_figures(
    mini_app: FastAPI, merchant: str, amount: int
) -> None:
    owner = client_of(mini_app, "MERCHANT_OWNER", merchant)
    assert owner.post(f"/api/merchants/{merchant}/consents", json=GRANT).status_code == 201
    own = recommendation(mini_app, merchant)
    assert len(own["merchantVerdicts"]) == 1  # the merchant itself still sees the advice (c)
    response = bank_client(mini_app).get(f"/api/bank/merchants/{merchant}/summary")
    assert response.status_code == 200
    shown = response.json()["recommendation"]
    assert shown["merchantVerdicts"] == []  # (a)
    assert shown["verdicts"] == own["verdicts"]
    assert shown == without_merchant_advice(own)
    text = response.text.replace(" ", "")
    for trace in merchant_advice_traces(own):  # (b)
        assert trace.replace(" ", "") not in text, trace
    assert any(f["valueVnd"] == amount for f in own["merchantVerdicts"][0]["evidence"])
    assert recommendation(mini_app, merchant) == own  # (c) after the bank's read too


@pytest.mark.data
def test_ac27_the_bank_summary_of_the_package_leaves_out_the_merchant_level_advice(
    org_app_factory: Any,
) -> None:
    app = org_app_factory()
    merchants = EXPECTED["separate_account_merchants"]
    assert merchants == ["MCH-009", "MCH-018", "MCH-027", "MCH-036"]
    bank = bank_client(app)
    for merchant in merchants:
        owner = client_of(app, "MERCHANT_OWNER", merchant)
        assert owner.post(f"/api/merchants/{merchant}/consents", json=GRANT).status_code == 201
        own = recommendation(app, merchant)
        assert [v["rule"] for v in own["merchantVerdicts"]] == ["ADD_SEPARATE_BUSINESS_ACCOUNT"]
        response = bank.get(f"/api/bank/merchants/{merchant}/summary")
        assert response.status_code == 200
        shown = response.json()["recommendation"]
        assert shown["merchantVerdicts"] == [], merchant
        assert shown == without_merchant_advice(own), merchant
        text = response.text.replace(" ", "")
        for trace in merchant_advice_traces(own):
            assert trace.replace(" ", "") not in text, (merchant, trace)
        assert recommendation(app, merchant) == own


def test_ac27_without_the_owners_grant_the_summary_is_refused_and_shows_no_recommendation(
    mini_app: FastAPI,
) -> None:
    response = bank_client(mini_app).get(f"/api/bank/merchants/{MINI_A}/summary")
    assert_error(response, 403, "CONSENT_REQUIRED")
    assert "recommendation" not in response.text.replace("CONSENT_REQUIRED", "")


# --- AC-28: regenerate and availability ---------------------------------------------------------


def test_ac28_regenerate_is_501_in_both_modes_and_changes_nothing(
    mini_app_shared: FastAPI, sample_app: FastAPI
) -> None:
    engine = client_of(mini_app_shared, "MERCHANT_OWNER", MINI_A)
    before = recommendation(mini_app_shared, MINI_A)
    assert_not_available(engine.post(f"/api/merchants/{MINI_A}/recommendation/regenerate"))
    assert recommendation(mini_app_shared, MINI_A) == before
    sample = signed_in(sample_app, sd.USER_COMPANY_OWNER)
    assert_not_available(
        sample.post(f"/api/merchants/{sd.MERCHANT_COMPANY}/recommendation/regenerate")
    )


def test_ac28_meta_says_the_recommendation_is_real_in_engine_mode_and_sample_in_sample_mode(
    mini_app_shared: FastAPI, sample_app: FastAPI
) -> None:
    assert meta_of(mini_app_shared)["availability"]["recommendation"] == "REAL"
    assert meta_of(sample_app)["availability"]["recommendation"] == "SAMPLE"
    engine = meta_of(mini_app_shared)["availability"]
    assert engine["investigations"] == "REAL"  # the investigation store is real in engine mode


# --- AC-29: the rules route ---------------------------------------------------------------------


def test_ac29_the_rules_route_serves_the_rule_rows_then_the_recommendation_rows(
    mini_app_shared: FastAPI, sample_app: FastAPI
) -> None:
    from mra.core.params import (
        DEFAULT_CREDIT_PARAMS,
        DEFAULT_PARAMS,
        DEFAULT_RECOMMEND_PARAMS,
        parameter_rows,
    )

    rows = (
        parameter_rows(DEFAULT_PARAMS)
        + parameter_rows(DEFAULT_RECOMMEND_PARAMS)
        + parameter_rows(DEFAULT_CREDIT_PARAMS)
    )
    for client in (
        client_of(mini_app_shared, "MERCHANT_OWNER", MINI_A),
        signed_in(sample_app, sd.USER_COMPANY_OWNER),
    ):
        items = client.get("/api/reference/rules").json()["data"]
        assert [i["key"] for i in items] == [r[0] for r in rows]
        for item, (key, value, kind, source) in zip(items, rows, strict=True):
            assert (item["value"], item["kind"], item["source"]) == (value, kind.name, source), key
    assert len({r[0] for r in rows}) == len(rows)


# --- AC-31: what the generated contract holds ---------------------------------------------------


def schemas() -> dict[str, Any]:
    found: dict[str, Any] = create_app(None).openapi()["components"]["schemas"]
    return found


def signature(prop: dict[str, Any]) -> str:
    from tests.api.test_ac_routes_contract import signature as contract_signature

    return str(contract_signature(prop))


NEW_FIELDS: dict[str, dict[str, str]] = {
    "Figure": {
        "code": "FigureCode|null",
        "caption": "BilingualText|null",
        "valueVndHigh": "integer|null",
        "valueBpsHigh": "integer|null",
        "valueCount": "integer|null",
        "valueBusinessDays": "integer|null",
        "valueDays": "null|string",
        "ratio": "Ratio|null",
        "labels": "list[LabelCode]",
        "excludesVat": "boolean",
        "termId": "null|string",
        "productText": "null|string",
        "productLabel": "BilingualText|null",
        "sourceUrl": "null|string",
        "effectiveDate": "null|string:date",
        "retrievedOn": "null|string:date",
        "pricedOn": "list[string]",
    },
    "VpbankBlock": {
        "covers": "CoveredType|null",
        "ranking": "VpbankRanking",
        "notRankedReasons": "list[NotRankedReason]",
        "betterIfText": "BilingualText|null",
    },
    "ChannelVerdict": {
        "reason": "BilingualText|null",
        "alternativeProvider": "null|string",
        "movedProviders": "list[string]",
        "addMethod": "AddMethod|null",
        "providers": "list[ProviderFacts]",
        "vpbankBlocks": "list[VpbankBlock]",
    },
    "Recommendation": {"merchantVerdicts": "list[ChannelVerdict]"},
}
NEW_SCHEMAS: dict[str, dict[str, str]] = {
    "ProviderFacts": {
        "provider": "string",
        "method": "null|string",
        "measures": "MeasureRow|null",
        "providerSettledOrders": "integer",
        "providerLowVolume": "boolean",
        "attributableExceptions": "integer",
        "attributableOwedVnd": "integer",
        "counterpartyRisk": "boolean",
        "ordersPerPayout": "Ratio|null",
    },
    "Ratio": {"numerator": "integer", "denominator": "integer"},
}
NEW_ENUMS = {
    "AddMethod": {"PREPAID_AT_CHECKOUT", "DYNAMIC_QR_PER_ORDER", "SEPARATE_BUSINESS_ACCOUNT"},
    "VpbankRanking": {"VPBANK_CHEAPER", "VPBANK_COSTLIER", "NOT_DECIDED", "NOT_RANKED"},
    "NotRankedReason": {
        "NOT_DIRECT",
        "NOT_ALL_PRICED",
        "RESTS_ON_ASSUMPTION",
        "LOW_VOLUME",
        "MONTHLY_FEES_NOT_COMPUTED",
    },
    "CoveredType": {
        "VIETQR",
        "TRANSFER",
        "QR_GATEWAY",
        "EWALLET",
        "CARD",
        "COD",
        "ESCROW",
        "PREPAID_AT_CHECKOUT",
        "DYNAMIC_QR_PER_ORDER",
    },
    "FigureCode": set(FIGURE_CODES),
}


@pytest.mark.parametrize("name", sorted(NEW_FIELDS))
def test_ac31_each_added_field_has_its_type_and_a_default(name: str) -> None:
    schema = schemas()[name]
    for field, kind in NEW_FIELDS[name].items():
        assert field in schema["properties"], f"{name}.{field}"
        assert signature(schema["properties"][field]) == kind, f"{name}.{field}"
        assert field not in schema.get("required", []), f"{name}.{field} has no default"


def test_ac31_the_added_defaults_are_none_empty_or_false_and_not_ranked() -> None:
    found = schemas()
    assert found["Figure"]["properties"]["excludesVat"]["default"] is False
    assert found["VpbankBlock"]["properties"]["ranking"]["default"] == "NOT_RANKED"
    for name, field in (
        ("Figure", "labels"),
        ("Figure", "pricedOn"),
        ("VpbankBlock", "notRankedReasons"),
        ("ChannelVerdict", "movedProviders"),
        ("ChannelVerdict", "providers"),
        ("ChannelVerdict", "vpbankBlocks"),
        ("Recommendation", "merchantVerdicts"),
    ):
        assert found[name]["properties"][field]["default"] == [], f"{name}.{field}"
    for name, field in (("Figure", "code"), ("ChannelVerdict", "reason"), ("Figure", "termId")):
        assert "null" in signature(found[name]["properties"][field])
        assert found[name]["properties"][field].get("default", "unset") in (None, "unset")


@pytest.mark.parametrize("name", sorted(NEW_SCHEMAS))
def test_ac31_the_new_schemas_have_exactly_their_fields_all_required(name: str) -> None:
    schema = schemas()[name]
    assert {k: signature(v) for k, v in schema["properties"].items()} == NEW_SCHEMAS[name]
    assert set(schema["required"]) == set(NEW_SCHEMAS[name])


@pytest.mark.parametrize("name", sorted(NEW_ENUMS))
def test_ac31_the_new_enums_have_exactly_their_values(name: str) -> None:
    assert set(schemas()[name]["enum"]) == NEW_ENUMS[name]


def test_ac31_the_docstrings_the_change_names() -> None:
    document = create_app(None).openapi()
    assert "computed from the merchant's own records and contract rows in the data" in str(
        document["components"]["schemas"]["FigureStatus"].get("description", "")
    )
    base = "/api/merchants/{merchantId}/recommendation/regenerate"
    regenerate = document["paths"][base]["post"]["description"]
    assert (
        "The rules-only recommendation is computed once from the loaded data and not stored, "
        "so there is nothing to regenerate."
    ) in regenerate
    summary = document["paths"]["/api/bank/merchants/{merchantId}/summary"]["get"]["description"]
    assert (
        "The merchant's own figures and, in engine mode, its rules-only recommendation."
    ) in summary
    assert "no recommendation is computed" not in summary


def test_ac31_the_operations_are_as_before_and_the_get_documents_no_501() -> None:
    document = create_app(None).openapi()
    path = document["paths"]["/api/merchants/{merchantId}/recommendation"]["get"]
    assert "501" not in path["responses"]  # it answers the engine's result or the sample's
    assert "200" in path["responses"]
    # 27 with the period revenue and the receivables by holder, plus the four of F06 and the five
    # steps of a case after approval (feature list F20)
    assert sum(len(ops) for ops in document["paths"].values()) == 36


# --- AC-151: the GET answers 200 in both modes and documents no 501 -------------------------------


def test_ac151_the_get_answers_200_in_engine_mode_and_in_sample_mode_and_documents_no_501(
    mini_app_shared: FastAPI, sample_app: FastAPI
) -> None:
    engine = client_of(mini_app_shared, "MERCHANT_OWNER", MINI_A).get(
        f"/api/merchants/{MINI_A}/recommendation"
    )
    assert engine.status_code == 200
    assert engine.json()["merchantId"] == MINI_A
    sample = signed_in(sample_app, sd.USER_COMPANY_OWNER).get(
        f"/api/merchants/{sd.MERCHANT_COMPANY}/recommendation"
    )
    assert sample.status_code == 200
    assert sample.json()["merchantId"] == sd.MERCHANT_COMPANY
    for app in (mini_app_shared, sample_app):
        responses = app.openapi()["paths"]["/api/merchants/{merchantId}/recommendation"]["get"][
            "responses"
        ]
        assert "501" not in responses


# --- AC-34: no recommendation type is reachable from a proposal or the export pack --------------


def reachable(root: str) -> set[str]:
    found = schemas()
    seen: set[str] = set()
    todo = [root]
    while todo:
        name = todo.pop()
        if name in seen:
            continue
        seen.add(name)

        def refs(node: Any) -> list[str]:
            if isinstance(node, dict):
                out = [str(node["$ref"]).rsplit("/", 1)[-1]] if "$ref" in node else []
                for value in node.values():
                    out += refs(value)
                return out
            if isinstance(node, list):
                return [r for item in node for r in refs(item)]
            return []

        todo += refs(found[name])
    return seen


@pytest.mark.parametrize("root", ["Proposal", "ProposalPage", "ExportPack", "ApprovalResult"])
def test_ac34_no_recommendation_type_is_reachable_from_the_proposal_or_the_pack(root: str) -> None:
    reached = reachable(root)
    assert len(reached) > 3
    assert not reached & {"VpbankBlock", "Recommendation", "ChannelVerdict", "ProviderFacts"}


def test_ac34_the_reachability_walk_finds_the_recommendation_from_its_own_root() -> None:
    assert {"ChannelVerdict", "VpbankBlock", "Figure", "ProviderFacts", "Ratio"} <= reachable(
        "Recommendation"
    )


# --- AC-33: the answer of one merchant holds nothing of another ----------------------------------


def other_order_ids(root: Path, merchant: str) -> set[str]:
    from mra.core.loader import load_dataset

    dataset = load_dataset(root)
    return {
        str(o)
        for other in dataset.merchant_ids()
        if str(other) != merchant
        for o in dataset.scope(other).orders
    }


@pytest.mark.parametrize("merchant", MINI_MERCHANTS)
def test_ac33_the_answer_names_no_other_merchant_and_none_of_its_orders(
    mini_app_shared: FastAPI, merchant: str
) -> None:
    import json

    text = json.dumps(recommendation(mini_app_shared, merchant))
    others = [m for m in MINI_MERCHANTS if m != merchant]
    assert not [m for m in others if m in text]
    assert not [o for o in other_order_ids(MINI_ROOT, merchant) if o in text]
    assert "ORD-" not in text  # an answer about channels and providers names no order at all


@pytest.mark.parametrize("merchant", MINI_MERCHANTS)
def test_ac33_the_answer_has_no_personal_key_and_no_value_of_a_personal_column(
    mini_app_shared: FastAPI, merchant: str
) -> None:
    import json

    body = recommendation(mini_app_shared, merchant)
    assert personal_keys_of(body) == set()
    text = json.dumps(body, ensure_ascii=False)
    forbidden = sensitive_values(MINI_ROOT)
    assert len(forbidden) >= 6
    assert sorted(v for v in forbidden if v in text) == []


@pytest.mark.data
def test_ac33_org_no_answer_names_another_merchant_or_a_personal_value(
    engine_app: FastAPI, data_root: Path
) -> None:
    import json

    from tests.api.test_personal_data_whole_package import sensitive_values as org_sensitive

    forbidden = org_sensitive(data_root)
    ids = {m["merchantId"] for m in anonymous_merchants(engine_app)}
    assert len(ids) == 40
    for merchant in sorted(ids):
        body = recommendation(engine_app, merchant)
        text = json.dumps(body, ensure_ascii=False)
        assert personal_keys_of(body) == set(), merchant
        assert [m for m in ids - {merchant} if m in text] == [], merchant
        assert "ORD-" not in text, merchant
        assert not [v for v in forbidden if v in text], merchant


def anonymous_merchants(app: FastAPI) -> list[Json]:
    from tests.api.support import demo_users

    return [u for u in demo_users(app) if u["role"] == "MERCHANT_OWNER"]


# --- AC-23 and AC-42 in API form; AC-20 package-wide: on the data -------------------------------


@pytest.fixture(scope="module")
def org(engine_app: FastAPI) -> dict[str, Json]:
    merchants = sorted(u["merchantId"] for u in anonymous_merchants(engine_app))
    return {m: recommendation(engine_app, m) for m in merchants}


@pytest.mark.data
def test_ac23_mch_018_pos_vietqr_block_in_api_form(org: dict[str, Json]) -> None:
    v = verdict_of(org["MCH-018"], "POS")
    b = block_of(v, "MerchantQR", "VIETQR")
    assert (b["service"], b["fit"], b["covers"]) == ("MerchantQR", "DIRECT", "VIETQR")
    assert b["ranking"] == "VPBANK_COSTLIER"
    rate = figure(b, "VPBANK_RATE")
    assert rate["termId"] == "T01"
    assert rate["productText"] == "QR payment; VietQR Pay"
    assert (rate["valueBps"], rate["valueBpsHigh"]) == (30, 30)
    assert rate["status"] == "PUBLISHED"
    assert rate["effectiveDate"] == "2026-08-01"
    assert rate["excludesVat"] is True
    assert rate["source"] and rate["sourceUrl"].startswith("http")
    assert rate["retrievedOn"]
    assert figure(b, "VPBANK_SETTLEMENT_TIME")["status"] == "ASSUMPTION"
    assert b["betterIfText"]["en"] and b["betterIfText"]["vi"]
    assert b["notRankedReasons"] == []
    assert figure(b, "TOP_CHOICE_COST")["valueVnd"] == 0
    assert figure(b, "VPBANK_FEES")["valueVnd"] == 3_423
    assert v["vpbank"] == v["vpbankBlocks"][0]


@pytest.mark.data
def test_ac17_every_published_figure_of_every_merchant_names_its_source_and_both_dates(
    org: dict[str, Json],
) -> None:
    seen, missing = published_figures_without_a_source(list(org.values()))
    assert seen > 0
    assert missing == []


@pytest.mark.data
def test_ac42_mch_007_pos_gateway_block_in_option_form(org: dict[str, Json]) -> None:
    b = block_of(verdict_of(org["MCH-007"], "POS"), "MerchantQR", "QR_GATEWAY")
    top = figure(b, "TOP_CHOICE_COST")
    assert (top["valueVnd"], top["pricedOn"]) == (0, ["BANK_TRANSFER"])
    current = figure(b, "CURRENT_CONTRACT_COST")
    assert (current["valueVnd"], current["pricedOn"]) == (7_005, ["VNPAY"])
    settles = figure(b, "CONTRACT_SETTLEMENT_DAYS")
    assert settles["valueBusinessDays"] == 0
    en = b["betterIfText"]["en"]
    assert "pays out the same business day" in en and "(Bank transfer)" in en
    assert "BANK_TRANSFER" not in en
    assert "within 0 business days" not in en
    assert "It cannot be cheaper for these orders: the cheapest supported contracted option" in en
    assert OPTION_FORM in en
    assert "your contract" not in en and "your cost today" not in en
    assert b["ranking"] == "VPBANK_COSTLIER"


@pytest.mark.data
def test_ac42_no_better_if_text_of_the_package_reads_zero_days_or_zero_percent(
    org: dict[str, Json],
) -> None:
    texts = [
        (lang, b["betterIfText"][lang])
        for rec in org.values()
        for v in rec["verdicts"]
        for b in v["vpbankBlocks"]
        for lang in ("en", "vi")
    ]
    assert texts
    for lang, text in texts:
        assert "within 0 business days" not in text
        assert "below 0.00%" not in text and "dưới 0,00%" not in text, (lang, text)
        assert "dưới 0.00%" not in text and "below 0,00%" not in text
        assert "thấp hơn 0,00%" not in text and "thấp hơn 0.00%" not in text
        assert "trong 0 ngày làm việc" not in text


@pytest.mark.data
def test_ac42_the_option_form_is_taken_by_the_blocks_counted_and_by_none_other(
    org: dict[str, Json],
) -> None:
    blocks = [b for rec in org.values() for v in rec["verdicts"] for b in v["vpbankBlocks"]]
    assert len(blocks) == EXPECTED["blocks"]
    option = [b for b in blocks if OPTION_FORM in b["betterIfText"]["en"]]
    assert len(option) == EXPECTED["option_form_blocks"]
    for b in blocks:
        text = b["betterIfText"]["en"]
        if OPTION_FORM in text:
            assert "your contract" not in text and "your cost today" not in text
        else:
            assert figure(b, "CURRENT_CONTRACT_COST") is None
    with_cost = [b for b in blocks if figure(b, "CURRENT_CONTRACT_COST") is not None]
    assert len(with_cost) == EXPECTED["option_form_blocks_with_priced_orders"]
    assert all(OPTION_FORM in b["betterIfText"]["en"] for b in with_cost)


@pytest.mark.data
def test_ac20_every_settled_order_of_a_channel_with_blocks_is_in_exactly_one_block(
    org: dict[str, Json],
) -> None:
    """The public answer gives order counts, not order ids: a block's covered orders are its
    priced orders (`TOP_CHOICE_COST.valueCount`) and its unpriced ones (`VPBANK_NOT_PRICED`).
    An order whose covered type has no service-map row would be in no block, and the sum would
    fall short of the channel's settled orders."""
    checked = 0
    for merchant, rec in org.items():
        for v in rec["verdicts"]:
            if not v["vpbankBlocks"]:
                continue
            settled = evidence(v, "SETTLED_ORDERS")["valueCount"]
            covered = 0
            for b in v["vpbankBlocks"]:
                priced = figure(b, "TOP_CHOICE_COST")
                unpriced = figure(b, "VPBANK_NOT_PRICED")
                covered += (priced["valueCount"] or 0) if priced else 0
                covered += (unpriced["valueCount"] or 0) if unpriced else 0
            assert covered == settled, (merchant, v["channel"], covered, settled)
            checked += 1
    assert checked > 60


def test_the_transfer_figures_are_named_for_what_they_hold() -> None:
    def named(code: FigureCode) -> str:
        figure = Fig(code=recommend.FigureCode(code.value), status=Status.CONTRACT)
        caption = figure_of(figure).caption
        assert caption is not None
        return caption.vi

    assert named(FigureCode.UNAPPLIED_ORDERS) == "Chuyển khoản không ghi mã đơn"
    assert named(FigureCode.REFERENCE_AMOUNT) == "Số tiền còn thiếu của các đơn trả thiếu"


def test_a_computed_figure_and_a_contract_term_name_different_sources() -> None:
    def source(code: FigureCode) -> str | None:
        figure = Fig(code=recommend.FigureCode(code.value), status=Status.CONTRACT)
        return figure_of(figure).source

    # the rate is the fees of the settled orders over their gross sales, not a term of a contract
    assert source(FigureCode.CONTRACT_FEE_RATE) == "Merchant data"
    assert source(FigureCode.SLA_CURRENT) == "Merchant contract"
    assert source(FigureCode.SETTLED_ORDERS) == "Merchant data"
    assert source(FigureCode.OWNER_TOPUPS) == "Merchant data"
