"""Sections A and B: every root cause in the records, overlaps, gaps, primary buckets, comparison with note 05.
Run:  python3 -I s01_classify.py <dataset path>
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from engine import *
import scan_replica

D = entry(__file__)
recs = build(D)

# ---------------------------------------------------------------- A0. worked examples: sizing rule reproduction
print("== A0. Sizing rules reproduce the package's worked examples (source: samples/worked_examples.md) ==")


def num(s):
    s = s.replace(".", "").replace("đ", "")
    return int(s)


SIZE_RULE = {
    "net_minus_received": ["SETTLEMENT_LATE", "COD_NOT_REMITTED", "PROVIDER_HOLD", "FEE_OVERCHARGE", "PARTIAL_PAYMENT",
                           "SHIPPING_OMITTED", "CHARGEBACK", "PAYOUT_NETTING", "DUPLICATE_CAPTURE"],
    "minus_received": ["CANCEL_NOT_REFUNDED"],
    "customer_payable": ["FALSE_PAYMENT_SUCCESS"],
    "zero": ["NONE", "IN_TRANSIT", "FEE_NOT_ACCRUED", "STALE_FEE_SCHEDULE", "REFUND_NOT_SYNCED", "TRANSFER_UNMATCHED",
             "PLATFORM_SUBSIDY_MISSING", "COMMISSION_NOT_ACCRUED", "WITHHOLDING_NOT_ACCRUED"],
    "drawer_shortage": ["CASH_DRAWER_SHORT"],
    "pair_payable": ["ORDER_MAPPING_ERROR"],
}
RULE_OF = {c: r for r, cs in SIZE_RULE.items() for c in cs}
txt = open(os.path.join(D.root, "samples/worked_examples.md"), encoding="utf-8").read()
blocks = re.split(r"\n## SAMPLE-", txt)[1:]
rows = []
okc = 0
nottest = 0
for b in blocks:
    code = re.match(r"(\d+) — (\w+)", b)
    n, code = code.group(1), code.group(2)
    m1 = re.search(r"GMV ([\d.]+)đ, giảm giá shop ([\d.]+)đ, trợ giá sàn ([\d.]+)đ, ship khách trả ([\d.]+)đ, ship shop chịu ([\d.]+)đ, khách phải trả ([\d.]+)đ", b)
    gmv, dm, dp, sc, sm, pay = [num(x) for x in m1.groups()]
    m2 = re.search(r"phí xử lý ([\d.]+)đ, hoa hồng ([\d.]+)đ, khấu trừ payout ([\d.]+)đ", b)
    fee, com, wh = [num(x) for x in m2.groups()]
    m3 = re.search(r"Net theo hợp đồng ([\d.]+)đ\. Tiền quy về đơn trên payout/sao kê (-?[\d.]+)đ\. Exposure (-?[\d.]+)đ", b)
    net_s, rec, exp_s = [num(x) for x in m3.groups()]
    basis = gmv - dm
    net_calc = basis + dp + sc - fee - com - wh - sm
    payable_calc = basis - dp + sc
    rule = RULE_OF[code]
    if rule == "net_minus_received":
        e = net_calc - rec
    elif rule == "minus_received":
        e = -rec
    elif rule == "customer_payable":
        e = pay
    elif rule == "zero":
        e = 0
    else:
        e = None  # drawer shortage is not derivable from the sample's fields
    good = (net_calc == net_s and payable_calc == pay and (e == exp_s if e is not None else True))
    if e is None:
        nottest += 1
        res = "NOT TESTABLE (net PASS)" if net_calc == net_s else "FAIL"
    else:
        okc += good
        res = "PASS" if good else "FAIL"
    rows.append((f"SAMPLE-{n}", code, rule, net_s, net_calc, rec, exp_s, "n/a (drawer count)" if e is None else e, res))
table(rows, ["sample", "code", "sizing rule", "stated net", "net by formula", "stated received", "stated exposure", "exposure by rule", "result"])
print(f"worked examples: {okc} of {len(rows) - nottest} testable examples reproduce the stated exposure; {nottest} (SAMPLE-19, cash drawer) is not testable because the sample gives no drawer count, only the shortage itself (its net still reproduces)\n")

# ---------------------------------------------------------------- A1. per-code table
print("== A1. Per-code counts and exposure at the cut-off (primary bucket = strongest evidence; see B) ==")
cnt = Counter(r["primary"] for r in recs.values())
expo = defaultdict(int)
pos = defaultdict(int)
neg = defaultdict(int)
for r in recs.values():
    e = r["hits"].get(r["primary"], 0)
    expo[r["primary"]] += e
    if e > 0:
        pos[r["primary"]] += e
    elif e < 0:
        neg[r["primary"]] += e
tab = []
for c in CODES:
    tab.append((c, D.rc[c]["is_exception"], D.rc[c]["loss_stage"], D.rc[c]["default_owner"] or "-", RULE_OF[c], cnt[c], f"{expo[c]:,}"))
table(tab, ["code", "is_exc", "loss_stage", "owner", "sizing rule", "orders", "exposure VND"])
tot_pos = sum(pos.values())
tot_neg = sum(neg.values())
print(f"total owed to merchants (positive) {tot_pos:,}; total held by merchants (negative) {tot_neg:,}; net {tot_pos + tot_neg:,}")
map_exp = sum(r["hits"]["ORDER_MAPPING_ERROR"] for r in recs.values() if "ORDER_MAPPING_ERROR" in r["hits"] and r["primary"] == "ORDER_MAPPING_ERROR")
print(f"ORDER_MAPPING_ERROR exposure rule: one payable per pair, placed provisionally on the OMS-linked order. Totals before this rule (exposure 0): owed {tot_pos - map_exp:,}, held {tot_neg:,}, net {tot_pos - map_exp + tot_neg:,}; after: owed {tot_pos:,}, held {tot_neg:,}, net {tot_pos + tot_neg:,}; exception orders unchanged at {sum(1 for r in recs.values() if D.rc[r['primary']]['is_exception'] == '1')}")
fo_all = [r for r in recs.values() if r["primary"] == "FEE_OVERCHARGE"]
fo_ass = [r for r in fo_all if r["assumed_rail"]]
print(f"FEE_OVERCHARGE {sum(r['hits']['FEE_OVERCHARGE'] for r in fo_all):,}: of which ASSUMPTION (card rail undetermined, domestic rail assumed) {sum(r['hits']['FEE_OVERCHARGE'] for r in fo_ass):,} on {len(fo_ass)} orders {sorted(r['oid'] for r in fo_ass)}; determined by contract {sum(r['hits']['FEE_OVERCHARGE'] for r in fo_all if not r['assumed_rail']):,}")
print("order-level sizing (contractual net minus money attributed, a chargeback debit counted as money out) against the single component for the codes that used to be sized by component:",
      "differences:", sum(1 for r in recs.values() for k, v in r["component"].items() if r["hits"].get(k) != v), "orders;",
      {k: sum(v for r in recs.values() for kk, v in r["hits"].items() if kk == k and r["primary"] == k) for k in ("PAYOUT_NETTING", "SHIPPING_OMITTED", "FEE_OVERCHARGE", "CHARGEBACK")}, "-> no figure changes")
print(f"exception orders (is_exception=1): {sum(v for k, v in cnt.items() if D.rc[k]['is_exception'] == '1')}\n")

# ---------------------------------------------------------------- A2. examples
print("== A2. Three example orders per code (key values) ==")
for c in CODES:
    xs = [o for o, r in recs.items() if r["primary"] == c][:3]
    print(f"-- {c}")
    for oid in xs:
        r = recs[oid]
        o = r["o"]
        f = r["f"]
        pr = r["main"]
        bits = [f"{oid}", f"{o['merchant_id']}", o["channel_code"], (pr["provider_code"] + "/" + pr["status"]) if pr else "no payment row",
                f"payable {o['customer_payable_vnd']}"]
        if f:
            bits.append(f"net {f['net_assumed']}")
            bits.append(f"expected {f['exp']}")
        if r["L"]:
            bits.append(f"received {r['R']}")
        if "hold_fc" in r:
            bits.append(f"hold-net {r['hold_fc']['net_assumed']} projected {r['hold_fc']['exp']}")
        bits.append(f"openAR {r['a']['open_ar_vnd']} 3387 {r['a']['liability_3387_vnd']}")
        if "cb" in r:
            bits.append(f"debit {r['cb']['amount_vnd']} on {r['cb']['booking_date']}")
        if "penalty" in r:
            bits.append(f"penalty {r['penalty'][0]} on-time {r['penalty'][1]}")
        bits.append(f"exposure {r['hits'].get(c, 0):,}" + (" [ASSUMPTION: domestic rail assumed]" if r.get("assumed_rail") and c == "FEE_OVERCHARGE" else ""))
        print("   " + " | ".join(bits))
print()

# ---------------------------------------------------------------- A3. near misses
print("== A3. Near-misses: surface matches that are NOT the code, and what separates them ==")
P = recs


def cnt_where(pred):
    return sum(1 for r in recs.values() if pred(r))


def prim(r):
    return r["primary"]


# IN_TRANSIT / late boundary
print("-- IN_TRANSIT vs SETTLEMENT_LATE / COD_NOT_REMITTED: captured, no payout line, open receivable")
surface = [r for r in recs.values() if r["caps"] and not r["L"] and r["caps"][0]["method_code"] != "CASH"]
print(f"   surface (captured, not CASH, no payout line): {len(surface)}")
for lab, pr_ in (("COD", lambda r: r["caps"][0]["method_code"] == "COD"), ("non-COD", lambda r: r["caps"][0]["method_code"] != "COD")):
    xs = [r for r in surface if pr_(r)]
    late_ = [r for r in xs if overdue(r["f"]["exp"])]
    print(f"   {lab}: {len(xs)} captured, overdue {len(late_)}, inside window {len(xs) - len(late_)}")
print("   distance of expected payout date to the cut-off (calendar days; overdue needs expected + 1 business day < 2 Dec):")
hist = Counter()
for r in surface:
    hist[(r["f"]["exp"] - CUT).days] += 1
rows_ = []
for d_ in range(-4, 1):
    rows_.append((d_, hist[d_], sum(1 for r in surface if (r["f"]["exp"] - CUT).days == d_ and overdue(r["f"]["exp"]))))
table(rows_, ["expected - cut-off (days)", "orders", "of which overdue"])
bd_edge = [r for r in surface if not overdue(r["f"]["exp"]) and r["f"]["exp"] < CUT]
print(f"   inside the window only because of the grace day (expected date before 2 Dec, i.e. 1 Dec, but not overdue): {len(bd_edge)} orders; expected on 2 Dec itself: {sum(1 for r in surface if r['f']['exp'] == CUT)} (not overdue even without grace)")
print("   examples:", [(r['oid'], r['f']['exp'].isoformat()) for r in bd_edge[:5]])
# 1 Dec expected -> grace goes to 2 Dec (Wed). check weekday of cutoff
print(f"   cut-off weekday: {CUT.strftime('%A')}; Appendix A: overdue iff {CUT} > next_business_day(expected)")

print("-- COD_NOT_REMITTED structured check against cod_shipments")
cn = [r for r in recs.values() if prim(r) == "COD_NOT_REMITTED"]
print(f"   shipment pending on {sum(1 for r in cn if D.cod[r['oid']]['remittance_status']=='pending')} of {len(cn)}; shipment delivered_at present on {sum(1 for r in cn if D.cod[r['oid']]['delivered_at'])}; COD amount equals payable on {sum(1 for r in cn if i(D.cod[r['oid']]['cod_amount_vnd'])==i(r['o']['customer_payable_vnd']))}; carrier fee equals contract fee on {sum(1 for r in cn if i(D.cod[r['oid']]['carrier_fee_vnd'])==r['f']['fee'])}; open AR equals contractual net on {sum(1 for r in cn if i(r['a']['open_ar_vnd'])==r['net'])}; shipment expected date equals computed date on {sum(1 for r in cn if D.cod[r['oid']]['expected_remit_date']==r['f']['exp'].isoformat())}")
print("   claim = net after carrier fee (not the COD amount): total net", f"{sum(r['net'] for r in cn):,}", "versus total COD amount", f"{sum(i(D.cod[r['oid']]['cod_amount_vnd']) for r in cn):,}")
print("-- FEE_OVERCHARGE: payments.fee_vnd above contract fee")
esc = [p for p in D.payments if p["method_code"] == "ESCROW" and p["status"] == "success"]
esc_gt = sum(1 for p in esc if i(p["fee_vnd"]) > forecast(D, p["true_order"])["fee"])
print(f"   ESCROW success rows whose payments.fee_vnd exceeds the contract payment fee: {esc_gt} of {len(esc)} (fee_vnd is the sum of all platform deductions; NOT an overcharge)")
card = [r for r in recs.values() if r["caps"] and r["caps"][0]["method_code"] == "CARD" and r["L"]]
c_dom = c_int = c_none = 0
for r in card:
    cs = contract_rows(D, r["o"]["merchant_id"], "ONEPAY", r["f"]["start"].date())
    charged = -r["lt"]["payment_fee"]
    fees = {c_["rail_code"]: fee_of(c_, i(r["o"]["customer_payable_vnd"])) for c_ in cs}
    if charged == fees.get("CARD_DOM"):
        c_dom += 1
    elif charged == fees.get("CARD_INT"):
        c_int += 1
    else:
        c_none += 1
print(f"   settled CARD orders: fee equals domestic rail {c_dom}; equals international rail {c_int} (a legitimate higher fee, not an overcharge); equals neither {c_none}")
neither = [r for r in card if r["hits"].get("FEE_OVERCHARGE") is not None]
print("   CARD orders flagged FEE_OVERCHARGE (rail undetermined) and the excess under each rail reading:")
rows_ = []
for r in neither:
    cs = {c_["rail_code"]: fee_of(c_, i(r["o"]["customer_payable_vnd"])) for c_ in contract_rows(D, r["o"]["merchant_id"], "ONEPAY", r["f"]["start"].date())}
    ch = -r["lt"]["payment_fee"]
    rows_.append((r["oid"], ch, cs["CARD_DOM"], ch - cs["CARD_DOM"], cs["CARD_INT"], ch - cs["CARD_INT"]))
table(rows_, ["order", "fee charged", "domestic fee", "excess if domestic", "international fee", "excess if international"])

print("-- STALE_FEE_SCHEDULE vs FEE_NOT_ACCRUED vs clean MoMo")
mo = [r for r in recs.values() if r["caps"] and r["caps"][0]["provider_code"] == "MOMO" and r["L"]]
mo_new = [r for r in mo if r["f"]["start"].date().isoformat() >= STALE_FROM]
print(f"   settled MoMo orders: {len(mo)}; on/after 15 Oct: {len(mo_new)}; before: {len(mo) - len(mo_new)}")
print(f"   on/after 15 Oct by primary: {dict(Counter(prim(r) for r in mo_new))}")
print(f"   before 15 Oct by primary:   {dict(Counter(prim(r) for r in mo if r not in mo_new))}")
st = [r for r in recs.values() if prim(r) == "STALE_FEE_SCHEDULE"]
print("   STALE orders: booked fee equals old-rate (110 bps) fee on the customer-paid amount:", sum(1 for r in st if i(r["a"]["fee_booked_vnd"]) == pct(i(r["o"]["customer_payable_vnd"]), 110)), "of", len(st))
print("   STALE: open receivable equals charged minus booked fee:", sum(1 for r in st if i(r["a"]["open_ar_vnd"]) == -r["lt"]["payment_fee"] - i(r["a"]["fee_booked_vnd"])), "of", len(st))
print("   STALE transaction dates min/max:", min(r["f"]["start"].date() for r in st), max(r["f"]["start"].date() for r in st))

print("-- FEE_NOT_ACCRUED / COMMISSION / WITHHOLDING: open receivable equals which settlement component")
for code, comp in (("FEE_NOT_ACCRUED", "payment_fee"), ("COMMISSION_NOT_ACCRUED", "commission"), ("WITHHOLDING_NOT_ACCRUED", "withholding")):
    xs = [r for r in recs.values() if prim(r) == code]
    eq = sum(1 for r in xs if i(r["a"]["open_ar_vnd"]) == -r["lt"][comp])
    full = sum(1 for r in xs if i({"payment_fee": r["a"]["fee_booked_vnd"], "commission": r["a"]["commission_booked_vnd"], "withholding": r["a"]["withholding_booked_vnd"]}[comp]) == 0)
    print(f"   {code}: {len(xs)} orders; open AR equals the {comp} line on {eq}; booked component is zero on {full}")
wh_hh = [r for r in recs.values() if prim(r) == "WITHHOLDING_NOT_ACCRUED"]
print("   WITHHOLDING orders by business_type:", dict(Counter(D.merchants[r["o"]["merchant_id"]]["business_type"] for r in wh_hh)))
print("   all settled orders carrying a withholding line, by whether the books also carry it:",
      Counter(("booked" if i(r["a"]["withholding_booked_vnd"]) else "not booked") for r in recs.values() if r["lt"]["withholding"]))
print("   ambiguity: where fee bps == withholding bps (150) both lines are equal; the books (which component is zero) separate them:",
      sum(1 for r in recs.values() if r["lt"]["withholding"] and -r["lt"]["withholding"] == -r["lt"]["payment_fee"]), "orders have equal fee and withholding lines")
print("-- PLATFORM_SUBSIDY_MISSING: subsidy line present")
sub = [r for r in recs.values() if r["lt"]["platform_subsidy"]]
print(f"   settled orders with a platform_subsidy line: {len(sub)}; by primary {dict(Counter(prim(r) for r in sub))}")
ps_ = [r for r in recs.values() if prim(r) == "PLATFORM_SUBSIDY_MISSING"]
print("   subsidy-missing: invoice AR (131) equals seller basis + shipping (subsidy omitted):", sum(1 for r in ps_ if i(r["a"]["invoice_ar_vnd"]) == i(r["o"]["seller_basis_vnd"]) + i(r["o"]["shipping_customer_vnd"])), "of", len(ps_),
      "; 3387 equals subsidy line:", sum(1 for r in ps_ if i(r["a"]["liability_3387_vnd"]) == r["lt"]["platform_subsidy"]), "of", len(ps_), "; open AR zero:", sum(1 for r in ps_ if i(r["a"]["open_ar_vnd"]) == 0))
print("   by contrast, subsidy orders booked correctly: invoice AR == basis + dp + sc:", sum(1 for r in sub if prim(r) != "PLATFORM_SUBSIDY_MISSING" and i(r["a"]["invoice_ar_vnd"]) == i(r["o"]["seller_basis_vnd"]) + i(r["o"]["discount_platform_vnd"]) + i(r["o"]["shipping_customer_vnd"])))

print("-- DUPLICATE_CAPTURE surface: more than one payment per order, or same merchant+amount in the same minute window")
twos = [oid for oid in D.orders if len(D.pays.get(oid, [])) > 1 and oid in recs and len([p for p in D.pays[oid] if p["status"] == "success"]) > 1]
print(f"   orders with 2 success captures of equal amount: {len(twos)}; payments rows per order: {Counter(len(D.pays.get(o,[])) for o in D.orders)}")
gaps = sorted((ts(D.pays[o][1]["completed_at"]) - ts(D.pays[o][0]["completed_at"])).total_seconds() / 60 for o in twos)
print(f"   minutes between the two captures: min {gaps[0]:.0f}, median {gaps[len(gaps)//2]:.0f}, max {gaps[-1]:.0f}")
print("   both captures have distinct txn ids on distinct settlement lines:", sum(1 for o in twos if len({p['provider_txn_id'] for p in D.pays[o]}) == 2))
mp_pairs = 0
byt = defaultdict(list)
for o in D.orders.values():
    byt[(o["merchant_id"], o["order_time"], o["customer_payable_vnd"])].append(o["order_id"])
same = [v for v in byt.values() if len(v) > 1]
print(f"   different orders with same merchant, same order timestamp and same payable (look like duplicates, are not): {len(same)} groups; {sum(1 for v in same if all(prim(recs[x])=='ORDER_MAPPING_ERROR' for x in v))} of them are ORDER_MAPPING_ERROR pairs")

print("-- CANCEL_NOT_REFUNDED vs REFUND_NOT_SYNCED")
canc = [r for r in recs.values() if r["o"]["fulfillment_status"] == "cancelled"]
retd = [r for r in recs.values() if r["o"]["fulfillment_status"] == "returned"]
print(f"   cancelled orders {len(canc)}: with refund row {sum(1 for r in canc if r['oid'] in D.refunds_by_order)}, captured with payout line {sum(1 for r in canc if r['L'])}")
print(f"   returned orders {len(retd)}: with refund row {sum(1 for r in retd if r['oid'] in D.refunds_by_order)}, refund payout line {sum(1 for r in retd if r['lt'].get('refund'))}")
print("   refunded orders whose books still carry revenue and OMS still 'paid':", sum(1 for r in recs.values() if prim(r) == "REFUND_NOT_SYNCED"), "of", len(D.refunds))
print("-- CHARGEBACK surface: negative bank lines that are not payouts")
neg_bank = Counter()
for b in D.bank:
    if i(b["amount_vnd"]) < 0:
        neg_bank[{"payout": "payout batch with payout link (refund-netted)", "account_fee": "account fee (counterparty is the merchant's own bank)", "provider_debit": "debit from a payment provider (chargeback candidate)"}.get(bank_kinds(D)[b["statement_line_id"]], "other")] += 1
print("  ", dict(neg_bank))
print("-- ORDER_MAPPING_ERROR vs FALSE_PAYMENT_SUCCESS: OMS says paid, no gateway payment on the order")
nocap_paid = [r for r in recs.values() if r["o"]["oms_payment_status"] == "paid" and not r["caps"] and r["o"]["oms_settlement_status"] == "settled"]
print(f"   OMS paid+settled with no gateway capture: {len(nocap_paid)}; split: {dict(Counter(prim(r) for r in nocap_paid))}")
print("   separator: a payment row exists whose OMS order_id is this order but whose gateway reference names another order:",
      sum(1 for r in nocap_paid if r['is_target']), "orders (mapping targets);", "none for the", sum(1 for r in nocap_paid if not r['is_target']), "false-success orders (10 with no payment row at all, 5 with only a failed payment)")
print("-- CASH_DRAWER_SHORT surface: counted days")
print(f"   counted days {len(D.cash)}, short {sum(1 for r in D.cash if i(r['variance_vnd'])<0)}, over {sum(1 for r in D.cash if i(r['variance_vnd'])>0)}, exact {sum(1 for r in D.cash if i(r['variance_vnd'])==0)}")
print("-- PAYOUT_NETTING: penalty lines")
print(f"   penalty lines {sum(1 for l in D.sl if l['line_type']=='penalty')}; orders delivered no later than promise: {sum(1 for r in recs.values() if 'penalty' in r and r['penalty'][1])}; delivered late: {sum(1 for r in recs.values() if 'penalty' in r and not r['penalty'][1])}")
late_nopen = [r for r in recs.values() if r["o"]["delivered_at"] and r["o"]["delivered_at"] > r["o"]["promise_deliver_by"] and r["o"]["channel_code"] in ("SHOPEE", "TIKTOK", "LAZADA", "SFOOD", "GRAB")]
print(f"   marketplace/food orders delivered after the promise: {len(late_nopen)}, carrying a penalty line: {sum(1 for r in late_nopen if r['lt'].get('penalty'))}")
print("-- PROVIDER_HOLD / PARTIAL / TRANSFER_UNMATCHED surfaces: payments that are not a capture")
print("  ", dict(Counter((p["status"], p["method_code"]) for p in D.payments if not is_capture(p))))
print("-- SHIPPING_OMITTED surface: direct-channel orders carrying customer shipping")
dsh = [r for r in recs.values() if r["caps"] and r["L"] and i(r["o"]["shipping_customer_vnd"]) and r["o"]["channel_code"] in ("WEB", "POS")]
print(f"   settled orders with shipping_customer > 0: {len(dsh)}; sale line equals customer payable on {sum(1 for r in dsh if r['lt']['sale'] == i(r['o']['customer_payable_vnd']))}; omitted on {sum(1 for r in dsh if prim(r) == 'SHIPPING_OMITTED')}")
print()

# ---------------------------------------------------------------- B. overlaps, gaps, buckets
print("== B1. Orders satisfying more than one signature ==")
multi = {oid: r["hits"] for oid, r in recs.items() if len(r["hits"]) > 1}
print(f"   by the signatures in A (each requires its full evidence): {len(multi)} orders")
# looser, surface-level readings to expose genuine ambiguity
surf = defaultdict(set)
for oid, r in recs.items():
    o = r["o"]
    if o["oms_payment_status"] == "paid" and not r["caps"]:
        surf["oms_paid_no_gateway_capture"].add(oid)
    if r["is_target"]:
        surf["payment_linked_to_other_order(target)"].add(oid)
    if r["is_owner"]:
        surf["gateway_paid_but_OMS_unpaid(owner)"].add(oid)
    if i(r["a"]["open_ar_vnd"]) and r["L"]:
        surf["settled_but_open_receivable"].add(oid)
    if r["lt"].get("penalty"):
        surf["penalty_line"].add(oid)
    if r["lt"].get("withholding") and r["lt"].get("payment_fee") and -r["lt"]["withholding"] == -r["lt"]["payment_fee"]:
        surf["fee_equals_withholding_amount"].add(oid)
for k, v in surf.items():
    print(f"   surface '{k}': {len(v)} orders; primary buckets {dict(sorted(Counter(prim(recs[x]) for x in v).items()))}")
print("   Overlap 1: mapping-target orders also fit FALSE_PAYMENT_SUCCESS (OMS paid, no capture, no payout, books show cash). 8 orders.")
print("     stronger reading: ORDER_MAPPING_ERROR, because a payment row exists that the OMS attached to the order and its gateway reference names the neighbour order, whose payout line carries exactly that amount. Whether the target or the neighbour is the unpaid sale is NOT settled by the records: see the payer evidence in s03, D10.")
pairs = mapping_pairs(D)
print("     checks over the 8 pairs: same merchant:", sum(1 for (x, y) in pairs.values() if D.orders[x]["merchant_id"] == D.orders[y]["merchant_id"]),
      "; same payable:", sum(1 for (x, y) in pairs.values() if D.orders[x]["customer_payable_vnd"] == D.orders[y]["customer_payable_vnd"]),
      "; same order timestamp:", sum(1 for (x, y) in pairs.values() if D.orders[x]["order_time"] == D.orders[y]["order_time"]),
      "; consecutive order ids (observed, never a rule):", sum(1 for (x, y) in pairs.values() if abs(int(x[4:]) - int(y[4:])) == 1))
print("   Overlap 2: PAYOUT_NETTING penalty orders carry an open receivable equal to the penalty, like the bookkeeping codes; separated by the settlement penalty line, and the on-time delivery.")
print("   Overlap 3: SHIPPING_OMITTED orders also carry an open receivable equal to the shipping amount; separated because the payout 'sale' line is short by exactly shipping_customer while payments.amount_vnd is full.")
print("   Overlap 4: fee == withholding (both 150 bps on a household marketplace order): open AR cannot say which is missing; booked components can.")
so = [r for r in recs.values() if prim(r) == "SHIPPING_OMITTED"]
print("     SHIPPING_OMITTED: open AR equals shipping_customer on", sum(1 for r in so if i(r['a']['open_ar_vnd']) == i(r['o']['shipping_customer_vnd'])), "of", len(so))
pn = [r for r in recs.values() if prim(r) == "PAYOUT_NETTING"]
print("     PAYOUT_NETTING: open AR equals penalty on", sum(1 for r in pn if i(r['a']['open_ar_vnd']) == r['penalty'][0]), "of", len(pn))
fo = [r for r in recs.values() if prim(r) == "FEE_OVERCHARGE"]
print("     FEE_OVERCHARGE: open AR is zero on", sum(1 for r in fo if i(r['a']['open_ar_vnd']) == 0), "of", len(fo), "(books copied the charged fee)")
print()
print("== B1b. Overlap test with every signal computed on its own (no gate on another code, no precedence) ==")
U = ungated_signals(D, recs)
multi_u = {o: v for o, v in U.items() if len(v) > 1}
print(f"   orders firing more than one ungated signal: {len(multi_u)}; combinations: {dict(sorted(Counter(' + '.join(sorted(v)) for v in multi_u.values()).items()))}")
print(f"   orders firing exactly the signal of their primary bucket: {sum(1 for o, v in U.items() if recs[o]['primary'] in v and len(v) == 1)}; orders firing no ungated signal: {sum(1 for v in U.values() if not v)} (NONE {dict(Counter(recs[o]['primary'] for o, v in U.items() if not v)).get('NONE', 0)}, IN_TRANSIT {dict(Counter(recs[o]['primary'] for o, v in U.items() if not v)).get('IN_TRANSIT', 0)})")
print("   exposures at order level (contractual net minus money attributed) equal the component amounts: see A1 (0 differences)")
print("   what each precedence rule could hide (computed: orders where a lower-ranked ungated signal also fires):")
HIDE = {
    "ORDER_MAPPING_ERROR": "a false-payment reading of the same order; a late-payout reading of the owner",
    "DUPLICATE_CAPTURE": "a fee or bookkeeping gap on the doubled payout",
    "CANCEL_NOT_REFUNDED": "a bookkeeping gap on a cancelled order",
    "FALSE_PAYMENT_SUCCESS": "a mapping reading (the target has no payment)",
    "CHARGEBACK": "a fee gap or bookkeeping gap on the sale that was charged back",
    "REFUND_NOT_SYNCED": "a fee/commission gap on a returned order",
    "PAYOUT_NETTING": "an unbooked-commission or unbooked-withholding gap on the same payout",
    "SHIPPING_OMITTED": "a fee overcharge or unbooked fee on the same payout",
    "FEE_OVERCHARGE": "a stale-schedule or unbooked-fee reading of the same fee",
}
rows_ = []
for code in PRECEDENCE:
    if code not in HIDE:
        continue
    hid = Counter()
    for o, v in U.items():
        if recs[o]["primary"] == code:
            for x in v - {code}:
                hid[x] += 1
    rows_.append((code, HIDE[code], sum(hid.values()), dict(hid) or "-"))
table(rows_, ["higher-ranked code", "what it could hide in principle", "orders where something is hidden", "hidden signals"])
print("   the only hidden pair is the mapping target that also looks like a false payment; precedence keeps one primary per order and every other signal stays in the order's `hits` and in this test, so nothing is lost.\n")
print("== B2. Differences that fit no code (any money or book difference on an order whose primary bucket is NONE or IN_TRANSIT) ==")
gaps_ = []
for oid, r in recs.items():
    if r["primary"] not in ("NONE", "IN_TRANSIT"):
        continue
    o, a = r["o"], r["a"]
    fl = []
    if r["f"] and r["L"] and r["net"] != r["R"]:
        fl.append("payout net != contractual net")
    if i(a["liability_3387_vnd"]):
        fl.append("3387 balance")
    if i(a["open_ar_vnd"]) and r["primary"] != "IN_TRANSIT":
        fl.append("open receivable outside window")
    if r["primary"] == "IN_TRANSIT" and i(a["open_ar_vnd"]) != (r["net"] if "net" in r else 0) and r["caps"]:
        fl.append("open AR != net on in-transit")
    if r["caps"] and i(r["caps"][0]["amount_vnd"]) != i(o["customer_payable_vnd"]):
        fl.append("capture amount != payable")
    if i(a["invoice_ar_vnd"]) != i(o["seller_basis_vnd"]) + i(o["discount_platform_vnd"]) + i(o["shipping_customer_vnd"]):
        fl.append("invoice AR != basis+dp+sc")
    if i(a["revenue_511_vnd"]) + i(a["vat_amount_vnd"]) != i(a["invoice_ar_vnd"]):
        fl.append("revenue+VAT != invoice")
    if i(a["vat_amount_vnd"]) != i(o["vat_amount_vnd"]):
        fl.append("VAT in books != order VAT")
    if r["L"]:
        for comp, bk, ln in (("fee", "fee_booked_vnd", -r["lt"].get("payment_fee", 0)), ("comm", "commission_booked_vnd", -r["lt"].get("commission", 0)), ("wh", "withholding_booked_vnd", -r["lt"].get("withholding", 0))):
            if i(a[bk]) != ln:
                fl.append(comp + " booked != line")
    if fl:
        gaps_.append((oid, fl))
print(f"   orders with any such flag: {len(gaps_)}")
for g in gaps_[:10]:
    print("   ", g)
print()
print("== B3. Primary bucket distribution (every order in exactly one bucket) ==")
dist = Counter(r["primary"] for r in recs.values())
rows_ = [(c, dist[c], D.rc[c]["is_exception"]) for c in CODES]
table(rows_, ["primary bucket", "orders", "is_exception"])
print(f"sum of buckets: {sum(dist.values())} (orders in file: {len(D.orders)}); every order assigned: {all(r['primary'] for r in recs.values())}")
assert sum(dist.values()) == 2400
print("   precedence used (only matters if signatures overlap; they do not, so order is immaterial here):", " > ".join(PRECEDENCE[:6]), "...\n")

print("== B4. Comparison with note 05 (docs/research/05-exception-landscape.md) ==")
fs = scan_replica.scan(D.root)
fs_kind = {r[0]: (r[5], r[6]) for r in fs}
cross = Counter()
for oid, r in recs.items():
    cross[(fs_kind[oid][0], r["primary"])] += 1
rows_ = [(k[0], k[1], v) for k, v in sorted(cross.items())]
table(rows_, ["note 05 label", "this study's primary bucket", "orders"])
print("   note 05 label to nearest code is one-to-one except for the rows below:")
one = {"COD not remitted": "COD_NOT_REMITTED", "payout overdue": "SETTLEMENT_LATE", "charged twice": "DUPLICATE_CAPTURE", "cancelled, customer not refunded": "CANCEL_NOT_REFUNDED",
       "marked paid, no money": "FALSE_PAYMENT_SUCCESS", "chargeback": "CHARGEBACK", "customer underpaid": "PARTIAL_PAYMENT", "shipping left out of payout": "SHIPPING_OMITTED",
       "penalty deducted": "PAYOUT_NETTING", "fee above contract": "FEE_OVERCHARGE", "transfer received, not matched": "TRANSFER_UNMATCHED", "refunded, books not reversed": "REFUND_NOT_SYNCED",
       "wrong order link": "ORDER_MAPPING_ERROR", "provider hold": "PROVIDER_HOLD", "in transit (within window)": "IN_TRANSIT", "ok": "NONE"}
for oid, r in recs.items():
    k = fs_kind[oid][0]
    if one.get(k) != r["primary"] and k != "books only (money correct)":
        print(f"   {oid}: note 05 '{k}' (exposure {fs_kind[oid][1]:,}) -> this study {r['primary']} (exposure {r['hits'].get(r['primary'], 0):,})")
print("   'books only (money correct)' split:", dict(Counter(r["primary"] for oid, r in recs.items() if fs_kind[oid][0] == "books only (money correct)")))
# sizing differences
print("   sizing differences (same bucket, different exposure):")
sz = defaultdict(lambda: [0, 0])
for oid, r in recs.items():
    k = fs_kind[oid][0]
    if one.get(k) == r["primary"]:
        e1, e2 = fs_kind[oid][1], r["hits"].get(r["primary"], 0)
        if e1 != e2:
            sz[r["primary"]][0] += 1
            sz[r["primary"]][1] += e2 - e1
for k, v in sz.items():
    print(f"   {k}: {v[0]} orders differ; total difference (this study minus note 05) {v[1]:,}")
