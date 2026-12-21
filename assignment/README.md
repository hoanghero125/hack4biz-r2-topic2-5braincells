# The assignment

Everything the Hack4Biz Organizing Committee provided for Round 2, Topic 2.

## Files

| File | What it is | In git |
|---|---|---|
| `H4B S1_Round 2_Topic 2_Case.pdf` | The official case study, 11 pages: the case, the submission requirements, the assessment criteria and the appendices | yes |
| `Hướng-dẫn-sử-dụng-Buildtolaunch-Hack4Biz-Vòng-2.pdf` | The organisers' guide to BuildToLaunch, the platform where teams plan, post progress and ask for help during Round 2. 5 pages, in Vietnamese. Summarised in English in [`docs/research/07-buildtolaunch.md`](../docs/research/07-buildtolaunch.md). Its screenshots show people's names, so it stays out of git; every team member can download it from the Dumper in the team's Space | no |
| `dataset/H4B S1_Round 2_Topic 2_dataset.zip` | The data package as delivered | no |
| `dataset/ai-merchant-revenue-assurance/` | The same package, unzipped | no |

The data package and the platform guide are kept out of git. See the root [`README.md`](../README.md) for how to put the data package in place.

## Which source wins

When two sources disagree, the case sets this order:

1. The organisers' **published clarifications log**. Received so far: the deck may have at most 12 slides, cover and closing included (20 December 2026); the BRD body is at most 20 pages, cover and appendices not counted. Questions go to the official Q&A channel, and answers are published to all teams.
2. **The case PDF.** Appendix A (payout rules) and the contract file it points to are binding.
3. **The data package.** Its own README says the case takes priority where the two differ.

Inside the package, `docs/reconciliation-rules.md` is guidance only. The case lets each team choose and justify its own matching approach, tolerances and root-cause reasoning, as long as they are consistent with the contract rules.

## The data package, unzipped

```
ai-merchant-revenue-assurance/
├── README.md             overview of the package (Vietnamese)
├── FOR_TEAMS.md          the task in brief and a suggested order of work (Vietnamese)
├── data/                 source systems: 14 CSV tables, the same tables as one SQLite file, and _manifest.json
├── reference/            contracts, SLA policies, chart of accounts, root-cause catalogue
├── docs/                 data dictionary, reconciliation rules, VPBank merchant-services snapshot
├── samples/              21 worked examples (generated separately, not among the 2,400 orders)
└── practice_set/         50 orders with reference contractual net amounts and expected payout dates
```

The documents and the labels inside the data are in Vietnamese. [`docs/research/02-dataset.md`](../docs/research/02-dataset.md) describes every table in English.

## Checking your copy

| File | SHA-256 |
|---|---|
| `H4B S1_Round 2_Topic 2_Case.pdf` | `54da6e09ab1deb079f7fcfd395f49d5f7ac9e3615c938b3e9672a1696513cef4` |
| `H4B S1_Round 2_Topic 2_dataset.zip` | `49ef3bdaf3eb1662be049ffd65fad50256beff702b7daa66ecb431dc4c38ae36` |
| `Hướng-dẫn-sử-dụng-Buildtolaunch-Hack4Biz-Vòng-2.pdf` | `1a561b11c71a71693633f2ea5c92aa3b3fe33e4993f7e4195e53791aae9fb913` |

The package also carries its own check: `data/_manifest.json` lists the row count and MD5 of each of the 18 CSV files. All 18 matched on 9 December 2026.

## Rules for using this material

- All data is synthetic. Provider, platform and carrier names are labels on synthetic contracts. Their fees and terms are not those companies' real pricing, and not VPBank's.
- The dataset is not evidence of market size or merchant behaviour. Exceptions are deliberately more frequent than in real life. Market claims need their own dated sources.
- Real-world fee schedules must not override the contract file. A different assumption has to be labelled as a market configuration.
- VPBank fees and settlement times are not in the package. Cite a dated source or label the figure as an assumption, and never reuse the sandbox contracts' fees for VPBank.
- Order data holds buyers' names and phone numbers. Mask or minimise them in prompts, logs, claims sent to third parties and the demo video. One merchant's data is never shown to another.
