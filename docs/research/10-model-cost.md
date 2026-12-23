# 10. What the AI costs to run, and which model does which job

**Question:** what does the product's use of a language model cost per exception and per merchant, and which model should do which job so that quality and cost are in balance?

**Status:** costed on 10 December 2026 from the data package and the vendor's published prices. Token counts are estimates and the quality of each model on this task is not yet measured, because no API key was available. Both are replaced by measurements in the build (see "What is measured next").

**Reproduce:** `python3 -I research/dataset-study/scripts/s08_model_cost.py <dataset path>`. Every figure below is printed by that script, in the section named beside it.

## The answer

- **Most orders need no model at all.** 2,033 of the 2,400 orders are clean or only waiting, and the rules settle them (I1).
- **Routine exceptions go to the smallest model, `claude-haiku-5-5`.** That is 318 of the 367 exceptions (I2).
- **Hard exceptions go to the strongest model we use, `claude-opus-5-5`.** A rule marks 49 exceptions (13.4%) as hard before any model is called. A routine case that fails a check is run again on this model.
- **Planned cost: about USD 0.022 per exception, 24% of the first design,** which ran `claude-opus-5-5` on every exception at USD 0.090 (I4).
- **Per merchant, about USD 2 a year in the base case** (VND 54,000), against USD 9.40 (VND 244,000) for the first design (I5).

## Three kinds of number

| Kind | What | Source |
|---|---|---|
| Measured | Orders, exceptions, amounts, hard cases | The data package, classified as in note 08 |
| Published | Prices per million tokens | The vendor's pricing page, read 10 December 2026 |
| Estimate | Tokens per job; the share of routine cases that must be run again; the exception rate in real trading | The design; our assumptions |

## Where a model is called

| Job | How often | Calls a model? |
|---|---|---|
| Compute what is due and when, match records, name a cause, size the money | Every order | No. Rules only |
| Decide that an order is clean or only waiting | 85% of orders in the data | No |
| Investigate an exception and draft the action | Once per exception; again only if its records change | Yes |
| Word the channel advice for a merchant | Once a month per merchant | Yes |
| Check the model's output | Every output | No. Rules only |

## Prices and cost per job (I3)

Prices are USD per million tokens. One investigation is estimated at three requests: a shared prefix of 8,000 tokens read from the cache each time, 6,250 other input tokens and 3,000 output tokens including thinking.

| Model | Input | Output | Cache read | One investigation | One channel advice |
|---|---:|---:|---:|---:|---:|
| `claude-opus-5-5` | 4.00 | 20.00 | 0.20 | USD 0.0898 | USD 0.0828 |
| `claude-sonnet-5-5` | 2.00 | 10.00 | 0.10 | USD 0.0449 | USD 0.0414 |
| `claude-haiku-5-5` | 0.10 | 0.50 | 0.01 | USD 0.0024 | USD 0.0021 |

`claude-opus-5-5` costs 38 times as much as `claude-haiku-5-5` per investigation.

## Which exceptions are hard (I2)

A rule decides this from the records, before any model is called.

| Signal | Orders |
|---|---:|
| Two identifiers point at different orders | 16 |
| The card rail had to be assumed | 4 |
| The amount rests on a projected date (a held payment) | 15 |
| More than VND 1,000,000 is at stake on the order | 19 |
| Any of the four | 49 |

The last signal uses the order's exposure. That is simpler than the approval rule, which looks at the amount of the proposed action, and the two differ on one order in the data (ORD-01801). Needing a second approver does not make a case hard: 175 routine cases need one only because they change the books.

A routine case is also run again on the upper model when the small model's result fails a check: the checker rejects it, it disagrees with the rule engine, it reports low confidence, or the model declines. How often that happens is not known yet. The plan assumes 10%.

## The designs compared (I4)

| Design | Per exception | Share of design A | All 367 exceptions |
|---|---:|---:|---:|
| A. `claude-opus-5-5` on every exception (the first design) | USD 0.0898 | 100% | USD 32.96 |
| B. `claude-sonnet-5-5` on every exception | USD 0.0449 | 50% | USD 16.48 |
| C. `claude-haiku-5-5` on every exception | USD 0.0024 | 3% | USD 0.87 |
| **D. Routed: Haiku, hard cases on Opus, 10% run again** | **USD 0.0218** | **24%** | **USD 8.01** |
| E. Routed: Haiku, hard cases on Sonnet, 10% run again | USD 0.0119 | 13% | USD 4.38 |

Two findings shape the decision.

1. **The upper model is the bill.** In design D it is 91% of the spend. What matters is how many cases reach it and which model it is; the routine tier is almost free.
2. **Batching and a second code path are not worth it.** Supplying the records up front and using the half-price batch interface would save USD 0.0014 per routine case. One loop with a model name per tier keeps the code simple.

If the small model fails more often than assumed, design D degrades slowly: at 30% run again it costs USD 0.037 per exception, still 42% of design A.

## Per merchant per year (I5)

Orders a year are yearly revenue divided by the mean order value in the data (VND 641,192). The revenue cases are the business case's. The data package's exception rate of 15.3% was built to contain exceptions; 5% and 2% are our assumptions for real trading. Each figure includes twelve channel advices. Amounts in VND use VND 26,000 to the US dollar. That is an assumption, rounded from Vietcombank's selling rate of 26,010 on 27 November 2026 as listed by the rate aggregator [stockbiz.vn](https://stockbiz.vn/en/exchange-rates).

| Revenue a year | Exception rate | Exceptions a year | A. All Opus | D. Routed, Opus | E. Routed, Sonnet | C. All Haiku |
|---|---:|---:|---:|---:|---:|---:|
| VND 1.2bn (base) | 2% | 37 | VND 113,000 | VND 22,000 | VND 12,000 | VND 3,000 |
| VND 1.2bn (base) | 5% | 94 | VND 244,000 | VND 54,000 | VND 30,000 | VND 6,000 |
| VND 1.2bn (base) | 15.3% | 286 | VND 694,000 | VND 163,000 | VND 89,000 | VND 18,000 |
| VND 600m (low) | 5% | 47 | VND 135,000 | VND 27,000 | VND 15,000 | VND 4,000 |
| VND 2.4bn (high) | 5% | 187 | VND 463,000 | VND 107,000 | VND 59,000 | VND 12,000 |

The evaluation run of 17 December 2026 measured USD 0.0306 per exception at published prices, and the business case has used that figure in place of this table's estimate since 22 December 2026 ([financial model](../business/financial-model.md)).

The business case allows VND 200,000 per active merchant a year for model usage, onboarding and support together. Design A alone would exceed that in the base case. Design D uses about a quarter of it.

## The decision

Design D, with the upper model open to one step down.

| Job | Model | Why |
|---|---|---|
| Routine exception | `claude-haiku-5-5` | The rules already hold the cause and the amount. The model reads the records, names the cause on its own and writes the explanation and the draft. A failure that shows as a checker rejection, a disagreement, low confidence or a refusal is run again. Weak wording that names the right cause is not caught this way (see Limits) |
| Hard exception, and any routine case that failed a check | `claude-opus-5-5` | Conflicting or uncertain evidence, or more than VND 1,000,000 at stake. This is where a wrong reading costs most. Hard cases are 13% of exceptions; with the assumed re-runs, about 22% of exceptions reach this model |
| Channel advice | `claude-haiku-5-5` | Wording over figures the rules have already computed |

`claude-sonnet-5-5` is the candidate to replace `claude-opus-5-5` on the hard cases (design E). It is adopted only if it meets the same bar on those cases in the comparison below.

## What is measured next

| Measurement | Cost | What it settles |
|---|---:|---|
| A 20-case trial run on each tier | about USD 2 | Real token counts, which replace the estimates here |
| Every one of the 467 evaluation cases on each of the three models, once | about USD 64 | Agreement with the rule engine per cause and per model; cost and time per case |
| The routed result, assembled from the stored runs of that comparison | nothing more | How often a routine case would be run again; whether routing matches all-Opus agreement. A real routed pass, about USD 10, runs on the release commit |

A cause stays on the small model only if, on that cause, three things hold: the small model agrees with the rule engine as often as `claude-opus-5-5` does, or within one case of it; it gives no in-window order a component that chases money and no order whose decision is a wait any component other than `WAIT`; and its answers pass the checker as often. Each cause rests on 15 to 30 cases from one run, so a difference of one case is treated as noise, and a larger difference moves the cause to the upper model. The routing table is configuration, so this changes no code.

The build itself is estimated at USD 140 with these runs included, against USD 287 for the first design (I6). About USD 30 of that is a reserve for repeating the routed pass if the prompt changes after the comparison.

## Limits

- **Token counts are estimates.** Prices are published, but the tokens per case come from the design, not from a run.
- **One estimate is used for all three models.** The comparison assumes each model reads and writes the same number of tokens in the same number of turns. A smaller model may take more turns, and models can count the same text differently, so "38 times" is a ratio of prices, not of measured bills.
- **Quality is not measured yet.** No model has been run on these cases. The routing above is a plan that the comparison confirms or changes.
- **Agreement does not measure wording.** A draft can agree with the rule engine and still read poorly. The team reads a sample of drafts from each tier before the figures are frozen.
- **The exception rate in real trading is unknown.** The market research found no measurement, so the table gives three rates.
- **Repeated patterns are not counted.** In real volumes one explanation may cover many orders of one merchant with one cause. With about 60 orders per merchant the data is too thin to size that saving.
