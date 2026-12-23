"""Section E: settlement behaviour against the expected payout date.  Run: python3 -I s04_settlement.py <dataset path>"""
import os, sys, statistics
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from engine import *

D = entry(__file__)
recs = build(D)


def bd_offset(exp, act):
    """Signed business-day distance from expected to actual (0 = same day; positive = late)."""
    if act == exp:
        return 0
    sign = 1
    a, b = exp, act
    if act < exp:
        a, b, sign = act, exp, -1
    n = 0
    d = a
    while d < b:
        d += timedelta(days=1)
        if is_bd(d):
            n += 1
    return sign * n


def klass(exp, act):
    if act < exp:
        return "early"
    if act == exp:
        return "on time"
    if act <= next_bd(exp):
        return "within grace"
    return "late (past grace)"


# per payment (first sale line of each capture) so duplicate captures are each counted once
rows_pay = []
for p in D.payments:
    if not is_capture(p) or p["method_code"] == "CASH":
        continue
    sales = [l for l in D.sl_by_txn.get(p["provider_txn_id"], []) if l["line_type"] == "sale"]
    if not sales:
        continue
    f = forecast(D, p["true_order"], caps=[p])
    act = date.fromisoformat(D.settlements[sales[0]["settlement_id"]]["settlement_date"])
    rows_pay.append((p, f, act))
print("== E1. Actual settlement date against expected payout date, per provider (settled non-cash payments) ==")
print(f"payments with a payout: {len(rows_pay)} (capture payments, cash excluded; includes both captures of the 15 duplicates)")
prov = defaultdict(list)
for p, f, act in rows_pay:
    prov[p["provider_code"]].append((p, f, act))
rows = []
tot = Counter()
for pr in sorted(prov):
    xs = prov[pr]
    c = Counter(klass(f["exp"], act) for p, f, act in xs)
    off = [bd_offset(f["exp"], act) for p, f, act in xs]
    cal = [(act - f["start"].date()).days for p, f, act in xs]
    tot.update(c)
    rows.append((pr, xs[0][0]["method_code"], len(xs), c["early"], c["on time"], c["within grace"], c["late (past grace)"], f"{statistics.mean(off):+.2f}", min(off), max(off), f"{statistics.median(cal):.0f}", max(cal)))
table(rows, ["provider", "method", "payouts", "early", "on time", "within grace", "late (past grace)", "mean offset (bd)", "min", "max", "median calendar days txn->payout", "max"])
print("total:", dict(tot), "of", len(rows_pay))
c2 = Counter()
for p, f, act in rows_pay:
    c2[bd_offset(f["exp"], act)] += 1
print("distribution of offset in business days (negative = early):", dict(sorted(c2.items())))
print("payouts after the SLA but before the cut-off ('paid late'):", sum(1 for p, f, act in rows_pay if act > f["exp"]), "; early:", sum(1 for p, f, act in rows_pay if act < f["exp"]))
print("note: payout day equals the expected day for the majority; lateness never appears on paid orders in this data (see E2), it appears only as money not yet paid (SETTLEMENT_LATE, COD_NOT_REMITTED, hold).\n")

print("== E2. Orders paid late but before the cut-off ==")
late = [(p, f, act) for p, f, act in rows_pay if act > f["exp"]]
rows = [(p["true_order"], p["provider_code"], f["exp"].isoformat(), act.isoformat(), bd_offset(f["exp"], act), klass(f["exp"], act), p["amount_vnd"]) for p, f, act in sorted(late, key=lambda x: x[0]["true_order"])]
table(rows[:40], ["order", "provider", "expected", "paid on", "bd late", "class", "amount"]) if rows else print("none")
print(f"count {len(late)}")
early_ = [(p, f, act) for p, f, act in rows_pay if act < f["exp"]]
print("early payouts:", len(early_), "by provider:", dict(Counter(p["provider_code"] for p, f, act in early_)), "; examples", [(p["true_order"], f["exp"].isoformat(), act.isoformat()) for p, f, act in early_[:5]])
print("COD carriers: remittance against expected_remit_date (cod_shipments):")
rows = []
for car in ("GHN", "GHTK", "JNT"):
    xs = [s for s in D.cod.values() if s["carrier"] == car]
    rem = [s for s in xs if s["remittance_status"] == "remitted"]
    rows.append((car, len(xs), len(rem), sum(1 for s in rem if s["remitted_at"][:10] > s["expected_remit_date"]), sum(1 for s in rem if s["remitted_at"][:10] == s["expected_remit_date"]), sum(1 for s in xs if s["remittance_status"] == "pending")))
table(rows, ["carrier", "shipments", "remitted", "remitted after expected", "remitted on expected day", "pending"])
cod_pay = [(p, f, act) for p, f, act in rows_pay if p["method_code"] == "COD"]
print("remitted COD payments joined to a payout line: ", len(cod_pay), "; payout date equals shipment remitted_at date on", sum(1 for p, f, act in cod_pay if D.cod[p["true_order"]]["remitted_at"][:10] == act.isoformat()), "; equals expected_remit_date on", sum(1 for p, f, act in cod_pay if D.cod[p["true_order"]]["expected_remit_date"] == act.isoformat()), "\n")

print("== E3. In-transit set at the cut-off ==")
it = [r for r in recs.values() if r["primary"] == "IN_TRANSIT"]
print(f"IN_TRANSIT orders {len(it)}; contractual net at stake {sum(r['net'] for r in it if 'net' in r):,} (the one order not yet collected has no net)")
paid = [r for r in it if r["caps"]]
print(f"with a capture: {len(paid)}; undelivered COD, no capture: {len(it)-len(paid)}")
rows = []
byp = defaultdict(list)
for r in paid:
    byp[r["caps"][0]["provider_code"]].append(r)
for pr in sorted(byp):
    xs = byp[pr]
    ex = Counter(r["f"]["exp"] for r in xs)
    rows.append((pr, xs[0]["caps"][0]["method_code"], len(xs), f"{sum(r['net'] for r in xs):,}", min(ex).isoformat(), max(ex).isoformat(), sum(1 for r in xs if r["f"]["exp"] < CUT), sum(1 for r in xs if r["f"]["exp"] >= CUT)))
table(rows, ["provider", "method", "orders", "contractual net VND", "earliest expected", "latest expected", "expected before cut-off (inside by grace)", "expected on/after cut-off day"])
rows = []
ex = Counter(r["f"]["exp"] for r in paid)
for d_ in sorted(ex):
    rows.append((d_.isoformat(), d_.strftime("%a"), ex[d_], f"{sum(r['net'] for r in paid if r['f']['exp']==d_):,}", ("inside only because of the grace day" if d_ < CUT else "due on the cut-off day itself (not later than it)") if d_ <= CUT else "not yet due"))
table(rows, ["expected payout date", "day", "orders", "net VND", "reason it is not overdue"])
print("overdue boundary: overdue iff expected date + 1 business day < 2 Dec 2026, i.e. expected on or before Mon 30 Nov; the latest overdue expected date:", max(r["f"]["exp"] for r in recs.values() if r["primary"] in ("SETTLEMENT_LATE", "COD_NOT_REMITTED")).isoformat(),
      "; earliest in-window expected date:", min(r["f"]["exp"] for r in paid).isoformat(), "; orders expected on 28-30 Nov (weekend/Monday): ", sum(1 for r in recs.values() if r["f"] and date(2026, 11, 28) <= r["f"]["exp"] <= date(2026, 11, 30) and not (r["L"] or r["caps"][0]["method_code"] == "CASH")))
print("COD in-window (12 of 37 collected_by_carrier): by carrier", dict(Counter(r["caps"][0]["provider_code"] for r in paid if r["caps"][0]["method_code"] == "COD")), "; overdue COD by carrier", dict(Counter(r["caps"][0]["provider_code"] for r in recs.values() if r["primary"] == "COD_NOT_REMITTED")))
print("COD overdue by days past expected (calendar):", sorted((CUT - r["f"]["exp"]).days for r in recs.values() if r["primary"] == "COD_NOT_REMITTED")[:3], "...", sorted((CUT - r["f"]["exp"]).days for r in recs.values() if r["primary"] == "COD_NOT_REMITTED")[-3:])
print("by channel family:", dict(Counter(FAMILY[r["o"]["channel_code"]] for r in it)), "; by business type:", dict(Counter(D.merchants[r["o"]["merchant_id"]]["business_type"] for r in it)))
late_ = [r for r in recs.values() if r["primary"] == "SETTLEMENT_LATE"]
print("SETTLEMENT_LATE by provider:", dict(Counter(r["caps"][0]["provider_code"] for r in late_)), "; by days past expected (calendar) min/max", min((CUT - r["f"]["exp"]).days for r in late_), max((CUT - r["f"]["exp"]).days for r in late_))
print("the 26 captured orders still in fulfilment (not yet delivered): in-transit bucket", sum(1 for r in it if r["o"]["fulfillment_status"] == "in_transit"), "of 27 in_transit orders; payment is captured so the SLA clock runs from payment, not delivery")
