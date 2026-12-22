# Generated results

Figures, rules and AI results that the product writes from the data and the code. Every file here is written by a command, never by hand, so no figure is typed in.

| File | What it shows | Rewritten by |
|---|---|---|
| [figures.md](figures.md) | Every figure of the 40 merchants and the whole package: match rates, deductions, fee rates, payout speed, open amounts, ageing and channel verdicts | `npm run gen:figures` |
| [rules.md](rules.md) | Every parameter of the rule engine with its value and its source | `npm run gen:figures` |
| [agent-cases.md](agent-cases.md) | Seven cases told one by one: what the AI read, the causes it weighed, what the checker refused, the action it drafted | `npm run gen:agent-cases` |
| [agent-eval.md](agent-eval.md) | The AI over all 367 exceptions: agreement with the rules, failures, cost and time | `npm run gen:agent-eval` |
| [agent-eval.json](agent-eval.json) | The same tables for a program to read | `npm run gen:agent-eval` |
| [agent-controls.md](agent-controls.md) | The control test: 320 orders that need no action, and 60 exceptions asked three times each | `npm run gen:agent-controls` |
| [agent-controls.json](agent-controls.json) | The counts of the control test for a program to read | `npm run gen:agent-controls` |
| [agent-controls-calls.jsonl](agent-controls-calls.jsonl) | One line for each of the 500 calls behind the control test | `npm run gen:agent-controls` |
| [control-counts.md](control-counts.md) | The controls counted over all 351 proposals: exports refused without the approvals, source records, audit events that verify | `npm run gen:control-counts` |
| [control-counts.json](control-counts.json) | The same counts for a program to read | `npm run gen:control-counts` |
| [prompt-engineering.generated.md](prompt-engineering.generated.md) | Deliverable 8: models and parameters, system prompt, examples, tools, output schema, guardrails and edge cases, read from the code | `npm run gen:prompt-document` |

## Run them again

Run the commands from the repository root, after `npm run setup`. With the files as they are here, none of them calls a model.

| Command | Needs |
|---|---|
| `npm run gen:prompt-document` | Nothing more |
| `npm run gen:figures` | The organisers' data package, with `MRA_DATA_DIR` set to its folder ([how](../running.md#environment-variables)) |
| `npm run gen:control-counts` | The data package. It works on a new temporary database and opens no other |
| `npm run gen:agent-controls` | The data package. It asks the model only for calls missing from `agent-controls-calls.jsonl`, and none is missing |
| `npm run gen:agent-eval`, `npm run gen:agent-cases` | The data package and the database of the stored AI runs. That database is not in the repository, because it is derived from the organisers' data. [Run the agent](../running.md#run-the-agent) says how to make one, which needs a model key |

Tests compare `rules.md` and `prompt-engineering.generated.md` with the code and fail when they differ.
