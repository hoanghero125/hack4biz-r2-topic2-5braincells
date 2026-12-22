"""The final contract of the routes behind the rule engine, the action policy and the store.

Only the final contract is checked: what the generated document holds. The baseline is the
contract of the routes as they stood when the rule engine was wired in (`contract_baseline.py`);
the three removals the product's decisions name are the only things that leave it.
"""

import json
from typing import Any

import pytest

from mra.api.app import create_app
from tests.api.contract_baseline import (
    CHANGED_FIELD_TYPES,
    ENUMS,
    FIELDS,
    OPERATIONS,
    REMOVED_ENUM_VALUES,
    REMOVED_OPERATIONS,
    REMOVED_SCHEMAS,
)
from tests.api.route_support import MINI_A, MINI_ROOT, assert_error, client_of, db_rows
from tests.api.support import signed_in

BASE = "/api/merchants/{merchantId}"

# Every operation of the final contract (architecture 8.2, less the investigation start).
FINAL_PATHS = {
    "/api/meta",
    "/api/demo-users",
    "/api/session",
    "/api/merchants",
    f"{BASE}/overview",
    f"{BASE}/orders",
    f"{BASE}/orders/{{orderId}}",
    f"{BASE}/findings",
    f"{BASE}/investigations/{{investigationId}}",
    f"{BASE}/findings/{{findingId}}/determinations",
    f"{BASE}/proposals",
    f"{BASE}/proposals/{{proposalId}}",
    f"{BASE}/proposals/{{proposalId}}/approvals",
    f"{BASE}/proposals/{{proposalId}}/export",
    # following a case until it is closed (feature list F20)
    f"{BASE}/proposals/{{proposalId}}/sent",
    f"{BASE}/proposals/{{proposalId}}/replies",
    f"{BASE}/proposals/{{proposalId}}/legs",
    f"{BASE}/proposals/{{proposalId}}/close",
    f"{BASE}/proposals/{{proposalId}}/resubmit",
    f"{BASE}/measures",
    f"{BASE}/receivables/holders",
    f"{BASE}/period-revenue",
    f"{BASE}/recommendation",
    f"{BASE}/recommendation/regenerate",
    f"{BASE}/consents",
    f"{BASE}/audit-events",
    # F06: customer credits that no order is tied to, and the books-paid check
    f"{BASE}/unmatched-credits",
    f"{BASE}/unmatched-credits/{{statementLineId}}/decision",
    f"{BASE}/books-without-credit",
    "/api/bank/merchants/{merchantId}/summary",
    "/api/reference/root-causes",
    "/api/reference/rules",
}

# The twelve operations that document 501 NOT_AVAILABLE_YET (a version's limit, not a mistake).
# The recommendation read is not among them: it answers the engine's result or the sample's.
NOT_AVAILABLE_OPERATIONS = {
    f"POST {BASE}/recommendation/regenerate",
    f"POST {BASE}/findings/{{findingId}}/determinations",
    f"POST {BASE}/proposals/{{proposalId}}/approvals",
    f"POST {BASE}/proposals/{{proposalId}}/export",
    f"POST {BASE}/consents",
    f"POST {BASE}/proposals/{{proposalId}}/sent",
    f"POST {BASE}/proposals/{{proposalId}}/replies",
    f"POST {BASE}/proposals/{{proposalId}}/legs",
    f"POST {BASE}/proposals/{{proposalId}}/close",
    f"POST {BASE}/proposals/{{proposalId}}/resubmit",
    # F06: a decision on a credit is stored only in engine mode
    f"POST {BASE}/unmatched-credits/{{statementLineId}}/decision",
    f"DELETE {BASE}/unmatched-credits/{{statementLineId}}/decision",
}

# What each enum gains, and nothing else (the removals are in REMOVED_ENUM_VALUES).
ADDED_ENUM_VALUES = {
    "TieStrength": {"NONE"},
    "EvidenceKind": {"SHIPMENT", "CONTRACT_ROW", "BOOK_ROW", "REFUND", "CASH_DAY"},
    "ErrorCode": {"ROLE_NOT_ALLOWED", "NOT_AVAILABLE_YET", "BOOKS_NEED_SECOND_PERSON"},
    "DifferenceType": {"NOT_ASSESSED"},
    # what a blank payout date says when money arrived with no capture
    "BlankReason": {"TRANSFER_UNCONFIRMED", "PARTIAL_PAYMENT"},
    "LabelCode": {"CONFLICTING_EVIDENCE", "NOT_YET_ASSESSED", "CAUSE_PENDING"},
    "Agreement": {"PARTIAL", "NO_OPINION"},
    # following a case until it is closed (feature list F20)
    "ProposalState": {"SENT", "CLOSED"},
    "AuditEventType": {
        "PROPOSAL_SENT",
        "PARTNER_REPLY_RECORDED",
        "LEG_RECORDED",
        "PROPOSAL_CLOSED",
        "PROPOSAL_RESUBMITTED",
        "PROPOSAL_DRAFT_REWORDED",
    },
}
NEW_ENUMS = {
    "PartStatus",
    "NoRecheckReason",
    "RuleOutcome",
    "HypothesisStatus",
    "AddMethod",
    "VpbankRanking",
    "NotRankedReason",
    "CoveredType",
    "FigureCode",
    # following a case until it is closed (feature list F20)
    "CaseStage",
    "ClosureKind",
    "CloseBasis",
    "ReversalLeg",
    "LegStatus",
    "ReplyOutcome",
    "CreditStatus",
    "CreditDecisionKind",
    "HolderKind",
    "ReceivableStatus",
    "RevenueBridgeLine",
    "NonSalesCreditKind",
    "CreditReconcilingLine",
    # the case file: the source values of the evidence, and what became of the AI's answers
    "RecordStatus",
    "CheckDisposition",
    "StandInReason",
    "RefundDeductedOn",
    "LetterDetailKind",
    # the case file: the amount due taken apart, and what the books miss
    "DuePart",
    "BookItem",
}

# The only new response fields that carry a default, with their type.
DEFAULTED_FIELDS = {
    "JournalLine.orderId": "null|string",
    "ApprovalRecord.role": "UserRole|null",
    "ApprovalRecord.note": "null|string",
    "Proposal.approvalRuleText": "BilingualText|null",
    "Proposal.secondApproverMissing": "boolean",
    "Finding.waiting": "Waiting|null",
    "Finding.uncovered": "list[UncoveredFinding]",
    "Finding.needsPerson": "boolean",
    # the channel recommendation (architecture sections 7 and 8.1)
    "Figure.code": "FigureCode|null",
    "Figure.caption": "BilingualText|null",
    "Figure.valueVndHigh": "integer|null",
    "Figure.valueBpsHigh": "integer|null",
    "Figure.valueCount": "integer|null",
    "Figure.valueBusinessDays": "integer|null",
    "Figure.valueDays": "null|string",
    "Figure.ratio": "Ratio|null",
    "Figure.labels": "list[LabelCode]",
    "Figure.excludesVat": "boolean",
    "Figure.termId": "null|string",
    "Figure.productText": "null|string",
    "Figure.productLabel": "BilingualText|null",
    "Figure.sourceUrl": "null|string",
    "Figure.effectiveDate": "null|string:date",
    "Figure.retrievedOn": "null|string:date",
    "Figure.pricedOn": "list[string]",
    "VpbankBlock.covers": "CoveredType|null",
    "VpbankBlock.ranking": "VpbankRanking",
    "VpbankBlock.notRankedReasons": "list[NotRankedReason]",
    "VpbankBlock.betterIfText": "BilingualText|null",
    "ChannelVerdict.reason": "BilingualText|null",
    "ChannelVerdict.alternativeProvider": "null|string",
    "ChannelVerdict.movedProviders": "list[string]",
    "ChannelVerdict.addMethod": "AddMethod|null",
    "ChannelVerdict.providers": "list[ProviderFacts]",
    "ChannelVerdict.vpbankBlocks": "list[VpbankBlock]",
    "Recommendation.merchantVerdicts": "list[ChannelVerdict]",
    # the answer a person recorded, and the two orders it is about
    "OrderDetail.determination": "RecordedDetermination|null",
    "Finding.linkConflict": "LinkConflict|null",
    # a decision put off, and every proposal the case has had
    "Finding.deferred": "boolean",
    "OrderDetail.proposalIds": "list[string]",
    # F06: what the bank statement says about an order
    "OrderDetail.bookedWithoutCredit": "BookedWithoutCredit|null",
    "OrderDetail.creditMatch": "OrderCreditMatch|null",
    # the investigation store
    "CheckResult.outcome": "RuleOutcome|null",
    "InvestigationResult.explanation": "BilingualText|null",
    "InvestigationResult.hypotheses": "list[InvestigationHypothesis]",
    "InvestigationResult.conclusionUnderAllHypotheses": "BilingualText|null",
    "Investigation.references": "list[InvestigationReference]",
    "InvestigationStep.recordIds": "list[string]",
    "InvestigationStep.isError": "boolean",
    # following a case until it is closed (feature list F20)
    "Proposal.lifecycle": "CaseStage|null",
    "Proposal.closureKind": "ClosureKind",
    "Proposal.daysOpen": "integer",
    "Proposal.sentAt": "null|string:date-time",
    "Proposal.sentBy": "null|string",
    "Proposal.closedAt": "null|string:date-time",
    "Proposal.closedBy": "null|string",
    "Proposal.closeBasis": "CloseBasis|null",
    "Proposal.closeReason": "null|string",
    "Proposal.closingCreditId": "null|string",
    "Proposal.legs": "list[CaseLeg]",
    "Proposal.replies": "list[PartnerReply]",
    # the case file: the source values of the evidence
    "EvidenceRecord.partnerRef": "null|string",
    "EvidenceRecord.status": "RecordStatus|null",
    "OrderDetail.missingCredit": "MissingCredit|null",
    # the case file: the amount due taken apart, and what the books miss
    "OrderDetail.dueLines": "list[DueLine]",
    "OrderDetail.booksGap": "BooksGap|null",
    # the case file: what holds for a mis-linked payment whichever link is right
    "OrderDetail.unpaidEitherWayVnd": "integer|null",
    # the case file: what the AI asks, and what became of its answers
    "InvestigationResult.actionSummary": "BilingualText|null",
    "InvestigationResult.question": "BilingualText|null",
    "Investigation.attempts": "list[InvestigationAttempt]",
    "Investigation.standIn": "StandIn|null",
    "Investigation.refund": "CaseRefund|null",
    "Proposal.letter": "ProposalLetter|null",
}

AVAILABILITY_PARTS = (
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


def contract() -> dict[str, Any]:
    document: dict[str, Any] = create_app(None).openapi()
    return document


def schemas() -> dict[str, Any]:
    found: dict[str, Any] = contract()["components"]["schemas"]
    return found


def operations() -> set[str]:
    return {
        f"{method.upper()} {path}" for path, ops in contract()["paths"].items() for method in ops
    }


def signature(prop: dict[str, Any]) -> str:
    """The type of a field as `contract_baseline` writes it."""
    if "$ref" in prop:
        return str(prop["$ref"]).rsplit("/", 1)[-1]
    if "anyOf" in prop:
        return "|".join(sorted(signature(p) for p in prop["anyOf"]))
    if "allOf" in prop:
        return "&".join(signature(p) for p in prop["allOf"])
    kind = prop.get("type", "?")
    if kind == "array":
        return f"list[{signature(prop['items'])}]"
    if kind == "object" and "additionalProperties" in prop:
        return f"map[{signature(prop['additionalProperties'])}]"
    return f"{kind}:{prop['format']}" if "format" in prop else str(kind)


def fields_now() -> dict[str, str]:
    return {
        f"{name}.{prop}": signature(spec)
        for name, schema in schemas().items()
        for prop, spec in schema.get("properties", {}).items()
    }


def enums_now() -> dict[str, set[str]]:
    return {n: set(s["enum"]) for n, s in schemas().items() if "enum" in s}


def baseline_fields() -> dict[str, str]:
    return dict(line.split("=", 1) for line in FIELDS.strip().splitlines())


def required(name: str) -> set[str]:
    return set(schemas()[name].get("required", []))


# --- the 403 and the new codes ----------------------------------------------------------------


def test_ac1_error_code_lists_role_not_allowed() -> None:
    assert "ROLE_NOT_ALLOWED" in enums_now()["ErrorCode"]


@pytest.mark.parametrize(
    "operation",
    [
        f"POST {BASE}/consents",
        f"POST {BASE}/findings/{{findingId}}/determinations",
        f"POST {BASE}/proposals/{{proposalId}}/approvals",
        f"POST {BASE}/proposals/{{proposalId}}/export",
    ],
)
def test_ac1_each_write_route_of_a_role_documents_a_403(operation: str) -> None:
    method, path = operation.split(" ", 1)
    responses = contract()["paths"][path][method.lower()]["responses"]
    assert "403" in responses, f"{operation} does not document a 403 answer"
    schema = responses["403"]["content"]["application/json"]["schema"]
    assert str(schema["$ref"]).endswith("/ErrorResponse")


def test_ac2_not_an_approver_is_in_no_part_of_the_contract() -> None:
    assert "NOT_AN_APPROVER" not in json.dumps(contract())


def test_ac2_not_an_approver_is_not_a_code_of_the_api() -> None:
    from mra.api.errors import ErrorCode

    assert "NOT_AN_APPROVER" not in {c.value for c in ErrorCode}


# --- the differences, the labels and the investigations POST ------------------------------------


def test_ac3_difference_type_and_label_code_gain_their_values() -> None:
    enums = enums_now()
    assert enums["DifferenceType"] == {
        "DELAY",
        "LOSS",
        "EXCESS",
        "BOOKKEEPING",
        "NONE",
        "NOT_ASSESSED",
    }
    assert enums["LabelCode"] == {
        "ASSUMED_CARD_RAIL",
        "PROJECTION",
        "REPORTING_CONVENTION",
        "CONFLICTING_EVIDENCE",
        "NOT_YET_ASSESSED",
        "CAUSE_PENDING",
    }


def test_ac4_the_investigation_start_is_not_in_the_contract() -> None:
    assert f"POST {BASE}/orders/{{orderId}}/investigations" not in operations()
    assert "InvestigationRequest" not in schemas()
    assert "InvestigationRequest" not in json.dumps(contract())


def test_ac4_the_contract_has_36_operations_on_32_paths() -> None:
    document = contract()
    assert len(document["paths"]) == 32
    # 27 with the period revenue and the receivables by holder, plus the four of F06 and the five
    # steps of a case after approval (F20)
    assert len(operations()) == 36


def test_ac4_the_path_answers_404_in_sample_mode_and_stores_nothing(sample_app: Any) -> None:
    owner = signed_in(sample_app, "DEMO-USER-A-OWNER")
    # an order the sample has, so the answer comes from the path and not from a missing order
    order = owner.get("/api/merchants/DEMO-SHOP-A/orders").json()["data"][0]["orderId"]
    for body in ({}, {"force": True}):
        response = owner.post(
            f"/api/merchants/DEMO-SHOP-A/orders/{order}/investigations", json=body
        )
        assert_error(response, 404, "NOT_FOUND")


def test_ac4_the_path_answers_404_in_engine_mode_and_stores_nothing(
    mini_app: Any, mini_db: Any
) -> None:
    owner = client_of(mini_app, "MERCHANT_OWNER", MINI_A)
    before = db_rows(mini_db)
    for body in ({}, {"force": True}):
        response = owner.post(f"/api/merchants/{MINI_A}/orders/ORD-0001/investigations", json=body)
        assert_error(response, 404, "NOT_FOUND")
    assert db_rows(mini_db) == before


# --- the export pack ------------------------------------------------------------------------


def test_ac5_the_export_pack_keeps_its_fields_and_gains_seven_required_ones() -> None:
    pack = schemas()["ExportPack"]
    kept = {
        "proposalId",
        "state",
        "title",
        "draft",
        "journalLines",
        "referenceDates",
        "evidenceRecordIds",
        "notice",
    }
    gained = {
        "head",
        "approvals",
        "components",
        "actionAmountVnd",
        "findingIds",
        "findingSnapshotHash",
        "exportedAt",
    }
    assert set(pack["properties"]) == kept | gained
    assert gained <= required("ExportPack"), "a new field of the pack has a default"
    fields = fields_now()
    assert fields["ExportPack.head"] == "string"
    assert fields["ExportPack.approvals"] == "list[ApprovalRecord]"
    assert fields["ExportPack.components"] == "list[ComponentDetail]"
    assert fields["ExportPack.actionAmountVnd"] == "integer"
    assert fields["ExportPack.findingIds"] == "list[string]"
    assert fields["ExportPack.findingSnapshotHash"] == "string"
    assert fields["ExportPack.exportedAt"] == "string:date-time"


def test_ac5_a_component_detail_has_exactly_its_six_fields() -> None:
    fields = {k: v for k, v in fields_now().items() if k.startswith("ComponentDetail.")}
    assert fields == {
        "ComponentDetail.kind": "ActionComponent",
        "ComponentDetail.recipientKind": "RecipientKind",
        "ComponentDetail.recipientRef": "null|string",
        "ComponentDetail.ownerTeam": "string",
        "ComponentDetail.amountVnd": "integer",
        "ComponentDetail.changesBooks": "boolean",
    }


# --- additive only ----------------------------------------------------------------------------


def test_ac6_only_the_investigation_start_leaves_the_operations() -> None:
    removed = set(OPERATIONS) - operations()
    assert removed == set(REMOVED_OPERATIONS)


def test_ac6_only_the_named_enum_values_and_schemas_leave() -> None:
    now = enums_now()
    gone = {
        f"{n}.{v}"
        for n, text in ENUMS.items()
        for v in text.split(",")
        if v not in now.get(n, set())
    }
    assert gone == set(REMOVED_ENUM_VALUES)
    assert set(schemas()) & set(REMOVED_SCHEMAS) == set()
    old_names = {line.split(".", 1)[0] for line in baseline_fields()}
    missing = {n for n in old_names | set(ENUMS) if n not in schemas()}
    assert missing == set(REMOVED_SCHEMAS)


def test_ac6_no_field_is_removed_or_changes_its_type() -> None:
    now = fields_now()
    left = {k for k in baseline_fields() if k.split(".", 1)[0] not in REMOVED_SCHEMAS} - set(now)
    assert sorted(left) == [], "a field left the contract"
    changed = {
        k: (old, now[k]) for k, old in baseline_fields().items() if k in now and now[k] != old
    }
    assert changed == CHANGED_FIELD_TYPES, "a field changed its type, other than the one listed"


def test_ac7_the_contract_has_no_path_outside_the_documented_ones() -> None:
    assert set(contract()["paths"]) == FINAL_PATHS


@pytest.mark.parametrize(
    ("method", "url"),
    [("get", "/api/bank/portfolio"), ("post", "/api/merchants/DEMO-SHOP-A/questions")],
)
def test_ac7_the_portfolio_and_the_questions_routes_do_not_exist(
    sample_app: Any, method: str, url: str
) -> None:
    client = signed_in(sample_app, "DEMO-USER-BANK" if "bank" in url else "DEMO-USER-A-OWNER")
    assert_error(client.request(method, url), 404, "NOT_FOUND")


# --- what is added, and what carries a default ------------------------------------------------


def test_ac141_each_enum_gains_exactly_the_values_the_change_names() -> None:
    now = enums_now()
    for name, text in ENUMS.items():
        before = set(text.split(","))
        removed = {v for v in before if f"{name}.{v}" in REMOVED_ENUM_VALUES}
        expected = (before - removed) | ADDED_ENUM_VALUES.get(name, set())
        assert now[name] == expected, name


def test_ac141_the_new_enums_are_the_named_ones_with_their_values() -> None:
    now = enums_now()
    assert set(now) - set(ENUMS) == NEW_ENUMS
    assert now["NonSalesCreditKind"] == {
        "OWNER_TOPUP",
        "BANK_INTEREST",
        "UNKNOWN_ORIGIN",
        "UNATTRIBUTED_PAYOUT",
    }
    assert now["CreditReconcilingLine"] == {
        "CASH_AT_COUNTER",
        "REFUND_BATCHES",
        "CHARGEBACKS",
        "COSTS_NETTED_IN_PAYOUTS",
        "PAYOUT_DIFFERENCES",
        "NOT_RECONCILED_BY_LINE",
    }
    assert now["RevenueBridgeLine"] == {
        "SALES_RECEIVED",
        "PAYMENT_FEE",
        "COMMISSION",
        "CONTRACT_DEDUCTION",
        "SELLER_SHIPPING",
        "LATE_DELIVERY_PENALTY",
        "PLATFORM_SUBSIDY",
        "BUYER_SHIPPING",
        "RETURNS_AND_CANCELLATIONS",
        "ON_THE_WAY",
        "OPEN_OWED",
        "OPEN_HELD",
        "CASH_DAY_CONVENTION",
        "NOT_ASSESSED",
    }
    assert now["DuePart"] == {
        "SELLING_PRICE",
        "PLATFORM_SUBSIDY",
        "BUYER_SHIPPING",
        "PAYMENT_FEE",
        "COMMISSION",
        "CONTRACT_DEDUCTION",
        "SELLER_SHIPPING",
        "LATE_DELIVERY_PENALTY",
        "REFUND",
    }
    assert now["BookItem"] == {"PAYMENT_FEE", "COMMISSION", "WITHHOLDING", "PLATFORM_SUBSIDY"}
    assert now["PartStatus"] == {"REAL", "SAMPLE", "NOT_AVAILABLE"}
    assert now["NoRecheckReason"] == {"AWAITING_DELIVERY"}
    assert now["RuleOutcome"] == {"PASSED", "FIRED", "NOT_APPLICABLE", "NOT_RUN"}
    assert now["HypothesisStatus"] == {"SUPPORTED", "REJECTED", "UNRESOLVED"}
    assert now["AddMethod"] == {
        "PREPAID_AT_CHECKOUT",
        "DYNAMIC_QR_PER_ORDER",
        "SEPARATE_BUSINESS_ACCOUNT",
    }
    assert now["VpbankRanking"] == {
        "VPBANK_CHEAPER",
        "VPBANK_COSTLIER",
        "NOT_DECIDED",
        "NOT_RANKED",
    }
    assert now["NotRankedReason"] == {
        "NOT_DIRECT",
        "NOT_ALL_PRICED",
        "RESTS_ON_ASSUMPTION",
        "LOW_VOLUME",
        "MONTHLY_FEES_NOT_COMPUTED",
    }
    assert now["CoveredType"] == {
        "VIETQR",
        "TRANSFER",
        "QR_GATEWAY",
        "EWALLET",
        "CARD",
        "COD",
        "ESCROW",
        "PREPAID_AT_CHECKOUT",
        "DYNAMIC_QR_PER_ORDER",
    }
    kinds = {"CARRIER", "MARKETPLACE", "WALLET", "BANK", "GATEWAY", "UNKNOWN", "CUSTOMER"}
    assert now["HolderKind"] == kinds
    assert now["ReceivableStatus"] == {"OVERDUE", "IN_TERM"}
    from tests.core.recommend_support import FIGURE_CODES

    assert now["FigureCode"] == set(FIGURE_CODES)


def test_ac141_nothing_that_stays_is_dropped_or_invented() -> None:
    now = enums_now()
    assert "ACCEPT_AGENT" in now["DeterminationAnswer"]
    assert "BANK" in now["RecipientKind"]
    assert "NONE" not in now["RecipientKind"]


def test_ac142_the_new_fields_with_a_default_are_exactly_the_named_ones() -> None:
    now, before = fields_now(), baseline_fields()
    new_in_old_schemas = {
        k
        for k in now
        if k not in before and k.split(".", 1)[0] in {f.split(".", 1)[0] for f in before}
    }
    request_models = {n for n in schemas() if n.endswith("Request")}
    with_default = {
        k
        for k in new_in_old_schemas
        if k.split(".", 1)[0] not in request_models
        and k.split(".", 1)[1] not in required(k.split(".", 1)[0])
    }
    assert with_default == set(DEFAULTED_FIELDS)
    for field, kind in DEFAULTED_FIELDS.items():
        assert now[field] == kind, field


def test_ac142_a_wait_and_an_uncovered_finding_have_their_fields() -> None:
    fields = fields_now()
    assert fields["Waiting.stillDueVnd"] == "integer"
    assert fields["Waiting.recheckDate"] == "null|string:date"
    assert fields["Waiting.noRecheckReason"] == "NoRecheckReason|null"
    assert fields["UncoveredFinding.findingId"] == "string"
    assert fields["UncoveredFinding.code"] == "string"


# --- the 501 and the availability of the parts -------------------------------------------------


def test_ac143_not_available_is_documented_on_exactly_twelve_operations() -> None:
    found = set()
    for path, ops in contract()["paths"].items():
        for method, operation in ops.items():
            if "501" in operation["responses"]:
                found.add(f"{method.upper()} {path}")
                schema = operation["responses"]["501"]["content"]["application/json"]["schema"]
                assert str(schema["$ref"]).endswith("/ErrorResponse")
    assert found == NOT_AVAILABLE_OPERATIONS
    assert "NOT_AVAILABLE_YET" in enums_now()["ErrorCode"]


# AC-17 (the two `test_ac17_*` tests below): the number is the measures criterion AC-17 of
# `backend/tests/core/ACCEPTANCE_MEASURES.md` (the contract of the measures), not the id 17 of
# `ACCEPTANCE_ROUTES.md` (a user's name).
# The fields the Analyze measures add, by schema, with their type; all are required.
MEASURE_FIELDS = {
    "MeasureRow": {
        "orders": "integer",
        "inTransitOrders": "integer",
        "notAssessedOrders": "integer",
        "moneyMatched": "Rate",
        "fullyMatched": "Rate",
        "effectiveFee": "Rate",
        "contractFee": "Rate",
        "totalDeductionRate": "Rate",
        "contractFeeLabels": "list[LabelCode]",
        "settledOrders": "integer",
        "secondCaptureFeesVnd": "integer",
        "otherDeductionsVnd": "integer",
        "periodCostsVnd": "integer|null",
        "oldestOwedDays": "integer|null",
        "oldestHeldDays": "integer|null",
    },
    "DeductionBreakdown": {"totalVnd": "integer", "assumedCardRailVnd": "integer"},
    "SettlementSpeed": {"onTime": "Rate", "unpaidPastGrace": "integer"},
    "ExposureBreakdown": {"reportingConventionVnd": "integer"},
    "MeasureSheet": {"total": "MeasureRow"},
    "Pile": {"parts": "ExposureBreakdown"},
    "Piles": {"notAssessed": "Pile"},
    "OverviewTotals": {"earnedParts": "ExposureBreakdown", "tiesOut": "boolean"},
    "MerchantOverview": {"earnedParts": "ExposureBreakdown", "tiesOut": "boolean"},
    "PriorityItem": {"labels": "list[LabelCode]"},
}


def test_ac17_the_measure_fields_are_exactly_the_listed_ones() -> None:
    now, before = fields_now(), baseline_fields()
    for schema, wanted in MEASURE_FIELDS.items():
        added = {k.split(".", 1)[1]: v for k, v in now.items() if k.startswith(f"{schema}.")}
        added = {name: kind for name, kind in added.items() if f"{schema}.{name}" not in before}
        assert added == wanted, schema
        assert set(wanted) <= required(schema), f"a new field of {schema} has a default"
    rate = {k.split(".", 1)[1]: v for k, v in now.items() if k.startswith("Rate.")}
    assert rate == {
        "numerator": "integer",
        "denominator": "integer",
        "sampleOrders": "integer",
        "bps": "integer|null",
        "lowVolume": "boolean",
    }
    assert required("Rate") == set(rate)
    assert "Rate" not in {line.split(".", 1)[0] for line in before}


def test_ac17_the_bank_summarys_recommendation_is_nullable_and_required() -> None:
    assert fields_now()["BankMerchantSummary.recommendation"] == "Recommendation|null"
    assert "recommendation" in required("BankMerchantSummary")


def test_ac144_meta_gains_the_required_availability() -> None:
    assert "availability" in required("Meta")
    assert fields_now()["Meta.availability"] == "Availability"
    properties = schemas()["Availability"]["properties"]
    assert set(properties) == {*AVAILABILITY_PARTS, "writesStored"}
    assert required("Availability") == set(properties), "a part has a default"
    for part in AVAILABILITY_PARTS:
        assert signature(properties[part]) == "PartStatus", part
    assert signature(properties["writesStored"]) == "boolean"


# --- no route changes or deletes what the trail holds ------------------------------------------


def test_ac96_the_contract_has_no_put_or_patch_and_two_deletes() -> None:
    methods = {(method, path) for path, ops in contract()["paths"].items() for method in ops}
    assert not {m for m, _ in methods if m in ("put", "patch")}
    assert {p for m, p in methods if m == "delete"} == {
        "/api/session",
        f"{BASE}/unmatched-credits/{{statementLineId}}/decision",
    }


def test_the_mini_data_set_exists_for_the_engine_tests() -> None:
    assert (MINI_ROOT / "data" / "_manifest.json").is_file()
