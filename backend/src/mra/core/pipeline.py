"""The pipeline over every order: match, forecast, evidence, causes, sizing (design 3.3).

Every stage takes a `MerchantScope`. Only `run_all` holds the whole data set, and it hands each
merchant's scope to `run_merchant`.
"""

import hashlib
from collections.abc import Mapping
from dataclasses import dataclass, fields, is_dataclass, replace
from types import MappingProxyType

from mra.core.classify import IMPLEMENTED_CODES, Finding, find_causes
from mra.core.evidence import build_evidence
from mra.core.forecast import forecast_order
from mra.core.loader import Dataset, DatasetError
from mra.core.match import match_scope
from mra.core.params import RuleParams
from mra.core.records import MerchantId, OrderId
from mra.core.scope import MerchantScope
from mra.core.sizing import (
    PRIMARY_CAUSE_PENDING,
    PRIMARY_NOT_ASSESSED,
    DifferenceType,
    OrderAssessment,
    assess_order,
)

RULES_VERSION = "assess-1"  # changes when a signature or a sizing rule changes


@dataclass(frozen=True, slots=True)
class MerchantRun:
    """One merchant's result: an assessment for every order, each finding held once."""

    merchant_id: MerchantId
    assessments: Mapping[OrderId, OrderAssessment]
    findings: Mapping[str, Finding]  # by `finding_id`; a finding on two orders appears once
    implemented_codes: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class CodeTotal:
    """Orders whose primary is the code, and their summed exposure (VND)."""

    orders: int
    exposure_vnd: int


@dataclass(frozen=True, slots=True)
class AssuranceSummary:
    """Totals over all merchants. Read with `implemented_codes`: no total is complete beyond."""

    orders_by_difference_type: Mapping[DifferenceType, int]
    by_code: Mapping[str, CodeTotal]  # one entry per implemented code
    cause_pending_count: int
    not_yet_assessed_count: int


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


def run_merchant(scope: MerchantScope, p: RuleParams) -> MerchantRun:
    """Assess every order of one merchant: match, forecast, evidence, causes, sizing.

    The catalogue row of each finding's code is attached from the scope's reference before the
    order is sized. A finding on two orders is held once.
    """
    catalogue = {row.root_cause_code: row for row in scope.reference.root_causes}
    missing = [code for code in IMPLEMENTED_CODES if code not in catalogue]
    if missing:
        raise DatasetError(
            "data package invalid: reference/root_causes.csv has no row for " + ", ".join(missing)
        )
    links = match_scope(scope)
    findings: dict[str, Finding] = {}
    assessments: dict[OrderId, OrderAssessment] = {}
    for order_id in sorted(scope.orders):
        forecast = forecast_order(scope, order_id, links, p)
        ev = build_evidence(scope, order_id, forecast, links, (), p)
        attached = tuple(replace(f, cause=catalogue[f.code]) for f in find_causes(ev, p))
        for finding in attached:
            findings.setdefault(finding.finding_id, finding)
        assessments[order_id] = assess_order(ev, attached, p)
    return MerchantRun(
        merchant_id=scope.merchant.merchant_id,
        assessments=MappingProxyType(assessments),
        findings=MappingProxyType(findings),
        implemented_codes=IMPLEMENTED_CODES,
    )


def _summarise(runs: Mapping[MerchantId, MerchantRun]) -> AssuranceSummary:
    by_type = dict.fromkeys(DifferenceType, 0)
    orders = dict.fromkeys(IMPLEMENTED_CODES, 0)
    exposure = dict.fromkeys(IMPLEMENTED_CODES, 0)
    pending = not_assessed = 0
    for run in runs.values():
        for a in run.assessments.values():
            by_type[a.difference_type] += 1
            if a.primary in orders:
                orders[a.primary] += 1
                exposure[a.primary] += a.exposure_vnd or 0
            pending += a.primary == PRIMARY_CAUSE_PENDING
            not_assessed += a.primary == PRIMARY_NOT_ASSESSED
    return AssuranceSummary(
        orders_by_difference_type=MappingProxyType(by_type),
        by_code=MappingProxyType(
            {code: CodeTotal(orders[code], exposure[code]) for code in IMPLEMENTED_CODES}
        ),
        cause_pending_count=pending,
        not_yet_assessed_count=not_assessed,
    )


def run_all(dataset: Dataset, p: RuleParams) -> AssuranceRun:
    """Run every merchant through `run_merchant` and total the result. The run id is a digest of
    the data package's manifest, the rules version and the parameters."""
    runs = {mid: run_merchant(dataset.scope(mid), p) for mid in dataset.merchant_ids()}
    identity = repr((dataset.manifest_digest, RULES_VERSION, _canonical(p)))
    return AssuranceRun(
        run_id=hashlib.sha256(identity.encode("utf-8")).hexdigest()[:16],
        merchant_runs=MappingProxyType(runs),
        implemented_codes=IMPLEMENTED_CODES,
        summary=_summarise(runs),
    )
