# Project rules

These are the rules a change must keep. The design behind them is in `docs/proposal/architecture.md`.

## Commands

| Purpose | Command |
|---|---|
| Install | `npm run setup` |
| Test | `npm test` |
| Lint and types | `npm run lint` |
| Fast check on the real data | `npm run check` |

npm's own messages are silenced by `.npmrc`, so `npm run check` prints the gate line first; add `--loglevel=notice` to see them.

Before a pull request: `npm run lint`, `npm test` and `npm run check` all pass, and the gate line printed by `npm run check` is pasted into the pull request description. CI cannot run the data tests, because the organisers' data is not in the repository.

## Money and dates

- Money is a Python `int` in whole VND. No `float`, no `/`, no `round()` in `backend/src/mra/core/`. A percentage of an amount is `(amount * bps + 5000) // 10000`.
- Every amount and payout date is computed in `mra.core`.
- The practice-set gate (50 of 50 on net and on date) must pass before any other result is trusted. A change to forecast or calendar logic is re-run against it first.
- Thresholds, dates and rule choices live in `core/params.py` with a source or a reason each. Nothing of that kind is written inline. The SLA and cut-off hour come from the contract row.

## Evidence

- No rule reads the wording of a description, memo or note, the shape of an identifier, or the order of rows in a file. Identifiers are opaque. Payments are chosen by status and time.
- Two exceptions, each narrow. A description only corroborates a tie the structured fields already support and never classifies on its own: a chargeback's text may only choose among the structural shortlist, and such a tie always goes to review (`core/bank_lines.py`). The cash day's shortage breaks a tie on the largest order id because the data package defines that reporting convention (`docs/reconciliation-rules.md`, cash section: "Nếu bằng nhau, dùng `order_id` lớn nhất. Quy ước này xác định dòng báo cáo.").
- A figure that rests on an assumed card rail carries its label everywhere it is shown.
- No order or merchant id is written into product code.

## Tenants and personal data

- Only the loader holds the whole data set. Everything below it takes a `MerchantScope`.
- No function takes a merchant id together with the data set, except `Dataset.scope`.
- One other exception: the access dependency in `backend/src/mra/api/deps.py`, the single checking point between a signed-in user and a merchant's data.
- Personal and free-text columns (names, phone, account numbers, addresses, notes, descriptions, memos) are not loaded. Two exceptions: the merchant's own trade name, city and district are loaded as its business identity; and the loader reads a bank line's counterparty and description, and the merchant's bank account name, only to derive a counterparty kind, a provider code and the merchant's own order references found in the description, and keeps no clear value.

## Git

- GitFlow: work lands in `develop` through a pull request per task; `main` holds releases. Work uses `feature/<short-slug>`.
- Conventional Commits. No attribution lines of any kind in commit messages or pull request text.
- The data package, `.env`, `var/` and `out/` are never committed.
