# 05. The exception landscape: a first scan

Source: one exploratory pass over all 2,400 orders on 9 December 2026.

**Superseded by [08-dataset-study.md](08-dataset-study.md)**, which classifies every order with tested rules and corrects this scan's figures (for example, held payments are sized at net, and mis-linked pairs carry exposure). This note is kept as the record of the first pass.

**Status: preliminary.** This scan was written quickly to see where differences and money sit. Its rules are a first draft, its money figures use simplified sizing, and it has been spot-checked independently but not fully re-derived (see weakness 10). Use it for orientation only. It does not replace a full investigation of each root cause, and none of its numbers should be quoted in a deliverable until they are reproduced by tested code.

The dataset seeds each kind of exception on purpose and at a higher rate than real life. These counts say nothing about how common each problem is in the market.

## How the scan worked

For each order it:

1. Found the order's payments, trusting the gateway's order reference over the OMS link.
2. Computed the contractual net and the expected payout date with the rules in [03-payout-rules.md](03-payout-rules.md), using the domestic rail for card orders whose rail could not be determined.
3. Gave each order exactly one label, testing the kinds in a fixed order and stopping at the first that fitted.
4. Added up the money attributed to the order: its settlement lines, joined by transaction id, plus any chargeback debit on the bank statement that names the order's reference.
5. Compared entitlement with money received, and looked at which records were present or missing, to name the kind of difference.

**Exposure** is positive when the merchant is short and negative when the merchant holds too much.

## Kinds of difference found

| Kind found by the scan | Closest catalogue code | Orders | Exposure (VND) |
|---|---|---:|---:|
| COD collected by the carrier, overdue | `COD_NOT_REMITTED` | 25 | 19,657,460 |
| Payment held by the provider | `PROVIDER_HOLD` | 15 | 11,567,000 |
| Successful payment, payout overdue | `SETTLEMENT_LATE` | 25 | 9,743,097 |
| Two successful captures | `DUPLICATE_CAPTURE` | 15 | −9,078,128 |
| Cancelled order, money kept, no refund | `CANCEL_NOT_REFUNDED` | 15 | −8,358,126 |
| OMS says paid, no successful payment | `FALSE_PAYMENT_SUCCESS` | 15 | 6,442,000 |
| Chargeback debit on the bank statement | `CHARGEBACK` | 15 | 4,715,000 |
| Customer paid only part | `PARTIAL_PAYMENT` | 18 | 1,894,000 |
| Payout left out the customer's shipping fee | `SHIPPING_OMITTED` | 15 | 435,000 |
| Penalty deducted in the payout | `PAYOUT_NETTING` | 15 | 425,000 |
| Fee charged above the contract | `FEE_OVERCHARGE` | 15 | 257,128 |
| Money correct, books still open | the five bookkeeping codes, not yet split | 103 | 0 |
| Transfer received, not matched to its order | `TRANSFER_UNMATCHED` | 25 | 0 |
| Refunded, books not reversed | `REFUND_NOT_SYNCED` | 20 | 0 |
| Payment linked to the wrong order | `ORDER_MAPPING_ERROR` | 16 | 0 |
| Still inside the settlement window | `IN_TRANSIT` | 219 | 0 |
| COD order not yet delivered: nothing collected, so no payout date applies | not an exception | 1 | 0 |
| No difference | `NONE` | 1,828 | 0 |
| **Total** | | **2,400** | |

Cash shortages sit outside this table because they belong to a store and a day, not to an order: 15 counted days short, VND 1,022,000 in total (`CASH_DRAWER_SHORT`).

That is 352 orders with some kind of exception, 219 in transit, 1 COD order not yet delivered and 1,828 clean.

## Where the money sits

**By channel family**

| Channel family | Orders | Exceptions | Owed to merchants (VND) | Held for customers (VND) | In transit |
|---|---:|---:|---:|---:|---:|
| Own website (WEB) | 516 | 95 (18.4%) | 23,699,450 | 7,741,046 | 44 |
| In-store (POS) | 1,171 | 156 (13.3%) | 15,873,779 | 7,212,290 | 99 |
| Marketplace (Shopee, TikTok, Lazada) | 478 | 67 (14.0%) | 14,447,706 | 2,482,918 | 45 |
| Food delivery (ShopeeFood, Grab) | 235 | 34 (14.5%) | 1,114,750 | 0 | 31 |

**By segment**

| Segment | Orders | Exceptions | Owed to merchants (VND) | Held for customers (VND) |
|---|---:|---:|---:|---:|
| Company | 1,435 | 208 (14.5%) | 36,910,606 | 14,414,491 |
| Household | 965 | 144 (14.9%) | 18,225,079 | 3,021,763 |

**By payment method**

| Method | Orders | Exceptions | Owed to merchants (VND) | Held for customers (VND) |
|---|---:|---:|---:|---:|
| COD | 146 | 25 (17.1%) | 19,657,460 | 0 |
| ESCROW | 713 | 101 (14.2%) | 15,562,456 | 2,482,918 |
| VIETQR | 323 | 40 (12.4%) | 8,084,000 | 4,655,000 |
| CARD | 269 | 46 (17.1%) | 5,716,636 | 4,538,688 |
| EWALLET | 399 | 61 (15.3%) | 2,366,194 | 3,047,725 |
| QR_GATEWAY | 165 | 30 (18.2%) | 1,471,939 | 2,711,923 |
| TRANSFER | 154 | 31 (20.1%) | 233,000 | 0 |
| CASH | 213 | 0 | 0 | 0 |
| No payment record, by the gateway reference | 18 | 18 | 2,044,000 | 0 |

## What the scan suggests

- **Unremitted COD is the largest single source of money owed to merchants**, and all COD orders are on the own-website channel.
- **The own-website channel has the highest exception rate and the most money at stake.** All three fixed demo orders belong to it.
- **Households and companies have almost the same exception rate**, so the data does not point to one segment over the other.
- **Customer money is material.** About VND 17.4 million of net receipts sits with merchants from duplicate captures and unrefunded cancellations.
- **Most orders are fine.** Roughly three in four have no difference, and another 219 are only waiting inside their window. A product that flags those 219 as losses fails the case.

## Known weaknesses of this scan

1. **Sizing is simplified.** Held payments and "paid with no money" orders are sized at the full customer-payable amount, not at the contractual net.
2. **The bookkeeping exceptions are not split.** The 103 "books still open" orders mix unbooked fees, the outdated MoMo fee schedule, unbooked commission, unbooked withholding and unbooked platform subsidy.
3. **Penalties are not tested against delivery times.** `PAYOUT_NETTING` applies only when the order was delivered on time. The scan flags every penalty line.
4. **Unreferenced transfers are matched by amount only.** A sound match would also use the date and the payer.
5. **Cash is not attributed to orders.** The package suggests assigning a day's shortage to that day's largest cash order.
6. **Mis-linked payments count two orders each**: the order the payment was wrongly attached to and the order it truly belongs to. The 16 orders come from 8 payments.
7. **One label per order.** Each order gets the first kind that fits, in a fixed order, so a second problem on the same order is hidden. Mis-linked payments are tested first, which gives the 8 orders on the OMS side of a mis-link an exposure of 0. Held payments are tested before "OMS says paid"; without that order of tests, 38 orders would count as paid with no successful payment, not 15.
8. **Cancelled orders are sized at the net the merchant received** (8,358,126), not at what the customers paid (8,761,000). The "held for customers" figures therefore understate what customers are owed.
9. **Two links rely on description text.** Chargebacks are tied to orders through the order reference in the bank statement's description, and non-sales credits are recognised by their description. The case gives no credit to rules keyed to description wording, so the product must find structured evidence for both and must not inherit this.
10. **The "owed" and "held" totals have been spot-checked, not fully re-derived.** An independent check on 9 December 2026 reproduced twelve of the kinds above and found one mislabelled order: a COD order placed on the cut-off day and not yet delivered had been counted as VND 799,000 owed. It is corrected in this version. The 103 "books still open" orders were not independently re-derived.
