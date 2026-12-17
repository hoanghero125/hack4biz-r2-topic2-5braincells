# Financial model

`financial-model.xlsx` is the business case of Proposal §12 and BRD §7.3 as a workbook with live formulas. It reproduces every figure those sections state. Every input sits once on the Assumptions sheet; every other figure is a formula that leads back to it, so changing an input changes the results and the Checks sheet then shows which document figures no longer hold.

## Sheets

| Sheet | What it holds |
|---|---|
| Assumptions | Every input, once, with its value, unit, status, source and reason: the case defaults (D1 to D4), the timeline and adoption (T1, T2), one published fee and one conversion (P1, C1), the team's scenario inputs (S1 to S13), and the method conventions (M1 to M6) |
| CapEx | The one-off build cost per scenario, spent in year 0 |
| OpEx | Fixed running cost per year, and the variable cost per active merchant split into AI model usage and onboarding and support |
| Benefits | Per year: active merchants, hours saved, FTEs, value of time, revenue recovered, value to merchants before the QR fee, and the QR fee merchants pay on moved collections; the bank's QR fee income, additional deposits and margin income |
| Cash flow and metrics | The bank's cash flow from year 0 to year 3, discount factors, NPV (also recomputed with Excel's NPV function), ROI, value to merchants net of the QR fee they pay, and the ratio of that net value to bank income |
| Summary | The case's metrics side by side for the low, base and high scenarios, and the Checks status |
| Checks | 110 checks. Sections A to C: every figure of Proposal §12, BRD §5.3 and BRD §7.3 against the model, at the precision the documents write it. Section D: consistency checks inside the model. Section E: the main results, and the QR fee merchants pay, against their exact values. One cell reads OK only when every check does |

Blue text on a yellow fill is an input. Green is a link to another sheet. Black is a formula. The year index (T1) is a fixed convention in black, not an input.

## Case defaults and the team's assumptions

The case's Appendix B defaults are used unchanged: a 3-year horizon after go-live, 12% a year, 1,760 productive hours per FTE, adoption of 20%, 50% and 80% of the target base in years 1 to 3, and 6 hours of reconciliation per merchant per week today. BRD §5.3 records that none was changed, so no value is flagged as changed. The case gives reconciliation time in hours a week but not the number of weeks in a year; the model counts 44, the working year behind the 1,760 hours (44 weeks of 40 hours), so that hours saved and FTEs rest on the same year (C1).

One published figure is used: VPBank's VietQR Pay fee of 0.3%, excluding VAT, from its schedule effective 1 August 2026 (S27; row T01 in `vpbank-terms.csv`).

Everything else is an assumption. The Assumptions sheet gives, for each, its source and the reason for its value where one is known. Proposal §12 gave no reason for most values; the reasons below were settled on 17 December 2026. Where no source measures a value, the sheet says "assumption, no market measure" and gives the bound within which the base case keeps a positive NPV.

| Input | Low / Base / High | Reason and source |
|---|---|---|
| Target base (merchants) | 5,000 / 20,000 / 50,000 | 2.5%, 10% and 25% of VPBank's about 200,000 SME customers (S26), an assumption about reach, not a measured segment. The target segment has only a ceiling, 363,585 enterprises in wholesale and retail (N02; BRD §1.3). The base NPV stays positive down to about 14,600 merchants |
| Share of reconciliation time saved | 50% / 70% / 80% | Assumption, no market measure. The rules settle clean and waiting orders; the accountant keeps the exceptions (about 5% of orders, BRD A-07), approvals and checks, so 50%, 30% and 20% of today's hours remain. BRD §7.1 measures it before and after use |
| Value of an hour | VND 25,500 | The 2026 Region I minimum wage (S41), used as a floor, so benefits are understated |
| Merchant's yearly revenue | VND 600m / 1.2bn / 2.4bn | Assumption, bounded by dated sources: far below the VND 10bn revenue ceiling of a micro enterprise in trade (Decree 80/2021, N01) and around the VND 1bn line above which a household business files quarterly and issues e-invoices (Decree 141/2026, S16) |
| Revenue recovered | 0.05% / 0.15% / 0.30% | Assumption, no market measure. No Vietnamese leakage figure exists, and the data package's rates are not used (Case §4); losses are on record only as incidents (N13, N14). Counts only money that would not arrive without a claim: VND 0.3m, 1.8m and 7.2m a merchant a year |
| Collections moved to VPBank QR | 10% / 20% / 30% | Assumption, no market measure. Context: QR transfer is the main non-cash method among one vendor's sellers (N04); QR value grew over 150% in nine months of 2025 (S57). The base NPV stays positive down to about 11% |
| Bank's share of the QR fee | 50% | Assumption, no market measure: VPBank does not publish how the fee is shared. The base NPV stays positive down to about 27% |
| Extra average balance per merchant | VND 5m / 15m / 30m | Assumption, no market measure: no typical SME balance was found. Tied to the collections moved: about 30, 23 and 15 days of them. The base NPV stays positive down to about VND 9.5m |
| Margin on balances | 3% | Assumption, bounded by dated sources: below VPBank's lowest published lending rate in the notes, 3.99% a year secured under V20000 (S26), and its e-invoice overdraft from 1.7% a month (S35). The base NPV stays positive down to about 1.9% |
| CapEx | VND 3.0bn / 3.0bn / 3.5bn | A team of six for six months, plus security and integration |
| OpEx per year | VND 2.4bn / 3.0bn / 4.0bn | Assumption, no market measure: run team, cloud and support. The base keeps half of the build's VND 0.5bn a month running for a year; low and high are 40% and 67% of that rate, rising with the target base. The base NPV stays positive up to about VND 4.6bn a year |
| Variable cost per active merchant per year | VND 250,000 / 200,000 / 253,000 | Model usage (next row) plus onboarding and support, an assumption with no market measure: VND 223,000 / 146,000 / 146,000. The high case keeps the base support rather than claim an economy of scale. The base NPV stays positive up to about VND 365,000 |
| of which AI model usage | VND 27,000 / 54,000 / 107,000 | Estimate from research note 10 (published prices, estimated tokens, a 5% exception rate, VND 26,000 per USD). The base figure is the one the proposal and the BRD state; low and high are note 10's for the low and high revenue |
| Weeks of reconciliation per year | 44 | The case gives 6 hours a week and 1,760 productive hours per FTE but no number of weeks; 1,760 hours are 44 weeks of 40 hours. Counting 44 weeks puts hours saved and FTEs on the same working year (a merchant saving 70% of 6 of 40 weekly hours saves 0.105 FTE); 52 weeks would raise the value of time by 18% |

The method conventions M1 to M6 (CapEx in year 0, discounting at year end, the ROI and NPV formulas, what bank income and value to merchants count, active merchants per year) are not stated in Proposal §12; they were chosen because they reproduce its figures, except M5, which since 17 December 2026 deducts the QR fee the merchant pays.

The variable cost is split, not increased. In the base case, VND 54,000 is AI model usage and VND 146,000 is left for onboarding and support, which together make the proposal's VND 200,000. Low: 27,000 and 223,000 of 250,000. High: 107,000 and 146,000 of 253,000.

## How each metric is computed

- **Active merchants** in a year = target base × that year's adoption share.
- **Hours saved per merchant per year** = 6 hours × 44 weeks × share saved. **FTEs** = hours saved by all active merchants ÷ 1,760.
- **Value to merchants** = hours saved × value of an hour + revenue × share recovered − revenue × share moved to QR × 0.3%, for each active merchant, summed over the 3 years, undiscounted. The last term is the QR fee the merchant pays.
- **Bank income** = collections moved to QR × 0.3% × the bank's share, plus extra balance × 3% margin, for each active merchant, summed over the 3 years. **Additional deposits** in a year = active merchants × extra balance.
- **Cost** = CapEx + 3 years of fixed OpEx + variable cost per active merchant.
- **ROI for the bank** = (bank income − cost) ÷ cost, over the 3 years, undiscounted.
- **NPV** at the case's 12% = −CapEx in year 0, undiscounted, + the sum over years 1 to 3 of (bank income − fixed OpEx − variable cost) ÷ 1.12^t. The NPV labels on the Summary and Checks sheets take the rate from the Assumptions sheet.

The model counts no lower churn, lower cost to serve or lending, as Proposal §12 says. It deducts from the value to merchants the whole QR fee (0.3%, excluding VAT) a merchant pays on moved collections, and does not add the fees the merchant would stop paying on its current channels, for which no dated source exists.

## Proposal figures against the model

The proposal rounds. Checks section C rounds the model to the proposal's precision and compares; section E compares the model with the exact values in the last column: money and merchants to the unit, hours and FTEs to six decimals, ROI to 0.1 percentage point and the ratio to a hundredth. A check reads OK when the difference is below half a unit of the last place compared, so floating-point noise passes and a real error does not: a VND 40,000,000 error typed over one year's bank income passes the rounded checks and fails four exact ones, and 184.84 hours typed over the base 184.8, or 1,680.4 FTEs over 1,680, fails one.

| Figure | Scenario | Proposal §12 and BRD §7.3 | Model, exact |
|---|---|---:|---:|
| Active merchants in year 3 | Low / Base / High | 4,000 / 16,000 / 40,000 | 4,000 / 16,000 / 40,000 |
| Hours saved per merchant per year | Low / Base / High | 132 / 185 / 211 | 132.0 / 184.8 / 211.2 |
| Hours saved in year 3, as FTEs | Low / Base / High | 300 / 1,680 / 4,800 | 300 / 1,680 / 4,800 |
| Value to merchants over 3 years, net of the QR fee they pay | Low | VND 26bn | VND 26,145,000,000 |
| | Base | VND 174bn | VND 173,772,000,000 |
| | High | VND 782bn | VND 781,920,000,000 |
| Bank income over 3 years | Low | VND 1.8bn | VND 1,800,000,000 |
| | Base | VND 24.3bn | VND 24,300,000,000 |
| | High | VND 148.5bn | VND 148,500,000,000 |
| Cost over 3 years | Low | VND 12.1bn | VND 12,075,000,000 |
| | Base | VND 18.0bn | VND 18,000,000,000 |
| | High | VND 34.5bn | VND 34,475,000,000 (rounded half up) |
| ROI for the bank | Low / Base / High | −85% / +35% / +331% | −85.1% / +35.0% / +330.7% |
| NPV at 12% | Low | −VND 8.8bn | −VND 8,821,724,672 |
| | Base | +VND 3.8bn | +VND 3,782,935,496 |
| | High | +VND 85.9bn | +VND 85,900,942,966 |
| Value to merchants (net) ÷ bank income | Base | "about seven times" | 7.15 |

The low scenario loses money (NPV and ROI below zero), as the proposal has it; a check on the Checks sheet fails if it ever turns positive.

## Decisions taken on 17 December 2026

- High scenario: onboarding and support keep the base case's VND 146,000 a merchant a year, so the variable cost is VND 107,000 + 146,000 = 253,000; no economy of scale is claimed.
- Value to merchants, and its ratio to bank income, are net of the whole QR fee the merchant pays on moved collections (0.3%, excluding VAT).
- Reconciliation counts 44 weeks a year, the working year behind the case's 1,760 hours per FTE.
- Every assumption has its reason on the Assumptions sheet.

The AI cost is an estimate until the first trial run measures real token counts (research note 10).
