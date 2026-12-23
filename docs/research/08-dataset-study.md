# 08. The dataset study: how each kind of difference shows up in the records

Sources: the data package under `assignment/dataset/ai-merchant-revenue-assurance/`, the payout rules in [03-payout-rules.md](03-payout-rules.md), the three fixed orders in [04-demo-situations.md](04-demo-situations.md), and the rough scan in [05-exception-landscape.md](05-exception-landscape.md) (called "note 05" below). Last checked: 10 December 2026. This note replaces note 05 as the basis for detection logic.

**Status: independently checked.** The classification (which bucket each of the 2,400 orders falls in, and its exposure) was re-derived independently and agreed on all 2,400 orders. The figures most open to error (VAT on refunded and cancelled orders, the mapping-error exposure and the totals it moves, the sizing rule, the transfer matching, the card-rail assumption, the open-receivable split, the Analyze measures) were then checked a second time.

**What is established, what is assumed, what is our own rule.** *Established:* everything a script prints below. *Assumed:* the domestic card rail for four overcharged card orders (85,128 VND of exposure, labelled in A.2); the flat 100,000 chargeback charge as a tie constant (learned from the data); the projected payout date of a held payment. *Our own rule, kept apart from the contractual figures:* the held-payment rule (D6), the mapping-error exposure (A.1, D10), the ageing anchors and measure definitions (F), and the rule choices listed at the end.

Exposure sign: positive = the merchant is short, negative = the merchant holds too much. Cut-off: end of 2 December 2026, Vietnam time. Each table or figure names its source as `[script, section]`. Scripts live in `research/dataset-study/scripts/`; run any of them from the repository root with `python3 -I -B research/dataset-study/scripts/<script> assignment/dataset/ai-merchant-revenue-assurance`. Every script prints the practice-set gate first.

## 0. Reproduction and headline

**Gate (printed first by every script, from `common.py`):** `PRACTICE SET GATE: net 50 of 50, date 50 of 50` (blank values included). Nothing below is trusted unless that line is printed.

| Script | Answers | Notes |
|---|---|---|
| `common.py`, `engine.py`, `scan_replica.py` | modules, not run directly | `common.py`: loader, calendar, contract lookup, the gate; `engine.py`: per-order signature tests, structured bank-line classification, one-to-one transfer matching; `scan_replica.py`: a copy of the labelling behind note 05, used only to list where it differs |
| `s01_classify.py` | A, B | sizing rules against the worked examples, per-code table, examples, near-misses, overlaps (gated and ungated), gaps, bucket distribution, comparison with note 05 |
| `s02_books.py` | C | ledger integrity, journal patterns, books versus settlement lines, 3387, open receivables, bank bridge |
| `s03_patterns.py` | D1 to D10 | penalties, chargebacks, transfers, cash, refunds, holds, partial/failed, non-sales, e-invoice, identifiers |
| `s04_settlement.py` | E | settlement date against expected date, in-transit composition |
| `s05_measures.py` | F | the Analyze measures |
| `s06_demo_candidates.py` | G | fourth-situation candidates and record trails |
| `s07_surprises.py` | H | document-versus-data checks and rule sensitivity |

**Primary-bucket distribution `[s01, A1 and B3]`** (every order in exactly one bucket; the script asserts that the sum is 2,400):

| code                     | is_exc | loss_stage | owner            | sizing rule        | orders | exposure VND |
|--------------------------|--------|------------|------------------|--------------------|--------|--------------|
| NONE                     | 0      | none       | -                | zero               | 1813   | 0            |
| IN_TRANSIT               | 0      | in_transit | -                | zero               | 220    | 0            |
| FEE_NOT_ACCRUED          | 1      | accounting | merchant_finance | zero               | 30     | 0            |
| FEE_OVERCHARGE           | 1      | at_risk    | payment_ops      | net_minus_received | 15     | 257,128      |
| STALE_FEE_SCHEDULE       | 1      | accounting | merchant_finance | zero               | 15     | 0            |
| SETTLEMENT_LATE          | 1      | at_risk    | payment_ops      | net_minus_received | 25     | 9,743,097    |
| REFUND_NOT_SYNCED        | 1      | accounting | merchant_finance | zero               | 20     | 0            |
| COD_NOT_REMITTED         | 1      | at_risk    | carrier_ops      | net_minus_received | 25     | 19,657,460   |
| TRANSFER_UNMATCHED       | 1      | unapplied  | bank_recon       | zero               | 25     | 0            |
| DUPLICATE_CAPTURE        | 1      | excess     | payment_ops      | net_minus_received | 15     | -9,078,128   |
| PARTIAL_PAYMENT          | 1      | at_risk    | merchant_finance | net_minus_received | 18     | 1,894,000    |
| PLATFORM_SUBSIDY_MISSING | 1      | accounting | merchant_finance | zero               | 18     | 0            |
| COMMISSION_NOT_ACCRUED   | 1      | accounting | merchant_finance | zero               | 25     | 0            |
| PROVIDER_HOLD            | 1      | at_risk    | payment_ops      | net_minus_received | 15     | 10,560,034   |
| SHIPPING_OMITTED         | 1      | at_risk    | payment_ops      | net_minus_received | 15     | 435,000      |
| CHARGEBACK               | 1      | realized   | payment_ops      | net_minus_received | 15     | 4,715,000    |
| CANCEL_NOT_REFUNDED      | 1      | excess     | merchant_finance | minus_received     | 15     | -8,358,126   |
| ORDER_MAPPING_ERROR      | 1      | allocation | payment_ops      | pair_payable       | 16     | 7,419,000    |
| FALSE_PAYMENT_SUCCESS    | 1      | at_risk    | payment_ops      | customer_payable   | 15     | 6,442,000    |
| CASH_DRAWER_SHORT        | 1      | realized   | store_ops        | drawer_shortage    | 15     | 1,022,000    |
| WITHHOLDING_NOT_ACCRUED  | 1      | accounting | merchant_finance | zero               | 15     | 0            |
| PAYOUT_NETTING           | 1      | at_risk    | marketplace_ops  | net_minus_received | 15     | 425,000      |

Sum: 2,400. Exception orders (`is_exception = 1`): 367 (unchanged by the mapping-error rule). Totals `[s01, A1]`:

| | Before the mapping-error rule (exposure 0) | After (one payable per pair) |
|---|---:|---:|
| Owed to merchants (positive exposure) | 55,150,719 | **62,569,719** |
| Held by merchants (negative exposure) | 17,436,254 | 17,436,254 |
| Net | 37,714,465 | 45,133,465 |

**Assumption inside the headline:** the FEE_OVERCHARGE exposure of 257,128 includes **85,128 that rests on an assumed domestic card rail** (ORD-00223, ORD-01267, ORD-01475, ORD-02156: the charged fee matches neither ONEPAY rail); 172,000 is determined by the contract. The ORDER_MAPPING_ERROR exposure of 7,419,000 is provisional and needs human review (A.1, D10).

Three structural facts drive everything else:

1. **Each exception code is planted in a clean, narrow shape.** With every signal computed on its own, without any gate on another code, the only orders that fire two signals are the 8 mapping targets that also look like a false payment (`[s01, B1b]`), and no order with a money or book difference is left outside a code (`[s01, B2]` reports 0 flagged orders). Counts are round (15, 18, 20, 25, 30) because the data was seeded per code; they are not production rates.
2. **Money is reconstructable end to end.** Every settlement net equals the sum of its lines and the bank credit found through `bank_reference` on all 1,695 payouts (`[s02, C0]`); a file-level bridge from bank to books closes to the dong using only the codes in A (`[s02, C5]`).
3. **Three rule points are decisive for correctness:** the gateway reference beats the OMS order id; money inside its window (plus the one-business-day grace) is never an exception; fees and net come from the contract row in force.

---

## A. Every root cause in the records

### A.0 Method and evidence discipline

For each code the hypothesis was written as a predicate over structured records (`engine.py`), run over all 2,400 orders, and then tested against orders that look similar but fail it (near-misses). "Shown" means a script prints the number. **No classification uses a free-text field.** The one place where text remains is the order reference in a chargeback's bank description, kept only as corroboration and marked **TEXT**.

**Common joins used by every signature** `[engine.build]`:

- Payment to order: `payments.provider_order_ref` (trimmed) to `sales_orders.channel_order_ref` (trimmed), same merchant. The OMS `payments.order_id` is used only to detect a conflict. Where an order has several payments, the one that speaks for it is chosen by status and then time, never by file order.
- Bank lines with no payout link are classified from structured fields only: counterparty equal to the merchant's own `bank_name` = interest (credit) or account fee (debit); a credit whose counterparty equals the merchant's own `bank_account_name` = owner top-up; a debit whose counterparty is a payment provider = card-dispute debit; any other credit = customer-transfer candidate `[engine.bank_kinds, s03 D3]`.
- Payment to payout line: `settlement_lines.provider_txn_id = payments.provider_txn_id`. The 25 pending transfers have an empty transaction id and are excluded from this join. The payout line's order reference names the same order as the payment's gateway reference on 4,644 of 4,644 lines, and the same order as the OMS id on 4,630 (the 14 others belong to the 8 mis-linked payments) `[s02, C0]`.
- Received money for an order `R` = sum of all payout lines (sale, platform subsidy, fees, commission, withholding, shipping fee, penalty, refund) joined by transaction id.
- Contractual net and expected date: [03-payout-rules.md](03-payout-rules.md), reproduced 50 of 50.

### A.1 Sizing rules, reproduced against the package's worked examples `[s01, A0]`

The script parses `samples/worked_examples.md` (no hard-coded numbers), recomputes each sample's contractual net from its inputs (21 of 21 equal the stated net), applies the sizing rule below to the stated "money attributed to the order", and compares with the stated exposure: **20 of 20 testable examples reproduce; 1 (SAMPLE-19, the cash drawer) is not testable**, because the sample gives only the shortage and no drawer count (its net still reproduces).

| sample    | code                     | sizing rule        | stated net | net by formula | stated received | stated exposure | exposure by rule   | result                  |
|-----------|--------------------------|--------------------|------------|----------------|-----------------|-----------------|--------------------|-------------------------|
| SAMPLE-01 | NONE                     | zero               | 43762      | 43762          | 43762           | 0               | 0                  | PASS                    |
| SAMPLE-02 | IN_TRANSIT               | zero               | 394835     | 394835         | 0               | 0               | 0                  | PASS                    |
| SAMPLE-03 | FEE_NOT_ACCRUED          | zero               | 325174     | 325174         | 325174          | 0               | 0                  | PASS                    |
| SAMPLE-04 | FEE_OVERCHARGE           | net_minus_received | 299342     | 299342         | 271342          | 28000           | 28000              | PASS                    |
| SAMPLE-05 | STALE_FEE_SCHEDULE       | zero               | 134945     | 134945         | 134945          | 0               | 0                  | PASS                    |
| SAMPLE-06 | SETTLEMENT_LATE          | net_minus_received | 373682     | 373682         | 0               | 373682          | 373682             | PASS                    |
| SAMPLE-07 | REFUND_NOT_SYNCED        | zero               | 234430     | 234430         | -3570           | 0               | 0                  | PASS                    |
| SAMPLE-08 | COD_NOT_REMITTED         | net_minus_received | 374135     | 374135         | 0               | 374135          | 374135             | PASS                    |
| SAMPLE-09 | TRANSFER_UNMATCHED       | zero               | 741000     | 741000         | 741000          | 0               | 0                  | PASS                    |
| SAMPLE-10 | DUPLICATE_CAPTURE        | net_minus_received | 122909     | 122909         | 245818          | -122909         | -122909            | PASS                    |
| SAMPLE-11 | PARTIAL_PAYMENT          | net_minus_received | 83000      | 83000          | 63000           | 20000           | 20000              | PASS                    |
| SAMPLE-12 | PLATFORM_SUBSIDY_MISSING | zero               | 304050     | 304050         | 304050          | 0               | 0                  | PASS                    |
| SAMPLE-13 | COMMISSION_NOT_ACCRUED   | zero               | 337510     | 337510         | 337510          | 0               | 0                  | PASS                    |
| SAMPLE-14 | PROVIDER_HOLD            | net_minus_received | 865318     | 865318         | 0               | 865318          | 865318             | PASS                    |
| SAMPLE-15 | SHIPPING_OMITTED         | net_minus_received | 257712     | 257712         | 237712          | 20000           | 20000              | PASS                    |
| SAMPLE-16 | CHARGEBACK               | net_minus_received | 49120      | 49120          | -100880         | 150000          | 150000             | PASS                    |
| SAMPLE-17 | CANCEL_NOT_REFUNDED      | minus_received     | 189888     | 189888         | 189888          | -189888         | -189888            | PASS                    |
| SAMPLE-18 | FALSE_PAYMENT_SUCCESS    | customer_payable   | 100878     | 100878         | 0               | 102000          | 102000             | PASS                    |
| SAMPLE-19 | CASH_DRAWER_SHORT        | drawer_shortage    | 605000     | 605000         | 0               | 20000           | n/a (drawer count) | NOT TESTABLE (net PASS) |
| SAMPLE-20 | WITHHOLDING_NOT_ACCRUED  | zero               | 256088     | 256088         | 256088          | 0               | 0                  | PASS                    |
| SAMPLE-21 | PAYOUT_NETTING           | net_minus_received | 1275450    | 1275450        | 1260450         | 15000           | 15000              | PASS                    |

The rules in words:

| Rule | Codes | Meaning |
|---|---|---|
| `net - received` | SETTLEMENT_LATE, COD_NOT_REMITTED, PROVIDER_HOLD, FEE_OVERCHARGE, PARTIAL_PAYMENT, SHIPPING_OMITTED, CHARGEBACK, PAYOUT_NETTING, DUPLICATE_CAPTURE | **order-level**: contractual net minus the money attributed to the order (a chargeback debit counts as negative money received; a second capture counts as extra money received). The engine sizes every one of these this way; the single component (the penalty, the shipping, the excess fee, the debit) gives the identical figure on every order, so no total changes `[s01, A1]` |
| `- received` | CANCEL_NOT_REFUNDED | the merchant is entitled to keep nothing, so the exposure is minus what it holds |
| `customer payable` | FALSE_PAYMENT_SUCCESS | the sample sizes at the amount the OMS says was collected (102,000) rather than at the net (100,878); see H and the questions |
| `0` | NONE, IN_TRANSIT, the five bookkeeping codes, REFUND_NOT_SYNCED, TRANSFER_UNMATCHED | money is right; the book or link correction amount is reported separately and is not exposure |
| `pair payable` | ORDER_MAPPING_ERROR | **our own rule, no sample.** The link follows the gateway reference, but the records conflict about which of the two delivered orders is the unpaid sale (D10). The pair's exposure is the payable of one order, placed provisionally on the OMS-linked order; the pair is labelled *conflicting evidence, needs human review*. 7,419,000 on 8 pairs; the gateway-named order of each pair carries 0 |
| `drawer shortage` | CASH_DRAWER_SHORT | the counted shortage |

### A.2 Per-code summary `[s01, A1]`

| code                     | is_exc | loss_stage | owner            | sizing rule        | orders | exposure VND |
|--------------------------|--------|------------|------------------|--------------------|--------|--------------|
| NONE                     | 0      | none       | -                | zero               | 1813   | 0            |
| IN_TRANSIT               | 0      | in_transit | -                | zero               | 220    | 0            |
| FEE_NOT_ACCRUED          | 1      | accounting | merchant_finance | zero               | 30     | 0            |
| FEE_OVERCHARGE           | 1      | at_risk    | payment_ops      | net_minus_received | 15     | 257,128      |
| STALE_FEE_SCHEDULE       | 1      | accounting | merchant_finance | zero               | 15     | 0            |
| SETTLEMENT_LATE          | 1      | at_risk    | payment_ops      | net_minus_received | 25     | 9,743,097    |
| REFUND_NOT_SYNCED        | 1      | accounting | merchant_finance | zero               | 20     | 0            |
| COD_NOT_REMITTED         | 1      | at_risk    | carrier_ops      | net_minus_received | 25     | 19,657,460   |
| TRANSFER_UNMATCHED       | 1      | unapplied  | bank_recon       | zero               | 25     | 0            |
| DUPLICATE_CAPTURE        | 1      | excess     | payment_ops      | net_minus_received | 15     | -9,078,128   |
| PARTIAL_PAYMENT          | 1      | at_risk    | merchant_finance | net_minus_received | 18     | 1,894,000    |
| PLATFORM_SUBSIDY_MISSING | 1      | accounting | merchant_finance | zero               | 18     | 0            |
| COMMISSION_NOT_ACCRUED   | 1      | accounting | merchant_finance | zero               | 25     | 0            |
| PROVIDER_HOLD            | 1      | at_risk    | payment_ops      | net_minus_received | 15     | 10,560,034   |
| SHIPPING_OMITTED         | 1      | at_risk    | payment_ops      | net_minus_received | 15     | 435,000      |
| CHARGEBACK               | 1      | realized   | payment_ops      | net_minus_received | 15     | 4,715,000    |
| CANCEL_NOT_REFUNDED      | 1      | excess     | merchant_finance | minus_received     | 15     | -8,358,126   |
| ORDER_MAPPING_ERROR      | 1      | allocation | payment_ops      | pair_payable       | 16     | 7,419,000    |
| FALSE_PAYMENT_SUCCESS    | 1      | at_risk    | payment_ops      | customer_payable   | 15     | 6,442,000    |
| CASH_DRAWER_SHORT        | 1      | realized   | store_ops        | drawer_shortage    | 15     | 1,022,000    |
| WITHHOLDING_NOT_ACCRUED  | 1      | accounting | merchant_finance | zero               | 15     | 0            |
| PAYOUT_NETTING           | 1      | at_risk    | marketplace_ops  | net_minus_received | 15     | 425,000      |

FEE_OVERCHARGE 257,128 = 172,000 determined by the contract + **85,128 assumption** (domestic card rail assumed on ORD-00223, ORD-01267, ORD-01475, ORD-02156; under the international rail the same four would total 69,664) `[s01, A1, A2]`. ORDER_MAPPING_ERROR 7,419,000 is provisional (conflicting evidence, needs human review).

Book or link correction amounts that are not exposure (from `[s01, A3]`, `[s02, C2]`, `[s02, C4]`): fee not accrued 246,209; stale MoMo schedule 55,324; commission not accrued 1,676,494; withholding not accrued 189,615; platform subsidy on 3387 635,000; unapplied transfers 9,597,000 (cash already in the bank); refunds: revenue and VAT still booked on the 20 returned orders (payable 18,927,000 refunded).

### A.3 Signature per code (what proves it)

"Structured" means amounts, dates, statuses, links and presence/absence of records. "Text" means a free-text field is part of the rule.

| Code | Orders | Signature (tables and fields) | Text or id-pattern dependence |
|---|---:|---|---|
| NONE | 1,813 | A capture exists; payout lines joined by transaction id sum to exactly the contractual net; `ar_subledger.open_ar_vnd = 0`, `liability_3387_vnd = 0`; booked fee, commission and withholding equal the payout lines; invoice AR = seller basis + platform subsidy + customer shipping; revenue + VAT = invoice. Includes 198 cash orders (213 cash orders minus the 15 that carry a drawer shortage) | none |
| IN_TRANSIT | 220 | Capture present (`success`, or `collected_by_carrier` COD) and no payout line; expected date + 1 business day is not before 2 Dec; open AR equals the contractual net on 219 of 219. 207 non-COD, 12 COD. Plus 1 order with only a `pending` COD payment on an undelivered order (no capture, no date): kept here because it needs no action, though the catalogue wording ("payout not yet due") fits it only loosely | none |
| FEE_NOT_ACCRUED | 30 | Payout `payment_fee` line equals the contract fee; payout net equals contractual net; `fee_booked_vnd = 0` and `open_ar_vnd` equals the fee line (30 of 30); the journal lacks the `D642 / C131` pair | none |
| FEE_OVERCHARGE | 15 | `payment_fee` line larger than the fee under the contract row in force (card rail: the row whose fee equals a charged fee; for 4 card orders none does, so the Appendix A domestic fallback is used and the amount is an **assumption**: 85,128 of the 257,128); net short by the excess; books copy the charged fee so `open_ar_vnd = 0` (15 of 15) | none |
| STALE_FEE_SCHEDULE | 15 | Settlement fee equals the contract in force; `fee_booked_vnd` is non-zero but equals the fee under a superseded contract row (110 bps; 15 of 15) and lower than the payout fee; open AR equals the difference (15 of 15). All 15 transactions are between 16 Oct and 17 Nov | the 15 Oct 2026 change is read from contract rows, not typed in |
| SETTLEMENT_LATE | 25 | `success` capture, not cash, not COD, no payout line, expected date + 1 business day before 2 Dec, status not held; open AR equals contractual net (25 of 25) | none |
| REFUND_NOT_SYNCED | 20 | `refunds.csv` row `completed` + a negative `refund` payout line equal to it (20 of 20) + `fulfillment_status = returned`; books still carry the full revenue and VAT and the original receipt (`bank_booked = original net`, 20 of 20); OMS `paid/settled` | none |
| COD_NOT_REMITTED | 25 | COD payment `collected_by_carrier`; `cod_shipments.remittance_status = pending`, delivered; no payout line; expected date + 1 business day before 2 Dec. All checks equal on 25 of 25: COD amount = payable, carrier fee = contract fee, shipment's `expected_remit_date` = our date, open AR = contractual net | none |
| TRANSFER_UNMATCHED | 25 | Payment `TRANSFER` status `pending` (empty transaction id, OMS `pending_transfer`); a credit that is a customer-transfer candidate by the structured bank classification (not interest, not an owner top-up, not a payout), same merchant, same amount, dated 0 to 2 days after initiation; matched one credit to one order (25 of 25 unique both ways); open AR = full payable; journal stops after the invoice | none. The payer-name comparison is optional corroboration and is not used |
| DUPLICATE_CAPTURE | 15 | Two `success` payments with the same gateway order reference and equal amount, distinct transaction ids, 3 minutes apart (15 of 15); both have a `sale` and a `payment_fee` line; books carry one receipt (`bank_booked = one net`) | none |
| PARTIAL_PAYMENT | 18 | Gateway status `partial` with amount below payable (60% to 80%); fulfilment delivered; OMS `partial/partial` with paid amount equal to the gateway amount; the paid part is in a payout `sale` line; open AR = unpaid remainder (18 of 18). All VIETQR or TRANSFER, so no fee on the part | none |
| PLATFORM_SUBSIDY_MISSING | 18 | Payout has a `platform_subsidy` line; invoice AR = seller basis + customer shipping (subsidy omitted; 18 of 18); `liability_3387_vnd` equals the subsidy line (18 of 18) and the order's `discount_platform_vnd`; open AR = 0 because the bank received more than the invoice | none |
| COMMISSION_NOT_ACCRUED | 25 | Payout has a `commission` line; `commission_booked_vnd = 0`; open AR equals the commission line (25 of 25) | none |
| PROVIDER_HOLD | 15 | Payment status `held` (reason `RISK_REVIEW` on all 15); no payout line; projected payout date (our rule, D6) + 1 business day before 2 Dec; OMS `paid/unsettled`; open AR equals the projected net (15 of 15). The catalogue says "success but held", the data says status `held` | the reason is a status/field value |
| SHIPPING_OMITTED | 15 | WEB/POS order with customer shipping > 0; payment amount = payable; payout `sale` line = payable minus shipping; open AR = shipping (15 of 15) | none |
| CHARGEBACK | 15 | Bank debit with no payout link whose counterparty is a payment provider (the acquirer of a captured card payment of that merchant), a payout of that payment dated before the debit, debit = payable + 100,000 (15 of 15), dated 17 to 35 days after the sale payout; the sale was paid out normally; books unchanged (`bank_booked = original net`, no later journal line) | **TEXT, corroboration only:** the order is also named in the bank description (`CHARGEBACK <order reference>`); it names the same order as the structural tie on 15 of 15 and is not used to classify. The structural tie needs the flat 100,000 constant, learned from this data. See D2 for fragility |
| CANCEL_NOT_REFUNDED | 15 | `fulfillment_status = cancelled` (0 of 15 have a refund row), captured and paid out (payout lines present), no `refund` line; books carry the receipt | none |
| ORDER_MAPPING_ERROR | 16 orders (8 pairs, one payment each) | `payments.order_id` differs from the order named by `provider_order_ref`. OMS-linked order: OMS `paid/settled`, books cash booked, no gateway-linked payment or payout line. Gateway-named order: OMS `unpaid`, open AR = payable, the payout line carries its reference. Both orders delivered (8 of 8), equal payables (8 of 8), same merchant and order timestamp (8 of 8), different customers on 7 of 8. **Conflicting evidence:** the payer equals the OMS-linked order's customer on 8 of 8 (and the gateway-named order's customer on 1, the pair whose customers are equal), whereas on the 2,389 correctly linked payments the payer always equals the order's customer. So one delivered sale per pair is unpaid, and the two keys disagree about which. Exposure = one payable per pair, placed provisionally on the OMS-linked order; needs human review | the consecutive ids are observed, never a rule; the payer comparison compares names and only reports booleans |
| FALSE_PAYMENT_SUCCESS | 15 | OMS `paid/settled` with paid amount = payable; no payment row at all (10 orders) or only `failed` payments (5, reason `TIMEOUT_AT_TERMINAL`); no payout line, no credit; books have 112 booked for the full payable (15 of 15); not an OMS-linked mapping order | none |
| CASH_DRAWER_SHORT | 15 | `cash_drawer_daily.variance_vnd < 0`; expected_cash equals the sum of that merchant-day's CASH payments (202 of 202 days); shortage assigned to the largest cash order of the day (package convention); books carry the full cash | none |
| WITHHOLDING_NOT_ACCRUED | 15 | Payout has a `withholding` line (only household merchants have any); `withholding_booked_vnd = 0`; open AR = the line (15 of 15) | none |
| PAYOUT_NETTING | 15 | Settlement `penalty` line attached to an order whose `delivered_at <= promise_deliver_by` (15 of 15, all 20 minutes early); open AR equals the penalty (15 of 15) | none. The line's description says "late delivery" (text) and the timestamps contradict it; the rule uses only `line_type` and the timestamps |

### A.4 Three examples per code `[s01, A2]`

Key values per order: merchant, channel, payment provider/status, payable, contractual net, expected payout date, money received through payout lines, open AR, 3387, exposure.

```text
-- NONE
   ORD-00001 | MCH-012 | POS | VIETQR/success | payable 788000 | net 788000 | expected 2026-09-03 | received 788000 | openAR 0 3387 0 | exposure 0
   ORD-00002 | MCH-008 | GRAB | GRABFOOD/success | payable 101000 | net 105630 | expected 2026-09-11 | received 105630 | openAR 0 3387 0 | exposure 0
   ORD-00003 | MCH-007 | POS | VIETQR/success | payable 142000 | net 142000 | expected 2026-09-03 | received 142000 | openAR 0 3387 0 | exposure 0
-- IN_TRANSIT
   ORD-02172 | MCH-001 | GRAB | GRABFOOD/success | payable 78000 | net 57330 | expected 2026-12-01 | openAR 57330 3387 0 | exposure 0
   ORD-02174 | MCH-004 | GRAB | GRABFOOD/success | payable 93000 | net 49750 | expected 2026-12-01 | openAR 49750 3387 0 | exposure 0
   ORD-02181 | MCH-017 | WEB | JNT/collected_by_carrier | payable 141000 | net 127885 | expected 2026-12-02 | openAR 127885 3387 0 | exposure 0
-- FEE_NOT_ACCRUED
   ORD-00035 | MCH-017 | POS | VNPAY/success | payable 501000 | net 496591 | expected 2026-09-04 | received 496591 | openAR 4409 3387 0 | exposure 0
   ORD-00107 | MCH-014 | POS | VNPAY/success | payable 678000 | net 672034 | expected 2026-09-07 | received 672034 | openAR 5966 3387 0 | exposure 0
   ORD-00169 | MCH-032 | POS | VNPAY/success | payable 3593000 | net 3561382 | expected 2026-09-08 | received 3561382 | openAR 31618 3387 0 | exposure 0
-- FEE_OVERCHARGE
   ORD-00061 | MCH-016 | WEB | MOMO/success | payable 258000 | net 255162 | expected 2026-09-04 | received 227162 | openAR 0 3387 0 | exposure 28,000
   ORD-00200 | MCH-019 | POS | ZALOPAY/success | payable 180000 | net 177840 | expected 2026-09-09 | received 171840 | openAR 0 3387 0 | exposure 6,000
   ORD-00223 | MCH-028 | POS | ONEPAY/success | payable 286000 | net 280966 | expected 2026-09-11 | received 260966 | openAR 0 3387 0 | exposure 20,000 [ASSUMPTION: domestic rail assumed]
-- STALE_FEE_SCHEDULE
   ORD-01247 | MCH-032 | POS | MOMO/success | payable 502000 | net 494470 | expected 2026-10-19 | received 494470 | openAR 2008 3387 0 | exposure 0
   ORD-01251 | MCH-029 | WEB | MOMO/success | payable 2789000 | net 2747165 | expected 2026-10-19 | received 2747165 | openAR 11156 3387 0 | exposure 0
   ORD-01255 | MCH-011 | WEB | MOMO/success | payable 735000 | net 723975 | expected 2026-10-19 | received 723975 | openAR 2940 3387 0 | exposure 0
-- SETTLEMENT_LATE
   ORD-00094 | MCH-024 | POS | VNPAY/success | payable 365000 | net 361788 | expected 2026-09-07 | openAR 361788 3387 0 | exposure 361,788
   ORD-00115 | MCH-022 | POS | VIETQR/success | payable 457000 | net 457000 | expected 2026-09-07 | openAR 457000 3387 0 | exposure 457,000
   ORD-00175 | MCH-025 | WEB | VNPAY/success | payable 95000 | net 94164 | expected 2026-09-08 | openAR 94164 3387 0 | exposure 94,164
-- REFUND_NOT_SYNCED
   ORD-00018 | MCH-037 | POS | VIETQR/success | payable 236000 | net 236000 | expected 2026-09-03 | received 0 | openAR 0 3387 0 | exposure 0
   ORD-00031 | MCH-028 | POS | MOMO/success | payable 333000 | net 329337 | expected 2026-09-04 | received -3663 | openAR 0 3387 0 | exposure 0
   ORD-00055 | MCH-015 | POS | ONEPAY/success | payable 407000 | net 399837 | expected 2026-09-07 | received -7163 | openAR 0 3387 0 | exposure 0
-- COD_NOT_REMITTED
   ORD-00047 | MCH-018 | WEB | JNT/collected_by_carrier | payable 436000 | net 418460 | expected 2026-09-14 | openAR 418460 3387 0 | exposure 418,460
   ORD-00058 | MCH-013 | WEB | GHN/collected_by_carrier | payable 2462000 | net 2414070 | expected 2026-09-14 | openAR 2414070 3387 0 | exposure 2,414,070
   ORD-00205 | MCH-027 | WEB | GHTK/collected_by_carrier | payable 216000 | net 201760 | expected 2026-09-18 | openAR 201760 3387 0 | exposure 201,760
-- TRANSFER_UNMATCHED
   ORD-00186 | MCH-036 | POS | BANK_TRANSFER/pending | payable 734000 | openAR 734000 3387 0 | exposure 0
   ORD-00197 | MCH-007 | POS | BANK_TRANSFER/pending | payable 343000 | openAR 343000 3387 0 | exposure 0
   ORD-00242 | MCH-005 | POS | BANK_TRANSFER/pending | payable 320000 | openAR 320000 3387 0 | exposure 0
-- DUPLICATE_CAPTURE
   ORD-00373 | MCH-011 | WEB | VNPAY/success | payable 931000 | net 922807 | expected 2026-09-15 | received 1845614 | openAR 0 3387 0 | exposure -922,807
   ORD-00465 | MCH-001 | POS | VNPAY/success | payable 569000 | net 563993 | expected 2026-09-18 | received 1127986 | openAR 0 3387 0 | exposure -563,993
   ORD-00556 | MCH-026 | POS | VIETQR/success | payable 92000 | net 92000 | expected 2026-09-22 | received 184000 | openAR 0 3387 0 | exposure -92,000
-- PARTIAL_PAYMENT
   ORD-00060 | MCH-017 | WEB | VIETQR/partial | payable 209000 | received 168000 | openAR 41000 3387 0 | exposure 41,000
   ORD-00481 | MCH-011 | WEB | VIETQR/partial | payable 503000 | received 403000 | openAR 100000 3387 0 | exposure 100,000
   ORD-00512 | MCH-003 | POS | VIETQR/partial | payable 85000 | received 51000 | openAR 34000 3387 0 | exposure 34,000
-- PLATFORM_SUBSIDY_MISSING
   ORD-00036 | MCH-029 | SHOPEE | SHOPEE/success | payable 6031000 | net 5666630 | expected 2026-09-07 | received 5666630 | openAR 0 3387 40000 | exposure 0
   ORD-00101 | MCH-014 | TIKTOK | TIKTOK/success | payable 334000 | net 388920 | expected 2026-09-09 | received 388920 | openAR 0 3387 50000 | exposure 0
   ORD-00426 | MCH-001 | GRAB | GRABFOOD/success | payable 355000 | net 297975 | expected 2026-09-25 | received 297975 | openAR 0 3387 30000 | exposure 0
-- COMMISSION_NOT_ACCRUED
   ORD-00006 | MCH-029 | SHOPEE | SHOPEE/success | payable 3383000 | net 3204540 | expected 2026-09-04 | received 3204540 | openAR 187715 3387 0 | exposure 0
   ORD-00080 | MCH-035 | SHOPEE | SHOPEE/success | payable 207000 | net 187749 | expected 2026-09-07 | received 187749 | openAR 16146 3387 0 | exposure 0
   ORD-00087 | MCH-014 | TIKTOK | TIKTOK/success | payable 1002000 | net 957760 | expected 2026-09-09 | received 957760 | openAR 104200 3387 0 | exposure 0
-- PROVIDER_HOLD
   ORD-00014 | MCH-040 | POS | ZALOPAY/held | payable 30000 | hold-net 29640 projected 2026-09-03 | openAR 29640 3387 0 | exposure 29,640
   ORD-00027 | MCH-020 | SHOPEE | SHOPEE/held | payable 1343000 | hold-net 1215415 projected 2026-09-07 | openAR 1215415 3387 0 | exposure 1,215,415
   ORD-00056 | MCH-023 | TIKTOK | TIKTOK/held | payable 376000 | hold-net 312760 projected 2026-09-08 | openAR 312760 3387 0 | exposure 312,760
-- SHIPPING_OMITTED
   ORD-00016 | MCH-032 | WEB | MOMO/success | payable 3092000 | net 3057988 | expected 2026-09-03 | received 3032988 | openAR 25000 3387 0 | exposure 25,000
   ORD-00141 | MCH-027 | WEB | VNPAY/success | payable 127000 | net 125882 | expected 2026-09-08 | received 95882 | openAR 30000 3387 0 | exposure 30,000
   ORD-00309 | MCH-017 | WEB | VIETQR/success | payable 154000 | net 154000 | expected 2026-09-15 | received 124000 | openAR 30000 3387 0 | exposure 30,000
-- CHARGEBACK
   ORD-00020 | MCH-019 | POS | ONEPAY/success | payable 181000 | net 177814 | expected 2026-09-04 | received 177814 | openAR 0 3387 0 | debit -281000 on 2026-10-02 | exposure 281,000
   ORD-00065 | MCH-015 | POS | ONEPAY/success | payable 204000 | net 200410 | expected 2026-09-07 | received 200410 | openAR 0 3387 0 | debit -304000 on 2026-10-02 | exposure 304,000
   ORD-00146 | MCH-015 | POS | ONEPAY/success | payable 105000 | net 103152 | expected 2026-09-09 | received 103152 | openAR 0 3387 0 | debit -205000 on 2026-10-06 | exposure 205,000
-- CANCEL_NOT_REFUNDED
   ORD-00176 | MCH-027 | POS | ONEPAY/success | payable 88000 | net 86451 | expected 2026-09-09 | received 86451 | openAR 0 3387 0 | exposure -86,451
   ORD-00192 | MCH-007 | POS | VIETQR/success | payable 131000 | net 131000 | expected 2026-09-09 | received 131000 | openAR 0 3387 0 | exposure -131,000
   ORD-00193 | MCH-040 | POS | VNPAY/success | payable 34000 | net 33701 | expected 2026-09-09 | received 33701 | openAR 0 3387 0 | exposure -33,701
-- ORDER_MAPPING_ERROR
   ORD-00219 | MCH-015 | POS | no payment row | payable 178000 | openAR 0 3387 0 | exposure 178,000
   ORD-00220 | MCH-015 | POS | VIETQR/success | payable 178000 | net 178000 | expected 2026-09-10 | received 178000 | openAR 178000 3387 0 | exposure 0
   ORD-00408 | MCH-007 | POS | no payment row | payable 125000 | openAR 0 3387 0 | exposure 125,000
-- FALSE_PAYMENT_SUCCESS
   ORD-00010 | MCH-028 | POS | no payment row | payable 139000 | openAR 0 3387 0 | exposure 139,000
   ORD-00041 | MCH-017 | POS | no payment row | payable 292000 | openAR 0 3387 0 | exposure 292,000
   ORD-00050 | MCH-024 | WEB | no payment row | payable 118000 | openAR 0 3387 0 | exposure 118,000
-- CASH_DRAWER_SHORT
   ORD-00026 | MCH-032 | POS | CASH/success | payable 891000 | net 891000 | expected 2026-09-01 | openAR 0 3387 0 | exposure 150,000
   ORD-00104 | MCH-040 | POS | CASH/success | payable 244000 | net 244000 | expected 2026-09-04 | openAR 0 3387 0 | exposure 50,000
   ORD-00225 | MCH-036 | POS | CASH/success | payable 354000 | net 354000 | expected 2026-09-09 | openAR 0 3387 0 | exposure 80,000
-- WITHHOLDING_NOT_ACCRUED
   ORD-00067 | MCH-021 | SHOPEE | SHOPEE/success | payable 546000 | net 491400 | expected 2026-09-07 | received 491400 | openAR 8190 3387 0 | exposure 0
   ORD-00130 | MCH-030 | LAZADA | LAZADA/success | payable 6873000 | net 6346860 | expected 2026-09-09 | received 6346860 | openAR 103395 3387 0 | exposure 0
   ORD-00362 | MCH-008 | SFOOD | SHOPEEFOOD/success | payable 43000 | net 18540 | expected 2026-09-15 | received 18540 | openAR 645 3387 0 | exposure 0
-- PAYOUT_NETTING
   ORD-00270 | MCH-003 | SFOOD | SHOPEEFOOD/success | payable 90000 | net 72450 | expected 2026-09-14 | received 57450 | openAR 15000 3387 0 | penalty 15000 on-time True | exposure 15,000
   ORD-00271 | MCH-006 | GRAB | GRABFOOD/success | payable 79000 | net 39645 | expected 2026-09-22 | received 29645 | openAR 10000 3387 0 | penalty 10000 on-time True | exposure 10,000
   ORD-00418 | MCH-030 | SHOPEE | SHOPEE/success | payable 4159000 | net 3847075 | expected 2026-09-18 | received 3807075 | openAR 40000 3387 0 | penalty 40000 on-time True | exposure 40,000
```

### A.5 Near-misses (look similar, are not the code) `[s01, A3]`

| Code | Surface that looks similar | What separates it | Numbers |
|---|---|---|---|
| IN_TRANSIT vs SETTLEMENT_LATE / COD_NOT_REMITTED | captured, no payout line, open receivable | the date rule only. Expected date + 1 business day vs 2 Dec | 269 captured unpaid non-cash orders: 50 overdue (25 COD, 25 non-COD), 219 inside the window. 75 are due on 1 Dec (inside only through the grace day), 54 on 2 Dec (not later than the cut-off), 90 later. The latest overdue expected date is 11 Nov; there are no unpaid orders expected between 12 and 30 Nov, so the edge of the rule is never exercised by overdue items |
| FEE_OVERCHARGE | `payments.fee_vnd` above the contract payment fee | on ESCROW rows `fee_vnd` is the sum of all platform deductions, so it exceeds the payment fee on 705 of 705 successful rows (not an overcharge); compare payout lines with the contract fee, per component | 82 settled card orders were charged the international rail fee (legitimate, equals a contract row), 159 the domestic fee, 4 neither (the overcharges) |
| STALE_FEE_SCHEDULE | MoMo orders after 15 Oct with open AR | booked fee equals a superseded contract row's fee (not zero) | 123 settled MoMo orders on/after 15 Oct: 94 clean, 15 stale, 5 fee not accrued, 3 overcharge, 3 mapping, 2 shipping omitted, 1 refund. 111 before: 100 clean and 11 other codes. 5 of the stale orders are household |
| FEE_NOT_ACCRUED / COMMISSION / WITHHOLDING | open AR on a settled order | which booked component is zero and which payout line equals the open AR | fee 30/30, commission 25/25, withholding 15/15. 72 settled orders have a fee line equal to the withholding line (both 150 bps): open AR alone cannot tell them apart; the zero booked component can |
| WITHHOLDING_NOT_ACCRUED | any marketplace order of a household | only household contracts carry withholding | 299 withholding lines, 284 booked, 15 not booked; 0 company contracts have `withholding_bps > 0` |
| PLATFORM_SUBSIDY_MISSING | marketplace orders with a platform subsidy | invoice AR omitting the subsidy and a 3387 credit | 279 subsidy lines: 237 clean, 18 missing, 24 on orders with another code. 261 of 279 books include the subsidy correctly |
| DUPLICATE_CAPTURE | two similar orders at the same merchant, same amount, same minute | one order, two payments with the same gateway reference and distinct transaction ids | 8 groups of different orders with the same merchant, timestamp and payable exist; all 8 are mapping pairs, not duplicates |
| CANCEL_NOT_REFUNDED vs REFUND_NOT_SYNCED | order not in "delivered" state, money taken | a refund row and a refund payout line | cancelled 15 (0 refunds), returned 20 (20 refunds, 20 refund lines) |
| CHARGEBACK | negative bank lines | payout link, counterparty, order tie | 151 negative statement lines: 120 account fees (counterparty is the merchant's own bank), 16 refund-netted payout batches (have a payout link) and 15 debits from a payment provider (the chargebacks) |
| ORDER_MAPPING_ERROR vs FALSE_PAYMENT_SUCCESS | OMS paid, no gateway capture, no payout, books show cash | a payment row exists whose OMS order id is this order but whose gateway reference names another | 23 such orders: 15 false success, 8 OMS-linked mapping orders |
| TRANSFER_UNMATCHED | bank credit without a payout link | the structured bank classification (not interest, not an owner top-up), then a one-to-one match to a pending transfer by merchant, amount and date window | 25 customer-transfer candidates, all matched; 160 interest credits and 4 owner top-ups are excluded by structure. Without that exclusion ORD-00367 has two candidate credits by amount (a transfer and an interest credit of the same amount); with it, one (D3) |
| PARTIAL_PAYMENT / PROVIDER_HOLD / failed | payment that is not a capture | gateway status | held 15, partial 18, failed 5, pending 26 (25 transfers + 1 COD) |
| SHIPPING_OMITTED | direct-channel orders with customer shipping | `sale` line equals payable minus shipping | 427 settled WEB/POS orders carry shipping: 405 sale line = payable, 15 omitted, 7 duplicates (sale line doubled) |
| PAYOUT_NETTING | late deliveries | a penalty line on an on-time order | 148 of 697 marketplace/food orders were delivered after the promise and none has a penalty; the 15 penalties are all on on-time orders |
| CASH_DRAWER_SHORT | cash orders | variance < 0 | 202 counted days: 15 short, 0 over, 187 exact |
| COD_NOT_REMITTED | pending COD shipments | date rule and delivery | 38 pending shipments: 25 overdue, 12 inside the window, 1 undelivered (no collection) |

---

## B. Overlaps and gaps

### B.1 Orders satisfying more than one signature `[s01, B1]`

By the full signatures in A.3, run through the engine: none (0 orders). That result is partly true by construction, because some tests are gated by others, so a second test computes every signal on its own, with no gate and no precedence `[s01, B1b]`: **8 orders fire two signals** (the 8 OMS-linked mapping orders also fire FALSE_PAYMENT_SUCCESS) and nothing else overlaps; 359 exception orders fire exactly the signal of their bucket, and the 2,033 orders in NONE and IN_TRANSIT fire none.

| higher-ranked code    | what it could hide in principle                                               | orders where something is hidden | hidden signals               |
|-----------------------|-------------------------------------------------------------------------------|----------------------------------|------------------------------|
| ORDER_MAPPING_ERROR   | a false-payment reading of the same order; a late-payout reading of the owner | 8                                | {'FALSE_PAYMENT_SUCCESS': 8} |
| DUPLICATE_CAPTURE     | a cancellation of the same order (shown at minus one net when minus two nets are held); a fee or bookkeeping gap on the doubled payout | 0                                | -                            |
| CANCEL_NOT_REFUNDED   | a chargeback on the same order (a refund would then be proposed for money the card scheme already took back); a bookkeeping gap | 0                                | -                            |
| FALSE_PAYMENT_SUCCESS | a mapping reading (the target has no payment)                                 | 0                                | -                            |
| CHARGEBACK            | a fee gap or bookkeeping gap on the sale that was charged back                | 0                                | -                            |
| REFUND_NOT_SYNCED     | a penalty, missing shipping or an overcharge on the returned order (exposure would show 0); a fee or commission gap | 0                                | -                            |
| PAYOUT_NETTING        | an unbooked-commission or unbooked-withholding gap on the same payout         | 0                                | -                            |
| SHIPPING_OMITTED      | a fee overcharge or unbooked fee on the same payout                           | 0                                | -                            |
| FEE_OVERCHARGE        | a stale-schedule or unbooked-fee reading of the same fee                      | 0                                | -                            |

Precedence keeps one primary per order; every signal stays visible in this test, so nothing is lost. Looser, surface-level readings also overlap, and these are the ambiguities an investigator would face:

| Overlap | Orders | Stronger reading and why |
|---|---:|---|
| OMS-linked mapping order also looks like FALSE_PAYMENT_SUCCESS (OMS paid, no gateway capture, no payout, books show cash) | 8 | ORDER_MAPPING_ERROR. A payment row is attached to the order by the OMS and its gateway reference names the neighbour order; the neighbour's payout line carries the same amount; the pair shares merchant, timestamp and payable (8 of 8). A false success has no such payment row (10 have no row at all, 5 only a failed one). Which of the two orders is really unpaid is not settled by the records (D10) |
| Gateway-named order looks like an unpaid or late order | 8 | ORDER_MAPPING_ERROR. Its payout line carries its reference and the money is in the bank; whether that money belongs to it or to the OMS-linked order is the open question of the pair. Chasing either customer before review risks a second charge |
| Penalty order has an open receivable equal to the penalty, like a bookkeeping gap | 15 | PAYOUT_NETTING. The open amount is the penalty line, the books are not wrong; the claim is against the platform and rests on the delivery timestamps |
| Short-shipping order has an open receivable equal to shipping, like a bookkeeping gap | 15 | SHIPPING_OMITTED. The payout `sale` line is short by exactly `shipping_customer` while the payment log shows the full amount, so a provider owes money; the books are right |
| Fee line equals withholding line (both 150 bps) | 72 orders | decided by which booked component is zero (3 of the 15 withholding gaps are on such orders) |
| Held payment looks paid in OMS | 15 | PROVIDER_HOLD. OMS says `paid/unsettled`; the gateway status is `held` |

### B.2 Money or book differences that fit no code `[s01, B2]`

This study tested every order in NONE or IN_TRANSIT for: payout net differing from contractual net, 3387 balance, open receivable outside the window, open AR differing from the net on in-transit orders, capture amount differing from payable, invoice AR differing from basis + subsidy + shipping, revenue + VAT differing from the invoice, VAT in books differing from the order's VAT, booked fee/commission/withholding differing from the payout lines. **Flagged orders: 0.** The cash bridge in `[s02, C5]` also closes, which says no hidden cash difference exists either.

What is outside every order-level code, so the catalogue has no home for it:

| Item | Count | Amount | Where it shows |
|---|---:|---:|---|
| `adjustment` settlement lines (period costs, not tied to orders) | 24 | -13,600,000 | payout batches; no entry in the journal |
| Bank interest credits | 160 | 12,750,000 | bank statement |
| Account service fees | 120 | -2,673,000 | bank statement |
| Owner top-ups (the owner's own capital: counterparty equals the merchant's own account name) | 4 | 320,000,000 | bank statement (MCH-009, MCH-018, MCH-027, MCH-036, all dated 15 Sep) |
| One refund larger than the customer paid | 1 | 100,000 | ORD-01090 refund 332,000, payable 232,000 (the payout reversed sale 282,000 + subsidy 50,000; the merchant outcome is -fees, like the other refunds) |

All are covered in D8 and H; none is an order exception in the catalogue.

### B.3 Orders note 05 mislabelled `[s01, B4]`

The labels in [note 05](05-exception-landscape.md) map one-to-one onto the codes except:

| Note 05 label | Orders | This study | Why it matters |
|---|---:|---|---|
| `books only (money correct)` | 103 | split into FEE_NOT_ACCRUED 30, COMMISSION_NOT_ACCRUED 25, PLATFORM_SUBSIDY_MISSING 18, STALE_FEE_SCHEDULE 15, WITHHOLDING_NOT_ACCRUED 15 | the case grades the cause per code and each has a different action |
| `ok` | 15 | CASH_DRAWER_SHORT (shortage 10,000 to 150,000 assigned to the day's largest cash order) | note 05 left cash out of the order table |
| `transfer not received` (exposure 799,000) | 1 (ORD-02400) | IN_TRANSIT: an undelivered COD order with a `pending` COD payment, no collection yet; not a transfer at all and not money owed | a false exposure of 799,000 on an order that is only waiting |
| sizing of `provider hold` | 15 | exposure 10,560,034 at projected contractual net, not 11,567,000 at customer payable (-1,006,966) | the case sizes holds at net (worked example SAMPLE-14) |
| `wrong order link` | 16 | ORDER_MAPPING_ERROR with exposure 7,419,000 (one payable per pair, provisional) instead of 0 | the two keys disagree about which delivered sale is unpaid (D10) |
| `fee above contract` and others | 15 each | same bucket and same exposure | none |

Everything else (COD, overdue payout, duplicate, cancel, false success, chargeback, partial, shipping, penalty, unmatched transfers, refunds, wrong link, in transit) matches order by order. The "known weaknesses" 1 to 7 listed in note 05 are all resolved here: holds sized at net (1), books split (2), penalties tested against delivery times (3, see D1), transfers matched by merchant, amount and date window (4, see D3), cash attributed to orders (5, see D4), mis-linked payments counted per pair (6), the one order outside the catalogue identified (7).

---

## C. The books

Source tables: `gl_journal.csv` (15,969 lines, 2,400 journals, one per order, all balanced), `ar_subledger.csv`. `[s02, C0]`: the AR subledger equals a recomputation from the journal on every column for every order, so AR can be used in place of the journal in rules. Journal lines post exactly 30 minutes after the order time on all 2,400 orders (no timing signal).

### C.1 The normal journal by channel family `[s02, C1]`

Rule of a clean journal, in order: `D131` invoice (seller basis + platform subsidy + customer shipping); `C3331` output VAT (company merchants only); `C511` revenue; for each deduction a pair `D expense / C131` ("Cấn trừ ..."): fee to `642`, commission `6422`, withholding `811`, merchant shipping `641`; then the receipt: `D112 / C131` ("Thu tiền") for bank money or `D111 / C131` for cash.

| family      | method     | orders | journal shape (3331C = output VAT line omitted for company merchants) |
|-------------|------------|--------|-----------------------------------------------------------------------|
| FOOD        | ESCROW     | 54     | 131D 511C 6422D 131C 811D 131C 641D 131C 112D 131C                    |
| FOOD        | ESCROW     | 48     | 131D 511C 6422D 131C 811D 131C 112D 131C                              |
| FOOD        | ESCROW     | 35     | 131D 511C 6422D 131C 112D 131C                                        |
| FOOD        | ESCROW     | 33     | 131D 511C 6422D 131C 641D 131C 112D 131C                              |
| MARKETPLACE | ESCROW     | 119    | 131D 511C 642D 131C 6422D 131C 112D 131C                              |
| MARKETPLACE | ESCROW     | 93     | 131D 511C 642D 131C 6422D 131C 641D 131C 112D 131C                    |
| MARKETPLACE | ESCROW     | 90     | 131D 511C 642D 131C 6422D 131C 811D 131C 112D 131C                    |
| MARKETPLACE | ESCROW     | 64     | 131D 511C 642D 131C 6422D 131C 811D 131C 641D 131C 112D 131C          |
| POS         | CARD       | 147    | 131D 511C 642D 131C 112D 131C                                         |
| POS         | CASH       | 198    | 131D 511C 111D 131C                                                   |
| POS         | EWALLET    | 217    | 131D 511C 642D 131C 112D 131C                                         |
| POS         | QR_GATEWAY | 78     | 131D 511C 642D 131C 112D 131C                                         |
| POS         | TRANSFER   | 75     | 131D 511C 112D 131C                                                   |
| POS         | VIETQR     | 186    | 131D 511C 112D 131C                                                   |
| WEB         | CARD       | 57     | 131D 511C 642D 131C 112D 131C                                         |
| WEB         | COD        | 108    | 131D 511C 642D 131C 112D 131C                                         |
| WEB         | EWALLET    | 82     | 131D 511C 642D 131C 112D 131C                                         |
| WEB         | QR_GATEWAY | 28     | 131D 511C 642D 131C 112D 131C                                         |
| WEB         | TRANSFER   | 36     | 131D 511C 112D 131C                                                   |
| WEB         | VIETQR     | 65     | 131D 511C 112D 131C                                                   |

(Shapes vary only by which deductions exist. The `D112 / C131` receipt is present on all 108 remitted COD orders and absent on the pending ones, although every journal carries a posting time exactly 30 minutes after the order, so posting times do not reflect when money arrived.)

By family: **POS and WEB electronic** `131D 511C [642D 131C] 112D 131C` (no `642` pair for VietQR and bank transfer, which cost nothing); **POS cash** `131D 511C 111D 131C`; **WEB COD** the electronic shape (fee = carrier fee), with the receipt present only after remittance; **marketplace** adds `6422`, often `811` (households) and `641` (merchant shipping), and carries the platform subsidy inside invoice AR and revenue; **food delivery** has no `642` pair (no separate payment fee).

### C.2 Each deviation against the settlement lines `[s02, C2]`

Books minus settlement lines, summed by primary bucket (orders with payout lines):

| bucket (orders with payout lines) | orders | fee booked - fee line | commission booked - line | withholding booked - line | bank(112) booked - payout net | invoice - (basis+subsidy+ship) | open AR | 3387   |
|-----------------------------------|--------|-----------------------|--------------------------|---------------------------|-------------------------------|--------------------------------|---------|--------|
| NONE                              | 1615   | 0                     | 0                        | 0                         | 0                             | 0                              | 0       | 0      |
| FEE_NOT_ACCRUED                   | 30     | -246209               | 0                        | 0                         | 0                             | 0                              | 246209  | 0      |
| FEE_OVERCHARGE                    | 15     | 0                     | 0                        | 0                         | 0                             | 0                              | 0       | 0      |
| STALE_FEE_SCHEDULE                | 15     | -55324                | 0                        | 0                         | 0                             | 0                              | 55324   | 0      |
| REFUND_NOT_SYNCED                 | 20     | 0                     | 0                        | 0                         | 18927000                      | 0                              | 0       | 0      |
| DUPLICATE_CAPTURE                 | 15     | -50872                | 0                        | 0                         | -9078128                      | 0                              | 0       | 0      |
| PARTIAL_PAYMENT                   | 18     | 0                     | 0                        | 0                         | 0                             | 0                              | 1894000 | 0      |
| PLATFORM_SUBSIDY_MISSING          | 18     | 0                     | 0                        | 0                         | 0                             | -635000                        | 0       | 635000 |
| COMMISSION_NOT_ACCRUED            | 25     | 0                     | -1676494                 | 0                         | 0                             | 0                              | 1676494 | 0      |
| SHIPPING_OMITTED                  | 15     | 0                     | 0                        | 0                         | 0                             | 0                              | 435000  | 0      |
| CHARGEBACK                        | 15     | 0                     | 0                        | 0                         | 0                             | 0                              | 0       | 0      |
| CANCEL_NOT_REFUNDED               | 15     | 0                     | 0                        | 0                         | 0                             | 0                              | 0       | 0      |
| ORDER_MAPPING_ERROR               | 8      | 0                     | 0                        | 0                         | -7385161                      | 0                              | 7385161 | 0      |
| WITHHOLDING_NOT_ACCRUED           | 15     | 0                     | 0                        | -189615                   | 0                             | 0                              | 189615  | 0      |
| PAYOUT_NETTING                    | 15     | 0                     | 0                        | 0                         | 0                             | 0                              | 425000  | 0      |

How each bookkeeping code appears:

| Code | In `gl_journal` | In `ar_subledger` | Versus the settlement line |
|---|---|---|---|
| FEE_NOT_ACCRUED | the `D642 / C131` pair is absent; the receipt (`D112`) equals the payout net | `fee_booked = 0`; `open_ar` = fee | payout `payment_fee` line equals the contract fee, nothing booked |
| STALE_FEE_SCHEDULE | `D642 / C131` present at the old MoMo rate (110 bps) | `fee_booked` below the line; `open_ar` = difference | payout fee at 150 bps; books at 110 bps |
| COMMISSION_NOT_ACCRUED | the `D6422 / C131` pair is absent | `commission_booked = 0`; `open_ar` = commission | payout `commission` line |
| WITHHOLDING_NOT_ACCRUED | the `D811 / C131` pair is absent | `withholding_booked = 0`; `open_ar` = withholding | payout `withholding` line (households only) |
| PLATFORM_SUBSIDY_MISSING | `D131` and `C511` omit the subsidy; the receipt `D112` is larger than the credited `C131`, so the difference goes to `C3387` ("Tiền về chưa ghi nhận đủ doanh thu") | `invoice_ar` = basis + shipping (no subsidy); `liability_3387` = subsidy; `open_ar = 0` | payout has a `platform_subsidy` line |

Money-side codes in the books `[s02, C6]`:

- **REFUND_NOT_SYNCED (20):** the journal is the original sale (revenue, VAT, fee, receipt); no later line was posted; `bank_booked` equals the original net on 20 of 20 while the refund left the bank in a later payout (7 to 19 days after the sale payout, median 12); open AR 0. The output VAT on the 20 refunded orders (1,101,444 booked on 3331, of which 10 orders carry an issued e-invoice) was never reversed; for the 15 cancelled orders the VAT never reversed is 588,760 (9 invoiced) `[s03, D9]`.
- **CHARGEBACK (15):** journal is the clean card journal; the debit (payable + 100,000) is nowhere in the books; `bank_booked` = original net (15 of 15); open AR 0.
- **FALSE_PAYMENT_SUCCESS (15):** the journal books `D112` for the full payable although the bank received nothing (15 of 15); open AR 0; the books are ahead of the bank by 6,442,000.
- **CASH_DRAWER_SHORT (15):** `D111` for the full payable; no entry for the shortage; open AR 0.
- **DUPLICATE_CAPTURE (15):** one receipt booked, the bank holds two (books behind the bank by 9,078,128); fee booked once.
- **CANCEL_NOT_REFUNDED (15):** receipt booked, no refund; the books agree with the bank, which is why the order looks clean.

### C.3 Account 3387 `[s02, C3]`

3387 has 18 journal lines, all credits, all on PLATFORM_SUBSIDY_MISSING orders (SHOPEE 5, TIKTOK 5, GRAB 6, SFOOD 2), memo "Tiền về chưa ghi nhận đủ doanh thu", total 635,000, each equal to both the payout `platform_subsidy` line and the order's `discount_platform_vnd`. The chart of accounts describes 3387 as "unearned revenue / unclassified excess money". By that description duplicate captures, cancellations and unmatched transfers would belong there, but **none of them uses 3387 in this ledger** (0 of 55). So: in these records, 3387 = money that arrived above the invoiced receivable because the platform subsidy was not invoiced. A rule keyed to "3387 non-zero" finds exactly the 18 subsidy cases and nothing else.

### C.4 Open receivables: legitimate or error `[s02, C4]`

451 orders carry a non-zero `open_ar_vnd`, 188,312,447 in total.

| bucket                  | orders with open AR | open AR VND | verdict                                                                                                                                |
|-------------------------|---------------------|-------------|----------------------------------------------------------------------------------------------------------------------------------------|
| IN_TRANSIT              | 220                 | 126,448,053 | legitimate: money owed, still inside its window (no action)                                                                            |
| FEE_NOT_ACCRUED         | 30                  | 246,209     | error: money received in full, fee never booked                                                                                        |
| STALE_FEE_SCHEDULE      | 15                  | 55,324      | error: fee booked at the old MoMo rate                                                                                                 |
| SETTLEMENT_LATE         | 25                  | 9,743,097   | legitimate receivable, exception on the money side (chase provider); books correct                                                     |
| COD_NOT_REMITTED        | 25                  | 19,657,460  | legitimate receivable, exception on the money side (chase carrier); books correct                                                      |
| TRANSFER_UNMATCHED      | 25                  | 9,597,000   | error of application: bank already holds the money; receivable should be cleared once matched                                          |
| PARTIAL_PAYMENT         | 18                  | 1,894,000   | legitimate receivable: customer debt (collect remainder)                                                                               |
| COMMISSION_NOT_ACCRUED  | 25                  | 1,676,494   | error: commission never booked                                                                                                         |
| PROVIDER_HOLD           | 15                  | 10,560,034  | legitimate receivable, exception on the money side (hold); books correct                                                               |
| SHIPPING_OMITTED        | 15                  | 435,000     | legitimate: provider owes the omitted shipping; books correct                                                                          |
| ORDER_MAPPING_ERROR     | 8                   | 7,385,161   | conflicting evidence: the open receivable sits on the gateway-named order; the OMS-linked order is booked as paid (needs human review) |
| WITHHOLDING_NOT_ACCRUED | 15                  | 189,615     | error: payout deduction never booked                                                                                                   |
| PAYOUT_NETTING          | 15                  | 425,000     | legitimate claim: penalty deducted although delivery was on time; books correct to claim                                               |

- **Legitimate (money truly owed, no book fix needed):** in-window 220 orders 126,448,053 (open AR equals contractual net on 219 of 219 captured), late/COD/hold 65 orders (open AR equals the contractual net on 50 of 50 and 15 of 15 holds), partial payments (customer debt), shipping omitted, penalties. Total 169,162,644.
- **Errors or unresolved (books to correct or review):** fee/commission/withholding not accrued, stale schedule, unmatched transfers (the bank already holds the money), and the 8 gateway-named mapping orders, whose open receivable sits on the order the OMS calls unpaid (conflicting evidence). Total 19,149,803.
- **Open AR is not a sound exception flag on its own:** 220 of 451 open receivables are in-window, and **136 of the 367 exception orders have no open receivable at all**:

| bucket                   | exception orders without open AR | kind                                                    |
|--------------------------|----------------------------------|---------------------------------------------------------|
| FEE_OVERCHARGE           | 15                               | money problem                                           |
| REFUND_NOT_SYNCED        | 20                               | accounting (books never reversed; money already left)   |
| DUPLICATE_CAPTURE        | 15                               | money problem                                           |
| PLATFORM_SUBSIDY_MISSING | 18                               | accounting (the excess is on 3387, not on a receivable) |
| CHARGEBACK               | 15                               | money problem                                           |
| CANCEL_NOT_REFUNDED      | 15                               | money problem                                           |
| ORDER_MAPPING_ERROR      | 8                                | allocation (the OMS-linked order is booked as paid)     |
| FALSE_PAYMENT_SUCCESS    | 15                               | money problem                                           |
| CASH_DRAWER_SHORT        | 15                               | money problem                                           |

  Of the 136, **90 are money problems** (15 duplicate captures, 15 cancellations, 15 chargebacks, 15 false successes, 15 fee overcharges, 15 cash shortages); the other 46 are 20 REFUND_NOT_SYNCED and 18 PLATFORM_SUBSIDY_MISSING (accounting-stage codes) and 8 OMS-linked mapping orders (allocation).
- Account 3387 is not an open receivable at all; it is a credit.

### C.5 Bridge from bank to books `[s02, C5]`

Settlement nets 1,158,760,039 = order-attributed lines 1,172,360,039 + 24 order-less adjustments (-13,600,000). Bank money linked to sales (payouts, unreferenced customer transfers 9,597,000, chargeback debits -4,715,000) is 1,163,642,039; the order books hold 1,188,650,911 in `112`. The difference, -25,008,872, is explained exactly: refunds not synced -18,927,000, transfers not booked +9,597,000, duplicates +9,078,128, chargebacks -4,715,000, false successes -6,442,000, adjustments -13,600,000 (mapping pairs net to zero). Cash drawers and `111` are outside this bridge.

---

## D. Specific patterns

### D1. Penalty lines `[s03, D1]`

| order     | channel | provider   | promise by       | delivered at     | minutes early | penalty VND | verdict |
|-----------|---------|------------|------------------|------------------|---------------|-------------|---------|
| ORD-00270 | SFOOD   | SHOPEEFOOD | 2026-09-11T11:03 | 2026-09-11T10:43 | 20            | 15,000      | on time |
| ORD-00271 | GRAB    | GRABFOOD   | 2026-09-11T11:05 | 2026-09-11T10:45 | 20            | 10,000      | on time |
| ORD-00418 | SHOPEE  | SHOPEE     | 2026-09-16T10:53 | 2026-09-16T10:33 | 20            | 40,000      | on time |
| ORD-00515 | SHOPEE  | SHOPEE     | 2026-09-19T11:22 | 2026-09-19T11:02 | 20            | 15,000      | on time |
| ORD-00565 | SHOPEE  | SHOPEE     | 2026-09-21T11:06 | 2026-09-21T10:46 | 20            | 25,000      | on time |
| ORD-00655 | SHOPEE  | SHOPEE     | 2026-09-25T10:51 | 2026-09-25T10:31 | 20            | 15,000      | on time |
| ORD-00715 | TIKTOK  | TIKTOK     | 2026-09-27T10:37 | 2026-09-27T10:17 | 20            | 40,000      | on time |
| ORD-00741 | TIKTOK  | TIKTOK     | 2026-09-28T11:02 | 2026-09-28T10:42 | 20            | 40,000      | on time |
| ORD-00821 | SHOPEE  | SHOPEE     | 2026-10-01T11:27 | 2026-10-01T11:07 | 20            | 25,000      | on time |
| ORD-00894 | GRAB    | GRABFOOD   | 2026-10-03T11:16 | 2026-10-03T10:56 | 20            | 15,000      | on time |
| ORD-01204 | SHOPEE  | SHOPEE     | 2026-10-14T13:56 | 2026-10-14T13:36 | 20            | 25,000      | on time |
| ORD-01218 | SHOPEE  | SHOPEE     | 2026-10-15T10:59 | 2026-10-15T10:39 | 20            | 60,000      | on time |
| ORD-01457 | GRAB    | GRABFOOD   | 2026-10-24T11:46 | 2026-10-24T11:26 | 20            | 25,000      | on time |
| ORD-01570 | SHOPEE  | SHOPEE     | 2026-10-28T12:25 | 2026-10-28T12:05 | 20            | 60,000      | on time |
| ORD-02098 | TIKTOK  | TIKTOK     | 2026-11-18T11:04 | 2026-11-18T10:44 | 20            | 15,000      | on time |

**All 15 penalties are disputable.** Each sits on an order delivered 20 minutes before `promise_deliver_by` (15 on time, 0 late); total 425,000. The evidence is the two timestamps and the line type. Context: 148 of 697 marketplace and food orders were delivered after the promise (SHOPEE 61, TIKTOK 45, LAZADA 41, SFOOD 1) and **none** carries a penalty, so in this data lateness never produces a penalty and every penalty is on an on-time order. The settlement line description says "late delivery" (free text); it is contradicted by the timestamps, which is the point of the case. Books: open AR equals the penalty on 15 of 15, i.e. the penalty was never booked either, so the claim to the marketplace is also the correct treatment of the open receivable. 13 penalties are at company merchants and 2 at households.

### D2. Chargebacks `[s03, D2]`

| order     | merchant | method/provider | rail | payable | fee charged | bank debit | debit - payable | payout days after sale | debit days after payout | debit days after sale | counterparty |
|-----------|----------|-----------------|------|---------|-------------|------------|-----------------|------------------------|-------------------------|-----------------------|--------------|
| ORD-00020 | MCH-019  | CARD/ONEPAY     | DOM  | 181000  | 3186        | 281,000    | 100000          | 3                      | 28                      | 31                    | ONEPAY       |
| ORD-00065 | MCH-015  | CARD/ONEPAY     | DOM  | 204000  | 3590        | 304,000    | 100000          | 4                      | 25                      | 29                    | ONEPAY       |
| ORD-00146 | MCH-015  | CARD/ONEPAY     | DOM  | 105000  | 1848        | 205,000    | 100000          | 3                      | 27                      | 30                    | ONEPAY       |
| ORD-00185 | MCH-039  | CARD/ONEPAY     | INT  | 243000  | 6683        | 343,000    | 100000          | 2                      | 26                      | 28                    | ONEPAY       |
| ORD-00291 | MCH-039  | CARD/ONEPAY     | INT  | 161000  | 4428        | 261,000    | 100000          | 4                      | 35                      | 39                    | ONEPAY       |
| ORD-00360 | MCH-007  | CARD/ONEPAY     | DOM  | 230000  | 4048        | 330,000    | 100000          | 2                      | 21                      | 23                    | ONEPAY       |
| ORD-00436 | MCH-028  | CARD/ONEPAY     | INT  | 388000  | 10670       | 488,000    | 100000          | 2                      | 28                      | 30                    | ONEPAY       |
| ORD-00483 | MCH-038  | CARD/ONEPAY     | INT  | 39000   | 1073        | 139,000    | 100000          | 4                      | 17                      | 21                    | ONEPAY       |
| ORD-00501 | MCH-040  | CARD/ONEPAY     | DOM  | 142000  | 2499        | 242,000    | 100000          | 4                      | 29                      | 33                    | ONEPAY       |
| ORD-00750 | MCH-037  | CARD/ONEPAY     | DOM  | 97000   | 1707        | 197,000    | 100000          | 2                      | 29                      | 31                    | ONEPAY       |
| ORD-01116 | MCH-026  | CARD/ONEPAY     | DOM  | 224000  | 3942        | 324,000    | 100000          | 4                      | 27                      | 31                    | ONEPAY       |
| ORD-01192 | MCH-036  | CARD/ONEPAY     | DOM  | 690000  | 12144       | 790,000    | 100000          | 2                      | 28                      | 30                    | ONEPAY       |
| ORD-01219 | MCH-001  | CARD/ONEPAY     | DOM  | 239000  | 4206        | 339,000    | 100000          | 4                      | 25                      | 29                    | ONEPAY       |
| ORD-01334 | MCH-028  | CARD/ONEPAY     | DOM  | 162000  | 2851        | 262,000    | 100000          | 2                      | 30                      | 32                    | ONEPAY       |
| ORD-01342 | MCH-038  | CARD/ONEPAY     | DOM  | 110000  | 1936        | 210,000    | 100000          | 2                      | 34                      | 36                    | ONEPAY       |

- **Composition:** every debit equals the customer-paid amount plus a flat 100,000 (15 of 15). The merchant had received payable minus fee at the payout, then lost payable + 100,000: realised loss = original fee + 100,000. The package's sizing (SAMPLE-16) records exposure as the debit (150,000 on a 50,000 sale), which we follow.
- **Timing:** payout 2 to 4 days after the sale; the debit 17 to 35 days after the payout (21 to 39 days after the sale).
- **Methods:** all 15 are ONEPAY card payments on POS (4 on the international rail, 11 domestic); 15 of 245 settled card orders (6.1%). OMS still says paid/settled, no refund row exists, the journal is unchanged.
- **Tying a debit to an order (structure first):** a debit is a card-dispute candidate when it has no payout link and its counterparty is a payment provider (15 lines). Its sale is among the merchant's captured payments of that provider whose payout is dated before the debit and whose payable is below the debit: 3 to 11 candidate orders per debit (median 5). The gap between debit and payable that recurs across debits (100,000, on all 15) then leaves exactly one candidate per debit (15 of 15). **TEXT (corroboration only):** the bank description also carries the order reference; it names the same order on 15 of 15 and is not used to classify. **Fragility:** the structural tie depends on a flat dispute charge learned from this data, which a real card scheme would not keep constant; the text tie is exact here but fails silently if the description format changes. A production rule should use the structural candidates as the shortlist and the text only as confirmation.

### D3. Bank credits that look like customer transfers `[s03, D3]`

Unlinked bank lines are first classified by structure `[s03, D3]`: 120 account fees and 160 interest credits (counterparty equal to the merchant's own bank), 4 owner top-ups (credit whose counterparty equals the merchant's own account name), 15 card-dispute debits (D2), and **25 customer-transfer candidates**, which are matched against the 25 `pending` TRANSFER payments (empty transaction id, OMS `pending_transfer`).

Matching is one credit to one order: merchant, amount, and a credit date 0 to 3 days after the payment's initiation. Result: every order has exactly one candidate credit and every credit exactly one candidate order (25 of 25 each way; 0 credits matched to two orders, 0 orders to two credits): **25 unique, 0 ambiguous, 0 unmatched**.

| credit     | merchant | date       | amount  | candidate orders | order     | days after initiation | payer string                                                  |
|------------|----------|------------|---------|------------------|-----------|-----------------------|---------------------------------------------------------------|
| BNK-000021 | MCH-001  | 2026-10-02 | 184000  | 1                | ORD-00860 | 0                     | not confirmable (counterparty string is not the payer's name) |
| BNK-000079 | MCH-002  | 2026-10-26 | 125000  | 1                | ORD-01478 | 1                     | confirms                                                      |
| BNK-000212 | MCH-005  | 2026-09-10 | 320000  | 1                | ORD-00242 | 0                     | confirms                                                      |
| BNK-000234 | MCH-005  | 2026-10-19 | 178000  | 1                | ORD-01319 | 0                     | not confirmable (counterparty string is not the payer's name) |
| BNK-000307 | MCH-007  | 2026-09-08 | 343000  | 1                | ORD-00197 | 0                     | confirms                                                      |
| BNK-000311 | MCH-007  | 2026-09-14 | 150000  | 1                | ORD-00367 | 0                     | confirms                                                      |
| BNK-000392 | MCH-008  | 2026-11-04 | 169000  | 1                | ORD-01736 | 0                     | not confirmable (counterparty string is not the payer's name) |
| BNK-000477 | MCH-010  | 2026-10-12 | 875000  | 1                | ORD-01133 | 1                     | confirms                                                      |
| BNK-000592 | MCH-012  | 2026-10-23 | 491000  | 1                | ORD-01433 | 0                     | confirms                                                      |
| BNK-000600 | MCH-012  | 2026-11-05 | 773000  | 1                | ORD-01781 | 0                     | confirms                                                      |
| BNK-000717 | MCH-015  | 2026-09-14 | 191000  | 1                | ORD-00365 | 0                     | not confirmable (counterparty string is not the payer's name) |
| BNK-000779 | MCH-016  | 2026-10-05 | 123000  | 1                | ORD-00962 | 0                     | confirms                                                      |
| BNK-000822 | MCH-017  | 2026-10-12 | 257000  | 1                | ORD-01148 | 1                     | not confirmable (counterparty string is not the payer's name) |
| BNK-000936 | MCH-019  | 2026-11-02 | 193000  | 1                | ORD-01648 | 2                     | not confirmable (counterparty string is not the payer's name) |
| BNK-001066 | MCH-022  | 2026-09-10 | 1739000 | 1                | ORD-00254 | 0                     | confirms                                                      |
| BNK-001302 | MCH-026  | 2026-11-02 | 456000  | 1                | ORD-01662 | 1                     | confirms                                                      |
| BNK-001383 | MCH-028  | 2026-10-09 | 211000  | 1                | ORD-01087 | 0                     | confirms                                                      |
| BNK-001428 | MCH-029  | 2026-09-25 | 1432000 | 1                | ORD-00657 | 0                     | confirms                                                      |
| BNK-001779 | MCH-036  | 2026-09-08 | 734000  | 1                | ORD-00186 | 0                     | confirms                                                      |
| BNK-001855 | MCH-037  | 2026-10-07 | 173000  | 1                | ORD-01019 | 0                     | confirms                                                      |
| BNK-001884 | MCH-038  | 2026-09-14 | 79000   | 1                | ORD-00300 | 2                     | confirms                                                      |
| BNK-001915 | MCH-038  | 2026-11-13 | 199000  | 1                | ORD-01985 | 0                     | not confirmable (counterparty string is not the payer's name) |
| BNK-001957 | MCH-039  | 2026-10-30 | 103000  | 1                | ORD-01612 | 0                     | confirms                                                      |
| BNK-002004 | MCH-040  | 2026-10-21 | 36000   | 1                | ORD-01392 | 0                     | confirms                                                      |
| BNK-002014 | MCH-040  | 2026-11-10 | 63000   | 1                | ORD-01914 | 0                     | confirms                                                      |

**Why the structural classification matters:** if every unlinked positive credit is admitted (interest and top-ups included), ORD-00367 (MCH-007, 150,000) has two candidate credits by amount, a customer transfer and an interest credit of the same amount (the date window would also separate them here, but amount-and-merchant alone would not); with the structure it has one. ORD-00367 is the only such order `[s03, D3]`.

Credit date minus initiation date: 0 days on 19, 1 day on 4, 2 days on 2. No pending transfer is left without a credit, so in this data there is no "customer has not paid" transfer: every pending transfer has been paid and only the application to the order is missing, which is exactly TRANSFER_UNMATCHED ("not applied, not unpaid"). The payer comparison (statement counterparty against `payments.payer_name`, names compared only inside the script) is optional corroboration: it confirms 18 credits and cannot confirm the other 7, whose counterparty is a generic string; it is not used for matching. For contrast, 123 successful transfers reach the bank through a BANK_TRANSFER payout batch with a payout link, which is why they never appear unreferenced.

### D4. Cash `[s03, D4]`

| merchant | day        | expected | counted | variance | cash orders that day | assigned order | its payable | shortage / its payable | tie on payable |
|----------|------------|----------|---------|----------|----------------------|----------------|-------------|------------------------|----------------|
| MCH-001  | 2026-10-19 | 52000    | 42000   | -10000   | 1                    | ORD-01335      | 52000       | 19.2%                  |                |
| MCH-006  | 2026-11-04 | 210000   | 110000  | -100000  | 1                    | ORD-01752      | 210000      | 47.6%                  |                |
| MCH-010  | 2026-09-13 | 748000   | 598000  | -150000  | 1                    | ORD-00342      | 748000      | 20.1%                  |                |
| MCH-012  | 2026-10-20 | 1340000  | 1310000 | -30000   | 1                    | ORD-01371      | 1340000     | 2.2%                   |                |
| MCH-015  | 2026-09-27 | 293000   | 263000  | -30000   | 1                    | ORD-00736      | 293000      | 10.2%                  |                |
| MCH-016  | 2026-10-03 | 415000   | 335000  | -80000   | 2                    | ORD-00922      | 310000      | 25.8%                  |                |
| MCH-021  | 2026-09-12 | 323000   | 293000  | -30000   | 1                    | ORD-00322      | 323000      | 9.3%                   |                |
| MCH-029  | 2026-10-31 | 524000   | 374000  | -150000  | 1                    | ORD-01652      | 524000      | 28.6%                  |                |
| MCH-032  | 2026-09-01 | 891000   | 741000  | -150000  | 1                    | ORD-00026      | 891000      | 16.8%                  |                |
| MCH-035  | 2026-09-09 | 217000   | 137000  | -80000   | 1                    | ORD-00229      | 217000      | 36.9%                  |                |
| MCH-036  | 2026-09-09 | 354000   | 274000  | -80000   | 1                    | ORD-00225      | 354000      | 22.6%                  |                |
| MCH-037  | 2026-10-16 | 64000    | 52000   | -12000   | 1                    | ORD-01257      | 64000       | 18.8%                  |                |
| MCH-038  | 2026-09-11 | 111000   | 61000   | -50000   | 1                    | ORD-00298      | 111000      | 45.0%                  |                |
| MCH-039  | 2026-10-19 | 74000    | 54000   | -20000   | 1                    | ORD-01338      | 74000       | 27.0%                  |                |
| MCH-040  | 2026-09-04 | 354000   | 304000  | -50000   | 2                    | ORD-00104      | 244000      | 20.5%                  |                |

15 short days at 15 merchants (8 household), total 1,022,000 (10,000 to 150,000; 3 days at 30,000, 3 at 80,000, 3 at 150,000). `expected_cash_vnd` equals the sum of the merchant-day's CASH payments on 202 of 202 days, so the drawer rows are fully consistent with the payment log. The package convention (whole shortage on the day's largest cash order, ties to the highest order id) produces one order per short day: 13 days have a single cash order (no ambiguity), 2 days have two (MCH-016 on 3 Oct, MCH-040 on 4 Sep) where the shortage may not belong to the assigned order. No tie occurs and the shortage never exceeds the assigned order's amount. The shortage is 2.2% to 47.6% of that order. It is a store-and-day fact; the order-level assignment is a reporting convention only.

### D5. Refunds `[s03, D5]`

| refund     | order     | channel | method  | refunded | payable | payout refund line | refund done | refund line settled | days later | lines in that batch | fee kept | commission kept | total deductions not returned | e-invoice    |
|------------|-----------|---------|---------|----------|---------|--------------------|-------------|---------------------|------------|---------------------|----------|-----------------|-------------------------------|--------------|
| RFD-000003 | ORD-00018 | POS     | VIETQR  | 236000   | 236000  | -236000            | 2026-09-10  | 2026-09-11          | 1          | 1                   | 0        | 0               | 0                             | not_required |
| RFD-000015 | ORD-00031 | POS     | EWALLET | 333000   | 333000  | -333000            | 2026-09-11  | 2026-09-14          | 3          | 1                   | 3,663    | 0               | 3,663                         | issued       |
| RFD-000016 | ORD-00055 | POS     | CARD    | 407000   | 407000  | -407000            | 2026-09-18  | 2026-09-21          | 3          | 1                   | 7,163    | 0               | 7,163                         | not_required |
| RFD-000010 | ORD-00268 | SHOPEE  | ESCROW  | 598000   | 598000  | -598000            | 2026-10-01  | 2026-10-02          | 1          | 1                   | 8,970    | 29,900          | 58,870                        | issued       |
| RFD-000002 | ORD-00528 | WEB     | CARD    | 2475000  | 2475000 | -2475000           | 2026-10-04  | 2026-10-06          | 2          | 1                   | 43,560   | 0               | 43,560                        | issued       |
| RFD-000017 | ORD-00534 | POS     | VIETQR  | 97000    | 97000   | -97000             | 2026-10-05  | 2026-10-06          | 1          | 2                   | 0        | 0               | 0                             | issued       |
| RFD-000004 | ORD-00706 | TIKTOK  | ESCROW  | 241000   | 241000  | -241000            | 2026-10-08  | 2026-10-09          | 1          | 1                   | 4,820    | 22,895          | 42,715                        | issued       |
| RFD-000012 | ORD-00800 | SFOOD   | ESCROW  | 147000   | 147000  | -147000            | 2026-10-10  | 2026-10-13          | 3          | 8                   | 0        | 30,135          | 52,340                        | not_required |
| RFD-000009 | ORD-00960 | POS     | VIETQR  | 81000    | 81000   | -81000             | 2026-10-14  | 2026-10-15          | 1          | 2                   | 0        | 0               | 0                             | issued       |
| RFD-000019 | ORD-01090 | LAZADA  | ESCROW  | 332000   | 232000  | -332000            | 2026-10-19  | 2026-10-20          | 1          | 1                   | 3,480    | 23,970          | 27,450                        | issued       |
| RFD-000018 | ORD-01097 | POS     | CARD    | 69000    | 69000   | -69000             | 2026-10-28  | 2026-10-29          | 1          | 1                   | 1,214    | 0               | 1,214                         | not_required |
| RFD-000005 | ORD-01177 | POS     | VIETQR  | 461000   | 461000  | -461000            | 2026-10-26  | 2026-10-27          | 1          | 1                   | 0        | 0               | 0                             | issued       |
| RFD-000020 | ORD-01202 | SHOPEE  | ESCROW  | 247000   | 247000  | -247000            | 2026-10-24  | 2026-10-27          | 3          | 6                   | 3,705    | 16,796          | 39,206                        | not_required |
| RFD-000008 | ORD-01490 | WEB     | CARD    | 3156000  | 3156000 | -3156000           | 2026-11-03  | 2026-11-04          | 1          | 1                   | 55,546   | 0               | 55,546                        | not_required |
| RFD-000007 | ORD-01540 | POS     | VIETQR  | 42000    | 42000   | -42000             | 2026-11-05  | 2026-11-06          | 1          | 1                   | 0        | 0               | 0                             | not_required |
| RFD-000011 | ORD-01701 | TIKTOK  | ESCROW  | 438000   | 438000  | -438000            | 2026-11-21  | 2026-11-24          | 3          | 1                   | 8,760    | 37,230          | 67,560                        | not_required |
| RFD-000001 | ORD-01735 | POS     | EWALLET | 212000   | 212000  | -212000            | 2026-11-12  | 2026-11-13          | 1          | 1                   | 3,180    | 0               | 3,180                         | not_required |
| RFD-000014 | ORD-01827 | TIKTOK  | ESCROW  | 1535000  | 1535000 | -1535000           | 2026-11-25  | 2026-11-26          | 1          | 1                   | 30,700   | 145,825         | 199,550                       | not_required |
| RFD-000013 | ORD-02009 | WEB     | EWALLET | 7749000  | 7749000 | -7749000           | 2026-11-25  | 2026-11-26          | 1          | 1                   | 92,988   | 0               | 92,988                        | issued       |
| RFD-000006 | ORD-02094 | POS     | VIETQR  | 71000    | 71000   | -71000             | 2026-11-27  | 2026-11-30          | 3          | 1                   | 0        | 0               | 0                             | issued       |

20 refunds, all `completed`, reason `CUSTOMER_RETURN`, requested and completed 2 hours apart; each matches exactly one negative `refund` line in a later payout (refund line = -refund amount on 20 of 20), dated 1 to 3 days after the refund completed (16 refunds sit in a payout batch of their own, the 16 negative-net batches). Refund amount equals the customer payable on 19 of 20 (the exception is ORD-01090, see H). **The fee was not returned on any of the 20**: the original `payment_fee` stays, and for marketplace/food orders commission, withholding and merchant shipping are also kept: 695,005 in total that the merchant bears. The books show none of the refund (C.2). 10 of the 20 refunded orders are at company merchants, so the e-invoices issued on them also stand (D9).

### D6. Held payments `[s03, D6]`

| order     | merchant | provider | method     | hold reason | held since | projected payout | days past projected | days since payment | net at stake | OMS            | open AR |
|-----------|----------|----------|------------|-------------|------------|------------------|---------------------|--------------------|--------------|----------------|---------|
| ORD-00014 | MCH-040  | ZALOPAY  | EWALLET    | RISK_REVIEW | 2026-09-01 | 2026-09-03       | 90                  | 92                 | 29,640       | paid/unsettled | 29640   |
| ORD-00027 | MCH-020  | SHOPEE   | ESCROW     | RISK_REVIEW | 2026-09-01 | 2026-09-07       | 86                  | 92                 | 1,215,415    | paid/unsettled | 1215415 |
| ORD-00056 | MCH-023  | TIKTOK   | ESCROW     | RISK_REVIEW | 2026-09-02 | 2026-09-08       | 85                  | 91                 | 312,760      | paid/unsettled | 312760  |
| ORD-00380 | MCH-007  | MOMO     | EWALLET    | RISK_REVIEW | 2026-09-14 | 2026-09-15       | 78                  | 79                 | 60,329       | paid/unsettled | 60329   |
| ORD-00654 | MCH-039  | MOMO     | EWALLET    | RISK_REVIEW | 2026-09-25 | 2026-09-28       | 65                  | 68                 | 193,844      | paid/unsettled | 193844  |
| ORD-00711 | MCH-019  | ONEPAY   | CARD       | RISK_REVIEW | 2026-09-26 | 2026-09-30       | 63                  | 67                 | 273,272      | paid/unsettled | 273272  |
| ORD-00949 | MCH-029  | SHOPEE   | ESCROW     | RISK_REVIEW | 2026-10-04 | 2026-10-07       | 56                  | 59                 | 351,540      | paid/unsettled | 351540  |
| ORD-00972 | MCH-033  | TIKTOK   | ESCROW     | RISK_REVIEW | 2026-10-05 | 2026-10-08       | 55                  | 58                 | 384,165      | paid/unsettled | 384165  |
| ORD-01063 | MCH-025  | MOMO     | EWALLET    | RISK_REVIEW | 2026-10-08 | 2026-10-12       | 51                  | 55                 | 378,787      | paid/unsettled | 378787  |
| ORD-01187 | MCH-030  | SHOPEE   | ESCROW     | RISK_REVIEW | 2026-10-13 | 2026-10-15       | 48                  | 50                 | 4,167,850    | paid/unsettled | 4167850 |
| ORD-01231 | MCH-024  | VNPAY    | QR_GATEWAY | RISK_REVIEW | 2026-10-15 | 2026-10-16       | 47                  | 48                 | 175,442      | paid/unsettled | 175442  |
| ORD-01249 | MCH-016  | ONEPAY   | CARD       | RISK_REVIEW | 2026-10-16 | 2026-10-20       | 43                  | 47                 | 208,115      | paid/unsettled | 208115  |
| ORD-01331 | MCH-012  | SHOPEE   | ESCROW     | RISK_REVIEW | 2026-10-19 | 2026-10-21       | 42                  | 44                 | 716,585      | paid/unsettled | 716585  |
| ORD-01514 | MCH-013  | SHOPEE   | ESCROW     | RISK_REVIEW | 2026-10-26 | 2026-10-28       | 35                  | 37                 | 1,261,570    | paid/unsettled | 1261570 |
| ORD-01580 | MCH-021  | TIKTOK   | ESCROW     | RISK_REVIEW | 2026-10-28 | 2026-11-03       | 29                  | 35                 | 830,720      | paid/unsettled | 830720  |

All 15 holds carry the same reason `RISK_REVIEW`. Held payments were made between 1 Sep and 28 Oct; the projected payout date (our schedule, below) is 29 to 90 days before the cut-off (median 55). OMS says `paid/unsettled`; books carry an open receivable equal to the projected contractual net (15 of 15). Net at stake 10,560,034 (largest ORD-01187 4,167,850).

**Rule used (our own, labelled as such and kept apart from contractual figures):**

1. Compute a **projected payout date** for a held payment with the same function as a captured payment: start at the payment's `completed_at` (fallback `initiated_at`), the contract row in force, cut-off hour and SLA. Label it "projection".
2. A hold is **IN_TRANSIT** (no exception, exposure 0) while the cut-off is not later than projected date + 1 business day, exactly as for captures. Reason: a hold is the provider's act; the case grants no SLA extension for it, and one clock for all money is explainable.
3. After that it is **PROVIDER_HOLD** with exposure = projected contractual net (hold sized at net per SAMPLE-14).
4. **Do not use a longer fixed threshold as the exception test**, but use age for priority: days past the projected date in tiers 0 to 30, 31 to 60, 61 and more, and raise priority for large amounts or holds whose reason is unknown. Under rules that add 0, 5, 10 or 15 extra days all 15 holds are exceptions; adding 30 days leaves 14, 45 days 11, 60 days 6. The data cannot choose between them because the youngest hold is already 29 days past its projected date; the choice rests on reasoning, not on this data.
5. The reason field should select the action (supply documents for a risk review), not the threshold; keep the threshold a parameter per reason with default 0.

### D7. Partial and failed payments: OMS versus gateway `[s03, D7]`

| gateway status | method     | OMS pay          | OMS settle | fulfilment | OMS paid amount          | gateway amount          | payout         | books          | orders |
|----------------|------------|------------------|------------|------------|--------------------------|-------------------------|----------------|----------------|--------|
| failed         | QR_GATEWAY | paid             | settled    | delivered  | paid==payable            | gateway amount==payable | no payout line | booked cash    | 1      |
| failed         | VIETQR     | paid             | settled    | delivered  | paid==payable            | gateway amount==payable | no payout line | booked cash    | 4      |
| partial        | TRANSFER   | partial          | partial    | delivered  | oms_paid==gateway amount | gateway amount<payable  | payout line    | booked cash    | 6      |
| partial        | VIETQR     | partial          | partial    | delivered  | oms_paid==gateway amount | gateway amount<payable  | payout line    | booked cash    | 12     |
| pending        | COD        | unpaid           | unsettled  | in_transit | paid==payable            | gateway amount==payable | no payout line | no cash booked | 1      |
| pending        | TRANSFER   | pending_transfer | unsettled  | delivered  | oms_paid other           | gateway amount==payable | no payout line | no cash booked | 25     |

- **Partial (18):** gateway says `partial` with 60% to 80% of the payable (4,890,000 of 6,784,000; unpaid 1,894,000); OMS says `partial/partial` with paid amount equal to the gateway amount, so here the OMS and the gateway agree; the order was delivered; the part reached the bank in a payout `sale` line (18 of 18); fee 0 on all (VietQR/transfer); open AR equals the remainder. The unpaid part is customer debt, not a provider claim.
- **Failed (5):** the gateway says `failed` (`TIMEOUT_AT_TERMINAL`), fee 0, net 0; OMS says `paid/settled` with the full amount; books booked `112`; no payout, no credit. Together with 10 orders that have no payment row at all, these are the 15 FALSE_PAYMENT_SUCCESS orders (10 POS, 5 WEB): the OMS and books believe money arrived that the gateway never captured.
- **Pending (26):** 25 transfers (D3) and 1 COD on an undelivered order (OMS `unpaid/unsettled`, `in_transit`).

### D8. Non-sales bank lines and adjustments `[s03, D8]`

| kind                       | lines | merchants | min        | max        | total       | days of month            | counterparty                    |
|----------------------------|-------|-----------|------------|------------|-------------|--------------------------|---------------------------------|
| interest                   | 160   | 40        | 30,000     | 150,000    | 12,750,000  | ['01', '02']             | the merchant's own bank         |
| account fee                | 120   | 40        | -33,000    | -11,000    | -2,673,000  | ['05', '07']             | the merchant's own bank         |
| customer transfer          | 25    | 20        | 36,000     | 1,739,000  | 9,597,000   | ['02', '04', '05', '07'] | a third party                   |
| card-dispute debit         | 15    | 11        | -790,000   | -139,000   | -4,715,000  | ['02', '06', '07', '09'] | a payment provider              |
| owner top-up (own capital) | 4     | 4         | 80,000,000 | 80,000,000 | 320,000,000 | ['15']                   | the merchant's own account name |

Interest: 160 credits, 4 per merchant, booked on the first business day of each month (1 Sep, 1 Oct, 2 Nov, 1 Dec); amounts 30,000 to 150,000, varying by month for all 40 merchants. Account fees: 120 debits, 3 per merchant, on the 5th or the next business day (7 Sep, 5 Oct, 5 Nov), 11,000, 22,000 or 33,000. **Owner top-ups:** 4 credits of 80,000,000, all on 15 Sep, from a counterparty equal to the merchant's own account name, so they are the owner's own capital (2x to 7x the merchant's total sales in the file; three companies and one household) and match no open receivable. **Classification from structured fields only** (no description text): counterparty equal to the merchant's own bank = interest (credit) or account fee (debit); counterparty equal to the merchant's own account name = owner top-up (record as owner capital, not sales); a debit from a payment provider = card-dispute debit; any other credit = customer-transfer candidate, accepted only if it matches one pending order by merchant, amount and date window (25 of 25; D3). A credit that matches neither the bank, the owner nor an order would be of unclear origin and should be recorded and flagged as an anti-money-laundering signal; there is none in this data. Why this matters for Analyze: MCH-018's 80,000,000 top-up makes non-sales 89.9% of its bank credits (2.55% without it) `[s05, F1]`.

**Adjustment lines:** 24, all negative (-200,000 to -1,000,000, total -13,600,000), on SHOPEE 12, LAZADA 6, TIKTOK 6; no order reference and no transaction id on 24 of 24; exactly one per batch, the 24 batches also carrying 149 order lines. The description is free text ("advertising deduction under an ad contract, not tied to an order"); structured signals are `line_type = adjustment`, empty order reference and transaction id, negative sign, marketplace provider. They must not be spread over the batch: 34 orders in those batches already equal their contractual net and would be wrongly shown short. Classify as a period cost (marketplace advertising), report separately; the journal holds no entry for them (the journal is order-level only), so they are an accounting task outside the 22 codes.

### D9. E-invoice signals `[s03, D9]`

| business type | e-invoice    | fulfilment | orders |
|---------------|--------------|------------|--------|
| company       | issued       | cancelled  | 9      |
| company       | issued       | delivered  | 1329   |
| company       | issued       | in_transit | 17     |
| company       | issued       | returned   | 10     |
| company       | pending      | delivered  | 70     |
| household     | not_required | cancelled  | 6      |
| household     | not_required | delivered  | 939    |
| household     | not_required | in_transit | 10     |
| household     | not_required | returned   | 10     |

- **Issued on cancelled or returned orders:** 19 (9 cancelled, 10 returned), all company orders; they are exactly the CANCEL_NOT_REFUNDED (9 of 15) and REFUND_NOT_SYNCED (10 of 20) orders of companies. The VAT booked and never reversed is **1,101,444 on the 20 refunded orders (10 with an issued invoice) and 588,760 on the 15 cancelled orders (9 with an issued invoice)**; the two together are 1,690,204 `[s03, D9]`. Households need no invoice (`not_required`), so 6 cancelled and 10 returned household orders have none.
- **Issued before delivery:** 17 company orders still `in_transit` already have an issued invoice. Every issued invoice was issued exactly 20 minutes after the order, regardless of fulfilment.
- **Pending:** 70 company orders, all delivered with successful payments and no other exception (primary bucket NONE), ages at the cut-off 8 to 30 days: 20; 31 to 60: 28; 61 and more: 22 (22 from September, 27 October, 21 November). The package gives no issue deadline. By the data's own norm (20 minutes) every pending invoice is late; a practical rule needs an external source for a deadline (a question below). Invoice numbers per merchant are consecutive, so there are no number gaps to detect.

### D10. Whitespace in references and wrong-order links `[s03, D10]`

| order     | merchant | channel | type      | whitespace       | payout lines joined raw/trimmed | payments joined raw/trimmed | bucket |
|-----------|----------|---------|-----------|------------------|---------------------------------|-----------------------------|--------|
| ORD-00072 | MCH-023  | TIKTOK  | company   | 2 stray space(s) | 0/3                             | 0/1                         | NONE   |
| ORD-00098 | MCH-005  | SFOOD   | household | 2 stray space(s) | 0/4                             | 0/1                         | NONE   |
| ORD-00532 | MCH-002  | POS     | household | 2 stray space(s) | 0/2                             | 0/1                         | NONE   |
| ORD-00637 | MCH-021  | WEB     | household | 2 stray space(s) | 0/2                             | 0/1                         | NONE   |
| ORD-00667 | MCH-028  | POS     | company   | 2 stray space(s) | 0/2                             | 0/1                         | NONE   |
| ORD-00845 | MCH-034  | TIKTOK  | household | 2 stray space(s) | 0/5                             | 0/1                         | NONE   |
| ORD-00959 | MCH-012  | POS     | household | 2 stray space(s) | 0/2                             | 0/1                         | NONE   |
| ORD-00963 | MCH-018  | WEB     | company   | 2 stray space(s) | 0/2                             | 0/1                         | NONE   |
| ORD-01581 | MCH-026  | POS     | household | 2 stray space(s) | 0/1                             | 0/1                         | NONE   |
| ORD-01613 | MCH-012  | SHOPEE  | household | 2 stray space(s) | 0/5                             | 0/1                         | NONE   |
| ORD-02117 | MCH-035  | WEB     | company   | 2 stray space(s) | 0/2                             | 0/1                         | NONE   |
| ORD-02173 | MCH-027  | WEB     | company   | 2 stray space(s) | 0/2                             | 0/1                         | NONE   |

12 orders have two stray spaces (all primary bucket NONE). `payments.provider_order_ref` and `settlement_lines.channel_order_ref` are stored trimmed; `sales_orders.channel_order_ref` is the untrimmed value, so a raw equality join finds **no** payment (12 of 12 miss) and **no** payout line for them (0 joined raw, 1 to 5 joined after trimming); the order would look unpaid and unsettled and be reported as a late payout. Joining payout lines by transaction id rescues the lines but not the order link.

| payment    | merchant | OMS order (target) | target OMS   | gateway order (owner) | owner OMS        | amount  | same payable | payout lines | settlement | target 112 booked | owner open AR | same order time |
|------------|----------|--------------------|--------------|-----------------------|------------------|---------|--------------|--------------|------------|-------------------|---------------|-----------------|
| PAY-000216 | MCH-015  | ORD-00219          | paid/settled | ORD-00220             | unpaid/unsettled | 178000  | True         | 1            | STL-00133  | 178000            | 178000        | True            |
| PAY-000404 | MCH-007  | ORD-00408          | paid/settled | ORD-00409             | unpaid/unsettled | 125000  | True         | 2            | STL-00249  | 123900            | 123900        | True            |
| PAY-000977 | MCH-037  | ORD-00976          | paid/settled | ORD-00977             | unpaid/unsettled | 66000   | True         | 2            | STL-00704  | 65274             | 65274         | True            |
| PAY-001236 | MCH-029  | ORD-01236          | paid/settled | ORD-01237             | unpaid/unsettled | 4884000 | True         | 1            | STL-00943  | 4884000           | 4884000       | True            |
| PAY-001484 | MCH-031  | ORD-01482          | paid/settled | ORD-01483             | unpaid/unsettled | 1918000 | True         | 2            | STL-01122  | 1889230           | 1889230       | True            |
| PAY-001501 | MCH-038  | ORD-01499          | paid/settled | ORD-01500             | unpaid/unsettled | 77000   | True         | 2            | STL-01132  | 76322             | 76322         | True            |
| PAY-001943 | MCH-040  | ORD-01945          | paid/settled | ORD-01946             | unpaid/unsettled | 107000  | True         | 2            | STL-01480  | 105395            | 105395        | True            |
| PAY-002053 | MCH-025  | ORD-02056          | paid/settled | ORD-02057             | unpaid/unsettled | 64000   | True         | 2            | STL-01545  | 63040             | 63040         | True            |

**Payments linked to the wrong order: 8 payments, 8 pairs, 16 orders.** Each payment's `order_id` (OMS) and `provider_order_ref` (gateway) name two different orders of the same merchant, with the same payable and the same order timestamp, both delivered, and there is one payment for the pair. Who paid? The booleans below compare the payer with the customer of each order (names are compared inside the script and never printed) `[s03, D10]`:

| payment    | OMS-linked order | gateway-named order | channel | payer = OMS-linked customer | payer = gateway-named customer | both delivered | same customer | same payable | payments touching the pair |
|------------|------------------|---------------------|---------|-----------------------------|--------------------------------|----------------|---------------|--------------|----------------------------|
| PAY-000216 | ORD-00219        | ORD-00220           | POS     | True                        | False                          | True           | False         | True         | 1                          |
| PAY-000404 | ORD-00408        | ORD-00409           | POS     | True                        | False                          | True           | False         | True         | 1                          |
| PAY-000977 | ORD-00976        | ORD-00977           | POS     | True                        | False                          | True           | False         | True         | 1                          |
| PAY-001236 | ORD-01236        | ORD-01237           | POS     | True                        | False                          | True           | False         | True         | 1                          |
| PAY-001484 | ORD-01482        | ORD-01483           | WEB     | True                        | False                          | True           | False         | True         | 1                          |
| PAY-001501 | ORD-01499        | ORD-01500           | POS     | True                        | True                           | True           | True          | True         | 1                          |
| PAY-001943 | ORD-01945        | ORD-01946           | POS     | True                        | False                          | True           | False         | True         | 1                          |
| PAY-002053 | ORD-02056        | ORD-02057           | POS     | True                        | False                          | True           | False         | True         | 1                          |

- The payer equals the **OMS-linked** order's customer on 8 of 8; it equals the gateway-named order's customer on 1 of 8 (the pair whose two customers are equal); the customers differ on 7 of 8. On the 2,389 correctly linked payments the payer equals the order's customer on 2,389 of 2,389.
- **Two hypotheses.** Under both, the bank received one payment and one delivered sale in the pair is unpaid. **H1 (the gateway reference is right):** the payment belongs to the gateway-named order; the provider's payout line carries that order's reference (8 of 8) and the OMS-linked order was never paid. **H2 (the OMS link is right):** the payer is the customer of the OMS-linked order, so that sale was paid and the gateway-named order is the unpaid one. Evidence for H1: `provider_order_ref` and the payout line's order reference. Evidence for H2: the payer's identity (8 of 8, and 7 of 8 where it is distinguishable from the other customer).
- So **one delivered sale per pair is unpaid (7,419,000 payable in total), and the two keys disagree about which.** Rule: the link still follows the gateway reference; the pair is labelled *conflicting evidence, needs human review*; the exposure is the payable of one order, placed provisionally on the OMS-linked order. Seen through the OMS link alone, the gateway-named order looks unpaid with an open receivable and its customer might be chased for money the bank already holds; seen through the gateway reference alone, the OMS-linked order looks like a false payment. Neither view is safe without review.
- 7 of the 8 pairs are POS; the **only pair on the own-website channel is ORD-01482 / ORD-01483** (PAY-001484, MCH-031, a company). 5 pairs are at companies and 3 at households (MCH-015, MCH-007, MCH-037, all POS). The consecutive order ids of the pairs are observed and are never to be used as a rule.

---

## E. Settlement behaviour `[s04]`

### E.1 Actual versus expected payout date, per provider `[s04, E1]`

| provider      | method     | payouts | early | on time | within grace | late (past grace) | mean offset (bd) | min | max | median calendar days txn->payout | max |
|---------------|------------|---------|-------|---------|--------------|-------------------|------------------|-----|-----|----------------------------------|-----|
| BANK_TRANSFER | TRANSFER   | 111     | 0     | 111     | 0            | 0                 | +0.00            | 0   | 0   | 0                                | 2   |
| GHN           | COD        | 42      | 0     | 42      | 0            | 0                 | +0.00            | 0   | 0   | 11                               | 11  |
| GHTK          | COD        | 29      | 0     | 29      | 0            | 0                 | +0.00            | 0   | 0   | 10                               | 12  |
| GRABFOOD      | ESCROW     | 95      | 0     | 95      | 0            | 0                 | +0.00            | 0   | 0   | 11                               | 12  |
| JNT           | COD        | 37      | 0     | 37      | 0            | 0                 | +0.00            | 0   | 0   | 10                               | 11  |
| LAZADA        | ESCROW     | 101     | 1     | 100     | 0            | 0                 | -0.01            | -1  | 0   | 3                                | 4   |
| MOMO          | EWALLET    | 235     | 0     | 235     | 0            | 0                 | +0.00            | 0   | 0   | 1                                | 3   |
| ONEPAY        | CARD       | 245     | 0     | 245     | 0            | 0                 | +0.00            | 0   | 0   | 3                                | 5   |
| SHOPEE        | ESCROW     | 176     | 0     | 176     | 0            | 0                 | +0.00            | 0   | 0   | 3                                | 5   |
| SHOPEEFOOD    | ESCROW     | 104     | 0     | 104     | 0            | 0                 | +0.00            | 0   | 0   | 2                                | 3   |
| TIKTOK        | ESCROW     | 143     | 0     | 143     | 0            | 0                 | +0.00            | 0   | 0   | 5                                | 6   |
| VIETQR        | VIETQR     | 278     | 0     | 278     | 0            | 0                 | +0.00            | 0   | 0   | 1                                | 3   |
| VNPAY         | QR_GATEWAY | 136     | 1     | 135     | 0            | 0                 | -0.01            | -1  | 0   | 1                                | 3   |
| ZALOPAY       | EWALLET    | 119     | 0     | 119     | 0            | 0                 | +0.00            | 0   | 0   | 1                                | 3   |

Of 1,851 non-cash payments with a payout, 1,849 were paid **exactly on the expected date** and 2 one business day early; **0 early beyond that, 0 within grace, 0 late**. Two consequences: (1) every provider pays on its SLA to the day, so any unpaid item past its expected date is already an anomaly and grace is only a tolerance for the checker; (2) "paid late but before the cut-off" is empty.

The 2 early payouts (ORD-00119 LAZADA, ORD-00782 VNPAY) are not provider mistakes: both payments were initiated at 16:59 and completed at 17:00, so with `completed_at` as the clock the cut-off pushes the expected date one day later than the payout actually occurred; with `initiated_at` as the clock all 1,849 + 2 = 1,851 are exactly on time. See H.2.

### E.2 Paid late but before the cut-off `[s04, E2]`

None. COD: all 108 remitted shipments were remitted on exactly `expected_remit_date` (GHN 42, GHTK 29, JNT 37); 108 of 108 payout dates equal the shipment's `remitted_at` date.

### E.3 In-transit composition at the cut-off `[s04, E3]`

220 orders: 219 captured (net 125,672,038) and 1 undelivered COD without capture.

| provider      | method     | orders | contractual net VND | earliest expected | latest expected | expected before cut-off (inside by grace) | expected on/after cut-off day |
|---------------|------------|--------|---------------------|-------------------|-----------------|-------------------------------------------|-------------------------------|
| BANK_TRANSFER | TRANSFER   | 12     | 11,440,000          | 2026-12-01        | 2026-12-03      | 5                                         | 7                             |
| GHN           | COD        | 4      | 6,929,800           | 2026-12-02        | 2026-12-09      | 0                                         | 4                             |
| GHTK          | COD        | 4      | 2,640,125           | 2026-12-02        | 2026-12-04      | 0                                         | 4                             |
| GRABFOOD      | ESCROW     | 15     | 1,798,855           | 2026-12-01        | 2026-12-14      | 2                                         | 13                            |
| JNT           | COD        | 4      | 2,187,025           | 2026-12-02        | 2026-12-09      | 0                                         | 4                             |
| LAZADA        | ESCROW     | 11     | 5,993,689           | 2026-12-01        | 2026-12-04      | 1                                         | 10                            |
| MOMO          | EWALLET    | 26     | 10,556,245          | 2026-12-01        | 2026-12-04      | 16                                        | 10                            |
| ONEPAY        | CARD       | 19     | 12,650,396          | 2026-12-01        | 2026-12-07      | 3                                         | 16                            |
| SHOPEE        | ESCROW     | 15     | 17,568,840          | 2026-12-02        | 2026-12-07      | 0                                         | 15                            |
| SHOPEEFOOD    | ESCROW     | 16     | 2,317,940           | 2026-12-01        | 2026-12-04      | 10                                        | 6                             |
| TIKTOK        | ESCROW     | 19     | 17,222,581          | 2026-12-01        | 2026-12-08      | 1                                         | 18                            |
| VIETQR        | VIETQR     | 32     | 9,271,000           | 2026-12-01        | 2026-12-04      | 17                                        | 15                            |
| VNPAY         | QR_GATEWAY | 29     | 19,080,598          | 2026-12-01        | 2026-12-04      | 14                                        | 15                            |
| ZALOPAY       | EWALLET    | 13     | 6,014,944           | 2026-12-01        | 2026-12-04      | 6                                         | 7                             |

| expected payout date | day | orders | net VND    | reason it is not overdue                          |
|----------------------|-----|--------|------------|---------------------------------------------------|
| 2026-12-01           | Tue | 75     | 35,923,664 | inside only because of the grace day              |
| 2026-12-02           | Wed | 54     | 32,735,598 | due on the cut-off day itself (not later than it) |
| 2026-12-03           | Thu | 51     | 32,719,700 | not yet due                                       |
| 2026-12-04           | Fri | 22     | 9,960,952  | not yet due                                       |
| 2026-12-07           | Mon | 9      | 11,318,699 | not yet due                                       |
| 2026-12-08           | Tue | 3      | 271,490    | not yet due                                       |
| 2026-12-09           | Wed | 4      | 2,667,685  | not yet due                                       |
| 2026-12-14           | Mon | 1      | 74,250     | not yet due                                       |

Overdue boundary: expected on or before Mon 30 Nov is overdue; the latest overdue expected date in the data is 11 Nov and there are no unpaid items expected between 12 and 30 Nov, so the 129 orders due on 1 and 2 Dec are the only ones the grace and cut-off rules decide: 75 (due 1 Dec) are inside only because of the grace day (net 35,923,664) and 54 (due 2 Dec) because the cut-off date is not later than the expected date. By family: POS 99, marketplace 45, WEB 45 (13 COD, including the undelivered one), food 31; households 88, companies 132. SETTLEMENT_LATE items are 21 to 86 days past expected; COD overdue items 21 to 79 days.

---

## F. The Analyze measures `[s05]`

### F.1 Definitions (each choice marked CHOICE)

| Measure | Definition | CHOICE and why |
|---|---|---|
| Due orders | orders not in IN_TRANSIT | money inside its window is not a difference, so it leaves every rate's denominator (never a loss) |
| Match rate | NONE / due orders | CHOICE: strict (books and money must both agree). A second figure is given, **money match rate** = (NONE + codes where the money is right but the books or link are wrong) / due orders, so a merchant is not punished twice for a book gap |
| Deductions | provider charges taken in payout lines: payment fee + commission + withholding + merchant shipping + penalty, per order (halved on duplicate captures) | CHOICE: includes merchant shipping and penalties because they are deducted from the same payout; excludes refund lines (a sale reversal) |
| Effective fee | deductions / gross receivable (seller basis + platform subsidy + customer shipping) over settled electronic orders; **gross receivable is computed from the order's own fields**, not from the sub-ledger's invoice column | CHOICE: cash and unpaid orders excluded (no collection deduction yet); refunded orders excluded. It equals the contract rate when billing is correct, so a gap to the contract rate is an overcharge signal |
| Settlement speed | median calendar days from transaction time to payout over paid non-cash payments, with the count of due-but-unpaid items beside it | CHOICE: calendar days, medians printed at their true value (for example MCH-018 POS is 1.5 days, not 2); unpaid items cannot enter a median (survivor bias), hence the extra count |
| Unresolved differences | exception orders (`is_exception = 1`) open at the cut-off, split into money-type and books/link-type | the data has no resolution records (tickets are routine checks), so every exception is unresolved by construction |
| Open exposure | sum of positive exposure (owed to the merchant) and of negative exposure (held for customers) **kept apart** | netting would hide customer money behind merchant money |
| Ageing | days from an anchor date to 2 Dec: COD/late/hold: expected payout date; overcharge/shipping/penalty/duplicate: payout date; chargeback: debit date; cancel: cancelled_at; partial: payment date; false success: order date; cash: counted day; mapping pair: the payment's completion date | CHOICE of anchors; buckets 0-30, 31-60, 61-90, 90+, applied to positive exposure only |
| Sales vs non-sales credits | sales = payout credits (positive) + matched customer transfers; non-sales = interest + owner top-ups (the owner's own capital); refund batches and chargebacks shown separately. Per channel the sales part is attributable by order; non-sales credits exist only at merchant level | CHOICE: non-sales cannot be assigned to a channel |

### F.2 MCH-018 and MCH-011 by channel `[s05, F1]`

| channel | orders | in transit | match rate | money match | deductions VND | effective fee | median days to payout | due & unpaid | unresolved | money/books | owed VND  | held VND | owed by age (days)                  | oldest owed (days) |
|---------|--------|------------|------------|-------------|----------------|---------------|-----------------------|--------------|------------|-------------|-----------|----------|-------------------------------------|--------------------|
| POS     | 27     | 4          | 100.0%     | 100.0%      | 24,385         | 0.8%          | 1.5                   | 0            | 0          | 0/0         | 0         | 0        | {}                                  | 0                  |
| WEB     | 32     | 2          | 73.3%      | 76.7%       | 153,975        | 2.6%          | 3.0                   | 3            | 8          | 7/1         | 1,853,890 | 0        | {'31-60': 1137430, '61-90': 716460} | 89                 |
| ALL     | 59     | 6          | 84.9%      | 86.8%       | 178,360        | 1.9%          | 2.0                   | 3            | 8          | 7/1         | 1,853,890 | 0        | {'31-60': 1137430, '61-90': 716460} | 89                 |

MCH-018 exceptions: ORD-00047 COD_NOT_REMITTED 418,460; ORD-00710 COD_NOT_REMITTED 743,510; ORD-01213 SETTLEMENT_LATE 335,920; ORD-00085 FALSE_PAYMENT_SUCCESS 263,000; ORD-00394 and ORD-01107 SHIPPING_OMITTED 35,000 each; ORD-01676 PARTIAL_PAYMENT 23,000; ORD-00315 FEE_NOT_ACCRUED (book). In transit: ORD-02186 and 5 more. Non-sales: interest 235,000 plus an owner top-up (own capital) of 80,000,000 against sales credits of 8,993,640.

| channel | orders | in transit | match rate | money match | deductions VND | effective fee | median days to payout | due & unpaid | unresolved | money/books | owed VND  | held VND  | owed by age (days)                  | oldest owed (days) |
|---------|--------|------------|------------|-------------|----------------|---------------|-----------------------|--------------|------------|-------------|-----------|-----------|-------------------------------------|--------------------|
| SHOPEE  | 11     | 2          | 88.9%      | 88.9%       | 1,056,100      | 10.9%         | 4.0                   | 0            | 1          | 1/0         | 15,000    | 0         | {'61-90': 15000}                    | 64                 |
| TIKTOK  | 20     | 0          | 90.0%      | 95.0%       | 2,686,120      | 12.8%         | 5.0                   | 0            | 2          | 1/1         | 0         | 797,240   | {}                                  | 0                  |
| WEB     | 28     | 3          | 80.0%      | 88.0%       | 251,368        | 1.2%          | 3.0                   | 1            | 5          | 3/2         | 1,823,585 | 922,807   | {'31-60': 1723585, '61-90': 100000} | 75                 |
| ALL     | 59     | 5          | 85.2%      | 90.7%       | 3,993,588      | 7.8%          | 3.5                   | 1            | 8          | 5/3         | 1,838,585 | 1,720,047 | {'31-60': 1723585, '61-90': 115000} | 75                 |

MCH-011 exceptions: ORD-00373 DUPLICATE_CAPTURE -922,807; ORD-00700 CANCEL_NOT_REFUNDED -797,240; ORD-00985 COD_NOT_REMITTED 1,723,585; ORD-00481 PARTIAL_PAYMENT 100,000; ORD-00655 PAYOUT_NETTING 15,000; two STALE_FEE_SCHEDULE and one COMMISSION_NOT_ACCRUED (books). The effective fee is 10.9% (Shopee) and 12.8% (TikTok) against 1.2% on its own website; sales credits 46,656,219, non-sales 380,000.

Contract fee against effective fee by provider (`[s05, F3]`):

| merchant | provider      | settled orders | gross receivable | deductions | effective fee | median days to payout | orders with an exception |
|----------|---------------|----------------|------------------|------------|---------------|-----------------------|--------------------------|
| MCH-018  | BANK_TRANSFER | 1              | 660,000          | 0          | 0.00%         | 0.0                   | 0                        |
| MCH-018  | GHN           | 2              | 172,000          | 24,580     | 14.29%        | 11.0                  | 0                        |
| MCH-018  | JNT           | 5              | 866,000          | 67,990     | 7.85%         | 9.0                   | 0                        |
| MCH-018  | MOMO          | 8              | 1,377,000        | 16,935     | 1.23%         | 1.5                   | 0                        |
| MCH-018  | ONEPAY        | 9              | 2,523,000        | 51,247     | 2.03%         | 3.0                   | 3                        |
| MCH-018  | VIETQR        | 8              | 1,816,000        | 0          | 0.00%         | 1.0                   | 0                        |
| MCH-018  | VNPAY         | 2              | 1,086,000        | 9,556      | 0.88%         | 1.5                   | 0                        |
| MCH-018  | ZALOPAY       | 4              | 671,000          | 8,052      | 1.20%         | 1.5                   | 0                        |
| MCH-011  | BANK_TRANSFER | 1              | 898,000          | 0          | 0.00%         | 2.0                   | 0                        |
| MCH-011  | GHN           | 3              | 3,503,000        | 85,545     | 2.44%         | 11.0                  | 0                        |
| MCH-011  | JNT           | 1              | 699,000          | 21,485     | 3.07%         | 11.0                  | 0                        |
| MCH-011  | MOMO          | 7              | 5,739,000        | 86,085     | 1.50%         | 2.0                   | 2                        |
| MCH-011  | ONEPAY        | 3              | 1,919,000        | 42,200     | 2.20%         | 3.0                   | 0                        |
| MCH-011  | SHOPEE        | 9              | 9,718,000        | 1,056,100  | 10.87%        | 4.0                   | 1                        |
| MCH-011  | TIKTOK        | 20             | 21,006,000       | 2,686,120  | 12.79%        | 5.0                   | 2                        |
| MCH-011  | VIETQR        | 6              | 6,056,000        | 0          | 0.00%         | 3.0                   | 0                        |
| MCH-011  | VNPAY         | 1              | 931,000          | 8,193      | 0.88%         | 1.0                   | 1                        |
| MCH-011  | ZALOPAY       | 1              | 655,000          | 7,860      | 1.20%         | 3.0                   | 0                        |

### F.3 One line per merchant (all 40) `[s05, F2]`

The `owed` column includes the provisional ORDER_MAPPING_ERROR exposure (one payable per pair, placed on the OMS-linked order; conflicting evidence, needs human review) for the eight merchants with a pair (MCH-007, MCH-015, MCH-025, MCH-029, MCH-031, MCH-037, MCH-038, MCH-040): 7,419,000 in total. Those orders count as money-type unresolved differences and are not counted in the money match rate, because one sale of each pair is unpaid.

| merchant | type | orders | in transit | match rate | money match | effective fee | median days to payout | due & unpaid | unresolved | owed VND  | held VND  | oldest owed days | sales credits | non-sales credits |
|----------|------|--------|------------|------------|-------------|---------------|-----------------------|--------------|------------|-----------|-----------|------------------|---------------|-------------------|
| MCH-001  | hous | 61     | 6          | 81.8%      | 90.9%       | 15.2%         | 4.0                   | 0            | 10         | 440,000   | 563,993   | 65               | 9,250,970     | 135,000           |
| MCH-002  | hous | 61     | 6          | 83.6%      | 96.4%       | 13.6%         | 2.0                   | 0            | 9          | 155,000   | 0         | 54               | 7,257,957     | 380,000           |
| MCH-003  | comp | 60     | 5          | 83.6%      | 89.1%       | 15.7%         | 3.0                   | 3            | 9          | 1,370,275 | 0         | 83               | 7,891,522     | 500,000           |
| MCH-004  | comp | 60     | 5          | 83.6%      | 92.7%       | 14.1%         | 3.0                   | 1            | 9          | 66,500    | 129,847   | 49               | 8,432,832     | 215,000           |
| MCH-005  | hous | 61     | 6          | 81.8%      | 94.5%       | 16.4%         | 1.0                   | 1            | 10         | 98,838    | 0         | 77               | 8,667,660     | 360,000           |
| MCH-006  | comp | 60     | 6          | 83.3%      | 88.9%       | 15.7%         | 9.0                   | 2            | 9          | 689,495   | 371,085   | 71               | 8,843,472     | 270,000           |
| MCH-007  | hous | 61     | 6          | 81.8%      | 87.3%       | 1.0%          | 2.0                   | 2            | 10         | 711,572   | 131,000   | 83               | 7,527,756     | 320,000           |
| MCH-008  | hous | 61     | 5          | 82.1%      | 94.6%       | 22.0%         | 3.0                   | 2            | 10         | 795,170   | 0         | 70               | 7,554,100     | 375,000           |
| MCH-009  | comp | 60     | 5          | 83.6%      | 90.9%       | 6.7%          | 3.0                   | 1            | 9          | 1,325,545 | 1,120,734 | 56               | 40,916,297    | 80,305,000        |
| MCH-010  | hous | 60     | 6          | 83.3%      | 94.4%       | 9.0%          | 3.0                   | 1            | 9          | 747,950   | 0         | 80               | 40,439,950    | 325,000           |
| MCH-011  | comp | 59     | 5          | 85.2%      | 90.7%       | 7.8%          | 3.5                   | 1            | 8          | 1,838,585 | 1,720,047 | 75               | 46,656,219    | 380,000           |
| MCH-012  | hous | 60     | 5          | 81.8%      | 92.7%       | 5.4%          | 2.0                   | 2            | 10         | 1,711,585 | 0         | 65               | 44,600,805    | 255,000           |
| MCH-013  | comp | 60     | 6          | 83.3%      | 90.7%       | 5.5%          | 3.0                   | 2            | 9          | 4,249,640 | 1,735,000 | 79               | 41,020,380    | 440,000           |
| MCH-014  | comp | 60     | 6          | 83.3%      | 88.9%       | 5.9%          | 3.0                   | 2            | 9          | 4,142,340 | 1,472,000 | 73               | 42,716,899    | 395,000           |
| MCH-015  | hous | 61     | 5          | 80.4%      | 87.5%       | 0.8%          | 1.0                   | 1            | 11         | 1,229,940 | 0         | 84               | 11,708,905    | 180,000           |
| MCH-016  | comp | 59     | 6          | 84.9%      | 86.8%       | 2.6%          | 2.0                   | 3            | 8          | 572,283   | 0         | 89               | 7,659,888     | 215,000           |
| MCH-017  | comp | 59     | 5          | 83.3%      | 90.7%       | 2.0%          | 2.0                   | 1            | 9          | 695,765   | 227,470   | 91               | 13,343,703    | 330,000           |
| MCH-018  | comp | 59     | 6          | 84.9%      | 86.8%       | 1.9%          | 2.0                   | 3            | 8          | 1,853,890 | 0         | 89               | 8,993,640     | 80,235,000        |
| MCH-019  | comp | 59     | 6          | 84.9%      | 88.7%       | 1.0%          | 1.0                   | 1            | 8          | 690,272   | 558,058   | 84               | 9,032,512     | 275,000           |
| MCH-020  | comp | 60     | 5          | 83.6%      | 87.3%       | 7.8%          | 3.0                   | 3            | 9          | 3,450,915 | 0         | 86               | 27,661,870    | 350,000           |
| MCH-021  | hous | 60     | 6          | 83.3%      | 92.6%       | 5.5%          | 3.0                   | 1            | 9          | 951,720   | 462,852   | 81               | 31,484,965    | 230,000           |
| MCH-022  | hous | 60     | 6          | 83.3%      | 92.6%       | 7.5%          | 2.0                   | 1            | 9          | 963,000   | 509,866   | 86               | 25,787,742    | 325,000           |
| MCH-023  | comp | 59     | 6          | 84.9%      | 86.8%       | 6.5%          | 3.0                   | 4            | 8          | 3,285,335 | 787,630   | 85               | 25,430,643    | 360,000           |
| MCH-024  | comp | 59     | 4          | 83.6%      | 87.3%       | 1.5%          | 2.0                   | 4            | 9          | 2,287,035 | 0         | 91               | 25,611,392    | 305,000           |
| MCH-025  | comp | 61     | 6          | 81.8%      | 83.6%       | 1.7%          | 2.0                   | 3            | 10         | 811,776   | 622,496   | 85               | 9,593,287     | 300,000           |
| MCH-026  | hous | 59     | 5          | 85.2%      | 87.0%       | 1.0%          | 1.0                   | 1            | 8          | 552,427   | 330,615   | 48               | 8,289,636     | 355,000           |
| MCH-027  | comp | 59     | 6          | 84.9%      | 86.8%       | 2.1%          | 2.0                   | 3            | 8          | 799,001   | 86,451    | 85               | 8,267,065     | 80,350,000        |
| MCH-028  | comp | 59     | 6          | 84.9%      | 88.7%       | 1.4%          | 2.0                   | 1            | 8          | 989,287   | 127,452   | 92               | 8,474,311     | 255,000           |
| MCH-029  | comp | 61     | 6          | 81.8%      | 92.7%       | 5.3%          | 3.0                   | 1            | 10         | 5,385,540 | 0         | 56               | 148,438,073   | 320,000           |
| MCH-030  | hous | 60     | 5          | 83.6%      | 92.7%       | 4.4%          | 3.0                   | 2            | 9          | 6,725,870 | 0         | 75               | 150,332,669   | 370,000           |
| MCH-031  | comp | 61     | 6          | 81.8%      | 90.9%       | 3.2%          | 2.0                   | 0            | 10         | 1,938,000 | 5,422,520 | 38               | 108,306,245   | 255,000           |
| MCH-032  | comp | 59     | 5          | 83.3%      | 88.9%       | 1.2%          | 2.0                   | 2            | 9          | 3,626,490 | 0         | 92               | 131,733,264   | 320,000           |
| MCH-033  | comp | 60     | 5          | 83.6%      | 89.1%       | 7.1%          | 3.0                   | 3            | 9          | 1,776,778 | 0         | 63               | 23,234,657    | 435,000           |
| MCH-034  | hous | 60     | 5          | 83.6%      | 90.9%       | 8.7%          | 3.0                   | 2            | 9          | 922,791   | 898,048   | 70               | 19,351,816    | 395,000           |
| MCH-035  | comp | 60     | 5          | 81.8%      | 87.3%       | 4.6%          | 2.0                   | 2            | 10         | 1,383,925 | 0         | 84               | 20,850,547    | 290,000           |
| MCH-036  | hous | 60     | 5          | 81.8%      | 94.5%       | 5.3%          | 2.0                   | 1            | 10         | 1,241,700 | 0         | 84               | 24,208,423    | 80,200,000        |
| MCH-037  | hous | 61     | 5          | 80.4%      | 89.3%       | 1.2%          | 2.0                   | 0            | 11         | 302,000   | 55,014    | 58               | 4,586,731     | 370,000           |
| MCH-038  | comp | 61     | 5          | 82.1%      | 87.5%       | 1.5%          | 2.5                   | 0            | 10         | 533,000   | 0         | 82               | 4,285,802     | 240,000           |
| MCH-039  | hous | 59     | 6          | 84.9%      | 88.7%       | 1.5%          | 2.0                   | 1            | 8          | 829,844   | 70,375    | 65               | 4,494,109     | 400,000           |
| MCH-040  | comp | 61     | 6          | 81.8%      | 89.1%       | 0.9%          | 1.0                   | 1            | 10         | 428,640   | 33,701    | 90               | 3,773,325     | 435,000           |

Channel family and segment views (`[s05, F2]`):

| family      | orders | in transit | match rate | money match | effective fee | median days to payout | unresolved | owed       | held      |
|-------------|--------|------------|------------|-------------|---------------|-----------------------|------------|------------|-----------|
| POS         | 1171   | 99         | 84.0%      | 89.6%       | 1.0%          | 2.0                   | 171        | 22,384,306 | 7,212,290 |
| WEB         | 516    | 45         | 79.8%      | 84.7%       | 1.4%          | 3.0                   | 95         | 25,607,352 | 7,741,046 |
| MARKETPLACE | 478    | 45         | 84.5%      | 93.8%       | 10.0%         | 4.0                   | 67         | 13,463,311 | 2,482,918 |
| FOOD        | 235    | 31         | 83.3%      | 95.6%       | 26.6%         | 3.0                   | 34         | 1,114,750  | 0         |

| type      | orders | in transit | match rate | money match | effective fee | unresolved | owed       | held       |
|-----------|--------|------------|------------|-------------|---------------|------------|------------|------------|
| company   | 1435   | 132        | 83.5%      | 88.8%       | 4.7%          | 215        | 44,190,312 | 14,414,491 |
| household | 965    | 88         | 82.7%      | 91.7%       | 6.3%          | 152        | 18,379,407 | 3,021,763  |

---

## G. The fourth demonstration situation `[s06]`

The three fixed orders show a **loss** (ORD-00047, carrier money overdue), an **excess** (ORD-00373, customer money held) and a **delay** (ORD-02186, no loss, no chase). The fourth, team-selected situation completes the four kinds of difference with a **bookkeeping difference**, on a household business selling through its own website.

**Selected: ORD-02095** (MCH-030, household, own website, MoMo). The payout is correct and equals the contract (fee 25,170 at 150 bps); the merchant's books carry the superseded 110 bps rate (fee 18,458) and so hold an open receivable of 6,712. No money is at stake and nobody owes the merchant anything, so the right action is an internal correction (update the fee schedule from 15 October, book the difference) with no claim to the provider. It shows the contract-by-date logic, a case where "who should act" is the merchant's own finance team and a change to the books needs the second approver. It is documented as a bookkeeping edge case.

**Headline edge case for conflicting identifiers: the pair ORD-01482 / ORD-01483** (PAY-001484, MCH-031, a company, own website): the OMS attached the payment to ORD-01482, the gateway reference names ORD-01483, the payout line carries ORD-01483's reference, the payer is the customer of ORD-01482, the customers differ, both orders were delivered, and the payables are equal. One delivered sale is unpaid and the two keys disagree about which (D10). It is the only mis-linked pair on the own-website channel; its exposure (1,918,000, provisional, on the OMS-linked ORD-01482) needs human review.

Household merchants `[s06, G1]` (16): four sell on the own website: **MCH-010** (fashion), **MCH-021** (cosmetics), **MCH-030** (electronics; 34 website orders), **MCH-034** (mother and baby; 23 website orders). Two household merchants bank with VPBank, neither with a website channel: MCH-015 (POS only) and MCH-005 (POS and ShopeeFood). Identifier conflicts on households exist only on POS (three pairs: MCH-015, MCH-007, MCH-037); the only whitespace-reference case on a household website order is ORD-00637.

### G.1 Candidates considered `[s06, G2, G3]`

| # | Order | Merchant / channel | What it shows that the fixed three do not | Why instructive |
|---|---|---|---|---|
| **A** | **ORD-02095** (selected) | MCH-030, household, WEB, MoMo | **Books wrong, money right.** Payout fee 25,170 equals the contract; books booked 18,458 at the old 110 bps; open AR 6,712 | internal correction, **no claim to MoMo**; contract-by-date logic; bookkeeping kind of difference |
| **B** | **ORD-01482 / ORD-01483** (headline edge case) | MCH-031, company, WEB, MoMo | **Conflicting identifiers on the own website**, with payer evidence that contradicts the gateway reference | a sale that is paid for the wrong order; a review case where the product must not pick a side silently |
| C | ORD-00220 (twin ORD-00219) | MCH-015, household, POS, VPBank | Conflicting identifiers on a household that banks with VPBank; the OMS-linked ORD-00219 carries the provisional exposure of 178,000 | same lesson as B on a household, but POS |
| D | ORD-01031 | MCH-030, household, WEB, VietQR | **Payout shorter than the payment log:** log 1,086,000, payout `sale` line 1,051,000 (customer shipping 35,000 omitted); open AR 35,000 | a claim with exact figures to the provider; books right |
| E | ORD-01802 | MCH-034, household, WEB, VNPAY | **Fee above contract:** charged 15,957 against 2,957 (88 bps); books copy the bank so they look fine; exposure 13,000 | only the contract exposes it |
| F | ORD-01120 | MCH-034, household, WEB, VietQR | **Partial payment on a delivered order:** payable 298,000, paid 239,000, remainder 59,000 | customer debt, not a provider claim |

Reserves: ORD-00637 (MCH-021, WEB, JNT COD, clean; two stray spaces in its reference, showing that the trimmed join avoids a false "no payout"); ORD-00290 (MCH-030, WEB MoMo; fee never booked, open AR 9,548).

### G.2 Full record trail: ORD-02095 (selected) `[s06, G3]`

```text
[RECOMMENDED fourth situation: book versus payout the other way: payout correct, books on the superseded MoMo fee rate; internal correction, no claim to the provider; household WEB]
-- ORD-02095  merchant MCH-030 (household, bank MSB), channel WEB, bucket STALE_FEE_SCHEDULE, exposure 0
   order: time 2026-11-17T14:55, status delivered, OMS paid/settled (paid amount 1678000), gmv 1793000, merchant discount 145000, customer shipping 30000, payable 1678000, ref length 11 (trimmed 11)
   payment PAY-002091: OMS link ORD-02095, gateway ref points to ORD-02095, MOMO/EWALLET success, amount 1678000, fee 25170, completed 2026-11-17T14:56
   payout line STL-01588 (2026-11-18) sale 1678000
   payout line STL-01588 (2026-11-18) payment_fee -25170
   contract: rail MOMO 150 bps, net 1652830, expected 2026-11-18, fee by contract 25170
   books: invoice 1678000, fee 18458, bank 1652830, open AR 6712, 3387 0
```

### G.3 Full record trail: the pair ORD-01482 / ORD-01483 (headline edge case) `[s06, G3]`

```text
[the only mis-linked pair on the own-website channel: ORD-01482 (OMS-linked) / ORD-01483 (gateway-named), PAY-001484, MCH-031, a company; headline edge case for conflicting identifiers]
-- ORD-01482  merchant MCH-031 (company, bank Vietcombank), channel WEB, bucket ORDER_MAPPING_ERROR, exposure 1,918,000
   order: time 2026-10-25T10:37, status delivered, OMS paid/settled (paid amount 1918000), gmv 1918000, merchant discount 0, customer shipping 0, payable 1918000, ref length 11 (trimmed 11)
   payment PAY-001484: OMS link ORD-01482, gateway ref points to ORD-01483, MOMO/EWALLET success, amount 1918000, fee 28770, completed 2026-10-25T10:38
   books: invoice 1918000, fee 28770, bank 1889230, open AR 0, 3387 0
-- ORD-01483  merchant MCH-031 (company, bank Vietcombank), channel WEB, bucket ORDER_MAPPING_ERROR, exposure 0
   order: time 2026-10-25T10:37, status delivered, OMS unpaid/unsettled (paid amount 0), gmv 1918000, merchant discount 0, customer shipping 0, payable 1918000, ref length 11 (trimmed 11)
   payment PAY-001484: OMS link ORD-01482, gateway ref points to ORD-01483, MOMO/EWALLET success, amount 1918000, fee 28770, completed 2026-10-25T10:38
   payout line STL-01122 (2026-10-27) sale 1918000
   payout line STL-01122 (2026-10-27) payment_fee -28770
   contract: rail MOMO 150 bps, net 1889230, expected 2026-10-27, fee by contract 28770
   books: invoice 1918000, fee 28770, bank 0, open AR 1889230, 3387 0
   who paid (booleans only): payer_is_oms_linked_customer = True, payer_is_gateway_named_customer = False, both_delivered = True, same_customer = False, same_payable = True; channel WEB; the gateway reference names ORD-01483, the OMS link names ORD-01482
```

---

## H. Anything surprising

### H.1 Documents against data `[s07, H1]`

This study re-checked 23 claims from `docs/research/02-dataset.md` and the package documents; all agree, including the 315 ESCROW rows where `net_vnd` differs from amount minus fee (the data dictionary's formula does not hold there), `fee_vnd` equal to payment fee + commission + withholding + merchant shipping on 705 of 705 ESCROW rows (checked against the contract), and COD 25 overdue / 12 inside / 1 undelivered. No claim in `02-dataset.md` is wrong.

### H.2 Which timestamp starts the SLA clock `[s07, H2]`

The rule used throughout is the payment's completion time, falling back to its initiation time (see "Rule choices" below). **The practice set cannot decide between the two:** with the initiation time as the clock the practice score is also 50 of 50 on dates. Across all captures only 3 differ between the two clocks (ORD-00119, ORD-00782, ORD-02382, all payments initiated at 16:59 and completed at 17:00, so the cut-off hour falls between them). For the 2 that have a payout, **the actual payout followed the initiation time (2 of 2)**. With the initiation time all 1,851 payouts are exactly on time; with the completion time two appear one day early. No overdue verdict changes either way (ORD-02382 is inside the window under both). The data therefore suggests that providers start their clock at initiation; this is supported by two cases only.

### H.3 Where the package's guidance and Appendix A can give different answers

| Point | Package | Appendix A / practice set | Effect found |
|---|---|---|---|
| Card rail that matches no charged fee | use the domestic rail for sizing and label it an assumption | same fallback in Appendix A; but the practice set leaves the **net blank** for such orders (ORD-00223) | 4 orders (all FEE_OVERCHARGE): excess **85,128 under the assumed domestic rail** (ORD-00223, ORD-01267, ORD-01475, ORD-02156); for ORD-01267 the international rail gives a round 23,000 excess instead of 33,128 (69,664 in total if international) `[s07, H5]` |
| Held payments | allow an internal projected schedule | no date and no net without a capture; practice set blank | counting held/partial as captures scores 46 of 50 on the practice set; PROVIDER_HOLD is sized at a projected net, our own rule (D6) |
| FALSE_PAYMENT_SUCCESS sizing | sample: exposure = amount the OMS said was collected (102,000) | contractual net elsewhere (100,878 for that sample) | 15 orders: 6,442,000 at payable; net-sized it would be lower by the fees that were never charged (no fee exists on a failed payment) |
| COD clock | order time | order time | order time reproduces the shipment's `expected_remit_date` on 145 of 145; a delivery clock changes 115 of them `[s07, H3]` |
| Grace | one business day | one business day | ignoring it creates 75 false overdue orders (35,923,664); a calendar-day grace changes nothing |
| 2 Sep holiday | non-business day | non-business day | 47 expected dates differ if it were ignored; 28 captures start on that day (including the fixed ORD-00047) |
| Cut-off hour | "at or after" | "at or after" | 23 captures start between 17:00:00 and 17:59:59; none at exactly 17:00:00, so the strictness of "at" is not tested by this data |

### H.4 Other inconsistencies and observations `[s07, H6]`, `[s01]`, `[s02]`, `[s03]`

1. **Chart of accounts versus use of 3387:** it describes unclassified excess money but is used only for the unbooked platform subsidy (C.3).
2. **Refund larger than payment:** RFD-000019 (ORD-01090) refunds 332,000 on a 232,000 payable; the payout reversed sale + subsidy. The merchant's outcome is the same as the other refunds (-fees), but the customer-facing amount exceeds what the customer paid by 100,000 (= 2 x the 50,000 subsidy, the same factor that makes invoice AR = payable + 2 x subsidy on every subsidised order). Not covered by any code.
3. **Negative payout batches marked "paid":** 16 batches have a negative `net_vnd` (refund-only batches); the dictionary describes `net_vnd` as the credit paid. They appear as negative bank lines with a payout link.
4. **Penalties are never justified:** the 15 penalty lines say "late delivery" in their description but sit on on-time orders; 148 truly late orders carry none.
5. **Invoices are issued at order time:** every invoice is issued 20 minutes after the order, including on orders later cancelled or returned and on 17 not yet delivered; VAT stays booked.
6. **Tickets are noise, not labels:** 226 tickets on 226 orders; 172 on clean orders, 21 on in-transit orders, 33 on exception orders (9% of the 367). Not used anywhere.
7. **Posting and invoicing times are constants** (30 and 20 minutes) and carry no signal.
8. **Adjustments have no ledger entry:** 13,600,000 of advertising deductions reduced the bank credits with no corresponding journal; the journal is order-level only (cannot tell if posted elsewhere).
9. **The undelivered pending COD order (ORD-02400)** is neither unpaid nor in transit in the catalogue's strict sense; it is kept as IN_TRANSIT with the sub-status "awaiting delivery".
10. **Personal data is present** in `sales_orders` (name, masked phone), `payments` (payer name, descriptions), `bank_statement` (counterparty names on the 25 transfers) and `merchants` (account numbers); this study's output contains none of them, and masking is needed before any model prompt.
11. **Practice set coverage:** it contains 2 or 3 orders of every one of the 22 buckets (including 2 holds and 2 mapping-error orders) but none of the three fixed orders `[s07, H4]`.
12. **Fixed orders re-derived:** ORD-00047 net 418,460, expected 14 Sep, overdue, exposure 418,460; ORD-00373 net 922,807, expected 15 Sep, exposure -922,807; ORD-02186 net 120,990, expected 2 Dec, inside the window, exposure 0 `[s07, H4]`.

---

## Shown versus suspected

**Shown (a script prints it; re-runnable):** the 50 of 50 gate; the 2,400 bucket sum; all counts and exposures in A, with the before and after totals of the mapping-error rule; the sizing rules on 20 of 20 testable worked examples (SAMPLE-19 not testable); order-level sizing equal to the component sizing on every order; the overlap test with every signal computed on its own (8 orders, all the mapping/false-success pair); the books deviation patterns, the 3387 usage, the 136 exception orders without an open receivable, and the bank-to-books bridge closing to the dong; penalties all on on-time orders; chargeback composition (payable + 100,000) and the structural tie unique on 15 of 15; transfer matching one-to-one on 25 of 25, and ORD-00367 ambiguous by amount without the structural classification; cash convention; refund fee not returned on 20 of 20; VAT never reversed on refunded (1,101,444) and cancelled (588,760) orders; hold ages; every settlement on the expected date; the in-transit composition; the Analyze measures; the payer-versus-customer booleans of the 8 mapping pairs and their control (2,389 of 2,389); the record trails; the document-versus-data checks.

**Suspected, not shown:** that providers start the SLA clock at initiation (2 of 2 cases only); that the flat 100,000 in a chargeback is a dispute fee (the data shows only a constant); that 3387 is meant for other excess money (the chart says so; the data does not use it so); that either hypothesis for a mapping pair is the true one (the records cannot say); that the seeded counts (15 to 30 per code) say anything about real rates; that a real hold threshold should be longer for `RISK_REVIEW` (no young holds exist to test); that the 80,000,000 owner top-ups or the interest amounts follow any business logic; that ORD-01090's refund of 332,000 on a 232,000 payable is a generator artefact of the 2 x subsidy factor.

## Rule choices where the binding rules are silent

Each choice is decided and is the team's own rule, kept apart from the contractual figures.

1. **The clock** is the payment's completion time, falling back to its initiation time (for COD, the order time). Three orders' dates move with the other choice (H.2) and no verdict changes.
2. **Card orders with an undetermined rail** use the domestic rail, labelled as an assumption wherever the figure appears (4 orders, 85,128 VND of FEE_OVERCHARGE exposure).
3. **FALSE_PAYMENT_SUCCESS** is sized at the customer-payable amount (the worked example's rule).
4. **PROVIDER_HOLD** uses the same clock and one-business-day grace as a capture, is sized at the projected contractual net, and is labelled a projection (D6).
5. **ORDER_MAPPING_ERROR:** the link follows the gateway reference; the pair is *conflicting evidence, needs human review*; the exposure is the payable of one order, placed provisionally on the OMS-linked order (7,419,000 on 8 pairs); both hypotheses and their evidence are stated wherever the code is described (D10).
6. **An undelivered COD order** with a pending payment is IN_TRANSIT with the sub-status "awaiting delivery" (ORD-02400): no collection exists, so no date and no exposure.
7. **E-invoice lateness:** no lateness rule without a dated source for the deadline; pending invoices are shown with their age only (D9).
8. **A penalty on a genuinely late delivery** is an explained deduction, not a dispute; a penalty on an on-time delivery is a PAYOUT_NETTING claim (D1). No late-delivery penalty exists in this data to test it.
9. **Chargeback exposure** is the full debit, with the breakdown shown (payable + the flat 100,000 charge, against the fee already lost).
10. **Order-less adjustment lines and non-sales credits** (interest, owner top-ups, account fees) are classified at merchant level, never spread over orders and never dropped (D8).
11. **The fourth demonstration situation** is ORD-02095 (MCH-030, a household business, own website, MoMo): books on the superseded fee rate, money correct, so an internal correction and no claim to the provider. The three fixed orders already show a loss, an excess and a delay, and this completes the four kinds of difference. The mis-linked pair ORD-01482 / ORD-01483 is the headline edge case for conflicting identifiers. Both full record trails are in G.
