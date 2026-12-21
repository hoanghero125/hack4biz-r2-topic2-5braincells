# REVIA: AI Merchant Revenue Assurance Agent

Hack4Biz Season 1 · Round 2 · Topic 2 · Team 5 braincells · case sponsor VPBank

REVIA, short for Revenue Intelligence Assistant, is designed to tell a Vietnamese merchant what each order should have paid, and when, across cash, cards, QR codes, e-wallets, its own website, cash on delivery and marketplaces.
It is designed to explain each difference and propose an action for named people to approve, and never to move money or change the books itself.

- **Status:** the engine classifies every one of the 2,400 orders, the API runs on it, and the web app runs on the API (20 December 2026).

## Getting started

You need [uv](https://docs.astral.sh/uv/) and Node.js with npm. From the repository root:

```bash
npm run setup     # uv sync for the backend, npm ci for the web app
npm run dev:api   # terminal 1: the API on http://127.0.0.1:8000
npm run dev:web   # terminal 2: the web app on http://localhost:5173
```

Sign in as a demo user, with no password. Without the data package, which is not committed, this runs on sample data.

Optional: to use the data package, unzip it into `assignment/dataset/`, check it against [`assignment/README.md`](assignment/README.md), and run this in terminal 1 before `npm run dev:api`:

```bash
export MRA_DATA_DIR="$PWD/assignment/dataset/ai-merchant-revenue-assurance"
```

The `mra` commands and the API read a `.env` file at the repository root when there is one; a variable already set in the environment wins over the file.
Start from [`.env.example`](.env.example). `MRA_DATA_DIR` is an absolute path. `ANTHROPIC_API_KEY` is optional; leave it empty for rules only.
Two commands use it: `mra agent smoke` investigates one order with a real model call on each tier (or on one, with `--tier`) and prints the cost; `mra agent run` investigates one order or a merchant's exceptions and stores each case (see [Run the agent](#run-the-agent)).

Details: [`docs/running.md`](docs/running.md).

### See the demo journey

With `MRA_DATA_DIR` set as above, store the proposed actions once, then start the API:

```bash
uv run --project backend mra proposals create
```

Optional, the AI analysis tab: `uv sync --project backend --extra ai`, set `ANTHROPIC_API_KEY`, then run `uv run --project backend mra agent run --data "$MRA_DATA_DIR" --merchant MCH-018` (all 367 cases of the data package cost about USD 11).
Sign in as the MCH-018 business owner.
Without the data package every write action answers `501`. To try approvals on the invented mini data set, set `MRA_DATA_DIR="$PWD/backend/tests/fixtures/mini"` and a temporary `MRA_DB_PATH`, then run `uv run --project backend mra proposals create` and `npm run dev:api` ([`docs/running.md`](docs/running.md#front-end)).

## Competition

The case asks:

> How might we use AI to help Vietnamese merchants know what they should have received, find and explain revenue leakage across channels, and act on it responsibly, while creating sustainable value for both merchants and their bank?

Each team delivers an MVP and 11 [deliverables](#deliverables), judged without a live demonstration.
Marks: Business Analysis 30%, Solution Design Quality 25%, MVP and Feature Quality 25%, Technical Documentation and Presentation 20%.
Deadline: 23:59, 23 December 2026. Details: [`docs/research/01-assignment.md`](docs/research/01-assignment.md).

## Team

| Name | Role | GitHub |
|---|---|---|
| Nguyễn Như An | Project manager | `nevertrustant` |
| Nguyễn Mỹ Dung | Business analyst | `mydung99` |
| Vũ Thùy Linh | Product and marketing | `linhvuuu79` |
| Nguyễn Tiến Đạt | AI and data engineer | `datptitudu2` |
| Đỗ Phạm Bảo Hoàng | Fullstack engineer, repository owner | `hoanghero125` |

Who owns what: [`docs/status.md`](docs/status.md#who-owns-what).

## What the product does

The product is designed to:

1. forecast what each order should pay, and when, from the contract and the calendar;
2. match the forecast with the payment, settlement, bank and book records;
3. classify each difference as a delay, loss, excess or bookkeeping error, and name its cause and amount;
4. propose an action with its evidence for a named person to approve, and record it.

The rule engine computes every amount and decides every proposed action. An AI agent investigates each exception; a checker checks its answer, and the rules-only draft stands in when it fails.

The protections the case requires:

- No refund, chargeback response, journal entry, write-off or claim is executed; an approved action is designed to end as an exported document.
- A second named approver is required above VND 1,000,000 and for any change to the books.
- Money still inside its settlement window is never shown as a loss.
- No merchant sees another's data, and buyers' personal data stays out of prompts, logs and outputs.

## Status

State of each part on 20 December 2026; "built" means merged on `develop`.

| Part | State | Detail |
|---|---|---|
| Rule engine | Built and tested | All 21 causes, bank lines classified; 1,813 matched, 220 waiting, 367 exceptions (loss 181, excess 30, bookkeeping 156). Practice set 50 of 50 |
| Workflow store | Built and tested | Two-person approvals, hash-chained audit trail |
| API behind the contract | Built in part | The investigation read serves stored investigations. Only the regeneration of the recommendation answers `501 NOT_AVAILABLE_YET` in engine mode, and every write route answers `501` in sample mode. |
| Web app | Built | Screens 1 to 10. Screens 11 (rules and method) and 12 (Ask) are not built |
| Measures | Built and tested | Every merchant, by channel and by provider |
| Channel recommendation | Built and tested (rules only) | One verdict per channel, with the closest VPBank service |
| Bank consent | Built | The bank sees a merchant only after consent |
| Investigation agent, its checker and `mra agent run` (`backend/src/mra/agent/`, `guard/`, `batch/`) | Built and tested | Investigates an order on the routine tier and once more on the upper tier when needed, checks every answer, falls back to the rules-only draft, and stores each case; it was run over every exception order of the organisers' data on 17 December 2026 and the results are in `docs/generated/agent-eval.md` (the store itself is not committed) |

The investigation agent, its checker and the command that runs and stores it are built.
In engine mode the investigation read serves what `mra agent run` stored, only the regeneration of the recommendation answers `501 NOT_AVAILABLE_YET` rather than invented content.
Details: [`docs/status.md`](docs/status.md); requirements traced in [`docs/requirements/rtm.md`](docs/requirements/rtm.md).

## What is here

- [`backend/`](backend/): the engine, the workflow store, the HTTP API and the command line, with tests.
- [`frontend/`](frontend/): the web app.
- [`docs/`](docs/): all documents.
- [`assignment/`](assignment/): the case study; the data package goes here, uncommitted.

## Checks

```bash
npm run lint                    # lint and type checks
env -u MRA_DATA_DIR npm test    # all tests; data tests skip
MRA_DATA_DIR=<absolute path to the package folder> npm test   # all tests with the data package
npm run check                   # needs the data package: the practice-set gate
```

`npm run check` prints `PRACTICE SET GATE: net 50 of 50, date 50 of 50`; a pull request quotes that line.

## Run the API

`npm run dev:api` serves on http://127.0.0.1:8000 and reloads when the code changes; `npm start` does the same without reload.
Without `MRA_DATA_DIR` the routes read sample data; with it, they answer from the engine and the workflow store.
The investigation read and an order's latest investigation serve what `mra agent run` stored for the current rule run, and a run's text only when the checker accepted it unchanged. The overview and the measures answer from the engine's figures for the signed-in merchant.

`MRA_SESSION_SECRET` signs the sign-in cookie (set your own outside development); `npm run gen:api` rewrites `docs/api/openapi.json` after a route change.
Details: [`docs/api/README.md`](docs/api/README.md); every other command: [`docs/running.md`](docs/running.md).

## Front end

`npm run dev:api` and `npm run dev:web`, under [Getting started](#getting-started), run the API and the web app; the web app proxies `/api` to the API.
`npm --prefix frontend run test:smoke` runs the end-to-end smoke against the real API.
Screens are Vietnamese; English is chosen in Settings. More commands: [`docs/running.md`](docs/running.md#front-end).

## Run the agent

```bash
uv run --project backend mra agent run --data DIR --merchant ID [--order ID] [--limit N] [--pool N] [--force] [--db PATH]
```

It needs the `ai` extra and `ANTHROPIC_API_KEY`. The spend is capped at USD 15 (`run_budget_cents`).
Proposals, approvals, determinations, consent, the agent's investigations and the audit trail live in one SQLite file, `var/mra.sqlite3` by default.

## Testing

On 20 December 2026, on `develop`: backend 9169 passed and 10 skipped with the data package; front end 1068 of 1068 passed.

### The four demonstration situations and the edge case

| Situation | Records | Finding | Why it is right | Proposed action |
|---|---|---|---|---|
| 1. Money at risk: ORD-00047, MCH-018 | Cash on delivery placed on a holiday; `JNT` holds VND 436,000 | `COD_NOT_REMITTED`, loss VND 418,460 | 79 days past its expected date; net of the carrier fee | Claim to the carrier, one approver |
| 2. Customer money: ORD-00373, MCH-011 | Two `VNPAY` captures of VND 931,000, both paid | `DUPLICATE_CAPTURE`, excess, exposure −922,807 | One sale's net is VND 922,807; twice that arrived | Refund VND 931,000 (the second capture) and book entry, two approvers |
| 3. No loss, no chase: ORD-02186, MCH-018 | Cash on delivery placed on a Saturday; `GHTK` holds VND 134,000 | `IN_TRANSIT`, delay, exposure 0 | Still inside its payout window at the cut-off | No action |
| 4. Books wrong, money right (our choice): ORD-02095, MCH-030 | `MOMO` fee at the 150 bps contract rate; books at the superseded 110 bps | `STALE_FEE_SCHEDULE`, bookkeeping, exposure 0 | The provider charged what the contract allows; books off by VND 6,712 | Internal book correction, two approvers |
| Edge case: ORD-01482 and ORD-01483, MCH-031 | One `MOMO` payment of VND 1,918,000; the gateway and the payout name ORD-01483, the merchant's system ORD-01482 | One `ORDER_MAPPING_ERROR` over both orders, `CONFLICTING_EVIDENCE` | The evidence conflicts, so a person decides before any customer is contacted | Determination, then link and book correction, two approvers |

The actions are the design in section 8.4 of [`docs/proposal/architecture.md`](docs/proposal/architecture.md).
`npm --prefix frontend run test:walk` walks each one on screen.

### The two merchant views

The verdicts are the channel recommendation, computed by rules, each with the closest VPBank service as the alternative.

- MCH-018: 45 orders matched, 6 not yet due, 8 needing action (VND 1,853,890 owed); WEB is CHANGE_PROVIDER, POS is KEEP; for the business as a whole, ADD a separate business account (`ADD_SEPARATE_BUSINESS_ACCOUNT`).
- MCH-011: owed VND 1,838,585 and overpayments to refund VND 1,720,047, never netted; WEB is CHANGE_PROVIDER, SHOPEE and TIKTOK are KEEP.

### The agent

On the 367 exceptions, the routine tier's first answer agrees with the rule engine on 335 of 360 cases (93.06%), the latest answer on 367 of 367.
That is agreement, not accuracy; controls, model comparison and repeated runs were not done.

### Edge cases covered by tests

- Holidays, weekends and the cut-off hour to the second.
- A short payout: in transit inside the window, a loss outside it.
- An order is matched only with one of three clean shapes, and a situation the catalogue does not name goes to a person.
- One person cannot give both approvals; a cut or rewritten audit trail is detected against a recorded head.

Details: [`docs/testing.md`](docs/testing.md).

## Assumptions and limitations

### Assumptions

- The binding rules of Appendix A and the contract file are taken as given; where silent, our own rule choices stand.
- The 4 card orders whose rail matches neither contract fee are priced on the domestic rail and labelled `ASSUMED_CARD_RAIL`.
- The data is synthetic: it shows how the product behaves, not the market or how merchants behave.
- VPBank figures are not in the data, so each carries a dated source or an "assumption" label.

### Limitations

- The engine and the API call no model. The agent runs only from `mra agent run` and `mra agent smoke`, and does not choose, order or explain the channel verdicts, which are the rules' only.
- Five situations absent from the data are not typed precisely (a partial payment refunded in full shows a loss); each goes to a person.
- Every integration with a bank, provider, marketplace or carrier is simulated from the organisers' data package, the only data the product reads.
- The audit trail has no key: see [Verify the audit trail](docs/running.md#verify-the-audit-trail) for what it does and does not detect.
- Sign-in is simulated, and the product runs locally and is not deployed.

Details: [`docs/status.md`](docs/status.md#assumptions).

## Where to read more

- [`docs/proposal/proposal.md`](docs/proposal/proposal.md): the solution proposal.
- [`docs/proposal/architecture.md`](docs/proposal/architecture.md): the detailed design.
- [`docs/research/README.md`](docs/research/README.md): research notes and the decision log.
- Every document: [`docs/status.md`](docs/status.md#documents).

## Deliverables

| No. | Deliverable | State |
|---|---|---|
| 1 | [Project Overview](docs/business/slides/) (.pptx) | Built |
| 2 | [BRD](docs/brd/brd.md), REVIA-BRD-v1.7 ([.docx](docs/brd/REVIA-BRD-v1.7.docx), [.pdf](docs/brd/REVIA-BRD-v1.7.pdf)) | One BRD; its body is at most 20 pages, with the cover and the appendices outside the organisers' limit. The .docx file is built from `docs/brd/brd.md` by `docs/brd/export/export.sh`, then `docs/brd/export/update_contents.sh` |
| 3 | [Business Flow Diagram](docs/diagrams/), As-Is and To-Be | The business analyst's BPMN diagrams `REVIA-BPMN-as-is.pdf` and `REVIA-BPMN-to-be.pdf`, at full size in BRD Appendix D; steps in BRD §3. The team's `REVIA-business-flow-*.pdf` show the same journey from the AI's role |
| 4 | [Use Cases and User Stories](docs/requirements/use-cases.md) | Version 1.3, final |
| 5 | [Wireframe or UI Mockup](docs/design/ui-mockup.md) | Complete |
| 6 | [Sequence Diagram](docs/diagrams/) | Drawn |
| 7 | [API Specification](docs/api/README.md) | Written, tested |
| 8 | [Prompt Engineering Document](docs/generated/prompt-engineering.generated.md) | Generated |
| 9 | Source code | Submitted: tag `r2-submission` (hash in the submission form and the video) |
| 10 | README | Written |
| 11 | Video Demo (3 to 5 minutes) | Link added at submission; states the submitted hash |

Details: [`docs/status.md`](docs/status.md#deliverables).

## Data and privacy

The data package, which holds buyers' names, phone numbers and addresses, is not committed.
The loader skips those columns and keeps no clear bank-line text, so none of it reaches an output, a log or a prompt.
