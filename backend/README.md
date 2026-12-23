# REVIA back end

The Python package `mra` works out what each order should have paid and when, explains each difference, and keeps the decisions people make. It holds the rule engine, the workflow store, the HTTP API behind the web app, the AI investigation agent with its checker, and the command line. The design is in [architecture.md](../docs/proposal/architecture.md).

## Packages

| In [`src/mra/`](src/mra/) | What it does |
|---|---|
| [`core/`](src/mra/core/) | The rule engine. It loads the data, works out net amounts and payout dates, names the cause and size of each difference, and decides which action is allowed. It also computes the measures and the channel advice |
| [`agent/`](src/mra/agent/) | The AI investigation agent: its prompt, six read-only tools, the answer format, the loop that calls the model, and the rules' own text for when no AI answer can be shown |
| [`guard/`](src/mra/guard/) | The checker. It tests each AI answer against eleven rules and compares its cause with the rule engine's |
| [`batch/`](src/mra/batch/) | Runs one case or many: investigate, check, ask the larger model once when needed, store the result |
| [`workflow/`](src/mra/workflow/) | The SQLite store. In its audit trail each entry carries the hash of the one before it |
| [`api/`](src/mra/api/) | The HTTP routes, the sign-in and the access check, built with FastAPI |
| [`reference/`](src/mra/reference/) | VPBank's published fees with their sources, and the VPBank service closest to each payment method |
| [`cli.py`](src/mra/cli.py), [`proposals.py`](src/mra/proposals.py) | The `mra` command line, and the step that turns the engine's decisions into stored proposals |
| `figures.py`, `prompt_document.py`, `agent_*.py` | Write the reports in [`docs/generated/`](../docs/generated/) |

## Rules the code keeps

- Money is a whole number of VND (`int`). The engine uses no `float`, no `/` and no `round()`.
- Every amount and payout date is computed in `mra.core`.
- Below the loader, code works on one merchant's records at a time. [`deps.py`](src/mra/api/deps.py) is the single check between a signed-in user and a merchant's data.
- Buyers' names, phone numbers, addresses and notes are not loaded, and neither are account numbers. Bank-line text and the merchant's account name are read only to derive codes and order references, and are not kept.
- Thresholds, dates and rule choices live in [`params.py`](src/mra/core/params.py), each with a source or a reason. The list is in [rules.md](../docs/generated/rules.md).

## Set up and check

All commands run from the repository root. [running.md](../docs/running.md) says where to put the organisers' data package, which is not in the repository, and explains the commands in full.

```bash
npm run setup
export MRA_DATA_DIR="$PWD/assignment/dataset/ai-merchant-revenue-assurance"
npm run check                                   # PRACTICE SET GATE: net 50 of 50, date 50 of 50
mkdir -p out
uv run --project backend mra assess --out out/assess.csv   # one row per order: cause, amount due, received, difference
uv run --project backend mra proposals create   # store the proposed actions
uv run --project backend mra audit verify       # check that the audit trail is unbroken
```

The `mra` commands and the API read a `.env` file at the repository root when there is one, and a variable already set in the environment wins over the file.

## Run the API

`npm run dev:api` serves the API on http://127.0.0.1:8000 and reloads when the code changes. `npm start` does the same without reload. The routes are described in [docs/api/README.md](../docs/api/README.md).

`MRA_SESSION_SECRET` signs the sign-in cookie. It has a fixed development default, so set your own value anywhere but on a development machine. After a route change, `npm run gen:api` rewrites `docs/api/openapi.json` and the web app's types.

With the data package, every read answers from the engine and the workflow store, and only the regeneration of the recommendation answers `501 NOT_AVAILABLE_YET`. Without the package, the API answers with invented sample data. On sample data every write route answers `501`. An AI text is served only when the checker accepted it unchanged.

## Run the agent

```bash
uv sync --project backend --extra ai
uv run --project backend mra agent run --data DIR --merchant ID [--order ID] [--limit N] [--pool N] [--force] [--db PATH]
```

The agent needs an API key in `ANTHROPIC_API_KEY`. Three commands use it: `mra agent smoke` investigates one order with a real model call on each tier (or on one, with `--tier`) and prints the cost; `mra agent run` investigates one order or a merchant's exceptions and stores each case; `mra agent controls` runs the control test and asks only the calls missing from its results file (none, as committed). One `mra agent run` may spend at most USD 15 (`run_budget_cents`).

Without a key, `uv run --project backend mra agent rules-only` stores the rules' own reading of each exception, which the web app labels "Rules only".

Proposals, approvals, determinations, consent, the agent's investigations and the audit trail live in one SQLite file, `var/mra.sqlite3` by default or the path in `MRA_DB_PATH`. The file is not in the repository. [agent-cases.md](../docs/generated/agent-cases.md) shows seven of our stored cases, and the [prompt engineering document](../docs/generated/prompt-engineering.generated.md) shows the prompt, the tools and the checks.

## Testing

`uv run --project backend pytest backend/tests` runs the suite. [tests/README.md](tests/README.md) explains its folders and which tests need the data package.
