# 03. Payout rules

Sources: Appendix A of the case (binding), `reference/merchant_provider_contracts.csv` (binding), `docs/reconciliation-rules.md` in the data package (guidance), and `practice_set/practice_t2_payouts.csv`. Last checked: 9 December 2026.

**Status: verified against the practice set.** The reading below reproduces the contractual net amount and the expected payout date for all 50 practice orders. One point, the card rail fallback, follows Appendix A where the practice set shows a blank; it is marked below.

## The binding rules (Appendix A)

- **Reference cut-off:** the end of 2 December 2026 (23:59:59, Vietnam time).
- **Business days:** Monday to Friday, except 2 September 2026.
- **Contract terms** apply by effective date.
- **Seller basis** = list price (`gmv_vnd`) − merchant discount (`discount_merchant_vnd`).
- **Contractual net** = seller basis + platform subsidy + customer shipping − processing fee − commission − payout deduction − merchant shipping.
- **Processing fee** = `percent_bps` and, for marketplaces, `payment_fee_bps` of the amount the customer paid, plus `fixed_fee_vnd`.
- **Commission and payout deductions** (`withholding_bps`) apply to the seller basis.
- **Withholding:** `withholding_bps = 150` for household sellers on marketplaces is a sandbox contract term, not a statutory tax rate.
- **Rounding:** fees are rounded to the nearest VND.
- **Card rail:** where a provider has a domestic and an international rail, use the rail whose fee equals a fee actually charged (payout line or payment record); otherwise use the domestic rail.
- **Expected payout date:** start from the transaction time. If it is at or after the contract's `cutoff_hour`, or not on a business day, move to the next business day. Then add `sla_business_days` business days. For COD, start from the order time and use a seven-business-day SLA.
- **No date applies** when there is no successful capture or carrier-confirmed COD collection.
- **Overdue:** an order is overdue when the cut-off date is later than the expected payout date plus one business day of grace.
- **COD claims** pursue the net after the carrier fee.

## Our reading, with the evidence for each choice

| Question the rules leave open | Our reading | Evidence |
|---|---|---|
| Which payments belong to an order? | Those whose `provider_order_ref` equals the order's `channel_order_ref` after trimming whitespace. The gateway reference wins over `payments.order_id` | Joining on `payments.order_id` scores 48 of 50: ORD-00409 and ORD-01483 come out blank because their payments are linked to other orders in the OMS |
| Which capture, when an order has two? | The earliest successful one | Three practice orders have two captures (ORD-00465, ORD-00873, ORD-01488); the choice does not change their reference values |
| What counts as a successful capture? | A payment with status `success`, or `collected_by_carrier` for COD | The practice set leaves net and date blank for orders whose only payment is `partial`, `held`, `pending` or `failed`. Counting `partial` and `held` as captures scored 46 of 50; excluding them scored 50 of 50 |
| What is "the amount the customer paid"? | `sales_orders.customer_payable_vnd` | Reproduces every practice net and the fee in the package's worked examples |
| How is a percentage fee rounded? | `(amount × bps + 5000) // 10000`, which is round half up | Given in the package's reconciliation rules and consistent with "nearest VND" in the case |
| Which timestamp starts the clock? | The payment's `completed_at`, falling back to `initiated_at`; for COD, the order's `order_time` | Reproduces every practice date. The COD rule also reproduces `expected_remit_date` for all 146 COD shipments |
| Which contract row applies? | The row for that merchant and provider that is in force on the transaction date | Needed for MOMO, whose fee changes on 15 October 2026 |
| Which card rail? | The ONEPAY row whose computed fee equals a fee actually charged. If neither matches, the domestic rail, with the result labelled as an assumption | Appendix A states the fallback. The practice set instead leaves the net blank, but still gives a date, for such an order (ORD-00223). See "What the reference does not cover" |
| Which fees apply to which base? | `percent_bps` and `payment_fee_bps` on the customer-paid amount; `commission_bps` and `withholding_bps` on the seller basis | Appendix A, confirmed by the practice set |

### Formulas

```text
seller_basis      = gmv − discount_merchant
customer_payable  = seller_basis − discount_platform + shipping_customer
pct(amount, bps)  = (amount × bps + 5000) // 10000

processing_fee    = pct(customer_payable, percent_bps)
                  + pct(customer_payable, payment_fee_bps)
                  + fixed_fee_vnd
commission        = pct(seller_basis, commission_bps)
payout_deduction  = pct(seller_basis, withholding_bps)

contractual_net   = seller_basis + discount_platform + shipping_customer
                  − processing_fee − commission − payout_deduction − shipping_merchant
```

`discount_platform` is money the platform gives the seller. The customer pays less, but the seller is still entitled to it.

### The date rule, step by step

1. Take the transaction time: payment completion, or order time for COD.
2. If that day is not a business day, or the hour is at or after `cutoff_hour`, move to the next business day. This is the base day.
3. Add `sla_business_days` business days to the base day. This is the expected payout date.
4. Add one more business day for grace. The order is overdue only if the cut-off date, 2 December 2026, is later than that day.

Because of step 4, an order whose expected payout date is 1 or 2 December 2026 is still inside its window at the cut-off.

## Worked examples

**A marketplace order** (the package's SAMPLE-12, Shopee):

- GMV 304,000; merchant discount 0; platform subsidy 30,000; customer payable 274,000.
- Payment fee: 274,000 × 150 bps = 4,110. Commission: 304,000 × 850 bps = 25,840.
- Contractual net = 304,000 + 30,000 − 4,110 − 25,840 = **304,050**.

**A COD order** (the package's SAMPLE-08):

- GMV 387,000; merchant discount 31,000; customer shipping 35,000; customer payable 391,000.
- Carrier fee: 391,000 × 150 bps = 5,865, plus the fixed 11,000 = 16,865.
- Contractual net = 356,000 + 35,000 − 16,865 = **374,135**.

**A date that crosses the holiday** (ORD-00047, see [04-demo-situations.md](04-demo-situations.md)):

- Ordered on Wednesday 2 September 2026, the sandbox holiday, so the base day is Thursday 3 September.
- Seven business days later is Monday 14 September. With grace, the order is overdue from 16 September.

## What the reference does not cover

1. **Held and partial payments.** The practice set gives them no contractual net and no date, because there is no successful capture. The root-cause catalogue still expects them to be judged: `PROVIDER_HOLD` is "held and past grace", and `PARTIAL_PAYMENT` sizes the unpaid remainder. The package's rules say an internal projected schedule may be used to assess held transactions. **The product needs its own documented rule here, labelled as ours and kept apart from the contractual figures.**
2. **Card orders whose rail cannot be determined.** Four orders are in this position: ORD-00223, ORD-01267, ORD-01475 and ORD-02156. The fee charged on each matches neither rail. Appendix A says to fall back to the domestic rail, and the package's rules agree, adding that the result must be labelled as an assumption. The practice set leaves the contractual net blank for such an order. **Appendix A is binding and outranks the package, so the product computes a domestic-rail net for these orders and labels it as an assumption.** When scoring against the practice set, an assumed-rail net is compared as blank. The difference between the two sources is worth raising in the official Q&A channel.
3. **Cancelled and returned orders.** The formulas give what a completed sale earns. What the merchant is entitled to keep after a cancellation or a return is a judgement in the Evaluate step, not part of the Forecast arithmetic.

## How to re-verify

For each order in `practice_set/practice_t2_payouts.csv`, compute the contractual net and the expected payout date with the reading above, tying payments to orders by the gateway reference, and compare. A blank reference value must come out blank, counting an assumed-rail card net as blank. The target is 50 of 50 on both columns.

Any change to this logic should be re-run against the practice set before it is trusted.
