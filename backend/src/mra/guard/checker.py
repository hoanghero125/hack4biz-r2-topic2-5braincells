"""Deterministic output checker (C1–C11) and agreement scoring (architecture.md 4.6 & 4.7).

Reads the single authoritative action policy from `mra.core.policy` (`NoAction`, `Wait`,
`ProposalPlan`, `POLICY_TABLE`) — never duplicates policy rules.
"""

from __future__ import annotations

import logging
import re
import unicodedata
from collections.abc import Iterable
from dataclasses import dataclass
from enum import StrEnum
from typing import Any

from pydantic import ValidationError

from mra.agent.types import (
    ALLOWED_FINDING_REFS,
    BilingualText,
    FactRegistry,
    InvestigationResult,
    OwnerTeam,
)
from mra.core.policy import (
    CUSTOMER_ACTIONS,
    POLICY_TABLE,
    Action,
    NoAction,
    NoActionReason,
    ProposalPlan,
    Wait,
    policy_row,
)
from mra.core.sizing import OrderAssessment

logger = logging.getLogger(__name__)

PolicyDecision = NoAction | Wait | ProposalPlan

_REF_PATTERN = re.compile(r"\{\{([^{}]+)\}\}")

# Whole-word patterns (W-17): avoid substring false positives like "purchase" -> "chase"
# or negated phrases like "not a loss" / "not overdue" / "không mất tiền".
_IN_WINDOW_LOSS_EN = re.compile(
    r"(?<!\bnot\s)(?<!\bnot a\s)(?<!\bno\s)"
    r"\b(revenue\s+loss|lost\s+money|overdue|file\s+a\s+claim|chase)\b",
    re.IGNORECASE,
)
_IN_WINDOW_LOSS_VI = re.compile(
    r"(?<!không\s)(?<!chưa\s)\b(mất\s+tiền|thất\s+thoát|quá\s+hạn|đòi\s+tiền|khiếu\s+nại)\b",
    re.IGNORECASE,
)
_NO_CONTACT_EN = re.compile(
    r"\b(collect\s+from\s+(the\s+)?customer|ask\s+(the\s+)?customer\s+to\s+pay"
    r"|contact\s+(the\s+)?customer\s+to\s+pay)\b",
    re.IGNORECASE,
)
_NO_CONTACT_VI = re.compile(
    r"\b(thu\s+tiền\s+khách|liên\s+hệ\s+khách\s+hàng\s+để\s+thu"
    r"|yêu\s+cầu\s+khách\s+thanh\s+toán)\b",
    re.IGNORECASE,
)

_OWNER_LOOKUP: dict[str, OwnerTeam] = {
    "merchant_finance": "merchant_finance",
    "payment_ops": "payment_ops",
    "marketplace_ops": "marketplace_ops",
    "carrier_ops": "carrier_ops",
    "bank_recon": "bank_recon",
    "store_ops": "store_ops",
}

# Single source of truth for prompt-doc generation & auditing (architecture.md 4.7)
CHECK_RULES: tuple[tuple[str, str, str], ...] = (
    ("C1", "FAILED", "Valid JSON schema, allowed stop_reason, and order_id matches assessed order"),
    ("C2", "REJECT", "Every {{ref}} token resolves in FactRegistry or ALLOWED_FINDING_REFS"),
    ("C3", "REJECT", "No decimal digits or Unicode numeric characters outside {{ref}} tokens"),
    ("C4", "REJECT", "In-window orders (Wait) permit only WAIT with recipient NONE"),
    ("C5", "REJECT", "Components and recipient comply with core.policy.decide for this order"),
    ("C6", "REJECT", "Customer contact blocked whenever any finding forbids customer contact"),
    ("C7", "WARNING", "Wrong owner_team is replaced with core.policy's authoritative owner"),
    ("C8", "REJECT", "No diacritic-folded sensitive/PII values appear in prose"),
    ("C9", "REJECT", "No out-of-scope record IDs cited (logged with merchant, order, id)"),
    ("C10", "PERSON", "Requires >=1 SUPPORTED hypothesis and >=2 evidence refs (else person)"),
    ("C11", "REJECT", "No in-window loss/claim wording or forbidden customer-collection wording"),
)


class CheckSeverity(StrEnum):
    FAILED = "FAILED"
    REJECT = "REJECT"
    PERSON = "PERSON"
    WARNING = "WARNING"


class CheckDisposition(StrEnum):
    PASS = "PASS"
    PASS_WITH_WARNINGS = "PASS_WITH_WARNINGS"
    ROUTE_TO_PERSON = "ROUTE_TO_PERSON"
    REJECT = "REJECT"
    FAILED = "FAILED"


class Agreement(StrEnum):
    AGREE = "AGREE"
    PARTIAL = "PARTIAL"
    DISAGREE = "DISAGREE"
    NO_OPINION = "NO_OPINION"
    NOT_RUN = "NOT_RUN"
    FAILED = "FAILED"


@dataclass(frozen=True, slots=True)
class CheckIssue:
    rule: str
    severity: CheckSeverity
    message: str
    field: str | None = None


@dataclass(frozen=True, slots=True)
class CheckReport:
    disposition: CheckDisposition
    issues: tuple[CheckIssue, ...]
    corrected_result: InvestigationResult | None = None
    owner_replaced_with: OwnerTeam | None = None
    scope_violation: bool = False

    @property
    def passed(self) -> bool:
        return self.disposition in (
            CheckDisposition.PASS,
            CheckDisposition.PASS_WITH_WARNINGS,
            CheckDisposition.ROUTE_TO_PERSON,
        )


def _fold(text: str) -> str:
    """Case-fold, strip Vietnamese diacritics, and collapse whitespace for C8 matching."""
    nfkd = unicodedata.normalize("NFKD", text)
    stripped = "".join(ch for ch in nfkd if not unicodedata.combining(ch))
    stripped = stripped.replace("đ", "d").replace("Đ", "D")
    return " ".join(stripped.casefold().split())


def _has_numeric_char(text: str) -> bool:
    """True if text contains any decimal digit or Unicode numeric character (X-13)."""
    return any(ch.isdigit() or unicodedata.numeric(ch, None) is not None for ch in text)


def _iter_bilingual_fields(result: InvestigationResult) -> list[tuple[str, BilingualText]]:
    fields: list[tuple[str, BilingualText]] = [
        ("explanation", result.explanation),
        ("proposed_action.plain_summary", result.proposed_action.plain_summary),
        ("proposed_action.draft", result.proposed_action.draft),
    ]
    if result.conclusion_under_all_hypotheses is not None:
        fields.append(("conclusion_under_all_hypotheses", result.conclusion_under_all_hypotheses))
    if result.human_determination.question is not None:
        fields.append(("human_determination.question", result.human_determination.question))
    for idx, hyp in enumerate(result.hypotheses):
        fields.append((f"hypotheses[{idx}].statement", hyp.statement))
    return fields


def _strip_refs(text: str) -> str:
    return _REF_PATTERN.sub("", text)


def _extract_refs(text: str) -> list[str]:
    return [m.group(1).strip() for m in _REF_PATTERN.finditer(text)]


def _expected_owner(decision: PolicyDecision) -> OwnerTeam | None:
    if isinstance(decision, (ProposalPlan, Wait)):
        return _OWNER_LOOKUP.get(decision.owner_team)
    return None


def _allowed_recipients(decision: PolicyDecision) -> frozenset[str]:
    if isinstance(decision, Wait):
        return frozenset({"NONE"})
    if isinstance(decision, NoAction):
        if decision.reason is NoActionReason.MATCHED:
            return frozenset({"NONE"})
        return frozenset({"INTERNAL"})
    # ProposalPlan
    recipients: set[str] = {decision.recipient_kind.value}
    for comp in decision.components:
        recipients.add(comp.recipient_kind.value)
    return frozenset(recipients)


def check(
    result: InvestigationResult | dict[str, Any] | None,
    registry: FactRegistry,
    assessment: OrderAssessment,
    decision: PolicyDecision,
    *,
    stop_reason: str | None = None,
    sensitive_values: Iterable[str] = (),
    scope_record_ids: frozenset[str] | None = None,
) -> CheckReport:
    """Run all 11 deterministic guard rules C1–C11 using `core.policy.decide`'s decision."""
    issues: list[CheckIssue] = []

    # C1: stop_reason, schema shape, and order_id match (X-5, W-15)
    if stop_reason in ("max_tokens", "refusal"):
        issues.append(
            CheckIssue(
                rule="C1",
                severity=CheckSeverity.FAILED,
                message=f"Turn ended with disallowed stop_reason={stop_reason!r}",
            )
        )
        return CheckReport(disposition=CheckDisposition.FAILED, issues=tuple(issues))

    if result is None:
        issues.append(
            CheckIssue(rule="C1", severity=CheckSeverity.FAILED, message="Result is missing")
        )
        return CheckReport(disposition=CheckDisposition.FAILED, issues=tuple(issues))

    if isinstance(result, dict):
        try:
            parsed = InvestigationResult.model_validate(result)
        except ValidationError as exc:
            issues.append(
                CheckIssue(
                    rule="C1",
                    severity=CheckSeverity.FAILED,
                    message=f"Schema validation failed: {exc.error_count()} error(s)",
                )
            )
            return CheckReport(disposition=CheckDisposition.FAILED, issues=tuple(issues))
    else:
        parsed = result

    if parsed.order_id != str(assessment.order_id) or str(decision.order_id) != str(
        assessment.order_id
    ):
        issues.append(
            CheckIssue(
                rule="C1",
                severity=CheckSeverity.REJECT,
                message="Result order_id does not match the assessed order.",
                field="order_id",
            )
        )

    bilingual_fields = _iter_bilingual_fields(parsed)
    scope_violation = False

    # Collect all cited references (from prose {{...}} and hypothesis evidence lists)
    all_refs: list[tuple[str, str]] = []
    for field_name, bt in bilingual_fields:
        for ref in _extract_refs(bt.vi):
            all_refs.append((f"{field_name}.vi", ref))
        for ref in _extract_refs(bt.en):
            all_refs.append((f"{field_name}.en", ref))
    for idx, hyp in enumerate(parsed.hypotheses):
        for ref in hyp.evidence_for:
            all_refs.append((f"hypotheses[{idx}].evidence_for", ref))
        for ref in hyp.evidence_against:
            all_refs.append((f"hypotheses[{idx}].evidence_against", ref))

    # C2 (registry grounding) and C9 (merchant scope isolation + audit log, X-12)
    for field_name, ref in all_refs:
        if ref in ALLOWED_FINDING_REFS:
            continue
        rec_id = ref.split(".", 1)[0]
        in_registry = registry.has_ref(ref)
        if scope_record_ids is not None and in_registry and rec_id not in scope_record_ids:
            scope_violation = True
            logger.warning(
                "C9 scope violation: merchant=%s order=%s cited_id=%s",
                assessment.merchant_id,
                assessment.order_id,
                rec_id,
            )
            issues.append(
                CheckIssue(
                    rule="C9",
                    severity=CheckSeverity.REJECT,
                    message=f"Reference {ref!r} points outside merchant scope.",
                    field=field_name,
                )
            )
            continue
        if not in_registry:
            if scope_record_ids is not None and rec_id not in scope_record_ids and "-" in rec_id:
                scope_violation = True
                logger.warning(
                    "C9 ungrounded out-of-scope id: merchant=%s order=%s cited_id=%s",
                    assessment.merchant_id,
                    assessment.order_id,
                    rec_id,
                )
                issues.append(
                    CheckIssue(
                        rule="C9",
                        severity=CheckSeverity.REJECT,
                        message=f"Reference {ref!r} is outside merchant scope.",
                        field=field_name,
                    )
                )
            else:
                issues.append(
                    CheckIssue(
                        rule="C2",
                        severity=CheckSeverity.REJECT,
                        message=f"Reference {ref!r} not found in FactRegistry.",
                        field=field_name,
                    )
                )

    # C3: No digits or Unicode numeric characters outside {{...}} tokens (X-13)
    for field_name, bt in bilingual_fields:
        for lang, text in (("vi", bt.vi), ("en", bt.en)):
            stripped = _strip_refs(text)
            if _has_numeric_char(stripped):
                issues.append(
                    CheckIssue(
                        rule="C3",
                        severity=CheckSeverity.REJECT,
                        message="Prose contains raw digits or numeric characters outside {{ref}}.",
                        field=f"{field_name}.{lang}",
                    )
                )

    # C4 & C5: Action components and recipient against `core.policy.decide` (X-2, X-11, W-14)
    comps = parsed.proposed_action.components
    comp_set = set(comps)
    recipient = parsed.proposed_action.recipient
    pol = decision.policy

    if pol.wait_only or isinstance(decision, Wait):
        if comp_set != {"WAIT"} or recipient != "NONE":
            issues.append(
                CheckIssue(
                    rule="C4",
                    severity=CheckSeverity.REJECT,
                    message="In-window order permits only WAIT with recipient NONE.",
                    field="proposed_action",
                )
            )
    elif isinstance(decision, NoAction):
        if decision.reason is NoActionReason.MATCHED:
            if comp_set != {"WAIT"} or recipient != "NONE":
                issues.append(
                    CheckIssue(
                        rule="C5",
                        severity=CheckSeverity.REJECT,
                        message="Matched order permits only WAIT with recipient NONE.",
                        field="proposed_action",
                    )
                )
        else:
            # NOT_ASSESSED or DEFERRED: internal review only (X-2)
            if not comps or not comp_set.issubset({"INTERNAL_REVIEW"}) or recipient != "INTERNAL":
                issues.append(
                    CheckIssue(
                        rule="C5",
                        severity=CheckSeverity.REJECT,
                        message=(
                            f"Order with NoAction({decision.reason.value}) permits only "
                            "INTERNAL_REVIEW to INTERNAL."
                        ),
                        field="proposed_action",
                    )
                )
    else:
        allowed_strs = {a.value for a in pol.allowed}
        required_strs = {a.value for a in pol.required}
        one_of_strs = {a.value for a in pol.one_of}
        never_strs = {a.value for a in pol.never}

        if not comps:
            issues.append(
                CheckIssue(
                    rule="C5",
                    severity=CheckSeverity.REJECT,
                    message="proposed_action.components must not be empty.",
                    field="proposed_action.components",
                )
            )
        for c in comps:
            if c in never_strs or (allowed_strs and c not in allowed_strs):
                issues.append(
                    CheckIssue(
                        rule="C5",
                        severity=CheckSeverity.REJECT,
                        message=(
                            f"Component {c!r} is disallowed by core policy for {pol.cause_code}."
                        ),
                        field="proposed_action.components",
                    )
                )
        missing_req = required_strs - comp_set
        if missing_req:
            issues.append(
                CheckIssue(
                    rule="C5",
                    severity=CheckSeverity.REJECT,
                    message=f"Missing required component(s): {sorted(missing_req)}.",
                    field="proposed_action.components",
                )
            )
        if one_of_strs and not (comp_set & one_of_strs):
            issues.append(
                CheckIssue(
                    rule="C5",
                    severity=CheckSeverity.REJECT,
                    message=f"Must include at least one of {sorted(one_of_strs)}.",
                    field="proposed_action.components",
                )
            )
        allowed_recips = _allowed_recipients(decision)
        if recipient not in allowed_recips:
            issues.append(
                CheckIssue(
                    rule="C5",
                    severity=CheckSeverity.REJECT,
                    message=f"Recipient {recipient!r} not in allowed {sorted(allowed_recips)}.",
                    field="proposed_action.recipient",
                )
            )

    # C6: Customer contact forbidden across decision policy AND all findings (W-14)
    any_finding_forbids = pol.customer_contact_forbidden or any(
        policy_row(f.code).customer_contact_forbidden
        for f in assessment.findings
        if f.code in POLICY_TABLE
    )
    customer_action_strs = {a.value for a in CUSTOMER_ACTIONS}
    if any_finding_forbids and (recipient == "CUSTOMER" or bool(comp_set & customer_action_strs)):
        issues.append(
            CheckIssue(
                rule="C6",
                severity=CheckSeverity.REJECT,
                message="Customer contact is forbidden for this order's findings.",
                field="proposed_action",
            )
        )

    # C7: Owner check — actually replace owner_team on corrected_result (X-3, W-17)
    corrected_result: InvestigationResult = parsed
    owner_replaced: OwnerTeam | None = None
    expected_owner = _expected_owner(decision)
    if expected_owner is not None and parsed.proposed_action.owner_team != expected_owner:
        owner_replaced = expected_owner
        corrected_action = parsed.proposed_action.model_copy(
            update={"owner_team": expected_owner}
        )
        corrected_result = parsed.model_copy(update={"proposed_action": corrected_action})
        issues.append(
            CheckIssue(
                rule="C7",
                severity=CheckSeverity.WARNING,
                message=(
                    f"Owner {parsed.proposed_action.owner_team!r} replaced with "
                    f"{expected_owner!r}."
                ),
                field="proposed_action.owner_team",
            )
        )

    # C8: Diacritic-folded PII / sensitive values check
    folded_sensitive = [_fold(v) for v in sensitive_values if v and len(v.strip()) >= 3]
    if folded_sensitive:
        for field_name, bt in bilingual_fields:
            for lang, text in (("vi", bt.vi), ("en", bt.en)):
                folded_txt = _fold(_strip_refs(text))
                for needle in folded_sensitive:
                    if needle and needle in folded_txt:
                        issues.append(
                            CheckIssue(
                                rule="C8",
                                severity=CheckSeverity.REJECT,
                                message="Sensitive/PII value appeared in prose.",
                                field=f"{field_name}.{lang}",
                            )
                        )

    # C10: Require >=1 SUPPORTED hypothesis (unless UNDETERMINED) and >=2 evidence refs (X-14)
    if parsed.primary_cause != "NONE":
        supported = [h for h in parsed.hypotheses if h.status == "SUPPORTED"]
        if parsed.primary_cause != "UNDETERMINED" and not supported:
            issues.append(
                CheckIssue(
                    rule="C10",
                    severity=CheckSeverity.PERSON,
                    message="Non-UNDETERMINED result has no SUPPORTED hypothesis.",
                    field="hypotheses",
                )
            )
        elif supported:
            distinct_refs = {ref for h in supported for ref in h.evidence_for}
            if len(distinct_refs) < 2:
                issues.append(
                    CheckIssue(
                        rule="C10",
                        severity=CheckSeverity.PERSON,
                        message="Supported hypothesis cites fewer than 2 distinct references.",
                        field="hypotheses",
                    )
                )

    # C11: Hard REJECT on in-window loss wording or no-contact collection wording (X-3, W-17)
    is_in_window = pol.wait_only or isinstance(decision, Wait)
    for field_name, bt in bilingual_fields:
        vi_clean = _strip_refs(bt.vi)
        en_clean = _strip_refs(bt.en)
        if is_in_window:
            if _IN_WINDOW_LOSS_VI.search(vi_clean):
                issues.append(
                    CheckIssue(
                        rule="C11",
                        severity=CheckSeverity.REJECT,
                        message="In-window Vietnamese text frames money as lost/overdue/claimable.",
                        field=f"{field_name}.vi",
                    )
                )
            if _IN_WINDOW_LOSS_EN.search(en_clean):
                issues.append(
                    CheckIssue(
                        rule="C11",
                        severity=CheckSeverity.REJECT,
                        message="In-window English text frames money as lost/overdue/claimable.",
                        field=f"{field_name}.en",
                    )
                )
        if any_finding_forbids:
            if _NO_CONTACT_VI.search(vi_clean):
                issues.append(
                    CheckIssue(
                        rule="C11",
                        severity=CheckSeverity.REJECT,
                        message="No-contact Vietnamese text suggests collecting from customer.",
                        field=f"{field_name}.vi",
                    )
                )
            if _NO_CONTACT_EN.search(en_clean):
                issues.append(
                    CheckIssue(
                        rule="C11",
                        severity=CheckSeverity.REJECT,
                        message="No-contact English text suggests collecting from customer.",
                        field=f"{field_name}.en",
                    )
                )

    # Aggregate final disposition
    severities = {i.severity for i in issues}
    if CheckSeverity.FAILED in severities:
        disp = CheckDisposition.FAILED
    elif CheckSeverity.REJECT in severities:
        disp = CheckDisposition.REJECT
    elif CheckSeverity.PERSON in severities:
        disp = CheckDisposition.ROUTE_TO_PERSON
    elif CheckSeverity.WARNING in severities:
        disp = CheckDisposition.PASS_WITH_WARNINGS
    else:
        disp = CheckDisposition.PASS

    accepted = disp in (
        CheckDisposition.PASS,
        CheckDisposition.PASS_WITH_WARNINGS,
        CheckDisposition.ROUTE_TO_PERSON,
    )
    return CheckReport(
        disposition=disp,
        issues=tuple(issues),
        corrected_result=corrected_result if accepted else None,
        owner_replaced_with=owner_replaced,
        scope_violation=scope_violation,
    )


def agreement(
    result: InvestigationResult | None,
    assessment: OrderAssessment,
    *,
    failed: bool = False,
    not_run: bool = False,
) -> Agreement:
    """Compute agreement between an agent result and the core's OrderAssessment (design 4.6)."""
    if failed:
        return Agreement.FAILED
    if not_run or result is None:
        return Agreement.NOT_RUN
    if result.primary_cause == "UNDETERMINED" or result.confidence == "LOW":
        return Agreement.NO_OPINION
    if result.primary_cause == assessment.primary:
        return Agreement.AGREE

    secondary_core = {f.code for f in assessment.findings if f.code != assessment.primary}
    if result.primary_cause in secondary_core or assessment.primary in result.additional_causes:
        return Agreement.PARTIAL
    return Agreement.DISAGREE


__all__ = [
    "CHECK_RULES",
    "Action",
    "Agreement",
    "CheckDisposition",
    "CheckIssue",
    "CheckReport",
    "CheckSeverity",
    "PolicyDecision",
    "agreement",
    "check",
]
