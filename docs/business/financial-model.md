# Financial model

`financial-model.xlsx` is the business case of Proposal §12 and BRD §7.4 as a workbook with live formulas. It reproduces every figure those sections state; the Checks sheet tests all of them except the inputs added on 17 December 2026 (S14, S15, S18), the net-benefit row, the break-even bounds and the sensitivities. Every input sits once on the Assumptions sheet; every other figure is a formula that leads back to it, so changing an input changes the results and the Checks sheet then shows which document figures no longer hold.

## Sheets

| Sheet | What it holds |
|---|---|
| Assumptions | Every input, once, with its value, unit, status, source and reason: the case defaults (D1 to D4), the timeline and adoption (T1, T2), one published fee and one conversion (P1, C1), the team's scenario inputs (S1 to S13, with S8 derived from other inputs), the method conventions (M1 to M6), and the inputs added on 17 December 2026 (S14, S15, S18; section 6 of the sheet) |
| CapEx | The one-off build cost per scenario, spent in year 0 |
| OpEx | Fixed running cost per year, and the variable cost per active merchant split into AI model usage and onboarding and support |
| Benefits | Per year: active merchants, hours saved, FTEs, value of time, revenue recovered, value to merchants before the QR fee, and the QR fee merchants pay on moved collections; the bank's QR fee income, additional deposits, margin income and cost-to-serve saving |
| Cash flow and metrics | The bank's cash flow from year 0 to year 3, discount factors, NPV (also recomputed with Excel's NPV function), ROI, value to merchants net of the QR fee they pay, and the ratio of that net value to bank income |
| Summary | The case's metrics side by side for the low, base and high scenarios, and the Checks status |
| Checks | 110 checks. Sections A to C: the inputs and results of Proposal §12 and BRD Appendix E.2 and section 7.4 against the model, at the precision the documents write it. Four kinds of figure in BRD §7.4 have no check: the inputs added on 17 December 2026 (S14, S15, S18), the net-benefit row (−VND 10.3bn, +6.3bn, +114.0bn), the break-even bounds stated in this file (about 14,600 merchants, 16%, 27%, 1.9%, 14.4 days, VND 4.6bn, VND 365,000 and VND 645,000) and the sensitivities (below, "Sensitivity"). Section D: consistency checks inside the model. Section E: the main results, and the QR fee merchants pay, against their exact values. One cell reads OK only when every check does |

Blue text on a yellow fill is an input. Green is a link to another sheet. Black is a formula. The year index (T1) is a fixed convention in black, not an input, and so is the extra average balance (S8), which is a formula since 17 December 2026.

## Case defaults and the team's assumptions

The case's Appendix B defaults are used unchanged: a 3-year horizon after go-live, 12% a year, 1,760 productive hours per FTE, adoption of 20%, 50% and 80% of the target base in years 1 to 3, and 6 hours of reconciliation per merchant per week today. BRD Appendix E.2 records that none was changed, so no value is flagged as changed. The case gives reconciliation time in hours a week but not the number of weeks in a year; the model counts 44, the working year behind the 1,760 hours (44 weeks of 40 hours), so that hours saved and FTEs rest on the same year (C1).

One published figure is used: VPBank's VietQR Pay fee of 0.3%, excluding VAT, from its schedule effective 1 August 2026 (S27; row T01 in `vpbank-terms.csv`).

Everything else is an assumption. The Assumptions sheet gives, for each, its source and the reason for its value where one is known. Proposal §12 gave no reason for most values; the reasons below were settled on 17 December 2026. The project manager's audit of the same day reworded the reasons for S1, S4, S6 and S8, made S8 a formula and added three inputs, S14, S15 and S18; with their default values every result is unchanged and the Checks sheet still reads 110 of 110. Where no source measures a value, the sheet says so and gives the bound within which the base case keeps a positive NPV.

| Input | Low / Base / High | Reason and source |
|---|---|---|
| Target base (merchants) | 5,000 / 20,000 / 50,000 | Assumption about reach, not a measured segment: 2.5%, 10% and 25% of VPBank's about 200,000 SME customers of all industries (S26). How many are multi-channel retailers is unknown. Household businesses, part of the target segment, are not counted, because no source counts VPBank's household customers; they are upside (BRD Appendix E.2). For scale: the base is 5.5% of the 363,585-enterprise ceiling in wholesale and retail (N02; research note 11). The base NPV stays positive down to about 14,600 merchants |
| Share of reconciliation time saved | 50% / 70% / 80% | Assumption, no market measure. The rules settle clean and waiting orders; the accountant keeps the exceptions (about 5% of orders, BRD A-07), approvals and checks, so 50%, 30% and 20% of today's hours remain. BRD §7.2 measures it before and after use |
| Value of an hour | VND 25,500 | The 2026 Region I minimum wage (S41), used as a floor, so benefits are understated |
| Merchant's yearly revenue | VND 600m / 1.2bn / 2.4bn | Assumption bounded by dated sources: no source gives a typical revenue for the target customer. All three values are far below the VND 10bn micro-enterprise ceiling in trade (Decree 80/2021, N01) and sit around the VND 1bn household-business line (Decree 141/2026, S16). At this size the 6 weekly hours (D4) are about 0.15 FTE: reconciliation is a part-time task of the owner, or of a part-time or outsourced bookkeeper, not a dedicated accountant (BRD §1.2) |
| Revenue recovered | 0.05% / 0.15% / 0.30% | Assumption, no market measure. No Vietnamese leakage figure exists, and the data package's rates are not used (Case §4); losses are on record only as incidents (N13, N14). Counts only money that would not arrive without a claim: VND 0.3m, 1.8m and 7.2m a merchant a year |
| Collections moved to VPBank QR | 10% / 20% / 30% | Assumption, no measurement: the share of yearly revenue that moves from cash on delivery and plain transfers to VietQR Pay at VPBank, among merchants who consent to advice (S14). The product's own comparison does not rank VPBank first on QR against a 0% provider (Proposal §10), so the move is from COD, where the carrier fee and the 7-business-day wait are higher, and from transfers without an order reference. Marketplace payouts cannot move; applying S6 to the whole of S4 overstates it. The base NPV stays positive down to about 16% (below, "Sensitivity") |
| Bank's share of the QR fee | 50% | Assumption, no market measure: VPBank does not publish how the fee is shared. The base NPV stays positive down to about 27% |
| Extra average balance per merchant (S8, derived) | VND 5m / 15m / 30m | Derived, not an input: S4 × S6 × S14 × S15 ÷ 365, the collections moved to VPBank QR of consenting merchants, held S15 days on average. The default days, held exactly as 30.41667, 22.8125 and 15.20833 (shown rounded to 30.4, 22.8 and 15.2), give the earlier VND 5m, 15m and 30m. No source for the holding period; replace with VPBank's average balance of MerchantQR merchants |
| Margin on balances | 3% | Assumption, bounded by dated sources: below VPBank's lowest published lending rate in the notes, 3.99% a year secured under V20000 (S26), and its e-invoice overdraft from 1.7% a month (S35). The base NPV stays positive down to about 1.9% |
| CapEx | VND 3.0bn / 3.0bn / 3.5bn | A team of six for six months, plus security and integration |
| OpEx per year | VND 2.4bn / 3.0bn / 4.0bn | Assumption, no market measure: run team, cloud and support. The base keeps half of the build's VND 0.5bn a month running for a year; low and high are 40% and 67% of that rate, rising with the target base. The base NPV stays positive up to about VND 4.6bn a year |
| Variable cost per active merchant per year | VND 250,000 / 200,000 / 253,000 | Model usage (next row) plus onboarding and support, an assumption with no market measure: VND 223,000 / 146,000 / 146,000. The high case keeps the base support rather than claim an economy of scale. The base NPV stays positive up to about VND 365,000 |
| of which AI model usage | VND 27,000 / 54,000 / 107,000 | Estimate from research note 10 (published prices, estimated tokens, a 5% exception rate, VND 26,000 per USD). The base figure is the one the proposal and the BRD state; low and high are note 10's for the low and high revenue. The evaluation run measured USD 0.0293 per exception against the estimate of USD 0.022; projected over the assumed 94 exceptions a year, that would make the base figure about VND 72,000; the model keeps the estimate; the base total of VND 200,000 holds only if onboarding and support take VND 128,000 instead of 146,000 (BRD §7.4) |
| Share of active merchants who consent to bank advice and act on it (S14) | 100% / 100% / 100% | Placeholder, no measurement: 100% reproduces the model before the audit. Collections moved (S6), and so the extra balance (S8), apply only to merchants who consent to advice (BRD BR-27 and R-44). At 50% the base NPV falls to about −VND 5.5bn. Replace with the consent rate measured in the pilot |
| Days moved collections stay in the merchant's VPBank account (S15) | 30.4 / 22.8 / 15.2 days (rounded; the workbook holds 30.41667, 22.8125 and 15.20833, Assumptions C51:E51) | Assumption, no market measure. The exact defaults reproduce the earlier balances of VND 5m, 15m and 30m exactly, so no result changes. Replace with VPBank data on the average balance of MerchantQR merchants. The base NPV stays positive down to about 14.4 days, a base balance of about VND 9.5m |
| Cost-to-serve saving per active merchant per year (S18) | VND 0 / 0 / 0 | Set to 0 until measured: merchant requests to the bank a year × minutes saved per request × cost per minute. Case Appendix C names lower cost to serve among the values a bank measures. Added to the bank income (M4). With no QR fee and no balance income, the base NPV breaks even at about VND 645,000 per active merchant a year |
| Weeks of reconciliation per year | 44 | The case gives 6 hours a week and 1,760 productive hours per FTE but no number of weeks; 1,760 hours are 44 weeks of 40 hours. Counting 44 weeks puts hours saved and FTEs on the same working year (a merchant saving 70% of 6 of 40 weekly hours saves 0.105 FTE); 52 weeks would raise the value of time by 18% |

The method conventions M1 to M6 (CapEx in year 0, discounting at year end, the ROI and NPV formulas, what bank income and value to merchants count, active merchants per year) are not stated in Proposal §12; they were chosen because they reproduce its figures, except M5, which since 17 December 2026 deducts the QR fee the merchant pays.

The variable cost is split, not increased. In the base case, VND 54,000 is AI model usage and VND 146,000 is left for onboarding and support, which together make the proposal's VND 200,000. Low: 27,000 and 223,000 of 250,000. High: 107,000 and 146,000 of 253,000.

## How each metric is computed

- **Active merchants** in a year = target base × that year's adoption share.
- **Hours saved per merchant per year** = 6 hours × 44 weeks × share saved. **FTEs** = hours saved by all active merchants ÷ 1,760.
- **Collections moved to QR** per merchant = revenue × share moved to QR × share of merchants who consent to advice (S4 × S6 × S14). **Extra balance** per merchant = collections moved to QR × days held ÷ 365 (S15).
- **Value to merchants** = hours saved × value of an hour + revenue × share recovered − collections moved to QR × 0.3%, for each active merchant, summed over the 3 years, undiscounted. The last term is the QR fee the merchant pays.
- **Bank income** = collections moved to QR × 0.3% × the bank's share, plus extra balance × 3% margin, plus the cost-to-serve saving (S18), for each active merchant, summed over the 3 years. **Additional deposits** in a year = active merchants × extra balance.
- **Cost** = CapEx + 3 years of fixed OpEx + variable cost per active merchant.
- **ROI for the bank** = (bank income − cost) ÷ cost, over the 3 years, undiscounted.
- **NPV** at the case's 12% = −CapEx in year 0, undiscounted, + the sum over years 1 to 3 of (bank income − fixed OpEx − variable cost) ÷ 1.12^t. The NPV labels on the Summary and Checks sheets take the rate from the Assumptions sheet.

The model counts no lower churn or lending, as Proposal §12 says, and counts a lower cost to serve only through S18, which is 0 until measured. It deducts from the value to merchants the whole QR fee (0.3%, excluding VAT) a merchant pays on moved collections, and does not add the fees the merchant would stop paying on its current channels, for which no dated source exists.

## Proposal figures against the model

The proposal rounds. Checks section C rounds the model to the proposal's precision and compares; section E compares the model with the exact values in the last column: money and merchants to the unit, hours and FTEs to six decimals, ROI to 0.1 percentage point and the ratio to a hundredth. A check reads OK when the difference is below half a unit of the last place compared, so floating-point noise passes and a real error does not: a VND 40,000,000 error typed over one year's bank income passes the rounded checks and fails four exact ones, and 184.84 hours typed over the base 184.8, or 1,680.4 FTEs over 1,680, fails one.

| Figure | Scenario | Proposal §12 and BRD §7.4 | Model, exact |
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

## Sensitivity

The base NPV of VND 3.8bn rests on a few inputs that no source measures. Each figure below changes one input of the base case and keeps every other at its default, recalculated in Excel on 17 December 2026; the two QR fee rows were recomputed from the model on 22 December 2026.

| Change to the base case | Base NPV |
|---|---:|
| Merchant's yearly revenue (S4) 20% lower, VND 960m | +VND 0.07bn |
| Half of the active merchants consent to advice (S14 at 50%) | −VND 5.5bn |
| No margin on balances (S9 at 0) | −VND 6.5bn |
| No QR fee to VPBank in year 1 (the 2026 Zero Fee offer extended to it, N31) | about +VND 2.5bn |
| No QR fee to VPBank in any year | about −VND 4.5bn |

S4 enters the bank's income twice, through the QR fee and through the balance, which is now derived from the collections moved; it also sets the revenue recovered on the merchants' side. Halving S14 halves both the QR fee and the balance. The 3% margin (S9) is the team's own figure, not VPBank's funds transfer price.

The base NPV stays positive down to a target base of about 14,600 merchants (S1) and down to a moved share of about 16% (S6). Since S8 became a formula, the balance falls with the moved share, so the break-even share is higher than the 11% stated before 17 December 2026, which held the balance fixed at VND 15m.

## Decisions taken on 17 December 2026

- High scenario: onboarding and support keep the base case's VND 146,000 a merchant a year, so the variable cost is VND 107,000 + 146,000 = 253,000; no economy of scale is claimed.
- Value to merchants, and its ratio to bank income, are net of the whole QR fee the merchant pays on moved collections (0.3%, excluding VAT).
- Reconciliation counts 44 weeks a year, the working year behind the case's 1,760 hours per FTE.
- Every assumption has its reason on the Assumptions sheet.
- After the project manager's audit: the extra balance (S8) is derived from the collections moved (S4 × S6 × S14 × S15 ÷ 365), so that a lower moved share also lowers the balance; the share of merchants who consent to advice (S14), the days moved collections stay in the account (S15) and a cost-to-serve saving (S18) are inputs, with defaults (100%; 30.4, 22.8 and 15.2 days; VND 0) that leave every result unchanged; the reasons for S1, S4, S6 and S8 are reworded.

The AI cost in the model is the estimate of research note 10; the evaluation run measured USD 0.0293 per exception, which over the assumed 94 exceptions a year comes to about VND 72,000 per base merchant a year, and the model keeps the estimate of VND 54,000 (BRD §7.4).
