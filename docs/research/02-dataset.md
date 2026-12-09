# 02. The dataset

Source: the data package under `assignment/dataset/ai-merchant-revenue-assurance/`. Last checked: 9 December 2026. Counts below were computed from the CSV files and match `data/_manifest.json`.

## At a glance

- 40 synthetic merchants: 24 companies and 16 household businesses.
- 2,400 orders placed between 1 September and 2 December 2026. Each order is one order-to-cash case.
- Reference cut-off for every finding: the end of 2 December 2026, `Asia/Ho_Chi_Minh`.
- Money is whole VND. Timestamps carry `+07:00`. An empty value means null.
- Exceptions are deliberately more frequent than in real life, so rates in this data are not production probabilities.
- The CSV files and `data/revenue_assurance.sqlite` hold the same tables.

## Tables

### Source systems (`data/`)

| File | Rows | What it is | Notes |
|---|---:|---|---|
| `merchants.csv` | 40 | Merchant profiles | `business_type` is `company` or `household`; `channels` is a `\|`-separated list |
| `sales_orders.csv` | 2,400 | The order book from the OMS or POS | The `oms_*` status and amount columns are what the merchant's system believes and can be wrong |
| `order_lines.csv` | 3,970 | Order lines | Line amounts sum to `gmv_vnd` |
| `payments.csv` | 2,397 | Payment gateway, COD and transfer log | `order_id` is the OMS link and can be wrong; `provider_order_ref` is the gateway's own reference |
| `refunds.csv` | 20 | Refunds confirmed by the gateway | All 20 are `completed`, reason `CUSTOMER_RETURN` |
| `cod_shipments.csv` | 146 | Carrier waybills for COD orders on the website channel | Carries `expected_remit_date`, `remittance_status` and `remitted_at` |
| `settlements.csv` | 1,695 | Payout batches per merchant, provider and day | All have status `paid` |
| `settlement_lines.csv` | 4,668 | Lines inside each payout | No internal `order_id`; joins by reference |
| `bank_statement.csv` | 2,019 | Bank statement lines | Not every credit is sales revenue |
| `bank_accounts.csv` | 40 | Opening balances at 31 August 2026 | |
| `gl_journal.csv` | 15,969 | General ledger entries the merchant posted | Balanced per `journal_id`; can still disagree with the bank |
| `ar_subledger.csv` | 2,400 | Receivable sub-ledger per order, derived from the journal | Shows fees, commission, withholding and cash already booked, and `open_ar_vnd` |
| `cash_drawer_daily.csv` | 202 | End-of-day cash counts | Negative `variance_vnd` means a shortage |
| `ops_tickets.csv` | 226 | Manual review tickets | Routine checks, not answers. See "Traps" |

### Reference (`reference/`)

| File | Rows | What it is |
|---|---:|---|
| `merchant_provider_contracts.csv` | 465 | Fee and settlement terms per merchant and provider, with effective dates. The only source for correct fees |
| `sla_policies.csv` | 15 | SLA business days, cut-off hour and grace per provider and method. Grace is 1 business day everywhere |
| `chart_of_accounts.csv` | 11 | The reduced chart of accounts used in the books |
| `root_causes.csv` | 22 | The root-cause catalogue: code, whether it opens a case, loss stage, default owner, definition and default action |

### Other

- `practice_set/practice_t2_payouts.csv`: 50 orders with reference contractual net amounts and expected payout dates. It excludes the three fixed demo orders.
- `samples/worked_examples.md`: 21 worked examples, one per root-cause code except `ORDER_MAPPING_ERROR`. They were generated separately and are not among the 2,400 orders.
- `docs/vpbank-merchant-services-snapshot.md`: the organisers' summary of VPBank's public acceptance products, read on 7 December 2026. It has no fees, settlement times or reconciliation-data details.

## How the tables join

| From | To | Key |
|---|---|---|
| `settlements.bank_reference` | `bank_statement.end_to_end_id` | Payout to its bank credit. All 1,695 settlements find their statement line |
| `settlement_lines.provider_txn_id` | `payments.provider_txn_id` | Payout line to payment. 4,644 of 4,668 lines join |
| `settlement_lines.channel_order_ref` | `sales_orders.channel_order_ref` | Payout line to order, after trimming whitespace from the order's reference |
| `payments.provider_order_ref` | `sales_orders.channel_order_ref` | Payment to the order the gateway says it belongs to |
| `payments.order_id` | `sales_orders.order_id` | Payment to the order the OMS says it belongs to. Less reliable than the gateway reference |
| `refunds.payment_id` | `payments.payment_id` | Refund to its original payment |
| `cod_shipments.order_id`, `gl_journal.order_id`, `ar_subledger.order_id`, `ops_tickets.order_id` | `sales_orders.order_id` | Direct |
| `cash_drawer_daily` (`merchant_id`, `business_date`) | `CASH` payments of the same merchant and day | Cash has no payout |

When `payments.order_id` and `payments.provider_order_ref` point at different orders, the data package says to trust the gateway reference, and we follow that for the link. The evidence is not one-sided, though: on all 8 such payments the payer's name matches the customer of the order the OMS chose. See section D10 of [08-dataset-study.md](08-dataset-study.md).

## Values worth knowing

**Orders by channel** (`channel_code`): POS 1,171; WEB 516; SHOPEE 197; TIKTOK 168; SFOOD 122; GRAB 113; LAZADA 113.

**Fulfilment status:** delivered 2,338; in_transit 27; returned 20; cancelled 15.

**Payments by method:** ESCROW 713 (marketplaces and food delivery); EWALLET 402; VIETQR 329; CARD 269; CASH 213; QR_GATEWAY 171; TRANSFER 154; COD 146.

**Payments by status:** success 2,296; collected_by_carrier 37; pending 26; partial 18; held 15; failed 5.

**Channel, provider and method combinations**

| Channel | Provider (method) |
|---|---|
| POS | CASH, VIETQR, MOMO (EWALLET), ZALOPAY (EWALLET), VNPAY (QR_GATEWAY), ONEPAY (CARD), BANK_TRANSFER (TRANSFER) |
| WEB | VIETQR, MOMO, ZALOPAY, VNPAY, ONEPAY, BANK_TRANSFER, and COD through GHN, GHTK or JNT |
| SHOPEE, TIKTOK, LAZADA | The marketplace itself (ESCROW) |
| SFOOD, GRAB | SHOPEEFOOD, GRABFOOD (ESCROW) |

**Settlement line types:** sale 1,869; payment_fee 1,263; commission 619; withholding 299; shipping_fee 280; platform_subsidy 279; adjustment 24; refund 20; penalty 15.

**Bank statement:** 2,019 lines, of which 1,695 are payouts carrying an `end_to_end_id`. The other 324 are: deposit interest 160; account service fees 120; customer transfers with no payout link 25; chargeback debits 15; working-capital top-ups 4.

**COD:** 146 shipments, 108 remitted and 38 pending at the cut-off. Of the 38 pending, 25 are overdue under Appendix A, 12 are still inside their window, and 1 has not been delivered yet. None of the 108 remitted shipments was remitted after its expected date.

**Cash:** 202 counted days, 15 with a shortage, totalling VND 1,022,000. No day shows an overage.

## Contract terms in the file

| Rail | Percent fee | Fixed fee | Commission | Marketplace payment fee | Withholding | SLA (business days) | Cut-off hour |
|---|---|---|---|---|---|---|---|
| CASH | 0 | 0 | 0 | 0 | 0 | 0 | 24 |
| TRANSFER | 0 | 0 | 0 | 0 | 0 | 0 | 15 |
| VIETQR | 0 | 0 | 0 | 0 | 0 | 1 | 17 |
| VNPAY | 88 bps | 0 | 0 | 0 | 0 | 1 | 17 |
| MOMO | 110 bps to 14 Oct 2026, 150 bps from 15 Oct 2026 | 0 | 0 | 0 | 0 | 1 | 17 |
| ZALOPAY | 120 bps | 0 | 0 | 0 | 0 | 1 | 17 |
| CARD_DOM (ONEPAY) | 176 bps | 0 | 0 | 0 | 0 | 2 | 17 |
| CARD_INT (ONEPAY) | 275 bps | 0 | 0 | 0 | 0 | 2 | 17 |
| COD (GHN, GHTK, JNT) | 150 bps | VND 11,000 | 0 | 0 | 0 | 7 | 17 |
| SHOPEE | 0 | 0 | 450 to 850 bps | 150 bps | 0 or 150 bps | 2 | 17 |
| TIKTOK | 0 | 0 | 700 to 1,000 bps | 200 bps | 0 or 150 bps | 3 | 17 |
| LAZADA | 0 | 0 | 500 to 850 bps | 150 bps | 0 or 150 bps | 2 | 17 |
| SFOOD | 0 | 0 | 1,950 to 2,050 bps | 0 | 0 or 150 bps | 1 | 17 |
| GRAB | 0 | 0 | 2,450 to 2,550 bps | 0 | 0 or 150 bps | 7 | 17 |

- Marketplace and food-delivery commission differs per merchant, so the rate must always be read from that merchant's contract row.
- MOMO is the only rail whose terms change during the period. Pick the row in force on the transaction date.
- ONEPAY has two rows per merchant, domestic and international. See the card rail rule in [03-payout-rules.md](03-payout-rules.md).
- Withholding is 150 bps for household sellers and 0 for companies, on every marketplace and food-delivery rail.
- These are sandbox terms. The 150 bps withholding is a simulated contract term, not a statutory tax rate.

## Traps found in the data

1. **Order references with stray whitespace.** 12 orders have leading or trailing spaces in `channel_order_ref`. Trim before joining.
2. **Payments linked to the wrong order.** 8 payments carry a `provider_order_ref` that points at a different order than their `order_id`. Trust the gateway reference.
3. **Orders with no payment row.** Going by the OMS link (`payments.order_id`), 18 orders have none: 10 that the OMS marks as paid and settled, and 8 that it marks as unpaid. The 8 "unpaid" ones are exactly the true owners of the 8 mis-linked payments in point 2. Going by the gateway reference instead, there are also 18, but a different set: the same 10, plus the 8 orders that the mis-linked payments were wrongly attached to.
4. **Two successful captures for one order.** 15 orders have two `success` payments of the same amount.
5. **`payments.net_vnd` is not always amount minus fee.** On marketplace and food-delivery (ESCROW) rows it is seller basis plus platform subsidy minus `fee_vnd`. That equals amount minus fee only when there is no platform subsidy, so 315 ESCROW rows differ, despite the data dictionary. With the 5 `failed` payments, whose net is 0, the column differs from amount minus fee on 320 rows in all. Compute the net from the contract instead of reading this column.
6. **`payments.fee_vnd` on ESCROW rows** is the total the platform shows as deducted: payment fee, commission, withholding and merchant-paid shipping together. This holds on all 705 successful ESCROW rows.
7. **Adjustment lines with no order.** 24 settlement lines of type `adjustment` have no order reference and no transaction id. They are period costs such as advertising and must not be spread over the orders in the same batch.
8. **Non-sales bank credits.** Interest, account fees and working-capital top-ups are on the statement. They are not sales, and the case asks for them to be recorded and classified, not dropped.
9. **Customer transfers with no order reference.** 25 bank credits have no payout link and a description that is only a payer name or a generic transfer text.
10. **Tickets carry no answer.** All 226 tickets have priority `low`, team `merchant_finance` and a claimed amount of 0. Their status is `open` for 185 and `closed` for 41. They cannot be used as labels.
11. **OMS status can be wrong.** `oms_payment_status` and `oms_settlement_status` are the merchant system's belief. Findings have to come from the payment, payout and bank records.
12. **Books can be balanced and still wrong.** A journal that balances does not mean the books agree with the bank. 451 orders have a non-zero `open_ar_vnd` and 18 have a balance on account 3387. Open receivables are expected while a payout is still in its window, so they are not all exceptions.

## Merchants

- **Banks:** ten banks with four merchants each. Four merchants bank with VPBank.
- **Size:** small 21, micro 12, medium 7.
- **Industries:** food and beverage 8; fashion 6; grocery 5; cosmetics 5; pharmacy 4; electronics and accessories 4; mother and baby 4; convenience store 4.
- **Channels listed on merchant profiles:** POS 36; WEB 23; SHOPEE 15; TIKTOK 10; LAZADA 6; GRAB 5; SFOOD 4.
- **VAT:** the 24 companies are VAT-registered and the 16 household businesses are not.
- Each merchant has between 59 and 61 orders.
