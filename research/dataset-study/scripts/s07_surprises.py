"""Section H: inconsistencies, document-versus-data disagreements, rule sensitivity.  Run: python3 -I s07_surprises.py <dataset path>"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common
from engine import *

D = entry(__file__)
recs = build(D)

print("== H1. Claims in docs/research/02-dataset.md and the package documents, checked against the data ==")
checks = []


def chk(name, claim, got):
    checks.append((name, claim, got, "agree" if claim == got else "DIFFERS"))


chk("orders by channel", {"POS": 1171, "WEB": 516, "SHOPEE": 197, "TIKTOK": 168, "SFOOD": 122, "GRAB": 113, "LAZADA": 113}, dict(Counter(o["channel_code"] for o in D.orders.values())))
chk("fulfilment", {"delivered": 2338, "in_transit": 27, "returned": 20, "cancelled": 15}, dict(Counter(o["fulfillment_status"] for o in D.orders.values())))
chk("payments by status", {"success": 2296, "collected_by_carrier": 37, "pending": 26, "partial": 18, "held": 15, "failed": 5}, dict(Counter(p["status"] for p in D.payments)))
chk("payments by method", {"ESCROW": 713, "EWALLET": 402, "VIETQR": 329, "CARD": 269, "CASH": 213, "QR_GATEWAY": 171, "TRANSFER": 154, "COD": 146}, dict(Counter(p["method_code"] for p in D.payments)))
chk("settlement line types", {"sale": 1869, "payment_fee": 1263, "commission": 619, "withholding": 299, "shipping_fee": 280, "platform_subsidy": 279, "adjustment": 24, "refund": 20, "penalty": 15}, dict(Counter(l["line_type"] for l in D.sl)))
chk("payout lines joined by txn id", 4644, sum(1 for l in D.sl if l["provider_txn_id"] in D.pay_by_txn and l["provider_txn_id"]))
nonpay = [b for b in D.bank if not b["end_to_end_id"]]
chk("non-payout bank lines 324", 324, len(nonpay))
chk("two successful captures", 15, sum(1 for o in D.orders if len([p for p in D.pays.get(o, []) if p["status"] == "success"]) > 1))
chk("orders with no payment row by OMS id", 18, sum(1 for o in D.orders if not D.pays_oms.get(o)))
chk("... of which OMS paid+settled / unpaid", (10, 8), (sum(1 for o in D.orders if not D.pays_oms.get(o) and D.orders[o]["oms_payment_status"] == "paid"), sum(1 for o in D.orders if not D.pays_oms.get(o) and D.orders[o]["oms_payment_status"] == "unpaid")))
chk("ESCROW success rows where net != amount - fee", 315, sum(1 for p in D.payments if p["method_code"] == "ESCROW" and p["status"] == "success" and i(p["net_vnd"]) != i(p["amount_vnd"]) - i(p["fee_vnd"])))
esc_ok = 0
for p in D.payments:
    if p["method_code"] == "ESCROW" and p["status"] == "success":
        f_ = forecast(D, p["true_order"])
        esc_ok += i(p["fee_vnd"]) == f_["fee"] + f_["commission"] + f_["withholding"] + i(D.orders[p["true_order"]]["shipping_merchant_vnd"])
chk("ESCROW fee_vnd = contract payment fee+commission+withholding+merchant shipping (705)", 705, esc_ok)
chk("net_vnd on ESCROW = seller basis + subsidy - fee", 705, sum(1 for p in D.payments if p["method_code"] == "ESCROW" and p["status"] == "success" and i(p["net_vnd"]) == i(D.orders[p["true_order"]]["seller_basis_vnd"]) + i(D.orders[p["true_order"]]["discount_platform_vnd"]) - i(p["fee_vnd"])))
chk("COD shipments remitted/pending", (108, 38), (sum(1 for s in D.cod.values() if s["remittance_status"] == "remitted"), sum(1 for s in D.cod.values() if s["remittance_status"] == "pending")))
chk("pending COD: overdue/in window/not delivered", (25, 12, 1), (sum(1 for r in recs.values() if r["primary"] == "COD_NOT_REMITTED"), sum(1 for r in recs.values() if r["caps"] and r["caps"][0]["method_code"] == "COD" and r["caps"][0]["status"] == "collected_by_carrier" and r["primary"] == "IN_TRANSIT"), sum(1 for r in recs.values() if r["ps"] and r["ps"][0]["status"] == "pending" and r["ps"][0]["method_code"] == "COD")))
chk("cash: counted days, short days, shortage", (202, 15, 1022000), (len(D.cash), sum(1 for r in D.cash if i(r["variance_vnd"]) < 0), -sum(i(r["variance_vnd"]) for r in D.cash if i(r["variance_vnd"]) < 0)))
chk("open AR orders / 3387 orders", (451, 18), (sum(1 for a in D.ar.values() if i(a["open_ar_vnd"])), sum(1 for a in D.ar.values() if i(a["liability_3387_vnd"]))))
chk("tickets total/open/closed/claimed 0", (226, 185, 41, 226), (len(D.tickets), sum(1 for t in D.tickets if t["status"] == "open"), sum(1 for t in D.tickets if t["status"] == "closed"), sum(1 for t in D.tickets if t["amount_claimed_vnd"] == "0")))
chk("orders per merchant 59..61", (59, 61), (min(Counter(o["merchant_id"] for o in D.orders.values()).values()), max(Counter(o["merchant_id"] for o in D.orders.values()).values())))
chk("none of 108 remitted after expected", 0, sum(1 for s in D.cod.values() if s["remitted_at"] and s["remitted_at"][:10] > s["expected_remit_date"]))
chk("shipments expected_remit_date = order-time rule", 145, sum(1 for oid, s in D.cod.items() if forecast(D, oid) and forecast(D, oid)["exp"].isoformat() == s["expected_remit_date"]))
chk("bank value_date = booking_date", 0, sum(1 for b in D.bank if b["value_date"] != b["booking_date"]))
chk("all settlements paid", {"paid": 1695}, dict(Counter(s["status"] for s in D.settlements.values())))
table([(a, str(b), str(c), d) for a, b, c, d in checks], ["claim", "documented", "recomputed", "result"])
print("Rows marked DIFFERS (if any) are explained in findings.md.\n")

print("== H2. Which timestamp starts the SLA clock: completed_at or initiated_at? ==")
n_diff = 0
rows = []
for p in D.payments:
    if not is_capture(p) or p["method_code"] in ("CASH", "COD"):
        continue
    f = forecast(D, p["true_order"], caps=[p])
    alt = expected_date(ts(p["initiated_at"]), i(f["contract"]["cutoff_hour"]), i(f["contract"]["sla_business_days"]))
    if alt != f["exp"]:
        sd = [l for l in D.sl_by_txn.get(p["provider_txn_id"], []) if l["line_type"] == "sale"]
        act = date.fromisoformat(D.settlements[sd[0]["settlement_id"]]["settlement_date"]) if sd else None
        rows.append((p["true_order"], p["provider_code"], p["initiated_at"][11:19], p["completed_at"][11:19], f["exp"].isoformat(), alt.isoformat(), act.isoformat() if act else "no payout yet", "initiated" if act == alt else ("completed" if act == f["exp"] else "-"), "practice set" if p["true_order"] in {r["order_id"] for r in D.practice} else ""))
table(rows, ["order", "provider", "initiated at", "completed at", "expected (completed_at)", "expected (initiated_at)", "actual payout", "actual follows", "in practice set"])
print(f"captures where the two clocks give different expected dates: {len(rows)}; actual payout followed initiated_at on {sum(1 for r in rows if r[7]=='initiated')}, completed_at on {sum(1 for r in rows if r[7]=='completed')}")
print("practice set: with initiated_at as the clock, the practice score would be", end=" ")
ok = 0
for r in D.practice:
    f = forecast(D, r["order_id"])
    if f is None:
        ok += r["expected_payout_date"] == ""
        continue
    p = f["cap"]
    st = ts(D.orders[r["order_id"]]["order_time"]) if p["method_code"] == "COD" else ts(p["initiated_at"])
    ok += expected_date(st, i(f["contract"]["cutoff_hour"]), i(f["contract"]["sla_business_days"])) .isoformat() == r["expected_payout_date"]
print(f"{ok} of 50 on dates\n")

print("== H3. Sensitivity of the overdue verdict to rule details (orders whose verdict or date changes) ==")
caps_ = [(oid, r) for oid, r in recs.items() if r["f"] and r["caps"][0]["method_code"] != "CASH" and not r["L"]]
base = {oid for oid, r in caps_ if overdue(r["f"]["exp"])}
no_grace = {oid for oid, r in caps_ if CUT > r["f"]["exp"]}
print(f"unpaid captured non-cash orders: {len(caps_)}; overdue with 1 business day grace: {len(base)}; overdue if grace were ignored: {len(no_grace)} (+{len(no_grace - base)} false alarms, net {sum(recs[o]['net'] for o in no_grace - base):,})")
cal_grace = {oid for oid, r in caps_ if CUT > r["f"]["exp"] + timedelta(days=1)}
print(f"overdue if grace were one calendar day: {len(cal_grace)} (difference {len(cal_grace ^ base)} orders)")
common.HOL = set()
chg = sum(1 for oid, r in recs.items() if r["f"] and expected_date(r["f"]["start"] if r["caps"][0]["method_code"] != "COD" else ts(r["o"]["order_time"]), i(r["f"]["contract"]["cutoff_hour"]), i(r["f"]["contract"]["sla_business_days"])) != r["f"]["exp"])
common.HOL = {date(2026, 9, 2)}
print(f"expected dates that change if 2 Sep were treated as a normal business day: {chg}; captures that start on 2 Sep: {sum(1 for r in recs.values() if r['f'] and r['f']['start'].date()==date(2026,9,2))}")
hr = sum(1 for r in recs.values() if r["f"] and r["f"]["start"].hour == i(r["f"]["contract"]["cutoff_hour"]) and r["caps"][0]["method_code"] != "CASH")
ex0 = sum(1 for r in recs.values() if r["f"] and r["caps"][0]["method_code"] != "CASH" and r["f"]["start"].hour == i(r["f"]["contract"]["cutoff_hour"]) and r["f"]["start"].minute == 0 and r["f"]["start"].second == 0)
print(f"captures that start between 17:00:00 and 17:59:59 (the rule moves them to the next business day): {hr}; starting at exactly 17:00:00 (where 'at' versus 'after' would differ): {ex0}")
cod_alt = sum(1 for oid, s in D.cod.items() if D.orders[oid]["delivered_at"] and forecast(D, oid) and expected_date(ts(D.orders[oid]["delivered_at"]), 17, 7).isoformat() != forecast(D, oid)["exp"].isoformat())
print(f"COD: expected remittance date differs on {cod_alt} of 145 shipments if the clock started at delivery instead of order time (order time reproduces all 145)")
print(f"overdue COD under the delivery clock would be: {sum(1 for oid, s in D.cod.items() if s['remittance_status']=='pending' and D.orders[oid]['delivered_at'] and overdue(expected_date(ts(D.orders[oid]['delivered_at']), 17, 7)))} (against 25 under the order-time clock)\n")

print("== H4. The practice set and the three fixed orders ==")
pset = {r["order_id"] for r in D.practice}
print("practice orders by this study's primary bucket:", dict(sorted(Counter(recs[o]["primary"] for o in pset).items())))
print("practice orders with blank net/date:", sum(1 for r in D.practice if not r["contractual_net_vnd"]), "blank date:", sum(1 for r in D.practice if not r["expected_payout_date"]), "; blank net but date given:", [r["order_id"] for r in D.practice if not r["contractual_net_vnd"] and r["expected_payout_date"]])
print("if held and partial payments counted as captures the practice score would be:", end=" ")
bad = 0
for r in D.practice:
    ps = D.pays.get(r["order_id"], [])
    nocap = [p for p in ps if p["status"] in ("held", "partial")]
    if nocap and not [p for p in ps if is_capture(p)]:
        bad += 1
print(f"{50-bad} of 50 (practice contains {bad} held/partial orders that the reference leaves blank)")
print("fixed orders re-derived:")
for oid in ("ORD-00047", "ORD-00373", "ORD-02186"):
    r = recs[oid]
    print(f"   {oid}: bucket {r['primary']}, net {r['net']:,}, expected {r['f']['exp']}, overdue {overdue(r['f']['exp'])}, exposure {r['hits'].get(r['primary'],0):,}, practice set contains it: {oid in pset}")
print()

print("== H5. Card rail undetermined ==")
rows = []
tot_d = tot_i = 0
for oid, r in recs.items():
    if r["f"] and r["f"]["undetermined"]:
        cs = {c["rail_code"]: fee_of(c, i(r["o"]["customer_payable_vnd"])) for c in contract_rows(D, r["o"]["merchant_id"], "ONEPAY", r["f"]["start"].date())}
        ch = -r["lt"]["payment_fee"]
        rows.append((oid, ch, ch - cs["CARD_DOM"], ch - cs["CARD_INT"], "round (x1000) only under " + ("domestic" if (ch - cs["CARD_DOM"]) % 1000 == 0 else "international" if (ch - cs["CARD_INT"]) % 1000 == 0 else "neither")))
        tot_d += ch - cs["CARD_DOM"]
        tot_i += ch - cs["CARD_INT"]
table(rows, ["order", "fee charged", "excess (domestic rail)", "excess (international rail)", "which reading gives a round excess"])
print(f"total excess: {tot_d:,} under the Appendix A domestic fallback, {tot_i:,} if the international rail were right; practice reference leaves net blank for the same situation (ORD-00223 is one of them)\n")

print("== H6. Other inconsistencies seen ==")
rf = [(rf["refund_id"], rf["order_id"], i(rf["amount_vnd"]), i(D.orders[rf["order_id"]]["customer_payable_vnd"]), i(D.orders[rf["order_id"]]["discount_platform_vnd"])) for rf in D.refunds if i(rf["amount_vnd"]) != i(D.orders[rf["order_id"]]["customer_payable_vnd"])]
print("refund larger than the customer paid:", rf, "(refund = payable + 2 x platform subsidy; the customer is refunded more than was charged)")
print("negative payout batches marked status 'paid':", sum(1 for s in D.settlements.values() if i(s["net_vnd"]) < 0), "; the dictionary says net_vnd is 'the credit if it is a payout'; these are debits to the merchant account")
print("journal posting time minus order time: always 30 minutes (also on remitted COD journals that already contain the bank receipt); e-invoice issue time: always 20 minutes")
print("promise_deliver_by: marketplace/food orders delivered late 148 of 697, none penalised; the 15 penalties all sit on on-time orders (see D1)")
print("orders in_transit by fulfilment but already paid, invoiced and settling:", sum(1 for r in recs.values() if r["o"]["fulfillment_status"] == "in_transit" and r["caps"]), "; company in_transit orders with an e-invoice already issued:", sum(1 for r in recs.values() if r["o"]["fulfillment_status"] == "in_transit" and r["o"]["einvoice_status"] == "issued"))
tk = Counter(recs[t["order_id"]]["primary"] for t in D.tickets)
exc_n = sum(1 for r in recs.values() if D.rc[r["primary"]]["is_exception"] == "1")
exc_t = len({t["order_id"] for t in D.tickets if D.rc[recs[t["order_id"]]["primary"]]["is_exception"] == "1"})
print(f"tickets: {len(D.tickets)} on {len({t['order_id'] for t in D.tickets})} orders; on NONE orders {tk['NONE']}, on IN_TRANSIT {tk['IN_TRANSIT']}, on exception orders {exc_t} (of {exc_n} exception orders, {exc_t/exc_n:.0%}); they cannot label or find exceptions")
print("PII-bearing fields present in the data: sales_orders.customer_name / customer_phone_masked, payments.payer_name, payments.description, bank_statement.counterparty and description (payer names on 25 transfers), merchants bank_account_no; chargeback descriptions carry an order reference")
print("merchants.channels versus channels with orders: mismatches", sum(1 for m, v in D.merchants.items() if set(v["channels"].split("|")) != {o["channel_code"] for o in D.orders.values() if o["merchant_id"] == m}))
print("withholding lines occur only on household merchants:", all(D.merchants[l["merchant_id"]]["business_type"] == "household" for l in D.sl if l["line_type"] == "withholding"), "; on", len({l["merchant_id"] for l in D.sl if l["line_type"] == "withholding"}), "merchants")
c3 = Counter(c["withholding_bps"] for c in D.contracts if D.merchants[c["merchant_id"]]["business_type"] == "company")
print("company contracts with withholding_bps > 0:", sum(v for k, v in c3.items() if k not in ("0", "")))
print("settlement lines of type shipping_fee exist only on marketplace/food:", sorted({D.orders[D.ref2order[(l['merchant_id'], l['channel_order_ref'].strip())]]['channel_code'] for l in D.sl if l['line_type'] == 'shipping_fee'}))
