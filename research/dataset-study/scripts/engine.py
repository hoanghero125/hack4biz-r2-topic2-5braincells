"""Per-order evidence and signature tests (imported by the study scripts).

Every test is a predicate over structured records (amounts, dates, statuses, links, presence or absence of records).
The only free text kept is the order reference in a chargeback's bank description, used as corroboration of the
structural tie (function chargeback_text_ref, marked TEXT); no classification depends on it.
Exposure sign: positive = merchant short, negative = merchant holds too much.
"""
from common import *

STALE_FROM = "2026-10-15"  # used only by the report scripts to describe the MoMo change; detection uses superseded contract rows
CODES = ["NONE", "IN_TRANSIT", "FEE_NOT_ACCRUED", "FEE_OVERCHARGE", "STALE_FEE_SCHEDULE", "SETTLEMENT_LATE",
         "REFUND_NOT_SYNCED", "COD_NOT_REMITTED", "TRANSFER_UNMATCHED", "DUPLICATE_CAPTURE", "PARTIAL_PAYMENT",
         "PLATFORM_SUBSIDY_MISSING", "COMMISSION_NOT_ACCRUED", "PROVIDER_HOLD", "SHIPPING_OMITTED", "CHARGEBACK",
         "CANCEL_NOT_REFUNDED", "ORDER_MAPPING_ERROR", "FALSE_PAYMENT_SUCCESS", "CASH_DRAWER_SHORT",
         "WITHHOLDING_NOT_ACCRUED", "PAYOUT_NETTING"]
# order of precedence for the single primary bucket (strongest evidence first)
PRECEDENCE = ["ORDER_MAPPING_ERROR", "DUPLICATE_CAPTURE", "CANCEL_NOT_REFUNDED", "FALSE_PAYMENT_SUCCESS", "CHARGEBACK",
              "REFUND_NOT_SYNCED", "PAYOUT_NETTING", "SHIPPING_OMITTED", "FEE_OVERCHARGE", "PROVIDER_HOLD",
              "PARTIAL_PAYMENT", "TRANSFER_UNMATCHED", "COD_NOT_REMITTED", "SETTLEMENT_LATE", "STALE_FEE_SCHEDULE",
              "FEE_NOT_ACCRUED", "COMMISSION_NOT_ACCRUED", "WITHHOLDING_NOT_ACCRUED", "PLATFORM_SUBSIDY_MISSING",
              "CASH_DRAWER_SHORT", "IN_TRANSIT", "NONE"]


def hold_rule_overdue(exp):
    """Our own rule for held payments: same projected schedule and the same grace as a captured payment."""
    return overdue(exp)


def cash_shortages(D):
    """Package convention: the whole shortage of a counted day goes to the largest cash order of that merchant-day
    (tie: highest order_id). Returns {order_id: (shortage, date)} and the day rows."""
    out = {}
    days = []
    byday = defaultdict(list)
    for p in D.payments:
        if p["method_code"] == "CASH" and p["status"] == "success":
            byday[(p["merchant_id"], p["initiated_at"][:10])].append(p)
    for r in D.cash:
        if i(r["variance_vnd"]) < 0:
            ps = byday[(r["merchant_id"], r["business_date"])]
            best = max(ps, key=lambda p: (i(D.orders[p["true_order"]]["customer_payable_vnd"]), p["true_order"]))
            out[best["true_order"]] = (-i(r["variance_vnd"]), r["business_date"])
            days.append((r, ps, best["true_order"]))
    return out, days, byday


def bank_kinds(D):
    """Structured classification of every bank line (cached on D):
    payout (has an end-to-end link); interest / account_fee (counterparty equals the merchant's own bank);
    owner_topup (credit whose counterparty equals the merchant's own account name); provider_debit (debit whose counterparty
    is a payment provider: chargeback candidate); transfer_candidate (any other credit); other_debit."""
    if hasattr(D, "bank_kind"):
        return D.bank_kind
    providers = {c["provider_code"] for c in D.contracts}
    out = {}
    for b in D.bank:
        m = D.merchants[b["merchant_id"]]
        amt = i(b["amount_vnd"])
        if b["end_to_end_id"]:
            k = "payout"
        elif b["counterparty"] == m["bank_name"]:
            k = "interest" if amt > 0 else "account_fee"
        elif amt > 0 and b["counterparty"] == m["bank_account_name"]:
            k = "owner_topup"
        elif amt < 0 and b["counterparty"] in providers:
            k = "provider_debit"
        elif amt > 0:
            k = "transfer_candidate"
        else:
            k = "other_debit"
        out[b["statement_line_id"]] = k
    D.bank_kind = out
    return out


def sale_payout_date(D, p):
    sd = [l for l in D.sl_by_txn.get(p["provider_txn_id"], []) if l["line_type"] == "sale"]
    return date.fromisoformat(D.settlements[sd[0]["settlement_id"]]["settlement_date"]) if sd else None


def chargeback_candidates(D):
    """For every provider debit: the orders that could be its sale, using structure only: same merchant, a captured
    payment whose provider equals the debit's counterparty, a payout dated before the debit, debit larger than the payable."""
    kinds = bank_kinds(D)
    out = {}
    for b in D.bank:
        if kinds[b["statement_line_id"]] != "provider_debit":
            continue
        bd = date.fromisoformat(b["booking_date"])
        cand = []
        for oid, o in D.orders.items():
            if o["merchant_id"] != b["merchant_id"]:
                continue
            for p in D.pays.get(oid, []):
                if is_capture(p) and p["provider_code"] == b["counterparty"]:
                    sd = sale_payout_date(D, p)
                    if sd and sd < bd and -i(b["amount_vnd"]) > i(o["customer_payable_vnd"]):
                        cand.append(oid)
        out[b["statement_line_id"]] = sorted(set(cand))
    return out


def chargebacks(D):
    """Order tie of each provider debit by structure: the flat gap between debit and payable that recurs across debits
    (learned from the data: the modal gap over all candidate pairs, counted once per debit) picks the unique order.
    Returns ({order_id: bank line}, gap)."""
    cand = chargeback_candidates(D)
    lines = {b["statement_line_id"]: b for b in D.bank}
    gapcount = Counter()
    for sid, oids in cand.items():
        gaps = {-i(lines[sid]["amount_vnd"]) - i(D.orders[o]["customer_payable_vnd"]) for o in oids}
        gapcount.update(gaps)
    gap = gapcount.most_common(1)[0][0] if gapcount else None
    out = {}
    for sid, oids in cand.items():
        hit = [o for o in oids if -i(lines[sid]["amount_vnd"]) - i(D.orders[o]["customer_payable_vnd"]) == gap]
        if len(hit) == 1:
            out[hit[0]] = lines[sid]
    return out, gap


def chargeback_text_ref(D, b):
    """TEXT: the order named in the bank description 'CHARGEBACK <order reference>'. Corroboration only."""
    m = re.match(r"CHARGEBACK (\S+)", b["description"])
    return D.ref2order.get((b["merchant_id"], m.group(1).strip())) if m else None


def transfer_credits(D):
    """Credits that are neither payouts, interest nor owner top-ups: customer-transfer candidates (structure only)."""
    kinds = bank_kinds(D)
    return [b for b in D.bank if kinds[b["statement_line_id"]] == "transfer_candidate"]


def match_transfers(D, structural=True, window=3):
    """One-to-one matching of pending TRANSFER payments to unlinked credits (merchant, amount, credit date 0..window days
    after initiation). structural=False also admits every unlinked positive credit (interest and top-ups too), to show
    what the structure removes. Returns (order -> credit candidates, credit -> order candidates)."""
    kinds = bank_kinds(D)
    credits = transfer_credits(D) if structural else [b for b in D.bank if not b["end_to_end_id"] and i(b["amount_vnd"]) > 0]
    by_order, by_credit = {}, defaultdict(list)
    for p in D.payments:
        if p["status"] == "pending" and p["method_code"] == "TRANSFER":
            init = date.fromisoformat(p["initiated_at"][:10])
            cs = [b for b in credits if b["merchant_id"] == p["merchant_id"] and i(b["amount_vnd"]) == i(p["amount_vnd"])
                  and 0 <= (date.fromisoformat(b["booking_date"]) - init).days <= window]
            by_order[p["true_order"]] = [b["statement_line_id"] for b in cs]
            for b in cs:
                by_credit[b["statement_line_id"]].append(p["true_order"])
    return by_order, by_credit


def mapping_pairs(D):
    """{payment: (OMS-linked order, gateway-named order)} for every payment whose two keys disagree."""
    return {p["payment_id"]: (p["order_id"], p["true_order"]) for p in D.payments if p["order_id"] != p["true_order"]}


def mapping_evidence(D, p):
    """Booleans only: who paid? Compares the payer with the customers of the two orders (never prints a name)."""
    a, g = D.orders[p["order_id"]], D.orders[p["true_order"]]
    return dict(payer_is_oms_linked_customer=norm_name(p["payer_name"]) == norm_name(a["customer_name"]),
                payer_is_gateway_named_customer=norm_name(p["payer_name"]) == norm_name(g["customer_name"]),
                both_delivered=a["fulfillment_status"] == "delivered" and g["fulfillment_status"] == "delivered",
                same_customer=norm_name(a["customer_name"]) == norm_name(g["customer_name"]),
                same_payable=i(a["customer_payable_vnd"]) == i(g["customer_payable_vnd"]))


def build(D):
    """Compute the evidence record and signature hits for all 2,400 orders. Returns dict oid -> record."""
    cash_short, _, _ = cash_shortages(D)
    cbs, cb_gap = chargebacks(D)
    D.cb_gap = cb_gap
    by_order, by_credit = match_transfers(D)
    mapped = mapping_pairs(D)
    owners = {g for (_, g) in mapped.values()}
    targets = {a for (a, _) in mapped.values()}
    recs = {}
    for oid, o in D.orders.items():
        ps = D.pays.get(oid, [])                       # sorted by status then time (common.load)
        caps = sorted([p for p in ps if is_capture(p)], key=lambda p: p["completed_at"] or p["initiated_at"])
        succ = [p for p in ps if p["status"] == "success"]
        main = ps[0] if ps else None                   # the payment that speaks for the order
        f = forecast(D, oid)
        L = [l for p in ps for l in D.sl_by_txn.get(p["provider_txn_id"], [])]
        lt = defaultdict(int)
        for l in L:
            lt[l["line_type"]] += i(l["amount_vnd"])
        R = sum(lt.values())
        a = D.ar[oid]
        r = dict(oid=oid, o=o, ps=ps, main=main, caps=caps, f=f, L=L, lt=lt, R=R, a=a, hits={}, notes=[], component={})
        recs[oid] = r
        payable = i(o["customer_payable_vnd"])
        hits = r["hits"]
        is_target, is_owner = oid in targets, oid in owners
        r["is_target"], r["is_owner"] = is_target, is_owner
        # --- allocation: payment link conflict (gateway ref vs OMS order id). Exposure: one payable per pair, placed
        # provisionally on the OMS-linked order; the pair is "conflicting evidence, needs human review".
        if is_target or is_owner:
            hits["ORDER_MAPPING_ERROR"] = payable if is_target else 0
        # --- no capture family
        if not caps:
            st = main["status"] if main else "none"
            if st == "held":
                hf = forecast(D, oid, caps=ps)
                r["hold_fc"] = hf
                if hold_rule_overdue(hf["exp"]):
                    hits["PROVIDER_HOLD"] = hf["net_assumed"]
            elif st == "partial":
                hits["PARTIAL_PAYMENT"] = payable - i(main["amount_vnd"])
            elif st == "pending" and main["method_code"] == "TRANSFER":
                cs = by_order.get(oid, [])
                r["transfer_candidates"] = cs
                if len(cs) == 1 and len(by_credit[cs[0]]) == 1:
                    hits["TRANSFER_UNMATCHED"] = 0
            elif st in ("failed", "none") and all(p["status"] == "failed" for p in ps) and o["oms_payment_status"] == "paid" and not is_target:
                hits["FALSE_PAYMENT_SUCCESS"] = i(o["oms_paid_amount_vnd"])
        else:
            net = f["net_assumed"]
            r["net"] = net
            has_lines = bool(L)
            ref_lines = [l for l in L if l["line_type"] == "refund"]
            cb_debit = i(cbs[oid]["amount_vnd"]) if oid in cbs else 0     # negative
            r["Rm"] = R + cb_debit                                         # money attributed to the order
            r["assumed_rail"] = f["undetermined"]
            # duplicate capture
            if len(succ) > 1 and len({i(p["amount_vnd"]) for p in succ}) == 1:
                hits["DUPLICATE_CAPTURE"] = net - r["Rm"]
            # cancelled and not refunded
            if o["fulfillment_status"] == "cancelled" and has_lines and not ref_lines and oid not in D.refunds_by_order:
                hits["CANCEL_NOT_REFUNDED"] = -r["Rm"]
            # refund recorded by gateway, deducted in payout; OMS/books unchanged
            if oid in D.refunds_by_order and ref_lines:
                if i(a["revenue_511_vnd"]) > 0 and o["oms_payment_status"] == "paid":
                    hits["REFUND_NOT_SYNCED"] = 0
            # chargeback
            if oid in cbs:
                hits["CHARGEBACK"] = net - r["Rm"]
                r["component"]["CHARGEBACK"] = -cb_debit
                r["cb"] = cbs[oid]
            # payout lines vs contract
            if has_lines and len(succ) == 1:
                charged_fee = -lt["payment_fee"]
                sale = lt["sale"]
                pen = -lt["penalty"]
                if pen:
                    delivered_on_time = bool(o["delivered_at"]) and o["delivered_at"] <= o["promise_deliver_by"]
                    r["penalty"] = (pen, delivered_on_time)
                    if delivered_on_time:
                        hits["PAYOUT_NETTING"] = net - r["Rm"]
                        r["component"]["PAYOUT_NETTING"] = pen
                if i(o["shipping_customer_vnd"]) and sale == payable - i(o["shipping_customer_vnd"]) and o["channel_code"] not in ("SHOPEE", "TIKTOK", "LAZADA", "SFOOD", "GRAB"):
                    hits["SHIPPING_OMITTED"] = net - r["Rm"]
                    r["component"]["SHIPPING_OMITTED"] = i(o["shipping_customer_vnd"])
                if charged_fee > f["fee"]:
                    hits["FEE_OVERCHARGE"] = net - r["Rm"]
                    r["component"]["FEE_OVERCHARGE"] = charged_fee - f["fee"]
                # bookkeeping: compare books with payout lines
                fee_b, com_b, wh_b = i(a["fee_booked_vnd"]), i(a["commission_booked_vnd"]), i(a["withholding_booked_vnd"])
                fee_l, com_l, wh_l = charged_fee, -lt["commission"], -lt["withholding"]
                openar = i(a["open_ar_vnd"])
                l3 = i(a["liability_3387_vnd"])
                prov = caps[0]["provider_code"]
                if fee_l > fee_b and openar and "FEE_OVERCHARGE" not in hits:
                    superseded = [c_ for c_ in D.contracts if c_["merchant_id"] == o["merchant_id"] and c_["provider_code"] == prov and c_ not in contract_rows(D, o["merchant_id"], prov, f["start"].date())]
                    if fee_b > 0 and any(fee_of(c_, payable) == fee_b for c_ in superseded):
                        # booked fee equals the fee under a contract row that is no longer in force
                        hits["STALE_FEE_SCHEDULE"] = 0
                    elif fee_b == 0:
                        hits["FEE_NOT_ACCRUED"] = 0
                if com_l > com_b and openar:
                    hits["COMMISSION_NOT_ACCRUED"] = 0
                if wh_l > wh_b and openar:
                    hits["WITHHOLDING_NOT_ACCRUED"] = 0
                if l3 and lt["platform_subsidy"] and l3 == lt["platform_subsidy"]:
                    hits["PLATFORM_SUBSIDY_MISSING"] = 0
            # no payout line yet
            if not has_lines and caps[0]["method_code"] != "CASH":
                if overdue(f["exp"]):
                    hits["COD_NOT_REMITTED" if caps[0]["method_code"] == "COD" else "SETTLEMENT_LATE"] = net - r["Rm"]
                else:
                    r["in_window"] = True
            if oid in cash_short:
                hits["CASH_DRAWER_SHORT"] = cash_short[oid][0]
    for oid, r in recs.items():
        r["primary"] = next((c for c in PRECEDENCE if c in r["hits"]), None)
        if r["primary"] is None:
            main = r["main"]
            awaiting = bool(main) and main["status"] == "pending" and main["method_code"] == "COD"
            r["awaiting_delivery"] = awaiting
            r["primary"] = "IN_TRANSIT" if (r.get("in_window") or awaiting or (main and main["status"] == "held")) else "NONE"
    return recs


def ungated_signals(D, recs):
    """Every signal computed on its own, with no gate on another code and no precedence. Returns {order: set of codes}.
    Used to test whether any order really satisfies two signatures."""
    cbs, _ = chargebacks(D)
    by_order, by_credit = match_transfers(D)
    cash_short, _, _ = cash_shortages(D)
    mapped = mapping_pairs(D)
    owners = {g for (_, g) in mapped.values()}
    targets = {a for (a, _) in mapped.values()}
    out = {}
    for oid, r in recs.items():
        o, a, lt, ps = r["o"], r["a"], r["lt"], r["ps"]
        payable = i(o["customer_payable_vnd"])
        sig = set()
        succ = [p for p in ps if p["status"] == "success"]
        f = r["f"]
        R = r["R"]
        if oid in owners or oid in targets:
            sig.add("ORDER_MAPPING_ERROR")
        if len(succ) >= 2 and len({i(p["amount_vnd"]) for p in succ}) == 1:
            sig.add("DUPLICATE_CAPTURE")
        if o["fulfillment_status"] == "cancelled" and R > 0 and oid not in D.refunds_by_order and not lt.get("refund"):
            sig.add("CANCEL_NOT_REFUNDED")
        if oid in D.refunds_by_order and lt.get("refund") and i(a["revenue_511_vnd"]) > 0 and o["oms_payment_status"] == "paid":
            sig.add("REFUND_NOT_SYNCED")
        if oid in cbs:
            sig.add("CHARGEBACK")
        if lt.get("penalty") and o["delivered_at"] and o["delivered_at"] <= o["promise_deliver_by"]:
            sig.add("PAYOUT_NETTING")
        if i(o["shipping_customer_vnd"]) and lt.get("sale") and lt["sale"] == payable - i(o["shipping_customer_vnd"]) and o["channel_code"] in ("WEB", "POS"):
            sig.add("SHIPPING_OMITTED")
        if f and r["L"]:
            # per capture: a duplicate capture has two payment_fee lines, each compared with one contract fee
            fee_l = max(-sum(i(l["amount_vnd"]) for l in D.sl_by_txn.get(p["provider_txn_id"], []) if l["line_type"] == "payment_fee") for p in r["caps"])
            fee_b = i(a["fee_booked_vnd"])
            com_l, com_b = -lt.get("commission", 0), i(a["commission_booked_vnd"])
            wh_l, wh_b = -lt.get("withholding", 0), i(a["withholding_booked_vnd"])
            if fee_l > f["fee"]:
                sig.add("FEE_OVERCHARGE")
            prov = r["caps"][0]["provider_code"]
            sup = [c_ for c_ in D.contracts if c_["merchant_id"] == o["merchant_id"] and c_["provider_code"] == prov and c_ not in contract_rows(D, o["merchant_id"], prov, f["start"].date())]
            if fee_b > 0 and fee_l > fee_b and any(fee_of(c_, payable) == fee_b for c_ in sup):
                sig.add("STALE_FEE_SCHEDULE")
            if fee_l > 0 and fee_b == 0:
                sig.add("FEE_NOT_ACCRUED")
            if com_l > com_b:
                sig.add("COMMISSION_NOT_ACCRUED")
            if wh_l > wh_b:
                sig.add("WITHHOLDING_NOT_ACCRUED")
        if i(a["liability_3387_vnd"]) and lt.get("platform_subsidy") == i(a["liability_3387_vnd"]):
            sig.add("PLATFORM_SUBSIDY_MISSING")
        held = [p for p in ps if p["status"] == "held"]
        if held and hold_rule_overdue(forecast(D, oid, caps=held)["exp"]):
            sig.add("PROVIDER_HOLD")
        if any(p["status"] == "partial" and i(p["amount_vnd"]) < payable for p in ps):
            sig.add("PARTIAL_PAYMENT")
        cs = by_order.get(oid, [])
        if len(cs) == 1 and len(by_credit[cs[0]]) == 1:
            sig.add("TRANSFER_UNMATCHED")
        for p in r["caps"]:
            if p["method_code"] != "CASH" and not D.sl_by_txn.get(p["provider_txn_id"]) and overdue(forecast(D, oid, caps=[p])["exp"]):
                sig.add("COD_NOT_REMITTED" if p["method_code"] == "COD" else "SETTLEMENT_LATE")
        if o["oms_payment_status"] == "paid" and all(p["status"] == "failed" for p in ps) and not r["L"]:
            sig.add("FALSE_PAYMENT_SUCCESS")
        if oid in cash_short:
            sig.add("CASH_DRAWER_SHORT")
        out[oid] = sig
    return out
