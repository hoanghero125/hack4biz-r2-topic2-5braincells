# VPBank acceptance terms

`vpbank-terms.csv` lists VPBank's payment-acceptance fees as research note 09 (Q8) records them, and the terms VPBank does not publish, which the product has to assume. The product's VPBank alternative (Proposal §10) reads its figures from here. Its columns follow the design, Architecture §7.3, exactly. The sandbox contracts' fees never appear in this table.

All values come from note 09 and, for T20, note 11 through sources S25 and N31, with the sources listed in `docs/research/09-market-research-sources.csv` and `docs/research/11-market-sme-multichannel-sources.csv`, as read on 10 and 15 December 2026. A fee VPBank changed after that would not show here.

## File format

UTF-8 without a byte-order mark, comma-separated, one header row, one figure per row, no rows after the data. The code columns (`term_type`, `unit`, `status`) hold the upper snake case value of the enum the loader reads. The loader reads a byte-identical copy of this file at `backend/src/mra/reference/vpbank_terms.csv`, next to the service map `backend/src/mra/reference/vpbank_service_map.csv`; a test fails when the two copies differ. Fields that contain a comma are in double quotes. The value columns hold plain integers with no thousands separators; amounts written inside the `note` text carry separators for reading. Dates are `YYYY-MM-DD`. An empty cell means the column has no value for that row.

## Columns

In the order of Architecture §7.3:

| Column | Meaning | Values in this file |
|---|---|---|
| `term_id` | Identifier of the row | `T01` to `T20`, unique |
| `service` | Which VPBank service | MerchantQR, POS and softPOS, POS, softPOS, EcomPay, Any service. VietQR Pay and VietQR Global are products of MerchantQR, as Architecture §7.2, note 09 and the case group them, so they appear in `applies_to` |
| `term_type` | What kind of term the row holds | One of the six §7.3 names, in upper snake case: `PERCENTAGE_FEE`, `FEE_PER_TRANSACTION`, `MONTHLY_FEE`, `SETTLEMENT_TIME`, `ELIGIBILITY`, `RECONCILIATION_DATA` |
| `applies_to` | Channel, method, and card type and place of issue the figure applies to | Text: the channel or method, then a semicolon, then the product, card or item. The channel words come from Architecture §7.2 ("card at the counter", "on the website") |
| `value_min`, `value_max` | The figure. A single figure has the same minimum and maximum; a published range keeps both ends in one row | Integers in the unit of the row; empty where VPBank publishes no figure |
| `unit` | Unit of the value | One of the four §7.3 names: `BASIS_POINTS` (70 = 0.7%), `VND`, `BUSINESS_DAYS`, `TEXT` |
| `waived_at_monthly_turnover_vnd` | For a monthly fee, the monthly turnover at which the schedule waives it | Integer VND on the three waived monthly fees; empty otherwise |
| `status` | `PUBLISHED`: VPBank publishes the figure. `ASSUMPTION`: VPBank publishes no figure or statement that settles the term | `PUBLISHED` or `ASSUMPTION` |
| `source_title`, `source_url`, `effective_date`, `retrieved_on` | The source. Required when the status is `PUBLISHED` | Filled on every published row, with an `https://` address (the loader refuses any other); on assumed rows only `retrieved_on` is filled, the date the pages were last checked (2026-12-10 for T18; 2026-12-15 for T19 and T20, which also rest on N30 and N31 from note 11) |
| `note` | For example "excludes VAT" | Source ids, VAT, the waiver period, the promotions caveat, and for an assumed row the reason |

Every fee excludes VAT. Every published row comes from the schedule effective 1 August 2026 (S27, a PDF on VPBank's site; the notice of 24 July 2026 is S28), the date PD-09 requires. `source_title` uses the title printed on the first page of the PDF, "BIỂU PHÍ DỊCH VỤ CHẤP NHẬN THANH TOÁN CỦA VPBANK" (the page reads "Hiệu lực từ ngày 01/8/2026"), which Architecture §7.3 gives too. Note 09's source list records it without diacritics, as "Bieu phi dich vu chap nhan thanh toan cua VPBank (image PDF, read visually)".

**Ranges.** Seven rows hold a published range (T03, T04, T06, T07, T14, T15, T16), for example 120 to 220 basis points for an international-scheme card issued in Vietnam at a POS. A comparison uses both ends and never a midpoint (BRD R-42).

**Waivers.** Note 09 says the POS rental is "waived at 60m turnover" and the softPOS maintenance at 100m, without stating the period. The schedule itself states it: the fee is waived for a transaction month ("Trong tháng giao dịch") in which the merchant's transactions through the POS total at least VND 60,000,000, or through softPOS at least VND 100,000,000. The values therefore sit in `waived_at_monthly_turnover_vnd`, and each row's note quotes the source.

**Promotions.** The fee notice (S28, note 09 Q8) says promotions waive or reduce MerchantQR and Tap2Phone fees, without a figure. The note of every MerchantQR row (T01 to T04) says so; those figures are the schedule outside promotions. The source says nothing about POS card fees or POS rental, so T08 and T09 carry no caveat. The schedule heads its card fees "POS, softPOS (Tap to Phone)" and its softPOS maintenance fee "softPOS - Tap to Phone", so Tap2Phone is the softPOS service. The notes of T05 to T07 (POS and softPOS card fees) say the caveat applies to their softPOS side, and the note of T10 (softPOS maintenance) says it applies to that row.

## Rows

20 rows: 17 published, 3 assumption.

The published rows cover MerchantQR (VietQR Pay 0.3%, VietQR Global 0.6%, QR payment with international cards), POS and softPOS (card fees, POS rental and softPOS maintenance with their waivers) and EcomPay (card fees, gateway fees per transaction, monthly gateway fees). EcomPay's domestic gateway has no monthly fee; the schedule says so, and T13 holds it as a figure of 0 VND.

## Assumed rows, and why

| Row | Why it is assumed |
|---|---|
| T18, Any service, settlement time | No VPBank page opened states one (S21, S22, S27, S33). Only a press article (S25) says MerchantQR money arrives "near real time". Treated as unknown (BRD A-01). The value is empty |
| T19, Any service, reconciliation data | VPBank advertises real-time reconciliation against its own accounts inside its own apps (Shop Thịnh Vượng Pro, N30), QR revenue by product, shift or store in Shop Thinh Vuong (S23), and a Merchant Zone Portal for MerchantQR (press, S25), but describes no settlement file, API or reference code (S21, S22, S33). The product assumes VPBank provides reconciliation data (BRD A-03). The value is empty |
| T20, MerchantQR, eligibility of a QR per order whose order reference returns in a statement or file | VPBank's SME QR Payment page says dynamic QR can be created on NEOBiz (S25 and N31, from note 11; this corrects note 09, which found none). What it does not state is whether the QR carries an order reference that comes back in a statement or file. The product assumes it, in the words of BRD A-02: "A VPBank QR can be issued per order, paid at delivery, and carries an order reference that comes back in a statement or settlement file, so the payment matches its order on arrival." The value is empty |

An assumed row never moves VPBank up a ranking: options are ranked on contract and published figures only (BRD R-42).

## Columns left empty because the notes give no value

- `value_min` and `value_max` on the three assumed rows: VPBank publishes no settlement time, no reconciliation file, and nothing on whether its QR carries an order reference back.
- `source_title`, `source_url` and `effective_date` on the assumed rows: there is no source that states the term. The pages checked are named in each row's note.
- `waived_at_monthly_turnover_vnd` on every row except T08, T09 and T10: note 09 records no other waiver.

## Facts kept here, not in the table

- The promotions statement of the fee notice (S28) is not a row of its own: it has no figure, and none of the six term types fits it. It is carried in the notes of T01 to T04, T05 to T07 (softPOS side) and T10.
- Fees of the schedule (S27) that have no row, because the six term types do not fit a tiered or unpriced fee and the product does not use them:
  - Tokenization on the international gateway (page 3, III.2a, items 4 and 5), in VND. On Cybersource, by uses a month: 0 to 250,000 uses 1,500; 250,001 to 500,000 uses 1,300; 500,001 to 1,000,000 uses 1,100; 1,000,001 to 2,000,000 uses "9,00" as printed (read as 900, the printed figure is unclear); 2,000,001 to 4,000,000 uses 700; over 4,000,000 uses 500. On MPGS, by cumulative tokens: 0 to 15,000 tokens 1,500; 15,001 to 30,000 tokens 1,300; 30,001 to 50,000 tokens 1,100; 50,001 to 100,000 tokens 900; 100,001 to 500,000 tokens 700; over 500,000 tokens 500. On the domestic gateway tokenization is free ("Miễn phí", page 3, III.2b, item 3), as is its monthly fee (T13).
  - softPOS maintenance for payment intermediaries and master merchants ("TGTT/ Master Merchant", page 1, I.2b), in VND a month, by the number of merchants (ĐVCNTT) they serve: under 5,000 merchants 50,000; 5,000 to 10,000 merchants 30,000; over 10,000 merchants 20,000. The merchant's own fee is 50,000 (T10).
  - "Other POS" machines supplied by VPBank (page 1, I.2a, item 3): the rental is "per VPBank's rules from time to time" ("Theo quy định của VPBank từng thời kỳ"), with no figure. The same wording governs when the rental is collected.
  - The gateway processing fee for payment intermediaries and master merchants, Cybersource 2,500 and MPGS 2,000 a transaction (page 2, III.2a, item 1), is not in T16, which holds the ordinary merchants' 2,500 to 3,000 (page 3, item 2).
- A press article (S25) reported a MerchantQR promotion of 0% domestic and 0.3% foreign until 26 November 2026. It has ended.
- VPBank's "Zero Fee" programme for merchants registering for QR Payment in 2026 (N31) is in note 11, not note 09, and the BRD does not model it (Appendix E.2).
- The settlement-time pages checked for each service: MerchantQR (S21, S25), POS (S22), EcomPay (S33). The table holds one settlement-time row for any service, as the design's example does, and names these sources in its note.

## Format points, settled

The loader is `backend/src/mra/core/vpbank.py`. It reads this table and the service map and refuses a file that breaks the format, naming the row. Four format points were open; each is settled as follows.

1. **File name and folder.** The loader reads `backend/src/mra/reference/vpbank_terms.csv`, a byte-identical copy of this file `docs/business/vpbank-terms.csv`, and a test fails when the two differ. The installed package has to carry its data, and the documents that name `docs/business/vpbank-terms.csv` stay right.
2. **Case of `term_type`, `unit` and `status`.** Upper snake case (`PERCENTAGE_FEE`, `BASIS_POINTS`, `PUBLISHED`), so that one rule holds for every code column: the cell is the enum value, and the loader classifies nothing by wording. `status` follows the same rule although the point named only the first two columns.
3. **`applies_to`.** It stays product text, shown to the reader and never read by a rule. The service map names the term ids of each service row, so no free text is parsed.
4. **Empty values on the unknown rows (T18, T19, T20).** An empty `value_min` and `value_max` mean "not published", read as no value.

The service map `backend/src/mra/reference/vpbank_service_map.csv` gives, for each channel, covered transaction type and card rail, the VPBank service, the fit, whether the buyer has to change how they pay, and the term ids that price it (Architecture §7.2). The loader refuses a mapping that names a term of the wrong kind, such as a monthly fee in the percentage column.

In `vpbank-terms.csv`, M22 and M46 in the notes are ids of BRD 1.4; the sources are N31 and N30.
