# How the agent is designed

The rule engine already knows how much money is missing on an order and gives it a cause. What it cannot do is explain the case to a person: which records speak for that cause, which other explanation was possible, and why it fails. That is the agent's job. It investigates each exception like a second accountant who has not been told the first one's answer.

Part 2 follows seven real cases through the agent. Part 3 is the reference: models, parameters, the full system prompt, tools, output schema, checker rules and edge cases. Part 3 is printed from the code by a command, and a test fails when the two differ.

## Design choices

| Choice | How | Why |
|---|---|---|
| The agent works blind | It is not told the rules' cause or amount | Agreement between the two means something, and a wrong rule can surface |
| It weighs rival causes | It must name at least two explanations, with evidence for and against each | The approver sees why the other explanation fails, not only a verdict |
| It writes no digits | Every amount, date and id is a reference such as `{{PAY-000045.amount_vnd}}`; the code puts the value in from the record | A figure on the screen cannot be invented |
| It only reads | Six tools, all read-only, bound to one merchant and without any merchant parameter | It cannot act, and it cannot reach another merchant's data |
| It may say it does not know | `UNDETERMINED` and low confidence are valid answers; conflicting evidence becomes a question to a person | An honest gap is safer than a guess |
| It answers in a fixed form | One JSON object that must match a schema, in Vietnamese and English | The answer can be checked by code before anyone reads it |

## Models and parameters

| Setting | Routine tier | Upper tier |
|---|---|---|
| Model | `claude-haiku-5-5` | `claude-opus-5-5` |
| When it runs | First, on every exception | Once, when the first answer is refused by the checker, does not fit the schema, declines, or does not agree with the rules |
| Thinking and effort | Adaptive, medium | Adaptive, medium |
| Output limit per request | 16,000 tokens | 16,000 tokens |
| Temperature and other sampling | Not sent: these models do not accept them | Not sent |

One investigation has at most 8 model turns, 12 tool calls and 300 seconds. A run stops at USD 15.

## Guardrails

A checker written in code reads every answer before it is stored. It never asks a model.

| The checker refuses or replaces | So that |
|---|---|
| A reference to a record the tools did not return, or a digit typed by the model | No figure or record is made up |
| Any action that chases money while the payout window is still open | Money on its way is never treated as a loss |
| An action, order of actions or recipient the policy does not allow for the case | Customer money comes first, and an error in the books is never claimed from a provider |
| Contact with a customer before a person has settled whose payment it is | Nobody who has paid is asked to pay again |
| An address, a link, markup or unusual characters | No personal data and nothing executable reaches a letter |
| A record of another merchant | One merchant's data is never shown to another |

When no answer passes, the case shows the rules' own explanation, labelled "Rules only". Without an API key the whole product runs that way. In every case the amount, the action and the number of approvals come from the rules, and a named person decides.

## What it achieved

Measured on the 367 exceptions of the organisers' data. The yardstick is the rule engine, so these figures are agreement, not accuracy.

| Measure | Result |
|---|---|
| First answer names the same cause as the rules | 335 of 360 valid answers (93.06%) |
| Cases that show the agent's answer | 333 of 367; the other 34 show the rules' text |
| Orders that need no action, given to the agent without saying so | 320 asked; it proposed chasing money on none |
| The same 60 exceptions asked three times | Same cause all three times on 43; 15 gave no valid answer on at least one turn; 2 changed cause |
| Cost of the full run | USD 10.75, about USD 0.03 a case |

The full reports are [the evaluation](../../generated/agent-eval.md) and [the control test](../../generated/agent-controls.md).
