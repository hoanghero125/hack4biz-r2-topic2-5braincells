# 04. The demo situations

Sources: section 7 of the case and the records in the data package. Worked by hand from the records on 9 December 2026, using the payout rules in [03-payout-rules.md](03-payout-rules.md).

The case fixes three orders so that all teams are compared on the same ground, and asks for a fourth of our own choice. It says teams are not expected to match a predetermined answer, so the findings below are our reading of the evidence. They must come out of the product's general logic, never from a rule written for these order numbers.

Buyer names and phone numbers are left out of this note on purpose.

## Situation 1: money at risk — ORD-00047, MCH-018

**What the case asks:** a cash-on-delivery order. Follow the carrier remittance, decide whether money is overdue, size it and propose who should act.

**Records**

| Record | What it shows |
|---|---|
| Order `ORD-00047` | Channel WEB, reference `WEB00000039`, ordered 2 Sep 2026 11:05, delivered 3 Sep 2026 15:05. GMV 411,000; customer shipping 25,000; customer payable 436,000. OMS: `cod_collected`, `unsettled` |
| Payment `PAY-000045` | Provider JNT, method COD, status `collected_by_carrier`, amount 436,000, fee 17,540 |
| Shipment `SHP-000003` | Carrier JNT, COD amount 436,000, carrier fee 17,540, expected remittance 14 Sep 2026, remittance status `pending` |
| Payout and bank | No settlement line and no bank credit for this order |
| Books | Receivable 436,000 raised, carrier fee 17,540 already booked, open receivable 418,460 |
| Contract `CTR-0211` | JNT COD: 150 bps plus a fixed 11,000; SLA 7 business days; cut-off hour 17 |

**Arithmetic**

- Carrier fee: 436,000 × 150 bps = 6,540, plus 11,000 = 17,540. It equals the fee on the shipment and on the payment.
- Contractual net: 411,000 + 25,000 − 17,540 = **418,460**.
- Expected payout date: the order was placed on 2 September, the sandbox holiday, so the base day is Thursday 3 September. Seven business days later is Monday **14 September 2026**, the same date as the shipment's expected remittance.
- Grace ends on 15 September. The cut-off, 2 December, is later, so the order is **overdue**, by 79 calendar days past the expected date.

**Finding:** the carrier collected the cash and has not remitted it. Root cause `COD_NOT_REMITTED`, loss stage "at risk", default owner `carrier_ops`. Open exposure: **VND 418,460**, the net after the carrier fee and not the full COD amount.

**Proposed action:** a claim to the carrier with the waybill, the delivery confirmation and the contract terms. The amount is below VND 1,000,000 and nothing in the books needs changing, so one named approver is required. The books are already right: the receivable is open for exactly the amount owed.

## Situation 2: customer money — ORD-00373, MCH-011

**What the case asks:** check captures and refunds. Decide whether the merchant holds money that belongs to the customer and what should happen, with approval.

**Records**

| Record | What it shows |
|---|---|
| Order `ORD-00373` | Channel WEB, reference `WEB00000297`, ordered 14 Sep 2026 11:11, delivered. GMV 999,000; merchant discount 83,000; seller basis 916,000; customer shipping 15,000; customer payable 931,000. OMS: `paid`, `settled` |
| Payment `PAY-000368` | VNPAY, QR gateway, `success`, completed 14 Sep 11:12, amount 931,000, fee 8,193 |
| Payment `PAY-000369` | VNPAY, QR gateway, `success`, completed 14 Sep 11:15, amount 931,000, fee 8,193 |
| Settlement `STL-00203` | Dated 15 Sep 2026. Four lines for this order: two sales of 931,000 and two payment fees of 8,193. Net 1,845,614 |
| Bank line `BNK-000512` | 15 Sep 2026, credit of 1,845,614, linked to the settlement |
| Refunds | None |
| Books | One receipt of 922,807 recorded; open receivable 0 |
| Contract `CTR-0121` | VNPAY: 88 bps; SLA 1 business day; cut-off hour 17 |

**Arithmetic**

- Fee: 931,000 × 88 bps = 8,192.8, rounded to 8,193. It equals each fee charged.
- Contractual net for one sale: 916,000 + 15,000 − 8,193 = **922,807**.
- Expected payout date: Monday 14 September before 17:00, plus one business day, is 15 September. The payout arrived that day, so nothing is late.
- Received: 1,845,614. Entitled: 922,807. The merchant holds **922,807 more than it is entitled to**.

**Finding:** the customer was charged twice, three minutes apart, and both captures were paid out. Root cause `DUPLICATE_CAPTURE`, loss stage "excess", default owner `payment_ops`. Open exposure: **−922,807** (negative means the merchant holds too much). The customer is owed 931,000. Returning it in full costs the merchant the 8,193 fee on the second capture unless the provider gives that fee back.

**Proposed action:** refund or void one capture, as a proposal only. This is a customer-money case, so it goes to the front of the queue. The books show one receipt while the bank received two, so a book entry is needed as well. Any change to the books requires a second named approver, even though the refund itself is below VND 1,000,000.

**Why it is general:** 15 orders in the dataset have two successful captures of the same amount. This order must be found by that evidence, like the other 14.

## Situation 3: no loss, no chase — ORD-02186, MCH-018

**What the case asks:** an order placed close to the cut-off. Show whether it is a loss or an expected delay, and what the merchant should (not) do.

**Records**

| Record | What it shows |
|---|---|
| Order `ORD-02186` | Channel WEB, reference `WEB00001753`, ordered Saturday 21 Nov 2026 18:58, delivered 22 Nov 2026 20:58. GMV 119,000; customer shipping 15,000; customer payable 134,000. OMS: `cod_collected`, `unsettled` |
| Payment `PAY-002183` | Provider GHTK, method COD, status `collected_by_carrier`, amount 134,000, fee 13,010 |
| Shipment `SHP-000136` | Carrier GHTK, COD amount 134,000, carrier fee 13,010, expected remittance 2 Dec 2026, remittance status `pending` |
| Payout and bank | None yet |
| Books | Receivable 134,000 raised, fee 13,010 booked, open receivable 120,990 |
| Contract `CTR-0210` | GHTK COD: 150 bps plus a fixed 11,000; SLA 7 business days; cut-off hour 17 |

**Arithmetic**

- Carrier fee: 134,000 × 150 bps = 2,010, plus 11,000 = 13,010.
- Contractual net: 119,000 + 15,000 − 13,010 = **120,990**.
- Expected payout date: ordered on a Saturday, so the base day is Monday 23 November. Seven business days later is Wednesday **2 December 2026**.
- Grace ends on 3 December. The cut-off, 2 December, is not later than that, so the order is **not overdue**.

**Finding:** money in transit. Root cause `IN_TRANSIT`, not an exception, open exposure 0. The 120,990 is expected, not lost.

**Proposed action:** none. Do not chase the carrier and do not record a loss. Look again after 3 December 2026.

**Why it matters:** on the surface this order looks the same as situation 1: the same merchant, a COD order, remittance `pending`, an open receivable. Only the date rule separates them. Presenting this order as a loss is one of the errors the case says materially reduces marks.

## Situation 4: bookkeeping — ORD-02095, MCH-030 (team-selected)

The case asks for a situation that shows our segment or what makes the solution different, for example conflicting identifiers, a household business or a book-versus-payout difference.

**Chosen:** ORD-02095, a household business selling on its own website, paid through MoMo. The three fixed orders show a loss, an excess and a delay. This one adds the fourth kind of difference the case names, a bookkeeping issue, on a merchant of the secondary segment (household businesses), on the own-website channel. It is decision D-14 in [06-decisions.md](06-decisions.md), and its full record trail is in section G of [08-dataset-study.md](08-dataset-study.md).

**What the records show**

- The provider's fee on the payout is VND 25,170, which is 150 bps of the amount paid. That is the contract rate in force since 15 October 2026.
- The books recorded a fee of VND 18,458, which is the superseded 110 bps rate.
- The difference, VND 6,712, sits as an open receivable. The money received is exactly what the contract provides.

**Finding:** root cause `STALE_FEE_SCHEDULE`, loss stage "accounting", default owner `merchant_finance`. Open exposure 0: no money is missing.

**Proposed action:** correct the books to the contract rate and update the fee table the books use. No claim to the provider, which charged correctly. Because the books change, two named approvers are required.

**Why it matters:** an open amount on a MoMo order after 15 October has two possible explanations, a provider overcharge or books on the old rate, and they call for opposite actions. Only the contract in force on the transaction date tells them apart. 15 orders in the dataset are in this position, and 15 others really are overcharged.

## Edge case: conflicting identifiers — ORD-01482 and ORD-01483, MCH-031

One MoMo payment of VND 1,918,000 (PAY-001484). The merchant's system links it to ORD-01482. The gateway's order reference and the payout line name ORD-01483. The payer's name matches the customer of ORD-01482. Both orders are delivered, for the same amount, to different customers.

Whichever reading is right, the bank received one payment and one delivered sale of VND 1,918,000 is unpaid. The link follows the gateway reference, as the data package says. The finding is marked as conflicting evidence and goes to human review, and no customer is to be contacted until a person confirms which order is unpaid. Eight payments in the dataset are like this, and this is the only one on the own-website channel. See section D10 of [08-dataset-study.md](08-dataset-study.md).

## The two merchant views

The case also asks for the merchant view and the channel recommendation for both demo merchants, with the VPBank alternative where section 6.3 applies.

| | MCH-018 | MCH-011 |
|---|---|---|
| Trade name | Organic Góc Bếp | Denim Dust Studio |
| Type and size | Company, small | Company, medium |
| Industry and city | Grocery, Đà Nẵng | Fashion, TP. Hồ Chí Minh |
| Bank for payouts | TPBank | Vietcombank |
| Channels | POS, WEB | WEB, SHOPEE, TIKTOK |
| Orders | 59 (WEB 32, POS 27) | 59 (WEB 28, TIKTOK 20, SHOPEE 11) |
| Payment providers used | Cash, VietQR, MoMo, ZaloPay, VNPAY, OnePay cards, bank transfer, COD through GHN, GHTK and JNT | TikTok and Shopee escrow, VietQR, MoMo, ZaloPay, VNPAY, OnePay cards, bank transfer, COD through GHN and JNT |

Both merchants bank elsewhere and collect through non-VPBank providers, so the VPBank alternative will apply to both recommendations. The measures and the recommendations themselves are still to be worked out.
