# Financial model

`financial-model.xlsx` is the business case of Proposal §12 and BRD §7.4 as a workbook with live formulas. The Checks sheet tests its inputs and results, except the inputs added on 17 December 2026 (S14, S15, S18), the inputs of the AI cost and support added on 22 December 2026 (S19 to S22), the net-benefit row, the break-even bounds and the sensitivities. Every input sits once on the Assumptions sheet; every other figure is a formula that leads back to it, so changing an input changes the results and the Checks sheet then shows which document figures no longer hold.

**Changed on 22 December 2026.** The AI cost is now the measured cost per exception instead of the estimate, so the variable cost, total cost, ROI, NPV and break-even figures here replace those of Proposal §12. S14 now means the share of merchants who act on the channel advice.

## Sheets

| Sheet | What it holds |
|---|---|
| Assumptions | Every input, once, with its value, unit, status, source and reason: the case defaults (D1 to D4), the timeline and adoption (T1, T2), one published fee and one conversion (P1, C1), the team's scenario inputs (S1 to S13, with S8 derived from other inputs), the method conventions (M1 to M6), the inputs added on 17 December 2026 (S14, S15, S18; section 6 of the sheet), and the inputs of the AI cost and support added on 22 December 2026 (S19 to S22; section 7) |
| CapEx | The one-off build cost per scenario, spent in year 0 |
| OpEx | Fixed running cost per year, and the variable cost per active merchant split into AI model usage and onboarding and support |
| Benefits | Per year: active merchants, hours saved, FTEs, value of time, revenue recovered, value to merchants before the QR fee, and the QR fee merchants pay on moved collections; the bank's QR fee income, additional deposits, margin income and cost-to-serve saving |
| Cash flow and metrics | The bank's cash flow from year 0 to year 3, discount factors, NPV (also recomputed with Excel's NPV function), ROI, value to merchants net of the QR fee they pay, and the ratio of that net value to bank income |
| Summary | The case's metrics side by side for the low, base and high scenarios, and the Checks status |
| Checks | 110 checks. Sections A to C: the inputs and results of Proposal §12 and BRD Appendix E.2 and section 7.4 against the model, at the precision the documents write it; for the variable cost, the AI model usage, the cost over 3 years, ROI and NPV the reference values are those of this model since 22 December 2026. No check covers the inputs S14, S15, S18 and S19 to S22, the net-benefit row (−VND 10.4bn, +5.7bn, +110.9bn), the break-even bounds stated in this file (about 15,100 merchants, 16.5%, 30%, 2.0%, 15.5 days, 82%, VND 4.4bn, VND 365,000 and VND 666,000) and the sensitivities (below, "Sensitivity"). Section D: consistency checks inside the model. Section E: the main results, and the QR fee merchants pay, against their exact values. One cell reads OK only when every check does |

Blue text on a yellow fill is an input. Green is a link to another sheet. Black is a formula. The year index (T1) is a fixed convention in black, not an input. The extra average balance (S8, a formula since 17 December 2026), the variable cost (S12) and the AI model usage (S13, both formulas since 22 December 2026) are in black too.

## Case defaults and the team's assumptions

The case's Appendix B defaults are used unchanged: a 3-year horizon after go-live, 12% a year, 1,760 productive hours per FTE, adoption of 20%, 50% and 80% of the target base in years 1 to 3, and 6 hours of reconciliation per merchant per week today. BRD Appendix E.2 records that none was changed, so no value is flagged as changed. The case gives reconciliation time in hours a week but not the number of weeks in a year; the model counts 44, the working year behind the 1,760 hours (44 weeks of 40 hours), so that hours saved and FTEs rest on the same year (C1).

One published figure is used: VPBank's VietQR Pay fee of 0.3%, excluding VAT, from its schedule effective 1 August 2026 (S27; row T01 in `vpbank-terms.csv`).

Everything else is an assumption. The Assumptions sheet gives, for each, its source and the reason for its value where one is known. Proposal §12 gave no reason for most values; the reasons below were settled on 17 December 2026. The project manager's audit of the same day reworded the reasons for S1, S4, S6 and S8, made S8 a formula and added three inputs, S14, S15 and S18; with their default values they left every result unchanged. Where no source measures a value, the sheet says so and gives the bound within which the base case keeps a positive NPV.

| Input | Low / Base / High | Reason and source |
|---|---|---|
| Target base (merchants) | 5,000 / 20,000 / 50,000 | Assumption about reach, not a measured segment: 2.5%, 10% and 25% of VPBank's about 200,000 SME customers of all industries (S26). How many are multi-channel retailers is unknown. Household businesses, part of the target segment, are not counted, because no source counts VPBank's household customers; they are upside (BRD Appendix E.2). For scale: the base is 5.5% of the 363,585-enterprise ceiling in wholesale and retail (N02; research note 11). The base NPV stays positive down to about 15,100 merchants |
| Share of reconciliation time saved | 50% / 70% / 80% | Assumption, no market measure. The rules settle clean and waiting orders; the accountant keeps the exceptions (about 5% of orders, BRD A-07), approvals and checks, so 50%, 30% and 20% of today's hours remain. BRD §7.2 measures it before and after use |
| Value of an hour | VND 25,500 | The 2026 Region I minimum wage (S41), used as a floor, so benefits are understated |
| Merchant's yearly revenue | VND 600m / 1.2bn / 2.4bn | Assumption bounded by dated sources: no source gives a typical revenue for the target customer. All three values are far below the VND 10bn micro-enterprise ceiling in trade (Decree 80/2021, N01) and sit around the VND 1bn household-business line (Decree 141/2026, S16). At this size the 6 weekly hours (D4) are about 0.15 FTE: reconciliation is a part-time task of the owner, or of a part-time or outsourced bookkeeper, not a dedicated accountant (BRD §1.2) |
| Revenue recovered | 0.05% / 0.15% / 0.30% | Assumption, no market measure. No Vietnamese leakage figure exists, and the data package's rates are not used (Case §4); losses are on record only as incidents (N13, N14). Counts only money that would not arrive without a claim: VND 0.3m, 1.8m and 7.2m a merchant a year |
| Collections moved to VPBank QR | 10% / 20% / 30% | Assumption, no measurement: the share of yearly revenue that moves from cash on delivery and plain transfers to VietQR Pay at VPBank, among merchants who act on the channel advice (S14). The product's own comparison does not rank VPBank first on QR against a 0% provider (Proposal §10), so the move is from COD, where the carrier fee and the 7-business-day wait are higher, and from transfers without an order reference. Marketplace payouts cannot move; applying S6 to the whole of S4 overstates it. The base NPV stays positive down to about 16.5% (below, "Sensitivity") |
| Bank's share of the QR fee | 50% | Assumption, no market measure: VPBank does not publish how the fee is shared. The base NPV stays positive down to about 30% |
| Extra average balance per merchant (S8, derived) | VND 5m / 15m / 30m | Derived, not an input: S4 × S6 × S14 × S15 ÷ 365, the collections moved to VPBank QR of the merchants who act on the advice, held S15 days on average. The default days, held exactly as 30.41667, 22.8125 and 15.20833 (shown rounded to 30.4, 22.8 and 15.2), give the earlier VND 5m, 15m and 30m. No source for the holding period; replace with VPBank's average balance of MerchantQR merchants |
| Margin on balances | 3% | Assumption, bounded by dated sources: below VPBank's lowest published lending rate in the notes, 3.99% a year secured under V20000 (S26), and its e-invoice overdraft from 1.7% a month (S35). The base NPV stays positive down to about 2.0% |
| CapEx | VND 3.0bn / 3.0bn / 3.5bn | A team of six for six months, plus security and integration |
| OpEx per year | VND 2.4bn / 3.0bn / 4.0bn | Assumption, no market measure: run team, cloud and support. The base keeps half of the build's VND 0.5bn a month running for a year; low and high are 40% and 67% of that rate, rising with the target base. The base NPV stays positive up to about VND 4.4bn a year |
| Variable cost per active merchant per year (S12) | VND 260,000 / 221,000 / 295,000 | A formula: AI model usage (S13, next row) plus onboarding and support (S22), an assumption with no market measure: VND 223,000 / 146,000 / 146,000. The high case keeps the base support rather than claim an economy of scale. The base NPV stays positive up to about VND 365,000 |
| of which AI model usage (S13) | VND 37,000 / 75,000 / 149,000 | Measured per exception; the 5% exception rate stays an assumption. The evaluation run of 17 December 2026 cost USD 11.238470 for 367 exceptions at published prices, USD 0.0306 each (S19; `docs/generated/agent-eval.md`). That cost x 47, 94 and 187 exceptions a year (S20; research note 10, table I5) x VND 26,000 per USD (S21), rounded to the nearest VND 1,000. It replaces the estimate of VND 27,000, 54,000 and 107,000 |
| Share of active merchants who act on the channel advice (S14) | 100% / 100% / 100% | Placeholder, no measurement. Collections moved (S6), and so the extra balance (S8), apply only to merchants who act on the advice. A merchant sees the VPBank option inside REVIA without sharing anything with the bank (use case UC-09); consent (UC-10) only opens the bank's view. The base NPV stays positive down to about 82%; at 50% it is about −VND 6.0bn. Replace with the share measured in the pilot |
| Days moved collections stay in the merchant's VPBank account (S15) | 30.4 / 22.8 / 15.2 days (rounded; the workbook holds 30.41667, 22.8125 and 15.20833, Assumptions C51:E51) | Assumption, no market measure. The exact defaults reproduce the earlier balances of VND 5m, 15m and 30m exactly, so they changed no result. Replace with VPBank data on the average balance of MerchantQR merchants. The base NPV stays positive down to about 15.5 days, a base balance of about VND 10.2m |
| Cost-to-serve saving per active merchant per year (S18) | VND 0 / 0 / 0 | Set to 0 until measured: merchant requests to the bank a year × minutes saved per request × cost per minute. Case Appendix C names lower cost to serve among the values a bank measures. Added to the bank income (M4). With no QR fee and no balance income, the base NPV breaks even at about VND 666,000 per active merchant a year |
| Weeks of reconciliation per year | 44 | The case gives 6 hours a week and 1,760 productive hours per FTE but no number of weeks; 1,760 hours are 44 weeks of 40 hours. Counting 44 weeks puts hours saved and FTEs on the same working year (a merchant saving 70% of 6 of 40 weekly hours saves 0.105 FTE); 52 weeks would raise the value of time by 18% |

The method conventions M1 to M6 (CapEx in year 0, discounting at year end, the ROI and NPV formulas, what bank income and value to merchants count, active merchants per year) are not stated in Proposal §12; they were chosen because they reproduce its figures, except M5, which since 17 December 2026 deducts the QR fee the merchant pays.

The variable cost is the sum of its two parts. Low: 37,000 AI model usage and 223,000 onboarding and support make 260,000. Base: 75,000 and 146,000 make 221,000. High: 149,000 and 146,000 make 295,000.

## How each metric is computed

- **Active merchants** in a year = target base × that year's adoption share.
- **Hours saved per merchant per year** = 6 hours × 44 weeks × share saved. **FTEs** = hours saved by all active merchants ÷ 1,760.
- **Collections moved to QR** per merchant = revenue × share moved to QR × share of merchants who act on the channel advice (S4 × S6 × S14). **Extra balance** per merchant = collections moved to QR × days held ÷ 365 (S15).
- **Value to merchants** = hours saved × value of an hour + revenue × share recovered − collections moved to QR × 0.3%, for each active merchant, summed over the 3 years, undiscounted. The last term is the QR fee the merchant pays.
- **Bank income** = collections moved to QR × 0.3% × the bank's share, plus extra balance × 3% margin, plus the cost-to-serve saving (S18), for each active merchant, summed over the 3 years. **Additional deposits** in a year = active merchants × extra balance.
- **Cost** = CapEx + 3 years of fixed OpEx + variable cost per active merchant.
- **ROI for the bank** = (bank income − cost) ÷ cost, over the 3 years, undiscounted.
- **NPV** at the case's 12% = −CapEx in year 0, undiscounted, + the sum over years 1 to 3 of (bank income − fixed OpEx − variable cost) ÷ 1.12^t. The NPV labels on the Summary and Checks sheets take the rate from the Assumptions sheet.

The model counts no lower churn or lending, as Proposal §12 says, and counts a lower cost to serve only through S18, which is 0 until measured. It deducts from the value to merchants the whole QR fee (0.3%, excluding VAT) a merchant pays on moved collections, and does not add the fees the merchant would stop paying on its current channels, for which no dated source exists.

## Proposal figures against the model

The proposal rounds. Checks section C rounds the model to the same precision and compares; section E compares the model with the exact values in the last column: money and merchants to the unit, hours and FTEs to six decimals, ROI to 0.1 percentage point and the ratio to a hundredth. A check reads OK when the difference is below half a unit of the last place compared, so floating-point noise passes and a real error does not. The third column gives the figures of Proposal §12; where the measured AI cost changed a figure, the last column is the current one.

| Figure | Scenario | Proposal §12 (17 December 2026) | Model, exact |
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
| Cost over 3 years | Low | VND 12.1bn | VND 12,150,000,000 |
| | Base | VND 18.0bn | VND 18,630,000,000 |
| | High | VND 34.5bn | VND 37,625,000,000 |
| ROI for the bank | Low / Base / High | −85% / +35% / +331% | −85.2% / +30.4% / +294.7% |
| NPV at 12% | Low | −VND 8.8bn | −VND 8,879,054,300 |
| | Base | +VND 3.8bn | +VND 3,301,366,618 |
| | High | +VND 85.9bn | +VND 83,493,098,579 |
| Value to merchants (net) ÷ bank income | Base | "about seven times" | 7.15 |

At a glance, with the current figures:

| Figure | Low / Base / High |
|---|---:|
| Cost over 3 years | VND 12.2bn / 18.6bn / 37.6bn |
| Bank income over 3 years | VND 1.8bn / 24.3bn / 148.5bn |
| Net benefit over 3 years | −VND 10.4bn / +5.7bn / +110.9bn |
| ROI for the bank | −85% / +30% / +295% |
| NPV at 12% | −VND 8.9bn / +3.3bn / +83.5bn |
| Bank income per active merchant a year less variable cost | −VND 20,000 / +589,000 / +1,685,000 |

The low scenario loses money (NPV and ROI below zero), as the proposal has it; a check on the Checks sheet fails if it ever turns positive.

## Sensitivity

The base NPV of VND 3.3bn rests on a few inputs that no source measures. Each figure below changes one input of the base case and keeps every other at its default; all were recomputed from the model on 22 and 23 December 2026.

| Change to the base case | Base NPV |
|---|---:|
| Merchant's yearly revenue (S4) 20% lower, VND 960m | −VND 0.4bn |
| Half of the active merchants act on the channel advice (S14 at 50%) | −VND 6.0bn |
| No margin on balances (S9 at 0) | −VND 7.0bn |
| 10 days in the account (S15) | −VND 2.5bn |
| No QR fee to VPBank in year 1 (the 2026 Zero Fee offer extended to it, N31) | about +VND 2.0bn |
| No QR fee to VPBank in any year | about −VND 5.0bn |
| Only half of the moved collections are new money for VPBank | −VND 1.9bn |
| 17% of collections move (the pilot's gate) and only half of them are new money | −VND 3.9bn |
| Real orders are half the size, so each merchant has twice the exceptions and twice the AI cost | +VND 1.6bn |
| Target base of 2,500, so 2,000 active merchants in year 3 | −VND 8.5bn |

S4 enters the bank's income twice, through the QR fee and through the balance, which is derived from the collections moved; it also sets the revenue recovered on the merchants' side. Halving S14 halves both the QR fee and the balance. The 3% margin (S9) is the team's own figure, not VPBank's funds transfer price.

Break-even of the base case, one input at a time:

| Input | Base value | NPV is zero at |
|---|---:|---:|
| Collections moved to VPBank QR (S6) | 20% | about 16.5% (16.45%) |
| Days moved collections stay in the account (S15) | 22.8 | about 15.5 |
| Target base (S1) | 20,000 | about 15,100 merchants |
| Share of merchants who act on the advice (S14) | 100% | about 82% |
| Bank's share of the QR fee (S7) | 50% | about 30% |
| Margin on balances (S9) | 3% | about 2.0% |
| Fixed OpEx a year (S11) | VND 3.0bn | about VND 4.4bn |
| Variable cost per active merchant a year (S12) | VND 221,000 | about VND 365,000 |
| Merchant's yearly revenue (S4) | VND 1.2bn | about VND 0.99bn |
| Share of the moved money that pays the QR fee | 100% | about 60% |
| Share of the moved money that is new to VPBank | 100% | about 68% |
| Collections moved, with no QR fee in any year | 20% | about 30% |

The pilot stops if an active merchant brings the bank less than VND 666,000 a year in new balances and fees together, or if fewer than 17% of collections move to a VPBank QR. At break-even about VND 370,000 of the 666,000 is margin on new balances and 296,000 is VPBank's half of the QR fee, counted at the published 0.3% even if the fee is waived. Consent is measured in the pilot beside this and is not a gate.

## Decisions taken on 17 December 2026

- High scenario: onboarding and support keep the base case's VND 146,000 a merchant a year; no economy of scale is claimed.
- Value to merchants, and its ratio to bank income, are net of the whole QR fee the merchant pays on moved collections (0.3%, excluding VAT).
- Reconciliation counts 44 weeks a year, the working year behind the case's 1,760 hours per FTE.
- Every assumption has its reason on the Assumptions sheet.
- After the project manager's audit: the extra balance (S8) is derived from the collections moved (S4 × S6 × S14 × S15 ÷ 365), so that a lower moved share also lowers the balance; the share of merchants who consent to advice (S14, renamed on 22 December 2026), the days moved collections stay in the account (S15) and a cost-to-serve saving (S18) are inputs, with defaults (100%; 30.4, 22.8 and 15.2 days; VND 0) that leave every result unchanged; the reasons for S1, S4, S6 and S8 are reworded.

## Changes on 22 December 2026

- The AI model usage (S13) uses the measured cost per exception, USD 0.0306, in place of the estimate of research note 10. S13 and the variable cost (S12) are formulas, with their inputs in section 7 of the Assumptions sheet (S19 to S22).
- S14 is the share of active merchants who act on the channel advice. Consent only opens the bank's view (UC-10), so QR income does not depend on it.
