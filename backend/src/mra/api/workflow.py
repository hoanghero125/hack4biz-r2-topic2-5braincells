"""What a change would produce, decided from the sample state. Nothing is stored."""

from collections.abc import Sequence

from mra.api import sample_data
from mra.api.errors import ApiError, ErrorCode
from mra.api.schemas import (
    ApprovalDecision,
    ApprovalRecord,
    ApprovalResult,
    BilingualText,
    DemoUser,
    DeterminationAnswer,
    DeterminationResult,
    ExportPack,
    Finding,
    FindingState,
    InvestigationRef,
    InvestigationSource,
    InvestigationStatus,
    OrderDetail,
    Proposal,
    ProposalRef,
    ProposalState,
    UserRole,
)

DECIDED = (ProposalState.APPROVED, ProposalState.REJECTED, ProposalState.EXPORTED)
CLOSED = (ProposalState.SUPERSEDED, ProposalState.DEFERRED)


def _conflict(code: ErrorCode, message: str) -> ApiError:
    return ApiError(409, code, message)


def decide_approval(
    proposal: Proposal, user: DemoUser, decision: ApprovalDecision
) -> ApprovalResult:
    """The new state if `user` gave `decision` on `proposal`, or the error that refuses it."""
    if proposal.state == ProposalState.PROPOSED and user.role == UserRole.SECOND_APPROVER:
        raise ApiError(
            403, ErrorCode.NOT_AN_APPROVER, "A second approver gives the second approval only."
        )
    if proposal.state in DECIDED:
        raise _conflict(ErrorCode.ALREADY_DECIDED, "The proposal has already been decided.")
    if proposal.state in CLOSED:
        raise _conflict(ErrorCode.INVALID_STATE, "The proposal can no longer be decided.")
    if proposal.state == ProposalState.NEEDS_DETERMINATION:
        raise _conflict(ErrorCode.DETERMINATION_REQUIRED, "A determination must be recorded first.")
    if proposal.finding_changed_since_snapshot:
        raise _conflict(ErrorCode.STALE_FINDING, "The finding changed after the proposal was made.")
    if proposal.state == ProposalState.AWAITING_SECOND and any(
        given.user_id == user.user_id for given in proposal.approvals_given
    ):
        raise _conflict(
            ErrorCode.SECOND_APPROVER_MUST_DIFFER,
            "The second approval must come from someone else.",
        )
    if decision == ApprovalDecision.REJECT:
        state = ProposalState.REJECTED
    elif proposal.state == ProposalState.PROPOSED and proposal.approvals_required > 1:
        state = ProposalState.AWAITING_SECOND
    else:
        state = ProposalState.APPROVED
    return ApprovalResult(
        proposal_id=proposal.proposal_id,
        approval=ApprovalRecord(
            user_id=user.user_id,
            display_name=user.display_name,
            decision=decision,
            decided_at=sample_data.SAMPLE_NOW,
        ),
        state=state,
    )


def export_pack(
    proposal: Proposal, orders: Sequence[OrderDetail], findings: Sequence[Finding]
) -> ExportPack:
    """The document for an approved proposal; the same each time."""
    if proposal.state not in (ProposalState.APPROVED, ProposalState.EXPORTED):
        raise _conflict(ErrorCode.INVALID_STATE, "Only an approved proposal can be exported.")
    order_ids = {f.order_id for f in findings if f.finding_id in proposal.finding_ids}
    records = [e.record_id for o in orders if o.order_id in order_ids for e in o.evidence]
    return ExportPack(
        proposal_id=proposal.proposal_id,
        state=ProposalState.EXPORTED,
        title=f"Action pack for {proposal.proposal_id}",
        draft=proposal.draft,
        journal_lines=proposal.journal_lines,
        reference_dates=proposal.reference_dates,
        evidence_record_ids=records,
        notice=BilingualText(vi="Không có gì được gửi đi.", en="Nothing was sent."),
    )


def determine(finding: Finding, answer: DeterminationAnswer, user: DemoUser) -> DeterminationResult:
    """The result of recording `answer` on a finding that awaits one."""
    if finding.state != FindingState.AWAITING_DETERMINATION:
        raise _conflict(ErrorCode.INVALID_STATE, "The finding is not awaiting a determination.")
    deferred = answer == DeterminationAnswer.DEFER
    return DeterminationResult(
        finding_id=finding.finding_id,
        answer=answer,
        recorded_by_user_id=user.user_id,
        recorded_at=sample_data.SAMPLE_NOW,
        finding_state=FindingState.CLOSED if deferred else FindingState.PROPOSED,
        proposal=(
            None
            if finding.proposal_id is None
            else ProposalRef(
                proposal_id=finding.proposal_id,
                state=ProposalState.DEFERRED if deferred else ProposalState.PROPOSED,
            )
        ),
    )


def investigate(order: OrderDetail, force: bool) -> tuple[int, InvestigationRef]:
    """200 with the stored investigation, or 202 with the one that would start."""
    latest = order.latest_investigation
    if latest is not None and latest.status == InvestigationStatus.RUNNING:
        raise _conflict(ErrorCode.INVESTIGATION_IN_PROGRESS, "An investigation is already running.")
    if latest is not None and latest.status == InvestigationStatus.COMPLETED and not force:
        return 200, latest.model_copy(update={"reused": True})
    return 202, InvestigationRef(
        investigation_id=f"{order.order_id}-NEW-INVESTIGATION",
        order_id=order.order_id,
        status=InvestigationStatus.RUNNING,
        source=InvestigationSource.DETERMINISTIC,
        reused=False,
    )


def awaiting(proposal: Proposal, user: DemoUser) -> bool:
    """Whether `user` could give the next approval of `proposal`."""
    if proposal.finding_changed_since_snapshot or any(
        given.user_id == user.user_id for given in proposal.approvals_given
    ):
        return False
    if proposal.state == ProposalState.AWAITING_SECOND:
        return True
    return proposal.state == ProposalState.PROPOSED and user.role != UserRole.SECOND_APPROVER
