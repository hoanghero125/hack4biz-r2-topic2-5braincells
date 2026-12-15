# Financial model

`financial-model.xlsx` is the business case of Proposal §12 and BRD §7.3 as a workbook with live formulas. It reproduces every figure those sections state. Every input sits once on the Assumptions sheet; every other figure is a formula that leads back to it, so changing an input changes the results and the Checks sheet then shows which document figures no longer hold.

## Sheets

| Sheet | What it holds |
|---|---|
| Assumptions | Every input, once, with its value, unit, status, source and reason: the case defaults (D1 to D4), the timeline and adoption (T1, T2), one published fee and one conversion (P1, C1), the team's scenario inputs (S1 to S13), and the method conventions (M1 to M6) |
| CapEx | The one-off build cost per scenario, spent in year 0 |
| OpEx | Fixed running cost per year, and the variable cost per active merchant split into AI model usage and onboarding and support |
| Benefits | Per year: active merchants, hours saved, FTEs, value of time, revenue recovered, value to merchants; the bank's QR fee income, additional deposits and margin income |
| Cash flow and metrics | The bank's cash flow from year 0 to year 3, discount factors, NPV (also recomputed with Excel's NPV function), ROI, and the ratio of merchant value to bank income |
| Summary | The case's metrics side by side for the low, base and high scenarios, and the Checks status |
| Checks | 107 checks. Sections A to C: every figure of Proposal §12, BRD §5.3 and BRD §7.3 against the model, at the precision the documents write it. Section D: consistency checks inside the model. Section E: the main results against their exact values. One cell reads OK only when every check does |

Blue text on a yellow fill is an input. Green is a link to another sheet. Black is a formula. The year index (T1) is a fixed convention in black, not an input.

## Case defaults and the team's assumptions

The case's Appendix B defaults are used unchanged: a 3-year horizon after go-live, 12% a year, 1,760 productive hours per FTE, adoption of 20%, 50% and 80% of the target base in years 1 to 3, and 6 hours of reconciliation per merchant per week today. BRD §5.3 records that none was changed, so no value is flagged as changed.

One published figure is used: VPBank's VietQR Pay fee of 0.3%, excluding VAT, from its schedule effective 1 August 2026 (S27; row T01 in `vpbank-terms.csv`).

Everything else is an assumption. The Assumptions sheet gives, for each, its source and the reason for its value where one is known. Where Proposal §12 gives no reason, the sheet says "Reason for the value: not stated in Proposal §12; to be given by the team".

| Input | Low / Base / High | Reason and source |
|---|---|---|
| Target base (merchants) | 5,000 / 20,000 / 50,000 | The base is about 10% of VPBank's about 200,000 SME customers (S26). Reason for the low and high values not stated in Proposal §12; to be given by the team. The target segment has only a ceiling, not a size (BRD §1.3) |
| Share of reconciliation time saved | 50% / 70% / 80% | Reason for the value not stated in Proposal §12; to be given by the team. Not measured; BRD §7.1 measures it before and after use |
| Value of an hour | VND 25,500 | The 2026 Region I minimum wage (S41), used as a floor, so benefits are understated |
| Merchant's yearly revenue | VND 600m / 1.2bn / 2.4bn | Reason for the value not stated in Proposal §12; to be given by the team. No source for a typical revenue |
| Revenue recovered | 0.05% / 0.15% / 0.30% | Reason for the value not stated in Proposal §12; to be given by the team. No Vietnamese leakage figure exists, and the data package's rates are not used (Case §4: the data package is not evidence of market size or merchant behaviour) |
| Collections moved to VPBank QR | 10% / 20% / 30% | Reason for the value not stated in Proposal §12; to be given by the team. No source |
| Bank's share of the QR fee | 50% | Reason for the value not stated in Proposal §12; to be given by the team. No source |
| Extra average balance per merchant | VND 5m / 15m / 30m | Reason for the value not stated in Proposal §12; to be given by the team. No typical SME balance was found |
| Margin on balances | 3% | Reason for the value not stated in Proposal §12; to be given by the team. No source |
| CapEx | VND 3.0bn / 3.0bn / 3.5bn | A team of six for six months, plus security and integration |
| OpEx per year | VND 2.4bn / 3.0bn / 4.0bn | Reason for the value not stated in Proposal §12; to be given by the team. It covers the run team, cloud and support |
| Variable cost per active merchant per year | VND 250,000 / 200,000 / 150,000 | Reason for the value not stated in Proposal §12; to be given by the team. It covers model usage, onboarding and support together |
| of which AI model usage | VND 27,000 / 54,000 / 107,000 | Estimate from research note 10 (published prices, estimated tokens, a 5% exception rate, VND 26,000 per USD). The base figure is the one the proposal and the BRD state; low and high are note 10's for the low and high revenue |
| Weeks of reconciliation per year | 52 | Reconciliation work comes up in every trading week; note 09 Q5 uses the same 52 weeks (6 hours × 52 weeks × VND 25,500). It reproduces the proposal's 156, 218 and 250 hours. The 1,760 hours per FTE are a different measure: they convert the hours saved into staff |

The method conventions M1 to M6 (CapEx in year 0, discounting at year end, the ROI and NPV formulas, what bank income and value to merchants count, active merchants per year) are not stated in Proposal §12; they were chosen because they reproduce its figures.

The variable cost is split, not increased. In the base case, VND 54,000 is AI model usage and VND 146,000 is left for onboarding and support, which together make the proposal's VND 200,000. Low: 27,000 and 223,000 of 250,000. High: 107,000 and 43,000 of 150,000.

## How each metric is computed

- **Active merchants** in a year = target base × that year's adoption share.
- **Hours saved per merchant per year** = 6 hours × 52 weeks × share saved. **FTEs** = hours saved by all active merchants ÷ 1,760.
- **Value to merchants** = hours saved × value of an hour + revenue × share recovered, for each active merchant, summed over the 3 years, undiscounted.
- **Bank income** = collections moved to QR × 0.3% × the bank's share, plus extra balance × 3% margin, for each active merchant, summed over the 3 years. **Additional deposits** in a year = active merchants × extra balance.
- **Cost** = CapEx + 3 years of fixed OpEx + variable cost per active merchant.
- **ROI for the bank** = (bank income − cost) ÷ cost, over the 3 years, undiscounted.
- **NPV** at the case's 12% = −CapEx in year 0, undiscounted, + the sum over years 1 to 3 of (bank income − fixed OpEx − variable cost) ÷ 1.12^t. The NPV labels on the Summary and Checks sheets take the rate from the Assumptions sheet.

The model counts no lower churn, lower cost to serve or lending, as Proposal §12 says. It does not deduct the QR fee a merchant would pay on moved collections from the value to merchants, and does not add the fees the merchant would stop paying on its current channels.

## Proposal figures against the model

The proposal rounds. Checks section C rounds the model to the proposal's precision and compares; section E compares the model with the exact values in the last column: money and merchants to the unit, hours and FTEs to six decimals, ROI to 0.1 percentage point and the ratio to a hundredth. A check reads OK when the difference is below half a unit of the last place compared, so floating-point noise passes and a real error does not: a VND 40,000,000 error typed over one year's bank income passes the rounded checks and fails four exact ones, and 218.44 hours typed over the base 218.4, or 1,985.49 FTEs over 1,985.454545, fails one.

| Figure | Scenario | Proposal §12 and BRD §7.3 | Model, exact |
|---|---|---:|---:|
| Active merchants in year 3 | Low / Base / High | 4,000 / 16,000 / 40,000 | 4,000 / 16,000 / 40,000 |
| Hours saved per merchant per year | Low / Base / High | 156 / 218 / 250 | 156.0 / 218.4 / 249.6 |
| Hours saved in year 3, as FTEs | Low / Base / High | 355 / 1,985 / 5,673 | 354.545455 / 1,985.454545 / 5,672.727273 |
| Value to merchants over 3 years | Low | VND 32bn | VND 32,085,000,000 |
| | Base | VND 221bn | VND 221,076,000,000 |
| | High | VND 1,017bn | VND 1,017,360,000,000 |
| Bank income over 3 years | Low | VND 1.8bn | VND 1,800,000,000 |
| | Base | VND 24.3bn | VND 24,300,000,000 |
| | High | VND 148.5bn | VND 148,500,000,000 |
| Cost over 3 years | Low | VND 12.1bn | VND 12,075,000,000 |
| | Base | VND 18.0bn | VND 18,000,000,000 |
| | High | VND 26.8bn | VND 26,750,000,000 (rounded half up) |
| ROI for the bank | Low / Base / High | −85% / +35% / +455% | −85.1% / +35.0% / +455.1% |
| NPV at 12% | Low | −VND 8.8bn | −VND 8,821,724,672 |
| | Base | +VND 3.8bn | +VND 3,782,935,496 |
| | High | +VND 91.8bn | +VND 91,805,894,679 |
| Value to merchants ÷ bank income | Base | "about nine times" | 9.10 |

The low scenario loses money (NPV and ROI below zero), as the proposal has it; a check on the Checks sheet fails if it ever turns positive.

## Points to settle before the figures freeze

- In the high scenario, AI model usage takes VND 107,000 of the VND 150,000 per merchant, which leaves VND 43,000 a year for onboarding and support.
- The AI cost is an estimate until the first trial run measures real token counts (research note 10).
