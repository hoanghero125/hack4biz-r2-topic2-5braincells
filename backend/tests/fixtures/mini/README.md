# Mini data set

A small invented data set in the data package's schema, for tests that must run without the
organisers' data. Everything here is made up: three merchants (`MCH-A` a household business,
`MCH-B` a VAT-registered company, `MCH-C` a company), their contracts, orders, payments,
payouts, bank lines and books. No personal data: names, phones, addresses and account numbers
are empty, and the few free-text cells hold neutral words. Nothing is copied from the
package.

The files are written by `backend/tests/core/mini_scenarios.py` (run
`python -m tests.core.mini_scenarios` from `backend/`) and a test checks that the files here
equal its output, so this README and the data cannot drift apart. The expected result of every
order was worked out by hand with the package's rounding rule: a percentage is
`(amount * bps + 5000) // 10000`. The cut-off is the end of 2 December 2026 (a Wednesday), the
grace is one business day, 2 September is the one holiday.

Net = seller basis + platform subsidy + customer shipping - payment fee - commission -
withholding - merchant shipping. Exposure = net (the entitlement) - money received. While
the cut-off is inside the window, money still due is held at 0; money received above the
net shows at once as a negative exposure.

## Orders

| Tag | Order | Purpose | Primary | Findings | Type | Exposure | Arithmetic |
|---|---|---|---|---|---|---:|---|
| `matched_plain` | ORD-0001 | paid at the contractual net, books agree | NONE | - | NONE | 0 | VietQR fee 0: net 200,000 = payout 200,000 |
| `matched_padded_reference` | ORD-0002 | order reference padded with spaces in the order file: trimmed, still matches | NONE | - | NONE | 0 |  |
| `matched_marketplace_with_subsidy` | ORD-0003 | ESCROW payment whose fee_vnd is the sum of all deductions: not an overcharge; its batch carries a period cost that belongs to no order | NONE | - | NONE | 0 | basis 280,000 + subsidy 30,000 - fee 3,750 - commission 22,400 - withholding 4,200 - shipping 15,000 = 264,650 |
| `matched_fee_line_equals_withholding_line` | ORD-0004 | fee line 3,000 equals the withholding line 3,000 and both are booked | NONE | - | NONE | 0 | 200,000 - fee 3,000 - commission 16,000 - withholding 3,000 = 178,000 |
| `matched_row_ends_on_capture_day` | ORD-0005 | MoMo captured on 14 October: the row that ends that day (110 bps) applies | NONE | - | NONE | 0 | 300,000 x 110 bps = 3,300; net 296,700 |
| `matched_row_starts_on_capture_day` | ORD-0006 | MoMo captured on 15 October: the new row (150 bps) applies | NONE | - | NONE | 0 | 300,000 x 150 bps = 4,500; net 295,500 |
| `matched_paid_inside_window` | ORD-0007 | captured 30 November, paid 1 December | NONE | - | NONE | 0 | 120,000 x 88 bps = 1,056; net 118,944 |
| `duplicate_capture` | ORD-0008 | two captures of one order, both paid out | DUPLICATE_CAPTURE | DUPLICATE_CAPTURE | EXCESS | -297,360 | 300,000 x 88 bps = 2,640; net 297,360; received 2 x 297,360 = 594,720; exposure 297,360 - 594,720 = -297,360 |
| `stale_fee_schedule` | ORD-0009 | books carry the superseded 110 bps fee | STALE_FEE_SCHEDULE | STALE_FEE_SCHEDULE | BOOKKEEPING | 0 | 400,000 x 150 bps = 6,000 charged; x 110 bps = 4,400 booked; open receivable 1,600 |
| `fee_not_accrued` | ORD-0010 | fee line 2,200 equals the contract fee, booked fee is 0 | FEE_NOT_ACCRUED | FEE_NOT_ACCRUED | BOOKKEEPING | 0 | 250,000 x 88 bps = 2,200; open receivable 2,200 |
| `refund_not_synced` | ORD-0011 | returned, refunded in full, revenue and receipt still booked | REFUND_NOT_SYNCED | REFUND_NOT_SYNCED | BOOKKEEPING | 0 | net 120,000 - refund 120,000 = 0; payout 120,000 - 120,000 = 0 |
| `refund_on_a_delivered_order` | ORD-0012 | a completed refund row on a delivered order: no clean shape, a person decides | CAUSE_PENDING | - | BOOKKEEPING | 0 | net 60,000 (VietQR fee 0); the refund is deducted only on a returned order; money right, no clean shape |
| `partial_payment` | ORD-0013 | customer paid 140,000 of 200,000 | PARTIAL_PAYMENT | PARTIAL_PAYMENT | LOSS | 60,000 | net on the full payable 200,000 (VietQR fee 0) - received 140,000 |
| `provider_hold` | ORD-0014 | held payment long past its projected date | PROVIDER_HOLD | PROVIDER_HOLD | LOSS | 178,020 | 180,000 x 110 bps = 1,980; projected net 178,020; expected 9 Sep, grace 10 Sep, cut-off 2 Dec |
| `held_inside_window` | ORD-0015 | held since 30 November: expected 1 December, grace 2 December | IN_TRANSIT | IN_TRANSIT | DELAY | 0 | 220,000 x 88 bps = 1,936; projected net 218,064 |
| `cancel_not_refunded` | ORD-0016 | cancelled after payment, no refund | CANCEL_NOT_REFUNDED | CANCEL_NOT_REFUNDED | EXCESS | -148,680 | 150,000 x 88 bps = 1,320; received 148,680; exposure 0 - 148,680 |
| `cancelled_and_captured_twice` | ORD-0017 | two problems: both findings, sized once | DUPLICATE_CAPTURE | DUPLICATE_CAPTURE, CANCEL_NOT_REFUNDED | EXCESS | -396,480 | 200,000 x 88 bps = 1,760; one payout 198,240; two payouts 396,480; cancelled so entitlement 0; exposure -396,480 (not -198,240) |
| `withholding_not_accrued` | ORD-0018 | withholding line 3,000 paid, never booked (the fee line is also 3,000) | WITHHOLDING_NOT_ACCRUED | WITHHOLDING_NOT_ACCRUED | BOOKKEEPING | 0 | 200,000 x 150 bps = 3,000; open receivable 3,000 |
| `payout_netting` | ORD-0019 | penalty 15,000 on an order delivered 20 minutes early | PAYOUT_NETTING | PAYOUT_NETTING | LOSS | 15,000 | 250,000 - fee 3,750 - commission 20,000 - withholding 3,750 = 222,500; payout 222,500 - 15,000 = 207,500 |
| `penalty_on_a_late_delivery` | ORD-0020 | the same penalty on a delivery two hours late: an explained deduction, not an exception | NONE | - | NONE | 0 | delivered 13:00, promised 11:00; entitlement is reduced by the contractual penalty, so 222,500 - 15,000 - 207,500 = 0 |
| `late_delivery_without_penalty` | ORD-0021 | late marketplace delivery, no penalty line | NONE | - | NONE | 0 | 100,000 - fee 1,500 - commission 8,000 - withholding 1,500 = 89,000 |
| `cash_day_other_order_1` | ORD-0022 | cash order of a short day, not the largest | NONE | - | NONE | 0 |  |
| `cash_day_other_order_2` | ORD-0023 | tie on payable: not the larger order id | NONE | - | NONE | 0 |  |
| `cash_drawer_short` | ORD-0024 | the day's shortage sits on the largest payable, ties to the largest order id | CASH_DRAWER_SHORT | CASH_DRAWER_SHORT | LOSS | 30,000 | expected 80,000 + 120,000 + 120,000 = 320,000; counted 290,000; shortage 30,000 |
| `cash_exact_day_1` | ORD-0025 | cash day with variance 0 | NONE | - | NONE | 0 |  |
| `cash_exact_day_2` | ORD-0026 | cash day with variance 0 | NONE | - | NONE | 0 |  |
| `matched_with_vat` | ORD-0027 | VAT merchant: revenue + VAT = invoice (50,000 VAT) | NONE | - | NONE | 0 | 550,000 x 88 bps = 4,840; net 545,160; VAT 550,000 x 1000 / 11000 = 50,000 |
| `in_transit` | ORD-0028 | captured 1 December: expected 2 December | IN_TRANSIT | IN_TRANSIT | DELAY | 0 | 160,000 x 88 bps rounded half up; net 158,592 |
| `inside_window_by_the_grace_day` | ORD-0029 | expected 1 December, inside only through the grace day | IN_TRANSIT | IN_TRANSIT | DELAY | 0 | 90,000 x 88 bps rounded half up; net 89,208 |
| `in_transit_capture_at_cutoff_hour` | ORD-0030 | Friday 27 November at exactly 17:00: base day moves to Monday, expected 1 December | IN_TRANSIT | IN_TRANSIT | DELAY | 0 | 100,000 x 88 bps rounded half up; net 99,120 |
| `in_transit_captured_on_a_weekend` | ORD-0031 | Saturday 28 November: base day moves to Monday, expected 1 December | IN_TRANSIT | IN_TRANSIT | DELAY | 0 | 100,000 x 88 bps rounded half up; net 99,120 |
| `settlement_late_one_second_before_cutoff_hour` | ORD-0032 | Friday 27 November at 16:59:59: expected 30 November, grace 1 December, overdue on 2 December | SETTLEMENT_LATE | SETTLEMENT_LATE | LOSS | 99,120 | 100,000 x 88 bps = 880; net 99,120 |
| `settlement_late` | ORD-0033 | captured 8 September, never paid out | SETTLEMENT_LATE | SETTLEMENT_LATE | LOSS | 356,832 | 360,000 x 88 bps = 3,168; net 356,832 |
| `matched_across_the_holiday` | ORD-0034 | Tuesday 1 September 17:30: after the cut-off hour, 2 September is a holiday, base day 3 September, expected 4 September | NONE | - | NONE | 0 |  |
| `matched_captured_on_a_saturday` | ORD-0035 | Saturday 5 September: base day Monday 7, expected Tuesday 8 | NONE | - | NONE | 0 |  |
| `mapping_oms_linked_order` | ORD-0036 | the payment's OMS link names this order, its gateway reference names the other | ORDER_MAPPING_ERROR | ORDER_MAPPING_ERROR | LOSS | 150,000 | no capture by reference, OMS paid: entitlement = payable 150,000; received 0; exposure 150,000 provisionally here |
| `mapping_gateway_named_order` | ORD-0037 | the gateway reference and the payout line name this order | ORDER_MAPPING_ERROR | ORDER_MAPPING_ERROR | BOOKKEEPING | 0 | net 150,000 (VietQR fee 0) = payout 150,000; exposure 0 |
| `fee_overcharge` | ORD-0038 | fee line 9,400 against a contract fee of 4,400 | FEE_OVERCHARGE | FEE_OVERCHARGE | LOSS | 5,000 | 500,000 x 88 bps = 4,400; net 495,600; payout 500,000 - 9,400 = 490,600; exposure 5,000 |
| `shipping_omitted` | ORD-0039 | sale line 300,000 on a payable of 330,000 | SHIPPING_OMITTED | SHIPPING_OMITTED | LOSS | 30,000 | 330,000 x 88 bps = 2,904; net 300,000 + 30,000 - 2,904 = 327,096; payout 300,000 - 2,904 = 297,096 |
| `commission_not_accrued` | ORD-0040 | commission line 47,500 paid, never booked | COMMISSION_NOT_ACCRUED | COMMISSION_NOT_ACCRUED | BOOKKEEPING | 0 | 500,000 x 200 bps = 10,000 fee; x 950 bps = 47,500 commission; net 442,500 |
| `false_payment_success_no_payment` | ORD-0041 | OMS paid, no payment row, books show money | FALSE_PAYMENT_SUCCESS | FALSE_PAYMENT_SUCCESS | LOSS | 130,000 | entitlement = customer payable 130,000; received 0 |
| `false_payment_success_failed_only` | ORD-0042 | OMS paid, only a failed payment | FALSE_PAYMENT_SUCCESS | FALSE_PAYMENT_SUCCESS | LOSS | 90,000 |  |
| `cod_not_remitted` | ORD-0043 | collected by the carrier, delivered, never remitted | COD_NOT_REMITTED | COD_NOT_REMITTED | LOSS | 383,000 | 400,000 x 150 bps = 6,000 + 11,000 = 17,000; net 383,000; clock = order time 8 Sep, 7 business days = 17 Sep, grace 18 Sep |
| `matched_cod_remitted` | ORD-0044 | carrier remitted: payout equals the contractual net | NONE | - | NONE | 0 | 300,000 x 150 bps = 4,500 + 11,000 = 15,500; net 284,500 |
| `cod_undelivered_pending` | ORD-0045 | undelivered COD with a pending payment: nothing collected, no date | IN_TRANSIT | IN_TRANSIT | DELAY | 0 |  |
| `chargeback` | ORD-0046 | acquirer debit of payable + 100,000, tied by structure; the text names the same order | CHARGEBACK | CHARGEBACK | LOSS | 350,000 | 250,000 x 176 bps = 4,400; net 245,600; debit -350,000 = payable 250,000 + 100,000; received 245,600 - 350,000 = -104,400; exposure 350,000 |
| `matched_international_rail` | ORD-0047 | card fee 5,500 equals the international row | NONE | - | NONE | 0 | 200,000 x 275 bps = 5,500; net 194,500; no assumption |
| `fee_overcharge_assumed_card_rail` | ORD-0048 | charged 4,500 matches neither card row: domestic row assumed | FEE_OVERCHARGE | FEE_OVERCHARGE | LOSS | 980 | 200,000 x 176 bps = 3,520 (x 275 bps = 5,500); net 196,480; payout 195,500; exposure 980, resting on the assumed domestic rail |
| `platform_subsidy_missing` | ORD-0049 | invoice omits the platform subsidy, 3387 holds it | PLATFORM_SUBSIDY_MISSING | PLATFORM_SUBSIDY_MISSING | BOOKKEEPING | 0 | payable 360,000: fee 5,400; commission 400,000 x 800 bps = 32,000; net 400,000 + 40,000 - 5,400 - 32,000 = 402,600 |
| `fee_overcharge_and_subsidy_missing` | ORD-0050 | a money cause and a book-only gap on one order: both findings kept | FEE_OVERCHARGE | FEE_OVERCHARGE, PLATFORM_SUBSIDY_MISSING | LOSS | 3,000 | payable 280,000: fee 4,200, commission 24,000; net 300,000 + 20,000 - 4,200 - 24,000 = 291,800; payout 320,000 - 7,200 - 24,000 = 288,800; exposure 3,000 |
| `transfer_unmatched` | ORD-0051 | a pending transfer whose credit reached the bank unapplied | TRANSFER_UNMATCHED | TRANSFER_UNMATCHED | BOOKKEEPING | 0 | credit 200,000 on 10 Sep, 1 day after initiation, one candidate each way; money received 200,000 = payable; exposure 0 |
| `interest_equal_to_an_open_transfer` | ORD-0052 | an interest credit of the same amount is not a customer transfer: the order is still unmatched past the window | CAUSE_PENDING | - | LOSS | 150,000 | no customer credit; exposure = payable 150,000, no catalogue code |
| `transfer_with_two_candidate_credits` | ORD-0053 | two credits of the payable inside the window: no match, a person decides | CAUSE_PENDING | - | LOSS | 175,000 | two candidates: no match; exposure = payable 175,000 |
| `transfer_pending_inside_window` | ORD-0054 | pending transfer initiated 1 December | IN_TRANSIT | IN_TRANSIT | DELAY | 0 |  |
| `matched_order_named_by_an_untied_debit` | ORD-0055 | named in the text of a debit that no card payment fits: nothing is classified from the text | NONE | - | NONE | 0 | 80,000 x 88 bps = 704; net 79,296 |

One order per catalogue code: every code of the catalogue is the primary of at least one order
above, and `NONE` is the primary of the matched ones.

## Merchant level (never spread over orders)

| Kind | Lines | Amount | Source |
|---|---:|---:|---|
| PERIOD_COST_ADJUSTMENT | 1 | -50,000 | one advertising-style line with no order reference in a SHOPEE batch of merchant A |
| BANK_INTEREST | 7 | 435,000 | 3 merchants x (40,000 + 55,000) = 285,000, plus the 150,000 credit equal to an open transfer order = 435,000 |
| BANK_FEE | 3 | -33,000 | 3 x -11,000 |
| OWNER_TOPUP | 1 | 5,000,000 | one credit from the account holder's own name, merchant B |
| UNEXPLAINED | 3 | -427,000 | two customer credits that match no order (175,000 each) and one debit of -777,000 that no card payment fits: 350,000 - 777,000 |

## Bank lines

Payout credits and one payout debit (the refund batch) link to a payout by reference. Besides
them: 7 interest credits, 3 account fees, 1 owner top-up, 1 customer transfer that matches
its order, 2 customer credits that do not (two candidates for one order), 1 acquirer debit
tied to its order (350,000 = 250,000 + 100,000, text naming the same order) and 1 acquirer
debit that no card payment fits whose text names another order.

Not in the fixture on purpose: an order whose books or links cannot be read, personal data.
