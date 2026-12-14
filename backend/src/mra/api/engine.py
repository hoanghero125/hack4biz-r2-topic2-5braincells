"""The data package as API content: demo users and each merchant's forecast."""

from collections.abc import Mapping
from dataclasses import dataclass

from mra.api import sample_data
from mra.api.schemas import (
    BusinessType,
    DemoUser,
    FeeBreakdown,
    LabelCode,
    MerchantRef,
    OrderDetail,
    OrderSummary,
    UserRole,
)
from mra.core.calendar import local_time
from mra.core.forecast import Forecast, forecast_scope
from mra.core.loader import Dataset
from mra.core.match import match_scope
from mra.core.params import DEFAULT_PARAMS
from mra.core.scope import MerchantScope

PACKAGE_COMPANY = "company"  # business_type value of a company in the package


@dataclass(frozen=True, slots=True)
class EngineView:
    """One merchant's orders as the engine forecasts them."""

    ref: MerchantRef
    summaries: tuple[OrderSummary, ...]
    details: Mapping[str, OrderDetail]


def engine_users(dataset: Dataset) -> tuple[DemoUser, ...]:
    """An owner for every merchant, an accountant for a company, a second approver otherwise."""
    users: list[DemoUser] = []
    for merchant_id in dataset.merchant_ids():
        merchant = dataset.scope(merchant_id).merchant
        roles = [
            ("OWNER", "Owner", UserRole.MERCHANT_OWNER),
            (
                "ACCOUNTANT" if merchant.business_type == PACKAGE_COMPANY else "SECOND",
                "Accountant" if merchant.business_type == PACKAGE_COMPANY else "Second approver",
                UserRole.MERCHANT_ACCOUNTANT
                if merchant.business_type == PACKAGE_COMPANY
                else UserRole.SECOND_APPROVER,
            ),
        ]
        users.extend(
            DemoUser(
                user_id=f"DEMO-{suffix}-{merchant_id}",
                display_name=f"{title}, {merchant.trade_name}",
                role=role,
                merchant_id=merchant_id,
            )
            for suffix, title, role in roles
        )
    return (*users, *(u for u in sample_data.SAMPLE_USERS if u.role == UserRole.BANK_STAFF))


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


def _detail(scope: MerchantScope, forecast: Forecast, providers: Mapping[str, str]) -> OrderDetail:
    order = scope.orders[forecast.order_id]
    fees = forecast.fees
    return OrderDetail(
        order_id=forecast.order_id,
        order_time=local_time(order.order_time),
        channel=order.channel_code,
        provider=providers.get(forecast.capture_payment_id or ""),
        contractual_net_vnd=forecast.contractual_net_vnd,
        expected_payout_date=forecast.expected_payout_date,
        grace_ends=forecast.grace_ends,
        inside_window=forecast.inside_window,
        blank_reason=forecast.reason,
        labels=[LabelCode(label.value) for label in forecast.labels],
        root_cause=None,
        difference_type=None,
        exposure_vnd=None,
        is_exception=None,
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
        money_position=None,
        evidence=[],
        related_order_ids=[],
        latest_investigation=None,
        proposal=None,
    )


def build_view(scope: MerchantScope) -> EngineView:
    """The engine's forecast for every order of the scope."""
    providers: dict[str, str] = {p.payment_id: p.provider_code for p in scope.payments}
    forecasts = forecast_scope(scope, match_scope(scope), DEFAULT_PARAMS)
    details: dict[str, OrderDetail] = {f.order_id: _detail(scope, f, providers) for f in forecasts}
    return EngineView(
        ref=merchant_ref(scope),
        summaries=tuple(
            OrderSummary.model_validate(d, from_attributes=True) for d in details.values()
        ),
        details=details,
    )
