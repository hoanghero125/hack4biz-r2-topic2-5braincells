"""The action policy: for every assessed order, which actions are allowed, to whom, whether the
books change, how many named people must approve, the journal lines, the reference dates and a
draft a person can read (design 3.5, 3.6, 4.7, 5.2, 5.5, 8.4).

Deterministic and rule-based: the decision for one order comes from the assessment, the fact sheet
and the static table of `policy_table`, with every threshold, day count and account code taken from
`RuleParams`. The product proposes and never executes anything. No rule reads a name, a
description or the shape of an identifier.
"""

from collections.abc import Collection, Sequence
from dataclasses import replace
from datetime import date, timedelta
from types import MappingProxyType

from mra.core.calendar import Calendar, local_time
from mra.core.classify import (
    CANCEL_NOT_REFUNDED,
    DUPLICATE_CAPTURE,
    IN_TRANSIT,
    ORDER_MAPPING_ERROR,
    PROVIDER_HOLD,
    Finding,
)
from mra.core.entitlement import MoneyLabel
from mra.core.evidence import HELD_STATUS, OrderEvidence, PaymentState, ProjectionKind
from mra.core.params import DEFAULT_CASE_PARAMS, RuleParams
from mra.core.pipeline import MerchantRun
from mra.core.policy_draft import (
    DraftContext,
    approval_text,
    check_token,
    format_day,
    format_vnd,
    render_plan,
    render_wait,
)
from mra.core.policy_journal import BookEntry, entry_for, pair_entry
from mra.core.policy_table import (
    CHANGES_BOOKS,
    CHASING,
    CUSTOMER_ACTIONS,
    HOLDER,
    POLICY_TABLE,
    Action,
    ApprovalRule,
    Determination,
    PolicyError,
    PolicyRow,
    Recipient,
    ReferenceDateKind,
    policy_row,
)
from mra.core.policy_types import (
    ActionPolicy,
    ApprovalRequirement,
    DraftFacts,
    JournalLine,
    NoAction,
    NoActionReason,
    NoRecheckReason,
    PlannedComponent,
    ProposalPlan,
    ReferenceDate,
    UncoveredFinding,
    Wait,
    Waiting,
)
from mra.core.records import OrderId, Payment
from mra.core.sizing import (
    PRIMARY_CAUSE_PENDING,
    PRIMARY_NONE,
    PRIMARY_NOT_ASSESSED,
    DifferenceType,
    OrderAssessment,
)

__all__ = [
    "CHANGES_BOOKS",
    "CHASING",
    "CUSTOMER_ACTIONS",
    "HOLDER",
    "POLICY_TABLE",
    "Action",
    "ActionPolicy",
    "ApprovalRequirement",
    "ApprovalRule",
    "Determination",
    "DraftFacts",
    "JournalLine",
    "NoAction",
    "NoActionReason",
    "NoRecheckReason",
    "PlannedComponent",
    "PolicyError",
    "PolicyRow",
    "ProposalPlan",
    "Recipient",
    "ReferenceDate",
    "ReferenceDateKind",
    "UncoveredFinding",
    "Wait",
    "Waiting",
    "approval_requirement",
    "bundle_amount",
    "decide",
    "format_day",
    "format_vnd",
    "holder_of",
    "policy_row",
]

_LINK_ANSWERS = (Determination.ACCEPT_GATEWAY_LINK, Determination.ACCEPT_OMS_LINK)
_ENTRY_KINDS = (Action.BOOK_CORRECTION, Action.APPLY_BANK_CREDIT)
_NOT_A_CATALOGUE_CODE = (PRIMARY_NONE, PRIMARY_CAUSE_PENDING, PRIMARY_NOT_ASSESSED)
_VIETNAMESE = "vi"
_ENGLISH = "en"


# --- approvals and money -------------------------------------------------------------------------


def approval_requirement(
    action_amount_vnd: int, changes_books: bool, p: RuleParams, *, refund: bool = False
) -> ApprovalRequirement:
    """Two named approvers when the action amount is above the threshold or any component changes
    the books, otherwise one. When both hold, the rule shown is the books (design 8.4).
    `refund` changes only the wording of the one-approver reason."""
    if action_amount_vnd < 0:
        raise PolicyError("an action amount cannot be negative")
    threshold = p.second_approver_threshold_vnd.value
    if changes_books:
        rule, approvals = ApprovalRule.CHANGES_BOOKS, 2
    elif action_amount_vnd > threshold:
        rule, approvals = ApprovalRule.AMOUNT_ABOVE_THRESHOLD, 2
    else:
        rule, approvals = ApprovalRule.SINGLE_APPROVAL, 1
    return ApprovalRequirement(
        approvals_required=approvals,
        rule=rule,
        text_vi=approval_text(rule, threshold, _VIETNAMESE, refund=refund),
        text_en=approval_text(rule, threshold, _ENGLISH, refund=refund),
    )


def bundle_amount(amounts_by_finding: Sequence[Sequence[int]]) -> int:
    """The amount to approve: within one finding the largest of its components' amounts (a refund
    and the entry that records it are the same money), across findings the sum."""
    return sum(max(amounts, default=0) for amounts in amounts_by_finding)


def holder_of(method_codes: Collection[str], p: RuleParams) -> tuple[Recipient, bool]:
    """Who holds the money, by the method codes of the order's payments: the recipient, and whether
    it is known to be a payment provider (the only holder the legal clock applies to).

    A marketplace pays out of its own escrow, a carrier holds cash on delivery, a payment provider
    holds the rest. No payment, a method in none of the three groups or in more than one, or
    payments from more than one group: a provider that is not known to be a payment provider.
    """
    groups = (
        (p.escrow_methods.value, Recipient.MARKETPLACE, False),
        (p.carrier_methods.value, Recipient.CARRIER, False),
        (p.payment_provider_methods.value, Recipient.PROVIDER, True),
    )
    found: set[tuple[Recipient, bool]] = set()
    for method in set(method_codes):
        matching = [(who, known) for methods, who, known in groups if method in methods]
        if len(matching) != 1:
            return Recipient.PROVIDER, False
        found.add(matching[0])
    if len(found) != 1:
        return Recipient.PROVIDER, False
    return next(iter(found))


# --- the facts of an order ------------------------------------------------------------------------


def _provider_code(ev: OrderEvidence, code: str) -> str | None:
    """The provider code of the payment the finding rests on: the held payment for a hold, else the
    capture the forecast used (every capture when it names none). None when they differ."""
    if code == PROVIDER_HOLD:
        paying: tuple[Payment, ...] = tuple(pay for pay in ev.payments if pay.status == HELD_STATUS)
    else:
        used = ev.forecast.capture_payment_id
        paying = tuple(pay for pay in ev.captures if used in (None, pay.payment_id))
    codes = {pay.provider_code for pay in paying}
    return next(iter(codes)) if len(codes) == 1 else None


def _recipient_ref(recipient: Recipient, code: str, ev: OrderEvidence) -> str | None:
    if recipient in (Recipient.PROVIDER, Recipient.MARKETPLACE):
        return _provider_code(ev, code)
    if recipient is Recipient.CARRIER:
        return None if ev.shipment is None else ev.shipment.carrier
    return None


def _owner(row: PolicyRow, finding: Finding | None) -> str:
    if row.owner_team is not None:
        return row.owner_team
    owner = None if finding is None or finding.cause is None else finding.cause.default_owner
    if owner is None:
        raise PolicyError(f"no owner for {row.code}: the catalogue names none")
    return owner


def _payable(finding: Finding | None) -> int:
    if finding is None or finding.explanatory_amount_vnd is None:
        raise PolicyError("the finding has no payable to size the action by")
    return finding.explanatory_amount_vnd


def _exposure_amount(a: OrderAssessment, code: str, finding: Finding | None) -> int:
    """The order's exposure as a positive figure; a pair's one payable, the same from either
    order."""
    if code == ORDER_MAPPING_ERROR:
        return _payable(finding)
    return abs(a.exposure_vnd or 0)


def _refund_amount(a: OrderAssessment, ev: OrderEvidence, code: str) -> int:
    if code == DUPLICATE_CAPTURE:
        if len(ev.unrefunded_captures) < 2:
            raise PolicyError("a duplicate capture needs at least two unrefunded captures")
        return sum(pay.amount_vnd for pay in ev.unrefunded_captures[1:])
    if code == CANCEL_NOT_REFUNDED and a.customer_money_owed_back_vnd is not None:
        return a.customer_money_owed_back_vnd
    raise PolicyError(f"no refund amount for {code}")


def _pair(
    run: MerchantRun, ev: OrderEvidence, finding: Finding
) -> tuple[OrderEvidence, OrderEvidence]:
    """The order the order system linked and the order the gateway reference names."""
    paid_by = {ref.record_id for ref in finding.evidence if ref.table == "payment"}
    for fact in ev.link_conflicts:
        if fact.conflict.payment_id in paid_by:
            oms = run.evidence.get(fact.conflict.oms_order_id)
            gateway = run.evidence.get(fact.conflict.gateway_order_id)
            if oms is None or gateway is None:
                break
            return oms, gateway
    raise PolicyError("the other order of the mis-linked pair is not in the run")


# --- the waiting part -----------------------------------------------------------------------------


def _waiting(a: OrderAssessment, ev: OrderEvidence, p: RuleParams) -> Waiting:
    if a.entitlement_vnd is None or a.money_received_vnd is None:
        raise PolicyError("an order with no figure has nothing to wait for")
    still_due = a.entitlement_vnd - a.money_received_vnd
    grace = ev.forecast.grace_ends
    if grace is None and ev.projection is not None:
        awaiting = ev.projection.kind is ProjectionKind.AWAITING_DELIVERY
        grace = None if awaiting else ev.projection.grace_ends
    if grace is None:
        if ev.payment_state is PaymentState.AWAITING_DELIVERY:
            return Waiting(still_due, None, NoRecheckReason.AWAITING_DELIVERY)
        raise PolicyError("the order has no grace end to re-check after")
    recheck = grace + timedelta(days=p.recheck_days_after_grace.value)
    return Waiting(still_due, recheck, None)


def _uncovered(
    a: OrderAssessment, findings: Sequence[Finding], extra_pending: bool
) -> tuple[UncoveredFinding, ...]:
    """The findings the action does not cover, in the assessment's order; a part of the order's
    money that no cause explains comes last, once."""
    items = [UncoveredFinding(f.finding_id, f.code) for f in findings]
    beside_a_cause = MoneyLabel.CAUSE_PENDING in a.labels and a.primary not in _NOT_A_CATALOGUE_CODE
    if beside_a_cause or extra_pending:
        items.append(UncoveredFinding(str(a.order_id), PRIMARY_CAUSE_PENDING))
    return tuple(items)


def _facts(
    a: OrderAssessment,
    finding: Finding | None,
    *,
    action_amount: int | None,
    recheck: date | None,
    deadline: date | None,
    components: tuple[str, ...],
    recipient: str,
) -> DraftFacts:
    amounts: dict[str, int] = {"exposure_vnd": a.exposure_vnd or 0}
    if action_amount is not None:
        amounts["action_amount_vnd"] = action_amount
    if finding is not None and finding.book_gap_vnd is not None:
        amounts["book_gap_vnd"] = finding.book_gap_vnd
    dates: dict[str, date] = {}
    if recheck is not None:
        dates["recheck_date"] = recheck
    if deadline is not None:
        dates["reference_deadline"] = deadline
    references = (
        (str(a.order_id),) if finding is None else tuple(ref.record_id for ref in finding.evidence)
    )
    return DraftFacts(
        cause_code=a.primary,
        amounts=MappingProxyType(amounts),
        dates=MappingProxyType(dates),
        references=references,
        components=components,
        recipient=recipient,
    )


# --- the policy of one order ----------------------------------------------------------------------


def _row_policy(
    row: PolicyRow, cause_code: str, *, wait_only: bool, in_window: bool
) -> ActionPolicy:
    """The policy of an order that is exactly its row: the wait row, or the not-assessed row.
    Nothing is sent to anyone, so there are no recipients."""
    return ActionPolicy(
        cause_code=cause_code,
        allowed=row.allowed,
        required=row.required,
        one_of=row.one_of,
        never=row.never,
        customer_contact_forbidden=row.customer_contact_forbidden,
        wait_only=wait_only,
        in_window=in_window,
        recipients=MappingProxyType({}),
    )


def _matched_policy() -> ActionPolicy:
    """A matched order has no row: nothing is allowed."""
    return ActionPolicy(
        cause_code=PRIMARY_NONE,
        allowed=(),
        required=(),
        one_of=(),
        never=tuple(Action),
        customer_contact_forbidden=False,
        wait_only=False,
        in_window=False,
        recipients=MappingProxyType({}),
    )


def _order_policy(
    row: PolicyRow,
    *,
    in_window: bool,
    entry_has_lines: bool,
    confirmed_unpaid: bool | None,
    holder: Recipient,
) -> ActionPolicy:
    """The row of the cause with this order's own changes: no chasing while money is still due
    inside the window; the book entry required exactly when its lines are not empty; and, on a
    mis-linked pair that has been answered, the customer contact only on the confirmed order."""
    allowed = list(row.allowed)
    required = list(row.required)
    one_of = list(row.one_of)
    never = list(row.never)
    forbidden = row.customer_contact_forbidden
    if in_window:
        allowed = [a for a in allowed if a not in CHASING]
        required = [a for a in required if a not in CHASING]
        one_of = [a for a in one_of if a not in CHASING]
        never += [a for a in Action if a in CHASING and a not in never]
    if Action.BOOK_CORRECTION in row.default:
        if entry_has_lines and Action.BOOK_CORRECTION not in required:
            required.append(Action.BOOK_CORRECTION)
        if not entry_has_lines and Action.BOOK_CORRECTION in required:
            required.remove(Action.BOOK_CORRECTION)
    if confirmed_unpaid is False:
        allowed = [a for a in allowed if a is not Action.COLLECT_FROM_CUSTOMER]
        never.append(Action.COLLECT_FROM_CUSTOMER)
        forbidden = True
    return ActionPolicy(
        cause_code=row.code,
        allowed=tuple(allowed),
        required=tuple(required),
        one_of=tuple(one_of),
        never=tuple(never),
        customer_contact_forbidden=forbidden,
        wait_only=False,
        in_window=in_window,
        recipients=MappingProxyType(
            {
                a: holder if row.recipients[a] == HOLDER else Recipient(row.recipients[a])
                for a in allowed
                if a is not Action.WAIT
            }
        ),
    )


# --- reference dates ------------------------------------------------------------------------------


def _legal_pair(as_of: date, p: RuleParams) -> tuple[ReferenceDate, ReferenceDate]:
    calendar = Calendar(p.holidays.value)
    resolution = calendar.add_business_days(as_of, p.complaint_resolution_working_days.value)
    compensation = calendar.add_business_days(
        resolution, p.complaint_compensation_working_days.value
    )
    return (
        ReferenceDate(
            ReferenceDateKind.LEGAL_RESOLUTION_DUE,
            resolution,
            True,
            p.complaint_resolution_working_days.source,
        ),
        ReferenceDate(
            ReferenceDateKind.LEGAL_COMPENSATION_DUE,
            compensation,
            True,
            p.complaint_compensation_working_days.source,
        ),
    )


def _reference_dates(
    components: Sequence[PlannedComponent],
    row: PolicyRow,
    ev: OrderEvidence,
    as_of: date,
    p: RuleParams,
) -> tuple[ReferenceDate, ...]:
    """The legal, estimated and target dates of design 5.5 for the components they apply to."""
    _, provider_known = holder_of([pay.method_code for pay in ev.payments], p)
    dates: list[ReferenceDate] = []
    for c in components:
        if c.kind is Action.REFUND_CUSTOMER and row.code == DUPLICATE_CAPTURE:
            latest = max(
                local_time(pay.completed_at or pay.initiated_at).date()
                for pay in ev.unrefunded_captures
            )
            dates.append(
                ReferenceDate(
                    ReferenceDateKind.LEGAL_COMPLAINT_UNTIL,
                    latest + timedelta(days=p.complaint_window_days.value),
                    True,
                    p.complaint_window_days.source,
                )
            )
        elif c.kind is Action.DISPUTE_CHARGEBACK:
            # The clock that runs against the merchant. The bank's own complaint clock is owed to
            # the cardholder, and would read as time the merchant does not have.
            days = DEFAULT_CASE_PARAMS.dispute_document_working_days
            debited = max(debit.booking_date for debit in ev.tied_bank_debits)
            due = Calendar(p.holidays.value).add_business_days(debited, days.value)
            dates.append(ReferenceDate(ReferenceDateKind.DOCUMENTS_DUE, due, False, days.source))
        elif (
            c.kind is Action.CLAIM and row.recipients.get(Action.CLAIM) == HOLDER and provider_known
        ):
            dates.extend(_legal_pair(as_of, p))
        elif (
            c.kind is Action.REFUND_CUSTOMER
            and row.code == CANCEL_NOT_REFUNDED
            and ev.order.cancelled_at is not None
        ):
            cancelled = local_time(ev.order.cancelled_at).date()
            dates.append(
                ReferenceDate(
                    ReferenceDateKind.OUR_TARGET,
                    cancelled + timedelta(days=p.refund_target_days.value),
                    False,
                    p.refund_target_days.source,
                )
            )
    return tuple(dates)


# --- the decision ---------------------------------------------------------------------------------


def _check_tokens(plan: ProposalPlan | Wait, limit: int) -> None:
    """Every identifier and code from a data file that the decision carries is one plain token, of
    a bounded length for an identifier, whether or not a sentence prints it."""
    check_token(str(plan.order_id), "an order id", limit)
    check_token(plan.owner_team, "an owner", limit)
    for reference in plan.facts.references:
        check_token(reference, "a record identifier", limit)
    if isinstance(plan, ProposalPlan):
        for order in plan.order_ids:
            check_token(str(order), "an order id", limit)
        for c in plan.components:
            check_token(c.owner_team, "an owner", limit)
            if c.recipient_ref is not None:
                check_token(c.recipient_ref, "a recipient reference", limit)
        for line in plan.journal_lines:
            check_token(str(line.order_id), "an order id", limit)


def _wait(
    a: OrderAssessment,
    ev: OrderEvidence,
    finding: Finding | None,
    p: RuleParams,
    in_window: bool,
) -> Wait:
    row = policy_row(IN_TRANSIT)
    if row.owner_team is None:
        raise PolicyError("the wait row names no owner")
    waiting = _waiting(a, ev, p)
    uncovered = _uncovered(a, [f for f in a.findings if f.code != IN_TRANSIT], False)
    notes = {
        lang: render_wait(lang, str(a.order_id), a.primary, waiting, uncovered)
        for lang in (_VIETNAMESE, _ENGLISH)
    }
    return Wait(
        order_id=a.order_id,
        cause_code=a.primary,
        policy=_row_policy(row, a.primary, wait_only=True, in_window=in_window),
        waiting=waiting,
        owner_team=row.owner_team,
        uncovered=uncovered,
        needs_person=bool(uncovered),
        note_vi=notes[_VIETNAMESE],
        note_en=notes[_ENGLISH],
        answer_changes_plan=False,
        facts=_facts(
            a,
            finding,
            action_amount=None,
            recheck=waiting.recheck_date,
            deadline=None,
            components=(Action.WAIT.value,),
            recipient="NONE",
        ),
    )


def _plan(
    run: MerchantRun,
    a: OrderAssessment,
    ev: OrderEvidence,
    p: RuleParams,
    determination: Determination | None,
    as_of: date,
    in_window: bool,
) -> ProposalPlan:
    code = a.primary
    finding = a.findings[0] if a.findings else None
    answered = determination in _LINK_ANSWERS
    row = policy_row(code, determined=answered)
    kinds = tuple(k for k in row.default if not (in_window and k in CHASING))
    owner = _owner(row, finding)
    holder, _ = holder_of([pay.method_code for pay in ev.payments], p)

    # The pair, once a person has answered: which order is confirmed unpaid, and the entry of both
    # orders. Before an answer the review needs nothing from the other order.
    confirmed_unpaid: bool | None = None
    link: tuple[str, str] | None = None
    entry = BookEntry(())
    if code == ORDER_MAPPING_ERROR:
        if answered:
            if finding is None:
                raise PolicyError("a mis-linked pair has no finding to answer")
            oms, gateway = _pair(run, ev, finding)
            gateway_holds = determination is Determination.ACCEPT_GATEWAY_LINK
            entry = pair_entry(oms, gateway, gateway_holds, p)
            paid, unpaid = (gateway, oms) if gateway_holds else (oms, gateway)
            confirmed_unpaid = a.order_id == unpaid.order_id
            link = (str(paid.order_id), str(unpaid.order_id))
    elif any(k in _ENTRY_KINDS for k in kinds):
        gap = None if finding is None else finding.book_gap_vnd
        entry = entry_for(code, ev, gap, p)
    entry_total = sum(line.debit_vnd for line in entry.lines)

    components: list[PlannedComponent] = []
    for kind in kinds:
        if kind in _ENTRY_KINDS:
            if not entry.lines and kind is not kinds[0]:
                continue
            amount = entry_total
        elif kind is Action.LINK_CORRECTION:
            amount = _payable(finding)
        elif kind is Action.REFUND_CUSTOMER:
            amount = _refund_amount(a, ev, code)
        else:
            amount = _exposure_amount(a, code, finding)
        if amount < 0:
            raise PolicyError(f"the {kind} amount is below 0")
        who = row.recipients[kind]
        recipient = holder if who == HOLDER else Recipient(who)
        components.append(
            PlannedComponent(
                kind=kind,
                recipient_kind=recipient,
                recipient_ref=_recipient_ref(recipient, code, ev),
                owner_team=owner,
                amount_vnd=amount,
                changes_books=kind in CHANGES_BOOKS,
            )
        )
    lead = components[0]
    changes_books = any(c.changes_books for c in components)
    action_amount = bundle_amount([[c.amount_vnd for c in components]])
    refund = any(c.kind is Action.REFUND_CUSTOMER for c in components)
    approval = approval_requirement(action_amount, changes_books, p, refund=refund)
    dates = _reference_dates(components, row, ev, as_of, p)
    journal = entry.lines if any(c.kind in _ENTRY_KINDS for c in components) else ()

    others = a.findings[1:]
    uncovered = _uncovered(a, others, entry.unabsorbed_vnd > 0)
    waiting = (
        _waiting(a, ev, p) if in_window and any(f.code == IN_TRANSIT for f in a.findings) else None
    )
    sent = a.always_review or bool(uncovered)
    # The row has another form once a person has answered; a plan that holds only until then
    # needs an order that goes to a person to give the answer.
    answer_changes_plan = determination is None and policy_row(code, determined=True) != row
    if answer_changes_plan and not sent:
        raise PolicyError(
            f"order {a.order_id!r} needs a person's determination but is not sent to a person"
        )
    policy = _order_policy(
        row,
        in_window=in_window,
        entry_has_lines=bool(journal),
        confirmed_unpaid=confirmed_unpaid,
        holder=holder,
    )
    planned_kinds = {c.kind for c in components}
    plan = ProposalPlan(
        order_id=a.order_id,
        cause_code=code,
        policy=policy,
        finding_ids=() if finding is None else (finding.finding_id,),
        order_ids=(a.order_id,) if finding is None else finding.orders,
        components=tuple(components),
        recipient_kind=lead.recipient_kind,
        recipient_ref=lead.recipient_ref,
        owner_team=owner,
        action_amount_vnd=action_amount,
        changes_books=changes_books,
        approval=approval,
        journal_lines=journal,
        reference_dates=dates,
        waiting=waiting,
        uncovered=uncovered,
        needs_person=sent and determination is None,
        determination_subject=(
            (str(a.order_id) if finding is None else finding.finding_id) if sent else None
        ),
        draft_vi="",
        draft_en="",
        answer_changes_plan=answer_changes_plan,
        facts=_facts(
            a,
            finding,
            action_amount=action_amount,
            recheck=None if waiting is None else waiting.recheck_date,
            deadline=dates[0].on if dates else None,
            components=tuple(str(c.kind) for c in components),
            recipient=str(lead.recipient_kind),
        ),
    )
    expected = (
        ev.shipment.expected_remit_date
        if ev.shipment is not None
        and any(
            c.kind is Action.CLAIM and c.recipient_kind is Recipient.CARRIER for c in components
        )
        else None
    )
    context = DraftContext(
        account_names={account: name for name, account in p.ledger_accounts.value},
        expected_remit=expected,
        books_may_need_entry=(
            Action.BOOK_CORRECTION in policy.allowed and Action.BOOK_CORRECTION not in planned_kinds
        ),
        link=link,
        no_cancellation_time=(
            code == CANCEL_NOT_REFUNDED
            and Action.REFUND_CUSTOMER in planned_kinds
            and ev.order.cancelled_at is None
        ),
        resolution_days=p.complaint_resolution_working_days.value,
        compensation_days=p.complaint_compensation_working_days.value,
        citation=p.legal_clock_citation.value,
        as_of=as_of,
    )
    drafts = {lang: render_plan(lang, plan, context) for lang in (_VIETNAMESE, _ENGLISH)}
    return replace(plan, draft_vi=drafts[_VIETNAMESE], draft_en=drafts[_ENGLISH])


def _answer(value: object) -> Determination | None:
    """A determination read by its value: `None`, a member of `Determination`, or any string equal
    to one of its four values (the workflow store's own enum member is such a string). Anything
    else is refused."""
    if value is None:
        return None
    if isinstance(value, str):
        try:
            return Determination(str.__str__(value))
        except ValueError:
            pass
    raise PolicyError(f"{value!r} is not an answer the policy accepts")


def decide(
    run: MerchantRun,
    order_id: OrderId,
    p: RuleParams,
    *,
    determination: Determination | str | None = None,
    as_of: date | None = None,
) -> NoAction | Wait | ProposalPlan:
    """The decision for one order, from its assessment and fact sheet in the run.

    Matched and not-assessed orders get no action. Money still due inside its window is a wait when
    nothing else can be done for it (design 3.6, D-39). Everything else is a plan of the default
    components of the primary cause's row; the other findings of the order are named, not acted on,
    and send the order to a person. `as_of` is the day a claim would be filed; it defaults to the
    cut-off date. `PolicyError` for an order not in the run and for a determination that does not
    apply to it.
    """
    answer = _answer(determination)
    if not isinstance(order_id, str):
        raise PolicyError("an order id is a string")
    limit = p.identifier_max_length.value
    check_token(order_id, "an order id", limit)
    assessment = run.assessments.get(order_id)
    ev = run.evidence.get(order_id)
    if assessment is None or ev is None:
        raise PolicyError(f"order {order_id!r} is not in the run")
    if assessment.order_id != order_id or ev.order_id != order_id:
        raise PolicyError(f"the run holds another order's records under {order_id!r}")
    code = assessment.primary
    if code in (PRIMARY_NONE, PRIMARY_NOT_ASSESSED):
        if answer is not None:
            raise PolicyError(f"order {order_id!r} is not sent to a person: no answer applies")
        matched = code == PRIMARY_NONE
        return NoAction(
            order_id=order_id,
            cause_code=code,
            policy=_matched_policy()
            if matched
            else _row_policy(policy_row(code), code, wait_only=False, in_window=False),
            reason=NoActionReason.MATCHED if matched else NoActionReason.NOT_ASSESSED,
            answer_changes_plan=False,
        )
    row = policy_row(code)
    if code not in _NOT_A_CATALOGUE_CODE and (
        not assessment.findings or assessment.findings[0].code != code
    ):
        raise PolicyError(f"the first finding of order {order_id!r} is not its primary cause")
    if answer in _LINK_ANSWERS and code != ORDER_MAPPING_ERROR:
        raise PolicyError(f"order {order_id!r} has no link conflict: a link answer does not apply")
    if answer is Determination.ACCEPT_RULES and code == ORDER_MAPPING_ERROR:
        raise PolicyError("a mis-linked pair needs one of the two link answers")
    in_window = assessment.difference_type is DifferenceType.DELAY
    if not any(k is not Action.WAIT and not (in_window and k in CHASING) for k in row.default):
        if answer is not None:
            raise PolicyError("a wait takes no determination")
        wait = _wait(
            assessment, ev, assessment.findings[0] if assessment.findings else None, p, in_window
        )
        _check_tokens(wait, limit)
        return wait
    plan = _plan(run, assessment, ev, p, answer, as_of or p.cutoff_date.value, in_window)
    _check_tokens(plan, limit)
    if answer is not None:
        if plan.determination_subject is None:
            raise PolicyError(f"order {order_id!r} is not sent to a person: no answer applies")
        if answer is Determination.DEFER:
            return NoAction(
                order_id=order_id,
                cause_code=code,
                policy=plan.policy,
                reason=NoActionReason.DEFERRED,
                answer_changes_plan=False,
            )
    return plan
