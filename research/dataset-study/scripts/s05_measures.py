"""Section F: the Analyze measures per merchant and channel.  Run: python3 -I s05_measures.py <dataset path>

Definitions (each choice is flagged CHOICE and discussed in findings.md):
  due orders        = orders not IN_TRANSIT (money still inside its window is excluded from every rate)
  match rate        = NONE / due orders                          (clean match: contract, payout, bank, books all agree)
  money match rate  = (NONE + money-correct-but-books/link-wrong codes) / due orders
  deductions        = provider charges actually taken in payout lines (payment fee + commission + withholding + merchant shipping + penalty)
  effective fee     = deductions / gross receivable (seller basis + platform subsidy + customer shipping) over settled electronic orders (cash and not-yet-paid excluded)
  settlement speed  = median calendar days from the transaction time to the payout date over paid non-cash payments; plus the count of due-but-unpaid items (survivor bias guard)
  unresolved        = exception orders (is_exception=1) open at the cut-off; split money-type vs books/link-type
  open exposure     = sum of positive exposure (owed to the merchant) and of negative exposure (held for customers), kept apart
  ageing            = days from the anchor date of each exposure to 2 Dec 2026, buckets 0-30, 31-60, 61-90, 90+
  sales vs non-sales= payout credits and matched customer transfers (sales) against interest and top-ups (non-sales), per merchant
"""
import os, sys, statistics
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from engine import *

D = entry(__file__)
recs = build(D)
BOOKS_LINK = {"FEE_NOT_ACCRUED", "STALE_FEE_SCHEDULE", "COMMISSION_NOT_ACCRUED", "WITHHOLDING_NOT_ACCRUED", "PLATFORM_SUBSIDY_MISSING", "REFUND_NOT_SYNCED", "TRANSFER_UNMATCHED"}  # ORDER_MAPPING_ERROR is not money-correct: one sale of the pair is unpaid (conflicting evidence)


def sale_date(r):
    l = [x for x in r["L"] if x["line_type"] == "sale"]
    return date.fromisoformat(D.settlements[l[0]["settlement_id"]]["settlement_date"]) if l else None


def anchor(r):
    c = r["primary"]
    if c in ("COD_NOT_REMITTED", "SETTLEMENT_LATE"):
        return r["f"]["exp"]
    if c == "PROVIDER_HOLD":
        return r["hold_fc"]["exp"]
    if c in ("FEE_OVERCHARGE", "SHIPPING_OMITTED", "PAYOUT_NETTING", "DUPLICATE_CAPTURE"):
        return sale_date(r)
    if c == "CHARGEBACK":
        return date.fromisoformat(r["cb"]["booking_date"])
    if c == "CANCEL_NOT_REFUNDED":
        return ts(r["o"]["cancelled_at"]).date() if r["o"]["cancelled_at"] else sale_date(r)
    if c == "PARTIAL_PAYMENT":
        return ts(r["main"]["completed_at"] or r["main"]["initiated_at"]).date()
    if c == "FALSE_PAYMENT_SUCCESS":
        return ts(r["o"]["order_time"]).date()
    if c == "ORDER_MAPPING_ERROR":
        if not D.pays_oms.get(r["oid"]):
            return None
        pp = D.pays_oms[r["oid"]][0]
        return ts(pp["completed_at"] or pp["initiated_at"]).date()
    if c == "CASH_DRAWER_SHORT":
        return date.fromisoformat(cash_short[r["oid"]][1])
    return None


cash_short, _, _ = cash_shortages(D)


def bucket(age):
    return "0-30" if age <= 30 else "31-60" if age <= 60 else "61-90" if age <= 90 else "90+"


def gross_of(r):
    """Gross receivable from the order's own fields: seller basis + platform subsidy + customer shipping."""
    o = r["o"]
    return i(o["seller_basis_vnd"]) + i(o["discount_platform_vnd"]) + i(o["shipping_customer_vnd"])


def deductions(r):
    n = max(1, len([p for p in r["ps"] if p["status"] == "success"]))
    d = -(r["lt"].get("payment_fee", 0) + r["lt"].get("commission", 0) + r["lt"].get("withholding", 0) + r["lt"].get("shipping_fee", 0) + r["lt"].get("penalty", 0))
    return d / n


def measures(rs):
    n = len(rs)
    it = sum(1 for r in rs if r["primary"] == "IN_TRANSIT")
    due = n - it
    none = sum(1 for r in rs if r["primary"] == "NONE")
    mm = sum(1 for r in rs if r["primary"] in BOOKS_LINK or r["primary"] == "NONE")
    settled = [r for r in rs if r["L"] and r["caps"] and r["caps"][0]["method_code"] != "CASH" and not any(x["line_type"] == "refund" for x in r["L"])]
    ded = sum(deductions(r) for r in settled)
    gross = sum(gross_of(r) for r in settled)
    speeds = []
    for r in rs:
        if r["caps"] and r["caps"][0]["method_code"] != "CASH" and r["L"]:
            sd = sale_date(r)
            speeds.append((sd - r["f"]["start"].date()).days)
    unpaid_due = sum(1 for r in rs if r["primary"] in ("COD_NOT_REMITTED", "SETTLEMENT_LATE", "PROVIDER_HOLD"))
    exc = [r for r in rs if D.rc[r["primary"]]["is_exception"] == "1"]
    money_exc = [r for r in exc if r["primary"] not in BOOKS_LINK]
    owed = sum(r["hits"][r["primary"]] for r in exc if r["hits"][r["primary"]] > 0)
    held = -sum(r["hits"][r["primary"]] for r in exc if r["hits"][r["primary"]] < 0)
    ages = Counter()
    oldest = 0
    for r in exc:
        e = r["hits"][r["primary"]]
        a = anchor(r)
        if e > 0 and a:
            ages[bucket((CUT - a).days)] += e
            oldest = max(oldest, (CUT - a).days)
    return dict(n=n, it=it, due=due, none=none, match=none / due if due else None, mmatch=mm / due if due else None, settled=len(settled), ded=ded, gross=gross,
                eff=ded / gross if gross else None, speed=statistics.median(speeds) if speeds else None, unpaid_due=unpaid_due, exc=len(exc), money_exc=len(money_exc),
                book_exc=len(exc) - len(money_exc), owed=owed, held=held, ages=ages, oldest=oldest, nit_net=sum(r.get("net", 0) for r in rs if r["primary"] == "IN_TRANSIT"))


def pc(x):
    return "-" if x is None else f"{x:.1%}"


def nonsales(m):
    kinds = bank_kinds(D)
    bs = [b for b in D.bank if b["merchant_id"] == m]
    pay = sum(i(b["amount_vnd"]) for b in bs if kinds[b["statement_line_id"]] == "payout" and i(b["amount_vnd"]) > 0)
    refd = sum(i(b["amount_vnd"]) for b in bs if kinds[b["statement_line_id"]] == "payout" and i(b["amount_vnd"]) < 0)
    tr = sum(i(b["amount_vnd"]) for b in bs if kinds[b["statement_line_id"]] == "transfer_candidate")
    inte = sum(i(b["amount_vnd"]) for b in bs if kinds[b["statement_line_id"]] == "interest")
    top = sum(i(b["amount_vnd"]) for b in bs if kinds[b["statement_line_id"]] == "owner_topup")
    return pay, refd, tr, inte, top


print(__doc__)
for mid in ("MCH-018", "MCH-011"):
    mm = D.merchants[mid]
    print(f"== F1. {mid} ({mm['business_type']}, {mm['size_band']}, bank {mm['bank_name']}) by channel ==")
    rows = []
    chans = sorted({r["o"]["channel_code"] for r in recs.values() if r["o"]["merchant_id"] == mid})
    for ch in chans + ["ALL"]:
        rs = [r for r in recs.values() if r["o"]["merchant_id"] == mid and (ch == "ALL" or r["o"]["channel_code"] == ch)]
        m = measures(rs)
        rows.append((ch, m["n"], m["it"], pc(m["match"]), pc(m["mmatch"]), f"{m['ded']:,.0f}", pc(m["eff"]), "-" if m["speed"] is None else f"{m['speed']:.1f}", m["unpaid_due"], m["exc"], f"{m['money_exc']}/{m['book_exc']}", f"{m['owed']:,}", f"{m['held']:,}", dict(sorted(m["ages"].items())), m["oldest"]))
    table(rows, ["channel", "orders", "in transit", "match rate", "money match", "deductions VND", "effective fee", "median days to payout", "due & unpaid", "unresolved", "money/books", "owed VND", "held VND", "owed by age (days)", "oldest owed (days)"])
    pay, refd, tr, inte, top = nonsales(mid)
    print(f"   bank credits: sales = payouts {pay:,} + matched customer transfers {tr:,}; refund/negative payout batches {refd:,}; NON-SALES credits = interest {inte:,} + owner's own-capital top-up {top:,}; non-sales share of all credits {(inte+top)/(pay+tr+inte+top):.1%} (without the top-up {(inte)/(pay+tr+inte):.2%})")
    xs = [r for r in recs.values() if r["o"]["merchant_id"] == mid and D.rc[r["primary"]]["is_exception"] == "1"]
    print("   exceptions:", [(r["oid"], r["primary"], r["hits"][r["primary"]]) for r in sorted(xs, key=lambda r: r["oid"])])
    print("   in-transit:", [(r["oid"], r["f"]["exp"].isoformat() if r.get("f") else "-", r.get("net", 0)) for r in recs.values() if r["o"]["merchant_id"] == mid and r["primary"] == "IN_TRANSIT"])
    print()

print("== F2. One line per merchant (all 40) ==")
rows = []
for mid in sorted(D.merchants):
    rs = [r for r in recs.values() if r["o"]["merchant_id"] == mid]
    m = measures(rs)
    pay, refd, tr, inte, top = nonsales(mid)
    rows.append((mid, D.merchants[mid]["business_type"][:4], m["n"], m["it"], pc(m["match"]), pc(m["mmatch"]), pc(m["eff"]), "-" if m["speed"] is None else f"{m['speed']:.1f}", m["unpaid_due"], m["exc"], f"{m['owed']:,}", f"{m['held']:,}", m["oldest"], f"{pay+tr:,}", f"{inte+top:,}"))
table(rows, ["merchant", "type", "orders", "in transit", "match rate", "money match", "effective fee", "median days to payout", "due & unpaid", "unresolved", "owed VND", "held VND", "oldest owed days", "sales credits", "non-sales credits"])
allm = measures(list(recs.values()))
print(f"all merchants: orders {allm['n']}, in transit {allm['it']}, match rate {pc(allm['match'])}, money match {pc(allm['mmatch'])}, effective fee {pc(allm['eff'])}, unresolved {allm['exc']}, owed {allm['owed']:,}, held {allm['held']:,}, owed by age {dict(sorted(allm['ages'].items()))}")
print("   channel family view (all merchants):")
rows = []
for fam in ("POS", "WEB", "MARKETPLACE", "FOOD"):
    rs = [r for r in recs.values() if FAMILY[r["o"]["channel_code"]] == fam]
    m = measures(rs)
    rows.append((fam, m["n"], m["it"], pc(m["match"]), pc(m["mmatch"]), pc(m["eff"]), f"{m['speed']:.1f}" if m["speed"] is not None else "-", m["exc"], f"{m['owed']:,}", f"{m['held']:,}"))
table(rows, ["family", "orders", "in transit", "match rate", "money match", "effective fee", "median days to payout", "unresolved", "owed", "held"])
print("   by business type:")
rows = []
for bt in ("company", "household"):
    rs = [r for r in recs.values() if D.merchants[r["o"]["merchant_id"]]["business_type"] == bt]
    m = measures(rs)
    rows.append((bt, m["n"], m["it"], pc(m["match"]), pc(m["mmatch"]), pc(m["eff"]), m["exc"], f"{m['owed']:,}", f"{m['held']:,}"))
table(rows, ["type", "orders", "in transit", "match rate", "money match", "effective fee", "unresolved", "owed", "held"])
# effective fee vs contract for demo merchants per provider
print("== F3. Contract fee versus effective fee by provider, MCH-018 and MCH-011 (settled electronic orders) ==")
rows = []
for mid in ("MCH-018", "MCH-011"):
    byp = defaultdict(list)
    for r in recs.values():
        if r["o"]["merchant_id"] == mid and r["L"] and r["caps"] and r["caps"][0]["method_code"] != "CASH" and not any(x["line_type"] == "refund" for x in r["L"]):
            byp[r["caps"][0]["provider_code"]].append(r)
    for pr, xs in sorted(byp.items()):
        g = sum(gross_of(r) for r in xs)
        d = sum(deductions(r) for r in xs)
        sp = [(sale_date(r) - r["f"]["start"].date()).days for r in xs]
        rows.append((mid, pr, len(xs), f"{g:,}", f"{d:,.0f}", f"{d/g:.2%}", f"{statistics.median(sp):.1f}", sum(1 for r in xs if r["primary"] != "NONE")))
table(rows, ["merchant", "provider", "settled orders", "gross receivable", "deductions", "effective fee", "median days to payout", "orders with an exception"])
