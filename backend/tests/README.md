# Back-end tests

The pytest suite of the `mra` package. It covers the rule engine, the workflow store, the API, and the AI agent with its checker. The latest results are in [docs/testing.md](../../docs/testing.md#test-counts).

## Folders

| Folder | What it checks | Criteria |
|---|---|---|
| [`core/`](core/) | The rule engine: calendar and cut-off hour, whole-VND arithmetic, the data loader, net amounts and payout dates, every cause and its size, bank lines, allowed actions, measures, channel advice, letters. Also the command line and the generated documents | [engine](core/ACCEPTANCE.md), [assessment](core/ACCEPTANCE_ASSESS.md), [causes](core/ACCEPTANCE_CAUSES.md), [actions](core/ACCEPTANCE_POLICY.md), [measures](core/ACCEPTANCE_MEASURES.md), [channel advice](core/ACCEPTANCE_RECOMMEND.md), [figures for the agent](core/ACCEPTANCE_AGENT.md) |
| [`workflow/`](workflow/) | The store: proposal states, two different approvers, a person's answer to a finding, consent, separation of merchants, and detection of a changed audit trail | [store](workflow/ACCEPTANCE.md), [investigations](workflow/ACCEPTANCE_INVESTIGATIONS.md) |
| [`api/`](api/) | Every route and its errors, sign-in, access per merchant, no personal data in an answer, the four demonstration situations, and that the committed OpenAPI file matches the code | [API](api/ACCEPTANCE.md), [routes](api/ACCEPTANCE_ROUTES.md), [proposals](api/ACCEPTANCE_PROPOSALS.md), [investigations](api/ACCEPTANCE_INVESTIGATIONS.md) |
| [`agent/`](agent/) | The AI agent: its prompt, tools, answer format, model client and loop | [agent](agent/ACCEPTANCE.md), [storing](agent/ACCEPTANCE_STORE.md) |
| [`guard/`](guard/) | The checker: each of its eleven rules, and wrong AI answers on the demonstration orders | [checker](guard/ACCEPTANCE.md), [references](guard/ACCEPTANCE_STORE.md) |
| [`batch/`](batch/) | Running cases: the second try on the larger model, the spending cap, stopping and resuming, the run without an API key | [one case](batch/ACCEPTANCE.md), [many cases](batch/ACCEPTANCE_STORE.md) |
| [`fixtures/mini/`](fixtures/mini/) | The mini data set the tests run on | [its README](fixtures/mini/README.md) |

The `ACCEPTANCE*.md` files list what the tests must prove. The top of each file names the tests it covers. Where its criteria are numbered, the number is in the test's name: `test_ac5_...` in [`test_ac_forecast.py`](core/test_ac_forecast.py) checks number 5 of [`core/ACCEPTANCE.md`](core/ACCEPTANCE.md).

## Run the tests

From the repository root, after `npm run setup`. The full suite takes several minutes.

```bash
uv run --project backend pytest backend/tests         # everything
uv run --project backend pytest backend/tests/guard   # one folder
uv run --project backend pytest backend/tests/core/test_assess_data.py -k assess_ac7_money_at_risk   # one demonstration order; needs the data package
```

`npm test` runs this suite and then the web app's unit tests.

## Tests that need the organisers' data

Some tests in `core/`, `api/`, `agent/` and `guard/` compare the product with the organisers' data package, which is not in the repository. They run when `MRA_DATA_DIR` holds the absolute path of the package, and are skipped with a notice when it does not. Set the variable in the shell, because the tests do not read the `.env` file. The counts they expect are in [`data_expectations.toml`](data_expectations.toml).

Ten tests of the model client need the optional AI package instead: `uv sync --project backend --extra ai`.

## The mini data set

All other tests run without the package, many of them on the mini data set. Its three merchants and their orders are invented, and the expected result of every order was worked out by hand. Its [README](fixtures/mini/README.md) lists each order with the arithmetic.

## No network

No test calls an AI model or an outside service. The agent's tests use a scripted fake in place of the model. In `agent/`, `guard/` and `batch/`, [`no_network.py`](no_network.py) removes the API key and makes a test fail if it tries to open a connection.
