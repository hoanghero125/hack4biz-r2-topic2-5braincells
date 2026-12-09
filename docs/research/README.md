# Research notes

Shared context for this project. The notes are written so that anyone joining the work can pick it up from them alone.

## Reading order

| Note | What it answers | Status |
|---|---|---|
| [01-assignment.md](01-assignment.md) | What are we asked to build, deliver and prove, and how is it marked? | Checked against the case PDF, 9 Dec 2026 |
| [02-dataset.md](02-dataset.md) | What data do we have, how do the tables join, and where are the traps? | Checked against the data package, 9 Dec 2026 |
| [03-payout-rules.md](03-payout-rules.md) | How is the contractual net amount and the expected payout date computed? | Verified: reproduces 50 of 50 practice orders |
| [04-demo-situations.md](04-demo-situations.md) | What do the three fixed demo orders and the two demo merchants look like in the records? | Worked by hand from the records, 9 Dec 2026 |
| [05-exception-landscape.md](05-exception-landscape.md) | Where do the differences and the money sit across all 2,400 orders? | **Preliminary**: a first rough scan |
| [06-decisions.md](06-decisions.md) | What has been decided, by whom, and why? | Living log |
| [07-buildtolaunch.md](07-buildtolaunch.md) | What do the organisers expect from us on the BuildToLaunch platform, and how do its tasks tie to our branches? | From the organisers' guide (9 Dec 2026) and a first look at the team's Space (10 Dec 2026) |

## How these notes work

- **Established or assumed.** Each note says which statements were checked against a source and which are assumptions or first readings.
- **Reproducible figures.** A number comes from the case, from the data package, or from a dated outside source. If it cannot be traced, it does not belong here.
- **Dated.** Each note carries the date it was last checked. The reference cut-off for all findings in the data is the end of 2 December 2026.
- **Kept current.** When a fact changes, fix the note that holds it. New topics get the next number.
- **Dataset is not the market.** Observations from the synthetic data are kept apart from market research, as the assessment criteria require.

## Still to research

1. **The market.** Merchant collections in Vietnam, own-store e-commerce and cash on delivery, household businesses, and what reconciliation costs merchants today. Needed for Business Analysis, the largest assessment area at 30%, and for the market context the BRD must contain.
2. **VPBank's acceptance products.** MerchantQR, POS and SmartPOS, SoftPOS and EcomPay from VPBank's official pages, with dated sources. The package's snapshot has no fees or settlement times.
3. **Every root cause in the records.** A full walk through the 22 codes in `reference/root_causes.csv`, showing which records prove each one. Note 05 is only a first pass.
4. **Solution options.** Alternatives for the product and for the AI's role, compared against the assessment criteria, so the design is chosen and not assumed.

## Open questions

- No clarifications log has been seen. It outranks the case, so the official Q&A channel needs watching.
- Payments with status `held` or `partial` get no expected payout date in the practice set, yet the root-cause catalogue expects them to be judged. The product needs its own documented rule. See [03-payout-rules.md](03-payout-rules.md).
- Which household business becomes the fourth, team-selected demo situation. See [04-demo-situations.md](04-demo-situations.md).
- Card orders whose rail cannot be determined: Appendix A says to use the domestic rail, while the practice set leaves the contractual net blank. We follow Appendix A and label the result as an assumption; the difference is worth raising in the official Q&A channel. See [03-payout-rules.md](03-payout-rules.md).
- On BuildToLaunch: the format of the branch names it gives to tasks, and whether its help button is the official Q&A channel the case refers to. See [07-buildtolaunch.md](07-buildtolaunch.md).
