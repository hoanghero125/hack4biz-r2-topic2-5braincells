# Investigation Agent Evaluation Report

> Generated deterministically by `mra.agent.eval`.

## 1. Offline Wiring & Isolation Checks

| Check | Total Cases | Checker Passed | Agreed | Agreement Rate | 95% Wilson CI | In-Window Action Violations | Hard-Routed |
|---|---:|---:|---:|---:|---|---:|---:|
| Oracle (`deterministic.stand_in`) | 467 | 467 | 467 | 100.00% | [99.18%, 100.00%] | 0 | 49 |
| Null Baseline (`NONE`/`WAIT`) | 467 | 50 | 0 | 0.00% | [0.00%, 0.82%] | 0 | 0 |

- **AST Verdict-Import Leak Check (`mra.agent`):** PASS (0 violations)

## 2. Per-Cause Breakdown (Oracle Verification on 467-Case Eval Set)

| Cause Code | Cases | Agreed | Rate | 95% Wilson CI |
|---|---:|---:|---:|---|
| `CANCEL_NOT_REFUNDED` | 15 | 15 | 100.0% | [79.6%, 100.0%] |
| `CASH_DRAWER_SHORT` | 15 | 15 | 100.0% | [79.6%, 100.0%] |
| `CHARGEBACK` | 15 | 15 | 100.0% | [79.6%, 100.0%] |
| `COD_NOT_REMITTED` | 25 | 25 | 100.0% | [86.7%, 100.0%] |
| `COMMISSION_NOT_ACCRUED` | 25 | 25 | 100.0% | [86.7%, 100.0%] |
| `DUPLICATE_CAPTURE` | 15 | 15 | 100.0% | [79.6%, 100.0%] |
| `FALSE_PAYMENT_SUCCESS` | 15 | 15 | 100.0% | [79.6%, 100.0%] |
| `FEE_NOT_ACCRUED` | 30 | 30 | 100.0% | [88.6%, 100.0%] |
| `FEE_OVERCHARGE` | 15 | 15 | 100.0% | [79.6%, 100.0%] |
| `IN_TRANSIT` | 50 | 50 | 100.0% | [92.9%, 100.0%] |
| `NONE` | 50 | 50 | 100.0% | [92.9%, 100.0%] |
| `ORDER_MAPPING_ERROR` | 16 | 16 | 100.0% | [80.6%, 100.0%] |
| `PARTIAL_PAYMENT` | 18 | 18 | 100.0% | [82.4%, 100.0%] |
| `PAYOUT_NETTING` | 15 | 15 | 100.0% | [79.6%, 100.0%] |
| `PLATFORM_SUBSIDY_MISSING` | 18 | 18 | 100.0% | [82.4%, 100.0%] |
| `PROVIDER_HOLD` | 15 | 15 | 100.0% | [79.6%, 100.0%] |
| `REFUND_NOT_SYNCED` | 20 | 20 | 100.0% | [83.9%, 100.0%] |
| `SETTLEMENT_LATE` | 25 | 25 | 100.0% | [86.7%, 100.0%] |
| `SHIPPING_OMITTED` | 15 | 15 | 100.0% | [79.6%, 100.0%] |
| `STALE_FEE_SCHEDULE` | 15 | 15 | 100.0% | [79.6%, 100.0%] |
| `TRANSFER_UNMATCHED` | 25 | 25 | 100.0% | [86.7%, 100.0%] |
| `WITHHOLDING_NOT_ACCRUED` | 15 | 15 | 100.0% | [79.6%, 100.0%] |
