"""Faithful copy of the per-order labelling behind note 05 (docs/research/05-exception-landscape.md), used only to list
where that rough scan's labels differ from this study. Logic unchanged, wrapped in a function. Not trusted."""
import csv, re
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta
from pathlib import Path


def scan(root):
    root = Path(root)
    def load(rel):
        with open(root / rel, newline="", encoding="utf-8-sig") as f:
            return list(csv.DictReader(f))
    so = {r["order_id"]: r for r in load("data/sales_orders.csv")}
    mer = {r["merchant_id"]: r for r in load("data/merchants.csv")}
    pay = load("data/payments.csv"); sl = load("data/settlement_lines.csv"); bs = load("data/bank_statement.csv")
    ref = load("data/refunds.csv"); ar = {r["order_id"]: r for r in load("data/ar_subledger.csv")}
    ctr = load("reference/merchant_provider_contracts.csv"); cash = load("data/cash_drawer_daily.csv")
    CUT = date(2026, 12, 2); HOL = {date(2026, 9, 2)}
    def is_bd(d): return d.weekday() < 5 and d not in HOL
    def next_bd(d):
        d += timedelta(days=1)
        while not is_bd(d): d += timedelta(days=1)
        return d
    def expected(ts, cutoff, sla):
        d = ts.date()
        if not is_bd(d) or ts.hour >= cutoff: d = next_bd(d)
        for _ in range(sla): d = next_bd(d)
        return d
    def pct(a, b): return (a * b + 5000) // 10000
    ref2ord = {(r["merchant_id"], r["channel_order_ref"].strip()): oid for oid, r in so.items()}
    def true_order(p): return ref2ord.get((p["merchant_id"], p["provider_order_ref"].strip()), p["order_id"])
    by_order = defaultdict(list); mapped_wrong = set()
    for p in pay:
        t = true_order(p); by_order[t].append(p)
        if t != p["order_id"]: mapped_wrong.add(t); mapped_wrong.add(p["order_id"])
    lines_by_txn = defaultdict(list)
    for l in sl:
        if l["provider_txn_id"]: lines_by_txn[l["provider_txn_id"]].append(l)
    cb = defaultdict(int)  # chargeback debits on the statement, keyed by merchant + channel order ref
    for b in bs:
        m = re.match(r"CHARGEBACK (\S+)", b["description"])
        if m: cb[(b["merchant_id"], m.group(1))] += int(b["amount_vnd"])
    refunded = {r["order_id"] for r in ref}
    unapplied = defaultdict(list)  # bank credits with no payout link that look like customer transfers
    for b in bs:
        if not b["end_to_end_id"] and int(b["amount_vnd"]) > 0 and not any(k in b["description"] for k in ("TRA LAI", "BO SUNG VON")):
            unapplied[b["merchant_id"]].append(int(b["amount_vnd"]))
    FAMILY = {"POS": "in-store", "WEB": "own website", "SHOPEE": "marketplace", "TIKTOK": "marketplace", "LAZADA": "marketplace", "SFOOD": "food delivery", "GRAB": "food delivery"}
    rows = []
    for oid, o in so.items():
        I = lambda k: int(o[k] or 0)
        ps = by_order.get(oid, []); caps = [p for p in ps if p["status"] in ("success", "collected_by_carrier")]
        seg = mer[o["merchant_id"]]["business_type"]; fam = FAMILY[o["channel_code"]]
        method = (caps or ps or [{"method_code": "none"}])[0]["method_code"]
        attributed = sum(int(l["amount_vnd"]) for p in ps for l in lines_by_txn.get(p["provider_txn_id"], []))
        attributed += cb.get((o["merchant_id"], o["channel_order_ref"].strip()), 0)
        ltypes = Counter(l["line_type"] for p in ps for l in lines_by_txn.get(p["provider_txn_id"], []))
        kind, exp = "ok", 0
        if oid in mapped_wrong: kind = "wrong order link"
        elif not caps:
            st = ps[0]["status"] if ps else "no payment record"
            if st == "partial": kind, exp = "customer underpaid", I("customer_payable_vnd") - int(ps[0]["amount_vnd"])
            elif st == "held": kind, exp = "provider hold", I("customer_payable_vnd")
            elif st == "pending":
                if I("customer_payable_vnd") in unapplied[o["merchant_id"]]: kind = "transfer received, not matched"
                else: kind, exp = "transfer not received", I("customer_payable_vnd")
            elif o["oms_payment_status"] == "paid": kind, exp = "marked paid, no money", I("customer_payable_vnd")
            else: kind = "unpaid, known"
        else:
            p = min(caps, key=lambda r: r["completed_at"] or r["initiated_at"])
            ts = datetime.fromisoformat(o["order_time"] if p["method_code"] == "COD" else (p["completed_at"] or p["initiated_at"]))
            cs = [c for c in ctr if c["merchant_id"] == o["merchant_id"] and c["provider_code"] == p["provider_code"]
                  and c["effective_from"] <= ts.date().isoformat() and (not c["effective_to"] or ts.date().isoformat() <= c["effective_to"])]
            paid = I("customer_payable_vnd")
            def fee_of(c): return pct(paid, int(c["percent_bps"])) + pct(paid, int(c["payment_fee_bps"])) + int(c["fixed_fee_vnd"])
            charged = {-int(l["amount_vnd"]) for l in lines_by_txn.get(p["provider_txn_id"], []) if l["line_type"] == "payment_fee"} | {int(p["fee_vnd"] or 0)}
            c = next((x for x in cs if fee_of(x) in charged), None) or next((x for x in cs if x["rail_code"] != "CARD_INT"), cs[0])
            b = I("seller_basis_vnd")
            net = b + I("discount_platform_vnd") + I("shipping_customer_vnd") - fee_of(c) - pct(b, int(c["commission_bps"])) - pct(b, int(c["withholding_bps"])) - I("shipping_merchant_vnd")
            due = expected(ts, int(c["cutoff_hour"]), int(c["sla_business_days"])); overdue = CUT > next_bd(due)
            a = ar[oid]
            if p["method_code"] == "CASH": kind = "ok"
            elif o["fulfillment_status"] == "cancelled" and oid not in refunded and attributed > 0: kind, exp = "cancelled, customer not refunded", -attributed
            elif len(caps) > 1 and attributed > net: kind, exp = "charged twice", net - attributed
            elif oid in refunded: kind = "refunded" + ("" if int(a["revenue_511_vnd"] or 0) == 0 else ", books not reversed")
            elif not lines_by_txn.get(p["provider_txn_id"]):
                if overdue: kind, exp = ("COD not remitted" if p["method_code"] == "COD" else "payout overdue"), net
                else: kind = "in transit (within window)"
            elif (o["merchant_id"], o["channel_order_ref"].strip()) in cb: kind, exp = "chargeback", net - attributed
            elif attributed < net:
                if ltypes["penalty"]: kind = "penalty deducted"
                elif fee_of(c) not in charged: kind = "fee above contract"
                elif net - attributed == I("shipping_customer_vnd") and I("shipping_customer_vnd"): kind = "shipping left out of payout"
                elif net - attributed == I("discount_platform_vnd") and I("discount_platform_vnd"): kind = "subsidy left out of payout"
                else: kind = "short, unexplained"
                exp = net - attributed
            elif attributed > net: kind, exp = "over, unexplained", net - attributed
            elif int(a["open_ar_vnd"] or 0) != 0 or int(a["liability_3387_vnd"] or 0) != 0: kind = "books only (money correct)"
        rows.append((oid, seg, fam, o["channel_code"], method, kind, exp, o["merchant_id"]))

    return rows
