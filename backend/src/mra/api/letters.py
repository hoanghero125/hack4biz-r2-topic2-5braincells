"""The letter of a stored proposal, as served: the AI's draft when its amounts are the proposal's,
else the rules' own letter, with the reference block and the approval's place in the trail."""

from collections.abc import Sequence

from mra.api.assembly import trail_head_of
from mra.api.deps import MerchantContext
from mra.api.engine import EngineMerchant
from mra.api.investigations import REFERENCE_DEADLINE, deadline_of, references_of
from mra.api.schemas import (
    BilingualText,
    InvestigationReference,
    InvestigationSource,
    LabelCode,
    LetterDetail,
    LetterDetailKind,
    ProposalLetter,
    RecipientKind,
)
from mra.core.classify import CHARGEBACK
from mra.core.evidence import OrderEvidence
from mra.core.letter import (
    EXTERNAL,
    LETTER_CAUSES,
    Bilingual,
    UsableDraft,
    addressed,
    letter_details,
    paid_by_customer,
    recipient_name,
    rules_letter,
    usable_draft,
)
from mra.core.names import accounting_words, name_codes
from mra.core.params import DEFAULT_CASE_FILE_PARAMS, DEFAULT_PARAMS
from mra.core.policy_table import Recipient
from mra.core.records import OrderId
from mra.workflow import (
    AuditEvent,
    AuditEventType,
    ChainHead,
    InvestigationView,
    Proposal,
    ProposalSource,
    ProposalState,
    WorkflowStore,
    merchant_trail,
)

APPROVED_STATES = frozenset(
    {ProposalState.APPROVED, ProposalState.EXPORTED, ProposalState.SENT, ProposalState.CLOSED}
)


def letter_of(
    ctx: MerchantContext, store: WorkflowStore, engine: EngineMerchant, stored: Proposal
) -> ProposalLetter | None:
    """The letter of the proposal's component addressed outside the company; `None` when it has
    none."""
    outside = [c for c in stored.components if Recipient(c.recipient_kind.value) in EXTERNAL]
    cause = str(stored.finding_snapshot["cause_code"])
    if not outside or cause not in LETTER_CAUSES:
        return None
    component = outside[0]
    recipient, amount = Recipient(component.recipient_kind.value), component.amount_vnd
    order_id = _first_order(stored)
    ev = engine.run.evidence[order_id]
    name = recipient_name(recipient, component.recipient_ref, str(order_id))
    approved = stored.state in APPROVED_STATES
    trail = store.audit_events(ctx.merchant_id)
    approvals = _approvals(trail, stored)
    # What the first person approved is what the second approves and what is printed: an answer the
    # AI gives later does not change it.
    until = approvals[0].occurred_at if approvals else None
    case = store.latest_case(ctx.merchant_id, str(order_id), engine.run_id, until=until)
    shown = None if case is None else case.shown_run
    deadline = deadline_of(engine.decisions.get(order_id))
    references: list[InvestigationReference] = (
        [] if shown is None else references_of(shown, deadline)
    )
    draft = None if shown is None else _ai_draft(shown, references, cause, recipient, amount, ev)
    if draft is None:
        as_of = DEFAULT_PARAMS.cutoff_date.value
        body, references = _served(rules_letter(cause, recipient, name, amount, ev, as_of)), []
    else:
        text = draft.approved if approved else draft.written
        # A partner whose name is known is addressed by it, as in the rules' own letter.
        named = recipient is not Recipient.CUSTOMER and component.recipient_ref is not None
        body = _in_product_words(addressed(text, name) if named else text)
    return ProposalLetter(
        recipient_kind=RecipientKind(recipient.value),
        recipient=_served(name),
        sender_name=engine.scope.merchant.trade_name,
        source=InvestigationSource.DETERMINISTIC if draft is None else InvestigationSource.LIVE,
        body=body,
        references=references,
        details=[
            LetterDetail(kind=LetterDetailKind(row.kind.value), value=_served(row.text))
            for row in letter_details(cause, recipient, amount, ev, engine.scope.settlements)
        ],
        labels=[LabelCode(label.value) for label in engine.run.assessments[order_id].labels],
        audit_code=_approval_code(trail, approvals[-1]) if approved else None,
    )


def _first_order(stored: Proposal) -> OrderId:
    orders = stored.finding_snapshot["order_ids"]
    assert isinstance(orders, list)
    return OrderId(orders[0])


def _ai_draft(
    shown: InvestigationView,
    references: list[InvestigationReference],
    cause: str,
    recipient: Recipient,
    amount_vnd: int,
    ev: OrderEvidence,
) -> UsableDraft | None:
    """The draft of the shown answer when the AI wrote it for this recipient and it may be sent."""
    stored = shown.investigation
    if stored.source is not ProposalSource.LIVE or not shown.check.servable or not stored.result:
        return None
    action = stored.result.get("proposed_action")
    if not isinstance(action, dict) or action.get("recipient") != recipient.value:
        return None
    known = {r.reference for r in references if r.value is not None or r.record_id is not None}
    if cause == CHARGEBACK:
        # The date of a dispute is an estimate the merchant works to, not one to give the bank.
        known.discard(f"finding.{REFERENCE_DEADLINE}")
    return usable_draft(
        Bilingual(action["draft"]["vi"], action["draft"]["en"]),
        {
            r.reference: r.value
            for r in references
            if r.value_type == "vnd" and isinstance(r.value, int)
        },
        known,
        amount_vnd,
        recipient,
        paid_by_customer(ev),
        DEFAULT_CASE_FILE_PARAMS,
    )


def _served(text: Bilingual) -> BilingualText:
    return BilingualText(vi=text.vi, en=text.en)


def _in_product_words(text: Bilingual) -> BilingualText:
    return BilingualText(
        vi=accounting_words(name_codes(text.vi, "vi")), en=name_codes(text.en, "en")
    )


def _approvals(trail: Sequence[AuditEvent], stored: Proposal) -> list[AuditEvent]:
    """The approvals given on the proposal, in order."""
    return [
        event
        for event in trail
        if event.subject_id == stored.proposal_id
        and event.event_type is AuditEventType.APPROVAL_GRANTED
    ]


def _approval_code(trail: Sequence[AuditEvent], last: AuditEvent) -> str:
    """Where the approval that completed the proposal stands in the merchant's own trail."""
    return trail_head_of(merchant_trail(trail), ChainHead(last.sequence, last.hash))
