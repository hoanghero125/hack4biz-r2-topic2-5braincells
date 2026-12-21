"""The revenue of the data period, bridged from the sales money received (F14), and the bank
credits that are not sales (F13).

The bridge starts from the money each order has received and ends at the gross revenue of the
period: the seller basis (list price less the shop's own discount) of every order whose sale still
stands. Every line is a figure the run already holds, split per order and added up:

- money received, money still on the way inside its window, the open amount owed and the amount
  held for a customer are the assessment's own figures, so together they are the entitlement and
  each equals its Analyze measure (`mra.core.measures`);
- the entitlement is then taken apart into the parts it was built from (`entitlement_parts`, which
  follows `entitlement.order_entitlement` branch by branch and is checked against it): the fees,
  commission and contract deduction of the contract row used, the shipping the seller bears, a
  late-delivery penalty, the platform subsidy and the buyer's shipping, and a refund;
- an order whose sale no longer stands (cancelled or returned) is taken out in one line.

Nothing here decides a cause, a window or a fee again. Money is whole-VND `int`. Everything takes
one merchant's scope and run.
"""

from collections.abc import Iterable, Mapping
from dataclasses import dataclass, replace
from datetime import date
from enum import StrEnum
from types import MappingProxyType

from mra.core.bank_lines import BankLineKind
from mra.core.calendar import local_time
from mra.core.entitlement import (
    PENALTY_LINE,
    MoneyLabel,
    order_entitlement,
    refunded_in_full,
    returned_not_refunded,
)
from mra.core.evidence import OrderEvidence, PaymentState, ProjectionKind
from mra.core.forecast import FeeBreakdown
from mra.core.measures import ExposurePart, exposure_part
from mra.core.params import OMS_LINKED_ORDER, RuleParams
from mra.core.pipeline import MerchantRun
from mra.core.records import BankLineId, Order, OrderId, SettlementId, SettlementLineId
from mra.core.scope import MerchantScope


class BridgeLine(StrEnum):
    """The lines of the bridge, in the order they are read. Each holds the signed amount it adds."""

    SALES_RECEIVED = "SALES_RECEIVED"
    PAYMENT_FEE = "PAYMENT_FEE"
    COMMISSION = "COMMISSION"
    CONTRACT_DEDUCTION = "CONTRACT_DEDUCTION"
    SELLER_SHIPPING = "SELLER_SHIPPING"
    LATE_DELIVERY_PENALTY = "LATE_DELIVERY_PENALTY"
    PLATFORM_SUBSIDY = "PLATFORM_SUBSIDY"
    BUYER_SHIPPING = "BUYER_SHIPPING"
    RETURNS_AND_CANCELLATIONS = "RETURNS_AND_CANCELLATIONS"
    ON_THE_WAY = "ON_THE_WAY"
    OPEN_OWED = "OPEN_OWED"
    OPEN_HELD = "OPEN_HELD"
    CASH_DAY_CONVENTION = "CASH_DAY_CONVENTION"
    NOT_ASSESSED = "NOT_ASSESSED"


_FEE_LINES = (BridgeLine.PAYMENT_FEE, BridgeLine.COMMISSION, BridgeLine.CONTRACT_DEDUCTION)
_EXPOSURE_LABEL = {
    ExposurePart.PROJECTED: MoneyLabel.PROJECTION,
    ExposurePart.ASSUMED_CARD_RAIL: MoneyLabel.ASSUMED_CARD_RAIL,
    ExposurePart.CONFLICTING_EVIDENCE: MoneyLabel.CONFLICTING_EVIDENCE,
    ExposurePart.REPORTING_CONVENTION: MoneyLabel.REPORTING_CONVENTION,
}


@dataclass(frozen=True, slots=True)
class EntitlementParts:
    """An order's own entitlement taken apart. `penalty_vnd` is the penalty line as on the payout
    (0 or negative); `labels` are the caveats of the fees (assumed card rail, projection)."""

    seller_basis_vnd: int
    platform_subsidy_vnd: int
    buyer_shipping_vnd: int
    payment_fee_vnd: int
    commission_vnd: int
    contract_deduction_vnd: int
    seller_shipping_vnd: int
    penalty_vnd: int
    refund_vnd: int
    labels: tuple[MoneyLabel, ...] = ()

    @property
    def total_vnd(self) -> int:
        return (
            self.seller_basis_vnd
            + self.platform_subsidy_vnd
            + self.buyer_shipping_vnd
            - self.payment_fee_vnd
            - self.commission_vnd
            - self.contract_deduction_vnd
            - self.seller_shipping_vnd
            + self.penalty_vnd
            - self.refund_vnd
        )


_NOTHING = EntitlementParts(0, 0, 0, 0, 0, 0, 0, 0, 0)


def _payable(order: Order) -> EntitlementParts:
    """The customer payable: seller basis less the platform subsidy plus the buyer's shipping."""
    return replace(
        _NOTHING,
        seller_basis_vnd=order.seller_basis_vnd,
        platform_subsidy_vnd=-order.discount_platform_vnd,
        buyer_shipping_vnd=order.shipping_customer_vnd,
    )


def _priced(order: Order, fees: FeeBreakdown, labels: tuple[MoneyLabel, ...]) -> EntitlementParts:
    """The contractual net of Appendix A (`forecast.net_under_contract`) with the fees given."""
    # The shipping the seller bears is shown as a component and read on its own; the net itself is
    # written once, in `forecast.net_under_contract`.
    seller_shipping = order.shipping_merchant_vnd
    return EntitlementParts(
        seller_basis_vnd=order.seller_basis_vnd,
        platform_subsidy_vnd=order.discount_platform_vnd,
        buyer_shipping_vnd=order.shipping_customer_vnd,
        payment_fee_vnd=fees.processing_fee_vnd,
        commission_vnd=fees.commission_vnd,
        contract_deduction_vnd=fees.payout_deduction_vnd,
        seller_shipping_vnd=seller_shipping,
        penalty_vnd=0,
        refund_vnd=0,
        labels=labels,
    )


def entitlement_parts(ev: OrderEvidence, p: RuleParams) -> EntitlementParts | None:
    """The parts of `order_entitlement(ev, p)`, branch by branch; `None` where it is `None`."""
    if ev.is_cancelled and not refunded_in_full(ev):
        return _NOTHING
    if ev.is_cash and ev.cash_day is None:
        return None
    if returned_not_refunded(ev):
        return _NOTHING
    oms_linked = any(fact.this_order_is_oms_linked for fact in ev.link_conflicts)
    if oms_linked and not ev.captures and ev.oms_says_paid:
        if p.mislinked_exposure_placement.value != OMS_LINKED_ORDER:
            raise ValueError("unsupported placement of a mis-linked payment")
        return _payable(ev.order)
    refund = ev.confirmed_refund_vnd if ev.is_returned or ev.is_cancelled else 0
    parts: EntitlementParts | None = None
    forecast = ev.forecast
    if forecast.contractual_net_vnd is not None:
        if forecast.fees is None:
            raise ValueError("a contractual net without its fees")
        assumed = (MoneyLabel.ASSUMED_CARD_RAIL,) if forecast.labels else ()
        parts = _priced(ev.order, forecast.fees, assumed)
    elif ev.is_cash:
        parts = _payable(ev.order)
    if parts is not None:
        if ev.delivered_after_promise is True:
            parts = replace(parts, penalty_vnd=ev.payout_line_totals.get(PENALTY_LINE, 0))
        return replace(parts, refund_vnd=refund)
    projection = ev.projection
    if projection is not None:
        if projection.fees is None:
            raise ValueError("a projection without its fees")
        labels = (MoneyLabel.ASSUMED_CARD_RAIL,) if projection.assumed_card_rail else ()
        if projection.kind not in (ProjectionKind.PARTIAL, ProjectionKind.TRANSFER):
            labels = (MoneyLabel.PROJECTION, *labels)
        return replace(_priced(ev.order, projection.fees, labels), refund_vnd=refund)
    if ev.payment_state in (PaymentState.NO_PAYMENT, PaymentState.FAILED_ONLY) and ev.oms_says_paid:
        return _payable(ev.order)
    return None


@dataclass(frozen=True, slots=True)
class OrderBridge:
    """One order's share of every line, and the caveats each non-zero share carries."""

    order_id: OrderId
    channel: str
    order_date: date
    standing: bool  # the sale still stands: neither cancelled nor returned
    lines: Mapping[BridgeLine, int]
    labels: Mapping[BridgeLine, tuple[MoneyLabel, ...]]

    @property
    def gross_vnd(self) -> int:
        return sum(self.lines.values())


def order_bridge(
    scope: MerchantScope, run: MerchantRun, order_id: OrderId, p: RuleParams
) -> OrderBridge:
    """The order's lines. They add up to its seller basis when its sale stands, else to 0."""
    a = run.assessments[order_id]
    ev = run.evidence[order_id]
    order = scope.orders[order_id]
    standing = not (ev.is_cancelled or ev.is_returned)
    lines = dict.fromkeys(BridgeLine, 0)
    labels: dict[BridgeLine, tuple[MoneyLabel, ...]] = {}
    if a.entitlement_vnd is None or a.money_received_vnd is None or a.exposure_vnd is None:
        if standing:
            lines[BridgeLine.NOT_ASSESSED] = order.seller_basis_vnd
            labels[BridgeLine.NOT_ASSESSED] = (MoneyLabel.NOT_YET_ASSESSED,)
        return _order_bridge(order, standing, lines, labels)
    parts = entitlement_parts(ev, p)
    position = order_entitlement(ev, p)
    if parts is None or position is None or parts.total_vnd != position[0]:
        raise ValueError(f"the entitlement of {order_id} does not come apart into its parts")
    received, exposure = a.money_received_vnd, a.exposure_vnd
    lines[BridgeLine.SALES_RECEIVED] = received
    lines[BridgeLine.ON_THE_WAY] = a.entitlement_vnd - received - exposure
    lines[BridgeLine.OPEN_OWED] = max(exposure, 0)
    lines[BridgeLine.OPEN_HELD] = min(exposure, 0)
    # The order that shows a short cash day is entitled to the whole day; its own sale is less.
    lines[BridgeLine.CASH_DAY_CONVENTION] = parts.total_vnd - a.entitlement_vnd
    lines[BridgeLine.PAYMENT_FEE] = parts.payment_fee_vnd
    lines[BridgeLine.COMMISSION] = parts.commission_vnd
    lines[BridgeLine.CONTRACT_DEDUCTION] = parts.contract_deduction_vnd
    lines[BridgeLine.SELLER_SHIPPING] = parts.seller_shipping_vnd
    lines[BridgeLine.LATE_DELIVERY_PENALTY] = -parts.penalty_vnd
    lines[BridgeLine.PLATFORM_SUBSIDY] = -parts.platform_subsidy_vnd
    lines[BridgeLine.BUYER_SHIPPING] = -parts.buyer_shipping_vnd
    if not standing:
        lines[BridgeLine.RETURNS_AND_CANCELLATIONS] = parts.refund_vnd - parts.seller_basis_vnd
    for line in _FEE_LINES:
        labels[line] = parts.labels
    part = _EXPOSURE_LABEL.get(exposure_part(a.labels))
    for line in (BridgeLine.ON_THE_WAY, BridgeLine.OPEN_OWED, BridgeLine.OPEN_HELD):
        labels[line] = () if part is None else (part,)
    if lines[BridgeLine.CASH_DAY_CONVENTION]:
        labels[BridgeLine.CASH_DAY_CONVENTION] = (MoneyLabel.REPORTING_CONVENTION,)
        labels[BridgeLine.SALES_RECEIVED] = (MoneyLabel.REPORTING_CONVENTION,)
    return _order_bridge(order, standing, lines, labels)


def _order_bridge(
    order: Order,
    standing: bool,
    lines: dict[BridgeLine, int],
    labels: dict[BridgeLine, tuple[MoneyLabel, ...]],
) -> OrderBridge:
    kept = {line: tags for line, tags in labels.items() if lines[line] != 0 and tags}
    return OrderBridge(
        order_id=order.order_id,
        channel=order.channel_code,
        order_date=local_time(order.order_time).date(),
        standing=standing,
        lines=MappingProxyType(lines),
        labels=MappingProxyType(kept),
    )


@dataclass(frozen=True, slots=True)
class RevenueBridge:
    """The bridge of a group of orders (a channel, or all of them)."""

    key: str  # channel code, or "ALL"
    orders: int
    standing_orders: int
    lines: Mapping[BridgeLine, int]  # every line, 0 included
    labels: Mapping[BridgeLine, tuple[MoneyLabel, ...]]  # every line, sorted, maybe empty

    @property
    def gross_vnd(self) -> int:
        return sum(self.lines.values())


def combine_bridges(key: str, items: Iterable[OrderBridge]) -> RevenueBridge:
    parts = list(items)
    return RevenueBridge(
        key=key,
        orders=len(parts),
        standing_orders=sum(1 for b in parts if b.standing),
        lines=MappingProxyType({line: sum(b.lines[line] for b in parts) for line in BridgeLine}),
        labels=MappingProxyType(
            {
                line: tuple(sorted({tag for b in parts for tag in b.labels.get(line, ())}))
                for line in BridgeLine
            }
        ),
    )


# --- bank credits (F13) --------------------------------------------------------------------------


class CreditKind(StrEnum):
    """A bank credit that is not sales money. Recorded and classified, never dropped."""

    OWNER_TOPUP = "OWNER_TOPUP"  # from the owner's own account: a top-up or a personal transfer
    BANK_INTEREST = "BANK_INTEREST"
    UNKNOWN_ORIGIN = "UNKNOWN_ORIGIN"  # a transfer no order is matched to
    UNATTRIBUTED_PAYOUT = "UNATTRIBUTED_PAYOUT"  # a payout credit whose reference several share


_NEEDS_VERIFICATION = (CreditKind.UNKNOWN_ORIGIN, CreditKind.UNATTRIBUTED_PAYOUT)


@dataclass(frozen=True, slots=True)
class NonSalesCredit:
    """One credit that is not sales money. `needs_verification` marks a credit whose origin is not
    known: it is flagged for a person to check and is never concluded to be a breach. `candidates`
    are the orders a transfer could belong to, when the matching found several."""

    statement_line_id: BankLineId
    kind: CreditKind
    amount_vnd: int
    booking_date: date
    needs_verification: bool
    candidates: tuple[OrderId, ...] = ()


class CreditToReceived(StrEnum):
    """The lines from the statement's sales credits to the sales money received order by order,
    in the order they are read. Each is a signed amount added to the sales credits."""

    CASH_AT_COUNTER = "CASH_AT_COUNTER"  # cash orders' money, which no payout carries to the bank
    REFUND_BATCHES = "REFUND_BATCHES"  # order lines of payouts with a negative net, debited
    CHARGEBACKS = "CHARGEBACKS"  # acquirer debits tied to an order, taken from its money
    COSTS_NETTED_IN_PAYOUTS = "COSTS_NETTED_IN_PAYOUTS"  # lines of a credited payout of no order
    PAYOUT_DIFFERENCES = "PAYOUT_DIFFERENCES"  # a credited payout against the sum of its lines
    NOT_RECONCILED_BY_LINE = "NOT_RECONCILED_BY_LINE"  # what the lines above leave


@dataclass(frozen=True, slots=True)
class BankCredits:
    """Every credit of the statement, split into sales money and the rest, and the lines from the
    sales credits to the sales money received (`reconciling`, one amount per `CreditToReceived`)."""

    total_credits_vnd: int
    sales_credits_vnd: int  # payouts linked to a payout, transfers matched to an order
    sales_credit_lines: int
    non_sales: tuple[NonSalesCredit, ...]  # by booking date, then statement line id
    reconciling: Mapping[CreditToReceived, int]

    @property
    def non_sales_vnd(self) -> int:
        return sum(c.amount_vnd for c in self.non_sales)


def _credit_kind(kind: BankLineKind, linked: bool) -> CreditKind | None:
    """`None` for sales money, else the kind of the credit, from the bank line's class."""
    if kind is BankLineKind.PAYOUT:
        return None if linked else CreditKind.UNATTRIBUTED_PAYOUT
    if kind is BankLineKind.OWNER_TOPUP:
        return CreditKind.OWNER_TOPUP
    if kind is BankLineKind.BANK_INTEREST:
        return CreditKind.BANK_INTEREST
    if kind is BankLineKind.CUSTOMER_TRANSFER and linked:
        return None
    return CreditKind.UNKNOWN_ORIGIN


def credits_to_received(
    scope: MerchantScope, run: MerchantRun, sales_credits_vnd: int
) -> Mapping[CreditToReceived, int]:
    """Why the statement's sales credits differ from the money received order by order (the
    measures' `received_vnd`), from the structured records only. A cash order's money stays at the
    counter. A non-cash order's money is the sum of its payout lines, its matched transfers and its
    acquirer debits: its lines of a payout with a negative net were debited, not credited; its
    debits are not credits; a credited payout also carries lines of no order (period costs and
    adjustments) and may differ from the sum of its lines. What these leave is the last line."""
    credited: dict[SettlementId, int] = {}
    debited: set[SettlementId] = set()
    for bank in run.bank_lines:
        if bank.kind is BankLineKind.PAYOUT and bank.settlement_id is not None:
            if bank.amount_vnd > 0:
                credited[bank.settlement_id] = credited.get(bank.settlement_id, 0) + bank.amount_vnd
            else:
                debited.add(bank.settlement_id)
    received = cash = chargebacks = 0
    order_lines: set[SettlementLineId] = set()
    for order_id, assessment in run.assessments.items():
        if assessment.money_received_vnd is None:
            continue
        received += assessment.money_received_vnd
        ev = run.evidence[order_id]
        if ev.is_cash:
            cash += assessment.money_received_vnd
            continue
        chargebacks += ev.bank_debit_vnd
        order_lines.update(line.line_id for line in ev.payout_lines)
    refunds = netted = 0
    batch: dict[SettlementId, int] = {}
    for line in scope.settlement_lines:
        batch[line.settlement_id] = batch.get(line.settlement_id, 0) + line.amount_vnd
        if line.line_id in order_lines:
            if line.settlement_id in debited and line.settlement_id not in credited:
                refunds += line.amount_vnd
        elif line.settlement_id in credited:
            netted -= line.amount_vnd
    differences = sum(batch.get(s, 0) - amount for s, amount in credited.items())
    known = {
        CreditToReceived.CASH_AT_COUNTER: cash,
        CreditToReceived.REFUND_BATCHES: refunds,
        CreditToReceived.CHARGEBACKS: chargebacks,
        CreditToReceived.COSTS_NETTED_IN_PAYOUTS: netted,
        CreditToReceived.PAYOUT_DIFFERENCES: differences,
    }
    left = received - sales_credits_vnd - sum(known.values())
    return MappingProxyType({**known, CreditToReceived.NOT_RECONCILED_BY_LINE: left})


def bank_credits(scope: MerchantScope, run: MerchantRun) -> BankCredits:
    """The merchant's credits as classified by the run (`bank_lines.classify_bank_lines`)."""
    total = sales = sales_lines = 0
    rest: list[NonSalesCredit] = []
    for line in run.bank_lines:
        if line.amount_vnd <= 0:
            continue
        total += line.amount_vnd
        linked = line.settlement_id is not None or line.order_id is not None
        kind = _credit_kind(line.kind, linked)
        if kind is None:
            sales += line.amount_vnd
            sales_lines += 1
            continue
        rest.append(
            NonSalesCredit(
                statement_line_id=line.statement_line_id,
                kind=kind,
                amount_vnd=line.amount_vnd,
                booking_date=line.booking_date,
                needs_verification=kind in _NEEDS_VERIFICATION,
                candidates=line.candidates,
            )
        )
    rest.sort(key=lambda c: (c.booking_date, c.statement_line_id))
    reconciling = credits_to_received(scope, run, sales)
    return BankCredits(total, sales, sales_lines, tuple(rest), reconciling)


# --- a merchant -----------------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class PeriodRevenue:
    """One merchant's period: from its first order's date to the cut-off date."""

    period_from: date | None  # None when the merchant has no order
    period_to: date
    by_channel: Mapping[str, RevenueBridge]  # keys in ascending order
    total: RevenueBridge
    orders: tuple[OrderBridge, ...]  # every order's share, by order date, then order id
    credits: BankCredits


def period_revenue(scope: MerchantScope, run: MerchantRun, p: RuleParams) -> PeriodRevenue:
    """The merchant's bridge per channel and for all channels, and its bank credits."""
    assert scope.merchant.merchant_id == run.merchant_id
    every = [order_bridge(scope, run, order_id, p) for order_id in sorted(run.assessments)]
    channels = sorted({b.channel for b in every})
    every.sort(key=lambda b: (b.order_date, b.order_id))
    first = min((local_time(o.order_time).date() for o in scope.orders.values()), default=None)
    return PeriodRevenue(
        period_from=first,
        period_to=p.cutoff_date.value,
        by_channel=MappingProxyType(
            {key: combine_bridges(key, (b for b in every if b.channel == key)) for key in channels}
        ),
        total=combine_bridges("ALL", every),
        orders=tuple(every),
        credits=bank_credits(scope, run),
    )
