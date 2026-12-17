# REVIA: AI Merchant Revenue Assurance Agent

Hack4Biz Season 1 · Round 2 · Topic 2 · Team 5 braincells · case sponsor VPBank

REVIA, short for Revenue Intelligence Assistant, is the name of the product. A Vietnamese merchant collects through cash, cards, QR codes, e-wallets, its own website, cash on delivery and marketplaces, and each channel pays on its own schedule with its own fees. The product is designed to work out, for every order, what the merchant should have received and when, to compare that with what arrived, and to say whether a difference is a delay, a loss, an excess or a bookkeeping error. For each exception it is designed to name the cause and the amount at stake and to propose an action for named people to approve. It is designed never to move money or change the books itself. It is being built for the case below, and the Status line says what exists today.

- **Status:** the engine (all 21 causes of the case's catalogue, bank lines, every one of the 2,400 orders classified) runs. The API has its full contract, and in engine mode its orders, order detail, findings (the action queue, in the BRD's R-26 order), proposals, approvals, answers to findings, export packs, cause catalogue, overview, measures (by channel and by provider) and channel recommendation (rules only: one verdict per listed channel, with the VPBank alternative) run on the rule engine, the action policy and the workflow store; the investigation read serves what `mra agent run` stored, only the regeneration of the recommendation answers `501 NOT_AVAILABLE_YET` rather than invented content, and `/api/meta` says which parts are real. `mra figures` writes every merchant's measures to `docs/generated/figures.md`. In sample mode (no data package) the routes read invented content and every write answers `501`. With real data, consent is stored: a bank user's merchant list holds the merchants whose latest advisory consent is a grant (none on a fresh database), and the bank summary answers `403 CONSENT_REQUIRED` until one is given, then the merchant's totals and the channel verdicts of its rules-only recommendation (never the merchant-level advice). The web app runs on that API: Sign in, Overview, Orders, the Case file (Summary, Evidence, AI investigation, Proposal and History tabs), To do, On the way, Proposals and approvals, Channel analysis (Measures, Advice and Sharing with the bank tabs), and for bank staff Businesses and Business summary. The investigation agent, its checker and the command that runs and stores it are built. The agent was run over the 367 exceptions of the organisers' data: the routine tier's first answer agrees with the rule engine on 335 of 360 cases (93.06%, 95% interval 89.95% to 95.25%) and the latest answer, after at most one run on the upper tier, on 367 of 367; the agent's own answer is shown on 333 of 367 cases (90.74%) and the rules' on 34. That is agreement with the rule engine, not accuracy, and the control orders, the model comparison and repeated runs were not done (`docs/generated/agent-eval.md`). The figures in the documents were frozen on 18 December 2026, from the generated files in `docs/generated/` and the financial model. State as of 18 December 2026; the table under [Status](#status) has the detail and [Limitations](#assumptions-and-limitations) the exact behaviour of the API.
- **See it run:** after [Getting started](#getting-started), the steps are in [Run the API](#run-the-api) and [Front end](#front-end); the data package is not in the repository, so without it the product runs on sample data.
- **Submission deadline:** 23:59, 23 December 2026.

## Competition

In Round 2, Topic 2, the case sponsored by VPBank asks:

> How might we use AI to help Vietnamese merchants know what they should have received, find and explain revenue leakage across channels, and act on it responsibly, while creating sustainable value for both merchants and their bank?

Round 2 asks each team for an MVP that runs the whole workflow on the organisers' synthetic data package, and for 11 deliverables (see [Deliverables](#deliverables)). There is no live demonstration: the judges assess the video, the repository, the slides and the documents, and the organisers do not run the product. Marks: Business Analysis 30%, Solution Design Quality 25%, MVP and Feature Quality 25%, Technical Documentation and Presentation 20%. The top four teams, two per topic, advance to the Hackathon. The case digest is [`docs/research/01-assignment.md`](docs/research/01-assignment.md).

## Team

| Name | Role | GitHub |
|---|---|---|
| Nguyễn Như An | Project manager | `nevertrustant` |
| Nguyễn Mỹ Dung | Business analyst | `mydung99` |
| Vũ Thùy Linh | Product and marketing | `linhvuuu79` |
| Nguyễn Tiến Đạt | AI and data engineer | `datptitudu2` |
| Đỗ Phạm Bảo Hoàng | Fullstack engineer, repository owner | `hoanghero125` |

The fullstack engineer owns the engine, the API, the web app, the approvals and the repository. The AI and data engineer owns the investigation agent, its checker, the evaluation, the channel recommendation and the prompt engineering document. The project manager runs the board, the flow diagrams, the video and the submission. Product and marketing own the product proposal, the wireframes, the financial case and the slides. The business analyst owns the requirements, the use cases and user stories, and the final check of every document against the generated figures. The full split is in section 13 of [`docs/proposal/proposal.md`](docs/proposal/proposal.md).

## What the product does

This is what the product is designed to do. [Status](#status) says which parts exist today.

1. **Forecast.** Compute from the contract terms and the calendar what each order should pay and when.
2. **Match.** Compare that forecast with what arrived in the payment, settlement, bank and book records.
3. **Classify.** Say whether a difference is a delay (wait), a loss (claim), an excess (give back) or a bookkeeping error (correct the books).
4. **Find the cause.** Name the cause, the amount at stake and who should act.
5. **Propose.** Draft a proportionate action with its evidence: a claim, a refund, a book correction, or nothing.
6. **Approve and record.** A named person approves each proposal, and every finding and action is recorded with its source records and approvers.

The protections the case requires, and the design keeps:

- The product never executes a refund, chargeback response, journal entry, write-off or claim. An approved action is designed to end as an exported document.
- A second named approver is required above VND 1,000,000 and for any change to the books.
- Money still inside its settlement window is never shown as a loss.
- One merchant never sees another merchant's data, and buyers' personal data stays out of prompts, logs and outputs.

The team agreed the product idea on 14 December 2026. The team product proposal, in Vietnamese, is in [`docs/proposal/`](docs/proposal/): the file whose name ends in `-de-xuat-nhom.md`.

## Status

As of 18 December 2026. "Built" means merged on `develop`.

| Part | State | Detail |
|---|---|---|
| Rule engine (`backend/src/mra/core/`) | Built and tested | All 21 catalogue causes. Bank lines are classified from their structured fields. An order is typed matched only when it has one of three clean shapes (sold and paid; returned and refunded; cancelled and settled). On the 2,400 orders: 1,813 matched, 220 waiting inside the payout window, 367 exceptions (loss 181, excess 30, bookkeeping 156), 0 cause pending, 0 not assessed. Owed to merchants VND 62,569,719; held for customers VND 17,436,254. The practice set passes 50 of 50 on net and on date |
| Workflow store (`backend/src/mra/workflow/`) | Built and tested | Proposals, approvals by two different named people, determinations, consent and an append-only, hash-chained audit trail in one SQLite file. The API stores and reads them in engine mode |
| Mini data set (`backend/tests/fixtures/mini/`) | Built and tested | Invented orders in the data package's schema, one per cause plus near-misses, orders with two problems and calendar edges, so the tests run without the organisers' data |
| API contract | Built and tested | Every route of the contract, described in `docs/api/openapi.json`, which a test keeps equal to the code |
| API behind the contract | Built in part | In engine mode the orders, findings, proposals, consents, audit events, cause catalogue, overview, measures, recommendation and bank summary answer from the engine, the policy and the store, and approvals, answers, consent and the export are stored. The investigation read serves stored investigations. Only the regeneration of the recommendation answers `501 NOT_AVAILABLE_YET` in engine mode, and every write route answers `501` in sample mode. See [Limitations](#assumptions-and-limitations) |
| Web app (`frontend/`) | Built | Screens 1 to 10 of BRD section 4, on the real API: Sign in, Overview, Orders with its detail panel, the Case file and its five tabs, To do, On the way, Proposals and approvals, Channel analysis and its three tabs, and for bank staff Businesses and Business summary. With real data the Businesses list is empty until a merchant grants consent. Screens 11 (rules and method) and 12 (Ask) are not built. What single user stories still lack is named in [`docs/requirements/use-cases.md`](docs/requirements/use-cases.md) |
| Documents | Built | The proposal and design, the BRD (version 1.0, approved by the product owner on 18 December 2026), the requirements matrix and the use cases and user stories (both version 1.2), the wireframes and UI mockup (`docs/design/`), research notes 01 to 11 and the decision log, the business analyst's BPMN diagrams of the As-Is and the To-Be and four earlier diagrams, the API specification, the financial model, the slide storyline and the deck, the VPBank terms table, the team guide |
| Action policy (`backend/src/mra/core/policy.py`) | Built and tested | Decides the proposed action, its components, the number of approvals, the journal lines and the reference dates for a finding, or that it only waits |
| Proposals (`backend/src/mra/proposals.py`, `mra proposals create`) | Built and tested | Turns the policy's plans into stored proposals and keeps each tied to the finding it rests on |
| Wiring of the workflow routes to the store | Built | Consent, the audit list, proposals, approvals, answers to findings and the export pack run on the store in engine mode |
| Investigation agent, its checker and `mra agent run` (`backend/src/mra/agent/`, `guard/`, `batch/`) | Built and tested | Investigates an order on the routine tier and once more on the upper tier when needed, checks every answer, falls back to the rules-only draft, and stores each case; it was run over every exception order of the organisers' data on 17 December 2026 and the results are in `docs/generated/agent-eval.md` (the store itself is not committed) |
| Agent evaluation (`backend/src/mra/agent_eval.py`, `agent_eval_store.py`, `mra agent eval`) | Built in part | Reads the stored runs read-only, calls no model, and writes `docs/generated/agent-eval.md` and `agent-eval.json`: coverage, what is shown, agreement of the answer's primary cause with the rule engine (with a 95% Wilson interval, for the routine tier's first answer and for the latest answer, and per core cause), failures apart from the score, tiers, checker rules per tier, why a case is not shown live, cost, tokens and time. Left out: the 100 control orders, the model comparison and routed result, repeated runs, the oracle and null-agent wiring checks, the hand-verified cases, the other separate metrics of architecture 4.10 and the commit in the stamp. It reports the run over the 367 exception orders of the organisers' data, which is stored in `var/` and not committed |
| Prompt engineering document (`backend/src/mra/prompt_document.py`, `mra prompt-document`) | Built and tested | Models and parameters, system prompt, examples, tools, output schema, guardrails and edge cases, all read from the code; written to `docs/generated/prompt-engineering.generated.md` |
| Measures (`backend/src/mra/core/measures.py`, `mra figures`) | Built and tested | The measures of architecture section 6 for every merchant, by channel and by provider, and for the whole package, with the merchant overview; written to `docs/generated/figures.md`, with the rule parameters in `docs/generated/rules.md` |
| Channel recommendation with the VPBank alternative (`backend/src/mra/core/recommend.py`, `vpbank.py`) | Built and tested (rules only) | One verdict per listed channel by a fixed precedence, from the thresholds of `RecommendParams` (`docs/generated/rules.md`), with the closest VPBank service priced from `backend/src/mra/reference/vpbank_terms.csv` and `vpbank_service_map.csv`. The Advice tab of Channel analysis shows these verdicts; the agent writes no channel advice. On the organisers' data: 99 channel verdicts, keep 66, change provider 20, add 11 and drop 2, and a separate business account advised to 4 merchants (section 9 of `docs/generated/figures.md`) |

## What is here

| Path | Contents |
|---|---|
| [`backend/`](backend/) | The Python package `mra` (`backend/src/mra/`): the engine in `core/`, the workflow store in `workflow/`, the HTTP API in `api/` and the command line in `cli.py`. The tests are in `backend/tests/` |
| [`frontend/`](frontend/) | The web app (Vite, React, TypeScript, Tailwind): screens 1 to 10 of BRD section 4 (see [Status](#status)) |
| [`docs/`](docs/) | All documents: `api/` (the API specification and the generated API description), `brd/`, `business/`, `design/` (the wireframes, screenshots and the UI mockup document), `diagrams/`, `generated/` (the figures and rules tables, the prompt engineering document and the agent evaluation), `proposal/`, `requirements/`, `research/` and `team/` (see [Where to read more](#where-to-read-more)) |
| [`assignment/`](assignment/) | The official case study. On your machine only, the organisers' data package and their guide to the BuildToLaunch platform |
| [`research/dataset-study/scripts/`](research/dataset-study/scripts/) | The scripts that reproduce every figure in the dataset study |
| `.github/workflows/` | The continuous integration job |

## Getting started

**Prerequisites**

- [uv](https://docs.astral.sh/uv/), which manages the Python environment. It installs Python 3.12.16, the version pinned in `backend/.python-version`, when it is missing.
- Node.js with npm, which runs the project's scripts and the web app. Nothing pins the Node or uv version on your machine; the continuous integration job uses Node 24 and uv 0.13.6.

**Install**

```bash
npm run setup   # uv sync for the backend, npm ci for the web app
```

**Put the data package in place.** The package is not committed. Each person places a copy:

1. Get `H4B S1_Round 2_Topic 2_dataset.zip` from the organisers.
2. Unzip it into `assignment/dataset/`, so that `assignment/dataset/ai-merchant-revenue-assurance/README.md` exists.
3. Check your copy against the checksums in [`assignment/README.md`](assignment/README.md).

**Environment variables.** The `mra` commands and the API read a `.env` file at the repository root at start-up when there is one; a variable already set in the environment wins over the file. `npm test` is the exception: its test configuration blocks the file, so export `MRA_DATA_DIR` in the shell to run the data tests. To use the file, copy [`.env.example`](.env.example) to `.env` and fill it in. It is git-ignored: never commit it, and never paste a real value into an issue, a pull request or a chat.

| Variable | Purpose |
|---|---|
| `MRA_DATA_DIR` | The folder of the organisers' data package, the one that holds `data/`, `reference/` and `practice_set/`. Use an absolute path: the tests start the command line from other folders, and a relative path breaks them |
| `ANTHROPIC_API_KEY` | Key for the AI agent. Leave it empty to run with rules only. Two commands use it: `mra agent smoke` investigates one order with a real model call on each tier (or on one, with `--tier`) and prints the cost; `mra agent run` investigates one order or a merchant's exceptions and stores each case (see [Run the agent](#run-the-agent)). It needs the optional `ai` extra (`uv sync --extra ai` in `backend`). The API and every other command call no model |
| `MRA_SESSION_SECRET` | Signs the API's sign-in cookie. See [Run the API](#run-the-api) |

To set the data folder for one shell, run this from the repository root:

```bash
export MRA_DATA_DIR="$PWD/assignment/dataset/ai-merchant-revenue-assurance"
```

`mra forecast`, `mra check`, `mra assess` and `mra figures` also accept `--data <folder>`. `mra serve` and `npm test` take no `--data` option.

## Checks

`.npmrc` silences npm's own messages so that `npm run check` prints its result first. Add `--loglevel=notice` to see them.

```bash
npm run lint                    # ruff check, ruff format check, mypy (all without their caches), ESLint and the TypeScript check
env -u MRA_DATA_DIR npm test    # pytest over backend/tests, then Vitest over the web app; data tests skip with a notice
MRA_DATA_DIR=<absolute path to the package folder> npm test   # the same with the data package: nothing skips
npm run check                   # with the data package: the practice-set gate
```

`npm run check` needs the data package. Its first line is:

```text
PRACTICE SET GATE: net 50 of 50, date 50 of 50
```

Before a pull request, the author runs these and pastes that line into the description.

### Assess every order

```bash
mkdir -p out
uv run --project backend mra assess --out out/assess.csv
```

Writes one row per order (merchant, order, primary code, difference type, entitlement, basis, money received, exposure, labels, always-review) and prints a summary. On the organisers' data the summary reads:

```text
Run <id>: 2400 orders assessed
By difference type:
  DELAY: 220
  LOSS: 181
  EXCESS: 30
  BOOKKEEPING: 156
  NONE: 1813
  NOT_ASSESSED: 0
...
Cause pending 0 orders
Not assessed 0 orders
Owed to merchants: VND 62,569,719
Held for customers: VND 17,436,254
```

The summary also lists the orders and the exposure of each of the 21 codes, the labelled parts of the exposure, and the merchant-level lines (bank interest, bank fees, owner top-ups, period cost adjustments) that belong to no order.

```bash
uv run --project backend mra forecast --out out/forecast.csv
```

Writes one row per order: order, merchant, contractual net in VND, expected payout date, the reason when there is no figure, and any labels. It prints nothing. `out/` is git-ignored.

## Run the API

```bash
npm run dev:api   # serves on http://127.0.0.1:8000 and reloads when the code changes
npm start         # the same, without reload
```

The routes answer under `/api`. For example, `curl http://127.0.0.1:8000/api/meta` reports the data source: `"dataSource":"SAMPLE"` without `MRA_DATA_DIR`, `"dataSource":"ENGINE"` with it. An invalid data folder stops the start.

- **Sample or engine.** Without `MRA_DATA_DIR`, the routes read sample data and every write answers `501 NOT_AVAILABLE_YET`. With it set, the orders list, the order detail and the findings list serve the engine's assessment and the action policy's decisions for the signed-in merchant, `GET /api/meta` carries the run id that `mra assess` prints, the rules version and the checksum of the data package's manifest, and the demo users are generated from the data. `GET /api/meta` carries an `availability` object that says, part by part, whether the answers are `REAL`, `SAMPLE` or `NOT_AVAILABLE`, and whether a write is stored. What every other route answers in engine mode is set out under [Limitations](#assumptions-and-limitations).
- **Sign-in is simulated.** Pick a user from `GET /api/demo-users`, then `POST /api/session {"userId": ...}`. The session is a signed, HttpOnly cookie named `mra_session`. `MRA_SESSION_SECRET` is the signing key. It has a fixed development default, so set your own value anywhere but on a development machine.
- **The API description and the types.** After a change to the routes or models, run `npm run gen:api`. It rewrites `docs/api/openapi.json` and then the web app's types in `frontend/src/api/schema.ts`. A test fails when either committed file differs from what the code generates.
- **The figures and the rules table.** After a change to the rules or their parameters, run `npm run gen:figures` with the data package set. It rewrites `docs/generated/figures.md` (with the recommendation counts of section 9) and `docs/generated/rules.md` (with the recommendation thresholds). A test fails when the committed rules table differs from the code and, with the package, when the committed figures differ from a fresh run.
- **The agent evaluation.** After a new stored run, run `npm run gen:agent-eval` with the data package set (it reads `var/mra.sqlite3`, or `MRA_DB_PATH`). It rewrites `docs/generated/agent-eval.md` and `agent-eval.json`. No test compares them with a fresh run, because CI has no store; a test checks that they agree with each other.
- **The prompt engineering document.** After a change to the agent, its prompt, tools, schema, checker or parameters, run `npm run gen:prompt-document` (no data package needed). It rewrites `docs/generated/prompt-engineering.generated.md`, built from the code. A test fails when the committed file differs from what the code generates.

## Front end

The web app is in `frontend/`. You sign in as one of the seeded demo users, with no password. A user's name is the label of its role and the merchant code, for example `Owner MCH-018`, and the bank user is `Bank staff`: no trade name or person's name is shown before sign-in. A merchant user lands on the Overview; a bank user lands on `/bank`, the Businesses list, and opens a merchant's Business summary from it. Screens are Vietnamese by default with an English switch.

```bash
npm run dev:api                              # terminal 1: the API on http://127.0.0.1:8000
npm run dev:web                              # terminal 2: Vite on http://localhost:5173, proxying /api to the API
npm --prefix frontend run dev:fixtures       # the web app with no API: it answers from local sample data
npm run build                                # production build into frontend/dist
npm --prefix frontend test                   # Vitest and Testing Library, no server needed
npm --prefix frontend run test:layout        # Playwright layout and accessibility checks in sample-data mode
npm --prefix frontend run test:smoke         # Playwright end-to-end smoke against the real API
MRA_DATA_DIR="$PWD/backend/tests/fixtures/mini" MRA_DB_PATH="$(mktemp -d)/mra.sqlite3" \
  npm --prefix frontend run test:smoke       # the same smoke in engine mode over the mini data set
MRA_DATA_DIR=<absolute path to the package folder> MRA_WALK_STORE_SOURCE=<a store file made on that data> \
  npm --prefix frontend run test:walk        # the four situations and the edge case clicked through on the organisers' data
npm --prefix frontend run shots:docs         # retake the screenshots of docs/design on the mini data set
```

Set `MRA_DATA_DIR` before `npm run dev:api` to see real orders.

The engine-mode smoke above needs an absolute `MRA_DATA_DIR`, because the smoke starts the API from `frontend/`.

`test:layout` and `test:smoke` drive headless Chromium and need the Playwright Chromium build: `npx playwright install chromium` in `frontend/`, or `npx playwright install --with-deps chromium` on a fresh Linux machine, which is what CI runs. Both start their own servers on port 5173 (`test:smoke` also on 8000) and fail if the port is taken, so free the ports first. `test:smoke` runs against the engine when `MRA_DATA_DIR` is set (give it `MRA_DB_PATH` too, so that it does not touch `var/`); CI runs it in both modes: in sample mode, and in engine mode with `MRA_DATA_DIR` set to `backend/tests/fixtures/mini`, which needs no organisers' data. It signs in as a merchant user and as a bank user, and fails on any answer of 4xx or 5xx except the `401` the visitor's session check returns. In engine mode, on a fresh database, the bank page must show its empty list, and the smoke also clicks through the mirror of each situation and of the edge case on the mini data set.

`test:walk` runs only when both variables point at something that exists: the folder of the organisers' data package, and a store file made on it that holds the proposals (`mra proposals create`) and the agent's investigations (`mra agent run`), because the walk reads the stored investigation of each case. It copies the store into a private temporary folder and approves and exports on the copy, so the store it is given is never written; without the variables every test is skipped with its reason. `shots:docs` needs no data package and no model key: it starts the API over the mini data set with a new store of its own and rewrites the pictures in `docs/design/images/`. Both use ports 8000 and 5173.

## Verify the audit trail

Proposals, approvals, determinations, consent, the agent's investigations and the audit trail live in one SQLite file, `var/mra.sqlite3` by default or the path in `MRA_DB_PATH`. The file is git-ignored. In engine mode the API writes it: a consent, a person's answer to a finding, an approval or rejection of a proposal and the export of an approved one are stored there, and `mra proposals create` writes the proposals (below). Starting the server writes nothing, and a file that is not a workflow database, or whose audit chain does not verify, stops the start. On a fresh checkout the check below prints `no workflow database at var/mra.sqlite3`.

```bash
uv run --project backend mra audit verify   # add --db PATH to check another file
```

It reads the file without changing it and prints one line:

- `AUDIT CHAIN OK: <n> events, head <sequence>:<hash>`, or `AUDIT CHAIN OK: 0 events, no head` (exit 0);
- with `--expect <sequence>:<hash>`, a head recorded earlier: `AUDIT CHAIN OK: <n> events, head <sequence>:<hash>, expected <sequence>:<hash> found` (exit 0), or `AUDIT CHAIN BROKEN at sequence <s>:` with `the trail was cut` or `the trail was rewritten` (exit 1);
- `AUDIT CHAIN BROKEN at sequence <s>: <reason>`, or `AUDIT CHAIN BROKEN: <reason>` when a protecting trigger is missing or altered (exit 1);
- `no workflow database at <path>`, `not a workflow database: <path>` or `workflow database cannot be read now: <path>` when the file is missing, is not a workflow database or is locked or busy (exit 2);
- a usage error, with no check, when the `--expect` value is malformed (exit 2).

Write the printed head down outside the database. The pack the API's export answers carries one too (its `head` field, written `<position>:<hash>`): it names the export event in that merchant's own trail, the same two values the merchant's audit list shows for it, so it is checked against that merchant:

```bash
uv run --project backend mra audit verify --merchant <merchantId> --expect <position>:<hash>
```

`--merchant` needs `--expect`: without it the command is a usage error (exit 2). The command is run by whoever holds the database file, an operator; it is not an API route. It first checks the whole chain as above, then rebuilds the merchant's own trail on the same read-only connection (the file is not changed) and looks for the position and hash. A file that cannot be read for the merchant's trail gives the same exit-2 lines as above (`not a workflow database: <path>` or `workflow database cannot be read now: <path>`). It prints `AUDIT CHAIN OK: <n> events, head <sequence>:<hash>, expected <position>:<hash> found in the trail of merchant <merchantId>` (exit 0), or `AUDIT CHAIN BROKEN:` with `it was cut` (the position is beyond the trail) or `it was changed` (another hash at that position) (exit 1). Without `--merchant`, `--expect` is a head of the whole database as before. With `--expect`, a change or removal of any event up to that head is detected. Events written after the last recorded head are protected by the triggers only: the chain has no key, so a person with write access to the file can rewrite them undetected.

## Create the proposals

```bash
uv run --project backend mra proposals create   # add --data DIR and --db PATH to name either
```

For every merchant of the data package it runs the rules and the action policy and stores the proposed actions that have a plan, as the product's own system actor. A finding that waits, a matched order, and a finding that needs a person's answer first are not stored (an answer given through the API stores the proposal it leads to). It prints ids and counts only: the run id and the number of merchants, the proposals created and how many of them are held for a determination, the proposals superseded because their finding changed or is gone and how many were replaced, the plans already stored, the waits, the findings awaiting an answer and the deferred ones, and the plans the store or the policy refused, one line each. Running it again on the same data stores nothing. After a new data package or new rules it supersedes the open proposals whose finding changed and stores their replacements; approved, rejected, exported and deferred proposals are never touched. It exits 0, 1 when something was refused or the database's audit chain does not verify, and 2 when the data package or the database cannot be used. Check the trail afterwards with `mra audit verify`.

## Run the agent

```bash
uv run --project backend mra agent run --data DIR --merchant ID [--order ID] [--limit N] [--pool N] [--force] [--db PATH]
```

It needs the `ai` extra and `ANTHROPIC_API_KEY`, and refuses without them (exit 4). `--data` is required. It investigates one order, or the merchant's exceptions, and stores each case in the workflow database as it finishes. It resumes: a completed investigation that the checker accepted, with the same inputs, is not asked again, while failed ones are; `--force` asks every one again. The spend is capped at USD 15 (`run_budget_cents`), and a reserve is held for each case that may call the model. It prints counts, tokens and cost, never text. It exits 0, 1, 2, 4, or 5 when it stopped early or a case failed for a reason a later run can fix. A case the rules refuse is reported and the command exits 2.

## Evaluate the agent

```bash
uv run --project backend mra agent eval --out docs/generated   # add --data DIR and --db PATH to name either; or: npm run gen:agent-eval
```

It writes `agent-eval.md` and `agent-eval.json` from the cases `mra agent run` stored. It opens the database read-only, calls no model and needs neither the `ai` extra nor a key. It takes the exception orders and the rule engine's primary cause of each from the data package, and counts each order once, by its latest stored case; earlier attempts of an order are counted apart. It refuses (exit 2, nothing written) when the store holds cases of another rule run and not every exception order of the current run, so that one report describes one run. "Correct" means that the answer's primary cause is the rule engine's: agreement with the engine, not accuracy against an outside truth. The upper tier runs again when the routine run ends in a refusal, or its answer does not fit the schema, is rejected, agrees only in part, disagrees or has no opinion, so the latest answer includes that second run; the report therefore gives the routine tier's first answer as its first row and the latest answer after it. The report holds the figures; the two headline rates are repeated under the Status line. Runs that failed are listed by class and are never scored. The files hold counts only: no order or merchant id and no text of an answer. The committed files come from the real store, which CI does not have, so a test keeps the two files equal to each other and the JSON equal to the structure the code makes, not to a fresh run.

## Testing

Run the commands under [Checks](#checks). On this tree, without the data package, backend 8641 passed and 447 skipped, front end 323 passed; with it, backend 9078 passed and 10 skipped. Most skipped tests need the organisers' data, and each skips with a notice; the 10 that still skip with the data are the tests of the model client, which need the optional `ai` extra (the `anthropic` package) and run after `uv sync --extra ai` in `backend`.

**What the suites cover**

| Suite | Covers |
|---|---|
| `backend/tests/core/` | Calendar and cut-off edges, whole-VND arithmetic, rule parameters, the data loader, the forecast, matching, every cause and its sizing, bank lines, the payout window, the clean-shape rule for matched orders, the action policy, the Channel analysis measures and the overview figures, the channel recommendation rules (`test_ac_recommend*.py`), the VPBank reference loader and blocks (`test_ac_vpbank.py`), the mini data set, the command line (with `mra figures`, `mra prompt-document` and the drift of `docs/generated/`) and the repository's own rules |
| `backend/tests/workflow/` | The workflow store: proposals and their states, two different named approvers, determinations, consent, merchant scoping, the audit trail, its hash chain and its tamper checks |
| `backend/tests/api/` | Every route and its errors, response conventions, sign-in and the cookie, merchant isolation, no personal data in responses, the engine, the action policy and the store behind the routes (orders, findings, proposals, approvals, answers to findings, consent, the audit list and the export pack), the overview, measures and bank summary from the engine, the recommendation, the 501 answer of its regeneration, the investigation read from the store, `mra proposals create`, the four situations through the API, the rules behind the 409 answers, and the match between the committed OpenAPI file and the code |
| `frontend/src/`, `frontend/e2e/`, `frontend/e2e-smoke/`, `frontend/e2e-walk/` | Component and behaviour tests of the web app, layout and accessibility checks, the end-to-end smoke against the real API with the mirrors of the situations on the mini data set, and the walk of the situations over the organisers' data |

### The four demonstration situations and the edge case

The case fixes three orders and asks for a fourth of the team's choice. Each entry gives the records that decide it, what the rule engine reports today, why that is right, and how to see it. The orders are found by the general rules: no product code names them. The records and the arithmetic in full are in [`docs/research/04-demo-situations.md`](docs/research/04-demo-situations.md).

To see an entry, set `MRA_DATA_DIR` to the absolute path of the data package and run its named test, or read the order's line in the assessment file:

```bash
uv run --project backend pytest backend/tests/core/test_assess_data.py -k <test keyword>
mkdir -p out && uv run --project backend mra assess --out out/assess.csv
grep ORD-00047 out/assess.csv
```

On screen, each entry is walked from sign-in to the approval or the export by `npm --prefix frontend run test:walk` (see [Front end](#front-end)); [`docs/design/ui-mockup.md`](docs/design/ui-mockup.md), part 3, shows the same journeys on the mini data set.

**1. Money at risk: ORD-00047, merchant MCH-018.** Test keyword `assess_ac7_money_at_risk`.

- Records: a cash-on-delivery order placed on 2 September 2026, a holiday in the sandbox calendar, and delivered on 3 September. The carrier `JNT` collected VND 436,000 and the shipment's remittance is still `pending`; there is no payout line and no bank credit. The contract allows 7 business days and a carrier fee of 150 bps plus VND 11,000.
- Finding: `COD_NOT_REMITTED`, a loss of VND 418,460.
- Why it is right: the holiday moves the base day to Thursday 3 September, so the expected date is Monday 14 September 2026, the same date as the shipment's expected remittance. Grace ends on 15 September, before the cut-off of 2 December, so the money is 79 days past its expected date. The loss is the net after the carrier fee (411,000 + 25,000 − 17,540 = 418,460), not the full collection of 436,000.

**2. Customer money: ORD-00373, merchant MCH-011.** Test keyword `assess_ac7_customer_money`.

- Records: two successful `VNPAY` captures of VND 931,000, three minutes apart on 14 September 2026; one settlement dated 15 September paid both (VND 1,845,614 received); no refund; the books show one receipt. The contract is 88 bps with a payout the next business day.
- Finding: `DUPLICATE_CAPTURE`, an excess. The merchant holds VND 922,807 more than it is entitled to, so the exposure is −922,807.
- Why it is right: the contractual net of one sale is 916,000 + 15,000 − 8,193 = 922,807 (the fee is 931,000 × 88 bps, rounded to 8,193), and twice that arrived on the expected day. The customer was charged 931,000 and is owed that amount; a full refund costs the merchant the 8,193 fee on the second capture unless the provider returns it.

**3. No loss, no chase: ORD-02186, merchant MCH-018.** Test keyword `assess_ac7_no_loss_no_chase`.

- Records: a cash-on-delivery order placed on Saturday 21 November 2026 at 18:58 and delivered on 22 November. The carrier `GHTK` collected VND 134,000, the remittance is `pending`, and there is no payout. It has the same surface as the first situation.
- Finding: `IN_TRANSIT`, a delay with exposure 0: no loss and no action.
- Why it is right: the order was placed on a Saturday, so the base day is Monday 23 November and seven business days later is Wednesday 2 December 2026. Grace ends on 3 December and the cut-off date, 2 December, is not past it, so the order is inside its window. The net of VND 120,990 (119,000 + 15,000 − 13,010) is expected, not lost. Only the date rule separates this order from the first.

**4. Books wrong, money right (the team's choice): ORD-02095, merchant MCH-030.** Test keyword `assess_ac7_bookkeeping_stale_fee`.

- Records: a `MOMO` payment on the own-website channel of a household business. The payout fee is 150 bps of the amount, the contract rate in force since 15 October 2026; the books recorded the superseded rate of 110 bps.
- Finding: `STALE_FEE_SCHEDULE`, bookkeeping. Entitlement and money received are both VND 1,652,830, the exposure is 0, and the books differ from the money by VND 6,712 (a fee of 25,170 against 18,458 booked).
- Why it is right: the provider charged what the contract in force allows, so there is nothing to claim; the books used an old rate, so the correction is internal. The expected payout date is 18 November 2026.

**Edge case: two identifiers disagree, ORD-01482 and ORD-01483, merchant MCH-031.** Test keyword `assess_ac7_the_pair`.

- Records: one `MOMO` payment of VND 1,918,000. The gateway's order reference and the payout line name ORD-01483; the merchant's own system links it to ORD-01482. Both orders are delivered, for the same amount.
- Finding: `ORDER_MAPPING_ERROR`: one finding spanning both orders, labelled `CONFLICTING_EVIDENCE` and always sent to a person. The exposure of VND 1,918,000 sits provisionally on ORD-01482, the order the merchant's system links, and ORD-01483 shows 0. The link follows the gateway reference.
- Why it is right: the bank received one payment and one delivered sale of VND 1,918,000 is unpaid, whichever reading is correct. The evidence contradicts itself, so a person decides, and nothing goes to either customer until they do.

The assessment file shows the code, the difference type, the entitlement, the money received, the exposure, the labels and the always-review flag of each order. It does not show the book difference of VND 6,712 or that the two orders of the pair share one finding; the tests above check both.

The proposed action and the approval path for each situation (a claim to the carrier with one approver; a refund and a book entry with two; no action; an internal book correction with two; a determination by a person first, then a link and book correction with two) are the design in section 8.4 of [`docs/proposal/architecture.md`](docs/proposal/architecture.md). The rule engine's action policy decides them and its tests check them (`backend/tests/core/test_ac_policy_data.py`, which needs the data package); the API serves them in engine mode, and `backend/tests/api/test_ac_proposals_situations.py` checks each situation through the API, on the mini data set and on the data package. On a mis-linked pair nothing is stored before a person answers and the finding reads `AWAITING_DETERMINATION` (`test_ac_proposals_command.py`, `test_ac_routes_findings.py`); a link answer stores the determination and creates the proposal in one transaction (`test_ac_proposals_determinations.py`, `backend/tests/workflow/test_ac_determine_and_propose.py`). A held proposal that is not a pair answers `409 DETERMINATION_REQUIRED` to an approval (`test_ac_proposals_approvals.py`). A two-approval proposal needs two different named people (`backend/tests/workflow/test_ac_determinations.py`, `test_ac_approvals.py`).

### The two merchant views

The case asks for the merchant view and the channel recommendation, with the VPBank alternative, for MCH-018 and MCH-011. The merchant view is built: the Overview and the Measures and Advice tabs of Channel analysis show it, on `GET …/overview`, `GET …/measures` and `GET …/recommendation`, which answer from the engine, and `docs/generated/figures.md` holds both merchants' measures by channel and by provider. MCH-018: 45 orders matched, 6 on the way, 8 needing action (VND 1,853,890 owed); money matched 46 of 53 due orders (86.79%). MCH-011: owed VND 1,838,585 and held for customers VND 1,720,047, never netted. The tests are `backend/tests/core/test_ac_measures_data.py` and `backend/tests/api/test_ac_routes_measures.py` (the figures of the package need it). The channel recommendation is built from the rules only (`backend/tests/core/test_ac_recommend_data.py`, `backend/tests/api/test_ac_routes_recommendation.py`): `GET …/recommendation` answers from the engine, and returns sample data in sample mode. In `docs/generated/figures.md` (section 9) MCH-018's WEB channel is CHANGE_PROVIDER by `CHANGE_PROVIDER_COD_TO_PREPAID` and its POS channel is KEEP by `KEEP_NO_SUPPORTED_ALTERNATIVE`, with the merchant-level `ADD_SEPARATE_BUSINESS_ACCOUNT`; MCH-011's WEB is CHANGE_PROVIDER by the same COD rule, SHOPEE is KEEP (`KEEP_NO_SUPPORTED_ALTERNATIVE`) and TIKTOK is KEEP (`KEEP_SOUND`).

### The agent

The agent was run over the 367 exception orders of the organisers' data and the run is reported in `docs/generated/agent-eval.md` (see [Evaluate the agent](#evaluate-the-agent)). Measured as agreement of the answer's primary cause with the rule engine, not as accuracy: the routine tier's first answer agrees on 335 of 360 cases (93.06%, 95% interval 89.95% to 95.25%), and the latest answer, after at most one run on the upper tier when the routine run ends in a refusal, or its answer does not fit the schema, is rejected, agrees only in part, disagrees or gives no opinion, on 367 of 367. The agent's own answer is shown on 333 of 367 cases (90.74%); the other 34 are shown from the rules. The control orders, the comparison of models and repeated runs were not done. The checker and the rules-only stand-in are tested without a model (`backend/tests/guard/`, `backend/tests/agent/`, `backend/tests/batch/`).

### Edge cases covered by tests today

- **Calendar:** the 2 September holiday, weekends, a start exactly at the cut-off hour and one second before, cut-off hours 15 and 24, an SLA of 0 and 7 days, the last overdue day and the first day inside grace (`backend/tests/core/test_ac_calendar.py`).
- **Payout window:** an order paid in full inside its window is matched; money received above what is owed is an excess at once; a short payout inside the window is in transit for the part still due, and outside it is a loss (`backend/tests/core/test_ac_causes_window.py`).
- **Matched means clean:** an order is matched only with one of three clean shapes, and a situation the catalogue does not name goes to a person (`backend/tests/core/test_clean_shape.py`, `test_ac_causes_matrix.py`).
- **Approvals and the audit trail:** the same person cannot give both approvals; a repeated approval is refused; the audit trail refuses update and delete and, against a recorded head, detects a cut or rewritten trail (`backend/tests/workflow/test_ac_approvals.py`, `test_ac_audit.py`, `test_ac_anchor.py`).

## Assumptions and limitations

**Assumptions**

- The binding rules of the case's Appendix A and the contract file in the data package are taken as given. They decide what a merchant is entitled to and when.
- Where those rules are silent, the team's own rule choices stand. They are in section 8 of [`docs/proposal/proposal.md`](docs/proposal/proposal.md) and section 5 of [`docs/brd/brd.md`](docs/brd/brd.md). Section 6.5 of the BRD lists every assumption.
- The 4 card orders whose rail matches neither contract fee are priced on the domestic rail (VND 85,128 of exposure), and the figure carries the label `ASSUMED_CARD_RAIL`.
- The team's readings of the rules the case leaves open stand until the organisers answer.
- The data package is synthetic. It shows how the product behaves, not the size of the market or how merchants behave. VPBank fees and settlement times are not in it, so any VPBank figure carries a dated source or an "assumption" label.

**Limitations of the engine.** Five situations lie outside the organisers' data. None occurs in the 2,400 orders, and each sends the order to a person, who is asked to look, so the order is never called matched:

1. A partial payment refunded in full on a returned or cancelled order shows a loss of about 30% of the payable, because the entitlement is priced on the full payable.
2. A delivered order whose completed refund has not yet come off a payout is typed bookkeeping, although its money and its books are right.
3. A cancelled order whose completed refund has not yet been deducted shows an excess until the provider deducts it.
4. An order fully explained by a finding whose amount comes from the forecast goes to a person when the entitlement differs from the forecast, for example a duplicate capture on an order with a late-delivery penalty.
5. A payout recorded with no bank credit yet shows as an unexplained shortfall and sends its orders to a person, although the money may only be on its way.

**Limitations of the API and the web app**

- In engine mode the orders list, the order detail, the findings list and the cause catalogue answer from the engine and the action policy, and consent and the audit events are read from the store (consent is also written to it). Proposals are created by `mra proposals create`, and by the server only as the result of a person's answer to a finding. Stored proposals are read from the store and approved or rejected through the API; each is compared with what the rules say now, and one whose finding has changed is refused with `409 STALE_FINDING`. A person's answer to a finding that awaits one is stored together with the proposal it leads to, and an approved proposal is handed over as one export pack that is the same each time it is asked for; nothing is sent. The investigation read and an order's latest investigation serve what `mra agent run` stored for the current rule run, and a run's text only when the checker accepted it unchanged. The overview and the measures answer from the engine's figures for the signed-in merchant. The recommendation is computed from the rules for the signed-in merchant, and only its regeneration answers `501 NOT_AVAILABLE_YET`, so no figure of the sample is ever shown under a real merchant id.
- The audit list of one merchant is that merchant's own trail: its events only, numbered from 1 (`sequence`), each with the hash of the one before it (`previousHash`, null for the first) and a hash of its own (`hash`). None of the three depends on what other merchants wrote. The database itself keeps one chain for everyone; its numbers and hashes are shown to no merchant and are checked by `mra audit verify`.
- A finding's state in engine mode is worked out from the policy's decision and what the store holds. On a database no one has run `mra proposals create` on, a finding reads as proposed or closed only through an answer given through the API: the link answer on a mis-linked pair stores its proposal, and a deferral closes the finding it defers. A stored proposal puts its finding in the state its own state says, and a finding whose plan the store refuses to hold before an answer (one for a customer) reads as awaiting a determination.
- In sample mode the routes read invented content and every write route (consent, approvals, determinations, export, regenerate) answers `501 NOT_AVAILABLE_YET` and changes nothing. Five operations document `501`: the four writes that answer it in sample mode only, and the regeneration of the recommendation, which answers it in both modes. There is no route to start an investigation.
- With real data a bank user's merchant list holds the merchants that granted advisory consent, and the bank summary is refused with `403 CONSENT_REQUIRED` without it; once consent is given the summary answers the merchant's totals (the same as its owner's overview, without the action queue), and `recommendation` is its owner's rules-only recommendation with the channel verdicts and VPBank comparisons but without the merchant-level advice (`merchantVerdicts` is empty).
- Screens 11 (rules and method) and 12 (Ask) are not built. A merchant page the web app does not know, such as `/merchants/<merchantId>/rules`, shows an unavailable page; any other unknown address goes back to the user's first screen.
- Sign-in is simulated (see [Run the API](#run-the-api)).

**Limitations of the whole**

- The engine and the API use rules only and call no model. The agent and its checker are built and run only from `mra agent run` and `mra agent smoke`. A run over the organisers' data has been made and `mra agent eval` reports it (`docs/generated/agent-eval.md`); the report measures agreement with the rule engine only, not accuracy: 335 of 360 first answers of the routine tier agree (93.06%), and 367 of 367 latest answers. The 100 control orders, the model comparison, repeated runs and the hand-verified cases of architecture 4.10 were not done.
- Every case starts on the routine tier; the product has no rule that sends a hard case straight to the upper tier. The run sent 140 of 367 cases (38.15%) to the upper tier and cost USD 10.75, USD 0.0293 a case, against a design estimate of USD 8.01 (BRD §7.4).
- The channel recommendation is the rules' only: one verdict per listed channel with the rule behind it and the VPBank block; the agent does not choose, order or explain the verdicts.
- The audit trail has no key: see [Verify the audit trail](#verify-the-audit-trail) for what it does and does not detect.
- Every integration with a bank, provider, marketplace or carrier is simulated from the organisers' data package, the only data the product reads.
- Nothing is executed. An approved action is designed to end as an exported document.
- Uploading a bank statement file is not part of this round (decision D-30).
- The product runs locally and is not deployed.
- CI runs the front end's end-to-end smoke in sample mode and in engine mode over the mini data set. The walk over the organisers' data (`npm --prefix frontend run test:walk`) runs only locally, because CI has no data package.

## How we work

- **Branches:** GitFlow. `develop` integrates and `main` holds releases. Work lands in `develop` through pull requests. A task on the team's BuildToLaunch board uses the branch name the board gives it; other work uses `feature/<short-slug>`.
- **Review:** the fullstack engineer reviews and merges every pull request into `develop` once the automated checks pass (decision D-31).
- **Commits:** [Conventional Commits](https://www.conventionalcommits.org/), for example `docs(research): add payout rule notes`.
- **Tasks:** GitHub issues, each with a role label (`role: pm`, `role: ba`, `role: product`, `role: eng-fs`, `role: eng-ai`) and a type, and the same tasks on the BuildToLaunch board. See [`docs/research/07-buildtolaunch.md`](docs/research/07-buildtolaunch.md).
- **Milestones:** 17 December, the four situations end to end without AI, and 18 December, the same with AI. On 18 December the screens walk the four situations and the edge case on the organisers' data with the agent's run of 17 December stored, and the engine-mode smoke walks their mirrors on the mini data set with no model; a run with no model from a fresh clone on the organisers' data is still to do. 19 December, every order classified (reached on 15 December, in pull request 31); 20 December, features frozen (the figures were frozen on 18 December); 21 December, the submission commit; 23 December, submission.
- **Numbers:** every figure in a document is reproducible from the data package or carries a dated outside source.

## Where to read more

| Document | What it holds |
|---|---|
| [`assignment/README.md`](assignment/README.md) and the [case PDF](assignment/H4B%20S1_Round%202_Topic%202_Case.pdf) | The organisers' material, which source wins when two disagree, and checksums |
| [`docs/proposal/proposal.md`](docs/proposal/proposal.md) | The solution proposal: what we build, for whom, how the AI is used, rules, the business case and the plan to the deadline |
| [`docs/proposal/tom-tat-de-xuat.md`](docs/proposal/tom-tat-de-xuat.md) | A Vietnamese summary of the proposal |
| Team product proposal, in [`docs/proposal/`](docs/proposal/) (the file ending `-de-xuat-nhom.md`) | The customer, users, problem and solution the team agreed on 14 December 2026, in Vietnamese. It wins over the solution proposal where the two differ on the product |
| [`docs/proposal/architecture.md`](docs/proposal/architecture.md) | The detailed design: modules, pipeline, agent, approvals and audit, interfaces, testing |
| [`docs/proposal/agent-contracts.md`](docs/proposal/agent-contracts.md) | The agent's request shape and output contracts |
| [`docs/brd/brd.md`](docs/brd/brd.md) | The business requirements document, version 1.0, approved by the product owner on 18 December 2026 |
| [`docs/requirements/rtm.md`](docs/requirements/rtm.md) | The requirements traceability matrix, version 1.2: each requirement of Part B of the case traced to the BRD, features, screens or routes, tests, state and owner, with the gaps found while tracing |
| [`docs/requirements/use-cases.md`](docs/requirements/use-cases.md) | Use cases and user stories, version 1.2: eleven use cases and 48 stories with acceptance criteria (25 built, 22 in part, 1 planned), including "No action, wait" (UC-07, ORD-02186) |
| [`docs/design/ui-mockup.md`](docs/design/ui-mockup.md) | Deliverable 5: the design direction, the wireframes and screenshots of the screens, and the four situations and the edge case screen by screen |
| [`docs/research/README.md`](docs/research/README.md) | Index of research notes 01 to 11: the assignment, the data, the payout rules, the demonstration situations, the dataset study, the market |
| [`docs/research/06-decisions.md`](docs/research/06-decisions.md) | The decision log |
| [`docs/diagrams/README.md`](docs/diagrams/README.md) | The BPMN diagrams of the As-Is and To-Be processes, the earlier flows, the sequence diagram and the system overview, with slide cuts and the export script |
| [`docs/business/financial-model.md`](docs/business/financial-model.md) | The financial model, with the workbook beside it |
| [`docs/business/slide-storyline.md`](docs/business/slide-storyline.md) | The ten-slide storyline for the project overview |
| [`docs/business/slides/`](docs/business/slides/) | The deck, `REVIA-overview.pptx`, and the script that builds it from the storyline's figures |
| [`docs/business/vpbank-terms.md`](docs/business/vpbank-terms.md) | VPBank's published acceptance terms and the ones it does not publish |
| [`docs/api/README.md`](docs/api/README.md) | The API specification: sign-in, routes, modes, errors and merchant isolation |
| [`docs/api/openapi.json`](docs/api/openapi.json) | The API description, generated from the code |
| [`docs/team/README.md`](docs/team/README.md) | The team's working guide, in Vietnamese, with the backlog and each role's task sheet in [`docs/team/tasks/`](docs/team/tasks/) |

## Deliverables

The 11 deliverables of the case. All are required.

| No. | Deliverable | Where it is | State today |
|---|---|---|---|
| 1 | Project Overview (.pptx, at most 10 slides) | [`docs/business/slide-storyline.md`](docs/business/slide-storyline.md); [`docs/business/slides/`](docs/business/slides/) | Storyline written with the figures frozen on 18 December 2026; the deck, `REVIA-overview.pptx`, is built by `build_deck.py`, with screenshots of the product on slides 3, 5 and 8 from `docs/design/images/` |
| 2 | BRD (.docx) | [`docs/brd/brd.md`](docs/brd/brd.md); the .docx is built by [`docs/brd/export/export.sh`](docs/brd/export/export.sh) | Version 1.0, approved by the product owner on 18 December 2026 |
| 3 | Business Flow Diagram, As-Is and To-Be | [`docs/diagrams/`](docs/diagrams/): `as-is-bpmn.pdf`, `to-be-bpmn.pdf` | The business analyst's BPMN diagrams, placed in BRD §3 with matching step tables |
| 4 | Use Cases and User Stories | [`docs/requirements/use-cases.md`](docs/requirements/use-cases.md) | Version 1.2, final: 11 use cases and 48 stories, with the state of each |
| 5 | Wireframe or UI Mockup | [`docs/design/ui-mockup.md`](docs/design/ui-mockup.md); images and the retake command in [`docs/design/`](docs/design/) | Complete: the design direction, a wireframe and a screenshot of every screen (the History tab and the Businesses list have a screenshot only), and the four situations and the edge case step by step. The screenshots were retaken after the last change to the screens |
| 6 | Sequence Diagram | [`docs/diagrams/`](docs/diagrams/): `sequence-exception` | Drawn, showing the product as built; delivered as its own file, not on a slide |
| 7 | API Specification | [`docs/api/README.md`](docs/api/README.md); contract [`docs/api/openapi.json`](docs/api/openapi.json) | Written specification and the contract generated from the code; a test fails when the contract differs from the code |
| 8 | Prompt Engineering Document | [`docs/generated/prompt-engineering.generated.md`](docs/generated/prompt-engineering.generated.md); contracts in [`docs/proposal/agent-contracts.md`](docs/proposal/agent-contracts.md) | Generated from the code by `mra prompt-document`; a test fails when it differs from the code. The agent's run over the organisers' data is reported in `docs/generated/agent-eval.md`; the prompt document has no evaluation of its own yet |
| 9 | Source code (GitHub) | This repository | In progress |
| 10 | README | This file | Written; Testing covers the four situations, the edge case, the two merchant views and the agent, and how to walk the situations on screen. Still to state: the test counts and the commit of the submission |
| 11 | Video Demo (3 to 5 minutes) | Not in the repository yet | Planned for the submission commit |

The requirements traceability matrix, [`docs/requirements/rtm.md`](docs/requirements/rtm.md), traces each of these deliverables to its evidence.

## Data and privacy

The data package is not committed. It holds buyers' names, phone numbers and addresses. The loader does not load those columns, and it keeps no clear value of the bank-line text it reads, so none of it reaches an output, a log or a prompt.
