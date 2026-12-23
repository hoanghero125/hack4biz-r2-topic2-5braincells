# Research notes

Shared context for this project. The notes are written so that anyone joining the work can pick it up from them alone.

## Reading order

| Note | What it answers | Status |
|---|---|---|
| [01-assignment.md](01-assignment.md) | What are we asked to build, deliver and prove, and how is it marked? | Checked against the case PDF, 9 Dec 2026 |
| [02-dataset.md](02-dataset.md) | What data do we have, how do the tables join, and where are the traps? | Checked against the data package, 9 Dec 2026 |
| [03-payout-rules.md](03-payout-rules.md) | How is the contractual net amount and the expected payout date computed? | Verified: reproduces 50 of 50 practice orders |
| [04-demo-situations.md](04-demo-situations.md) | What do the three fixed demo orders and the two demo merchants look like in the records? | Worked by hand from the records, 9 Dec 2026 |
| [05-exception-landscape.md](05-exception-landscape.md) | Where do the differences and the money sit across all 2,400 orders? | **Superseded by 08**; kept as the record of the first rough scan |
| [06-decisions.md](06-decisions.md) | What has been decided, by whom, and why? | Living log |
| [07-buildtolaunch.md](07-buildtolaunch.md) | What do the organisers expect from us on the BuildToLaunch platform, and how do its tasks tie to our branches? | From the organisers' guide (9 Dec 2026), a first look at the team's Space (10 Dec 2026) and the platform's help text after the repository was connected (14 Dec 2026) |
| [08-dataset-study.md](08-dataset-study.md) | How does each of the 21 root causes (the catalogue has 22 codes, one of them `NONE`) show up in the records, how is it sized, and which rules are our own? | Classification re-derived independently on all 2,400 orders, 10 Dec 2026. Scripts in [`research/dataset-study/scripts/`](../../research/dataset-study/scripts/) |
| [09-market-research.md](09-market-research.md) | What does dated outside evidence say about the market, the rules and VPBank's products? | 65 sources; 16 key claims re-checked against their sources, 10 Dec 2026 |
| [10-model-cost.md](10-model-cost.md) | What does the AI cost per exception and per merchant, and which model should do which job? | Costed from the data's volumes and the vendor's published prices on 10 Dec 2026. Token counts are estimates made before the build; the measured cost and quality are in [`agent-eval.md`](../generated/agent-eval.md) |
| [11-market-sme-multichannel.md](11-market-sme-multichannel.md) | What does dated evidence say about multi-channel SME retailers, the customer agreed on 14 Dec 2026 and changed on 21 Dec 2026 (D-42)? | 39 sources, all re-opened by a second reader on 15 Dec 2026; no source counts the segment or measures its reconciliation time, and the note says so |
| [12-brd-sources.csv](12-brd-sources.csv) | What does each source added for the BRD support (N40 to N77, S25, S67, S68)? | 40 pages; 38 opened and compared with the BRD's words on 22 Dec 2026, when nine wordings were corrected, N76 and N77 read on 23 Dec 2026 |
| [13-agent-beyond-rules.csv](13-agent-beyond-rules.csv) | In which answers does the agent say something the rules' text does not? | 108 of the 333 answers approvers see: 58 name a further step, 35 the book entry beside the action, 15 ask which of two orders a payment belongs to. Counted from the stored run, 23 Dec 2026; the agent's own words, with the values it cites filled in |

## How these notes work

- **Established or assumed.** Each note says which statements were checked against a source and which are assumptions or first readings.
- **Reproducible figures.** A number comes from the case, from the data package, or from a dated outside source. If it cannot be traced, it does not belong here.
- **Dated.** Each note carries the date it was last checked. The reference cut-off for all findings in the data is the end of 2 December 2026.
- **Kept current.** When a fact changes, fix the note that holds it. New topics get the next number.
- **Dataset is not the market.** Observations from the synthetic data are kept apart from market research, as the assessment criteria require.

## What the evidence does not cover

1. **Gaps in the market evidence** ([09](09-market-research.md), "Five biggest gaps"): no Vietnamese measurement of reconciliation time or leakage, no sizing of own-store sellers, and VPBank's settlement times and reconciliation data are not public.
2. **Legal texts not read at source:** Circular 25/2025/TT-NHNN and Decree 70/2025/ND-CP.
3. **Card disputes:** chargeback evidence requirements and the NAPAS rules for domestic cards.

The solution itself, with the alternatives considered, is in [`docs/proposal/`](../proposal/). The team's agreed product proposal, in Vietnamese (customer, users, problem and solution, agreed 14 December 2026), is [`revia-de-xuat-nhom.md`](../proposal/revia-de-xuat-nhom.md) in the same folder, and it wins over the solution proposal where the two differ on the product, except on the customer, which BRD section 1.2 now sets (D-42).

## Open questions

- The organisers' clarifications outrank the case. Those received are listed in [`assignment/README.md`](../../assignment/README.md).
- Mis-linked payments: the payer's name contradicts the gateway reference on all 8. We follow the gateway reference for the link and send every such case to human review; the conflict is worth raising in the official Q&A channel. See [08-dataset-study.md](08-dataset-study.md), D10.
- Card orders whose rail cannot be determined: Appendix A says to use the domestic rail, while the practice set leaves the contractual net blank. We follow Appendix A and label the result as an assumption; also worth raising. See [03-payout-rules.md](03-payout-rules.md).
- Held and partly paid orders get no expected payout date in the practice set. We use our own projected date, labelled as ours. See [08-dataset-study.md](08-dataset-study.md), "Rule choices".
- On BuildToLaunch: whether its help button is the official Q&A channel the case refers to, and the branch names it gives to tasks, which could not be read on 14 December. See [07-buildtolaunch.md](07-buildtolaunch.md).
