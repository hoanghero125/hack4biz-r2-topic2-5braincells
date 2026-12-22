# REVIA API specification

The contract is [`openapi.json`](openapi.json) (OpenAPI 3, title "REVIA API", version 1.0.0). It is generated from the code, and a test fails when the committed file differs from what the code generates. This page summarises it: where the routes are, how to sign in, what each route takes and answers, and the errors. Where this page and `openapi.json` differ, `openapi.json` is right.

## Base path and format

- Every route answers under `/api`. Run locally, the API serves on `http://127.0.0.1:8000` (README, "Run the API").
- Requests and answers are JSON. Field names are in camelCase. Money is a whole number of VND in a field ending in `Vnd`. Dates are ISO 8601.
- The contract has 36 operations on 32 paths: no `PUT` or `PATCH`, and two `DELETE` (sign-out, and the undo of a decision on a credit).
- List routes are paged with `page` (from 1, default 1) and `pageSize` (1 to 100, default 25), sorted with `sortBy` and `sortOrder` (`ASC` or `DESC`), and answer a `pagination` object with `page`, `pageSize`, `totalItems` and `totalPages`.
- There is no route that starts an investigation. Investigations are run and stored by the command `mra agent run`; the API only reads them.

## Signing in

Sign-in is simulated, for the demonstration users only.

1. `GET /api/demo-users` lists the users: each has a `userId`, a `displayName`, a `role` and, for a merchant user, a `merchantId`.
2. `POST /api/session` with `{"userId": "..."}` signs in. The answer is the signed-in user, and the session is a signed, HttpOnly cookie named `mra_session`. An unknown user id answers `404 NOT_FOUND`.
3. `GET /api/session` answers the signed-in user, or `401 NOT_SIGNED_IN`. `DELETE /api/session` clears the cookie and answers `204`, signed in or not.

The roles are `MERCHANT_OWNER`, `MERCHANT_ACCOUNTANT`, `SECOND_APPROVER` (the designated second approver) and `BANK_STAFF`. Every route except `/api/meta`, `/api/demo-users` and the session routes needs a signed-in user and otherwise answers `401 NOT_SIGNED_IN`.

## Routes

`{m}` stands for `/api/merchants/{merchantId}`.

| Route | Purpose | Inputs | Answer | Errors |
|---|---|---|---|---|
| `GET /api/meta` | What the API is running on: data source (`ENGINE` or `SAMPLE`), rules version, run id, cut-off date, data checksum and the `availability` of each part. The API itself calls no model. `aiAvailable` is `true` when the workflow store holds at least one completed investigation written by the model (source `LIVE`), shown on a case of the run the API is serving (`runId`), and `false` in sample mode, with no store, or with only rule-based stand-ins; during a store write, or when the store cannot be read, it answers `false`. It is read from the store and does not depend on any key or environment variable. `model` and `commit` are `null` and `promptVersion` is `"none"` | None | `Meta` | None |
| `GET /api/demo-users` | The users one can sign in as | None | `DemoUserList` | None |
| `GET /api/session` | The signed-in user | Cookie | `SessionUser` | 401 |
| `POST /api/session` | Sign in | `userId` | `SessionUser` and the cookie | 404, 422 |
| `DELETE /api/session` | Sign out | None | `204`, no body | None |
| `GET /api/merchants` | The merchants open to the user: a merchant user's own; for bank staff, the merchants whose latest bank-advisory consent is a grant | None | `MerchantList` | 401 |
| `GET {m}/overview` | The merchant's figures: what it earned and received, the piles (matched, on the way, needs action, not assessed) and the next things to do | None | `MerchantOverview` | 401, 403, 422 |
| `GET {m}/orders` | The orders, with their forecast and assessment | Filters `differenceType`, `rootCause`, `channel`, `provider`, `orderId` (the code or a part of it), `isException`, `isDue` (true: the due orders a match rate is taken over; false: the others); `sortBy` `orderTime`, `expectedPayoutDate`, `contractualNetVnd`, `amountDueVnd`, `exposureVnd` or `differenceType`; paging | `OrderSummaryPage` | 401, 403, 422 |
| `GET {m}/orders/{orderId}` | One order: how its net and date were worked out, the amount due part by part with the terms of each fee (`dueLines`), what the books miss beside what the payout took (`booksGap`), what one order of a mis-linked payment leaves unpaid whichever link is right (`unpaidEitherWayVnd`), the evidence records with their time, amount, partner reference and status, the books row and the contract row included, the credit that never came where that is the finding (`missingCredit`), the finding, the proposal, the ids of every proposal the case has had (`proposalIds`), the answer a person recorded (`determination`) and the latest investigation | None | `OrderDetail` | 401, 403, 404, 422 |
| `GET {m}/investigations/{investigationId}` | One stored investigation: steps, hypotheses, checks, agreement with the rule engine, source (agent or rules only), and the facts its texts cite, each with `isDerived` (the system worked it out from loaded records), `isNamedByField` (the page shows it by the name of its field: derived facts and ledger rows) and `subjectIds` (the other records the fact refers to or was built from, not itself) | None | `Investigation` | 401, 403, 404, 422 |
| `GET {m}/findings` | The action queue, customer money first. A returned or a deferred case still waits for a person: the first stays `PROPOSED`, the second `AWAITING_DETERMINATION` with `deferred` | Filters `state`, `differenceType`, `priority`; `sortBy` `priority` or `exposureVnd`; paging | `FindingPage` | 401, 403, 422 |
| `POST {m}/findings/{findingId}/determinations` | Record a person's answer to a finding, and in the same transaction the proposal that follows | `answer` (`ACCEPT_RULES`, `ACCEPT_GATEWAY_LINK`, `ACCEPT_OMS_LINK`, `DEFER`; `ACCEPT_AGENT` is in the enum, but in engine mode it is always refused with `422 VALIDATION_ERROR`, because the agent's reading cannot be the basis of an action; after `DEFER` any other answer can follow, and every other answer is final); `note` | `201` `DeterminationResult` | 401, 403, 404, 409, 422, 501 |
| `GET {m}/proposals` | The proposed actions | Filters `state`, `awaitingMe`; `sortBy` `createdAt`, `actionAmountVnd` or `daysOpen`; filter `open`; paging | `ProposalPage`; `secondApproverMissing` says that the second approval is awaited and the business has no other user who may give it | 401, 403, 422 |
| `GET {m}/proposals/{proposalId}` | One proposal: components, amount, approvals required and given, journal lines, reference dates, draft, and `letter` when it is addressed outside the company: recipient, sender, text (`source` says whether the AI or the rules wrote it), a reference block written by the rules, and, once approved, the code of the approval in the audit trail (`auditCode`). The list leaves `letter` out | None | `Proposal` | 401, 403, 404, 422 |
| `POST {m}/proposals/{proposalId}/approvals` | Approve, or return with a reason, which sends it back to drafting (the decision `REJECT`, shown as "Returned"). A proposal whose finding has changed since it was made is refused | `decision` (`APPROVE` or `REJECT`); `note`, required with something in it for a return | `201` `ApprovalResult` | 401, 403, 404, 409, 422, 501 |
| `POST {m}/proposals/{proposalId}/export` | Hand over an approved proposal as one pack, also after it is sent or closed. Nothing is sent; asking again answers the same pack | None | `ExportPack` | 401, 403, 404, 409, 422, 501 |
| `GET {m}/unmatched-credits` | Customer credits on the bank statement that no order is tied to, each with its ranked suggestions, the standing decision and the counts of the list | `status` (`OPEN`, `CONFIRMED`, `NO_MATCH`); `sortBy` `bookingDate` or `amountVnd`; paging | `UnmatchedCreditPage` | 401, 403, 422 |
| `POST {m}/unmatched-credits/{statementLineId}/decision` | Confirm a suggested order for the credit (`CONFIRM`), reject one (`REJECT`), or mark that none fits (`NONE_FITS`). Recorded with the person and the time. Owner, accountant or second approver | `{"decision", "orderId"}`; `orderId` is required for `CONFIRM` and `REJECT`, and must be one of the credit's suggestions | `UnmatchedCredit` (201) | 401, 403, 404, 409, 422, 501 |
| `DELETE {m}/unmatched-credits/{statementLineId}/decision` | Undo the latest decision on the credit | None | `UnmatchedCredit` | 401, 403, 404, 409, 422, 501 |
| `GET {m}/books-without-credit` | Orders the books recorded as received through the bank account with no bank credit behind them | None | `BookedWithoutCreditList` | 401, 403, 422 |
| `POST {m}/proposals/{proposalId}/sent` | A person confirms they sent the approved case; the system sends nothing | `note` (optional) | `Proposal` | 401, 403, 404, 409, 422, 501 |
| `POST {m}/proposals/{proposalId}/replies` | Record the other side's answer | `outcome` (`ACCEPTED` or `DISPUTED`) and `note`, both required | `Proposal` | 401, 403, 404, 409, 422, 501 |
| `POST {m}/proposals/{proposalId}/legs` | Mark one leg of a reversal. A leg marked done cannot be marked done again (`409`), and the person who gave the only approval cannot mark the books leg done | `leg` (`CUSTOMER_REFUND`, `FEES`, `BOOKS`, `CHARGEBACK`); `status` (`OPEN`, `DONE`, `NOT_APPLICABLE`); `note`, required for `NOT_APPLICABLE` | `Proposal` | 401, 403, 404, 409, 422, 501 |
| `POST {m}/proposals/{proposalId}/close` | Close a case | `reason`, required unless a reversal has its legs marked | `Proposal` | 401, 403, 404, 409, 422, 501 |
| `POST {m}/proposals/{proposalId}/resubmit` | Draft a new proposal after a return | `note` (optional) | `201` `Proposal` | 401, 403, 404, 409, 422, 501 |
| `GET {m}/receivables/holders` | Money not yet received, by who holds it and by age | None | `ReceivableHolders` | 401, 403, 422 |
| `GET {m}/period-revenue` | The period's revenue rebuilt from the money received, per channel, with each order's share of every line, and the non-sales credits apart | None | `PeriodRevenue` | 401, 403, 422 |
| `GET {m}/measures` | Measures by channel or by provider: orders, money matched, fees, settlement speed, exposure, ageing | `groupBy` (`CHANNEL` or `PROVIDER`) | `MeasureSheet` | 401, 403, 422 |
| `GET {m}/recommendation` | One verdict per listed channel, with the rule behind it and the VPBank block; merchant-level advice | None | `Recommendation` | 401, 403, 422 |
| `POST {m}/recommendation/regenerate` | Not built: the rules-only recommendation is computed from the loaded data and not stored, so there is nothing to regenerate | None | `Recommendation` (never answered today) | 401, 403, 422, 501 |
| `GET {m}/consents` | One consent per purpose (`BANK_ADVISORY`, `FINANCING_PRECHECK`); `NOT_ASKED` where nothing is stored | None | `ConsentList` | 401, 403, 422 |
| `POST {m}/consents` | Grant or withdraw consent for one purpose | `purpose`; `decision` (`GRANT` or `WITHDRAW`); `textVersion`, the version of the consent text shown (a version the server does not know is `422`) | `201` `Consent` | 401, 403, 422, 501 |
| `GET {m}/audit-events` | The merchant's own audit trail | Filters `subjectType`, `subjectId`; `sortBy` `sequence` or `occurredAt`; paging | `AuditEventPage` | 401, 403, 422 |
| `GET /api/bank/merchants/{merchantId}/summary` | Bank staff only: one consenting merchant's figures and, in engine mode, its rules-only channel verdicts with the VPBank blocks, without the merchant-level advice | None | `BankMerchantSummary` | 401, 403, 404, 422 |
| `GET /api/reference/root-causes` | The catalogue of causes | None | `RootCauseList` | 401 |
| `GET /api/reference/rules` | The rule parameters, each with its value, kind and source or reason | None | `RuleParameterList` | 401 |

Who may write: an approval or a return, the owner, the accountant or the designated second approver; a determination, the owner or the accountant; an export, any of the three; marking sent, a reply, a leg and a resubmission, the owner or the accountant; closing a case, any of the three; a consent, the owner only. Any other role answers `403 ROLE_NOT_ALLOWED` and the refusal is written to the audit trail as `ACCESS_DENIED`. Bank staff may write nothing.

## Credits not tied to an order

Pain PP03 of the BRD (section 1.3): a customer's transfer carries no order id. The existing matcher ties a credit to an order only when each is the other's only candidate (same amount, credit dated 0 to 3 days after the payment was initiated). A credit left with several candidates, or none, stays untied. `core/credit_suggest.py` ranks orders for those credits and the accountant decides.

**What is suggested.** For each customer credit of the statement that no order is tied to, the orders of the same merchant that fit by structured fields only: the amount the order still owes (what the customer owes less the payments that arrived) within `credit_match_amount_tolerance_vnd` of the credit; the order placed 0 to `credit_match_window_days` days before the credit; a payment method that can arrive as a transfer (`credit_match_methods`); not cancelled or returned; not already paid; not tied to another credit. No description or memo is read. Only a bank credit proves money arrived: an order's own "paid" flag is not used. At most `credit_match_max_suggestions` are returned, with the count of all candidates beside them. The parameters are in `core/params.py`, each with its reason, and are listed by `GET /api/reference/rules`.

**Order of the suggestions.** Smaller amount difference first, then the order placed closest before the credit, then the earlier order time (UTC), then the order id. The last two keys make the order independent of the row order of any file.

**What a decision is.** An accountant confirms an order for the credit, rejects an order, or marks that none fits. The decision is an audit event (`CREDIT_MATCH_RECORDED`, subject `BANK_LINE`) with the person and the time; the undo is another (`CREDIT_MATCH_UNDONE`). The audit trail holds the state, so there is no new table, and a decision can be read back on the credit and on the order (`creditMatch`). A decision is a reconciliation record only. It changes no figure: the findings, the orders, the overview, the measures and the recommendation are computed from the data as before, and a test compares them before and after a decision.

**The reverse check.** `core/credit_suggest.py` also lists orders the books recorded as received through the bank account (debits to account 112 of the general ledger) with no bank credit behind them: none of the order's settlements reaches a statement line and no customer credit is tied to it. On the organisers' package this finds 23 orders, 15 with the root cause `FALSE_PAYMENT_SUCCESS` and 8 with `ORDER_MAPPING_ERROR`, the same orders the rules flag from the other direction. Every other order booked to account 112 has a credit behind it; cash orders are booked to 111.

**Findings on the package.** All 25 customer credits of the package are tied by the existing matcher, so the list of untied credits is empty for every merchant, and the screen shows its empty state there. The suggestions are exercised on the invented merchants of the tests, where credits are left untied on purpose.

**Limits.** One transfer that pays several orders at once is not split, and an order with no payment record is not suggested; both are left to the accountant.

## Sample mode and engine mode

`GET /api/meta` says which mode runs (`dataSource`) and, in `availability`, part by part, whether the answers are `REAL`, `SAMPLE` or `NOT_AVAILABLE`, and whether a write is stored (`writesStored`).

- **Sample mode**, when the data package is not set (`MRA_DATA_DIR` unset): every read answers invented sample content, and every write answers `501 NOT_AVAILABLE_YET`.
- **Engine mode**, with the data package set: the reads answer from the rule engine, the action policy, the stored agent run and the workflow store; determinations, approvals, exports and consents are stored. The recommendation is the rules' only.

## Operations that answer 501

Twelve operations document `501 NOT_AVAILABLE_YET`: the determination, the approval, the export, sent, replies, legs, close, resubmit, the consent write, the decision on a credit, its undo and the regeneration of the recommendation. In sample mode all twelve answer it. In engine mode only the regeneration of the recommendation does. A `501` is answered only to a user who has passed the sign-in and merchant checks.

## Errors

Every error has one shape:

```json
{"error": {"code": "FORBIDDEN_MERCHANT", "message": "This merchant is not open to you.", "details": null}}
```

A request that is not valid answers `422` with `code` `VALIDATION_ERROR` and `details` as a list of `{"field": ..., "message": ...}`; the submitted value is never echoed. The message is a fixed sentence and never the text of an internal error.

| Status | Code | When |
|---|---|---|
| 401 | `NOT_SIGNED_IN` | No valid session cookie |
| 403 | `FORBIDDEN_MERCHANT` | A merchant route for a merchant that is not the user's own, a merchant route called by bank staff, or the bank route called by a merchant user |
| 403 | `CONSENT_REQUIRED` | The bank route for a merchant whose latest bank-advisory consent is not a grant |
| 403 | `ROLE_NOT_ALLOWED` | A write the user's role may not make |
| 404 | `NOT_FOUND` | An unknown user, merchant, order, finding, investigation or proposal, including one of another merchant asked for under the user's own merchant |
| 405 | `METHOD_NOT_ALLOWED` | A method the path does not have |
| 409 | `INVALID_STATE` | The request does not fit the current state, for example exporting a proposal that is not approved |
| 409 | `SECOND_APPROVER_MUST_DIFFER` | The second approval comes from the person who gave the first |
| 409 | `ALREADY_DECIDED` | The same person repeats the same decision |
| 409 | `BOOKS_NEED_SECOND_PERSON` | The person who gave the only approval of a reversal marks its books step |
| 409 | `STALE_FINDING` | The finding changed after the proposal was made |
| 409 | `DETERMINATION_REQUIRED` | A person must record a determination first |
| 422 | `VALIDATION_ERROR` | A body, path or query value that is not valid |
| 500 | `INTERNAL` | An unexpected error |
| 501 | `NOT_AVAILABLE_YET` | See above |

## Merchant isolation

Every merchant route takes the merchant id from the path and checks it once, against the signed-in user, before anything is read (`backend/src/mra/api/deps.py`). A merchant user opens only its own merchant; any other merchant id answers `403 FORBIDDEN_MERCHANT`. A record of another merchant asked for under the user's own merchant answers `404 NOT_FOUND`, the same as a record that does not exist. Bank staff use only `/api/bank/...`, one merchant at a time, and only with that merchant's bank-advisory consent. No answer carries a buyer's name, phone number, address or other personal field.

## Regenerating the contract

After a change to the routes or their models, run from the repository root:

```bash
npm run gen:api
```

It rewrites `docs/api/openapi.json` and then the web app's types in `frontend/src/api/schema.ts`. `backend/tests/api/test_ac_openapi.py` (`test_ac8_the_committed_file_equals_what_the_code_generates`) fails when the committed file differs from what the code generates, and `backend/tests/api/test_ac_routes_contract.py` holds the contract's shape: the 36 operations, the twelve operations with a `501`, and the error codes.
