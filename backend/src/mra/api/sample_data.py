"""Sample content for the stub answers. This is the only product file that holds sample ids.

Everything here is invented: ids have a visibly fake shape, names are made up and no value
comes from the data package. Nothing is stored; the routes read this content and answer from it.
"""

import hashlib
from dataclasses import dataclass
from datetime import date, datetime
from typing import Any

from mra.api.engine import name_users
from mra.api.schemas import (
    ActionComponent,
    ActorKind,
    AgeingBucket,
    Agreement,
    ApprovalDecision,
    ApprovalRecord,
    ApprovalRule,
    AuditEvent,
    AuditEventType,
    BankCreditBridge,
    BilingualText,
    BookedWithoutCredit,
    BridgeAmount,
    BusinessType,
    CaseStage,
    ChannelVerdict,
    CheckResult,
    ClosureKind,
    Confidence,
    Consent,
    ConsentPurpose,
    ConsentStatus,
    CreditReconcilingAmount,
    CreditReconcilingLine,
    CreditStatus,
    CreditSuggestion,
    CreditSummary,
    DeductionBreakdown,
    DemoUser,
    DifferenceCount,
    DifferenceType,
    EntitlementBasis,
    EvidenceKind,
    EvidenceRecord,
    ExposureBreakdown,
    FeeBreakdown,
    Figure,
    FigureStatus,
    Finding,
    FindingState,
    Investigation,
    InvestigationRef,
    InvestigationResult,
    InvestigationSource,
    InvestigationStatus,
    InvestigationStep,
    JournalLine,
    LabelCode,
    MeasureGroupBy,
    MeasureRow,
    MeasureSheet,
    MerchantOverview,
    MerchantRef,
    MoneyPosition,
    NonSalesCredit,
    NonSalesCreditKind,
    OrderDetail,
    OverviewTotals,
    PeriodRevenue,
    Pile,
    Piles,
    Priority,
    PriorityItem,
    Proposal,
    ProposalRef,
    ProposalState,
    Rate,
    RecipientKind,
    Recommendation,
    RecommendationSource,
    ReferenceDate,
    ReferenceDateKind,
    RevenueBridge,
    RevenueBridgeLine,
    RootCause,
    SettlementSpeed,
    StepKind,
    SubjectType,
    TieStrength,
    TokenUsage,
    UnmatchedCredit,
    UserRole,
    Verdict,
    VpbankBlock,
    VpbankFit,
)
from mra.core.calendar import Calendar, expected_payout_date, is_overdue, local_time
from mra.core.forecast import BlankReason
from mra.core.holders import HolderKind as CoreHolderKind
from mra.core.holders import Receivable
from mra.core.measures import ratio_bps, ties_out
from mra.core.params import DEFAULT_PARAMS
from mra.core.records import PACKAGE_TZ
from mra.workflow import ProposalState as StoredState
from mra.workflow import case_stage

MERCHANT_COMPANY = "DEMO-SHOP-A"
MERCHANT_HOUSEHOLD = "DEMO-SHOP-B"

USER_COMPANY_OWNER = "DEMO-USER-A-OWNER"
USER_COMPANY_ACCOUNTANT = "DEMO-USER-A-ACCOUNTANT"
USER_HOUSEHOLD_OWNER = "DEMO-USER-B-OWNER"
USER_HOUSEHOLD_SECOND_APPROVER = "DEMO-USER-B-SECOND"
USER_BANK_STAFF = "DEMO-USER-BANK"

CAL = Calendar()
GRACE_DAYS = DEFAULT_PARAMS.grace_business_days.value
CUTOFF_DATE = DEFAULT_PARAMS.cutoff_date.value
LOCAL = PACKAGE_TZ


def _at(year: int, month: int, day: int, hour: int = 9, minute: int = 0) -> datetime:
    return datetime(year, month, day, hour, minute, tzinfo=LOCAL)


# The moment every recorded sample action carries, so a repeated request answers the same.
SAMPLE_NOW = _at(2026, 12, 2, 9, 0)


def digest(*parts: str) -> str:
    """A hex SHA-256 digest of the parts."""
    return hashlib.sha256("|".join(parts).encode("utf-8")).hexdigest()


# --- Users -------------------------------------------------------------------------------------

SAMPLE_USERS: tuple[DemoUser, ...] = name_users(
    [
        (USER_COMPANY_OWNER, UserRole.MERCHANT_OWNER, MERCHANT_COMPANY),
        (USER_COMPANY_ACCOUNTANT, UserRole.MERCHANT_ACCOUNTANT, MERCHANT_COMPANY),
        (USER_HOUSEHOLD_OWNER, UserRole.MERCHANT_OWNER, MERCHANT_HOUSEHOLD),
        (USER_HOUSEHOLD_SECOND_APPROVER, UserRole.SECOND_APPROVER, MERCHANT_HOUSEHOLD),
        (USER_BANK_STAFF, UserRole.BANK_STAFF, None),
    ]
)
_NAMES = {u.user_id: u.display_name for u in SAMPLE_USERS}


def _approval(user_id: str, decision: ApprovalDecision, day: int) -> ApprovalRecord:
    return ApprovalRecord(
        user_id=user_id,
        display_name=_NAMES[user_id],
        decision=decision,
        decided_at=_at(2026, 12, day, 10),
    )


# --- The content of one merchant ---------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class SampleMerchant:
    """Everything the routes answer for one merchant."""

    ref: MerchantRef
    overview: MerchantOverview
    orders: tuple[OrderDetail, ...]
    findings: tuple[Finding, ...]
    proposals: tuple[Proposal, ...]
    investigations: tuple[Investigation, ...]
    audit_events: tuple[AuditEvent, ...]
    consents: tuple[Consent, ...]
    measures: tuple[MeasureSheet, ...]
    recommendation: Recommendation
    period_revenue: PeriodRevenue
    credits: tuple[UnmatchedCredit, ...] = ()
    booked_without_credit: tuple[BookedWithoutCredit, ...] = ()

    @property
    def has_bank_consent(self) -> bool:
        return any(
            c.purpose == ConsentPurpose.BANK_ADVISORY and c.status == ConsentStatus.GRANTED
            for c in self.consents
        )

    def totals(self) -> OverviewTotals:
        return OverviewTotals.model_validate(self.overview, from_attributes=True)


def _not_asked(merchant_id: str, purpose: ConsentPurpose) -> Consent:
    return Consent(
        merchant_id=merchant_id,
        purpose=purpose,
        status=ConsentStatus.NOT_ASKED,
        user_id=None,
        text_version=None,
        recorded_at=None,
    )


def _granted(merchant_id: str, user_id: str) -> Consent:
    return Consent(
        merchant_id=merchant_id,
        purpose=ConsentPurpose.BANK_ADVISORY,
        status=ConsentStatus.GRANTED,
        user_id=user_id,
        text_version="v1",
        recorded_at=_at(2026, 11, 20, 14),
    )


# --- Building blocks ---------------------------------------------------------------------------


def _ref_date(kind: ReferenceDateKind, day: date, legal: bool, source: str | None) -> ReferenceDate:
    return ReferenceDate(kind=kind, date=day, is_legal=legal, source=source)


def _evidence(prefix: str, order_time: datetime, amount: int) -> list[EvidenceRecord]:
    return [
        EvidenceRecord(
            kind=EvidenceKind.ORDER,
            record_id=f"{prefix}-REC-ORDER",
            occurred_at=order_time,
            amount_vnd=amount,
        ),
        EvidenceRecord(
            kind=EvidenceKind.PAYMENT,
            record_id=f"{prefix}-REC-PAYMENT",
            occurred_at=order_time,
            amount_vnd=amount,
        ),
        EvidenceRecord(
            kind=EvidenceKind.JOURNAL_LINE,
            record_id=f"{prefix}-REC-JOURNAL",
            occurred_at=None,
            amount_vnd=None,
        ),
    ]


@dataclass(frozen=True, slots=True)
class _OrderSpec:
    """What the sample says about one order; the derivation is computed from the calendar."""

    number: int
    order_time: datetime
    channel: str
    provider: str | None
    basis_vnd: int = 1_000_000
    fees: tuple[int, int, int] = (22_000, 30_000, 0)
    cutoff_hour: int = 17
    sla_days: int = 2
    clock_start: datetime | None = None
    labels: tuple[LabelCode, ...] = ()
    blank: BlankReason | None = None
    cause: str | None = None
    difference: DifferenceType | None = None
    exposure_vnd: int | None = None
    is_exception: bool | None = None


def _order(
    merchant: str,
    spec: _OrderSpec,
    findings: list[Finding],
    investigation: InvestigationRef | None,
    proposal: ProposalRef | None,
) -> OrderDetail:
    order_id = f"DEMO-ORDER-{merchant}-{spec.number:02d}"
    common: dict[str, Any] = {
        "order_id": order_id,
        "order_time": spec.order_time,
        "channel": spec.channel,
        "provider": spec.provider,
        "blank_reason": spec.blank,
        "labels": list(spec.labels),
        "root_cause": spec.cause,
        "difference_type": spec.difference,
        "exposure_vnd": spec.exposure_vnd,
        "is_exception": spec.is_exception,
        "findings": findings,
        "evidence": _evidence(order_id, spec.order_time, spec.basis_vnd),
        "related_order_ids": [],
        "latest_investigation": investigation,
        "proposal": proposal,
    }
    if spec.blank is not None:
        return OrderDetail(
            **common,
            contractual_net_vnd=None,
            amount_due_vnd=spec.basis_vnd,
            expected_payout_date=None,
            grace_ends=None,
            inside_window=None,
            contract_id=None,
            capture_payment_id=None,
            clock_started_at=None,
            base_day=None,
            base_day_moved_by_cutoff=None,
            base_day_moved_by_non_business_day=None,
            cutoff_hour=None,
            sla_business_days=None,
            fees=None,
            money_position=MoneyPosition(
                entitlement_vnd=spec.basis_vnd,
                basis=EntitlementBasis.CUSTOMER_PAYABLE,
                money_received_vnd=0,
                exposure_vnd=spec.exposure_vnd or 0,
                labels=[],
            ),
        )
    start = spec.clock_start or spec.order_time
    local = local_time(start)
    by_cutoff = local.hour >= spec.cutoff_hour
    by_day = not CAL.is_business_day(local.date())
    base = CAL.next_business_day(local.date()) if by_cutoff or by_day else local.date()
    expected = expected_payout_date(start, spec.cutoff_hour, spec.sla_days, CAL)
    exposure = spec.exposure_vnd or 0
    processing, commission, deduction = spec.fees
    net = spec.basis_vnd - processing - commission - deduction
    return OrderDetail(
        **common,
        contractual_net_vnd=net,
        amount_due_vnd=net,
        expected_payout_date=expected,
        grace_ends=CAL.add_business_days(expected, GRACE_DAYS),
        inside_window=not is_overdue(expected, GRACE_DAYS, CUTOFF_DATE, CAL),
        contract_id=f"DEMO-CONTRACT-{merchant}-{spec.channel}",
        capture_payment_id=f"DEMO-PAYMENT-{merchant}-{spec.number:02d}",
        clock_started_at=start,
        base_day=base,
        base_day_moved_by_cutoff=by_cutoff,
        base_day_moved_by_non_business_day=by_day,
        cutoff_hour=spec.cutoff_hour,
        sla_business_days=spec.sla_days,
        fees=FeeBreakdown(
            processing_fee_vnd=processing,
            commission_vnd=commission,
            payout_deduction_vnd=deduction,
        ),
        money_position=MoneyPosition(
            entitlement_vnd=net,
            basis=EntitlementBasis.CONTRACTUAL_NET,
            money_received_vnd=0 if spec.difference == DifferenceType.DELAY else net - exposure,
            exposure_vnd=exposure,
            labels=list(spec.labels),
        ),
    )


def _finding(
    merchant: str,
    number: int,
    order_number: int | None,
    cause: str,
    state: FindingState,
    difference: DifferenceType,
    priority: Priority,
    exposure: int,
    proposal_number: int | None = None,
    tie: TieStrength = TieStrength.STRUCTURAL,
    book_gap: int | None = None,
    labels: tuple[LabelCode, ...] = (),
    dates: tuple[ReferenceDate, ...] = (),
) -> Finding:
    return Finding(
        finding_id=f"DEMO-FINDING-{merchant}-{number:02d}",
        order_id=None if order_number is None else f"DEMO-ORDER-{merchant}-{order_number:02d}",
        root_cause=cause,
        is_primary=True,
        state=state,
        difference_type=difference,
        priority=priority,
        exposure_vnd=exposure,
        explained_amount_vnd=exposure if book_gap is None else 0,
        book_gap_vnd=book_gap,
        tie=tie,
        related_order_ids=[],
        labels=list(labels),
        reference_dates=list(dates),
        proposal_id=None
        if proposal_number is None
        else f"DEMO-PROPOSAL-{merchant}-{proposal_number:02d}",
        needs_person=state == FindingState.AWAITING_DETERMINATION,
    )


def _proposal(
    merchant: str,
    number: int,
    state: ProposalState,
    finding_numbers: tuple[int, ...],
    components: tuple[ActionComponent, ...],
    recipient: tuple[RecipientKind, str | None],
    amount: int,
    *,
    books: bool = False,
    given: tuple[ApprovalRecord, ...] = (),
    changed: bool = False,
    day: int = 1,
    dates: tuple[ReferenceDate, ...] = (),
) -> Proposal:
    if books:
        rule, required = ApprovalRule.CHANGES_BOOKS, 2
    elif amount > 1_000_000:
        rule, required = ApprovalRule.AMOUNT_ABOVE_THRESHOLD, 2
    else:
        rule, required = ApprovalRule.SINGLE_APPROVAL, 1
    lines = (
        [
            JournalLine(account="1121", debit_vnd=amount, credit_vnd=0),
            JournalLine(account="1311", debit_vnd=0, credit_vnd=amount),
        ]
        if books
        else []
    )
    return Proposal(
        proposal_id=f"DEMO-PROPOSAL-{merchant}-{number:02d}",
        state=state,
        finding_ids=[f"DEMO-FINDING-{merchant}-{n:02d}" for n in finding_numbers],
        components=list(components),
        recipient_kind=recipient[0],
        recipient_ref=recipient[1],
        owner_team="merchant_finance" if books else "payment_ops",
        action_amount_vnd=amount,
        changes_books=books,
        approvals_required=required,
        approval_rule=rule,
        approvals_given=list(given),
        finding_changed_since_snapshot=changed,
        explanation="The payout is past its expected date and the contract allows a claim.",
        journal_lines=lines,
        draft=BilingualText(
            vi="Kính gửi nhà cung cấp, đề nghị kiểm tra khoản thanh toán chưa về.",
            en="Dear provider, please check the payout that has not arrived.",
        ),
        reference_dates=list(dates),
        source=InvestigationSource.DETERMINISTIC,
        created_at=_at(2026, 12, day, 8),
        lifecycle=_stage(state),
        closure_kind=(
            ClosureKind.CLAIM if ActionComponent.CLAIM in components else ClosureKind.ACTION
        ),
    )


def _stage(state: ProposalState) -> CaseStage | None:
    stage = case_stage(StoredState(state.value))
    return None if stage is None else CaseStage(stage.value)


def _investigation(
    merchant: str, number: int, order_number: int, status: InvestigationStatus
) -> Investigation:
    done = status == InvestigationStatus.COMPLETED
    return Investigation(
        investigation_id=f"DEMO-INVESTIGATION-{merchant}-{number:02d}",
        order_id=f"DEMO-ORDER-{merchant}-{order_number:02d}",
        status=status,
        source=InvestigationSource.DETERMINISTIC,
        started_at=_at(2026, 12, 1, 11),
        completed_at=_at(2026, 12, 1, 11, 2) if done else None,
        steps=[
            InvestigationStep(
                sequence=1, kind=StepKind.TOOL_CALL, tool_name="get_order", summary=None
            ),
            InvestigationStep(
                sequence=2,
                kind=StepKind.TOOL_RESULT,
                tool_name="get_order",
                summary="The order and its payment were found.",
            ),
        ]
        + (
            [
                InvestigationStep(
                    sequence=3,
                    kind=StepKind.HYPOTHESIS,
                    tool_name=None,
                    summary="The payout is past its expected date.",
                )
            ]
            if done
            else []
        ),
        result=(
            InvestigationResult(
                root_cause="SETTLEMENT_LATE",
                confidence=Confidence.HIGH,
                summary="The payout is past its expected date and no hold is recorded.",
            )
            if done
            else None
        ),
        check_report=(
            [
                CheckResult(rule="C1", passed=True, message=None),
                CheckResult(rule="C4", passed=True, message=None),
            ]
            if done
            else []
        ),
        agreement=Agreement.AGREE if done else Agreement.NOT_COMPARED,
        model_served=None,
        prompt_version="none",
        usage=(
            TokenUsage(input_tokens=0, output_tokens=0, cache_read_tokens=0, cache_write_tokens=0)
            if done
            else None
        ),
    )


def _audit_events(
    merchant: str, entries: list[tuple[AuditEventType, SubjectType, str, str, ActorKind, int]]
) -> tuple[AuditEvent, ...]:
    events: list[AuditEvent] = []
    previous: str | None = None
    for sequence, (event_type, subject_type, subject_id, actor, kind, day) in enumerate(entries, 1):
        current = digest(previous or "", str(sequence), event_type.value, subject_id)
        events.append(
            AuditEvent(
                sequence=sequence,
                occurred_at=_at(2026, 12, day, 9, sequence),
                actor_kind=kind,
                actor_id=actor,
                actor_display_name=_NAMES.get(actor, "Rule engine"),
                actor_role=next((u.role for u in SAMPLE_USERS if u.user_id == actor), None),
                merchant_id=f"DEMO-SHOP-{merchant}",
                event_type=event_type,
                subject_type=subject_type,
                subject_id=subject_id,
                payload={"rulesVersion": "1", "amountVnd": 100_000 * sequence},
                previous_hash=previous,
                hash=current,
            )
        )
        previous = current
    return tuple(events)


def _exposure(total: int, contractual: int, projected: int = 0) -> ExposureBreakdown:
    return ExposureBreakdown(
        total_vnd=total,
        contractual_vnd=contractual,
        projected_vnd=projected,
        assumed_card_rail_vnd=total - contractual - projected,
        conflicting_evidence_vnd=0,
        reporting_convention_vnd=0,
    )


def _pile(order_count: int, amount: ExposureBreakdown) -> Pile:
    return Pile(order_count=order_count, amount_vnd=amount.total_vnd, parts=amount)


def _overview(merchant: str, priorities: list[PriorityItem], scale: int) -> MerchantOverview:
    return MerchantOverview(
        merchant_id=f"DEMO-SHOP-{merchant}",
        cutoff_date=CUTOFF_DATE,
        earned_vnd=48_000_000 * scale,
        earned_parts=_exposure(48_000_000 * scale, 47_100_000 * scale, 700_000 * scale),
        received_vnd=44_500_000 * scale,
        piles=Piles(
            matched=_pile(120 * scale, _exposure(40_000_000 * scale, 40_000_000 * scale)),
            on_the_way=_pile(
                8 * scale, _exposure(3_100_000 * scale, 2_700_000 * scale, 400_000 * scale)
            ),
            needs_action=_pile(
                6 * scale, _exposure(4_900_000 * scale, 4_500_000 * scale, 400_000 * scale)
            ),
            not_assessed=_pile(0, _exposure(0, 0)),
        ),
        owed=_exposure(3_400_000 * scale, 3_000_000 * scale, 400_000 * scale),
        held=_exposure(1_250_000 * scale, 1_250_000 * scale),
        ties_out=ties_out(
            due=48_000_000 * scale,
            received=44_500_000 * scale,
            owed=3_400_000 * scale,
            on_the_way=3_100_000 * scale,
            held=1_250_000 * scale,
        ),
        priorities=priorities,
    )


def _deductions(scale: int, taken: bool) -> DeductionBreakdown:
    extra = 0 if taken else 12_000
    fee, commission = 410_000 * scale + extra, 620_000 * scale
    withholding, shipping = 95_000 * scale, 130_000 * scale
    penalties = 0 if not taken else 20_000
    return DeductionBreakdown(
        payment_fee_vnd=fee,
        commission_vnd=commission,
        withholding_vnd=withholding,
        shipping_merchant_vnd=shipping,
        penalties_vnd=penalties,
        total_vnd=fee + commission + withholding + shipping + penalties,
        assumed_card_rail_vnd=0,
    )


SAMPLE_MIN_SAMPLE = DEFAULT_PARAMS.measure_min_sample_orders.value


def _rate(numerator: int, denominator: int, sample_orders: int) -> Rate:
    """A rate over its own sample; its bps are the counts' ratio, half up."""
    return Rate(
        numerator=numerator,
        denominator=denominator,
        sample_orders=sample_orders,
        bps=ratio_bps(numerator, denominator),
        low_volume=sample_orders < SAMPLE_MIN_SAMPLE,
    )


def _measure_row(
    key: str, scale: int, *, few_orders: bool = False, period_costs: bool = False
) -> MeasureRow:
    """One row of a sample sheet; the sheet's total is the sum of its rows. `few_orders`
    gives a row of fewer than five settled orders, which is a low-volume row."""
    due, paid, settled = (6, 5, 4) if few_orders else (60 * scale, 55 * scale, 50 * scale)
    gross = 21_000_000 * scale
    taken, by_contract = _deductions(scale, True), _deductions(scale, False)
    money_matched = _rate(55 * scale if not few_orders else 5, due, due)
    fully_matched = _rate(50 * scale if not few_orders else 4, due, due)
    effective = _rate(taken.payment_fee_vnd + taken.commission_vnd, gross, settled)
    contract = _rate(by_contract.payment_fee_vnd + by_contract.commission_vnd, gross, settled)
    total_rate = _rate(taken.total_vnd, gross, settled)
    on_time = _rate(52 * scale if not few_orders else 4, paid, paid)
    return MeasureRow(
        key=key,
        orders=due + 2 * scale,
        in_transit_orders=2 * scale,
        not_assessed_orders=0,
        due_orders=due,
        money_matched_bps=money_matched.bps,
        fully_matched_bps=fully_matched.bps,
        money_matched=money_matched,
        fully_matched=fully_matched,
        deductions_as_taken=taken,
        deductions_by_contract=by_contract,
        second_capture_fees_vnd=0,
        other_deductions_vnd=0,
        period_costs_vnd=25_000 * scale if period_costs else None,
        settled_orders=settled,
        gross_receivable_vnd=gross,
        effective_fee_bps=effective.bps,
        contract_fee_bps=contract.bps,
        total_deduction_rate_bps=total_rate.bps,
        effective_fee=effective,
        contract_fee=contract,
        contract_fee_labels=[],
        total_deduction_rate=total_rate,
        settlement=SettlementSpeed(
            median_days="2.5",
            paid_count=paid,
            max_days=6,
            on_time_rate_bps=on_time.bps,
            on_time=on_time,
            unpaid_past_grace=0,
        ),
        unresolved=[
            DifferenceCount(difference_type=DifferenceType.LOSS, count=3 * scale),
            DifferenceCount(difference_type=DifferenceType.BOOKKEEPING, count=2 * scale),
        ],
        open_owed=_exposure(1_700_000 * scale, 1_500_000 * scale, 200_000 * scale),
        open_held=_exposure(600_000 * scale, 600_000 * scale),
        ageing=[
            AgeingBucket(
                from_days=0, to_days=30, owed_vnd=1_400_000 * scale, held_vnd=600_000 * scale
            ),
            AgeingBucket(from_days=31, to_days=60, owed_vnd=300_000 * scale, held_vnd=0),
            AgeingBucket(from_days=61, to_days=90, owed_vnd=0, held_vnd=0),
            AgeingBucket(from_days=91, to_days=None, owed_vnd=0, held_vnd=0),
        ],
        oldest_owed_days=45,
        oldest_held_days=20,
        low_volume=settled < SAMPLE_MIN_SAMPLE,
    )


def _sum_rate(rates: list[Rate], sample_orders: int) -> Rate:
    return _rate(sum(r.numerator for r in rates), sum(r.denominator for r in rates), sample_orders)


def _sum_deductions(parts: list[DeductionBreakdown]) -> DeductionBreakdown:
    fields = DeductionBreakdown.model_fields
    return DeductionBreakdown(**{name: sum(getattr(p, name) for p in parts) for name in fields})


def _sum_exposure(parts: list[ExposureBreakdown]) -> ExposureBreakdown:
    fields = ExposureBreakdown.model_fields
    return ExposureBreakdown(**{name: sum(getattr(p, name) for p in parts) for name in fields})


def _total_row(rows: list[MeasureRow]) -> MeasureRow:
    """The sheet's total: every count and amount of its rows added up, its rates taken over the
    summed counts, so a total always agrees with the rows above it."""
    settled = sum(r.settled_orders for r in rows)
    due = sum(r.due_orders for r in rows)
    money_matched = _sum_rate([r.money_matched for r in rows], due)
    fully_matched = _sum_rate([r.fully_matched for r in rows], due)
    effective = _sum_rate([r.effective_fee for r in rows], settled)
    contract = _sum_rate([r.contract_fee for r in rows], settled)
    total_rate = _sum_rate([r.total_deduction_rate for r in rows], settled)
    paid = sum(r.settlement.paid_count for r in rows)
    unpaid = sum(r.settlement.unpaid_past_grace for r in rows)
    on_time = _sum_rate([r.settlement.on_time for r in rows], paid + unpaid)
    costs = [r.period_costs_vnd for r in rows if r.period_costs_vnd is not None]
    first = rows[0]
    return first.model_copy(
        update={
            "key": "ALL",
            "orders": sum(r.orders for r in rows),
            "in_transit_orders": sum(r.in_transit_orders for r in rows),
            "not_assessed_orders": sum(r.not_assessed_orders for r in rows),
            "due_orders": due,
            "money_matched_bps": money_matched.bps,
            "fully_matched_bps": fully_matched.bps,
            "money_matched": money_matched,
            "fully_matched": fully_matched,
            "deductions_as_taken": _sum_deductions([r.deductions_as_taken for r in rows]),
            "deductions_by_contract": _sum_deductions([r.deductions_by_contract for r in rows]),
            "second_capture_fees_vnd": sum(r.second_capture_fees_vnd for r in rows),
            "other_deductions_vnd": sum(r.other_deductions_vnd for r in rows),
            "period_costs_vnd": sum(costs) if costs else None,
            "settled_orders": settled,
            "gross_receivable_vnd": sum(r.gross_receivable_vnd for r in rows),
            "effective_fee_bps": effective.bps,
            "contract_fee_bps": contract.bps,
            "total_deduction_rate_bps": total_rate.bps,
            "effective_fee": effective,
            "contract_fee": contract,
            "total_deduction_rate": total_rate,
            "settlement": first.settlement.model_copy(
                update={
                    "paid_count": paid,
                    "max_days": max(r.settlement.max_days or 0 for r in rows),
                    "on_time_rate_bps": on_time.bps,
                    "on_time": on_time,
                    "unpaid_past_grace": unpaid,
                }
            ),
            "unresolved": [
                DifferenceCount(
                    difference_type=entry.difference_type,
                    count=sum(
                        e.count
                        for r in rows
                        for e in r.unresolved
                        if e.difference_type == entry.difference_type
                    ),
                )
                for entry in first.unresolved
            ],
            "open_owed": _sum_exposure([r.open_owed for r in rows]),
            "open_held": _sum_exposure([r.open_held for r in rows]),
            "ageing": [
                AgeingBucket(
                    from_days=bucket.from_days,
                    to_days=bucket.to_days,
                    owed_vnd=sum(r.ageing[i].owed_vnd for r in rows),
                    held_vnd=sum(r.ageing[i].held_vnd for r in rows),
                )
                for i, bucket in enumerate(first.ageing)
            ],
            "oldest_owed_days": max(r.oldest_owed_days or 0 for r in rows),
            "oldest_held_days": max(r.oldest_held_days or 0 for r in rows),
            "low_volume": settled < SAMPLE_MIN_SAMPLE,
        }
    )


def _measures(
    merchant: str, channels: tuple[str, str], providers: tuple[str, str]
) -> tuple[MeasureSheet, ...]:
    credits = CreditSummary(
        sales_credits_vnd=44_000_000,
        refund_batches_vnd=900_000,
        chargebacks_vnd=250_000,
        bank_interest_vnd=12_000,
        owner_topups_vnd=2_000_000,
        other_credits_vnd=300_000,
    )
    sheets: list[MeasureSheet] = []
    for group, keys in (
        (MeasureGroupBy.CHANNEL, channels),
        (MeasureGroupBy.PROVIDER, providers),
    ):
        costs = group == MeasureGroupBy.PROVIDER
        rows = [
            _measure_row(keys[0], 1, period_costs=costs),
            _measure_row(keys[1], 2, few_orders=True, period_costs=costs),
        ]
        sheets.append(
            MeasureSheet(
                merchant_id=f"DEMO-SHOP-{merchant}",
                group_by=group,
                rows=rows,
                total=_total_row(rows),
                credits=credits,
            )
        )
    # Period costs belong to the provider rows only, yet the merchant's total carries them on
    # both sheets: the channel sheet's total takes the provider sheet's.
    channel_sheet, provider_sheet = sheets
    channel_total = channel_sheet.total.model_copy(
        update={"period_costs_vnd": provider_sheet.total.period_costs_vnd}
    )
    sheets[0] = channel_sheet.model_copy(update={"total": channel_total})
    return tuple(sheets)


# The sample's period revenue: two channels whose lines add up to their gross revenue. Money
# received, on the way, owed and held add up to the overview's figures (44.5, 3.1, 3.4 and 1.25
# million VND); the rest is invented. Each line is the signed amount it adds.
_DIRECT_LINES = {
    RevenueBridgeLine.SALES_RECEIVED: 26_700_000,
    RevenueBridgeLine.PAYMENT_FEE: 380_000,
    RevenueBridgeLine.BUYER_SHIPPING: -640_000,
    RevenueBridgeLine.RETURNS_AND_CANCELLATIONS: -450_000,
    RevenueBridgeLine.ON_THE_WAY: 1_900_000,
    RevenueBridgeLine.OPEN_OWED: 2_100_000,
    RevenueBridgeLine.OPEN_HELD: -800_000,
}
_PLATFORM_LINES = {
    RevenueBridgeLine.SALES_RECEIVED: 17_800_000,
    RevenueBridgeLine.PAYMENT_FEE: 260_000,
    RevenueBridgeLine.COMMISSION: 1_240_000,
    RevenueBridgeLine.CONTRACT_DEDUCTION: 310_000,
    RevenueBridgeLine.SELLER_SHIPPING: 420_000,
    RevenueBridgeLine.LATE_DELIVERY_PENALTY: 20_000,
    RevenueBridgeLine.PLATFORM_SUBSIDY: -530_000,
    RevenueBridgeLine.RETURNS_AND_CANCELLATIONS: -310_000,
    RevenueBridgeLine.ON_THE_WAY: 1_200_000,
    RevenueBridgeLine.OPEN_OWED: 1_300_000,
    RevenueBridgeLine.OPEN_HELD: -450_000,
}
_DIRECT_LABELS = {
    RevenueBridgeLine.PAYMENT_FEE: [LabelCode.ASSUMED_CARD_RAIL],
    RevenueBridgeLine.ON_THE_WAY: [LabelCode.PROJECTION],
    RevenueBridgeLine.OPEN_OWED: [LabelCode.ASSUMED_CARD_RAIL],
}


def _bridge(
    key: str,
    orders: int,
    standing: int,
    amounts: dict[RevenueBridgeLine, int],
    labels: dict[RevenueBridgeLine, list[LabelCode]],
) -> RevenueBridge:
    lines = [
        BridgeAmount(line=line, amount_vnd=amounts.get(line, 0), labels=labels.get(line, []))
        for line in RevenueBridgeLine
    ]
    return RevenueBridge(
        key=key,
        orders=orders,
        standing_orders=standing,
        lines=lines,
        gross_revenue_vnd=sum(line.amount_vnd for line in lines),
    )


def _period_revenue(merchant: str, channels: tuple[str, str]) -> PeriodRevenue:
    first = _bridge(channels[0], 80, 77, _DIRECT_LINES, _DIRECT_LABELS)
    second = _bridge(channels[1], 54, 52, _PLATFORM_LINES, {})
    total_amounts = {
        line: _DIRECT_LINES.get(line, 0) + _PLATFORM_LINES.get(line, 0)
        for line in RevenueBridgeLine
    }
    total = _bridge("ALL", 134, 129, total_amounts, _DIRECT_LABELS)
    items = [
        NonSalesCredit(
            statement_line_id=f"DEMO-BANK-{merchant}-01",
            kind=NonSalesCreditKind.OWNER_TOPUP,
            amount_vnd=1_500_000,
            booking_date=date(2026, 9, 14),
            needs_verification=False,
            candidate_order_ids=[],
        ),
        NonSalesCredit(
            statement_line_id=f"DEMO-BANK-{merchant}-02",
            kind=NonSalesCreditKind.BANK_INTEREST,
            amount_vnd=12_000,
            booking_date=date(2026, 9, 30),
            needs_verification=False,
            candidate_order_ids=[],
        ),
        NonSalesCredit(
            statement_line_id=f"DEMO-BANK-{merchant}-03",
            kind=NonSalesCreditKind.UNKNOWN_ORIGIN,
            amount_vnd=300_000,
            booking_date=date(2026, 10, 21),
            needs_verification=True,
            candidate_order_ids=[],
        ),
        NonSalesCredit(
            statement_line_id=f"DEMO-BANK-{merchant}-04",
            kind=NonSalesCreditKind.OWNER_TOPUP,
            amount_vnd=500_000,
            booking_date=date(2026, 11, 3),
            needs_verification=False,
            candidate_order_ids=[],
        ),
    ]
    non_sales = sum(item.amount_vnd for item in items)
    return PeriodRevenue(
        merchant_id=f"DEMO-SHOP-{merchant}",
        period_from=date(2026, 9, 1),
        period_to=CUTOFF_DATE,
        channels=[first, second],
        total=total,
        orders=[],
        bank_credits=BankCreditBridge(
            total_credits_vnd=44_000_000 + non_sales,
            sales_credits_vnd=44_000_000,
            sales_credit_lines=58,
            non_sales_credits_vnd=non_sales,
            items=items,
            # 44.0M + 1.2M - 0.35M - 0.48M + 0.13M = 44.5M, the sample's money received.
            reconciling=[
                CreditReconcilingAmount(line=line, amount_vnd=amount)
                for line, amount in (
                    (CreditReconcilingLine.CASH_AT_COUNTER, 1_200_000),
                    (CreditReconcilingLine.REFUND_BATCHES, -350_000),
                    (CreditReconcilingLine.CHARGEBACKS, -480_000),
                    (CreditReconcilingLine.COSTS_NETTED_IN_PAYOUTS, 130_000),
                    (CreditReconcilingLine.PAYOUT_DIFFERENCES, 0),
                    (CreditReconcilingLine.NOT_RECONCILED_BY_LINE, 0),
                )
            ],
            sales_received_vnd=44_500_000,
        ),
    )


def _figure(label: str, vnd: int | None, bps: int | None, status: FigureStatus) -> Figure:
    return Figure(
        label=label,
        value_vnd=vnd,
        value_bps=bps,
        status=status,
        source="Merchant contract" if status == FigureStatus.CONTRACT else None,
    )


def _recommendation(merchant: str, verdicts: list[ChannelVerdict]) -> Recommendation:
    return Recommendation(
        merchant_id=f"DEMO-SHOP-{merchant}",
        source=RecommendationSource.DETERMINISTIC,
        input_hash=digest("recommendation", merchant),
        generated_at=_at(2026, 12, 1, 12),
        verdicts=verdicts,
    )


def _verdict(
    channel: str, provider: str | None, verdict: Verdict, rule: str, with_vpbank: bool
) -> ChannelVerdict:
    return ChannelVerdict(
        channel=channel,
        provider=provider,
        verdict=verdict,
        rule=rule,
        summary="Counted from the merchant's own contracts and the settled orders of the period.",
        evidence=[
            _figure("Contract cost", None, 190, FigureStatus.CONTRACT),
            _figure("Fee difference on the alternative", 150_000, None, FigureStatus.CONTRACT),
        ],
        vpbank=(
            VpbankBlock(
                service="Payment gateway for online sales",
                fit=VpbankFit.DIRECT,
                comparison=[
                    _figure("Published domestic debit rate", None, 70, FigureStatus.PUBLISHED)
                ],
                better_if="Settlement is no later than the current contract.",
            )
            if with_vpbank
            else None
        ),
    )


# --- Merchant A: a company -----------------------------------------------------------------------


def _credit(
    merchant: str,
    number: int,
    booked: date,
    amount_vnd: int,
    candidates: list[tuple[int, str, datetime, int]],
) -> UnmatchedCredit:
    """A customer credit tied to no order, with the orders suggested for it: (order number, channel,
    order time, amount the order owes), best first."""
    return UnmatchedCredit(
        statement_line_id=f"DEMO-BANK-{merchant}-{number:02d}",
        booking_date=booked,
        amount_vnd=amount_vnd,
        status=CreditStatus.OPEN,
        confirmed_order_id=None,
        suggestions=[
            CreditSuggestion(
                order_id=f"DEMO-ORDER-{merchant}-{order:02d}",
                rank=rank,
                order_time=placed,
                channel=channel,
                due_vnd=due,
                amount_difference_vnd=amount_vnd - due,
                days_before_credit=(booked - placed.date()).days,
            )
            for rank, (order, channel, placed, due) in enumerate(candidates, 1)
        ],
        candidate_count=len(candidates),
        rejected_order_ids=[],
        decision=None,
    )


def _company() -> SampleMerchant:
    m = "A"
    wait = (
        _ref_date(
            ReferenceDateKind.LEGAL_COMPLAINT_UNTIL,
            date(2027, 1, 15),
            True,
            "Payment complaint rules",
        ),
        _ref_date(ReferenceDateKind.OUR_TARGET, date(2026, 12, 9), False, None),
    )
    findings = [
        _finding(
            m,
            1,
            1,
            "SETTLEMENT_LATE",
            FindingState.PROPOSED,
            DifferenceType.LOSS,
            Priority.HIGH,
            868_000,
            1,
            dates=wait,
        ),
        _finding(
            m,
            2,
            4,
            "FALSE_PAYMENT_SUCCESS",
            FindingState.AWAITING_DETERMINATION,
            DifferenceType.LOSS,
            Priority.HIGH,
            450_000,
            9,
            tie=TieStrength.CONFLICTING,
        ),
        _finding(
            m, 3, 2, "IN_TRANSIT", FindingState.WATCHING, DifferenceType.DELAY, Priority.LOW, 0
        ),
        _finding(
            m,
            4,
            5,
            "FEE_NOT_ACCRUED",
            FindingState.PROPOSED,
            DifferenceType.BOOKKEEPING,
            Priority.MEDIUM,
            0,
            3,
            book_gap=24_000,
            labels=(LabelCode.ASSUMED_CARD_RAIL,),
        ),
        _finding(m, 5, 3, "IN_TRANSIT", FindingState.OPEN, DifferenceType.DELAY, Priority.LOW, 0),
        _finding(
            m,
            6,
            9,
            "DUPLICATE_CAPTURE",
            FindingState.PROPOSED,
            DifferenceType.EXCESS,
            Priority.HIGH,
            -1_222_000,
            2,
        ),
        _finding(
            m,
            7,
            10,
            "PROVIDER_HOLD",
            FindingState.CLOSED,
            DifferenceType.LOSS,
            Priority.MEDIUM,
            300_000,
            4,
        ),
        _finding(
            m,
            8,
            None,
            "FEE_OVERCHARGE",
            FindingState.CLOSED,
            DifferenceType.LOSS,
            Priority.MEDIUM,
            90_000,
            5,
        ),
        _finding(
            m,
            9,
            None,
            "COD_NOT_REMITTED",
            FindingState.CLOSED,
            DifferenceType.LOSS,
            Priority.MEDIUM,
            410_000,
            6,
        ),
        _finding(
            m,
            10,
            None,
            "REFUND_NOT_SYNCED",
            FindingState.CLOSED,
            DifferenceType.BOOKKEEPING,
            Priority.LOW,
            0,
            7,
            book_gap=60_000,
        ),
        _finding(
            m,
            11,
            None,
            "PROVIDER_HOLD",
            FindingState.CLOSED,
            DifferenceType.LOSS,
            Priority.LOW,
            120_000,
            8,
        ),
        _finding(
            m,
            12,
            None,
            "SETTLEMENT_LATE",
            FindingState.PROPOSED,
            DifferenceType.LOSS,
            Priority.MEDIUM,
            640_000,
            10,
        ),
    ]
    owner, accountant = USER_COMPANY_OWNER, USER_COMPANY_ACCOUNTANT
    approve, reject = ApprovalDecision.APPROVE, ApprovalDecision.REJECT
    claim = (ActionComponent.CLAIM,)
    provider = (RecipientKind.PROVIDER, "PAYGATE")
    proposals = [
        _proposal(m, 1, ProposalState.PROPOSED, (1,), claim, provider, 868_000, day=1, dates=wait),
        _proposal(
            m,
            2,
            ProposalState.PROPOSED,
            (6,),
            (ActionComponent.REFUND_CUSTOMER,),
            (RecipientKind.CUSTOMER, None),
            1_250_000,
            day=2,
        ),
        _proposal(
            m,
            3,
            ProposalState.AWAITING_SECOND,
            (4,),
            (ActionComponent.BOOK_CORRECTION,),
            (RecipientKind.INTERNAL, None),
            24_000,
            books=True,
            given=(_approval(accountant, approve, 2),),
            day=3,
        ),
        _proposal(
            m,
            4,
            ProposalState.APPROVED,
            (7,),
            (ActionComponent.PROVIDE_DOCUMENTS,),
            provider,
            300_000,
            given=(_approval(owner, approve, 3),),
            day=4,
        ),
        _proposal(
            m,
            5,
            ProposalState.REJECTED,
            (8,),
            claim,
            provider,
            90_000,
            given=(_approval(owner, reject, 4),),
            day=5,
        ),
        _proposal(
            m,
            6,
            ProposalState.EXPORTED,
            (9,),
            claim,
            (RecipientKind.CARRIER, "CARRIER-ONE"),
            410_000,
            given=(_approval(accountant, approve, 5),),
            day=6,
        ),
        _proposal(
            m,
            7,
            ProposalState.SUPERSEDED,
            (10,),
            (ActionComponent.BOOK_CORRECTION,),
            (RecipientKind.INTERNAL, None),
            60_000,
            books=True,
            day=7,
        ),
        _proposal(
            m,
            8,
            ProposalState.DEFERRED,
            (11,),
            (ActionComponent.PROVIDE_DOCUMENTS,),
            provider,
            120_000,
            day=8,
        ),
        _proposal(
            m,
            9,
            ProposalState.NEEDS_DETERMINATION,
            (2,),
            (ActionComponent.INTERNAL_REVIEW,),
            (RecipientKind.INTERNAL, None),
            450_000,
            day=9,
        ),
        _proposal(
            m, 10, ProposalState.PROPOSED, (12,), claim, provider, 640_000, changed=True, day=10
        ),
    ]
    refs = {
        1: InvestigationRef(
            investigation_id="DEMO-INVESTIGATION-A-01",
            order_id="DEMO-ORDER-A-07",
            status=InvestigationStatus.RUNNING,
            source=InvestigationSource.DETERMINISTIC,
            reused=False,
        ),
        2: InvestigationRef(
            investigation_id="DEMO-INVESTIGATION-A-02",
            order_id="DEMO-ORDER-A-08",
            status=InvestigationStatus.COMPLETED,
            source=InvestigationSource.DETERMINISTIC,
            reused=False,
        ),
    }
    specs = [
        # Monday morning, before the cut-off, long past its window.
        _OrderSpec(
            1,
            _at(2026, 9, 7, 10),
            "WEB",
            "PAYGATE",
            900_000,
            (22_000, 10_000, 0),
            15,
            3,
            cause="SETTLEMENT_LATE",
            difference=DifferenceType.LOSS,
            exposure_vnd=868_000,
            is_exception=True,
        ),
        # Monday evening after the cut-off hour: moved by the cut-off, inside the window.
        _OrderSpec(
            2,
            _at(2026, 11, 30, 18),
            "WEB",
            "PAYGATE",
            1_000_000,
            (22_000, 30_000, 0),
            17,
            2,
            cause="IN_TRANSIT",
            difference=DifferenceType.DELAY,
            exposure_vnd=0,
            is_exception=False,
        ),
        # Saturday: moved by a non-business day, inside the window.
        _OrderSpec(
            3,
            _at(2026, 11, 28, 10),
            "MARKETPLACE",
            "WALLET",
            800_000,
            (16_000, 64_000, 8_000),
            17,
            2,
            cause="IN_TRANSIT",
            difference=DifferenceType.DELAY,
            exposure_vnd=0,
            is_exception=False,
        ),
        # No capture: blank with a reason.
        _OrderSpec(
            4,
            _at(2026, 11, 10, 9),
            "WEB",
            None,
            450_000,
            blank=BlankReason.NO_CAPTURE,
            cause="FALSE_PAYMENT_SUCCESS",
            difference=DifferenceType.LOSS,
            exposure_vnd=450_000,
            is_exception=True,
        ),
        # The card rail had to be assumed.
        _OrderSpec(
            5,
            _at(2026, 10, 12, 10),
            "WEB",
            "PAYGATE",
            1_200_000,
            (36_000, 0, 0),
            17,
            3,
            labels=(LabelCode.ASSUMED_CARD_RAIL,),
            cause="FEE_NOT_ACCRUED",
            difference=DifferenceType.BOOKKEEPING,
            exposure_vnd=0,
            is_exception=True,
        ),
        # Sunday evening: moved both by the day and by the cut-off.
        _OrderSpec(
            6,
            _at(2026, 11, 29, 19),
            "MARKETPLACE",
            "WALLET",
            700_000,
            (14_000, 56_000, 0),
            17,
            2,
            cause="IN_TRANSIT",
            difference=DifferenceType.DELAY,
            exposure_vnd=0,
            is_exception=False,
        ),
        # One order with a running investigation and one with a completed investigation.
        _OrderSpec(
            7,
            _at(2026, 10, 5, 10),
            "WEB",
            "PAYGATE",
            1_100_000,
            (25_000, 0, 0),
            17,
            2,
            cause="SETTLEMENT_LATE",
            difference=DifferenceType.LOSS,
            exposure_vnd=1_075_000,
            is_exception=True,
        ),
        _OrderSpec(
            8,
            _at(2026, 10, 6, 11),
            "WEB",
            "PAYGATE",
            950_000,
            (21_000, 0, 0),
            17,
            2,
            cause="NONE",
            difference=DifferenceType.NONE,
            exposure_vnd=0,
            is_exception=False,
        ),
        _OrderSpec(
            9,
            _at(2026, 10, 7, 11),
            "WEB",
            "PAYGATE",
            1_250_000,
            (28_000, 0, 0),
            17,
            2,
            cause="DUPLICATE_CAPTURE",
            difference=DifferenceType.EXCESS,
            exposure_vnd=-1_222_000,
            is_exception=True,
        ),
        _OrderSpec(
            10,
            _at(2026, 10, 8, 11),
            "WEB",
            "PAYGATE",
            300_000,
            (7_000, 0, 0),
            17,
            2,
            cause="PROVIDER_HOLD",
            difference=DifferenceType.LOSS,
            exposure_vnd=293_000,
            is_exception=True,
        ),
    ]
    orders = tuple(
        _order(
            m,
            spec,
            [f for f in findings if f.order_id == f"DEMO-ORDER-{m}-{spec.number:02d}"],
            refs.get(spec.number - 6),
            next(
                (
                    ProposalRef(proposal_id=p.proposal_id, state=p.state)
                    for p in proposals
                    for f in findings
                    if f.finding_id in p.finding_ids
                    and f.order_id == f"DEMO-ORDER-{m}-{spec.number:02d}"
                ),
                None,
            ),
        )
        for spec in specs
    )
    investigations = (
        _investigation(m, 1, 7, InvestigationStatus.RUNNING),
        _investigation(m, 2, 8, InvestigationStatus.COMPLETED),
    )
    audit = _audit_events(
        m,
        [
            (
                AuditEventType.CONSENT_GRANTED,
                SubjectType.CONSENT,
                "BANK_ADVISORY",
                owner,
                ActorKind.USER,
                1,
            ),
            (
                AuditEventType.INVESTIGATION_COMPLETED,
                SubjectType.INVESTIGATION,
                "DEMO-INVESTIGATION-A-02",
                "DEMO-ENGINE",
                ActorKind.SYSTEM,
                1,
            ),
            (
                AuditEventType.PROPOSAL_CREATED,
                SubjectType.PROPOSAL,
                "DEMO-PROPOSAL-A-01",
                "DEMO-ENGINE",
                ActorKind.SYSTEM,
                1,
            ),
            (
                AuditEventType.APPROVAL_GRANTED,
                SubjectType.PROPOSAL,
                "DEMO-PROPOSAL-A-03",
                accountant,
                ActorKind.USER,
                2,
            ),
            (
                AuditEventType.APPROVAL_REJECTED,
                SubjectType.PROPOSAL,
                "DEMO-PROPOSAL-A-05",
                owner,
                ActorKind.USER,
                4,
            ),
            (
                AuditEventType.PROPOSAL_EXPORTED,
                SubjectType.PROPOSAL,
                "DEMO-PROPOSAL-A-06",
                accountant,
                ActorKind.USER,
                5,
            ),
        ],
    )
    priorities = [
        PriorityItem(
            finding_id=f.finding_id,
            order_id=f.order_id,
            root_cause=f.root_cause,
            priority=f.priority,
            exposure_vnd=f.exposure_vnd,
            labels=f.labels,
        )
        for f in findings
        if f.state in (FindingState.PROPOSED, FindingState.AWAITING_DETERMINATION)
    ][:3]
    credits = (
        _credit("A", 1, date(2026, 10, 8), 950_000, [(8, "WEB", _at(2026, 10, 6, 11), 950_000)]),
        _credit(
            "A",
            2,
            date(2026, 10, 9),
            1_250_000,
            [
                (9, "WEB", _at(2026, 10, 7, 11), 1_250_000),
                (7, "WEB", _at(2026, 10, 5, 10), 1_250_500),
            ],
        ),
        _credit("A", 3, date(2026, 11, 20), 570_000, []),
    )
    booked_without_credit = (
        BookedWithoutCredit(
            order_id="DEMO-ORDER-A-04",
            channel="WEB",
            booked_vnd=450_000,
            last_posted_on=date(2026, 11, 10),
            root_cause="FALSE_PAYMENT_SUCCESS",
        ),
    )
    orders = tuple(
        o.model_copy(update={"booked_without_credit": booked_without_credit[0]})
        if o.order_id == booked_without_credit[0].order_id
        else o
        for o in orders
    )
    return SampleMerchant(
        ref=MerchantRef(
            merchant_id=MERCHANT_COMPANY,
            trade_name="Demo Shop A",
            business_type=BusinessType.COMPANY,
            channels=["WEB", "MARKETPLACE"],
            shared_with_bank=True,
        ),
        overview=_overview(m, priorities, 1),
        orders=orders,
        credits=credits,
        booked_without_credit=booked_without_credit,
        findings=tuple(findings),
        proposals=tuple(proposals),
        investigations=investigations,
        audit_events=audit,
        consents=(
            _granted(MERCHANT_COMPANY, owner),
            _not_asked(MERCHANT_COMPANY, ConsentPurpose.FINANCING_PRECHECK),
        ),
        measures=_measures(m, ("WEB", "MARKETPLACE"), ("PAYGATE", "WALLET")),
        period_revenue=_period_revenue(m, ("WEB", "MARKETPLACE")),
        recommendation=_recommendation(
            m,
            [
                _verdict("WEB", "PAYGATE", Verdict.KEEP, "cost within threshold", True),
                _verdict(
                    "MARKETPLACE",
                    "WALLET",
                    Verdict.CHANGE_PROVIDER,
                    "cheaper comparable rail",
                    False,
                ),
            ],
        ),
    )


# --- Merchant B: a household business ------------------------------------------------------------


def _household() -> SampleMerchant:
    m = "B"
    owner = USER_HOUSEHOLD_OWNER
    findings = [
        _finding(
            m,
            1,
            1,
            "SETTLEMENT_LATE",
            FindingState.PROPOSED,
            DifferenceType.LOSS,
            Priority.HIGH,
            395_000,
            1,
        ),
        _finding(
            m,
            2,
            2,
            "FEE_OVERCHARGE",
            FindingState.PROPOSED,
            DifferenceType.LOSS,
            Priority.MEDIUM,
            41_000,
            2,
        ),
        _finding(
            m, 3, None, "IN_TRANSIT", FindingState.WATCHING, DifferenceType.DELAY, Priority.LOW, 0
        ),
    ]
    provider = (RecipientKind.PROVIDER, "ACQUIRER-ONE")
    claim = (ActionComponent.CLAIM,)
    proposals = [
        _proposal(m, 1, ProposalState.PROPOSED, (1,), claim, provider, 395_000, day=1),
        _proposal(
            m,
            2,
            ProposalState.AWAITING_SECOND,
            (2,),
            claim,
            provider,
            41_000,
            books=True,
            given=(_approval(owner, ApprovalDecision.APPROVE, 2),),
            day=2,
        ),
    ]
    ref = InvestigationRef(
        investigation_id="DEMO-INVESTIGATION-B-01",
        order_id="DEMO-ORDER-B-02",
        status=InvestigationStatus.COMPLETED,
        source=InvestigationSource.DETERMINISTIC,
        reused=False,
    )
    specs = [
        _OrderSpec(
            1,
            _at(2026, 10, 14, 10),
            "POS",
            "ACQUIRER-ONE",
            400_000,
            (5_000, 0, 0),
            17,
            2,
            cause="SETTLEMENT_LATE",
            difference=DifferenceType.LOSS,
            exposure_vnd=395_000,
            is_exception=True,
        ),
        _OrderSpec(
            2,
            _at(2026, 10, 15, 12),
            "POS",
            "ACQUIRER-ONE",
            600_000,
            (20_000, 0, 0),
            17,
            2,
            cause="FEE_OVERCHARGE",
            difference=DifferenceType.LOSS,
            exposure_vnd=41_000,
            is_exception=True,
        ),
    ]
    orders = tuple(
        _order(
            m,
            spec,
            [f for f in findings if f.order_id == f"DEMO-ORDER-{m}-{spec.number:02d}"],
            ref if spec.number == 2 else None,
            ProposalRef(
                proposal_id=proposals[spec.number - 1].proposal_id,
                state=proposals[spec.number - 1].state,
            ),
        )
        for spec in specs
    )
    audit = _audit_events(
        m,
        [
            (
                AuditEventType.PROPOSAL_CREATED,
                SubjectType.PROPOSAL,
                "DEMO-PROPOSAL-B-01",
                "DEMO-ENGINE",
                ActorKind.SYSTEM,
                1,
            ),
            (
                AuditEventType.APPROVAL_GRANTED,
                SubjectType.PROPOSAL,
                "DEMO-PROPOSAL-B-02",
                owner,
                ActorKind.USER,
                2,
            ),
        ],
    )
    priorities = [
        PriorityItem(
            finding_id=f.finding_id,
            order_id=f.order_id,
            root_cause=f.root_cause,
            priority=f.priority,
            exposure_vnd=f.exposure_vnd,
            labels=f.labels,
        )
        for f in findings[:2]
    ]
    return SampleMerchant(
        ref=MerchantRef(
            merchant_id=MERCHANT_HOUSEHOLD,
            trade_name="Demo Shop B",
            business_type=BusinessType.HOUSEHOLD,
            channels=["POS", "FOOD_DELIVERY"],
            shared_with_bank=False,
        ),
        overview=_overview(m, priorities, 1),
        orders=orders,
        findings=tuple(findings),
        proposals=tuple(proposals),
        investigations=(_investigation(m, 1, 2, InvestigationStatus.COMPLETED),),
        audit_events=audit,
        consents=(
            _not_asked(MERCHANT_HOUSEHOLD, ConsentPurpose.BANK_ADVISORY),
            _not_asked(MERCHANT_HOUSEHOLD, ConsentPurpose.FINANCING_PRECHECK),
        ),
        measures=_measures(m, ("POS", "FOOD_DELIVERY"), ("ACQUIRER-ONE", "FOOD-PLATFORM")),
        period_revenue=_period_revenue(m, ("POS", "FOOD_DELIVERY")),
        recommendation=_recommendation(
            m,
            [
                _verdict("POS", "ACQUIRER-ONE", Verdict.KEEP, "cost within threshold", True),
                _verdict(
                    "FOOD_DELIVERY",
                    None,
                    Verdict.NOT_ENOUGH_DATA,
                    "fewer than five settled orders",
                    False,
                ),
            ],
        ),
    )


SAMPLE_MERCHANTS: dict[str, SampleMerchant] = {
    MERCHANT_COMPANY: _company(),
    MERCHANT_HOUSEHOLD: _household(),
}


# --- Reference -----------------------------------------------------------------------------------

_CATALOGUE: tuple[tuple[str, str, str, bool, str, str, str | None], ...] = (
    ("NONE", "Khớp", "Matched", False, "n/a", "none", None),
    (
        "IN_TRANSIT",
        "Tiền đang trong hạn quyết toán",
        "Money inside its settlement window",
        False,
        "n/a",
        "in_transit",
        None,
    ),
    (
        "FEE_NOT_ACCRUED",
        "Chưa hạch toán phí cổng",
        "Gateway fee not booked",
        True,
        "easy",
        "accounting",
        "merchant_finance",
    ),
    (
        "FEE_OVERCHARGE",
        "Phí cao hơn hợp đồng",
        "Fee above the contract",
        True,
        "medium",
        "at_risk",
        "payment_ops",
    ),
    (
        "SETTLEMENT_LATE",
        "Payout quá hạn",
        "Payout overdue",
        True,
        "medium",
        "at_risk",
        "payment_ops",
    ),
    (
        "REFUND_NOT_SYNCED",
        "Đã hoàn tiền nhưng sổ chưa đảo",
        "Refund not reflected in the books",
        True,
        "easy",
        "accounting",
        "merchant_finance",
    ),
    (
        "COD_NOT_REMITTED",
        "COD đã thu nhưng chưa nộp về",
        "Cash on delivery collected and not remitted",
        True,
        "medium",
        "at_risk",
        "carrier_ops",
    ),
    (
        "DUPLICATE_CAPTURE",
        "Bị trừ tiền hai lần",
        "Captured twice",
        True,
        "medium",
        "excess",
        "payment_ops",
    ),
    (
        "PROVIDER_HOLD",
        "Nhà cung cấp đang giữ tiền",
        "Provider is holding the money",
        True,
        "medium",
        "at_risk",
        "payment_ops",
    ),
    (
        "FALSE_PAYMENT_SUCCESS",
        "Báo đã thanh toán, chưa nhận tiền",
        "Reported as paid, no money received",
        True,
        "hard",
        "at_risk",
        "payment_ops",
    ),
)

ROOT_CAUSES: tuple[RootCause, ...] = tuple(
    RootCause(
        code=code,
        name_vi=vi,
        name_en=en,
        is_exception=exception,
        difficulty=difficulty,
        loss_stage=stage,
        default_owner=owner,
    )
    for code, vi, en, exception, difficulty, stage, owner in _CATALOGUE
)


# --- Receivables by holder ------------------------------------------------------------------------

# The sample's providers are invented names, so the kind of holder is written here, not derived.
_SAMPLE_HOLDERS: dict[str, CoreHolderKind] = {
    "PAYGATE": CoreHolderKind.GATEWAY,
    "WALLET": CoreHolderKind.WALLET,
    "ACQUIRER-ONE": CoreHolderKind.GATEWAY,
    "FOOD-PLATFORM": CoreHolderKind.MARKETPLACE,
}


def sample_receivables(sample: SampleMerchant) -> tuple[Receivable, ...]:
    """The sample's receivables as the receivables list shows them: the orders with a shortfall
    as overdue, aged from the expected payout date (else the order date), and the watched
    findings as not yet due, at the order's contractual net."""
    by_id = {o.order_id: o for o in sample.orders}
    rows: list[Receivable] = []
    for o in sample.orders:
        if o.difference_type != DifferenceType.LOSS:
            continue
        anchor = o.expected_payout_date or local_time(o.order_time).date()
        kind = _SAMPLE_HOLDERS.get(o.provider or "", CoreHolderKind.UNKNOWN)
        rows.append(
            Receivable(
                o.order_id,
                kind,
                o.provider,
                True,
                abs(o.exposure_vnd or 0),
                max((CUTOFF_DATE - anchor).days, 0),
            )
        )
    for f in sample.findings:
        if f.state != FindingState.WATCHING or f.order_id is None:
            continue
        o = by_id[f.order_id]
        kind = _SAMPLE_HOLDERS.get(o.provider or "", CoreHolderKind.UNKNOWN)
        rows.append(
            Receivable(
                o.order_id,
                kind,
                o.provider,
                False,
                o.contractual_net_vnd or 0,
                None,
            )
        )
    return tuple(rows)
