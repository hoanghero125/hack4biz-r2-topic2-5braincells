# Running and working on REVIA

The full setup and run steps, every command of the product, and how the repository is worked on. Who owns what is in [`status.md`](status.md#who-owns-what). The short version is in the [README](../README.md).

## Repository layout

| Path | Contents |
|---|---|
| [`backend/`](../backend/) | The Python package `mra` (`backend/src/mra/`): the engine in `core/`, the workflow store in `workflow/`, the HTTP API in `api/` and the command line in `cli.py`. The tests are in `backend/tests/` |
| [`frontend/`](../frontend/) | The web app (Vite, React, TypeScript, Tailwind): screens 1 to 12 of BRD section 4.1 (see [Status](status.md#status)) |
| [`docs/`](.) | All documents: `api/` (the API specification and the generated API description), `brd/`, `business/`, `design/` (the wireframes, screenshots and the UI mockup document), `diagrams/`, `generated/` (the figures and rules tables, the prompt engineering document and the agent evaluation), `proposal/`, `requirements/`, `research/` and `team/` (see [Documents](status.md#documents)) |
| [`assignment/`](../assignment/) | The official case study. On your machine only, the organisers' data package and their guide to the BuildToLaunch platform |
| [`research/dataset-study/scripts/`](../research/dataset-study/scripts/) | The scripts that reproduce every figure in the dataset study |
| `.github/workflows/` | The continuous integration job |

## Prerequisites

- [uv](https://docs.astral.sh/uv/), which manages the Python environment. It installs Python 3.12.16, the version pinned in `backend/.python-version`, when it is missing.
- Node.js with npm, which runs the project's scripts and the web app. Nothing pins the Node or uv version on your machine; the continuous integration job uses Node 24 and uv 0.13.6.

## Install

```bash
npm run setup   # uv sync for the backend, npm ci for the web app
```

## Put the data package in place

The package is not committed. Each person places a copy:

1. Get `H4B S1_Round 2_Topic 2_dataset.zip` from the organisers.
2. Unzip it into `assignment/dataset/`, so that `assignment/dataset/ai-merchant-revenue-assurance/README.md` exists.
3. Check your copy against the checksums in [`assignment/README.md`](../assignment/README.md).

## Environment variables

The `mra` commands and the API read a `.env` file at the repository root at start-up when there is one; a variable already set in the environment wins over the file.
`npm test` is the exception: its test configuration blocks the file, so export `MRA_DATA_DIR` in the shell to run the data tests.
To use the file, copy [`.env.example`](../.env.example) to `.env` and fill it in.
It is git-ignored: never commit it, and never paste a real value into an issue, a pull request or a chat.

| Variable | Purpose |
|---|---|
| `MRA_DATA_DIR` | The folder of the organisers' data package, the one that holds `data/`, `reference/` and `practice_set/`. Use an absolute path: the tests start the command line from other folders, and a relative path breaks them |
| `ANTHROPIC_API_KEY` | Key for the AI agent. Leave it empty to run with rules only. Three commands use it: `mra agent smoke` investigates one order with a real model call on each tier (or on one, with `--tier`) and prints the cost; `mra agent run` investigates one order or a merchant's exceptions and stores each case (see [Run the agent](#run-the-agent)); `mra agent controls` runs the control test and asks only the calls missing from its results file (none, as committed). With no key, `mra agent rules-only` stores the rules' own reading of each exception. The key needs the optional `ai` extra (`uv sync --extra ai` in `backend`). The API and every other command call no model |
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
MRA_DATA_DIR=<absolute path to the package folder> npm test   # the same with the data package: only the 10 tests of the optional ai extra skip
npm run check                   # with the data package: the practice-set gate
```

`npm run check` needs the data package. Its first line is:

```text
PRACTICE SET GATE: net 50 of 50, date 50 of 50
```

Before a pull request, the author runs these and pastes that line into the description.

## Assess every order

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

## Forecast every order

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

- **Sample or engine.** Without `MRA_DATA_DIR`, the routes read sample data and every write answers `501 NOT_AVAILABLE_YET`. With it set, the orders list, the order detail and the findings list serve the engine's assessment and the action policy's decisions for the signed-in merchant, `GET /api/meta` carries the run id that `mra assess` prints, the rules version and the checksum of the data package's manifest, and the demo users are generated from the data. `GET /api/meta` carries an `availability` object that says, part by part, whether the answers are `REAL`, `SAMPLE` or `NOT_AVAILABLE`, and whether a write is stored. What every other route answers in engine mode is set out under [Limitations of the API and the web app](status.md#limitations-of-the-api-and-the-web-app).
- **Sign-in is simulated.** Pick a user from `GET /api/demo-users`, then `POST /api/session {"userId": ...}`. The session is a signed, HttpOnly cookie named `mra_session`. `MRA_SESSION_SECRET` is the signing key. It has a fixed development default, so set your own value anywhere but on a development machine.
- **The API description and the types.** After a change to the routes or models, run `npm run gen:api`. It rewrites `docs/api/openapi.json` and then the web app's types in `frontend/src/api/schema.ts`. A test fails when either committed file differs from what the code generates.
- **The figures and the rules table.** After a change to the rules or their parameters, run `npm run gen:figures` with the data package set. It rewrites `docs/generated/figures.md` (with the recommendation counts of section 9) and `docs/generated/rules.md` (with the recommendation thresholds). A test fails when the committed rules table differs from the code and, with the package, when the committed figures differ from a fresh run.
- **The agent evaluation.** After a new stored run, run `npm run gen:agent-eval` with the data package set (it reads `var/mra.sqlite3`, or `MRA_DB_PATH`). It rewrites `docs/generated/agent-eval.md` and `agent-eval.json`. No test compares them with a fresh run, because CI has no store; a test checks that they agree with each other. `npm run gen:agent-cases` rewrites `docs/generated/agent-cases.md` from the same store.
- **The prompt engineering document.** After a change to the agent, its prompt, tools, schema, checker or parameters, run `npm run gen:prompt-document` (no data package needed). It rewrites `docs/generated/prompt-engineering.generated.md`, built from the code. A test fails when the committed file differs from what the code generates.

The routes, the modes, the errors and merchant isolation are specified in [`api/README.md`](api/README.md).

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

`test:layout` and `test:smoke` drive headless Chromium and need the Playwright Chromium build: `npx playwright install chromium` in `frontend/`, or `npx playwright install --with-deps chromium` on a fresh Linux machine, which is what CI runs.
Both start their own servers on port 5173 (`test:smoke` also on 8000) and fail if the port is taken, so free the ports first.

`test:smoke` runs against the engine when `MRA_DATA_DIR` is set (give it `MRA_DB_PATH` too, so that it does not touch `var/`); CI runs it in both modes: in sample mode, and in engine mode with `MRA_DATA_DIR` set to `backend/tests/fixtures/mini`, which needs no organisers' data.
It signs in as a merchant user and as a bank user, and fails on any answer of 4xx or 5xx except the `401` the visitor's session check returns.
In engine mode, on a fresh database, the bank page must show its empty list, and the smoke also clicks through the mirror of each situation and of the edge case on the mini data set.

`test:walk` runs only when both variables point at something that exists: the folder of the organisers' data package, and a store file made on it that holds the proposals (`mra proposals create`) and the agent's investigations (`mra agent run`), because the walk reads the stored investigation of each case.
With no API key, make the store with `mra proposals create` and `mra agent rules-only` and set `MRA_WALK_NO_MODEL=1`: the same walk then expects every case to say that the rules alone wrote it. It also opens the two merchant views, MCH-018 and MCH-011, with their channel recommendation and the VPBank services.
It copies the store into a private temporary folder and approves and exports on the copy, so the store it is given is never written; without the variables every test is skipped with its reason.

`shots:docs` needs no data package and no model key: it starts the API over the mini data set with a new store of its own and rewrites the pictures in `docs/design/images/`. `test:walk` and `shots:docs` both use ports 8000 and 5173.

## Verify the audit trail

Proposals, approvals, determinations, consent, the agent's investigations and the audit trail live in one SQLite file, `var/mra.sqlite3` by default or the path in `MRA_DB_PATH`. The file is git-ignored.
In engine mode the API writes it: a consent, a person's answer to a finding, an approval or return of a proposal (a return is stored as `REJECTED`) and the export of an approved one are stored there, and `mra proposals create` writes the proposals (below).
Starting the server writes nothing, and a file that is not a workflow database, or whose audit chain does not verify, stops the start. On a fresh checkout the check below prints `no workflow database at var/mra.sqlite3`.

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

`--merchant` needs `--expect`: without it the command is a usage error (exit 2). The command is run by whoever holds the database file, an operator; it is not an API route.

It first checks the whole chain as above, then rebuilds the merchant's own trail on the same read-only connection (the file is not changed) and looks for the position and hash. A file that cannot be read for the merchant's trail gives the same exit-2 lines as above (`not a workflow database: <path>` or `workflow database cannot be read now: <path>`).

It prints `AUDIT CHAIN OK: <n> events, head <sequence>:<hash>, expected <position>:<hash> found in the trail of merchant <merchantId>` (exit 0), or `AUDIT CHAIN BROKEN:` with `it was cut` (the position is beyond the trail) or `it was changed` (another hash at that position) (exit 1).

Without `--merchant`, `--expect` is a head of the whole database as before. With `--expect`, a change or removal of any event up to that head is detected. Events written after the last recorded head are protected by the triggers only: the chain has no key, so a person with write access to the file can rewrite them undetected.

## Create the proposals

```bash
uv run --project backend mra proposals create   # add --data DIR and --db PATH to name either
```

For every merchant of the data package it runs the rules and the action policy and stores the proposed actions that have a plan, as the product's own system actor.
A finding that waits, a matched order, and a finding that needs a person's answer first are not stored (an answer given through the API stores the proposal it leads to).

It prints ids and counts only, one line each:

- the run id and the number of merchants;
- the proposals created and how many of them are held for a determination;
- the proposals superseded because their finding changed or is gone and how many were replaced;
- the plans already stored, the waits, the findings awaiting an answer and the deferred ones;
- the sent claims closed on a matching bank credit;
- the proposals awaiting a decision whose draft was reworded;
- the plans the store or the policy refused.

Running it again on the same data stores nothing. After a new data package or new rules it supersedes the open proposals whose finding changed and stores their replacements; approved, returned, exported and deferred proposals are never touched. When only the wording of the drafts changed, it rewrites the draft of every proposal still awaiting a decision in place (same id, same approvals, one `PROPOSAL_DRAFT_REWORDED` event); a decided proposal keeps the words it was decided on. Run it on an existing store after updating the code, before a demo.
It exits 0, 1 when something was refused or the database's audit chain does not verify, and 2 when the data package or the database cannot be used. Check the trail afterwards with `mra audit verify`.

## Run the agent

```bash
uv run --project backend mra agent run --data DIR --merchant ID [--order ID] [--limit N] [--pool N] [--force] [--db PATH]
```

It needs the `ai` extra and `ANTHROPIC_API_KEY`, and refuses without them (exit 4). `--data` is required. It investigates one order, or the merchant's exceptions, and stores each case in the workflow database as it finishes.

It resumes: a completed investigation that the checker accepted, with the same inputs, is not asked again, while failed ones are; `--force` asks every one again. The spend is capped at USD 15 (`run_budget_cents`), and a reserve is held for each case that may call the model.

It prints counts, tokens and cost, never text. It exits 0, 1, 2, 4, or 5 when it stopped early or a case failed for a reason a later run can fix. A case the rules refuse is reported and the command exits 2.

### Without an API key

```bash
uv run --project backend mra agent rules-only   # add --data DIR and --db PATH to name either
```

It asks no model. For every exception of every merchant that has no stored case yet, it stores the rules-only stand-in: the rule engine's own cause, evidence and proposed action, written in the schema the agent answers in, checked by the same checker, and labelled "Rules only" on the AI analysis tab. On the organisers' data that is 367 cases in about ten seconds.
A case already stored is left as it is, so an answer of the agent is never replaced, and running it again stores nothing; `mra agent run` later stores the agent's own case over it.
It exits 0, 1 when the policy refuses an order or the audit chain does not verify, and 2 when the data package or the database cannot be used.

## Evaluate the agent

```bash
uv run --project backend mra agent eval --out docs/generated   # add --data DIR and --db PATH to name either; or: npm run gen:agent-eval
```

It writes `agent-eval.md` and `agent-eval.json` from the cases `mra agent run` stored. It opens the database read-only, calls no model and needs neither the `ai` extra nor a key.

It takes the exception orders and the rule engine's primary cause of each from the data package, and counts each order once, by its latest stored case; earlier attempts of an order are counted apart. It refuses (exit 2, nothing written) when the store holds cases of another rule run and not every exception order of the current run, so that one report describes one run.

"Correct" means that the answer's primary cause is the rule engine's: agreement with the engine, not accuracy against an outside truth.
The upper tier runs again when the routine run ends in a refusal, or its answer does not fit the schema, is rejected, agrees only in part, disagrees or has no opinion, so the latest answer includes that second run; the report therefore gives the routine tier's first answer as its first row and the latest answer after it.

The report holds the figures; the first-answer rate is repeated in the README (The result), and both headline rates in [`testing.md`](testing.md#the-agent). Runs that failed are listed by class and are never scored. The files hold counts only: no order or merchant id and no text of an answer.
The committed files come from the real store, which CI does not have, so a test keeps the two files equal to each other and the JSON equal to the structure the code makes, not to a fresh run.

To read single cases instead of counts:

```bash
uv run --project backend mra agent cases --order ORD-00047 --order ORD-02095 --out docs/generated   # or: npm run gen:agent-cases
```

It writes `agent-cases.md`: for each named order, what the rules found, each run of the agent with the records it read, the causes it weighed with the evidence for and against, the checker's result and the drafted action. A refused answer is listed with its reasons and no text, because its text is not stored. It also opens the database read-only and calls no model.

## How we work

- **Branches:** GitFlow. `develop` integrates and `main` holds releases. Work lands in `develop` through pull requests. A task on the team's BuildToLaunch board uses the branch name the board gives it; other work uses `feature/<short-slug>`.
- **Review:** the fullstack engineer reviews and merges every pull request into `develop` once the automated checks pass (decision D-31).
- **Commits:** [Conventional Commits](https://www.conventionalcommits.org/), for example `docs(research): add payout rule notes`.
- **Tasks:** GitHub issues, each with a role label (`role: pm`, `role: ba`, `role: product`, `role: eng-fs`, `role: eng-ai`) and a type, and the same tasks on the BuildToLaunch board. See [`research/07-buildtolaunch.md`](research/07-buildtolaunch.md).
- **Milestones:** 17 December, the four situations end to end without AI, and 18 December, the same with AI. On 18 December the screens walk the four situations and the edge case on the organisers' data with the agent's run of 17 December stored, and the engine-mode smoke walks their mirrors on the mini data set with no model; on 22 December the same walk, with the two merchant views, passed on a new clone with no API key, on a store made by the README's commands. 19 December, every order classified (reached on 15 December, in pull request 31); 20 December, features frozen (the figures were frozen on 18 December); 21 December, the submission commit; 23 December, submission.
- **Numbers:** every figure in a document is reproducible from the data package or carries a dated outside source.
