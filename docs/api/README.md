# REVIA API specification

REVIA works out, for every order, whether the merchant received the money it was due, and prepares the follow-up for a person to approve. This API serves the REVIA web app. It reads orders, findings, proposed actions and figures, and it records what people decide. It sends nothing to a customer, a provider, a marketplace or a bank.

The full contract, with every field of every answer, is [`openapi.json`](openapi.json): OpenAPI 3.1, 36 operations on 32 paths. It is generated from the code. Where this page and the contract differ, the contract is right.

## Conventions

- Every route is under `/api`. Run locally, the API serves `http://127.0.0.1:8000` ([how to start it](../running.md#run-the-api)).
- Requests and answers are JSON with camelCase field names. A body field the route does not know is refused with `422`. The `payload` of an audit event is the stored record and keeps its own key names.
- Money is a whole number of VND, in a field whose name contains `Vnd` or, in a reference, in `value` with `valueType` `vnd`. A positive `exposureVnd` is money missing; a negative one is money received in excess.
- Dates are ISO 8601: `2026-12-02` for a day, a date and time with its offset for a moment.
- Five lists are paged: orders, findings, proposals, untied credits and audit events. They take `page` (from 1, default 1) and `pageSize` (1 to 100, default 25). They answer the rows in `data` and the counts in `pagination`: `page`, `pageSize`, `totalItems`, `totalPages`.
- The same five are sorted with `sortBy` and `sortOrder` (`ASC`, the default, or `DESC`). The first `sortBy` value named in the tables below is the default.
- No route starts an investigation: the commands `mra agent run` and `mra agent rules-only` store them. The command `mra proposals create` stores the first proposals; later ones follow from an answer or a resubmission through the API.
- No answer carries a buyer's name, phone number, address or other personal field.

## Signing in

Sign-in is simulated: there are demonstration users and no passwords.

1. `GET /api/demo-users` lists the users, each with a `userId`, a `displayName`, a `role` and a `merchantId` (`null` for bank staff).
2. `POST /api/session` with `{"userId": "..."}` signs in. It answers the user and sets a signed, HttpOnly cookie named `mra_session`, which every later request must carry.
3. `GET /api/session` answers who is signed in. `DELETE /api/session` signs out.

Only `/api/meta`, `/api/demo-users`, sign-in and sign-out work without the cookie. Every other route then answers `401 NOT_SIGNED_IN`.

### Who may do what

| Role | Reads | Writes |
|---|---|---|
| `MERCHANT_OWNER` | Its own merchant | Every write |
| `MERCHANT_ACCOUNTANT` | Its own merchant | Every write except consent |
| `SECOND_APPROVER` | Its own merchant | Approve or return, export, close a case, mark the `BOOKS` leg, decide on an untied credit |
| `BANK_STAFF` | The summary of each merchant that has consented | None |

A merchant user whose role does not allow a write gets `403 ROLE_NOT_ALLOWED`, and the refusal is kept in the audit trail as `ACCESS_DENIED`.

## Routes

`{m}` stands for `/api/merchants/{merchantId}`. The ids in braces are inputs too and are not repeated under Inputs. "Paging" means `page`, `pageSize` and `sortOrder`. The status of a success is `200` unless the Answer column gives another.

### Session and reference

| Route | What it does | Inputs | Answer | Errors |
|---|---|---|---|---|
| `GET /api/meta` | Says which data, rules version and run the API is serving | None | `Meta` | None |
| `GET /api/demo-users` | Lists the users one can sign in as | None | `DemoUserList` | None |
| `GET /api/session` | Shows the signed-in user | None | `SessionUser` | 401 |
| `POST /api/session` | Signs in and sets the cookie | `userId` | `SessionUser` | 404, 422 |
| `DELETE /api/session` | Signs out; works signed in or not | None | `204`, no body | None |
| `GET /api/merchants` | Lists the merchants open to the user | None | `MerchantList` | 401 |
| `GET /api/reference/root-causes` | Lists the causes a finding can have | None | `RootCauseList` | 401 |
| `GET /api/reference/rules` | Lists the rule parameters, each with its value and its source or reason | None | `RuleParameterList` | 401 |

The API itself calls no model. `aiAvailable` in `Meta` is `true` only when a case of the run being served shows an investigation the model wrote.

### Orders and evidence

| Route | What it does | Inputs | Answer | Errors |
|---|---|---|---|---|
| `GET {m}/orders` | Lists the orders with their expected payout and what the rules found | Filters `differenceType`, `rootCause`, `channel`, `provider`, `orderId`, `isException`, `isDue`<br>`sortBy` `orderTime`, `expectedPayoutDate`, `contractualNetVnd`, `amountDueVnd`, `exposureVnd`, `differenceType`<br>paging | `OrderSummaryPage` | 401, 403, 422 |
| `GET {m}/orders/{orderId}` | Shows one order: the amount due, the evidence records, the findings, the proposal and the recorded answer | None | `OrderDetail` | 401, 403, 404, 422 |
| `GET {m}/investigations/{investigationId}` | Shows one stored investigation: its steps, hypotheses, checks and conclusion | None | `Investigation` | 401, 403, 404, 422 |

`differenceType` is `DELAY` (still inside the payout window), `LOSS` (money missing), `EXCESS` (money received in excess), `BOOKKEEPING` (the money is right, the books are not), `NONE` or `NOT_ASSESSED`. The filter `orderId` matches any part of the code; `isDue=true` leaves out the orders that are `DELAY` or `NOT_ASSESSED`.

In `OrderDetail`, `dueLines` splits the amount due into its parts, and `missingCredit` is set when the finding is a credit that never came, so no record can be cited. The `source` of an investigation is `LIVE` (written by the model) or `DETERMINISTIC` (the rules only), and `references` lists the facts its texts cite.

### Findings and determinations

| Route | What it does | Inputs | Answer | Errors |
|---|---|---|---|---|
| `GET {m}/findings` | Lists the findings to act on or watch, the customer's money first | Filters `state`, `differenceType`, `priority`<br>`sortBy` `priority`, `exposureVnd`<br>paging | `FindingPage` | 401, 403, 422 |
| `POST {m}/findings/{findingId}/determinations` | Records a person's answer to a finding, together with the proposal that follows from it | `answer` and `note`, both required | `201` `DeterminationResult` | 401, 403, 404, 409, 422, 501 |

`state` is `WATCHING`, `AWAITING_DETERMINATION`, `OPEN`, `PROPOSED` or `CLOSED`; `priority` is `HIGH`, `MEDIUM` or `LOW`.

`answer` is `ACCEPT_RULES` or `DEFER`; when one payment is linked to two orders, it is `ACCEPT_GATEWAY_LINK`, `ACCEPT_OMS_LINK` or `DEFER`. Another answer can follow `DEFER`; every other answer is final. `ACCEPT_AGENT` is in the contract but is refused with `422`, because the agent's reading cannot be the basis of an action.

### Proposals and approvals

| Route | What it does | Inputs | Answer | Errors |
|---|---|---|---|---|
| `GET {m}/proposals` | Lists the proposed actions | Filters `state`, `awaitingMe`, `open`<br>`sortBy` `createdAt`, `actionAmountVnd`, `daysOpen`<br>paging | `ProposalPage` | 401, 403, 422 |
| `GET {m}/proposals/{proposalId}` | Shows one proposal: amount, components, approvals, journal lines, draft and letter | None | `Proposal` | 401, 403, 404, 422 |
| `POST {m}/proposals/{proposalId}/approvals` | Approves the proposal, or returns it with a reason | `decision`: `APPROVE`, `REJECT`; `note`, required for `REJECT` | `201` `ApprovalResult` | 401, 403, 404, 409, 422, 501 |
| `POST {m}/proposals/{proposalId}/export` | Hands over an approved proposal as one pack; nothing is sent | None | `ExportPack` | 401, 403, 404, 409, 422, 501 |

Two different people must approve when the action changes the books or is above 1,000,000 VND; otherwise one approval is enough. Exporting again answers the same pack, also after the case is sent or closed.

`state` is `NEEDS_DETERMINATION`, `PROPOSED`, `AWAITING_SECOND`, `APPROVED`, `REJECTED` (returned), `SUPERSEDED`, `DEFERRED`, `EXPORTED`, `SENT` or `CLOSED`. `awaitingMe=true` keeps the proposals the signed-in user can decide now, and `open=true` leaves out the closed, superseded and deferred ones. The list leaves out `letter`, the text addressed outside the company.

### Following a case

| Route | What it does | Inputs | Answer | Errors |
|---|---|---|---|---|
| `POST {m}/proposals/{proposalId}/sent` | Records that a person sent the approved case | `note`, optional | `Proposal` | 401, 403, 404, 409, 422, 501 |
| `POST {m}/proposals/{proposalId}/replies` | Records the other side's reply | `outcome`: `ACCEPTED`, `DISPUTED`; `note`; both required | `Proposal` | 401, 403, 404, 409, 422, 501 |
| `POST {m}/proposals/{proposalId}/legs` | Marks one leg of a reversal | `leg`: `CUSTOMER_REFUND`, `FEES`, `BOOKS`, `CHARGEBACK`; `status`: `OPEN`, `DONE`, `NOT_APPLICABLE`; `note`, required for `NOT_APPLICABLE` | `Proposal` | 401, 403, 404, 409, 422, 501 |
| `POST {m}/proposals/{proposalId}/close` | Closes a sent case | `reason`, required unless the case is a reversal | `Proposal` | 401, 403, 404, 409, 422, 501 |
| `POST {m}/proposals/{proposalId}/resubmit` | Replaces a returned proposal with a new one that has no approvals yet | `note`, optional | `201` `Proposal` | 401, 403, 404, 409, 422, 501 |

These five need a JSON body; send `{}` when there is nothing to add. Replies, legs and closing need a case in state `SENT`.

A reversal can be closed once each of its four legs is `DONE` or `NOT_APPLICABLE`. A leg that is `DONE` must be set back to `OPEN` before it takes another mark, and the person who gave the only approval may not mark `BOOKS` as `DONE` or `NOT_APPLICABLE`.

### Money views

| Route | What it does | Inputs | Answer | Errors |
|---|---|---|---|---|
| `GET {m}/overview` | Shows what was earned and received, the orders in four piles and what to do next | None | `MerchantOverview` | 401, 403, 422 |
| `GET {m}/receivables/holders` | Shows the money not yet received, by who holds it and by age | None | `ReceivableHolders` | 401, 403, 422 |
| `GET {m}/period-revenue` | Rebuilds the period's revenue from the money received, per channel and per order | None | `PeriodRevenue` | 401, 403, 422 |
| `GET {m}/measures` | Compares channels or providers: money matched, fees, settlement speed, exposure and ageing | `groupBy`: `CHANNEL` (default), `PROVIDER` | `MeasureSheet` | 401, 403, 422 |

The four piles are `matched`, `onTheWay`, `needsAction` and `notAssessed`. `PeriodRevenue` keeps the bank credits that are not sales apart in `bankCredits`; it is for review and is not a tax return.

### Untied credits

An untied credit is a customer's transfer on the bank statement that no order is tied to.

| Route | What it does | Inputs | Answer | Errors |
|---|---|---|---|---|
| `GET {m}/unmatched-credits` | Lists the untied credits, each with its suggested orders and the decision that stands | Filter `status`: `OPEN`, `CONFIRMED`, `NO_MATCH`<br>`sortBy` `bookingDate`, `amountVnd`<br>paging | `UnmatchedCreditPage` | 401, 403, 422 |
| `POST {m}/unmatched-credits/{statementLineId}/decision` | Confirms a suggested order, rejects one, or records that none fits | `decision`: `CONFIRM`, `REJECT`, `NONE_FITS`; `orderId`, for `CONFIRM` and `REJECT` only | `201` `UnmatchedCredit` | 401, 403, 404, 409, 422, 501 |
| `DELETE {m}/unmatched-credits/{statementLineId}/decision` | Takes back the latest decision that stands | None | `UnmatchedCredit` | 401, 403, 404, 409, 422, 501 |
| `GET {m}/books-without-credit` | Lists the orders booked as received in the bank with no bank credit behind them | None | `BookedWithoutCreditList` | 401, 403, 422 |

A suggested order was placed 0 to 7 days before the credit, can be paid by transfer or VietQR, and still owes the credited amount, give or take 1,000 VND. Cancelled, returned and paid orders, and orders tied to another credit, are left out. The closest amount ranks first, then the order placed closest before the credit, then the earlier order time, then the order id. At most five are listed, with the count of all in `candidateCount`; the text of the transfer is not read.

A decision is a record with the person and the time, shown on the credit; a confirmed one is also shown on the order (`creditMatch`). It changes no figure. In the organisers' data package every customer credit is already tied to an order, so this list is empty there.

### Channel advice and consent

| Route | What it does | Inputs | Answer | Errors |
|---|---|---|---|---|
| `GET {m}/recommendation` | Gives one verdict per listed channel with the rule behind it, and advice for the whole merchant | None | `Recommendation` | 401, 403, 422 |
| `POST {m}/recommendation/regenerate` | Not built: the advice is computed from the loaded data, so there is nothing to regenerate | None | `Recommendation`, never sent today | 401, 403, 422, 501 |
| `GET {m}/consents` | Shows the consent for each purpose, `NOT_ASKED` when none is stored | None | `ConsentList` | 401, 403, 422 |
| `POST {m}/consents` | Grants or withdraws consent for one purpose | `purpose`: `BANK_ADVISORY`, `FINANCING_PRECHECK`; `decision`: `GRANT`, `WITHDRAW`; `textVersion` | `201` `Consent` | 401, 403, 422, 501 |

A verdict is `KEEP`, `CHANGE_PROVIDER`, `ADD`, `DROP` or `NOT_ENOUGH_DATA`, with the comparison to VPBank's services in `vpbankBlocks`. `textVersion` names the consent text the person read, for example `bank-advisory-2026-12-18-v2-en`; an unknown version is refused with `422`.

### Bank view

| Route | What it does | Inputs | Answer | Errors |
|---|---|---|---|---|
| `GET /api/bank/merchants/{merchantId}/summary` | Shows bank staff one consenting merchant's figures and channel verdicts | None | `BankMerchantSummary` | 401, 403, 404, 422 |

The merchant must have granted `BANK_ADVISORY` consent; after a withdrawal the route answers `403 CONSENT_REQUIRED`. In engine mode the advice for the whole merchant is left out.

### Audit trail

| Route | What it does | Inputs | Answer | Errors |
|---|---|---|---|---|
| `GET {m}/audit-events` | Lists the merchant's own audit events | Filters `subjectType`, `subjectId`<br>`sortBy` `sequence`, `occurredAt`<br>paging | `AuditEventPage` | 401, 403, 422 |

`subjectType` is `ORDER`, `FINDING`, `INVESTIGATION`, `PROPOSAL`, `CONSENT`, `RECOMMENDATION` or `BANK_LINE`. Each event says who acted and when, and carries its own `hash` and the `previousHash` of the event before it.

## Worked example: a customer charged twice

In the invented test data, the customer of order `ORD-0008` at merchant `MCH-A` was charged 300,000 VND twice. The owner finds the case, a second person confirms it, and the pack is exported. The answers are real and shortened: some fields are left out and none is changed. Proposal ids are generated, so another run gives other ids.

#### 1. List the findings

The owner has signed in as `DEMO-OWNER-MCH-A` and asks for the first finding that has a proposal.

```http
GET /api/merchants/MCH-A/findings?state=PROPOSED&pageSize=1
```

```json
{
  "data": [
    {
      "findingId": "DUPLICATE_CAPTURE-947e65dbf206f0c9",
      "orderId": "ORD-0008",
      "rootCause": "DUPLICATE_CAPTURE",
      "state": "PROPOSED", "differenceType": "EXCESS", "priority": "HIGH",
      "exposureVnd": -297360,
      "proposalId": "a33d41ea223e44d78bf9184b4890e8d3"
    }
  ],
  "pagination": {"page": 1, "pageSize": 1, "totalItems": 10, "totalPages": 10}
}
```

The merchant received 297,360 VND too much: the second payment less a fee of 2,640 VND.

#### 2. Read the proposal

It refunds the full 300,000 VND and corrects the books, so it needs two approvals.

```http
GET /api/merchants/MCH-A/proposals/a33d41ea223e44d78bf9184b4890e8d3
```

```json
{
  "proposalId": "a33d41ea223e44d78bf9184b4890e8d3",
  "state": "PROPOSED",
  "components": ["REFUND_CUSTOMER", "BOOK_CORRECTION"],
  "actionAmountVnd": 300000,
  "changesBooks": true,
  "approvalsRequired": 2,
  "approvalsGiven": [],
  "explanation": "The action changes the books, so two named approvers are required.",
  "journalLines": [
    {"account": "112", "debitVnd": 297360, "creditVnd": 0, "orderId": "ORD-0008"},
    {"account": "642", "debitVnd": 2640, "creditVnd": 0, "orderId": "ORD-0008"},
    {"account": "3387", "debitVnd": 0, "creditVnd": 300000, "orderId": "ORD-0008"}
  ]
}
```

#### 3. Approve it

The answer is `201`, and the proposal now waits for a second person.

```http
POST /api/merchants/MCH-A/proposals/a33d41ea223e44d78bf9184b4890e8d3/approvals

{"decision": "APPROVE"}
```

```json
{"proposalId": "a33d41ea223e44d78bf9184b4890e8d3",
  "approval": {"userId": "DEMO-OWNER-MCH-A", "decision": "APPROVE", "role": "MERCHANT_OWNER"},
  "state": "AWAITING_SECOND"}
```

#### 4. Approve again as the same person

The same request is refused with `409`.

```json
{"error": {"code": "SECOND_APPROVER_MUST_DIFFER",
  "message": "The second approval must come from someone else.", "details": null}}
```

#### 5. Approve as the second approver

Signed in as `DEMO-SECOND-MCH-A`, the same request answers `201`.

```json
{"proposalId": "a33d41ea223e44d78bf9184b4890e8d3",
  "approval": {"userId": "DEMO-SECOND-MCH-A", "decision": "APPROVE", "role": "SECOND_APPROVER"},
  "state": "APPROVED"}
```

#### 6. Export the pack

The answer is `200`. A person acts on the pack; REVIA sends nothing.

```http
POST /api/merchants/MCH-A/proposals/a33d41ea223e44d78bf9184b4890e8d3/export
```

```json
{
  "proposalId": "a33d41ea223e44d78bf9184b4890e8d3",
  "state": "EXPORTED",
  "actionAmountVnd": 300000,
  "evidenceRecordIds": [
    "ORD-0008", "PAY-0008", "PAY-0009",
    "STL-0007-001", "STL-0007-002", "STL-0007-003", "STL-0007-004"
  ],
  "approvals": [
    {"userId": "DEMO-OWNER-MCH-A", "decision": "APPROVE"},
    {"userId": "DEMO-SECOND-MCH-A", "decision": "APPROVE"}
  ],
  "notice": {"en": "Nothing was sent."}
}
```

## Errors

Every error has one shape. This one answers `GET {m}/orders?page=0`:

```json
{"error": {"code": "VALIDATION_ERROR", "message": "The request is not valid.",
  "details": [{"field": "page", "message": "Input should be greater than or equal to 1"}]}}
```

`message` is a fixed sentence. `details` is a list for `VALIDATION_ERROR` and `null` for every other code. The submitted value is never repeated.

| Status | Code | When |
|---|---|---|
| 401 | `NOT_SIGNED_IN` | There is no valid session cookie |
| 403 | `FORBIDDEN_MERCHANT` | The merchant is not the user's own, bank staff call a merchant route, or a merchant user calls the bank route |
| 403 | `CONSENT_REQUIRED` | Bank staff open a merchant that has not granted `BANK_ADVISORY` consent, or has withdrawn it |
| 403 | `ROLE_NOT_ALLOWED` | The user's role may not make this write |
| 404 | `NOT_FOUND` | The path, user or record does not exist, or the record belongs to another merchant |
| 405 | `METHOD_NOT_ALLOWED` | The path does not have this method |
| 409 | `INVALID_STATE` | The request does not fit the current state, for example exporting a proposal that is not approved |
| 409 | `SECOND_APPROVER_MUST_DIFFER` | The person who gave the first approval decides again while the second is awaited |
| 409 | `ALREADY_DECIDED` | A person repeats their decision after the proposal was approved or returned |
| 409 | `BOOKS_NEED_SECOND_PERSON` | The person who gave the only approval marks the `BOOKS` leg of the reversal |
| 409 | `STALE_FINDING` | The finding changed after the proposal was made |
| 409 | `DETERMINATION_REQUIRED` | A person must answer the finding first |
| 422 | `VALIDATION_ERROR` | A path, query or body value is not valid |
| 500 | `INTERNAL` | An unexpected error |
| 501 | `NOT_AVAILABLE_YET` | The operation is not available in this mode |

`405` and `500` can come from any path, so the route tables do not list them.

## Merchant isolation

The merchant id in the path is checked against the signed-in user in one place, [`deps.py`](../../backend/src/mra/api/deps.py), before any of the merchant's data is read. A merchant user gets `403 FORBIDDEN_MERCHANT` for every other merchant id, and `404 NOT_FOUND` for another merchant's record asked for under their own id, as if it did not exist. Bank staff reach one merchant at a time through `/api/bank`, and only while its `BANK_ADVISORY` consent stands.

## Sample mode and engine mode

`GET /api/meta` gives the mode in `dataSource`, and in `availability` whether each part is `REAL`, `SAMPLE` or `NOT_AVAILABLE`. Without a data package (`MRA_DATA_DIR` not set) the mode is `SAMPLE`: the reads answer invented content and nothing is stored. With one the mode is `ENGINE`: the reads answer from the rule engine and the stored decisions, and the writes are stored.

Twelve operations can answer `501 NOT_AVAILABLE_YET`: the determination, the approval, the export, the five steps that follow a case, the decision on a credit and its undo, the consent, and the regeneration of the recommendation. In sample mode all twelve do; in engine mode only the regeneration does.

## Regenerating the contract

After a change to a route or a model, run `npm run gen:api` from the repository root: it rewrites `docs/api/openapi.json` and the web app's types in `frontend/src/api/schema.ts`.
The test `backend/tests/api/test_ac_openapi.py` fails when the committed contract differs from the code.
