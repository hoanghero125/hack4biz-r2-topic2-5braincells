"""The rules-only channel recommendation and the VPBank alternative (architecture 7).

Per merchant and listed collection channel, one verdict (keep, change provider, add, drop, not
enough data) is chosen from the rules that hold by a fixed precedence and a tie-break on structured
values. Re-pricing is exact: the orders are priced under the contract rows in force on the cut-off
date with `price_under_contract`. VPBank blocks re-price the orders the verdict leaves on each
transaction type at the published terms and rank only on contract or published figures.

Money is whole VND; no division of money, no float. A rate is a pair of integers compared by
cross-multiplication. No rule reads a description, the shape of an identifier or the order of
rows: every collection is sorted by structured keys before it is used.
"""

import hashlib
import json
from collections import Counter
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, fields, is_dataclass
from datetime import date, datetime, time
from enum import StrEnum
from functools import cmp_to_key
from types import MappingProxyType

from mra.core.calendar import local_time
from mra.core.credit_suggest import untied_credits
from mra.core.entitlement import MoneyLabel
from mra.core.forecast import INTERNATIONAL_RAIL, Label, price_under_contract
from mra.core.measures import (
    Credits,
    GroupMeasures,
    MeasureTotals,
    MerchantMeasures,
    Parts,
    combine,
    empty_totals,
    group_measures,
    order_provider,
    order_totals,
    ratio_bps,
)
from mra.core.money import pct
from mra.core.params import DEFAULT_CREDIT_PARAMS, CreditParams, RecommendParams, RuleParams
from mra.core.pipeline import MerchantRun
from mra.core.recommend_text import (
    RULE_SHORT_NAMES,
    Text,
    bps_text,
    direction_text,
    join,
    render,
    vnd_text,
)
from mra.core.records import PACKAGE_TZ, ContractRow, MerchantId, Order, OrderId
from mra.core.scope import MerchantScope
from mra.core.sizing import DifferenceType
from mra.core.vpbank import (
    CoveredType,
    Fit,
    ServiceRow,
    Status,
    Term,
    TermType,
    VpbankReference,
    service_row,
    weakest,
)

RECOMMEND_VERSION = "recommend-2"
MERCHANT_LEVEL = "ALL"  # the channel of a merchant-level verdict
SHORT_CAUSE = "PARTIAL_PAYMENT"  # of the reference causes, the one worded "paid in part"

__all__ = ["Text"]


class VerdictKind(StrEnum):
    KEEP = "KEEP"
    CHANGE_PROVIDER = "CHANGE_PROVIDER"
    ADD = "ADD"
    DROP = "DROP"
    NOT_ENOUGH_DATA = "NOT_ENOUGH_DATA"


class Rule(StrEnum):
    NOT_ENOUGH_DATA_LOW_VOLUME = "NOT_ENOUGH_DATA_LOW_VOLUME"
    DROP_SMALL_AND_COSTLY = "DROP_SMALL_AND_COSTLY"
    CHANGE_PROVIDER_COD_TO_PREPAID = "CHANGE_PROVIDER_COD_TO_PREPAID"
    ADD_PREPAID_AT_CHECKOUT = "ADD_PREPAID_AT_CHECKOUT"
    CHANGE_PROVIDER_FEWER_EXCEPTIONS = "CHANGE_PROVIDER_FEWER_EXCEPTIONS"
    ADD_ORDER_REFERENCE_QR = "ADD_ORDER_REFERENCE_QR"
    CHANGE_PROVIDER_CHEAPER_RAIL = "CHANGE_PROVIDER_CHEAPER_RAIL"
    KEEP_SOUND = "KEEP_SOUND"
    KEEP_NO_SUPPORTED_ALTERNATIVE = "KEEP_NO_SUPPORTED_ALTERNATIVE"
    ADD_SEPARATE_BUSINESS_ACCOUNT = "ADD_SEPARATE_BUSINESS_ACCOUNT"
    ADD_PER_ORDER_QR_FOR_UNTIED_CREDITS = "ADD_PER_ORDER_QR_FOR_UNTIED_CREDITS"


RULE_KIND: Mapping[Rule, VerdictKind] = MappingProxyType(
    {
        Rule.NOT_ENOUGH_DATA_LOW_VOLUME: VerdictKind.NOT_ENOUGH_DATA,
        Rule.DROP_SMALL_AND_COSTLY: VerdictKind.DROP,
        Rule.CHANGE_PROVIDER_COD_TO_PREPAID: VerdictKind.CHANGE_PROVIDER,
        Rule.ADD_PREPAID_AT_CHECKOUT: VerdictKind.ADD,
        Rule.CHANGE_PROVIDER_FEWER_EXCEPTIONS: VerdictKind.CHANGE_PROVIDER,
        Rule.ADD_ORDER_REFERENCE_QR: VerdictKind.ADD,
        Rule.CHANGE_PROVIDER_CHEAPER_RAIL: VerdictKind.CHANGE_PROVIDER,
        Rule.KEEP_SOUND: VerdictKind.KEEP,
        Rule.KEEP_NO_SUPPORTED_ALTERNATIVE: VerdictKind.KEEP,
        Rule.ADD_SEPARATE_BUSINESS_ACCOUNT: VerdictKind.ADD,
        Rule.ADD_PER_ORDER_QR_FOR_UNTIED_CREDITS: VerdictKind.ADD,
    }
)


class AddMethod(StrEnum):
    PREPAID_AT_CHECKOUT = "PREPAID_AT_CHECKOUT"
    DYNAMIC_QR_PER_ORDER = "DYNAMIC_QR_PER_ORDER"
    SEPARATE_BUSINESS_ACCOUNT = "SEPARATE_BUSINESS_ACCOUNT"


class Ranking(StrEnum):
    VPBANK_CHEAPER = "VPBANK_CHEAPER"
    VPBANK_COSTLIER = "VPBANK_COSTLIER"
    NOT_DECIDED = "NOT_DECIDED"
    NOT_RANKED = "NOT_RANKED"


class NotRankedReason(StrEnum):
    NOT_DIRECT = "NOT_DIRECT"
    NOT_ALL_PRICED = "NOT_ALL_PRICED"
    RESTS_ON_ASSUMPTION = "RESTS_ON_ASSUMPTION"
    LOW_VOLUME = "LOW_VOLUME"
    MONTHLY_FEES_NOT_COMPUTED = "MONTHLY_FEES_NOT_COMPUTED"


class FigureCode(StrEnum):
    SETTLED_ORDERS = "SETTLED_ORDERS"
    SHARE_OF_GROSS_SALES = "SHARE_OF_GROSS_SALES"
    TOTAL_DEDUCTION_RATE = "TOTAL_DEDUCTION_RATE"
    CONTRACT_FEE_RATE = "CONTRACT_FEE_RATE"
    ON_TIME_RATE = "ON_TIME_RATE"
    MEDIAN_DAYS_TO_CASH = "MEDIAN_DAYS_TO_CASH"
    MONEY_NOT_RIGHT_RATE = "MONEY_NOT_RIGHT_RATE"
    ATTRIBUTABLE_EXCEPTIONS = "ATTRIBUTABLE_EXCEPTIONS"
    OPEN_OWED = "OPEN_OWED"
    OPEN_HELD = "OPEN_HELD"
    COD_SHARE = "COD_SHARE"
    COD_SAMPLE = "COD_SAMPLE"
    COD_PAID_LATE = "COD_PAID_LATE"
    COD_UNREMITTED = "COD_UNREMITTED"
    COD_OWED = "COD_OWED"
    COD_PRICED = "COD_PRICED"
    COD_NOT_PRICED = "COD_NOT_PRICED"
    CURRENT_CONTRACT_COST = "CURRENT_CONTRACT_COST"
    ALTERNATIVE_CONTRACT_COST = "ALTERNATIVE_CONTRACT_COST"
    FEE_CHANGE = "FEE_CHANGE"
    ALTERNATIVE_SETTLED_ORDERS = "ALTERNATIVE_SETTLED_ORDERS"
    SLA_CURRENT = "SLA_CURRENT"
    SLA_ALTERNATIVE = "SLA_ALTERNATIVE"
    ALTERNATIVE_EXCEPTIONS = "ALTERNATIVE_EXCEPTIONS"
    UNAPPLIED_ORDERS = "UNAPPLIED_ORDERS"
    SHORT_ORDERS = "SHORT_ORDERS"
    REFERENCE_AMOUNT = "REFERENCE_AMOUNT"
    BUYER_ACCEPTANCE = "BUYER_ACCEPTANCE"
    OWNER_TOPUPS = "OWNER_TOPUPS"
    OTHER_UNEXPLAINED_CREDITS = "OTHER_UNEXPLAINED_CREDITS"
    UNTIED_CREDITS = "UNTIED_CREDITS"
    UNTIED_CREDITS_AMOUNT = "UNTIED_CREDITS_AMOUNT"
    TOP_CHOICE_COST = "TOP_CHOICE_COST"
    VPBANK_RATE = "VPBANK_RATE"
    VPBANK_PER_TRANSACTION_FEE = "VPBANK_PER_TRANSACTION_FEE"
    VPBANK_MONTHLY_FEE_TERM = "VPBANK_MONTHLY_FEE_TERM"
    VPBANK_FEES = "VPBANK_FEES"
    VPBANK_MONTHLY_FEES = "VPBANK_MONTHLY_FEES"
    VPBANK_DIFFERENCE = "VPBANK_DIFFERENCE"
    VPBANK_NOT_PRICED = "VPBANK_NOT_PRICED"
    CONTRACT_SETTLEMENT_DAYS = "CONTRACT_SETTLEMENT_DAYS"
    VPBANK_SETTLEMENT_TIME = "VPBANK_SETTLEMENT_TIME"
    VPBANK_RECONCILIATION_DATA = "VPBANK_RECONCILIATION_DATA"
    VPBANK_ELIGIBILITY = "VPBANK_ELIGIBILITY"


@dataclass(frozen=True, slots=True)
class SourceRef:
    title: str | None
    url: str | None
    effective_date: date | None
    retrieved_on: date | None


@dataclass(frozen=True, slots=True)
class Fig:
    """One figure with the status it rests on. A range is `vnd` and `vnd_high` (or `bps` and
    `bps_high`), the low and the high; there is no midpoint."""

    code: FigureCode
    status: Status
    vnd: int | None = None
    vnd_high: int | None = None
    bps: int | None = None
    bps_high: int | None = None
    count: int | None = None
    business_days: int | None = None
    half_days: int | None = None  # twice the median days to cash, as the measures keep it
    ratio: tuple[int, int] | None = None  # (numerator, denominator) of a rate
    labels: tuple[MoneyLabel, ...] = ()
    excludes_vat: bool = False
    priced_on: tuple[str, ...] = ()  # providers whose contract rows priced a cost
    term_id: str | None = None
    product_text: str | None = None
    source: SourceRef | None = None


@dataclass(frozen=True, slots=True)
class ProviderFact:
    provider: str
    method: str | None
    totals: MeasureTotals  # the (channel, provider) cell
    provider_settled_orders: int  # merchant-wide
    attributable_orders: int
    attributable_owed_vnd: int  # on this channel
    counterparty_risk: bool  # the method is a carrier's
    orders_per_payout: tuple[int, int] | None  # (provider orders merchant-wide, payouts)
    settled_order_ids: tuple[OrderId, ...]  # sorted


@dataclass(frozen=True, slots=True)
class ChannelSheet:
    channel: str
    totals: MeasureTotals
    measures: GroupMeasures
    gross_sales_vnd: int
    share_bps: int | None  # share of the merchant's gross sales
    cod_gross_sales_vnd: int
    cod_sample: int  # COD orders paid + unpaid past grace, all carriers of the channel
    providers: tuple[ProviderFact, ...]  # sorted by provider code
    unapplied_orders: int
    short_orders: int
    reference_vnd: int


@dataclass(frozen=True, slots=True)
class FactSheet:
    merchant_id: MerchantId
    channels: tuple[ChannelSheet, ...]  # listed channels, by code
    credits: Credits
    by_provider: Mapping[str, MeasureTotals]
    period: tuple[date, date]  # first order local date, cut-off date
    untied_credits: int = 0  # customer credits no order is tied to
    untied_credits_vnd: int = 0


@dataclass(frozen=True, slots=True)
class Candidate:
    rule: Rule
    channel: str
    provider: str | None = None
    alternative: str | None = None
    moved_providers: tuple[str, ...] = ()
    add_method: AddMethod | None = None
    money_at_stake_vnd: int = 0
    alt_not_right: tuple[int, int] | None = None  # (due - money matched, due) of the alternative
    alt_sla: int = 0
    evidence: tuple[Fig, ...] = ()
    clauses: tuple[str, ...] = ()  # the clause ids of the reason, in order


@dataclass(frozen=True, slots=True)
class Block:
    service: str
    fit: Fit
    covers: CoveredType
    figures: tuple[Fig, ...]
    ranking: Ranking
    not_ranked: tuple[NotRankedReason, ...]
    better_if: Text


@dataclass(frozen=True, slots=True)
class Verdict:
    channel: str
    chosen: Candidate
    candidates: tuple[Candidate, ...]  # every candidate that holds, in precedence order
    decided_by_code: bool  # the last tie-break step chose
    reason: Text
    blocks: tuple[Block, ...]


@dataclass(frozen=True, slots=True)
class MerchantRecommendation:
    merchant_id: MerchantId
    verdicts: tuple[Verdict, ...]
    merchant_verdicts: tuple[Verdict, ...]
    input_hash: str
    as_of: datetime


class IncompleteRecommendation(Exception):
    """The recommendation does not hold exactly one verdict per listed channel."""


# --- small helpers ---------------------------------------------------------------------------


def _canonical(value: object) -> object:
    """A form of a parameter value that does not depend on set ordering."""
    if is_dataclass(value) and not isinstance(value, type):
        return tuple((f.name, _canonical(getattr(value, f.name))) for f in fields(value))
    if isinstance(value, frozenset | set):
        return tuple(sorted(_canonical(v) for v in value))  # type: ignore[type-var]
    if isinstance(value, tuple):
        return tuple(_canonical(v) for v in value)
    return value


def _fig(code: FigureCode, **values: object) -> Fig:
    """A figure computed from the merchant's records and contracts."""
    return Fig(code=code, status=Status.CONTRACT, **values)  # type: ignore[arg-type]


def _figure_of(evidence: Sequence[Fig], code: FigureCode) -> Fig | None:
    return next((f for f in evidence if f.code is code), None)


def _need(evidence: Sequence[Fig], code: FigureCode) -> Fig:
    found = _figure_of(evidence, code)
    if found is None:
        raise IncompleteRecommendation(f"the evidence has no {code} figure")
    return found


def _count(fig: Fig | None) -> int:
    return 0 if fig is None or fig.count is None else fig.count


def _vnd(fig: Fig | None) -> int:
    return 0 if fig is None or fig.vnd is None else fig.vnd


def _cmp(a: int, b: int) -> int:
    return (a > b) - (a < b)


def _rate_cmp(a: tuple[int, int] | None, b: tuple[int, int] | None) -> int:
    """Two rates (numerator, denominator) compared exactly: a/b < c/d exactly when a*d < c*b."""
    x = a if a is not None and a[1] > 0 else (0, 1)
    y = b if b is not None and b[1] > 0 else (0, 1)
    return _cmp(x[0] * y[1], y[0] * x[1])


def _parts_labels(parts: Parts) -> tuple[MoneyLabel, ...]:
    out: list[MoneyLabel] = []
    if parts.assumed_card_rail_vnd:
        out.append(MoneyLabel.ASSUMED_CARD_RAIL)
    if parts.projected_vnd:
        out.append(MoneyLabel.PROJECTION)
    if parts.conflicting_evidence_vnd:
        out.append(MoneyLabel.CONFLICTING_EVIDENCE)
    if parts.reporting_convention_vnd:
        out.append(MoneyLabel.REPORTING_CONVENTION)
    return tuple(out)


def _gross_of(order: Order) -> int:
    """The order's gross sales: seller basis, platform subsidy and shipping paid by the buyer."""
    return order.seller_basis_vnd + order.discount_platform_vnd + order.shipping_customer_vnd


def _fees(order: Order, row: ContractRow) -> int:
    fees = price_under_contract(order, row)
    return fees.processing_fee_vnd + fees.commission_vnd + fees.payout_deduction_vnd


def _methods(scope: MerchantScope) -> dict[str, str]:
    """The method of each provider the contracts name (the first in code order if several)."""
    out: dict[str, str] = {}
    for row in sorted(scope.contracts, key=lambda c: (c.provider_code, c.method_code)):
        out.setdefault(row.provider_code, row.method_code)
    return out


def _listed_channels(scope: MerchantScope) -> list[str]:
    return sorted(set(scope.merchant.channels) | {o.channel_code for o in scope.orders.values()})


def rows_in_force(scope: MerchantScope, provider: str, day: date) -> tuple[ContractRow, ...]:
    """The merchant's contract rows of a provider in force on a day, in a fixed order."""
    rows = [
        c
        for c in scope.contracts
        if c.merchant_id == scope.merchant.merchant_id
        and c.provider_code == provider
        and c.effective_from <= day
        and (c.effective_to is None or day <= c.effective_to)
    ]
    return tuple(
        sorted(
            rows,
            key=lambda c: (
                c.rail_code,
                c.method_code,
                c.effective_from,
                c.percent_bps,
                c.fixed_fee_vnd,
                c.contract_id,
            ),
        )
    )


def row_for_unknown_rail(
    scope: MerchantScope, provider: str, day: date
) -> tuple[ContractRow | None, bool]:
    """The row that prices an order with no known rail, and whether the rail is assumed. One row
    in force: it. Two rows of which exactly one is international: the other, the domestic row,
    with the assumed-rail label (the forecast's own convention). Otherwise none."""
    rows = rows_in_force(scope, provider, day)
    if len(rows) == 1:
        return rows[0], False
    if len(rows) == 2 and sum(r.rail_code == INTERNATIONAL_RAIL for r in rows) == 1:
        return next(r for r in rows if r.rail_code != INTERNATIONAL_RAIL), True
    return None, False


def _covered_of(method: str | None, p: RuleParams) -> CoveredType | None:
    """The covered type of a payment method; cash and an unknown method have none."""
    if method is None:
        return None
    if method in p.escrow_methods.value:
        return CoveredType.ESCROW
    if method in p.carrier_methods.value:
        return CoveredType.COD
    try:
        return CoveredType(method)
    except ValueError:
        return None


def _group_of(r: RecommendParams, method: str | None) -> str | None:
    for name, methods in r.comparable_rail_groups.value:
        if method in methods:
            return name
    return None


# --- the fact sheet ----------------------------------------------------------------------------


def fact_sheet(
    scope: MerchantScope,
    run: MerchantRun,
    m: MerchantMeasures,
    p: RuleParams,
    r: RecommendParams,
) -> FactSheet:
    carrier = p.carrier_methods.value
    method_of = _methods(scope)
    payouts = Counter(s.provider_code for s in scope.settlements.values())
    attributable_causes = set(r.provider_attributable_causes.value)
    reference_causes = set(r.reference_causes.value)
    cell_totals: dict[tuple[str, str], list[MeasureTotals]] = {}
    cell_settled: dict[tuple[str, str], list[OrderId]] = {}
    cell_attributable: Counter[tuple[str, str]] = Counter()
    cell_owed: Counter[tuple[str, str]] = Counter()
    cell_gross: Counter[tuple[str, str]] = Counter()
    unapplied: Counter[str] = Counter()
    short: Counter[str] = Counter()
    reference_vnd: Counter[str] = Counter()
    first_day: date | None = None
    for order_id in sorted(run.assessments):
        evidence = run.evidence[order_id]
        order = evidence.order
        assessment = run.assessments[order_id]
        key = (order.channel_code, order_provider(scope, evidence))
        totals = order_totals(scope, run, order_id, p)
        cell_totals.setdefault(key, []).append(totals)
        if totals.settled_orders:
            cell_settled.setdefault(key, []).append(order_id)
        if assessment.difference_type is not DifferenceType.NOT_ASSESSED:
            cell_gross[key] += _gross_of(order)
        if assessment.primary in attributable_causes:
            cell_attributable[key] += 1
            cell_owed[key] += max(assessment.exposure_vnd or 0, 0)
        if assessment.primary in reference_causes:
            if assessment.primary == SHORT_CAUSE:
                short[order.channel_code] += 1  # the wording of the reason only
            else:
                unapplied[order.channel_code] += 1
            reference_vnd[order.channel_code] += abs(assessment.exposure_vnd or 0)
        day = local_time(order.order_time).date()
        first_day = day if first_day is None or day < first_day else first_day

    channels: list[ChannelSheet] = []
    merchant_gross = sum(cell_gross.values())
    for channel in _listed_channels(scope):
        channel_totals = m.by_channel.get(channel)
        if channel_totals is None:
            channel_totals = empty_totals(p)
        providers: list[ProviderFact] = []
        for provider in sorted(prov for (ch, prov) in cell_totals if ch == channel):
            key = (channel, provider)
            overall = m.by_provider.get(provider)
            paid_out = payouts[provider]
            providers.append(
                ProviderFact(
                    provider=provider,
                    method=method_of.get(provider),
                    totals=combine(cell_totals[key], p),
                    provider_settled_orders=0 if overall is None else overall.settled_orders,
                    attributable_orders=cell_attributable[key],
                    attributable_owed_vnd=cell_owed[key],
                    counterparty_risk=method_of.get(provider) in carrier,
                    orders_per_payout=(
                        (overall.orders, paid_out) if overall is not None and paid_out else None
                    ),
                    settled_order_ids=tuple(sorted(cell_settled.get(key, ()))),
                )
            )
        gross = sum(cell_gross[(channel, pf.provider)] for pf in providers)
        pool = [pf for pf in providers if pf.method in carrier]
        channels.append(
            ChannelSheet(
                channel=channel,
                totals=channel_totals,
                measures=group_measures(channel, channel_totals, p),
                gross_sales_vnd=gross,
                share_bps=ratio_bps(gross, merchant_gross),
                cod_gross_sales_vnd=sum(cell_gross[(channel, pf.provider)] for pf in pool),
                cod_sample=sum(pf.totals.paid_orders + pf.totals.unpaid_past_grace for pf in pool),
                providers=tuple(providers),
                unapplied_orders=unapplied[channel],
                short_orders=short[channel],
                reference_vnd=reference_vnd[channel],
            )
        )
    cutoff = p.cutoff_date.value
    untied = untied_credits(run.bank_lines)
    return FactSheet(
        merchant_id=scope.merchant.merchant_id,
        channels=tuple(channels),
        credits=m.credits,
        by_provider=m.by_provider,
        period=(first_day if first_day is not None else cutoff, cutoff),
        untied_credits=len(untied),
        untied_credits_vnd=sum(c.amount_vnd for c in untied),
    )


# --- the candidates ------------------------------------------------------------------------------


def _channel_evidence(sheet: ChannelSheet, fs: FactSheet) -> tuple[Fig, ...]:
    totals, g = sheet.totals, sheet.measures
    not_right = totals.due_orders - totals.money_matched_orders
    figures = [
        _fig(FigureCode.SETTLED_ORDERS, count=totals.settled_orders),
        _fig(
            FigureCode.SHARE_OF_GROSS_SALES,
            bps=sheet.share_bps,
            ratio=(sheet.gross_sales_vnd, sum(c.gross_sales_vnd for c in fs.channels)),
        ),
        _fig(
            FigureCode.TOTAL_DEDUCTION_RATE,
            bps=g.total_deduction_rate.bps,
            ratio=(g.total_deduction_rate.numerator, g.total_deduction_rate.denominator),
        ),
        _fig(
            FigureCode.CONTRACT_FEE_RATE,
            bps=g.contract_fee.bps,
            ratio=(g.contract_fee.numerator, g.contract_fee.denominator),
            labels=(MoneyLabel.ASSUMED_CARD_RAIL,) if g.contract_fee_assumed_card_rail else (),
        ),
        _fig(
            FigureCode.ON_TIME_RATE,
            bps=g.on_time.bps,
            ratio=(g.on_time.numerator, g.on_time.denominator),
        ),
    ]
    if g.median_half_days is not None:
        figures.append(_fig(FigureCode.MEDIAN_DAYS_TO_CASH, half_days=g.median_half_days))
    figures += [
        _fig(
            FigureCode.MONEY_NOT_RIGHT_RATE,
            bps=ratio_bps(not_right, totals.due_orders),
            ratio=(not_right, totals.due_orders),
        ),
        _fig(
            FigureCode.ATTRIBUTABLE_EXCEPTIONS,
            count=sum(pf.attributable_orders for pf in sheet.providers),
            vnd=sum(pf.attributable_owed_vnd for pf in sheet.providers),
        ),
        _fig(FigureCode.OPEN_OWED, vnd=totals.owed.total_vnd, labels=_parts_labels(totals.owed)),
        _fig(FigureCode.OPEN_HELD, vnd=totals.held.total_vnd, labels=_parts_labels(totals.held)),
    ]
    return tuple(figures)


_BUYER_ACCEPTANCE = Fig(code=FigureCode.BUYER_ACCEPTANCE, status=Status.ASSUMPTION)


@dataclass(frozen=True, slots=True)
class _Pair:
    """The orders of provider p on a channel re-priced under the row of provider q."""

    provider: str
    alternative: str
    orders: int
    payable_vnd: int
    current_vnd: int
    alternative_vnd: int
    provider_settled: int  # merchant-wide
    alternative_settled: int
    sla_current: int
    sla_alternative: int

    @property
    def saving_vnd(self) -> int:
        return self.current_vnd - self.alternative_vnd

    @property
    def saving_bps(self) -> int:
        return ratio_bps(self.saving_vnd, self.payable_vnd) or 0


def _pairs(
    scope: MerchantScope, fs: FactSheet, sheet: ChannelSheet, p: RuleParams, r: RecommendParams
) -> list[_Pair]:
    """Every comparable pair on the channel, at any volume: p a provider with a settled order on
    the channel and exactly one row in force at the cut-off, q another provider of the same rail
    group with exactly one row in force."""
    cutoff = p.cutoff_date.value
    method_of = _methods(scope)
    out: list[_Pair] = []
    for pf in sheet.providers:
        group = _group_of(r, pf.method)
        own_rows = rows_in_force(scope, pf.provider, cutoff)
        if group is None or not pf.settled_order_ids or len(own_rows) != 1:
            continue
        orders = [scope.orders[i] for i in pf.settled_order_ids]
        current = sum(_fees(o, own_rows[0]) for o in orders)
        payable = sum(o.customer_payable_vnd for o in orders)
        for q in sorted(method_of):
            if q == pf.provider or _group_of(r, method_of[q]) != group:
                continue
            q_rows = rows_in_force(scope, q, cutoff)
            if len(q_rows) != 1:
                continue
            overall = fs.by_provider.get(q)
            out.append(
                _Pair(
                    provider=pf.provider,
                    alternative=q,
                    orders=len(orders),
                    payable_vnd=payable,
                    current_vnd=current,
                    alternative_vnd=sum(_fees(o, q_rows[0]) for o in orders),
                    provider_settled=pf.provider_settled_orders,
                    alternative_settled=0 if overall is None else overall.settled_orders,
                    sla_current=own_rows[0].sla_business_days,
                    sla_alternative=q_rows[0].sla_business_days,
                )
            )
    return out


def _not_right(fs: FactSheet, provider: str) -> tuple[int, int] | None:
    totals = fs.by_provider.get(provider)
    if totals is None:
        return None
    return (totals.due_orders - totals.money_matched_orders, totals.due_orders)


def _merchant_attributable(fs: FactSheet, provider: str) -> int:
    return sum(
        pf.attributable_orders
        for sheet in fs.channels
        for pf in sheet.providers
        if pf.provider == provider
    )


def _move_evidence(pair: _Pair) -> tuple[Fig, ...]:
    change = pair.alternative_vnd - pair.current_vnd
    return (
        _fig(FigureCode.CURRENT_CONTRACT_COST, vnd=pair.current_vnd, count=pair.orders),
        _fig(FigureCode.ALTERNATIVE_CONTRACT_COST, vnd=pair.alternative_vnd, count=pair.orders),
        _fig(
            FigureCode.FEE_CHANGE,
            vnd=change,
            count=pair.orders,
            bps=ratio_bps(change, pair.payable_vnd),
            ratio=(change, pair.payable_vnd),
        ),
        _fig(FigureCode.SLA_CURRENT, business_days=pair.sla_current),
        _fig(FigureCode.SLA_ALTERNATIVE, business_days=pair.sla_alternative),
        _fig(FigureCode.ALTERNATIVE_SETTLED_ORDERS, count=pair.alternative_settled),
    )


def candidates(
    scope: MerchantScope,
    run: MerchantRun,
    fs: FactSheet,
    sheet: ChannelSheet,
    p: RuleParams,
    r: RecommendParams,
) -> tuple[Candidate, ...]:
    """Every rule that holds for a channel. Below the minimum sample only the not-enough-data rule
    is evaluated; the keep rules make the answer total."""
    minimum = p.measure_min_sample_orders.value
    cutoff = p.cutoff_date.value
    base = _channel_evidence(sheet, fs)
    totals, g = sheet.totals, sheet.measures
    if totals.settled_orders < minimum:
        return (
            Candidate(
                rule=Rule.NOT_ENOUGH_DATA_LOW_VOLUME,
                channel=sheet.channel,
                evidence=base,
            ),
        )
    found: list[Candidate] = []

    # Drop: a small and costly channel.
    not_right = totals.due_orders - totals.money_matched_orders
    deduction = g.total_deduction_rate.bps
    if (
        sheet.share_bps is not None
        and sheet.share_bps < r.drop_share_max_bps.value
        and (
            (deduction is not None and deduction > r.drop_deduction_min_bps.value)
            or (ratio_bps(not_right, totals.due_orders) or 0) > r.drop_money_not_right_min_bps.value
        )
    ):
        found.append(
            Candidate(
                rule=Rule.DROP_SMALL_AND_COSTLY,
                channel=sheet.channel,
                money_at_stake_vnd=totals.earned.total_vnd,
                evidence=base,
            )
        )

    # Cash on delivery: the carriers of the channel are one pool.
    found.extend(_cod_candidates(scope, fs, sheet, base, p, r))

    # A QR code per order.
    if sheet.unapplied_orders + sheet.short_orders >= r.reference_min_orders.value:
        clauses = tuple(
            clause
            for clause, n in (("UNAPPLIED", sheet.unapplied_orders), ("SHORT", sheet.short_orders))
            if n > 0
        )
        found.append(
            Candidate(
                rule=Rule.ADD_ORDER_REFERENCE_QR,
                channel=sheet.channel,
                add_method=AddMethod.DYNAMIC_QR_PER_ORDER,
                money_at_stake_vnd=sheet.reference_vnd,
                evidence=(
                    *base,
                    _fig(FigureCode.UNAPPLIED_ORDERS, count=sheet.unapplied_orders),
                    _fig(FigureCode.SHORT_ORDERS, count=sheet.short_orders),
                    _fig(FigureCode.REFERENCE_AMOUNT, vnd=sheet.reference_vnd),
                    _BUYER_ACCEPTANCE,
                ),
                clauses=clauses,
            )
        )

    # Change of provider within one group of rails.
    pairs = _pairs(scope, fs, sheet, p, r)
    by_provider = {pf.provider: pf for pf in sheet.providers}
    for pair in pairs:
        if pair.provider_settled < minimum or pair.alternative_settled < minimum:
            continue
        q_rows = rows_in_force(scope, pair.alternative, cutoff)
        sla = ("SLA_CHANGES",) if pair.sla_current != pair.sla_alternative else ()
        not_right_q = _not_right(fs, pair.alternative)
        if pair.saving_bps > r.change_saving_min_bps.value:
            found.append(
                Candidate(
                    rule=Rule.CHANGE_PROVIDER_CHEAPER_RAIL,
                    channel=sheet.channel,
                    provider=pair.provider,
                    alternative=pair.alternative,
                    money_at_stake_vnd=pair.saving_vnd,
                    alt_not_right=not_right_q,
                    alt_sla=q_rows[0].sla_business_days,
                    evidence=(
                        *base,
                        *_move_evidence(pair),
                        _fig(
                            FigureCode.ALTERNATIVE_EXCEPTIONS,
                            count=_merchant_attributable(fs, pair.alternative),
                        ),
                        _BUYER_ACCEPTANCE,
                    ),
                    clauses=sla,
                )
            )
        pf = by_provider[pair.provider]
        if (
            pf.attributable_orders >= r.fewer_exceptions_min_orders.value
            and _merchant_attributable(fs, pair.alternative) == 0
        ):
            found.append(
                Candidate(
                    rule=Rule.CHANGE_PROVIDER_FEWER_EXCEPTIONS,
                    channel=sheet.channel,
                    provider=pair.provider,
                    alternative=pair.alternative,
                    money_at_stake_vnd=pf.attributable_owed_vnd,
                    alt_not_right=not_right_q,
                    alt_sla=q_rows[0].sla_business_days,
                    evidence=(
                        *base,
                        *_move_evidence(pair),
                        _fig(FigureCode.ALTERNATIVE_EXCEPTIONS, count=0),
                        _BUYER_ACCEPTANCE,
                    ),
                    clauses=(*(("OWED",) if pf.attributable_owed_vnd > 0 else ()), *sla),
                )
            )

    # Keep: sound, or kept because nothing supported was found.
    attributable = sum(pf.attributable_orders for pf in sheet.providers)
    on_time = g.on_time.bps
    on_time_ok = on_time is not None and on_time >= r.keep_on_time_min_bps.value
    cheaper_any = [x for x in pairs if x.saving_bps > r.change_saving_min_bps.value]
    if attributable == 0 and on_time_ok and not cheaper_any:
        found.append(Candidate(rule=Rule.KEEP_SOUND, channel=sheet.channel, evidence=base))
    else:
        clauses_keep: list[str] = []
        if attributable > 0:
            clauses_keep.append("EXCEPTIONS")
        if on_time is not None and on_time < r.keep_on_time_min_bps.value:
            clauses_keep.append("LATE")
        held_back = _held_back_pair(pairs, minimum, r)
        if held_back is not None:
            clauses_keep.append(
                "CHEAPER_CURRENT_FEW"
                if held_back.provider_settled < minimum
                else "CHEAPER_ALTERNATIVE_FEW"
            )
        found.append(
            Candidate(
                rule=Rule.KEEP_NO_SUPPORTED_ALTERNATIVE,
                channel=sheet.channel,
                evidence=base,
                clauses=tuple(clauses_keep),
            )
        )
    return tuple(found)


def _held_back_pair(pairs: Sequence[_Pair], minimum: int, r: RecommendParams) -> _Pair | None:
    """The pair a keep verdict quotes: a cheaper pair that volume holds back, the one with the
    largest saving in bps, then in VND, then the lower provider code (display only)."""
    over = [
        x
        for x in pairs
        if x.saving_bps > r.change_saving_min_bps.value
        and not (x.provider_settled >= minimum and x.alternative_settled >= minimum)
    ]
    if not over:
        return None
    return sorted(over, key=lambda x: (-x.saving_bps, -x.saving_vnd, x.provider, x.alternative))[0]


def _cod_candidates(
    scope: MerchantScope,
    fs: FactSheet,
    sheet: ChannelSheet,
    base: tuple[Fig, ...],
    p: RuleParams,
    r: RecommendParams,
) -> list[Candidate]:
    minimum = p.measure_min_sample_orders.value
    cutoff = p.cutoff_date.value
    carrier = p.carrier_methods.value
    pool = [pf for pf in sheet.providers if pf.method in carrier]
    cod_share = ratio_bps(sheet.cod_gross_sales_vnd, sheet.gross_sales_vnd) or 0
    paid_late = sum(pf.totals.paid_orders - pf.totals.paid_on_time for pf in pool)
    unremitted = sum(pf.totals.unpaid_past_grace for pf in pool)
    owed = sum(pf.totals.owed.total_vnd for pf in pool)
    if not (
        pool
        and sheet.cod_sample >= minimum
        and cod_share >= r.cod_share_min_bps.value
        and paid_late + unremitted >= r.cod_late_min_orders.value
    ):
        return []
    cod_evidence = (
        _fig(
            FigureCode.COD_SHARE,
            bps=cod_share,
            ratio=(sheet.cod_gross_sales_vnd, sheet.gross_sales_vnd),
        ),
        _fig(FigureCode.COD_SAMPLE, count=sheet.cod_sample),
        _fig(FigureCode.COD_PAID_LATE, count=paid_late),
        _fig(FigureCode.COD_UNREMITTED, count=unremitted),
        _fig(FigureCode.COD_OWED, vnd=owed),
    )
    clauses = tuple(
        clause for clause, n in (("COD_LATE", paid_late), ("COD_UNREMITTED", unremitted)) if n > 0
    )

    priced: list[tuple[Order, ContractRow]] = []
    not_priced = 0
    for pf in pool:
        rows = rows_in_force(scope, pf.provider, cutoff)
        if len(rows) == 1:
            priced.extend((scope.orders[i], rows[0]) for i in pf.settled_order_ids)
        else:
            not_priced += len(pf.settled_order_ids)
    current = sum(_fees(o, row) for o, row in priced)

    prepaid = [pf for pf in sheet.providers if pf.method in r.prepaid_methods.value]
    options: list[tuple[ProviderFact, ContractRow, bool, int]] = []
    volume_only = True
    for pf in prepaid:
        row, assumed = row_for_unknown_rail(scope, pf.provider, cutoff)
        enough = pf.provider_settled_orders >= minimum
        on_channel = pf.totals.settled_orders >= 1
        if on_channel and enough and row is not None:
            options.append((pf, row, assumed, sum(_fees(o, row) for o, _ in priced)))
        if not (on_channel and not enough and row is not None):
            volume_only = False

    moved = tuple(sorted(pf.provider for pf in pool))
    if options:

        def order(
            a: tuple[ProviderFact, ContractRow, bool, int],
            b: tuple[ProviderFact, ContractRow, bool, int],
        ) -> int:
            return (
                _cmp(a[3], b[3])
                or _rate_cmp(_not_right(fs, a[0].provider), _not_right(fs, b[0].provider))
                or _cmp(a[1].sla_business_days, b[1].sla_business_days)
                or (a[0].provider > b[0].provider) - (a[0].provider < b[0].provider)
            )

        pf, row, assumed, alternative = sorted(options, key=cmp_to_key(order))[0]
        labels = (MoneyLabel.ASSUMED_CARD_RAIL,) if assumed else ()
        if priced:
            clauses = (*clauses, "COD_FEES", *(("COD_FEES_ASSUMED_RAIL",) if assumed else ()))
        if not_priced:
            clauses = (*clauses, "COD_NOT_PRICED")
        return [
            Candidate(
                rule=Rule.CHANGE_PROVIDER_COD_TO_PREPAID,
                channel=sheet.channel,
                alternative=pf.provider,
                moved_providers=moved,
                money_at_stake_vnd=owed,
                alt_not_right=_not_right(fs, pf.provider),
                alt_sla=row.sla_business_days,
                evidence=(
                    *base,
                    *cod_evidence,
                    _fig(FigureCode.COD_PRICED, count=len(priced)),
                    _fig(FigureCode.COD_NOT_PRICED, count=not_priced),
                    _fig(FigureCode.CURRENT_CONTRACT_COST, vnd=current, count=len(priced)),
                    _fig(
                        FigureCode.ALTERNATIVE_CONTRACT_COST,
                        vnd=alternative,
                        count=len(priced),
                        labels=labels,
                    ),
                    _fig(
                        FigureCode.FEE_CHANGE,
                        vnd=alternative - current,
                        count=len(priced),
                        labels=labels,
                    ),
                    _fig(FigureCode.ALTERNATIVE_SETTLED_ORDERS, count=pf.provider_settled_orders),
                    _BUYER_ACCEPTANCE,
                ),
                clauses=clauses,
            )
        ]
    if not prepaid:
        head = "ADD_PREPAID_NONE"
    elif volume_only:
        head = "ADD_PREPAID_TOO_FEW"
    else:
        head = "ADD_PREPAID_NEUTRAL"
    return [
        Candidate(
            rule=Rule.ADD_PREPAID_AT_CHECKOUT,
            channel=sheet.channel,
            add_method=AddMethod.PREPAID_AT_CHECKOUT,
            money_at_stake_vnd=owed,
            evidence=(*base, *cod_evidence, _BUYER_ACCEPTANCE),
            clauses=(head, *clauses),
        )
    ]


def merchant_candidates(fs: FactSheet, r: RecommendParams) -> tuple[Candidate, ...]:
    """The merchant-level advice: a separate business account when owner top-ups and other
    unexplained credits reach the threshold (bank interest is not counted)."""
    topups, other = fs.credits.owner_topups_vnd, fs.credits.other_credits_vnd
    if topups + other < r.add_account_min_vnd.value:
        return ()
    return (
        Candidate(
            rule=Rule.ADD_SEPARATE_BUSINESS_ACCOUNT,
            channel=MERCHANT_LEVEL,
            add_method=AddMethod.SEPARATE_BUSINESS_ACCOUNT,
            money_at_stake_vnd=topups + other,
            evidence=(
                _fig(FigureCode.OWNER_TOPUPS, vnd=topups),
                _fig(FigureCode.OTHER_UNEXPLAINED_CREDITS, vnd=other),
            ),
        ),
    )


def untied_credit_candidates(fs: FactSheet, c: CreditParams) -> tuple[Candidate, ...]:
    """The merchant-level advice for credits that carry no order: a QR code, or a dedicated account,
    per order, when at least `untied_credits_min_count` customer credits are tied to no order. The
    evidence is their count and their amount. This reads no description: a credit is untied when
    no order matches it by structured fields (`core/bank_lines.py`)."""
    if fs.untied_credits < c.untied_credits_min_count.value:
        return ()
    return (
        Candidate(
            rule=Rule.ADD_PER_ORDER_QR_FOR_UNTIED_CREDITS,
            channel=MERCHANT_LEVEL,
            add_method=AddMethod.DYNAMIC_QR_PER_ORDER,
            money_at_stake_vnd=fs.untied_credits_vnd,
            evidence=(
                _fig(FigureCode.UNTIED_CREDITS, count=fs.untied_credits),
                _fig(FigureCode.UNTIED_CREDITS_AMOUNT, vnd=fs.untied_credits_vnd),
                _BUYER_ACCEPTANCE,
            ),
        ),
    )


def per_order_qr_block(ref: VpbankReference) -> Block | None:
    """VPBank's per-order QR (MerchantQR, the service map's row for a dynamic QR per order) as a
    reference beside the advice: the published rate, the eligibility assumption (whether the order
    reference comes back in a statement) and the settlement and reconciliation facts it lists.
    There is no cost comparison to rank: the block is never ranked, and it is not an offer."""
    mapping = service_row(ref, "*", CoveredType.DYNAMIC_QR_PER_ORDER, "*")
    if mapping is None:
        return None
    terms = ref.terms
    status = mapping.mapping_status
    figures: list[Fig] = []
    for term_id in mapping.fee_terms:
        t = terms[term_id]
        figures.append(
            _term_figure(
                FigureCode.VPBANK_RATE, t, bps=t.value_min, bps_high=t.value_max, excludes_vat=True
            )
        )
        status = weakest(status, t.status)
    by_type = {
        TermType.SETTLEMENT_TIME: FigureCode.VPBANK_SETTLEMENT_TIME,
        TermType.RECONCILIATION_DATA: FigureCode.VPBANK_RECONCILIATION_DATA,
    }
    for term_id in mapping.info_terms:
        t = terms[term_id]
        if t.term_type in by_type:
            figures.append(_term_figure(by_type[t.term_type], t))
    for term_id in mapping.eligibility_terms:
        t = terms[term_id]
        figures.append(_term_figure(FigureCode.VPBANK_ELIGIBILITY, t))
        status = weakest(status, t.status)
    if mapping.buyer_change:
        figures.append(_BUYER_ACCEPTANCE)
    reasons = [NotRankedReason.RESTS_ON_ASSUMPTION] if status is Status.ASSUMPTION else []
    return Block(
        service=mapping.service,
        fit=mapping.fit,
        covers=CoveredType.DYNAMIC_QR_PER_ORDER,
        figures=tuple(figures),
        ranking=Ranking.NOT_RANKED,
        not_ranked=tuple(reasons),
        better_if=_better_if(mapping.fit, None, None, 0, [], None),
    )


# --- the choice -----------------------------------------------------------------------------


def _quality_cmp(a: Candidate, b: Candidate) -> int:
    """Within one rule: the larger stake, then the lower not-right rate of the alternative
    (compared exactly), then the shorter payout term."""
    return (
        _cmp(b.money_at_stake_vnd, a.money_at_stake_vnd)
        or _rate_cmp(a.alt_not_right, b.alt_not_right)
        or _cmp(a.alt_sla, b.alt_sla)
    )


def _code_cmp(a: Candidate, b: Candidate) -> int:
    """Last resort: provider, then alternative, in code-point order."""
    x = (a.provider or "", a.alternative or "")
    y = (b.provider or "", b.alternative or "")
    return (x > y) - (x < y)


def _ordered(cands: Sequence[Candidate], r: RecommendParams) -> list[Candidate]:
    precedence = {str(rule): i for i, rule in enumerate(r.verdict_rule_precedence.value)}
    unknown = len(precedence)

    def compare(a: Candidate, b: Candidate) -> int:
        return (
            _cmp(precedence.get(str(a.rule), unknown), precedence.get(str(b.rule), unknown))
            or _quality_cmp(a, b)
            or _code_cmp(a, b)
        )

    return sorted(cands, key=cmp_to_key(compare))


def choose(cands: Sequence[Candidate], r: RecommendParams) -> tuple[Candidate, bool]:
    """The candidate of the first rule in the precedence; within a rule the larger stake, the
    lower not-right rate, the shorter term, and only then the codes. The flag says the codes
    decided."""
    ordered = _ordered(cands, r)
    first = ordered[0]
    by_code = (
        len(ordered) > 1
        and ordered[1].rule == first.rule
        and _quality_cmp(first, ordered[1]) == 0
        and _code_cmp(first, ordered[1]) != 0
    )
    return first, by_code


# --- the reasons ----------------------------------------------------------------------------


def _reason(
    scope: MerchantScope,
    fs: FactSheet,
    sheet: ChannelSheet | None,
    chosen: Candidate,
    ordered: Sequence[Candidate],
    p: RuleParams,
    r: RecommendParams,
) -> Text:
    """The head of the rule, the clauses whose conditions hold, and the other rules that held."""
    minimum = p.measure_min_sample_orders.value
    ev = chosen.evidence
    channel = chosen.channel
    rule = chosen.rule

    def values(build: Callable[[str], dict[str, str]]) -> Callable[[str], Mapping[str, str]]:
        return build

    def number(fig: Fig | None) -> str:
        return str(_count(fig))

    parts: list[Text] = []
    if rule is Rule.NOT_ENOUGH_DATA_LOW_VOLUME:
        settled = _count(_figure_of(ev, FigureCode.SETTLED_ORDERS))
        parts.append(
            render(
                # a channel with no settled order is said to have none, not "only 0"
                "NOT_ENOUGH_DATA_LOW_VOLUME" if settled else "NOT_ENOUGH_DATA_NO_ORDERS",
                values(
                    lambda lang: {
                        "channel": channel,
                        "settled": number(_figure_of(ev, FigureCode.SETTLED_ORDERS)),
                        "min": str(minimum),
                    }
                ),
            )
        )
    elif rule is Rule.DROP_SMALL_AND_COSTLY:
        rate = _need(ev, FigureCode.MONEY_NOT_RIGHT_RATE).ratio or (0, 0)
        parts.append(
            render(
                "DROP_SMALL_AND_COSTLY",
                values(
                    lambda lang: {
                        "channel": channel,
                        "share": bps_text(
                            _need(ev, FigureCode.SHARE_OF_GROSS_SALES).bps or 0, lang
                        ),
                        "tdr": bps_text(_need(ev, FigureCode.TOTAL_DEDUCTION_RATE).bps or 0, lang),
                        "nr_num": str(rate[0]),
                        "nr_den": str(rate[1]),
                    }
                ),
            )
        )
    elif rule in (Rule.CHANGE_PROVIDER_COD_TO_PREPAID, Rule.ADD_PREPAID_AT_CHECKOUT):
        parts.extend(_cod_parts(chosen, minimum))
    elif rule is Rule.ADD_ORDER_REFERENCE_QR:
        parts.append(render("ADD_ORDER_REFERENCE_QR", values(lambda lang: {"channel": channel})))
        for clause, code in (
            ("UNAPPLIED", FigureCode.UNAPPLIED_ORDERS),
            ("SHORT", FigureCode.SHORT_ORDERS),
        ):
            if clause in chosen.clauses:
                n = number(_figure_of(ev, code))
                parts.append(render(clause, values(lambda lang: {"n": n})))  # noqa: B023
    elif rule in (Rule.CHANGE_PROVIDER_CHEAPER_RAIL, Rule.CHANGE_PROVIDER_FEWER_EXCEPTIONS):
        parts.extend(_move_parts(chosen, sheet, p))
    elif rule is Rule.KEEP_SOUND:
        parts.append(_keep_sound(chosen, r))
    elif rule is Rule.KEEP_NO_SUPPORTED_ALTERNATIVE:
        parts.extend(_keep_parts(scope, fs, sheet, chosen, p, r))
    elif rule is Rule.ADD_PER_ORDER_QR_FOR_UNTIED_CREDITS:
        count = number(_figure_of(ev, FigureCode.UNTIED_CREDITS))
        parts.append(
            render(
                "ADD_PER_ORDER_QR_FOR_UNTIED_CREDITS",
                values(
                    lambda lang: {
                        "n": count,
                        "amount": vnd_text(
                            _vnd(_figure_of(ev, FigureCode.UNTIED_CREDITS_AMOUNT)), lang
                        ),
                    }
                ),
            )
        )
    else:
        topups = _vnd(_figure_of(ev, FigureCode.OWNER_TOPUPS))
        other = _vnd(_figure_of(ev, FigureCode.OTHER_UNEXPLAINED_CREDITS))
        key = "ADD_SEPARATE_BUSINESS_ACCOUNT"
        if other == 0:
            key += "_TOPUPS"
        elif topups == 0:
            key += "_OTHER"
        parts.append(
            render(
                key,
                values(
                    lambda lang: {"topups": vnd_text(topups, lang), "other": vnd_text(other, lang)}
                ),
            )
        )
    others: list[str] = []
    for c in ordered:
        name = str(c.rule)
        if (
            c.rule is not rule
            and RULE_KIND[c.rule] is not VerdictKind.KEEP
            and name in RULE_SHORT_NAMES
            and name not in others
        ):
            others.append(name)
    if others and RULE_KIND[rule] is not VerdictKind.NOT_ENOUGH_DATA:
        parts.append(
            render(
                "SUFFIX",
                lambda lang: {
                    "rules": ", ".join(getattr(RULE_SHORT_NAMES[name], lang) for name in others)
                },
            )
        )
    return join(parts)


def _cod_parts(chosen: Candidate, minimum: int) -> list[Text]:
    ev = chosen.evidence
    channel = chosen.channel
    share = _need(ev, FigureCode.COD_SHARE).bps or 0
    alternative = chosen.alternative or ""
    parts: list[Text] = []
    if chosen.rule is Rule.CHANGE_PROVIDER_COD_TO_PREPAID:
        head = "CHANGE_PROVIDER_COD_TO_PREPAID"
    else:
        head = next(c for c in chosen.clauses if c.startswith("ADD_PREPAID_"))
    parts.append(
        render(
            head,
            lambda lang: {
                "channel": channel,
                "alternative": alternative,
                "cod_share": bps_text(share, lang),
                "min": str(minimum),
            },
        )
    )
    fee_change = (
        _need(ev, FigureCode.FEE_CHANGE).vnd or 0 if _figure_of(ev, FigureCode.FEE_CHANGE) else 0
    )
    for clause in chosen.clauses:
        if clause.startswith("ADD_PREPAID_"):
            continue
        parts.append(
            render(
                clause,
                lambda lang: {  # noqa: B023
                    "n": str(
                        _count(
                            _figure_of(
                                ev,
                                {
                                    "COD_LATE": FigureCode.COD_PAID_LATE,
                                    "COD_UNREMITTED": FigureCode.COD_UNREMITTED,
                                    "COD_FEES": FigureCode.COD_PRICED,
                                    "COD_FEES_ASSUMED_RAIL": FigureCode.COD_PRICED,
                                    "COD_NOT_PRICED": FigureCode.COD_NOT_PRICED,
                                }[clause],  # noqa: B023
                            )
                        )
                    ),
                    "owed": vnd_text(_vnd(_figure_of(ev, FigureCode.COD_OWED)), lang),
                    "fee_change": direction_text(fee_change, lang, ("more", "less"), "the same"),
                    "alternative": alternative,
                },
            )
        )
    return parts


def _move_parts(chosen: Candidate, sheet: ChannelSheet | None, p: RuleParams) -> list[Text]:
    ev = chosen.evidence
    channel = chosen.channel
    provider = chosen.provider or ""
    alternative = chosen.alternative or ""
    change = _need(ev, FigureCode.FEE_CHANGE)
    fee_change = change.vnd or 0
    payable = change.ratio[1] if change.ratio else 0
    saving = -fee_change
    day = p.cutoff_date.value
    cutoff = f"{day.day:02d}/{day.month:02d}/{day.year:04d}"  # dd/MM/yyyy, as every date shown
    sla_current = _need(ev, FigureCode.SLA_CURRENT).business_days or 0
    sla_alternative = _need(ev, FigureCode.SLA_ALTERNATIVE).business_days or 0
    exceptions = 0
    if sheet is not None:
        exceptions = next(
            (pf.attributable_orders for pf in sheet.providers if pf.provider == provider), 0
        )
    parts: list[Text] = []
    if chosen.rule is Rule.CHANGE_PROVIDER_CHEAPER_RAIL:
        parts.append(
            render(
                "CHANGE_PROVIDER_CHEAPER_RAIL",
                lambda lang: {
                    "channel": channel,
                    "provider": provider,
                    "alternative": alternative,
                    "cutoff": cutoff,
                    "orders": str(_count(_figure_of(ev, FigureCode.CURRENT_CONTRACT_COST))),
                    "saving": vnd_text(saving, lang),
                    "saving_pct": bps_text(ratio_bps(saving, payable) or 0, lang),
                },
            )
        )
    else:
        parts.append(
            render(
                "CHANGE_PROVIDER_FEWER_EXCEPTIONS",
                lambda lang: {
                    "channel": channel,
                    "provider": provider,
                    "alternative": alternative,
                    "exceptions": str(exceptions),
                    "alt_settled": str(
                        _count(_figure_of(ev, FigureCode.ALTERNATIVE_SETTLED_ORDERS))
                    ),
                    "fee_change": direction_text(fee_change, lang),
                },
            )
        )
    for clause in chosen.clauses:
        parts.append(
            render(
                clause,
                lambda lang: {
                    "owed": vnd_text(chosen.money_at_stake_vnd, lang),
                    "sla_current": str(sla_current),
                    "sla_alternative": str(sla_alternative),
                },
            )
        )
    return parts


def _keep_sound(chosen: Candidate, r: RecommendParams) -> Text:
    ev = chosen.evidence
    on_time = _need(ev, FigureCode.ON_TIME_RATE).ratio or (0, 0)
    return render(
        "KEEP_SOUND",
        lambda lang: {
            "channel": chosen.channel,
            "settled": str(_count(_figure_of(ev, FigureCode.SETTLED_ORDERS))),
            "ot_num": str(on_time[0]),
            "ot_den": str(on_time[1]),
            "threshold": bps_text(r.change_saving_min_bps.value, lang),
        },
    )


def _keep_parts(
    scope: MerchantScope,
    fs: FactSheet,
    sheet: ChannelSheet | None,
    chosen: Candidate,
    p: RuleParams,
    r: RecommendParams,
) -> list[Text]:
    ev = chosen.evidence
    minimum = p.measure_min_sample_orders.value
    on_time = _need(ev, FigureCode.ON_TIME_RATE).ratio or (0, 0)
    exceptions = _need(ev, FigureCode.ATTRIBUTABLE_EXCEPTIONS)
    pair = (
        _held_back_pair(_pairs(scope, fs, sheet, p, r), minimum, r) if sheet is not None else None
    )
    parts = [render("KEEP_NO_SUPPORTED_ALTERNATIVE", lambda lang: {"channel": chosen.channel})]
    for clause in chosen.clauses:
        parts.append(
            render(
                clause,
                lambda lang: {  # noqa: B023
                    "n": str(exceptions.count or 0)
                    if clause == "EXCEPTIONS"  # noqa: B023
                    else str(pair.provider_settled if pair else 0),
                    "owed": vnd_text(exceptions.vnd or 0, lang),
                    "ot_num": str(on_time[0]),
                    "ot_den": str(on_time[1]),
                    "min_pct": bps_text(r.keep_on_time_min_bps.value, lang),
                    "saving_pct": bps_text(pair.saving_bps if pair else 0, lang),
                    "provider": pair.provider if pair else "",
                    "min": str(minimum),
                },
            )
        )
    return parts


# --- the VPBank blocks ----------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class _Item:
    order: Order
    own_row: ContractRow | None  # today's row of the order's own provider
    top_row: ContractRow | None  # the cheapest supported contracted option for the order
    assumed: bool  # the top choice is priced on an assumed card rail
    mapping: ServiceRow
    covered: CoveredType
    moved: bool  # moved to another method, or taken by an added method


def _source(term: Term) -> SourceRef:
    return SourceRef(term.source_title, term.source_url, term.effective_date, term.retrieved_on)


def _term_figure(code: FigureCode, term: Term, **values: object) -> Fig:
    return Fig(
        code=code,
        status=term.status,
        term_id=term.term_id,
        product_text=term.applies_to,
        source=_source(term),
        **values,  # type: ignore[arg-type]
    )


def _months(first: date, last: date) -> list[tuple[int, int]]:
    """Every calendar month the period touches."""
    out: list[tuple[int, int]] = []
    year, month = first.year, first.month
    while (year, month) <= (last.year, last.month):
        out.append((year, month))
        year, month = (year + 1, 1) if month == 12 else (year, month + 1)
    return out


def _own_row(rows: Sequence[ContractRow], card: bool, rail: str | None) -> ContractRow | None:
    """The row of the order's own provider in force at the cut-off: for a card order the row of
    its rail, otherwise the one row; none or several rows leave the order unpriced."""
    if card:
        of_rail = [x for x in rows if x.rail_code == rail] if rail else []
        return of_rail[0] if len(of_rail) == 1 else None
    return rows[0] if len(rows) == 1 else None


def vpbank_blocks(
    scope: MerchantScope,
    run: MerchantRun,
    fs: FactSheet,
    sheet: ChannelSheet,
    chosen: Candidate,
    ref: VpbankReference,
    p: RuleParams,
    r: RecommendParams,
    held: Sequence[Candidate] | None = None,
) -> tuple[Block, ...]:
    """The VPBank blocks of a verdict, or none when its kind is not one the parameters name."""
    if str(RULE_KIND[chosen.rule]) not in r.vpbank_block_verdicts.value:
        return ()
    minimum = p.measure_min_sample_orders.value
    cutoff = p.cutoff_date.value
    carrier = p.carrier_methods.value
    method_of = _methods(scope)
    if held is None:
        held = candidates(scope, run, fs, sheet, p, r)
    cheaper = _ordered([c for c in held if c.rule is Rule.CHANGE_PROVIDER_CHEAPER_RAIL], r)
    moved_from = set(chosen.moved_providers) or (
        {chosen.provider} if chosen.provider and chosen.alternative else set()
    )
    add_methods = {name: set(methods) for name, methods in r.add_method_orders.value}
    contract_rail = {c.contract_id: c.rail_code for c in scope.contracts}
    rows_cache: dict[str, tuple[ContractRow, ...]] = {}

    def rows_of(provider: str) -> tuple[ContractRow, ...]:
        if provider not in rows_cache:
            rows_cache[provider] = rows_in_force(scope, provider, cutoff)
        return rows_cache[provider]

    items: list[_Item] = []
    for pf in sheet.providers:
        own_covered = _covered_of(pf.method, p)
        if own_covered is None:
            continue
        for order_id in pf.settled_order_ids:
            order = scope.orders[order_id]
            forecast = run.evidence[order_id].forecast
            rail = contract_rail.get(forecast.contract_id) if forecast.contract_id else None
            assumed_own = Label.ASSUMED_CARD_RAIL in forecast.labels
            card = own_covered is CoveredType.CARD
            own_row = _own_row(rows_of(pf.provider), card, rail)
            moved = False
            assumed = assumed_own
            lookup_rail = rail if card and rail else (own_row.rail_code if own_row else "*")
            covered = own_covered
            top_row = own_row
            alternative_method = method_of.get(chosen.alternative or "")
            alternative_covered = _covered_of(alternative_method, p)
            if (
                chosen.alternative is not None
                and pf.provider in moved_from
                and alternative_covered is not None
            ):
                top_row, assumed = row_for_unknown_rail(scope, chosen.alternative, cutoff)
                covered = alternative_covered
                lookup_rail = top_row.rail_code if top_row else "*"
                moved = True
            else:
                added = next(
                    (
                        name
                        for name, methods in add_methods.items()
                        if chosen.add_method is not None
                        and name == str(chosen.add_method)
                        and pf.method in methods
                    ),
                    None,
                )
                if added is not None:
                    covered = CoveredType(added)
                    lookup_rail = "*"
                    moved = True
                else:
                    best = next((c for c in cheaper if c.provider == pf.provider), None)
                    if best is not None and best.alternative is not None:
                        q_rows = rows_of(best.alternative)
                        if len(q_rows) == 1:
                            top_row, assumed = q_rows[0], False
            mapping = service_row(ref, sheet.channel, covered, lookup_rail)
            if mapping is None:
                raise IncompleteRecommendation(
                    f"no VPBank service row for {sheet.channel} {covered} {lookup_rail}"
                )
            items.append(
                _Item(
                    order=order,
                    own_row=own_row,
                    top_row=top_row,
                    assumed=assumed,
                    mapping=mapping,
                    covered=covered,
                    moved=moved,
                )
            )

    groups: dict[tuple[str, str, str], list[_Item]] = {}
    for item in items:
        key = (item.mapping.service, str(item.mapping.fit), str(item.covered))
        groups.setdefault(key, []).append(item)
    months = _months(*fs.period)
    charged: set[str] = set()
    blocks: list[Block] = []
    for key in sorted(groups):
        blocks.append(
            _block(
                groups[key],
                items,
                ref,
                months,
                charged,
                sheet,
                method_of,
                carrier,
                minimum,
                fs,
            )
        )
    return tuple(blocks)


def _block(
    group: list[_Item],
    every: list[_Item],
    ref: VpbankReference,
    months: list[tuple[int, int]],
    charged: set[str],
    sheet: ChannelSheet,
    method_of: Mapping[str, str],
    carrier: frozenset[str],
    minimum: int,
    fs: FactSheet,
) -> Block:
    first = group[0].mapping
    service, fit, covers = first.service, first.fit, group[0].covered
    terms = ref.terms
    status = Status.PUBLISHED
    priced = unpriced = current_orders = 0
    top_cost = current_cost = low = high = payable = 0
    low_volume = other_priced = assumed_any = False
    buyer = False
    top_providers: set[str] = set()
    current_providers: set[str] = set()
    option: set[str] = set()
    rate_terms: set[str] = set()
    per_terms: set[str] = set()
    info_terms: set[str] = set()
    eligibility: set[str] = set()
    sla: list[int] = []
    for item in group:
        mapping = item.mapping
        buyer = buyer or mapping.buyer_change or item.moved
        status = weakest(status, mapping.mapping_status)
        info_terms.update(mapping.info_terms)
        if item.top_row is not None:
            sla.append(item.top_row.sla_business_days)
            if item.top_row != item.own_row:
                option.add(item.top_row.provider_code)
        fee_terms = [terms[t] for t in mapping.fee_terms]
        if (
            not fee_terms
            or item.top_row is None
            or any(t.value_min is None or t.value_max is None for t in fee_terms)
        ):
            unpriced += 1
            continue
        row = item.top_row
        priced += 1
        if method_of.get(row.provider_code) in carrier:
            low_volume = low_volume or sheet.cod_sample < minimum
        else:
            overall = fs.by_provider.get(row.provider_code)
            low_volume = low_volume or overall is None or overall.settled_orders < minimum
        top_cost += _fees(item.order, row)
        top_providers.add(row.provider_code)
        if item.own_row is not None:
            current_cost += _fees(item.order, item.own_row)
            current_orders += 1
            current_providers.add(item.own_row.provider_code)
        other_priced = other_priced or item.top_row != item.own_row
        assumed_any = assumed_any or item.assumed
        amount = item.order.customer_payable_vnd
        payable += amount
        per = [terms[t] for t in mapping.per_transaction_terms]
        low += pct(amount, min(t.value_min or 0 for t in fee_terms)) + min(
            (t.value_min or 0 for t in per), default=0
        )
        high += pct(amount, max(t.value_max or 0 for t in fee_terms)) + max(
            (t.value_max or 0 for t in per), default=0
        )
        rate_terms.update(mapping.fee_terms)
        per_terms.update(mapping.per_transaction_terms)
        eligibility.update(mapping.eligibility_terms)
        for term in (*fee_terms, *per, *(terms[t] for t in mapping.eligibility_terms)):
            status = weakest(status, term.status)
        if item.assumed:
            status = weakest(status, Status.ASSUMPTION)

    # Monthly and device terms: once per channel verdict, in the first block that lists them; a
    # month is waived when the turnover of every covered order of the channel whose row lists the
    # term reaches the waiver.
    listed = sorted(
        {t for i in group for t in (*i.mapping.monthly_terms, *i.mapping.device_terms)} - charged
    )
    monthly_terms: list[tuple[Term, int, int]] = []
    monthly_low = monthly_high = 0
    devices: list[tuple[int, int]] = []
    for term_id in listed:
        charged.add(term_id)
        term = terms[term_id]
        turnover: Counter[tuple[int, int]] = Counter()
        for item in every:
            if term_id in (*item.mapping.monthly_terms, *item.mapping.device_terms):
                day = local_time(item.order.order_time).date()
                turnover[(day.year, day.month)] += item.order.customer_payable_vnd
        waiver = term.waived_at_monthly_turnover_vnd
        charged_months = sum(1 for m in months if waiver is None or turnover[m] < waiver)
        term_low = charged_months * (term.value_min or 0)
        term_high = charged_months * (term.value_max or 0)
        monthly_terms.append((term, term_low, term_high))
        status = weakest(status, term.status)
        if any(term_id in i.mapping.device_terms for i in group):
            devices.append((term_low, term_high))
        else:
            monthly_low += term_low
            monthly_high += term_high
    if devices:
        monthly_low += min(low_ for low_, _ in devices)
        monthly_high += max(high_ for _, high_ in devices)

    difference_low = low + monthly_low - top_cost
    difference_high = high + monthly_high - top_cost
    reasons = [
        reason
        for reason, holds in (
            (NotRankedReason.NOT_DIRECT, fit is not Fit.DIRECT),
            (NotRankedReason.NOT_ALL_PRICED, unpriced > 0),
            (NotRankedReason.RESTS_ON_ASSUMPTION, status is Status.ASSUMPTION),
            (NotRankedReason.LOW_VOLUME, low_volume),
        )
        if holds
    ]
    if reasons:
        ranking = Ranking.NOT_RANKED
    elif difference_high < 0:
        ranking = Ranking.VPBANK_CHEAPER
    elif difference_low > 0:
        ranking = Ranking.VPBANK_COSTLIER
    else:
        ranking = Ranking.NOT_DECIDED

    labels = (MoneyLabel.ASSUMED_CARD_RAIL,) if assumed_any else ()
    # Every published term of the reference names one source (the loader refuses otherwise), so a
    # computed figure of a published block carries the source of the terms it is computed from.
    named = sorted(
        {
            t
            for i in group
            for t in (
                *i.mapping.fee_terms,
                *i.mapping.per_transaction_terms,
                *i.mapping.monthly_terms,
                *i.mapping.device_terms,
            )
            if terms[t].status is Status.PUBLISHED
        }
        or {t for t, term in terms.items() if term.status is Status.PUBLISHED}
    )
    computed_source = _source(terms[named[0]]) if status is Status.PUBLISHED and named else None
    figures: list[Fig] = []
    if priced:
        figures.append(
            _fig(
                FigureCode.TOP_CHOICE_COST,
                vnd=top_cost,
                count=priced,
                labels=labels,
                priced_on=tuple(sorted(top_providers)),
            )
        )
        if other_priced:
            figures.append(
                _fig(
                    FigureCode.CURRENT_CONTRACT_COST,
                    vnd=current_cost,
                    count=current_orders,
                    priced_on=tuple(sorted(current_providers)),
                )
            )
    for term_id in sorted(rate_terms):
        t = terms[term_id]
        figures.append(
            _term_figure(
                FigureCode.VPBANK_RATE, t, bps=t.value_min, bps_high=t.value_max, excludes_vat=True
            )
        )
    for term_id in sorted(per_terms):
        t = terms[term_id]
        figures.append(
            _term_figure(
                FigureCode.VPBANK_PER_TRANSACTION_FEE,
                t,
                vnd=t.value_min,
                vnd_high=t.value_max,
                excludes_vat=True,
            )
        )
    for term, term_low, term_high in monthly_terms:
        figures.append(
            _term_figure(
                FigureCode.VPBANK_MONTHLY_FEE_TERM,
                term,
                vnd=term_low,
                vnd_high=term_high,
                excludes_vat=True,
            )
        )
    if priced:
        figures.append(
            Fig(
                code=FigureCode.VPBANK_FEES,
                status=status,
                source=computed_source,
                vnd=low,
                vnd_high=high,
                count=priced,
                labels=labels,
                excludes_vat=True,
            )
        )
    figures.append(
        Fig(
            code=FigureCode.VPBANK_MONTHLY_FEES,
            status=status,
            source=computed_source,
            vnd=monthly_low,
            vnd_high=monthly_high,
            labels=labels,
            excludes_vat=True,
        )
    )
    if priced:
        figures.append(
            Fig(
                code=FigureCode.VPBANK_DIFFERENCE,
                status=weakest(Status.CONTRACT, status),
                source=computed_source,
                vnd=difference_low,
                vnd_high=difference_high,
                count=priced,
                labels=labels,
            )
        )
    if unpriced:
        figures.append(
            Fig(
                code=FigureCode.VPBANK_NOT_PRICED,
                status=status,
                count=unpriced,
                source=computed_source,
            )
        )
    if sla:
        figures.append(_fig(FigureCode.CONTRACT_SETTLEMENT_DAYS, business_days=min(sla)))
    by_type = {
        TermType.SETTLEMENT_TIME: FigureCode.VPBANK_SETTLEMENT_TIME,
        TermType.RECONCILIATION_DATA: FigureCode.VPBANK_RECONCILIATION_DATA,
    }
    for term_id in sorted(info_terms):
        t = terms[term_id]
        if t.term_type in by_type:
            figures.append(_term_figure(by_type[t.term_type], t))
    for term_id in sorted(eligibility):
        figures.append(_term_figure(FigureCode.VPBANK_ELIGIBILITY, terms[term_id]))
    if buyer:
        figures.append(_BUYER_ACCEPTANCE)

    return Block(
        service=service,
        fit=fit,
        covers=covers,
        figures=tuple(figures),
        ranking=ranking,
        not_ranked=tuple(reasons),
        better_if=_better_if(
            fit,
            min(sla) if sla else None,
            ratio_bps(top_cost, payable) if priced else None,
            top_cost,
            sorted(option),
            current_cost if priced and other_priced else None,
        ),
    )


def _better_if(
    fit: Fit,
    settles_in: int | None,
    ceiling_bps: int | None,
    ceiling_vnd: int,
    option: list[str],
    current_cost: int | None,
) -> Text:
    """What would have to be true for VPBank to be better, in the fixed phrases."""
    parts: list[Text] = []
    compared = ceiling_bps is not None and fit in (Fit.DIRECT, Fit.SUBSTITUTE)
    if settles_in is not None:
        same_day = settles_in == 0
        key = ("SETTLES_SAME_DAY_" if same_day else "SETTLES_") + ("OPTION" if option else "PLAIN")
        # Free orders: the same speed is not enough, the fee must be earned in tracing work.
        earned = compared and ceiling_vnd == 0
        saves = render("SAVES_TRACING", lambda lang: {}) if earned else Text(vi="", en="")
        parts.append(
            render(
                key,
                lambda lang: {
                    "T": str(settles_in),
                    "option": ", ".join(option),
                    "saves": saves.vi if lang == "vi" else saves.en,
                },
            )
        )
    if ceiling_bps is not None and compared:
        kind = "OPTION" if current_cost is not None else "PLAIN"
        parts.append(
            render(
                ("CANNOT_BE_CHEAPER_" if ceiling_vnd == 0 else "CHEAPER_IF_") + kind,
                lambda lang: {
                    "B": bps_text(ceiling_bps, lang),
                    "option": ", ".join(option),
                    "C": vnd_text(current_cost or 0, lang),
                },
            )
        )
    if fit is Fit.ADJACENT:
        parts.append(render("ADJACENT", lambda lang: {}))
    parts.append(render("NOT_OFFER", lambda lang: {}))
    return join(parts)


# --- the whole recommendation ---------------------------------------------------------------


def check_complete(rec: MerchantRecommendation, listed: Sequence[str]) -> None:
    """One verdict for each listed channel and for nothing else."""
    got = sorted(v.channel for v in rec.verdicts)
    if got != sorted(listed):
        raise IncompleteRecommendation(
            f"the verdicts cover {got}, the listed channels are {sorted(listed)}"
        )


def _input_hash(run_id: str, r: RecommendParams, ref: VpbankReference, merchant: str) -> str:
    text = json.dumps(
        [RECOMMEND_VERSION, run_id, _canonical(r), ref.digest, merchant],
        sort_keys=True,
        separators=(",", ":"),
        default=str,
    )
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def recommend(
    scope: MerchantScope,
    run: MerchantRun,
    m: MerchantMeasures,
    run_id: str,
    ref: VpbankReference,
    p: RuleParams,
    r: RecommendParams,
    credit: CreditParams = DEFAULT_CREDIT_PARAMS,
) -> MerchantRecommendation:
    fs = fact_sheet(scope, run, m, p, r)
    verdicts: list[Verdict] = []
    for sheet in fs.channels:
        held = candidates(scope, run, fs, sheet, p, r)
        ordered = _ordered(held, r)
        chosen, by_code = choose(held, r)
        verdicts.append(
            Verdict(
                channel=sheet.channel,
                chosen=chosen,
                candidates=tuple(ordered),
                decided_by_code=by_code,
                reason=_reason(scope, fs, sheet, chosen, ordered, p, r),
                blocks=vpbank_blocks(scope, run, fs, sheet, chosen, ref, p, r, held=held),
            )
        )
    qr_block = per_order_qr_block(ref)
    merchant_verdicts = tuple(
        Verdict(
            channel=MERCHANT_LEVEL,
            chosen=c,
            candidates=(c,),
            decided_by_code=False,
            reason=_reason(scope, fs, None, c, (c,), p, r),
            blocks=(qr_block,)
            if qr_block is not None and c.rule is Rule.ADD_PER_ORDER_QR_FOR_UNTIED_CREDITS
            else (),
        )
        for c in (*merchant_candidates(fs, r), *untied_credit_candidates(fs, credit))
    )
    rec = MerchantRecommendation(
        merchant_id=fs.merchant_id,
        verdicts=tuple(verdicts),
        merchant_verdicts=merchant_verdicts,
        input_hash=_input_hash(run_id, r, ref, str(fs.merchant_id)),
        as_of=datetime.combine(p.cutoff_date.value, time(23, 59, 59), PACKAGE_TZ),
    )
    check_complete(rec, _listed_channels(scope))
    return rec
