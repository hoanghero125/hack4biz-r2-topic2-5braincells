"""Shared loader and contract rules for the dataset study.

Not run directly. Every study script does:
    sys.path.insert(0, dirname(abspath(__file__)))  (needed because python3 -I does not add the script folder)
    from common import *
and calls gate(D) first.
"""
import csv, os, re, sys
from collections import defaultdict, Counter
from datetime import date, datetime, timedelta

CUT = date(2026, 12, 2)
HOL = {date(2026, 9, 2)}
FAMILY = {"POS": "POS", "WEB": "WEB", "SHOPEE": "MARKETPLACE", "TIKTOK": "MARKETPLACE", "LAZADA": "MARKETPLACE",
          "SFOOD": "FOOD", "GRAB": "FOOD"}


def is_bd(d):
    return d.weekday() < 5 and d not in HOL


def next_bd(d):
    d += timedelta(days=1)
    while not is_bd(d):
        d += timedelta(days=1)
    return d


def add_bd(d, n):
    for _ in range(n):
        d = next_bd(d)
    return d


def base_day(ts, cutoff_hour):
    d = ts.date()
    if not is_bd(d) or ts.hour >= cutoff_hour:
        d = next_bd(d)
    return d


def expected_date(ts, cutoff_hour, sla):
    return add_bd(base_day(ts, cutoff_hour), sla)


def overdue(exp):
    """Appendix A: overdue when the cut-off date is later than expected + 1 business day."""
    return CUT > next_bd(exp)


def pct(amount, bps):
    return (amount * bps + 5000) // 10000


def norm_name(s):
    """Upper-case, accent-free comparison form of a name (used only to compare, never printed)."""
    import unicodedata
    s = unicodedata.normalize("NFKD", (s or "").replace("\u0111", "d").replace("\u0110", "D"))
    return re.sub(r"[^A-Z ]", "", "".join(ch for ch in s if not unicodedata.combining(ch)).upper()).strip()


STATUS_RANK = {"success": 0, "collected_by_carrier": 0, "held": 1, "partial": 2, "pending": 3, "failed": 4}


def pay_key(p):
    """Which payment speaks for an order: by status first, then by time (never by file order)."""
    return (STATUS_RANK.get(p["status"], 9), p["completed_at"] or p["initiated_at"], p["provider_txn_id"])


def i(x):
    return int(x) if x not in ("", None) else 0


def ts(x):
    return datetime.fromisoformat(x) if x else None


class Data:
    pass


def rd(root, rel):
    with open(os.path.join(root, rel), newline="", encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def load(root):
    D = Data()
    D.root = root
    D.merchants = {r["merchant_id"]: r for r in rd(root, "data/merchants.csv")}
    D.orders = {r["order_id"]: r for r in rd(root, "data/sales_orders.csv")}
    D.lines = rd(root, "data/order_lines.csv")
    D.payments = rd(root, "data/payments.csv")
    D.refunds = rd(root, "data/refunds.csv")
    D.cod = {r["order_id"]: r for r in rd(root, "data/cod_shipments.csv")}
    D.settlements = {r["settlement_id"]: r for r in rd(root, "data/settlements.csv")}
    D.sl = rd(root, "data/settlement_lines.csv")
    D.bank = rd(root, "data/bank_statement.csv")
    D.gl = rd(root, "data/gl_journal.csv")
    D.ar = {r["order_id"]: r for r in rd(root, "data/ar_subledger.csv")}
    D.cash = rd(root, "data/cash_drawer_daily.csv")
    D.tickets = rd(root, "data/ops_tickets.csv")
    D.contracts = rd(root, "reference/merchant_provider_contracts.csv")
    D.rc = {r["root_cause_code"]: r for r in rd(root, "reference/root_causes.csv")}
    D.practice = rd(root, "practice_set/practice_t2_payouts.csv")
    # joins
    D.ref2order = {}
    for oid, o in D.orders.items():
        D.ref2order[(o["merchant_id"], o["channel_order_ref"].strip())] = oid
    D.pay_by_id = {p["payment_id"]: p for p in D.payments}
    D.pay_by_txn = {p["provider_txn_id"]: p for p in D.payments}
    for p in D.payments:
        p["true_order"] = D.ref2order.get((p["merchant_id"], p["provider_order_ref"].strip()), p["order_id"])
    D.pays = defaultdict(list)       # by true (gateway) order
    D.pays_oms = defaultdict(list)   # by OMS order_id
    for p in D.payments:
        D.pays[p["true_order"]].append(p)
        D.pays_oms[p["order_id"]].append(p)
    for v in list(D.pays.values()) + list(D.pays_oms.values()):
        v.sort(key=pay_key)
    D.sl_by_txn = defaultdict(list)
    for l in D.sl:
        if l["provider_txn_id"]:
            D.sl_by_txn[l["provider_txn_id"]].append(l)
    D.refunds_by_order = defaultdict(list)
    for r in D.refunds:
        D.refunds_by_order[r["order_id"]].append(r)
    D.gl_by_order = defaultdict(list)
    for g in D.gl:
        D.gl_by_order[g["order_id"]].append(g)
    return D


def is_capture(p):
    return p["status"] == "success" or (p["status"] == "collected_by_carrier" and p["method_code"] == "COD")


def contract_rows(D, merchant, provider, day):
    d = day.isoformat()
    return [c for c in D.contracts if c["merchant_id"] == merchant and c["provider_code"] == provider
            and c["effective_from"] <= d and (not c["effective_to"] or d <= c["effective_to"])]


def fee_of(c, payable):
    return pct(payable, i(c["percent_bps"])) + pct(payable, i(c["payment_fee_bps"])) + i(c["fixed_fee_vnd"])


def forecast(D, oid, caps=None):
    """Contractual net and expected payout date for one order from its captures (gateway-linked).

    Returns dict: cap (first capture), contract, net, exp, rail_undetermined, fee, commission, withholding, start.
    net/exp are None when there is no capture; net is None when the card rail cannot be determined
    (net_assumed gives the domestic-rail figure, to be labelled an assumption).
    """
    o = D.orders[oid]
    if caps is None:
        caps = [p for p in D.pays.get(oid, []) if is_capture(p)]
    if not caps:
        return None
    caps = sorted(caps, key=lambda p: (p["completed_at"] or p["initiated_at"]))
    p = caps[0]
    cod = p["method_code"] == "COD"
    start = ts(o["order_time"]) if cod else ts(p["completed_at"] or p["initiated_at"])
    cs = contract_rows(D, o["merchant_id"], p["provider_code"], start.date())
    payable = i(o["customer_payable_vnd"])
    basis = i(o["seller_basis_vnd"])
    charged = {-i(l["amount_vnd"]) for l in D.sl_by_txn.get(p["provider_txn_id"], []) if l["line_type"] == "payment_fee"}
    if p["method_code"] != "ESCROW":
        charged.add(i(p["fee_vnd"]))
    undetermined = False
    if len(cs) > 1:
        m = [c for c in cs if fee_of(c, payable) in charged]
        if m:
            c = m[0]
        else:
            undetermined = True
            c = next((x for x in cs if x["rail_code"] != "CARD_INT"), cs[0])
    else:
        c = cs[0]
    fee = fee_of(c, payable)
    comm = pct(basis, i(c["commission_bps"]))
    wh = pct(basis, i(c["withholding_bps"]))
    net = basis + i(o["discount_platform_vnd"]) + i(o["shipping_customer_vnd"]) - fee - comm - wh - i(o["shipping_merchant_vnd"])
    exp = expected_date(start, i(c["cutoff_hour"]), i(c["sla_business_days"]))
    return dict(cap=p, caps=caps, contract=c, net=None if undetermined else net, net_assumed=net, exp=exp,
                undetermined=undetermined, fee=fee, commission=comm, withholding=wh, start=start,
                basis=basis, payable=payable)


def gate(D):
    """Reproduce the 50 practice orders. Prints the score; exits non-zero if not 50/50 on both columns."""
    okn = okd = 0
    bad = []
    for r in D.practice:
        f = forecast(D, r["order_id"])
        net = "" if (f is None or f["net"] is None) else str(f["net"])
        dt = "" if f is None else f["exp"].isoformat()
        a = net == r["contractual_net_vnd"]
        b = dt == r["expected_payout_date"]
        okn += a
        okd += b
        if not (a and b):
            bad.append((r["order_id"], net, r["contractual_net_vnd"], dt, r["expected_payout_date"]))
    n = len(D.practice)
    print(f"PRACTICE SET GATE: net {okn} of {n}, date {okd} of {n}")
    for b in bad:
        print("  MISMATCH", b)
    if okn != n or okd != n:
        print("GATE FAILED: results below are not trustworthy")
        sys.exit(2)
    print()


def entry(file):
    """Standard script start: returns loaded data after the gate."""
    if len(sys.argv) != 2:
        print("usage: python3 -I -B research/dataset-study/scripts/<script>.py <dataset path>")
        sys.exit(1)
    D = load(sys.argv[1])
    gate(D)
    return D


def table(rows, headers):
    w = [max(len(str(h)), *(len(str(r[k])) for r in rows)) if rows else len(str(h)) for k, h in enumerate(headers)]
    print("| " + " | ".join(str(h).ljust(w[k]) for k, h in enumerate(headers)) + " |")
    print("|" + "|".join("-" * (x + 2) for x in w) + "|")
    for r in rows:
        print("| " + " | ".join(str(r[k]).ljust(w[k]) for k in range(len(headers))) + " |")
    print()
