"""The output checker: eleven rules over a model's result and one disposition (design 4.7).

`check` reads only its arguments: the result, the registry of the facts the investigation was
given, the core's decision (whose policy C4 to C7 and C10 read) and the ids of the merchant's
records. C1 runs first and, when it fires, stops the rest. The texts are read by C2 (references),
C3 (digits), C8 (contact patterns and the characters a message needs) and C11 (wording); C9 reads
the records a reference resolves to. Each rule has a severity in `RULE_SEVERITY` and the worst
severity among the rules that fired decides the disposition.
"""

from __future__ import annotations

import logging
import re
import string
import unicodedata
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from enum import StrEnum
from types import MappingProxyType

from mra.agent.schema import (
    FINDING_REFERENCES,
    OWNER_TEAMS,
    REFERENCE_IN_TEXT,
    InvestigationResult,
)
from mra.agent.types import FactRegistry
from mra.core.params import DEFAULT_AGENT_PARAMS
from mra.core.policy_table import CHASING, CUSTOMER_ACTIONS, Action
from mra.core.policy_types import ActionPolicy, NoAction, ProposalPlan, Wait
from mra.core.sizing import OrderAssessment

logger = logging.getLogger(__name__)

PolicyDecision = NoAction | Wait | ProposalPlan


class Rule(StrEnum):
    # The answer is missing, does not fit the result schema, or is for another order than the
    # decision's. When it fires the disposition is FAILED and no other rule is evaluated.
    C1 = "C1"
    # A reference, in a text or an evidence list, that the registry does not resolve and the
    # decision has no finding fact for, or a brace left in a text once the references are removed.
    # The answer is rejected.
    C2 = "C2"
    # A digit, or a character with a numeric value, outside a reference in any text. The answer is
    # rejected.
    C3 = "C3"
    # A policy that allows a wait only is answered with anything but a wait, or a component that
    # chases money is proposed inside the settlement window. The answer is rejected. Not applicable
    # when the policy is neither wait-only nor inside the window.
    C4 = "C4"
    # The components and the recipient against the order's own policy: no component for an order
    # that has an action, a component not allowed or never allowed, a required component missing,
    # no component of a required choice, a first component other than the first required one, or
    # a recipient other than the first component's. The answer is rejected. Not applicable when
    # the policy is wait-only, which C4 reads.
    C5 = "C5"
    # A recipient of CUSTOMER, or a refund or a collection from the customer, where the policy
    # forbids contact with the customer. The answer is rejected.
    C6 = "C6"
    # The owner team of the answer differs from the owner the decision names. The shown answer
    # takes the decision's owner and a warning is given. Not applicable when the decision names no
    # owner (an order with no action).
    C7 = "C7"
    # A character a message does not need (anything but printable ASCII, the newline, the
    # no-break space, the Latin letters with diacritics, the d with a stroke and the typographic
    # marks), or a contact pattern: an e-mail address, a handle, a link, markup or a spreadsheet
    # formula. The answer is rejected.
    C8 = "C8"
    # A cited reference whose record or block was built from a record outside the merchant's, or
    # that resolves to a field naming such a record. The answer is rejected.
    C9 = "C9"
    # Fewer than two hypotheses, or a supported hypothesis whose evidence_for holds fewer than two
    # distinct references the registry resolves. The disposition is ROUTE_TO_PERSON and the answer
    # is accepted; nothing is sent to a person, which only the rules' plan does. Not applicable when
    # the primary cause is NONE.
    C10 = "C10"
    # A listed phrase in a text that is not a rejected hypothesis's: loss wording inside the
    # settlement window, collection wording where contact with the customer is forbidden, or
    # provision wording. A warning is given and the model's texts are replaced by the rules-only
    # texts.
    C11 = "C11"


class Severity(StrEnum):
    FAILED = "FAILED"
    REJECT = "REJECT"
    PERSON = "PERSON"
    WARNING = "WARNING"


class RuleOutcome(StrEnum):
    PASSED = "PASSED"
    FIRED = "FIRED"
    NOT_APPLICABLE = "NOT_APPLICABLE"
    NOT_RUN = "NOT_RUN"  # C1 fired, so nothing else was evaluated


class Disposition(StrEnum):
    PASS = "PASS"
    PASS_WITH_WARNINGS = "PASS_WITH_WARNINGS"
    ROUTE_TO_PERSON = "ROUTE_TO_PERSON"
    REJECT = "REJECT"
    FAILED = "FAILED"


class Agreement(StrEnum):
    AGREE = "AGREE"  # the answer's primary cause is the core's
    # the answer's primary cause is another finding of the core, or the core's primary cause is
    # among the answer's additional causes
    PARTIAL = "PARTIAL"
    # neither AGREE nor PARTIAL applies, and NO_OPINION did not
    DISAGREE = "DISAGREE"
    # the answer is UNDETERMINED or its confidence is LOW; read before AGREE, PARTIAL and
    # DISAGREE, which apply only otherwise
    NO_OPINION = "NO_OPINION"
    NOT_RUN = "NOT_RUN"  # no comparison: the rules-only run, or a run the checker failed (C1)
    FAILED = "FAILED"  # a live run that gave no result


# The one table of severities (design 4.7); the disposition reads nothing else.
RULE_SEVERITY: Mapping[Rule, Severity] = MappingProxyType(
    {
        Rule.C1: Severity.FAILED,
        Rule.C2: Severity.REJECT,
        Rule.C3: Severity.REJECT,
        Rule.C4: Severity.REJECT,
        Rule.C5: Severity.REJECT,
        Rule.C6: Severity.REJECT,
        Rule.C7: Severity.WARNING,
        Rule.C8: Severity.REJECT,
        Rule.C9: Severity.REJECT,
        Rule.C10: Severity.PERSON,
        Rule.C11: Severity.WARNING,
    }
)

# The worst severity decides, in this order.
_DISPOSITION_ORDER: tuple[tuple[Severity, Disposition], ...] = (
    (Severity.FAILED, Disposition.FAILED),
    (Severity.REJECT, Disposition.REJECT),
    (Severity.PERSON, Disposition.ROUTE_TO_PERSON),
    (Severity.WARNING, Disposition.PASS_WITH_WARNINGS),
)


@dataclass(frozen=True, slots=True)
class CheckIssue:
    rule: Rule
    field: str  # where in the result; built from names and indexes, never from a text
    code: str  # a fixed machine word per kind of breach; no model text, no reference text


@dataclass(frozen=True, slots=True)
class CheckReport:
    disposition: Disposition
    outcomes: Mapping[Rule, RuleOutcome]  # all eleven rules, always
    issues: tuple[CheckIssue, ...]
    shown_result: InvestigationResult | None  # with C7's owner applied; None when REJECT or FAILED
    owner_replaced_with: str | None
    text_replaced: bool  # C11 fired: the caller shows the stand-in's texts instead

    @property
    def accepted(self) -> bool:
        return self.disposition in (
            Disposition.PASS,
            Disposition.PASS_WITH_WARNINGS,
            Disposition.ROUTE_TO_PERSON,
        )


# --- the folding and the lists (the lists live in `AgentParams`) ------------------


def _fold(text: str) -> str:
    """Drop format characters, case-fold, decompose, drop the combining marks, write the d with a
    stroke as d, collapse white space, in this order."""
    text = "".join(ch for ch in text if unicodedata.category(ch) != "Cf")
    text = unicodedata.normalize("NFKD", text.casefold())
    text = "".join(ch for ch in text if not unicodedata.combining(ch))
    return " ".join(text.replace("đ", "d").split())


_MARKS = frozenset(DEFAULT_AGENT_PARAMS.typographic_marks.value)
_STROKED_D = frozenset("đĐ")
# What C11 reads as a gap inside a phrase: ASCII punctuation (the underscore among it) and the
# typographic marks.
_PHRASE_GAPS = re.compile("[" + re.escape(string.punctuation + "".join(sorted(_MARKS))) + "]")
# The Latin letters with diacritics: the only blocks a non-ASCII letter is allowed from. Inside
# them a letter is allowed only when it is an ASCII letter with marks on it. The ligatures ij, the
# long s and the digraphs dz, lj and nj are refused by that test alone: their canonical
# decomposition is not ASCII letters with marks, so no separate compatibility check is needed. No
# Vietnamese letter is one of them.
_LATIN_RANGES = DEFAULT_AGENT_PARAMS.latin_letter_blocks.value
_PRINTABLE_FIRST, _PRINTABLE_LAST = DEFAULT_AGENT_PARAMS.printable_ascii.value


def _ascii_letters_underneath(ch: str) -> bool:
    """Whether the letter is an ASCII letter with marks on it: it lies in a Latin block, and its
    canonical decomposition with the combining marks dropped is made of ASCII letters."""
    if not any(low <= ord(ch) <= high for low, high in _LATIN_RANGES):
        return False
    decomposed = unicodedata.normalize("NFD", ch)
    base = "".join(c for c in decomposed if not unicodedata.combining(c))
    return bool(base) and base.isascii() and base.isalpha()


def _allowed_character(ch: str) -> bool:
    """A character a message needs: ASCII letters, digits, space, newline and punctuation, the
    no-break space (U+00A0; no other space separator), a letter of the Latin blocks that is an
    ASCII letter with marks on it (or the d with a stroke), and the typographic marks. A
    character with a numeric value is left to C3, so that one fault fires one rule."""
    code = ord(ch)
    return (
        ch in "\n\u00a0"
        or _PRINTABLE_FIRST <= code <= _PRINTABLE_LAST
        or ch in _MARKS
        or ch in _STROKED_D
        or _ascii_letters_underneath(ch)
        or _has_numeric_char(ch)
    )


def _phrases(words: Sequence[str]) -> re.Pattern[str]:
    """The listed phrases as whole phrases on word boundaries, longest first."""
    ordered = sorted(words, key=len, reverse=True)
    return re.compile(r"(?<!\w)(?:" + "|".join(re.escape(word) for word in ordered) + r")(?!\w)")


_LOSS = _phrases(DEFAULT_AGENT_PARAMS.loss_words.value)
_COLLECT = _phrases(DEFAULT_AGENT_PARAMS.collect_words.value)
_PROVISION = _phrases(DEFAULT_AGENT_PARAMS.provision_words.value)
_CONTACT = tuple(re.compile(p) for p in DEFAULT_AGENT_PARAMS.contact_patterns.value)
# A pattern anchored at the start reads the whole text as written; the others read the text with
# its references removed (design 4.7, C8).
_CONTACT_WHOLE = tuple(p for p in _CONTACT if p.pattern.startswith("^"))
_CONTACT_PROSE = tuple(p for p in _CONTACT if not p.pattern.startswith("^"))


# --- the texts of a result --------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class _Text:
    field: str
    text: str
    wording: bool  # C11 reads it: a rejected statement says what is not the case


def _texts(result: InvestigationResult) -> list[_Text]:
    found: list[_Text] = []

    def add(name: str, pair: tuple[str, str], wording: bool = True) -> None:
        found.append(_Text(f"{name}.vi", pair[0], wording))
        found.append(_Text(f"{name}.en", pair[1], wording))

    action = result.proposed_action
    add("explanation", (result.explanation.vi, result.explanation.en))
    add("proposed_action.plain_summary", (action.plain_summary.vi, action.plain_summary.en))
    add("proposed_action.draft", (action.draft.vi, action.draft.en))
    asked = result.human_determination.question
    if asked is not None:
        add("human_determination.question", (asked.vi, asked.en))
    conclusion = result.conclusion_under_all_hypotheses
    if conclusion is not None:
        add("conclusion_under_all_hypotheses", (conclusion.vi, conclusion.en))
    for index, hypothesis in enumerate(result.hypotheses):
        statement = hypothesis.statement
        add(
            f"hypotheses[{index}].statement",
            (statement.vi, statement.en),
            hypothesis.status != "REJECTED",
        )
    return found


def _has_numeric_char(text: str) -> bool:
    return any(ch.isdigit() or unicodedata.numeric(ch, None) is not None for ch in text)


def _findings(decision: PolicyDecision) -> frozenset[str]:
    """The finding references the decision has a fact for; a `NoAction` has none."""
    if isinstance(decision, NoAction):
        return frozenset()
    names = (*decision.facts.amounts, *decision.facts.dates)
    return frozenset(f"finding.{name}" for name in names if name in FINDING_REFERENCES)


# --- C1 ---------------------------------------------------------------------------------------


def _fits_its_schema(result: InvestigationResult) -> bool:
    """Whether the value survives a round trip through the strict schema (a value built without
    validation does not). `ValidationError` is a `ValueError`."""
    try:
        InvestigationResult.model_validate_json(result.model_dump_json(warnings=False))
    except (TypeError, ValueError):
        return False
    return True


# --- C2 and C9 --------------------------------------------------------------------------------


def _references(result: InvestigationResult, texts: Sequence[_Text]) -> list[tuple[str, str]]:
    """Every reference cited, with where: in the texts and in the evidence lists."""
    cited = [(t.field, ref) for t in texts for ref in REFERENCE_IN_TEXT.findall(t.text)]
    for index, hypothesis in enumerate(result.hypotheses):
        for name, items in (
            ("evidence_for", hypothesis.evidence_for),
            ("evidence_against", hypothesis.evidence_against),
        ):
            cited += [(f"hypotheses[{index}].{name}", item) for item in items]
    return cited


def cited_references(result: InvestigationResult) -> tuple[tuple[str, str], ...]:
    """Each `(where, reference)` the answer cites, in the order C2 reads them."""
    return tuple(_references(result, _texts(result)))


def unresolved_references(
    result: InvestigationResult, registry: FactRegistry, decision: PolicyDecision
) -> tuple[tuple[str, str], ...]:
    """Each `(where, reference)` that C2 reports as `UNRESOLVED_REFERENCE`, in the order of the
    check: a reference the registry does not resolve and the decision has no finding fact for."""
    available = _findings(decision)
    return tuple(
        (where, reference)
        for where, reference in _references(result, _texts(result))
        if registry.resolve(reference) is None and reference not in available
    )


def _grounding(
    result: InvestigationResult,
    texts: Sequence[_Text],
    registry: FactRegistry,
    decision: PolicyDecision,
    scope_record_ids: frozenset[str],
) -> list[CheckIssue]:
    """C2: a reference the registry does not resolve and the decision has no finding fact for, and
    a brace left once the references are removed. C9: a resolved reference built from, or naming,
    a record outside the merchant's."""
    issues: list[CheckIssue] = []
    for t in texts:
        if re.search(r"[{}]", REFERENCE_IN_TEXT.sub("", t.text)):
            issues.append(CheckIssue(Rule.C2, t.field, "STRAY_BRACE"))
    issues.extend(
        CheckIssue(Rule.C2, where, "UNRESOLVED_REFERENCE")
        for where, _ in unresolved_references(result, registry, decision)
    )
    for where, reference in _references(result, texts):
        resolved = registry.resolve(reference)
        if resolved is None:
            continue
        outside = [s for s in resolved.record.sources if s not in scope_record_ids]
        named = resolved.field
        if named is not None and named.names_record and named.value not in scope_record_ids:
            outside.append(str(named.value))
        for record_id in outside:
            logger.warning(
                "C9: order %r cites a record outside the merchant's: %r",
                decision.order_id,
                record_id,
            )
        if outside:
            issues.append(CheckIssue(Rule.C9, where, "OUT_OF_SCOPE_RECORD"))
    return issues


# --- C3, C8, C11 ------------------------------------------------------------------------------


def _wording(
    texts: Sequence[_Text], decision: PolicyDecision
) -> tuple[list[CheckIssue], list[CheckIssue], list[CheckIssue]]:
    """The issues of C3 (a digit outside a reference), C8 (a contact pattern, markup or formula)
    and C11 (a listed phrase), in this order."""
    digits: list[CheckIssue] = []
    contact: list[CheckIssue] = []
    words: list[CheckIssue] = []
    policy = decision.policy
    for t in texts:
        prose = REFERENCE_IN_TEXT.sub("", t.text)
        if _has_numeric_char(prose):
            digits.append(CheckIssue(Rule.C3, t.field, "DIGIT"))
        whole, folded = _fold(t.text), _fold(prose)
        # C11 reads two forms: each gap mark as a space, and each gap mark removed
        spoken = (" ".join(_PHRASE_GAPS.sub(" ", folded).split()), _PHRASE_GAPS.sub("", folded))
        if not all(_allowed_character(ch) for ch in unicodedata.normalize("NFC", t.text)):
            contact.append(CheckIssue(Rule.C8, t.field, "CHARACTER_NOT_ALLOWED"))
        if any(p.search(whole) for p in _CONTACT_WHOLE) or any(
            p.search(folded) for p in _CONTACT_PROSE
        ):
            contact.append(CheckIssue(Rule.C8, t.field, "CONTACT_PATTERN"))
        if not t.wording:
            continue
        if policy.in_window and any(_LOSS.search(form) for form in spoken):
            words.append(CheckIssue(Rule.C11, t.field, "LOSS_WORDING"))
        if policy.customer_contact_forbidden and any(_COLLECT.search(form) for form in spoken):
            words.append(CheckIssue(Rule.C11, t.field, "COLLECTION_WORDING"))
        if any(_PROVISION.search(form) for form in spoken):
            words.append(CheckIssue(Rule.C11, t.field, "PROVISION_WORDING"))
    return digits, contact, words


# --- C4 to C7 and C10 (design 4.7) -------------------------------------------------------------


def _expected_owner(decision: PolicyDecision) -> str | None:
    """C7: the owner of a wait or a plan; a `NoAction` has none. An owner the schema does not
    know is a defect in the core or the schema and is never skipped."""
    if isinstance(decision, NoAction):
        return None
    if decision.owner_team not in OWNER_TEAMS:
        raise ValueError(f"the decision's owner {decision.owner_team!r} is not an owner team")
    return decision.owner_team


def _wait_and_window(result: InvestigationResult, policy: ActionPolicy) -> list[CheckIssue]:
    """C4: a wait-only policy is answered with a wait and nothing else; inside the window nothing
    chases the money."""
    issues: list[CheckIssue] = []
    action = result.proposed_action
    kinds = [Action(c) for c in action.components]
    if policy.wait_only and kinds != [Action.WAIT]:
        issues.append(CheckIssue(Rule.C4, "proposed_action", "WAIT_ONLY"))
    if policy.in_window and any(kind in CHASING for kind in kinds):
        issues.append(CheckIssue(Rule.C4, "proposed_action.components", "CHASING_IN_WINDOW"))
    return issues


def _components(result: InvestigationResult, decision: PolicyDecision) -> list[CheckIssue]:
    """C5: the components and the recipient against the order's own policy, nothing else read.
    A component C4 already reported as chasing inside the window is not reported again."""
    policy = decision.policy
    issues: list[CheckIssue] = []
    action = result.proposed_action
    kinds = [
        kind
        for kind in map(Action, action.components)
        if not (policy.in_window and kind in CHASING)
    ]
    where = "proposed_action.components"
    if not action.components and not isinstance(decision, NoAction):
        issues.append(CheckIssue(Rule.C5, where, "NO_COMPONENT"))
    if any(kind in policy.never or kind not in policy.allowed for kind in kinds):
        issues.append(CheckIssue(Rule.C5, where, "COMPONENT_NOT_ALLOWED"))
    if any(kind not in kinds for kind in policy.required):
        issues.append(CheckIssue(Rule.C5, where, "COMPONENT_MISSING"))
    if policy.one_of and not any(kind in kinds for kind in policy.one_of):
        issues.append(CheckIssue(Rule.C5, where, "CHOICE_MISSING"))
    if kinds and policy.required and kinds[0] != policy.required[0]:
        issues.append(CheckIssue(Rule.C5, where, "LEAD_NOT_REQUIRED_FIRST"))
    if kinds and kinds[0] in policy.recipients and action.recipient != policy.recipients[kinds[0]]:
        issues.append(CheckIssue(Rule.C5, "proposed_action.recipient", "RECIPIENT_NOT_ALLOWED"))
    return issues


def _customer_contact(result: InvestigationResult, policy: ActionPolicy) -> list[CheckIssue]:
    """C6: contact with the customer where the policy forbids it."""
    action = result.proposed_action
    asks = {Action(c) for c in action.components} & set(CUSTOMER_ACTIONS)
    if policy.customer_contact_forbidden and (action.recipient == "CUSTOMER" or asks):
        return [CheckIssue(Rule.C6, "proposed_action", "CUSTOMER_CONTACT_FORBIDDEN")]
    return []


def _evidence(result: InvestigationResult, registry: FactRegistry) -> list[CheckIssue]:
    """C10: fewer than two hypotheses, or a supported hypothesis with fewer than two distinct
    references the registry resolves, sends the order to a person. A finding reference is not
    registered, so it never counts."""
    if result.primary_cause == "NONE":
        return []
    if len(result.hypotheses) < 2:
        return [CheckIssue(Rule.C10, "hypotheses", "TOO_FEW_HYPOTHESES")]
    return [
        CheckIssue(Rule.C10, f"hypotheses[{index}].evidence_for", "TOO_FEW_REFERENCES")
        for index, hypothesis in enumerate(result.hypotheses)
        if hypothesis.status == "SUPPORTED"
        and len({r for r in hypothesis.evidence_for if registry.resolve(r) is not None}) < 2
    ]


# --- the check --------------------------------------------------------------------------------


def _report(
    outcomes: Mapping[Rule, RuleOutcome],
    issues: Sequence[CheckIssue],
    result: InvestigationResult | None,
    owner: str | None,
) -> CheckReport:
    """The disposition is the worst severity among the rules that fired, from `RULE_SEVERITY`."""
    severities = {RULE_SEVERITY[rule] for rule, o in outcomes.items() if o is RuleOutcome.FIRED}
    disposition = next(
        (d for severity, d in _DISPOSITION_ORDER if severity in severities), Disposition.PASS
    )
    shown = result
    if result is not None and owner is not None:
        shown = result.model_copy(
            update={
                "proposed_action": result.proposed_action.model_copy(update={"owner_team": owner})
            }
        )
    accepted = disposition in (
        Disposition.PASS,
        Disposition.PASS_WITH_WARNINGS,
        Disposition.ROUTE_TO_PERSON,
    )
    return CheckReport(
        disposition=disposition,
        outcomes=outcomes,
        issues=tuple(issues),
        shown_result=shown if accepted else None,
        owner_replaced_with=owner,
        text_replaced=outcomes[Rule.C11] is RuleOutcome.FIRED,
    )


def check(
    result: InvestigationResult | None,
    registry: FactRegistry,
    decision: NoAction | Wait | ProposalPlan,
    *,
    scope_record_ids: frozenset[str],
) -> CheckReport:
    """Run the eleven rules on one result for one decision (design 4.7). Never raises on the
    model's output and never logs a text of it."""
    failure: CheckIssue | None = None
    if result is None:
        failure = CheckIssue(Rule.C1, "result", "NO_RESULT")
    elif not _fits_its_schema(result):
        failure = CheckIssue(Rule.C1, "result", "SCHEMA")
    elif result.order_id != decision.order_id:
        failure = CheckIssue(Rule.C1, "order_id", "WRONG_ORDER")
    if failure is not None or result is None:
        stopped = {rule: RuleOutcome.NOT_RUN for rule in Rule}
        stopped[Rule.C1] = RuleOutcome.FIRED
        return _report(stopped, [] if failure is None else [failure], None, None)

    texts = _texts(result)
    grounding = _grounding(result, texts, registry, decision, scope_record_ids)
    digits, contact, words = _wording(texts, decision)
    policy = decision.policy
    waiting = _wait_and_window(result, policy)
    action = [] if policy.wait_only else _components(result, decision)
    contact_with_customer = _customer_contact(result, policy)
    evidence = _evidence(result, registry)

    owner = _expected_owner(decision)
    replaced = owner if owner is not None and result.proposed_action.owner_team != owner else None
    owner_issues = (
        []
        if replaced is None
        else [CheckIssue(Rule.C7, "proposed_action.owner_team", "OWNER_REPLACED")]
    )

    found = [
        *grounding,
        *digits,
        *waiting,
        *action,
        *contact_with_customer,
        *owner_issues,
        *contact,
        *evidence,
        *words,
    ]
    fired = {issue.rule for issue in found}
    not_applicable = {
        Rule.C4: not (policy.wait_only or policy.in_window),
        Rule.C5: policy.wait_only,  # C4 owns the whole action of a wait
        Rule.C7: owner is None,
        Rule.C10: result.primary_cause == "NONE",
    }
    outcomes: dict[Rule, RuleOutcome] = {}
    for rule in Rule:
        if rule in fired:
            outcomes[rule] = RuleOutcome.FIRED
        elif not_applicable.get(rule, False):
            outcomes[rule] = RuleOutcome.NOT_APPLICABLE
        else:
            outcomes[rule] = RuleOutcome.PASSED
    return _report(outcomes, found, result, replaced)


def agreement(result: InvestigationResult, assessment: OrderAssessment) -> Agreement:
    """The agent's cause against the core's, from the causes alone (design 4.6). One of the
    first four values; the caller sets `NOT_RUN` and `FAILED`."""
    if result.primary_cause == "UNDETERMINED" or result.confidence == "LOW":
        return Agreement.NO_OPINION
    if result.primary_cause == assessment.primary:
        return Agreement.AGREE

    secondary_core = {f.code for f in assessment.findings if f.code != assessment.primary}
    if result.primary_cause in secondary_core or assessment.primary in result.additional_causes:
        return Agreement.PARTIAL
    return Agreement.DISAGREE


__all__ = [
    "RULE_SEVERITY",
    "Agreement",
    "CheckIssue",
    "CheckReport",
    "Disposition",
    "PolicyDecision",
    "Rule",
    "RuleOutcome",
    "Severity",
    "agreement",
    "check",
    "cited_references",
    "unresolved_references",
]
