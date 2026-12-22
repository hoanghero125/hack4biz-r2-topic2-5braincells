"""The data package as API content: demo users and each merchant's run, decisions and orders."""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass

from mra.api import assembly
from mra.api.recommendation_assembly import recommendation_of
from mra.api.schemas import (
    BookedWithoutCredit,
    BusinessType,
    DemoUser,
    FeeBreakdown,
    MerchantRef,
    OrderDetail,
    OrderSummary,
    Recommendation,
    UserRole,
)
from mra.core.calendar import local_time
from mra.core.credit_suggest import (
    CreditSuggestions,
    books_paid_without_credit,
    suggest_orders_for_credits,
)
from mra.core.evidence import OrderEvidence, shown_blank_reason
from mra.core.evidence_rows import EvidenceTrail, missing_credit
from mra.core.forecast import Forecast
from mra.core.loader import Dataset
from mra.core.match import MatchSet, match_scope
from mra.core.measures import (
    NO_PAYMENT,
    SEVERAL_PROVIDERS,
    MerchantMeasures,
    merchant_measures,
    order_provider,
)
from mra.core.params import DEFAULT_CREDIT_PARAMS, DEFAULT_PARAMS, DEFAULT_RECOMMEND_PARAMS
from mra.core.period_revenue import PeriodRevenue, period_revenue
from mra.core.pipeline import MerchantRun, run_merchant
from mra.core.queue import PolicyDecision, QueueEntry, queue_entries
from mra.core.recommend import fact_sheet, recommend
from mra.core.records import OrderId
from mra.core.scope import MerchantScope
from mra.core.sizing import OrderAssessment
from mra.core.vpbank import packaged_reference
from mra.core.working import books_gap, due_lines, unpaid_either_way
from mra.proposals import decisions_of

PACKAGE_COMPANY = "company"  # business_type value of a company in the package


@dataclass(frozen=True, slots=True)
class EngineView:
    """One merchant's orders as the engine forecasts and assesses them."""

    ref: MerchantRef
    summaries: tuple[OrderSummary, ...]
    details: Mapping[str, OrderDetail]


@dataclass(frozen=True, slots=True)
class EngineMerchant:
    """What the API keeps for one merchant of the data package, computed once per process."""

    scope: MerchantScope
    run: MerchantRun
    run_id: str
    decisions: Mapping[OrderId, PolicyDecision]
    entries: tuple[QueueEntry, ...]
    view: EngineView
    measures: MerchantMeasures
    recommendation: Recommendation
    period: PeriodRevenue
    credits: tuple[CreditSuggestions, ...] = ()
    """The customer credits tied to no order, each with every order that qualifies for it."""


def build_engine_merchant(scope: MerchantScope, run_id: str) -> EngineMerchant:
    """Run the merchant's orders through the rules and the action policy, once. `run_id` names the
    package and rules the run belongs to; a proposal's snapshot carries it."""
    run = run_merchant(scope, DEFAULT_PARAMS)
    decisions = decisions_of(run, DEFAULT_PARAMS)
    measures = merchant_measures(scope, run, DEFAULT_PARAMS)
    reference = packaged_reference()
    sheet = fact_sheet(scope, run, measures, DEFAULT_PARAMS, DEFAULT_RECOMMEND_PARAMS)
    links = match_scope(scope)
    return EngineMerchant(
        scope=scope,
        run=run,
        run_id=run_id,
        decisions=decisions,
        entries=queue_entries(run, decisions, DEFAULT_PARAMS),
        view=build_view(scope, run, _booked_without_credit(scope, run, links)),
        credits=suggest_orders_for_credits(scope, links, run.bank_lines, DEFAULT_CREDIT_PARAMS),
        measures=measures,
        recommendation=recommendation_of(
            recommend(
                scope, run, measures, run_id, reference, DEFAULT_PARAMS, DEFAULT_RECOMMEND_PARAMS
            ),
            sheet.channels,
            DEFAULT_PARAMS,
        ),
        period=period_revenue(scope, run, DEFAULT_PARAMS),
    )


def _booked_without_credit(
    scope: MerchantScope, run: MerchantRun, links: MatchSet
) -> dict[str, BookedWithoutCredit]:
    """Orders whose books record a bank receipt that no bank credit supports, by order id."""
    return {
        found.order_id: BookedWithoutCredit(
            order_id=found.order_id,
            channel=scope.orders[found.order_id].channel_code,
            booked_vnd=found.booked_vnd,
            last_posted_on=found.last_posted_on,
            root_cause=run.assessments[found.order_id].primary,
        )
        for found in books_paid_without_credit(scope, links, run.bank_lines, DEFAULT_CREDIT_PARAMS)
    }


ROLE_LABELS: Mapping[UserRole, str] = {
    UserRole.MERCHANT_OWNER: "Owner",
    UserRole.MERCHANT_ACCOUNTANT: "Accountant",
    UserRole.SECOND_APPROVER: "Second approver",
    UserRole.BANK_STAFF: "Bank staff",
}

BANK_USER_ID = "DEMO-BANK-STAFF"


def name_users(users: Sequence[tuple[str, UserRole, str | None]]) -> tuple[DemoUser, ...]:
    """Demo users from (user id, role, merchant id): the name is the role's label and the merchant
    code, so it holds no trade name and no invented person. When two users would share a name, the
    user id is added to both, so that no name stands for two users."""
    names = [
        ROLE_LABELS[role] if merchant_id is None else f"{ROLE_LABELS[role]} {merchant_id}"
        for _, role, merchant_id in users
    ]
    return tuple(
        DemoUser(
            user_id=user_id,
            display_name=f"{name} ({user_id})" if names.count(name) > 1 else name,
            role=role,
            merchant_id=merchant_id,
        )
        for (user_id, role, merchant_id), name in zip(users, names, strict=True)
    )


def engine_users(dataset: Dataset) -> tuple[DemoUser, ...]:
    """An owner for every merchant, an accountant for a company, a second approver otherwise,
    and one bank user."""
    users: list[tuple[str, UserRole, str | None]] = []
    for merchant_id in dataset.merchant_ids():
        company = dataset.scope(merchant_id).merchant.business_type == PACKAGE_COMPANY
        users.append((f"DEMO-OWNER-{merchant_id}", UserRole.MERCHANT_OWNER, merchant_id))
        if company:
            users.append(
                (f"DEMO-ACCOUNTANT-{merchant_id}", UserRole.MERCHANT_ACCOUNTANT, merchant_id)
            )
        else:
            users.append((f"DEMO-SECOND-{merchant_id}", UserRole.SECOND_APPROVER, merchant_id))
    users.append((BANK_USER_ID, UserRole.BANK_STAFF, None))
    return name_users(users)


def merchant_ref(scope: MerchantScope) -> MerchantRef:
    merchant = scope.merchant
    return MerchantRef(
        merchant_id=merchant.merchant_id,
        trade_name=merchant.trade_name,
        business_type=(
            BusinessType.COMPANY
            if merchant.business_type == PACKAGE_COMPANY
            else BusinessType.HOUSEHOLD
        ),
        channels=list(merchant.channels),
        shared_with_bank=False,
    )


def _detail(
    scope: MerchantScope,
    forecast: Forecast,
    assessment: OrderAssessment,
    trail: EvidenceTrail,
    evidence: OrderEvidence,
    warning: BookedWithoutCredit | None = None,
) -> OrderDetail:
    """An order as the forecast and the assessment give it, before anything stored is read."""
    order = scope.orders[forecast.order_id]
    fees = forecast.fees
    position = assembly.money_position(assessment)
    contract = next((c for c in scope.contracts if c.contract_id == forecast.contract_id), None)
    provider = order_provider(scope, evidence)
    return OrderDetail(
        order_id=forecast.order_id,
        order_time=local_time(order.order_time),
        channel=order.channel_code,
        provider=None if provider in (NO_PAYMENT, SEVERAL_PROVIDERS) else provider,
        contractual_net_vnd=forecast.contractual_net_vnd,
        amount_due_vnd=None if position is None else position.entitlement_vnd,
        expected_payout_date=forecast.expected_payout_date,
        grace_ends=forecast.grace_ends,
        inside_window=forecast.inside_window,
        blank_reason=shown_blank_reason(evidence),
        contract_id=forecast.contract_id,
        capture_payment_id=forecast.capture_payment_id,
        clock_started_at=(
            None if forecast.clock_started_at is None else local_time(forecast.clock_started_at)
        ),
        base_day=forecast.base_day,
        base_day_moved_by_cutoff=forecast.base_day_moved_by_cutoff,
        base_day_moved_by_non_business_day=forecast.base_day_moved_by_non_business_day,
        cutoff_hour=forecast.cutoff_hour,
        sla_business_days=forecast.sla_business_days,
        fees=(
            None
            if fees is None
            else FeeBreakdown(
                processing_fee_vnd=fees.processing_fee_vnd,
                commission_vnd=fees.commission_vnd,
                payout_deduction_vnd=fees.payout_deduction_vnd,
            )
        ),
        findings=[],
        money_position=position,
        due_lines=assembly.due_lines_of(due_lines(assessment, evidence, contract, DEFAULT_PARAMS)),
        books_gap=assembly.books_gap_of(books_gap(assessment, evidence, scope.contracts)),
        unpaid_either_way_vnd=unpaid_either_way(evidence),
        evidence=assembly.evidence_records(trail.rows(assessment, evidence)),
        missing_credit=assembly.missing_credit_of(missing_credit(assessment, evidence)),
        related_order_ids=assembly.related_orders(assessment),
        latest_investigation=None,
        proposal=None,
        booked_without_credit=warning,
        **assembly.assessment_summary(assessment),
    )


def build_view(
    scope: MerchantScope,
    run: MerchantRun,
    warnings: Mapping[str, BookedWithoutCredit] | None = None,
) -> EngineView:
    """Every order of the scope: the forecast the run used and the run's assessment, and the
    books-paid-without-credit warning of the orders that carry one."""
    warnings = warnings or {}
    trail = EvidenceTrail(scope, run.bank_lines)
    details: dict[str, OrderDetail] = {
        order_id: _detail(
            scope,
            run.evidence[order_id].forecast,
            run.assessments[order_id],
            trail,
            run.evidence[order_id],
            warnings.get(order_id),
        )
        for order_id in scope.orders
    }
    return EngineView(
        ref=merchant_ref(scope),
        summaries=tuple(
            OrderSummary.model_validate(d, from_attributes=True) for d in details.values()
        ),
        details=details,
    )
