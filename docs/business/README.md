# Business case

What REVIA costs, what it earns for VPBank and the merchants, which VPBank fees it compares with, and the slides that present it.

| File | What it answers |
|---|---|
| [financial-model.xlsx](financial-model.xlsx) | Cost, benefits, ROI and NPV over three years in a low, base and high scenario. The formulas are live: change a value on the Assumptions sheet and every result follows |
| [financial-model.md](financial-model.md) | What each sheet holds, where each input comes from, how each metric is computed, and which inputs the result depends on most |
| [vpbank-terms.csv](vpbank-terms.csv) | VPBank's payment-acceptance terms, 20 rows: 17 figures from its fee schedule effective 1 August 2026 and 3 terms it does not publish, marked as assumptions |
| [vpbank-terms.md](vpbank-terms.md) | The columns of that table, its sources, and why three rows are assumed |
| [slide-storyline.md](slide-storyline.md) | The claim of each of the twelve slides, with the source of every figure |
| [slides/](slides/README.md) | Deliverable 1, the Project Overview: [PowerPoint](slides/REVIA-deck.pptx) and [PDF](slides/REVIA-deck.pdf), with the slide sources and the build script |

The result in short is in [BRD section 7.4](../brd/brd.md#74-financial-feasibility-summary); the inputs are in [BRD Appendix E.2](../brd/brd.md#e2-business-case-inputs).

The product prices its VPBank comparison from an identical copy of the CSV file, [`backend/src/mra/reference/vpbank_terms.csv`](../../backend/src/mra/reference/vpbank_terms.csv). A test fails when the two differ.
