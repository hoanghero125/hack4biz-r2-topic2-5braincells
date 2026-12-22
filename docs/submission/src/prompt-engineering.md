# Prompt engineering documents

## Part 1. Design, parameters and results

The rule engine already knows how much money is missing on an order and gives it a cause. What it cannot do is explain the case to a person: which records speak for that cause, which other explanation was possible, and why it fails. That is the agent's job. It investigates each exception like a second accountant who has not been told the first one's answer.

| Required item | Where it is |
|---|---|
| Model and parameters | [Models and parameters](#models-and-parameters) in Part 1; [requests to the models](#requests-to-the-models) in Part 3 |
| System prompt | [System prompt](#system-prompt) in Part 3, as sent except for the organisers' cause definitions |
| Examples | [Part 2](#part-2-examples-inputs-and-outputs-of-seven-cases), seven cases: four answered by the agent, two where its answer was not shown, one it is not asked about |
| Guardrails | [Guardrails](#guardrails) in Part 1; [checker rules](#checker-rules) in Part 3 |
| Edge cases | [Edge cases](#edge-cases) in Part 3 |

The listings in Part 3 are printed from the code by a command, and a test fails when the two differ.

### Design choices

| Choice | How | Why |
|---|---|---|
| The agent works blind | It is not told the rules' cause or amount | Agreement then tests how the agent reads the evidence. The tools return computed comparisons, such as the fee expected and the fee charged, so it is not proof of an independent discovery. When they disagree, the larger model is asked once; if it disagrees too, the case says so and shows the rules' text |
| It weighs rival causes | It is asked for at least two explanations, with the evidence for or against each | The approver sees why the other explanation fails |
| It writes no digits | Every amount, date and id is a reference such as `{{PAY-000045.amount_vnd}}`; the code puts the value in from the record or from the rules' result | The AI cannot type a figure of its own |
| It only reads | Six tools, all read-only, bound to one merchant and without any merchant parameter | It cannot act, and it cannot reach another merchant's data |
| It may say it does not know | `UNDETERMINED` and low confidence are valid answers; conflicting evidence becomes a question to a person | An unsure answer is asked once more on the larger model. If that is unsure too, the case shows the rules' text and says that the AI gave no conclusion |
| It answers in a fixed form | One JSON object that must match a schema, in Vietnamese and English | The answer can be checked by code before anyone reads it |

### Models and parameters

| Setting | Routine tier | Upper tier, the larger model |
|---|---|---|
| Model | `claude-haiku-5-5` | `claude-opus-5-5` |
| When it runs | First, on every exception | Once, when the first answer is refused by the checker, does not fit the schema, declines, is unsure, or names another cause than the rules |
| Thinking and effort | Adaptive, medium | Adaptive, medium |
| Output limit per request | 16,000 tokens, doubled once if an answer is cut off | The same |
| Temperature and other sampling | Not sent: these models do not accept them | Not sent |

| Limit | Value |
|---|---|
| One investigation | 8 model turns, 12 tool calls, 48,000 output tokens, 300 seconds |
| One request to the model | 180 seconds |
| Records in one search result | 20 |
| One run over many cases | USD 15; it also stops after three failures of the service in a row |

Prompt version of every measured run: `fe8853f69105`, the first 12 characters of the SHA-256 of the prompt as sent.

### Guardrails

A checker written in code reads every answer before it is stored or shown. It never asks a model. The last two columns count the live runs on which each rule fired: 367 runs on the routine tier and 140 on the upper tier. One run can fire several rules.

| Rule | The checker refuses, replaces or flags | So that | Routine | Upper |
|---|---|---|---|---|
| C1 | No answer, an answer that does not fit the schema, or one about another order | Nothing incomplete is read any further | 7 | 0 |
| C2 | A reference to a fact that neither the tools returned nor the rules hold | No record is made up | 84 | 5 |
| C3 | A digit typed by the model | No figure is made up | 37 | 6 |
| C4 | Any action that chases money while the payout window is still open | Money on its way is never treated as a loss | 0 | 0 |
| C5 | An action, order of actions or recipient the policy does not allow for the case | Customer money comes first, and an error in the books is never claimed from a provider | 24 | 0 |
| C6 | Contact with a customer where the policy forbids it, for example before a person has settled whose payment it is | Nobody who has paid is asked to pay again | 0 | 0 |
| C7 | An owner team other than the one the rules name: the rules' team takes its place | The case reaches the team that can act | 11 | 0 |
| C8 | An e-mail address, a link, markup or unusual characters | No personal data and nothing executable reaches a letter | 0 | 0 |
| C9 | A record of another merchant | One merchant's data is never shown to another | 0 | 0 |
| C10 | Fewer than two explanations, or a supported one with fewer than two references: flagged | A thin investigation can be seen as one | 0 | 0 |
| C11 | Wording that calls waiting money a loss, asks for a payment the policy forbids, or promises a provision: the rules' text takes its place | Waiting money is never called lost, and nobody who has paid is asked to pay again | 18 | 14 |

C4, C6, C8, C9 and C10 never fired in these 507 live runs. They are a safety net; automated tests fire each of them with a wrong answer written for the purpose.

<div class="keep">

**What C2 and C3 stop.** The text of a refused answer is not stored, so the two refused lines are illustrations. The accepted line is from the stored answer on ORD-02095 in Part 2.

| The answer contains | The checker |
|---|---|
| Illustration: `a fee of 25.170 ₫` | Refuses it under C3: a typed figure |
| Illustration: `a fee of {{ORD-02095.charged_fee_vnd}}` | Refuses it under C2: the order record has no such field |
| Stored answer: `a fee of {{comparisons.ORD-02095.charged_fee_vnd}}` | Accepts it; the reader sees "a fee of 25.170 ₫" |

</div>

**When an answer does not pass.** If the checker refuses the first answer, or the answer names another cause than the rules, the upper tier is asked once. If that answer cannot be shown either, the case shows the rules' own explanation, labelled "Rules only". When only the wording breaks a rule (C11), the cause stands, there is no second run for it, and the rules' text replaces the answer. With no API key and no stored answer, the whole product runs on the rules' text.

**What the checker does not prove.** It proves that every figure in digits comes from a record the agent read or from the rules' own result, which the agent may cite by name without seeing the value. It does not prove that the sentence uses the right figure or reads a date correctly, and it does not recognise a figure spelled out in words. The answers on ORD-00047 and ORD-00373 in Part 2 each contain one loose sentence that passed. This is why the amount, the action and the number of approvals always come from the rules, and why a named person decides.

### Results

Measured on the 367 exceptions of the organisers' data. The yardstick is the rule engine, so these figures are agreement, not accuracy.

| Measure | Result |
|---|---|
| First answer names the same cause as the rules | 335 of 367 (91.3%), or 93.1% of the 360 valid answers; 7 first runs gave no valid answer |
| What the shown answers add to the rules' text | 108 of 333: 58 name a further step, 35 the book entry beside the action, 15 ask which of two orders a payment belongs to. Counted from the stored run; the repository lists each one |
| Answered by the routine tier alone | 227 of 367 cases (61.85%) |
| Asked again on the upper tier | 140 of 367 cases (38.15%), 130 of them because the checker refused the first answer; the upper answer was accepted on 129 and refused on 11 |
| Cases that show the agent's answer | 333 of 367 (90.74%). The other 34 show the rules' text: 23 for wording (C11), 11 because the upper answer was refused |
| Orders that need no action, given to the routine tier without saying so | 320 asked, 314 valid answers: 313 named the expected state, 1 said the evidence does not settle it, none proposed chasing money |
| The same 60 exceptions asked three times, routine tier alone, no second run | Same cause all three times on 43; 15 gave no valid answer on at least one turn; 2 changed cause |
| Cost of the full run | USD 10.75 as recorded, about USD 0.03 a case; USD 11.24 at the published price of cache writes |

The figures use the latest attempt on each order. 36 earlier attempts that failed (28 did not fit the schema, 8 ran out of time) were asked again and are counted apart. The full reports are [the evaluation](../../generated/agent-eval.md) and [the control test](../../generated/agent-controls.md).

## Part 2. Examples: inputs and outputs of seven cases

The input of a case is what the agent read through its tools. The output is the causes it weighed, its answer and the letter it drafted. All of it comes from the stored runs.

- The agent writes the name of a fact and never a figure. The code fills in the value from the record or from the rules' result. The tables show each name beside its value.
- If the checker refuses the first answer, or the answer names another cause than the rules, the upper tier is asked once. If that fails too, the rules' own text is shown.
- When only the wording breaks a rule (C11), the cause stands, the upper tier is not asked, and the rules' text replaces the answer.

| Order | Situation | The rules found | The agent |
|---|---|---|---|
| [ORD-00047](#ord-00047-cash-the-carrier-has-not-paid-over) | Cash the carrier has not paid over | `COD_NOT_REMITTED` | First answer shown |
| [ORD-00373](#ord-00373-a-customer-charged-twice) | A customer charged twice | `DUPLICATE_CAPTURE` | First answer shown |
| [ORD-02186](#ord-02186-money-on-its-way) | Money on its way | `IN_TRANSIT` | Not asked |
| [ORD-02095](#ord-02095-the-books-use-an-old-fee) | The books use an old fee | `STALE_FEE_SCHEDULE` | First answer refused, second shown |
| [ORD-01482](#ord-01482-one-payment-two-orders) | One payment, two orders | `ORDER_MAPPING_ERROR` | First answer shown, with a question to a person |
| [ORD-00426](#ord-00426-both-answers-refused) | A platform subsidy missing from the books | `PLATFORM_SUBSIDY_MISSING` | Both answers refused, the rules' text shown |
| [ORD-00197](#ord-00197-wording-replaced) | A bank transfer not applied to its order | `TRANSFER_UNMATCHED` | Cause accepted, wording replaced by the rules' text |

### ORD-00047: cash the carrier has not paid over

Merchant MCH-018. The first answer passed the checker and is shown.

<!-- take text from docs/generated/agent-cases.md: ORD-00047, MCH-018 -->

<div class="keep">

**The first sentence of the answer, as the model wrote it and as a person reads it**

| | |
|---|---|
| The model wrote | Order `{{ORD-00047.order_id}}` was delivered on `{{ORD-00047.delivered_at}}` and carrier `{{SHP-000003.carrier}}` collected the cash on delivery of `{{SHP-000003.cod_amount_vnd}}`, but has not remitted it; the remittance status is `{{SHP-000003.remittance_status}}`. |
| A person reads | Order ORD-00047 was delivered on 03/09/2026 15:05 and carrier J&T Express collected the cash on delivery of 436.000 ₫, but has not remitted it; the remittance status is pending. |

</div>

<div class="note">

**Loose wording in this answer.** It says that 14/09/2026 is past the settlement window. The window ended on 15/09/2026, a day later. It is the cut-off date of the data, 02/12/2026, that is past the window, and the evidence against `IN_TRANSIT` says so. The cause and the claim are right.

</div>

### ORD-00373: a customer charged twice

Merchant MCH-011. The first answer passed the checker and is shown.

<!-- take text from docs/generated/agent-cases.md: ORD-00373, MCH-011 -->

<div class="note">

**Loose wording in this answer.** The letter is right: the customer paid 931.000 ₫ twice and is owed 931.000 ₫. The explanation says that 922.807 ₫ must be returned. That is what the merchant holds after the provider's fee of 8.193 ₫. Both figures are the rules' own, cited by name, so the checker accepts both. The case file prints the refund under the explanation as 931.000 ₫ including the fee, and two different people approve it.

</div>

### ORD-02186: money on its way

Merchant MCH-018. The payout is not due yet, so there is nothing to investigate.

<!-- take text from docs/generated/agent-cases.md: ORD-02186, MCH-018 -->

### ORD-02095: the books use an old fee

Merchant MCH-030. The first answer was refused. The second, from the upper tier, passed and is shown. In the first run the checker found 7 references to facts that are not in the records: two in the explanation, in each of its two languages, and three in the evidence for its first cause.

<!-- take text from docs/generated/agent-cases.md: ORD-02095, MCH-030 -->

### ORD-01482: one payment, two orders

Merchant MCH-031. The first answer passed the checker and is shown. The cause is not in doubt, so both rows of the table name it: the rows are the two orders the payment may belong to.

<!-- take text from docs/generated/agent-cases.md: ORD-01482, MCH-031 -->

<div class="keep">

**What the answer says is true whichever order is right:**

> Whichever link is right, the payment of 1.918.000 ₫ belongs to only the order that is confirmed, and nothing has been sent to the customer of order ORD-01482 or the customer of order ORD-01483. The other order was delivered, yet its books may show the wrong payment status.

</div>

### ORD-00426: both answers refused

Merchant MCH-001. Neither answer passed the checker, so the case shows the rules' text. In the second run the model typed a figure in 8 places: the explanation, the summary, the letter and the first cause, each in two languages.

<!-- take text from docs/generated/agent-cases.md: ORD-00426, MCH-001; without Run 3: the rules' own text -->

<div class="keep">

#### Shown instead: the rules' own text

No model writes this text. The case labels it "Rules only" and names the failed check.

> The records point to a platform subsidy that is not in the books on this order. The difference now stands at 0 ₫. The books are out by 30.000 ₫. Records: ORD-00426, STL-00456-002.

**The action:** `BOOK_CORRECTION`, 30.000 ₫. "Correct the entry in the books."

</div>

### ORD-00197: wording replaced

Merchant MCH-007. The cause was accepted. One phrase in the English summary of the action is on the list of C11. C11 is only a warning, so the upper tier was not asked and the rules' text took the answer's place.

<!-- take text from docs/generated/agent-cases.md: ORD-00197, MCH-007; without Run 2: the rules' own text -->

<div class="keep">

#### Shown instead: the rules' own text

> The records point to a bank transfer that matches no order on this order. The difference now stands at 0 ₫. Records: BNK-000307, ORD-00197, PAY-000194.

**The action:** `APPLY_BANK_CREDIT`, 343.000 ₫. "Apply the bank credit to the right order."

</div>

## Part 3. Reference: prompt, tools, output, guardrails and edge cases

In the listings, "the core" is the rule engine, and "the decision" is what the rules decided for the order.

### System prompt

This is the prompt as sent, except for part 4. Part 4 lists the causes with the organisers' own names, definitions and default actions. That text is theirs and is not reprinted here; a marker line stands in its place. Each cause is one line of this form, where `NAME_VI`, `DEFINITION_VI`, `DEFAULT_ACTION_VI` and `OWNER` stand for the organisers' text:

```
- FEE_OVERCHARGE | NAME_VI | DEFINITION_VI | Default action: DEFAULT_ACTION_VI | Proposed by this product: CLAIM. Owner: OWNER.
```

Part 5 of the prompt gives the actions this product allows for every cause. Part 8 holds three worked examples. The third answers with confidence `LOW`: in the product such an answer is asked once more on the upper tier, and if it stays low the rules' text is shown. ORD-01482 in Part 2 has the same conflict and was answered with medium confidence, so its answer is shown.

<!-- take code from docs/generated/prompt-engineering.generated.md: Text as sent, except part 4 -->

### Messages to the agent

The first message names the order, the merchant's business type and its channels; the words in capitals stand for them. The second message is sent once, when the model ends its turn without having called any tool.

<!-- take code from docs/generated/prompt-engineering.generated.md: First message of an investigation -->

### Tools

Six tools, all read-only and bound to one merchant. The text under each name is what the model reads.

A tool returns records and computed blocks, each with its id and fields. Every field with a single value enters the list of facts that rule C2 checks references against. An empty field is returned as `null` and cannot be cited. An id or code that holds more than letters, digits and the marks `_ . : -` is withheld, and the text of a bank line is never returned. A tool that cannot answer returns `INVALID_INPUT`, `NOT_FOUND` or `LIMIT_EXCEEDED`.

<div class="keep">

#### `get_order_dossier`

<!-- take text from docs/generated/prompt-engineering.generated.md: `get_order_dossier` -->

</div>

<div class="keep">

#### `compare_contract_rows`

<!-- take text from docs/generated/prompt-engineering.generated.md: `compare_contract_rows` -->

</div>

<div class="keep">

#### `get_journal`

<!-- take text from docs/generated/prompt-engineering.generated.md: `get_journal` -->

</div>

<div class="keep">

#### `list_unlinked_bank_lines`

<!-- take text from docs/generated/prompt-engineering.generated.md: `list_unlinked_bank_lines` -->

</div>

<div class="keep">

#### `search_orders`

<!-- take text from docs/generated/prompt-engineering.generated.md: `search_orders` -->

</div>

<div class="keep">

#### `get_cash_drawer_day`

<!-- take text from docs/generated/prompt-engineering.generated.md: `get_cash_drawer_day` -->

</div>

### Output schema

The answer is one JSON object that must match this schema. A text has at most 4,000 characters in each language, and a list at most 64 items.

<!-- take code from docs/generated/prompt-engineering.generated.md: Result schema -->

Code also checks these rules, which look at more than one field. An answer that breaks one fails as `BAD_SCHEMA`.

<!-- take table from docs/generated/prompt-engineering.generated.md: Cross-field rules -->

### Checker rules

These are the rules C1 to C11 of [Guardrails](#guardrails) in full.

<!-- take table from docs/generated/prompt-engineering.generated.md: Rules of the checker -->

<div class="note">

**The limit of C11.** It looks for listed phrases in both languages, such as "overdue", "write off" and "pay again", and it does not read a negation. A sentence that advises against asking the customer to pay again is therefore replaced too. In the measured runs C11 replaced 23 answers whose cause agreed with the rules.

</div>

<div class="keep">

**What the case shows**

| The last answer | The case shows |
|---|---|
| Passes the checker, names the rules' cause, confidence medium or high | The agent's answer, labelled "AI analysis" |
| Is refused by the checker, or its text is replaced under C11 | The rules' text, labelled "Rules only", and the check the AI answer did not pass |
| Names another cause than the rules | The rules' text, and that the AI answer reached a different conclusion |
| Is `UNDETERMINED` or has low confidence | The rules' text, and that the AI gave no conclusion |
| Does not exist: the run failed | The rules' text, and that the AI returned no answer |

</div>

### Edge cases

| Situation | What happens |
|---|---|
| Two identifiers name different orders for one payment | Both explanations stay open. The answer says what is true under both and asks a person which one is right; nothing is sent to either customer (ORD-01482) |
| The money is still inside its payout window | An order that only waits is not given to the agent. On any other order, C4 refuses an action that chases money inside the window |
| A field has no value in the records | The tool returns `null`. The agent says in words that the value is missing and cannot cite it |
| A record contains text that reads like an instruction | The prompt tells the agent that tool results are data. The tools withhold an id or code with a space or other text in it, and never return the text of a bank line |
| The agent asks for an order of another merchant | The tool answers `NOT_FOUND`, and the attempt is counted and logged |
| The answer is cut off at the token limit | It is asked again once with twice the limit, within the ceiling of the investigation. A second cut-off fails the run |
| The model answers without calling a tool | It is told once to read the order first. If it does so again, the run fails |
| The service is down or slow | The run fails and the case shows the rules' text. Three such failures in a row stop a run over many cases |
| There is no API key | Every exception with no stored AI answer shows the rules' text. Amounts, actions and approvals are the same |

A run that fails gives no answer. The classes are these; the last column marks the failures of the service that count towards the three in a row.

<!-- take table from docs/generated/prompt-engineering.generated.md: Failures of one investigation -->

### Requests to the models

The system prompt, the tools, the messages and the output schema are added to the fields below. The first request is the routine tier's, the second the upper tier's. The upper tier allows the service to fall back to another model; all 507 live runs were served by the model that was asked.

<!-- take code from docs/generated/prompt-engineering.generated.md: Request of the routine tier -->

<!-- take code from docs/generated/prompt-engineering.generated.md: Request of the upper tier -->

<div class="keep">

The upper tier is asked for these reasons only. One case can have two.

| Reason | When | Cases, of 140 |
|---|---|---|
| `CHECK_REJECTED` | The checker refused the first answer | 130 |
| `DISAGREE` | It names another cause than the rules | 16 |
| `NO_OPINION` | It is `UNDETERMINED` or has low confidence | 9 |
| `BAD_SCHEMA` | It does not fit the schema | 7 |
| `PARTIAL` | Its main cause is another finding of the rules on this order, or it gives the rules' main cause only as an additional cause | 0 |
| `REFUSAL` | The model declined to answer | 0 |

</div>

### Left out of this document

[The full listing](../../generated/prompt-engineering.generated.md) in the repository also holds the prices and the cost arithmetic, the parameters of a run over many cases and of the evaluation, the sizes of identifiers, the word lists and patterns of the checker, the value types of a tool result, the kinds of schema failure, the stop reasons, and how runs are stored and reused.
