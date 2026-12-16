"""The pipeline over every order: match, forecast, evidence, causes, sizing (design 3.3).

Every stage takes a `MerchantScope`. Only `run_all` holds the whole data set, and it hands each
merchant's scope to `run_merchant`.
"""

import hashlib
from collections.abc import Mapping
from dataclasses import dataclass, field, fields, is_dataclass, replace
from datetime import date
from enum import StrEnum
from types import MappingProxyType

from mra.core.bank_lines import (
    BankLineClass,
    BankLineKind,
    classify_bank_lines,
    payout_credit_differences,
)
from mra.core.classify import CASH_DRAWER_SHORT, IMPLEMENTED_CODES, Finding, find_causes
from mra.core.evidence import OrderEvidence, build_evidence, choose_cash_carrier
from mra.core.forecast import forecast_order
from mra.core.loader import Dataset, DatasetError
from mra.core.match import match_scope
from mra.core.params import RuleParams
from mra.core.records import CashDay, MerchantId, OrderId
from mra.core.scope import MerchantScope
from mra.core.sizing import (
    PRIMARY_NOT_ASSESSED,
    DifferenceType,
    MoneyLabel,
    OrderAssessment,
    assess_order,
    cash_own_difference,
)

RULES_VERSION = "assess-15"  # changes when a signature or a sizing rule changes


class MerchantFindingKind(StrEnum):
    """What a merchant-level record is: money that belongs to no order (design 3.3, 3.7)."""

    PERIOD_COST_ADJUSTMENT = "PERIOD_COST_ADJUSTMENT"  # a payout line with no order reference
    BANK_INTEREST = "BANK_INTEREST"
    BANK_FEE = "BANK_FEE"
    OWNER_TOPUP = "OWNER_TOPUP"
    SHORT_CASH_DAY = "SHORT_CASH_DAY"  # a counted drawer shortage no standing cash order carries
    # OTHER, an untied acquirer debit, an unmatched transfer credit, a payout credit whose bank
    # reference several payouts share, a payout whose credits differ from its net
    UNEXPLAINED = "UNEXPLAINED"


@dataclass(frozen=True, slots=True)
class MerchantFinding:
    """One merchant-level record, never spread over orders. `source_table` and `source_id` name
    the bank line (`bank_statement`), payout line (`settlement_line`) or payout (`settlement`) it
    rests on."""

    kind: MerchantFindingKind
    source_table: str
    source_id: str
    amount_vnd: int
    on: date


@dataclass(frozen=True, slots=True)
class MerchantRun:
    """One merchant's result: an assessment for every order, each finding held once, every bank
    line classified, and the merchant-level findings."""

    merchant_id: MerchantId
    assessments: Mapping[OrderId, OrderAssessment]
    findings: Mapping[str, Finding]  # by `finding_id`; a finding on two orders appears once
    implemented_codes: tuple[str, ...]
    bank_lines: tuple[BankLineClass, ...] = ()
    merchant_findings: tuple[MerchantFinding, ...] = ()
    evidence: Mapping[OrderId, OrderEvidence] = field(default_factory=lambda: MappingProxyType({}))
    """The fact sheet of every order as `run_merchant` used it to assess the order, that is after
    the carrier of a cash day is chosen."""


@dataclass(frozen=True, slots=True)
class CodeTotal:
    """Orders whose primary is the code, and their summed exposure (VND)."""

    orders: int
    exposure_vnd: int


@dataclass(frozen=True, slots=True)
class MerchantTotal:
    """Merchant-level records of one kind and their summed amount (VND, statement sign)."""

    items: int
    amount_vnd: int


@dataclass(frozen=True, slots=True)
class AssuranceSummary:
    """Totals over all merchants, over every code of the catalogue.

    `by_label` counts, per money label, the orders that carry it and their summed exposure.
    `cause_pending_count` counts the orders carrying the `CAUSE_PENDING` label, whatever their
    primary (an order carrying a short cash day may carry it too).
    `owed_to_merchants_vnd` is the sum of positive exposure and `held_for_customers_vnd` the
    sum of negative exposure, as a positive figure. `merchant_level` has an entry per kind.
    """

    orders_by_difference_type: Mapping[DifferenceType, int]
    by_code: Mapping[str, CodeTotal]  # one entry per implemented code
    cause_pending_count: int
    not_yet_assessed_count: int
    by_label: Mapping[MoneyLabel, CodeTotal]
    owed_to_merchants_vnd: int
    held_for_customers_vnd: int
    merchant_level: Mapping[MerchantFindingKind, MerchantTotal]


@dataclass(frozen=True, slots=True)
class AssuranceRun:
    """The result for the whole data set. `run_id` derives from the data, the rules and params."""

    run_id: str
    merchant_runs: Mapping[MerchantId, MerchantRun]
    implemented_codes: tuple[str, ...]
    summary: AssuranceSummary


def _canonical(value: object) -> object:
    """A form of a parameter value that does not depend on set ordering."""
    if is_dataclass(value) and not isinstance(value, type):
        return tuple((f.name, _canonical(getattr(value, f.name))) for f in fields(value))
    if isinstance(value, frozenset | set):
        return tuple(sorted(_canonical(v) for v in value))  # type: ignore[type-var]
    if isinstance(value, tuple):
        return tuple(_canonical(v) for v in value)
    return value


_BANK_LEVEL = {
    BankLineKind.BANK_INTEREST: MerchantFindingKind.BANK_INTEREST,
    BankLineKind.BANK_FEE: MerchantFindingKind.BANK_FEE,
    BankLineKind.OWNER_TOPUP: MerchantFindingKind.OWNER_TOPUP,
}


def _uncarried_short_days(scope: MerchantScope, findings: Mapping[str, Finding]) -> list[CashDay]:
    """The short drawer days that no order carries: every cash order of the day was cancelled or
    returned, or the day has none."""
    carried = {
        ref.record_id
        for finding in findings.values()
        if finding.code == CASH_DRAWER_SHORT
        for ref in finding.evidence
        if ref.table == "cash_day"
    }
    return [
        day
        for day in scope.cash_days
        if day.variance_vnd < 0 and day.business_date.isoformat() not in carried
    ]


def _merchant_findings(
    scope: MerchantScope, bank: tuple[BankLineClass, ...], short_days: list[CashDay]
) -> tuple[MerchantFinding, ...]:
    """Money that belongs to no order (design 3.3, 3.7): period costs on a payout, interest, bank
    fees, the owner's own money, and every bank line nothing explains."""
    found: list[MerchantFinding] = []
    for line in bank:
        kind = _BANK_LEVEL.get(line.kind)
        if kind is None and (
            line.kind is BankLineKind.OTHER
            or (
                line.kind in (BankLineKind.ACQUIRER_DEBIT, BankLineKind.CUSTOMER_TRANSFER)
                and line.order_id is None
            )
            or (line.kind is BankLineKind.PAYOUT and line.settlement_id is None)
        ):
            kind = MerchantFindingKind.UNEXPLAINED
        if kind is not None:
            found.append(
                MerchantFinding(
                    kind,
                    "bank_statement",
                    line.statement_line_id,
                    line.amount_vnd,
                    line.booking_date,
                )
            )
    for settlement_id, difference in payout_credit_differences(scope).items():
        # The bank received less or more than the payout's net: the difference belongs to the
        # payout, which covers several orders, so it is shown here and never spread over them.
        found.append(
            MerchantFinding(
                MerchantFindingKind.UNEXPLAINED,
                "settlement",
                settlement_id,
                difference,
                scope.settlements[settlement_id].settlement_date,
            )
        )
    for day in short_days:
        found.append(
            MerchantFinding(
                MerchantFindingKind.SHORT_CASH_DAY,
                "cash_drawer_daily",
                f"{day.merchant_id}:{day.business_date.isoformat()}",
                day.variance_vnd,
                day.business_date,
            )
        )
    for payout_line in scope.settlement_lines:
        settlement = scope.settlements.get(payout_line.settlement_id)
        if (
            payout_line.channel_order_ref is None
            and payout_line.provider_txn_id is None
            and settlement is not None
        ):
            found.append(
                MerchantFinding(
                    MerchantFindingKind.PERIOD_COST_ADJUSTMENT,
                    "settlement_line",
                    payout_line.line_id,
                    payout_line.amount_vnd,
                    settlement.settlement_date,
                )
            )
    return tuple(sorted(found, key=lambda f: (f.kind, f.source_table, f.source_id)))


def run_merchant(scope: MerchantScope, p: RuleParams) -> MerchantRun:
    """Assess every order of one merchant: match, forecast, evidence, causes, sizing.

    The catalogue row of each finding's code is attached from the scope's reference before the
    order is sized. A finding on two orders is held once. The evidence of every order is built
    first, so that a short cash day is carried by an order with no difference of its own.
    """
    catalogue = {row.root_cause_code: row for row in scope.reference.root_causes}
    missing = [code for code in IMPLEMENTED_CODES if code not in catalogue]
    if missing:
        raise DatasetError(
            "data package invalid: reference/root_causes.csv has no row for " + ", ".join(missing)
        )
    links = match_scope(scope)
    bank = classify_bank_lines(scope, links, p)
    findings: dict[str, Finding] = {}
    assessments: dict[OrderId, OrderAssessment] = {}
    evidence = {
        order_id: build_evidence(
            scope, order_id, forecast_order(scope, order_id, links, p), links, bank, p
        )
        for order_id in sorted(scope.orders)
    }
    own_difference = frozenset(
        order_id for order_id, ev in evidence.items() if cash_own_difference(ev, p)
    )
    used: dict[OrderId, OrderEvidence] = {}
    for order_id, first in evidence.items():
        ev = choose_cash_carrier(scope, first, links, own_difference, p)
        used[order_id] = ev
        attached = tuple(replace(f, cause=catalogue[f.code]) for f in find_causes(ev, p))
        for finding in attached:
            findings.setdefault(finding.finding_id, finding)
        assessments[order_id] = assess_order(ev, attached, p)
    return MerchantRun(
        merchant_id=scope.merchant.merchant_id,
        assessments=MappingProxyType(assessments),
        findings=MappingProxyType(findings),
        implemented_codes=IMPLEMENTED_CODES,
        bank_lines=bank,
        merchant_findings=_merchant_findings(scope, bank, _uncarried_short_days(scope, findings)),
        evidence=MappingProxyType(used),
    )


def _summarise(runs: Mapping[MerchantId, MerchantRun]) -> AssuranceSummary:
    by_type = dict.fromkeys(DifferenceType, 0)
    orders = dict.fromkeys(IMPLEMENTED_CODES, 0)
    exposure = dict.fromkeys(IMPLEMENTED_CODES, 0)
    pending = not_assessed = 0
    label_orders = dict.fromkeys(MoneyLabel, 0)
    label_exposure = dict.fromkeys(MoneyLabel, 0)
    owed = held = 0
    level_items = dict.fromkeys(MerchantFindingKind, 0)
    level_amount = dict.fromkeys(MerchantFindingKind, 0)
    for run in runs.values():
        for item in run.merchant_findings:
            level_items[item.kind] += 1
            level_amount[item.kind] += item.amount_vnd
        for a in run.assessments.values():
            by_type[a.difference_type] += 1
            owed += max(a.exposure_vnd or 0, 0)
            held += max(-(a.exposure_vnd or 0), 0)
            for label in a.labels:
                label_orders[label] += 1
                label_exposure[label] += a.exposure_vnd or 0
            if a.primary in orders:
                orders[a.primary] += 1
                exposure[a.primary] += a.exposure_vnd or 0
            pending += MoneyLabel.CAUSE_PENDING in a.labels
            not_assessed += a.primary == PRIMARY_NOT_ASSESSED
    return AssuranceSummary(
        orders_by_difference_type=MappingProxyType(by_type),
        by_code=MappingProxyType(
            {code: CodeTotal(orders[code], exposure[code]) for code in IMPLEMENTED_CODES}
        ),
        cause_pending_count=pending,
        not_yet_assessed_count=not_assessed,
        by_label=MappingProxyType(
            {m: CodeTotal(label_orders[m], label_exposure[m]) for m in MoneyLabel}
        ),
        owed_to_merchants_vnd=owed,
        held_for_customers_vnd=held,
        merchant_level=MappingProxyType(
            {k: MerchantTotal(level_items[k], level_amount[k]) for k in MerchantFindingKind}
        ),
    )


def run_identity(manifest_digest: str, p: RuleParams) -> str:
    """The run id: a digest of the package's manifest, the rules version and the parameters."""
    identity = repr((manifest_digest, RULES_VERSION, _canonical(p)))
    return hashlib.sha256(identity.encode("utf-8")).hexdigest()[:16]


def run_all(dataset: Dataset, p: RuleParams) -> AssuranceRun:
    """Run every merchant through `run_merchant` and total the result. The run id is a digest of
    the data package's manifest, the rules version and the parameters."""
    runs = {mid: run_merchant(dataset.scope(mid), p) for mid in dataset.merchant_ids()}
    return AssuranceRun(
        run_id=run_identity(dataset.manifest_digest, p),
        merchant_runs=MappingProxyType(runs),
        implemented_codes=IMPLEMENTED_CODES,
        summary=_summarise(runs),
    )
