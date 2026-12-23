# Agent evaluation

This report measures the investigating agent against the rule engine, from the runs stored by `mra agent run`; no model was called to write it. A case is correct when the primary cause in the agent's answer is the one the rule engine found for the same order. That is agreement with the rule engine, not accuracy against an outside truth. Runs that failed (a timeout, a refusal, an answer that does not fit the schema) are reported apart in their own tables and are never counted as a wrong answer. Each exception order is counted once, by its latest stored case; earlier attempts are counted separately. Not in this report (architecture 4.10): the control orders and the repeated runs, which have their own report (`docs/generated/agent-controls.md`), the model comparison and the routed result, the oracle and null-agent wiring checks, the hand-verified cases, the separate metrics other than those below, and the commit in the stamp. A rate is shown as a count over a total and a percentage with two decimals. The interval is the Wilson score interval; where the rate is 100% its lower bound is the figure to read. A group of few cases is marked low volume or indicative.

## Stamp

### What the figures describe

| Item | Value |
|---|---|
| Rule run | 3aa782463fc0728f |
| Cases | 367 |
| Prompt version | fe8853f69105 |
| Routine tier: model asked | claude-haiku-5-5 (effort medium) |
| Upper tier: model asked | claude-opus-5-5 (effort medium) |

## Coverage

### Exception orders and stored cases

_A case is counted once, by its latest stored case of this rule run._

| Group | Orders | Share |
|---|---|---|
| Cases with a stored latest attempt | 367 | 367/367 = 100.00% |
| Cases not stored | 0 | 0/367 = 0.00% |
| Exception orders of the run | 367 | 367/367 = 100.00% |

### Stored cases of orders that are not exceptions of the run

_These are left out of every figure._

| Group | Cases |
|---|---|
| Stored cases outside the exception set | 0 |

## What is shown

### What the case shows

_LIVE: the agent's answer. RULES_ONLY: the rule engine's own text. NO_ACTION: nothing is to be done. NOTHING: no answer can be shown._

| Shown | Cases | Share |
|---|---|---|
| LIVE | 333 | 333/367 = 90.74% |
| RULES_ONLY | 34 | 34/367 = 9.26% |
| NO_ACTION | 0 | 0/367 = 0.00% |
| NOTHING | 0 | 0/367 = 0.00% |
| Stored cases | 367 | 367/367 = 100.00% |

## Agreement with the rule engine

### Agreement of the answer's primary cause with the rule engine's

_The denominator is stated in each row. The interval is the 95% Wilson score interval (z = 1.96). The upper tier runs again when the routine answer disagrees with the rule engine, has no opinion, is rejected by the checker or does not fit the schema, so the latest answer includes that second run; the first row is the routine tier's answer before it. The last row counts the agreeing latest answers that are not shown live._

| Denominator | Agreeing cases | Interval, lower bound | Interval, upper bound |
|---|---|---|---|
| Routine tier, first answer of each case (before any second run; failed runs apart) | 335/360 = 93.06% | 89.95% | 95.25% |
| Latest answer, cases with an answer | 367/367 = 100.00% | 98.96% | 100.00% |
| Latest answer, all stored cases (a case with no answer does not agree) | 367/367 = 100.00% | 98.96% | 100.00% |
| Agreeing latest answers not shown live (see the table of why a case is not shown live) | 34/367 = 9.26% | - | - |

### The routine tier's first answer of each stored case, by agreement

_Counted by case, before any second run. A run that failed has no answer; its failure class is shown._

| First answer | Cases | Share |
|---|---|---|
| AGREE | 335 | 335/367 = 91.28% |
| PARTIAL | 0 | 0/367 = 0.00% |
| DISAGREE | 16 | 16/367 = 4.36% |
| NO_OPINION | 9 | 9/367 = 2.45% |
| No answer: BAD_SCHEMA | 7 | 7/367 = 1.91% |
| Stored cases | 367 | 367/367 = 100.00% |

### Answers by agreement

_Over the cases where the agent gave an answer._

| Agreement | Cases | Share |
|---|---|---|
| AGREE | 367 | 367/367 = 100.00% |
| PARTIAL | 0 | 0/367 = 0.00% |
| DISAGREE | 0 | 0/367 = 0.00% |
| NO_OPINION | 0 | 0/367 = 0.00% |
| Cases with an answer | 367 | 367/367 = 100.00% |

### Cases with no answer to score

_Counted by case. Not mixed into the score._

| Why | Cases |
|---|---|
| Stored cases with no answer | 0 |

### Agreement per cause of the rule engine

_Each row holds few cases; read it as indicative. A row below the minimum sample is low volume._

| Rule engine's primary cause | Exception orders | Not stored | No answer | Answered | AGREE | PARTIAL | DISAGREE | NO_OPINION | Agreement over the answers | Reading |
|---|---|---|---|---|---|---|---|---|---|---|
| CANCEL_NOT_REFUNDED | 15 | 0 | 0 | 15 | 15 | 0 | 0 | 0 | 15/15 = 100.00% | indicative |
| CASH_DRAWER_SHORT | 15 | 0 | 0 | 15 | 15 | 0 | 0 | 0 | 15/15 = 100.00% | indicative |
| CHARGEBACK | 15 | 0 | 0 | 15 | 15 | 0 | 0 | 0 | 15/15 = 100.00% | indicative |
| COD_NOT_REMITTED | 25 | 0 | 0 | 25 | 25 | 0 | 0 | 0 | 25/25 = 100.00% | indicative |
| COMMISSION_NOT_ACCRUED | 25 | 0 | 0 | 25 | 25 | 0 | 0 | 0 | 25/25 = 100.00% | indicative |
| DUPLICATE_CAPTURE | 15 | 0 | 0 | 15 | 15 | 0 | 0 | 0 | 15/15 = 100.00% | indicative |
| FALSE_PAYMENT_SUCCESS | 15 | 0 | 0 | 15 | 15 | 0 | 0 | 0 | 15/15 = 100.00% | indicative |
| FEE_NOT_ACCRUED | 30 | 0 | 0 | 30 | 30 | 0 | 0 | 0 | 30/30 = 100.00% |  |
| FEE_OVERCHARGE | 15 | 0 | 0 | 15 | 15 | 0 | 0 | 0 | 15/15 = 100.00% | indicative |
| ORDER_MAPPING_ERROR | 16 | 0 | 0 | 16 | 16 | 0 | 0 | 0 | 16/16 = 100.00% | indicative |
| PARTIAL_PAYMENT | 18 | 0 | 0 | 18 | 18 | 0 | 0 | 0 | 18/18 = 100.00% | indicative |
| PAYOUT_NETTING | 15 | 0 | 0 | 15 | 15 | 0 | 0 | 0 | 15/15 = 100.00% | indicative |
| PLATFORM_SUBSIDY_MISSING | 18 | 0 | 0 | 18 | 18 | 0 | 0 | 0 | 18/18 = 100.00% | indicative |
| PROVIDER_HOLD | 15 | 0 | 0 | 15 | 15 | 0 | 0 | 0 | 15/15 = 100.00% | indicative |
| REFUND_NOT_SYNCED | 20 | 0 | 0 | 20 | 20 | 0 | 0 | 0 | 20/20 = 100.00% | indicative |
| SETTLEMENT_LATE | 25 | 0 | 0 | 25 | 25 | 0 | 0 | 0 | 25/25 = 100.00% | indicative |
| SHIPPING_OMITTED | 15 | 0 | 0 | 15 | 15 | 0 | 0 | 0 | 15/15 = 100.00% | indicative |
| STALE_FEE_SCHEDULE | 15 | 0 | 0 | 15 | 15 | 0 | 0 | 0 | 15/15 = 100.00% | indicative |
| TRANSFER_UNMATCHED | 25 | 0 | 0 | 25 | 25 | 0 | 0 | 0 | 25/25 = 100.00% | indicative |
| WITHHOLDING_NOT_ACCRUED | 15 | 0 | 0 | 15 | 15 | 0 | 0 | 0 | 15/15 = 100.00% | indicative |
| All | 367 | 0 | 0 | 367 | 367 | 0 | 0 | 0 | 367/367 = 100.00% |  |

### Agreement per difference type of the rule engine

_The same columns, grouped by the type of difference the rule engine found._

| Rule engine's difference type | Exception orders | Not stored | No answer | Answered | AGREE | PARTIAL | DISAGREE | NO_OPINION | Agreement over the answers | Reading |
|---|---|---|---|---|---|---|---|---|---|---|
| BOOKKEEPING | 156 | 0 | 0 | 156 | 156 | 0 | 0 | 0 | 156/156 = 100.00% |  |
| EXCESS | 30 | 0 | 0 | 30 | 30 | 0 | 0 | 0 | 30/30 = 100.00% |  |
| LOSS | 181 | 0 | 0 | 181 | 181 | 0 | 0 | 0 | 181/181 = 100.00% |  |
| All | 367 | 0 | 0 | 367 | 367 | 0 | 0 | 0 | 367/367 = 100.00% |  |

## Not mixed into the score

### Live runs that failed, by failure class

_Counted by run, over the live runs of the latest cases. A failed run has no answer and is not scored. A case whose routine run failed can still be answered by the upper tier: the next table counts cases._

| Failure class | Routine tier | Upper tier | Both tiers |
|---|---|---|---|
| BAD_SCHEMA | 7 | 0 | 7 |
| Failed live runs | 7 | 0 | 7 |

### Cases that had a failed live run, by whether the case has an answer

_Counted by case. A case answered by the upper tier after a failed routine run is in the agreement figures; a case with no answer is not._

| Case | Cases |
|---|---|
| A failed run, and an answer from another run | 7 |
| A failed run, and no answer | 0 |
| Cases with a failed live run | 7 |

### Earlier attempts replaced by a later case of the same order

_Counted here only; every other table holds the latest case of each order._

| Last live run of the earlier case | Cases |
|---|---|
| Live run failed: BAD_SCHEMA | 28 |
| Live run failed: TIMEOUT | 8 |
| Earlier cases replaced | 36 |

## Tiers

### Cases by the tiers that ran

| Shape | Cases | Share |
|---|---|---|
| Routine tier alone, answered | 227 | 227/367 = 61.85% |
| Routine tier alone, no answer | 0 | 0/367 = 0.00% |
| Escalated to the upper tier | 140 | 140/367 = 38.15% |
| No live run | 0 | 0/367 = 0.00% |
| Another shape | 0 | 0/367 = 0.00% |
| Stored cases | 367 | 367/367 = 100.00% |

### Escalated cases by the reasons of the escalation

_A case may have two reasons; each case is in one row._

| Reasons | Cases |
|---|---|
| BAD_SCHEMA | 7 |
| CHECK_REJECTED | 108 |
| CHECK_REJECTED + DISAGREE | 16 |
| CHECK_REJECTED + NO_OPINION | 6 |
| NO_OPINION | 3 |
| Escalated cases | 140 |

### Escalated cases naming each reason

_A case naming two reasons is in two rows, so the rows do not add up to the escalated cases._

| Reason | Cases |
|---|---|
| REFUSAL | 0 |
| BAD_SCHEMA | 7 |
| CHECK_REJECTED | 130 |
| PARTIAL | 0 |
| DISAGREE | 16 |
| NO_OPINION | 9 |

### Outcome on the upper tier of the escalated cases

| Outcome | Cases |
|---|---|
| Accepted | 115 |
| Accepted with warnings | 14 |
| Accepted, routed to a person | 0 |
| Rejected | 11 |
| Failed (no usable result) | 0 |
| No upper run stored | 0 |
| Escalated cases | 140 |

### The model that served each tier

_The model served is compared with the model asked on every live run._

| Tier | Model asked | Effort | Live runs | Served as asked | Served another model | No model recorded |
|---|---|---|---|---|---|---|
| routine | claude-haiku-5-5 | medium | 367 | 367 | 0 | 0 |
| upper | claude-opus-5-5 | medium | 140 | 140 | 0 | 0 |
| All |  |  | 507 | 507 | 0 | 0 |

### Runs served by a model other than the one asked

_Empty when every run was served by the model asked._

| Tier | Model asked | Model served | Live runs |
|---|---|---|---|

## Checker

### Live runs each checker rule fired on, per tier

_A run can fire several rules, so the rows do not add up._

| Rule | Routine tier | Upper tier |
|---|---|---|
| C1 | 7/367 = 1.91% | 0/140 = 0.00% |
| C2 | 84/367 = 22.89% | 5/140 = 3.57% |
| C3 | 37/367 = 10.08% | 6/140 = 4.29% |
| C4 | 0/367 = 0.00% | 0/140 = 0.00% |
| C5 | 24/367 = 6.54% | 0/140 = 0.00% |
| C6 | 0/367 = 0.00% | 0/140 = 0.00% |
| C7 | 11/367 = 3.00% | 0/140 = 0.00% |
| C8 | 0/367 = 0.00% | 0/140 = 0.00% |
| C9 | 0/367 = 0.00% | 0/140 = 0.00% |
| C10 | 0/367 = 0.00% | 0/140 = 0.00% |
| C11 | 18/367 = 4.90% | 14/140 = 10.00% |

### Disposition of each live run, per tier

| Disposition | Routine tier | Upper tier | Both tiers |
|---|---|---|---|
| PASS | 221 | 115 | 336 |
| PASS_WITH_WARNINGS | 9 | 14 | 23 |
| ROUTE_TO_PERSON | 0 | 0 | 0 |
| REJECT | 130 | 11 | 141 |
| FAILED | 7 | 0 | 7 |
| Live runs | 367 | 140 | 507 |

## Why a case is not shown live

### Cases shown from the rule engine's own text

_Each case is in one row, in the first group that fits. C11 looks for words about collecting money and does not read a negation, so a sentence advising not to ask the customer to pay again is replaced too._

| Group | Detail | Cases |
|---|---|---|
| Rejected on both tiers | Both runs rejected | 10 |
| Text replaced after a warning | C11 | 23 |
| Anything else | Last live run (upper tier): REJECT, agreement AGREE | 1 |
| RULES_ONLY cases |  | 34 |

## Cost, tokens and time

### Cost per case, in US dollars

_From the stored micro-cents. A routine or upper row counts runs; the last row counts cases that ran live and adds both tiers of a case. Failed runs are included._

| Scope | Number | Total | Mean | Median | Maximum |
|---|---|---|---|---|---|
| Routine run | 367 | 1.169764 | 0.003187 | 0.003084 | 0.005803 |
| Upper run | 140 | 9.580799 | 0.068434 | 0.064918 | 0.137894 |
| Per case, both tiers | 367 | 10.750563 | 0.029293 | 0.003797 | 0.140038 |

### Cost of the latest cases and of the earlier attempts

_Each stored run is counted once._

| Group | Total |
|---|---|
| Latest cases (the report) | 10.750563 |
| Earlier attempts (not in the score) | 0.100537 |
| All stored runs of these orders | 10.851100 |

### The latest cases with cache writes at their published price

_The stored costs price a token written to the prompt cache as an input token; the published price of a five-minute cache write is higher (`cache_write_bps`)._

| Part | Total |
|---|---|
| As stored: a cache write priced as input | 10.750563 |
| At the published prices | 11.238470 |

### Tokens by kind

_Live runs of the latest cases._

| Kind | Routine tier | Upper tier | Both tiers |
|---|---|---|---|
| Input | 2,852 | 1,132 | 3,984 |
| Output | 1,761,449 | 318,643 | 2,080,092 |
| Cache write | 1,185,405 | 458,271 | 1,643,676 |
| Cache read | 17,021,408 | 6,851,636 | 23,873,044 |

### Time per case, in seconds

_From the start and end times of each stored run; runs of the two tiers of a case follow each other. Several cases ran at once, so the total is not the wall time._

| Scope | Number | Total | Mean | Median | Maximum |
|---|---|---|---|---|---|
| Routine run | 367 | 8499.80 | 23.16 | 22.70 | 42.23 |
| Upper run | 140 | 3058.99 | 21.85 | 20.98 | 37.24 |
| Per case, both tiers | 367 | 11558.79 | 31.50 | 28.11 | 68.93 |
