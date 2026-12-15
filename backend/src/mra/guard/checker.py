"""Deterministic output checker (C1-C11) and agreement computation.

Implements docs/proposal/architecture.md sections 4.6 and 4.7.
Every live agent output and every deterministic stand-in passes through `check`.
"""

from __future__ import annotations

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
from mra.core.sizing import DifferenceType, OrderAssessment
from mra.guard.policy import ActionPolicy

# Single source for the rule table in docs/prompt-engineering.md (architecture.md section 4.7).
CHECK_RULES: tuple[tuple[str, str, str, str], ...] = (
    (
        "C1",
        "Shape",
        "Output fails the schema, or a turn ended on `max_tokens` or `refusal`",
        "Failed investigation",
    ),
    (
        "C2",
        "References",
        "A reference is not in this investigation's fact registry or the finding's allowed set",
        "Reject",
    ),
    ("C3", "No typed figures", "A digit remains in any text once references are removed", "Reject"),
    (
        "C4",
        "Window",
        "Money is still due inside its payout window and the output has any action "
        "other than `WAIT`, or a cause other than `IN_TRANSIT`",
        "Reject",
    ),
    (
        "C5",
        "Action policy",
        "An action component is not allowed for the core's cause, or a "
        "required component is missing",
        "Reject",
    ),
    (
        "C6",
        "Customer contact",
        "The finding forbids customer contact (mis-linked payment before "
        "a determination, unapplied transfer) and the output has `COLLECT_FROM_CUSTOMER` or a "
        "customer recipient",
        "Reject",
    ),
    (
        "C7",
        "Owner",
        "The accountable team is not the policy's owner for the cause",
        "Replaced by the policy's value, warning recorded",
    ),
    (
        "C8",
        "Personal data",
        "Text contains a clear value of a sensitive field of this case",
        "Reject",
    ),
    ("C9", "Scope", "A cited record is outside the merchant", "Reject and log"),
    (
        "C10",
        "Evidence",
        "Fewer than two resolvable evidence references on a supported hypothesis",
        "Person",
    ),
    (
        "C11",
        "Wording lint",
        "In-window text uses loss words, or no-contact text suggests collecting from the customer",
        "Reject (spec: replaced by deterministic draft)",
    ),
)

REF_PATTERN = re.compile(r"\{\{([^{}]+)\}\}")
DIGIT_PATTERN = re.compile(r"\d")

# C11 wording lint lists (second line of defence; C4-C6 test structured fields)
IN_WINDOW_LOSS_WORDS_VI: tuple[str, ...] = (
    "mất tiền",
    "thất thoát",
    "bị mất",
    "khiếu nại",
    "truy thu",
    "quá hạn",
)
IN_WINDOW_LOSS_WORDS_EN: tuple[str, ...] = (
    "lost money",
    "revenue loss",
    "a loss",
    "file a claim",
    "submit a claim",
    "chase",
    "overdue",
)
NO_CONTACT_WORDS_VI: tuple[str, ...] = (
    "thu lại khách",
    "thu khách lần hai",
    "đòi khách",
    "yêu cầu khách thanh toán",
    "liên hệ khách để thu",
)
NO_CONTACT_WORDS_EN: tuple[str, ...] = (
    "collect from the customer",
    "collect from customer",
    "charge the customer",
    "ask the customer to pay",
    "contact the customer to pay",
)


class CheckSeverity(StrEnum):
    FAILED = "FAILED"  # C1: invalid schema, max_tokens, or refusal
    REJECT = "REJECT"  # C2, C3, C4, C5, C6, C8, C9
    PERSON = "PERSON"  # C10: route to human
    WARNING = "WARNING"  # C7 (owner replaced), C11 (text replaced)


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
    rule: str  # C1..C11
    severity: CheckSeverity
    message: str
    field: str | None = None


@dataclass(frozen=True, slots=True)
class CheckReport:
    disposition: CheckDisposition
    issues: tuple[CheckIssue, ...]
    owner_replaced_with: OwnerTeam | None = None
    replace_text_with_deterministic: bool = False
    scope_violation: bool = False

    @property
    def passed(self) -> bool:
        return self.disposition in (CheckDisposition.PASS, CheckDisposition.PASS_WITH_WARNINGS)


def _fold(text: str) -> str:
    """Case-fold, strip Vietnamese diacritics, and collapse whitespace for PII matching."""
    nfkd = unicodedata.normalize("NFKD", text)
    stripped = "".join(ch for ch in nfkd if not unicodedata.combining(ch))
    stripped = stripped.replace("đ", "d").replace("Đ", "D")
    return " ".join(stripped.casefold().split())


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


def _record_id_of_ref(ref: str) -> str:
    return ref.split(".", 1)[0]


def _is_special_prefix(ref: str) -> bool:
    prefix = _record_id_of_ref(ref)
    return prefix in ("finding", "calc")


def _extract_refs(text: str) -> list[str]:
    return [m.group(1).strip() for m in REF_PATTERN.finditer(text)]


def _strip_refs(text: str) -> str:
    return REF_PATTERN.sub("", text)


def _normalize_evidence_ref(ref: str) -> str:
    s = ref.strip()
    if s.startswith("{{") and s.endswith("}}"):
        return s[2:-2].strip()
    return s


def check(
    result: InvestigationResult | dict[str, Any] | None,
    registry: FactRegistry,
    assessment: OrderAssessment,
    policy: ActionPolicy,
    *,
    stop_reason: str | None = None,
    sensitive_values: Iterable[str] = (),
    scope_record_ids: frozenset[str] | None = None,
    determination_recorded: bool = False,
) -> CheckReport:
    """Run all deterministic guard rules C1-C11 on an investigation output."""
    issues: list[CheckIssue] = []

    # C1: Shape, stop_reason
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
            CheckIssue(
                rule="C1",
                severity=CheckSeverity.FAILED,
                message="Investigation result is missing",
            )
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
                    message=f"Output failed schema validation: {exc.error_count()} error(s)",
                )
            )
            return CheckReport(disposition=CheckDisposition.FAILED, issues=tuple(issues))
    else:
        parsed = result

    bilingual_fields = _iter_bilingual_fields(parsed)
    scope_violation = False

    # Collect all references from text and hypotheses for C2 & C9
    all_refs: list[tuple[str, str]] = []
    for field_name, btext in bilingual_fields:
        for lang, raw in (("vi", btext.vi), ("en", btext.en)):
            for ref in _extract_refs(raw):
                all_refs.append((f"{field_name}.{lang}", ref))
            # C3: No typed figures once references are stripped
            stripped = _strip_refs(raw)
            if DIGIT_PATTERN.search(stripped):
                issues.append(
                    CheckIssue(
                        rule="C3",
                        severity=CheckSeverity.REJECT,
                        message="Text contains a raw digit outside {{...}} references",
                        field=f"{field_name}.{lang}",
                    )
                )

    for idx, hyp in enumerate(parsed.hypotheses):
        for ref in hyp.evidence_for:
            all_refs.append((f"hypotheses[{idx}].evidence_for", _normalize_evidence_ref(ref)))
        for ref in hyp.evidence_against:
            all_refs.append((f"hypotheses[{idx}].evidence_against", _normalize_evidence_ref(ref)))

    # C2: Every reference must exist in registry or ALLOWED_FINDING_REFS
    # C9: Every cited record must belong to this merchant's scope
    for field_path, ref in all_refs:
        if ref in ALLOWED_FINDING_REFS:
            continue
        rec_id = _record_id_of_ref(ref)
        if (
            scope_record_ids is not None
            and not _is_special_prefix(ref)
            and rec_id not in scope_record_ids
        ):
            scope_violation = True
            issues.append(
                CheckIssue(
                    rule="C9",
                    severity=CheckSeverity.REJECT,
                    message=f"Cited record {rec_id!r} is outside merchant scope",
                    field=field_path,
                )
            )
            continue
        if not registry.has_ref(ref):
            issues.append(
                CheckIssue(
                    rule="C2",
                    severity=CheckSeverity.REJECT,
                    message=f"Reference {ref!r} is not in this investigation's fact registry",
                    field=field_path,
                )
            )

    # C4: Window — in-window money still due must only be IN_TRANSIT + WAIT
    in_window = assessment.difference_type == DifferenceType.DELAY or (
        assessment.primary == "IN_TRANSIT"
    )
    if in_window and (
        parsed.primary_cause != "IN_TRANSIT" or set(parsed.proposed_action.components) != {"WAIT"}
    ):
        issues.append(
            CheckIssue(
                rule="C4",
                severity=CheckSeverity.REJECT,
                message="Order is inside its payout window; only IN_TRANSIT with WAIT is allowed",
                field="proposed_action.components",
            )
        )

    # C5: Action policy — components & recipient against the core's primary cause
    core_cause = assessment.primary
    rule = policy.rule_for(core_cause)
    if rule is not None:
        allowed_c = policy.allowed_components(
            core_cause, determination_recorded=determination_recorded
        )
        required_c = policy.required_components(
            core_cause, determination_recorded=determination_recorded
        )
        forbidden_c = policy.forbidden_components(
            core_cause, determination_recorded=determination_recorded
        )
        got_c = set(parsed.proposed_action.components)

        if not got_c:
            issues.append(
                CheckIssue(
                    rule="C5",
                    severity=CheckSeverity.REJECT,
                    message="Proposed action has no components",
                    field="proposed_action.components",
                )
            )
        for comp in got_c:
            if comp in forbidden_c or comp not in allowed_c:
                issues.append(
                    CheckIssue(
                        rule="C5",
                        severity=CheckSeverity.REJECT,
                        message=f"Component {comp!r} is not allowed for cause {core_cause!r}",
                        field="proposed_action.components",
                    )
                )
        missing_req = required_c - got_c
        if missing_req:
            issues.append(
                CheckIssue(
                    rule="C5",
                    severity=CheckSeverity.REJECT,
                    message=(
                        f"Missing required component(s) {sorted(missing_req)} for {core_cause!r}"
                    ),
                    field="proposed_action.components",
                )
            )
        if (
            not determination_recorded
            and parsed.proposed_action.recipient not in rule.allowed_recipients
        ):
            issues.append(
                CheckIssue(
                    rule="C5",
                    severity=CheckSeverity.REJECT,
                    message=(
                        f"Recipient {parsed.proposed_action.recipient!r} is not allowed for "
                        f"cause {core_cause!r}"
                    ),
                    field="proposed_action.recipient",
                )
            )

    # C6: Customer contact forbidden
    no_contact = policy.forbids_customer_contact(
        core_cause, determination_recorded=determination_recorded
    )
    if no_contact and (
        "COLLECT_FROM_CUSTOMER" in parsed.proposed_action.components
        or parsed.proposed_action.recipient == "CUSTOMER"
    ):
        issues.append(
            CheckIssue(
                rule="C6",
                severity=CheckSeverity.REJECT,
                message=f"Customer contact is forbidden for {core_cause!r}",
                field="proposed_action",
            )
        )

    # C7: Owner team check (warning + auto-replace)
    expected_owner = policy.default_owner(core_cause)
    owner_replaced: OwnerTeam | None = None
    if parsed.proposed_action.owner_team != expected_owner:
        owner_replaced = expected_owner
        issues.append(
            CheckIssue(
                rule="C7",
                severity=CheckSeverity.WARNING,
                message=(
                    f"Owner {parsed.proposed_action.owner_team!r} replaced with policy owner "
                    f"{expected_owner!r}"
                ),
                field="proposed_action.owner_team",
            )
        )

    # C8: Personal data leak check
    folded_sensitive = [(_fold(v), v) for v in sensitive_values if v and len(v.strip()) >= 3]
    if folded_sensitive:
        for field_name, btext in bilingual_fields:
            for lang, raw in (("vi", btext.vi), ("en", btext.en)):
                folded_raw = _fold(raw)
                for needle_folded, needle_raw in folded_sensitive:
                    if needle_raw in raw or (
                        len(needle_folded) >= 4 and needle_folded in folded_raw
                    ):
                        issues.append(
                            CheckIssue(
                                rule="C8",
                                severity=CheckSeverity.REJECT,
                                message="Output contains a clear personal/sensitive value",
                                field=f"{field_name}.{lang}",
                            )
                        )
                        break

    # C10: At least two resolvable evidence references on each SUPPORTED hypothesis
    for idx, hyp in enumerate(parsed.hypotheses):
        if hyp.status == "SUPPORTED":
            resolvable = [
                _normalize_evidence_ref(r)
                for r in hyp.evidence_for
                if _normalize_evidence_ref(r) in ALLOWED_FINDING_REFS
                or registry.has_ref(_normalize_evidence_ref(r))
            ]
            if len(set(resolvable)) < 2:
                issues.append(
                    CheckIssue(
                        rule="C10",
                        severity=CheckSeverity.PERSON,
                        message="Supported hypothesis has fewer than two resolvable evidence refs",
                        field=f"hypotheses[{idx}].evidence_for",
                    )
                )

    # C11: Wording lint (warning + replace text with deterministic draft)
    replace_text = False
    for field_name, btext in bilingual_fields:
        vi_low = btext.vi.casefold()
        en_low = btext.en.casefold()
        if in_window:
            if any(w in vi_low for w in IN_WINDOW_LOSS_WORDS_VI):
                replace_text = True
                issues.append(
                    CheckIssue(
                        rule="C11",
                        severity=CheckSeverity.WARNING,
                        message="In-window Vietnamese text uses loss/chase wording",
                        field=f"{field_name}.vi",
                    )
                )
            if any(w in en_low for w in IN_WINDOW_LOSS_WORDS_EN):
                replace_text = True
                issues.append(
                    CheckIssue(
                        rule="C11",
                        severity=CheckSeverity.WARNING,
                        message="In-window English text uses loss/chase wording",
                        field=f"{field_name}.en",
                    )
                )
        if no_contact:
            if any(w in vi_low for w in NO_CONTACT_WORDS_VI):
                replace_text = True
                issues.append(
                    CheckIssue(
                        rule="C11",
                        severity=CheckSeverity.WARNING,
                        message="No-contact Vietnamese text suggests collecting from customer",
                        field=f"{field_name}.vi",
                    )
                )
            if any(w in en_low for w in NO_CONTACT_WORDS_EN):
                replace_text = True
                issues.append(
                    CheckIssue(
                        rule="C11",
                        severity=CheckSeverity.WARNING,
                        message="No-contact English text suggests collecting from customer",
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

    return CheckReport(
        disposition=disp,
        issues=tuple(issues),
        owner_replaced_with=owner_replaced,
        replace_text_with_deterministic=replace_text,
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
