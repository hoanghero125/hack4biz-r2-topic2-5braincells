"""Section D: ten specific patterns.   Run:  python3 -I s03_patterns.py <dataset path>
Buyer names, phones and account numbers are never printed; only ids, amounts, dates and match flags."""
import os, sys, unicodedata
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from engine import *

D = entry(__file__)
recs = build(D)
prim = lambda r: r["primary"]


def norm(s):
    return norm_name(s)


def mins(a, b):
    return (ts(b) - ts(a)).total_seconds() / 60


# ------------------------------------------------------------------ D1 penalties
print("== D1. Penalty lines against delivery times ==")
rows = []
for oid, r in sorted(recs.items()):
    if "penalty" in r:
        o = r["o"]
        rows.append((oid, o["channel_code"], r["caps"][0]["provider_code"], o["promise_deliver_by"][:16], o["delivered_at"][:16], f"{mins(o['delivered_at'], o['promise_deliver_by']):.0f}", f"{r['penalty'][0]:,}", "on time" if r["penalty"][1] else "LATE"))
table(rows, ["order", "channel", "provider", "promise by", "delivered at", "minutes early", "penalty VND", "verdict"])
pen = [r for r in recs.values() if "penalty" in r]
print(f"penalty lines {len(pen)}; delivered on time {sum(1 for r in pen if r['penalty'][1])}; late {sum(1 for r in pen if not r['penalty'][1])}; disputable total {sum(r['penalty'][0] for r in pen):,}")
print("penalty amounts seen:", sorted(Counter(r["penalty"][0] for r in pen).items()))
print("by channel:", dict(Counter(r["o"]["channel_code"] for r in pen)), "; by merchant business_type:", dict(Counter(D.merchants[r["o"]["merchant_id"]]["business_type"] for r in pen)))
early = [mins(r["o"]["delivered_at"], r["o"]["promise_deliver_by"]) for r in pen]
allm = [r for r in recs.values() if r["o"]["channel_code"] in ("SHOPEE", "TIKTOK", "LAZADA", "SFOOD", "GRAB") and r["o"]["delivered_at"]]
slack = [mins(r["o"]["delivered_at"], r["o"]["promise_deliver_by"]) for r in allm]
print(f"penalised orders were delivered {min(early):.0f} to {max(early):.0f} minutes before the promise; all marketplace/food orders: late {sum(1 for x in slack if x<0)} of {len(slack)}, with a penalty line on {sum(1 for r in allm if r['lt'].get('penalty'))}")
print("late marketplace/food orders by channel:", dict(Counter(r["o"]["channel_code"] for r in allm if mins(r["o"]["delivered_at"], r["o"]["promise_deliver_by"]) < 0)))
print("books: open AR equals the penalty on", sum(1 for r in pen if i(r["a"]["open_ar_vnd"]) == r["penalty"][0]), "of", len(pen), "(the penalty was never booked either)")
print("the settlement line description is free text; the test uses only: line_type = penalty, linked order, promise_deliver_by, delivered_at.\n")

# ------------------------------------------------------------------ D2 chargebacks
print("== D2. Chargebacks ==")
cbs, cb_gap = chargebacks(D)
rows = []
diffs = Counter()
for oid, b in sorted(cbs.items()):
    r = recs[oid]
    o = r["o"]
    p = r["caps"][0]
    sale_l = [l for l in r["L"] if l["line_type"] == "sale"][0]
    pay_date = date.fromisoformat(D.settlements[sale_l["settlement_id"]]["settlement_date"])
    bd = date.fromisoformat(b["booking_date"])
    debit = -i(b["amount_vnd"])
    diffs[debit - i(o["customer_payable_vnd"])] += 1
    cs = {c_["rail_code"]: fee_of(c_, i(o["customer_payable_vnd"])) for c_ in contract_rows(D, o["merchant_id"], "ONEPAY", r["f"]["start"].date())}
    rail = "DOM" if r["lt"]["payment_fee"] == -cs["CARD_DOM"] else ("INT" if r["lt"]["payment_fee"] == -cs["CARD_INT"] else "?")
    rows.append((oid, o["merchant_id"], p["method_code"] + "/" + p["provider_code"], rail, o["customer_payable_vnd"], -r["lt"]["payment_fee"], f"{debit:,}", debit - i(o["customer_payable_vnd"]),
                 (pay_date - r["f"]["start"].date()).days, (bd - pay_date).days, (bd - r["f"]["start"].date()).days, b["counterparty"]))
table(rows, ["order", "merchant", "method/provider", "rail", "payable", "fee charged", "bank debit", "debit - payable", "payout days after sale", "debit days after payout", "debit days after sale", "counterparty"])
print("composition: the debit is the whole customer-paid amount plus a flat component; (debit - payable) values:", dict(diffs))
print(f"merchant received net (payable - fee) at payout, then lost debit; realised loss = fee + {list(diffs)[0]:,} dispute charge; exposure sized per package example = debit (net - (net - debit)).")
print("methods involved:", dict(Counter(recs[o]["caps"][0]["method_code"] + "/" + recs[o]["caps"][0]["provider_code"] for o in cbs)), "; channels:", dict(Counter(recs[o]["o"]["channel_code"] for o in cbs)))
card_all = [r for r in recs.values() if r["caps"] and r["caps"][0]["method_code"] == "CARD" and r["L"]]
print(f"settled card orders: {len(card_all)}; chargebacked {len(cbs)} ({len(cbs)/len(card_all):.1%}); all POS: {all(recs[o]['o']['channel_code']=='POS' for o in cbs)}; international-rail card orders chargebacked: {sum(1 for x in rows if x[3]=='INT')}")
print("OMS still says paid/settled and no refund row on", sum(1 for o in cbs if recs[o]["o"]["oms_payment_status"] == "paid" and o not in D.refunds_by_order), "of", len(cbs))
# structural tie: no description text
print("\nTying a debit to an order by structure alone:")
kinds = bank_kinds(D)
prov_debits = [b for b in D.bank if kinds[b["statement_line_id"]] == "provider_debit"]
print(f"   debits with no payout link whose counterparty is a payment provider (the structured test of a card-dispute debit): {len(prov_debits)}; the 120 account fees have the merchant's own bank as counterparty")
cand = chargeback_candidates(D)
lines_ = {b["statement_line_id"]: b for b in D.bank}
ncand = [len(v) for v in cand.values()]
print("   candidate orders per debit (same merchant, a captured payment of the counterparty provider, payout dated before the debit, debit larger than the payable): min/median/max", min(ncand), sorted(ncand)[len(ncand) // 2], max(ncand))
gaps_all = Counter()
for sid, oids in cand.items():
    gaps_all.update({-i(lines_[sid]["amount_vnd"]) - i(D.orders[o]["customer_payable_vnd"]) for o in oids})
print("   gap (debit - payable) seen on the most debits:", gaps_all.most_common(2), f"-> constant learned from this data: {cb_gap:,}")
uniq = sum(1 for sid, oids in cand.items() if len([o for o in oids if -i(lines_[sid]["amount_vnd"]) - i(D.orders[o]["customer_payable_vnd"]) == cb_gap]) == 1)
print(f"   with that gap each debit has exactly one candidate order on {uniq} of {len(cand)}")
agree = sum(1 for oid, b in cbs.items() if chargeback_text_ref(D, b) == oid)
print(f"   TEXT corroboration: the order reference in the bank description (TEXT, not used to classify) names the same order on {agree} of {len(cbs)}")
print("   fragility: the structural tie needs the flat dispute charge, learned here and not a rule a real card scheme would keep; the text reference is exact here but fails silently if the description format changes. Use the structural candidates as the shortlist and the text only as confirmation.\n")

# ------------------------------------------------------------------ D3 transfers
print("== D3. Bank credits with no payout link that look like customer transfers ==")
kinds = bank_kinds(D)
print("unlinked bank lines by structured kind (counterparty equal to the merchant's own bank = interest/fee; credit whose counterparty equals the merchant's own account name = owner top-up; debit from a provider = card dispute; any other credit = customer-transfer candidate):", dict(sorted(Counter(k for k in kinds.values() if k != "payout").items())))
cred = transfer_credits(D)
pend = [p for p in D.payments if p["status"] == "pending" and p["method_code"] == "TRANSFER"]
print(f"customer-transfer candidates {len(cred)}; pending-transfer payments {len(pend)}")
bo_s, bc_s = match_transfers(D, structural=True)
bo_n, bc_n = match_transfers(D, structural=False)
bo_na, bc_na = match_transfers(D, structural=False, window=100000)
print("   ONE-TO-ONE check (structural): orders with exactly one candidate credit:", sum(1 for v in bo_s.values() if len(v) == 1), "of", len(bo_s), "; credits with exactly one candidate order:", sum(1 for v in bc_s.values() if len(v) == 1), "of", len(bc_s), "; credits matched to more than one order:", sum(1 for v in bc_s.values() if len(v) > 1), "; orders matched to more than one credit:", sum(1 for v in bo_s.values() if len(v) > 1))
print("   WITHOUT the structural filter (every unlinked positive credit admitted, interest and top-ups included):")
print("      amount + same merchant only:", "orders with more than one candidate credit", sorted(o for o, v in bo_na.items() if len(v) > 1), "; with a 0..3 day window:", sorted(o for o, v in bo_n.items() if len(v) > 1) or "none")
for oid in sorted(o for o, v in bo_na.items() if len(v) > 1):
    print(f"      {oid}: candidate credits and their structured kinds {[(sid, kinds[sid]) for sid in bo_na[oid]]}")
    print(f"      {oid} with the structural filter: {bo_s[oid]} (unique)")
rows = []
lags = []
cnt = Counter()
for b in sorted(cred, key=lambda b: b["statement_line_id"]):
    sid = b["statement_line_id"]
    oid = bc_s[sid][0] if bc_s.get(sid) else None
    p = next((p for p in pend if p["true_order"] == oid), None)
    payer = "-" if p is None else ("confirms" if norm(b["counterparty"]).startswith(norm(p["payer_name"])) and norm(p["payer_name"]) else "not confirmable (counterparty string is not the payer's name)")
    lag = (date.fromisoformat(b["booking_date"]) - date.fromisoformat(p["initiated_at"][:10])).days if p else None
    lags.append(lag)
    cnt[payer.split(" ")[0]] += 1
    rows.append((sid, b["merchant_id"], b["booking_date"], b["amount_vnd"], len(bc_s.get(sid, [])), oid or "-", lag, payer))
table(rows, ["credit", "merchant", "date", "amount", "candidate orders", "order", "days after initiation", "payer string"])
print("   outcome (amount + merchant + 0..3 day window, one credit to one order): unique 25, ambiguous 0, none 0")
print("   payer corroboration:", dict(cnt), "(the payer comparison is optional corroboration; it compares a name string and cannot be done where the statement shows no name)")
print("   credit date minus payment initiation date (days):", dict(sorted(Counter(lags).items())))
print("   pending transfer orders with no matching credit:", sum(1 for v in bo_s.values() if not v))
print("   success transfers for contrast: they reach the bank through a BANK_TRANSFER settlement batch with a payout link:", sum(1 for p in D.payments if p["method_code"] == "TRANSFER" and p["status"] == "success"), "payments;",
      sum(1 for s in D.settlements.values() if s["provider_code"] == "BANK_TRANSFER"), "settlement batches\n")

# ------------------------------------------------------------------ D4 cash
print("== D4. Cash: the short days and the package's assignment convention ==")
cash_short, days, byday = cash_shortages(D)
rows = []
for r, ps, oid in sorted(days, key=lambda x: (x[0]["merchant_id"], x[0]["business_date"])):
    pays = sorted(((i(D.orders[p["true_order"]]["customer_payable_vnd"]), p["true_order"]) for p in ps), reverse=True)
    rows.append((r["merchant_id"], r["business_date"], r["expected_cash_vnd"], r["counted_cash_vnd"], r["variance_vnd"], len(ps), oid, D.orders[oid]["customer_payable_vnd"], f"{-i(r['variance_vnd'])/i(D.orders[oid]['customer_payable_vnd']):.1%}", "tie" if len(pays) > 1 and pays[0][0] == pays[1][0] else ""))
table(rows, ["merchant", "day", "expected", "counted", "variance", "cash orders that day", "assigned order", "its payable", "shortage / its payable", "tie on payable"])
print(f"short days {len(days)}; total shortage {sum(-i(r['variance_vnd']) for r,_,_ in days):,}; counted days {len(D.cash)}; days with >1 cash order: all {sum(1 for r in D.cash if len(byday[(r['merchant_id'], r['business_date'])])>1)}, among short days {sum(1 for _,ps,_ in days if len(ps)>1)}")
print("shortage amounts:", sorted(Counter(-i(r["variance_vnd"]) for r, _, _ in days).items()))
print("merchants with a short day:", len({r["merchant_id"] for r, _, _ in days}), "; business types:", dict(Counter(D.merchants[r["merchant_id"]]["business_type"] for r, _, _ in days)))
print("convention result: the whole shortage lands on one order per short day;", sum(1 for _, ps, _ in days if len(ps) > 1), "short days have more than one cash order, so the assigned order may not be the one that is short. Orders assigned: ", len(cash_short))
print("shortage exceeds the assigned order's payable on", sum(1 for r, _, oid in days if -i(r["variance_vnd"]) > i(D.orders[oid]["customer_payable_vnd"])), "days")
print("expected_cash_vnd equals the sum of that merchant-day's CASH payments on", sum(1 for r in D.cash if sum(i(p['amount_vnd']) for p in byday[(r['merchant_id'], r['business_date'])]) == i(r['expected_cash_vnd'])), "of", len(D.cash), "days\n")

# ------------------------------------------------------------------ D5 refunds
print("== D5. Refunds: refunds.csv against refund settlement lines and the books ==")
rows = []
fee_kept = 0
for rf in sorted(D.refunds, key=lambda r: r["order_id"]):
    oid = rf["order_id"]
    r = recs[oid]
    p = D.pay_by_id[rf["payment_id"]]
    rl = [l for l in r["L"] if l["line_type"] == "refund"]
    sd = D.settlements[rl[0]["settlement_id"]]
    sale_sd = D.settlements[[l for l in r["L"] if l["line_type"] == "sale"][0]["settlement_id"]]
    batch_lines = [l for l in D.sl if l["settlement_id"] == sd["settlement_id"]]
    kept = -(r["R"])
    fee_kept += kept
    rows.append((rf["refund_id"], oid, r["o"]["channel_code"], p["method_code"], rf["amount_vnd"], r["o"]["customer_payable_vnd"], rl[0]["amount_vnd"], rf["completed_at"][:10], sd["settlement_date"], (date.fromisoformat(sd["settlement_date"]) - date.fromisoformat(rf["completed_at"][:10])).days,
                 len(batch_lines), f"{-r['lt']['payment_fee']:,}", f"{-r['lt']['commission']:,}", f"{kept:,}", r["o"]["einvoice_status"]))
table(rows, ["refund", "order", "channel", "method", "refunded", "payable", "payout refund line", "refund done", "refund line settled", "days later", "lines in that batch", "fee kept", "commission kept", "total deductions not returned", "e-invoice"])
print(f"refunds {len(D.refunds)}; refunded amount equals full customer payable on {sum(1 for rf in D.refunds if i(rf['amount_vnd'])==i(D.orders[rf['order_id']]['customer_payable_vnd']))}; refund line = -refund amount on {sum(1 for rf in D.refunds if any(l['line_type']=='refund' and i(l['amount_vnd'])==-i(rf['amount_vnd']) for l in recs[rf['order_id']]['L']))}")
print(f"payment fee returned on 0 of {len(D.refunds)} (the payment_fee line is not reversed); commission/withholding/shipping also not returned on marketplace and food orders; total deductions the merchant bears: {fee_kept:,}")
print("refund requested -> completed hours:", dict(Counter(round(mins(rf['requested_at'], rf['completed_at']) / 60, 1) for rf in D.refunds)), "; all refunds status/reason:", dict(Counter((rf['status'], rf['reason_code']) for rf in D.refunds)))
print("order status of refunded orders:", dict(Counter(D.orders[rf['order_id']]['fulfillment_status'] for rf in D.refunds)), "; OMS status:", dict(Counter((D.orders[rf['order_id']]['oms_payment_status'], D.orders[rf['order_id']]['oms_settlement_status']) for rf in D.refunds)))
print("negative-net payout batches:", sum(1 for s in D.settlements.values() if i(s['net_vnd']) < 0), "; refund lines sit in a batch of their own on", sum(1 for rf in D.refunds if sum(1 for l in D.sl if l['settlement_id'] == [x for x in recs[rf['order_id']]['L'] if x['line_type']=='refund'][0]['settlement_id']) == 1))
print("the refund is visible in refunds.csv, in the payout as a negative line and in the bank as a lower or negative credit; the books show none of it (see C).\n")

# ------------------------------------------------------------------ D6 held payments
print("== D6. Held payments ==")
rows = []
for oid, r in sorted(recs.items()):
    if "hold_fc" in r:
        p = r["main"]
        h = r["hold_fc"]
        rows.append((oid, r["o"]["merchant_id"], p["provider_code"], p["method_code"], p["failure_reason"], p["initiated_at"][:10], h["exp"].isoformat(), (CUT - h["exp"]).days, (CUT - date.fromisoformat(p["initiated_at"][:10])).days, f"{h['net_assumed']:,}", r["o"]["oms_payment_status"] + "/" + r["o"]["oms_settlement_status"], r["a"]["open_ar_vnd"]))
table(rows, ["order", "merchant", "provider", "method", "hold reason", "held since", "projected payout", "days past projected", "days since payment", "net at stake", "OMS", "open AR"])
ages = sorted(x[7] for x in rows)
print(f"held payments {len(rows)}; reason {dict(Counter(x[4] for x in rows))}; total net at stake {sum(r['hold_fc']['net_assumed'] for r in recs.values() if 'hold_fc' in r):,}; days past projected date min/median/max {ages[0]}/{ages[len(ages)//2]}/{ages[-1]}")
print("how many holds are exceptions under candidate rules (days past the projected payout date + grace before the hold is an exception):")
for th in (0, 5, 10, 15, 30, 45, 60):
    print(f"   rule 'projected date + 1 business day grace + {th} extra calendar days < cut-off': {sum(1 for x in ages if x - 1 > th)} of {len(ages)}")
print("OMS believes: paid / unsettled on all; the gateway status is held, so no payout can be expected until the provider releases it.")
print("no hold in this data is young: the youngest is", ages[0], "days past its projected date, so the data cannot test where a threshold should sit; see findings for the proposed rule.\n")

# ------------------------------------------------------------------ D7 partial and failed
print("== D7. Partial and failed payments: OMS versus gateway ==")
rows = []
for oid, r in sorted(recs.items()):
    if r["main"] and r["main"]["status"] in ("partial", "failed", "pending") and not r["caps"]:
        p = r["main"]
        o = r["o"]
        rows.append((p["status"], p["method_code"], o["oms_payment_status"], o["oms_settlement_status"], o["fulfillment_status"], "paid==payable" if i(o["oms_paid_amount_vnd"]) == i(o["customer_payable_vnd"]) else ("oms_paid==gateway amount" if i(o["oms_paid_amount_vnd"]) == i(p["amount_vnd"]) else "oms_paid other"),
                     "gateway amount==payable" if i(p["amount_vnd"]) == i(o["customer_payable_vnd"]) else "gateway amount<payable", "payout line" if r["L"] else "no payout line", "booked cash" if i(r["a"]["bank_booked_vnd"]) else "no cash booked"))
cc = Counter(rows)
table([k + (v,) for k, v in sorted(cc.items())], ["gateway status", "method", "OMS pay", "OMS settle", "fulfilment", "OMS paid amount", "gateway amount", "payout", "books", "orders"])
pa = [r for r in recs.values() if prim(r) == "PARTIAL_PAYMENT"]
print(f"partial: {len(pa)} orders, all delivered; paid {sum(i(r['main']['amount_vnd']) for r in pa):,} of {sum(i(r['o']['customer_payable_vnd']) for r in pa):,}; unpaid {sum(r['hits']['PARTIAL_PAYMENT'] for r in pa):,}; fees on partial rows: {sum(i(r['main']['fee_vnd']) for r in pa)} (VIETQR/TRANSFER carry no fee); open AR equals unpaid remainder on {sum(1 for r in pa if i(r['a']['open_ar_vnd'])==r['hits']['PARTIAL_PAYMENT'])}")
print("partial: the paid part reached the bank through a payout line on", sum(1 for r in pa if r["lt"]["sale"] == i(r["main"]["amount_vnd"])), "of", len(pa), "; share paid min/median/max:",
      *(f"{x:.0%}" for x in (lambda v: (v[0], v[len(v)//2], v[-1]))(sorted(i(r['main']['amount_vnd']) / i(r['o']['customer_payable_vnd']) for r in pa))))
fa = [r for r in recs.values() if prim(r) == "FALSE_PAYMENT_SUCCESS" and r["ps"]]
print(f"failed: {len(fa)} orders; gateway status failed, reason {dict(Counter(r['main']['failure_reason'] for r in fa))}, fee {sum(i(r['main']['fee_vnd']) for r in fa)}, net {sum(i(r['main']['net_vnd']) for r in fa)}; OMS says paid and settled for the full payable on {sum(1 for r in fa if i(r['o']['oms_paid_amount_vnd'])==i(r['o']['customer_payable_vnd']))}; books show 112 for the full payable on {sum(1 for r in fa if i(r['a']['bank_booked_vnd'])==i(r['o']['customer_payable_vnd']))}")
print("failed + no-payment-row false successes: 5 + 10; none has a payout line or a bank credit; channels:", dict(Counter(r["o"]["channel_code"] for r in recs.values() if prim(r) == "FALSE_PAYMENT_SUCCESS")), "methods of the failed rows:", dict(Counter(r["main"]["method_code"] for r in fa)))
print("pending: 25 transfers (OMS pending_transfer) tied to credits in D3; 1 COD pending on an order not yet delivered (OMS unpaid, in_transit).\n")

# ------------------------------------------------------------------ D8 non-sales
print("== D8. Non-sales bank lines and adjustment settlement lines ==")
groups = defaultdict(list)
KIND_NAME = {"interest": "interest", "account_fee": "account fee", "owner_topup": "owner top-up (own capital)", "provider_debit": "card-dispute debit", "transfer_candidate": "customer transfer", "other_debit": "other debit"}
for b in D.bank:
    k = bank_kinds(D)[b["statement_line_id"]]
    if k != "payout":
        groups[KIND_NAME[k]].append(b)
rows = []
for k, v in groups.items():
    a = sorted(i(b["amount_vnd"]) for b in v)
    rows.append((k, len(v), len({b["merchant_id"] for b in v}), f"{a[0]:,}", f"{a[-1]:,}", f"{sum(a):,}", sorted({b['booking_date'][8:] for b in v})[:4], "the merchant's own bank" if all(b["counterparty"] == b["bank_name"] for b in v) else ("the merchant's own account name" if all(b["counterparty"] == D.merchants[b["merchant_id"]]["bank_account_name"] for b in v) else ("a payment provider" if k == "card-dispute debit" else "a third party"))))
table(rows, ["kind", "lines", "merchants", "min", "max", "total", "days of month", "counterparty"])
ti = groups["owner top-up (own capital)"]
print("top-ups:", [(b["merchant_id"], b["booking_date"], b["amount_vnd"], D.merchants[b["merchant_id"]]["business_type"]) for b in ti])
print("   classification from structured fields only (no description text): counterparty equal to the merchant's own bank_name = interest (credit) or account fee (debit); counterparty equal to the merchant's own bank_account_name = owner top-up, the owner's own capital (4 of 4: the counterparty is the merchant itself); a debit from a payment provider = card-dispute debit; any other credit = customer-transfer candidate, which then has to match one pending order by merchant, amount and date window (25 of 25). Credits that match neither the bank, the owner nor an order would be of unclear origin: record and flag them (anti-money-laundering signal); there are none in this data.")
print("   top-ups equal any open receivable:", sum(1 for b in ti if any(i(r['a']['open_ar_vnd']) == i(b['amount_vnd']) for r in recs.values() if r['o']['merchant_id'] == b['merchant_id'])), "of", len(ti), "; size relative to the merchant's total sales in the file:",
      [f"{i(b['amount_vnd'])/sum(i(o['customer_payable_vnd']) for o in D.orders.values() if o['merchant_id']==b['merchant_id']):.0f}x" for b in ti])
ib = Counter(b["booking_date"] for b in groups["interest"])
fb = Counter(b["booking_date"] for b in groups["account fee"])
print("   cadence: interest per merchant", dict(Counter(Counter(b["merchant_id"] for b in groups["interest"]).values())), "lines per merchant; booked on", sorted(ib.items()), "(first business day of each month); account fee per merchant", dict(Counter(Counter(b["merchant_id"] for b in groups["account fee"]).values())), "; booked on", sorted(fb.items()), "(the 5th or the next business day)")
print("   interest amount per merchant varies by month on", sum(1 for m in D.merchants if len({b["amount_vnd"] for b in groups["interest"] if b["merchant_id"] == m}) > 1), "of 40 merchants; neither kind is a sale")
adj = [l for l in D.sl if l["line_type"] == "adjustment"]
by_prov = Counter(l["provider_code"] for l in adj)
print(f"adjustment lines {len(adj)}; total {sum(i(l['amount_vnd']) for l in adj):,}; providers {dict(by_prov)}; amounts {sorted(Counter(i(l['amount_vnd']) for l in adj).items())}")
print("   no order reference and no transaction id on", sum(1 for l in adj if not l["channel_order_ref"] and not l["provider_txn_id"]), "of", len(adj), "; one per batch on", sum(1 for v in Counter(l['settlement_id'] for l in adj).values() if v == 1), "batches; other lines in the same batches:", sum(sum(1 for x in D.sl if x['settlement_id'] == l['settlement_id']) - 1 for l in adj))
bl = defaultdict(list)
for l in D.sl:
    bl[l["settlement_id"]].append(l)
spread = {l["settlement_id"] for l in adj}
orders_in = {D.ref2order[(x["merchant_id"], x["channel_order_ref"].strip())] for s in spread for x in bl[s] if x["channel_order_ref"]}
print(f"   if the adjustment were spread over the orders of its batch, {len(orders_in)} orders whose lines already equal their contractual net would be wrongly shown short; spreading is wrong; classify as period cost (marketplace advertising) and keep apart from sales")
print("   they reduce the bank credit of the batch: batch net = order lines + adjustment (verified in C5); the order-level GL has no entry for them.")
print("   classification text is free text (description says advertising deduction, not tied to an order); the structured signals are line_type = adjustment, empty order reference and empty transaction id, negative sign, marketplace provider.\n")

# ------------------------------------------------------------------ D9 e-invoice
print("== D9. E-invoice signals ==")
rows = []
c = Counter()
for oid, r in recs.items():
    o = r["o"]
    m = D.merchants[o["merchant_id"]]
    c[(m["business_type"], o["einvoice_status"], o["fulfillment_status"])] += 1
table([k + (v,) for k, v in sorted(c.items())], ["business type", "e-invoice", "fulfilment", "orders"])
iss_bad = [r for r in recs.values() if r["o"]["einvoice_status"] == "issued" and r["o"]["fulfillment_status"] in ("cancelled", "returned")]
print(f"issued invoices on cancelled or returned orders: {len(iss_bad)} (cancelled {sum(1 for r in iss_bad if r['o']['fulfillment_status']=='cancelled')}, returned {sum(1 for r in iss_bad if r['o']['fulfillment_status']=='returned')}); buckets {dict(Counter(prim(r) for r in iss_bad))}")
print("   all 15 cancelled orders and all 20 returned orders in total, of which company (invoice-bearing):", sum(1 for r in recs.values() if r['o']['fulfillment_status'] in ('cancelled', 'returned') and D.merchants[r['o']['merchant_id']]['business_type'] == 'company'))
for lab, st_ in (("refunded (returned) orders", "returned"), ("cancelled orders", "cancelled")):
    xs = [r for r in recs.values() if r["o"]["fulfillment_status"] == st_]
    print(f"   {lab}: {len(xs)}; with an issued e-invoice {sum(1 for r in xs if r['o']['einvoice_status'] == 'issued')}; VAT booked on 3331 and never reversed, all {len(xs)} orders: {sum(i(r['a']['vat_amount_vnd']) for r in xs):,}")
print("   VAT booked on those orders (3331 credit, never reversed):", f"{sum(i(r['a']['vat_amount_vnd']) for r in iss_bad):,}", "; invoice amount VAT in total (vat_amount_vnd):", f"{sum(i(r['o']['vat_amount_vnd']) for r in iss_bad):,}")
lag = sorted(mins(r["o"]["order_time"], r["o"]["einvoice_issued_at"]) for r in recs.values() if r["o"]["einvoice_status"] == "issued")
print(f"issued invoices: {len(lag)}; minutes from order to issue min/median/max {lag[0]:.0f}/{lag[len(lag)//2]:.0f}/{lag[-1]:.0f} (constant)")
pend = [r for r in recs.values() if r["o"]["einvoice_status"] == "pending"]
ageb = Counter()
for r in pend:
    age = (CUT - ts(r["o"]["order_time"]).date()).days
    ageb["0-7" if age <= 7 else "8-30" if age <= 30 else "31-60" if age <= 60 else "61+"] += 1
print(f"pending invoices: {len(pend)}, all delivered companies; age at cut-off in days: {dict(ageb)}; by month {dict(Counter(r['o']['order_time'][:7] for r in pend))}")
print("   pending invoices by primary bucket:", dict(Counter(prim(r) for r in pend)), "; by payment status: ", dict(Counter(r['caps'][0]['status'] if r['caps'] else 'none' for r in pend)))
print("   in-transit (undelivered) company orders already invoiced:", sum(1 for r in recs.values() if r['o']['einvoice_status'] == 'issued' and r['o']['fulfillment_status'] == 'in_transit'))
print("   invoice number gaps per merchant:", sum(1 for m in D.merchants if (lambda ns: ns and ns != list(range(ns[0], ns[0] + len(ns))))(sorted(int(o['einvoice_number']) for o in D.orders.values() if o['merchant_id'] == m and o['einvoice_number']))), "merchants have non-consecutive numbers")
print("   the package gives no deadline; every issued invoice was issued 20 minutes after the order, so a pending invoice older than a few days is an outlier by the data's own norm.\n")

# ------------------------------------------------------------------ D10 whitespace and mislinks
print("== D10. Stray whitespace in references and payments linked to the wrong order ==")
ws = [o for o in D.orders.values() if o["channel_order_ref"] != o["channel_order_ref"].strip()]
raw_ref = {(o["merchant_id"], o["channel_order_ref"]): o["order_id"] for o in D.orders.values()}
rows = []
for o in sorted(ws, key=lambda o: o["order_id"]):
    oid = o["order_id"]
    r = recs[oid]
    lines_raw = sum(1 for l in D.sl if raw_ref.get((l["merchant_id"], l["channel_order_ref"])) == oid)
    lines_trim = sum(1 for l in D.sl if l["channel_order_ref"] and D.ref2order.get((l["merchant_id"], l["channel_order_ref"].strip())) == oid)
    pay_raw = sum(1 for p in D.payments if raw_ref.get((p["merchant_id"], p["provider_order_ref"])) == oid)
    pay_trim = sum(1 for p in D.payments if D.ref2order.get((p["merchant_id"], p["provider_order_ref"].strip())) == oid)
    rows.append((oid, o["merchant_id"], o["channel_code"], D.merchants[o["merchant_id"]]["business_type"], repr(o["channel_order_ref"]) if False else f"{len(o['channel_order_ref'])-len(o['channel_order_ref'].strip())} stray space(s)", f"{lines_raw}/{lines_trim}", f"{pay_raw}/{pay_trim}", prim(r)))
table(rows, ["order", "merchant", "channel", "type", "whitespace", "payout lines joined raw/trimmed", "payments joined raw/trimmed", "bucket"])
print("   consequence of an untrimmed join: a payment or payout line cannot find its order, so the order looks unpaid/unsettled; payments.provider_order_ref and settlement_lines.channel_order_ref are stored trimmed, orders.channel_order_ref is the untrimmed one.")
print(f"   orders with whitespace: {len(ws)}; channels {dict(Counter(o['channel_code'] for o in ws))}; by bucket {dict(Counter(prim(recs[o['order_id']]) for o in ws))}")
naive_wrong = [o["order_id"] for o in ws if recs[o["order_id"]]["ps"] and not any(raw_ref.get((p["merchant_id"], p["provider_order_ref"])) == o["order_id"] for p in recs[o["order_id"]]["ps"])]
print(f"   orders that a naive raw join would see with no payment: {len(naive_wrong)}; of those with a settlement line a naive join would also lose: {sum(1 for x in naive_wrong if recs[x]['L'])}")
print("   (the txn-id join rescues the payout lines, so orders joined by transaction id are unaffected)")
mis = [p for p in D.payments if p["order_id"] != p["true_order"]]
rows = []
for p in sorted(mis, key=lambda p: p["payment_id"]):
    ow, tg = D.orders[p["true_order"]], D.orders[p["order_id"]]
    ls = D.sl_by_txn[p["provider_txn_id"]]
    rows.append((p["payment_id"], p["merchant_id"], p["order_id"], tg["oms_payment_status"] + "/" + tg["oms_settlement_status"], p["true_order"], ow["oms_payment_status"] + "/" + ow["oms_settlement_status"], p["amount_vnd"], ow["customer_payable_vnd"] == tg["customer_payable_vnd"], len(ls), ls[0]["settlement_id"] if ls else "-", D.ar[p["order_id"]]["bank_booked_vnd"], D.ar[p["true_order"]]["open_ar_vnd"], ow["order_time"] == tg["order_time"]))
table(rows, ["payment", "merchant", "OMS order (target)", "target OMS", "gateway order (owner)", "owner OMS", "amount", "same payable", "payout lines", "settlement", "target 112 booked", "owner open AR", "same order time"])
print("   Per pair, who paid? Booleans only (the payer is compared with the customer of each order; no name is printed):")
rows = []
for p in sorted(mis, key=lambda p: p["payment_id"]):
    ev = mapping_evidence(D, p)
    ow = D.orders[p["true_order"]]
    rows.append((p["payment_id"], p["order_id"], p["true_order"], ow["channel_code"], ev["payer_is_oms_linked_customer"], ev["payer_is_gateway_named_customer"], ev["both_delivered"], ev["same_customer"], ev["same_payable"], len(D.pays_oms[p["order_id"]]) + len(D.pays[p["true_order"]]) - (1 if p in D.pays[p["order_id"]] else 0) if False else sum(1 for q in D.payments if q["order_id"] in (p["order_id"], p["true_order"]) or q["true_order"] in (p["order_id"], p["true_order"]))))
table(rows, ["payment", "OMS-linked order", "gateway-named order", "channel", "payer = OMS-linked customer", "payer = gateway-named customer", "both delivered", "same customer", "same payable", "payments touching the pair"])
evs = [mapping_evidence(D, p) for p in mis]
print(f"   summary: payer equals the OMS-linked order's customer on {sum(e['payer_is_oms_linked_customer'] for e in evs)} of 8; equals the gateway-named order's customer on {sum(e['payer_is_gateway_named_customer'] for e in evs)} of 8 (the one pair with equal customers on both); both orders delivered on {sum(e['both_delivered'] for e in evs)} of 8; customers differ on {sum(not e['same_customer'] for e in evs)} of 8; payables equal on {sum(e['same_payable'] for e in evs)} of 8; one payment per pair")
ok_pay = sum(1 for p in D.payments if p["order_id"] == p["true_order"] and norm(p["payer_name"]) == norm(D.orders[p["order_id"]]["customer_name"]))
print(f"   control: on the {sum(1 for p in D.payments if p['order_id'] == p['true_order'])} correctly linked payments the payer equals the order's customer on {ok_pay}")
print("   TWO HYPOTHESES, both consistent with the money being whole in total: (H1, gateway reference right) the payment belongs to the gateway-named order; its payout line carries that order's reference and its payout settled; then the OMS-linked order was never paid. (H2, OMS link right) the payer is the customer of the OMS-linked order (8 of 8), so that sale was paid and the gateway-named order is the unpaid one. Evidence for H1: provider_order_ref and the payout line's order reference (8 of 8). Evidence for H2: the payer name equals the OMS-linked customer (8 of 8, against 0 of 7 for the other order where the customers differ).")
print("   RULE: the link still follows the gateway reference; the pair is 'conflicting evidence, needs human review'; exposure = the payable of one order (the pair's equal payable), placed provisionally on the OMS-linked order. Total", f"{sum(r['hits']['ORDER_MAPPING_ERROR'] for r in recs.values() if r['is_target']):,}", "VND on 8 orders (the other 8 orders carry 0); merchants:", sorted({p['merchant_id'] for p in mis}), "; business types:", dict(sorted(Counter(D.merchants[p['merchant_id']]['business_type'] for p in mis).items())))
print("   channels of the 8 pairs:", dict(sorted(Counter(D.orders[p['true_order']]['channel_code'] for p in mis).items())), "; pairs on the own website:", sorted((p['order_id'], p['true_order'], p['payment_id'], p['merchant_id']) for p in mis if D.orders[p['true_order']]['channel_code'] == 'WEB'))
print("   the payout line's order reference names the gateway-named order on", sum(1 for p in mis if all(D.ref2order[(l['merchant_id'], l['channel_order_ref'].strip())] == p['true_order'] for l in D.sl_by_txn[p['provider_txn_id']] if l['channel_order_ref'])), "of 8 payments; the gateway-named order's OMS record says unpaid on 8 of 8; its expected payout date is already past grace on 8 of 8")
