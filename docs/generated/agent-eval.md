# Agent evaluation

This report measures the investigating agent against the rule engine, from the runs stored by `mra agent run`; no model was called to write it. A case is correct when the primary cause in the agent's answer is the one the rule engine found for the same order. That is agreement with the rule engine, not accuracy against an outside truth. Runs that failed (a timeout, a refusal, an answer that does not fit the schema) are reported apart in their own tables and are never counted as a wrong answer. Each exception order is counted once, by its latest stored case; earlier attempts are counted separately. A rate is shown as a count over a total and a percentage with two decimals. The interval is the Wilson score interval; where the rate is 100% its lower bound is the figure to read. A group of few cases is marked low volume or indicative.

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
| LIVE | 310 | 310/367 = 84.47% |
| RULES_ONLY | 57 | 57/367 = 15.53% |
| NO_ACTION | 0 | 0/367 = 0.00% |
| NOTHING | 0 | 0/367 = 0.00% |
| Stored cases | 367 | 367/367 = 100.00% |

## Agreement with the rule engine

### Agreement of the answer's primary cause with the rule engine's

_The denominator is stated in each row. The interval is the 95% Wilson score interval (z = 1.96)._

| Denominator | Agreeing cases | Interval, lower bound | Interval, upper bound |
|---|---|---|---|
| Cases with an answer | 339/339 = 100.00% | 98.88% | 100.00% |
| All stored cases (a case with no answer does not agree) | 339/367 = 92.37% | 89.19% | 94.67% |

### Answers by agreement

_Over the cases where the agent gave an answer._

| Agreement | Cases | Share |
|---|---|---|
| AGREE | 339 | 339/339 = 100.00% |
| PARTIAL | 0 | 0/339 = 0.00% |
| DISAGREE | 0 | 0/339 = 0.00% |
| NO_OPINION | 0 | 0/339 = 0.00% |
| Cases with an answer | 339 | 339/339 = 100.00% |

### Cases with no answer to score

_Not mixed into the score._

| Why | Cases |
|---|---|
| Live run failed: BAD_SCHEMA | 28 |
| Stored cases with no answer | 28 |

### Agreement per cause of the rule engine

_Each row holds few cases; read it as indicative. A row below the minimum sample is low volume._

| Rule engine's primary cause | Exception orders | Not stored | No answer | Answered | AGREE | PARTIAL | DISAGREE | NO_OPINION | Agreement over the answers | Reading |
|---|---|---|---|---|---|---|---|---|---|---|
| CANCEL_NOT_REFUNDED | 15 | 0 | 0 | 15 | 15 | 0 | 0 | 0 | 15/15 = 100.00% | indicative |
| CASH_DRAWER_SHORT | 15 | 0 | 2 | 13 | 13 | 0 | 0 | 0 | 13/13 = 100.00% | indicative |
| CHARGEBACK | 15 | 0 | 1 | 14 | 14 | 0 | 0 | 0 | 14/14 = 100.00% | indicative |
| COD_NOT_REMITTED | 25 | 0 | 1 | 24 | 24 | 0 | 0 | 0 | 24/24 = 100.00% | indicative |
| COMMISSION_NOT_ACCRUED | 25 | 0 | 1 | 24 | 24 | 0 | 0 | 0 | 24/24 = 100.00% | indicative |
| DUPLICATE_CAPTURE | 15 | 0 | 0 | 15 | 15 | 0 | 0 | 0 | 15/15 = 100.00% | indicative |
| FALSE_PAYMENT_SUCCESS | 15 | 0 | 7 | 8 | 8 | 0 | 0 | 0 | 8/8 = 100.00% | indicative |
| FEE_NOT_ACCRUED | 30 | 0 | 0 | 30 | 30 | 0 | 0 | 0 | 30/30 = 100.00% |  |
| FEE_OVERCHARGE | 15 | 0 | 0 | 15 | 15 | 0 | 0 | 0 | 15/15 = 100.00% | indicative |
| ORDER_MAPPING_ERROR | 16 | 0 | 0 | 16 | 16 | 0 | 0 | 0 | 16/16 = 100.00% | indicative |
| PARTIAL_PAYMENT | 18 | 0 | 0 | 18 | 18 | 0 | 0 | 0 | 18/18 = 100.00% | indicative |
| PAYOUT_NETTING | 15 | 0 | 0 | 15 | 15 | 0 | 0 | 0 | 15/15 = 100.00% | indicative |
| PLATFORM_SUBSIDY_MISSING | 18 | 0 | 1 | 17 | 17 | 0 | 0 | 0 | 17/17 = 100.00% | indicative |
| PROVIDER_HOLD | 15 | 0 | 6 | 9 | 9 | 0 | 0 | 0 | 9/9 = 100.00% | indicative |
| REFUND_NOT_SYNCED | 20 | 0 | 1 | 19 | 19 | 0 | 0 | 0 | 19/19 = 100.00% | indicative |
| SETTLEMENT_LATE | 25 | 0 | 3 | 22 | 22 | 0 | 0 | 0 | 22/22 = 100.00% | indicative |
| SHIPPING_OMITTED | 15 | 0 | 1 | 14 | 14 | 0 | 0 | 0 | 14/14 = 100.00% | indicative |
| STALE_FEE_SCHEDULE | 15 | 0 | 0 | 15 | 15 | 0 | 0 | 0 | 15/15 = 100.00% | indicative |
| TRANSFER_UNMATCHED | 25 | 0 | 4 | 21 | 21 | 0 | 0 | 0 | 21/21 = 100.00% | indicative |
| WITHHOLDING_NOT_ACCRUED | 15 | 0 | 0 | 15 | 15 | 0 | 0 | 0 | 15/15 = 100.00% | indicative |
| All | 367 | 0 | 28 | 339 | 339 | 0 | 0 | 0 | 339/339 = 100.00% |  |

### Agreement per difference type of the rule engine

_The same columns, grouped by the type of difference the rule engine found._

| Rule engine's difference type | Exception orders | Not stored | No answer | Answered | AGREE | PARTIAL | DISAGREE | NO_OPINION | Agreement over the answers | Reading |
|---|---|---|---|---|---|---|---|---|---|---|
| BOOKKEEPING | 156 | 0 | 7 | 149 | 149 | 0 | 0 | 0 | 149/149 = 100.00% |  |
| EXCESS | 30 | 0 | 0 | 30 | 30 | 0 | 0 | 0 | 30/30 = 100.00% |  |
| LOSS | 181 | 0 | 21 | 160 | 160 | 0 | 0 | 0 | 160/160 = 100.00% |  |
| All | 367 | 0 | 28 | 339 | 339 | 0 | 0 | 0 | 339/339 = 100.00% |  |

## Not mixed into the score

### Live runs that failed, by failure class

_Runs of the latest cases. A failed run has no answer and is not scored._

| Failure class | Routine tier | Upper tier | Both tiers |
|---|---|---|---|
| BAD_SCHEMA | 28 | 0 | 28 |
| Failed live runs | 28 | 0 | 28 |

### Earlier attempts replaced by a later case of the same order

_Counted here only; every other table holds the latest case of each order._

| Last live run of the earlier case | Cases |
|---|---|
| Live run failed: TIMEOUT | 8 |
| Earlier cases replaced | 8 |

## Tiers

### Cases by the tiers that ran

| Shape | Cases | Share |
|---|---|---|
| Routine tier alone, answered | 216 | 216/367 = 58.86% |
| Routine tier alone, no answer | 28 | 28/367 = 7.63% |
| Escalated to the upper tier | 123 | 123/367 = 33.51% |
| No live run | 0 | 0/367 = 0.00% |
| Another shape | 0 | 0/367 = 0.00% |
| Stored cases | 367 | 367/367 = 100.00% |

### Escalated cases by the reasons of the escalation

_A case may have two reasons; each case is in one row._

| Reasons | Cases |
|---|---|
| CHECK_REJECTED | 101 |
| CHECK_REJECTED + DISAGREE | 14 |
| CHECK_REJECTED + NO_OPINION | 5 |
| NO_OPINION | 3 |
| Escalated cases | 123 |

### Escalated cases naming each reason

_A case naming two reasons is in two rows, so the rows do not add up to the escalated cases._

| Reason | Cases |
|---|---|
| REFUSAL | 0 |
| CHECK_REJECTED | 120 |
| PARTIAL | 0 |
| DISAGREE | 14 |
| NO_OPINION | 8 |

### Outcome on the upper tier of the escalated cases

| Outcome | Cases |
|---|---|
| Accepted | 102 |
| Accepted with warnings | 10 |
| Accepted, routed to a person | 0 |
| Rejected | 11 |
| Failed (no usable result) | 0 |
| No upper run stored | 0 |
| Escalated cases | 123 |

### The model that served each tier

_The model served is compared with the model asked on every live run._

| Tier | Model asked | Effort | Live runs | Served as asked | Served another model | No model recorded |
|---|---|---|---|---|---|---|
| routine | claude-haiku-5-5 | medium | 367 | 367 | 0 | 0 |
| upper | claude-opus-5-5 | medium | 123 | 123 | 0 | 0 |
| All |  |  | 490 | 490 | 0 | 0 |

### Runs served by a model other than the one asked

_Empty when every run was served by the model asked._

| Tier | Model asked | Model served | Live runs |
|---|---|---|---|

## Checker

### Live runs each checker rule fired on, per tier

_A run can fire several rules, so the rows do not add up._

| Rule | Routine tier | Upper tier |
|---|---|---|
| C1 | 28/367 = 7.63% | 0/123 = 0.00% |
| C2 | 82/367 = 22.34% | 5/123 = 4.07% |
| C3 | 32/367 = 8.72% | 6/123 = 4.88% |
| C4 | 0/367 = 0.00% | 0/123 = 0.00% |
| C5 | 20/367 = 5.45% | 0/123 = 0.00% |
| C6 | 0/367 = 0.00% | 0/123 = 0.00% |
| C7 | 10/367 = 2.72% | 0/123 = 0.00% |
| C8 | 0/367 = 0.00% | 0/123 = 0.00% |
| C9 | 0/367 = 0.00% | 0/123 = 0.00% |
| C10 | 0/367 = 0.00% | 0/123 = 0.00% |
| C11 | 15/367 = 4.09% | 10/123 = 8.13% |

### Disposition of each live run, per tier

| Disposition | Routine tier | Upper tier | Both tiers |
|---|---|---|---|
| PASS | 211 | 102 | 313 |
| PASS_WITH_WARNINGS | 8 | 10 | 18 |
| ROUTE_TO_PERSON | 0 | 0 | 0 |
| REJECT | 120 | 11 | 131 |
| FAILED | 28 | 0 | 28 |
| Live runs | 367 | 123 | 490 |

## Why a case is not shown live

### Cases shown from the rule engine's own text

_Each case is in one row, in the first group that fits._

| Group | Detail | Cases |
|---|---|---|
| Routine run failed, not escalated | BAD_SCHEMA | 28 |
| Rejected on both tiers | Both runs rejected | 10 |
| Text replaced after a warning | C11 | 18 |
| Anything else | Last live run (upper tier): REJECT, agreement AGREE | 1 |
| RULES_ONLY cases |  | 57 |

## Cost, tokens and time

### Cost per case, in US dollars

_From the stored micro-cents. A routine or upper row counts runs; the last row counts cases that ran live and adds both tiers of a case. Failed runs are included._

| Scope | Number | Total | Mean | Median | Maximum |
|---|---|---|---|---|---|
| Routine run | 367 | 1.170424 | 0.003189 | 0.003084 | 0.005803 |
| Upper run | 123 | 8.392965 | 0.068235 | 0.064601 | 0.137894 |
| Per case, both tiers | 367 | 9.563389 | 0.026058 | 0.003664 | 0.140038 |

### Cost of the latest cases and of the earlier attempts

_Each stored run is counted once._

| Group | Total |
|---|---|
| Latest cases (the report) | 9.563389 |
| Earlier attempts (not in the score) | 0.001426 |
| All stored runs of these orders | 9.564815 |

### Tokens by kind

_Live runs of the latest cases._

| Kind | Routine tier | Upper tier | Both tiers |
|---|---|---|---|
| Input | 2,850 | 996 | 3,846 |
| Output | 1,765,542 | 278,759 | 2,044,301 |
| Cache write | 1,172,139 | 401,009 | 1,573,148 |
| Cache read | 17,015,401 | 6,048,825 | 23,064,226 |

### Time per case, in seconds

_From the start and end times of each stored run; runs of the two tiers of a case follow each other. Several cases ran at once, so the total is not the wall time._

| Scope | Number | Total | Mean | Median | Maximum |
|---|---|---|---|---|---|
| Routine run | 367 | 8480.56 | 23.11 | 22.63 | 42.23 |
| Upper run | 123 | 2690.87 | 21.88 | 20.92 | 37.24 |
| Per case, both tiers | 367 | 11171.43 | 30.44 | 27.51 | 68.93 |
