"""Section C: the books (gl_journal.csv, ar_subledger.csv) against settlement lines, bank and payments.
Run:  python3 -I s02_books.py <dataset path>
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from engine import *

D = entry(__file__)
recs = build(D)
prim = lambda r: r["primary"]

# ------------------------------------------------------------------ C0 integrity of the ledger
print("== C0. Ledger integrity ==")
jr = defaultdict(list)
for g in D.gl:
    jr[g["journal_id"]].append(g)
unb = [j for j, ls in jr.items() if sum(i(l["debit_vnd"]) for l in ls) != sum(i(l["credit_vnd"]) for l in ls)]
print(f"journal lines {len(D.gl)}, journals {len(jr)}, unbalanced journals {len(unb)}, orders with a journal {len({g['order_id'] for g in D.gl})}, journals per order {Counter(len({g['journal_id'] for g in v}) for v in D.gl_by_order.values())}")
print("accounts used:", dict(Counter(g["account_code"] for g in D.gl)))
# recompute the AR subledger from the journal
AM = {"131": ("invoice_ar_vnd", "D"), "3331": ("vat_amount_vnd", "C"), "511": ("revenue_511_vnd", "C"), "642": ("fee_booked_vnd", "D"),
      "6422": ("commission_booked_vnd", "D"), "811": ("withholding_booked_vnd", "D"), "641": ("shipping_expense_booked_vnd", "D"),
      "112": ("bank_booked_vnd", "D"), "111": ("cash_booked_vnd", "D")}
bad = Counter()
for oid, o in D.orders.items():
    gls = D.gl_by_order[oid]
    a = D.ar[oid]
    d131 = sum(i(g["debit_vnd"]) for g in gls if g["account_code"] == "131")
    c131 = sum(i(g["credit_vnd"]) for g in gls if g["account_code"] == "131")
    exp = {"invoice_ar_vnd": d131, "open_ar_vnd": d131 - c131,
           "vat_amount_vnd": sum(i(g["credit_vnd"]) for g in gls if g["account_code"] == "3331"),
           "revenue_511_vnd": sum(i(g["credit_vnd"]) for g in gls if g["account_code"] == "511"),
           "fee_booked_vnd": sum(i(g["debit_vnd"]) for g in gls if g["account_code"] == "642"),
           "commission_booked_vnd": sum(i(g["debit_vnd"]) for g in gls if g["account_code"] == "6422"),
           "withholding_booked_vnd": sum(i(g["debit_vnd"]) for g in gls if g["account_code"] == "811"),
           "shipping_expense_booked_vnd": sum(i(g["debit_vnd"]) for g in gls if g["account_code"] == "641"),
           "bank_booked_vnd": sum(i(g["debit_vnd"]) for g in gls if g["account_code"] == "112"),
           "cash_booked_vnd": sum(i(g["debit_vnd"]) for g in gls if g["account_code"] == "111"),
           "liability_3387_vnd": sum(i(g["credit_vnd"]) - i(g["debit_vnd"]) for g in gls if g["account_code"] == "3387")}
    for k, v in exp.items():
        if v != i(a[k]):
            bad[k] += 1
print("AR subledger columns that differ from a recomputation from the journal (orders):", dict(bad) or "none")
# payout and bank integrity used by every other section
sums = defaultdict(int)
for l in D.sl:
    sums[l["settlement_id"]] += i(l["amount_vnd"])
bk = {b["end_to_end_id"]: b for b in D.bank if b["end_to_end_id"]}
print(f"settlements {len(D.settlements)}: net equals the sum of its lines on {sum(1 for s_ in D.settlements.values() if sums[s_['settlement_id']] == i(s_['net_vnd']))}; bank line found by bank_reference on {sum(1 for s_ in D.settlements.values() if s_['bank_reference'] in bk)}; bank amount equals settlement net on {sum(1 for s_ in D.settlements.values() if s_['bank_reference'] in bk and i(bk[s_['bank_reference']]['amount_vnd']) == i(s_['net_vnd']))}; bank booking date equals settlement date on {sum(1 for s_ in D.settlements.values() if s_['bank_reference'] in bk and bk[s_['bank_reference']]['booking_date'] == s_['settlement_date'])}")
agree = sum(1 for l in D.sl if l["provider_txn_id"] and D.ref2order.get((l["merchant_id"], l["channel_order_ref"].strip())) == D.pay_by_txn[l["provider_txn_id"]]["true_order"])
agree_oms = sum(1 for l in D.sl if l["provider_txn_id"] and D.ref2order.get((l["merchant_id"], l["channel_order_ref"].strip())) == D.pay_by_txn[l["provider_txn_id"]]["order_id"])
print(f"payout lines with a transaction id {sum(1 for l in D.sl if l['provider_txn_id'])}: their order reference names the same order as the payment's gateway reference on {agree}, and the same order as the payment's OMS id on {agree_oms} (the {agree - agree_oms} others are the 8 mis-linked payments)")
print(f"payments with an empty transaction id: {sum(1 for p in D.payments if not p['provider_txn_id'])} (all pending transfers: {all(p['status']=='pending' and p['method_code']=='TRANSFER' for p in D.payments if not p['provider_txn_id'])})")
print()

# ------------------------------------------------------------------ C1 normal pattern per channel family
print("== C1. Normal journal pattern (orders in primary bucket NONE), by channel family and payment method ==")


def pattern(oid):
    return " ".join(g["account_code"] + ("D" if i(g["debit_vnd"]) else "C") for g in D.gl_by_order[oid])


def vat_free(p):  # drop the 3331 line so that company/household patterns merge
    return p.replace("3331C ", "")


fam_pat = defaultdict(Counter)
for oid, r in recs.items():
    if prim(r) != "NONE":
        continue
    m = r["caps"][0]["method_code"] if r["caps"] else "none"
    fam = FAMILY[r["o"]["channel_code"]]
    fam_pat[(fam, m)][vat_free(pattern(oid))] += 1
rows = []
for k in sorted(fam_pat):
    for p, n in fam_pat[k].most_common(4):
        rows.append((k[0], k[1], n, p))
table(rows, ["family", "method", "orders", "journal shape (3331C = output VAT line omitted for company merchants)"])
print("order of a clean journal: D131 invoice; C3331 VAT (company only); C511 revenue; for each deduction D expense + C131 'Cấn trừ'; D112 (or D111 for cash) + C131 'Thu tiền'.")
print("COD clean orders after remittance:", Counter(vat_free(pattern(o)) for o, r in recs.items() if prim(r) == "NONE" and r["caps"] and r["caps"][0]["method_code"] == "COD").most_common(2))
print("clean journal timing: minutes from order time to posting (all orders)  min/median/max:", end=" ")
dl = sorted((ts(D.gl_by_order[o][0]["posted_at"]) - ts(D.orders[o]["order_time"])).total_seconds() / 60 for o in D.orders)
print(f"{dl[0]:.0f}/{dl[len(dl)//2]:.0f}/{dl[-1]:.0f}")
print("memos on accounts:", {a: sorted({g['memo'] for g in D.gl if g['account_code'] == a}) for a in ("3387", "112", "111")})
print()

# ------------------------------------------------------------------ C2 deltas books vs settlement lines by code
print("== C2. Books minus settlement lines, by primary bucket (sum over orders; positive = books carry more than the settlement) ==")
rows = []
for c in CODES:
    xs = [r for r in recs.values() if prim(r) == c and r["L"]]
    if not xs:
        continue
    def s(f):
        return sum(f(r) for r in xs)
    rows.append((c, len(xs),
                 s(lambda r: i(r["a"]["fee_booked_vnd"]) + r["lt"]["payment_fee"]),
                 s(lambda r: i(r["a"]["commission_booked_vnd"]) + r["lt"]["commission"]),
                 s(lambda r: i(r["a"]["withholding_booked_vnd"]) + r["lt"]["withholding"]),
                 s(lambda r: i(r["a"]["bank_booked_vnd"]) - r["R"]),
                 s(lambda r: i(r["a"]["invoice_ar_vnd"]) - (i(r["o"]["seller_basis_vnd"]) + i(r["o"]["discount_platform_vnd"]) + i(r["o"]["shipping_customer_vnd"]))),
                 s(lambda r: i(r["a"]["open_ar_vnd"])), s(lambda r: i(r["a"]["liability_3387_vnd"]))))
table(rows, ["bucket (orders with payout lines)", "orders", "fee booked - fee line", "commission booked - line", "withholding booked - line", "bank(112) booked - payout net", "invoice - (basis+subsidy+ship)", "open AR", "3387"])
print("note: for the bucket FEE_OVERCHARGE the books copy the charged fee (0), so the books agree with the bank and disagree with the contract.")
print("note: for the refund bucket 'bank(112) booked - payout net' is the refund that left the bank but is not in the books; same for chargeback and duplicate.\n")

# ------------------------------------------------------------------ C3 3387
print("== C3. Account 3387 ==")
l3 = [g for g in D.gl if g["account_code"] == "3387"]
print(f"journal lines on 3387: {len(l3)}; all credits: {all(i(g['debit_vnd'])==0 for g in l3)}; orders {len({g['order_id'] for g in l3})}; memos {set(g['memo'] for g in l3)}")
print("orders with 3387 balance by primary bucket:", dict(Counter(prim(recs[g['order_id']]) for g in l3)))
x = [recs[g["order_id"]] for g in l3]
print(f"3387 amount equals the platform_subsidy settlement line on {sum(1 for r in x if i(r['a']['liability_3387_vnd'])==r['lt']['platform_subsidy'])} of {len(x)}; equals discount_platform_vnd on the order on {sum(1 for r in x if i(r['a']['liability_3387_vnd'])==i(r['o']['discount_platform_vnd']))} of {len(x)}")
print(f"total on 3387: {sum(i(g['credit_vnd']) for g in l3):,}; channels {dict(Counter(r['o']['channel_code'] for r in x))}")
print("3387 is NOT used for unmatched transfers, duplicate captures or cancellations in this ledger: those orders show no 3387 line:",
      sum(1 for r in recs.values() if prim(r) in ("TRANSFER_UNMATCHED", "DUPLICATE_CAPTURE", "CANCEL_NOT_REFUNDED") and i(r["a"]["liability_3387_vnd"])), "of", sum(1 for r in recs.values() if prim(r) in ("TRANSFER_UNMATCHED", "DUPLICATE_CAPTURE", "CANCEL_NOT_REFUNDED")))
print("Chart of accounts says: 'Doanh thu chưa thực hiện / tiền thừa chưa phân loại' (unearned revenue / unclassified excess money). In this ledger it is the landing account for money received above the invoiced receivable.\n")

# ------------------------------------------------------------------ C4 open receivables
print("== C4. Open receivables: legitimate or error ==")
op = [r for r in recs.values() if i(r["a"]["open_ar_vnd"])]
print(f"orders with non-zero open AR: {len(op)}; total {sum(i(r['a']['open_ar_vnd']) for r in op):,}")
VERDICT = {
    "IN_TRANSIT": "legitimate: money owed, still inside its window (no action)",
    "COD_NOT_REMITTED": "legitimate receivable, exception on the money side (chase carrier); books correct",
    "SETTLEMENT_LATE": "legitimate receivable, exception on the money side (chase provider); books correct",
    "PROVIDER_HOLD": "legitimate receivable, exception on the money side (hold); books correct",
    "PARTIAL_PAYMENT": "legitimate receivable: customer debt (collect remainder)",
    "FEE_NOT_ACCRUED": "error: money received in full, fee never booked",
    "STALE_FEE_SCHEDULE": "error: fee booked at the old MoMo rate",
    "COMMISSION_NOT_ACCRUED": "error: commission never booked",
    "WITHHOLDING_NOT_ACCRUED": "error: payout deduction never booked",
    "SHIPPING_OMITTED": "legitimate: provider owes the omitted shipping; books correct",
    "PAYOUT_NETTING": "legitimate claim: penalty deducted although delivery was on time; books correct to claim",
    "TRANSFER_UNMATCHED": "error of application: bank already holds the money; receivable should be cleared once matched",
    "ORDER_MAPPING_ERROR": "conflicting evidence: the open receivable sits on the gateway-named order; the OMS-linked order is booked as paid (needs human review)",
}
rows = []
for c in CODES:
    xs = [r for r in op if prim(r) == c]
    if xs:
        rows.append((c, len(xs), f"{sum(i(r['a']['open_ar_vnd']) for r in xs):,}", VERDICT.get(c, "")))
table(rows, ["bucket", "orders with open AR", "open AR VND", "verdict"])
legit = sum(i(r["a"]["open_ar_vnd"]) for r in op if prim(r) in ("IN_TRANSIT", "COD_NOT_REMITTED", "SETTLEMENT_LATE", "PROVIDER_HOLD", "PARTIAL_PAYMENT", "SHIPPING_OMITTED", "PAYOUT_NETTING"))
err = sum(i(r["a"]["open_ar_vnd"]) for r in op) - legit
print(f"legitimate receivables {legit:,}; book errors (to be cleared) {err:,}")
print("is the open AR on an in-transit order equal to its contractual net? ", sum(1 for r in op if prim(r) == "IN_TRANSIT" and r["caps"] and i(r["a"]["open_ar_vnd"]) == r["net"]), "of", sum(1 for r in op if prim(r) == "IN_TRANSIT" and r["caps"]))
print("COD / late / hold: open AR equals contractual net on:", sum(1 for r in op if prim(r) in ("COD_NOT_REMITTED", "SETTLEMENT_LATE") and i(r["a"]["open_ar_vnd"]) == r["net"]),
      "of", sum(1 for r in op if prim(r) in ("COD_NOT_REMITTED", "SETTLEMENT_LATE")), "; hold:", sum(1 for r in op if prim(r) == "PROVIDER_HOLD" and i(r["a"]["open_ar_vnd"]) == r["hold_fc"]["net_assumed"]), "of", sum(1 for r in op if prim(r) == "PROVIDER_HOLD"))
noopen = [r for r in recs.values() if D.rc[r["primary"]]["is_exception"] == "1" and not i(r["a"]["open_ar_vnd"])]
KIND = {"DUPLICATE_CAPTURE": "money problem", "CANCEL_NOT_REFUNDED": "money problem", "CHARGEBACK": "money problem", "FALSE_PAYMENT_SUCCESS": "money problem", "FEE_OVERCHARGE": "money problem",
        "CASH_DRAWER_SHORT": "money problem", "REFUND_NOT_SYNCED": "accounting (books never reversed; money already left)", "PLATFORM_SUBSIDY_MISSING": "accounting (the excess is on 3387, not on a receivable)",
        "ORDER_MAPPING_ERROR": "allocation (the OMS-linked order is booked as paid)"}
print(f"exception orders with NO open receivable: {len(noopen)} of {sum(1 for r in recs.values() if D.rc[r['primary']]['is_exception'] == '1')} exceptions")
rows = []
for c in CODES:
    xs = [r for r in noopen if r["primary"] == c]
    if xs:
        rows.append((c, len(xs), KIND[c]))
table(rows, ["bucket", "exception orders without open AR", "kind"])
mp = sum(1 for r in noopen if KIND[r["primary"]] == "money problem")
print(f"of the {len(noopen)}: {mp} are money problems (duplicate, cancel, chargeback, false success, overcharge, cash), {sum(1 for r in noopen if r['primary']=='REFUND_NOT_SYNCED')} refund-not-synced and {sum(1 for r in noopen if r['primary']=='PLATFORM_SUBSIDY_MISSING')} subsidy cases are accounting-stage codes, {sum(1 for r in noopen if r['primary']=='ORDER_MAPPING_ERROR')} are mapping targets (allocation)")
print("book-versus-money check: open AR is NOT a sound exception flag on its own, since", sum(1 for r in op if prim(r) == "IN_TRANSIT"), "of", len(op), "open receivables are in-window and", len(noopen), "exception orders carry no open receivable.\n")

# ------------------------------------------------------------------ C5 bridge books vs bank
print("== C5. Bridge: cash booked in 112/111 against what the bank and cash drawers hold (whole file) ==")
book_bank = sum(i(a["bank_booked_vnd"]) for a in D.ar.values())
book_cash = sum(i(a["cash_booked_vnd"]) for a in D.ar.values())
payout_total = sum(i(s["net_vnd"]) for s in D.settlements.values())
adj = sum(i(l["amount_vnd"]) for l in D.sl if l["line_type"] == "adjustment")
order_lines_total = sum(r["R"] for r in recs.values())
transfers = sum(i(b["amount_vnd"]) for b in transfer_credits(D))
cb = sum(i(b["amount_vnd"]) for b in D.bank if bank_kinds(D)[b["statement_line_id"]] == "provider_debit")
print(f"settlement nets (1,695 payouts) {payout_total:,} = lines attributed to orders {order_lines_total:,} + order-less adjustment lines {adj:,}: {payout_total == order_lines_total + adj}")
bank_sales_like = payout_total + transfers + cb
print(f"bank money linked to sales = payouts {payout_total:,} + unreferenced customer transfers {transfers:,} + chargeback debits {cb:,} = {bank_sales_like:,}")
print(f"books: 112 booked from orders {book_bank:,}")
print(f"difference bank - books = {bank_sales_like - book_bank:,}; explained as follows (bank effect minus book effect per order, summed by primary bucket):")
rows = []
tot = 0
for c in CODES:
    xs = [r for r in recs.values() if prim(r) == c]
    d = 0
    for r in xs:
        be = r["R"] + (i(r["cb"]["amount_vnd"]) if "cb" in r else 0)
        if c == "TRANSFER_UNMATCHED":
            be += i(r["o"]["customer_payable_vnd"])
        d += be - i(r["a"]["bank_booked_vnd"])
    if d:
        rows.append((c, len(xs), f"{d:,}"))
    tot += d
table(rows, ["bucket", "orders", "bank effect - 112 booked"])
print(f"sum of order-level differences {tot:,}; plus adjustments {adj:,} = {tot + adj:,}; matches the file-level difference: {tot + adj == bank_sales_like - book_bank}")
print("adjustment lines (period costs, no order): count", sum(1 for l in D.sl if l['line_type'] == 'adjustment'), "total", f"{adj:,}", "-> these have no GL entry linked to an order (the GL has orders only)\n")

# ------------------------------------------------------------------ C6 refund / chargeback / false success / cash in the books
print("== C6. REFUND_NOT_SYNCED, CHARGEBACK, FALSE_PAYMENT_SUCCESS, CASH_DRAWER_SHORT in the books ==")
for code in ("REFUND_NOT_SYNCED", "CHARGEBACK", "FALSE_PAYMENT_SUCCESS", "CASH_DRAWER_SHORT"):
    xs = [r for r in recs.values() if prim(r) == code]
    print(f"-- {code} ({len(xs)} orders): journal shapes {dict(Counter(vat_free(pattern(r['oid'])) for r in xs).most_common(3))}")
    print(f"   any journal line posted after the order's first posting: {sum(1 for r in xs if len(set(g['posted_at'] for g in D.gl_by_order[r['oid']]))>1)} orders; open AR zero on {sum(1 for r in xs if not i(r['a']['open_ar_vnd']))}")
xs = [r for r in recs.values() if prim(r) == "REFUND_NOT_SYNCED"]


def stl_date(r, typ):
    l = [l for l in r["L"] if l["line_type"] == typ][0]
    return date.fromisoformat(D.settlements[l["settlement_id"]]["settlement_date"])


lag = sorted((stl_date(r, "refund") - stl_date(r, "sale")).days for r in xs)
print("   refund: books revenue still present on", sum(1 for r in xs if i(r["a"]["revenue_511_vnd"]) > 0), "; bank_booked equals the original net on", sum(1 for r in xs if i(r["a"]["bank_booked_vnd"]) == r["net"]),
      f"; refund left the bank in a later payout, days after the sale payout min/median/max {lag[0]}/{lag[len(lag)//2]}/{lag[-1]}")
xs = [r for r in recs.values() if prim(r) == "CHARGEBACK"]
print("   chargeback: books bank_booked equals the original net on", sum(1 for r in xs if i(r['a']['bank_booked_vnd']) == r['net']), "of", len(xs), "; the debit is not in the journal")
xs = [r for r in recs.values() if prim(r) == "FALSE_PAYMENT_SUCCESS"]
print("   false success: books 112 booked equals payable (cash booked, none received) on", sum(1 for r in xs if i(r['a']['bank_booked_vnd']) == i(r['o']['customer_payable_vnd'])), "of", len(xs), "; payout/bank line present on", sum(1 for r in xs if r['L']))
xs = [r for r in recs.values() if prim(r) == "CASH_DRAWER_SHORT"]
print("   cash short: 111 booked equals payable on", sum(1 for r in xs if i(r['a']['cash_booked_vnd']) == i(r['o']['customer_payable_vnd'])), "of", len(xs), "; no entry for the shortage")
