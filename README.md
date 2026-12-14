# hack4biz-r2-topic2-5braincells

Team 5braincells' entry for **Hack4Biz Season 1, Round 2, Topic 2: AI Merchant Revenue Assurance Agent** (case sponsor: VPBank).

The challenge: use AI to help Vietnamese merchants know what they should have received, find and explain revenue leakage across collection channels, and act on it responsibly, while creating sustainable value for both merchants and their bank.

- **Status:** research done, solution proposed, and the team's product idea agreed on 14 December 2026 (the name "Tiền Về" is a working name). The Appendix A engine exists: it loads the data package and computes each order's contractual net and expected payout date. The rest of the proposal is not built yet.
- **Submission deadline:** 23:59, 23 December 2026.

## What is here

| Path | Contents |
|---|---|
| [`assignment/`](assignment/) | The official case study and, on your machine only, the organisers' data package and their guide to the BuildToLaunch platform |
| [`docs/research/`](docs/research/) | Study notes: the assignment, the dataset, the verified payout rules, the demo situations, the dataset study, the market research, the decisions made so far, and how the team works on BuildToLaunch |
| [`docs/proposal/`](docs/proposal/) | The solution proposal: what we build, for whom, how it works, and the plan to the deadline. With it: the team's agreed product proposal (Vietnamese, [`tien-ve-de-xuat-nhom.md`](docs/proposal/tien-ve-de-xuat-nhom.md)), a Vietnamese summary, the detailed design and the agent's contracts |
| [`docs/team/`](docs/team/) | In Vietnamese: how the team works on the BuildToLaunch board, and each role's tasks with dates and completion tests |
| [`research/dataset-study/scripts/`](research/dataset-study/scripts/) | The scripts that reproduce every figure in the dataset study |

## Start here

1. [`assignment/README.md`](assignment/README.md): what the organisers provided and which source wins when two disagree.
2. [`docs/proposal/proposal.md`](docs/proposal/proposal.md): the solution proposal. A Vietnamese summary is in [`tom-tat-de-xuat.md`](docs/proposal/tom-tat-de-xuat.md).
3. [`docs/research/README.md`](docs/research/README.md): the index of the study notes, in reading order.
4. [`docs/team/README.md`](docs/team/README.md): the team's working guide and task sheets, in Vietnamese.

## Putting the dataset in place

The data package is not committed to this repository. Each person places their own copy:

1. Get `H4B S1_Round 2_Topic 2_dataset.zip` from the organisers.
2. Unzip it into `assignment/dataset/`, so that this file exists:
   `assignment/dataset/ai-merchant-revenue-assurance/README.md`
3. Check your copy against the checksums in [`assignment/README.md`](assignment/README.md).

## Install and run the engine

Needs [uv](https://docs.astral.sh/uv/) and Node.

```bash
npm run setup
export MRA_DATA_DIR=<absolute path to the package folder>   # or pass --data <folder> to each command
npm test          # data tests are skipped, with a notice, when the package is absent
npm run lint
npm run check     # first line: PRACTICE SET GATE: net 50 of 50, date 50 of 50
uv run --project backend mra forecast --out <file>
```

`.npmrc` silences npm's own messages so that `npm run check` prints the gate line first; add `--loglevel=notice` to see them. `mra` does not read `.env`. The package folder is the one that holds `data/`, `reference/` and `practice_set/`. The project rules are in [`CLAUDE.md`](CLAUDE.md).

## Assess every order

```bash
uv run --project backend mra assess --out <file>
```

Writes one row per order (merchant, order, primary code, difference type, entitlement, basis, money received, exposure, labels, always-review) and prints a summary by difference type and by implemented code, plus the counts of orders with a cause still pending and orders not yet assessed. Five catalogue codes are implemented: `IN_TRANSIT`, `COD_NOT_REMITTED`, `DUPLICATE_CAPTURE`, `STALE_FEE_SCHEDULE` and `ORDER_MAPPING_ERROR`. Bank lines are not classified in this run, so money received has no bank debit or matched transfer and the totals are not complete. `NONE` means no difference found by the implemented codes: book-only causes other than `STALE_FEE_SCHEDULE` are not checked yet.

## Run the API

```bash
npm run dev:api   # serves on http://127.0.0.1:8000 and reloads when the code changes
npm start         # the same without reload
```

The routes answer under `/api`; the generated description of them is [`docs/api/openapi.json`](docs/api/openapi.json).

- **Sample or engine.** Without `MRA_DATA_DIR` every route answers with sample data and `GET /api/meta` says `SAMPLE`. With `MRA_DATA_DIR` set to the package folder, the orders list and the order detail serve the engine's forecast for the signed-in merchant and `GET /api/meta` says `ENGINE`; the demo users are generated from the data. The other merchant routes still answer from the sample for now. An invalid folder stops the start.
- **Sign-in is simulated.** Pick a seeded user from `GET /api/demo-users` and `POST /api/session {"userId": ...}`. The session is a signed, HttpOnly cookie (`mra_session`). `MRA_SESSION_SECRET` is the signing key; it has a fixed development default, so set your own value anywhere but on a development machine.
- **The OpenAPI file.** After a change to the routes or models, run `npm run gen:api` to rewrite `docs/api/openapi.json`. A test fails when the committed file differs from what the code generates.

## Workflow store

Proposals, approvals, determinations, consent and the audit trail live in one SQLite file, `var/mra.sqlite3` by default or the path in `MRA_DB_PATH`. The file is git-ignored. To check that the audit trail has not been altered:

```bash
uv run --project backend mra audit verify   # add --db PATH to check another file
```

It reads the file without changing it and prints one line:

- `AUDIT CHAIN OK: <n> events` (exit 0);
- `AUDIT CHAIN BROKEN at sequence <s>: <reason>`, or `AUDIT CHAIN BROKEN: <reason>` when a protecting trigger is missing or altered (exit 1);
- `no workflow database at <path>`, `not a workflow database: <path>` or `workflow database cannot be read now: <path>` when the file is locked or busy (exit 2).

## Working agreement

- **Branches:** GitFlow. `develop` is the integration branch and `main` holds released code only. Work lands in `develop` through pull requests. A task that is on the team's BuildToLaunch board uses the branch name the board gives it, so the board follows the pull request; other work uses `feature/<short-slug>`. See [`docs/research/07-buildtolaunch.md`](docs/research/07-buildtolaunch.md).
- **Commits:** [Conventional Commits](https://www.conventionalcommits.org/), for example `docs(research): add payout rule notes`.
- **Numbers:** every figure in a document must be reproducible from the data package or carry a dated outside source.
