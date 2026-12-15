"""One frozen record per table of the data package, typed at the edge.

Money is `int` VND, timestamps are timezone-aware `datetime`, dates are `date`, an empty
cell is `None`. Identifiers are opaque strings: nothing parses one. Personal and free-text
columns are not kept. The loader reads a bank line's counterparty and description, and the
merchant's account name, only to derive a counterparty kind, a provider code and the merchant's
own order references found in the description; no clear value is held.
"""

from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from enum import StrEnum
from typing import NewType

PACKAGE_TZ = timezone(timedelta(hours=7))  # Asia/Ho_Chi_Minh, per the package manifest

MerchantId = NewType("MerchantId", str)
OrderId = NewType("OrderId", str)
PaymentId = NewType("PaymentId", str)
SettlementId = NewType("SettlementId", str)
SettlementLineId = NewType("SettlementLineId", str)
BankLineId = NewType("BankLineId", str)
RefundId = NewType("RefundId", str)
ShipmentId = NewType("ShipmentId", str)
ContractId = NewType("ContractId", str)
JournalId = NewType("JournalId", str)


@dataclass(frozen=True, slots=True)
class Merchant:
    merchant_id: MerchantId
    trade_name: str
    business_type: str
    industry_code: str
    industry_name: str
    city: str
    district: str
    vat_registered: bool
    size_band: str
    bank_name: str
    onboarded_date: date
    channels: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class Order:
    order_id: OrderId
    merchant_id: MerchantId
    channel_code: str
    channel_order_ref_raw: str
    channel_order_ref: str  # trimmed
    order_time: datetime
    fulfillment_status: str
    promise_deliver_by: datetime | None
    delivered_at: datetime | None
    cancelled_at: datetime | None
    oms_payment_status: str
    oms_settlement_status: str
    oms_paid_amount_vnd: int
    currency: str
    gmv_vnd: int
    discount_merchant_vnd: int
    discount_platform_vnd: int
    shipping_customer_vnd: int
    shipping_merchant_vnd: int
    seller_basis_vnd: int
    customer_payable_vnd: int
    vat_rate_bps: int
    vat_base_vnd: int
    vat_amount_vnd: int
    einvoice_status: str
    einvoice_form: int | None
    einvoice_series: str | None
    einvoice_number: int | None
    einvoice_issued_at: datetime | None
    ship_city: str | None = None  # not loaded: an address


@dataclass(frozen=True, slots=True)
class Payment:
    payment_id: PaymentId
    merchant_id: MerchantId
    order_id: OrderId  # OMS link, not used to match
    channel_code: str
    provider_code: str
    method_code: str
    provider_txn_id: str | None
    provider_order_ref_raw: str
    provider_order_ref: str  # trimmed
    initiated_at: datetime
    completed_at: datetime | None
    status: str
    amount_vnd: int
    fee_vnd: int
    net_vnd: int
    failure_reason: str | None


@dataclass(frozen=True, slots=True)
class Settlement:
    settlement_id: SettlementId
    merchant_id: MerchantId
    provider_code: str
    settlement_date: date
    status: str
    gross_credit_vnd: int
    gross_debit_vnd: int
    net_vnd: int
    bank_reference: str
    paid_out_at: datetime


@dataclass(frozen=True, slots=True)
class SettlementLine:
    line_id: SettlementLineId
    settlement_id: SettlementId
    merchant_id: MerchantId
    provider_code: str
    channel_order_ref_raw: str | None
    channel_order_ref: str | None  # trimmed
    provider_txn_id: str | None
    line_type: str
    amount_vnd: int


class CounterpartyKind(StrEnum):
    """Who a bank line's counterparty is, derived at load; the counterparty itself is not kept."""

    OWN_BANK = "OWN_BANK"  # the merchant's own bank
    OWN_ACCOUNT = "OWN_ACCOUNT"  # the merchant's own account name
    PROVIDER = "PROVIDER"  # a provider code found in this merchant's contracts
    OTHER = "OTHER"


@dataclass(frozen=True, slots=True)
class BankLine:
    statement_line_id: BankLineId
    merchant_id: MerchantId
    bank_name: str
    booking_date: date
    value_date: date
    amount_vnd: int
    balance_after_vnd: int
    bank_ref: str
    end_to_end_id: str | None
    counterparty_kind: CounterpartyKind = CounterpartyKind.OTHER
    counterparty_provider: str | None = None  # the provider code when the kind is PROVIDER
    description_order_refs: tuple[str, ...] = ()
    """This merchant's own trimmed order references that appear as a whole whitespace-separated
    token of the description, sorted. The description and the counterparty are not kept."""


@dataclass(frozen=True, slots=True)
class JournalLine:
    journal_id: JournalId
    line_no: int
    merchant_id: MerchantId
    order_id: OrderId
    posted_at: datetime
    account_code: str
    debit_vnd: int
    credit_vnd: int


@dataclass(frozen=True, slots=True)
class ReceivableRow:
    merchant_id: MerchantId
    order_id: OrderId
    invoice_ar_vnd: int
    vat_amount_vnd: int
    revenue_511_vnd: int
    fee_booked_vnd: int
    commission_booked_vnd: int
    withholding_booked_vnd: int
    shipping_expense_booked_vnd: int
    bank_booked_vnd: int
    cash_booked_vnd: int
    open_ar_vnd: int
    liability_3387_vnd: int
    updated_at: datetime


@dataclass(frozen=True, slots=True)
class Shipment:
    shipment_id: ShipmentId
    order_id: OrderId
    merchant_id: MerchantId
    carrier: str
    tracking_no: str
    picked_at: datetime
    delivered_at: datetime | None
    cod_amount_vnd: int
    carrier_fee_vnd: int
    expected_remit_date: date
    remittance_status: str
    remitted_at: datetime | None


@dataclass(frozen=True, slots=True)
class Refund:
    refund_id: RefundId
    payment_id: PaymentId
    order_id: OrderId
    merchant_id: MerchantId
    provider_refund_id: str
    requested_at: datetime
    completed_at: datetime | None
    status: str
    amount_vnd: int
    reason_code: str


@dataclass(frozen=True, slots=True)
class CashDay:
    merchant_id: MerchantId
    business_date: date
    expected_cash_vnd: int
    counted_cash_vnd: int
    variance_vnd: int


@dataclass(frozen=True, slots=True)
class ContractRow:
    contract_id: ContractId
    merchant_id: MerchantId
    rail_code: str
    provider_code: str
    method_code: str
    effective_from: date
    effective_to: date | None
    percent_bps: int
    fixed_fee_vnd: int
    commission_bps: int
    payment_fee_bps: int
    withholding_bps: int
    sla_business_days: int
    cutoff_hour: int


@dataclass(frozen=True, slots=True)
class SlaPolicy:
    provider_code: str
    method_code: str
    sla_business_days: int
    cutoff_hour_local: int
    grace_business_days: int


@dataclass(frozen=True, slots=True)
class RootCause:
    root_cause_code: str
    is_exception: bool
    difficulty: str
    loss_stage: str
    default_owner: str | None
    name_vi: str
    definition_vi: str
    default_action_vi: str


@dataclass(frozen=True, slots=True)
class Account:
    account_code: str
    account_name: str


@dataclass(frozen=True, slots=True)
class PracticeRow:
    order_id: OrderId
    contractual_net_vnd: int | None
    expected_payout_date: date | None


@dataclass(frozen=True, slots=True)
class Reference:
    """Tables shared by every merchant."""

    sla_policies: tuple[SlaPolicy, ...]
    root_causes: tuple[RootCause, ...]
    accounts: tuple[Account, ...]
