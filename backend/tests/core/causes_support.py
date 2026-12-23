"""Shared helpers for the cause tests: the mini data set run once, snapshots of a run, and facts
read from the organisers' raw files with the standard library only (never from the engine)."""

import csv
import functools
import random
import shutil
from collections import defaultdict
from dataclasses import dataclass, replace
from datetime import date
from pathlib import Path
from typing import Any

from mra.core.bank_lines import BankLineClass, classify_bank_lines
from mra.core.evidence import OrderEvidence, build_evidence
from mra.core.forecast import forecast_order
from mra.core.loader import Dataset, load_dataset
from mra.core.match import match_scope
from mra.core.params import DEFAULT_PARAMS, RuleParams
from mra.core.pipeline import AssuranceRun, MerchantRun, run_all, run_merchant
from mra.core.records import MerchantId, OrderId
from mra.core.scope import MerchantScope
from mra.core.sizing import OrderAssessment
from tests.core.assess_builders import summarise
from tests.core.mini_scenarios import build_mini
from tests.core.mini_world import Expect
from tests.core.package_copy import MANIFEST, refresh_manifest

MINI = Path(__file__).resolve().parents[1] / "fixtures" / "mini"
EXPECTS: dict[str, Expect] = {e.tag: e for e in build_mini().expects}
BY_ORDER: dict[str, Expect] = {e.order: e for e in EXPECTS.values()}


@functools.cache
def mini_dataset() -> Dataset:
    return load_dataset(MINI)


@functools.cache
def mini_run() -> AssuranceRun:
    return run_all(mini_dataset(), DEFAULT_PARAMS)


def assessments(run: AssuranceRun) -> dict[str, OrderAssessment]:
    return {str(o): a for m in run.merchant_runs.values() for o, a in m.assessments.items()}


def mini_assessment(tag: str) -> OrderAssessment:
    return assessments(mini_run())[EXPECTS[tag].order]


def scope_of(order_id: str, dataset: Dataset | None = None) -> MerchantScope:
    ds = dataset or mini_dataset()
    for mid in ds.merchant_ids():
        scope = ds.scope(mid)
        if OrderId(order_id) in scope.orders:
            return scope
    raise KeyError(order_id)


def classes_of(scope: MerchantScope, p: RuleParams = DEFAULT_PARAMS) -> tuple[BankLineClass, ...]:
    return classify_bank_lines(scope, match_scope(scope), p)


def evidence_with_bank(
    scope: MerchantScope, order_id: str, p: RuleParams = DEFAULT_PARAMS
) -> OrderEvidence:
    """The evidence of one order with the merchant's classified bank lines."""
    links = match_scope(scope)
    oid = OrderId(order_id)
    return build_evidence(
        scope, oid, forecast_order(scope, oid, links, p), links, classes_of(scope, p), p
    )


def with_window(days: int) -> RuleParams:
    return replace(
        DEFAULT_PARAMS,
        transfer_match_window_days=replace(DEFAULT_PARAMS.transfer_match_window_days, value=days),
    )


def snapshot(run: AssuranceRun) -> dict[str, Any]:
    """Everything a run says, in a form that compares equal when the run is the same."""
    merchants: dict[str, Any] = {}
    for mid, mr in sorted(run.merchant_runs.items()):
        merchants[str(mid)] = (
            summarise(
                MerchantRun(mr.merchant_id, mr.assessments, mr.findings, mr.implemented_codes)
            ),
            tuple(mr.bank_lines),
            tuple(mr.merchant_findings),
        )
    s = run.summary
    return {
        "merchants": merchants,
        "types": dict(s.orders_by_difference_type),
        "codes": dict(s.by_code),
        "labels": dict(s.by_label),
        "owed": s.owed_to_merchants_vnd,
        "held": s.held_for_customers_vnd,
        "level": dict(s.merchant_level),
    }


def shuffled_copy(source: Path, dest: Path, seed: int, only: str | None = None) -> Path:
    """A copy of a package or of the mini set in which the rows of every CSV file (or of `only`)
    are in another order, with the manifest refreshed."""
    shutil.copytree(source, dest)
    names = [
        p.relative_to(dest).as_posix()
        for p in sorted(dest.rglob("*.csv"))
        if only is None or p.relative_to(dest).as_posix() == only
    ]
    rng = random.Random(seed)
    for name in names:
        path = dest / name
        with path.open(encoding="utf-8-sig", newline="") as handle:
            table = list(csv.reader(handle))
        body = table[1:]
        rng.shuffle(body)
        with path.open("w", encoding="utf-8-sig", newline="") as handle:
            csv.writer(handle, lineterminator="\n").writerows([table[0], *body])
        if (dest / MANIFEST).is_file() and name in _manifest_names(dest):
            refresh_manifest(dest, name)
    return dest


def _manifest_names(root: Path) -> set[str]:
    import json

    return set(json.loads((root / MANIFEST).read_text(encoding="utf-8"))["files"])


# --- facts from the organisers' raw files ------------------------------------------------------


def rows(root: Path, name: str) -> list[dict[str, str]]:
    with (root / name).open(encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


@dataclass(frozen=True)
class RawFacts:
    cancelled: frozenset[str]
    returned: frozenset[str]
    held: frozenset[str]
    partial: frozenset[str]
    pending_transfer: frozenset[str]
    penalty: frozenset[str]
    mapping_oms: frozenset[str]
    mapping_gateway: frozenset[str]
    chargeback: frozenset[str]
    cash_short: frozenset[str]
    false_payment: frozenset[str]
    fee_not_accrued: frozenset[str]
    commission_not_accrued: frozenset[str]
    withholding_not_accrued: frozenset[str]
    subsidy_missing: frozenset[str]
    refund_not_synced: frozenset[str]
    bank_classes: dict[str, int]
    bank_amounts: dict[str, int]
    adjustments: tuple[int, int]


@functools.cache
def raw_facts(root_text: str) -> RawFacts:
    """Sets of orders and bank-line classes, derived from the CSV files by plain joins."""
    root = Path(root_text)
    orders = {r["order_id"]: r for r in rows(root, "data/sales_orders.csv")}
    pays = rows(root, "data/payments.csv")
    lines = rows(root, "data/settlement_lines.csv")
    sett = rows(root, "data/settlements.csv")
    bank = rows(root, "data/bank_statement.csv")
    merch = {r["merchant_id"]: r for r in rows(root, "data/merchants.csv")}
    contracts = rows(root, "reference/merchant_provider_contracts.csv")
    books = {r["order_id"]: r for r in rows(root, "data/ar_subledger.csv")}
    cash = rows(root, "data/cash_drawer_daily.csv")
    refunds = rows(root, "data/refunds.csv")
    by_ref: dict[tuple[str, str], list[str]] = defaultdict(list)
    for o in orders.values():
        by_ref[(o["merchant_id"], o["channel_order_ref"].strip())].append(o["order_id"])

    def named(p: dict[str, str]) -> str | None:
        ids = by_ref.get((p["merchant_id"], p["provider_order_ref"].strip()), [])
        return ids[0] if len(ids) == 1 else None

    by_order: dict[str, list[dict[str, str]]] = defaultdict(list)
    for p in pays:
        if (oid := named(p)) is not None:
            by_order[oid].append(p)
    by_txn: dict[tuple[str, str], list[dict[str, str]]] = defaultdict(list)
    for ln in lines:
        if ln["provider_txn_id"]:
            by_txn[(ln["merchant_id"], ln["provider_txn_id"])].append(ln)

    def line_sum(oid: str, kind: str) -> int:
        return sum(
            int(ln["amount_vnd"])
            for p in by_order[oid]
            if p["provider_txn_id"]
            for ln in by_txn[(p["merchant_id"], p["provider_txn_id"])]
            if ln["line_type"] == kind
        )

    def status(kind: str) -> frozenset[str]:
        return frozenset(o for o, o_row in orders.items() if o_row["fulfillment_status"] == kind)

    pairs = [(p["order_id"], named(p)) for p in pays if named(p) not in (None, p["order_id"])]
    mapping_oms = frozenset(a for a, _ in pairs)
    mapping_gw = frozenset(b for _, b in pairs if b)
    # bank classes
    refs = {(s["merchant_id"], s["bank_reference"]) for s in sett}
    providers: dict[str, set[str]] = defaultdict(set)
    for c in contracts:
        providers[c["merchant_id"]].add(c["provider_code"])
    classes: dict[str, int] = defaultdict(int)
    amounts: dict[str, int] = defaultdict(int)
    debits: list[dict[str, str]] = []
    for b in bank:
        m, amount, who = merch[b["merchant_id"]], int(b["amount_vnd"]), b["counterparty"].strip()
        if b["end_to_end_id"] and (b["merchant_id"], b["end_to_end_id"]) in refs:
            kind = "PAYOUT"
        elif who == m["bank_name"].strip():
            kind = "BANK_INTEREST" if amount > 0 else "BANK_FEE"
        elif who == m["bank_account_name"].strip() and amount > 0:
            kind = "OWNER_TOPUP"
        elif amount < 0 and who in providers[b["merchant_id"]]:
            kind = "ACQUIRER_DEBIT"
            debits.append(b)
        elif amount > 0:
            kind = "CUSTOMER_TRANSFER"
        else:
            kind = "OTHER"
        classes[kind] += 1
        amounts[kind] += amount
    chargeback = set()
    for d in debits:
        for p in pays:
            if (
                p["merchant_id"] == d["merchant_id"]
                and p["provider_code"] == d["counterparty"].strip()
                and p["status"] == "success"
                and (oid := named(p)) is not None
                and int(orders[oid]["customer_payable_vnd"]) + 100_000 == -int(d["amount_vnd"])
            ):
                chargeback.add(oid)
    # cash: the day's largest customer payable, ties to the largest order id
    cash_orders: dict[tuple[str, str], set[str]] = defaultdict(set)
    for p in pays:
        if p["method_code"] == "CASH":
            cash_orders[(p["merchant_id"], (p["completed_at"] or p["initiated_at"])[:10])].add(
                p["order_id"]
            )
    short: set[str] = set()
    for c in cash:
        if int(c["variance_vnd"]) < 0:
            day = cash_orders[(c["merchant_id"], c["business_date"])]
            short.add(max(day, key=lambda o: (int(orders[o]["customer_payable_vnd"]), o)))
    oms_paid_full = {
        o
        for o, r in orders.items()
        if r["oms_payment_status"] == "paid"
        and int(r["oms_paid_amount_vnd"]) == int(r["customer_payable_vnd"])
    }
    false_payment = {
        o
        for o in oms_paid_full
        if o not in mapping_oms and all(p["status"] == "failed" for p in by_order[o])
    }
    adjustments = [int(ln["amount_vnd"]) for ln in lines if ln["line_type"] == "adjustment"]
    return RawFacts(
        cancelled=status("cancelled"),
        returned=status("returned"),
        held=frozenset(o for o, ps in by_order.items() if any(p["status"] == "held" for p in ps)),
        partial=frozenset(
            o for o, ps in by_order.items() if any(p["status"] == "partial" for p in ps)
        ),
        pending_transfer=frozenset(
            o
            for o, ps in by_order.items()
            if any(p["method_code"] == "TRANSFER" and p["status"] == "pending" for p in ps)
        ),
        penalty=frozenset(
            o
            for o in orders
            if any(
                ln["line_type"] == "penalty"
                for p in by_order[o]
                if p["provider_txn_id"]
                for ln in by_txn[(p["merchant_id"], p["provider_txn_id"])]
            )
        ),
        mapping_oms=mapping_oms,
        mapping_gateway=mapping_gw,
        chargeback=frozenset(chargeback),
        cash_short=frozenset(short),
        false_payment=frozenset(false_payment),
        fee_not_accrued=frozenset(
            o
            for o in orders
            if line_sum(o, "payment_fee") < 0
            and int(books[o]["fee_booked_vnd"]) == 0
            and int(books[o]["open_ar_vnd"]) == -line_sum(o, "payment_fee")
        ),
        commission_not_accrued=frozenset(
            o
            for o in orders
            if line_sum(o, "commission") < 0 and int(books[o]["commission_booked_vnd"]) == 0
        ),
        withholding_not_accrued=frozenset(
            o
            for o in orders
            if line_sum(o, "withholding") < 0 and int(books[o]["withholding_booked_vnd"]) == 0
        ),
        subsidy_missing=frozenset(o for o in orders if int(books[o]["liability_3387_vnd"]) > 0),
        refund_not_synced=frozenset(
            r["order_id"]
            for r in refunds
            if r["status"] == "completed"
            and orders[r["order_id"]]["fulfillment_status"] == "returned"
            and line_sum(r["order_id"], "refund") == -int(r["amount_vnd"])
        ),
        bank_classes=dict(classes),
        bank_amounts=dict(amounts),
        adjustments=(len(adjustments), sum(adjustments)),
    )


def day_of(value: str) -> date:
    return date.fromisoformat(value[:10])


def run_scope(scope: MerchantScope, p: RuleParams = DEFAULT_PARAMS) -> MerchantRun:
    return run_merchant(scope, p)


def mid(text: str) -> MerchantId:
    return MerchantId(text)
