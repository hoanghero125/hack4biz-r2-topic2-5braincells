"""The rule table behind the 409 answers, on small hand-made proposals."""

import pytest

from mra.api import sample_data as sd
from mra.api.errors import ApiError, ErrorCode
from mra.api.schemas import (
    ApprovalDecision,
    DemoUser,
    InvestigationRef,
    InvestigationSource,
    InvestigationStatus,
    Proposal,
    ProposalState,
)
from mra.api.workflow import decide_approval, investigate

OWNER = next(u for u in sd.SAMPLE_USERS if u.user_id == sd.USER_COMPANY_OWNER)
SECOND = next(u for u in sd.SAMPLE_USERS if u.user_id == sd.USER_HOUSEHOLD_SECOND_APPROVER)
APPROVE = ApprovalDecision.APPROVE


def proposals(state: ProposalState) -> list[Proposal]:
    return [p for m in sd.SAMPLE_MERCHANTS.values() for p in m.proposals if p.state == state]


def refused(proposal: Proposal, user: DemoUser = OWNER) -> ErrorCode:
    with pytest.raises(ApiError) as raised:
        decide_approval(proposal, user, APPROVE)
    return raised.value.code


@pytest.mark.parametrize(
    ("state", "code"),
    [
        (ProposalState.APPROVED, ErrorCode.ALREADY_DECIDED),
        (ProposalState.REJECTED, ErrorCode.ALREADY_DECIDED),
        (ProposalState.EXPORTED, ErrorCode.ALREADY_DECIDED),
        (ProposalState.SUPERSEDED, ErrorCode.INVALID_STATE),
        (ProposalState.DEFERRED, ErrorCode.INVALID_STATE),
        (ProposalState.NEEDS_DETERMINATION, ErrorCode.DETERMINATION_REQUIRED),
    ],
)
def test_a_state_that_cannot_be_approved_names_its_code(
    state: ProposalState, code: ErrorCode
) -> None:
    assert refused(proposals(state)[0]) == code


def test_a_stale_proposal_is_refused() -> None:
    stale = next(p for p in proposals(ProposalState.PROPOSED) if p.finding_changed_since_snapshot)
    assert refused(stale) == ErrorCode.STALE_FINDING


def test_a_second_approver_cannot_give_the_first_approval() -> None:
    fresh = next(
        p
        for p in proposals(ProposalState.PROPOSED)
        if not p.finding_changed_since_snapshot and not p.approvals_given
    )
    assert refused(fresh, SECOND) == ErrorCode.NOT_AN_APPROVER


def test_the_first_approver_cannot_also_give_the_second_approval() -> None:
    waiting = proposals(ProposalState.AWAITING_SECOND)[0]
    giver = next(u for u in sd.SAMPLE_USERS if u.user_id == waiting.approvals_given[0].user_id)
    assert refused(waiting, giver) == ErrorCode.SECOND_APPROVER_MUST_DIFFER


def test_the_number_of_approvals_required_decides_the_state_after_a_first_approval() -> None:
    fresh = [
        p
        for p in proposals(ProposalState.PROPOSED)
        if not p.finding_changed_since_snapshot and not p.approvals_given
    ]
    results = {p.approvals_required: decide_approval(p, OWNER, APPROVE).state for p in fresh}
    assert results == {1: ProposalState.APPROVED, 2: ProposalState.AWAITING_SECOND}


def test_a_rejection_gives_rejected() -> None:
    fresh = proposals(ProposalState.PROPOSED)[0]
    result = decide_approval(fresh, OWNER, ApprovalDecision.REJECT)
    assert result.state == ProposalState.REJECTED


def ref(status: InvestigationStatus) -> InvestigationRef:
    return InvestigationRef(
        investigation_id="X",
        order_id="O",
        status=status,
        source=InvestigationSource.DETERMINISTIC,
        reused=False,
    )


def test_investigation_statuses() -> None:
    order = sd.SAMPLE_MERCHANTS[sd.MERCHANT_COMPANY].orders[0].model_copy()
    for status, force, answer in (
        (None, False, 202),
        (InvestigationStatus.COMPLETED, False, 200),
        (InvestigationStatus.COMPLETED, True, 202),
        (InvestigationStatus.FAILED, False, 202),
    ):
        latest = None if status is None else ref(status)
        code, _ = investigate(order.model_copy(update={"latest_investigation": latest}), force)
        assert code == answer
    running = order.model_copy(update={"latest_investigation": ref(InvestigationStatus.RUNNING)})
    with pytest.raises(ApiError) as raised:
        investigate(running, False)
    assert raised.value.code == ErrorCode.INVESTIGATION_IN_PROGRESS
