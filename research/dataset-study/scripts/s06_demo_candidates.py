"""Section G: candidates for the fourth demonstration situation (household business).  Run: python3 -I s06_demo_candidates.py <dataset path>
Prints ids, amounts, dates and statuses only; no names, phones or account numbers."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from engine import *

D = entry(__file__)
recs = build(D)
FIXED = {"ORD-00047": "COD overdue", "ORD-00373": "duplicate capture", "ORD-02186": "COD inside window"}
hh = {m for m, v in D.merchants.items() if v["business_type"] == "household"}
print("== G1. Household merchants and their channels ==")
rows = []
for m in sorted(hh):
    rs = [r for r in recs.values() if r["o"]["merchant_id"] == m]
    rows.append((m, D.merchants[m]["industry_name"], D.merchants[m]["bank_name"], D.merchants[m]["channels"], sum(1 for r in rs if r["o"]["channel_code"] == "WEB"), sum(1 for r in rs if D.rc[r["primary"]]["is_exception"] == "1")))
table(rows, ["merchant", "industry", "bank", "channels", "WEB orders", "exception orders"])
print("household merchants with a WEB channel:", sorted(m for m in hh if "WEB" in D.merchants[m]["channels"].split("|")), "; households banking with VPBank:", sorted(m for m in hh if D.merchants[m]["bank_name"] == "VPBank"))
print()
print("== G2. Pool: household orders on the WEB channel that are exceptions, plus household identifier conflicts ==")
pool = []
for oid, r in sorted(recs.items()):
    m = r["o"]["merchant_id"]
    if m not in hh:
        continue
    ws = r["o"]["channel_order_ref"] != r["o"]["channel_order_ref"].strip()
    web = r["o"]["channel_code"] == "WEB"
    exc = D.rc[r["primary"]]["is_exception"] == "1"
    if (web and (exc or ws)) or r["primary"] == "ORDER_MAPPING_ERROR":
        tabs = ["sales_orders"]
        if r["ps"] or D.pays_oms.get(oid):
            tabs.append("payments")
        if r["L"]:
            tabs.append("settlement_lines")
        if r["L"] or r.get("cb"):
            tabs.append("bank_statement")
        tabs.append("gl_journal/ar_subledger")
        if oid in D.cod:
            tabs.append("cod_shipments")
        if oid in D.refunds_by_order:
            tabs.append("refunds")
        pool.append((oid, m, r["o"]["channel_code"], r["primary"], f"{r['hits'].get(r['primary'], 0):,}", r["main"]["provider_code"] if r["main"] else "-", "ws" if ws else "", len(tabs)))
table(pool, ["order", "merchant", "channel", "bucket", "exposure", "provider", "whitespace ref", "record types involved"])
print("pool by bucket:", dict(Counter(x[3] for x in pool)))
print("identifier conflicts on households: mapping pairs", sorted({x[0] for x in pool if x[3] == "ORDER_MAPPING_ERROR"}), "(all POS); whitespace reference on a household WEB order:", [x[0] for x in pool if x[6]], "\n")


def trail(oid):
    r = recs[oid]
    o = r["o"]
    print(f"-- {oid}  merchant {o['merchant_id']} ({D.merchants[o['merchant_id']]['business_type']}, bank {D.merchants[o['merchant_id']]['bank_name']}), channel {o['channel_code']}, bucket {r['primary']}, exposure {r['hits'].get(r['primary'], 0):,}")
    print(f"   order: time {o['order_time'][:16]}, status {o['fulfillment_status']}, OMS {o['oms_payment_status']}/{o['oms_settlement_status']} (paid amount {o['oms_paid_amount_vnd']}), gmv {o['gmv_vnd']}, merchant discount {o['discount_merchant_vnd']}, customer shipping {o['shipping_customer_vnd']}, payable {o['customer_payable_vnd']}, ref length {len(o['channel_order_ref'])} (trimmed {len(o['channel_order_ref'].strip())})")
    for p in D.pays_oms.get(oid, []) + [p for p in r["ps"] if p not in D.pays_oms.get(oid, [])]:
        print(f"   payment {p['payment_id']}: OMS link {p['order_id']}, gateway ref points to {p['true_order']}, {p['provider_code']}/{p['method_code']} {p['status']}, amount {p['amount_vnd']}, fee {p['fee_vnd']}, completed {(p['completed_at'] or '')[:16]}")
    for l in r["L"]:
        st = D.settlements[l["settlement_id"]]
        print(f"   payout line {l['settlement_id']} ({st['settlement_date']}) {l['line_type']} {l['amount_vnd']}")
    if oid in D.cod:
        s = D.cod[oid]
        print(f"   shipment {s['shipment_id']}: {s['carrier']}, COD {s['cod_amount_vnd']}, fee {s['carrier_fee_vnd']}, expected {s['expected_remit_date']}, {s['remittance_status']}")
    f = r["f"]
    if f:
        print(f"   contract: rail {f['contract']['rail_code']} {f['contract']['percent_bps']} bps, net {f['net_assumed']}, expected {f['exp']}, fee by contract {f['fee']}")
    a = r["a"]
    print(f"   books: invoice {a['invoice_ar_vnd']}, fee {a['fee_booked_vnd']}, bank {a['bank_booked_vnd']}, open AR {a['open_ar_vnd']}, 3387 {a['liability_3387_vnd']}")


CAND = [
    ("ORD-00220", "conflicting identifiers (with its twin ORD-00219, which carries the provisional exposure as the OMS-linked order): gateway reference vs OMS id; household; VPBank merchant; POS not WEB"),
    ("ORD-01031", "book versus payout: payout omitted the customer shipping while the payment log shows the full amount; household WEB; claim to the provider"),
    ("ORD-02095", "RECOMMENDED fourth situation: book versus payout the other way: payout correct, books on the superseded MoMo fee rate; internal correction, no claim to the provider; household WEB"),
    ("ORD-01802", "fee above contract on a household WEB order; books copy the bank so they balance but are wrong against the contract; claim the excess"),
    ("ORD-01120", "partial payment on a delivered order: OMS says partial, gateway agrees on the amount, remainder is customer debt, not a provider claim; household WEB"),
]
def pairs_evidence(pid):
    p = D.pay_by_id[pid]
    ev = mapping_evidence(D, p)
    print("   who paid (booleans only): " + ", ".join(f"{k} = {v}" for k, v in ev.items()) + f"; channel {D.orders[p['true_order']]['channel_code']}; the gateway reference names {p['true_order']}, the OMS link names {p['order_id']}")


print("== G3. Six candidates (record trails) ==")
for oid, why in CAND:
    print(f"\n[{why}]")
    trail(oid)
    if oid == "ORD-00220":
        trail("ORD-00219")
        pairs_evidence("PAY-000216")
print("\n[the only mis-linked pair on the own-website channel: ORD-01482 (OMS-linked) / ORD-01483 (gateway-named), PAY-001484, MCH-031, a company; headline edge case for conflicting identifiers]")
trail("ORD-01482")
trail("ORD-01483")
pairs_evidence("PAY-001484")
print()
print("== G4. Reserves ==")
for oid, why in (("ORD-00637", "reference with stray whitespace on a clean household WEB COD order: shows the trim join avoiding a false 'unpaid'"), ("ORD-00290", "household WEB MoMo fee never booked; open AR equals the fee")):
    print(f"[{why}]")
    trail(oid)
print()
print("== G5. What the fixed three do not show, and which candidate adds it ==")
print("fixed: COD overdue (carrier money, at risk), duplicate capture (customer money, excess), COD in window (no action).")
print("none of the fixed three involves: a conflict between OMS id and gateway reference (ORD-00220; on the own website ORD-01482 / ORD-01483), a payout shorter than the payment log (ORD-01031), books wrong while money is right (ORD-02095), a fee above contract (ORD-01802), a partial payment (ORD-01120), a household merchant.")
print("the fixed three show a loss (ORD-00047), an excess (ORD-00373) and a delay (ORD-02186); ORD-02095 adds the fourth kind, a bookkeeping difference with no money at stake.")
print("mis-linked payments on the own-website channel (the only pair):", sorted((p["order_id"], p["true_order"]) for p in D.payments if p["order_id"] != p["true_order"] and D.orders[p["true_order"]]["channel_code"] == "WEB"))
print("household WEB orders: exceptions by bucket:", dict(Counter(r["primary"] for r in recs.values() if r["o"]["merchant_id"] in hh and r["o"]["channel_code"] == "WEB" and D.rc[r["primary"]]["is_exception"] == "1")))
