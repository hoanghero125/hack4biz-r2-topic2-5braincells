"""A small invented data set in the data package's schema, built from scenario functions.

Every value is invented: three merchants, their contracts, orders, payments, payouts, bank lines
and books. Nothing is copied from the organisers' data and no personal data is written (names,
phones and addresses are left empty; the few free-text cells hold short neutral words).

Each scenario function writes the records of one order (or one pair) and returns what a correct
assessment of that order is, worked out by hand: the amounts are computed here with the
package's rounding rule and are never read from the code under test. The scenario functions are in
`mini_scenarios`; the worked-example tests use `PackageBuilder` directly with the package's own
amounts and contract rows.

Calendar used by the amounts below: 1 September 2026 is a Tuesday; 2 September is the one holiday;
the cut-off date is 2 December 2026; the grace is one business day.
"""

import csv
import hashlib
import json
from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from pathlib import Path

CUTOFF = date(2026, 12, 2)
HOLIDAYS = frozenset({date(2026, 9, 2)})
OFFSET = "+07:00"
PRICE_DEMO = "Demo item"

FIXTURE = Path(__file__).resolve().parents[1] / "fixtures" / "mini"


# --- calendar and rounding, written out again here so no expectation depends on the product -----


def pct(amount: int, bps: int) -> int:
    return (amount * bps + 5000) // 10000


def is_bd(day: date) -> bool:
    return day.weekday() < 5 and day not in HOLIDAYS


def next_bd(day: date) -> date:
    day += timedelta(days=1)
    while not is_bd(day):
        day += timedelta(days=1)
    return day


def add_bd(day: date, n: int) -> date:
    for _ in range(n):
        day = next_bd(day)
    return day


def T(month: int, day: int, hour: int = 10, minute: int = 0, second: int = 0) -> datetime:
    return datetime(2026, month, day, hour, minute, second)


def iso(value: datetime | None) -> str:
    return "" if value is None else value.isoformat() + OFFSET


# --- contract rows and amounts -------------------------------------------------------------------


@dataclass(frozen=True)
class Rate:
    """One contract row."""

    rail: str
    provider: str
    method: str
    percent: int = 0
    fixed: int = 0
    commission: int = 0
    pay_fee: int = 0
    withholding: int = 0
    sla: int = 1
    cutoff: int = 17
    frm: date = date(2026, 1, 1)
    to: date | None = None

    def fee(self, payable: int) -> int:
        return pct(payable, self.percent) + pct(payable, self.pay_fee) + self.fixed

    def expected(self, start: datetime) -> date:
        base = start.date()
        if not is_bd(base) or start.hour >= self.cutoff:
            base = next_bd(base)
        return add_bd(base, self.sla)

    def in_force(self, day: date) -> bool:
        return self.frm <= day and (self.to is None or day <= self.to)


@dataclass(frozen=True)
class Amounts:
    gmv: int
    disc_m: int = 0
    disc_p: int = 0
    ship_c: int = 0
    ship_m: int = 0

    @property
    def basis(self) -> int:
        return self.gmv - self.disc_m

    @property
    def payable(self) -> int:
        return self.basis - self.disc_p + self.ship_c

    def commission(self, r: Rate) -> int:
        return pct(self.basis, r.commission)

    def withheld(self, r: Rate) -> int:
        return pct(self.basis, r.withholding)

    def net(self, r: Rate) -> int:
        """Seller basis plus platform subsidy plus customer shipping, less every deduction."""
        return (
            self.basis
            + self.disc_p
            + self.ship_c
            - r.fee(self.payable)
            - self.commission(r)
            - self.withheld(r)
            - self.ship_m
        )


STD = {
    "CASH": Rate("CASH", "CASH", "CASH", sla=0, cutoff=24),
    "VIETQR": Rate("VIETQR", "VIETQR", "VIETQR"),
    "MOMO_OLD": Rate("MOMO", "MOMO", "EWALLET", percent=110, to=date(2026, 10, 14)),
    "MOMO_NEW": Rate("MOMO", "MOMO", "EWALLET", percent=150, frm=date(2026, 10, 15)),
    "VNPAY": Rate("VNPAY", "VNPAY", "QR_GATEWAY", percent=88),
    "CARD_DOM": Rate("CARD_DOM", "ONEPAY", "CARD", percent=176, sla=2),
    "CARD_INT": Rate("CARD_INT", "ONEPAY", "CARD", percent=275, sla=2),
    "TRANSFER": Rate("TRANSFER", "BANK_TRANSFER", "TRANSFER", sla=0, cutoff=15),
    "COD": Rate("COD", "JNT", "COD", percent=150, fixed=11_000, sla=7),
    "SHOPEE_HH": Rate(
        "SHOPEE", "SHOPEE", "ESCROW", commission=800, pay_fee=150, withholding=150, sla=2
    ),
    "SHOPEE_CO": Rate("SHOPEE", "SHOPEE", "ESCROW", commission=800, pay_fee=150, sla=2),
    "TIKTOK": Rate("TIKTOK", "TIKTOK", "ESCROW", commission=950, pay_fee=200, sla=3),
}


def moment(value: str) -> datetime:
    return datetime.fromisoformat(value)


# --- what a correct assessment of an order is -----


@dataclass(frozen=True)
class Expect:
    """The hand-worked answer for one order. `None` means the scenario does not pin that field."""

    tag: str
    order: str
    purpose: str
    primary: str
    findings: tuple[str, ...]
    difference: str
    exposure: int | None
    entitlement: int | None = None
    received: int | None = None
    basis: str | None = None
    labels: tuple[str, ...] = ()
    always_review: bool = False
    is_exception: bool = False
    book_gap: int | None = None
    arithmetic: str = ""


@dataclass
class Merchant:
    code: str  # a short letter used in references
    merchant_id: str
    business_type: str
    vat_bps: int
    channels: str
    rates: dict[str, Rate]
    bank: str
    account_name: str
    counters: dict[str, int] = field(default_factory=dict)
    opening: int = 10_000_000

    def rate(self, key: str) -> Rate:
        return self.rates[key]


@dataclass
class Ord:
    """An order written to the tables, with the numbers every later step needs."""

    order_id: str
    ref: str  # trimmed
    ctx: Merchant
    channel: str
    placed: datetime
    a: Amounts
    rate: Rate | None
    vat: int


@dataclass
class Pay:
    payment_id: str
    txn: str | None
    ref: str
    provider: str
    method: str
    amount: int
    fee: int
    start: datetime  # initiated
    done: datetime | None
    status: str


COLUMNS = {
    "data/merchants.csv": "merchant_id,legal_name,trade_name,business_type,mst,industry_code,"
    "industry_name,city,district,address,vat_registered,size_band,bank_name,bank_account_no,"
    "bank_account_name,contact_email,onboarded_date,channels",
    "data/sales_orders.csv": "order_id,merchant_id,channel_code,channel_order_ref,order_time,"
    "fulfillment_status,promise_deliver_by,delivered_at,cancelled_at,oms_payment_status,"
    "oms_settlement_status,oms_paid_amount_vnd,currency,gmv_vnd,discount_merchant_vnd,"
    "discount_platform_vnd,shipping_customer_vnd,shipping_merchant_vnd,seller_basis_vnd,"
    "customer_payable_vnd,vat_rate_bps,vat_base_vnd,vat_amount_vnd,einvoice_status,"
    "einvoice_form,einvoice_series,einvoice_number,einvoice_issued_at,customer_name,"
    "customer_phone_masked,ship_city,note",
    "data/order_lines.csv": "line_id,order_id,sku,product_name,qty,unit_price_vnd,line_amount_vnd",
    "data/payments.csv": "payment_id,merchant_id,order_id,channel_code,provider_code,method_code,"
    "provider_txn_id,provider_order_ref,initiated_at,completed_at,status,amount_vnd,fee_vnd,"
    "net_vnd,payer_name,description,failure_reason",
    "data/refunds.csv": "refund_id,payment_id,order_id,merchant_id,provider_refund_id,"
    "requested_at,completed_at,status,amount_vnd,reason_code,reason_text",
    "data/cod_shipments.csv": "shipment_id,order_id,merchant_id,carrier,tracking_no,picked_at,"
    "delivered_at,cod_amount_vnd,carrier_fee_vnd,expected_remit_date,remittance_status,"
    "remitted_at",
    "data/settlements.csv": "settlement_id,merchant_id,provider_code,settlement_date,status,"
    "gross_credit_vnd,gross_debit_vnd,net_vnd,bank_reference,bank_account_no,paid_out_at",
    "data/settlement_lines.csv": "line_id,settlement_id,merchant_id,provider_code,"
    "channel_order_ref,provider_txn_id,line_type,amount_vnd,description",
    "data/bank_statement.csv": "statement_line_id,merchant_id,bank_name,account_no,booking_date,"
    "value_date,amount_vnd,balance_after_vnd,counterparty,description,bank_ref,end_to_end_id",
    "data/bank_accounts.csv": "merchant_id,bank_name,account_no,account_name,currency,"
    "opening_date,opening_balance_vnd",
    "data/gl_journal.csv": "journal_id,line_no,merchant_id,order_id,posted_at,account_code,"
    "debit_vnd,credit_vnd,memo",
    "data/ar_subledger.csv": "merchant_id,order_id,invoice_ar_vnd,vat_amount_vnd,revenue_511_vnd,"
    "fee_booked_vnd,commission_booked_vnd,withholding_booked_vnd,"
    "shipping_expense_booked_vnd,bank_booked_vnd,cash_booked_vnd,open_ar_vnd,"
    "liability_3387_vnd,updated_at",
    "data/cash_drawer_daily.csv": "merchant_id,business_date,expected_cash_vnd,"
    "counted_cash_vnd,variance_vnd,note",
    "data/ops_tickets.csv": "ticket_id,merchant_id,order_id,opened_at,updated_at,status,"
    "priority,assigned_team,symptom,amount_claimed_vnd,latest_note",
    "reference/merchant_provider_contracts.csv": "contract_id,merchant_id,rail_code,"
    "provider_code,method_code,effective_from,effective_to,percent_bps,fixed_fee_vnd,"
    "commission_bps,payment_fee_bps,withholding_bps,sla_business_days,cutoff_hour,notes",
    "reference/sla_policies.csv": "provider_code,method_code,sla_business_days,"
    "cutoff_hour_local,grace_business_days,rule_vi",
    "reference/chart_of_accounts.csv": "account_code,account_name",
    "reference/root_causes.csv": "root_cause_code,is_exception,difficulty,loss_stage,"
    "default_owner,name_vi,definition_vi,default_action_vi",
}

# The 21 codes of the catalogue with the package's is_exception, loss stage and owner, and a short
# wording of our own.
CATALOGUE: tuple[tuple[str, int, str, str, str, str], ...] = (
    ("NONE", 0, "none", "", "Khớp", "Money and books agree."),
    ("IN_TRANSIT", 0, "in_transit", "", "Tiền đang trong hạn quyết toán", "Money not yet due."),
    (
        "FEE_NOT_ACCRUED",
        1,
        "accounting",
        "merchant_finance",
        "Chưa hạch toán phí cổng",
        "Fee unbooked.",
    ),
    ("FEE_OVERCHARGE", 1, "at_risk", "payment_ops", "Phí cao hơn hợp đồng", "Fee above contract."),
    (
        "STALE_FEE_SCHEDULE",
        1,
        "accounting",
        "merchant_finance",
        "Nội bộ đang dùng biểu phí cũ",
        "Old rate.",
    ),
    ("SETTLEMENT_LATE", 1, "at_risk", "payment_ops", "Payout quá hạn", "No payout, overdue."),
    (
        "REFUND_NOT_SYNCED",
        1,
        "accounting",
        "merchant_finance",
        "Đã hoàn tiền nhưng sổ chưa đảo",
        "Refund.",
    ),
    (
        "COD_NOT_REMITTED",
        1,
        "at_risk",
        "carrier_ops",
        "COD đã thu nhưng chưa nộp về",
        "Carrier holds.",
    ),
    ("TRANSFER_UNMATCHED", 1, "unapplied", "bank_recon", "Báo có chưa gắn được vào đơn", "Credit."),
    ("DUPLICATE_CAPTURE", 1, "excess", "payment_ops", "Bị trừ tiền hai lần", "Two captures."),
    (
        "PARTIAL_PAYMENT",
        1,
        "at_risk",
        "merchant_finance",
        "Khách thanh toán thiếu",
        "Part payment.",
    ),
    (
        "PLATFORM_SUBSIDY_MISSING",
        1,
        "accounting",
        "merchant_finance",
        "Chưa ghi trợ giá sàn",
        "Subsidy.",
    ),
    (
        "COMMISSION_NOT_ACCRUED",
        1,
        "accounting",
        "merchant_finance",
        "Chưa hạch toán hoa hồng sàn",
        "Unbooked.",
    ),
    ("PROVIDER_HOLD", 1, "at_risk", "payment_ops", "Nhà cung cấp đang giữ tiền", "Held payment."),
    ("SHIPPING_OMITTED", 1, "at_risk", "payment_ops", "Payout thiếu tiền ship", "Short sale."),
    ("CHARGEBACK", 1, "realized", "payment_ops", "Bị ghi nợ tranh chấp thẻ", "Debit by acquirer."),
    (
        "CANCEL_NOT_REFUNDED",
        1,
        "excess",
        "merchant_finance",
        "Đơn hủy nhưng chưa hoàn khách",
        "Kept.",
    ),
    ("ORDER_MAPPING_ERROR", 1, "allocation", "payment_ops", "Gắn nhầm mã đơn", "Two keys."),
    (
        "FALSE_PAYMENT_SUCCESS",
        1,
        "at_risk",
        "payment_ops",
        "POS báo thành công nhưng không có tiền",
        "No capture.",
    ),
    ("CASH_DRAWER_SHORT", 1, "realized", "store_ops", "Tiền mặt cuối ca bị thiếu", "Shortage."),
    (
        "WITHHOLDING_NOT_ACCRUED",
        1,
        "accounting",
        "merchant_finance",
        "Chưa ghi khoản khấu trừ trên payout",
        "Unbooked.",
    ),
    (
        "PAYOUT_NETTING",
        1,
        "at_risk",
        "marketplace_ops",
        "Bị phạt payout dù giao đúng hạn",
        "Penalty on time.",
    ),
)

ACCOUNTS = (
    ("111", "Cash"),
    ("112", "Bank deposit"),
    ("131", "Customer receivable"),
    ("3331", "Output VAT"),
    ("3387", "Unclassified excess money"),
    ("511", "Sales revenue"),
    ("641", "Shipping cost"),
    ("642", "Payment fee"),
    ("6422", "Commission"),
    ("811", "Other expense"),
)


class PackageBuilder:
    """Collects rows of every table and writes a package that `load_dataset` accepts."""

    def __init__(self) -> None:
        self.rows: dict[str, list[list[str]]] = {name: [] for name in COLUMNS}
        self.merchants: list[Merchant] = []
        self.expects: list[Expect] = []
        self.bank_pending: list[tuple[str, date, int, int, list[str]]] = []
        self.order_count = 0
        self.pay_count = 0
        self.settle_count = 0
        self.refund_count = 0
        self.ship_count = 0
        self.contract_count = 0

    # --- merchants and contracts -------------------------------------------------------------

    def merchant(
        self,
        code: str,
        business_type: str,
        vat_bps: int,
        channels: str,
        rates: dict[str, Rate],
        *,
        merchant_id: str | None = None,
    ) -> Merchant:
        ctx = Merchant(
            code=code,
            merchant_id=merchant_id or f"MCH-{code}",
            business_type=business_type,
            vat_bps=vat_bps,
            channels=channels,
            rates=rates,
            bank=f"DEMO BANK {code}",
            account_name=f"OWNER ACCOUNT {code}",
        )
        self.merchants.append(ctx)
        self.rows["data/merchants.csv"].append(
            [
                ctx.merchant_id,
                f"Demo business {code}",
                f"Demo shop {code}",
                business_type,
                "",
                "DEMO",
                "Demo industry",
                "Demo city",
                "Demo district",
                "",
                "1" if vat_bps else "0",
                "small",
                ctx.bank,
                "",
                ctx.account_name,
                "",
                "2025-01-01",
                channels,
            ]
        )
        self.rows["data/bank_accounts.csv"].append(
            [ctx.merchant_id, ctx.bank, "", ctx.account_name, "VND", "2026-08-31", str(ctx.opening)]
        )
        for key in sorted(rates):
            self.contract(ctx, rates[key])
        return ctx

    def contract(self, ctx: Merchant, r: Rate) -> None:
        self.contract_count += 1
        self.rows["reference/merchant_provider_contracts.csv"].append(
            [
                f"K-{self.contract_count:04d}",
                ctx.merchant_id,
                r.rail,
                r.provider,
                r.method,
                r.frm.isoformat(),
                "" if r.to is None else r.to.isoformat(),
                str(r.percent),
                str(r.fixed),
                str(r.commission),
                str(r.pay_fee),
                str(r.withholding),
                str(r.sla),
                str(r.cutoff),
                "Invented schedule",
            ]
        )

    # --- orders and payments -----------------------------------------------------------------

    def ref(self, ctx: Merchant, channel: str) -> str:
        n = ctx.counters.get(channel, 0) + 1
        ctx.counters[channel] = n
        return f"{ctx.code}-{channel}-{n:04d}"

    def order(
        self,
        ctx: Merchant,
        channel: str,
        placed: datetime,
        a: Amounts,
        rate: Rate | None,
        *,
        status: str = "delivered",
        delivered: datetime | None = None,
        promise: datetime | None = None,
        cancelled: datetime | None = None,
        oms: tuple[str, str, int] | None = None,
        raw_ref_padding: bool = False,
        ref: str | None = None,
    ) -> Ord:
        self.order_count += 1
        order_id = f"ORD-{self.order_count:04d}"
        ref = ref or self.ref(ctx, channel)
        direct = channel in ("POS", "WEB")
        base = a.payable if direct else a.basis
        vat = base * ctx.vat_bps // (10_000 + ctx.vat_bps) if ctx.vat_bps else 0
        if delivered is None and status == "delivered":
            delivered = placed + timedelta(hours=3)
        oms_pay, oms_settle, oms_paid = oms or ("paid", "settled", a.payable)
        self.rows["data/sales_orders.csv"].append(
            [
                order_id,
                ctx.merchant_id,
                channel,
                f" {ref} " if raw_ref_padding else ref,
                iso(placed),
                status,
                iso(promise),
                iso(delivered),
                iso(cancelled),
                oms_pay,
                oms_settle,
                str(oms_paid),
                "VND",
                str(a.gmv),
                str(a.disc_m),
                str(a.disc_p),
                str(a.ship_c),
                str(a.ship_m),
                str(a.basis),
                str(a.payable),
                str(ctx.vat_bps),
                str(base if ctx.vat_bps else 0),
                str(vat),
                "issued" if ctx.vat_bps else "not_required",
                "",
                "",
                "",
                "",
                "",
                "",
                "",
                "",
            ]
        )
        self.rows["data/order_lines.csv"].append(
            [f"{order_id}-1", order_id, "ITEM", PRICE_DEMO, "1", str(a.gmv), str(a.gmv)]
        )
        return Ord(order_id, ref, ctx, channel, placed, a, rate, vat)

    def payment(
        self,
        o: Ord,
        rate: Rate,
        *,
        status: str = "success",
        start: datetime | None = None,
        done: datetime | None = None,
        amount: int | None = None,
        fee: int | None = None,
        txn: bool = True,
        oms_order: str | None = None,
        ref: str | None = None,
        reason: str = "",
    ) -> Pay:
        self.pay_count += 1
        pid = f"PAY-{self.pay_count:04d}"
        start = start or o.placed
        if done is None and status not in ("pending", "failed"):
            done = start + timedelta(minutes=1)
        amount = o.a.payable if amount is None else amount
        escrow = rate.method == "ESCROW"
        if fee is None:
            fee = (
                rate.fee(o.a.payable) + o.a.commission(rate) + o.a.withheld(rate) + o.a.ship_m
                if escrow
                else rate.fee(o.a.payable)
            )
        net = o.a.net(rate) if escrow else amount - fee
        txn_id = f"TXN-{self.pay_count:04d}" if txn else None
        self.rows["data/payments.csv"].append(
            [
                pid,
                o.ctx.merchant_id,
                oms_order or o.order_id,
                o.channel,
                rate.provider,
                rate.method,
                txn_id or "",
                ref or o.ref,
                iso(start),
                iso(done),
                status,
                str(amount),
                str(fee),
                str(net),
                "",
                "",
                reason,
            ]
        )
        return Pay(
            pid, txn_id, ref or o.ref, rate.provider, rate.method, amount, fee, start, done, status
        )

    def std_lines(
        self,
        o: Ord,
        rate: Rate,
        *,
        sale: int | None = None,
        fee: int | None = None,
        commission: bool = True,
    ) -> list[tuple[str, int]]:
        """Payout lines of one captured payment: sale, subsidy, fee, commission, withholding and
        the merchant's shipping, each only when it is not zero."""
        a = o.a
        lines: list[tuple[str, int]] = [("sale", a.basis + a.ship_c if sale is None else sale)]
        if a.disc_p:
            lines.append(("platform_subsidy", a.disc_p))
        charged = rate.fee(a.payable) if fee is None else fee
        if charged:
            lines.append(("payment_fee", -charged))
        if a.commission(rate) and commission:
            lines.append(("commission", -a.commission(rate)))
        if a.withheld(rate):
            lines.append(("withholding", -a.withheld(rate)))
        if a.ship_m:
            lines.append(("shipping_fee", -a.ship_m))
        return lines

    # --- payouts, bank lines, books ------------------------------------------------------------

    def payout(
        self,
        ctx: Merchant,
        provider: str,
        day: date,
        entries: Iterable[tuple[Pay, list[tuple[str, int]]]],
        extra: Iterable[tuple[str, int, str]] = (),
        *,
        bank: bool = True,
    ) -> str:
        """One payout batch with a bank credit. `extra` lines have no payment: (type, amount,
        order reference or empty)."""
        self.settle_count += 1
        sid = f"STL-{self.settle_count:04d}"
        items: list[tuple[str, str, str, int]] = []
        for pay, lines in entries:
            for kind, amount in lines:
                items.append((pay.ref, pay.txn or "", kind, amount))
        for kind, amount, ref in extra:
            items.append((ref, "", kind, amount))
        net = sum(amount for *_, amount in items)
        credit = sum(amount for *_, amount in items if amount > 0)
        debit = -sum(amount for *_, amount in items if amount < 0)
        reference = f"E2E-{sid}"
        self.rows["data/settlements.csv"].append(
            [
                sid,
                ctx.merchant_id,
                provider,
                day.isoformat(),
                "paid",
                str(credit),
                str(debit),
                str(net),
                reference,
                "",
                iso(datetime(day.year, day.month, day.day, 17, 30)),
            ]
        )
        for n, (ref, txn, kind, amount) in enumerate(items, 1):
            self.rows["data/settlement_lines.csv"].append(
                [f"{sid}-{n:03d}", sid, ctx.merchant_id, provider, ref, txn, kind, str(amount), ""]
            )
        if bank:
            self.bank_line(ctx, day, net, provider, "PAYOUT", reference)
        return sid

    def bank_line(
        self,
        ctx: Merchant,
        day: date,
        amount: int,
        counterparty: str,
        description: str,
        e2e: str = "",
    ) -> None:
        self.bank_pending.append(
            (ctx.merchant_id, day, len(self.bank_pending), amount, [counterparty, description, e2e])
        )

    def books(
        self,
        o: Ord,
        *,
        fee: int | None = None,
        commission: int | None = None,
        withholding: int | None = None,
        shipping: int | None = None,
        bank: int = 0,
        cash: int = 0,
        invoice: int | None = None,
        open_ar: int | None = None,
        l3387: int = 0,
    ) -> None:
        """The sub-ledger row and a balanced journal for one order. What is booked defaults to
        the contract amounts; `open_ar` defaults to invoice less deductions less receipts."""
        a, r = o.a, o.rate
        assert r is not None
        fee = r.fee(a.payable) if fee is None else fee
        commission = a.commission(r) if commission is None else commission
        withholding = a.withheld(r) if withholding is None else withholding
        shipping = a.ship_m if shipping is None else shipping
        invoice = a.basis + a.disc_p + a.ship_c if invoice is None else invoice
        vat = 0
        if o.ctx.vat_bps:
            base = invoice if o.channel in ("POS", "WEB") else a.basis
            vat = base * o.ctx.vat_bps // (10_000 + o.ctx.vat_bps)
        revenue = invoice - vat
        if open_ar is None:
            open_ar = invoice - fee - commission - withholding - shipping - bank - cash
        self.rows["data/ar_subledger.csv"].append(
            [
                o.ctx.merchant_id,
                o.order_id,
                str(invoice),
                str(vat),
                str(revenue),
                str(fee),
                str(commission),
                str(withholding),
                str(shipping),
                str(bank),
                str(cash),
                str(open_ar),
                str(l3387),
                iso(datetime(2026, 12, 2, 20, 0)),
            ]
        )
        stamp = iso(o.placed + timedelta(minutes=30))
        jid = f"JNL-{o.order_id[4:]}"
        lines: list[tuple[str, int, int]] = [("131", invoice, 0)]
        if vat:
            lines.append(("3331", 0, vat))
        lines.append(("511", 0, revenue))
        for code, amount in (
            ("642", fee),
            ("6422", commission),
            ("811", withholding),
            ("641", shipping),
        ):
            if amount:
                lines += [(code, amount, 0), ("131", 0, amount)]
        if bank:
            lines += [("112", bank, 0), ("131", 0, bank - l3387)]
            if l3387:
                lines.append(("3387", 0, l3387))
        if cash:
            lines += [("111", cash, 0), ("131", 0, cash)]
        assert sum(d for _, d, _ in lines) == sum(c for _, _, c in lines), o.order_id
        for n, (code, debit, credit) in enumerate(lines, 1):
            self.rows["data/gl_journal.csv"].append(
                [
                    jid,
                    str(n),
                    o.ctx.merchant_id,
                    o.order_id,
                    stamp,
                    code,
                    str(debit),
                    str(credit),
                    "",
                ]
            )

    def shipment(
        self,
        o: Ord,
        rate: Rate,
        *,
        delivered: datetime | None,
        remitted: datetime | None = None,
    ) -> None:
        self.ship_count += 1
        pay_day = rate.expected(o.placed)
        self.rows["data/cod_shipments.csv"].append(
            [
                f"SHP-{self.ship_count:04d}",
                o.order_id,
                o.ctx.merchant_id,
                rate.provider,
                f"TRK-{self.ship_count:04d}",
                iso(o.placed + timedelta(hours=2)),
                iso(delivered),
                str(o.a.payable),
                str(rate.fee(o.a.payable)),
                pay_day.isoformat(),
                "remitted" if remitted else "pending",
                iso(remitted),
            ]
        )

    def refund(self, o: Ord, pay: Pay, amount: int, when: datetime) -> None:
        self.refund_count += 1
        self.rows["data/refunds.csv"].append(
            [
                f"RFD-{self.refund_count:04d}",
                pay.payment_id,
                o.order_id,
                o.ctx.merchant_id,
                f"PRF-{self.refund_count:04d}",
                iso(when),
                iso(when + timedelta(hours=2)),
                "completed",
                str(amount),
                "CUSTOMER_RETURN",
                "",
            ]
        )

    def cash_day(self, ctx: Merchant, day: date, expected: int, counted: int) -> None:
        self.rows["data/cash_drawer_daily.csv"].append(
            [
                ctx.merchant_id,
                day.isoformat(),
                str(expected),
                str(counted),
                str(counted - expected),
                "",
            ]
        )

    def expect(self, e: Expect) -> Expect:
        self.expects.append(e)
        return e

    # --- writing -----------------------------------------------------------------------------

    def finish_bank(self) -> None:
        ids: dict[str, int] = {}
        balance = {m.merchant_id: m.opening for m in self.merchants}
        names = {m.merchant_id: m for m in self.merchants}
        ordered = sorted(self.bank_pending, key=lambda x: (x[0], x[1], x[2]))
        for n, (mid, day, _, amount, (cp, desc, e2e)) in enumerate(ordered, 1):
            ids[mid] = ids.get(mid, 0) + 1
            balance[mid] += amount
            self.rows["data/bank_statement.csv"].append(
                [
                    f"BNK-{n:04d}",
                    mid,
                    names[mid].bank,
                    "",
                    day.isoformat(),
                    day.isoformat(),
                    str(amount),
                    str(balance[mid]),
                    cp,
                    desc,
                    f"BR-{n:04d}",
                    e2e,
                ]
            )

    def write(self, root: Path) -> None:
        """Write every file with a byte-order mark, as the package does, and the manifest."""
        self.finish_bank()
        self.rows["reference/root_causes.csv"] = [
            [code, str(exc), "n/a", stage, owner, name, definition, "Review the order"]
            for code, exc, stage, owner, name, definition in CATALOGUE
        ]
        self.rows["reference/chart_of_accounts.csv"] = [[c, n] for c, n in ACCOUNTS]
        policies: dict[tuple[str, str], Rate] = {}
        for m in self.merchants:
            for r in m.rates.values():
                policies.setdefault((r.provider, r.method), r)
        self.rows["reference/sla_policies.csv"] = [
            [p, mth, str(r.sla), str(r.cutoff), "1", "Invented rule text"]
            for (p, mth), r in sorted(policies.items())
        ]
        files: dict[str, dict[str, object]] = {}
        for name, header in COLUMNS.items():
            target = root / name
            target.parent.mkdir(parents=True, exist_ok=True)
            with target.open("w", encoding="utf-8-sig", newline="") as handle:
                writer = csv.writer(handle, lineterminator="\n")
                writer.writerow(header.split(","))
                writer.writerows(self.rows[name])
            raw = target.read_bytes()
            files[name] = {"rows": len(self.rows[name]), "md5": hashlib.md5(raw).hexdigest()}
        manifest = {
            "as_of": "2026-12-02",
            "timezone": "Asia/Ho_Chi_Minh",
            "order_cases": self.order_count,
            "files": files,
        }
        manifest_file = root / "data" / "_manifest.json"
        manifest_file.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
